# Using Series Labels, Field Names, and Data Point Values in Links

## 1. Goal: One Click Must Open the Right Investigation Context

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. Within the **Interactive Links** chapter, this lesson focuses on how to use **series labels**, **field names**, **clicked data point values**, and **same-row fields** to build **data links** with the right target object, right metric, and right time.

Suppose a dashboard Time series shows the 5xx rate for `checkout` in region `ap` rising at 14:10. The on-call engineer clicks a red point to open a detail dashboard. A proper link must transfer context such as:

- **Service:** `checkout`, not the dashboard-wide selection `All`.
- **Region:** `ap`, not the region of another series.
- **Metric:** 5xx error rate, not confused with request rate or latency.
- **Time:** the window under investigation or the timestamp of the clicked point, depending on intent.
- **Permissions:** the target account has access to the corresponding dashboard/datasource.

A data link containing only a static URL might open the page with the right title yet the **wrong object, wrong timestamp, or wrong data type**. Conversely, a link with proper context variables can move an engineer from an overview chart to related metrics, logs, or traces with minimal filter re-entry.

After this lesson, you can:

1. Distinguish **series name**, **field name**, **field labels**, **clicked point value**, **other same-row fields**, and **dashboard variables**.
2. Use common link variables such as `${__series.name}`, `${__field.name}`, `${__field.labels.service}`, `${__value.raw}`, `${__value.time}`, and `${__data.fields["route"]}` properly according to **actual visualization context**.
3. Design data links in **Time series, Table, Stat**, and interaction-capable panels; preserving from–to and variables when navigating to another dashboard.
4. Distinguish **data links**, **dashboard links**, **panel links**, and dedicated Explore/trace-opening mechanisms; avoid arbitrary URLs to simulate unsupported features.
5. Avoid bugs from renamed fields, missing labels, multiple queries named `Value`, transformations altering rows/fields, null values, or sensitive data.
6. Test links using **Panel Inspect, Explore, single/multi/All variables, final URLs, and viewer permissions**.

> **Version scope:** Internal variable names, suggested variable lists, click behavior, and link-opening options depend on the Grafana version, datasource plugin, and visualization. Examples use common **Grafana data links** syntax; inspect the variable list supported by your running editor and **test actual URLs**. Do not assume every panel exposes every variable in every context.

## 2. Four-Layer Context Model in a Data Link

Before entering a URL, know **where each value is coming from**. There are at least four layers:

| Layer | Where does it come from? | Example | Question answered |
| --- | --- | --- | --- |
| **Dashboard** | Time picker and selected variables | `environment=prod`, `service=All`, `Last 30m` | Which broad scope has the viewer chosen? |
| **Series / field** | Field in Grafana data frame and metadata | Field `Value`, labels `service=checkout`, `region=ap` | Which series/field did the viewer click? |
| **Data point** | Value/timestamp of the clicked point or cell | `3.2`, `14:10:00` | Which specific point/cell is being investigated? |
| **Related row** | Other fields of the same row/data frame | `route=/payment`, `trace_id=abc...` | Which attributes accompany that record? |

```mermaid
flowchart TD
    A["Dashboard: environment, service, time range"] --> E["Data link URL"]
    B["Series/field: name and labels"] --> E
    C["Clicked value: raw and time"] --> E
    D["Same-row fields: route, trace_id..."] --> E
    E --> F["Allowed Dashboard/Explore/destination"]
    F --> G["Cross-check right scope, time, datasource, and permissions"]
```

**Important note:** a value from a **dashboard variable** does not necessarily match the label of the **clicked series**. For instance, when `$service = All` and you click the `service=checkout` series, navigating to the checkout service must capture the **series label**, not the `$service` variable holding `All`.

A link may combine multiple layers, but must explicitly establish **which layer takes precedence** when they differ.

## 3. Variable Groups That May Appear in Data Links

Below are common variable syntaxes in Grafana links. **Which variables get populated depends on the clicked field/cell/point, data frame, and visualization.**

| Illustrative variable | Value to capture | Suitable situation | What to check |
| --- | --- | --- | --- |
| `${__series.name}` | Display name of the series | Link from a series on a chart | Name may come from legend/template, not be a service ID |
| `${__field.name}` | Name of clicked field | Table or Time series with multiple fields | May be `Value`, alias, or post-transformation name |
| `${__field.labels.service}` | Value of the `service` label on the field | Prometheus series with `service` label | Label must truly exist in field metadata |
| `${__field.labels.region}` | Value of the `region` label | Regional drilldown | Do not infer region if field lacks the label |
| `${__value.raw}` | Raw value of the point/cell | From a metric measurement or Table cell | Do not confuse numeric value with service/trace ID |
| `${__value.numeric}` | Numeric value if provided by context | Numeric metric, related threshold | Do not use for text IDs; check for finite number |
| `${__value.text}` | Value as displayed text | When human-readable text is needed | Mappings/units/formatting can affect it |
| `${__value.time}` | Timestamp of the point, when supported | Drilldown from Time series | Not guaranteed for every Table/Stat cell |
| `${__data.fields["route"]}` | `route` field in the same row | Table with `route` and `errors_5xx` on the same row | Field must be on the same row/frame and exist |
| `${__data.fields[0]}` | Field at corresponding index position | Data frame structure demo | Breaks easily if field order changes; prefer name |
| `$environment` or `${environment}` | Dashboard variable named `environment` | Keeping user's selected environment | Check single/multi/All and proper escaping |
| `${__url_time_range}` | Dashboard time range URL parameters | Link keeping viewed range | Check `?`/`&` characters and target URL |
| `${__from}` and `${__to}` | Start and end of time range | When destination needs two separate parameters | Formatting/absoluteness must be verified |

