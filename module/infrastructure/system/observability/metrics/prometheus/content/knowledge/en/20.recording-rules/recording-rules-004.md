# Evaluation Intervals, Rule Ordering, and Dependencies Between Results in Prometheus

## 1. Why Can a Recording Rule Produce Delayed Metrics Even When Scraping Is Healthy?

A Prometheus system monitors a checkout service. The application exposes HTTP request counters and latency histograms, and Prometheus scrapes every 15 seconds. The SRE team configures three recording rules to compute:

1. Total requests/second per job.
2. HTTP 5xx rate per job.
3. Error ratio as **5xx rate / total request rate**.

Next, an alerting rule uses the recorded error ratio to fire when an SLO threshold is breached.

When a load test starts, raw PromQL queries react quickly, yet the recording rule and alert sometimes appear delayed. After the operations team splits the recording rules into two groups, the alert begins receiving values from the previous cycle or having no data right at startup.

The cause may not lie in the network or scraping. **How Prometheus schedules, orders, and evaluates rule groups** determines when intermediate data becomes available.

In this lesson, we examine **"Evaluation intervals, rule ordering, and dependencies between results"** in the **Recording Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. This is a critical topic when operating Prometheus across scraping, PromQL, TSDB, recording/alerting rules, Grafana, and performance/cardinality management.

### Learning Objectives

After this lesson, you can:

- Distinguish `scrape_interval`, `evaluation_interval`, and each rule group's `interval`.
- Describe one rule evaluation cycle: query PromQL → generate samples → write to TSDB → next rule.
- Understand when you can consume a prior recording rule's result within the **same group**.
- Contrast rule ordering within a group with the fact that **different groups have no guaranteed dependency order**.
- Design an acyclic DAG dependency chain with appropriate resolution and label scope.
- Explain symptoms: one-cycle delayed results, startup missing data, stepped graphs, missed evaluations, stale samples, and delayed alerts.
- Use `query_offset` for its intended purpose when data is ingested late.
- Validate configurations using `promtool check config`, `promtool check rules`, and unit tests using `promtool test rules`.
- Observe rule engine performance via self-metrics and the Rules UI/API.
- Build a lab with chained dependent rules and unit test results at individual timestamps.

## 2. What Does a Recording Rule Do in Prometheus?

A recording rule is an **instant PromQL expression evaluated periodically**. The resulting vector from evaluation is written back to TSDB under a new metric name.

Example:

```yaml
groups:
  - name: checkout-requests
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

If the expression returns:

```text
{job="checkout"} 120
{job="billing"} 45
```

Prometheus writes the time series:

```text
job:http_requests:rate5m{job="checkout"} 120
job:http_requests:rate5m{job="billing"} 45
```

The new metric name comes from `record`, the output label set comes from the expression result (optionally augmented/overridden via group/rule `labels`), and the value is recorded at the evaluation timestamp.

### 2.1. Not an Exporter and Not a Scrape

```mermaid
flowchart LR
    S["Application / exporter"] -->|"HTTP scrape"| P["Prometheus ingester"]
    P --> T["TSDB: raw metrics"]
    T --> Q["PromQL rule expression"]
    E["Rule group scheduler"] --> Q
    Q --> R["Recording rule result"]
    R --> T
    T --> G["Grafana / alerting rules / API"]
```

Recording rules **do not call HTTP exporters themselves** and do not increase scrape frequency. They only compute over time series already available in Prometheus's data store.

### 2.2. Benefits and Trade-offs

| Benefit | Trade-off to accept |
| --- | --- |
| Dashboards avoid repeating heavy PromQL | Rule group must be evaluated continuously |
| Stable metric names for shared expressions | Must manage naming, label, and unit schemas |
| Usable as inputs to alerting rules | Evaluation cadence, latency, and missing-series risks |
| Reduces repeated queries over raw metrics | Creates **new series** and consumes CPU, RAM, TSDB, remote write |
| Pre-aggregates ratios at chosen scope | Cannot recover dimensions dropped by `sum by` from output |

A recording rule that precomputes total RPS by `job` will not automatically supply RPS by `instance` or `route` if those dimensions were aggregated away.

## 3. Three Clocks: Scrape, Global Evaluation, and Group Interval

Prometheus has at least three data-related cadences:

| Parameter | Where? | Function |
| --- | --- | --- |
| `global.scrape_interval` | `prometheus.yml` | Period at which Prometheus collects metrics from targets, typically 1 minute by default if not overridden |
| `scrape_configs[].scrape_interval` | Per scrape job | Overrides the scrape period for that job |
| `global.evaluation_interval` | `prometheus.yml` | Default evaluation period for rule groups; default 1 minute |
| `groups[].interval` | YAML rule file | Group-specific evaluation period, overriding `global.evaluation_interval` |
| `groups[].query_offset` | YAML rule file | Shifts the group's evaluation timestamp into the past; does not change cadence |
| `global.rule_query_offset` | `prometheus.yml` | Default query offset for groups that do not override it |

Complete configuration example across two hypothetical files:

**prometheus.yml**

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 1m

rule_files:
  - "rules/checkout.rules.yml"

scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["127.0.0.1:8080"]
```

**rules/checkout.rules.yml**

```yaml
groups:
  - name: checkout-fast
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

  - name: checkout-capacity
    interval: 5m
    rules:
      - record: job:http_requests:rate1h
        expr: sum by(job) (rate(http_requests_total[1h]))
```

This means:

- Prometheus **attempts to scrape** checkout every 15 seconds.
- `checkout-fast` is evaluated on a 30-second cadence.
- `checkout-capacity` is evaluated on a 5-minute cadence.
- Another group without `interval` declared uses `global.evaluation_interval=1m`.

**Important:** `rate(...[5m])` has a **5-minute sampling window**, whereas `interval: 30s` is the **query execution cadence**. They are two completely different quantities.

### 3.1. There Is No Mandatory Formula `evaluation_interval = scrape_interval`

You can scrape at 15s and evaluate rules at 30s. You can also scrape at 30s and evaluate a group at 15s, though then multiple evaluations occur between two scrapes with **no new samples** from the target.

Choose a group interval based on:

- Data freshness required by dashboards and alerts.
- Scrape frequency and ingestion lag.
- Rate/histogram query windows.
- Actual query execution time, CPU/TSDB load, and number of groups.
- Tolerance for missed evaluations and sampling lag.

Do not set `interval: 1s` expecting a fresh exporter sample every second when scraping is still 30s.

### 3.2. Illustrative Cadences, Not Guaranteed Wall-Clock Alignment

```text
Scrape 15s (illustrative):
12:00:00   12:00:15   12:00:30   12:00:45   12:01:00
    ●          ●          ●          ●          ●

Group A 30s (illustrative):
12:00:00               12:00:30               12:01:00
    ◆                      ◆                      ◆

Group B 60s (illustrative):
12:00:00                                        12:01:00
    ◇                                               ◇
```

In a real server, groups have scheduler-assigned/slotted timestamps; **never assume every group starts at exact second 00 of every minute** or aligns precisely with scrapes. Right before query time, scrapes may still be in flight; the newest data might not be ingested yet.

