# What Is a Recording Rule and When Should You Precompute?

A Grafana dashboard has 20 panels. Every 30 seconds, each panel runs a PromQL expression over tens of thousands of HTTP request series from multiple pods. When 50 people view it simultaneously, many queries must repeat `rate()`, `sum()`, and histogram aggregations over the same raw data. Prometheus may have to read many samples, consume significant CPU/memory, and take a long time to return results. A **recording rule** changes how this works: precompute frequently reused expressions, write the results to the TSDB as **new time series**, and let dashboards/alerts query those series.

However, you should not create a rule just because a query looks complex. A rule runs periodically **even when nobody has the dashboard open**, incurring ongoing evaluation and storage costs. Recording rules also have a fixed time resolution, can drop important labels, and **do not automatically backfill historical data**. Choosing the wrong thing to precompute can hide data needed during incident investigation.

In the **Recording Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson guides you from concepts, practical calculations, and rule configuration to testing, deployment, performance observation, connecting Grafana/alerting, and deciding whether to invest in precomputation for high-series/high-cardinality systems.

## 1. Learning Outcomes

After this lesson, you can:

1. Correctly define a recording rule and the lifecycle **read raw metrics → evaluate PromQL → store new series → query again**.
2. Distinguish recording rules from **scrape**, **HTTP range query**, **alerting rule**, **dashboard transformation**, and **query cache**.
3. Explain when precomputing helps and when creating a rule only increases load or loses data dimensions.
4. Write `rule_files`, `groups`, `interval`, `record`, `expr`, and `labels` configurations with valid YAML.
5. Design the metric name and label set of recording series; understand `by`/`without`, Counter resets, properly weighted ratios, and histograms.
6. Distinguish `scrape_interval`, `evaluation_interval`, `group.interval`, the `[5m]` window, and `query_range step`.
7. Verify that a rule is loaded and producing data using `promtool`, the Prometheus UI, the `/api/v1/rules` API, and time series queries.
8. Control risks of missed evaluations, staleness, expensive queries, cardinality, and schema changes of recording series.
9. Know the release, testing, impact assessment, and rollback process before bringing a recording rule to production.

## 2. The Shortest Definition

A **recording rule** is a rule in Prometheus: **at each scheduled evaluation time, run a PromQL expression and write its result under a new metric name**.

Example:

~~~yaml
groups:
  - name: api-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

If the input has hundreds of pods for the `checkout` service in production, the expression may produce **one instant result** for the `{service="checkout",environment="prod"}` group. Every 30 seconds, Prometheus stores that result as a sample of the series:

~~~text
service:http_requests:rate5m{service="checkout",environment="prod"}  83.2
~~~

The value `83.2` is **requests/second averaged over a 5-minute window**, not 83.2 requests in 30 seconds, and not a counter that has increased since startup.

Once the rule has data, the dashboard only needs:

~~~promql
service:http_requests:rate5m{service="checkout",environment="prod"}
~~~

That is, reading the **precomputed series**, instead of having to recompute `sum by (...)(rate(raw_counter[5m]))` over hundreds of raw series on every render.

**Point to remember:** this **writes additional time series** on a schedule; it **does not modify** or delete the raw data being scraped. Nor does it "write each HTTP request result to a database" like a business event log.

## 3. Data Flow Before and After Adding a Recording Rule

~~~mermaid
flowchart TB
    APP["Exporter / Spring Boot / node exporter"] --> SCRAPE["Scrape every 15s"]
    SCRAPE --> RAW["Prometheus TSDB: raw series<br/>instance, service, status..."]
    RAW --> DIRECT["Before: Grafana/alerts run<br/>sum(rate(raw[5m])) repeatedly"]
    RAW --> EVAL["Recording rule group<br/>evaluates every 30s"]
    EVAL --> RECORD["Prometheus TSDB: recording series<br/>service:http_requests:rate5m"]
    RECORD --> DASH["After: Grafana queries recording metric name"]
    RECORD --> ALERT["Alerting rule reads recording metric"]
    RAW --> DEBUG["Drill-down/debugging still uses raw series"]
~~~

Note the differences:

| Before creating the rule | After creating the rule |
|---|---|
| Dashboard runs the full complex expression when viewed | Rule runs the expression in advance on a schedule; dashboard reads stored results |
| No extra recording series | **Additional** recording series in TSDB |
| Can change `by`, window, labels at query time | Aggregated dimensions and the rule's original window **cannot be changed** on already stored series |
| Granularity depends on available raw data | Granularity of recording series depends on the rule's interval |
| Cost is primarily incurred at query time | Cost shifts partially to **every rule evaluation**, even when nobody is viewing |
| No rule operations needed | Must test, reload, monitor, and keep name/labels stable |

## 4. Four Similar-Looking Concepts That Are Not Synonymous

| Mechanism | What does it do? | Creates new time series in TSDB? | When does it run? |
|---|---|---|---|
| **Scrape** | Reads new samples from the target's `/metrics` endpoint | **Yes**, under the scraped metric name | According to `scrape_interval` |
| **Instant/range query** | Evaluates PromQL at one/multiple evaluation timestamps | **No**, does not automatically persist results as a metric | When called by client/API/dashboard |
| **Recording rule** | Evaluates PromQL and writes output under `record` | **Yes** | According to the rule group schedule |
| **Alerting rule** | Evaluates conditions, manages pending/firing states, sends to Alertmanager | Does not create recording-style application metrics; Prometheus has separate alert state metrics | According to the rule group schedule |

**Query cache** on the Grafana, proxy, or backend side typically only reuses results of certain previous requests within a time limit; it does not implicitly write a new metric to be queried by PromQL name like a recording rule. **Dashboard transformation** processes already-queried data on the display side and does not reduce the cost Prometheus incurs reading raw samples for the original expression.

### A Recording Rule Is Not Alertmanager

A recording rule **does not have `for`, `severity`, or `annotations` like an alert**, and does not actively send notifications. It only stores data. If you want alerts, write an **alerting rule** that consumes the recorded metric or the original PromQL:

~~~yaml
groups:
  - name: api-throughput-alert
    rules:
      - alert: ApiThroughputUnexpectedlyHigh
        expr: service:http_requests:rate5m{environment="prod"} > 1000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "API traffic spiked on {{ $labels.service }}"
~~~

This is only an illustrative threshold; it must be determined based on actual capacity and operational objectives.

## 5. Why Can Precomputing Be Faster?

Suppose an expression for service throughput must compute over **20,000 raw series**. A dashboard has 10 similar panels/queries refreshing every 30 seconds; the same dashboard is opened by many users.