Some variables may exist in either **`$__field.name`** or **`${__field.name}`** notation. This lesson uses `${...}` to make variable boundaries clear in URLs; use the syntax confirmed by your version's editor.

**Do not assume** `${__value.raw}` can extract a whole JSON object or an entire row, or that `${__series.name}` automatically parses labels out of an arbitrary display string.

## 4. Sample Dataset: Metrics and Per-Request Fields

Suppose the production checkout system has **two metric queries** and one investigation table:

**Time series — HTTP 5xx rate by service/region:**

| Timestamp | service | region | 5xx rate (%) | HTTP requests/s |
| --- | --- | --- | ---: | ---: |
| 14:09 | checkout | ap | 0.8 | 250 |
| 14:10 | checkout | ap | 3.2 | 260 |
| 14:11 | checkout | ap | 5.1 | 270 |
| 14:10 | checkout | eu | 0.2 | 140 |
| 14:10 | catalog | ap | 0.1 | 900 |

Values are hypothetical, computed from data with valid denominators. When a `3.2%` point is clicked, the **point value** is `3.2` on a 0–100 percentage scale; it is **not** the service name or region.

**Table — specific errors by route in the selected range:**

| service | region | route | requests | errors_5xx | error_rate_pct | trace_id |
| --- | --- | --- | ---: | ---: | ---: | --- |
| checkout | ap | /payment | 4,000 | 160 | 4.0 | `trace-abc-demo` |
| checkout | ap | /cart | 8,000 | 48 | 0.6 | `trace-def-demo` |
| checkout | eu | /payment | 2,000 | 4 | 0.2 | `trace-ghi-demo` |

**Important assumption:** the `trace_id` field in the table is only an **illustrative example ID**; you cannot assume one single trace represents an entire aggregated row of thousands of requests. In a real system, a link to a trace ID must come from a specific record/exemplar with a clear correlation basis.

When clicking `error_rate_pct=4.0` in the first row, `${__value.raw}` can be **4.0**, while `${__data.fields["route"]}` is expected to be **/payment** if the Table provides same-row context as shown.

## 5. Series Name: Convenient for Readers but Not Always an Identifier Key

A Prometheus Time series can be displayed with legends:

```text
checkout / ap
checkout / eu
catalog / ap
```

When clicking the first series, `${__series.name}` may be `checkout / ap`. This value is helpful for **setting a link title** or notes, but is not necessarily suitable to pass into the destination dashboard's `service` variable.

**Wrong example:**

```text
/d/service-detail/service-detail?var-service=${__series.name}
```

If the series name is `checkout / ap`, the destination dashboard may search for a service named **“checkout / ap”** and return No data.

**Better example:** pull separate **field labels** if `service` and `region` truly exist:

```text
/d/service-detail/service-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

> Example URLs are wrapped across lines for readability. When entering them into Grafana, create **a single valid one-line URL** per editor; verify the final URL, escaping, and destination dashboard variable names.

### 5.1. Field Name Is Not Synonymous with Series Name

With a Prometheus query, the **field name** in the data frame may be `Value`, while the series displays as `checkout / ap` due to labels or legend format. With an SQL Table, the field name may be `error_rate_pct`. With a Time series after a transformation, the field name may become `error_rate_pct {service="checkout"}` or an editor-generated name.

Therefore:

- `${__field.name}` returns information about the **clicked field** per data frame/editor.
- `${__series.name}` reflects the **displayed series** when context supports it.
- `${__field.labels.service}` attempts to read the **service** label if field metadata actually contains it.

Do not design links by arbitrarily splitting display names (`split("/")` in URL, etc.) if the datasource already provides separate labels. **Keeping labels as structured data** is more reliable than re-parsing presentation names.

## 6. Capturing Series Labels from Prometheus Semantically

Assume counter `http_requests_total` has labels `environment`, `service`, `region`, and `status`.

A request rate query by service and region:

```promql
sum by (service, region) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

The result may contain series:

```text
{service="checkout", region="ap"}  → 260 requests/s
{service="checkout", region="eu"}  → 140 requests/s
{service="catalog", region="ap"}   → 900 requests/s
```

When the field keeps `service` and `region` labels, the corresponding link is:

```text
/d/service-region/service-region
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

**Note:** the query above fixes `environment="prod"`, yet after `sum by(service, region)`, the `environment` label may **no longer exist in the output series**. Thus **`${__field.labels.environment}` may be empty or unsupported**. To pass environment:
- Use the **dashboard variable `${environment}`**, if the dashboard actually selects the right environment and the query uses that variable; or
- Retain `environment` in the output label set by aggregating accordingly if justified, then verify the output.

**Do not invent a new label from the dashboard name.** A query hard-coding `prod` while a dropdown sits at `staging` is an inconsistency that must be fixed, not masked by a hard-coded link.

### 6.1. A Label Can Be Lost After Aggregation

If PromQL uses `sum by(service)`, the `region` label is gone from the results. A link intending to drill down by region **lacks the needed information** from the series; it cannot accurately infer region solely from time and service.

Solutions depending on goal:
1. Keep `region` in the query `sum by(service, region)` when regional drilldown is needed.
2. Link to a service-level dashboard and let the user choose region at the destination.
3. Use a Table or another detail panel that contains `region` for navigation.

Do not force a fixed `var-region=ap` across every series when the value is absent from the data.

## 7. Field Name: Selecting the Right Metric When a Panel Has Multiple Measurements

A Table has fields `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`. When clicked:
- `${__field.name}` can indicate which column was clicked.
- `${__value.raw}` is the value inside that cell.

If a user clicks `error_rate_pct=4`, a link can use:

```text
/d/metric-explain/metric-explain
  ?${__url_time_range}
  &var-field=${__field.name}
  &var-value=${__value.raw}