## 4. What Steps Make Up One Evaluation?

For a recording rule:

1. The **rule group's** scheduled evaluation time arrives.
2. Prometheus runs the PromQL expression at the group's evaluation timestamp (accounting for `query_offset` if configured).
3. The expression reads TSDB data available for that timestamp and returns an instant vector.
4. The recording rule builds the output metric name and applies configured labels.
5. The engine checks series count/`limit`, handles query errors if any, and writes output samples.
6. Subsequent rules are evaluated per group mechanics, able to use previously written metrics when dependencies are guaranteed.
7. The group completes the cycle; the system records evaluation duration and status.

```mermaid
flowchart TD
    A["Group evaluation time arrives"] --> B["Select evaluation timestamp"]
    B --> C["Rule 1: run PromQL"]
    C --> D["Rule 1: write new metric to TSDB"]
    D --> E["Rule 2: read Rule 1 result"]
    E --> F["Rule 2: write new metric"]
    F --> G["Alerting rule: read Rule 2 metric"]
    G --> H["Update pending/firing state"]
    H --> I["Finish group, record monitoring metrics"]
```

The diagram shows the **default sequential model of a group** with ordered dependencies. When the concurrent independent-rule evaluation feature flag is enabled, independent rules can run in parallel, though dependencies detected by the engine must still be respected.

### 4.1. "Same Evaluation Timestamp" Does Not Mean Same Wall-Clock Execution Instant

In a default group, rules run **sequentially** yet share the same logical timestamp for the evaluation cycle. Suppose Rule 1 takes 200ms and Rule 2 takes 30ms. Both still evaluate at the group's single evaluation timestamp, not "Rule 2 gets a timestamp 230ms later".

This property keeps dependent rules from mixing two different logical timestamps within the same cycle.

### 4.2. Newly Created Samples Have No Pre-Existing History

A recording rule added at 14:00 starts producing samples on subsequent evaluations. It **does not retroactively populate** results for the past 7 days just because raw metrics in TSDB have 7 days of history.

Obtaining historical recording-rule data requires a separate controlled backfill mechanism checked for tool compatibility. Never let a dashboard query a historical recording rule and conclude raw data disappeared.

## 5. Rule Ordering Inside a Group

In standard evaluation mode, Prometheus iterates over rules in a group in **the order they appear in the `rules` list**. This is not merely visual formatting; it determines whether intermediate results are available to later rules **within the same evaluation**.

Example:

```yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: |
          sum by(job) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: job:http_error_ratio:ratio5m
        expr: |
          job:http_errors:rate5m
          /
          on(job)
          job:http_requests:rate5m

      - alert: CheckoutHighErrorRatio
        expr: |
          (job:http_error_ratio:ratio5m > 0.05)
          and on(job)
          (job:http_requests:rate5m > 1)
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx ratio on job {{ $labels.job }}"
```

Reading the sequence:

- Rule 1 produces total RPS.
- Rule 2 produces error RPS.
- Rule 3 uses **the two metrics just written by Rule 1 and Rule 2** to compute the ratio.
- The alerting rule consumes Rule 3's ratio together with Rule 1's request rate.

In this scenario, if inputs are valid, all use **a single shared evaluation timestamp** in each group cycle.

### 5.1. Conditions for a Dependency Chain to Actually Work

1. Rules must belong to **the same group**.
2. Producer appears **before** consumer in `rules` under sequential mode.
3. Consumer references the **exact metric name and labels** produced by the producer.
4. Producer yields a result at the chosen timestamp, without error or empty output.
5. Engine versions/feature flags must be understood; under parallel rule evaluation, real dependencies must be detectable.
6. No other recording rule writes duplicate metric names/labelsets uncontrollably.

Correct ordering alone is **not enough** if metrics are missing or PromQL matchers fail to match.

### 5.2. Group List and File Order Do Not Equal Dependency Order

If you place group A before group B in the same YAML:

```yaml
groups:
  - name: producer
    # ...
  - name: consumer
    # ...
```

that **does not guarantee** Group A finishes before Group B. Never build a pipeline requiring "same-tick values" solely by relying on group order in a file.

## 6. What Happens If Dependent Rules Are Ordered Wrongly?

Suppose inside the same group, Rule C uses a metric written by Rule A yet appears **before** A:

```yaml
groups:
  - name: reversed-example
    interval: 30s
    rules:
      - record: job:http_error_ratio:ratio5m
        expr: job:http_errors:rate5m / on(job) job:http_requests:rate5m

      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: sum by(job) (rate(http_requests_total{status=~"5.."}[5m]))
```

In normal sequential mode:

- When ratio is evaluated, request/error rates **have not yet been updated for the current cycle**.
- If TSDB already holds samples of those metrics from a prior cycle within lookback, ratio may use **stale/previous values**.
- If no samples of those metrics have ever been written yet, the ratio query may return an **empty vector**.
- Results can look "delayed by one tick", though the lag is not guaranteed to always be exactly one tick because lookback, missed evaluations, staleness, and input availability also play a role.

**There is no mandatory warning for a wrong dependency order if the PromQL expressions are syntactically valid.** This is a semantic bug that can silently affect dashboards and alerts.

### 6.1. Fix with Proper Producer → Consumer Ordering

```text
Raw counters
  ├── job:http_requests:rate5m
  └── job:http_errors:rate5m
              ↓
       job:http_error_ratio:ratio5m
              ↓
       CheckoutHighErrorRatio
```

Place both producers before ratio, then place the alert after ratio. Test results across multiple timestamps, especially after startup/reload and after an ingestion interruption.

## 7. Different Groups Run Independently: No "Global Order"

In Prometheus, rule groups have independent schedules and may execute concurrently. Thus one group **has no dependency scheduling mechanism** ensuring it waits for another group to finish before running, even when both declare `interval: 30s`.

Configuration example that is **dangerous if same-tick synchronization is required**:

```yaml
groups:
  - name: requests-producer
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

  - name: error-ratio-consumer
    interval: 30s
    rules:
      - record: job:http_error_ratio:ratio5m
        expr: |
          sum by(job) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          on(job)
          job:http_requests:rate5m
```

At runtime:

- Consumer may start before producer updates the new timestamp.
- Consumer may read an older producer value that is still valid under lookback.
- Consumer may miss the producer on initial run or after an error.
- Execution timing between groups can shift after reloads, CPU scaling, or query duration changes.

Putting a group first in YAML or placing group A in a file loaded before file B **does not solve** ordering.

### 7.1. Safe Design for Tight Dependencies

If the consumer **must use results from the same evaluation timestamp**, prefer placing producer and consumer in **the same rule group**, in proper order.

If two groups must remain independent for scaling, treat cross-group dependencies as a **lag-tolerant data contract**:

- Can the consumer tolerate reading the latest recorded sample from the producer?
- What is the maximum acceptable lag?
- Are query offsets or different historical ranges needed?
- How do you detect when the producer missed an evaluation?
- How should a missing/stale producer be alerted separately?

Never expect "setting two group intervals equal" to synchronize them automatically.

### 7.2. `group_eval_order` in Unit Tests Is Not the Production Scheduler