Without a recording rule:

~~~text
User opens dashboard
  → Grafana calls query_range(...)
  → each request runs rate and sum over raw Counter series
  → returns multiple evaluation points
~~~

With a recording rule:

~~~text
Every 30 seconds Prometheus computes automatically:
  20,000 raw series → sum(rate(...[5m])) → e.g., 30 service series

When dashboard is opened:
  reads service:http_requests:rate5m{...} (samples already in TSDB)
~~~

**The benefit is avoiding repeating heavy computations for multiple consumers**, often reducing query load and dashboard response latency. However, to estimate the benefit, you must measure: series count, samples read, dashboard refresh frequency, original query duration, rule evaluation cost, and the number of new recording series.

There is no simple multiplication like "20,000/30 = exactly 667 times faster": the engine has other optimizations, caches, and limits; recording rules also cost periodic CPU, WAL/chunk writes, index, and storage.

## 6. When Should You Create a Recording Rule?

| Situation | Why consider it | Decision guidance |
|---|---|---|
| Same complex expression appears in multiple dashboards/alerts | Computation repeated many times | **Should** benchmark and precompute |
| Computing `rate()` over very many series then aggregating to a few service labels | Can sharply reduce result set size | **Should**, with a clear output label set |
| Computing histogram p95 from thousands of bucket series, used frequently | Bucket aggregation is expensive | Record appropriate buckets/rates, or p95 if no re-aggregation is needed |
| Long history queries, dashboards viewing several weeks | Raw queries over many points consume resources | Can use recorded series if resolution/retention meet requirements |
| Multiple alerts use the same numerator/denominator | Avoid recomputing and standardize calculation | Record additive components |
| Very small query, only a few series, rarely used dashboard | Rule cost may outweigh benefits | **Usually not needed yet** |
| Ad hoc investigation questions constantly changing labels/windows | Hard to pick a standard output to record | Use raw PromQL first |
| Semantics, labels, and owner are undefined | Easy to create wrong metrics with nobody maintaining them | Should not record yet |
| System is short on disk/TSDB head memory | Rules create additional series | Evaluate costs first |
| Recomputing everything per tenant or user ID | Can cause cardinality explosion | Do not use dynamic labels; fix instrumentation model |

A pragmatic criterion: create a rule when **at least one expression has proven expensive, is frequently reused, has stable labels/units, and matters for operational latency**. If you only "feel the query is long", measure first.

## 7. When Should You **Not** Precompute?

A recording rule can make results worse when:

1. The query is cheap and rarely called, yet the rule runs 24/7.
2. The output retains almost all raw labels, so the number of newly written series is nearly equal to the raw series count.
3. You need to query many different windows, such as `rate(...[1m])`, `[5m]`, `[1h]`, while the rule only precomputes a fixed window.
4. You need to drill down by `route`, `instance`, `region` later, but the rule already dropped them.
5. You need to catch very short spikes, while the rule only writes one point per minute.
6. Raw data quality is not yet under control: abnormal Counter resets, wrong labels, missing scrapes, incompatible buckets.
7. You want to "extend retention" without proper retention/storage policies — recording rules **do not automatically extend** server retention.
8. You want exact transaction reconciliation or financial reporting; extrapolated Counter figures still do not replace event logs/ledgers.

Before creating a rule, try fixing the original query with appropriate labels, reducing cardinality in instrumentation, tuning Grafana `step` reasonably, and checking whether the dashboard is querying denser data than required.

## 8. Time Counters: Scrape, Rule, Range Selector, and Chart

Assume the configuration:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

A rule group:

~~~yaml
groups:
  - name: api-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
~~~

A dashboard calls an HTTP range query with `step=1m`. There are **four time meanings**:

| Duration | Where it appears | Question it answers |
|---|---|---|
| `scrape_interval: 15s` | Scrape config | How often is a raw sample collected from the target? |
| `evaluation_interval: 1m` | Global config | Default evaluation interval for groups **that do not declare their own interval**? |
| `interval: 30s` | Rule group | How often do the rules in this group run? |
| `[5m]` | PromQL `rate()` | At **each evaluation**, how far back do we look at raw Counter samples? |
| `query_range step=1m` | Grafana/API | How often is a recorded value read/plotted on the chart? |

The rule group above creates one recorded sample roughly every **30 seconds** if evaluation succeeds, even though scraping occurs every 15 seconds and the expression looks back 5 minutes. A range query with `step=1m` only **reads/evaluates the recorded series** every minute; it does not make the rule start running on a different schedule.

### Illustrative Timeline

~~~text
Raw scrape:        :00 :15 :30 :45 :00 :15 :30 :45 ...
Rule evaluation:   :00     :30     :00     :30     ...
Dashboard step:    :00             :00             ...
Rate window:       (t-5m, t] at EACH rule run
~~~

**Do not set `interval=1s` to get "real-time" results when the target is scraped every 30 seconds.** Most of those evaluations will still rely on old raw samples, increasing cost without creating new physical observations.

## 9. How Prometheus Stores Recording Series

Each time a rule group runs successfully, Prometheus:

1. Evaluates `expr` at the timestamp chosen by the group.
2. Receives an instant vector result (one or more elements) with values and label sets.
3. Assigns the **new metric name** from the `record` field and applies configured rule/group labels if present.
4. Writes the new samples to local storage following TSDB mechanisms.
5. Allows querying from the API/PromQL using the **new metric name** just like any other series.

Hypothetical example:

| Evaluation timestamp | Rule output | Written sample |
|---|---|---|
| 12:00:00 | checkout/prod = 80 req/s | `service:http_requests:rate5m{service="checkout",environment="prod"} 80` |
| 12:00:30 | checkout/prod = 83 req/s | `... 83` |
| 12:01:00 | checkout/prod = 78 req/s | `... 78` |

These are samples **of a Gauge-like derived metric for rate**, not cumulative Counter values. Do not use:

~~~promql
# SEMANTICALLY WRONG: this is already a precomputed rate, which can go up and down.
rate(service:http_requests:rate5m[5m])
~~~

To find the highest speed from a recorded rate over one hour:

~~~promql
max_over_time(service:http_requests:rate5m[1h])
~~~

The result is the **maximum value among the recorded samples of the 5-minute rate** over one hour, not the absolute peak requests per second between scrapes/rule evaluations.

## 10. Minimal YAML Structure

Two different configuration places:

