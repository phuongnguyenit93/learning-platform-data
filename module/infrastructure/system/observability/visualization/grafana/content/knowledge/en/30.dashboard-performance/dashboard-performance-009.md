# Distinguishing Slow Backends from Slow Browser Chart Rendering

A slow-loading Grafana dashboard does not mean every query is slow. Viewers may wait because **Prometheus/Loki/Tempo takes long to execute queries**, the Grafana backend lags processing or proxying responses, the network transfers oversized payloads, or **the browser spends too long turning results into charts**. These causes can overlap, yet each demands a different fix. Adding Grafana CPU will not cure high PromQL cardinality; optimizing PromQL will not speed up browser rendering if a panel still plots thousands of series.

This lesson belongs to the **Dashboard Performance** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** for incident analysis. The focus here is measuring and classifying latency from query to render, pinpointing bottlenecks with evidence, and optimizing the right layer.

> **Principle:** Measure **query time**, **response size/rows**, **network time**, and **browser render time** separately. Never pick fixes based on a vague feeling that “Grafana is slow.”

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the stages from dashboard request to panel rendering.
2. Distinguish datasource/backend latency, Grafana server latency, network latency, and frontend browser latency.
3. Use Panel Inspector/Query Inspector to read query duration, query count, rows, and errors.
4. Use browser Developer Tools to inspect network waterfalls, response sizes, scripting, layout, paint, and memory.
5. Quantify the impact of panel count, query count, refresh interval, and concurrent viewers.
6. Optimize PromQL cardinality, aggregation, time range, and recording rules.
7. Optimize LogQL/TraceQL via scope filters, time ranges, selective parsing, and result limits.
8. Tune **Max data points**, **Min interval**, `$__interval`, and `$__rate_interval` with intact semantics.
9. Shrink data volumes the browser must receive, transform, and draw.
10. Distinguish a slow individual panel query from a dashboard overloaded by concurrent panels.
11. Evaluate query caching and freshness trade-offs per supported edition/datasource.
12. Use variables, repeated panels, and dashboard links to navigate without uselessly multiplying queries.
13. Verify before/after optimizations under identical time ranges, filters, users, and load.
14. Write performance conclusions backed by measurements and acceptance criteria.

## 2. Latency Map: Where Does Data Travel?

When opening a dashboard, the browser fetches UI assets and panel definitions, then dispatches query requests to Grafana. Depending on datasource type and plugin configuration, queries may proxy through Grafana's backend or follow plugin-specific paths. The source backend executes queries and returns results; Grafana forwards data frames to the browser; the browser applies presentation settings, transformations/field options as configured, and renders the visualization.

```mermaid
flowchart LR
    A["Browser: opens dashboard"] --> B["Grafana: dashboard/API"]
    B --> C["Panel query requests"]
    C --> D["Grafana datasource plugin/proxy"]
    D --> E["Prometheus / Loki / Tempo"]
    E --> F["Query execution + response"]
    F --> G["Grafana response/data frames"]
    G --> H["Network transfer"]
    H --> I["Browser: transform / reduce / render"]
    I --> J["Panel rendered"]
    J --> K["User interaction"]
```

Timings can be grouped into layers:

| Layer | Components | Symptoms |
|---|---|---|
| **Query/backend** | Prometheus/Mimir/Loki/Tempo query engine, plugin/backend work | Query Inspector shows high query duration |
| **Grafana server** | HTTP/API, datasource proxy, plugin processes, queues/concurrency | Overall request slow despite low backend query time |
| **Network** | VPN, proxy, TLS, bandwidth, packet loss, response payloads | Slow Waiting/TTFB or content download |
| **Browser frontend** | Parsing JSON/data frames, transformations, React/render, canvas/DOM, layout | Fast queries/responses yet high scripting/render CPU |
| **Aggregate** | Many panels/queries and many viewers | Individual panel is fast yet full dashboard loads slowly |

This is an **analytical model**; not every deployment has identical process boundaries. Some datasource plugins query directly from the browser; others route through the backend. Confirm datasource mode and plugin before inferring.

### 2.1. Same Symptom, Different Root Causes

**Case A — Slow backend**

- Query Inspector reports Prometheus query took 8 seconds.
- Browser receives response promptly once the query completes.
- Response is only a few hundred KB.
- Browser CPU stays low.

Prioritize inspecting PromQL, cardinality, range, recording rules, query concurrency, and Prometheus/Mimir health.

**Case B — Slow browser rendering**

- Query Inspector reports 400 ms.
- Response carries 15,000 series and many data points.
- Browser CPU spikes; tab stutters on hover/zoom.
- One Table/Time series panel takes seconds to draw.

Prioritize cutting series/rows/points, simplifying transforms, and adjusting visualization.

**Case C — Slow network**

- Backend query completes in 500 ms.
- Query Inspector shows fast response generation.
- Network waterfall shows multi-second transfer/download.
- Browser downloads large payloads over VPN/proxy.

Prioritize cutting payload size and checking network/proxy paths rather than rushing to scale Prometheus CPU.

## 3. Measure Before Optimizing

### 3.1. Record a Reproducible Baseline

Before editing a dashboard, capture:
- Grafana version, datasource plugin/version, and backend type.
- Dashboard UID, panel ID, query refID.
- Time range, timezone, variables, panel overrides, and refresh interval.
- User/role, browser/version, machine, and network path used to test.
- Panel count, queries/panel, frame/series/row counts, response sizes.
- Time to open the dashboard and time until key panels finish rendering.
- Measurements across multiple runs under equivalent conditions.

Do not compare dashboard A on Last 15m against dashboard B on Last 30d and blame code. Do not compare a Viewer over VPN against an Admin on local LAN without recording conditions.

### 3.2. Panel Inspector and Query Inspector

Depending on Grafana version, open panel menu **Inspect** or **Query inspector**. Tabs may include:
- **Stats:** query duration, query count, and returned rows/series.
- **Query:** request sent to datasource and response.
- **Data:** raw data/data frames post-query and after applied transformations.
- **Error/Notices:** errors and warnings.
- **JSON:** panel model and data frame structure.

Use these metrics to ask:
1. How many requests/queries were sent?
2. Which query took the longest?
3. How many rows/series did each query return?
4. Is any response unexpectedly huge?
5. Do queries return quickly while data frames/transforms/rendering drag?

Inspector may not show every tab for every panel/datasource. Query duration does not necessarily equal total time until the user sees the panel; it is typically one segment of the pipeline.

### 3.3. Browser Developer Tools

