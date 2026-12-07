# Monitoring Rule Evaluation Duration, Failures, and Missed Iterations

Suppose Prometheus runs two rule groups: one computing request rate every 30 seconds and one alerting on HTTP 5xx every minute. Dashboards still receive fresh samples and `up{job="prometheus"}` remains 1, yet alerts arrive late and a recording rule shows unexpected gaps. Opening the Rules page reveals one group takes nearly 45 seconds to evaluate even though it is scheduled every 30 seconds; the failure counter also increments during certain windows. **This is a rule engine issue, not necessarily a scrape or TSDB failure.**

Prometheus exports metrics such as `prometheus_rule_group_last_duration_seconds`, `prometheus_rule_group_interval_seconds`, `prometheus_rule_evaluation_failures_total`, and `prometheus_rule_group_iterations_missed_total`. Using these metrics, we can assess: **how long a rule group takes**, **how many executions failed**, **whether evaluations were missed because the group ran too slowly**, and **whether the last evaluation timestamp has grown stale**. However, checking a single Gauge value or seeing an alert `firing` is not enough to declare the rule engine healthy. You must understand scheduling mechanics, Counter semantics, staleness, and dependencies with querying, ingest, and Alertmanager.

This lesson belongs to the **Internal Monitoring** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, focusing on operating Prometheus from time series, scrape/discovery/relabeling, PromQL, recording/alerting rules, and TSDB to performance and cardinality. The focus is **monitoring rule evaluation duration, failures, and missed iterations**, not merely adding more business alerts. Examples use official metric names present in modern Prometheus releases; in real operations, inspect `/metrics`, `/api/v1/rules`, and `prometheus --version` as distributions and versions may vary.

**Key principle:** `up=1` can coexist with a rule engine missing its schedule; a rule evaluation finishing with `SUCCESS` can still syntactically produce an **empty vector**; an evaluation failure can leave **recording series un-updated**, yet **does not automatically mean alerts were or were not sent**. Observe each layer independently and design an **external Prometheus monitoring system** for when Prometheus itself stops running.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **scrape interval**, **global evaluation interval**, **group interval**, **query range window**, and **alert `for` duration**.
2. Explain how Prometheus evaluates **recording rules** and **alerting rules** inside rule groups, and how a slow group misses scheduled runs.
3. Properly read the Gauges `prometheus_rule_group_last_duration_seconds` and `prometheus_rule_group_interval_seconds`.
4. Track the Counters `prometheus_rule_evaluation_failures_total` and `prometheus_rule_group_iterations_missed_total` using `increase`/`rate`, never treating raw Counter totals as "current errors".
5. Interpret `prometheus_rule_group_last_evaluation_timestamp_seconds`, missing series, and lookback issues.
6. Use `/api/v1/rules`, `/rules`, `/api/v1/alerts`, and logs to locate errors in specific groups and rules.
7. Distinguish **evaluation failure**, **missed iteration**, **no-data expression**, and **alert notification failure**.
8. Build self-monitoring dashboards and alerting rules with appropriate `duration/interval` ratios, error deltas, missed deltas, and freshness thresholds.
9. Diagnose root causes such as expensive PromQL, high cardinality, query timeouts, TSDB/CPU/I/O pressure, config reloads, or remote data lag.
10. Practice with `promtool check rules`, `promtool test rules`, canary groups, safe load tests, and remediation runbooks.

## 2. Where Are Rules Evaluated in the Architecture?

```mermaid
flowchart LR
    EXP["Targets /metrics"] -->|scrape| P["Prometheus Server + TSDB"]
    P -->|"PromQL evaluated at interval"| R["Rule manager: groups"]
    R -->|"Recording results"| P
    R -->|"Alerts pending/firing"| A["Alertmanager"]
    P -->|"Self-metrics /metrics"| M["Self-scrape or external Prometheus"]
    M --> G["Grafana / Rule-health alerts"]
```

**Prometheus Server** evaluates rule groups via its scheduler. Recording rules compute expressions and append outputs to the TSDB; alerting rules maintain alert instance states from query results, then forward active alerts to Alertmanager as configured. **Alertmanager does not evaluate PromQL** and does not schedule rule groups.

| Component | Responsibility | Typical failure signals |
|---|---|---|
| Scrape manager | GET exporters and append raw samples | `up=0`, scrape errors/duration |
| PromQL engine | Read time series and execute expressions | Query timeout, sample limit, memory/cardinality |
| Rule manager | Schedule and execute recording/alerting rules | Evaluation duration, failures, missed iterations |
| TSDB append | Write recording series and data state | Append failures, disk/WAL/Head pressure |
| Alertmanager | Group, deduplicate, route, and deliver notifications | Notification failure, peer/receiver issues |
| External monitor | Detect lost Prometheus/rules signals | `up=0` or absence on the Prometheus process |

### 2.1. The Rule Manager Is Not a Fully Independent Cron

Prometheus organizes rules into rule groups with one evaluation schedule per group. Within a group, rules are processed sequentially per Prometheus semantics and share the **same evaluation timestamp** for that group run. Thus, **a single expensive expression** can stretch the entire group's duration, delaying sibling rules and alert `for` progression.

### 2.2. Prometheus Agent Mode Is Not a Rule-Evaluating Server

Prometheus **Agent mode** optimizes scraping and `remote_write`, without full local TSDB/query/rule evaluation like Server mode. Self-alerts and metrics described for the **Prometheus Server rule manager** should not be copied into an Agent-only deployment and have missing metrics diagnosed as a broken rule engine. For a remote Ruler such as Thanos Ruler/Cortex/Mimir, self-metric names and labels may differ (e.g., distinct prefixes); consult that ruler's documentation.

## 3. Five Easily Confused Types of "Time"

```yaml
# Example Prometheus Server configuration.
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/observability.yml
```

```yaml
# /etc/prometheus/rules/observability.yml
groups:
  - name: service-traffic
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

  - name: service-availability
    rules:
      - alert: ServiceDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
```

| Parameter | Example value | Meaning |
|---|---|---|
| `scrape_interval` | 15s | Interval between sample fetches from targets |
| `global.evaluation_interval` | 30s | Schedule for rule groups **without an explicit `interval`** |
| `groups[].interval` | 1m | Schedule override for the `service-traffic` group specifically |
| Range selector `rate(...[5m])` | 5m | Data window fed into a single `rate` calculation |
| Alert `for` | 2m | Duration the condition must persist continuously before firing |

**Not interchangeable:** shortening `scrape_interval` does not automatically make rule groups evaluate more often; changing `rate[5m]` to `rate[1m]` does not cut evaluation duration by a fixed ratio; raising `for` does not fix a rule group missing iterations.

### 3.1. Normal Timeline Example

```text
scrape every 15s:   00   15   30   45   60   75   90
group eval 30s:     E         E         E         E
range rate[5m]:   [------------------------------] multi-scrape data
alert for:2m:      pending ... pending ... firing once duration met
```

In a real system with scheduling jitter and data latency, timestamps need not align perfectly; the timeline illustrates **logical rhythms**.

## 4. Three Distinct Rule Evaluation Outcomes to Separate

A scheduled rule can:

1. **Finish successfully, returning one or more series**: recording rules write output; alerting rules can go pending/firing.
2. **Finish successfully, yet the expression returns an empty vector**: no matching series exist at evaluation time—**not necessarily an error**.
3. **Fail evaluation**: query timeout, expression evaluation error, append error, exceeded rule output limit, or internal error. The failure counter updates per stage.

Separately, a **missed group iteration** is neither a successful nor a failed rule evaluation: the scheduler **never starts** that cycle because the previous run has not finished. That is a **missed iteration**.

| State | Did iteration start? | Did it succeed? | Key metrics |
|---|---|---|---|
| Rule runs 0.4s and returns series | Yes | Yes | Duration, evaluations total |
| Rule returns empty vector | Yes | Yes (execution-wise) | Does not increment failures by itself |
| Query timeout 30s | Yes | No | Failures, duration; group may also miss |
| Group takes 60s on 30s interval | Prior run started; next skipped | Skipped cycle never ran | Group missed iterations |
| Prometheus process dead | No | No rule manager running | Self-metrics stale/missing on external monitor |

### 4.1. Data Source Errors and Rule Engine Errors Can Coexist

If an exporter stops emitting a metric, `rate(http_requests_total[5m])` can return an empty vector **without causing an evaluation failure**. Conversely, if TSDB/PromQL runs out of memory causing queries to fail, `prometheus_rule_evaluation_failures_total` climbs. Monitor **data availability and the rule engine** separately.

## 5. Mechanics of a Missed Rule Group Iteration

Per Prometheus documentation: if **a rule group has not finished** when the next evaluation time arrives, that next iteration is **skipped**. Subsequent cycles can continue being skipped until the running evaluation completes or times out. `prometheus_rule_group_iterations_missed_total` increments for those skipped cycles.

```text
Rule group:
  evaluation_interval = 30s
  run E0 starts at t=00s
  E0 actually takes 75s

t=00s: E0 starts
t=30s: E1 due, but E0 still running → missed
t=60s: E2 due, but E0 still running → missed
t=75s: E0 finishes
t=90s: next scheduled slot can run E3

Expected: missed ≈ 2 on an ideal timeline.
```

**This is an ideal timeline, not a promise of exact timestamp alignment across every release.** What matters is monitoring the rising missed Counter, duration vs interval, and evaluation timestamps. Never equate missed count with **rule failure count**: a slow evaluation can still finish successfully while leaving gaps.

### 5.1. Duration/Interval Risk Zone

If `interval=30s` and the last run took `duration=24s`:

```text
Schedule utilization = 24 / 30 = 0.80 = 80%
Theoretical headroom before next slot = 30 - 24 = 6s
```

If duration grows to 35s, ratio `35/30 ≈ 1.167 > 1`: the group **cannot sustainably meet its schedule** if sustained, raising the risk of missed iterations. Still, a **last-run Gauge** is not a percentile or worst-case bound across all runs; inspect history and the real missed Counter.

### 5.2. Why Missing Output Is Dangerous

Recording rules only append output when an iteration actually evaluates and produces results to write. Skipped iterations **produce no new samples**; if skipping persists, output series go stale past lookback/explicit staleness handling. Dashboards and alerts depending on recording rules may lose data or look misleadingly fresh without proper fallbacks.

Alert `for` is not an independent background timer: it relies on consecutive evaluations and rule engine state. Missed cycles can delay **pending/firing** transitions or disrupt notification paths. Never assert exact delay purely from missed counts.

## 6. Key Self-Metrics of the Rule Engine

On Prometheus Server, common metrics include:

| Metric | Type | Meaning and unit |
|---|---|---|
| `prometheus_rule_group_interval_seconds` | Gauge | Evaluation schedule of a group, seconds |
| `prometheus_rule_group_last_duration_seconds` | Gauge | Duration of the **most recent group evaluation**, seconds |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` | Gauge | Unix timestamp in seconds of the most recent group evaluation |
| `prometheus_rule_group_iterations_total` | Counter | Total **scheduled iterations** of the group (including missed) |
| `prometheus_rule_group_iterations_missed_total` | Counter | Total iterations missed because the prior run was too slow |
| `prometheus_rule_evaluations_total` | Counter | Total **rule evaluations** executed |
| `prometheus_rule_evaluation_failures_total` | Counter | Total failed rule evaluations |
| `prometheus_rule_group_rules` | Gauge | Number of rules in the group |
| `prometheus_rule_group_last_evaluation_samples` or variants | Gauge | Sample/result count in the latest evaluation, version-dependent |
| `prometheus_rule_evaluation_duration_seconds` | Summary | Duration distribution of rule evaluations |
| `prometheus_rule_group_duration_seconds` | Summary | Duration distribution of group iterations |

**Version note:** some metrics/gauges may be renamed or supplemented by histograms in newer versions (e.g., `prometheus_rule_group_last_rule_duration_sum_seconds` or duration histograms). **Always verify `# HELP`/`# TYPE` and labels at `/metrics`**. Never assume a metric missing when no rules are configured means the rule engine is broken.

### 6.1. The Real `rule_group` Label

Many group-level metrics use the `rule_group` label, whose internal value combines **file path and group name**:

```text
prometheus_rule_group_last_duration_seconds{
  job="prometheus",
  instance="prometheus-a:9090",
  rule_group="/etc/prometheus/rules/observability.yml;service-traffic"
} 0.81
```

This is an example. **Do not parse the `file;group` string with regexes as a long-term security/identity mechanism** if filenames can change across deploys. When building dashboard filters, verify actual labelsets, job/instance/prometheus replica identities, and file path conventions.

### 6.2. Self-Metrics Can Come from Another Prometheus

If Prometheus B scrapes A under job `prometheus-internal`, `job/instance` labels reflect **A scraped by B**, not another Ruler. If Prometheus A self-scrapes `localhost:9090`, samples stay inside A's TSDB—when A dies, both local alert evaluation and its HTTP endpoint vanish. An external monitor detects loss of the whole engine.

## 7. Configuring Prometheus to Self-Scrape Rule-Engine Metrics

A Prometheus Server can scrape **its own** `/metrics` endpoint:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/application.rules.yml
  - /etc/prometheus/rules/self-monitoring.rules.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets:
          - 127.0.0.1:9090
```

The `/metrics` endpoint provides rule engine, TSDB, HTTP API, scrape, and memory metrics together. Prometheus needs no extra exporter to expose `prometheus_rule_*`. If the endpoint requires HTTPS with auth, self-scrape must configure `scheme`/`authorization`/`tls_config` accordingly; it is an HTTP scrape target like any other.

### 7.1. Why Self-Scrape Is Not Enough for Production

When Prometheus dies, that Prometheus **cannot run alerting rules to report "I am dead"**. Furthermore, if the rule engine becomes severely backed up, alerts over self-metrics may **not evaluate on time**.

For critical monitoring systems, have at least **one observer from outside**:

```mermaid
flowchart LR
    A["Prometheus A: runs recording/alerting rules"] -->|"self /metrics"| A
    M["External Prometheus / blackbox monitor"] -->|"scrapes A /metrics"| A
    M -->|"alerts when A unreachable or rules stale"| AM["Alertmanager"]
```

The diagram stresses that external monitoring must have a **sufficiently independent ingest/query/alert delivery path**. If both share the same node/zone and failing infrastructure, the backup path fails to provide the intended failure-domain isolation.

### 7.2. What Should the External Monitor Scrape?

```yaml
# Config snippet on the external monitor.
scrape_configs:
  - job_name: monitored-prometheus
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - prometheus-a.internal:9090
          - prometheus-b.internal:9090