**Main Prometheus configuration file, e.g., `prometheus.yml`:**

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Separate rule file, e.g., `/etc/prometheus/rules/health.rules.yml`:**

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

Querying the result:

~~~promql
job:up:sum
job:up:sum{job="prometheus"}
~~~

Here `up` is a Gauge that is 1 when scraping succeeds and 0 when scraping fails, so `job:up:sum` reflects **the number of targets currently having up=1 at an evaluation timestamp**, not the total expected targets. If a job has no series left, the result may be absent rather than becoming 0.

**Important:** the `rule_files` path must be visible **from the Prometheus process** (for example, inside the container), not merely existing on the host. If running with Docker/Kubernetes, you must mount the corresponding file or ConfigMap. These YAML examples are learning content; no other files in the repository are created/edited by the worker.

## 11. Rule Group Configuration Fields

| Field | Role | Notes |
|---|---|---|
| `groups[].name` | Rule group name, unique within the file | Used to track group health/evaluation |
| `groups[].interval` | Execution schedule of the group | If omitted, inherits `global.evaluation_interval` |
| `groups[].rules[].record` | Output metric name | Must be a valid metric name; avoid colliding with other names |
| `groups[].rules[].expr` | PromQL expression to evaluate | Should produce an instant vector with clear semantics |
| `groups[].rules[].labels` | Labels added/overridden for the rule's output | Can alter identity and overwrite existing labels |
| `groups[].labels` | Default labels added to rule outputs in the group | Rule-specific labels can override group labels |
| `groups[].limit` | Limit on the number of series/alerts a rule in the group can produce | Exceeding the limit may cause **the entire rule output to be discarded**, not merely truncated |
| `groups[].query_offset` | Evaluates the group at a timestamp shifted into the past | Useful when raw samples arrive late; depends on Prometheus version |

Do not treat `limit` as a way to "pick the best 100 series". When exceeding the limit, Prometheus treats it as a **rule evaluation error**; you need to fix cardinality/selectors rather than hoping it safely keeps 100 series.

### Rule Ordering Within a Group

Rules in **the same group** are evaluated **sequentially**, at the same evaluation timestamp. You can create a first recording series and then have a second rule use it within the same group:

~~~yaml
groups:
  - name: api-rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )

      - alert: ApiRequestRateHigh
        expr: service:http_requests:rate5m{environment="prod"} > 1000
        for: 10m
        labels:
          severity: warning
~~~

**Do not rely on execution order between different groups** to assume rule B always reads the latest sample just written by group A in the same second. Groups may be evaluated in parallel, and cross-group dependencies may read data from the previous evaluation. When there is a strict dependency chain, design the group/order or read delay appropriately.

## 12. Recorded Metric Names Should Be Self-Explanatory

Official Prometheus recommendations use the form:

~~~text
<aggregation_level>:<metric_name>:<operations>
~~~

Examples:

~~~text
job:up:sum
service:http_requests:rate5m
service:http_request_duration_seconds:mean5m
service:http_requests:rate5m
~~~

Meaning:

- **Aggregation level**: the grouped scope, e.g., `job`, `service`, `service_region`.
- **Metric name**: recalls the source metric and unit, following the organization's naming convention.
- **Operations**: what was done (e.g., 5-minute rate, sum, mean); should clearly indicate the window and order of operations.

You do not have to copy example names verbatim into production. You need to agree on:

1. **What quantity** and **what unit** does the recorded metric measure?
2. What labels remain in the output, and are those labels stable?
3. Are the window and rule schedule clearly documented?
4. Does another recorded metric with the same name and overlapping label set created by another team already exist?
5. Are any consumers depending on an old name?

For Counter `http_requests_total`, the `rate` value is no longer a cumulative Counter, so **the `_total` suffix is usually dropped** in recording rate names. Avoid naming a recorded rate with `_total` and misleading people into thinking they can apply `rate` to it again.

### Why the Colon?

The `:` character is valid in Prometheus metric names and is commonly used to distinguish **precomputed metrics** from direct exporter metrics. This is an **identification convention**, not mandatory syntax for Prometheus to know whether a series comes from a recording rule.

## 13. Output Labels Are a Data Contract

Suppose a raw Counter has:

~~~text
http_requests_total{
  job="api",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  instance="pod-a",
  method="POST",
  code="200"
}
~~~

Query:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

keeps only two labels `service`, `environment` — dropping `region`, `instance`, `method`, `code`, and `job`. If this recorded series is used for an alert, the on-call engineer cannot recover the dropped `region` simply by adding `by(region)` on the recorded metric.

### `by` and `without` Are Design Choices

~~~promql
# Keep exact labels in the output contract.
sum by (service, environment) (
  rate(http_requests_total[5m])
)

# Drop the two replica labels, while keeping OTHER EXISTING LABELS.
sum without (instance, pod) (
  rate(http_requests_total[5m])
)
~~~

Prometheus naming/aggregation recommendations favor intentional `without` to preserve useful labels like `job`. However, in systems with many dynamic labels from deployment/discovery, `without` can **automatically retain new labels**, increasing output series and changing the contract. `by` enforces a strict schema control but risks dropping important metadata. Choose one approach **with justification**, and include the output label set in testing.

### Configured Labels Can Overwrite

~~~yaml
groups:
  - name: demo
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service, environment) (rate(http_requests_total[5m]))
        labels:
          owner_team: platform
~~~

The label `owner_team: platform` is attached to every output series of this rule. Use such a fixed label **only when all series truly belong to the same owner**; if multiple teams are aggregated together, attaching one shared owner may cause Alertmanager to route to the wrong people. Rule `labels` values can **overwrite** colliding labels on the output, so collisions/metadata sources must be controlled.

## 14. Counter: Always Handle Resets Before Aggregating

A common recording rule:

~~~yaml
groups:
  - name: api-requests
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Because `http_requests_total` is a Counter, you must call `rate()` on **each instance series** before `sum`. If a pod restarts, its Counter resets to a small value; summing the Counters first and then taking rate can hide resets and produce spikes/wrong numbers.

Wrong:

~~~promql
# Invalid under standard range selector syntax.
rate(sum by (service) (http_requests_total)[5m])
~~~

Rewriting with a subquery may be syntactically valid, but **still handles resets in the wrong direction**:

~~~promql
# DO NOT use for multiple Counter instances:
rate(
  (sum by (service) (http_requests_total))[5m:1m]
)
~~~

A recorded rate has units of **requests/second** and fluctuates up and down. Do not use `increase(recorded_rate[5m])` to compute request counts because a recorded rate is not a Counter. If you truly need the number of requests increased over another window, go back to the raw Counter and `increase(...[window])`, or design a dedicated rule/window with clear semantics.