```

This example is only useful if the **destination dashboard actually has `field` and `value` variables** and is designed to explain metrics. Do not assume merely adding `var-field` to a URL makes the destination dashboard know which metric to query.

**Do not use field names to build an arbitrary PromQL expression from a URL.** If users can manipulate `field`, it is no longer a controlled metric list; design an option list or destination-side mapping that ensures permissions and valid syntax.

### 7.1. Cases Where Names Can Change

- An SQL query changes alias `error_rate_pct` to `error_pct`.
- Transformation **Organize fields** renames/hides a field.
- Queries A and B both return a column named `Value`.
- Prometheus legend format changes by labels.
- Switching a panel from Table to Time series or Reduce generates different fields.

To keep links durable:
- Prefer **stable SQL aliases and metric naming**.
- Use sufficiently narrow field override matchers.
- Avoid relying on **field index** when names can be used.
- Retest URLs after every schema, transformation, or visualization change.

## 8. Point Values: Raw, Numeric, Text, and Time Are Not Arbitrarily Interchangeable

A point on a Time series can have a **timestamp** and a **numeric value**. A Table cell can be a **string ID**, a **route**, or a **number**. Point-related variables are only meaningful when matched to the right type.

| Variable | Example from checkout 14:10 error point | When to use | Misconception to avoid |
| --- | --- | --- | --- |
| `${__value.raw}` | `3.2` | Want to pass raw numeric value for inspection/comparison | Not `service` or `status_code` if point measures error rate |
| `${__value.numeric}` | `3.2` if numeric | Destination needs a number to display | Not guaranteed numeric if cell is text/null |
| `${__value.text}` | May display `3.2%` per formatter | Want human-readable wording | Do not pass formatted text as numeric query input |
| `${__value.time}` | Datapoint timestamp if available | Time-bound event linking | Not guaranteed in tables containing only aggregates |
| `${__field.name}` | `error_rate_pct` or equivalent name | Want to know measurement type | Not the clicked value |
| `${__field.labels.service}` | `checkout` if label exists | Want to know series target object | Not the field name |

For example: `3.2` on the error chart uses unit **Percent (0–100)**, yet the underlying query might return `0.032` using **Percent (0–1)**. Passing `${__value.text}` may yield `3.2%`; passing raw may yield `0.032`. The destination dashboard **must not guess the unit** from a single `var-value` parameter alone.

### 8.1. Point Timestamp Differs from Dashboard Time Range

- **Point:** a single `14:10:00` timestamp on a Time series.
- **Dashboard:** the entire `14:00–14:30` window.
- **Rate window:** each point may be calculated from `rate(...[5m])`, meaning the value at 14:10 summarizes data over the preceding minutes.
- **Logs/traces:** individual events have their own timestamps and may experience ingestion lag.

Therefore, capturing **`${__value.time}`** tells you which point was clicked, but does not automatically create a sensible from–to range for log lookup. If you need to **“open logs around the spike”**, use link/Explore features that support selecting a window around a point or a destination dashboard designed to accept a timestamp and compute a window by explicit rules. Do not manually concatenate arbitrary time math expressions into URLs assuming every Grafana version evaluates them.

## 9. Same Table Row: Capturing Route, Service, and Trace ID Together

One of the most useful features of Table data links is linking from **one cell** while reading **other fields in the same row** via data context variables, when supported by the visualization/version.

Output table:

| service | route | region | status_code | duration_ms | trace_id |
| --- | --- | --- | ---: | ---: | --- |
| checkout | /payment | ap | 503 | 840 | `trace-abc-demo` |
| checkout | /cart | ap | 200 | 120 | `trace-def-demo` |

Create a link on the `status_code` or `trace_id` field; URL concept:

```text
/d/request-detail/request-detail
  ?${__url_time_range}
  &var-service=${__data.fields["service"]}
  &var-route=${__data.fields["route"]}
  &var-region=${__data.fields["region"]}
  &var-trace_id=${__data.fields["trace_id"]}