```

When querying on the **external monitor**, `job="monitored-prometheus"` matches the job defined here. When querying on Prometheus A's self-scrape, use `job="prometheus-self"`; never copy the same selector verbatim across environments and interpret an empty vector as 0.

### 7.3. Vanished Endpoints in Discovery Must Also Alert

`up{job="monitored-prometheus"}==0` reports a target **still in the scrape list** whose scrape fails. If a Prometheus disappears from service discovery, its `up` series can become **absent**. For a critical A/B pair, use static inventory/expected replica count or a suitable external probe to detect **disappearing series**.

## 8. Finding Active Rule Groups in a Process

When querying self-monitoring data:

```promql
prometheus_rule_group_interval_seconds{job="prometheus-self"}
```

A rule group defined in `/etc/prometheus/rules/application.rules.yml` might appear as:

```text
rule_group="/etc/prometheus/rules/application.rules.yml;service-traffic"
value=30
```

That means **30 seconds per group evaluation**. If the group sets `interval: 1m`, the value is 60. Do not mistake Prometheus self-metrics `scrape_interval` for the group schedule; the two schedules are independent.

### 8.1. Counting Groups and Rules

```promql
count by (job, instance) (
  prometheus_rule_group_interval_seconds
)
```

```promql
sum by (job, instance) (
  prometheus_rule_group_rules
)
```

The first query counts **monitored group series**; the second sums **the rules** inside those groups. Neither is the count of pending alerts or recording output time series. If there are no groups, the vector can be empty; if a config reload fails and the old group list stays active, the metrics will still appear.

### 8.2. Compare Group Inventory After Deployment

If 12 groups are expected yet Prometheus reports only 8, check `rule_files`, config reload, disabled groups, or mount paths. A group with `0 rules` and a non-existent group are two different cases. Do not compare **rule count** as a proxy for **group count**.

## 9. The Most Important Dashboard: Duration vs Interval

Intuitive ratio:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Both metrics share the group identity `job,instance,rule_group`, so division matches element-by-element under default vector matching when labelsets align.

| Result | Preliminary interpretation |
|---:|---|
| 0.05 | Last run used ~5% of the scheduled interval |
| 0.40 | Last run used ~40% |
| 0.75 | Last run used ~75%; watch trend |
| 0.95 | Near interval ceiling; little headroom |
| 1.20 | Last run exceeded interval; high risk of missed iterations |

**This is the ratio of a single group evaluation**, not CPU utilization, error rate, or 95th percentile. If a group interval is 30s and duration is 29s, a ratio of 0.967 can be serious even if overall host CPU looks moderate.

### 9.1. Ranking the Top Ten Groups Consuming the Most Interval Share

```promql
topk(
  10,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

The query should display `job,instance,rule_group` to identify the exact process and file/group; do not merge HA replicas into a single series unless intentionally viewing cluster-wide. A busy replica and a healthy replica can be masked by `avg by(cluster)`.

### 9.2. Estimating Worst Observed over 15 Minutes

```promql
max_over_time(
  prometheus_rule_group_last_duration_seconds[15m]
)
/
prometheus_rule_group_interval_seconds
```

This is the maximum value **of the scraped `last_duration` Gauge over 15 minutes**, not necessarily the true max duration of every group evaluation: when `scrape_interval` exceeds `evaluation_interval`, a slow run can be overwritten between two scrapes. For accurate true distributions, use the rule duration summary/histogram instrumented in your version.

### 9.3. Detecting Sustained Latency Without Alerting on Meaningless Spikes

```promql
min_over_time(
  (
    prometheus_rule_group_last_duration_seconds
    /
    prometheus_rule_group_interval_seconds
  )[10m:30s]
)
> 0.8
```

This is a **subquery** with 30s resolution over the duration/interval ratio; `min_over_time > 0.8` reports that **every subquery evaluation in the window** exceeded the ratio (based on observed samples). Subqueries can be costly across thousands of groups, so in production consider recording rules/Grafana sampling and verify resource usage. To catch **a single spike**, use `max_over_time` instead of `min_over_time`.

### 9.4. Two Common Time Confusions

`prometheus_rule_group_last_duration_seconds` is the **duration of the most recent group run**, not `time() - timestamp(...)`. Meanwhile, `prometheus_rule_group_last_evaluation_timestamp_seconds` is the **timestamp when the group was last evaluated** in Unix seconds; it is not an execution duration. Mixing units in alerts causes frequent false positives.

## 10. Duration Distribution Differs from the Last-Duration Gauge

Besides the per-group Gauge, Prometheus exposes:

```promql
prometheus_rule_group_duration_seconds
```

And the Summary Counters:

```promql
rate(prometheus_rule_group_duration_seconds_sum[5m])
/
rate(prometheus_rule_group_duration_seconds_count[5m])
```

The result is the **mean wall-clock duration of group iterations across the process** over 5 minutes, assuming the Summary is exposed under that name. It is **not necessarily grouped by `rule_group`**: the summary can be instrumented process-wide. To pinpoint a specific group, use the group-level Gauge or the Rules API.

### 10.1. Summary Quantiles Cannot Be Averaged

For example:

```promql
prometheus_rule_group_duration_seconds{quantile="0.99"}
```

This is a **process-level Summary p99 estimation**, not the "last duration" Gauge. Never write:

```promql
avg(
  prometheus_rule_group_duration_seconds{quantile="0.99"}
)
```

and call it cluster-wide p99, because **quantiles do not combine linearly**. When using a true histogram (supported in newer Prometheus releases), inspect `_bucket` or native histogram types and aggregate the histogram properly before computing quantiles.

### 10.2. Newer Group Duration Histograms

Some Prometheus versions also emit `prometheus_rule_group_duration_histogram_seconds` and `prometheus_rule_evaluation_duration_histogram_seconds` with classic/native histogram samples. Do not assume every release has these names, and **never** apply `histogram_quantile(0.99, rate(metric[5m]))` to a Summary vector. Verify `HELP/TYPE` and actual sample types before building histogram panels.

### 10.3. Wall-Clock Group Duration vs Sum of Individual Rule Durations

If Prometheus runs with evaluation concurrency enabled, the sum of individual rule durations **can exceed** the group's wall-clock duration. Even without concurrency, summed rule durations and wall-clock time differ due to scheduling, appending, locking, and overhead. Never sum per-rule durations as a substitute for `last_duration_seconds` when comparing against the group interval; use the **wall-clock group measurement**.

## 11. Evaluation Failures: Use Counters, Not Gauges

Total failures:

```promql
prometheus_rule_evaluation_failures_total
```

This metric is a Counter; an increment from 17 to 18 means **one more rule evaluation failed**, not that 18 rules are currently broken. After a restart, the Counter resets to 0; manually subtracting values at two timestamps is therefore unreliable.

### 11.1. Failures Over 5 Minutes

```promql
increase(
  prometheus_rule_evaluation_failures_total[5m]
)
```

When monitoring multiple instances:

```promql
sum by (job, instance) (
  increase(
    prometheus_rule_evaluation_failures_total[5m]
  )
)
```

`increase` computes the Counter delta handling resets and extrapolation. The result **can be fractional** due to boundary extrapolation; do not expect strict integer counts when the window cuts across samples.

### 11.2. Failure Rate

```promql
sum by (job, instance) (
  rate(
    prometheus_rule_evaluation_failures_total[10m]
  )
)
```

The unit is **rule failures/second**, not failure percentage. Compare against scheduled evaluations and affected rule groups to assess blast radius.

### 11.3. Rule Evaluation Failure Ratio

```promql
sum by (job, instance) (
  increase(
    prometheus_rule_evaluation_failures_total[15m]
  )
)
/
sum by (job, instance) (
  increase(
    prometheus_rule_evaluations_total[15m]
  )
)
```

**Interpret only when the denominator is strictly greater than 0.** If a process runs no rules or stopped evaluating, the denominator may be 0/absent; `0/0=NaN` does not mean "0% failures". To distinguish that, monitor **evaluation progress/freshness** separately and apply an explicit `> 0` denominator filter.

### 11.4. Never Sum Counters Before Taking `rate`

```promql
# Right: handle resets per series before summing.
sum by (job) (
  rate(prometheus_rule_evaluation_failures_total[5m])
)
```

```promql
# Wrong when replicas reset independently:
rate(
  (sum by(job)(prometheus_rule_evaluation_failures_total))[5m:]
)
```

One replica restarting/resetting must not corrupt failure rate calculations across other replicas. Keep HA identities separate during investigation: summing errors across two replicas gives total work failures, **not unique failing alert instances or metric series**.

## 12. Counting Missed Iterations Against Group Schedules

```promql
increase(
  prometheus_rule_group_iterations_missed_total[5m]
)
```

This metric is a **Counter of scheduled group iterations missed due to slow execution**, not missed alerts, not PromQL timeouts, and does not mean every rule in the group errored. A group with 10 recording rules that misses one cycle increments the group's Counter by **1**, not 10.

### 12.1. Finding Recently Missed Groups

```promql
topk(
  10,
  increase(prometheus_rule_group_iterations_missed_total[30m])
)
```

Keep `rule_group` in the output to pinpoint the specific file/group. If zero misses occurred in the window, the Counter stays flat (increase 0), yet results may be empty if a group was newly added or lacks enough samples; do not assume empty equals 0.

### 12.2. Missed Ratio Relative to Scheduled Iterations

```promql
increase(
  prometheus_rule_group_iterations_missed_total[30m]
)
/
increase(
  prometheus_rule_group_iterations_total[30m]
)
```

Both Counters share `job,instance,rule_group` and divide cleanly. `iterations_total` **counts scheduled cycles**, including skipped ones; `iterations_missed_total` counts the skipped portion. Example:

```text
Scheduled iterations in 30m: 60
Missed iterations:            3
Missed ratio:                 3/60 = 5%.
```

This is a **schedule-based ratio**, not an error rate of individual rules. If the denominator is 0 or missing due to process restart/new group, the result lacks basis; add `increase(iterations_total)>0` when using in SLOs.

### 12.3. Missed ≠ Failure

A group can complete **one successful yet overly slow evaluation**, causing two subsequent slots to be missed. In that case, the missed Counter rises by 2 while the rule failure Counter may **stay flat**. Conversely, a rule with a syntax/runtime expression error evaluated every 30s and failing fast in 0.05s can increment failures continuously with **zero missed iterations**.

### 12.4. Uneven Missed Cadence

If scheduled every 30s and a rule takes 75s, the scheduler can skip multiple cycles before completion. When a group evaluation runs longer than 5m, some self-metric Gauges may not update until it finishes, even as scheduled/missed Counters advance with the scheduler. Never assume an unchanged `last_duration` Gauge means nothing is hung.

## 13. When Did a Rule Group Last Evaluate?

```promql
time()
-
prometheus_rule_group_last_evaluation_timestamp_seconds
```

The result is in **seconds**, representing the age from query wall-clock time to the recorded **last evaluation** timestamp for that group. With a 30s interval, age normally oscillates across cycles rather than staying pinned at 0.

### 13.1. Comparing Age Against Configured Interval

```promql
(
  time()
  -
  prometheus_rule_group_last_evaluation_timestamp_seconds
)
/
prometheus_rule_group_interval_seconds
```

For example, age 120s with interval 30s → ratio 4, worth investigating since roughly four group cycles have elapsed. **Deployment caution:** querying remote storage holding delayed metrics, stale samples, or clock skew can make this ratio misrepresent live health. Always inspect `timestamp(...)` of the *scraped gauge series itself* and self-scrape health.

### 13.2. Latest Timestamp Gauge Does Not Prove Rule Success

`prometheus_rule_group_last_evaluation_timestamp_seconds` states the group **was evaluated/invoked**, not that all rules in the group succeeded or produced output. Check failures, missed iterations, per-rule API health, and output freshness.

### 13.3. Empty Series Does Not Mean Zero Age

```promql
absent(
  prometheus_rule_group_last_evaluation_timestamp_seconds{
    rule_group="/etc/prometheus/rules/application.rules.yml;service-traffic"
  }
)
```

`absent` emits 1 when no matching series is found; however, the group might have been renamed/moved, or the self-scrape job might be missing. In production, use **expected group inventory** and an external monitor to separate an absent group from a broken process/rules engine. Never use `or vector(0)` to force missing rule timestamps to 0 (which can mask the failure signal itself).

## 14. From Counters/Gauges to the Exact Failing Rule: `/api/v1/rules`

The `/rules` web page helps inspect rule groups quickly, yet **is visual and lacks history**. API:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/rules
```

Returns JSON listing groups/rules and status fields per Prometheus version. To filter by rule type:

```bash
curl --fail --silent --show-error --get \
  http://127.0.0.1:9090/api/v1/rules \
  --data-urlencode 'type=record'
```

```bash
curl --fail --silent --show-error --get \
  http://127.0.0.1:9090/api/v1/rules \
  --data-urlencode 'type=alert'
```

**Do not confuse the Prometheus HTTP API with the Alertmanager API**. `/api/v1/rules` exposes rule engine metadata; `/api/v1/alerts` exposes Prometheus alert states, whereas Alertmanager manages routing, silences, and notifications.

### 14.1. Fields to Look For

| Common JSON field | Meaning |
|---|---|
| Group `name`/`file` | Identifies the group and exact config file |
| Group `interval` | Configured group cadence |
| Group `evaluationTime` | Most recent evaluation duration per API data |
| Group `lastEvaluation` | Timestamp of most recent evaluation |
| Rule `health` | `ok`/`err`/`unknown` per implementation |
| Rule `lastError` | Most recent evaluation error if any |
| Rule `lastEvaluation` | Timestamp of rule's most recent evaluation |
| Rule `evaluationTime` | Rule's most recent duration |
| Alert `state` | `inactive`, `pending`, or `firing` |

Fields can change or expand across versions. **Rule `health=ok` does not guarantee output always contains series**; a PromQL expression can be valid yet return an empty vector. `lastError` reflects the latest error at API query time, **not full failure history**.

### 14.2. Locating Errors by Group Labels

If the self-metric shows:

```text
prometheus_rule_evaluation_failures_total{
  rule_group="/etc/prometheus/rules/checkout.yml;checkout-slo"
} 7
```

open the Rules API, locate `file=/etc/prometheus/rules/checkout.yml`, `name=checkout-slo`, and inspect **each rule** to find which expression errored. The Counter only reports group/rule failure counts per instrumentation, not directly the PromQL source line.

### 14.3. HTTP 200 with JSON Status Success Does Not Prove All Rules Are Healthy

`GET /api/v1/rules` returning a success JSON payload can still contain rules with `health=err`. Conversely, if the Prometheus API is down, it returns nothing; detect that via external scrapes/probes. Concluding the rule engine is healthy requires combining **API rule health, evaluations, missed runs, freshness, and expected groups**.

## 15. Config Reload and Consequences for Rule Inventory

Prometheus loads rule files via `rule_files`. When changing rule groups, verify:

```bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool check config /etc/prometheus/prometheus.yml
```

A rule file with syntax errors can cause Prometheus to **reject the new config reload**; a syntactically valid rule file with an expensive query can still cause **runtime missed/failed evaluations**.

### 15.1. Reload Metrics

```promql
prometheus_config_last_reload_successful
```

```promql
time() - prometheus_config_last_reload_success_timestamp_seconds
```

Verify `HELP/TYPE` on your exact version; metrics for reload success and timestamps may carry different names or record the **last successful** timestamp rather than the last attempt. `last_reload_successful=1` proves **the latest reload applied** cleanly, not that rules are running healthily at runtime.

### 15.2. Metric Cardinality Shifts When Paths or Names Change

Group self-metrics commonly carry `rule_group="file;group"`. If a Helm deployment changes a mount path while keeping the group name, **a new labelset is created**; the old group goes stale, charts break across the gap, and the Counter splits series. For dashboards and alerts, either keep file paths stable or normalize group names safely at a recording layer after verifying no collisions occur.

### 15.3. Do Not Automatically Subtract Raw Counters Across a Rule Rename

When a group is renamed, the new group's Counter starts at 0 while the old group disappears. A dashboard summing raw Counters across both labelsets before taking differences can produce spikes. **Apply `increase` per series before summing**, and correlate with release timelines.

## 16. Three Minimum Self-Monitoring Alerts

In production, it is vital **not to run all guardrails inside the very group that is slowing down**. Ideally, use an external Prometheus/monitor scraping Prometheus Servers and **evaluate rule-health alerting rules externally**.

Example rule file on an **independent monitor** with `job="monitored-prometheus"`:

```yaml
groups:
  - name: prometheus-rule-engine-health
    interval: 30s
    rules:
      - alert: PrometheusRuleEvaluationFailure
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="monitored-prometheus"
            }[5m]
          ) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rule evaluations failed"
          description: "Check {{$labels.instance}} and group {{$labels.rule_group}}."

      - alert: PrometheusRuleGroupMissedIteration
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total{
              job="monitored-prometheus"
            }[10m]
          ) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rule group missed scheduled runs"
          description: "Inspect group {{$labels.rule_group}} on {{$labels.instance}}."

      - alert: PrometheusRuleGroupSlow
        expr: |
          (
            prometheus_rule_group_last_duration_seconds{
              job="monitored-prometheus"
            }
            /
            prometheus_rule_group_interval_seconds{
              job="monitored-prometheus"
            }
          ) > 0.8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Rule group approaching evaluation interval"
          description: "Last duration / interval ratio for {{$labels.rule_group}} > 0.8."
