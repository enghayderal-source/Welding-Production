# Welding Production & Labor Cost Calculator

A Streamlit app for estimating welding production hours and labor cost by location.

## What it calculates

- Multiple weld locations in one editable table
- CJP/groove weld production based on entered total weld volume
- Fillet weld production based on length, fillet size, number of weld lines, and quantity
- Root/fill/cover pass split, using 15% / 70% / 15% when selected
- Rod size deposition assumptions for 1/8", 5/32", 3/16", and 1/4" SMAW electrodes
- Position factors for flat, horizontal, vertical, overhead, 5G, and 6G welding
- Straight-time, overtime, and weekend hour allocation
- Straight-time, OT, weekend, and total labor cost
- CSV and Excel report downloads

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy to Streamlit Community Cloud

1. Create a GitHub repository, for example `welding-production-calculator`.
2. Upload these files:
   - `app.py`
   - `requirements.txt`
   - `README.md`
3. Go to Streamlit Community Cloud.
4. Choose **New app**.
5. Select your repository and set the main file path to `app.py`.
6. Deploy.

## Important estimating note

This app is a production estimating tool. It is not a weld procedure specification and does not replace project-specific WPS, AWS requirements, inspector requirements, access impacts, preheat, weather, QA/QC, repair rates, or union/project labor rules.