## 15. Recording Numerator/Denominator Instead of Only Recording Ratio

Suppose you need mean HTTP duration per service:

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

This is a mean **weighted by the number of observations**, not a simple average of each pod's mean. You can record the two components:

~~~yaml
groups:
  - name: service-duration-components
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:sum_rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_sum{
              job="api"
            }[5m])
          )

      - record: service:http_request_duration:count_rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count{
              job="api"
            }[5m])
          )
~~~

Then:

~~~promql
# Unit: seconds/observation (if source duration metric is in seconds).
service:http_request_duration_seconds:sum_rate5m
/
service:http_request_duration:count_rate5m
~~~

Benefits of recording components rather than only the mean:

- Can monitor **minimum traffic** from the count-rate to avoid drawing strong conclusions when observations are low.
- Can re-aggregate with proper weighting from the components **if the needed label set is still present**.
- Multiple dashboards/alerts can use count-rate and duration-rate separately without recomputing from raw.

Conversely, if you only record each pod's mean and then run `avg by(service)(pod_mean)`, low-traffic pods get equal weight to high-traffic pods, making the service-wide mean wrong. Similarly, **record error count-rate and total count-rate**, then divide; do not average pod error ratios.

## 16. Histogram: What to Record to Still Compute p95?

### Classic Histogram

A classic histogram has Counter buckets:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}
~~~

For p95 per service/environment to remain accurate, you must keep **the `le` label** when aggregating buckets:

~~~yaml
groups:
  - name: service-duration-histogram
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (service, environment, le) (
            rate(http_request_duration_seconds_bucket{
              job="api"
            }[5m])
          )
~~~

Querying from recorded buckets:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m{
    environment="prod"
  }
)
~~~

**Dropping `le` before recording destroys the bucket structure**, leaving no way to recover the distribution from that series. If you only record an already-computed p95 per service, you can plot that p95, but you **cannot** combine p95 values across multiple services/regions to reconstruct a properly weighted overall p95.

### Native Histogram

If the `http_request_duration_seconds` metric is actually a **native histogram Counter**, `rate` returns histogram samples instead of a set of float `_bucket{le=...}` series:

~~~yaml
groups:
  - name: native-duration
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds{
              job="api"
            }[5m])
          )
~~~

Reading the recorded native histogram:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m{
    environment="prod"
  }
)
~~~

Native histograms store the bucket structure inside the histogram sample; **there is no `le` label** like classic histograms. You must check bucket schema compatibility and Prometheus version. When migrating between classic and native, do not sum **both representations of the same observations**, as that would double-count.

## 17. Recording Rules and Time Precision

A recorded series evaluated every 1 minute **does not preserve every result that the expression could produce if evaluated every 15 seconds**. Example:

~~~promql
# Record 5-minute rate every minute.
service:http_requests:rate5m

# Read the peak of the RECORDED rate values over 1 hour.
max_over_time(service:http_requests:rate5m[1h])
~~~

The second expression takes the peak among **the stored 5-minute rate values**. If a spike occurs between two rule evaluations, it may not have a recorded point right at the spike peak; that differs from evaluating raw PromQL at a finer resolution.

### A Range Query with a Small Step Cannot Recreate Lost Resolution

~~~text
Raw scrape: 15s
Recording rule interval: 1m
Grafana query_range step: 10s
~~~

Grafana may request an evaluation point every 10 seconds, but the instant selector of the recorded metric will generally use **the most recent valid recorded sample within lookback** across multiple consecutive steps. It does not synthesize new samples from the raw Counter at the missing timestamps. When true 15-second resolution is required, you must pull raw data at that level or design a sufficiently small recording interval while controlling cost.

### No History Before Enabling the Rule

When a rule is newly created, the recorded series **only has samples from when the rule starts being evaluated successfully**. If you open Grafana "Last 30 days" right after enabling the rule today, the earlier history can be completely empty. Earlier raw data may still exist in TSDB; the recording series is not automatically computed retroactively for every timestamp.

Prometheus has a **backfill** tool for controlled operational procedures, but it is a specialized TSDB management operation, not a default step when adding a recording rule. Do not generate historical samples in production just to fill charts without evaluating storage, overlapping intervals, and rollback plans.

## 18. Tracking Precomputation Costs: A Quantitative Example

Suppose a dashboard repeatedly queries:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Assume illustrative numbers for analysis:

| Metric | Illustrative value |
|---|---|
| Raw Counter series selected | 40,000 |
| Output series after aggregation | 50 |
| Concurrent dashboard users | 30 |
| Each user refreshes the same query | Every 30 seconds |
| Proposed rule evaluation interval | 30 seconds |
| Rule evaluation cycles per hour | 120 |
| Samples written per hour if all 50 series are present | 50 × 120 = **6,000** |

If users are all actively querying, the expression may be executed many times by dashboards. A recording rule **executes only once per rule group cycle** and appends 50 samples to TSDB. This is a potentially favorable trade-off when there are many consumers and an expensive original expression.

However, you must not assume "30 users = 30× Prometheus cost" in every deployment. Grafana or the query layer may cache/reuse results, and each panel may select different time ranges/steps. To make a practical decision, measure actual query workload and expression performance on the cluster.

### Converting Write Cost

With exactly 50 output series and a 30-second rule interval:

~~~text
50 series × (3600 seconds / 30 seconds) = 6,000 samples/hour
6,000 × 24 = 144,000 samples/day
~~~

New sample count does not equal exact disk bytes: TSDB uses chunk compression, index, WAL, compaction, and retention; series and label cardinality drive most of the overhead. If you write **40,000 output series** instead of 50, the cost will be fundamentally different. That is why you must look at **the output series count of the expression**, not just the length of the PromQL code.

## 19. Observing Latency and Rule Evaluation Health

A recording rule is only useful if it is evaluated **on schedule, successfully, and without excessive cost**.

Several scenarios:

- **Evaluation succeeds, fast:** output has regular samples at the interval.
- **Evaluation too slow:** the next group cycle may be missed, creating gaps in the recording series.
- **Expression errors or hits limits:** the rule logs an error; there may be no output for that cycle.
- **Raw metrics arrive late or scrapes are lost:** the expression may return fewer series, empty, or values not reflecting the intended observation time.
- **Group not loaded:** the API does not see the rule, even though the YAML exists on disk.

