# Balancing Granularity, Load Speed, and Query Cost

> **Chapter:** Dashboard Performance  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis. This lesson focuses on choosing just-enough resolution and granularity, keeping dashboards responsive, controlling query load, and preserving observability semantics.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the trade-offs among data granularity, dashboard load speed, and query processing cost.
2. Distinguish display resolution, sampling resolution, scrape interval, query step, rate window, and storage resolution.
3. Choose time range, Max data points, Min interval, and query step according to screen dimensions and operational questions.
4. Estimate output data points from series count, time range, and step, while recognizing the formula's limits.
5. Design overviews, trends, and drilldowns at distinct levels of detail.
6. Optimize PromQL without breaking counters, gauges, histograms, rates, error ratios, or percentiles.
7. Control LogQL via stream selectors, time ranges, volumes, and parsing stages.
8. Control TraceQL via search scope, attributes, time ranges, and sampling/retention.
9. Evaluate the impact of cardinality, panel count, transformations, repeated content, variables, refresh, and viewer counts.
10. Weigh recording rules, caching, and pre-aggregation against total cost, data lag, and maintainability.
11. Set latency and cost budgets per layer: browser, Grafana, datasource/plugin, and backend.
12. Measure using Query Inspector, Network, query statistics, and backend telemetry.
13. Build acceptance criteria to compare granularity, investigative quality, speed, and cost before/after optimization.
14. Complete a lab configuring overview and drilldown dashboards under representative load.

**Central Question:** “What level of granularity actually helps operators make decisions, and can that data be delivered fast at an acceptable cost?”

## 2. The Three-Way Problem

A dashboard usually has to satisfy three goals simultaneously:

- **Granularity:** spotting spikes, differences across services/regions, rare errors, and key timestamps.
- **Load speed:** fast opening, smooth interaction, zero timeouts, and timely refresh.
- **Query cost:** bounding CPU, memory, I/O, bytes scanned, series, samples, network, concurrency, and browser resources.

~~~mermaid
flowchart TD
    A["Operational question"] --> B["Choose needed granularity"]
    B --> C["Design time range / step / series scope"]
    C --> D["Estimate query cost"]
    D --> E["Measure real latency and load"]
    E --> F{"Quality and budget met?"}
    F -->|Yes| G["Accept and monitor"]
    F -->|No| H["Adjust aggregation / refresh / drilldown"]
    H --> C
~~~

### 2.1. Avoid One-Dimensional Optimization

- Making step too large cuts points yet hides spikes.
- Widening time ranges reveals longer trends yet increases processed data.
- Cutting series speeds up dashboards yet loses per-service breakdown.
- Caching cuts backend work yet ages displayed numbers.
- Recording rules speed up panel queries yet add background workload and storage.
- Increasing refresh interval cuts load yet may not suit on-call dashboards.

No single configuration fits every dashboard. Always start from operational questions and SLOs.

### 2.2. “Detailed Enough” Must Be Defined

| Question | Needed Granularity |
|---|---|
| Is system-wide RPS rising? | Per-minute trend may suffice |
| Which service causes 5xx? | Split by service/region |
| Which request is unusually slow? | Trace/request-level drilldown |
| Did a 10-second spike occur? | Sufficiently small step and scrape resolution |
| Is the database pool exhausting per pod? | Per-instance/pod detail |
| Was the weekly SLO breached? | Long-term rollup, not necessarily raw samples |

A dashboard does not need to show all raw data on the first screen to support thorough investigations.

## 3. Types of Resolution to Distinguish

| Concept | Meaning | Controlled By |
|---|---|---|
| Instrumentation resolution | How often app/exporter updates metrics | SDK/exporter |
| Scrape interval | Cadence at which Prometheus pulls targets | Prometheus scrape config |
| Storage resolution | Stored/rolled-up data granularity | Backend/retention/downsampling |
| Query range | Queried time span | Dashboard time picker |
| Query step | Spacing between evaluation points | Query request/Grafana |
| Rate window | Lookback span for rate/increase | PromQL expression |
| Panel resolution | Target/cap points matched to panel width | Max data points/interval |
| Visual resolution | Detail actually discernible on screen | Dimensions, pixels, axes, legends |
| Report resolution | Detail during render/export | Page/image dimensions, time range, and query |

### 3.1. Scrape Interval Is Not Query Step

If Prometheus scrapes every 15 seconds, a 1-second query step does not invent new metric samples every second. It evaluates expressions repeatedly over already-scraped data or interpolates per query-engine rules.

Conversely, a 5-minute query step can skip brief fluctuations between evaluation points.

### 3.2. Rate Window Is Not Step