```

When clicking `status_code=503` in the first row, the expected values are `checkout`, `/payment`, `ap`, and `trace-abc-demo` **if they truly sit in the same data frame row**.

**Prerequisites:**

1. Every referenced field exists after queries/transformations.
2. Same-row values actually belong to the same request/event, not an erroneous join.
3. Field names match exact **case and aliases** seen by the panel.
4. URLs are properly encoded so `/payment`, spaces, `&`, or `?` in values do not corrupt the query string.
5. Destination dashboard has matching variables, appropriate permissions, and does not treat fake IDs as real traces.

### 9.1. Reference Field by Name or Position?

`${__data.fields["service"]}` depends on field name and is usually more readable than `${__data.fields[0]}`. If you insert a `time` column at the beginning of the Table, field index 0 shifts meaning, causing the link to carry the wrong variable. Use index only when you know the exact data frame structure **and retest after schema changes**.

### 9.2. Same Row Does Not Mean Same Entity If Joined Wrongly

A Table might join Query A by `(service, region)` and Query B by `service`, duplicating error counts or route names. Then `${__data.fields["region"]}` and `${__data.fields["errors_5xx"]}` may sit in the same row **without belonging to the same meaningful measurement**. The data link will pass “syntactically valid” data that is operationally wrong.

Before relying on same-row fields:
- Check **join key uniqueness**, grain, and time bucket.
- Cross-check data in Explore/Inspect.
- Do not pick a trace ID from an aggregated table merely because it joined on service.

## 10. Dashboard Variable Differs from Clicked Point Label

In Grafana, a variable like `$service` usually reflects a **dashboard-wide selection**. A label like `${__field.labels.service}` reflects the **clicked series/field**.

| State | Dashboard variable `$service` | Series label `service` | What the link should capture |
| --- | --- | --- | --- |
| Viewing one service | checkout | checkout | Both may match; still verify |
| Viewing All services | All | checkout | **Label** if navigating to checkout |
| Viewing two services | checkout + catalog | catalog | **Label** if navigating to catalog |
| Series aggregated all services | All | No `service` | Cannot infer a specific service |
| Series has label, no dashboard variable | None | checkout | **Label**, if destination supports it |

**Design rule:** if the link says **“View clicked service”**, pass the **series/cell value**. If the link says **“Keep full current dashboard scope”**, pass the **dashboard variables**. Do not mix both intents into one link without distinguishing them.

### 10.1. Avoid Passing Two Conflicting Values for the Same Variable

For example, a URL containing both `var-service=All` and `var-service=checkout`. Depending on the destination and URL parsing, this can yield multi-value, select one value, or cause unexpected behavior. Establish **an explicit precedence rule**:

- Drilldown link by clicked series: pass only `var-service` from the **clicked label/cell**.
- “View same scope” link: keep the variable from the **dashboard**, without overwriting it by a single point.

For multi-select, verify how multiple values and `All` are represented and handled on your running Grafana version.

## 11. Preserving Time Range: `from`/`to` and `$__url_time_range`

A data link from an overview panel to a detail dashboard typically needs to **preserve the exact selected time range**. Common built-in usage:

```text
/d/checkout-detail/checkout-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
```

`${__url_time_range}` is commonly used to generate the **from/to** parameter segment of the current time range in supported contexts. When assembling the URL, check:
- Place `?` **once** before the first parameter.
- Separate subsequent parameters with `&`.
- Whether the destination URL already has a query string.
- Whether time is passed in a format accepted by the destination; inspect the real URL instead of guessing.
- If the panel uses a **time override**, which time range does the link carry? Compare dashboard scope and actual panel scope in the editor/Inspect.

`${__from}` and `${__to}` can be used when the destination requires separate parameters, but verify the unit/format provided by your Grafana version. Avoid hard-coding stale timestamps in on-call dashboard URLs.

### 11.1. Relative Time vs Absolute Time

A link using `Last 30 minutes` can act as a **sliding window** if it retains a relative expression; a link to yesterday's incident usually needs an **absolute range** so others see the same event when opening it the next day. How to convert to absolute and sharing options depend on version features; test by **reloading the URL at a different time** when historical stability matters.

### 11.2. Time Picker Is Not the Same as Point Time

If you click the 14:10 point in a `Last 24 hours` dashboard, passing the entire time range may open too many logs. When the goal is **precise drilldown around a spike**, you can:
1. Zoom the dashboard to the relevant window before clicking a range-preserving link.
2. Use an interactive Explore “around this point” feature or similar **if supported**.
3. Design the destination dashboard to accept `clicked_at` and compute the time range only according to verified rules.

Do not treat passing `${__value.time}` alone as sufficient to replace `from`/`to`.

## 12. URL Encoding: Special Characters Can Alter Link Meaning

Label and field values are not always simple like `checkout`. For example:
- Route: `/checkout?promo=a&channel=web`.
- Service: `payment api`.
- Region/tag: `eu-west/blue`.
- A label containing `%`, `#`, or Unicode characters.

If inserted directly into the query string:

```text
?var-route=/checkout?promo=a&channel=web
```

then the `&` character may be interpreted as **starting a new URL parameter**, no longer part of the route. A data link must **URL-encode values** before inserting them into query parameters using the interpolation/formatter mechanism supported by the version.

For example, the desired route can be represented in the query parameter as:

```text
var-route=%2Fcheckout%3Fpromo%3Da%26channel%3Dweb
```

**Testing steps:**
1. Use a route containing `/`, `?`, `&`, spaces, and Unicode characters if present in the system.
2. Inspect the generated URL (via preview or Copy link when available).
3. Open the destination dashboard and check that the value **decodes back to the exact original route**.
4. Check for double encoding: `%252F` when `%2F` is expected is a telltale sign.
5. Do not apply a blanket “always encode the entire URL” rule; encode only **variable values** inserted into parameters so the URL's `?` and `&` syntax remains intact.

Grafana has **format options** for variable interpolation; formatter names and support for built-in data-link variables must be verified directly in the editor. Do not pick formatters by guesswork if the destination receives altered values.

## 13. Creating a Data Link in the Panel Editor: General Steps

Perform this on a **dashboard copy** or an editable dashboard.

1. Open the dashboard, choose a panel, and click **Edit**.
2. Verify the query, Time range, and visualization. If fields are not yet shaped as expected, fix datasource/transformations first.
3. Choose the field to link under **Field options** or create a **field override** matching the right field; locate **Data links** per your version's UI.
4. Add a link with a **Title** describing the action, e.g., `Open details for service and region`.
5. Enter the **URL** using variables that actually exist in the clicked field/cell/point context.
6. Use the editor's **variable suggestion** menu if available rather than memorizing every syntax manually.
7. Check link-opening options (e.g., open in new tab or one-click) if provided by the visualization/version.
8. **Apply/Save**, switch to View mode, and **click an actual point/cell to test**.
9. Confirm the destination dashboard receives the right `from`/`to`, variables, field names, and values; verify viewer permissions.
10. After modifying queries, field aliases, labels, or transformations, **retest the link**.

**Note:** not every visualization clicks the same way. Some panels open a link menu when clicking a field/value; some have **one-click** options or custom behavior. Do not assume simply configuring a link turns every area of a chart into a clickable button.

### 13.1. A Good Link Title Prevents Misunderstood Intent

Compare:
- `Open`: does not say what it opens.
- `View checkout details`: better, but wrong if the series is catalog.
- **`View service of clicked series`**: describes exact behavior.
- **`Find logs in selected range`**: states clearly that time uses dashboard scope, without promising “around datapoint” if the link does not narrow the window.

## 14. Time Series Exercise: Click by Service and Region

