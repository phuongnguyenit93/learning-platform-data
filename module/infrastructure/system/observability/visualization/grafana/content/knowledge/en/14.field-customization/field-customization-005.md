# Mapping Single Values, Ranges, and Special Values

A Grafana panel shows **1**, another shows **0.035**, and a table contains blank cells. Without clear semantics, viewers can hardly tell that **1** means a successful scrape, **0.035** means a **3.5%** error ratio, and a blank cell means **unobserved** data rather than zero. **Value mappings** in Grafana convert queried values into **readable labels and colors**, such as **1 → Scrape OK**, **0 → Scrape Fail**, **0.01–0.05 → Monitor**, or **Null → No data yet**.

This lesson belongs to the **Field Customization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible backends; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. Here, the focus is **mapping single values, ranges, and special values** so readers understand signals quickly without being misled by labels and colors.

> **Foundational Principle:** Value mapping primarily **changes how Grafana presents values**, not raw data in Prometheus, Loki, Tempo, or SQL. Mapping **0 to "OK"** does not prove the system is healthy; mapping **Null to "Offline"** does not prove a service is down. Before using a status label, verify **metric meaning, unit, timestamp, and data quality**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish among **Value mappings**, **Thresholds**, **Standard options/Units**, **Field overrides**, and **Transformations**.
2. Create mappings for **a specific value (Value)**, **a numeric interval (Range)**, and **special values (Special)** in Grafana.
3. Choose proper mappings for **0/1**, **HTTP status codes**, **error ratios**, **booleans**, **null**, **NaN**, and missing results.
4. Understand **Regex mapping** as an addition for text fields when supported by the version, without confusing it with Range.
5. Apply mappings to **Stat, Table, State timeline, Status history, Gauge, Bar gauge**, or compatible visualizations without assuming every panel uses mapping colors identically.
6. Target **specific fields** across multi-query or multi-series results using **Field overrides**, avoiding applying mappings across incompatible units.
7. Inspect raw records via **Inspect → Data/JSON, Explore, or Query inspector** before and after customization.
8. Represent **No data, null, NaN, and 0** honestly and avoid using display colors as substitutes for alert rules or access controls.

## 2. What Are Value Mappings and Where Do They Operate?

### 2.1. Flow from Data to Displayed Labels

~~~mermaid
flowchart TD
    Q["Query<br/>Prometheus / Loki / SQL / other sources"] --> F["Data frames<br/>field: name, type, labels, values"]
    F --> T["Transformations if any"]
    T --> C["Field configuration<br/>unit, decimals, overrides"]
    C --> M["Value mappings<br/>Value / Range / Special / Regex"]
    M --> V["Visualization<br/>Stat, Table, Gauge, State timeline..."]
    V --> O["Viewer sees<br/>meaningful status labels and colors"]
~~~

The diagram shows **logical layers**. Exact execution order, coloring support, and text rendering vary by visualization type and Grafana version. Crucially, mappings evaluate **field values after the query and relevant transformations finish**.

### 2.2. Example: One Value, Two Presentations

Suppose Prometheus returns:

~~~text
Field name: up
Labels: job="checkout", instance="checkout-1"
Value: 1
~~~

Without **mappings**, Stat displays **1**. With Value mapping **1 → Scrape OK**, Stat displays **Scrape OK** in green if color and visualization options are configured to show that color.

**The underlying value remains 1.** Mappings do not update Prometheus, generate new exporter samples, or change alert rule expressions.

### 2.3. Common Mapping Types

| Mapping Type | Match Criterion | Example | Key Consideration |
|---|---|---|---|
| **Value** | Exact value | **1 → Scrape OK**; **0 → Scrape Fail** | Data type, real values, floating-point precision |
| **Range** | Numeric value inside interval | **0.01–0.05 → Monitor** | Units, interval bounds, overlaps |
| **Special** | Special values supported by Grafana | **Null → No samples**, **NaN → Invalid** | Query-level No data differs from a single null cell |
| **Regex** (supplemental) | Text matching regular expression | **^5..$ → Server error** for text codes | Fits strings; verify pattern and precedence |

Exact menu names and options vary by Grafana version; not every visualization renders colors and labels the same way. This lesson centers on **Value, Range, and Special**; Regex is included so learners know when Value/Range are insufficient.

## 3. Value Mapping vs. Thresholds and Transformations

This distinction is the most common source of confusion in Stat and Table panels.

| Component | Primary Role | Modifies Original Query Values? | Example |
|---|---|---|---|
| **Value mapping** | Selects text and optionally color for values/groups | **No** | **1 → Scrape OK** |
| **Thresholds** | Defines severity breakpoints and colors for a field | **No** | Error ratio ≥5% colored red |
| **Standard options → Unit** | Selects unit formatting and display scale | **No** | **0.035 → 3.5%** with Percent 0–1 |
| **Decimals / Display name** | Controls rounding or displayed field name | **No** | **0.8236 s → 824 ms** with matching unit |
| **Field override** | Applies custom config to fields matched by name/regex/condition | **No** for display settings | Map only field **up** to OK/Fail |
| **Transformation** | Alters structure/results of panel data frames | **Can** alter data passed to visualization | Reduce Last, Join by field, Add field from calculation |
| **Backend query** | Filters, computes, aggregates at data source | Alters returned results | PromQL computing error ratio |
| **Alert rule** | Evaluates condition on schedule and fires alerts | Independent of panel color mappings | Error ratio > 0.05 for 5 minutes |

### 3.1. Color Thresholds vs. Range Mappings Look Similar

