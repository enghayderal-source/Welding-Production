import math
from io import BytesIO
from typing import Dict, Tuple

import pandas as pd
import streamlit as st

STEEL_DENSITY_LB_PER_IN3 = 0.283

ROD_DATA: Dict[str, Dict[str, Dict[str, float]]] = {
    '1/8"': {
        'Best Case': {'deposition_lb_hr': 2.5, 'arc_eff': 0.65, 'cleaning': 0.20, 'setup': 0.20},
        'Average Case': {'deposition_lb_hr': 2.0, 'arc_eff': 0.58, 'cleaning': 0.25, 'setup': 0.20},
        'Worst Case': {'deposition_lb_hr': 1.5, 'arc_eff': 0.50, 'cleaning': 0.30, 'setup': 0.25},
    },
    '5/32"': {
        'Best Case': {'deposition_lb_hr': 4.5, 'arc_eff': 0.70, 'cleaning': 0.15, 'setup': 0.15},
        'Average Case': {'deposition_lb_hr': 3.5, 'arc_eff': 0.63, 'cleaning': 0.20, 'setup': 0.15},
        'Worst Case': {'deposition_lb_hr': 2.5, 'arc_eff': 0.55, 'cleaning': 0.25, 'setup': 0.20},
    },
    '3/16"': {
        'Best Case': {'deposition_lb_hr': 6.5, 'arc_eff': 0.75, 'cleaning': 0.13, 'setup': 0.10},
        'Average Case': {'deposition_lb_hr': 5.5, 'arc_eff': 0.65, 'cleaning': 0.15, 'setup': 0.12},
        'Worst Case': {'deposition_lb_hr': 4.5, 'arc_eff': 0.55, 'cleaning': 0.20, 'setup': 0.15},
    },
    '1/4"': {
        'Best Case': {'deposition_lb_hr': 8.0, 'arc_eff': 0.75, 'cleaning': 0.13, 'setup': 0.10},
        'Average Case': {'deposition_lb_hr': 6.5, 'arc_eff': 0.68, 'cleaning': 0.15, 'setup': 0.12},
        'Worst Case': {'deposition_lb_hr': 5.5, 'arc_eff': 0.60, 'cleaning': 0.20, 'setup': 0.15},
    },
}

POSITION_FACTORS: Dict[str, Dict[str, float]] = {
    'Flat (1G / 1F)': {'Best Case': 1.00, 'Average Case': 1.00, 'Worst Case': 1.00},
    'Horizontal Groove (2G)': {'Best Case': 1.10, 'Average Case': 1.15, 'Worst Case': 1.20},
    'Horizontal Fillet (2F)': {'Best Case': 1.20, 'Average Case': 1.25, 'Worst Case': 1.30},
    'Vertical Groove (3G - up)': {'Best Case': 1.50, 'Average Case': 1.60, 'Worst Case': 1.70},
    'Vertical Fillet (3F - up)': {'Best Case': 1.40, 'Average Case': 1.50, 'Worst Case': 1.60},
    'Overhead Groove (4G)': {'Best Case': 1.60, 'Average Case': 1.70, 'Worst Case': 1.80},
    'Overhead Fillet (4F)': {'Best Case': 1.50, 'Average Case': 1.60, 'Worst Case': 1.70},
    'Pipe – 5G (Fixed Horizontal)': {'Best Case': 1.40, 'Average Case': 1.50, 'Worst Case': 1.60},
    'Pipe – 6G (Inclined Fixed)': {'Best Case': 1.50, 'Average Case': 1.65, 'Worst Case': 1.80},
}

PASS_SPLITS = {
    'Root 15% / Fill 70% / Cover 15%': [('Root', 0.15, '1/8"'), ('Fill', 0.70, '5/32"'), ('Cover', 0.15, '1/8"')],
    'Single pass / user selected rod': [('Single Pass', 1.00, None)],
}

DEFAULT_ROWS = [
    {
        'Include': True,
        'Location': 'W36X395',
        'Weld Type': 'Full Penetration / Groove - enter total weld volume',
        'Quantity': 1,
        'Total Weld Volume (in³)': 227.0,
        'Length per Weld (in)': 0.0,
        'Fillet Size (in)': 0.0,
        'Number of Weld Lines': 1,
        'Scenario': 'Average Case',
        'Position': 'Horizontal Groove (2G)',
        'Rod Size': '1/8"',
        'Pass Split': 'Root 15% / Fill 70% / Cover 15%',
    },
    {
        'Include': True,
        'Location': 'Knife Plate Fillet',
        'Weld Type': 'Fillet - calculate volume from length and size',
        'Quantity': 2,
        'Total Weld Volume (in³)': 0.0,
        'Length per Weld (in)': 24.0,
        'Fillet Size (in)': 0.25,
        'Number of Weld Lines': 2,
        'Scenario': 'Average Case',
        'Position': 'Horizontal Fillet (2F)',
        'Rod Size': '5/32"',
        'Pass Split': 'Single pass / user selected rod',
    },
]