Example:

~~~promql
rate(http_requests_total[5m])
~~~

The 5-minute window sets the lookback span to compute the rate at each evaluation time. With a 30-second query step, output has one point every 30 seconds, each computed over a 5-minute window.

Never shrink the rate window solely to make charts look choppier or denser.

### 3.3. Max Data Points and Panel Width

Grafana may use Max data points or derive intervals from panel width and time range to choose resolution. Exact field names/behaviors vary by panel/plugin/version.

A 1,200-pixel-wide panel cannot meaningfully plot hundreds of thousands of independent points; reducing output resolution improves rendering without losing visible trends.

### 3.4. Storage Resolution

If backends apply downsampling or rollups over long ranges, historical queries read aggregated data. This runs faster yet lacks the detail of raw data.

Clearly disclose whether dashboards show raw or downsampled data, especially when comparing brief incidents against long-range reports.

## 4. Estimating Data Point Count

Given time range duration D seconds and query step Δ seconds:

\[
K \approx \left\lfloor\frac{D}{\Delta}\right\rfloor+1
\]

K is the approximate evaluation point count per series inside the query range.

If the query returns S series:

\[
P \approx S\times K
\]

P is the approximate output point count.

### 4.1. One-Hour Example

- D = 3,600 seconds;
- Δ = 15 seconds;
- S = 20 series.

\[
K=3600/15+1=241
\]

\[
P=20\times241=4{,}820
\]

One query can return around 4,820 points.

### 4.2. 24-Hour Example

- D = 86,400 seconds;
- Δ = 60 seconds;
- S = 20.

\[
K=1441
\]

\[
P=28{,}820
\]

Keeping a 15-second step across 24 hours:

\[
K=5761,\quad P=115{,}220
\]

On the exact same dashboard, changing step alone roughly quadruples output points.

### 4.3. Multi-Panel Dashboard Example

With 10 panels averaging 20 returned series and 1,441 points each:

\[
P_{\text{total}}\approx10\times20\times1441=288{,}200
\]

This is a simple output estimate, excluding other queries, transformations, duplicate frames, retries, or missing data.

### 4.4. Limits of the Formula

This formula does not count raw samples read by backends. Prometheus range functions use lookback windows; Loki scans chunks/logs; Tempo retrieves traces differently. Queries can read far more data than they return as points.

Use the formula to estimate response size and rendering pressure, then measure backend work separately.

## 5. Choosing Step by Time Range and Question

| Time Range | Purpose | Starting Step to Try | What to Verify |
|---|---|---|---|
| 15 minutes | Short incident triage | 5–15 seconds or matching scrape | Are spikes missed? |
| 1 hour | Watching progression | 15–30 seconds | Enough resolution? |
| 6 hours | Shift analysis | 30–60 seconds | Trends and deploy markers |
| 24 hours | Intraday comparison | 1–5 minutes | Were critical swings lost? |
| 7 days | Weekly trend | 5–15 minutes | Rollups and timezone |
| 30 days | Long-term trend | 15–60 minutes | Downsampling/retention |

These ranges are illustrative starting points, not mandatory defaults. Pick based on scrape interval, instrumentation, SLOs, and the operational question.

### 5.1. Do Not Pick a Step Finer Than Source Data Without Reason

If scrape interval is 30 seconds while a panel queries every 1 second, outputs repeat or interpolate without adding new measurements.

That raises query evaluation cost with zero information gain.

### 5.2. Do Not Pick a Step Larger Than Events You Must Observe

If you need to catch a 20-second spike, a 5-minute step can skip right over it or misrepresent its magnitude.

### 5.3. Resolution per Panel, Not Necessarily Dashboard-Wide

A 30-day SLO panel might use a 15-minute step; a 15-minute incident panel might use 5 seconds. Avoid forcing identical Max data points/Min interval across panels with differing needs.

## 6. Max Data Points, Min Interval, and `$__interval`

### 6.1. Max Data Points

Max data points caps target/allowed returned points per panel in certain query modes. Grafana and datasource plugins use it to calculate interval/step.

Setting it too low hides short spikes; setting it too high inflates responses and slows rendering.

### 6.2. Min Interval

Min interval sets a lower floor on interval in certain panel query calculations. It does not change scrape interval or source data.

Verify the exact configuration location: panel query options, datasource settings, or plugin-specific controls.

### 6.3. `$__interval`

Grafana variable `$__interval` generally represents the calculated interval for panel/time range/resolution. It works well for query grouping and aggregation.

Illustrative example:

~~~promql
sum by (service) (
  increase(http_requests_total[$__interval])
)
~~~

