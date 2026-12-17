# Organizing Multiple Queries with Reference IDs A, B, and C

## 1. Why does one panel need multiple queries?

When operating the `checkout` service, a common question is: **"Over the last five minutes, how many requests per second, how many failed requests, and what is the error rate?"**. To answer this, a dashboard author can produce three results:

- **A — Requests/s:** rate of all requests.
- **B — HTTP 5xx/s:** rate of server-side failed requests.
- **C — Error rate (%):** error ratio calculated as `100 × B / A`.

Grafana allows placing **multiple queries in the same panel**, identifying each query with a **Ref ID** (*reference ID*) such as `A`, `B`, `C`. These Ref IDs help learners clearly read the relationship between source queries, calculated expressions, and displayed data.

This lesson belongs to the **Panel Queries** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module: designing Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is **organizing A/B/C within a panel** and understanding when multiple results can be safely combined.

After this lesson, you will be able to:

1. Distinguish Ref ID, metric, data source, labels, dashboard variable, and panel ID.
2. Create queries A/B and an expression C that references previous results.
3. Verify how data joins by **labels**, **time**, and **units**.
4. Choose which results to display, and when to split panels or use transformations.
5. Debug No data, zero denominators, incompatible labels, and broken Ref ID dependencies.
6. Save, verify configurations, and understand the impact of renaming Ref IDs when provisioning.

> **Important:** A, B, C are **query identifiers scoped to a single panel**, not abbreviations for Prometheus, Loki, or Tempo, and not global identifiers shared across panels.

## 2. What is a Reference ID (Ref ID)?

When adding a query in the panel editor, Grafana usually suggests Ref ID `A`; the next queries are `B` and then `C`. Each Ref ID identifies a query or expression inside the panel being edited. The result of a Ref ID can be used in an expression or certain compatible transformations.

| Concept | Example | Meaning |
|---|---|---|
| **Ref ID** | `A`, `B`, `C` | Identifies a query/expression within a panel |
| **Data source** | `Prometheus-Prod`, `Loki-Prod` | Where Grafana retrieves data from |
| **Data source UID** | UID of the Prometheus configuration | Identifies a specific data source in Grafana |
| **Metric name** | `http_requests_total` | Name of the measurement in Prometheus |
| **Series label** | `service="checkout"` | Identifies a series or grouping dimension |
| **Dashboard variable** | `$service` | Input that changes query scope |
| **Panel ID** | A numeric identifier in dashboard JSON | Identifies a panel within a dashboard |
| **Dashboard UID** | `checkout-overview` | Identifies a dashboard in URLs/APIs |

Three points to remember:

- Ref ID **A in this panel is not A in another panel**. For instance, the Request Rate panel has query A, and the Latency panel also has query A, but their data is unrelated.
- Ref ID **does not determine the data source**. A and B can both pull Prometheus data; C can be an expression; in another panel, A can be a Loki query.
- Renaming `A` to `X` does not change the metric at the source, but **expressions referencing `$A` must be checked and updated**.

### 2.1. When should you have multiple queries?

One query is enough when a panel only needs a single measurement, such as total RPS. Multiple queries are useful when you want to:

- Compare two semantically related quantities, e.g., request rate and error request rate.
- Produce a derived result `C` from results `A` and `B`.
- Analyze multiple independent views, e.g., request rate, errors, and p95 latency.
- Receive multiple data frames and organize them via transformations or field overrides.
- Combine different data sources when the panel and plugins support it, provided you understand each source's data type and semantics.

**Query count does not reflect panel quality.** If a single PromQL query can return the exact error rate and is easier to verify, you do not need to force an A/B/C split.

## 3. Data flow: queries A/B, expression C, and visualization

```mermaid
flowchart LR
    P["Panel<br/>Checkout HTTP 5xx (%)"]
    A["Query A<br/>Prometheus: Requests/s"]
    B["Query B<br/>Prometheus: 5xx/s"]
    C["Expression C<br/>100 × B / A"]
    V["Time series / Stat<br/>Unit: Percent 0–100"]
    P --> A
    P --> B
    A --> C
    B --> C
    C --> V
```

In this example:

1. Grafana sends queries A and B to Prometheus to retrieve results sharing the same scope.
2. Grafana **Math expression** at Ref ID C uses results A and B with the formula `100 * $B / $A`.
3. The panel uses result C to display error rate over time or as a Stat.

Distinguish four layers:

| Layer | Example | Role |
|---|---|---|
| **Data source query** | PromQL or LogQL | Retrieve, filter, and aggregate data at the source |
| **Expression** | `100 * $B / $A` | Compute from results of other Ref IDs via Grafana-supported functionality |
| **Transformation** | Reduce, Filter data by query, Organize fields | Reorder, filter, or transform data frames for the panel |
| **Field configuration** | Unit, decimals, thresholds, display name | Define how viewers read values |

Expressions like `$A` or `$B` belong to **Grafana Math expressions**, not PromQL variables. Writing `$B / $A` directly inside the PromQL field will not make Prometheus automatically recognize two Grafana Ref IDs.

## 4. Prometheus data example for checkout

Suppose the application is instrumented with the following counter and labels:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-01",
  status="200"
}
```

**These metric and label names are hypothetical for this lesson.** Actual names depend on the application, framework, exporter, and observability library. Check data in Explore before copying. The example also assumes each request is counted once with its final HTTP code.

Open the dashboard and select the **last 30 minutes** with traffic. Use the same filters `service=checkout` and `environment=prod` for both A and B.

### 4.1. Query A — total requests per second

In the panel editor, select the Prometheus data source and enter query Ref ID **A**:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Meaning: `rate()` computes the per-second counter growth rate over a five-minute window; `sum by (service)` sums series by service. The result is **requests/s**, keeping the `service` label so it can match with B.

**How to verify:** test the query in Explore; if it returns no series, check the metric name, labels, time range, and Prometheus reachability. If the query returns 200, that means roughly 200 requests/s over the calculation window, not 200 total requests.

### 4.2. Query B — HTTP 5xx rate

Add a second query with Ref ID **B**, also using Prometheus:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Meaning: total rate of requests with HTTP 5xx status. Query B keeps the same `service` label and the same `rate()` window as A, making it a **numerator with the same unit as denominator A**.

If the app uses `status_code` instead of `status`, adjust the filter. If there are no 5xx series in the selected range, query B may return **no data** instead of a series containing `0`. That is an important edge case when calculating error rate.

### 4.3. Query C — error rate expression

In the panel editor, use **Add expression → Math** (exact name and position may vary by version). Assign Ref ID **C** to the expression and enter:

```text
100 * $B / $A
```

Suppose at a given timestamp, A = **200 requests/s**, B = **6 errors/s**:

\[
C = 100 \times \frac{6}{200} = 3\%
\]

**Here C returns the numeric value 3**, so in Grafana set the unit to **Percent (0–100)**. If the formula does not multiply by 100, the value is `0.03`, in which case use the **Percent (0.0–1.0)** display format.

### 4.4. What conditions are required for a valid calculation?

- **Same scope:** A and B share the same service, environment, and corresponding route/instance set.
- **Same measurement type:** both A and B are request counts **per second**, never mixing a cumulative counter on one side with a rate on the other.
- **Same label granularity:** if dividing per service, both must aggregate by service.
- **Time-alignable data:** points from both time series need compatible timestamps; resampling may be needed across multiple sources or different sampling steps.
- **Valid denominator:** no division by zero; traffic loss or missing metrics must be interpreted explicitly.
- **Matching series present:** if B has no series for a service, C may yield no result; do not automatically treat this as 0% errors.

Just because an expression is syntactically valid **does not mean** the ratio is semantically correct.

## 5. Should C be written as standalone PromQL instead?

You can compute the error rate directly in a single Prometheus query:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

This keeps the calculation at the source without requiring Grafana to join two separate results. It works well when you only want to plot the error rate. The **A/B/C with Math expression** model is useful for learning cross-query references and verifying each component, or when you genuinely need multiple results in the same panel.

Both approaches still must handle **zero denominators**, **missing error series**, wrong labels, and incomplete metrics. Moving where the division runs does not make those issues vanish.

## 6. Three completely independent queries A, B, C

Ref IDs **do not have to represent a dependent calculation**. A panel can also contain:

| Ref ID | Query / quantity | Unit |
|---|---|---|
| A | Total request rate | requests/s |
| B | HTTP 5xx rate | errors/s |
| C | p95 latency from histogram | seconds |

Example independent query C, assuming a **classic histogram**:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

In this structure, C **does not reference** `$A` or `$B`. Putting three queries in the same panel does not make them mathematically linked.

Furthermore, requests/s, errors/s, and seconds are **three different units**. Avoid putting all of them onto an unlabeled single Y-axis; it is usually clearer to use separate panels or a table with appropriate field overrides.

## 7. Choosing how to visualize results A, B, and C

| Goal | Suitable visualization | What to check |
|---|---|---|
| Track error rate over time | **Time series** showing only C | Unit Percent (0–100), time range, missing data |
| Read current error rate quickly | **Stat** for C | Whether calculation is last/last not null/mean, and whether data is fresh enough |
| Compare A and B | Time series with shared unit | Legend, scale, and matching scope |
| Compare A, B, C in a table | Table + fields/overrides | Proper join keys and units per field |
| Investigate when C spikes | Data link to Explore or detail dashboard | Pass correct service, environment, time range |

### 7.1. Hiding from the chart vs. disabling query execution

If you want to **show only C**, you still need A and B to exist so expression C has inputs. Some Grafana versions have an icon to hide a query from visualization, though exact behavior must be verified. Do not **delete or disable** A/B just to declutter the chart if C still uses `$A` and `$B`.

If hiding breaks the expression in your version, pick a different visualization organization or transformation and cross-check results in the panel inspector.

### 7.2. Field configuration and series naming

For A/B/C, you can configure:

- A: display name "Checkout requests/s", unit requests/s.
- B: display name "Checkout 5xx/s", unit errors/s.
- C: display name "Checkout HTTP 5xx (%)", unit Percent (0–100).

When multiple services are present, keep the `service` label in the legend or display name so you do not generate duplicate line names. **Field overrides** apply distinct units to the right fields. Never rename a series "Error Rate" when it is actually error log lines per second.

## 8. Matching series by labels: the easiest place to make mistakes

Math expressions can process multi-series results. Matching rules depend on labels and data types; the panel creator must clearly define the **granularity the ratio describes**.

### 8.1. Correct: both A and B grouped by service

**A — traffic:**

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

**B — errors:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

Results may contain `service="checkout"` and `service="payment"` in both A and B. C will be computed for matching pairs, yet if B lacks a `payment` series, do not treat C missing `payment` as a confirmed 0% result.

### 8.2. Incorrect: A by service, B by instance

**A:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

**B:**

```promql
sum by (service, instance) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