def fillet_volume(length_in: float, size_in: float, weld_lines: int, quantity: int) -> float:
    # Theoretical triangular fillet volume: 1/2 * leg size^2 * length.
    return 0.5 * (size_in ** 2) * length_in * weld_lines * quantity


def effective_deposition_in3_hr(rod_size: str, scenario: str, position: str) -> Tuple[float, Dict[str, float]]:
    rod = ROD_DATA[rod_size][scenario]
    position_factor = POSITION_FACTORS[position][scenario]
    raw_vol_dep = rod['deposition_lb_hr'] / STEEL_DENSITY_LB_PER_IN3
    rod_total_eff = rod['arc_eff'] / (1 + rod['cleaning'] + rod['setup'])
    total_eff = rod_total_eff / position_factor
    effective_dep = raw_vol_dep * total_eff
    return effective_dep, {
        'Deposition Rate (lb/hr)': rod['deposition_lb_hr'],
        'Raw Vol. Deposition (in³/hr)': raw_vol_dep,
        'Arc Efficiency': rod['arc_eff'],
        'Cleaning Factor': rod['cleaning'],
        'Setup Factor': rod['setup'],
        'Rod Total Efficiency': rod_total_eff,
        'Position Factor': position_factor,
        'Total Efficiency': total_eff,
    }


def allocate_hours(total_hours: float, st_hours_per_day: float, work_days_per_week: int, ot_hours_per_day: float, weekend_days: int, weekend_hours_per_day: float) -> Tuple[float, float, float, float]:
    """Allocate hours into straight time, overtime, and weekend buckets using weekly capacity."""
    total_hours = max(float(total_hours or 0), 0)
    st_capacity = max(st_hours_per_day, 0) * max(work_days_per_week, 0)
    ot_capacity = max(ot_hours_per_day, 0) * max(work_days_per_week, 0)
    we_capacity = max(weekend_hours_per_day, 0) * max(weekend_days, 0)
    weekly_capacity = st_capacity + ot_capacity + we_capacity

    if weekly_capacity <= 0 or total_hours <= 0:
        return 0.0, 0.0, 0.0, 0.0

    full_weeks = math.floor(total_hours / weekly_capacity)
    remainder = total_hours - full_weeks * weekly_capacity

    st_hours = full_weeks * st_capacity
    ot_hours = full_weeks * ot_capacity
    we_hours = full_weeks * we_capacity

    take = min(remainder, st_capacity)
    st_hours += take
    remainder -= take

    take = min(remainder, ot_capacity)
    ot_hours += take
    remainder -= take

    take = min(remainder, we_capacity)
    we_hours += take
    remainder -= take

    duration_weeks = full_weeks + (1 if total_hours % weekly_capacity > 1e-9 else 0)
    return st_hours, ot_hours, we_hours, duration_weeks


def calculate_rows(input_df: pd.DataFrame, cost_settings: Dict[str, float]) -> Tuple[pd.DataFrame, pd.DataFrame]:
    summary_rows = []
    pass_rows = []
    for _, row in input_df.iterrows():
        if not bool(row.get('Include', True)):
            continue
        location = str(row.get('Location', '')).strip() or 'Unnamed Location'
        weld_type = str(row.get('Weld Type', ''))
        quantity = max(float(row.get('Quantity', 1) or 0), 0)
        scenario = str(row.get('Scenario', 'Average Case'))
        position = str(row.get('Position', 'Flat (1G / 1F)'))
        selected_rod = str(row.get('Rod Size', '1/8"'))
        pass_split = str(row.get('Pass Split', 'Single pass / user selected rod'))

        if 'Fillet' in weld_type:
            total_volume = fillet_volume(
                float(row.get('Length per Weld (in)', 0) or 0),
                float(row.get('Fillet Size (in)', 0) or 0),
                int(row.get('Number of Weld Lines', 1) or 1),
                int(quantity or 1),
            )
        else:
            total_volume = float(row.get('Total Weld Volume (in³)', 0) or 0) * quantity

        total_hours = 0.0
        for pass_name, fraction, default_rod in PASS_SPLITS.get(pass_split, PASS_SPLITS['Single pass / user selected rod']):
            rod = default_rod or selected_rod
            pass_volume = total_volume * fraction
            effective_dep, factors = effective_deposition_in3_hr(rod, scenario, position)
            pass_hours = pass_volume / effective_dep if effective_dep > 0 else 0.0
            total_hours += pass_hours
            pass_rows.append({
                'Location': location,
                'Pass': pass_name,
                'Rod Size': rod,
                'Scenario': scenario,
                'Position': position,
                'Weld Volume (in³)': pass_volume,
                **factors,
                'Effective Deposition (in³/hr)': effective_dep,
                'Welding Hours': pass_hours,
                'Welding Days @ 8 hr/day': pass_hours / 8 if pass_hours else 0,
            })

        st_h, ot_h, we_h, duration_weeks = allocate_hours(
            total_hours,
            cost_settings['st_hours_per_day'],
            int(cost_settings['work_days_per_week']),
            cost_settings['ot_hours_per_day'],
            int(cost_settings['weekend_days']),
            cost_settings['weekend_hours_per_day'],
        )
        st_cost = st_h * cost_settings['st_rate']
        ot_cost = ot_h * cost_settings['ot_rate']
        we_cost = we_h * cost_settings['we_rate']

        summary_rows.append({
            'Location': location,
            'Weld Type': weld_type,
            'Quantity': quantity,
            'Scenario': scenario,
            'Position': position,
            'Total Weld Volume (in³)': total_volume,
            'Total Welding Hours': total_hours,
            'Days @ 8 hr/day': total_hours / 8 if total_hours else 0,
            'Allocated ST Hours': st_h,
            'Allocated OT Hours': ot_h,
            'Allocated WE Hours': we_h,
            'ST Cost': st_cost,
            'OT Cost': ot_cost,
            'WE Cost': we_cost,
            'Total Cost': st_cost + ot_cost + we_cost,
            'Duration Weeks Used for Allocation': duration_weeks,
        })

    summary_df = pd.DataFrame(summary_rows)
    pass_df = pd.DataFrame(pass_rows)
    return summary_df, pass_df