Prometheus exposes status via **Status → Rules** and the `/api/v1/rules` API, including query, group, health, and evaluation duration (detailed fields depend on version). Prometheus self-monitoring metrics help observe evaluation duration, failures, and missed iterations.

PromQL examples to check the system itself:

~~~promql
# Rule group missed evaluations due to slow processing, on Prometheus versions supporting this metric.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Duration of the most recent rule group evaluation (verify name/labels per version).
prometheus_rule_group_last_duration_seconds

# Number of rule evaluation failures (metric/labels may vary across versions).
increase(prometheus_rule_evaluation_failures_total[15m])
~~~

**Verify the metric names/labels from the actual Prometheus instance you operate** before using these queries for alerts: self-metrics can evolve between versions. If a metric cannot be found, check raw `/metrics`, and do not turn missing into 0.

### When Duration Approaches Interval

A rule group interval of 30 seconds with evaluation taking 27–35 seconds is a warning sign. A group does not spawn overlapping evaluations to "catch up"; scheduled rounds can be missed if the previous round has not finished. Check cardinality, sample volume, label filters, number of rules in the group, timeout, and the ability to split rules into appropriate groups.

**Do not simply increase the interval indefinitely.** Doing so lowers evaluation frequency, but also reduces data resolution and can make alerts based on recorded series receive signals later. You must balance accuracy, alerting speed, and compute capacity.

## 20. `query_offset` When Raw Data Arrives Late

Normally a rule is evaluated at the current group run time. However, if Prometheus receives samples with delay (e.g., via remote write receiver, scrape jitter, or certain pipelines), evaluating right "now" may miss recent raw samples that have not arrived yet.

Some Prometheus versions allow:

~~~yaml
groups:
  - name: delayed-ingestion-rules
    interval: 1m
    query_offset: 2m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

`query_offset: 2m` tells the group evaluation to look at a **timestamp shifted two minutes back** so late-arriving data has a chance to be present. This is **not** a delay in the sense of "wait 2 minutes then run"; it shifts the timestamp at which the query is evaluated. The recorded series carries the corresponding evaluated timestamp, so there is an availability lag when dashboards read it.

**Do not enable offset by guesswork** to fix every "No data" symptom. You must check timestamps, ingestion method, raw sample lag, staleness, and version compatibility. An offset larger than necessary slows down charts/alerts. If the exporter does not provide Counters properly, query offset does not fix wrong metric semantics.

## 21. Syntax Checking with `promtool check rules`

Before loading a rule file, you can run:

~~~bash
promtool check rules /etc/prometheus/rules/health.rules.yml
~~~

The command validates parsing/rule definitions according to the `promtool` version used. When valid, it usually returns exit code 0; when invalid, it returns a nonzero code and a message. Use a promtool version compatible with your Prometheus deployment, especially when using newer features like native histograms or `query_offset`.

For the entire Prometheus config:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Check **both rule files and the main config**, because valid rule YAML that is not included in `rule_files` will **not be loaded** by Prometheus. Conversely, a matching `rule_files` pattern with a misconfigured container mount path can also cause loading errors.

### What Is Not Guaranteed After the Check Command?

`promtool check rules` does not prove that:

- A metric named `http_requests_total` **actually exists** in production.
- Labels `service/environment` are present on every raw series.
- Query cost is light enough to run every 30 seconds.
- Error ratio or mean latency has **correct business semantics**.
- Histograms have `le` or compatible native histogram schemas.
- The rule was **successfully loaded** by Prometheus after the file was deployed.

Use **promtool unit tests + real queries + runtime API + load observation** to supplement it; do not treat "valid YAML" as sufficient acceptance.

## 22. Unit Testing Recording Rules with `promtool test rules`

Prometheus supports testing rules independently by synthesizing raw input series and expected outputs. A small example to test the `job:up:sum` rule.

**Example contents of `health.rules.yml` in a separate lab environment:**

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

**Example contents of `health.test.yml` in the same directory:**

~~~yaml
rule_files:
  - health.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="demo",instance="demo-a"}'
        values: '1+0x4'
      - series: 'up{job="demo",instance="demo-b"}'
        values: '1+0x4'
    promql_expr_test:
      - expr: 'job:up:sum{job="demo"}'
        eval_time: 4m
        exp_samples:
          - labels: 'job:up:sum{job="demo"}'
            value: 2
~~~

Run:

~~~bash
promtool test rules health.test.yml
~~~

Two input series have `up=1` at minutes 0, 1, 2, 3, 4. At 4 minutes, the sum by `job="demo"` must be **2**; the `instance` label is no longer in the output.

### Tests to Add for Real Rules

| Case | What to confirm |
|---|---|
| Two Counter instances increasing together | `sum(rate(...))` rule returns expected rate |
| One instance resets mid-window | Rate must handle reset before aggregation |
| One instance/staging has different labels | Does not wrongly merge service/environment |
| Series absent or stale | Does not turn missing data into a fake 0 |
| Denominator equals 0 in a ratio | Clear policy for no traffic and NaN/empty |
| Classic histogram bucket missing `le` | Test verifies when quantile cannot be computed |
| Recording output name/labels | Ensures exact contract needed by Grafana/alerts |
| Multiple pods/outcomes with different rates | Sum numerator/denominator before dividing, do not average pod ratios |

Note: the YAML blocks in this document are **illustrative content for learners to build their own lab**; the worker does not create `health.rules.yml`/`health.test.yml` files in the repository. Only the assigned Markdown files and YAML status fields are modified.

## 23. Loading Rules and Reloading Configuration Safely

A common deployment workflow:

1. Save the reviewed rule configuration to a container/host path readable by Prometheus.
2. Run `promtool check rules` and `promtool check config` in a compatible environment.
3. Run unit tests; verify original PromQL queries/expected series labels in staging.
4. Ensure `rule_files` in the main configuration includes the file.
5. Deploy the file and trigger reload following the system's procedure.
6. Verify in UI/API that the rule is loaded, health is `ok`, and recorded series appear.
7. Monitor query latency, evaluation duration/failures, series count, disk/retention, and impact on alerts.

Prometheus can reload configuration/rule files via the `SIGHUP` signal. If Prometheus was started with `--web.enable-lifecycle`, the management endpoint:

~~~bash
# Only run when the environment permits HTTP reload and configuration has been validated.
curl -fsS -X POST 'http://localhost:9090/-/reload'
~~~

In containers, you can use the operator/deployment lifecycle mechanism or send a signal to the process according to its runbook. **Do not expose `--web.enable-lifecycle` to the public Internet** just for lab convenience; reload is a configuration-modifying action and must be protected by network/access controls.