```

**Note:** the 0.8 threshold, 5/10m windows, `for` durations, and severity levels are **educational examples**, not mandatory Prometheus standards. A group taking 5s every 10s with few series differs from a heavy group running every 5m. Ensure monitor rules **do not feed back into their own metrics** unnecessarily and never create alert loops.

### 16.1. Failure Alerts Can Auto-Clear When the Counter Stops Incrementing

If a single failure occurs at 09:00, `increase(failures[5m])>0` is only true for the duration of that window. With `for: 15m`, **a single isolated failure may never fire** because the condition does not stay true for 15 minutes. That is why the example uses `for: 1m` so the alert has an appropriate observation window. For critical errors needing immediate paging, `for` can be dropped, while weighing noise and business policy.

### 16.2. Missed Alerts May Never Fire If the Self-Monitoring Engine Dies

If the alerts above run **inside the overloaded Prometheus itself**, the alerting rule group may also get skipped; the missed Counter climbs while **nobody evaluates the alert expression**. An external monitor or at least one independent failure domain addresses this failure mode.

## 17. Freshness Alert: Group Has Not Evaluated for Too Long

A group might **stop incrementing the missed Counter** if the process dies outright or the group is removed from config. Add a staleness evaluation alert:

```yaml
groups:
  - name: prometheus-rule-engine-freshness
    rules:
      - alert: PrometheusRuleGroupStale
        expr: |
          (
            time()
            -
            prometheus_rule_group_last_evaluation_timestamp_seconds{
              job="monitored-prometheus"
            }
          )
          >
          3 *
          prometheus_rule_group_interval_seconds{
            job="monitored-prometheus"
          }
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Rule group evaluation is overdue"
          description: "Check {{$labels.rule_group}} on {{$labels.instance}}."
```

**Prerequisite:** the group metrics must still exist. If a group is deleted or Prometheus loses `/metrics` completely, this expression may **return no series** and never fire. A separate alert using **external monitor `up` + expected group inventory** is needed.

### 17.1. Why Multiply by `interval`?

If group A runs every 15s and group B runs every 10m, a fixed age alert `> 2m` will false-positive on B. The `age/interval` ratio enables **one relative rule**; absolute ceilings or exceptions for special groups can still be added.

### 17.2. Group Has Never Evaluated Yet

During the first moments right after Prometheus starts, the last-evaluation metric may be 0 or not yet exist. `time()-0` is huge and can cause false alarms. Use `for`, startup grace periods/alert inhibition, and check uptime/version/reload; **never** permanently delete the freshness alert just to silence startup noise.

### 17.3. Group Removed After Config Reload

Without group A, A's self-metric goes stale and `GroupStale` receives no series. If A is mandatory, maintain an **out-of-band inventory** or reconcile against the Rules API. You can use `absent` for a fixed group or compare expected vs observed lists. Never use `count(groups)>0` to assert every mandatory group exists.

## 18. Alerting on "No Rule Engine" from an External Monitor

An independent Prometheus scrapes exactly endpoints A and B:

```yaml
groups:
  - name: prometheus-external-availability
    rules:
      - alert: PrometheusInstanceUnreachable
        expr: |
          up{job="monitored-prometheus"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus API/metrics endpoint unreachable"
          description: "Instance {{$labels.instance}} cannot be scraped successfully."
```

If a target is **removed from discovery**, `up==0` loses its series. For a list with **two fixed endpoints**, alert when replica count drops below expected:

```promql
(
  sum(up{job="monitored-prometheus"} == bool 1)
  or vector(0)
)
< 2
```

**Limitation:** this example query applies to **strictly one HA pair with expected=2**; if the job spans multiple clusters/shards, group by logical `cluster` and expected count. `sum(up)==2` only proves **two self-metrics scrapes succeeded**, not that all rules are healthy. You may also need synthetic probes, target inventory, and rule evaluation checks.

### 18.1. Rule for Checking the External Monitor Itself

The external monitor is also a process that can die. For critical needs, add a watchdog / deadman's switch / heartbeat independent of that monitor. Never build an A→B→A loop and assume immunity to correlated failures; separate failure domains and notification paths.

## 19. Rapid Diagnosis from the Three-Signal Matrix

| Last duration / interval | Failures rising? | Missed rising? | Priority interpretation |
|---|---|---|---|
| Low, steady | No | No | Rule engine looks healthy; check data completeness separately |
| High near 1 | No | Not yet | Near saturation; future missed risk |
| Greater than 1 | No | Yes | Group running too slow, slots skipped |
| Low | Yes | No | Fast errors: PromQL, limit, append, config, or query validation |
| High | Yes | Yes | Evaluation timeout/overload and skipping |
| Last duration frozen | Flat | Flat | Group may have stopped or self-metrics stale; check `lastEvaluation` and `up` |
| Metrics absent | Missing | Missing | No groups, target not scraped, process down, or labels changed |
| All three normal yet app alerts absent | No | No | Check empty/no-data expression, alert `for`, and Alertmanager notifications |

**Never rely on a single column to decide root cause.** The last-duration Gauge can be sparsely scraped, failure Counters reset on restarts, groups can disappear on config reload, and self-monitoring dies with Prometheus.

## 20. Classifying Causes of a Slow Rule Group

| Cause | Supporting observation | Investigation |
|---|---|---|
| Very broad regex selector | Query scans millions of series | Query explain/profile, narrow label scope |
| Cardinality growth | `prometheus_tsdb_head_series` up, high memory/RSS | Label explosion / series churn |
| Overly long query range | `[30d]`, fine-resolution subqueries | Shrink ranges/resolution, use recording rules |
| Histogram quantile over too many buckets | Large `le` × route × pod | Aggregate early, retain only needed labels |
| Many-to-many vector join | API `lastError`/query error | Fix `on/ignoring/group_left` for uniqueness |
| Query timeout / max samples | Failure Counter and query logs | Optimize expressions, budgets/timeouts |
| Recording output series exceed `limit` | Rule `health=err`, output vanishes | Fix output cardinality/limit |
| TSDB append/storage pressure | Disk/WAL/compaction/Head errors | I/O, disk, WAL, retention |
| CPU saturation/GC | CPU/RSS/Go GC rising | Resource sizing, scheduling, query concurrency |
| Remote data lag | Querying un-ingested data | Check `query_offset` and backlog |
| Too many rules in one group | Large `prometheus_rule_group_rules` | Split groups by SLA/dependencies |

### 20.1. "PromQL Runs in the UI" Does Not Mean It Meets Group Schedule

An expression tested manually during off-peak hours might finish in 8s, yet on a 10s group interval at peak load it takes 15s. Passing in the UI is **functional evidence**, not **performance/SLO evidence**. Measure distributions across multiple cycles, checking missed Counters and resource contention.

### 20.2. Do Not Optimize by Hiding Metrics

If CPU spikes from high-cardinality rule expressions, **dropping self-metrics or disabling missed alerts** will not make the engine run faster. Optimize queries/series first, then tune intervals to freshness requirements; never use "silencing alarms" as an operational strategy.

## 21. Optimize PromQL Before Increasing `evaluation_interval`

Slow groups usually trace back to one or a few expressions scanning too many samples or emitting too many labelsets. Measure **which expression** consumes the duration and its **series population** before raising the interval.

### 21.1. Bad Pattern: `rate` Over Every Series Retaining Excessive Labels

```promql
# Query may keep millions of series if every Pod/route/code exists.
rate(
  http_requests_total{
    namespace=~".+",
    route=~".*"
  }[30m]
)
```

If the goal is total request rate per service, focus the selector:

```promql
sum by (namespace, service) (
  rate(
    http_requests_total{
      namespace="checkout"
    }[5m]
  )
)
```

**Do not replace every regex with exact matches at the expense of business needs**: keep only genuinely required scope and dimensions. Furthermore, for Counter rates compute `rate` **before** `sum` to handle resets per source series.

### 21.2. Bad Pattern: Deeply Nested Subqueries

```promql
max_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[30d:10s]
)
```

This is a **performance hazard**: a 30-day range with 10s resolution triggers massive evaluation steps even though syntax is valid. Never copy this into production. Illustrative math:

```text
30 days = 2,592,000 seconds.
10-second resolution → ~259,200 subquery steps.
Each step also evaluates rate[5m] over raw source data.
```

If business needs the daily peak of **service request rate**, build an aggregated per-service recording rule, choose a coarser resolution, or query long-term history on a suitably sized backend; never force a 30s rule to scan 30 days repeatedly.

### 21.3. Recording Rules Are Not Free

```yaml
groups:
  - name: service-traffic-aggregates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )
```

Recording rules speed up dashboards **after outputs are computed**, yet each evaluation still consumes CPU/memory/TSDB writes. Creating a recording rule keyed by `pod,route,method,code,user_id` can even inflate TSDB cardinality. Strip **unnecessary dimensions** and watch output samples/churn.

## 22. Splitting Groups by SLA and Dependencies, Not Arbitrarily

Suppose one group contains:

```text
Rule 1: compute HTTP request rate   0.5s
Rule 2: compute latency p95        18s
Rule 3: compute error ratio         0.2s
Rule 4: SLO alert                   0.4s
Group interval: 10s
```

This group struggles to meet its schedule when run sequentially: `p95` alone takes 18s. One improvement:

- **Group `slo-fast`**, interval 30s: traffic, error rate, timely SLO alerts.
- **Group `latency-aggregates`**, interval 1m or 2m: heavy p95 where business SLO permits.
- **Keep rule dependencies explicit**: if an alert consumes a recording rule output, keep them ordered in the same group when "same evaluation time" semantics matter; if splitting groups, accept asynchronous timing uncertainty.

**Do not promise group splitting reduces total CPU:** total query work and outputs remain similar. It does isolate slow groups and align cadence to each signal's required freshness.

### 22.1. Groups Can Execute in Parallel

Per Prometheus documentation, **groups can run concurrently**, while rules **within one group** run sequentially by default. The experimental feature `--enable-feature=concurrent-rule-eval` lets **independent rules** inside the same group run in parallel when analyzed as independent, bounded by `--rules.max-concurrent-evals` in supporting versions.

```text
Default:
  group A: rule 1 → rule 2 → rule 3
  group B: rule X → rule Y  (can run concurrently with group A)

Feature concurrent-rule-eval:
  rule 1 ──┐
  rule 2 ──┼─ parallel IF analyzer determines independence
  rule 3 ──┘
```

**Caution:** raising concurrency can cut one group's wall-clock duration while increasing **PromQL engine pressure, TSDB query concurrency, CPU, and memory**. Never turn on experimental flags or raise `--query.max-concurrency` in production simply because a dashboard shows a high duration/interval ratio; benchmark and prepare rollback.

### 22.2. Rules with Dependencies

```yaml
groups:
  - name: checkout-slo
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
      - alert: CheckoutTrafficTooLow
        expr: checkout:http_requests:rate5m{service="checkout"} < 1
        for: 5m