`increase` must match operational intent and unit interpretation. Never replace every rate window with `$__interval` mechanically.

### 6.4. `$__rate_interval`

In Prometheus datasources, `$__rate_interval` helps pick a range window aligned with step and configured scrape interval. Example:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Verify datasource scrape interval/min step settings and check interpolated queries in Query Inspector. If the datasource lacks an accurate scrape interval, rate intervals may fall short of expectations.

### 6.5. Do Not Equate Interval with Refresh

- `$__interval`: spacing between evaluation points.
- `$__rate_interval`: lookback window for rate queries.
- Dashboard refresh: data refresh cadence.
- Scrape interval: target sampling cadence.

These four concepts impact resolution and cost in distinct ways.

## 7. Granularity and Cardinality

A panel returning 5 series is generally far lighter than one returning 5,000 series, other factors being equal.

### 7.1. Label Dimensions

Suppose an HTTP metric has labels:

~~~text
service, environment, region, route, method, status_code, instance, pod
~~~

Retaining many dimensions in aggregations creates huge series combinations.

With:

- 20 services;
- 5 regions;
- 40 routes;
- 5 status groups;
- 10 instances/service;

potential combinations grow enormous. Not every combination exists, yet every added dimension can expand cardinality.

### 7.2. Overviews Should Aggregate

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
~~~

This aggregation level fits comparing RPS across services when labels and semantics align.

### 7.3. Expand Dimensions Only on Drilldown

Once the `checkout` service looks abnormal, open a detail dashboard:

~~~promql
sum by (route, status_code) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

Scoping by service before splitting by route/status avoids querying the entire fleet on every page open.

### 7.4. Avoid High-Cardinality Labels

Never place `request_id`, `trace_id`, `user_id`, or raw URL paths with IDs into Prometheus labels merely for detailed panels. Use logs/traces or exemplars per architecture.

### 7.5. `topk` Does Not Eliminate Scan Cost

`topk` caps returned series, yet the backend still evaluates qualifying input series to determine rankings. Use filters/recording rules/source cardinality controls when needed.

## 8. Choosing Aggregations Without Losing Semantics

### 8.1. Counters

Counters increase monotonically and usually require `rate`/`increase` before aggregating:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Never sum raw counters across instances and misuse invalid math to interpret rates.

### 8.2. Gauges

Gauges represent instantaneous levels such as queue depth, memory usage, or active connections. Use `sum`/`avg`/`max` per question; do not apply `rate()` by default to gauges.

### 8.3. Histogram p95

Classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

Keep `le` when aggregating buckets. Never average per-pod p95s to fabricate service-wide p95.

### 8.4. Native Histograms and Summaries

Native histograms and summaries follow different semantics from classic buckets. Queries and functions require backend/version support; never assume `_bucket` series exist in every schema.

### 8.5. Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Numerator and denominator must share identical service/environment/region scope and request definitions. Cutting cardinality by dropping labels while breaking matching grouping keys yields wrong ratios.

## 9. Tiered Overview, Trends, and Drilldown

~~~mermaid
flowchart TD
    A["Service overview"] --> B["Service detail"]
    B --> C["Route / dependency breakdown"]
    C --> D["Logs and traces in Explore"]
    A --> E["SLO / long-range trend"]
~~~

### 9.1. Tier 1: Overview

Goal: spot service health rapidly.

- Availability/SLO;
- RPS;
- 5xx ratio;
- p95 latency;
- Top unhealthy services;
- Freshness/target health.

Low to medium granularity, moderate time range, refresh matched to on-call needs.

### 9.2. Tier 2: Service Detail

Goal: isolate the failing service, region, or dependency.

- RPS by region;
- Errors by route/status;
- Latency histograms;
- Queue/database pools;
- Deployment annotations.

Tighter query scope and optionally finer steps.

### 9.3. Tier 3: Request-Level Investigation

Goal: inspect specific requests/spans/logs.

- Loki logs with `trace_id`;
- Tempo trace search;
- Exemplars;
- Detailed query panels;
- Explore.

Never run request-level searches on every overview refresh.

### 9.4. Tier 4: Long-Range Reporting

Goal: daily/weekly/monthly trends.

- Recording rules/rollups;
- Larger steps;
- Service/team-level aggregations;
- SLO burn trends;
- Capacity planning.

Data may be downsampled; disclose resolution and sources clearly.

### 9.5. Links Must Preserve Context

Dashboard/data links must forward `service`, `environment`, `region`, time range, and trace ID where present. If a target dashboard lacks a variable, note explicitly which filters do not carry over.

## 10. Refresh Interval and Responsiveness