### What Happens When a Rule File Has an Error?

Prometheus validates rule configuration before applying it. If a reload encounters an invalid rule file, the erroneous changes are **not applied as if successful**. Check logs, the status API, and loaded rules; **do not** declare deployment successful just because the HTTP call was sent.

**You do not need to restart Prometheus** on every rule edit if reload is properly configured. However, ConfigMap/volume mounts, operator reconciliation, and reload triggers depend on the environment; follow the deployment's management method rather than editing inside containers manually.

## 24. Verifying Rules Are Loaded via UI and HTTP API

Prometheus provides APIs:

~~~bash
# List only loaded recording rules.
curl -fsS 'http://localhost:9090/api/v1/rules?type=record'

# View the configuration currently active on the server.
curl -fsS 'http://localhost:9090/api/v1/status/config'

# Query the newly written series: only returns data if the rule ran and had sufficient input.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=job:up:sum{job="prometheus"}'
~~~

In the `/rules` API, inspect `groups`, rule name, `query`, `health`, `interval`, file path, and evaluation errors if any. Response field names/details may vary by API version.

### Why Does the API Show the Rule, Yet Queries Return No Data?

- The rule was just loaded and **has not reached its first evaluation yet**.
- The expression does not match raw metrics/labels.
- For `rate(...[5m])`, Counter series do not have enough raw samples yet.
- The group evaluation failed, timed out, or exceeded the series limit.
- The output label set does not match your query selector.
- You are querying the wrong Prometheus replica or a different datasource.
- The rule was deleted/renamed, and historical data is dropping off or stale.

Reading the rules API and PromQL output are **two separate checks**: one verifies the definition is loaded, the other verifies the series is actually being written and exists in TSDB.

### Grafana Does Not Need Exporter Changes to Use a Rule

Once the recorded metric exists, a Grafana Prometheus datasource queries it directly:

~~~promql
service:http_requests:rate5m{
  service="checkout",
  environment="prod"
}
~~~

You do not need to make Spring Boot emit an extra metric with colons in its name; the **Prometheus rule engine** itself creates the recording series. If running multiple Prometheus replicas/tenants or remote-read backends, check that the Grafana datasource points to **where the recording series lives**.

## 25. Common Mistakes When Starting with Recording Rules

| Symptom | Possible cause | How to check |
|---|---|---|
| Rule file exists on disk but UI does not see it | Missing in `rule_files`, wrong mount, not reloaded | Check `/api/v1/status/config`, logs, rule path |
| `promtool check rules` PASSES but rule is empty | Input metric/labels do not exist or lack samples | Query original `expr` via instant API at current time |
| Recorded rate has flat step segments | Rule interval is sparser than Grafana step | Check evaluation schedule and raw scrape |
| Historical dashboard before rule creation day is empty | Rules do not automatically backfill the past | Use raw query for history or a separate backfill plan |
| Rule runs slowly, has gaps | Queries too many series, dense subquery, misses interval | Measure evaluation duration and missed iterations |
| TSDB grows after deployment | Additional recording series, too many output labels | Count new series; review `by/without` |
| P95 is miscalculated/empty | Classic histogram dropped `le` | Record bucket rates with `le`, check bucket config |
| Error ratio has wrong weights | Recorded per-pod error ratio then averaged | Record error-rate and total-rate, aggregate then divide |
| Alert cannot see `owner_team` | Recording already dropped owner label | Design output contract upfront; do not guess metadata |
| Alert fires slower than expected | Rule interval, query_offset, alert evaluation/`for` add latency | Check sample timestamps and cycles |
| Rule output limit causes error | `limit` is smaller than actual series count | Control cardinality, do not just raise limit endlessly |
| Same metric name appears from two rules | Collision of name and label set | Check ownership conventions, duplicate groups, and dedup |
| Counter restart causes spike | Summed raw Counters before rate | `rate` per instance before `sum` |
| Recorded ratio has NaN/Inf | Denominator 0 or missing | Use traffic guard/absence policy |
| Changed `rate5m` to `rate1h` keeping old name | Changed metric semantics without changing contract | Version/rename rule, update dashboards/alerts |
| Label change stops alerts from firing | Alert selector/vector matching no longer matches | Test labels and migrate in phases |

## 26. Step-by-Step Diagnostic Procedure

When a rule is "enabled" but dashboards are slow or data is wrong, proceed with:

1. **Confirm the rule is loaded:** Rules UI or `/api/v1/rules?type=record` API.
2. **Check health and evaluation errors:** API, logs, self-metrics.
3. **Query the original expression directly** at a specific timestamp to get a baseline.
4. **Query the recorded metric** near the corresponding rule evaluation timestamp.
5. **Compare label sets:** are `job/service/environment/region/owner_team` still right?
6. **Compare units:** original rate/second, increase over window, mean seconds/observation; does the rule name reflect it accurately?
7. **Compare timing:** scrape interval, evaluation interval, rate window, query range step, query offset, and lookback.
8. **Check missing/staleness:** if raw input is absent, recorded metric may disappear; do not turn no data into 0.
9. **Check cardinality/cost:** number of matched raw series, number of recorded series, evaluation time, TSDB head/WAL.
10. **Check consumers:** are Grafana, alerting rules, API clients, and downstream systems still using the right metric name?
11. **Verify p95/ratio:** are you averaging averages/quantiles, and does classic histogram keep `le`?
12. **If newly deployed:** check rollout timestamp, loaded config version, and decide on rollback if SLO/dashboards are affected.

## 27. Lab A — Original vs. Recorded Metric Queries on Local Prometheus

**Assumed environment:** Prometheus has self-scrape `job="prometheus"` at `localhost:9090`. YAML recording examples are only illustrative in the lesson; when practicing externally, use a lab environment permitted for modification.

### Step 1 — Check Source Data

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

If there is no series, verify the job/target name via the Targets API and adjust the selector for your environment. Do not assume the job is always named `prometheus`.

### Step 2 — Write a Minimal Rule

~~~yaml
groups:
  - name: target-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
~~~

Save the file per your lab's procedure, declare it in `rule_files`, validate, and reload as guided above.

### Step 3 — Compare Results

~~~promql
# Original query, result by job at the current time.
sum by (job) (up)

# Recorded metric query (resolution tied to rule interval).
job:up:sum
~~~

If queried at **the same point in time** that is not aligned with a rule evaluation timestamp, the two values may differ because raw data changed after the last rule run. Best to compare at an alignable timestamp/labels, and check the update time of the recorded series.