Open browser Developer Tools on a test dashboard:
- **Network:** inspect request waterfall, status, waiting/TTFB, content download, response size, and request counts.
- **Performance:** record during dashboard open or variable switch; inspect scripting, long tasks, layout, and paint.
- **Memory:** observe heap/retained objects on dashboards with many series or frequent refreshes.
- **Console:** check JavaScript/plugin errors; do not blame every warning for performance issues.

If DevTools cannot be used in production, run on staging with an equivalent dashboard and representative dataset.

### 3.4. Per-Panel Timing Table

You can compile a table:

| Panel | Query duration | Rows/series | Response size | Browser render | Initial Conclusion |
|---|---:|---:|---:|---:|---|
| RPS by service | 0.4 s | 25 | 90 KB | 0.2 s | Normal |
| Top routes | 3.8 s | 12,000 | 8 MB | 1.6 s | Large query and payload |
| Logs errors | 0.7 s | 200 | 1.1 MB | 0.4 s | Check payload |
| p95 latency | 0.5 s | 30 | 120 KB | 0.2 s | Normal |

Numbers above are **purely simulated data** illustrating classification, not a Grafana benchmark.

### 3.5. Do Not Confuse Single-Query Time with Full Dashboard Time

If 20 panels load in parallel, each taking 500 ms does not mean the dashboard finishes in 500 ms. User-perceived time also depends on:
- Concurrent request count and browser/server concurrency caps.
- Panels waiting on other panels or variables.
- Datasource/plugin rate limits and queues.
- Largest payload and slowest-rendering panel.
- Browser CPU, memory, and network.
- Query variables or dashboard links resolving ahead of panels.

A panel that is fast in isolation can still contribute to a slow full dashboard when loaded concurrently alongside many others.

## 4. Bottleneck Identification Matrix

| Measured Evidence | Suspected Layer | What to Do First |
|---|---|---|
| High Query Inspector duration | Datasource/query/backend | Simplify query, scope labels/time, inspect backend |
| Low query duration, huge rows/series in response | Cardinality/payload | Aggregate, Top-K, Max data points, filter fields |
| Fast query, small response, high browser scripting | Frontend rendering/transforms | Reduce panel complexity, transforms, plugins |
| Fast query yet slow Network download | Network/payload/proxy | Compress/shrink response, check VPN/proxy/bandwidth |
| Full dashboard slow, single panels fast | Concurrency/panel count/refresh | Trim queries, sensible refresh, split dashboards |
| Slow only on initial open | Cold cache, plugin init, browser cache, backend warm-up | Compare first vs. repeat loads and cache behavior |
| Slow on every refresh | Query/refresh cadence/concurrency | Check refresh, caching, recording rules |
| Only one datasource slow | Specific datasource/plugin/backend | Measure Prometheus/Loki/Tempo separately |
| Slow only for Viewer | Different RBAC/proxy/tenant path or network | Compare permissions, request paths, datasource access |
| Slow only on long time ranges | Data volume/series/step/retention | Increase interval, narrow scope, pre-aggregate |

**No single millisecond threshold fits every system.** Set dashboard UX SLOs based on criticality, workload, viewer count, and network; compare baselines under matching conditions.

## 5. Dashboard Complexity: Panels, Queries, and Refresh

### 5.1. Panel Count Is More Than Boxes on Screen

Each panel can trigger multiple queries, expressions, and transformations. Total load grows roughly with:
- Visible panels.
- Queries per panel.
- Refresh frequency.
- Concurrent viewers.
- Variable queries running on load or variable changes.
- Repeated panels instantiated from variable values.

Illustrative example: 24 panels × 2 queries each × 15s refresh × 10 concurrent viewers creates substantial backend load. Not every query runs strictly serially; concurrency and caching shape actual load.

### 5.2. Choose Refresh Intervals by Operational Need

Never set 1–5s refreshes merely because a dashboard is “monitoring.” Ask:
- How quickly must on-call spot a change?
- What is the real datasource ingest/scrape interval?
- How long do queries take, and can refreshes overlap?
- How many concurrent viewers watch it?
- Does the dashboard run costly log searches or trace queries?

If metrics scrape every 15 seconds, a 1-second refresh usually adds no new information while multiplying requests. For near-realtime incident dashboards, pick a cadence the backend handles cleanly and measure load before rollout.

### 5.3. Remove Panels Without Decision Value

- Keep Overview/RED at the top of the dashboard.
- Move rarely used details to drilldown dashboards.
- Remove duplicate queries/panels.
- Use dashboard links and variables to slice by service/region instead of cloning dozens of copies.
- Use collapsed rows for infrequent investigative sections where suitable; note panels inside collapsed rows may still execute depending on state/version/config.
- Clean up unused experimental dashboards to avoid sprawl.

### 5.4. Variable Queries Also Consume Resources

Variables pulling services/namespaces/pods from datasources fire extra queries on load or parent changes. Avoid:
- Querying values on ultra-high-cardinality labels unnecessarily.
- Refreshing variables on time range change when lists rarely shift.
- Overly broad regexes or deep chained variables causing extra round-trips.
- Repeated panels duplicating costly queries per value.

Use bounded-cardinality labels (`team`, `service`, `environment`), restrict options where possible, and align variable refresh modes with real needs.

### 5.5. Concurrent Viewers

Backend load is never just one person:
- A 10-query dashboard refreshing every 30s might feel light for one Viewer.
- Multiple teams opening it on NOC walls multiply queries.
- All-day TV/wallboards keep sessions open 24/7.
- External/shared links or public dashboards can spike traffic unexpectedly.

For critical dashboards, measure peak concurrent viewers and query rates instead of benchmarking solely on the author's laptop.

## 6. Optimizing Prometheus Queries: Fetch Only What Needs Plotting

### 6.1. Cut Cardinality Right in the Query

Prometheus series counts grow with label combinations. A metric carrying service, pod, route, method, status, and customer ID can produce millions of series. A panel needing only RPS by service should never pull thousands of pod/request-level series to aggregate in the browser.

Unoptimized query:

```promql
rate(http_server_requests_total[5m])
```

With thousands of label combinations, this returns thousands of series.

Aggregated by service:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

This returns far fewer series matching “RPS by service.” For Top routes dashboards, keep only needed analytical dimensions:

```promql
topk(
  10,
  sum by (service, route) (
    rate(http_server_requests_total[$__rate_interval])
  )
)
```

`topk` caps returned series in final output, yet the backend still evaluates the inner expression. If the input expression is too costly, use pre-aggregation/recording rules or adjust the metric contract.