A and B are not at the same grouping granularity. Dividing service-wide total traffic by per-instance errors does not describe the intended "service error rate". Either **fix B to aggregate by `service`**, or adjust both A and B to `service, instance` if you genuinely want per-instance ratios.

Even if Grafana provides union/join rules for series with differing labels, **do not rely on them as an automatic way to define business aggregations**.

### 8.3. Timestamps and resampling

Two data sources can return time series at **different timestamps**. When a Math expression bridges two sources, pointwise calculations require explicit time synchronization. Grafana Expressions support **Resample** for suitable cases, though adding this step requires creating a new Ref ID for the resampled output and updating expression references accordingly.

To learn basic A/B/C mechanics, use **the same Prometheus, same time range, same rate window, and same interval settings**. If you later align two series onto a common interval, evaluate the impact on resolution and measurement semantics. Interpolation or hold-previous-value does not turn missing data into real observations.

### 8.4. Does the division yield valid units?

- `errors/s ÷ requests/s` → dimensionless ratio, can multiply by 100 to read %.
- `cumulative errors ÷ requests/s` → time unit, **not an error rate**.
- `log lines/minute ÷ requests/s` → log lines per request unit with mismatched time scales, **not an error rate**.
- `latency seconds ÷ requests/s` → a different quantity altogether, not an error percentage.

If panel C consistently exceeds 100% despite being defined as `5xx / total requests`, verify that numerator and denominator cover the same request set, labels, time window, and non-duplicated counting.

## 9. Combining Prometheus, Loki, and Tempo: boundaries of A/B/C

Grafana may allow a panel to use **Mixed data source** or multiple sources depending on plugins. For example:

| Ref ID | Source | Returns | Sensible usage |
|---|---|---|---|
| A | Prometheus | Request rate | Measure traffic |
| B | Loki | Log lines containing timeout | Observe events, can count log lines |
| C | Tempo | Traces/spans | Find execution traces in Explore |

**Illustrative LogQL** counting log lines containing `timeout` over a five-minute window:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The result measures **matching log lines**, not failed HTTP requests. A single request might emit multiple logs or none at all. Therefore, never call `B / A` an "HTTP 5xx error rate" in this setup.

Tempo traces are likewise not automatically a time series you can divide directly by requests/s. To see where a request is slow, use **Explore and trace waterfall**; if you need metrics from traces, you need an appropriate metrics pipeline or data source.