```

The second rule depends on the first rule's output; Prometheus preserves order per group semantics. Splitting them across two groups removes **any guarantee of evaluating in the same slot**; the alert may read older or stale output. Split only if business tolerates delay and you verify behavior.

## 23. `query_offset` Handles Late Data, Not Slow Queries

A rule group evaluates at 12:00, yet scrape/remote-ingest samples for 11:59:55 have not fully arrived, leaving expressions empty or missing samples. `query_offset` shifts expression evaluation **backward in time**:

```yaml
groups:
  - name: delayed-ingest-slo
    interval: 1m
    query_offset: 2m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

With `query_offset: 2m`, the scheduler still runs every 1m, yet query evaluation time shifts back 2 minutes (per current semantics). That improves sample completeness under ingest latency, **at the cost of delayed output timestamps**.

### 23.1. Freshness Pitfall

If a team measures:

```promql
time() - timestamp(job:http_requests:rate5m)
```

the result appears larger under `query_offset` even while the rule manager **runs right on schedule**, because output timestamps are offset. To check **rule engine cadence**, inspect `prometheus_rule_group_last_evaluation_timestamp_seconds` and the missed Counter; to check **business series freshness**, compare output timestamps against data arrival policy.

### 23.2. Do Not Use Offset to Mask Timeouts

`query_offset` aligns evaluation time with data arrival, yet does not speed up a massive-cardinality `histogram_quantile`. If duration exceeds interval due to CPU/TSDB pressure, optimize queries, cut series, and address capacity instead of adding offset.

### 23.3. Apply Offset Only Where Needed

Never set `global.rule_query_offset: 10m` across all rules just because one remote ingest pipeline lags, or critical alerts will evaluate stale data. Naturally delayed groups and realtime SLO groups need **independent policies**.

## 24. Rule Output `limit` Can Cause Failures Despite Valid Queries

Prometheus rule groups support `limit` on **series emitted by a recording rule** or **alert instances generated by an alerting rule**, in supporting versions:

```yaml
groups:
  - name: checkout-high-cardinality
    interval: 1m
    limit: 1500
    rules:
      - record: checkout:requests_by_route:rate5m
        expr: |
          sum by (service, route, code) (
            rate(http_requests_total{service="checkout"}[5m])
          )
```

If an evaluation attempts to emit 2,000 series against a limit of 1,500, per Prometheus docs **the entire rule output for that evaluation is discarded** and the evaluation is marked failed; this is **not** a top-1,500 truncation. For alerting rules exceeding `limit`, existing alert states may also be cleared per doc semantics.

### 24.1. Why `limit` Is Not a Proactive Cardinality Filter

- Outputs can suddenly vanish once series cross the ceiling.
- Rule evaluation failures climb even though duration stays well below interval.
- If a group holds critical alerts, an ill-fitting limit can wipe out alert state.
- Unlike normal evaluations, limit errors do not write standard stale markers, causing confusion with stale/no-data states.

**It is a useful guardrail when designed carefully**, paired with alerts on rule failures, cardinality inventory, and on-call policies. Never raise `limit` indefinitely when an upstream service suddenly injects `route=user-defined URL`.

### 24.2. Optimize Label Design

Instead of:

```promql
sum by (service, pod, instance, route, method, code) (
  rate(http_requests_total[5m])
)
```

if only service-level error rates are needed:

```promql
sum by (service, code) (
  rate(http_requests_total[5m])
)
```

Dropping the Pod dimension prevents drilling down on that recorded output; retain raw metrics locally long enough for investigation. Decide based on SLOs—never strip vital labels solely to make rule group duration look prettier.

## 25. Query Timeout, Max Samples, and OOM: Three Distinct Causes

Prometheus Server mode provides flags such as:

```text
--query.timeout
--query.max-samples
--query.max-concurrency
--rules.max-concurrent-evals (when using concurrent-rule-eval)
```

**Verify `prometheus --help` for your version**, never treating default values in examples as SLAs. The three pressures show distinct signs:

| Issue | Symptoms | Action |
|---|---|---|
| Query takes too long | Duration rises, timeout errors | Optimize expression, reduce scanned data |
| Query loads too many samples | PromQL error exceeding `max-samples` | Reduce cardinality/window/subquery steps |
| Too many concurrent queries | Queuing/timeouts, high CPU/RSS | Balance concurrency, budgets, isolate workloads |
| Process OOM/restart | Self-metrics lost / Counter resets | External monitor + heap/memory investigation |
| TSDB append/storage errors | Query succeeds yet recording writes fail | WAL/disk/TSDB error logs, filesystem permissions |

### 25.1. Never Raise Timeout as Your First Fix

If group interval is 30s and a rule takes 40s, raising `--query.timeout` from 2m to 5m merely lets it run **even longer**, potentially missing more iterations. To preserve freshness, cut query cost or adjust interval policy after impact analysis.

### 25.2. Measuring Infrastructure Pressure

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
process_resident_memory_bytes
```

```promql
rate(process_cpu_seconds_total[5m])
```

These are **supporting signals**, not standalone proof of rule duration root causes. `process_cpu_seconds_total` is total process CPU time; `rate` can exceed 1 core. RSS does not isolate rule cost from scraping/TSDB; correlate with workload schedules, query logs, and profiles.

## 26. Alert Path and Notification Path Require Separate Dashboards

An alerting rule can:

1. Evaluate successfully and enter `firing`.
2. Prometheus sends the alert via its notification queue to Alertmanager.
3. Alertmanager groups/dedups/routes to PagerDuty/email/webhook.

If an alert is `firing` in `/api/v1/alerts` yet on-call receives no notification, **do not blame rule evaluation failure** before inspecting the notification path.

### 26.1. Comparing Scenarios

| Scenario | Rule engine | Alert state | Alertmanager |
|---|---|---|---|
| PromQL timeout | Failures may rise | State lags/un-updated | May receive no new alerts |
| Group missed from slowness | Missed rises | Pending/firing delayed | Arrives late due to upstream |
| Expression succeeds returning empty | Failures do not rise | May stay inactive | No alert to send |
| Alert firing, notification HTTP 500 | Rule health may be OK | Still firing | Send failed/retrying |
| Alertmanager cluster split-brain | Rule health may be OK | Still firing | May duplicate notifications |
| Prometheus dies completely | No new evaluations | Local state frozen | No new alerts from process |

### 26.2. Querying Firing State

```promql
ALERTS{alertstate="firing"}
```

`ALERTS` is a synthetic series created by Prometheus from alerting rules (under corresponding conditions), not proof a notification reached a human. When resolved or un-evaluated, it can go stale/disappear per lifecycle. To verify delivery, inspect **Alertmanager metrics/logs, receiver delivery, and downstream acknowledgments**.

### 26.3. Do Not Confuse `for` with `evaluation_interval`

`for: 5m` is how long the condition must hold before firing; it does not mean the rule group runs once every 5m. A 30s group observes the condition repeatedly across 5m. When group evaluations are missed, alert state progression and notification timing can slip; never lower `for` arbitrarily to compensate while false positives remain a risk.

## 27. Recording Output Freshness and Cascading Effects

A recording rule:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total[5m])
    )
```

evaluates every 30s. If the group misses cycles at 12:00:30, 12:01:00, and 12:01:30, **zero new outputs exist at those timestamps**. Consumer query:

```promql
time() - timestamp(service:http_requests:rate5m)
```

tracks the age of **selected series samples**, without proving all services remain present; a vanished service drops out of the vector entirely. Combine expected inventory with rule group health.

### 27.1. Freshness of Raw Source vs Recording Output

| Measurement point | If stale | Likely cause |
|---|---|---|
| Raw `http_requests_total` | Scrape/target/ingest failing | Investigate exporter / scrape manager |
| Rule self-metrics last evaluation | Group too slow/hung/stopped | Investigate rule manager |
| `service:http_requests:rate5m` | Rule missed/empty/error | Investigate rule expression/scheduler |
| Global Grafana datasource | Backend remote write/query lag | Investigate remote queue/tenant/read path |

If raw data is healthy while missed increments and recording output goes stale, focus on the rule engine; if raw was already stale, the group may evaluate right on schedule while returning empty.

### 27.2. Avoid False Zeros

Do not write:

```promql
service:http_requests:rate5m or vector(0)
```

just to "fix No data" generically. When a service vanishes, zero-filling **can mask monitoring outages**, making broken SLOs appear healthy. Zero-fill only when the domain semantics genuinely mean **0 events** and a companion signal proves the source is healthy.

## 28. Separating Local TSDB, Remote Write, and Rule Evaluation

Prometheus Server can still scrape and write local samples even when `remote_write` fails, because the sender queue is separate. A rule group reading local TSDB can keep evaluating on schedule during a remote backend outage. Conversely, if rules run on a remote Ruler querying a backend with ingest lag, remote backend errors directly impact rule evaluation.

```text
Local Prometheus Server:
  scrape → local TSDB → rule manager → recording outputs / alerts
                  └→ remote_write queue → long-term backend

Remote ruler/backend:
  remote query / storage → ruler manager → alerts/recordings
```

Therefore, when `prometheus_rule_evaluation_failures_total` climbs on local Prometheus Server, **do not blindly blame remote write 5xx** unless rules query remote data. With a remote ruler, pull metrics/labels and logs from the exact component running rule evaluation.

### 28.1. Source-of-Truth Priority Rules

1. Identify **which rule engine** evaluates the rule (local Server vs remote Ruler).
2. Identify **where input series live** at evaluation timestamp.
3. Read **self-metrics of that exact process**.
4. Correlate errors/missed/duration against TSDB/query/backend health.
5. Conclude from causal evidence, never merely because components share the word "Prometheus".

## 29. Lab Exercise A — Computing Headroom and Slow-Group Alerts

A Prometheus has three rule groups:

| Group | Interval | Last duration | Duration/interval |
|---|---:|---:|---:|
| `traffic-fast` | 30s | 8s | 0.267 |
| `latency-slo` | 30s | 28s | 0.933 |
| `capacity-long` | 5m | 95s | 0.317 |

### 29.1. Questions

1. Which group has the **highest duration/interval ratio**?
2. Which group has the **largest wall-clock duration**?
3. If an alert fires on `duration/interval > 0.8` for 10 minutes, which group could trigger?
4. If `latency-slo` occasionally takes 40s, what can happen?
5. Should we raise every group's interval to 5m so all alerts turn "green"?

### 29.2. Answers