`promtool test rules` supports a `group_eval_order` field in test YAML to **fix the evaluation order of rule groups within the unit test** at a timestamp. This helps make test outcomes deterministic.

It **does not** configure group execution order in production Prometheus. A test passing with `group_eval_order: [producer, consumer]` does not prove a production deployment will maintain that order.

If your design requires a fixed order across groups, fix the rule architecture instead of relying on test-only ordering.

## 8. Feature Flag `concurrent-rule-eval`: An Important Exception

Prometheus documentation states that by default **rules in the same group are evaluated sequentially**, yet some versions support the feature flag:

```text
--enable-feature=concurrent-rule-eval
```

When enabled, the engine can evaluate **rules determined to be independent** concurrently to reduce wait time. Rules with engine-detected dependencies must still be coordinated appropriately.

### 8.1. Why Mention This Flag?

When comparing docs, logs, and performance across multiple clusters, never claim "every rule in a group always runs one by one" regardless of configuration.

In normal mode, the `rules` list is sequential order. In concurrent mode, actual execution order of **independent rules** may no longer follow line-by-line sequence, while a recognized dependency chain still requires data ordering.

### 8.2. Safe Design Guidelines

- Document the Prometheus version and feature flags in each running environment.
- Make dependencies explicit via concrete metric names; avoid cycles and aliases that obscure relationships.
- Do not rely on side-effect ordering between independent rules.
- Do not use concurrency to "cure" an overly long dependency chain without checking query load and query timeouts.
- Test with `promtool`/integration tests matching production versions/feature flags whenever behavior might differ.

Reference docs: [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/) and [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

## 9. Designing a DAG Dependency Tree

A system with many recording rules should model dependencies as a **directed acyclic graph (DAG)**, where nodes are input/output metrics and edges represent consuming a result.

```mermaid
flowchart TD
    R["http_requests_total (raw counter)"] --> A["A: job:http_requests:rate5m"]
    R --> B["B: job:http_errors:rate5m"]
    A --> C["C: job:http_error_ratio:ratio5m"]
    B --> C
    C --> D["D: alert CheckoutHighErrorRatio"]
    A --> D
    R --> E["E: job:http_requests:rate1h (independent)"]
```

A clear DAG helps:

- Identify producers before consumers.
- Decide which chains must live in the same group.
- Predict which consumers break if a producer fails.
- Choose group intervals matching the freshness needed by alerts/dashboards.
- Avoid recomputing expensive expressions across multiple rules.

### 9.1. Do Not Create Cyclic Dependencies

Example **not to do**:

```yaml
groups:
  - name: cyclic-bad-example
    rules:
      - record: lab:metric_a
        expr: lab:metric_b + 1

      - record: lab:metric_b
        expr: lab:metric_a + 1
```

Even if both expressions are syntactically valid, they do not form an acyclic DAG. Results can depend on old samples and create iterative feedback across evaluation ticks, or yield missing data at startup.

Do not expect Prometheus to solve simultaneous equations or detect every logical cycle automatically. Redesign so producers depend on **raw inputs or a lower result tier**, never mutually on each other in a loop.

### 9.2. Choose a Reasonable Number of Layers

An 8-layer chain where each layer runs a complex expression stretches total group evaluation time and complicates debugging.

Consider:

- Which aggregate rules are truly reused?
- Can ratios be computed from two already-recorded rates instead of adding five alias layers?
- Can independent branches move to another group without creating cross-group dependencies?
- Can infrequently used expressions be queried directly by Grafana rather than writing more series?

Prefer a **short, easy-to-describe, unit-tested** DAG.

## 10. Evaluation Interval Differs from PromQL Window Length

Three parameters can coexist in one system:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

Here:

- Scraping attempts to collect samples every `15s`.
- The group recomputes the metric every `30s`.
- At each evaluation, `rate()` uses raw samples within **5 minutes prior to the evaluation timestamp**.

Thus a new recording rule sample **does not represent exactly "30 seconds of data"**. It is the result of a query over a 5-minute window, recorded every 30 seconds.

### 10.1. Why Does Output Look Like a Staircase?

If Grafana queries a recording rule running every 1 minute while the panel refreshes every 5 seconds, consecutive refreshes can display **the same latest sample**, creating a stepped graph appearance.

This is not a bug: panel refresh does not force the rule group to recompute immediately. If finer time resolution is needed, weigh the trade-off between group interval, rule query cost, and scrape frequency.

### 10.2. Evaluating Faster Than Scraping Easily Hits Stale Inputs

Suppose 30s scrape and 10s evaluation:

```text
Scrape:  00s         30s         60s
         ●-----------●-----------●
Eval:    00s 10s 20s 30s 40s 50s 60s
         ◆   ◆   ◆   ◆   ◆   ◆   ◆
```

At 10s/20s, the exporter has no new scrape sample in this example. `rate(...[5m])` may return unchanged or nearly identical values even though the rule evaluated anew. Some queries may return empty if the window is short and lacks two samples.

### 10.3. One-Minute Evaluation Does Not Mean Fixed One-Minute Latency

Latency has multiple components:

```text
signal occurs
  → wait for next scrape
  → scrape + ingestion completes
  → wait for rule group evaluation
  → PromQL executes + writes result
  → dashboard/alert query or notification pipeline
```

Final observed latency depends on phase alignment across cycles, processing times, caches/queries, and any skipped evaluations. Do not mechanically add 15s+30s and promise end-to-end reaction in exactly 45s.

## 11. `query_offset`: Handling Delayed Data Arrival, Not Adjusting Cadence

A metric scraped or arriving via remote write with ingestion lag might not yet be ready at the latest evaluation timestamp. The rule may then miss one or more raw series.

Prometheus supports group-level `query_offset`: evaluating expressions at a timestamp **shifted into the past** relative to the group's schedule.

Example:

```yaml
groups:
  - name: delayed-ingest-rules
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

This config **does not make the group run every 1 minute**; it still triggers on `interval: 30s`, but queries at a timestamp 1 minute earlier to wait for complete data arrival.

### 11.1. Global Default and Per-Group Override

In `prometheus.yml` on supported versions:

```yaml
global:
  evaluation_interval: 1m
  rule_query_offset: 30s
```

A group:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    query_offset: 45s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

This group applies `45s`, overriding the global offset of `30s`. Verify these fields are supported by your running Prometheus version; do not copy them into a legacy environment assuming they will work.

### 11.2. Difference from PromQL Selector `offset`

Group `query_offset` adjusts **the evaluation timestamp of the entire group**. Meanwhile, PromQL:

```promql
rate(http_requests_total[5m] offset 1m)
```

only shifts the query window **of that specific selector**.

Do not accidentally combine both:

```yaml
query_offset: 1m
rules:
  - record: job:http_requests:rate5m
    expr: sum by(job)(rate(http_requests_total[5m] offset 1m))
```

In this situation, input data is shifted back an extra minute at the selector, making results further behind present than expected. That might be intentional for historical analysis, but is not the default way to fix delayed ingestion.

### 11.3. Offset Can Make Dashboards Look "Behind"

When `query_offset` is applied, results are evaluated at a historical timestamp. Distinguish the recording rule's **sample timestamp** from wall-clock time when the rule engine ran.

A dashboard asking for "latest sample" will see the newest point carrying the shifted timestamp, even though the rule group still evaluates steadily. Only use enough offset for input data to arrive; monitor impacts on alert `for`, staleness, and dashboard freshness requirements.

### 11.4. Offset Does Not Create Ordering Between Groups

Even if group B has `query_offset: 30s`, that does not guarantee group A finished 30 seconds earlier, because:

- A might have missed an evaluation.
- A and B have different phases/timestamps and intervals.
- A might not be loaded or A's query might return empty.
- Offset provides no mechanism to wait for a producer to finish.

If you require **same-cycle consistency** between producer and consumer, place them in the same group.

## 12. Alerting Rules Depending on Recording Rules: Impact on `for`

Within a group, an alerting rule can read the result of a preceding recording rule.

```yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job)(rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: sum by(job)(rate(http_requests_total{status=~"5.."}[5m]))

      - alert: CheckoutErrorRateHigh
        expr: |
          (
            job:http_errors:rate5m
            /
            on(job)
            job:http_requests:rate5m
          ) > 0.05
        for: 5m
        labels:
          severity: warning
```

Points to understand:

- `for: 5m` requires the alert condition to hold over that evaluation duration; it does **not** make Prometheus scrape more often during those 5 minutes.
- The alert is re-evaluated only at the group interval (30s in the example).
- Valid evaluations are required to advance pending/firing states; errors or missing data affect alert state.
- If an alert appears before its recording rule producer, it may read stale/empty samples like any other query.
- When a group has query offset or missed evaluations, actual alert visibility and reaction time must be tested in your environment.

### 12.1. Alert Firing Latency Is Not Just `for`

A conceptual formula:

```text
Detection latency ≈ scrape/ingest wait
                  + wait until group eval
                  + query processing time
                  + for duration (if any)
                  + remaining cadence/lag of alert pipeline
```

This is **not an exact sum** because phases, query offsets, missed evaluations, and notification pipelines vary. Testing alerts with synthetic time series and timelines reveals real behavior.

### 12.2. Zero HTTP Errors Is Not the Same as Numerator = 0

With PromQL:

```promql
sum by(job) (rate(http_requests_total{status=~"5.."}[5m]))
```

if a job has had no HTTP 5xx series at all, the aggregation may return **no series** for the job instead of a 0 sample. When divided by total rate, the ratio can also lack a series even when total RPS > 0.

If a dashboard needs ratio equal to 0 when there is traffic without errors, one conditional pattern is:

```promql
(
  sum by(job) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on(job)
  (
    0 * sum by(job) (
      rate(http_requests_total[5m])
    )
  )
)
/
on(job)
sum by(job) (
  rate(http_requests_total[5m])
)
```

`or on(job)` adds a 0 sample for jobs **that have a total traffic series** yet no error series; it does **not** make a job with a vanished exporter look healthy. When the denominator equals 0, a separate no-traffic policy is needed. Before putting this into a recording rule/alert, verify labels and semantics so missing data is never masked.

## 13. When a Producer Has No Result

A recording rule can emit an **empty vector** even with valid PromQL:

- Input Counter does not yet have two samples to compute `rate(...[5m])`.
- Source service has no targets or has not emitted the metric.
- Metrics were dropped by metric relabeling prior to ingestion.
- Query matchers `job`/`instance`/`status` do not match real labels.
- A vector matching operator requires matching labels that do not match.
- Target just went stale or series is absent within lookback.

Producer example:

```promql
sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))
```

If there is only one counter sample initially, `rate` cannot compute a reliable rate. No series returned → dependent consumers also receive no series.

### 13.1. Do Not Use `vector(0)` to Mask Every Empty Case

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

This expression can return 0 when the query has no data. However, missing metrics caused by scrape failures or broken service discovery will be misread as RPS=0, which is dangerous for alerts and dashboards.

Apply zero-fill only when you have designed **inventory and no-data semantics**, not as a blanket fix for source failures.

### 13.2. If a Producer Fails, Consumers Are Not Guaranteed Fresh Values

A rule hitting a query error, exceeding its series limit, or missing an evaluation may fail to write a sample for that cycle. Consumers might read the prior sample still within lookback or lose the series, depending on timestamps/staleness. That is why you need **rule engine** self-monitoring, not just target `up`.

### 13.3. Series Disappearing After Rule Reconfiguration

If a recording rule previously emitted 100 series and now emits only 80 because of query/filter edits, the old series may be marked stale per TSDB/rule engine mechanics. Dashboards must handle transitions; never equate "no sample seen" automatically to 0.

Changing metric names, label groups, and rule groups after a release also changes series identity. Maintain migrations and before/after query checks across rollouts.

## 14. Missed Evaluations: When a Group Runs Longer Than Its Interval

A rule group cannot keep launching new cycles while the previous cycle is still running. If total processing time exceeds the group interval, subsequent evaluation ticks can be **skipped**.

Example:

```text
Group interval = 30s
Evaluation cycle starts at 10:00:00, complex query takes 74s.