**A/B/C does not create metrics–logs–traces correlation links.** Navigating from charts to logs and traces requires data links, passable variables/context, logs containing `trace_id` when linking to Tempo, and proper permissions. That is distinct from cross-Ref-ID math within a panel.

## 10. Organizing results with transformations

A multi-query panel can receive multiple data frames. Depending on data types, **transformations** can help:

| Need | Suggested transformation | Notes |
|---|---|---|
| Use data from only one query for display | Filter data by query (when supported) | Select the right Ref ID; preserve inputs needed by dependent expressions |
| Hide extra columns and rename | Organize fields | Does not alter the underlying measurement at the source |
| Collapse a time series to a single number | Reduce | Last, mean, max have different meanings |
| Turn series labels into columns | Labels to fields | Labels must still exist in query results |
| Merge results into a table | Join by field, Merge depending on format | Query keys and scopes must be compatible |
| Add a calculated table column | Add field from calculation | Do not confuse with Math expressions `$A`, `$B` |

**Expressions and transformations are not synonymous.** Expression C references A/B by formula prior to panel rendering; transformations reshape data frames for visualization. If transformations drop C or join on the wrong service key, the panel can display incorrect results even when queries A/B/C are all right.

Specifically, when building a table with request rate by `service` and error rate by `service`, join by the **service key**, not by row position; two sources may return rows in different orders.

## 11. Variables and query options with multiple Ref IDs

When a dashboard uses variables `$environment` and `$service`, query A can become:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Where:

- `$environment` is an environment variable, assumed single-select.
- `${service:regex}` interpolates service selections into a regex expression, handy when multi-select is enabled.
- `$__rate_interval` is the Grafana rate-window macro for Prometheus.

**B must use the same filters and macro**, adding only the HTTP 5xx condition. If A queries production while B queries staging, C may still compute a number that fails to represent the error rate of a unified request set.

Other options to watch:

- **Time range:** keep the same window to compare A/B; differing relative time or time shift breaks C's meaning.
- **Query interval / Min interval:** affects the temporal granularity of results.
- **Max data points:** affects returned/rendered resolution depending on plugin and source.
- **Instant vs Range:** instant queries yield values at one timestamp, unlike time series; Math expressions must receive compatible result types.
- **Caching, downsampling, retention:** depends on the data source; differing results do not necessarily indicate a formula bug.

Multiple queries and many series increase load. Use filters, sensible label aggregations, and appropriate resolution; when a simple ratio can be computed inside Prometheus, consider that option as well.

## 12. Verification workflow for A/B/C when a panel fails

When C shows `No data` or unexpected values, check in order:

1. **Does A have data?** Test query A in Explore with the same data source and time range. Check metric, labels, request rate, and source availability.
2. **Does B have data?** Test query B; if empty, distinguish "no 5xx series" from source loss or wrong label name.
3. **Same scope?** Compare service, environment, route, status, rate window, and query mode.
4. **Same label set?** Inspect series returned by A/B and which labels remain after `sum by (...)`.
5. **Types and timestamps?** Confirm data is numeric/time series as required by the expression; check sampling steps and resample if needed.
6. **Formula C?** Re-read `100 * $B / $A`, whether Ref IDs exist, and whether A equals 0.
7. **Visualization?** Is field C shown, are units/overrides right, did a transformation accidentally filter it out?
8. **Permissions and connectivity?** If queries fail due to unreachable data sources or credentials, fix the source and permissions first.

Use **Explore** to test individual queries, **Panel inspect / Query inspector** to view returned data and errors per your Grafana version, and **Table view** when inspecting fields/series.

| Symptom | Common cause | Fix |
|---|---|---|
| C missing while A is present | B has no series, mismatched labels, or misaligned timestamps | Inspect B and join behavior; never treat missing data as 0 automatically |
| C returns NaN/infinity | A is 0 or invalid division | Distinguish zero traffic, missing samples, and source errors |
| C exceeds 100% | Numerator and denominator cover different request sets, double counting, wrong labels | Verify semantics and aggregation |
| C shows 300% instead of 3% | Wrong percent scale, multiplied by 100 in the wrong place | Match unit scale to actual query output |
| Expression says A/B not found | Ref ID renamed/deleted or invalid reference syntax | Update dependent references |
| Explore works but panel is blank | Different filters/time range, transformations, or visualization | Compare data before/after transformations |
| Legend has duplicate line names | Display name omits service/route | Keep distinguishing labels or split panels |
| Panel loads very slowly | Many queries, many series/high cardinality | Narrow labels, range, and aggregations |