Assume metric `http_requests_total` and labels as in Section 6. Request rate is calculated in PromQL, and **Time series** displays every `(service, region)` combination.

**Goal:** clicking the `catalog / ap` series opens the detail dashboard with:
- `var-service=catalog`.
- `var-region=ap`.
- Currently viewed time range.
- Without mistakenly inheriting `Service=All` as the destination filter.

URL pattern:

```text
/d/service-region/service-region
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

Minimum tests:

| Click scenario | Expected value at destination |
| --- | --- |
| Series checkout / ap | service=checkout, region=ap |
| Series checkout / eu | service=checkout, region=eu |
| Series catalog / ap | service=catalog, region=ap |
| Dashboard variable Service=All, click checkout / ap | Still **checkout / ap** |
| Query changed to `sum by(service)` | Do not assume region still exists; link needs updating |
| Time picker changed to an old incident | Destination must open the same relevant window |

**Do not use** `${__value.raw}` to pass `var-service`: in this Time series the raw value is **requests/s**, not the service name.

### 14.1. Service Label May Be Missing from the Legend Name

If the legend format displays only `{{region}}`, the series name may be `ap`, while labels still include `service=checkout`. Using `${__series.name}` as service would fail. That is a major reason to prefer **field labels** when selecting a dimension.

## 15. Table Exercise: Click One Value, Pass Same-Row Fields

Assume an SQL query returns:

```sql
SELECT
  service,
  region,
  route,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
GROUP BY service, region, route
ORDER BY errors_5xx DESC, service, region, route;
```

Schema `http_request_events` is hypothetical. The query produces **one row per `(service, region, route)`**, with counts/rates over the same response population. `error_rate_pct` is a percentage **0–100**.

**Goal:** when clicking the `errors_5xx` cell for `route=/payment`, open the dashboard for the **exact service, region, and route** of that row:

```text
/d/route-detail/route-detail
  ?${__url_time_range}
  &var-service=${__data.fields["service"]}
  &var-region=${__data.fields["region"]}
  &var-route=${__data.fields["route"]}
```

Checks:
- Do clicking the **`errors_5xx` column** and **`error_rate_pct` column** on the same row pass the **same service/region/route**?
- Change Table sort: does the data link still pick the **same row** after sorting?
- Add transformation **Organize fields** changing alias `route` to `http_route`: is a URL referencing `route` still valid?
- Does a value like `route=/checkout?promo=a&channel=web` get encoded properly?
- For null rows or missing fields, does the destination show state clearly instead of navigating to the wrong service/route?

**Do not assign** `${__value.raw}` as route when the link sits on the `errors_5xx` column; the raw value there is the **error count**, not the route string.

## 16. Stat/Gauge Exercise: Reduced Values Are Not Original Single Points

A Stat panel may reduce a Time series using `Last`, `Last non-null`, `Mean`, or `Total`. The displayed value may be an **aggregate of many points**, not an individual raw datapoint.

If a link uses `${__value.raw}` from a Stat:

- It may be the **post-reducer value**, e.g., `3.2%` at the end of the series or an average.
- `${__value.time}` may **not correspond to a single unique timestamped point**, especially with Mean/Total reducers.
- Series/field labels may remain or be altered by transformations.
- If the `Last non-null` reducer skips a No data gap, a Stat cell may display a **stale value**.

**Appropriate design:** a data link from Stat is usually good for **“Open detail dashboard with same time range and service”**. If the goal is **“Open logs around a specific spike”**, a Time series with corresponding points or an events table with explicit timestamps is usually more suitable.

### 16.1. A Sanity-Check Question

A user clicks Stat `p95 = 850 ms`. If the link passes `var-latency=850` to a logs dashboard, will the logging system know **which request** to find? **No**, because p95 is a distribution statistic, not an identifier of a single request/trace. You need an **exemplar, trace ID, or real correlated event** to open a specific trace.

## 17. Loki: Linking from a Log Row to a Trace When a Real ID Exists

An application can write JSON logs containing a `trace_id` field:

```json
{
  "service_name": "checkout",
  "route": "/payment",
  "status_code": 503,
  "trace_id": "0123456789abcdef0123456789abcdef",
  "message": "upstream timeout"
}
```

Hypothetical LogQL query:

```logql
{service_name="checkout"} | json | __error__=""
```

When logs are parsed and have a `trace_id` field/label, Grafana can allow linking from the ID to Tempo via **derived fields, trace correlation**, or data links configured per plugin/version.

**Do not assume** every log panel supports data links via `${__data.fields["trace_id"]}`; that variable applies when the data frame/visualization actually provides same-row fields. If viewing raw Logs view where attributes only sit inside the `Line` string, a **parser/derived field** or suitable Table is needed to extract them first.

### 17.1. Link via Detail Dashboard Rather Than Inventing Complex Explore URLs

An option less coupled to Tempo URL internals is linking to a **detail dashboard** with a `trace_id` variable:

```text
/d/trace-handoff/trace-handoff
  ?${__url_time_range}
  &var-trace_id=${__data.fields["trace_id"]}
