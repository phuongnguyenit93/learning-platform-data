# Limiting Series, Groups, and Information in Legends

## 1. Objective: Fewer Lines, More Actionable Information

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. Within the **Interface Design** chapter, this lesson focuses on **limiting the number of series, data groups, and information in legends** so dashboards stay legible, semantically accurate, and fast during investigations.

An “HTTP Requests” panel plotting every service, instance, region, route, and status simultaneously can render hundreds of lines alongside hundreds of legend entries. On-call engineers cannot tell whether checkout is failing, colors repeat, tooltips stretch offscreen, and queries slow down. The problem is not always a lack of compute resources: the design retained too many dimensions for the operational question.

The goal is not to draw fewer lines at any cost. The goal is to **choose just enough granularity to answer one question**, while preserving paths to detail through dashboard links, variables, Tables, Explore, logs, and traces. An overview chart typically needs few lines; a detailed investigation dashboard may need more groups, filtered first.

After this lesson, you can:
1. Distinguish raw time series, aggregated groups, data points, and legend entries.
2. Estimate label combination explosions while distinguishing source cardinality from series returned to a panel.
3. Use PromQL/LogQL to aggregate at the proper level before plotting.
4. Use Top N deliberately and recognize when Top N changes membership over time.
5. Design short, unique, distinguishable legends without losing essential scope.
6. Choose Table, Bar chart, Time series, Heatmap, or small multiples based on data shape.
7. Distinguish hiding legends/series in the UI from genuinely reducing queried data.
8. Evaluate trade-offs among clarity, performance, and the risk of hiding critical low-traffic groups.

> **Example scope:** Examples use hypothetical metric `http_requests_total` with labels `environment`, `service`, `region`, `route`, and `status`. Spring Boot/Micrometer systems may use `http_server_requests_seconds_count`, different labels, or other datasources. Inspect actual data in Explore. Legend, Query options, Transformations, and Field overrides UI may vary across Grafana versions.

## 2. Distinguishing “Series”, “Group”, and “Legend Entry”

| Concept | Definition | Example |
| --- | --- | --- |
| **Raw time series** | A metric name with one specific set of label values | `http_requests_total{service="checkout",instance="a",status="500"}` |
| **Query-aggregated group** | Result of `sum by` or another aggregation | One request rate line per service |
| **Displayed series** | A sequence of points over time plotted by the panel | Checkout line |
| **Legend entry** | Label identifying a series for the viewer | `checkout · 5xx` |
| **Sample/point** | One value at one timestamp | 10:05:00 → 12.3 req/s |
| **Field/data frame** | Structure received and processed by Grafana after query | One time field and multiple numeric fields |

A panel with 10 series × 600 points = 6,000 points. Another panel with 600 series × 10 points also = 6,000 points, yet the second is far harder to read because it forces viewers to distinguish 600 identities. Performance does not depend solely on total points: it also depends on raw series read by the backend, query complexity, transformations, refresh rate, and browser rendering.

**The number of series on a panel does not equal the number of series stored by Prometheus.** An aggregated query may return 8 lines even while the backend stores millions of series. Conversely, hiding lines in the UI does not guarantee the datasource processes fewer queried series.

## 3. Why Keeping Many Labels Causes Group Explosion

Suppose an HTTP metric has these dimensions:

| Label | Hypothetical Value Count |
| --- | ---: |
| `service` | 12 |
| `region` | 5 |
| `route` | 15 |
| `status` | 4 |
| `environment` | 2 |

If every combination exists, the theoretical maximum combinations:

```text
12 services × 5 regions × 15 routes × 4 statuses × 2 environments
= 7,200 combinations
```

This is an **illustrative upper bound**, not a guarantee of exactly 7,200 active series. Many routes do not exist on every service, and some statuses never occurred; metrics may also carry `method`, `instance`, or `exception` labels. Actual cardinality must be measured from live data.

If viewers only need traffic by service in one environment, the query returns at most 12 groups in this example. If they need environment-wide traffic, only one group is needed.

### 3.1. Three Distinct Costs

- **Source cardinality:** number of label combinations instrumented and ingested. Truly reducing this generally requires editing instrumentation/tags, relabeling, or intentional retention strategies.
- **Query cost:** number of raw series/samples the backend reads and aggregates; shrinking output series does not eliminate backend read cost.
- **Visual complexity:** number of lines/bars, legend entries, tooltip values, and cognitive load needed to make a decision.

Never say `sum by(service)` reduces stored series in Prometheus. It **reduces the granularity of the query output** used for display.