You can color values ≥ **5%** red using **Thresholds**, or build a **Range mapping** returning **"High errors"** and red for that error ratio span.

Differences:

- **Thresholds** define color/severity levels tied to a field and, depending on visualization, may render as threshold lines or bands on charts.
- **Value mappings** also replace **displayed text**, e.g., **"Watch"**, **"High errors"**, **"Insufficient data"**.
- Both can coexist, though final color depends on **color mode**, visualization, mappings, and overrides. Avoid conflicting color conventions.
- **Neither triggers Alert Firing.** Alerting requires a rule with its own query, condition, evaluation interval, No Data/Error state handling, and notification policy.

### 3.2. Mapping Is Not Numeric Conversion

Suppose Prometheus returns **0.07** (7% error ratio). Value mapping **0.07 → "7%"** is a static label for one exact number; **0.06** or **0.071** will not convert to 6% or 7.1%. To display percentages properly, choose **Unit: Percent (0.0–1.0)** instead of declaring hundreds of Value mappings.

To calculate **errors / requests**, divide explicitly in PromQL or a documented transformation. Mappings do not perform division.

## 4. Mapping a Specific Value (Value)

### 4.1. When to Use Value?

Value mappings fit **discrete codes with well-defined meanings**, such as:

- **1 / 0** scrape status.
- **200 / 404 / 500** HTTP status codes.
- **0 / 1 / 2** custom application states.
- **true / false** when backend provides booleans and your version supports matching them.

They do not fit continuous quantities with thousands of possible values, like latency 12.342 ms or CPU 37.128%.

### 4.2. Prometheus Example: `up = 1` or `0`

Query:

~~~promql
up{job="checkout"}
~~~

Prometheus typically returns one series per target/instance:

- **up=1**: most recent scrape succeeded.
- **up=0**: most recent scrape failed for the monitored target.
- **No data**: series may be absent, selector unmatched, or source missing data; never assume it equals 0.

Create two mappings:

| Input Value | Display Text | Suggested Color | Accurate Interpretation |
|---|---|---|---|
| **1** | **Scrape OK** | Green | Prometheus scraped target successfully |
| **0** | **Scrape Fail** | Red | Prometheus failed to scrape target |

**Do not label 1 as "Service Healthy"** from `up` alone: an exporter may scrape cleanly while the app returns HTTP 500 or extreme latency.

If the query returns **multiple instances**, display the instance label or filter to a specific target. Applying **1 → Scrape OK** to an aggregated **sum(up)** is wrong: with 10 targets, the sum may be 9, not a binary status code.

### 4.3. SQL Example: Application Status Codes

Suppose an SQL data source returns:

| service | state_code |
|---|---:|
| checkout | 0 |
| inventory | 1 |
| payment | 2 |

The application defines a contract:

~~~text
0 = Ready
1 = Degraded
2 = Stopped
~~~

In a suitable Table or State timeline, configure Value mappings on **state_code**:

| Value | Text | Color |
|---|---|---|
| **0** | Ready | Green |
| **1** | Degraded | Yellow |
| **2** | Stopped | Red |

**This convention is not universal.** Another application might define **0 = Failed**. Never copy mappings without reading the application's data contract; mappings are simply a **display dictionary** for source codes.

### 4.4. Numeric vs. String Data Can Differ

Suppose HTTP status comes back as **number 500** in one table, but **string "500"** in another. Value/Regex rules and matching behavior depend on field type, plugin, and version.

Inspect whether the actual field is **number** or **string** rather than assuming from text rendering. If type conversion or normalization is needed, perform it intentionally in the query/transformations and re-test mappings.

### 4.5. Why Should Continuous Floats Not Use Arbitrary Value Matches?

Suppose an error ratio actually returns **0.0499997**, not exactly **0.05**. A Value mapping for **0.05** will miss it. Conversely, UI rounding to **5.0%** does not turn the raw value into exact **0.05**.

**Recommendation:** Use **Range mappings** or Thresholds for continuous quantities; reserve Value mappings for discrete codes or meaningful exact constants.

## 5. Mapping Numeric Intervals (Range)

### 5.1. Range Answers "Which Level Does the Value Fall Into?"

Range mappings attach labels/colors to a **numeric interval** rather than one exact value.

Suppose checkout's HTTP 5xx error ratio is computed on a **0–1** scale:

~~~promql
sum(
  rate(http_requests_total{
    env="prod", service="checkout", status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    env="prod", service="checkout"
  }[5m])
)
~~~

When numerator and denominator have valid data and positive denominator, `0.02` corresponds to **2%**. This is a ratio; select **Unit: Percent (0.0–1.0)** for clear reading.

Illustrative level set:

| Raw Error Ratio | Display Label | Suggested Color | Meaning |
|---|---|---|---|
| From **0** to below **0.01** | Normal | Green | Under 1% |
| From **0.01** to below **0.05** | Monitor | Yellow | 1% to under 5% |
| From **0.05** to **1** | High errors | Red | 5% and above |

**These breakpoints are for practice only**, not universal service SLOs. Define business requirements, sensitivity, and traffic volume before production use.

### 5.2. Checking Endpoints and Overlaps

Range mapping UIs typically ask for start/end bounds. **Endpoint inclusivity** and precedence on overlapping ranges vary across versions and field types. Never assume "0.05 definitely falls into the second tier" if two tiers share the boundary 0.05.

**Safe practices:**