### 6.2. Filter Early and Avoid Broad Matchers

- Apply environment/service/cluster selectors directly in the query.
- Avoid needless regexes, especially catch-all matchers matching nearly every series.
- Never query entire namespaces/pods when a panel needs one service.
- Avoid raw URLs/request IDs as metric labels.
- Avoid grouping by high-cardinality labels without a clear operational question.
- Use dashboard variables to bound scope, verifying `All` values do not widen unexpectedly.

### 6.3. Aggregate with Intact Semantics

Optimization does not mean collapsing everything into one line. Pick grouping labels per question:
- Overview: by service/environment.
- Drilldown: by route/status.
- Instance diagnostics: by pod/node when genuinely needed.

For example, p95 from classic histograms requires aggregating bucket rates before computing quantiles:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
```

Never average per-pod p95 values to represent service p95. Keep `le` inside aggregation; dropping `le` breaks histogram quantiles.

### 6.4. Use Recording Rules for Repeated Heavy Queries

When many dashboards repeatedly evaluate the same expression:
- Define Prometheus recording rules with clear names and labels.
- Precompute RPS/error ratios/latency buckets suitably.
- Query recorded metrics on dashboards instead of repeating heavy math.
- Version-control, review, and test rules.
- Weigh recording interval, freshness, and cardinality.

Recording rules shift compute to periodic evaluation. They are not free: they cost storage for new series, rule evaluation capacity, and careful label design.

### 6.5. Limit Time Range and Resolution

A 30-day query reads vastly more data than a 15-minute query. Overviews rarely need per-scrape resolution:
- Match time range to operational question.
- Use larger intervals/min steps for multi-day/week trends.
- Use shorter drilldown panels to inspect spikes.
- Avoid one identical query resolution across vastly different ranges.
- Clearly note resolution when showing downsampled data.

### 6.6. Avoid Overusing Subqueries and Joins

Subqueries, regex label matchers, chained binary joins, and complex vector matching escalate cost. Before using them:
1. Run sub-expressions in Explore.
2. Measure query duration and series counts.
3. Evaluate precomputing via recording rules.
4. Keep needed join keys and avoid joining on high-cardinality labels.
5. Verify semantics stay unchanged post-optimization.

## 7. Query Options: Max Data Points, Min Interval, and Interval Variables

Grafana can adapt query resolution automatically based on time range and panel width. This is one of the strongest optimization levers for time series.

### 7.1. Max Data Points

**Max data points** caps returned data points per series where supported by the datasource. Its default typically tracks panel pixel width, since a chart cannot usefully render tens of thousands of distinct points inside a few hundred pixels.

Benefits:
- Cuts samples sent to the browser.
- Shrinks payloads and rendering work.
- Smooths noisy lines over long ranges.

Trade-offs:
- Lower resolution can hide brief spikes.
- Can alter reducer/Stat or transformation outputs when data points downsample.
- Fullscreen view widths differ from grid views, changing resolution if left automatic.

When calculations require consistent results between grid and fullscreen views, test pinning fixed Max data points or Min interval.

### 7.2. Min Interval / Min Step

**Min interval** sets a lower bound on spacing between query evaluation points, usually tied to scrape interval and desired detail. For instance, if Prometheus scrapes every 15s, querying at a step below 15s rarely yields useful new samples.

For long-term trend dashboards, raising Min interval above scrape interval (e.g., 1m or 5m) helps, provided brief spikes are not lost. In Prometheus, Min interval maps to Min step sent on range queries.

### 7.3. Distinguish `$__interval` and `$__rate_interval`

- **`$__interval`**: interval computed by Grafana from time range and Max data points/panel width; fits display-aligned bucketing/aggregation.
- **`$__rate_interval`**: range tailored for Prometheus `rate()`/`increase()` accounting for scrape interval/min step per Grafana logic.

Rate query example:

```promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
```

Chart-resolution grouping example:

```promql
sum by (service) (
  increase(http_requests_total[$__interval])
)
```

These carry distinct semantics. Never swap every range selector to `$__interval` just to trim cost; overly short rate windows lack samples, while overly long ones smooth away spikes.

### 7.4. Pin Resolution When Reducers Need Consistency

If a Stat panel computes Last/Mean/Max over a series whose point count changes with panel width, values can shift on resize. Remedies:
- Pin fixed Max data points.
- Set an appropriate Min interval.
- Pick explicit reducers (`Last not null`, `Mean`, `Max`...) matching intent.
- Test grid view, fullscreen view, and dashboard time ranges.
- Note in panel descriptions when values reflect aggregated/downsampled data.

### 7.5. Never Lower Resolution Blindly

A dashboard investigating 2-second latency spikes needs dense enough samples to catch them. An executive 30-day trend dashboard can use 5–15 minute steps. Match resolution to **the panel's question**, not a single dashboard-wide default.

## 8. Optimizing Logs and Traces

### 8.1. Loki / LogQL

Log queries can return huge text payloads. Optimize by:
- Bounding time range to the incident.
- Picking bounded-cardinality stream labels ahead of pipeline filters.
- Using tight stream selectors by service/namespace/environment.
- Applying early line filters where valid.
- Parsing JSON/regex only when those fields are actually needed.
- Using `line_format`/`label_format` for readability when useful without parsing unused fields.
- Setting sensible line limits/query options so panels do not fetch tens of thousands of lines.
- For error-rate trends, prefer instrumented metrics or scoped LogQL metric queries instead of rendering raw log lines.

Overly broad example:

```logql
{namespace=~".+"}
| json
```

Targeted example:

```logql
{namespace="production", service_name="checkout"}
|= "timeout"
| json
| level="ERROR"
```

Targeted formatting example, assuming logs carry `trace_id`:

```logql
{service_name="checkout"}
| json
| level="ERROR"
| line_format "{{.trace_id}} {{.message}}"
```

Verify actual pipeline labels and JSON schema. Never assume every Loki dataset shares identical `service_name`, `level`, or `trace_id` keys.

### 8.2. Tempo / TraceQL

Trace queries become costly over wide ranges with weak predicates:
- Restrict time ranges to specific requests/incidents.
- Start with known resource service names/namespaces.
- Add duration/status filters incrementally.
- Use direct trace ID lookups whenever an ID is known.
- Avoid expanding too many spans/attributes simultaneously.
- Account for sampling and retention; empty results do not necessarily mean slow queries.

Service lookup example:

```traceql
{ resource.service.name = "checkout" }
```

Error spans example (verify syntax/attributes for your version and instrumentation):

```traceql
{ resource.service.name = "checkout" && span:status = error }
```

Avoid dashboard panels continuously querying all traces across services into giant tables. Use metrics/service graphs for overviews; use Tempo drilldown when on-call needs a specific trace.

### 8.3. Shrink Log/Trace Payloads

- Drop columns/fields unneeded for the question.
- Cap result rows on Table/Logs panels.
- Load full trace details only when opening detail views.
- Avoid duplicating identical trace/log stream queries across panels.
- Skip fast dashboard auto-refresh on raw logs/traces unless live tailing is required.
- Keep links to Explore for intentional expansion.

## 9. Transformations and Grafana/Browser Cost

Transformations help join frames, rename fields, filter rows, or compute columns. Yet long transformation chains increase processing overhead and obscure dashboard behavior.

### 9.1. Place Computations at the Right Layer

Order of preference:
1. **Datasource query** when backends filter/aggregate efficiently.
2. **Recording rules/materialized views** for repeated heavy calculations.
3. **Grafana transformations** when combining cross-query data or formatting presentation.
4. **Browser-only work** solely for lightweight processing over already-bounded data.

For instance, when a panel needs request totals by service, use PromQL `sum by(service)(rate(...))` instead of downloading every pod series and applying Group by/Reduce transformations in the browser.

### 9.2. What Do Common Transformations Do?

| Transformation | Purpose | Performance Risk |
|---|---|---|
| Filter data by values | Drops rows | If query returns too many rows pre-filter, payload stays huge |
| Group by | Aggregates/groups frames | Many keys/rows raise processing cost |
| Join by field | Combines multiple frames | Non-unique join keys cause data explosion |
| Merge | Combines frames | Large schemas/series inflate memory |
| Reduce | Computes Last/Mean/Max | Can evaluate over huge point counts |
| Organize fields | Renames/hides/reorders fields | Lighter, yet does not shrink pre-fetch payloads |
| Add field from calculation | Computes new field | Large rows/fields raise CPU cost |

Exact transformation names and UI placements vary across Grafana versions. Inspect input and output data frames.

### 9.3. Joins Can Inflate Data

If two frames hold multiple rows per key, joining generates many pairs. Before joining:
- Pick unique keys or pre-aggregate.
- Keep only required fields.
- Ensure matching time granularity across queries.
- Inspect row counts before/after joining in Inspect Data.
- Push joins/aggregations into datasources or upstream when possible.

### 9.4. One Panel Should Not Do Everything

A Table panel querying logs, joining metrics, transforming traces, and computing SLOs becomes hard to tune and maintain. Split panels by question:
- Traffic/Errors/Latency overview.
- Logs drilldown.
- Trace details.
- SLO/error budget.

Linking across panels enables step-by-step triage without forcing every datasource query to run on initial dashboard open.

## 10. Optimizing Browser Rendering

### 10.1. Series Count Directly Impacts UX

Each time series must be tracked, styled, plotted, and updated during hover/zoom. A chart holding thousands of series can:
- Burn CPU generating geometry and legends.
- Inflate RAM storing data frames and point arrays.
- Lag tooltips/legends during interaction.
- Create excessive DOM nodes in DOM/table-based visualizations.
- Make the browser feel sluggish even after queries finish quickly.

Remedies:
- Aggregate at the datasource before transfer.
- Show only Top-N or selected service/route.
- Move detailed tables to drilldown dashboards.
- Omit fields/series not serving decisions.
- Match visualizations to data types; never plot raw log lines as thousands of series.

### 10.2. Tables Can Be Heavier Than Charts

Table panels with tens of thousands of rows and many columns build/update cells, sort/filter, and render DOM. Never query entire log/trace histories expecting Table panels to filter fast.

- Cap rows in datasource/query options where possible.
- Select only needed columns.
- Paginate or drill down by service/time range.
- Avoid columns carrying huge JSON payloads or stack traces.
- Lead with summary/count panels before raw records.

### 10.3. Transformations and Data Frames in the Browser

Receiving large data frames and running multiple browser transformations spikes CPU and RAM. Grafana-side filter transformations do not shrink backend payloads when executed post-fetch. Filter/aggregate inside Prometheus, Loki, Tempo, or databases prior to returning data.

To pinpoint:
1. Check rows/series in Query Inspector first.
2. Check post-transformation frames in Inspect Data.
3. Compare the panel with/without each transform on a test copy.
4. Record a browser Performance profile.
5. If query responses are already large, fix queries/payloads before tweaking CSS/layout.

### 10.4. Custom Plugins and Visualizations

A custom panel plugin can introduce its own rendering overhead:
- Benchmark a built-in panel with identical data frames as control.
- Check plugin version and compatibility.
- Inspect browser console and Performance profiles.
- Test cutting points/fields to see if render times scale down correspondingly.
- Avoid loading heavy external libraries/assets for simple visuals.

Never blame “Grafana core is slow” when a single third-party panel plugin is the bottleneck.

### 10.5. Panel Dimensions and Visible Panel Count

Many complex charts force browsers to lay out and paint simultaneously. You can:
- Place top-priority panels first.
- Organize sections with rows.
- Move granular views to separate dashboards.
- Drop redundant panels.
- Use Stat/Bar charts when questions need only summary values.
- Cut series/points before swapping visualizations.

Avoid static screenshots or disabling interactivity broadly when on-call needs zoom, hover, and drilldown.

## 11. Grafana Server, Datasources, and Network

### 11.1. Query Time Does Not Always Equal Datasource Execution Time

Query Inspector shows request/response timings observable at the Grafana/plugin boundary. Total wall time may also cover:
- Waiting in Grafana/plugin queues.
- Proxy/authentication/tenant routing.
- Backend query engine work.
- Serialization/response assembly.
- Network between Grafana and datasource.
- Network between Grafana and browser.

High query stats point to the backend; low query stats alongside slow total requests point to server/proxy/network.

### 11.2. Separate TTFB from Content Download

In the Network waterfall:
- Long **Waiting/TTFB**: server or upstream took long before emitting the first byte.
- Long **Content download**: oversized response or slow link.
- Long **Queue/Stalled**: browser/network connection scheduling or connection limits.
- Many tiny requests: high panel/query concurrency adds overhead.

DevTools metrics vary across browsers/versions. Measure repeatedly under matching conditions.

### 11.3. Inspect Grafana Server Health

When all dashboards slow down:
- Check Grafana CPU, memory, garbage collection, and restarts.
- Check HTTP request latency/errors and datasource proxy errors if server telemetry exists.
- Inspect plugin processes, queues/concurrency, and limits.
- Review Grafana server logs around slow query timestamps.
- Check Grafana's internal database if dashboard metadata/configs load slowly.
- Inspect reverse proxies, ingress, TLS termination, and network paths.
- Compare against a lightweight dashboard or test datasource.

Never resize instances blindly before verifying CPU/memory or concurrency is truly the bottleneck.

### 11.4. Inspect Individual Datasources/Backends

**Prometheus/Mimir**
- Query duration, scanned samples, series counts, queues/limits.
- High-cardinality selectors, long ranges, subqueries.
- Recording rules and query frontend/caching if deployed.

**Loki**
- Stream selectors, scanned volume, line filters, parsers.
- Query ranges, chunk/index/cache hits, limits, tenant fairness.
- Raw log lines/stack traces returning bulky bytes.

**Tempo**
- Time ranges, TraceQL scopes, search limits, block/index availability.
- Ingest/query backend latency, sampling, retention.
- Oversized trace details/attributes.

Each backend has unique metrics and execution models. Consult version-specific docs and telemetry instead of directly equating durations with differing semantics.

## 12. Query Caching: Conditional Load Reduction

Grafana supports query caching in certain editions/datasource configurations; availability and setup depend on Grafana Enterprise/Cloud, plugins, and backends. Current docs state built-in datasource query caching targets **Grafana Enterprise and Grafana Cloud**; never assume every Grafana OSS instance has the same Cache tab.

### 12.1. How Does Caching Help?

Query results can be stored briefly so matching requests reuse stored data instead of hitting backends repeatedly. Cache keys rely on datasource, query, and time range; TTL governs validity.

Benefits:
- Popular dashboards load faster.
- Cuts query volume hitting datasources.
- Reduces rate-limit/metered-API costs.
- Helps when many viewers watch the same dashboard/window.

### 12.2. Freshness Trade-Offs

Overly long TTLs keep panels from showing latest data. Overly short TTLs yield low hit rates and keep loading backends.

Tune TTL by:
- Data update cadence.
- Panel freshness requirements.
- Time range/interval and how queries use ranges.
- Dashboard refresh frequency.
- Concurrent viewers.
- Incident response/SLO demands.

Avoid long cache TTLs on realtime error-detection panels when on-call needs minute-by-minute freshness.

### 12.3. Time-Series vs. Non-Time-Series Caching

For time series, Grafana computes intervals from time range/Max data points and rounds ranges to boost cache hits. For table/SQL queries independent of panel width or intervals, cache hits depend on matching queries/time ranges and TTL; widening a range forces re-querying the full span.

### 12.4. Caching Does Not Fix Bad Queries

High-cardinality queries stay slow on cache misses, and caching never repairs broken metric contracts. Before enabling:
1. Measure query duration and rows.
2. Optimize selectors/aggregations.
3. Define panel freshness needs.
4. Enable caching if supported by edition/datasource.
5. Tune TTL per panel type.
6. Monitor hit ratio, datasource load, and stale data.
7. Maintain an invalidation/bypass path for investigations.

In-memory caching grows Grafana RAM; in production, external caches (e.g., Redis/Memcached) should be evaluated per docs and topology.

## 13. Ordered Optimization Principles

An effective practical sequence:

1. **Measure and classify** backend/query, server, network, or browser.
2. **Narrow scope** across time range, labels, rows, fields, and series.
3. **Aggregate early** in datasources or recording rules.
4. **Cap resolution** using Max data points/Min interval aligned with questions.
5. **Cut query count** by dropping duplicate panels/variables/queries.
6. **Tune refresh** to match data cadence and on-call needs.
7. **Simplify transformations** and browser rendering.
8. **Inspect network/proxy/server capacity** when pointed to by evidence.
9. **Apply caching** if edition/datasource support it and TTL fits.
10. **Re-benchmark** under identical workload and viewer counts.

Never jump straight to caching or vertical scaling while a PromQL selector still returns hundreds of thousands of series.

## 14. Performance Testing and Before/After Comparison

### 14.1. Set Up a Fair Test

Hold constant:
- Dashboard version/UID.
- Datasource/backend versions.
- Time range and variables.
- User/permissions.
- Browser/machine/viewport.
- Network path.
- Viewer count and refresh interval.
- Cache state (cold vs. warm).

Run multiple iterations and record median/p95 where sample counts allow. Never benchmark from a single dashboard open.

### 14.2. Measure Both Layers in Parallel

**Query/backend layer**
- Query duration per panel.
- Query request count.
- Rows/series/samples.
- Response sizes.
- Backend CPU/memory/queues if available.

**Browser layer**
- Time to first panel and time to all critical panels.
- Network TTFB/download.
- CPU scripting/layout/paint.
- Memory before/after multiple refreshes.
- Interaction lag on hover, zoom, variable changes.

### 14.3. Example Results Table

| Metric | Before | After | Change |
|---|---:|---:|---:|
| Dashboard to critical panel | 9.2 s | 3.8 s | -59% |
| Query p95 | 4.1 s | 1.2 s | -71% |
| Total series returned | 18,000 | 450 | -97.5% |
| Response payload | 24 MB | 1.8 MB | -92.5% |
| Browser scripting/render | 3.4 s | 1.1 s | -68% |

These figures are **simulated examples**, not Grafana performance guarantees. Compute real percentage changes from measured runs under matching conditions.

### 14.4. Do Not Measure Speed Alone

Post-optimization, verify:
- Do RPS/errors/latency preserve accurate semantics?
- Were brief spikes downsampled away?
- Does Top-K hide a critical service?
- Did log filters drop needed investigation entries?
- Does trace sampling/retention distort conclusions?
- Does the dashboard stay usable for Viewers and variable changes?
- Does caching make panels overly stale?

Faster rendering alongside wrong numbers is an operational regression.

## 15. Step-by-Step Slow Dashboard Investigation Workflow

### Step 1 — Define Scope

Record dashboard UID, panel ID, datasource, absolute time range, variables, user role, browser, and network. Ask:
- Is the whole dashboard slow or just one panel?
- Slow every time or only on initial open?
- Slow for everyone or only Viewers/remote users?
- Slow after changing a specific time range/variable?
- Any recent changes to Grafana, plugins, datasources, or metric volume?

### Step 2 — Measure Overall Experience

Open the dashboard under reproducible conditions:
- Time until first critical panel renders.
- Time until all critical panels finish.
- Separate loading panels from errored panels.
- Note refresh interval and concurrent viewers.

Never rely on “looks slow” as data. Capture Network/Performance recordings when possible.

### Step 3 — Pick a Representative Slow Panel and Open Inspector

On the slowest panel:
1. Open Query Inspector/Panel Inspector.
2. Inspect Stats, Query, Data, Error/Notices.
3. Record duration, query count, rows/series, and response size if shown.
4. Identify which target (A/B/C) dominates timing.
5. Repeat on a fast panel as a control.

If Stats omits response size, read sizes from Network/headers or test exports.

### Step 4 — Run the Query in Explore

- Execute the minimal selector on the same datasource/time range.
- Add label filters incrementally.
- Compare timings without aggregations/transforms.
- Check raw data and series counts.
- If still slow in Explore, prioritize backend/query optimization.
- If Explore is fast while the panel crawls, inspect transformations, panel options, and rendering.

Explore and dashboards may differ in variable/context behavior; keep queries and time ranges equivalent.

### Step 5 — Measure Network and Browser

Network:
- Which requests take longest?
- Are responses large?
- Does TTFB or content download dominate?
- Are there repeated requests or error retries?

Performance:
- Is browser CPU high in scripting or rendering?
- Do long tasks fire when panels mount?
- Does memory climb after each refresh?
- Does one custom plugin/visualization spike CPU?

### Step 6 — Inspect Whole Dashboard Behavior

When every individual panel looks fast:
- Sum total query counts/refresh.
- Inspect variable queries and repeated panels.
- Check datasource concurrency/queues.
- Check if continuous refreshes overlap.
- Count concurrent viewers.
- Temporarily hide/disable panel groups on a dashboard copy to isolate cumulative load.

### Step 7 — Make One Small Change and Re-Measure

Change one factor group at a time:
- Reduce series/aggregation.
- Lower Max data points or raise Min interval.
- Slow refresh rate.
- Simplify transformations.
- Cut panel/query counts.
- Enable caching where appropriate.

Re-run the identical benchmark comparing query time, payload, and browser timing. If speed improves while operational numbers break, roll back.

### Step 8 — Record Conclusion and Owner

Document:
- **Evidence:** query duration/rows/responses/browser profiles.
- **Bottleneck:** backend, Grafana, network, or frontend.
- **Changes:** queries/intervals/transforms/panels/caching.
- **Impact:** before/after measurements and semantic checks.
- **Owner:** datasource/platform/dashboard owner.
- **Caveats:** untested paths, cache freshness, spike resolution.

## 16. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Verification / Fix |
|---|---|---|
| One panel takes very long | Heavy query or slow backend | Query Inspector, Explore, labels/time range |
| High query duration, few rows | Heavy backend scan/aggregation | Query engine metrics, recording rules |
| Low query duration, huge rows | High cardinality/payload | Aggregate, Top-K, limit fields/points |
| Panel has 10,000 series, browser stutters | Rendering/legend/tooltip overhead | Reduce series before returning |
| 50,000-row Table lags | Query returns excess rows/cells | Limit, scope, pagination/drilldown |
| Fast queries yet slow dashboard | Many panels/queries/concurrency | Slow refresh, cut queries, measure whole dashboard |
| High Network TTFB | Slow Grafana/proxy/upstream | Server logs/metrics, datasource path |
| High Network download | Large payload/low bandwidth | Cut rows/series/fields, check compression/path |
| High browser scripting | Transformations/JS/plugins | Trim frames/transforms, profile plugins |
| High browser layout/paint | Complex visuals/heavy DOM | Simplify panels/rows, test built-in visuals |
| Slow only on initial open | Cache miss, plugin init, browser assets | Compare cold/warm loads, inspect caching |
| Every dashboard slow | Grafana server, network, or shared datasource | Test lightweight dashboard and per-layer health |
| Only Prometheus panels slow | PromQL/cardinality/Mimir/Prometheus | Scope labels, aggregate, recording rules |
| Only Loki panels slow | Log volume/parser/selectors | Narrow range, labels, filter before parsing |
| Only Tempo panels slow | Wide search range/TraceQL/backend | Bound service/time/attributes |
| Raising refresh spikes backend CPU | High query cadence | Lengthen refresh interval, cut viewers/panels |
| Resizing panel shifts Stat value | Max data points/interval changed | Pin Max points/Min interval, check reducer |
| Grid view differs from fullscreen | Different panel widths and query resolutions | Pin resolution if consistency matters |
| Multi-value variable slow | Broad regex, many label values | Scope variable queries/refresh |
| Repeated panels generate heavy load | Separate query per variable value | Limit options or move to drilldown |
| Join transformation freezes tab | Large frames/rows, non-unique keys | Pre-aggregate, use unique join keys |
| Cache makes numbers lag | Overly long TTL | Shorten TTL or bypass on realtime panels |
| Cache fails to help query | Varying keys/ranges or heavy misses | Check hit ratio and optimize origin query |
| Dashboard refreshes overlap | Queries exceed refresh period | Raise interval, check concurrency/timeouts |
| Plugin panel slow on one browser | Plugin/browser compatibility | Compare browsers, console, plugin version |
| Panel shows No data post-optimization | Overly narrow filter/step or datasource mapping | Compare against origin query, range, resolution |

### 16.1. Easily Misdiagnosed Signals

- Low Query Inspector duration does not prove the browser finished rendering.
- High browser CPU does not prove datasource queries are light when responses are huge.
- Raising Max data points makes charts smoother yet inflates query/payload load.
- Raising Min interval can hide spikes and lower resolution.
- Cache hits do not prove data is fresh enough.
- Fast dashboard loads do not prove metric semantics are accurate.

## 17. Case Study: Checkout Dashboard Slows After Adding Top Routes

Suppose on-call reports the Checkout dashboard takes 12 seconds to become usable after adding a Top Routes table and lowering refresh. Figures below are simulated for illustration.

### 17.1. Baseline

| Panel | Query duration | Rows/series | Browser render |
|---|---:|---:|---:|
| RPS by service | 0.5 s | 20 | 0.2 s |
| Error ratio | 0.6 s | 20 | 0.2 s |
| p95 latency | 0.8 s | 20 | 0.3 s |
| Top Routes | 6.2 s | 18,500 | 2.7 s |
| Logs errors | 1.1 s | 1,800 | 1.0 s |

Dashboard refreshes every 5 seconds with 8 incident viewers. Top Routes pulls all series keyed by raw URLs, while Logs returns full messages and long stack traces.

### 17.2. Investigation

1. Query Inspector confirms Top Routes has high duration and 18,500 series/rows.
2. Network shows Top Routes returns an oversized response.
3. Browser Performance shows rendering/interaction lag spiking once Top Routes data arrives.
4. Query uses raw paths containing dynamic IDs, exploding cardinality.
5. Logs panel fetches more lines than needed on an overview.
6. 5-second refresh outpaces operational need and multiplies duplicate load.

### 17.3. Changes

- Instrumentation normalizes route templates instead of raw URLs.
- PromQL aggregates by service/route and returns Top 10 only.
- Overview uses summary panels; raw routes/logs sit in drilldown.
- Logs panel bounds time range and keeps only essential fields.
- Refresh changes from 5 seconds to 30 seconds aligned with needs and scrape/ingest intervals.
- Min interval/Max data points tuned to required resolution.
- Recording rules evaluated for Top Routes expressions reused across dashboards.

### 17.4. Post-Change Measurements

| Metric | Before | After |
|---|---:|---:|
| Dashboard to critical panel | 12.0 s | 4.1 s |
| Top Routes query | 6.2 s | 0.9 s |
| Top Routes rows/series | 18,500 | 10 |
| Top Routes browser render | 2.7 s | 0.3 s |
| Refresh interval | 5 s | 30 s |

Post-optimization figures are **simulated**. In production, re-measure with identical user, time range, cache state, and concurrency.

### 17.5. Regression Checks

- Top 10 routes reflect route templates without losing key groups.
- Error ratio/latency preserve service/environment scope.
- Drilldown still opens raw logs when needed.
- 30-second refresh satisfies incident-detection goals.
- Viewers retain full dashboard usability.
- No overly permissive datasource/cache rights were introduced.

**Conclusion:** Slowness stemmed from query cardinality/payload, browser rendering, and refresh cadence combined. Scaling Grafana CPU alone would not fix the primary causes.

## 18. Hands-On Exercise: Measuring and Optimizing a Slow Dashboard

### 18.1. Lab Prerequisites

Requires a Grafana sandbox, a metrics datasource (Prometheus or TestData), a dashboard with ≥3 panels, and permissions to open Inspect/Explore. Browser Developer Tools are recommended. Loki/Tempo are optional. Never intentionally overload production or alter refresh rates on dashboards active during live incidents.

If lacking backend metrics or DevTools permissions, mark corresponding steps **NOT TESTED**.

### 18.2. Part A — Establish Baseline

1. Pick a test dashboard; record UID, Grafana version, and datasource.
2. Set Last 1h and fixed variables.
3. Record panel count, query count, and refresh interval.
4. Open the dashboard 3 times under matching conditions.
5. Time until critical panels and full dashboard finish.
6. Open Inspector on each panel; record duration/rows/series.
7. Open Network; record request count, TTFB, and response size.
8. Record Performance profile to observe scripting/rendering.

### 18.3. Part B — Create a Slow Backend Query Scenario

1. Pick an authorized test metric with many series or dataset.
2. Run an unfiltered broad query.
3. Compare against a query with service/environment selectors.
4. Aggregate series prior to return.
5. Measure duration and rows after each change.
6. If Prometheus rules are available, test a recording rule in the sandbox.
7. Note which query stays semantically sound, not just fastest.

### 18.4. Part C — Create a Slow Browser Render Scenario

1. Use a test panel displaying many series/rows.
2. Keep query duration roughly constant if possible.
3. Observe browser CPU/memory/render.
4. Reduce series/fields/points.
5. Compare Time series against Table or Stat matched to the question.
6. Record changes in render timing and UI responsiveness.

### 18.5. Part D — Test Query Options

1. Record current Max data points and Min interval.
2. Test fixed Max data points.
3. Test Min interval equal to or above scrape interval.
4. Compare `$__interval` and `$__rate_interval` in Prometheus queries.
5. Check whether brief spikes disappear.
6. Compare grid view against fullscreen panel view.
7. Record resolution, duration, and semantics.

### 18.6. Part E — Test Transformations

1. Use a query returning a multi-row frame.
2. Add Filter/Group by/Join/Reduce on the test dashboard.
3. Open Inspect Data and compare rows before/after.
4. Test aggregating in the datasource instead of browser transforms.
5. Record CPU/render and response size.
6. Keep transformations solely where needed for presentation/correlation.

### 18.7. Part F — Test Refresh and Caching

1. Count queries per refresh cycle.
2. Test 5s vs. 30s refresh in the sandbox and monitor query rates.
3. If edition/datasource supports caching, enable it in test.
4. Start with a short TTL; measure cache hits/misses and freshness.
5. Disable cache and compare backend load.
6. Note clearly whether caching is supported in your running Grafana edition.
7. Never ship long cache TTLs to production without verifying freshness requirements.

### 18.8. Part G — Write Conclusions

Follow template:
- Baseline and measurement conditions.
- Verified bottlenecks.
- Evidence from Inspector/Network/Performance.
- Implemented changes.
- Before/after query duration, rows, payload, and browser render.
- Verified metric semantics, resolution, Viewer access, and freshness.
- Sections marked `NOT TESTED`.
- Next recommendations and owner.

## 19. Acceptance Criteria

| Code | Pass Condition |
|---|---|
| **AC-01** | Explains query → backend → network → browser render path |
| **AC-02** | Distinguishes datasource latency, Grafana server, network, and frontend |
| **AC-03** | Baseline holds time range, variables, user, and browser constant |
| **AC-04** | Uses Panel/Query Inspector to read duration and rows |
| **AC-05** | Uses Network waterfall for TTFB/download/response size |
| **AC-06** | Uses Performance profiles to separate scripting/layout/paint |
| **AC-07** | Analyzes panel count, query count, and refresh frequency |
| **AC-08** | Explains concurrent viewer impact |
| **AC-09** | Uses PromQL selectors and aggregations to reduce series |
| **AC-10** | Knows Top-K cuts output without always cutting full input evaluation cost |
| **AC-11** | Uses recording rules for repeated expressions where suitable |
| **AC-12** | Sets Max data points per needed resolution |
| **AC-13** | Sets Min interval per scrape interval/workload |
| **AC-14** | Distinguishes `$__interval` and `$__rate_interval` |
| **AC-15** | Never drops resolution enough to lose critical spikes |
| **AC-16** | Optimizes LogQL via scope/filters/time range |
| **AC-17** | Optimizes TraceQL via service/time/attributes |
| **AC-18** | Identifies transformation chains and joins that inflate payload/CPU |
| **AC-19** | Recognizes browser-side filters do not shrink downloaded responses |
| **AC-20** | Understands caching varies by Grafana edition/datasource and TTL |
| **AC-21** | Weighs freshness trade-offs before enabling caching |
| **AC-22** | Optimizes browser rendering by cutting series/rows/fields |
| **AC-23** | Provides before/after measurements under equivalent conditions |
| **AC-24** | Verifies dashboard metric semantics stayed intact post-optimization |
| **AC-25** | Lab records evidence and marks `NOT TESTED` appropriately |

## 20. Pre-Release Dashboard Checklist

### Measurement

- [ ] Dashboard/panel UID, time range, variables, and refresh recorded.
- [ ] Query duration/rows/series inspected.
- [ ] Response size and Network waterfall inspected.
- [ ] Browser CPU/render/memory inspected where needed.
- [ ] Single panels compared against full dashboard load.
- [ ] Peak viewers or equivalent load tested.

### Queries and Data

- [ ] PromQL bounds labels to operational questions.
- [ ] Aggregation happens before returning excess series.
- [ ] No unneeded raw IDs/URLs used as labels.
- [ ] Histogram percentiles aggregate buckets/labels properly.
- [ ] Recording rules considered for repeated queries.
- [ ] LogQL limits time ranges, streams, and parsing.
- [ ] TraceQL scopes by service/time range.
- [ ] Optimization preserves query semantics.

### Grafana and Browser

- [ ] Max data points/Min interval match resolution.
- [ ] `$__interval` and `$__rate_interval` used for right purposes.
- [ ] Transformations kept lean without redundant filters/joins.
- [ ] Duplicate panels and queries removed.
- [ ] Refresh interval matches ingestion and on-call goals.
- [ ] Variables do not query huge cardinality.
- [ ] Tables/Logs/Traces avoid oversized payloads.
- [ ] Custom plugins checked if present.

### Operations

- [ ] Caching enabled only if supported by edition/datasource.
- [ ] TTL satisfies freshness requirements.
- [ ] Dashboard works properly for Viewer roles.
- [ ] Links/Explore/drilldown remain functional.
- [ ] Before/after results documented.
- [ ] Unexecuted checks marked `NOT TESTED`.

## 21. Self-Check Questions

1. Across which layers can a dashboard slow down?
2. How does query duration differ from time-to-render?
3. How does Query Inspector Stats help classify root causes?
4. What does the browser Network waterfall reveal?
5. When does high TTFB point to slow server/upstream?
6. When does high content download point to payload/network?
7. Why can the browser still stutter even when queries finish fast?
8. How do multiple panels generate query concurrency?
9. Why does a 1-second refresh not always produce new data?
10. How do variable queries affect dashboard load?
11. Why do repeated panels increase query counts?
12. What harm do high-cardinality labels cause?
13. When should `sum by service` run before returning series?
14. Why doesn't `topk(10, ...)` guarantee the backend only processes 10 series?
15. How do recording rules reduce query cost?
16. Why must histogram percentiles aggregate buckets properly?
17. How does Max data points affect payloads and resolution?
18. How does Min interval differ from Max data points?
19. What are `$__interval` and `$__rate_interval` used for?
20. Why can lowering resolution lose spikes?
21. When should Prometheus panels pivot to drilldown?
22. How should LogQL stream selectors and line filters be chosen?
23. Why can running JSON/regex parsing over full log volumes be costly?
24. Which dimensions should TraceQL bound?
25. Why doesn't Grafana's Filter transformation shrink already-fetched payloads?
26. How can many-to-many joins explode row counts?
27. When should calculations live at the datasource instead of the browser?
28. Which kind of load does query caching typically help?
29. Why can long cache TTLs cause stale data?
30. Is built-in Grafana query caching always available in OSS?
31. Why can the first open be slower than subsequent loads?
32. When is a custom panel plugin suspect?
33. How do you distinguish one slow panel from an overall slow dashboard?
34. Which conditions must stay constant in a fair benchmark?
35. Post-optimization, how should metric semantics and freshness be checked?
36. Why is a faster dashboard that drops an important spike still a regression?
37. When is scaling Grafana server capacity warranted?
38. When should Prometheus/Mimir/Loki/Tempo be optimized instead?
39. What evidence proves browser rendering is the bottleneck?
40. What data should a performance conclusion contain?

## Key Takeaways

**Measure first, optimize the right layer.** Query Inspector shows query duration and data volume; Network waterfalls reveal request/transfer timings; browser Performance exposes scripting, layout, and rendering. Only by placing these measurements side by side can you tell whether the dashboard is bounded by backend, Grafana, network, or frontend.

**Cutting data before rendering** is usually the biggest lever: label filters, aggregations, Top-K, recording rules, time ranges, Max data points, and Min interval. For Loki/Tempo, bound streams, fields, time ranges, and detailed outputs. Use transformations for presentation/correlation; avoid turning the browser into a processor for hundreds of thousands of downloaded rows.

**Refresh, panels, and viewers multiply load.** Align refresh with ingest intervals and on-call needs, remove duplicate panels, and manage variables and repeated panels. Query caching helps in supported Grafana editions/datasources, yet TTL must balance freshness against backend load.

After every optimization, verify metric semantics stay intact, spikes remain visible, environments stay isolated, and Viewer permissions plus investigation links hold. **A fast dashboard with wrong numbers is not an optimized dashboard.**

## References

- [Grafana Docs — Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/): Slow dashboards, series counts, time ranges, refreshes, and network.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): Query options, Max data points, Min interval, transformations, and Query Inspector.
- [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Optimizing queries, cutting points, and group-by.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Stats, query requests/responses, rows, and errors.
- [Grafana Docs — Explore inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/): Query Stats, requests, responses, and trace IDs.
- [Grafana Docs — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): Dashboard governance, avoiding sprawl, and navigation structure.
- [Grafana Docs — Data source management and query caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Cache backends, TTLs, and edition limits.
- [Grafana Docs — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): High-cardinality metrics, selectors, recording rules, and query options.
- [Grafana Labs — Dashboard query performance tips](https://grafana.com/blog/grafana-dashboards-tips-for-optimizing-query-performance/): Tuning PromQL, cardinality, and query cost.
- [Grafana Docs — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Min step, interval variables, and Prometheus query behavior.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and recording-rule expressions.
- [Prometheus Docs — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): Precomputing expressions and storing results as time series.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): Stream selectors, line filters, parsers, and metric queries.
- [Grafana Tempo Docs — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): Querying traces by resource/span attributes.