## 4. Ask Operational Questions Before Setting Limits

| Question | Granularity to Start With | When Deeper Investigation Is Needed |
| --- | --- | --- |
| Is production abnormal? | Single total RPS, error ratio, p95 | By service |
| Which service drives the error spike? | By service | By region/route |
| Which checkout route fails? | Checkout routes | By instance/status |
| Is one instance behaving differently? | By instance for one service | Logs/traces for that instance |
| Which region has issues? | By region | By service and region |
| Which dependency is slow? | By dependency | By operation/route |

A panel with 8–12 lines can still stay readable if names are short and lines separate clearly. A 3-line panel can still be unreadable if lines overlap heavily or have mismatched units. Use **5–10 lines as a starting guideline** for comparison charts, not a rigid Grafana limit.

When dozens or hundreds of groups must be shown, prefer Tables/Bar charts, split panels, conditional Top N, or drilldowns instead of cramming into one Time series.

## 5. Three-Tier Architecture: Overview → Breakdown → Detail

```mermaid
flowchart TD
    A["Overview: total RPS, error ratio, p95"] --> B["Breakdown: by service or region"]
    B --> C["Detail: routes or instances of selected service"]
    C --> D["Explore / Loki Logs / Tempo trace"]
    A --> E["Alert or annotation flagging spike"]
    E --> C
```

- **Overview:** “Is there a problem?” — very few lines, Stats, or meaningful trends.
- **Breakdown:** “Which part is impacted?” — along one clear dimension, such as service.
- **Detail:** “On which route/instance is it happening?” — add dimensions after filtering service/environment.
- **Explore:** “Which events and why?” — ad-hoc queries, logs, traces, and raw labels.

When building data links, preserve service, environment, region, and time range so on-call keeps context. Never dump every `route×instance×status` onto overview just to avoid creating a detail dashboard.

## 6. Reduce Series Directly via PromQL Aggregation

Suppose counter `http_requests_total` has labels `service`, `instance`, `region`, `route`, `method`, `status`, and `environment`. A raw query:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

can return hundreds or thousands of series. To view **RPS by service**:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

To view **total production RPS**:

```promql
sum(
  rate(http_requests_total{environment="prod"}[5m])
)
```

To view **RPS by region**:

```promql
sum by (region) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Labels listed in `by(...)` are the dimensions retained. Grouping by `service,region,route,status` can explode group counts. **Keep only labels meaningful to the panel's question.**

### 6.1. Rate First, Sum Second

Counters can reset when instances restart. The standard pattern:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Computes rate per individual series before aggregating, handling counter resets per counter. Do not treat `rate(sum(...)[5m])` as an equivalent alternative; that form is invalid on range selectors without a subquery and can corrupt reset semantics.

### 6.2. `by` vs. `without`

You can aggregate by listing labels to drop:

```promql
sum without (instance, pod, route, method, status) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

However, `without` preserves any unlisted label; if instrumentation adds a new label later, group counts can grow unexpectedly. For fixed service dashboards, `sum by(service)` controls output shape more predictably. Base aggregations on actual labels rather than guessing from examples.

## 7. Never Aggregate Semantically Incorrectly Just to Get Fewer Lines

### 7.1. Error Ratio by Service

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Numerator and denominator must share **the same service scope and time window**. Never average per-route error ratios to produce a service-wide ratio: routes carry different traffic volumes. When no 5xx series exists, the numerator may be absent; distinguish **0 errors**, **0 traffic**, and **lost telemetry** before rendering 0.

### 7.2. Histogram p95 Is Not the Average of p95s

For classic histograms with `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

`le` must be retained when summing buckets; output is one p95 series per service. Never take `avg` of per-instance p95s to infer service-wide p95. If the datasource uses native histograms or another schema, use the expression matching the actual metric type.

### 7.3. Do Not Plot Mixed-Unit Metrics on One Axis

Do not plot RPS, p95 seconds, and CPU percent as three lines on one axis and call it a “Health” panel. Differently scaled units mislead visually even with just three series. Split panels or configure deliberate separate displays/units.

## 8. Top N: Reducing Groups by Defined Ranking

Example Top 8 routes by RPS in production:

```promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

Top 8 routes for checkout:

```promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

State explicitly **Top N by RPS**, not merely “Top routes”. Top N by traffic differs from Top N by error count and Top N by error ratio. A route with 5 requests and 4 errors can be critical even if excluded from Top RPS.

### 8.1. Top N in a Range Query Can Produce More Than N Legend Entries

In a Prometheus range query, `topk(8,...)` is evaluated at **each timestamp**. Membership in the top 8 can change from step to step:
- 10:00: route A is in Top 8.
- 10:05: A drops out, B enters Top 8.
- 10:10: C enters Top 8.

Across the **entire time range**, the panel may show more than 8 route names in the legend, even though at most 8 are chosen per timestamp. Series may also render with gaps as they drop in and out of the ranking.

If you need a **fixed set of 8 routes across the whole window**, select candidates using an overall window / instant ranking query or an approved label list, then filter fixed series for the trend chart. Verify query logic and cost; plain range `topk` does not guarantee fixed membership.

### 8.2. Risks of Top N

- Small Top N can hide long-tail high-error groups.
- Traffic-only Top N can hide low-volume, high-error-ratio groups.
- Dynamic Top N shifts legend membership, making one route hard to track continuously.
- Top N at a single timestamp may misrepresent the whole incident window.

Supplement with total panels, error rate/error count, denominators, and drilldowns. Never use Top N to permanently suppress low-traffic yet SLO-critical services.

## 9. “Other” Group: Keep the Total While Reducing Displayed Labels

A panel showing only Top 5 routes hides traffic from remaining routes. To show total contribution, keep a separate total series or compute an **Other** group with clear scope.

Total production RPS:

```promql
sum(rate(http_requests_total{environment="prod"}[5m]))
```

Sum of Top 5 routes' RPS at each timestamp:

```promql
sum(
  topk(
    5,
    sum by (route) (
      rate(http_requests_total{environment="prod"}[5m])
    )
  )
)
```

Remainder:

```promql
clamp_min(
  sum(rate(http_requests_total{environment="prod"}[5m]))
  -
  sum(
    topk(
      5,
      sum by (route) (
        rate(http_requests_total{environment="prod"}[5m])
      )
    )
  ),
  0
)
```

Meaning: “all routes outside Top 5 **at the current timestamp**”. Membership in Other changes over time. Never call it a fixed route group. Subtraction is valid only with matching metric, scope, time range, unit, non-overlapping partitions, and no unexpected missing series. When auditing, compare the sum of parts against total; avoid using residuals to mask data mismatches.

## 10. Do Not Drop Critical Services Because of Low Traffic

10,000 requests with 100 errors (1%) differs from 5 requests with 4 errors (80%). Top N by RPS prioritizes throughput only, not impact or ratio reliability.

A balanced dashboard can include:
- **Traffic panel:** Top N RPS and total RPS.
- **Error count panel:** HTTP errors/s by service.
- **Error ratio panel:** 5xx percentage accompanied by denominator/sample count when volume is low.
- **Alerts/annotations:** surface SLO breaches regardless of legend rank.
- **Table:** requests, errors, ratio, p95, and service together in one row.

LogQL or traces help investigate causes, yet never put individual trace IDs into time series metric labels. A neat-looking dashboard that hides critical signals is broken.

## 11. Loki: Limiting Streams and Groups When Visualizing Logs

Loki stores log entries in streams distinguished by stream labels. To inspect checkout timeout logs:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

To plot timeout log lines rate by service:

```logql
sum by (service_name) (
  rate(
    {environment="prod", service_name=~".+"} |= "timeout" [5m]
  )
)
```

With many services, you can use Top N:

```logql
topk(
  5,
  sum by (service_name) (
    rate(
      {environment="prod", service_name=~".+"} |= "timeout" [5m]
    )
  )
)
```

**Semantics:** the result is **log lines/second**, not automatically equal to failed HTTP requests. One request can write multiple lines, and pipelines can drop logs. Filter by service/environment/time selectors first, then line filter and parse as needed.

Never group by `trace_id`, `request_id`, raw message, or user ID in an overview legend, as group count approaches event count. Reserve those IDs for Logs/Explore and trace drilldowns, not overview metric charts.

## 12. Tempo: Trace ID Is Not an Overview Plotting Dimension

Tempo trace view is built to inspect one trace with its spans and waterfall, not a panel with thousands of lines per trace ID.

If you want time series by service/dependency:
- Use Prometheus metrics instrumented at service boundaries.
- Or metrics from Tempo metrics-generator/service graphs if enabled in the live pipeline.
- If using supported TraceQL metrics, verify sampling, time range, retention, and schema before comparing to total requests.
- Group by service, dependency, or operation—not trace ID/span ID.

Trace ID is a **drilldown** key to a sample request. Found trace counts do not equal total request counts when tracing is sampled or query-limited.

## 13. Transformations and Joins Can Re-Inflate Group Counts

Queries are not the only source of excess groups. In Grafana, multiple query results can pass through Transformations such as `Join by field`, `Labels to fields`, `Group by`, `Partition by values`, `Reduce`, or `Organize fields`.

Examples:
- Query A returns 12 series by service.
- Query B returns 40 series by instance.
- Joining by service without accounting for multiple instances per service can create multiplied rows/fields or ambiguous combinations.
- `Labels to fields` can turn label values into columns, creating an overly wide Table.
- `Partition by values` can split one field's values into many series across categories.
- `Group by` with too many fields can recreate the very label cardinality the query aggregation removed.

Before adding a transformation, verify:
1. **Grain:** does one row/series represent a service, instance, route, or timestamp?
2. **Key:** are join fields unique within each dataset?
3. **Aggregation:** which question does the final grouping answer, and does it mix labels?
4. **Completeness:** are missing series/nulls converted to 0?
5. **Cardinality:** do row/field/group counts rise or fall after each transformation?
6. **Inspect:** does `Inspect → Data` (or equivalent) match expectations?

Whenever logic can be expressed cleanly via datasource aggregation, do it there before applying presentation transformations. **Hiding columns does not automatically reduce series returned by the backend.**

## 14. Legend: Distinguishable Without Redundant Metadata

A legend must answer: **“Which subject does this line belong to?”** You do not need to print the full label set when the panel title, variables, and context already establish scope.

Example for a panel titled **Production · HTTP 5xx by service**:

| Legend Entry | Assessment |
| --- | --- |
| `checkout` | Good if one line per service |
| `catalog` | Good if one line per service |
| `checkout · ap` | Good when region must be distinguished |
| `checkout /payments` | Good when filtered routes must be distinguished |
| `http_requests_total{environment="prod",service="checkout",instance="pod-734a...",region="ap",route="/payments",status="503"}` | Far too long for overview |
| `errors` and `errors` | Fails to distinguish two lines |
| `production checkout HTTP request error count rate` | Repeats scope already in title |

Guidelines:
- Strip shared constant metadata from each legend entry when the panel title already states it.
- Keep the **minimum labels needed to uniquely distinguish all remaining series**.
- Apply consistent naming rules across panels.
- Keep request IDs, trace IDs, long pod hashes, or sensitive data out of overviews unless needed.
- Place secondary metadata in panel descriptions, tooltips, or Explore links.
- Names must carry operational meaning, not just numbers or colors.

**Shortening names does not fix bad grouping.** If two series get identical aliased names, viewers remain confused even if the legend looks tidy.

## 15. Query Legend Alias, Field Display Name, and Collision Risk

Suppose PromQL returns multiple series by service and region:

```promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