## 13. Hands-on exercise: creating an error rate panel with A/B/C

**Hypothetical setup:** The lab has a Prometheus data source, metric `http_requests_total`, and labels `service`, `environment`, `status`. Substitute names with your actual data; do not mark PASS while the source has no data.

### Step 1 — Create panel and verify query A

Open the practice dashboard, choose **Add visualization** or the corresponding panel-creation action, and pick Prometheus. Add query A for total requests/s from Section 4.1. Use a 30-minute range with traffic. Record the series and values.

### Step 2 — Add query B

Click **Add query**, choose the same data source, and enter query B from Section 4.2. Verify consistent environment/service labels and that B returns 5xx/s. If B has no series, note it immediately; you will check that case when building C.

### Step 3 — Add expression C

Click **Add expression**, choose **Math**, set Ref ID to C, and enter:

```text
100 * $B / $A
```

Observe C's output and verify it at a point where A and B are clear. If A = 200 and B = 6, C = 3. Explain why missing data or A = 0 can prevent the expression from yielding a meaningful ratio.

### Step 4 — Configure presentation

Choose **Time series** to view the error rate trend. Make C the primary displayed result, unit **Percent (0–100)**, display name "Checkout — 5xx (%)". If showing A/B alongside C, use properly scaled axes/overrides or split panels. Ensure hiding input queries does not erase result C.

### Step 5 — Test edge cases

| Case | Test | Expected behavior |
|---|---|---|
| Traffic and 5xx present | Pick a window known to have errors | C matches `100 × B/A` |
| Traffic present, no 5xx yet | Observe B | Distinguish 0 from absent series; do not automatically claim 0% |
| No traffic | Pick an empty window intentionally | Do not treat undefined ratio as "healthy" |
| Multiple services | Use variable or group by service | A/B have matching labels, C does not mis-join |
| Rename Ref ID in draft | Rename A → X and check C | Must update `$A` to `$X` in the expression |
| After saving | Save dashboard and reload | A/B/C and display config persist |

### Step 6 — Record results

Write a brief report containing at minimum the dashboard name and UID, data source, time range, query A, query B, expression C, display unit, data status, and screenshots or comparison data from Explore/inspect as appropriate.

**Passing criteria:** A/B measure the exact same request set, C references the right Ref IDs, calculation/unit align, no-traffic or missing-series behavior is explained, and configuration persists after saving.

## 14. Long-term configuration: provisioning, permissions, and alerting

When dashboards are stored as JSON or managed via **provisioning**, query targets typically carry a `refId` field. Expressions depend on those names. If you rename A/B in JSON, review C's formula and any transformations consuming data from old Ref IDs. Keeping Ref IDs stable reduces breakage during dashboard updates and version control.

**Variables are not an authorization mechanism.** Hiding an environment in a dropdown does not guarantee the data source cannot be queried. Dashboard/folder view and edit permissions, as well as permissions on the data backend, must be designed properly.

Grafana Alerting also uses queries and expressions with Ref IDs, but it has **its own evaluation conditions, windows, and alert rules**. A panel displaying error rate C does not automatically become an alert rule. If alerting is needed, configure and test it separately using the alerting capabilities in your deployment.

## 15. Checklist and conclusion

Before sharing a multi-query panel, verify:

- Are **Ref IDs** unique in the panel, and are all referencing expressions still valid?
- Do A/B share the same **target scope**, **time range**, **unit**, and **grouping dimension**?
- Does C have the right data type, avoiding division by zero or silently coercing missing data to 0?
- Are series joined by matching labels and timestamps, especially across multiple sources?
- Does the panel unit match the **actual value**: requests/s, errors/s, seconds, or percent?
- Does hiding/filtering data preserve the queries needed by expressions?
- Can queries be verified in Explore, with appropriate data sources and permissions?
- Has the dashboard been saved or properly updated via provisioning?

**A, B, and C** are tools for organizing relationships among queries in a panel: A/B can supply two input measurements, C can compute a derived value, or all three can be independent queries. Dashboard quality comes from **accurate metric definitions, clear Ref ID organization, proper data alignment, and contextual presentation**. Mastering these principles helps you use Grafana effectively to track metrics and investigate incidents across logs and traces when needed.
