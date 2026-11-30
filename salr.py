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
    # Blank job titles (Store Total / Unknown rows) -> "" so the saved chart JSON never contains NaN,
    # which browsers can't parse (happens with pandas 3)
    df["Job Title"] = df["Job Title"].fillna("")
    df.head()
    return (df,)


@app.cell(hide_code=True)
def _(alt, datum, df):

    store_ads = alt.Chart(df).mark_bar().encode(
        x="Store:N", y=alt.Y("ADS:Q", title="Average Dollar Sale ($)", axis=alt.Axis(format="$,.0f")), color="Store:N"
    ).transform_filter(datum["Leader"] == "Store Total"
    ).properties(title="Average Dollar Sale by Store")

    store_ads.save("store_ads.json")

    store_ads

    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Prep: store rows, leader rows, and a shared chart style
    """)


@app.cell
def _(df):
    # One row per store ("Store Total") and one row per leader per store.
    # "Unknown" rows are segments with no leader recorded, so they stay out of the leader views.
    stores_df = df[df["Leader"] == "Store Total"].copy()

    leaders_df = df[df["Job Title"] != ""].copy()
    _role_groups = {
        "Manager, Retail Store": "Store management",
        "Manager, Retail Store - Temporary": "Store management",
        "Retail Store Assistant Manager": "Store management",
        "Retail Sales Keyholder": "Keyholder",
        "Retail Sales Associate": "Associate",
        "Retail Sales Associate - Temporary Lead": "Associate",
        "Retail Sales Associate - Seasonal": "Associate",
    }
    leaders_df["Role"] = leaders_df["Job Title"].map(_role_groups)

    # District-wide segment success rate (all segments, all stores)
    district_success = stores_df["Success Segments"].sum() / stores_df["# Seg"].sum()

    # Shared colors: 3 role colors (validated colorblind-safe), plus above/below-target colors
    ROLE_ORDER = ["Store management", "Keyholder", "Associate"]
    ROLE_COLORS = ["#257de0", "#f47230", "#00b894"]
    ABOVE, BELOW, MUTED = "#257de0", "#ec4647", "#d0d0d0"
    STORE_LIST = sorted(stores_df["Store"].unique())
    return (
        ABOVE,
        BELOW,
        MUTED,
        ROLE_COLORS,
        ROLE_ORDER,
        STORE_LIST,
        district_success,
        leaders_df,
        stores_df,
    )


@app.cell
def _():
    def dash_style(chart):
        """Quiet axes and a consistent font so every chart reads as one dashboard."""
        return (
            chart.configure(font="Inter, system-ui, sans-serif", background="white", padding=12)
            .configure_view(stroke=None)
            .configure_axis(
                gridColor="#e7e7e7", domainColor="#c2c2c2", tickColor="#c2c2c2",
                labelColor="#555555", titleColor="#555555", labelFontSize=12, titleFontSize=12,
                titleFontWeight=600,
            )
            .configure_legend(labelColor="#555555", titleColor="#555555", labelFontSize=12, titleFontSize=12)
            .configure_title(fontSize=16, fontWeight=700, anchor="start", color="#191919",
                             subtitleColor="#555555", subtitleFontSize=12, subtitleFontWeight=400)
        )

    return (dash_style,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Chart 1: Sales vs. target by store
    """)