In the Prometheus query editor's Legend/Alias field, where Grafana label templating is available, a helpful alias is:

```text
{{service}} · {{region}}
```

If the query already aggregated `sum by(service)` returning one series per service, a shorter alias works:

```text
{{service}}
```

Grafana Field options can use **Display name** with field variables in supported contexts, such as:

```text
${__field.labels.service}
```

Or:

```text
${__field.labels.service} · ${__field.labels.region}
```

These two mechanisms differ: **Prometheus query Legend alias** uses label placeholders like `{{service}}`; **Display name** uses Grafana field variables against panel/dataframe fields. Check exact option names and interpolation behavior in your Grafana version.

### 15.1. If Two Regions Exist, Do Not Label Both “checkout”

Aggregated raw results:
- `service="checkout",region="ap"`
- `service="checkout",region="eu"`

If the alias is only `{{service}}`, both series get named “checkout”. This creates a **legend collision**: tooltips/legends become ambiguous and can cause wrong conclusions.

Two fixes:
- If region is unnecessary: change the query to `sum by(service)` and draw one checkout line.
- If region is needed: keep `sum by(service,region)` and alias `{{service}} · {{region}}`.

Verify **one legend entry maps to one distinct series**. A short yet non-unique alias is still a design bug.

## 16. Legend Mode, Placement, and Calculations

Time series and certain Grafana visualizations can offer:
- Show/hide legend.
- **List** or **Table** mode.
- Placement at bottom or right.
- Calculations such as `Last`, `Last non-null`, `Min`, `Max`, `Mean`, `Total`.
- Sorting by series name or calculation where supported by the UI.

Practical guidelines:

| Series Count and Goal | Legend |
| --- | --- |
| Single line, clearly stated in panel title | Can hide legend |
| 2–5 lines, short labels | List at bottom or right |
| 6–12 lines, comparing current values | Table with Last/Max as appropriate |
| Dozens of ranked groups | Switch to Table/Bar chart instead of an endless legend |
| Small screens | Reduce groups, shorten labels, test placement |
| Multiple series requiring distinction | Never hide legend unless other labels/interactions replace it |

There is no rigid cutoff. A 12-row legend table may fit a wide desktop monitor yet consume most panel height on a laptop or mobile viewport.

### 16.1. Calculations Are Not Interchangeable

- `Last`: final value at range end per data/renderer. Distinguish from Last non-null.
- `Max`: highest point in the time range, not p95.
- `Mean`: average of returned data points; not necessarily weighted by request volume.
- `Total`: sum of data points; if each point is req/s, summing points **does not equal HTTP request count** and depends on step/sampling/window.

Select 1–2 calculations that genuinely aid decisions. Enabling Min/Max/Mean/Total/Last on dozens of series simply moves clutter from the chart into the legend.

### 16.2. Legend Sorting

Sorting helps viewers spot outliers quickly—for instance, Table mode sorted descending by Max to find spikes, or by Last to find currently hot services. However, **legend sorting is not equivalent to datasource Top N**. A sorted legend can still contain hundreds of entries; the backend query does not shrink just because the UI sorts it.

## 17. Hiding Legends or Fields Does Not Reduce Cardinality

There is a clear difference between:
1. Hiding the legend display.
2. Hiding one or more series from rendering.
3. Not querying unnecessary series.
4. Not ingesting high-cardinality labels at the source.

Actions 1–2 are primarily UI choices; action 3 affects queries; action 4 requires instrumentation/pipeline changes. They are not equivalent.

Example:
- Query returns 400 series.
- Designer uses an Override/Transformation to hide 390 series and keep 10.
- The backend **may** still have read and returned all 400 series before Grafana filtered them, depending on query/transform execution.
- Switching PromQL to `sum by(service)` or filtering labels at the source genuinely reduces output series and transfer size.

Recommended order:
1. Set proper datasource, time range, environment, and service.
2. Aggregate/filter in the query at the right level.
3. Use Top N, variables, or recording rules when justified.
4. Change visualization if groups remain numerous.
5. Finally polish legends, overrides, and tooltips.

Never use a Hide toggle and claim you optimized Prometheus cardinality.

## 18. Switch Visualizations When Many Groups Must Remain

| Data/Question | Suitable Visualization | Reason |
| --- | --- | --- |
| Trends for a few services | Time series | Easy comparison over time |
| Top 20 routes at a point in time | Bar chart or Table | Rankings read cleaner than 20 lines |
| 100 services × multiple KPIs | Sortable/filterable Table | Preserves detail without 100 overlapping lines |
| Latency distribution across buckets | Heatmap when metric/schema fits | Shows distribution over time |
| Each service needs its own trend | Repeated panels/small multiples | Avoids overlap in one chart |
| One or a few summary statuses | Stat/Gauge | Highlights headline outcomes |
| Many log lines | Logs panel/Explore | Reads events in native data shape |
| One specific trace | Tempo trace view | Shows spans/waterfall |

Do not feed arbitrary raw categories into a Heatmap and call it “latency distribution”. Heatmaps make sense when bins/buckets, units, and time are defined properly. When comparing error ratios across services, a Table with requests, errors, and ratio is often far more useful than a dense line chart.

## 19. Color, Line Style, Tooltips, and Accessibility

Do not expect 30 distinct colors to separate 30 services. Colors repeat or blur together, especially for viewers with color vision differences.

Best practices:
- Keep colors consistent for key series across panels where feasible.
- Do not encode Firing/Normal by color alone; include text, thresholds, line styles, or annotations.
- Ensure sufficient contrast across light/dark themes.
- Avoid ultra-thin lines or faint fills that hide outliers.
- To highlight a critical service, use a deliberate Field override and clear title.
- Stack series only when **the sum of groups is meaningful**; never stack p95 latencies or error ratios as parts of a whole.
- Tooltips must show distinct series names, accurate units, and timestamps.

Test on laptop and mobile screens if on-call engineers use both. A panel that looks clean in a desktop screenshot can have its legend swallow the plot area in a multi-column layout.

## 20. Dashboard Variables and “All” Can Trigger Group Explosions