### Step 4 — View History After Enabling

~~~bash
# Use a range that actually has data after the rule started recording.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=job:up:sum' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s'
~~~

The time range above only illustrates the API format; **there is no guarantee of data** on the learner's server. An HTTP range query evaluates the selector of the recorded series at multiple timestamps; it **does not** re-run the expression from raw Counters/`up` at every timestamp.

## 28. Lab B — When to Precompute Rate by Service?

Suppose an application exports a Counter:

~~~text
http_requests_total{job="api",service="checkout",environment="prod",instance="pod-a"}
http_requests_total{job="api",service="checkout",environment="prod",instance="pod-b"}
http_requests_total{job="api",service="payments",environment="prod",instance="pod-c"}
~~~

### Step 1 — Measure the Original Query

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

Observe input series count, output series count, query latency, and dashboard usage frequency. Only consider a rule once you have a load/cost basis.

### Step 2 — Write the Recording Rule

~~~yaml
groups:
  - name: service-request-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="api", environment="prod"
            }[5m])
          )
~~~

Do not save under the name `http_requests_total`, because this is a **rate** result, not a Counter.

### Step 3 — Verify After the Rule Is Loaded

~~~promql
service:http_requests:rate5m{environment="prod"}

count(service:http_requests:rate5m{environment="prod"})

max_over_time(
  service:http_requests:rate5m{environment="prod"}[1h]
)
~~~

The `count(...)` result here is the number of **present recorded series**, not requests/second. `max_over_time` is the peak recorded 5-minute rate observed over 1 hour.

### Step 4 — Evaluate Benefits and Risks

| Question | Verification expectation |
|---|---|
| Is the dashboard query from the recorded series faster? | Measure p50/p95 latency over the same data range |
| Does evaluation finish before the interval? | Check duration and missed iterations |
| Is the recording series count much lower than raw series? | Count by labels, not just metric names |
| Is raw instance/route still needed for drill-down? | Keep raw data; do not replace it with recording series |
| Is the 5m rate window sensitive enough for alerting? | Compare spikes with raw queries at needed resolution |
| Are production and staging properly separated? | Check output labels and selectors |

**PASS criteria:** the workflow shows a recorded series written steadily, with correct name/labels/units, measurable benefit or clear operational objective, no uncontrolled cardinality growth, and no semantic misreads by alerts/dashboards.

## 29. Lab C — Properly Weighted Error Ratio Across Multiple Pods

Pod-a has 100 requests, 10 errors; pod-b has 900 requests, 9 errors. Two individual ratios:

~~~text
Pod-a: 10/100 = 10%
Pod-b:   9/900 = 1%

Average of two pod ratios: (10% + 1%) / 2 = 5.5%  [WRONG for service]
Ratio over all requests: (10+9)/(100+900) = 19/1000 = 1.9% [CORRECT]
~~~

Instead of recording one ratio per pod and taking `avg`, record **two additive components**:

~~~yaml
groups:
  - name: service-error-ratio-components
    interval: 30s
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              code=~"5.."
            }[5m])
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

Then:

~~~promql
service:http_errors:rate5m
/
service:http_requests:rate5m
~~~

If the numerator has no series when no 5xx has occurred yet, the division may **return no result for that group**, even when the denominator is positive. Define an appropriate instrumentation/absence policy instead of assuming no data = 0. If you want a ratio of "success out of all requests", you must define success/eligible attempt classes with the same label set.

## 30. Phased Rollout and Rollback

A production-appropriate change workflow:

| Phase | Actions | Gate check |
|---|---|---|
| **Design** | Pick a query with real demand; define name, unit, labels, window | Metric contract and owner confirmed |
| **Measure baseline** | Record query latency, matched series, consumer count | Evidence that precomputing is worthwhile |
| **Validate** | `promtool check config/rules`, unit tests | Syntax and key data cases PASS |
| **Staging** | Load file via deployment pipeline, query output | Labels/units/evaluation as expected |
| **Canary** | Point one dashboard to use the recorded series | Compare with raw query, measure cost and gaps |
| **Rollout** | Enable broadly, configure alerts to consume recording series | Monitor performance, disk, and missing data |
| **Maintain** | Monitor evaluation failures, rename/migrate when semantics change | Runbook and assigned owner in place |
| **Rollback** | Revert consumers to raw query or previous rule version | Investigation uninterrupted because raw data is intact |

### Renaming/Changing Labels Is Not a Harmless Internal Edit

If a recording rule named `service:http_requests:rate5m` is changed from `[5m]` to `[1h]` while keeping the same name, the metric **changes semantics** between pre-deploy and post-deploy history. Grafana or alerts keep running without realizing the unit/window changed.

A safer approach:

1. Create a **new recording series** whose name and contract reflect `rate1h`.
2. Let it accumulate data across several cycles; test outputs and dependencies.
3. Migrate dashboards/alerts in phases.
4. Retire the old rule once you are sure no consumers remain; note that old samples may still appear in historical queries until retention expires.
5. Document SLO adjustments, metric names, labels, and the rollback plan.

If a new rule produces excessive output cardinality or misfiring alerts, prioritize **reverting consumers to the safe raw expression/previous recorded version** per runbook; do not arbitrarily delete TSDB data to "undo" a bad write.

## 31. Self-Assessment Exercises and Answers

### Exercise 1 — Definition

What is a recording rule?

**Answer:** a rule that evaluates PromQL on a group schedule and **writes the result under a new metric name** as time series in TSDB.

### Exercise 2 — Difference from Range Query

Does Grafana plotting `sum(rate(requests_total[5m]))` over 24 hours automatically create a recording series?

**Answer:** no. A range query evaluates the expression at multiple timestamps but does not automatically persist the results under a recording metric name.

### Exercise 3 — Right Timing?

Scrape 15s, group interval 1m, expression `rate(counter[5m])`. How often does the rule run?

**Answer:** every **1 minute** per the group interval; at each evaluation, `rate` looks back **5 minutes of raw samples**.

### Exercise 4 — What Is in the Output?

`sum by(service,environment)(rate(http_requests_total[5m]))` recorded as `service:http_requests:rate5m`. Does the output keep `instance`?

**Answer:** no. `by` keeps only `service`, `environment`; if `instance` is needed, you must use the raw Counter or a different recording contract.

### Exercise 5 — Counter Reset

Why must `rate()` come before `sum()`?

**Answer:** to detect resets **per instance** before aggregation. Computing `rate` on a sum of raw Counters can mask resets.