| Dashboard | Indicative Refresh | Rationale |
|---|---|---|
| On-call overview | 15–30 seconds or per SLO | Fast detection |
| Service drilldown | 30–60 seconds or manual | More detailed queries |
| Capacity trend | 5 minutes or slower | Does not need realtime |
| Weekly SLO report | Scheduled or manual | Historical data |
| Incident forensics | Intentional manual refresh | Avoid repeating heavy queries |

These are design suggestions, not Grafana defaults.

### 10.1. Refreshing Faster Than Scrape Interval Creates No New Data

If metrics scrape every 30 seconds while the dashboard refreshes every 5 seconds, most ticks read the same latest sample. That raises query cost without materially improving freshness.

### 10.2. Refresh Is Not Latency

A dashboard refreshing every 30 seconds can still take 8 seconds to load. Refresh interval is the request schedule; query/render duration is completion time.

### 10.3. Concurrent Viewers

\[
\text{Query executions/min}
\approx U\times N_{\text{tick}}\times\frac{60}{T}
\]

This estimates logical executions prior to caching, batching, throttling, and retries. Stress-test incident surges.

### 10.4. Kiosks/Wallboards

A TV running 24/7 adds a continuous data-loading session. Use sensible refreshes, lightweight overviews, and avoid oversized repeated sections.

## 11. End-to-End Latency Budget from Browser to Backend

~~~mermaid
flowchart LR
    A["Browser"] --> B["Grafana API / dashboard model"]
    B --> C["Datasource plugin / proxy"]
    C --> D["Backend query engine"]
    D --> C
    C --> B
    B --> E["Transform / panel render"]
    E --> A
~~~

### 11.1. Latency Components

- Browser network and loading dashboard assets;
- Dashboard metadata/variables;
- Datasource plugin queueing/processing;
- Backend query execution;
- Return network transfer;
- Transformations;
- Visualization rendering;
- Fonts, legends, tables, and layout;
- Slowest tail panels.

### 11.2. Look at the Waterfall Instead of Averages Alone

In a 12-panel dashboard, 11 panels finish in 500 ms while the 12th takes 8 seconds. Users still see the dashboard as unready if that 12th panel is critical.

Record p50/p95/p99 for query durations and dashboard ready times where measurable.

### 11.3. Parallelism Has Limits

Panels can query concurrently, yet excessive simultaneous requests build queues in Grafana/backends. Never assume higher concurrency always lowers total wall time.

### 11.4. Frontend Also Has a Budget

Dozens of panels, repeated elements, tens of thousands of data points, and heavy transformations make browsers lag even when backend queries run fast.

## 12. Costs per Datasource

### 12.1. Prometheus

Cost drivers:

- Series cardinality;
- Time range and step;
- Range functions/lookback;
- Histogram buckets;
- Regex selectors;
- Aggregations/joins;
- Query concurrency;
- Remote storage/federation if used.

A PromQL target has no fixed cost. Measure via query stats and backend telemetry.

### 12.2. Loki

Cost drivers:

- Stream selector selectivity;
- Stream/chunk counts;
- Bytes scanned;
- Time range;
- Parsing stages (json, regexp);
- Returned log lines;
- Query concurrency and caching.

Example:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Use only stream labels that genuinely exist. If `env` resides in the log body, adjust the query to match the real schema.

### 12.3. Tempo

Cost drivers:

- Time range;
- TraceQL attribute filters;
- Trace volume;
- Index/search mechanics;
- Sampling/retention;
- Returned traces/spans;
- Tenant and concurrency.

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Never infer from few returned traces that a query is cheap or telemetry is complete.

### 12.4. Do Not Sum Backend Costs Using a Fake Shared Unit

Internal measured cost units can be used for comparison if conversion rules are published. Never claim one Prometheus query equals one Loki query in resource cost.

## 13. Caching: Speeding Up Without Breaking Freshness

Caches can live at several layers:

- Browser/client state;
- Grafana/datasource plugins;
- Query frontend/cache layers;
- Backend/cache stores;
- Object storage/caches for logs/traces.

Availability and behavior depend on edition, plugins, and deployment architecture.

### 13.1. Cache Hits

On a cache hit, backend work drops substantially while logical requests from the browser may still occur. Never treat HTTP request count as backend execution count.

### 13.2. Cache TTL

Too short a TTL yields few hits; too long a TTL delivers stale data. Balance freshness requirements, query repetition, time ranges, variable scopes, tenant isolation, and incident response.

### 13.3. Moving Time Ranges

Queries from `now-1h` to `now` shift bounds each tick, producing different cache hit behavior than absolute time ranges. Measure against real query patterns.

### 13.4. Never Use Cache to Mask Ingest Failures