1. Construct intervals so logic is unambiguous.
2. Avoid **overlaps** whenever possible.
3. Test values right near boundaries such as **0.0099**, **0.0100**, **0.0499**, **0.0500**.
4. Use **Inspect Data** to verify raw values (avoid confusing with rounded display numbers).
5. If a contract requires strict **<** and **>=** semantics, consider computing discrete status codes in the backend/query or verified transformation and using Value mappings instead of relying on implicit coloring boundaries.
6. Document the calculation window, e.g., **5m error ratio**.

### 5.3. Another Example: p95 Latency

If checkout's histogram metric is in **seconds**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod", service="checkout"
    }[5m])
  )
)
~~~

Learning intervals:

| p95 Value (seconds) | Label | Color |
|---|---|---|
| Under **0.3 s** | Fast | Green |
| **0.3–0.8 s** | Watch | Yellow |
| From **0.8 s** | Slow | Red |

Do not type **800** into thresholds or Range bounds if raw data is seconds and you mean **800 ms**. Even if Grafana displays milliseconds, **raw values remain in seconds**; verify units and bounds before configuring.

Also never treat p95 as representative of all requests: a high p95 describes a quantile of observed samples in the window, not that every request is slow.

### 5.4. Range Mapping Is Not a Histogram

A Range mapping "0–1% / 1–5% / >5%" only **recolors/relabels one error ratio value**. It **does not count** how many requests fell into latency or error intervals.

For **value distributions**, use a Histogram/Heatmap or query bucket counts. To **alert when error ratio exceeds 5% for 5 minutes**, use an alert rule instead of merely coloring a Stat red.

## 6. Mapping Special Values (Special)

Special values demand care because they often denote **missing or invalid**, not normal measurements.

### 6.1. Common Cases

Depending on Grafana version, Special mappings may support **Null**, **NaN (Not a Number)**, **True**, **False**, **Empty**, or combined groups. Exact options appear in the **Special value** dropdown of your version.

| Input Data | Common Data Meaning | Suggested Display Label |
|---|---|---|
| **Null** | Field/row exists, value is missing | No samples |
| **NaN** | Numeric result is not a finite valid number | Invalid value |
| **Empty string** | Text field contains empty text | Undeclared |
| **True** | Boolean true | Enabled |
| **False** | Boolean false | Disabled |

**Do not coerce all Special values to "Down".** Their causes vary greatly: Null can come from empty query intervals, NaN from an undefined calculation, and false can be the healthy state of an intentionally disabled flag.

### 6.2. Null Differs from Query-Wide No Data

Two situations:

**A — Row exists, one cell is null:**

| time | service | error_ratio |
|---|---|---:|
| 10:00 | checkout | 0.02 |
| 10:01 | checkout | null |
| 10:02 | checkout | 0.03 |

Special mapping **Null → No samples** can render in the 10:01 cell if supported by the visualization.

**B — Query returns no rows, no series/frame:**

~~~text
Query result: empty / No data
~~~

When no field/value exists to map, a **Null** Special mapping typically **cannot synthesize a "No samples" cell or series**. The panel displays **No data** per visualization behavior; inspect data source, query, and panel empty-result handling separately.

### 6.3. Null, 0, and Stale Are Three Distinct Cases

Example status panel using Prometheus **up**:

- **0**: a sample confirming scrape failed for a monitored target.
- **1**: a sample confirming scrape succeeded.
- **Null/No data**: data missing at a slot or empty query, possibly from lost metric/target, wrong selector, or pipeline failure.
- **Stale value:** Stat using **Last not null** may keep showing the prior 1 when no new samples arrive, depending on query/range and visualization behavior.

**A stale 1 does not turn into null just because you added a Null Special mapping.** If freshness monitoring is required, add **sample presence/freshness** logic in the query/backend or a collection-health panel.

### 6.4. NaN Is Not Always Displayed Identically

**NaN** is a numeric state that can arise from undefined calculations or anomalous inputs. For error ratio:

~~~text
error_ratio = errors_per_second / requests_per_second
~~~

If the denominator is invalid or zero, results might be **NaN, +Inf, -Inf, missing series**, or another form depending on calculation and data source. Never assume every division by 0 returns a NaN recognized by Grafana Special mapping.

Inspect real outputs in Query inspector/Inspect Data. To distinguish **"no requests so ratio is undefined"**, design queries and labels around semantics rather than blindly mapping **NaN → 0%**.

### 6.5. Booleans Are Not Automatically 0/1

A **boolean** field with **true/false** differs from a **number** field with **1/0**, even though both sometimes encode status.

- Data returns true/false: check Special mapping or your version's boolean mapping support.
- Data returns 1/0: use Value mapping 1/0.
- Data returns strings "true"/"false": may need Value or Regex mapping on **string**.

Before writing mappings, verify the actual **field type**; never infer type from printed text.

## 7. Regex Mapping: Supplement for String Data

Some Grafana versions provide **Regex** as a Value mapping type for **string fields**. It helps group multiple strings sharing a pattern, such as text error codes.

Suppose SQL/Table returns:

~~~text
"HTTP 200"
"HTTP 201"
"HTTP 404"
"HTTP 502"
"HTTP 503"
~~~

An illustrative pattern over normalized strings:

~~~regex
^HTTP 5[0-9][0-9]$
~~~

This maps matching values to **Server error**. For numeric **status=500**, use appropriate numeric/range mappings or conversions—do not assume regex matches directly against numbers.

**Caution:** Regex mapping does not replace a **WHERE status >= 500** SQL clause or **LogQL filter**. It only formats **already retrieved** results. Never use regex mappings to protect sensitive data or reduce backend query load.

## 8. Field Overrides: Applying Mappings Only to the Right Fields

A Table panel can contain columns with different meanings:

| service | error_ratio | p95_seconds | scrape_up |
|---|---:|---:|---:|
| checkout | 0.035 | 0.82 | 1 |
| payment | 0.002 | 0.18 | 0 |
| inventory | null | 0.30 | 1 |

Applying a **Range mapping 0–0.05 → Normal** to all numeric fields can accidentally turn **p95=0.035 seconds** into **Normal** even though that mapping was meant for error_ratio.

### 8.1. Design Rules

- **error_ratio**: Unit Percent (0.0–1.0); Range mapping by error ratio; Special Null = Insufficient data.
- **p95_seconds**: Unit seconds; **separate** Range mapping by latency.
- **scrape_up**: Value mapping **1/0**; Special/No data handled separately.
- **service**: leave as string, or group names only with a real reason.

**Field overrides** select a field by name or matcher to apply custom mappings. Menu names may appear as **Overrides → Add field override → Fields with name** or equivalent.

### 8.2. Procedure

1. Open **Edit panel**.
2. Choose **Table** or **Stat** as appropriate.
3. Verify columns and field types in **Inspect → Data**.
4. Open **Overrides**, click **Add field override**.
5. Pick a matcher for **error_ratio** (exact name).
6. Add **Unit** and **Value mappings** specific to error_ratio.
7. Repeat for **p95_seconds** and **scrape_up** with separate mappings.
8. Preview each column; if transformations renamed fields, update matchers.
9. Avoid broad matchers when multiple fields share the name **Value** across different labels/queries.

### 8.3. Multiple Series Sharing the Same Field Name

Prometheus may return multiple series all named **Value**, distinguished only by **service** or **instance** labels. Overriding by generic name **Value** applies to all of them. To separate them, look at **Fields returned by query** matchers, label-enriched series names, or stable field names via supported transformations.

Never rely on **field order** in critical configurations: a new query or service can reorder series while the panel still looks plausible.

## 9. Step-by-Step Guide in Grafana

Button names vary by version, but the core flow is **query → select field → add mapping → preview → save dashboard**.

### Step 1 — Select a Field with Real Data

1. Go to your practice dashboard, open a panel or click **Add visualization**.
2. Select an authorized data source, e.g., **Prometheus**.
3. Run an appropriate query and inspect data:
   - **up{job="checkout"}** for 0/1 scrape codes.
   - The error ratio query from Section 5 for 0–1 continuous numbers.
   - An SQL table with nullable/boolean fields if an SQL datasource is available in the lab.
4. Choose **Stat**, **Gauge**, or **Table** as suitable.
5. Open **Inspect → Data/JSON** to check field names/types and nulls.

### Step 2 — Create a Value Mapping

1. In the panel editor, find **Field options → Value mappings** (or equivalent location).
2. Click **Add value mapping**.
3. Choose type **Value**.
4. Enter value **1**, text **Scrape OK**, color green.
5. Add value **0**, text **Scrape Fail**, color red.
6. If the panel has other fields with different meanings, move the mapping into an **Override for field up** instead of global defaults.
7. Check the preview with real data.

**Semantic check:** If the query is **sum(up)**, results may be 7 or 10 rather than 0/1. Do not apply a 0/1 up mapping to a count of healthy targets.

### Step 3 — Create a Range Mapping

1. Select field **error_ratio** (exact field/query).
2. Set **Unit: Percent (0.0–1.0)** if backend returns raw 0–1 ratios.
3. Add **Range** for low interval, label **Normal**, green.
4. Add medium interval, label **Monitor**, yellow.
5. Add high interval, label **High errors**, red.
6. Test values like **0.005**, **0.025**, **0.07** and boundary points **0.01/0.05**.
7. If the UI cannot express exact strict inequality rules needed, compute discrete status levels in the query and switch to Value mappings.

### Step 4 — Create a Special Mapping

1. Select a field that can be missing or invalid.
2. Add a **Special** mapping.
3. Pick **Null** or whichever special case the UI supports.
4. Set text **No samples**; choose a neutral or clearly distinct color from Healthy/Down.
5. If **NaN** can occur, add a dedicated label like **Invalid value**.
6. If boolean true/false exists, add corresponding mappings where field type and UI support it.
7. Test with **a row containing real null**, not solely an empty query returning zero rows.

### Step 5 — Adjust Display and Test

1. In **Stat**, pick a compatible **Color mode** (e.g., Value/Background if available) and test.
2. In **Table**, consider **Cell display mode** like Colored text/Colored background if supported.
3. In **State timeline/Status history**, verify state segments and mappings render as intended.
4. In **Time series**, do not assume Value mappings turn entire plotted lines into labeled segments; time series rendering prioritizes numeric values/thresholds. Verify your specific visualization.
5. Test **No data**, query errors, and values outside all Ranges.
6. Click **Apply** and then **Save dashboard**.
7. Reopen the dashboard, vary time ranges/variables, and confirm mappings/overrides persist.

**Apply does not mean Save.** To persist across reloads, save the dashboard per your permissions.

## 10. Practice with Verifiable SQL Data

If your lab has a PostgreSQL data source, you can construct a **read-only virtual table** via `SELECT` without writing to the database. This is an optional experiment if your environment only has Prometheus.

### 10.1. Illustrative Query with Status Codes, Ratios, and Special Values

~~~sql
SELECT *
FROM (
  VALUES
    ('checkout',  1, 0.032::double precision, 0.72::double precision, TRUE),
    ('inventory', 0, 0.081::double precision, 1.20::double precision, FALSE),
    ('payment',   1, NULL::double precision, 0.27::double precision, TRUE),
    ('search',    1, 'NaN'::double precision, 0.54::double precision, TRUE)
) AS sample(service, scrape_up, error_ratio, p95_seconds, feature_enabled);
~~~