```

The destination dashboard is only meaningful if it was **designed to accept a trace ID** and open the right Tempo datasource. With built-in integrations, using **derived fields/trace links** is usually more reliable than manually constructing a long Explore URL containing JSON state.

**Security:** trace IDs, log lines, or service names may not be secrets, yet still require checking permissions/tenant and sharing policies. Do not interpolate **authorization tokens, cookies, emails, or sensitive raw log messages** into URLs.

## 18. Tempo: Distinguishing Trace ID, Span ID, Field Names, and Sampled Data

Tempo displays traces/spans and instrumented attributes. A trace ID opens **a specific trace**; a span ID identifies **one span within a trace**. If linking from a spans table, confirm which ID is being used.

| Field | Example | Meaning | Appropriate link |
| --- | --- | --- | --- |
| `trace_id` | Hex string of a real trace | Specific trace | Open exact trace when datasource/tenant supports it |
| `span_id` | Shorter hex string | One span in a trace | Specify extra trace context when needed |
| `service.name` | checkout | Service name in resource/span attributes | Service-level filter, does not identify a trace |
| `duration_ms` | 840 | Span/trace duration per definition | Reference value, does not identify a request |
| `status_code` | 503 | HTTP response status if properly instrumented | Attribute filter, does not generate a trace ID |

Illustrative TraceQL query searching traces by service when supported by instrumentation:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

This query does not create **a single representative trace for all requests**. If a Table holds **p95 latency** metrics by service, `${__value.raw}` cannot be used as a trace ID to open Tempo.

A proper link must originate from a **real trace ID attached to an event or exemplar**, and opening traces must respect sampling, retention, tenant, and access permissions.

## 19. Relationship Among Data Link, Panel Link, Dashboard Link, and Explore

| Link type | Usage context | Advantage | Limitation to remember |
| --- | --- | --- | --- |
| **Data link** | Click field/cell/point in visualization | Can use label, field name, value, and time per context | Not every visualization has all variables or same click behavior |
| **Panel link** | Menu or title of a single panel | Easy to provide docs/runbooks or related dashboards | Usually lacks a specific datapoint to pull `__value.raw` |
| **Dashboard link** | Navigation across dashboards | Suits overview → detail links with context-preserving options | Does not automatically know which series is clicked inside a panel |
| **Explore / logs / trace integration** | Investigating queries, logs, or traces | Can preserve query/datasource per integration capability | URL state/variables can vary across versions and plugins |
| **External runbook link** | Opening approved operational docs | Clear incident response guidance | Requires permissions and limits sensitive data sharing |

**Quick decision:** to open a general dashboard from the page header, use a **dashboard link**; to open info related to **one specific series/cell**, use a **data link**; to go from a log with a trace ID to Tempo, prefer built-in **correlation/derived fields** when supported by the environment.

Do not create a link titled **“Open clicked trace”** in a panel that lacks actual trace IDs.

## 20. Transformations Can Alter Field Names, Labels, and Row Structure

Data links depend on the **data frame the panel actually renders**, not solely on the raw query's columns/labels.

| Transformation or change | What can change | Consequence for links |
| --- | --- | --- |
| **Organize fields** | Display name, order, or hidden fields | `${__field.name}` and same-row references by name/index must be checked |
| **Labels to fields** | Labels converted into fields; frames may merge | `${__field.labels.service}` may no longer behave as before |
| **Join by field** | Rows, fields, join key | Route and trace ID can mismatch if key is non-unique |
| **Group by / Reduce** | Grain and row count; aggregated values | `${__value.raw}` is an aggregate, not a request event |
| **Filter fields / Filter data** | Drops columns or rows | `${__data.fields["route"]}` variable may be missing |
| **Convert field type** | Number to string/time or vice versa | `${__value.numeric}` no longer applies |
| **SQL alias / legend format** | Field name/series name | Regex overrides or name-based links may stop matching |
| **Multi-select dashboard variable** | Series/row count and filter scope | Link using `$service` differs from link using clicked label |

### 20.1. Example of a Mistake After Join by Field

Query A returns `service, region, requests`; Query B returns `service, trace_id` with multiple trace IDs per service. Joining on `service` can multiply rows, causing a link on `requests` to pass a `trace_id` that **appears to share the same row** even though it is not the trace for the entire counted request volume.

In an investigation dashboard:
1. Never attach a **random trace ID** to an aggregate row just because it joined on `service`.
2. Require a real **event key/request ID** for one-to-one correlation.
3. Keep aggregations for metrics and event/trace listings separate for drilldown when needed.
4. Check **row count, join uniqueness, and timestamps** in Inspect before using same-row variables.

## 21. Missing Values, Absent Labels, and Silent URL Failures

Not every click has all variables populated:

- Query aggregated away `region` → `${__field.labels.region}` has no value.
- Table lacks `Time` → `${__value.time}` may be absent or undefined.
- Numeric field is `null` → `${__value.raw}` may lack a useful value.
- `trace_id` column hidden/dropped by transformation → `${__data.fields["trace_id"]}` is no longer available in context.
- Dashboard variable `$service` is `All` → if the link expects a single specific service, it cannot infer one from `All`.
- Destination lacks a variable named `service` → `var-service` parameter may be ignored.
- Destination has different permission requirements → click leads to an empty page or access denied.

**Do not handle this by filling `unknown` into every parameter.** A destination dashboard receiving `service=unknown` may look like a real service yet return No data without explanation.

Best practices:
1. Design links only on **fields that actually hold identifying data**.
2. Use titles/descriptions stating the link requires `service`/`route`/`trace_id`.
3. Provide a broader link if dimensions are missing, e.g., a service-level dashboard instead of route-level.
4. Check for null/No data in the source and data frame.
5. Never turn a broken link into **“no incident”**.

## 22. Security and Navigation Control

URLs containing interpolated variables are **observable, copyable, and sometimes editable inputs**, not a security boundary. Anyone with the URL can modify `var-service` or `var-tenant`.

Therefore:

- **RBAC and datasource permissions** must be enforced at the destination. Do not treat dashboard variables as tenant isolation.
- Do not pass **API tokens, passwords, cookies, access keys, authorization headers**, or unnecessary personal data in URLs.
- When passing `trace_id`, `user_id`, `IP`, or log contents, check **data classification, viewer permissions, and retention**.
- For **external URLs**, check whether the target domain is approved by the organization, and whether the link inadvertently leaks internal information in query strings to third parties.
- If user-controlled values are inserted into URLs, ensure **encoding and destination validation** to prevent URL injection/open redirect or syntax corruption.
- Test with an **actual viewer account**, not only a high-privilege author account.
- If dashboards are managed by provisioning/Git, modify links through the **authorized configuration source**, rather than editing live and letting provisioning overwrite them.

**Principle:** data links pass **convenient context**, while access permissions must be enforced by the destination system.

## 23. Case Study: Clicking the Wrong Series Cost 20 Minutes of Investigation

An SRE team had a Time series displaying 5xx rate for three series:

```text
checkout / ap
checkout / eu
catalog / ap
```

The dashboard had `Service = All`, `Environment = prod`, and `Last 30m` selected. At 14:10, `checkout / ap` spiked to **3.2%**. The initial data link was:

```text
/d/service-detail/service-detail
  ?var-service=${__series.name}
  &var-region=${region}