def to_excel_bytes(summary_df: pd.DataFrame, pass_df: pd.DataFrame, input_df: pd.DataFrame) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        input_df.to_excel(writer, index=False, sheet_name='Inputs')
        summary_df.to_excel(writer, index=False, sheet_name='Summary')
        pass_df.to_excel(writer, index=False, sheet_name='Pass Details')
        workbook = writer.book
        money_fmt = workbook.add_format({'num_format': '$#,##0.00'})
        num_fmt = workbook.add_format({'num_format': '#,##0.00'})
        header_fmt = workbook.add_format({'bold': True, 'bg_color': '#D9EAF7', 'border': 1})
        for sheet_name, df in [('Inputs', input_df), ('Summary', summary_df), ('Pass Details', pass_df)]:
            ws = writer.sheets[sheet_name]
            for col_num, value in enumerate(df.columns.values):
                ws.write(0, col_num, value, header_fmt)
                width = min(max(len(str(value)) + 2, 12), 32)
                ws.set_column(col_num, col_num, width)
            if sheet_name == 'Summary':
                for col_name in ['ST Cost', 'OT Cost', 'WE Cost', 'Total Cost']:
                    if col_name in df.columns:
                        idx = df.columns.get_loc(col_name)
                        ws.set_column(idx, idx, 14, money_fmt)
                for col_name in ['Total Weld Volume (in³)', 'Total Welding Hours', 'Days @ 8 hr/day']:
                    if col_name in df.columns:
                        idx = df.columns.get_loc(col_name)
                        ws.set_column(idx, idx, 16, num_fmt)
    return output.getvalue()


st.set_page_config(page_title='Welding Production & Labor Cost Calculator', layout='wide')
st.title('Welding Production & Labor Cost Calculator')
st.caption('For estimating welding production hours and labor cost from weld volume, rod size, position, and shift rules. Review assumptions before bid use.')

with st.sidebar:
    st.header('Labor Rates')
    st_rate = st.number_input('Straight-time rate ($/hr)', min_value=0.0, value=95.0, step=5.0)
    ot_rate = st.number_input('Overtime rate ($/hr)', min_value=0.0, value=142.5, step=5.0)
    we_rate = st.number_input('Weekend rate ($/hr)', min_value=0.0, value=190.0, step=5.0)

    st.header('Work Schedule')
    work_days_per_week = st.number_input('Regular work days per week', min_value=0, max_value=7, value=5, step=1)
    st_hours_per_day = st.number_input('Straight-time hours per work day', min_value=0.0, max_value=24.0, value=8.0, step=0.5)
    ot_hours_per_day = st.number_input('OT hours after straight time per work day', min_value=0.0, max_value=16.0, value=0.0, step=0.5)
    weekend_days = st.number_input('Weekend days used per week', min_value=0, max_value=2, value=0, step=1)
    weekend_hours_per_day = st.number_input('Weekend hours per day', min_value=0.0, max_value=24.0, value=6.0, step=0.5)

    st.header('Assumptions')
    st.write('Effective deposition = raw volume deposition × rod efficiency ÷ position factor.')
    st.write('Rod efficiency = arc efficiency ÷ (1 + cleaning + setup).')