@app.cell
def _(ABOVE, BELOW, alt, dash_style, stores_df):
    _df = stores_df.assign(
        Status=lambda d: d["Sales % Target"].ge(0).map({True: "Above target", False: "Below target"})
    )
    _order = _df.sort_values("Sales % Target", ascending=False)["Store"].tolist()
    _base = alt.Chart(_df).encode(
        y=alt.Y("Store:N", sort=_order, title=None),
        x=alt.X("Sales % Target:Q", title="Sales vs. target", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[-0.7, 0.3])),
    )
    _bars = _base.mark_bar(cornerRadiusEnd=4).encode(
        color=alt.Color(
            "Status:N",
            scale=alt.Scale(domain=["Above target", "Below target"], range=[ABOVE, BELOW]),
            legend=alt.Legend(title=None, orient="top"),
        ),
        tooltip=[
            alt.Tooltip("Store:N"),
            alt.Tooltip("Sales Actual:Q", title="Sales", format="$,.0f"),
            alt.Tooltip("Sales Var:Q", title="Gap to target", format="$,.0f"),
            alt.Tooltip("Sales % Target:Q", title="Vs. target", format="+.1%"),
            alt.Tooltip("% Success:Q", title="Segment success rate", format=".0%"),
        ],
    )
    _pos_labels = _base.mark_text(align="left", dx=4, fontSize=11, color="#191919").encode(
        text=alt.Text("Sales % Target:Q", format="+.0%")
    ).transform_filter("datum['Sales % Target'] >= 0")
    _neg_labels = _base.mark_text(align="right", dx=-4, fontSize=11, color="#191919").encode(
        text=alt.Text("Sales % Target:Q", format="+.0%")
    ).transform_filter("datum['Sales % Target'] < 0")
    _zero = alt.Chart().mark_rule(color="#888888").encode(x=alt.datum(0))

    store_sales = dash_style(
        alt.layer(_bars, _pos_labels, _neg_labels, _zero, data=_df).properties(
            width=560, height=alt.Step(26),
            title=alt.Title("Sales vs. Target by Store",
                            subtitle="How far each store finished above or below its sales target"),
        )
    )
    store_sales.save("store_sales_vs_target.json")
    store_sales
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Chart 2: Store KPI scorecard (each KPI compared with the district median)
    """)


@app.cell
def _(alt, dash_style, pd, stores_df):
    # KPI name -> (column, how to print the value)
    _kpis = {
        "Sales vs. target": ("Sales % Target", lambda v: f"{v:+.0%}"),
        "Segment success": ("% Success", lambda v: f"{v:.0%}"),
        "Conversion": ("Conversion", lambda v: f"{v:.1f}%"),
        "Avg. dollar sale": ("ADS", lambda v: f"${v:,.0f}"),
        "Units per trans.": ("UPT", lambda v: f"{v:.1f}"),
        "Visit value": ("Visit Value", lambda v: f"${v:,.2f}"),
    }
    _rows = []
    for _name, (_col, _fmt) in _kpis.items():
        _med, _sd = stores_df[_col].median(), stores_df[_col].std()
        for _, _r in stores_df.iterrows():
            _rows.append({
                "Store": _r["Store"],
                "KPI": _name,
                "Value": _fmt(_r[_col]),
                "District median": _fmt(_med),
                # How unusual this store is for this KPI, in standard deviations from the median
                "Score": max(-2.0, min(2.0, (_r[_col] - _med) / _sd)),
            })
    _long = pd.DataFrame(_rows)
    _store_order = stores_df.sort_values("Sales % Target", ascending=False)["Store"].tolist()

    _base = alt.Chart(_long).encode(
        x=alt.X("KPI:N", sort=list(_kpis), title=None, axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False)),
        y=alt.Y("Store:N", sort=_store_order, title=None, axis=alt.Axis(ticks=False, domain=False)),
    )
    _cells = _base.mark_rect(cornerRadius=3, stroke="white", strokeWidth=2).encode(
        color=alt.Color(
            "Score:Q",
            scale=alt.Scale(domain=[-2, 0, 2], range=["#ec4647", "#efefef", "#257de0"]),
            legend=alt.Legend(
                title="Vs. district median", orient="bottom", direction="horizontal", gradientLength=220,
                values=[-2, 0, 2],
                labelExpr="datum.value < 0 ? 'Below' : datum.value > 0 ? 'Above' : 'Median'",
            ),
        ),
        tooltip=["Store:N", "KPI:N", "Value:N", "District median:N"],
    )
    _text = _base.mark_text(fontSize=12, color="#191919").encode(text="Value:N")

    store_scorecard = dash_style(
        (_cells + _text).properties(
            width=alt.Step(108), height=alt.Step(30),
            title=alt.Title("Store KPI Scorecard",
                            subtitle=["Blue = above the store median; red = below. Stores sorted by sales vs. target.",
                                      "Color = difference from median / sample SD, capped at ±2; not target attainment."]),
        )
    )
    store_scorecard.save("store_kpi_scorecard.json")
    store_scorecard
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Chart 3: Leader drill-down (segment success rate, filtered by store and minimum segments)
    """)