```

Result:
- `var-service` received `checkout / ap`, failing to match service `checkout`.
- `${region}` was a **dashboard variable** still set to `All`, not `ap` from the clicked series.
- The link omitted time range, so the detail dashboard used a different default time window.

The operations team opened the dashboard and saw no errors; they thought the initial metric was a phantom spike. After checking the original query, they realized the link had dropped three pieces of context.

The team fixed it:

```text
/d/service-detail/service-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

They then tested clicking **all three series**, both `Service=All` and `Service=checkout` selections, relative/absolute time ranges, URL encoding, and a Viewer-only account. Values were verified in Inspect and matched against original labels.

**Lesson:** a URL can be syntactically valid and open a page successfully yet point to the **wrong object or wrong time**. Testing must prove the **destination receives the exact data of the clicked point/cell**, not merely prove “clicking responds”.

## 24. Step-by-Step Practice in Grafana

Conduct exercises on an **editable dashboard or training copy**. Do not create fake users/traces in production. If the environment lacks a datasource/feature, state the limitation clearly rather than claiming integration exists.

### Step 1 — Identify Navigation Origin and Destination

Select a request rate or 5xx rate Time series grouped by `(service, region)`. Goal: **clicking a series opens the detail dashboard with the same service/region/time range**. Record actual filters and incident timestamps.

### Step 2 — Verify Labels in Explore

Run PromQL equivalent to Section 6 in Explore and inspect the output series. Confirm the field actually carries `service` and `region`. If the query only uses `sum by(service)`, region is missing for regional linking.

### Step 3 — Create the Data Link

In the Panel editor, open Data links/the corresponding field override. Set title `View clicked service and region`, URL containing:

```text
/d/service-region/service-region?${__url_time_range}&var-service=${__field.labels.service}&var-region=${__field.labels.region}
```

Replace the dashboard UID/slug with an actual available destination and verify URL encoding. Do not treat the example UID itself as a guaranteed existing dashboard.

### Step 4 — Click and Inspect the Final URL

Click points belonging to `checkout / ap`, `checkout / eu`, and `catalog / ap`. Record:
- Which series was clicked.
- The link's values for service/region.
- `from`/`to` received by the destination dashboard.
- Destination time range/query.
- Whether the link works with a Viewer account.

### Step 5 — Compare Value and Time

Create a second test link passing `${__value.raw}`, `${__value.time}`, and `${__field.name}` to a demo dashboard capable of displaying them, if supported by the environment. State clearly **what the value measures and in what unit**, without using it as a request ID. Compare the 14:10 point against the `Last 30m` time range to see the two distinct contexts.

### Step 6 — Create a Table with Same-Row Context

Use demo SQL data or a real table with `service, region, route, errors_5xx`. Add a data link on `errors_5xx` reading `${__data.fields["service"]}`, `${__data.fields["region"]}`, and `${__data.fields["route"]}`. Change sorting and verify the link still pulls the right row.

### Step 7 — Test Aliases and Transformations

In your practice copy, rename `route` to `http_route` via an allowed query alias or transformation. Observe whether the old link loses its value. Update the reference to the **actual post-processing field name**, then retest.

### Step 8 — Test Multi-Select and All

Select `Service=All`, then click a checkout series. Confirm the link **goes to checkout**, not staying on All when the intent is clicked service. Select multiple services, test a separate link intended to keep the full scope, and inspect how the destination handles multi-value.

### Step 9 — Test a Value with Special Characters

With a route containing `?` or `&`, check URL encoding and the route value on the destination dashboard. Never attach uncontrolled raw log messages to URLs.

### Step 10 — Check Loki and Tempo

If Loki has real trace IDs, test derived fields/trace links or an equivalent Table data link. Open Tempo and verify ID, tenant, and time range—not just that the Trace view page opened. If the trace is not found, check sampling/retention/ingestion before concluding the link is broken.

### Step 11 — Save, Reload, and Test Permissions

Save the dashboard per permissions, reload, and retest links after changes. For dashboards managed via Git/provisioning, apply changes through the proper source workflow. Use an appropriately scoped Viewer account to verify there is no URL/data leakage.