Variables like `environment`, `service`, `region`, and `instance` make dashboards reusable; yet selecting All across multiple dimensions simultaneously can explode query groups.

Example by service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}",
    region=~"${region:regex}"
  }[$__rate_interval])
)
```

When designing:
1. Pick sensible defaults: a primary service or environment, not always All.
2. Enable multi-value only when multi-item comparison is an actual task.
3. Verify regex formatting and query preview under multi-value and All selections.
4. Never let All both select every service and retain `instance×route×status` on an overview.
5. Ensure panel titles/descriptions clarify active scope.
6. Test queries across 15m, 6h, and multiple selected variables.
7. Never treat variable filters as security boundaries; datasource/tenant permissions must be enforced independently.

A variable selecting 50 services does not necessarily yield 50 lines if the query runs `sum(...)`, yet a variable selecting just one service can still yield hundreds of lines if grouped further by `instance×route`.

## 21. Max Data Points, Step, and Refresh Do Not Replace Series Limits

Grafana Query options may include:
- `Max data points`.
- `Min interval` or query step.
- `$__interval` / `$__rate_interval`.
- Dashboard auto-refresh.
- Relative time or time shift.

These settings control **points over time, query window, and execution frequency**, not **the number of distinct series identities**.

```text
10 series × 2,000 points =  20,000 points
10 series ×   400 points =   4,000 points

400 series × 400 points  = 160,000 points
```

Lowering Max data points avoids drawing too many points, yet 400 legend names are still 400 identities. The backend may still read vast raw series before aggregating. Raising query timeouts or result limits is no substitute for sound query design.

Watch out for:
- Overly large steps masking short spikes.
- Rate windows needing enough samples relative to scrape interval.
- Overly fast refresh re-running queries before new samples arrive.
- Long time ranges + many labels + many panels multiplying load.
- Transfer limits not fixing high-cardinality tags at the source.

Optimization balances **group count, point count, time range, and query cost**, not just one toggle.

## 22. Measure Before and After: Evidence Over Intuition

Before changing a panel, record:
- Operational purpose/question.
- Metric/datasource and filters.
- Series/query result count and legend entry count.
- Time range, query step, and point count.
- Query duration, response size, errors, or partial results where exposed.
- Whether the affected service/region is visible.

After editing:
- Compare **total RPS** before/after if measuring the same quantity.
- Check outliers and critical groups.
- Verify units and scope did not shift unintentionally.
- Test single/multi/All variables.
- Test long/short time ranges and narrow panel widths.
- Use Inspect → Data / Query Inspector or equivalent.

Do not “optimize” a panel from 400 lines down to 5 lines if the dropped 395 lines are where errors occur. Keep Tables, Alerts, and drilldowns covering the remaining data.

## 23. Case Study: 7,200 Combinations Replaced by Four Clear Answers

A hypothetical system has 12 services, 5 regions, 15 routes, 4 status groups, and 2 environments. A raw query can yield up to 7,200 combinations if all exist.

**Problem:** the dashboard plots every combination; the legend scrolls endlessly; colors repeat; on-call struggles to see checkout failing in a specific region; selecting All slows queries further. The previous author simply hid the legend instead of reducing groups.

### 23.1. Panel A — Production Request Rate by Service

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

In this example, at most 12 lines by service. Legend alias `{{service}}`. This gives a traffic overview, not proof that services are healthy.

### 23.2. Panel B — Production 5xx Rate by Service

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

A service emitting no 5xx series may not appear on this panel. Do not assume zero errors if telemetry is missing. Cross-check with total requests/availability panels.

### 23.3. Panel C — Checkout Top 5 Routes by RPS

```promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

This panel only identifies high-traffic routes. To find failing routes, build a separate Top N **by error count** or a Table with count/rate/error ratio.

### 23.4. Panel D — Checkout 5xx Ratio by Region