Caches serving stale results can make panels look populated even while telemetry pipelines are down. Display timestamps/freshness and alert on staleness.

## 14. Recording Rules and Pre-Aggregation

### 14.1. When Worth Considering

- Same heavy expression queried continuously across dashboards;
- Expensive p95/aggregation queries;
- Overview dashboards needing steady aggregated data;
- Long-range reporting needing rollups;
- Clear ownership and governance policies exist.

### 14.2. When to Avoid

- Rarely used queries;
- Frequently changing sources;
- Rules that inflate cardinality;
- Unacceptable added lag;
- Undefined semantics and labels;
- Rule evaluation cost exceeds saved query cost.

### 14.3. Account for Total Cost

~~~text
Before:
  N dashboards × refresh rate × query cost

After:
  Recording rule evaluation cost
  + storage cost
  + lighter dashboard query cost
  + maintenance cost
~~~

Never treat recording rules as free merely because they execute ahead of dashboards.

## 15. Table Granularity and Transformations

- A Table panel returning 50,000 rows slows down the browser even when the backend query finishes fast.
- `Join by field`, `Group by`, `Reduce`, and `Organize fields` consume extra CPU/RAM and render time.
- Join by service/region rather than row position.
- `Reduce` Last non-null can display stale samples after a datasource stops updating; include a freshness indicator.
- Top N reads far more cleanly than thousands of series, while requiring clear explanation of scope and omitted entries.

Transformations typically process data frames rather than issuing new PromQL queries. Measure frontend processing separately.

## 16. Long Time Spans: Controlled Rollups and Downsampling

### 16.1. Raw Data vs. Long-Range Trends

Raw metrics retain high resolution over short periods, while long-term storage relies on downsampling/rollups. A 30-day dashboard rarely needs raw 15-second points when answering trend questions.

### 16.2. Do Not Lose Critical Spikes

Average rollups can erase brief spikes. For incident analysis, retain max/percentile or appropriate raw resolution depending on the question.

### 16.3. SLO Windows

Daily/weekly SLOs aggregate per exact window definitions. Never compute a naive error ratio by averaging downsampled ratios when numerators/denominators and traffic weights differ.

### 16.4. Document Data Resolution

Panel or dashboard descriptions should note when data is rolled up/downsampled, especially when readers compare against raw incident dashboards.

## 17. Variables and Conditional Granularity

- Set narrow default variable values.
- Avoid `All` by default when query/repeat cardinality is high.
- Chained variables incur option queries and cascades.
- One panel with `sum by(service)` and multi-value differs from a panel repeated per service.
- Variables are not security boundaries; backend permissions enforce isolation.

## 18. Choosing Sensible Time Ranges

- Last 15m: active triage;
- Last 1h: recent progression;
- Last 6h: shift overview;
- Last 24h: intraday comparison;
- Last 7d: weekly trends;
- Absolute range: incident reproduction.

Overly wide ranges inflate data; overly narrow ranges lack samples for rates/histograms or lose context. Record timezones and use absolute `from`/`to` for incident forensics.

## 19. Setting Layer-by-Layer Latency Budgets

| Layer | Metric | Question |
|---|---|---|
| Browser | Time to usable/render | Are primary signals visible yet? |
| Grafana API | Dashboard/query orchestration | Any queueing or slow processing? |
| Datasource plugin | Request processing/queue | Is the plugin a bottleneck? |
| Backend | Query execution p95 | How long does the query engine take? |
| Data volume | Series/points/bytes/lines/spans | Are outputs oversized? |
| Frontend transforms | CPU/memory/render duration | Does the browser lag? |
| End-to-end | Time to actionable dashboard | Can on-call act in time? |

Illustrative lab budget: first useful overview under 3 seconds, main panels under 5 seconds, drilldown under 8 seconds. These are not Grafana SLAs; teams set real targets based on needs and infrastructure.

## 20. Before and After Optimization Benchmark Workflow

~~~mermaid
flowchart TD
    A["Choose question and SLO"] --> B["Record baseline dashboard/config"]
    B --> C["Measure queries, points, latency, resources"]
    C --> D["Propose one change"]
    D --> E["Verify metric semantics"]
    E --> F["Benchmark same time range/selection"]
    F --> G{"Quality + speed + cost met?"}
    G -->|Yes| H["Review and promote"]
    G -->|No| I["Rollback or try another approach"]
~~~

### 20.1. Record Baseline

- Dashboard UID/revision;
- Grafana/plugin/backend versions;
- Time range and variables;
- Refresh interval;
- Panel dimensions;
- Max data points/Min interval;
- Number of panels/targets;
- Repeated instances;
- Users/sessions;
- Cache state;
- Query durations, series, samples/bytes;
- Browser ready time.