This is **illustrative PostgreSQL SQL**, not universal across all SQL data sources. Field **scrape_up** is synthetic here; we use it only to practice 1/0 code mappings, **without claiming Prometheus is scraping those services**.

When run with **Format as Table**, logical expected output:

| service | scrape_up | error_ratio | p95_seconds | feature_enabled |
|---|---:|---:|---:|---|
| checkout | 1 | 0.032 | 0.72 | true |
| inventory | 0 | 0.081 | 1.20 | false |
| payment | 1 | null | 0.27 | true |
| search | 1 | NaN | 0.54 | true |

**Note:** How **NaN** is represented/normalized varies across PostgreSQL drivers, plugins, and Grafana versions; Inspect whether it stays NaN, converts to null, or changes representation before testing mappings.

### 10.2. Recommended Mapping Set per Column

| Field | Mapping | Input | Display Text |
|---|---|---|---|
| scrape_up | Value | 1 | Scrape OK |
| scrape_up | Value | 0 | Scrape Fail |
| error_ratio | Range | 0–0.01 | Normal |
| error_ratio | Range | 0.01–0.05 | Monitor |
| error_ratio | Range | 0.05–1 | High errors |
| error_ratio | Special | Null | No ratio |
| error_ratio | Special | NaN, if supported | Invalid ratio |
| feature_enabled | Special/boolean mapping | True | Enabled |
| feature_enabled | Special/boolean mapping | False | Disabled |

**Apply mappings only to their exact fields.** Never apply error_ratio intervals to p95_seconds. For range boundaries that may overlap depending on UI settings, inspect and adjust carefully per Section 5.2.

### 10.3. Three Verification Checks

**Check A — Discrete Values:**

- Checkout **scrape_up=1** should display **Scrape OK**.
- Inventory **scrape_up=0** should display **Scrape Fail**.

**Check B — Value Ranges:**

- Checkout **0.032 = 3.2%** should display **Monitor**.
- Inventory **0.081 = 8.1%** should display **High errors**.

**Check C — Special Values:**

- Payment has **error_ratio=null** and should display the Null label where supported.
- Search has **NaN**; if the plugin does not map Special NaN, record the actual observed behavior instead of falsely marking the lab broken.

### 10.4. What If PostgreSQL Is Unavailable?

Use **Prometheus `vector`** to practice Value/Range on constant values, e.g.:

~~~promql
vector(1)
~~~

~~~promql
vector(0)
~~~

~~~promql
vector(0.035)
~~~

These are PromQL expressions using **constants** to test the UI, not real service metrics. Run one query at a time to observe labels/Ranges. For Special Null, you need a source returning **real null rows**, or simulate it with the table in Section 6; **an empty vector returning no series** does not create a null cell.

## 11. Value Mappings in Specialized Visualizations

### 11.1. Stat and Gauge

**Stat** suits single KPIs or summary states (Last/Last not null/Max...). Value mappings convert numeric codes into meaningful labels.

**Gauge/Bar gauge** normally depicts a numeric value on a scale; mappings can adjust labels/colors depending on settings. If displaying a Range label for a ratio instead of the number, keep a way to view raw values during investigations. For continuous metrics, thresholds and units are typically just as important as mappings.

**Watch out for Last not null:** When a query loses recent samples, the reducer can retain an older value from the time window. Mapping still shows **Scrape OK** from the stale 1, with no automatic "stale sample" warning unless freshness checks are built.

### 11.2. Table

In multi-column, multi-row Tables, Value mappings are very useful for:

- Status codes.
- Tiered error ratios.
- Boolean flags.
- Null or invalid data.

Use **Field overrides** to isolate mappings per column, and check **Cell display mode** so colors appear. Relying on color alone excludes color-blind viewers and grayscale prints; always include meaningful text.

### 11.3. State Timeline and Status History

Time-based status visualizations can use mappings to convert:

~~~text
0 -> Ready
1 -> Degraded
2 -> Down
~~~

However, verify:

- Input field carries **status values at each timestamp**, not a total.
- How intervals between timestamps are connected or held.
- Whether missing intervals/Null render as **Unknown** or carry forward the previous state.
- Whether 0/1/2 matches the source's true status contract.

**Do not use Value mappings to invent state intervals from a raw continuous metric** without clear state conversion rules. To derive status from error ratio, define conditions clearly and verify before coloring.

### 11.4. Canvas

A metric-bound Canvas element can use mappings to display **Scrape OK/Fail** or **Monitor** if the element and version support field options/value mappings. Do not assume every shape dynamically recolors merely by adding mappings; verify the specific element type.

Like other panels, mappings neither infer topology nor define health; they only format the selected value.

### 11.5. Time Series

Time series prioritizes numeric values on a time axis. Even when a field has Value mappings, **whether mapped labels/colors appear on lines, tooltips, or legends** depends on the visualization. To color levels on Time series curves, explore **Thresholds**, field colors, and supported options; for discrete states over time, **State timeline/Status history** is usually more suitable.

## 12. Combining Prometheus, Loki, and Tempo Without Confusing Semantics

### 12.1. Prometheus: Expressing Codes and Ratios

- **up**: 0/1 target scrape codes.
- **Error ratio**: continuous 0–1 number, fitting Range/thresholds when request volume exists.
- **p95 latency**: continuous seconds, mapped by latency bands if desired.
- **Raw counter**: never map cumulative totals directly as "request rate" without applying **rate/increase** properly.