## 25. Quick Diagnostic Table

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| Link opens right dashboard but shows “No data” | Passed series name `checkout / ap` as service | Use `${__field.labels.service}` when available |
| Clicking checkout leaves destination filtered on All | Link used `$service` instead of point label | Use clicked label/row for drilldown |
| Region empty in link | Query dropped region label via aggregation | Keep label in query or drop region filter at destination |
| Link contains `Value` instead of metric name | `${__field.name}` is generic field | Use alias/metadata or suitable dashboard variable |
| Clicking errors column sends `160` as route | Used `${__value.raw}` instead of same-row route | Use `${__data.fields["route"]}` |
| Same-row field not found | Alias/Organize fields/Filter fields changed field | Inspect final fields after transformations |
| Link picks wrong row after Join | M:N join key, improper grain | Fix join/grain before creating link |
| Link cannot pass click timestamp | Panel/reducer lacks datapoint time | Use Time series or Time field; check `__value.time` |
| Destination opens Last 1h instead of incident | URL missing `from`/`to` or `__url_time_range` | Inspect real URL and time picker |
| Route containing `&` gets truncated | Value not URL-encoded | Check escaping and URL decoding at destination |
| Value 0.032 displays as 0.032% | 0–1 scale treated as 0–100 | Verify raw value and percent formatter |
| Link to Loki yields no logs | Wrong labels/time range or ingest lag | Explore datasource, label names, and timestamps |
| Tempo link shows no trace | Unreal ID, tenant/sampling/retention | Check real trace ID and permissions/coverage |
| Viewer hits 403 | Missing destination dashboard/datasource permissions | Grant permissions per workflow, do not embed tokens |
| Link works for author but fails for Viewer | Author has broader permissions or sensitive data | Test Viewer, RBAC, and datasource permissions |
| Link breaks after deploy | Query alias/labels/dashboard UID changed | Run regression tests and update provisioning source |
| Wrong results when `Service=All` | Mixed dashboard variable with clicked label | Separate “keep scope” link from “point drilldown” link |

## 26. Pre-Release Checklist for Data Links

- [ ] I know whether the link is clicked from a **Time series, Table, Stat, or another panel**.
- [ ] The link captures the **right context layer**: dashboard, series/field, datapoint, or same-row.
- [ ] If the link needs `service`/`region`, those labels/fields **actually exist** in the output.
- [ ] I do not use **series name** instead of **service ID** when legends contain multiple labels.
- [ ] I distinguish **field name** from the value inside the field.
- [ ] I do not confuse **`${__value.raw}`** with route, trace ID, or request ID when the clicked field is a numeric metric.
- [ ] I understand **`${__value.time}`** is point time (if available), not automatically the dashboard time range.
- [ ] `${__data.fields["..."]}` fields actually sit in **the same meaningful row** after transformations.
- [ ] Queries do not accidentally drop labels needed by links during aggregation.
- [ ] When keeping overview scope, **dashboard variables** are passed properly; when drilling down, clicked values take clear precedence.
- [ ] Time range `from`/`to` is preserved per goal and not silently altered in meaning by panel overrides.
- [ ] Values containing `/`, `?`, `&`, spaces, or Unicode **are URL-encoded**.
- [ ] Link has a **title describing the exact action**, without promising a specific trace when no trace ID exists.
- [ ] Destination dashboard has **matching variables**; do not assume a URL param creates a filter by itself.
- [ ] No secrets, sensitive raw logs, or unnecessary identifiers are passed.
- [ ] Dashboard/datasource/tenant permissions are tested from a Viewer account.
- [ ] Tested **multiple series, multiple rows, different time ranges, All/multi-select, null, and No data**.
- [ ] After Save/reload/provisioning, the final URL still transfers **the right service, region, time, and data source**.

## 27. Self-Assessment Exercises and Guided Answers

**Question 1 — series name and label:** A series displays `checkout / ap`, while the destination dashboard only accepts `service=checkout` and `region=ap`. Why is `${__series.name}` unsuitable for `var-service`? State the context variables needed and the condition for them to work.

**Question 2 — field name and value:** In a Table with `errors_5xx=160` and `route=/payment`, when clicking cell `160`, what do `${__field.name}` and `${__value.raw}` mean? How do you capture the same-row route?

**Question 3 — dashboard variable:** The dashboard filter is `Service=All`, but you click series `catalog / ap`. If the link is titled “View clicked service”, should you pass `All` or `catalog`? Why?

**Question 4 — time:** The dashboard is viewing `Last 24 hours`, and the user clicks a point at 14:10. Distinguish `${__value.time}` from `${__url_time_range}`. Why might a link keeping 24 hours be too broad when checking logs around a spike?

**Question 5 — URL encoding:** Route `/checkout?promo=a&channel=web` is inserted into `var-route` without encoding. How might the destination URL be misinterpreted? Describe how to test it.

**Question 6 — transformations:** An SQL query renames alias `route` to `http_route`; the panel adds Organize fields. Which link references need review and why can using field index be unstable?

**Question 7 — trace ID:** A Stat displays p95 latency `850 ms`; a user wants “Open slowest trace”. Can `${__value.raw}` be used as a trace ID? What additional evidence/instrumentation is needed?

### 27.1. Guided Answers

1. Series name is a **display string combining service and region**. When the output retains label metadata, use `${__field.labels.service}` and `${__field.labels.region}`; verify in Inspect/field metadata.
2. `${__field.name}` is the field name, e.g., `errors_5xx`; `${__value.raw}` is `160`. Use `${__data.fields["route"]}` when the Table provides same-row context.
3. Use **catalog**, because the link describes the **clicked series**. `All` is only the dashboard-wide selection.
4. `${__value.time}` points only to the point timestamp if available, while `${__url_time_range}` passes the currently viewed time range. When investigating an incident, use a proper window around the spike or zoom before drilling down.
5. `&` can be parsed as a new query parameter, truncating the route. Encode the value and verify the route decodes accurately at the destination.
6. Check `${__data.fields["route"]}`, field overrides, and any name-dependent links; indices can shift when columns are added, hidden, or reordered.
7. **No**: p95 is an aggregate statistic, not a trace ID. You need a real trace ID from an exemplar, log, span/search result, or verified instrumented correlation.

**Remember:** **A reliable data link must capture the right data from the right clicked target.** Series names serve presentation, **labels and fields** carry structured context, **value/time** identify a point or cell, and **dashboard variables** define overall scope. Check these layers after queries/transformations, preserve the time range, URL-encode values, and verify permissions before drawing investigative conclusions from a single click.