@app.cell
def _(ROLE_COLORS, ROLE_ORDER, STORE_LIST, alt, dash_style, district_success, leaders_df):
    _store_pick = alt.param(
        name="store_pick", value=STORE_LIST[0],
        bind=alt.binding_select(options=STORE_LIST, name="Store: "),
    )
    _min_seg = alt.param(
        name="min_seg", value=10,
        bind=alt.binding_range(min=1, max=100, step=1, name="Minimum segments led: "),
    )
    _by_success = alt.EncodingSortField(field="% Success", op="max", order="descending")
    _base = alt.Chart(leaders_df).transform_filter(
        "datum.Store == store_pick && datum['# Seg'] >= min_seg"
    )
    _bars = _base.mark_bar(cornerRadiusEnd=4, height={"band": 0.7}).encode(
        y=alt.Y("Leader:N", sort=_by_success, title=None),
        x=alt.X("% Success:Q", title="Segment success rate", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Role:N", scale=alt.Scale(domain=ROLE_ORDER, range=ROLE_COLORS),
                        legend=alt.Legend(title="Role", orient="top")),
        tooltip=[
            alt.Tooltip("Leader:N"),
            alt.Tooltip("Job Title:N", title="Job title"),
            alt.Tooltip("# Seg:Q", title="Segments led"),
            alt.Tooltip("Success Segments:Q", title="Successful segments"),
            alt.Tooltip("% Success:Q", title="Success rate", format=".0%"),
            alt.Tooltip("Sales Var:Q", title="Gap to target", format="$,.0f"),
            alt.Tooltip("Conversion:Q", title="Conversion (%)", format=".1f"),
            alt.Tooltip("ADS:Q", title="Avg. dollar sale", format="$.2f"),
            alt.Tooltip("UPT:Q", title="Units per trans.", format=".1f"),
        ],
    )
    _labels = _base.mark_text(align="left", dx=4, fontSize=11, color="#191919").encode(
        y=alt.Y("Leader:N", sort=_by_success, title=None),
        x="% Success:Q",
        text=alt.Text("% Success:Q", format=".0%"),
    )
    _avg = alt.Chart().mark_rule(color="#555555", strokeWidth=1.5).encode(x=alt.datum(district_success))
    _avg_label = alt.Chart().mark_text(
        align="left", baseline="top", dx=4, y=0, fontSize=11, color="#555555",
        text=f"District avg. {district_success:.0%}",
    ).encode(x=alt.datum(district_success))

    leader_success = dash_style(
        alt.layer(_bars, _labels, _avg, _avg_label)
        .add_params(_store_pick, _min_seg)
        .properties(
            width=520, height=alt.Step(24),
            title=alt.Title("Leader Segment Success",
                            subtitle="Share of each leader's segments that hit goal. Pick a store below the chart."),
        )
    )
    leader_success.save("leader_success.json")
    leader_success
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Chart 4: Conversion vs. average dollar sale by leader (coaching quadrants)
    """)


@app.cell
def _(MUTED, ROLE_COLORS, ROLE_ORDER, STORE_LIST, alt, dash_style, leaders_df):
    _plot_df = leaders_df[leaders_df["# Seg"] >= 10].copy()
    _conv_med, _ads_med = _plot_df["Conversion"].median(), _plot_df["ADS"].median()
    # Axis ranges (with room for the corner notes)
    _xlo, _xhi = int(_plot_df["Conversion"].min()) - 2, int(_plot_df["Conversion"].max()) + 2
    _ylo, _yhi = int(_plot_df["ADS"].min() // 10 * 10) - 5, int(_plot_df["ADS"].max() // 10 * 10) + 20
    _xmin, _xmax = _xlo + 0.3, _xhi - 0.3
    _ymin, _ymax = _ylo + 2, _yhi - 2
    _xscale = alt.Scale(domain=[_xlo, _xhi], nice=False, zero=False)
    _yscale = alt.Scale(domain=[_ylo, _yhi], nice=False, zero=False)

    _store_hl = alt.param(
        name="store_hl", value=None,
        bind=alt.binding_select(options=[None] + STORE_LIST, labels=["All stores"] + STORE_LIST,
                                name="Highlight store: "),
    )
    _in_focus = "!store_hl || datum.Store == store_hl"

    _points = alt.Chart(_plot_df).mark_point(filled=True, stroke="white", strokeWidth=1).encode(
        x=alt.X("Conversion:Q", title="Conversion rate (%)", scale=_xscale),
        y=alt.Y("ADS:Q", title="Average dollar sale ($)", scale=_yscale),
        size=alt.Size("# Seg:Q", title="Segments led", scale=alt.Scale(range=[40, 500]),
                      legend=alt.Legend(orient="right")),
        color=alt.condition(
            _in_focus,
            alt.Color("Role:N", scale=alt.Scale(domain=ROLE_ORDER, range=ROLE_COLORS),
                      legend=alt.Legend(title="Role", orient="right")),
            alt.value(MUTED),
        ),
        shape=alt.Shape("Role:N", scale=alt.Scale(domain=ROLE_ORDER, range=["circle", "square", "triangle-up"]),
                        legend=None),
        opacity=alt.condition(_in_focus, alt.value(0.9), alt.value(0.35)),
        order=alt.Order("focus:Q"),
        tooltip=[
            alt.Tooltip("Leader:N"), alt.Tooltip("Store:N"), alt.Tooltip("Job Title:N", title="Job title"),
            alt.Tooltip("# Seg:Q", title="Segments led"),
            alt.Tooltip("Conversion:Q", title="Conversion (%)", format=".1f"),
            alt.Tooltip("ADS:Q", title="Avg. dollar sale", format="$.2f"),
            alt.Tooltip("Visit Value:Q", title="Visit value", format="$.2f"),
            alt.Tooltip("% Success:Q", title="Segment success", format=".0%"),
        ],
    ).transform_calculate(focus=f"({_in_focus}) ? 1 : 0")

    _vline = alt.Chart().mark_rule(color="#888888").encode(x=alt.XDatum(_conv_med, type="quantitative", scale=_xscale))
    _hline = alt.Chart().mark_rule(color="#888888").encode(y=alt.YDatum(_ads_med, type="quantitative", scale=_yscale))

    # Quadrant notes, placed in the corners of the plotting area
    _quad = alt.Chart(alt.Data(values=[
        {"x": _xmin, "y": _ymax, "t": "Higher ADS, lower conversion: investigate context", "a": "left"},
        {"x": _xmax, "y": _ymax, "t": "Above both displayed medians", "a": "right"},
        {"x": _xmin, "y": _ymin, "t": "Below both displayed medians: investigate context", "a": "left"},
        {"x": _xmax, "y": _ymin, "t": "Higher conversion, lower ADS: investigate context", "a": "right"},
    ])).encode(x=alt.X("x:Q", scale=_xscale), y=alt.Y("y:Q", scale=_yscale), text="t:N")
    _quad_left = _quad.transform_filter("datum.a == 'left'").mark_text(
        fontSize=11, color="#555555", fontStyle="italic", align="left")
    _quad_right = _quad.transform_filter("datum.a == 'right'").mark_text(
        fontSize=11, color="#555555", fontStyle="italic", align="right")

    conv_ads = dash_style(
        alt.layer(_vline, _hline, _quad_left, _quad_right, _points).add_params(_store_hl).properties(
            width=600, height=380,
            title=alt.Title("Conversion vs. Average Dollar Sale by Leader",
                            subtitle=f"{len(_plot_df)} leader/store records with 10+ segments. Lines = medians among displayed leaders."),
        )
    )
    conv_ads.save("leader_conversion_vs_ads.json")
    conv_ads
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Chart 5: How each role performs (pick a KPI)
    """)