In **Mixed** panels, each query can return distinct data frames; bind mappings to the exact field/label.

### 12.2. Loki: Log Level Is String, Log Count Is Number

Log query:

~~~logql
{service="checkout"} | json
~~~

If logs have **level="error"**, a log table can apply Value/Regex mappings on **level** to show red **Error**, yellow **Warning**. However, Logs visualization mapping support differs from Table. To reliably color-map columns, use a **Table** with parsed level fields after checking the schema.

With a LogQL metric query:

~~~logql
sum(
  rate({service="checkout"} | json | level="error" [5m])
)
~~~

The result is in **log lines/second**, a numeric series. A Range mapping on rate can say **Low / High error logs**, yet cannot claim **HTTP 5xx ratio**; one request can emit multiple logs and errors can occur without logging.

### 12.3. Tempo: Trace Status Is Not Service Availability

A trace span can carry a **status/error flag**; if projected into a Table field, it can use code/boolean mappings. However:

- One trace contains many spans and relationships, not just a single status code.
- Sampling/retention can prevent returned traces from representing all traffic.
- Finding no traces does not mean the service is healthy.
- A **trace-specific status** does not equal overall service availability.

Use **Tempo trace view** to inspect execution paths and span durations; use defined metrics/SLIs for service health status.

## 13. Missing Data and Dangerous Operational Mistakes

### 13.1. Four Cases to Separate

| Situation | Example | Must Not Be Labeled | What to Do |
|---|---|---|---|
| **Real 0 value** | up=0 | "No data" | Map accurately to Scrape Fail |
| **Null** | error_ratio=null in a row | "No errors" | Map to No data yet and inspect cause |
| **Query No data** | No matching `up` series | "Scrape OK" | Check selector, target discovery, retention |
| **NaN** | Undefined division | "0% errors" | Check denominator and formula |
| **Stale value** | Last not null from 20m ago | "Healthy" without verified freshness | Check latest timestamp / sample presence |

This distinction affects on-call decisions, because a green panel built on stale data is more dangerous than one showing "Unknown".

### 13.2. Mappings Do Not Fix Lost Data

A Special Null mapping makes missing cells obvious, yet **does not make Prometheus scrape again**, fix Loki queries, or recover Tempo traces. When queries return no series, investigate at the source.

To monitor metric presence, consider an auxiliary check query like:

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

This counts **present `up` samples in the window** for each existing series. It **does not inventory missing targets** unless expected targets are known. Never treat a positive sample count as proof that all targets are healthy.

### 13.3. Green Is Not Proof That "The System Is Healthy"

If an error ratio is **0** because zero requests arrived in the window, mapping "0 → Healthy" lacks context. Alongside error ratios, display **traffic/request volume**; handle zero denominators and missing data separately.

Combine **semantically valid metrics**, **freshness**, **observation counts**, and **service/dependency context** before interpreting color.

## 14. Handling Overlaps and Mapping Order

A field can satisfy multiple conditions if configured carelessly:

- Value mapping **0 → No errors**.
- Range mapping **0–0.01 → Normal**.
- Special mapping **False → Off** if the field happens to be boolean.
- Regex mapping on matching strings.

**Do not assume a universal "first/last mapping wins" rule across all versions.** Avoid ambiguity in overlapping mappings by:

1. Verifying **data type** (number/string/boolean).
2. Picking **one primary rule type**: Value for discrete codes, Range for continuous numbers, Special for special values.
3. Not placing an exact Value inside a Range without a clear reason and direct testing.
4. Avoiding conflicting shared Range endpoints without testing.
5. Testing boundary values in preview/test queries.
6. Reviewing **Value mappings** and **Overrides** after transformations alter fields/types.
7. Documenting label/color meanings in panel descriptions or runbooks.

**If strict, unambiguous business priority is required**, the durable approach is computing **a single discrete status code** in the query/backend per documented rules, then applying a simple Value mapping to that code.

## 15. Interactivity, Data Links, and Accessibility

### 15.1. Preserve Traceability to Raw Values

When a Stat shows **High errors** instead of **7.3%**, on-call may still need the exact figure to decide. Provide:

- Tooltips, panel descriptions, or data links to detailed Time series.
- Units, metric windows, and labels in titles/descriptions.
- **Inspect → Data** for raw values.
- Request volume context when showing ratios.

Never replace all metrics with generic **OK/Fail** labels when operators need magnitude and trends.

### 15.2. Links Should Use Raw Values or Field Context

Some Grafana data links expose context variables like raw values and display text, or labels/field names depending on version. When linking to Explore, dashboards, or runbooks, verify **actual variables used in the URL**: passing mapped text **"High errors"** into a parameter expecting `0.073` breaks the target query.

**Never embed secrets** into URLs or mapping text; viewers can read labels and links. Use data source permissions and proper access control.

### 15.3. Do Not Rely Exclusively on Color

Someone with red/green color blindness or viewing a grayscale printout must still read the status:

- Attach **meaningful labels** (Scrape Fail, No data).
- Include concise **legends/descriptions** for thresholds.
- Avoid distinguishing critical levels using two very similar shades.
- Do not map "0" to a cryptic label assuming color does all the work.
- In Tables, combine text mappings with cell colors so text stands on its own.

## 16. Performance, Permissions, and Provisioning

### 16.1. Value Mappings Are Not Query Optimizations

If a query returns 20,000 series and mappings collapse them to "Normal", the backend still reads and transfers huge data. Instead:

- Filter by **env/service/region** in Prometheus/Loki/SQL.
- Aggregate in the backend when only one summary number is needed.
- Choose reasonable intervals and time ranges.
- Keep only labels needed for investigation.
- Never try to use mappings as a source data filter.