1. `latency-slo`: `28/30 ≈ 0.933`, high risk even if not yet missing runs.
2. `capacity-long`: 95s is the longest absolute duration, yet `95/300 ≈ 0.317`; it still has schedule headroom.
3. `latency-slo` **if** observed ratio stays >0.8 for the full 10 minutes. A single sample >0.8 will not fire under `for: 10m`.
4. 40s > 30s overlaps the next scheduled slot, incrementing `prometheus_rule_group_iterations_missed_total` and leaving output gaps.
5. No, because SLO alerts need near-realtime evaluation; changing intervals requires trading off detection latency and alert `for`.

### 29.3. Lab Query

```promql
topk(
  3,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

**Passing criteria:** learner explains why **a 95s duration is not automatically worse than 28s** when intervals differ, evaluating both relative headroom and absolute user-facing freshness.

## 30. Lab Exercise B — Separating Failure Counter from Missed Counter

Given four scenarios:

```text
A. A rule query errors with "many-to-many matching not allowed" after 0.01s.
B. A rule group takes 65s on a 30s interval and completes successfully.
C. A rule evaluates successfully yet returns an empty vector.
D. Prometheus process A is dead for 10 minutes.
```

| Scenario | Rule evaluation failures? | Rule group missed? | What else is needed? |
|---|---|---|---|
| A | Increments (rule error) | Not necessarily | API `health/lastError`, query semantics |
| B | Does **not** increment | Increments by ~1–2 cycles | Group duration, missed delta, output freshness |
| C | Normally does not increment | Not necessarily | Inspect raw series / expected output |
| D | No process to increment counters | No live self-metrics | External `up`/absence/heartbeat |

**Never rely solely on "failures_total isn't rising" as proof rules run healthily**, since B and D can both occur.

### 30.1. Hypothetical Numbers Table

```text
In 30 minutes:
  scheduled group iterations = 60
  missed group iterations    = 6
  rules in group             = 4
  actual rule evaluations    = (60 - 6) × 4 = 216
  failed rule evaluations    = 3
```

**Assumption:** every executed iteration evaluates all four rules once; in reality, some rules may abort/skip or the group may change, so `216` is an illustrative calculation.

Calculate:

```text
Missed ratio = 6/60 = 10%
Failure ratio (of actual evaluations) = 3/216 ≈ 1.389%
```

These two percentages **do not add up** to "11.389% failure" because **their denominators differ**. A system with 10% missed schedules and 1.389% evaluation failures needs both performance and correctness investigation.

## 31. Lab Exercise C — Unit-Testing Expressions Without Mistaking It for Testing the Scheduler

A minimal recording rule:

```yaml
# /lab/service.rules.yml
groups:
  - name: test-service
    interval: 1m
    rules:
      - record: service:lab_requests:rate5m
        expr: |
          sum by (service) (
            rate(lab_requests_total[5m])
          )
```

Promtool test file:

```yaml
# /lab/service.rules.test.yml
rule_files:
  - /lab/service.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'lab_requests_total{service="checkout",pod="a"}'
        values: '0+60x6'
      - series: 'lab_requests_total{service="checkout",pod="b"}'
        values: '0+30x6'

    promql_expr_test:
      - expr: 'service:lab_requests:rate5m{service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:lab_requests:rate5m{service="checkout"}'
            value: 1.5
```

**Math:** Pod A grows by 60 requests/min = 1 req/s; Pod B grows by 30/min = 0.5 req/s; total is **1.5 req/s**.

Run in a lab equipped with `promtool`:

```bash
promtool check rules /lab/service.rules.yml
promtool test rules /lab/service.rules.test.yml
```

### 31.1. What the Test Proves

- YAML rule syntax is valid.
- Expression `sum by(service)(rate(...[5m]))` produces expected output and labels on synthetic samples.
- Common logic bugs can be caught without running production exporters/TSDB.

### 31.2. What the Test Does **Not** Prove

`promtool test rules` does not run the **runtime rule manager** on production infrastructure; it does not measure CPU saturation, deadline scheduling, Alertmanager networking, or missed group iterations under concurrent load. Thus, **passing tests does not replace** a canary runbook observing live self-metrics.

### 31.3. Additional Test Cases to Design

1. Counter reset on Pod A → `rate` before `sum` keeps a valid rate.
2. Target vanishes from input → expression returns empty or zero per policy.
3. Two distinct services → output retains exact `service` labels.
4. High-cardinality route → aggregated expression drops `route` unless needed.
5. 5xx ratio sums numerator/denominator separately rather than averaging ratios.
6. Histogram p95 aggregates classic buckets by `le` before calling `histogram_quantile`.

## 32. Lab Exercise D — Inspecting Live Rule-Engine Metrics via API

In a **lab with Prometheus and at least one rule group**, inspect:

```bash
curl -sS http://127.0.0.1:9090/metrics
```

Locate the metric families:

```text
prometheus_rule_group_interval_seconds
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_last_evaluation_timestamp_seconds
prometheus_rule_group_iterations_missed_total
prometheus_rule_evaluation_failures_total
```

Then query:

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_rule_group_last_duration_seconds / prometheus_rule_group_interval_seconds'

curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=increase(prometheus_rule_group_iterations_missed_total[15m])'

curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=increase(prometheus_rule_evaluation_failures_total[15m])'
```

If self-scrape has not accumulated enough samples yet, `increase` over 15 minutes **may return empty**; do not conclude zero errors. For thorough testing, let the rule manager run several cycles, checking raw Counters and `HELP/TYPE`.

### 32.1. Demonstrating Success with Empty Output

In the lab, write a valid expression selecting an intentionally non-existent metric:

```promql
sum(rate(lab_nonexistent_counter_total[5m]))
```

It returns an empty vector **without incrementing rule evaluation failures**. To alert on missing data, use an expression/expected inventory check:

```promql
absent(lab_nonexistent_counter_total)
```

**Never run in production to "create failures"**: this exercise solely demonstrates no-data logic. If creating an `absent` alert in a lab, route to a sandbox Alertmanager or test label so no real on-call engineer is paged.

## 33. Lab Exercise E — Seeing Why Changing Interval Is Not CPU Optimization

Initially:

```text
Rule group interval: 30s
Average duration: 12s
Estimated schedule occupancy: 12/30 = 40%
```

Changed to:

```text
Rule group interval: 60s
Average duration still ~12s
Estimated occupancy: 12/60 = 20%
```

### 33.1. Questions

1. Does **group schedule occupancy** drop? Yes, from 40% to 20% assuming similar duration.
2. Does any individual query run faster? **No**, duration stays 12s.
3. What happens to recording output update frequency? **Halved**, from ~2/min to ~1/min.
4. Can alerts detect incidents later? Yes, depending on `for` and evaluation scheduling.
5. Does average rule CPU on the process drop? **Possibly** due to fewer executions, yet must be measured; if query caches/cardinality shift, do not extrapolate linearly.

**Conclusion:** raising the interval is a **cost-vs-freshness trade-off**, not expression optimization. Measure and fix slow queries first, and classify critical vs low-priority rules.

## 34. Lab Exercise F — Self-Monitoring Alerts Do Not Fire When the Engine Dies

**Scenario:** Prometheus A self-scrapes itself and defines the alert:

```yaml
- alert: RuleEngineStale
  expr: |
    time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 180
  for: 1m
```

Then process A stops. What happens?

**Answer:**

1. A stops evaluating that rule; **no new alert** comes from A.
2. A's self-metrics endpoint also goes unreachable; A cannot write `up=0` for itself.
3. External Prometheus B (if scraping A and still alive) sees `up{job="monitored-prometheus",instance="prometheus-a:9090"}=0`.
4. B can fire `PrometheusInstanceUnreachable` through an independent Alertmanager.
5. If A drops out of service discovery, expected inventory/absence is needed rather than just `up==0`.

**Never shut down a production process to test this** without approval, rollback, and redundancy. In a lab, stop a manually started process A, log T_fail/T_detect/T_recover, and restore safely.

### 34.1. Limit of a Single HA Pair

Two Prometheus instances A/B scraping the same targets and cross-monitoring each other tolerate one process loss. However, if both A and B share a bad config or lose the whole AZ, no rule engine remains to alert. Only a **monitor in another failure domain** or dead-man's switch detects shared failures.

## 35. Lab Exercise G — Detecting a Group Lost Due to Reload

Suppose a deployment expects three groups:

```text
service-traffic
service-latency
service-alerts
```

After a change, group `service-alerts` is accidentally deleted from the rule file, yet config reload succeeds. Query:

```promql
sum(
  increase(prometheus_rule_evaluation_failures_total[10m])
)
```

stays 0. Query:

```promql
sum(
  increase(prometheus_rule_group_iterations_missed_total[10m])
)
```

also stays 0. Yet a **critical group no longer exists**, so neither counter detects it.

### 35.1. Proper Remedies

- Check `/api/v1/rules` and reconcile expected vs observed group inventory.
- For a fixed group, use an `absent` selector keyed on `rule_group`:

```promql
absent(
  prometheus_rule_group_interval_seconds{
    job="monitored-prometheus",
    rule_group="/etc/prometheus/rules/alerts.yml;service-alerts"
  }
)
```

- Check `prometheus_config_last_reload_successful`, remembering **reload PASS does not guarantee the right group list**.
- Manage rule inventory via GitOps reviews and rollout checks so vanished groups are flagged.

**Note:** during legitimate file path or group renames, the old `absent` rule fires. Update inventory alongside deployment to avoid false alerts, without disabling coverage alerts altogether.

## 36. Runbook A — `prometheus_rule_evaluation_failures_total` Rising

**Symptom:** `increase(prometheus_rule_evaluation_failures_total[5m]) > 0` for an instance/group.

### 36.1. Diagnostic Procedure

1. **Identify instance**: use the exact `job/instance/prometheus_replica` selector, not metrics from another remote Ruler.
2. **Identify group**: read the `rule_group` label (`file;group`) and check `/api/v1/rules` on that exact instance.
3. **Inspect `health` and `lastError`** on individual rules; save messages with sensitive details redacted.
4. **Classify error**: syntax/query runtime, many-to-many matching, max samples, timeout, TSDB append, or rule output limit.
5. **Reproduce PromQL safely**: test in lab/canary or with tight ranges/times so you do not overload production further.
6. **Check source data**: do raw metrics have valid labels/timestamps? Did metric types or bucket schemas recently change?
7. **Check CPU/RSS/TSDB** if rules timed out or append failed; correlate error spikes with latency and query logs.
8. **Fix root cause**: selector/cardinality, vector matching, units/rule limits, or storage.
9. **Verify recovery**: the failure Counter **does not drop back to 0** (it is a Counter); verify `increase(failures[5m])` stops rising and API rule `health=ok` returns.
10. **Verify output**: fresh recording series carry current timestamps and alerts/notifications behave per SLO.

### 36.2. Many-to-Many Matching Example

If a rule writes:

```promql
rate(requests_total[5m])
  * on (service) group_left (team)
  service_info
```