10:00:00  [==================== group running ====================]
10:00:30             x  tick missed
10:01:00                               x  tick may be missed
10:01:14  group completes
10:01:30  next tick can start if scheduler is ready
```

Timestamps are illustrative, not an exact guarantee of Prometheus's internal ticker/phase. As a result, the recording metric can show **gaps over time**, alerts react late, or graphs develop large step plateaus.

### 14.1. Causes of Slow Group Evaluation

- Queries scanning millions of raw series.
- `rate(...[1h])` computed over too many labelsets or long windows.
- `histogram_quantile` aggregating huge numbers of classic histogram buckets.
- PromQL vector matching over large datasets or duplicate labels.
- Overloaded Prometheus TSDB/CPU/memory/IO.
- A group containing a long chain of heavy rules executing sequentially.
- Multiple groups spiking system query load simultaneously.
- Query timeout or configured/rule series limits exceeded.

### 14.2. Key Self-Monitoring Signals

With a self-scraping Prometheus instance, metrics typically include:

```promql
prometheus_rule_group_last_duration_seconds
```

```promql
rate(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Metric names, labels, and availability depend on version/runtime; verify in your running Prometheus self-scrape.

| Metric | Question |
| --- | --- |
| `prometheus_rule_group_last_duration_seconds` | How long did the most recent group evaluation take? |
| `prometheus_rule_group_iterations_missed_total` | Are cycles being missed because the group is too slow? |
| `prometheus_rule_evaluation_failures_total` | How many evaluation failures has the rule engine recorded? |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` (if present) | When was the most recent evaluation timestamp? |

If the system has many groups, inspect metrics by `rule_group` or the actual labels used by your server. Never assume the label is always the short YAML name; Prometheus may identify groups by names including file/path.

### 14.3. Comparing Duration Against Interval

If a group has `interval: 30s` and duration regularly sits near ~28s, headroom is minimal. Any slightly slower query wave can trigger missed evaluations.

Do not set a generic "duration > 0.8 × interval" alert without checking how per-group intervals are exposed on your metrics. Where the version provides an interval metric, compare directly; otherwise, build rules/dashboards with group-appropriate thresholds.

## 15. Limiting Output Series Count of Recording Rules

A rule group can configure `limit` to cap the output series per recording rule and alerts emitted by an alerting rule:

```yaml
groups:
  - name: checkout-controlled
    interval: 1m
    limit: 1000
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by(job, route) (
            rate(http_requests_total[5m])
          )
```

When a rule exceeds the limit, evaluation is treated as failed and that rule's output series **are discarded for that evaluation** per Prometheus rules. This is a safeguard, **not** a way to select "the first 1000 series" and not a substitute for good label design.

### 15.1. Impact on Dependency Chains

If a producer exceeds 1000 route labels and fails to write results this cycle, consumers may lack new samples. If an older sample exists, queries may see delayed values depending on staleness/lookback. Downstream alerts or dashboards may therefore break/go empty without any flaw in the consumer's own expression.

### 15.2. Avoid High Cardinality at the Source

Labels like `user_id`, `request_id`, raw URLs, dynamic timestamps, or order IDs are dangerous choices for HTTP metrics. Recording `sum by(job,user_id)` merely creates extra series over an unbounded label set.

Design bounded route templates and labels first, then pick an appropriate aggregation level:

```promql
sum by(job, route)(rate(http_requests_total[5m]))
```

If you want a job error ratio, `job` alone often suffices. Do not keep `instance`/`pod` unnecessarily if the goal is a service-level alert.

## 16. Labels and Metric Names Are Also Dependency Contracts

A consumer sees a producer's series only when **the metric name and label set match**.

Producer example:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (job, cluster) (
      rate(http_requests_total[5m])
    )
```

Consumer:

```promql
job:http_requests:rate5m{job="checkout",cluster="prod-east"}
```

If a later deployment changes the producer to `sum by(job)` and drops `cluster`, the consumer matcher specifying `cluster="prod-east"` will find no series.

### 16.1. Group Labels and Rule Labels

Prometheus allows defining shared labels at the group level or per rule:

```yaml
groups:
  - name: checkout-observability
    labels:
      team: payments
      environment: production
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job)(rate(http_requests_total[5m]))
        labels:
          team: commerce
```

In this example, `team` on the **rule** overrides `team` on the **group** when keys collide. Added or overridden labels become part of the recording metric's series identity.

Do not use constant labels to overwrite meaningful `job`/`cluster` values without evaluating consumer impact.

### 16.2. Avoid Metric Name and Label Collisions

Two recording rules producing the same metric name and labelset at the same timestamp can cause sample write conflicts or unpredictable behavior, especially across separate groups. Choose names with clear scope and aggregation; divide series ownership cleanly.

Recommended naming convention typically follows:

```text
level:metric:operations
job:http_requests:rate5m
job:http_errors:rate5m
job:http_error_ratio:ratio5m
```

In real systems, organizational naming standards must be clear enough to prevent two teams from both owning `job:http_requests:rate5m` with differing filters or units.

### 16.3. Dropped Labels Cannot Be Recovered from Recording Series

If you record `sum by(job)`, dashboards cannot accurately split back into `status`/`route` from that aggregated time series later. Choose the **aggregation level** from real consumer requirements; when multiple levels are needed, design separate level rules and monitor costs.

## 17. Do Not Average Pre-Aggregated Ratios or Quantiles

A dependency chain can be ordered properly yet **mathematically wrong**.

### 17.1. Ratios Must Use Sum of Numerators / Sum of Denominators

Wrong:

```promql
avg by(cluster) (
  job:http_error_ratio:ratio5m
)
```

If job A handles 10 RPS and job B handles 1000 RPS, averaging their error ratios gives them equal weight.

Better, when you need a cluster-wide error ratio:

```promql
sum by(cluster) (
  job:http_errors:rate5m
)
/
sum by(cluster) (
  job:http_requests:rate5m
)
```

This requires both recording metrics to retain the `cluster` label. If the producer already stripped it, fix the producer/chain.

### 17.2. Do Not Average Replica p95 Values

If each instance has its own p95 latency, `avg by(service)(instance:p95)` does not yield the p95 across all requests. For classic histograms, record aggregated bucket rates while **keeping `le`**:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_duration_seconds_bucket:rate5m
        expr: |
          sum by(service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            service:http_duration_seconds_bucket:rate5m
          )
```

This is a valid dependency chain inside the same group, following the classic histogram model when inputs have compatible buckets. If sources use native histograms, different queries and naming apply; do not mechanically use classic `le`.

### 17.3. Do Not Call `rate()` Again on a Recording Metric That Is Already a Rate

Recording metric `service:http_duration_seconds_bucket:rate5m` stores **bucket rates**, not raw cumulative counters. Query:

```promql
rate(service:http_duration_seconds_bucket:rate5m[5m])
```

is not a way to "smooth the histogram further"; it takes the derivative of rate values and corrupts units. Consumers query the recorded metric directly when computing p95 from bucket rates.

## 18. Ensuring Group Evaluation Is Not Too Expensive

Suppose there are many independent rules, all scanning raw metrics with hundreds of thousands of series, each query taking seconds. Putting them all in one group makes **group duration** potentially the sum of individual query durations under standard sequential execution.

Techniques:

1. **Measure self-metrics first**: duration, missed iterations, and failures.
2. **Eliminate useless cardinality at the source**: raw URLs/request IDs, label fan-out, duplicate scrapes.
3. **Pick suitable windows**: avoid `[1h]` for every dashboard needing fast responses.
4. **Optimize expressions**: compute `rate` per counter then aggregate; avoid redundant joins.
5. **Split independent branches into separate groups** when concurrency helps — without breaking tightly dependent producers/consumers across group boundaries.
6. **Keep group intervals aligned** with query cost and latency targets.
7. **Use multi-stage recording rules selectively**, without creating endless layers.
8. **Verify impact after changes**: compare duration/missed evaluations and alert quality.

### 18.1. Why Not Just Lower the Interval to Make It Faster?

If a group averages 12s and you set interval to 10s, consecutive cycles risk getting missed; outputs may contain **fewer samples** rather than fresher ones. Heavy queries cannot be fixed by scheduling them more frequently.

### 18.2. Why Raising the Interval Also Has a Price

Increasing group interval from 30s to 5m reduces query frequency, yet dashboards/alerts only refresh on a 5m loop. If alerts need to detect SLO breaches within a couple of minutes, this choice is no longer viable.

### 18.3. Not Every Group Needs the Same Cadence

- Groups with availability-sensitive alerts: appropriately short interval with headroom.
- Groups computing weekly capacity trends: longer interval.
- Groups running complex reporting queries: evaluate cost/latency and split if helpful.
- Groups containing a dependency chain: **choose a single shared interval for all links** in the group, accepting the trade-off or redesigning the chain.

## 19. Unit Testing Rules: Verifying Order and Point-in-Time Results

Prometheus provides `promtool test rules` to test rules using YAML and synthetic time series. This is vital for catching dependency-order bugs that syntax-only `promtool check rules` cannot detect.

### 19.1. Define a Simple Chain Without an HTTP Exporter

Create a test file named `dependency.rules.yml` in the **learner's own lab**:

```yaml
groups:
  - name: dependency-lab
    interval: 1m
    rules:
      - record: lab:queue_depth:doubled
        expr: lab_queue_depth * 2

      - record: lab:queue_depth:quadrupled
        expr: lab:queue_depth:doubled * 2

      - alert: LabQueueHigh
        expr: lab:queue_depth:quadrupled > 16
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Queue depth over threshold in lab"
```

In each cycle:

1. Rule A takes `lab_queue_depth` and multiplies by 2.
2. Rule B takes Rule A's just-written result and multiplies by 2 again, totaling `4 × lab_queue_depth`.
3. The alert uses Rule B's result and fires only when the condition persists for `for: 2m` across evaluation ticks.

### 19.2. Define Synthetic Input Data

Create `dependency.test.yml`:

```yaml
rule_files:
  - dependency.rules.yml

evaluation_interval: 1m

tests:
  - name: dependent-recording-rules
    interval: 1m
    input_series:
      - series: 'lab_queue_depth{service="checkout"}'
        values: '2+1x6'

    promql_expr_test:
      - expr: lab:queue_depth:doubled
        eval_time: 3m
        exp_samples:
          - labels: 'lab:queue_depth:doubled{service="checkout"}'
            value: 10

      - expr: lab:queue_depth:quadrupled
        eval_time: 3m
        exp_samples:
          - labels: 'lab:queue_depth:quadrupled{service="checkout"}'
            value: 20

    alert_rule_test:
      - eval_time: 4m
        alertname: LabQueueHigh
        exp_alerts: []

      - eval_time: 5m
        alertname: LabQueueHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Queue depth over threshold in lab"
```

Meaning of `values: '2+1x6'` in promtool syntax:

| Time | Raw queue depth | Doubled | Quadrupled | Alert status |
| --- | ---: | ---: | ---: | --- |
| 0m | 2 | 4 | 8 | Inactive |
| 1m | 3 | 6 | 12 | Inactive |
| 2m | 4 | 8 | 16 | Inactive, because not `>16` |
| 3m | 5 | 10 | 20 | Starts pending |
| 4m | 6 | 12 | 24 | Still pending |
| 5m | 7 | 14 | 28 | Firing per 2m `for` duration |
| 6m | 8 | 16 | 32 | Continues firing while condition holds |

The table depicts a unit test environment with regular inputs and no lost samples. In production, scrape errors, query offsets, missed evals, or staleness can alter the real timeline.

### 19.3. Run Checks

```bash
promtool check rules dependency.rules.yml
promtool test rules dependency.test.yml
```

The first command validates YAML/PromQL syntax on the rules. The second actually evaluates synthetic data and compares expected values/alert states.

These are practice instructions for learners, **not commands executed by the worker in the repository** during STEP 4.

### 19.4. Try Putting Rule B Before A

Change the order in `dependency.rules.yml`:

```yaml
rules:
  - record: lab:queue_depth:quadrupled
    expr: lab:queue_depth:doubled * 2

  - record: lab:queue_depth:doubled
    expr: lab_queue_depth * 2

  - alert: LabQueueHigh
    expr: lab:queue_depth:quadrupled > 16
    for: 2m
    labels:
      severity: warning
    annotations:
      summary: "Queue depth over threshold in lab"
```

In default sequential mode, `lab:queue_depth:quadrupled` will not get the producer computed in the same tick. Unit tests asserting value 20 at 3m or the alert state may no longer PASS. This is an effective test demonstrating that **dependency order is part of correctness**, not merely YAML style.

If the server/version enables `concurrent-rule-eval`, check how the engine detects dependencies; unit tests using promtool should mirror production behavior.

### 19.5. Testing Startup Gaps and No-Data

Extend `input_series` with missing samples or `stale` using promtool syntax to observe how rules/alerts behave when the producer loses data. `group_eval_order` is only useful when **intentionally** testing multiple groups; do not treat it as a production scheduling solution.

## 20. Operational Lab: Installing Rules in Prometheus and Checking the API

After unit testing, you can load a simple rule into local Prometheus using an existing real metric like `up` to observe evaluation cadence.

### 20.1. Prometheus Config for the Lab

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - "lab.rules.yml"

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Localhost addresses only work when the Prometheus server can reach port 9090 within the same network namespace. In Docker/Kubernetes, replace with an appropriate reachable endpoint.

### 20.2. A Producer and Consumer with Minimal Source Dependencies

File `lab.rules.yml`:

```yaml
groups:
  - name: rule-order-operations
    interval: 30s
    rules:
      - record: lab:targets_up:count
        expr: sum(up{job="prometheus"})

      - record: lab:targets_up:doubled
        expr: lab:targets_up:count * 2
```

This configuration executes two recording rules every 30s. If one target for `job="prometheus"` is up, you will typically see:

```promql
lab:targets_up:count
```

and:

```promql
lab:targets_up:doubled
```

with values near `1` and `2` respectively. If there are multiple targets or different states, numbers will differ; verify against actual `sum(up{job="prometheus"})`.

### 20.3. Check and Reload

```bash
promtool check config ./prometheus.yml
promtool check rules ./lab.rules.yml
```

Prometheus can reload rule files via `SIGHUP` or the HTTP reload endpoint `/-/reload` when the lifecycle API is enabled. **Do not expose the reload API publicly** and do not reload production outside governance workflows.

### 20.4. Inspect the Rules UI/API

In the Prometheus UI, open the Rules page to verify:

- Is group `rule-order-operations` loaded?
- Is `interval` 30s or something else?
- When was the last evaluation and what was its duration?
- Do producer/consumer show any last evaluation error?
- Do the recording metrics have samples and sensible timestamps?

The Prometheus HTTP API exposes `/api/v1/rules` for rule group/rule details. UI layout and exact schema may vary by version; avoid hardcoding menu locations or fields without checking.

### 20.5. Question About Clocks

Try changing `interval: 30s` to `1m` in the lab (after understanding the reload procedure) and watch the frequency of new samples for `lab:targets_up:count`. A Grafana query every 5s still will not force the group to run more often.

Next, keep `interval: 30s` while changing `global.scrape_interval` to `30s`, demonstrating that group cadence and scrape cadence are two independent settings.

## 21. Monitoring Dependent Rules in Grafana

A dashboard dedicated to the Prometheus server itself should include:

| Panel | Metric source | Question |
| --- | --- | --- |
| Rule group last duration | `prometheus_rule_group_last_duration_seconds` | Is the group taking too long? |
| Missed evaluation rate | `rate(prometheus_rule_group_iterations_missed_total[5m])` | Are ticks being skipped due to slowness? |
| Rule evaluation failures | `increase(prometheus_rule_evaluation_failures_total[15m])` | Were there rule engine errors in the past 15m? |
| Rule group last evaluation | Self-metric timestamp if available | Is the group still evaluating steadily? |
| Recording result freshness | Recorded metric + timestamp, when meaningful | How old is the chain's latest value? |
| Scrape health | `up{job="prometheus"}` or target job | Is the data source being scraped? |
| Source raw rate | Raw `rate` expression | Does producer diverge from source data? |
| Recorded rate/ratio | Recording metric | Is consumer lagging/missing relative to source? |

### 21.1. Measuring Sample Age with `timestamp()`

If a recording metric is a periodically updated instant-vector float:

```promql
time() - timestamp(lab:targets_up:count)
```

The value is the number of seconds between the query's evaluation time and the timestamp of the sample selected by Prometheus. It helps investigate freshness, especially when a group has `query_offset`.

**Limitation:** once a series goes stale, the metric may vanish so subtraction returns no result; this metric also cannot distinguish "group hasn't run" from "producer output empty" without an inventory check. Do not rely solely on sample age to certify overall system health.

### 21.2. Plotting Raw and Recorded on the Same Chart

Given raw query:

```promql
sum by(job)(rate(http_requests_total[5m]))
```

and recording series:

```promql
job:http_requests:rate5m
```

compare them over the same time range and labels. Expect recorded metrics to have **sample density equal to evaluation frequency**, unlike raw queries evaluated at every query step. Values need not match point-for-point if timestamps differ.

### 21.3. Avoid Picking the Wrong Unit

Recording metric `job:http_error_ratio:ratio5m` has ratio units 0–1. If Grafana is set to Percent (0–1), do not multiply by 100 again. `job:http_requests:rate5m` is in requests/s, not total requests over 5 minutes.

## 22. When to Split Groups vs. Keep in the Same Group?

| Situation | Recommendation |
| --- | --- |
| Recording B must use A at the **same evaluation tick** | **Keep A and B in the same group**, producer before consumer |
| Alert consumes a just-computed recording metric | Keep alert after producer in the group if tight dependency is needed |
| Two independent rules, each running heavy queries | Split into separate groups to run independently and shrink group critical path |
| Reporting rule only needs updating every 10 minutes | Move to a longer-cadence group |
| Consumer tolerates cached/previous output from another group | Cross-group metric is fine, but design lag/no-data handling explicitly |
| Rule chain too long, duration approaching interval | Optimize queries; consider restructuring or managing lag |
| Multiple rule versions share the same output name | Separate ownership, prevent collisions, and check deployments |
| Frequent missed evaluations | Reduce query cost / adjust sizing/interval; do not just lower interval |
| Late-arriving data | Consider group `query_offset` and timestamp effects |
| `concurrent-rule-eval` enabled | Verify dependency detection, higher query concurrency load, and tests |

**Principle:** group by **dependency tightness and required cadence**, not merely by folder name, team, or file order.

## 23. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Consumer before producer in the same group | Reads stale sample or empty | Reorder following the DAG |
| Producer and consumer in two groups yet expecting same-tick | No guaranteed ordering | Put in the same group |
| Setting two groups to `interval=30s` and assuming synchronization | Phases/concurrency remain independent | Design dependencies explicitly |
| Using `group_eval_order` in tests and trusting production behaves identically | Test PASSES while runtime can race | Never treat test settings as runtime ordering |
| Calling `rate(recorded_rate[5m])` | Wrong units and semantics | Consumer reads recorded rate directly |
| Computing ratio via `avg(ratio_by_instance)` | Wrong traffic weighting | Sum numerators/denominators then divide |
| Averaging per-instance p95 values | Does not yield p95 of combined distribution | Aggregate histogram buckets/`le` |
| Group interval 5s while scraping at 1m | Many evaluations with no new samples, higher load | Choose cadence matching real freshness |
| Querying `rate[10s]` with 30s scrape | Too few samples for rate, empty vector | Pick a range with enough samples |
| Putting all rules in one group to enforce order | Huge query chain, risks missing ticks | Keep dependent chains together; split independent branches |
| Raising group interval arbitrarily to cut CPU | Slower dashboards/alerts | Define latency SLO and measure cost |
| Using `query_offset` as a group synchronization mechanism | Does not ensure producer has run | Use offset only for ingestion lag |
| Writing identical metric name/labelset from two groups | Collisions or unexplainable data | Single owner per recording series |
| Setting `limit` thinking it trims excess series | Rule fails and writes nothing that cycle | Reduce cardinality at the source |
| Returning 0 on all no-data via `or vector(0)` | Masks scrape/producer failures | Monitor coverage separately |
| Not checking rules after reload | Valid syntax yet broken dependency semantics | `promtool check` + unit tests + canary |
| Alert depending on a rule that misses ticks | Delayed alerts, unexpected state resets | Monitor missed evaluations and test |
| Copying dynamic labels like `request_id` into recording output | TSDB cardinality explosion | Bounded labels, route templates |
| Assuming a feature flag behaves identically across versions | Ordering/performance behavior shifts | Check version, flags, release docs |

## 24. Workflow for Taking a Recording-Rule Chain to Production

### Step 1 — Define Each Metric's Meaning

Document input, output name, unit, labels, dashboard/alert purpose, owner, and expected data TTL.

### Step 2 — Draw the Dependency DAG

Each recording rule is a node. Edges point from data sources to consumers. Avoid cycles. Identify chains requiring the same evaluation timestamp.

### Step 3 — Pick Groups and Cadences

Place tightly coupled producers/consumers in the same group. Choose `interval` from freshness requirements and query cost, not guesswork.

### Step 4 — Design Mathematically Sound Queries

Counters use `rate` before `sum`. Classic histograms keep `le` when aggregating buckets. Ratios sum numerators/denominators before dividing at higher levels; check labels.

### Step 5 — Run `promtool check rules/config`

Check syntax of both main config and rules. On error, halt rollout; never rely on reload recovering from broken YAML.

### Step 6 — Write Unit Tests for Values and Timelines

Test producer/consumer outputs across multiple timestamps, alert pending/firing, missing raw series, and Counter resets. Use `promtool test rules` with synthetic series.

### Step 7 — Deploy to Canary or Lab

Verify Prometheus version, feature flags, `query_offset`, loaded group counts, self-metrics, and Rules status.

### Step 8 — Compare Against Raw PromQL

For the same input/labels/time range, compare recorded rate/ratio with the original query. Account for any lag from group cadence, scrape, and offset.

### Step 9 — Track Cost and Cardinality

Monitor group duration, missed iterations, failures, output series count, and impact on TSDB/remote write.

### Step 10 — Test Alerts and Rollback

Test failure/traffic/no-data scenarios and confirm who gets paged. Prepare rollback in case label schema or recorded metric edits cause dashboards/alerts to lose data.

## 25. Additional Practice Exercises

### Exercise A — Choosing Cadence

A target scrapes every 20s. A dashboard requires RPS updates at least once a minute, and `rate[5m]` takes 100ms. Do you choose group `interval=30s` or `interval=5m`?

*Hint:* 30s better fits the freshness goal with small query cost. `rate[5m]` is the data window, not a mandate for a 5-minute group interval.

### Exercise B — Fixing Order

```yaml
rules:
  - record: lab:ratio
    expr: lab:errors / lab:total
  - record: lab:total
    expr: sum(rate(http_requests_total[5m]))
  - record: lab:errors
    expr: sum(rate(http_requests_total{status=~"5.."}[5m]))
```

*Hint:* Move `lab:total` and `lab:errors` above `lab:ratio`, then address empty numerator and zero denominator cases.

### Exercise C — Identifying Cross-Group Dependencies

Group A creates `lab:total`; group B computes `lab:total * 2`, both with interval 30s. Does placing A above B in the file guarantee B uses the same-tick value?

*Answer:* No. The two groups are independent; for same-cycle guarantees, put them in the same group with producer before consumer.

### Exercise D — Distinguishing `query_offset` and `interval`

A group has `interval=30s, query_offset=1m`. After 10 wall-clock minutes, roughly how many evaluations are expected if none are missed? What timestamp does the input data query look at?

*Answer:* Roughly 20 evaluation opportunities in an ideal 10 minutes; each query timestamp is shifted 1 minute before the scheduled timestamp. Actual phase/startup determines exact boundary counts.

### Exercise E — Estimating Series Cost

A rule records `sum by(service,route,status)` across 8 services, 40 routes per service, and 5 statuses. Up to how many label combinations if all combinations exist?

*Answer:* `8 × 40 × 5 = 1,600` series. If only service-level error ratios are needed, consider recording by `service` to cut cardinality.

### Exercise F — Puzzling Alert Behavior

For an hour, `up=1` continuously, yet a recording metric has 2–3 minute gaps and an alert based on it fails to fire on time. What do you inspect?

*Hint:* Rules UI, rule group duration, `prometheus_rule_group_iterations_missed_total`, failures, empty producer queries, series limit, and `query_offset`. `up=1` does not prove the rule engine has no errors.

### Exercise G — Misconceived SQL-Style Dependency

Can `group_left` in PromQL be used to "wait" for a recording rule in another group to finish?

*Answer:* No. `group_left` is a label-based vector matching modifier; it has no scheduling or synchronization mechanism between rule groups.

## 26. Review and Interview Questions

**Q1.** How does `evaluation_interval` differ from `scrape_interval`?

*Answer:* Scrape interval controls collecting samples from targets; evaluation interval controls running rules. One does not automatically alter the other.

**Q2.** A group declares `interval: 15s`, while global `evaluation_interval: 1m`. Which does the group follow?

*Answer:* 15s due to the group-specific override; other groups without an interval use global 1m.

**Q3.** Why can two rules in the same group share one timestamp despite running sequentially?

*Answer:* The group evaluates at one shared logical timestamp per cycle; wall-clock execution happens sequentially without changing each rule's evaluation timestamp.

**Q4.** Does Prometheus automatically fix the order if a producer is placed after a consumer?

*Answer:* Do not rely on automatic reordering. Under sequential mode, the consumer can see old or empty data. Design producer before consumer and verify.

**Q5.** Do two groups in the same file with the same interval have a guaranteed evaluation order?

*Answer:* There is no guaranteed dependency order between groups; they are scheduled independently and may run concurrently.

**Q6.** Does `group_eval_order` in unit tests make the production scheduler prioritize group A?

*Answer:* No, that field only fixes ordering within promtool tests.

**Q7.** Is `query_offset` used to delay how often a group runs?

*Answer:* No. It shifts the evaluation timestamp into the past; it does not change the `interval` cadence.

**Q8.** Why does a newly added recording rule lack old historical data?

*Answer:* It starts recording samples from evaluations after being loaded, rather than backfilling past data automatically.

**Q9.** Group interval is 10s, query takes 25s. What can happen?

*Answer:* Evaluation ticks occurring while the group is still running may be missed, creating gaps and incrementing `prometheus_rule_group_iterations_missed_total`.

**Q10.** Can an alert with `for: 5m` be affected when a group misses evaluations?

*Answer:* Yes. Alert state relies on evaluations; gaps/failures and no-data can delay or alter expected pending/firing transitions.

**Q11.** Does `promtool check rules` guarantee recorded outputs are right when producer/consumer order is inverted?

*Answer:* No. It mainly verifies rules are syntactically valid; unit/integration tests are required for behavior and timelines.

**Q12.** Is computing service-wide p95 via `avg(instance_p95)` valid?

*Answer:* No. For classic histograms, aggregate bucket rates by `le` (plus needed labels), then call `histogram_quantile`.

**Q13.** If a recording metric uses `sum by(job)`, can a consumer filter by `instance`?

*Answer:* No, because `instance` was aggregated out of the output; you must change the producer or maintain an instance-level rule.

**Q14.** Does `limit: 500` mean Prometheus keeps the first 500 series?

*Answer:* No. When a rule exceeds the output limit, evaluation is treated as an error and results exceeding the limit are discarded per engine rules.

**Q15.** Does enabling `concurrent-rule-eval` make all rules in a group run concurrently regardless of dependencies?

*Answer:* No. The feature can concurrently evaluate rules determined to be independent; dependencies must be detected and respected by the engine. Check version/flags and test exact behavior.

## 27. Summary: Operational Rules to Remember

1. **A recording rule is a periodic PromQL query writing instant-vector results to TSDB**, not a new exporter scrape command.
2. `global.evaluation_interval` is the default cadence; `groups[].interval` overrides it per group. `scrape_interval`, group interval, and `rate[5m]` are distinct concepts.
3. By default, **rules within the same group run sequentially down the list** and share **one evaluation timestamp**; a rule can consume outputs of preceding rules.
4. **Groups run independently; there is no guaranteed dependency order between groups**, regardless of file order or identical intervals.
5. Design dependencies as a **short DAG**, producer before consumer, with no cycles. Tightly dependent alerts should be verified alongside the chain.
6. `concurrent-rule-eval` is an important exception: independent rules may be evaluated concurrently when the flag is enabled; never rely on side-effect ordering of independent rules.
7. `query_offset` handles delayed ingestion by shifting the evaluation timestamp back, **not** synchronizing groups or slowing group cadence.
8. When a group is too slow, evaluations can be **missed**; watch Prometheus's own duration, failures, and missed iterations.
9. Recording rules can **lose data** on empty inputs, query errors, limit breaches, or missing samples. No-data does not mean 0 or healthy.
10. Test syntax with `promtool check rules`; test semantics and order with `promtool test rules`; never treat `group_eval_order` in tests as runtime scheduling.
11. Govern metric names, labels, scope, and units. Optimize cardinality in instrumentation and pick sound aggregations to curb TSDB/query cost.
12. Dashboards/alerts must document cadence, query windows, differences between raw and recorded metrics, and have runbooks for stale/missing results.

### Official Reference Documentation

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, interval, order, labels, query_offset, series limit, and missed evaluations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `rule_query_offset`, and `rule_files`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `input_series`, `promql_expr_test`, `alert_rule_test`, and `group_eval_order`.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): concurrent evaluation of independent rules.
- [Prometheus — Best practices: recording rules](https://prometheus.io/docs/practices/rules/): naming conventions, aggregation, and accurate ratios.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, alert states, and templating.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, timestamps, lookback, and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `timestamp`, and `time`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, query workflows, and status inspection APIs.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check, test, and operational support utilities.