### 16.2. Mappings Do Not Replace Permissions

A Table can hide or rename a sensitive value via field options/mappings, yet users with broader query permissions can still inspect raw values via Explore or APIs. Never use mappings to **mask sensitive data** as a security control; enforce RBAC, data source/tenant isolation, and source-level permissions.

### 16.3. Mappings Are Stored in Dashboard Configuration

After **Apply → Save dashboard**, mappings are saved inside panel/field configs (and possibly inside overrides). With provisioning/GitOps:

1. Review together with queries, units, field schemas, and labels.
2. Check compatibility with Grafana version and visualization.
3. Check field names after transformations or backend changes.
4. Never assume UI edits update the source of truth if dashboards are managed as code.
5. Document status code or SLO definitions in shared docs so dashboards do not invent conflicting conventions.
6. Verify in a test environment before production rollout.

## 17. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| `up=1` shows "Unknown" | Mapping 1 fails to match field/type | Inspect Data; pick exact field, Value=1 |
| Panel does not change color even though text mapped | Visualization/color mode ignores mapping colors | Check Stat color mode, Table cell display |
| `0.07` shows `0.07%` | Wrong unit scale | Use Percent (0.0–1.0) for raw 0–1 |
| Error ratio 7% yet rule `>5` does not fire | Rule compares raw `0.07` against `5` | Use condition `>0.05` for raw 0–1 |
| p95 `0.8 s` mapped like `0.8 ms` | Inconsistent units | Check raw seconds and unit |
| Range `0.01–0.05` wrong at `0.05` | Boundary/overlap or rounding | Test boundary values; fix rule |
| Numeric field receives another field's mapping | Overly broad override matcher | Match exact field by name/query |
| Regex fails on `status=500` | Numeric field or unmatched pattern | Check type; use Value/range mapping |
| Null shows no label despite Special mapping | Query returned no rows/series or panel unsupported | Distinguish real Null vs. No data |
| NaN does not render as expected | Backend/plugin converts NaN to null or string | Inspect JSON and field type |
| Boolean `true` misses numeric `1` mapping | Boolean differs from numeric | Use Special `true` or type-appropriate mapping |
| Stat shows Scrape OK while data stopped updating | Last not null keeps old value | Check freshness and time range |
| Table column updates labels while Time series does not | Visualization mapping support differs | Check panel type and mapping usage |
| Mappings vanish after changing transformation | Field name/type changed | Update override/mapping; Inspect |
| Panel is red yet no notification arrives | Value mappings are not alert rules | Check Alerting, conditions, and routing |
| Panel hides original status codes needed for debug | Mapping masks raw numbers in UI | Add tooltips/data links/Inspect |
| Missing and Healthy share the same color | Special mapping picked unclear color | Use Unknown label and distinct color |
| Prod differs from test | Different metric schema, data source, or version | Check provisioning/query/field types |
| Mapping edits not saved | Clicked Apply without Save dashboard | Save, reload, and verify |
| Query pulls massive data | Mappings do not reduce query volume | Filter/aggregate in the backend |

## 18. Incident Scenario: Color Thresholds Mask No Data

Suppose the checkout dashboard has three Stat panels:

| Panel | Raw Value | Mapping | Viewer Sees |
|---|---|---|---|
| Checkout error ratio | 0.072 | Range from 0.05 → High errors | Red, "High errors" |
| Inventory scrape | 1 | Value 1 → Scrape OK | Green, "Scrape OK" |
| Payment error ratio | null | Special Null → No samples | Neutral, "No samples" |

Meanwhile on-call receives reports of **slow payments**. If the designer had changed **Null → Normal**, payment would appear green and misdirect incident triage.

### 18.1. Triage Sequence

1. Open **Inspect → Data** to verify payment genuinely returns null, not 0.
2. Check the payment query, **env/service** labels, request volume denominator, and time range.
3. If the metric is absent, inspect Prometheus scrape status, service discovery, and instrumentation changes.
4. Open **Explore Loki** filtered to payment and timestamps around the error signal; examine log levels, timeouts, and trace IDs.
5. If a trace ID exists, open **Tempo trace view** to inspect dependencies and spans, keeping sampling in mind.
6. Confirm checkout's **7.2% error ratio** is real, not a 0–1 unit mistake.
7. Once telemetry recovers, keep the dashboard distinguishing **measured errors** from **unobservable states**.

### 18.2. What Can Be Concluded?

- Checkout has an error ratio exceeding the illustrative threshold if the query and data are valid.
- Inventory exporter scraped cleanly at the observed sample if `up=1`.
- Payment **lacks a valid sample** in the viewed window.

**Cannot conclude yet:** That payment is completely healthy, completely down, or directly causing checkout's errors. Mappings explain how existing values are interpreted, never replacing evidence from metrics/logs/traces.

## 19. Practice Exercises

### Exercise A — Mapping Discrete Codes

Given codes:

~~~text
service=checkout, status=0
service=inventory, status=1
service=payment, status=2
~~~

The exercise contract defines **0=Ready, 1=Degraded, 2=Stopped**.

1. Create three Value mappings with text and colors.
2. Explain why **0** does not universally mean "Stopped" in every system.
3. If a status field is string `"0"`, what must be verified?
4. Pick Table or State timeline appropriate to the available data.

### Exercise B — Mapping Error Ratios

Query returns raw values:

~~~text
checkout = 0.003
payment  = 0.028
inventory = 0.071
~~~

Convention: under 1% normal; 1% to under 5% monitor; from 5% high errors.