and `service_info` has multiple series per `service` (e.g., one per instance), the join triggers a **many-to-many matching error** even while raw metrics are healthy. Enforce **join-key uniqueness** or aggregate/deduplicate `service_info` per contract—raising `evaluation_interval` will not fix it.

### 36.3. Rule Output Limit Errors

When a group limit is exceeded, shrink output cardinality or raise the limit **safely** with capacity estimates. Never remove `limit` blindly without investigating, or you risk turning dropped output into a full Prometheus OOM.

### 36.4. Incident Closure Criteria

```text
Rule API lastError cleared or replaced by OK status.
Failure rate returned to 0 across a monitoring window.
No new missed iterations.
Duration headroom acceptable.
Recording outputs / alert states show accurate samples/notifications.
Root cause and remediation documented.
```

If the rule still emits no output while failures=0, switch to **Runbook C**; never close an incident solely because the failure Counter stopped incrementing.

## 37. Runbook B — Missed Iterations or High Duration/Interval Ratio

**Symptom:** group `missed_total` rises, or `last_duration_seconds / interval_seconds` stays >0.8.

### 37.1. Track Changes

```promql
increase(
  prometheus_rule_group_iterations_missed_total[30m]
)
```

```promql
topk(
  5,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

Plot alongside CPU usage, Head series, TSDB samples appended, query API load, and config changes. Using `rule_group` (`file;name`), inspect that group in the Rules API to find **which expression takes longest**.

### 37.2. Investigation Priorities

1. Was a new rule or expression deployed right when duration jumped?
2. Did metric/label cardinality grow? How many series per Pod/route?
3. Are there broad regex matchers, long ranges, tiny-step subqueries, or many-to-many joins?
4. Does the rule group contain too many independent rules inflating wall-clock time?
5. Is query CPU/RSS/GC/WAL/I/O contending with scraping/compaction?
6. Are query timeouts and max-samples limits being hit frequently?
7. Which Prometheus version is running; is the experimental concurrency feature enabled?
8. Does the group interval match real SLO freshness requirements?

### 37.3. Remediation Order

1. **Roll back an offending new rule** if evidenced, instead of restarting repeatedly.
2. Cut query cost: tighten label filters, aggregate early, avoid over-long subqueries.
3. Remove overly granular labels from recording outputs when unused by consumers.
4. Separate slow/low-priority groups so critical alerts do not share the same scheduler queue.
5. Benchmark against production-like data and inspect duration distributions.
6. Only lengthen group interval if alert/recording latency budgets allow it.
7. Consider adding CPU/memory and tuning query concurrency with measurement and rollback plans.

**Never use `for: 30m` on self-alerts to hide sustained missed iterations**, as a group can miss dozens of critical runs before alerting.

### 37.4. Evaluating Effectiveness

```text
Before: group interval 30s, last duration 29s, missed +6/30m.
After:  group interval 30s, last duration 8s,  missed +0/30m.
```

This is an **illustrative target**; never declare success from a single post-deploy sample. Verify output freshness, CPU/memory, and downstream SLO consumers, since slashing duration by dropping vital labels or rules changes business semantics too.

## 38. Runbook C — Empty Output Without Evaluation Failures

**Symptom:** `prometheus_rule_evaluation_failures_total` is flat; group duration is low; yet recording metrics or alerts do not appear.

### 38.1. Diagnostic Tree

```text
Is the group still in /api/v1/rules?
  ├─ No → check rule_files / reload / inventory / path / group name
  └─ Yes
      ├─ Rule health err? → Runbook A
      └─ Rule health ok
          ├─ Query expression returns empty? → check raw series/labels/time range
          ├─ Query returns 0 yet alert checks "> 0"? → condition false per business logic
          ├─ Query has data, recording output stale? → check append/group timing
          └─ Output exists locally yet not in Grafana? → check datasource/remote lag