@app.cell
def _(ROLE_COLORS, ROLE_ORDER, alt, dash_style, leaders_df):
    _kpi_cols = ["% Success", "Conversion", "ADS", "UPT", "Visit Value"]
    _kpi_names = ["Segment success rate (%)", "Conversion rate (%)", "Average dollar sale ($)",
                  "Units per transaction", "Visit value ($)"]
    _df = leaders_df[leaders_df["# Seg"] >= 10][["Leader", "Store", "Role", "Job Title", "# Seg"] + _kpi_cols]
    _df = _df.copy()
    # Success is a fraction in the workbook; conversion already uses percentage points.
    _df["% Success"] = _df["% Success"] * 100
    _df = _df.rename(columns=dict(zip(_kpi_cols, _kpi_names)))
    _counts = _df.groupby("Role").size()
    _sample_note = "; ".join(f"{role}: n={_counts.get(role, 0)}" for role in ROLE_ORDER)

    _kpi_pick = alt.param(
        name="kpi_pick", value=_kpi_names[0],
        bind=alt.binding_select(options=_kpi_names, name="KPI: "),
    )
    _base = alt.Chart(_df).transform_fold(_kpi_names, as_=["KPI", "Value"]).transform_filter(
        "datum.KPI == kpi_pick"
    )
    _value_format = (
        "indexof(datum.KPI, '(%)') >= 0 ? format(datum.Value, '.1f') + '%' : "
        "indexof(datum.KPI, '($)') >= 0 ? format(datum.Value, '$,.2f') : "
        "format(datum.Value, '.2f')"
    )
    _axis_format = (
        "indexof(kpi_pick, '(%)') >= 0 ? format(datum.value, '.0f') + '%' : "
        "indexof(kpi_pick, '($)') >= 0 ? format(datum.value, '$,.0f') : "
        "format(datum.value, '.1f')"
    )
    _dots = _base.transform_calculate(DisplayValue=_value_format).mark_circle(size=70, opacity=0.75, stroke="white", strokeWidth=1).encode(
        x=alt.X("Value:Q", title="Selected KPI (units in menu)", axis=alt.Axis(labelExpr=_axis_format), scale=alt.Scale(zero=False)),
        y=alt.Y("Role:N", sort=ROLE_ORDER, title=None),
        yOffset=alt.YOffset("jitter:Q", scale=alt.Scale(domain=[-0.5, 1.5])),
        color=alt.Color("Role:N", scale=alt.Scale(domain=ROLE_ORDER, range=ROLE_COLORS), legend=None),
        tooltip=[
            alt.Tooltip("Leader:N"), alt.Tooltip("Store:N"), alt.Tooltip("Job Title:N", title="Job title"),
            alt.Tooltip("# Seg:Q", title="Segments led"),
            alt.Tooltip("KPI:N"), alt.Tooltip("DisplayValue:N", title="Value"),
        ],
    ).transform_calculate(jitter="random()")
    _median = _base.transform_aggregate(Value="median(Value)", groupby=["Role", "KPI"]).transform_calculate(DisplayValue=_value_format).mark_tick(color="#191919", thickness=3, size=34).encode(
        x="Value:Q",
        y=alt.Y("Role:N", sort=ROLE_ORDER),
        tooltip=[alt.Tooltip("Role:N"), alt.Tooltip("DisplayValue:N", title="Median")],
    )

    role_compare = dash_style(
        alt.layer(_dots, _median).add_params(_kpi_pick).properties(
            width=560, height=alt.Step(80),
            title=alt.Title("KPIs by Role",
                            subtitle=["Each dot is one leader/store record with 10+ segments. Black tick = role median.",
                                      _sample_note,
                                      f"Showing {len(_df)} of {len(leaders_df)} named leader/store records."]),
        )
    )
    role_compare.save("role_kpi_comparison.json")
    role_compare
    return


if __name__ == "__main__":
    app.run()