1. Assign labels and colors to the three services.
2. Choose the right Unit for 0–1 raw values.
3. State the raw threshold value for 5%.
4. Test raw **0.05** and explain why Range boundaries must be verified.

**Short Answer:** checkout **0.3% → Normal**; payment **2.8% → Monitor**; inventory **7.1% → High errors**; 5% threshold is raw **0.05**.

### Exercise C — Null vs. No Data

Given Table data:

| time | service | rate |
|---|---|---:|
| 10:00 | checkout | 12 |
| 10:01 | checkout | null |
| 10:02 | checkout | 0 |

1. Map Special Null to **No samples**.
2. At 10:02, should it display 0 or No samples?
3. If the query returns **zero rows**, is Special Null guaranteed to generate a No samples cell?
4. Describe how to check whether the source actually lost data.

**Short Answer:** 10:02 is a **recorded 0**, not null. An empty query is a **No data** scenario requiring separate handling.

### Exercise D — Mappings in a Multi-Field Panel

Given Table:

| service | error_ratio | p95_seconds | up |
|---|---:|---:|---:|
| checkout | 0.08 | 1.2 | 1 |

1. Design a separate Range mapping for `error_ratio`.
2. Design a separate Range mapping for `p95_seconds`.
3. Design a Value mapping for `up`.
4. Explain why Field overrides are needed rather than one global mapping.
5. Describe how to check before/after the panel applies transformations.

## 20. Self-Check Questions

**Question 1.** Does Value mapping **1 → Scrape OK** make Prometheus record more samples or send notifications?

**Question 2.** When should you use **Value** instead of **Range**?

**Question 3.** A raw error ratio **0.075** renders as 7.5%. What raw value should a red Threshold or Range starting at 5% use?

**Question 4.** Does **Special Null** create a new series when PromQL returns complete No data?

**Question 5.** Both **p95_seconds** and **error_ratio** have raw value **0.8**. Should they share a Range mapping 0.5–1 → High errors?

**Question 6.** Is a boolean **false** field guaranteed to match numeric mapping **0**?

**Question 7.** Why can mapping **NaN → 0%** be misleading?

**Question 8.** A Stat panel using **Last not null** shows **Scrape OK** while the backend stopped sending data 10 minutes ago. Do mappings warn about staleness automatically?

**Question 9.** Why is replacing labels via Regex in a Table not equivalent to filtering data in Loki/SQL?

**Question 10.** When you want on-call notified if error ratio stays above 5% for 5 minutes without opening the dashboard, which mechanism is needed?

### Suggested Answers

1. **No.** Mappings only change display; queries and alerting are independent.
2. **Value** for discrete/exact codes; **Range** for continuous quantities or numeric tiers.
3. **0.05** if raw is on the 0–1 scale.
4. **Unlikely, usually no.** Without a field/value there is no null cell to map; handle No data separately.
5. **No.** 0.8 seconds and 80% differ in semantics, scale, and evaluation criteria.
6. **No.** Check field type; boolean false differs from numeric 0.
7. NaN may signal an undefined formula or broken denominator; turning it into 0% implies "zero errors" without basis.
8. **No.** Mappings preserve the label of the chosen value; monitor freshness/sample presence separately.
9. Regex mappings only apply to already queried data; they do not make the backend exclude records upfront.
10. An **Alert rule** with condition, evaluation schedule, pending period, and notification policy/contact point.

## 21. Pre-Save and Handover Checklist

- [ ] I know whether the **raw metric or field** is number, string, or boolean.
- [ ] I distinguish **Value**, **Range**, **Special** (and Regex where appropriate).
- [ ] I know mappings change only **text/color**, not data source queries or alerts.
- [ ] I verified units (**0–1 vs. 0–100**, seconds vs. milliseconds) before setting ranges.
- [ ] I tested **Range boundaries** and avoided ambiguous overlaps.
- [ ] I avoided Value mapping individual continuous floats where Range/Units fit better.
- [ ] I distinguish **0**, **Null**, **NaN**, **No data**, and **stale values**.
- [ ] I did not color missing data "Healthy" just to keep a panel green.
- [ ] I used **Field overrides** to isolate mappings to the right columns/series without mixing units.
- [ ] I checked **Inspect Data/JSON/Explore** for raw values before customizing.
- [ ] I tested the actual visualization to confirm text and colors are supported.
- [ ] I tested **single values**, **boundaries**, **missing values**, and **out-of-range** inputs.
- [ ] I did not confuse **visual thresholds** with alert rules/notifications.
- [ ] I kept a path from status labels back to raw values and queries.
- [ ] I verified drilldown links to logs/traces if the dashboard supports incident response.
- [ ] I did not use mappings as a security data-hiding control.
- [ ] I did **Apply → Save dashboard → reopen** to confirm mappings/overrides persist.
- [ ] If provisioned, I checked field names/types and target environment configs.

## 22. Key Takeaways

**Value mapping** turns an **exact value** into text/color, suited to discrete status codes. **Range mapping** turns a **numeric interval** into display tiers, suited to error ratios or latencies once units and boundaries are verified. **Special mapping** handles **null, NaN, booleans, or version-supported special values**, helping on-call distinguish missing data from measured states.

Labels like **Scrape OK**, **High errors**, or **No samples** are meaningful only when placed on the **right field, right query, right calculation, and sufficiently fresh data**. In Grafana, combine Value mappings with Field overrides, Units, Thresholds, Inspect, and contextual links to Prometheus/Loki/Tempo. **Never use colors and labels as substitutes for data verification, permissions, or automated alerting.**