```

### 38.2. Missing Data ≠ Zero Value

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

If the source metric is absent, the expression returns an empty vector. In a service genuinely receiving zero HTTP requests, Counter samples may persist unchanged and `rate` returns 0. Alert on **no traffic** only per explicit policy/expected inventory; never append `or vector(0)` everywhere just to make dashboards look neat.

### 38.3. Investigating Recording Dependencies

If an alert rule uses `service:http_requests:rate5m`, query both the recorded output and the raw expression at the same timestamp (accounting for `query_offset`) to see where data disappeared. If raw is healthy while output is stale and group missed climbs, suspect the scheduler; if the group succeeds yet expression is empty, inspect inputs, selectors, and semantics.

## 39. Runbook D — Rules Healthy Yet Alerts Never Reach Recipients

**Symptom:** Rules API shows alert `firing`, evaluation/missed Counters look fine, yet PagerDuty/email/webhook receives nothing.

1. Confirm the alert exists in `/api/v1/alerts` on the **exact Prometheus Server**.
2. Verify Alertmanager targets are configured, reachable, and free of auth/TLS errors.
3. Inspect notification queue, `prometheus_notifications_*` metrics, and Prometheus logs per version.
4. Check Alertmanager API/peering, silences, inhibition, grouping, and route matching.
5. Check receiver integration credentials, quotas, status, and delivery logs.
6. With Prometheus HA replicas, verify alert identity (no unintended differing replica external labels?).
7. Verify test alerts against `for`/`keep_firing_for` and evaluation offset semantics.
8. Record detection/notification delay, identify SLA impact, and assign the failing component owner.

### 39.1. Why Healthy Rule Groups Do Not Prove Delivery

`prometheus_rule_evaluation_failures_total=0` only measures **rule evaluation errors**, not **HTTP/webhook delivery failures** to Alertmanager or downstream providers. Likewise, `ALERTS{alertstate="firing"}` reflects rule state inside Prometheus, not on-call acknowledgement.

### 39.2. Alertmanager HA Does Not Fix Missed Prometheus Rule Groups

An Alertmanager cluster provides redundant notification routing, yet **does not evaluate PromQL on behalf of** a stalled Prometheus. You need Prometheus HA / independent evaluators, rule health monitoring, and alert delivery monitoring at each distinct layer.

## 40. Validating Changes via Canary and Rollback

### 40.1. Pre-Change Baseline

| Metric | Measurement window | Meaning |
|---|---|---|
| `last_duration / interval` for top groups | At least one representative load cycle | Group headroom |
| `increase(missed_total[30m])` | 30m or longer | Missed cycles |
| `increase(failures_total[30m])` | 30m or longer | Evaluation errors |
| Group `last_evaluation_timestamp` | Near present | Scheduler freshness |
| Recording output sample age | Per SLO | Derived data freshness |
| Alert `pending/firing` latency | Controlled test case | Detection delay |
| CPU/RSS/Head series | Same window | Overall resources |
| Rule files/reload status | Exact release | Inventory and config |

### 40.2. Controlled Rollout

1. Review goal: cutting duration, eliminating misses, fixing query errors, or adjusting deadlines?
2. Run `promtool check rules`/`check config` using the matching binary.
3. Run `promtool test rules` to verify expression logic didn't shift unintentionally.
4. Canary deploy to **one Prometheus replica or staging environment**, never modifying all HA replicas simultaneously.
5. Watch rule duration/error/missed and data outputs across several group intervals.
6. When optimizing labels, verify output contracts with recording rule consumers.
7. When changing interval/`for`/`query_offset`, validate new detection latency and data freshness.
8. Roll out widely only when rule accuracy, alerts, resources, and miss rates all meet targets.

### 40.3. When to Roll Back

- Rule evaluation failures spike unexpectedly post-deploy.
- Continuous missed iterations or recording output freshness exceeds budget.
- Critical alerts stop evaluating or sending properly.
- Cardinality/CPU/RSS surges toward OOM risk.
- SLO/ratio/latency outputs diverge from baseline due to faulty aggregation.

**Rolling back config does not automatically backfill missed samples.** Historical gaps in recording metrics may persist; report **data completeness** and fall back to raw sources/backends if deeper analysis is needed.

## 41. Consolidated On-Call Dashboard

Suggested single-page dashboard organized into **four signal clusters**:

| Cluster | Panel | PromQL/channel |
|---|---|---|
| Availability | External monitor `up` per Prometheus | `up{job="monitored-prometheus"}` |
| Availability | Expected vs observed group counts | Inventory / Rules API / group metric count |
| Scheduling | Top 10 duration/interval | `topk(10,last_duration/interval)` |
| Scheduling | Missed iterations 30m by `rule_group` | `increase(missed_total[30m])` |
| Correctness | Failed rule evaluations 30m | `increase(failures_total[30m])` |
| Correctness | Failure ratio | Errors / attempted rule evaluations |
| Freshness | `time()-lastEvaluation` by group | Timestamp Gauge |
| Freshness | Age of key recording outputs | `time()-timestamp(recorded_metric)` |
| Diagnostics | CPU/RSS/Head series | Process/TSDB self-metrics |
| Diagnostics | Config reload, version, rules inventory | `/api/v1/status/config`, `/api/v1/rules` |
| Delivery | Firing alerts vs sent/failed notifications | Prometheus/Alertmanager metrics and APIs |

### 41.1. Dashboard Antipatterns to Avoid

- Plotting raw Counter `prometheus_rule_evaluation_failures_total` instead of its delta.
- Plotting only `avg(duration/interval)` across multiple Prometheus replicas, hiding one severely degraded replica.
- Coloring green when `count(rule_groups)==0`.
- Converting "no data" to 0 and alerting `< 1` without expected inventory.
- Declaring an optimization successful after a single evaluation cycle.
- Averaging `prometheus_rule_group_duration_seconds{quantile="0.99"}` across a cluster with `avg`.

### 41.2. Operational Details to Show Immediately

Panels/tooltips should include **job, instance, rule_group, interval, last duration, time of last evaluation, failure count in window, and missed count in window**. On-call needs to know **which file/group**, **which Prometheus replica**, and **which release started the issue**, rather than just "Rule engine slow".

## 42. Misconceptions That Cause Operational Errors

| Misconception | Accurate understanding |
|---|---|
| "`up=1` means all rules are healthy." | `up` only checks target scraping; the rule engine can still be slow or failing |
| "If a rule succeeded once, nothing was missed." | One successful run lasting longer than the interval still skips subsequent slots |
| "Missed iteration = failed rule evaluation." | Missed means a slot never ran; failure means an error during execution |
| "Empty vector output increments failure Counter." | Empty vectors can be completely valid results |
| "Counter `failures_total=30` means 30 rules are broken right now." | It is cumulative since reset; use `increase/rate` |
| "Counter `missed_total=0` means the whole process is healthy." | Down processes or deleted groups emit no Counters |
| "`last_duration_seconds` is the rule group's p99." | It is a Gauge of the **last** run duration, not a distribution |
| "`rule_group_duration_seconds` Summary quantiles can be summed/averaged." | Client-side quantiles cannot be aggregated accurately |
| "`rate(sum(counter)[5m])` is always right." | Counter resets must be handled per series before aggregating |
| "A 90s duration is always worse than 20s." | Always compare **against each group's interval and freshness SLO** |
| "Raising evaluation interval makes queries run faster." | It lowers frequency, not individual query duration |
| "Lowering `for` fixes missed alerts." | Fix scheduling and query cost first |
| "Raising query timeout prevents missed iterations." | It can let groups run even longer and miss more slots |
| "`query_offset` makes queries run faster." | It shifts evaluation into the past to tolerate ingest lag; does not optimize CPU |
| "`limit: 1000` keeps the top 1000 output series." | Exceeding `limit` fails the evaluation and discards output |
| "`promtool test rules` proves runtime scheduler never misses." | It only checks expression logic on synthetic inputs |
| "`promtool check rules` proves runtime rules are healthy." | It only validates syntax, not CPU/TSDB/query cost |
| "`prometheus_config_last_reload_successful=1` means expected groups exist." | A clean reload can still omit groups if the list changed |
| "Deleting a group increments `missed_total`." | Unscheduled groups stop emitting Counters altogether |
| "Self-scrape suffices to alert when Prometheus dies." | A dead process cannot evaluate alerts |
| "A firing alert proves a notification was sent." | Inspect Alertmanager, send failures, and receivers |
| "Prometheus Agent rules work just like Server." | Agent mode lacks Server's local rule engine |
| "HA replicas' missed Counters can be summed directly." | Take `increase` per series first before summing to prevent reset/identity skew |
| "Dashboard no-data should be replaced with 0." | Missing monitoring data differs from zero business events |
| "A slow group is always caused by CPU." | It may be cardinality, query timeouts, TSDB/WAL, or remote data lag |
| "Using many groups always lowers total cost." | It improves isolation/timing while keeping total query work similar |
| "Enabling `concurrent-rule-eval` is always better." | Experimental/version-dependent; raises contention and query concurrency |
| "Remote write 503 definitely breaks local rules." | Local rule engine reads local TSDB; remote write sender is separate |
| "Zero failures in 5m proves total health." | Verify evaluation progress/misses/freshness and process liveness |
| "Duration ratio >1 alone proves exact missed counts." | It measures only the latest run; inspect the actual missed Counter |

## 43. Self-Check Questions

1. **What two types of rules does Prometheus support?** Recording rules and alerting rules.
2. **Into what scheduling unit are rules organized?** Rule groups.
3. **What does a group without an explicit `interval` use?** `global.evaluation_interval`.
4. **Does `scrape_interval` control the rule group schedule?** No, that is the scrape schedule.
5. **What window does `rate(foo[5m])` use?** Five minutes of data, not a 5-minute group interval.
6. **Does alert `for: 2m` mean the group runs every 2 minutes?** No.
7. **When a group has not finished before the next slot, what happens?** The slot can be skipped; the missed Counter increments.
8. **Metric counting skipped iterations?** `prometheus_rule_group_iterations_missed_total`.
9. **Metric counting scheduled iterations including missed ones?** `prometheus_rule_group_iterations_total`.
10. **Metric counting rule evaluation errors?** `prometheus_rule_evaluation_failures_total`.
11. **Metric counting total/attempted rule evaluations?** `prometheus_rule_evaluations_total`.
12. **Metric measuring the group's latest duration?** `prometheus_rule_group_last_duration_seconds`.
13. **Metric reflecting the group's interval?** `prometheus_rule_group_interval_seconds`.
14. **Metric recording timestamp of most recent evaluation?** `prometheus_rule_group_last_evaluation_timestamp_seconds`.
15. **What ratio does 20s duration / 30s interval give?** 66.7%.
16. **What risk does 40s duration / 30s interval carry?** Missed subsequent group iterations.
17. **Does `missed_total=100` mean 100 misses in the last 5m?** No, use `increase(...[5m])`.
18. **Why not sum raw Counters before taking `rate`?** Each Counter can reset independently.
19. **Can `increase` return fractional values?** Yes, due to extrapolation.
20. **Is `last_duration_seconds` a p95?** No.
21. **Can Summary p99 quantiles be summed across replicas?** No.
22. **How to compute mean duration from a Summary?** `rate(_sum)/rate(_count)` when appropriate.
23. **Is a rule returning an empty vector necessarily an error?** No.
24. **If a group is deleted, do failure/missed counters rise?** Not necessarily; metrics may go absent.
25. **Which API shows rule inventory?** `/api/v1/rules`.
26. **Which API shows pending/firing alert states?** `/api/v1/alerts` or the Rules API as appropriate.
27. **Does Rules API `health=ok` guarantee non-empty output?** No.
28. **What does `promtool check rules` validate?** Syntax/schema of rule files.
29. **What does `promtool test rules` validate?** Rule logic against synthetic inputs and expected samples.
30. **Do those two tools measure runtime missed iterations?** No.
31. **Does a rule group exceeding `limit` emit top-N outputs?** No, evaluation errors and outputs are discarded.
32. **What does `query_offset: 2m` mean?** Evaluate queries 2 minutes back in time.
33. **Does offset automatically reduce query duration?** No.
34. **Can rule groups run concurrently?** Yes, per scheduler behavior.
35. **Do rules inside the same group run concurrently by default?** No, sequentially by default.
36. **Experimental feature for independent rule concurrency?** `concurrent-rule-eval`.
37. **Why run a canary before enabling concurrency?** It can raise PromQL/TSDB resource contention.
38. **Is `up=1` enough to confirm a healthy rule engine?** No.
39. **Can Prometheus self-alert after dying?** No.
40. **Where must critical alerts run to detect process death?** External monitor / independent failure domain.
41. **What unit does `time() - last_evaluation_timestamp` measure?** Age in seconds since last group evaluation.
42. **If that metric is absent, does age equal 0?** No; there is no series to evaluate.
43. **If a group interval is 10m, is an `age > 2m` alert sensible?** No, scale thresholds to interval/SLO.
44. **Why monitor `prometheus_config_last_reload_successful`?** To catch reload failures, though inventory checks remain necessary.
45. **Are missed recording rule outputs automatically backfilled after restart?** Not by default.
46. **If an alert is `firing` with no notification, what to check?** Alertmanager routes, send failures, and downstream receivers.
47. **How should an error Counter that resets on restart be aggregated?** `increase`/`rate` handles resets per series first.
48. **Query to find top saturated groups?** `topk(10, last_duration/interval)`.
49. **Query to calculate missed ratio?** `increase(missed_total)/increase(iterations_total)` when denominator > 0.
50. **Final acceptance criteria?** Duration/headroom, errors, misses, freshness, rule correctness, and notification path all verified.

## 44. Production Checklist Before Marking the Rule Engine Healthy

| Item | Passing criterion |
|---|---|
| Process identification | Exact Prometheus Server/Ruler instance, not mistaken for Agent |
| Rule config | `rule_files` and groups loaded properly |
| Version/flags | Prometheus binary, concurrent eval, and query limits checked |
| Syntax | `promtool check rules`, `promtool check config` PASS |
| Logic | `promtool test rules` covers inputs, resets, and no-data |
| Scheduling | Group intervals match freshness SLOs |
| Dependencies | Recording outputs and alert rules grouped/split intentionally |
| Duration | `last_duration_seconds` and interval monitored |
| Headroom | `duration/interval` does not linger near 1 |
| Missed | `increase(missed_total[window])` within acceptable bounds |
| Scheduled | `iterations_total` advancing, denominator non-absent |
| Failures | `increase(rule_evaluation_failures_total[window])` normal |
| Evaluations | `rule_evaluations_total` increments while rules exist |
| API health | `/api/v1/rules` lists expected groups with zero errors |
| Freshness | `last_evaluation_timestamp` tracks schedule |
| Raw input | Scrape availability and input series complete |
| Recorded output | Fresh samples with valid labels and timestamps |
| Alert state | Pending/firing verified with test cases |
| Alert delivery | Alertmanager and downstream receive notifications |
| Missing groups | Expected inventory and absence checks active |
| Self-scrape | Rule engine `/metrics` being scraped |
| External monitor | Independent watcher detects if monitoring process/rules die |
| Query performance | Regex/subquery/cardinality scoped to CPU/TSDB budget |
| Rule output limit | Limits backed by policy and failure monitoring |
| Query offset | Used only for real ingest lag, freshness trade-off documented |
| Summary histogram | No invalid quantile aggregation from Summaries |
| HA replicas | Failing replica not hidden behind averages |
| Dashboard | Shows top groups, failures, misses, freshness, inventory |
| Alert thresholds | `for`/windows do not mask single-event failures |
| Runbooks | Cover failure/missed/no-data/delivery branches |
| Canary | Changes tested on staging or a single replica |
| Rollback | Config/rule rollback procedure and owner defined |
| Post-change | Observed across multiple representative load cycles, not a single point |
| Evidence | Timestamp, `rule_group`, commit/release, before/after recorded |

## 45. Official References

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, `interval`, `limit`, `query_offset`, slow-group alerts, and `rule_group_iterations_missed_total`.
- [Prometheus — Defining alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, annotations, pending/firing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/query`, and error/metadata payloads.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `timestamp`, `absent`, `max_over_time`, `min_over_time`.
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, range selectors, staleness, lookback, query evaluation times.
- [Prometheus — PromQL Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, `sum by`, binary operators, and histogram cases.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing rule expressions with `promtool test rules`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config`, and test CLI usage.
- [Prometheus — Server command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency`, `--rules.max-concurrent-evals`.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `concurrent-rule-eval` and safety limits of parallel evaluation.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `rule_files`, `rule_query_offset`.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): metric naming, aggregation, Counters, and ratios.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB Head/WAL/blocks and ingest/retention costs.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, grouping, dedup, and notification delivery separate from the rule engine.
- [Prometheus Mixin — Rule Failures and Missing Rule Evaluations](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): production alert examples using `increase(failures_total)` and `increase(missed_total)`.

**Remember:** monitoring the rule engine requires **three signal axes**: **duration** (`last_duration/interval`), **execution failures** (`increase(rule_evaluation_failures_total)`), and **missed schedule** (`increase(rule_group_iterations_missed_total)`). Supplement with **freshness** (`time() - last_evaluation_timestamp_seconds`), **expected group inventory**, recording/alert output status, and the Alertmanager notification path. `up=1` or `health=ok` on one rule is insufficient; a slow group can miss slots without failing, an empty expression can be valid, and a dead Prometheus cannot self-alert. Mark healthy only after measuring the **exact engine, exact labels, exact timing, exact data sources, and exact notification channels**, backed by an observer in an independent failure domain.