cost_settings = {
    'st_rate': st_rate,
    'ot_rate': ot_rate,
    'we_rate': we_rate,
    'work_days_per_week': work_days_per_week,
    'st_hours_per_day': st_hours_per_day,
    'ot_hours_per_day': ot_hours_per_day,
    'weekend_days': weekend_days,
    'weekend_hours_per_day': weekend_hours_per_day,
}

st.subheader('1) Welding Entries')
st.write('Add each weld location as a row. For CJP/groove welds, enter total weld volume. For fillet welds, the app calculates volume from length and leg size.')

uploaded = st.file_uploader('Optional: upload a CSV input table with the same column names', type=['csv'])
if uploaded:
    try:
        input_df = pd.read_csv(uploaded)
    except Exception as exc:
        st.error(f'Could not read CSV. Using default rows. Error: {exc}')
        input_df = pd.DataFrame(DEFAULT_ROWS)
else:
    input_df = pd.DataFrame(DEFAULT_ROWS)

column_config = {
    'Include': st.column_config.CheckboxColumn('Include'),
    'Weld Type': st.column_config.SelectboxColumn('Weld Type', options=['Full Penetration / Groove - enter total weld volume', 'Fillet - calculate volume from length and size']),
    'Scenario': st.column_config.SelectboxColumn('Scenario', options=['Best Case', 'Average Case', 'Worst Case']),
    'Position': st.column_config.SelectboxColumn('Position', options=list(POSITION_FACTORS.keys())),
    'Rod Size': st.column_config.SelectboxColumn('Rod Size', options=list(ROD_DATA.keys())),
    'Pass Split': st.column_config.SelectboxColumn('Pass Split', options=list(PASS_SPLITS.keys())),
}

edited_df = st.data_editor(
    input_df,
    num_rows='dynamic',
    use_container_width=True,
    column_config=column_config,
    key='welding_entries',
)

summary_df, pass_df = calculate_rows(edited_df, cost_settings)

st.subheader('2) Output Summary by Location')
if summary_df.empty:
    st.info('Enter at least one included row to calculate production hours and cost.')
else:
    totals = summary_df[['Total Welding Hours', 'Allocated ST Hours', 'Allocated OT Hours', 'Allocated WE Hours', 'ST Cost', 'OT Cost', 'WE Cost', 'Total Cost']].sum(numeric_only=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric('Total Welding Hours', f"{totals['Total Welding Hours']:,.2f}")
    c2.metric('Straight-Time Cost', f"${totals['ST Cost']:,.0f}")
    c3.metric('OT + Weekend Cost', f"${(totals['OT Cost'] + totals['WE Cost']):,.0f}")
    c4.metric('Total Labor Cost', f"${totals['Total Cost']:,.0f}")

    st.dataframe(
        summary_df.style.format({
            'Total Weld Volume (in³)': '{:,.2f}',
            'Total Welding Hours': '{:,.2f}',
            'Days @ 8 hr/day': '{:,.2f}',
            'Allocated ST Hours': '{:,.2f}',
            'Allocated OT Hours': '{:,.2f}',
            'Allocated WE Hours': '{:,.2f}',
            'ST Cost': '${:,.2f}',
            'OT Cost': '${:,.2f}',
            'WE Cost': '${:,.2f}',
            'Total Cost': '${:,.2f}',
        }),
        use_container_width=True,
    )

    st.subheader('3) Pass-Level Calculation Details')
    with st.expander('Show pass details: root/fill/cover, rod efficiency, position factor, effective deposition'):
        st.dataframe(
            pass_df.style.format({
                'Weld Volume (in³)': '{:,.2f}',
                'Deposition Rate (lb/hr)': '{:,.2f}',
                'Raw Vol. Deposition (in³/hr)': '{:,.2f}',
                'Arc Efficiency': '{:.2%}',
                'Cleaning Factor': '{:.2%}',
                'Setup Factor': '{:.2%}',
                'Rod Total Efficiency': '{:.2%}',
                'Position Factor': '{:,.2f}',
                'Total Efficiency': '{:.2%}',
                'Effective Deposition (in³/hr)': '{:,.2f}',
                'Welding Hours': '{:,.2f}',
                'Welding Days @ 8 hr/day': '{:,.2f}',
            }),
            use_container_width=True,
        )

    csv_bytes = summary_df.to_csv(index=False).encode('utf-8')
    st.download_button('Download Summary CSV', data=csv_bytes, file_name='welding_production_summary.csv', mime='text/csv')

    excel_bytes = to_excel_bytes(summary_df, pass_df, edited_df)
    st.download_button('Download Full Excel Report', data=excel_bytes, file_name='welding_production_report.xlsx', mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

st.divider()
st.warning('Estimator note: This is a production estimating tool, not a weld procedure specification. Confirm weld geometry, WPS, process, access, crew size, QA/QC, preheat, weather, and project labor rules before final pricing.')