### 20.2. Change One Variable Group at a Time

For instance, cut repeated instances first, then tune step. Changing refresh, queries, aggregations, and caches simultaneously hides which edit helped or caused regressions.

### 20.3. Preserve Accuracy

Compare RPS/error ratio/p95 over matching scope/time ranges. Check spikes and incident windows. Never judge solely by smoother-looking charts.

### 20.4. Test Warm and Cold Cache

State clearly whether caches were cold or warm. Report p50/p95 across multiple runs rather than cherry-picking the fastest warm run.

### 20.5. Test Peak Scenarios

Test `All`/large service scopes, multiple viewers, wide time ranges, and short refreshes in the lab. Never generate load tests that disrupt production.

## 21. Lab: Balancing Granularity and Cost

### 21.1. Prerequisites

- Lab Grafana;
- Real Prometheus metrics or test datasource;
- Dashboard with an overview and a detail panel;
- Query Inspector;
- Browser Network/performance tools where authorized;
- Never benchmark production without approval.

### 21.2. Step A — Define Question

Example: On-call needs to spot checkout 5xx within 15 minutes, identify the failing service/region, and open logs/traces.

### 21.3. Step B — Record Source Resolution

Record scrape interval, instrumentation cadence, retention, and backend capabilities. Do not expect 1-second updates when exporters scrape every 30 seconds.

### 21.4. Step C — Build Overview

RPS by service panel:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[$__rate_interval])
)
~~~

5xx ratio panel:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[$__rate_interval])
)
~~~

p95 panel if a classic histogram exists:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="lab"
    }[$__rate_interval])
  )
)
~~~

If metrics are absent, substitute real lab telemetry and note the limitation explicitly.

### 21.5. Step D — Test Three Step Levels

For example, test 15s, 30s, and 60s steps across the same 1h range. Record points per series, query duration, visible spikes, panel ready time, and backend resources if available.

### 21.6. Step E — Test Three Time Ranges

15 minutes, 1 hour, 24 hours. Keep panel width and Max data points constant to observe interval adaptation. Record actual query steps in Inspector.

### 21.7. Step F — Test Cardinality

Compare:

- `sum by (service)`;
- `sum by (service, region)`;
- `sum by (service, route, status_code)`.

Record series/output point counts and timings. Never retain dimensions simply because you can.

### 21.8. Step G — Test Repeated Details

Build a panel repeated by `service`. Select 1, 5, and 20 values if dataset allows. Record instances, query executions, and browser rendering.

### 21.9. Step H — Test Refresh

Set 15s and 60s in the lab; measure query executions/minute, freshness, and p95 latency. Pick the interval matching operational needs.

### 21.10. Step I — Logs/Traces Drilldown

If Loki/Tempo exist, replace an always-running logs panel with a data link opening Explore scoped by service/time. Measure the overview dashboard before and after, then verify drilldown still works.

### 21.11. Step J — Recording Rules/Caching If Authorized

Test only if lab infrastructure supports it. Measure cold/warm caches and rule evaluation/storage costs. Never create production rules casually.

### 21.12. Step K — Compare

| KPI | Baseline | Optimized Design | Conditions |
|---|---|---|---|
| Dashboard ready p50/p95 | | | Same browser/time |
| Query duration p50/p95 | | | Same query scope |
| Series/points | | | Same time range |
| Backend CPU/bytes | | | If measurable |
| Refresh load/min | | | Same sessions |
| Browser memory/render | | | Same viewport |
| Error ratio correctness | | | Acceptable tolerance |
| p95 latency correctness | | | Histogram semantics |
| Spike visibility | | | Known test window |
| Drilldown success | | | Loki/Tempo links |
| Data freshness | | | Same ingest state |

### 21.13. Step L — Conclusions

Document chosen step/Max data points/refresh, rationale for kept or dropped dimensions, latency/cost outcomes, and remaining trade-offs.

## 22. Case Study: Cutting Points Misses a 20-Second Spike

A 24h dashboard loads slowly. The team raises step from 15 seconds to 5 minutes. The dashboard speeds up, yet brief incident spikes disappear.

Root cause: a 5-minute step lowers output points while a 20-second spike can fall between evaluation points; average aggregations further dilute brief spikes.

Remediation:

1. Separate long-range trends from incident detail.
2. Keep a coarse step for 24h/7d dashboards.
3. Use a 15m/1h dashboard with smaller steps for investigations.
4. Use max/appropriate rollups if spike detection is the goal and semantics hold.
5. Ensure scrape interval is short enough to capture the spike.
6. Test against known incident windows.