```promql
100 *
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Suppose at most 5 regions exist. If the error numerator is missing, series may be empty; inspect errors, requests, and telemetry to distinguish. Legend needs only `{{region}}` because service and environment are already clear in the title.

### 23.5. Why This Layout Works Better

- A answers traffic by service.
- B surfaces absolute 5xx rate by service.
- C highlights checkout's primary routes.
- D isolates the affected region.
- Each panel has a group count tied to its question and concise legends.
- From relevant panels, on-call opens Tables, Explore, Loki Logs, or Tempo traces.

Top N remains a filter that can hide the long tail; keep totals/errors panels, alerts, and drilldowns. The goal is **investigatability**, not merely the smallest series count.

## 24. Lab: Reducing Series Without Losing Signals

Perform this in a Grafana sandbox or editable dashboard copy. Use only authorized datasources and data.

### Step 1 — Verify the Real Schema

Open Explore and select Prometheus. Inspect actual request counter metrics and labels. With Spring Boot/Micrometer, the metric may be `http_server_requests_seconds_count` rather than `http_requests_total`. Note exact label names for service/environment/route/instance/status.

### Step 2 — Measure Raw Query Baseline

```promql
rate(http_requests_total{environment="prod"}[5m])
```

Record series count, legend entries, query duration/time range, and readability. Avoid overly long ranges if raw series count is huge.

### Step 3 — Aggregate by Service

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Compare group count before/after. At matching timestamps, the sum of service rates should align with total rate for the same scope if no observations are lost or double-counted.

### Step 4 — Add Only the Dimension Needed for the Question

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Evaluate whether the added group count fits the regional comparison goal. If only region is needed, `sum by(region)` suffices.

### Step 5 — Test Top N and Time Ranges

Run Top 5 checkout routes by RPS. Switch time range from 15m to 6h. Observe total legend entries; explain why they can exceed 5 as membership shifts across steps.

### Step 6 — Compare Against Total and Other

Use identical metric/filters/window to compute Top 5 sum and total. If adding Other, verify residuals are not negative due to logic bugs and recognize Other represents non-Top-5 routes **at each timestamp**.

### Step 7 — Fix Legends

Set panel title `Checkout · RPS by region`. If output is by region, alias `{{region}}`; if output is service+region, alias `{{service}} · {{region}}`. Check for collisions and overly long names.

### Step 8 — Test Legend List/Table

Compare List/Table legend modes, Bottom/Right placement, and Last/Max calculations. Pick 1–2 genuinely helpful calculations. If the legend consumes most of the panel height, reduce groups or change visualizations.

### Step 9 — Try Table and Bar Chart

For many routes, switch to Table or Bar chart sorted by RPS, errors, or error ratio. Inspect denominators and statuses. Explain why tabular ranking reads cleaner than 40 lines in one panel.

### Step 10 — Test Variables and Small Screens

Select one service, multiple services, then All. Switch between 15m and 6h. Compare series/legend counts, query duration, and space taken by the legend. Do not mistake reducing Max data points for reducing label count.

### Step 11 — Connect Logs/Traces

From a service with elevated 5xx, open Loki Logs filtered by service/time; note explicitly that Loki counts/rates represent **log lines**, not automatically requests. If logs carry trace IDs, open a Tempo trace to inspect dependency spans. Never plot a line per trace ID.

### Step 12 — Save and Verify

Save the dashboard according to permissions. If managed via provisioning/Git, update source files through the proper workflow or work on a copy. Reload and verify queries, labels, units, titles, legends, links, and variables; ask someone else to identify the failing service without prior explanation.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Plotting raw counter across all labels | Hundreds/thousands of series | Aggregate `sum by` needed dimensions |
| Keeping `instance×route×status` on overview | Legend overload | Separate overview from detail |
| Picking Top N by traffic to find errors | Hides low-volume high-error groups | Include absolute errors/ratio/denominator panels |
| Assuming range `topk(5)` creates only 5 legend names | Membership shifts per step | Pin candidates or document dynamic Top N |
| Only hiding the legend | Lines become unidentifiable | Reduce groups or provide alternative labels |
| Hiding fields thinking backend is lighter | Query can still be expensive | Aggregate/filter at the datasource |
| Aliasing only `service` when grouped by region | Multiple lines share identical name | Aggregate or include region in alias |
| Keeping full label set in legend | Text overflows | Retain only distinguishing dimensions |
| Enabling too many legend calculations | Legend crowds out chart | Keep only meaningful Last/Max |
| Averaging per-instance p95s | Incorrect service latency | Aggregate buckets before quantile |
| Counting Loki log lines as requests | Wrong grain | Use HTTP metrics or label as log lines |
| Putting trace ID in metric label | Extreme cardinality | Use trace ID only for drilldown |
| Reducing Max data points instead of series count | Legend still huge | Reduce group count in query |
| Relying only on colors for many series | Poor accessibility | Legends/line styles/tooltips and fewer groups |
| Selecting All makes query too broad | Slow queries, messy legends | Sensible defaults, filters, and drilldown |
| Other uses different filters/window than Top N | Totals mismatch | Share metric, scope, and units |
| Over-aggregating hides regional failures | Lost localization | Enable drilldown along the right dimension |
| Not comparing totals before/after | Risk dropping signals | Cross-check totals and alerts |

## 26. Pre-Publish Dashboard Checklist

- [ ] Panel answers **one clear operational question**.
- [ ] I distinguish raw series, post-query series, legend entries, and points.
- [ ] I know which labels increase cardinality at the source.
- [ ] Query aggregates at the right level; every label in `by` is justified.
- [ ] Counters apply `rate/increase` properly before aggregating.
- [ ] Error ratios share numerator/denominator scope; ratios are not averaged.
- [ ] Histogram p95 is computed after aggregating buckets with `le`.
- [ ] Differently scaled units are not mixed onto one axis.
- [ ] Top N states N, ranking metric, and time range.
- [ ] I understand range `topk` can produce more than N legend entries.
- [ ] Critical low-traffic groups are not neglected.
- [ ] Other (if used) shares scope/window/unit and notes dynamic membership.
- [ ] Legends are short, avoid repeating shared metadata, and have no duplicates.
- [ ] Legend calculations include only 1–2 useful values.
- [ ] Hiding legend/fields is not treated as reducing source cardinality.
- [ ] Checked colors, line styles, contrast, and small screens.
- [ ] Multi/All dashboard variables do not unintentionally widen queries beyond purpose.
- [ ] I distinguish reducing Max data points from reducing series count.
- [ ] Tables, drilldowns, and Explore provide access to aggregated/hidden groups.
- [ ] Loki log lines and Tempo traces are not mistaken for request counts.
- [ ] Used Inspect/Query Inspector to verify before/after and compare totals.
- [ ] Dashboard Save/reload preserves accurate queries, aliases, units, and links.

## 27. Self-Assessment Questions and Guiding Answers

**Question 1 — Cardinality:** There are 12 services, 5 regions, 15 routes, 4 statuses, and 2 environments. What is the maximum number of combinations? Does every combination definitely produce a series?

**Question 2 — Aggregation:** Why is `sum by(service)(rate(http_requests_total[5m]))` generally better than raw `rate(http_requests_total[5m])` for an overview?

**Question 3 — Top N:** Why can `topk(5, ...)` in a range query create more than 5 names in the legend?

**Question 4 — Backend:** Does turning off the legend or hiding a field guarantee fewer Prometheus stored series or lighter query load?

**Question 5 — Alias:** Query groups by `service,region` yet alias is only `{{service}}`. What goes wrong and how do you fix it?

**Question 6 — Errors:** Why doesn't Top 5 routes by RPS replace Top 5 by error ratio or error count?

**Question 7 — Histogram:** Why is `sum by(le,service)(rate(bucket[5m]))` needed before `histogram_quantile` for service p95?

**Question 8 — Visualization:** You have 100 services and need to compare requests, errors, and p95. Is a 100-line chart or a Table better?

**Question 9 — Resolution:** You lowered Max data points from 2,000 to 300, yet still see 400 legend entries. What did you reduce, and what remains unsolved?

### 27.1. Guiding Answers

1. At most **7,200 combinations**, though many combinations lack observations so actual series may be fewer—or more if other dimensions exist.
2. The aggregated query strips extra dimensions, yielding one group per service and directly answering the service-level question.
3. `topk` selects 5 at **each timestamp**; membership shifts, so the union across the full range can exceed 5.
4. No. Hiding legends/fields is mainly a UI decision; source cardinality and backend query work may stay unchanged.
5. Different regions of the same service share identical names. Either aggregate `sum by(service)`, or keep region and alias `{{service}} · {{region}}`.
6. A low-traffic route can still suffer a high error ratio; inspect absolute count, denominator, and error ratio rather than traffic alone.
7. Bucket counters are aggregated to represent the service-wide distribution; averaging per-instance p95s does not yield service p95.
8. A sortable/filterable Table clearly presents many rows/KPIs; open a specific service for trends or small multiples. A 100-line chart is unreadable.
9. You reduced **temporal point resolution**, not **series identity count**; aggregate, filter, use meaningful Top N, or switch visualizations.

**Key Takeaway:** **limiting series, groups, and legend clutter is a data-semantics decision before it is an aesthetic decision**. Start from the operational question, aggregate at the right level in the datasource, apply Top N with well-understood limits, keep legends short yet unique, and provide drilldowns for deeper detail. A great dashboard helps on-call spot anomalies immediately and reach exact evidence, not draw the maximum number of lines.
