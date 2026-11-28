import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import pandas as pd
    import altair as alt
    from altair import datum 

    return alt, datum, mo, pd


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Load Data
    """)


@app.cell(hide_code=True)
def _(pd):
    df = pd.read_excel("Segment_Accountability_Anonymized.xlsx")
    df.head()
    return (df,)


@app.cell(hide_code=True)
def _(alt, datum, df):

    store_ads = alt.Chart(df).mark_bar().encode(
        x="Store:N", y=alt.Y("ADS:Q", title ="Average Dollar Sale (ADS)"), color="Store:N"
    ).transform_filter(datum["Leader"] == "Store Total"
    ).properties(title="Average Dollar Sale by Store")

    store_ads.save("store_ads.json")

    store_ads

    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
 
    """)


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