**Lesson:** More points are not always better, yet fewer points are not always safe. Resolution must fit the duration of events you must catch.

## 23. Case Study: One Overview Query Is Cheaper Than Repeated Panels Yet Still Too Heavy

A team replaces 50 repeated panels with one `sum by(service)` panel. Query targets drop from 50 down to 1, yet the Prometheus query remains slow.

Root cause: the aggregated query still scans huge series across services, routes, statuses, instances, and histogram buckets over a long range and small step.

Remediation:

- Scope environment/cluster;
- Aggregate away unneeded dimensions properly;
- Adjust time range/step sensibly;
- Use recording rules if queries repeat and cost analysis favors them;
- Separate overview and drilldown;
- Measure scanned samples/series if exposed by the backend.

**Lesson:** Query count is only one workload indicator, not a complete cost metric.

## 24. Acceptance Matrix

| ID | Check | PASS When |
|---|---|---|
| B-01 | Operational question | Clear question and audience defined |
| B-02 | Source resolution | Scrape/instrumentation intervals known |
| B-03 | Query step | Fits time range and target events |
| B-04 | Rate window | Enough samples and accurate semantics |
| B-05 | Max data points | Critical spikes preserved |
| B-06 | Min interval | Checked per plugin/version |
| B-07 | `$__interval` | Interpolated value verified |
| B-08 | `$__rate_interval` | Scrape config accurate |
| B-09 | Cardinality | Series/output within budget |
| B-10 | Aggregation | Metric semantics preserved |
| B-11 | Histogram | Quantiles computed accurately |
| B-12 | Time range | Sufficient context without wasteful scans |
| B-13 | Refresh | Aligned with SLO and data sources |
| B-14 | Concurrency | Multi-viewer scenario tested |
| B-15 | Prometheus | Query duration/series measured |
| B-16 | Loki | Scan scope/parsing measured |
| B-17 | Tempo | Search scope/retention checked |
| B-18 | Transformations | Frontend/backend processing reasonable |
| B-19 | Cache | TTL and freshness understood |
| B-20 | Recording rules | Evaluation/storage costs accounted for |
| B-21 | Browser | Rendering/DOM/data frames acceptable |
| B-22 | Drilldown | Context and links accurate |
| B-23 | No data/stale | No fake Healthy states shown |
| B-24 | Regression | Known spikes/SLOs preserved |
| B-25 | Rollback | Revision and rollback plan exist |

Record PASS/FAIL/BLOCKED/NOT APPLICABLE with evidence. Never mark PASS simply because the dashboard opens quickly.

## 25. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Smaller step is always better | Excess points and query work | Match scrape/resolution |
| Larger step is always better | Lost spikes | Separate trends and detail |
| Max data points is purely cosmetic | Alters query resolution | Check Inspector |
| Scrape interval = refresh interval | Repeatedly reads same sample | Design independently |
| Rate window = query step | Breaks counter math | Understand both spans |
| One target is always cheap | Can scan huge cardinality | Measure backend work |
| `sum by` too few labels | Loses needed breakdown | Overview + drilldown |
| Keeping all labels | High cardinality | Keep only useful dimensions |
| `topk` eliminates all scan cost | Backend still evaluates inputs | Filter/pre-aggregate |
| Recording rules are free | Increases evaluation/storage | Account for total cost |
| Caching is always good | Stale data | Tune TTL/freshness |
| Fast refresh creates realtime data | Outpaces scrape without adding data | Align with ingestion/SLO |
| Every panel must load at once | Needless detail queries | Progressive drilldown |
| One overview query replaces all detail | Loses investigation depth | Link to detail |
| Always-on logs panels in overview | Huge scans | Open Explore on demand |
| A trace link is a trace query | Unclicked links may not query | Separate events |
| Browser does not affect performance | Dense points/transforms lag UI | Measure frontend |
| Measuring averages only | Hides tail latency | Use p95/p99 |
| Comparing runs with differing time ranges | Skewed conclusions | Hold benchmark conditions fixed |
| Cutting cost while breaking metrics | Bad operational decisions | Prevent semantic regressions |

## 26. Self-Assessment Exercises

### Exercise A — Points

6-hour range, 30-second step, 40 series. Estimate output points. Does this formula reveal backend scanned samples?

### Exercise B — Resolution

Prometheus scrapes every 30s; panel step is 1s. What happens, and when might a small step still make sense?

### Exercise C — Rate

Explain the difference between a 5-minute rate window and a 30-second query step. Why must you not replace the rate window with the step?

### Exercise D — Max Data Points