### Exercise 6 — Why Is There No 30-Day History?

A new rule has been running for 1 hour, yet Grafana asks for Last 30 days.

**Answer:** recording series do not automatically backfill; they only have samples from evaluations since the rule ran, unless a separate backfill procedure was performed.

### Exercise 7 — Can a Rule Replace a Cache?

**Answer:** a rule writes a new metric to TSDB on a schedule; a cache usually stores query results temporarily. They differ in semantics and cost.

### Exercise 8 — Label Boundaries

`sum without(instance)(rate(v[5m]))` gets a new `pod` label after a deploy; is it guaranteed to stay one series per service?

**Answer:** no. `without(instance)` preserves `pod`, which can increase groups/recorded series.

### Exercise 9 — P95

Does recording per-pod p95 and taking `avg by(service)` yield the service-wide p95?

**Answer:** no. For classic histograms, you must aggregate bucket rates including `le` before computing p95; quantiles cannot be combined by simple averaging.

### Exercise 10 — Ratio

Pod-a has 10/100 errors, pod-b has 9/900 errors. What is the service-wide error ratio?

**Answer:** `(10+9)/(100+900)=1.9%`, not the average of pod ratios 5.5%.

### Exercise 11 — Alerting

Does a recording rule have `for: 10m` and send notifications on its own?

**Answer:** no. `for` is an alerting rule property; alerts require Alertmanager or an appropriate notification channel.

### Exercise 12 — Series Growth

Raw has 40,000 series; the recording rule outputs 50 series and runs every 30s. Roughly how many samples/day does the rule create if data is present?

**Answer:** `50 × 2 times/minute × 60 × 24 = 144,000 samples/day`, excluding other overhead.

### Exercise 13 — Rate a Recorded Metric Like a Counter?

Is `rate(service:http_requests:rate5m[5m])` correct for getting requests/second?

**Answer:** no. This recorded metric is **already** requests/second and can decrease; use it directly. Applying `rate` again is semantically wrong.

### Exercise 14 — Group Limit

If `limit` is 100 but the rule generates 200 series, does Prometheus automatically keep the first 100 series?

**Answer:** no. Exceeding the limit may cause **the entire output of the rule to be dropped** and the rule evaluation to report an error.

### Exercise 15 — Missing Evaluation

A rule group takes 40s to run, but `interval=30s`. What happens?

**Answer:** one or more scheduled evaluations may be missed, causing gaps in the recorded series; you must measure duration/missed iterations and reduce cost or adjust the architecture.

### Exercise 16 — Query Offset

What is `query_offset: 2m` used for?

**Answer:** evaluating expressions at a timestamp shifted into the past so late-arriving data sources have a chance to be completely received. It introduces inherent lag and is not a fix for wrong Counters/labels.

### Exercise 17 — Loading Rules

Does a PASS from `promtool check rules` prove the server has loaded the rule?

**Answer:** not yet. You must check `rule_files`, reload, the `/api/v1/rules` API, and the actual recorded metric.

### Exercise 18 — Performance

A query over 10 series is only called once a week; should it have a recording rule running every 30s?

**Answer:** usually no. A rule running 24/7 and continuously writing samples can cost more than the original query; benchmark against workload.

### Exercise 19 — No Region Left

The recorded series `service:http_requests:rate5m` only keeps `service`/`environment` labels. Can you plot throughput by `region` from that series?

**Answer:** no. You must query raw data or create another recording series that keeps `region`.

### Exercise 20 — Changing the Window

Is changing a rule from `rate[5m]` to `rate[1h]` while keeping the name `...:rate5m` safe?

**Answer:** no. The name and semantics no longer match; you should create a new contract, migrate consumers in a controlled way, and monitor the transition phase.

## 32. Pre-Deployment Evaluation Checklist

| Check | Acceptance question |
|---|---|
| **Goal** | Is there a benchmark or multiple consumers actually reusing the query? |
| **PromQL** | Does the original expression have valid Counter/Gauge/histogram semantics? |
| **Units** | Are rate/second, mean seconds, ratio, bucket rate named accurately? |
| **Labels** | Do output labels, owner, environment, region match the contract? |
| **Frequency** | Are scrape/evaluation/step/range windows clearly distinguished? |
| **Cost** | Have output series, samples/day, query cost, and storage been estimated? |
| **Limits** | Is there a runbook for `limit`, query timeout, missed evaluations? |
| **Compatibility** | Do YAML syntax, native histogram/`query_offset` match the version? |
| **Validation** | Do `promtool check rules/config` and unit tests pass? |
| **Load** | Does the rule appear in UI/API after reload? |
| **Readback** | Does the recorded metric have samples and right labels/units/values at checkpoints? |
| **History** | Do consumers know recorded series have no history before enablement? |
| **Ratio calculation** | Are numerator/denominator aggregated before dividing? |
| **Histogram** | Does classic keep `le`, and does native follow the right schema? |
| **Maintenance** | Are owner, naming convention, versioned rollout, and rollback clear? |
| **Security** | Is the lifecycle API not exposed publicly; are no user-identifying labels created? |

## 33. Official Documentation and Conclusion

Official documentation to reference for actual implementation:

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `groups/record/expr` syntax, interval, limit, query offset, evaluation order, and reload.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): `level:metric:operations` naming, choosing operations, and how to aggregate ratios/means.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `global.evaluation_interval`, reload, and related configuration.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, config validation, and check utilities.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): test data format, `promql_expr_test`, and how to run `promtool test rules`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules?type=record`, instant/range queries, config/TSDB status.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/reload` endpoint and web lifecycle flag requirements.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): distinguishing recording and alerting, `for`, labels, and annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): aggregating bucket rates, mean latency, and the mistake of averaging quantiles.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, and controlled backfill procedures.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): querying precomputed metrics, Grafana step, and dashboard time range.

**Conclusion:** a recording rule is a mechanism to **precompute a PromQL expression on a schedule and write the result as a new metric in Prometheus TSDB**. It fits when **the same expensive calculation, frequently repeated, with stable name/labels/units** is consumed by multiple dashboards or alerts. Do not use a rule merely because an expression is long, without a defined goal, or expecting automatic historical data. The trade-off is **evaluation/ingestion/storage cost**, fixed resolution, and potential loss of dimensions after aggregation. Define the metric contract, apply `rate` before `sum` for Counters, preserve additive components for ratios/histograms, validate with `promtool`, observe `/api/v1/rules`, and measure actual benefits before bringing a rule into operational monitoring.