A 600-pixel-wide panel over 30 days has an unusually high Max data points setting. State risks and how to test lowering resolution.

### Exercise E — Cardinality

A metric carries `service`, `route`, `method`, `status`, `pod`, and `instance`. An overview dashboard needs RPS by service. Which labels should stay in aggregation and why?

### Exercise F — p95

A team computes `avg(per-pod p95)` to cut series counts. Why is this wrong? Write the proper histogram query.

### Exercise G — Refresh

A dashboard refreshes every 5s while scraping every 30s. State the trade-offs and how to pick a new refresh interval.

### Exercise H — Multi-User

N=20 logical executions/tick, 30s refresh, 10 sessions. Compute logical executions/minute. Explain why backend cost cannot be deduced from that count alone.

### Exercise I — Logs

A LogQL query scans 24h of all logs before parsing JSON. Propose scope/selectors and a drilldown workflow.

### Exercise J — Tempo

TraceQL returns few traces. Can you conclude the query was cheap or zero errors occurred? Factor in sampling/retention and query scope.

### Exercise K — Cache

A 10-minute cache TTL lowers backend CPU, yet the dashboard SLO requires 1-minute updates. Does this fit? What freshness contract is needed?

### Exercise L — Recording Rules

A heavy query is called by 20 dashboards every 15 seconds. When do recording rules pay off, and what costs must be included?

### Exercise M — Long-Range

A 30-day dashboard reads raw 15-second data. Propose a trend/rollup architecture that still catches incident spikes.

### Exercise N — Browser Lag

Backend query p95 is 300 ms, yet the dashboard lags for 8 seconds. Check data points, transformations, DOM/panels, and rendering.

### Exercise O — Regression

An optimization raising step to 5 minutes speeds up the dashboard yet drops a 20-second spike. Design a test suite to catch such regressions.

## 27. Pre-Release Dashboard Checklist

- [ ] Operational purpose and questions clearly defined.
- [ ] “Detailed enough” defined per panel type.
- [ ] Scrape/instrumentation intervals recorded.
- [ ] Query step, rate window, and refresh separated.
- [ ] Max data points checked against panel width.
- [ ] Min interval and `$__interval` verified.
- [ ] `$__rate_interval` matches scrape configuration.
- [ ] Time range fits needs instead of overly wide defaults.
- [ ] Output points/series estimated.
- [ ] Cardinality labels audited.
- [ ] Counter/gauge/histogram semantics accurate.
- [ ] Error ratio numerator/denominator share matching scope.
- [ ] p95/p99 calculated accurately.
- [ ] Clear boundary between overview and drilldown.
- [ ] Repeated panels/rows do not create excessive default load.
- [ ] Variables and Include All controlled.
- [ ] Refresh interval matches ingestion/SLOs.
- [ ] Multi-viewer/incident surges factored in.
- [ ] Prometheus query duration/series measured.
- [ ] Loki scan bytes/streams checked.
- [ ] Tempo search scope/retention checked.
- [ ] Transformations do not overload the browser.
- [ ] Cache TTLs preserve freshness.
- [ ] Recording rules have documented cost/owners.
- [ ] Long-range data uses suitable rollups/downsampling.
- [ ] Known spikes are not lost to step/aggregation.
- [ ] Dashboard ready p50/p95 measured.
- [ ] Query latency p50/p95 measured.
- [ ] No data/stale/zero distinguished.
- [ ] Data links preserve service/time/tenant context.
- [ ] Viewer RBAC and datasource permissions accurate.
- [ ] Before/after benchmarks exist under identical conditions.
- [ ] Source revision, owner, and rollback plan exist.
- [ ] Re-tested after Grafana/plugin/backend version updates.

## 28. Key Takeaways

**Granularity is a design decision, not “higher is always better.”** Panels need enough resolution to answer operational questions: catching spikes, isolating services/regions, evaluating SLOs, or drilling down into logs/traces. Expanding time ranges, shrinking steps, or adding labels, series, or repeated panels drives up data points, query work, and frontend/backend costs.

Distinguish scrape interval, query step, rate window, Max data points, refresh interval, and storage resolution. Pick aggregated overviews for broad questions, scoped detail for services/regions, and request-level investigations in Explore when needed. Evaluate Prometheus series/samples, Loki bytes/streams, and Tempo searches separately, alongside cache freshness, recording-rule costs, browser transformations, and concurrency.

A trustworthy process is **define question → pick resolution → estimate → measure p50/p95 and backend work → verify metric semantics → optimize → regression test**. A dashboard counts as optimized only when speed and cost improve while operators still see true events, accurate scope, and actionable evidence.
