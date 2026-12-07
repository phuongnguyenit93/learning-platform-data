# Changing Rules, Historical Gaps, and Consumer Query Migration Plans

## 1. Common Incident: Dashboard "Lost a Year of History" After Query Optimization

The checkout ops team had a recording rule named `service:http_requests:rate5m`. Grafana and several alerting rules used this series instead of direct `sum(rate(...))` queries. During an upgrade, the team renamed it to `service_cluster:http_requests:rate5m` to add the `cluster` dimension, deleted the old rule, and switched all dashboards in a single deployment.

Result:

- Queries to the new metric returned data **after the new rule's first evaluation**, yet had zero historical data prior to that moment.
- Grafana viewing "Last 30 days" showed a **long gap**, even though the raw Counter in TSDB remained intact.
- Alerts comparing against a 7-day baseline `avg_over_time(new_metric[7d])` lacked data, or yielded values with unexpected meaning.
- The old rule stopped writing new samples, so panels not yet updated lost their signal.
- Keeping the same output name while changing the formula or label set can **stitch together two different semantics** on long-term graphs without showing a clear boundary.

This is neither a scrape failure nor PromQL "deleting data", and **cannot be fixed simply by reloading rules again**. A recording rule is an engine that **evaluates queries on a schedule and writes new result samples**. When a rule is added, Prometheus does not automatically walk backward through history to populate samples prior to activation.

This lesson belongs to the **Recording Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Knowledge is framed in operational metrics across scraping, discovery/relabeling, label design, PromQL, TSDB, Grafana, alerting, and performance/cardinality. The focus here is **recording rule lifecycle management**, not merely writing `record` declarations.

After this lesson, learners can:

1. Explain where recording rule outputs are written, on what schedule, and why they lack history prior to the first evaluation.
2. Distinguish gaps caused by **series not yet existing**, **missed/failed evaluations**, **series becoming stale**, and **query/Grafana label mismatches**.
3. Identify the impact of renaming, editing `expr`, altering labels, changing `interval`, or retiring a rule on downstream consumers.
4. Draft a **dual-run v1/v2 → comparison → canary → cutover → monitoring → rollback** plan with acceptance criteria.
5. Validate syntax/rule tests via `promtool`, then verify live behavior via PromQL and the API.
6. Plan paths for historical dashboards, dependent recording/alerting rules, and backfill requests if needed.
7. Minimize repeated heavy queries, cardinality growth, and observability downtime during transitions.

## 2. How Do Recording Rules Work in Prometheus?

A recording rule has two core fields:

~~~yaml
groups:
  - name: http-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

- `record`: **output** metric name; commonly uses `:` in the metric name to mark pre-aggregated results.
- `expr`: PromQL computing the result from source time series or other recording series.
- `groups[].interval`: evaluation cadence of rules in the group; if omitted, uses `global.evaluation_interval`.
- `groups[].name`: group identifier for organizing and observing evaluation progress.

At each evaluation, Prometheus executes the expression at the **evaluation timestamp**, creates one or more samples, and writes them to TSDB under the `record` name. Samples of a recording rule **are not transformations computed at dashboard query time**: they were already evaluated and stored ahead of time.

~~~mermaid
flowchart LR
    APP["Application / Exporter"] -->|"Scrape S=15s"| RAW["Raw counter samples in TSDB"]
    RAW -->|"PromQL rate [5m]"| RULE["Recording rule evaluator every E=30s"]
    RULE -->|"Write output metric"| TSDB["Recorded series in TSDB"]
    TSDB --> Q["Grafana / API / Alerting rules"]
    RAW -.->|"Can query directly"| Q
~~~

**Evaluating at E=30s does not make Prometheus scrape again every 30 seconds.** Scrape interval `S` and evaluation interval `E` are two separate clocks. If `E` is too short, the rule burns CPU without necessarily gaining new information from the exporter; if `E` is too long, recorded points are sparse and dependent alerts/dashboards react more slowly.

### 2.1. A Concrete Timing Example

Suppose:

- Raw Counter `http_requests_total` has data starting at **09:00**.
- Prometheus scrapes every **15s**.
- Recording rule `service:http_requests:rate5m` is enabled at **10:00**.
- The rule group evaluates every **30s**.

When querying results:

| Time | Raw Counter | Recorded metric | How to read |
| --- | --- | --- | --- |
| 09:30 | Has samples | **Does not exist yet** | Rule was not running at this time |
| 09:59 | Has samples | **Does not exist yet** | No automatic backfill |
| 10:00 or nearest evaluation afterward | Has samples | First sample may appear if `expr` yields results | Initial write |
| 10:10 | Has samples | Periodic samples if evaluation succeeds | Usable by dashboards/rules |
| 11:00 | Has samples | Present while rule remains active | Continuous data while pipeline is healthy |

**A rule using `rate(...[5m])` does not automatically emit results every 30s for the 5 minutes prior to activation.** The 5-minute window is purely **input data for evaluating at the current timestamp**. It does not shift the output metric's start date earlier.

### 2.2. Group with Multiple Dependent Rules

~~~yaml
groups:
  - name: checkout-rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (rate(http_requests_total[5m]))

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_bad_ratio:rate5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
~~~

Rules **within the same group** evaluate in order, so the final ratio rule can consume outputs evaluated earlier in the group. Across different groups, never assume they run at the exact same timestamp or in coordinated dependency order; for consistent dependent chains, keep them in the same group or design explicit lag handling.

Crucial point: if `service:http_requests:rate5m` was created very recently, a dependent rule `avg_over_time(service:http_requests:rate5m[24h])` **only averages the samples actually written so far**, rather than magically holding 24 hours of history just because `[24h]` syntax is valid.

## 3. Which Changes Affect Time Series and History?

### 3.1. Metric Name and Label Set Define Series Identity

In Prometheus, a time series is identified by **metric name + label set**. Thus these two results:

~~~text
service:http_requests:rate5m{service="checkout",environment="prod"}  240
service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="east"}  140
~~~

are not the same series. They are **two distinct metric names**, each with its own label set.

Even if you keep `service:http_requests:rate5m`, adding the `cluster` label creates series distinct from old series lacking that label. If v1 had one series/service and v2 has one series/(service,cluster), histories at those two label levels **cannot be treated as one continuous time series**.

### 3.2. Change Impact Matrix

| Change | Output impact | Primary risk |
| --- | --- | --- |
| Rename `record` from A to B | Metric B starts fresh series | Dashboards/rules reading A do not switch to B automatically; B lacks prehistory |
| Keep name, add `cluster` in `by(...)` | New series with different label set | Old and new group histories diverge; cardinality rises |
| Keep name/labels, edit `expr` | Series keeps same identity, yet values may change meaning | Graphs gain an **invisible semantic boundary**, breaking historical baseline comparisons |
| Change `groups[].interval` from 30s to 2m | Output samples become sparser after change | Affects dashboard step, lookback, alert dependencies, precision |
| Add `status`/`route` filter | Changes event population in numerator/denominator | SLI definition shifts while name stays identical |
| Add new rule | Starts evaluating from enablement time | No prior data; long-range aggregations lack full history |
| Disable/delete rule | Stops writing new samples for that rule | Consumers see old data briefly, then empty |
| Reorder dependent rules | Later rule may read data from a different tick/path | Inconsistency if producer is no longer before consumer |
| Config reload fails | New rule may not load | Dashboards appear cut over yet outputs never arrive |
| Prometheus process/evaluator outage | Evaluation ticks lost | **Missing timestamps are not filled automatically afterward** |

**Never reuse the same metric name for two SLIs with different meanings** just to keep historical lines looking seamless. Contract changes should use a new output name/version with clear migration documentation.

### 3.3. Changing Labels via `labels:` on a Rule

~~~yaml
groups:
  - name: sample-label-rule
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="app-http"}[5m])
          )
        labels:
          team: platform
~~~

The rule's `labels:` field adds/overwrites extra labels on output samples. Changing `team: platform` to `team: payments` **alters series identity**, even though `record` and `expr` stay unchanged.

Never put user IDs, tokens, exception messages, or raw URLs into recording rule labels: output series live in TSDB too and can leak sensitive data through Grafana or the Query API.

## 4. Identifying Five Types of "Historical Gaps"

Not every "No data" means a rule was never enabled.

| Symptom | Signs | How to distinguish |
| --- | --- | --- |
| **No prehistory on new metric** | Raw metric exists earlier; recorded metric begins only on deployment day | Run `query_range` on raw vs. recorded over same span; check when rule was loaded |
| **Missed or failed evaluations** | Recorded metric has gaps during times the rule should have run | Check rule health, evaluation errors/last duration, logs, CPU |
| **Input dropped or relabeled** | Rule runs yet `expr` returns an empty vector for one or more groups | Run `expr` directly, check `up`, discovery/relabeling, raw labels |
| **Query mismatch or dashboard hiding data** | Recorded series exist yet panel is empty or shows partial groups | Inspect filters, label schema, vector matching, time range, min step, Query Inspector |
| **Old series stopped writing** | Rule disabled/renamed, v1 series gets no fresh samples | Query raw v1 across windows before/after retirement |

### 4.1. Do Not Equate "Lookback" with Backfilling

Instant vector selectors look back up to the nearest sample within the **lookback delta** (commonly 5 minutes by default), subject to **staleness markers** and other data conditions.

That does **not** mean Prometheus generates five extra minutes of samples when a rule stops running. If a rule stops emitting a series, instant results may disappear due to a stale marker before lookback expires; absent a marker, lookback can surface the old sample briefly. Either way, actual historical points **are never synthesized**.

### 4.2. Function Windows Do Not Fill Gaps

~~~promql
# Can return a result from partial history even if the series is only 20 minutes old.
avg_over_time(service:http_requests:rate5m[24h])
~~~

`avg_over_time` averages **whichever samples exist in the 24 hours**, without verifying "full 24h coverage" or filling zeros for the missing 23h 40m. Getting a number back does not prove the window had complete data.

Sample counts give a rough check:

~~~promql
count_over_time(service:http_requests:rate5m[1h])

# Age of latest sample when time series is present.
time() - timestamp(service:http_requests:rate5m)
~~~

If a rule writes steadily every 30s, one hour yields roughly **120 recorded samples/series** when data is complete. This is approximate due to window boundaries, endpoints, and scheduler jitter; `count_over_time` alone does not prove **every underlying source** was complete.

### 4.3. TSDB Retention Also Bounds Historical Depth

Even raw Counters can only be queried within active retention. If Prometheus retains 15 days yet a dashboard demands a 30-day SLO, renaming rules or raising `[30d]` cannot solve it. You need long-term storage, downsampling, or longer retention with matching semantics.

## 5. Defining a "Data Contract" Before Changing a Recording Rule

Treat a recording metric as a **metrics API** relied upon by downstream consumers. Example v1 contract:

| Component | Current v1 |
| --- | --- |
| Name | `service:http_requests:rate5m` |
| Unit | Requests/second |
| Source | `http_requests_total{job="app-http",environment="prod"}` |
| Window | `rate(...[5m])` |
| Output grouping | `service, environment` |
| Recording cadence | 30 seconds |
| Dropped dimensions | `instance`, `route`, `method`, `status`, `cluster` |
| Consumers | RPS dashboards, error-ratio recording rule, traffic alerts, capacity reports |
| Semantics | Total incoming HTTP request rate per service/environment from managed targets |

A migration adding the `cluster` dimension needs a clear v2 contract:

| Component | Proposed v2 |
| --- | --- |
| Name | `service_cluster:http_requests:rate5m` |
| Unit | Requests/second |
| Source/window | **Same as v1** |
| Output grouping | `service, environment, cluster` |
| Cadence | 30 seconds |
| Semantics | Request rate per cluster |
| Rollup back to v1 scope | `sum by(service,environment)(service_cluster:http_requests:rate5m)` |

Conditions for v2 → v1 rollup to be **exact**: v1 and v2 read the exact same Counter population, all targets carry valid `cluster` metadata, there are no double-counted sources, and no filter/window differences exist. If v2 adds or excludes traffic filters, totals are no longer definitionally equal.

### 5.1. Inventory Consumers Before Cutover

Do not search only Grafana dashboards. Consumers can include:

- Dashboard panels, Explore queries, template variables, Grafana transformations.
- Prometheus alerting rules, Alertmanager routing relying on alert labels, Grafana-managed alerts.
- **Downstream recording rules** taking the old metric as input.
- API clients, scheduled reports, chargeback/capacity jobs, embedded notebooks/queries.
- SLO/error-budget docs, runbooks, automated tests, and external long-term storage queries.

For each consumer, record: owner, query name, expected labels, required history window, gap sensitivity, rollback step, and eligible cutover time.

### 5.2. Never Change Name, Label Set, Unit, and Formula Simultaneously

If a single release changes:

~~~text
http requests/second → requests/minute
per-service → per-service-per-cluster
job="app-http" → regex matching every ingress
window 5m → window 1m
~~~

you cannot use the delta between both series to validate migration: they **measure completely different quantities**. Break changes into small steps with matching contracts and comparisons, or treat the result as a **brand-new metric/SLI** without attempting to splice it onto old history.

## 6. Designing Dual-Run v1/v2 Without Disrupting Consumers

### 6.1. Keep V1 Intact as a Baseline

~~~yaml
groups:
  - name: http-recording-v1
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",
              environment="prod"
            }[5m])
          )
~~~

If v1 is live with consumers, **keep v1 running** throughout comparison. Do not overwrite v1's `expr` directly into v2 when you need two independent outputs to compare.

### 6.2. Add V2 as an Independent Recording Rule

~~~yaml
groups:
  - name: http-recording-v1
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",environment="prod"
            }[5m])
          )

  - name: http-recording-v2
    interval: 30s
    rules:
      - record: service_cluster:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_requests_total{
              job="app-http",environment="prod"
            }[5m])
          )
~~~

**Because two separate groups may evaluate at slightly offset timestamps**, instant comparisons can show minor deltas during traffic ramps even when formulas match. To verify exact arithmetic at a single evaluation timestamp, query raw expressions at one exact timestamp or use test fixtures; in live production, use tolerances across multiple consecutive ticks rather than asserting strict zero difference on every canary check.

If `cluster` is missing on a target, `sum by(service,environment,cluster)` can produce a group **lacking the `cluster` label**. That is a **contract violation**, even though the query runs. Audit target labels and inventory before migrating.

### 6.3. Compare at the Same Aggregation Level

V1 outputs by `service,environment`; roll V2 up to that exact level:

~~~promql
# Baseline V1.
service:http_requests:rate5m

# V2 rolled up to service level for comparison.
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
~~~

Difference:

~~~promql
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
-
on (service, environment)
service:http_requests:rate5m
~~~

Absolute discrepancy:

~~~promql
abs(
  sum by (service, environment) (
    service_cluster:http_requests:rate5m
  )
  -
  on (service, environment)
  service:http_requests:rate5m
)
~~~

If there are **no matching series**, PromQL can return an empty vector; **do not interpret an empty vector as zero discrepancy**. Separately verify presence of both metrics, expected group counts, and API annotations.

### 6.4. Relative Comparison and Small Denominators

When v1 traffic is ~1,000 RPS, a 0.2 RPS delta is negligible. When v1 approaches 0, relative division blows up. A bounded relative error indicator:

~~~promql
abs(
  sum by (service, environment) (
    service_cluster:http_requests:rate5m
  )
  -
  on (service, environment)
  service:http_requests:rate5m
)
/
clamp_min(service:http_requests:rate5m, 1)
~~~

Because the denominator is clamped to at least **1 RPS**, this is a **diagnostic indicator**, not a true percentage error at low traffic. When baseline traffic is genuinely <1 RPS, compare absolute differences and inspect traffic level rather than judging by percentage.

### 6.5. Cases Where Outputs Match Yet Data Is Still Wrong

If both v1 and v2 only see targets currently `up=1`, an instance dropped from service discovery makes **both metrics underreport identically** with zero diff. V1/v2 comparison verifies **migration parity**, not **full service coverage**. Inspect `up`, expected replicas, raw Counter rates, and target metadata.

## 7. Why Is a Sufficiently Long Parallel Run Needed?

### 7.1. Overlap Builds Comparison Data, Not Pre-Existing History

Example:

~~~text
09:00             10:00                   11:00
|-----------------|-----------------------|
V1: ================================...         (already running)
V2:                  ==================...         (started 10:00)
                                     ^
                            Enough observation window begins
~~~

By 11:00, V2 has roughly one hour of recorded samples if running steadily, **with no samples before 10:00**. A dashboard viewing the last 15 minutes can switch to v2; a 30-day historical panel cannot yet render fully from v2 alone without valid backfilled data.

### 7.2. Overlap Length Depends on the Consumer

| Consumer | History requirement | Approach |
| --- | --- | --- |
| 15m RPS dashboard | Minutes to hours | Switch once v2 stabilizes, has enough points, and passes parity |
| 5m anomaly traffic alert | At least several `[5m]` windows plus `for` | Run canary alert, compare firing/pending states and gaps |
| Alert using 24h baseline | **24h of actually written v2** if unbackfilled | Keep v1 or raw query until history accumulates |
| 30-day report | 30 days of v2-contract history | Dual-run long enough, keep v1 for old span, or run controlled backfill |
| 30d SLI from raw Counters | Depends on raw retention, not strictly on v2 recording | Compute directly from good/valid event counts, not averaging rate ratios |

Never set a universal rule like "one hour of overlap is enough" for every consumer. A rule working for 1 hour **does not qualify** to replace `avg_over_time(metric[7d])` or `increase(metric_counter[30d])`.

### 7.3. SLI Windows and Changing Definitions

If `good`/`bad` criteria or valid event scope change, **overlap measures the difference**, yet does not convert v1 history into v2 semantics. Explicitly decide whether SLO reports will:

- Keep the old SLI prior to cutover and formally announce the **definition change** timestamp.
- Recompute from retained raw events containing enough detail for the new definition, if infrastructure supports it.
- Start a fresh SLO period under agreed policy rather than splicing incompatible populations.

Never change the meaning of a committed reporting metric without noting the boundary and notifying stakeholders.

## 8. Gaps, Lookback, and Historical Query Strategies

### 8.1. Querying Before and After Cutover

Suppose cutover occurs at 10:00. In Grafana or HTTP `query_range`:

~~~promql
service:http_requests:rate5m

service_cluster:http_requests:rate5m
~~~

Before 10:00, V2 has no samples. After 10:00, V2 starts appearing. Querying V2 earlier than its rule creation date does not cause Prometheus to evaluate V2's `expr` retroactively — recorded metrics only contain **samples actually written**.

### 8.2. Fallback Query `or`: Handy Yet Not a Migration Plan

A query can merge two sources at matching label granularity:

~~~promql
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
or on (service, environment)
service:http_requests:rate5m
~~~

`or` keeps V2 wherever V2 has elements and falls back to V1 only when V2 **lacks** a matching element at that evaluation. It can display V1 history prior to V2 enablement.

**However, never use this fallback blindly**, because:

1. If V2 **is missing one cluster** yet still has another cluster for that service, `sum(v2)` emits a partial result; `or` picks the **under-counted** V2 sum instead of falling back to V1.
2. If V2 has a **new formula/unit**, stitching incompatible values makes graphs look continuous while actually comparing apples to oranges.
3. If V2 breaks, falling back to V1 can **mask the outage** instead of surfacing "V2 failed".
4. For alerting/SLIs, silent fallback obscures data lineage and alters firing conditions.

To **stitch history at cutover**, encode an explicit timestamp cutoff in the query or reporting layer, verify identical contracts, and **annotate the boundary**. Most operational dashboards should **plot V1 and V2 as two separate series during overlap**, then switch cleanly once ready rather than leaving `or` fallback indefinitely.

### 8.3. Do Not Call `rate()` Again on a Recorded Rate

~~~promql
# SEMANTICALLY WRONG: rate of a rate is not Counter request growth.
rate(service:http_requests:rate5m[1h])
~~~

`service:http_requests:rate5m` already has units of requests/second and is a Gauge-like recorded value, not a cumulative request Counter. `rate` over it measures **how fast RPS is changing**, while applying Counter reset logic inappropriately. Never use it to infer hourly request counts.

To compute hourly requests from source Counters, prefer:

~~~promql
sum by (service, environment) (
  increase(http_requests_total{
    job="app-http",environment="prod"
  }[1h])
)
~~~

If raw retention is too short, design storage/rollup architecture preserving **summed numerators and denominators**, rather than deriving long-term SLIs by averaging short-term rate ratios.

## 9. Testing Rules Before Reloading

### 9.1. Syntax and Loading Path Checks

In a lab folder with `promtool` and `rules.yml`:

~~~bash
promtool check rules rules.yml
~~~

This checks YAML and rules/expressions per the active `promtool` version. **It does not prove** production data exists, sufficient history is present, or every group label is populated.

For Prometheus configuration:

~~~bash
promtool check config prometheus.yml
~~~

Verify the loaded config file, that `rule_files` points to the right file, and that your real deployment copies/mounts the intended file revision. Post-reload, inspect **actual rule status** via Prometheus UI/API; a passing `promtool check` alone does not prove the instance loaded the updated file.

### 9.2. Unit Testing with `promtool`: Two-Cluster Scenario

Example `rules.yml`:

~~~yaml
groups:
  - name: demo-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service_cluster:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

Example `rule_tests.yml`:

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'http_requests_total{job="app-http",service="checkout",environment="prod",cluster="east",instance="a"}'
        values: '0+300x20'
      - series: 'http_requests_total{job="app-http",service="checkout",environment="prod",cluster="west",instance="b"}'
        values: '0+600x20'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout",environment="prod"}'
            value: 30

      - expr: 'service_cluster:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="east"}'
            value: 10
          - labels: 'service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="west"}'
            value: 20
~~~

`0+300x20` represents a Counter rising 300 every 30 seconds, equal to 10 requests/second; `0+600x20` equals 20 RPS. At the 10-minute mark, expected V1 = **30 RPS**, V2 = **10 and 20 RPS**, assuming steady inputs and rules evaluated as modeled.

Run:

~~~bash
promtool test rules rule_tests.yml
~~~

This is an **illustrative fixture for learners to test**, not output from commands executed in the module workspace. In practice, use `promtool` matching your Prometheus version and adapt to real syntax/rule groups. Add tests for Counter resets, targets missing `cluster`, insufficient samples, and duplicate labels.

### 9.3. Test Output Semantics, Not Just Syntax

A unit/regression checklist should cover:

- Accurate output names and exact labels promised in the contract.
- V1 equals aggregated V2 at matching scope when population is unchanged.
- Per-instance Counter resets do not spike because `rate()` precedes `sum()`.
- When sources lack samples, rules do not fabricate fake zeros.
- No two series share the same metric name **and same label set** from one evaluation.
- Multiple services, missing `cluster` labels, empty label values, and lost sources.
- Availability is never recomputed via `avg()` of per-cluster ratios under unequal traffic.

**In STEP 4, these are practice instructions for learners.** Content QA and full-module test execution occur in Prime's post-check stages; never infer a lesson was executed merely from YAML examples.

## 10. Docker Compose Lab: Observing V1 History and the V2 Gap

Lab goal: start Prometheus with **V1 already running**, add **V2 later**, reload, observe V2 writing samples only from its first evaluation onward, compare the two `cluster` V2 series against V1, and test rollback. The lab emits **synthetic Counters**, without serving real business HTTP traffic.

Create four files `app.py`, `prometheus.yml`, `rules.yml`, and `compose.yaml` **in a separate practice directory**. Commands/configs below are illustrative for learners and are not run while authoring this lesson.

### 10.1. `app.py` — Two Sources with Different Traffic Volumes

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.environ.get("PROFILE", "east")

if PROFILE == "east":
    good_per_tick, bad_per_tick = 48, 2
elif PROFILE == "west":
    good_per_tick, bad_per_tick = 95, 5
else:
    raise ValueError("PROFILE must be east or west")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests emitted on each tick.",
    ["status"],
)
good = requests.labels(status="200")
bad = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
while True:
    good.inc(good_per_tick)
    bad.inc(bad_per_tick)
    time.sleep(5)
~~~

The client exports Counter `demo_http_requests` as `demo_http_requests_total`. Under ideal conditions:

| Exporter | Requests per 5s | RPS | HTTP 5xx per 5s |
| --- | ---: | ---: | ---: |
| east | 50 | 10 | 2 |
| west | 100 | 20 | 5 |
| **Total checkout** | **150** | **30** | **7** |

Synthetic error ratio is `7/150≈4.67%`. This lab uses simple RPS to demonstrate **labels and time gaps**, not a production SLO implementation.

### 10.2. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["east-app:8000"]
        labels:
          service: checkout
          environment: prod
          cluster: east

      - targets: ["west-app:8000"]
        labels:
          service: checkout
          environment: prod
          cluster: west
~~~

In the lab, `service`, `environment`, and `cluster` are target labels attached by Prometheus. The two exporters need no knowledge of these labels in Python.

### 10.3. Initial `rules.yml` — Running V1 Only

~~~yaml
groups:
  - name: demo-recordings-v1
    interval: 30s
    rules:
      - record: service:demo_http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )
~~~

V1 aggregates east and west into **one series per service**. Expected value is near 30 RPS once both exporters run steadily and `rate()` has enough samples.

### 10.4. `compose.yaml`

~~~yaml
services:
  east-app:
    image: python:3.12-slim
    environment:
      PROFILE: east
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  west-app:
    image: python:3.12-slim
    environment:
      PROFILE: west
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
      - --web.enable-lifecycle
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - east-app
      - west-app

volumes:
  prometheus-data:
~~~

**Security warning:** `--web.enable-lifecycle` enables the reload endpoint and is turned on only in this **local lab** bound to `127.0.0.1:9090`. Never expose this admin endpoint on public or uncontrolled production interfaces. Production must use approved reload/deploy pipelines, auth, network segmentation, and automation.

The lab pulls images and installs `prometheus-client` over the network at startup. Production deployments must pin versions/digests, lock dependencies, pre-build images, and apply least-privilege permissions; never copy illustrative Compose directly into production.

### 10.5. Start the Lab and Verify V1

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 east-app
docker compose logs --tail=30 west-app
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/graph
~~~

Query in Prometheus UI:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

sum by (service, environment) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)

service:demo_http_requests:rate5m
~~~

If exporters are not ready yet, targets may briefly show `DOWN` while `pip install` runs. Check logs and confirm both targets are `UP`. `rate()` requires at least two samples; v1 writes outputs only when `expr` yields results.

**Observe V1's initial point:** select a wide enough Graph range to see the first written sample, rather than mistaking an instant v1 value for proof of full pre-startup history.

### 10.6. Add V2 Without Removing V1

After watching V1 across several evaluations, edit `rules.yml` **in the lab folder** to:

~~~yaml
groups:
  - name: demo-recordings-v1
    interval: 30s
    rules:
      - record: service:demo_http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )

  - name: demo-recordings-v2
    interval: 30s
    rules:
      - record: service_cluster:demo_http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )
~~~

Check and reload:

~~~bash
docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml

curl --request POST http://127.0.0.1:9090/-/reload
~~~

`/-/reload` works here **because the lab enabled `--web.enable-lifecycle`**. When working in other environments, do not assume it is enabled or accessible. Post-reload, inspect `/rules` or `/api/v1/rules` and logs to confirm V2 loaded, rather than relying only on `curl`'s status.

### 10.7. Prove V2 Has No Prehistory

Run both queries in Graph over the same time window:

~~~promql
service:demo_http_requests:rate5m

service_cluster:demo_http_requests:rate5m
~~~

Expected:

- V1 has samples from **before V2 was added**.
- V2 only has samples **after V2's first successful evaluation**.
- V2 has two series `cluster=east` and `cluster=west`, near **10 RPS** and **20 RPS**.
- V1 has one series `service=checkout,environment=prod`, near **30 RPS**.

If V2 fails to appear, verify `rules.yml` is mounted and reloaded, rule group health, Counter sources, labels, and sample counts for `rate()`.

Compare:

~~~promql
# V2 summed across all clusters.
sum by (service, environment) (
  service_cluster:demo_http_requests:rate5m
)

# Discrepancy against V1.
abs(
  sum by (service, environment) (
    service_cluster:demo_http_requests:rate5m
  )
  -
  on (service, environment)
  service:demo_http_requests:rate5m
)
~~~

During steady synthetic traffic, discrepancy is usually tiny. Because the two rule groups evaluate at offset timestamps or exporter ticks/scrapes are unaligned, do not require the difference to equal exact 0 to every decimal place.

### 10.8. Check Historical Coverage with `count_over_time`

~~~promql
count_over_time(service:demo_http_requests:rate5m[1h])

count_over_time(service_cluster:demo_http_requests:rate5m[1h])
~~~

If V1 ran longer while V2 ran briefly, V1's sample count in one hour is **larger** than V2's. Do not imagine querying `[1h]` gives V2 a full hour of data.

Check latest write age:

~~~promql
time() - timestamp(service:demo_http_requests:rate5m)

time() - timestamp(service_cluster:demo_http_requests:rate5m)
~~~

`time() - timestamp(...)` reports sample age **when the instant selector matches**; if the series is completely absent, the expression is also absent rather than returning "infinity". Diagnose missing groups separately via rules health and expected inventory.

### 10.9. Disable V1 to Observe Consumer Disruption

Strictly **in the lab**, remove the V1 rule from `rules.yml`, keep V2, validate, and reload. Querying V1 over past time ranges still returns **already stored** samples, yet V1 writes no new samples. Instant queries at current time eventually see V1 turn stale/absent depending on timing and staleness handling.

**Never shut off V1 like this in production before consumer inventory, canarying, history checks, and rollback criteria are met.** The lab demonstrates the failure mode, not a recommended cutover shortcut.

To restore, add V1 back to `rules.yml` and reload. Note: restoring only makes V1 **resume writing from new evaluations onward**; it **does not fill in** ticks V1 missed while disabled.

### 10.10. Clean Up the Lab

~~~bash
docker compose down
~~~

`docker compose down` does not delete the named volume `prometheus-data` by default. Restarting may show data retained from the prior lab session. Remove the volume only after confirming it is disposable lab data.

## 11. Phased Rollout: From Proposal to Cutover

### 11.1. Phase A — Inventory, Data Contract, and Change Plan

Inputs:

1. V1 metric name, `expr`, source, labels, unit, evaluation interval, and retention.
2. Consumer list (dashboards, alerts, recording dependencies, API clients, SLO reports).
3. V2 contract and motivation (adding `cluster`, fixing event population, performance, or histogram migration).
4. Required historical window per consumer (`[5m]`, `[1h]`, `[7d]`, or `[30d]`).
5. Parity criteria, acceptable error tolerances, expected target groups, security needs, and TSDB budget.

**Gate to Phase B:** owners agree on v1 vs. v2 differences and know exactly which consumers cannot cut over immediately due to missing history.

### 11.2. Phase B — Static Validation and Simulated Testing

- `promtool check config` and `promtool check rules`.
- `promtool test rules` covering Counter resets, multiple clusters, no data, and duplicate/missing labels.
- Compare output label set against contract; warn if V2 accidentally retains `instance`, raw `uri`, or dynamic labels.
- Review query cost: does the new group create more output series, or trigger longer range queries on dashboards?

**Gate to Phase C:** syntax/test fixtures PASS with zero unapproved semantic changes. This is not production parity yet.

### 11.3. Phase C — Dual-Run in Production

- Leave V1 intact.
- Add V2 **concurrently** under a distinct metric name without overwriting V1.
- Verify V2 writes samples across all expected `service/environment/cluster` values.
- Compare V1 against V2 aggregated to matching scope across varied timestamps/traffic patterns.
- Monitor rule evaluation health and source `up`/discovery.
- Watch TSDB head series, query duration, and resource growth from running doubled rules.

**Gate to Phase D:** sufficient overlap for specific canary consumers, parity achieved without missing cohorts/labels, and resource load acceptable.

### 11.4. Phase D — Canary Consumers

Pick an internal dashboard or **non-paging** alert as canary:

- Co-locate V1 and V2 panels, clearly noting units/labels and rollout timestamps.
- Canary downstream recording rules consume V2 and compare against V1 at the same scope.
- Canary alerts track `firing/pending` transitions without sending duplicate pages to on-call.
- SLI/error-budget queries compare numerators/denominators, not just overall percentages.

**Gate to Phase E:** canary dashboards/alerts have continuous data across needed windows and generate zero false/missed alerts from the metric swap.

### 11.5. Phase E — Controlled Cutover

Migrate consumers in priority tiers:

1. Short-window diagnostic dashboards (last few minutes).
2. Downstream recording rules not needing long prehistory.
3. Short-term operational dashboards.
4. Alerting rules requiring full historical windows and respecting `for` effects.
5. Long-term SLO/reporting or special baselines, only after history requirements are satisfied.

For every consumer, record **cutover time**, query version, owner, and verification status. Never flip all dashboards, alerts, and reports simultaneously if doing so risks blinding observability.

### 11.6. Phase F — Stabilization and Deprecation

Post-cutover, keep V1 alive during an appropriate rollback buffer. Retire V1 only when:

- Remaining V1 consumers reach zero or have an approved migration schedule.
- All dashboards, alerts, and SLOs requiring history have a solution.
- V2 proves accurate, complete, stable, and within resource budgets.
- An accountable owner approves deprecation and updates docs/runbooks.

**Deleting the V1 rule does not remove V1 series from TSDB**; stored samples age out with retention. Never edit a live TSDB manually to "purge old history".

## 12. Planning for Historical Gaps and Backfill

### 12.1. Pick a Strategy Matching Actual Needs

| Need | Strategy | Pros/Cons |
| --- | --- | --- |
| Short-term panels only | Wait until V2 accumulates enough points then cut over | Simple, no backfill needed |
| Multi-month graph where raw remains | Use raw expression before cutover, V2 after; annotate both sources | Avoids writing backward; raw queries can use more CPU |
| 7-day baseline alert | Keep V1 or raw query until V2 reaches 7 days of data | Preserves continuity; needs long overlap |
| SLO report whose definition changed | Start a new period with annotation, or recompute accurately from raw events if available | Avoids splicing incompatible series |
| V2 strictly requires same-schema prehistory | Run a **supported, separately tested** backfill project | Risks duplicate series, timing issues, TSDB/storage impact |
| Raw history already expired | Explicitly show the gap and start date of new data | Cannot "accurately reconstruct" unstored information |

### 12.2. Backfill Is Not Just a Reload

A true backfill **evaluates rule results at historical timestamps** and writes them as samples so queries reach timestamps before rule activation. Prometheus **does not do this automatically** on rule reloads.

If your organization must backfill, the plan must specify:

- **Data source:** do raw Counters/histograms still fall within retention with good quality?
- **Timestamps:** exact start/end bounds and whether cadence/step matches future rule runs.
- **Definition:** metric name, labels, unit, window, and historical rule semantics match V2.
- **Target store:** local TSDB vs. long-term storage; is the block-creation/import or remote-write mechanism **vendor-supported**?
- **Deduplication:** avoid writing identical metric/labels/timestamps twice, overwriting live TSDB, or overlapping live V2 runs.
- **Data safety:** test on an isolated copy, back up, verify blocks/queries, prepare rollback, obtain owner sign-off.
- **Resource bounds:** series count, cardinality, block sizes, historical query duration, and I/O.

This lesson **omits commands that directly mutate live TSDB directories**, as backfill mechanisms vary by Prometheus/backend version and easily corrupt data if misused. Consult official docs for your exact version and test on non-critical data before performing any historical write operation.

### 12.3. Raw Historical Expressions Differ from Recorded Metrics

Suppose V2 is defined as:

~~~promql
sum by (service, environment, cluster) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Using this expression in **`query_range`** for timestamps last month lets Prometheus **compute directly from last month's raw Counters** if raw samples remain in storage with proper labels. By contrast, selector:

~~~promql
service_cluster:http_requests:rate5m
~~~

reads only **written recorded samples**, so it still lacks prehistory. Both share current-time meaning yet differ in **compute timing and cost**. Never confuse "able to query historical raw data" with "V2 has been backfilled".

## 13. Changing Dependent Alerting and Recording Rules

### 13.1. Alerts Can Go Silent Instead of Erroring

Alert example:

~~~yaml
groups:
  - name: service-traffic-alerts
    rules:
      - alert: CheckoutNoTraffic
        expr: |
          service:http_requests:rate5m{service="checkout"} < 0.1
        for: 10m
        labels:
          severity: warning
~~~

If the V1 metric is retired, the selector in `expr` returns an **empty vector**. The alert emits no firing elements and **does not raise a "rule source missing" error**. That is a major hazard when retiring old metrics before updating alerts.

Do not patch with `or vector(0)` across services: it creates an unlabeled sample equating blind spots with zero traffic. Maintain dedicated **data-presence** and expected-inventory alerts:

~~~promql
# Detects only total absence of the metric/query,
# not loss of one among many services.
absent(service:http_requests:rate5m)

# Raw scrape health of managed targets.
up{job="app-http"} == 0
~~~

`absent()` only detects complete absence of the matched vector; detecting **a missing individual service** or cluster requires comparing against managed inventory/metadata entities, not merely counting total remaining series.

### 13.2. Avoid Running Two Production Alerts Sending Duplicate Pages

Running V1 and V2 alerts simultaneously can fire twice for the same incident, paging twice. Safe canary pattern:

- Write V2 to its own metric and compare on a dashboard.
- Route canary alerts to a test receiver or `no-notify` where permitted.
- Compare `pending`, `firing`, label sets, and firing latency over the same period.
- Switch production alerts only once V2 has required history and keeps all routing labels intact.
- Keep rollback clean and avoid double-paging a single incident.

If `service`/`team` labels change in V2, Alertmanager routing or Grafana contact points may misroute silently. Test **output alert labels**, not just PromQL values.

### 13.3. Dependent Ratio Rules and Long Windows

Suppose V2 provides `requests/s` by cluster while a ratio needs total error requests/s:

~~~promql
sum by (service, environment) (
  service_cluster:http_5xx:rate5m
)
/
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
~~~

This example **assumes** `service_cluster:http_5xx:rate5m` was also separately created from the raw HTTP 5xx Counter. Never reference a nonexistent metric or assume an empty vector equals 0 errors.

During SLI migrations, migrate **both numerator and denominator together** onto the new contract, verifying `good/valid/bad` logic and cohort coverage. Never swap only the denominator while keeping an old-population numerator.

## 14. Health Metrics and Signals to Watch During Rule Changes

### 14.1. Technical Signals

Prometheus exposes rule-evaluator self-monitoring metrics, such as these names on supported versions:

~~~promql
# Any new evaluation failures?
rate(prometheus_rule_evaluation_failures_total[5m])

# Any missed iterations from slow groups/heavy load?
rate(prometheus_rule_group_iterations_missed_total[5m])

# How many seconds did the group evaluation take?
prometheus_rule_group_last_duration_seconds

# Configured rule group interval, if exposed in this version.
prometheus_rule_group_interval_seconds
~~~

**Check exact metric names and labels in your running Prometheus**, as telemetry details vary across versions. Inspect `/rules` and `/api/v1/rules` for groups, rule health, last evaluation, and evaluation duration.

If a group's duration regularly nears or exceeds its interval, the system risks **missing evaluations**, creating gaps in recorded samples. Optimize PromQL, cut cardinality, reduce duplicate consumers, or adjust group interval per requirements; never just alter dashboard steps.

### 14.2. Monitoring Output Completeness

Helpful queries:

~~~promql
# Active V1 series per service.
count by (service, environment) (
  service:http_requests:rate5m
)

# Active V2 series split by service.
count by (service, environment) (
  service_cluster:http_requests:rate5m
)

# V2 summed back to V1 scope.
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)

# How many V2 samples were recorded in the window?
count_over_time(service_cluster:http_requests:rate5m[1h])
~~~

**V2 series count need not equal target count**, because the rule aggregates by cluster across multiple instances per cluster. If two clusters are expected yet only one V2 series appears, inspect target labels, `up`, raw Counters, and group evaluations.

### 14.3. Keep Monitoring-System SLIs Separate from Service SLIs

Never count rule evaluation failures inside checkout's request-based availability SLI. A rule failure means **measurement reliability degraded**, not that checkout failed user requests. Still, when SLIs go unmeasured, track it as a **monitoring coverage incident** and resolve it promptly.

## 15. Performance Limits, Cardinality, and Dual-Run Cost

### 15.1. Where Does V2 Increase Series Count?

Suppose v1 has:

~~~text
100 services × 2 environments = 200 recorded series
~~~

V2 keeps `cluster`, and each service/environment spans 4 clusters:

~~~text
100 × 2 × 4 = 800 recorded series
~~~

During overlap, these two recording metrics alone hold roughly **200 + 800 = 1,000 series** if all combinations appear. Evaluated every 30s, maximum output rate is roughly:

\[
1,000 \times \frac{60}{30}
=2,000\ \text{recorded samples/minute}.
\]

That covers only **outputs**. Each evaluation also scans **raw time series**; two groups can read overlapping raw data, raising CPU and TSDB query pressure. With hundreds of thousands of raw series, compute cost can outweigh output storage.

### 15.2. Label Edits Can Inflate Output

Accidentally retaining `instance`, `route`, `status`, `pod_uid`, or raw URLs in `sum by(...)` explodes recorded series. Avoid `without(instance)` when uncontrolled labels exist; `sum by(service,environment,cluster)` makes the output contract explicit and stable.

Putting `customer_id`, email, tokens, request IDs, or session IDs into recorded labels causes both cardinality bloat and exposure of sensitive data in TSDB/query APIs/dashboards.

### 15.3. Practical Effects of Changing Group Interval

- `interval=15s` with 60s scrape: writes repeated values from unchanged raw data between scrapes, wasting compute/storage.
- `interval=5m` with fast-alerting consumers: sparse outputs and delayed alerts.
- Interval too long relative to lookback/refresh: instant queries or charts can show gaps.
- Query duration > interval: triggers missed iterations; monitor rule group health.

Choose `interval` from desired freshness, scrape cadence, rule/series volume, alert needs, and resource budgets. Avoid changing group intervals simultaneously with metric semantics before testing.

## 16. Rollback: Returning to Old Rules Without "Self-Healing History"

### 16.1. Rollback Triggers

Roll back when:

- V2 misses services/clusters or shows discrepancies exceeding tolerance across multiple evaluations.
- Rule evaluation failures/missed iterations climb or Prometheus breaches query/TSDB budgets.
- V2 alerts/Grafana lack data while V1 and raw metrics remain normal.
- V2 label changes break Alertmanager routing.
- V2 data fails to cover historical windows required by consumers.

### 16.2. Standard Rollback Playbook

1. **Keep V1 alive during overlap**: point dashboards/alerts back to V1 using saved configs.
2. Silence canary V2 paging if needed while preserving logs and metrics for investigation.
3. Fix V2 or disable V2 once confirming no critical consumer depends on it.
4. Reload config via controlled admin workflow; verify `/rules` and sample outputs.
5. Note the affected window and completeness status in the incident report.
6. If V1 was already disabled, re-enable V1; accept that **the period it did not evaluate will not populate retroactively**.
7. Verify at least one dashboard, one dependent alert, and raw sources, not merely HTTP reload success.

### 16.3. Rollback Does Not Mean Deleting V2 Data

Series already written by V2 remain in TSDB until retention expires. When rolling consumers back to V1, do not try to manually delete V2 samples to "clean up". V2 samples are valuable postmortem evidence for root-cause analysis.

**Do not turn a rollback into a bigger data-mutation risk than the original outage.** Prioritize restoring consumers and rule-evaluator health, then let retention handle storage normally.

## 17. Runbook When Recording Rules Lose Data After Changes

| Symptom | Primary hypothesis | Inspection / remediation |
| --- | --- | --- |
| V2 has data only starting today | New rule only started writing today | Expected; no automatic prehistory; keep V1 history or evaluate backfill |
| V2 has zero samples | Rule not loaded, empty `expr`, query error | `/rules`, `/api/v1/rules`, eval failures, raw expression |
| V1 lost new data post-cutover | V1 rule disabled/renamed | Restore V1 if consumers remain; check staleness |
| V1 and V2 coexist yet show large diff | Differing filters, label schemas, timestamps, sources, or resets | Compare raw queries at exact timestamp, contract, and cohorts |
| V2 has fewer series than expected clusters | Some targets lack `cluster`, dropped, or discovery broken | Check `up`, target labels, V2 and raw counts |
| V2 has series missing `cluster` | Targets lack `cluster` label | Fix metadata before trusting aggregation |
| Rule queries fast yet 30d panel is mostly empty | Recorded V2 is too young | Use raw history, extend overlap, or run controlled backfill |
| Rule evaluations fail repeatedly | Invalid expression, metric types, source/memory issues | Rule health, errors, PromQL API warnings, logs |
| Rule has missed iterations | High load/`expr` slow compared to E | Check duration, interval, cardinality, optimize query |
| Ratio alert stops firing despite service errors | Recorded input is absent, not 0 | Separate alert queries, `up`, expected inventory, empty vector |
| Ratio query suddenly 100× larger | Unit shifted fraction → percent, or rate/s → rate/min | Check contract and Grafana units |
| V2 drifts after rolling out one cluster | Changed source set or mixed histogram/bucket schemas | Target metadata, raw inputs, API annotations |
| Graph "jumps" at cutover | Kept same name while changing formula/labels | Mark semantic boundary and evaluate versioned naming |
| Query shows stale samples as fresh | Lookback and staleness misunderstood | Check timestamps, `time()-timestamp(...)`, markers |
| 30d report averages 5m ratios | Lost request-volume weighting across windows | Use raw numerator/denominator or valid count rollups |
| Reload returns success yet rule mismatches | Wrong mounted path, config version, or unverified load | Diff `/rules` against deployed file/version and logs |
| Head series climbs sharply | V2 retains extra high-cardinality labels | Inspect group-by, ingestion rate, head series; roll back if over budget |

### 17.1. Eight-Step Investigation Procedure

1. **Identify the change event:** v1/v2 metrics, deploy/reload time, edits to name/labels/expr/interval, and owner.
2. **Inspect runtime rules:** `/rules`, last evaluation, health, evaluation errors, loaded config revision.
3. **Inspect raw inputs:** do Counters/histograms have samples, and are `up` and discovery/relabeling healthy?
4. **Run `expr` directly:** if raw expression returns data while recorded series do not, focus on rule loading/evaluation; if raw expression is empty, fix inputs first.
5. **Check time range:** output metric start time, required history depth, raw/recorded retention, gaps from missed evaluations.
6. **Compare contracts:** metric name, labels, units, group-by, sources, reset handling; do v1/v2 cover the same population?
7. **Check downstream:** dashboards/alerts/API queries, vector matching, no-data handling, long windows, and Alertmanager routing.
8. **Decide action:** continue dual-run, scale back rollout, roll back consumers, or initiate an approved backfill workflow.

## 18. Self-Check Questions and Exercises

1. When does recording rule `record: service:http_requests:rate5m` write new samples?
2. Why does enabling a rule at 10:00 create no output metric for 09:00 even though raw Counters existed since 09:00?
3. Distinguish scrape interval from rule group evaluation interval.
4. If `interval=30s`, why doesn't `rate(counter[5m])` write 5 minutes of retroactive history?
5. What happens when renaming a metric while keeping `expr` identical?
6. Changing `sum by(service)` to `sum by(service,cluster)` while keeping `record` identical affects series identity how?
7. What risk arises from changing the formula while keeping output name/labels unchanged on historical graphs?
8. Why can `avg_over_time(new_recording_metric[7d])` return a number after V2 has run for only one hour?
9. Where do you look to distinguish an unloaded rule from a loaded rule returning empty evaluations?
10. Distinguish missing prehistory, missed evaluation, absent input, and label mismatch.
11. Why does an instant vector selector's lookback delta not mean data was backfilled?
12. Given V1 RPS by service and V2 by service+cluster, write the query rolling V2 up to V1 scope.
13. Write the expression computing absolute difference between V1 and rolled-up V2.
14. Why can comparing two rule groups with offset evaluation timestamps show minor discrepancies?
15. Why does V1=V2 at service level not guarantee every target is being scraped?
16. In the lab, why is V1 near 30 RPS and the two V2 series near 10 and 20 RPS?
17. When V2 has run for 10 minutes, does `count_over_time(v2[1h])` produce a full hour of samples?
18. Why can `v2 or v1` hide an outage where one cluster goes missing in V2?
19. Why is `rate(recorded_rate[1h])` not the request increase over one hour?
20. What will an alert `old_metric < 0.1` do when `old_metric` is completely absent?
21. Which consumers besides Grafana belong in the migration inventory?
22. When is one hour of parallel run still insufficient for switching a 7-day baseline alert?
23. What can `promtool check rules` validate, and what can it **not** validate?
24. How can `promtool test rules` test Counter resets and output labels?
25. Should a migration changing SLI definition from 5xx-only to 4xx+5xx splice onto the same metric name without annotation? Why or why not?
26. Name three safeguards ensuring rollback does not drop additional consumer signals.
27. Why does deleting the V1 rule not immediately delete V1 samples already written in TSDB?
28. Must every V2 recording metric be backfilled? What are the alternatives?
29. V1 has 200 output series and V2 has 800 output series, both writing every 30s. Roughly how many recorded samples/minute does dual-run produce?
30. Draft a six-phase V1→V2 cutover plan with stop gates and rollback criteria.

**Guided answers:**

- (1) At each successful rule evaluation where `expr` produces results. (2) Rules do not automatically backfill. (3) Scrape creates raw samples; evaluation creates recorded samples.
- (4) `[5m]` is the input history for one evaluation, not a retroactive output schedule. (5) New series/metric has no prehistory.
- (6) Series identity changes due to differing labels. (7) Same identity yet hidden semantic boundary. (8) Function averages available samples, without requiring full seven days.
- (9) Rules UI/API, health, logs, raw `expr`. (10) Inspect time range, last evaluation, raw sources, labels/filters.
- (11) Lookback only picks existing samples; staleness can also stop selection. (12) `sum by(service,environment)(service_cluster:http_requests:rate5m)`.
- (13) `abs(sum by(service,environment)(v2) - on(service,environment) v1)` with actual metric names. (14) Counter rates evolve over time.
- (15) Both can omit the same missing target. (16) East 50/5=10, west 100/5=20, sum 30. (17) No.
- (18) Partial V2 still emits elements, which `or` prefers. (19) Rate is already RPS; rating again measures rate of change of RPS.
- (20) Does not fire because there are no elements to compare. (21) Alerting rules, downstream recordings, APIs, SLO reports, autoscaling, and docs.
- (22) V2 lacks seven days of samples, unless validly backfilled or query source adjusted. (23) Valid syntax and rules, not production data/coverage.
- (24) Synthetic `input_series` and expected output samples/labels, adding a reset fixture. (25) No, changes event population/contract.
- (26) Keep V1 running, snapshot old consumer configs, canary, and run before/after checks. (27) Old series persist per TSDB retention.
- (28) No; wait for V2 data accumulation, query raw history, keep V1, or mark SLO boundaries. (29) `(200+800)×2=2,000` theoretical samples/minute.
- (30) Inventory/contract → syntax/unit tests → dual-run → canary → tiered cutover → stabilization/deprecation, with acceptance and rollback gates.

## 19. Practical Rollout Checklist

### 19.1. Before Changing a Rule

- [ ] Documented clear motivation: rename, performance, added labels, semantic fix, or source change.
- [ ] Saved prior `record`/`expr`, labels, group interval, and baseline query results.
- [ ] Identified all consumers: dashboards, alerts, recording dependencies, APIs, reports, and SLOs.
- [ ] Recorded **minimum historical window** and cutover criteria for each consumer.
- [ ] Separated V2 from V1 when changing contracts; never overwrite semantic history silently.
- [ ] Audited `service/environment/cluster` metadata across all targets to prevent missing cohorts.
- [ ] Budgeted cardinality and rule evaluation CPU/TSDB load during dual-run.
- [ ] Checked whether raw/recorded retention satisfies long-term reporting needs.

### 19.2. During Dual-Run / Canary

- [ ] `promtool check rules` and unit tests via `promtool test rules` run on the matching version.
- [ ] Confirmed file actually loaded via Prometheus `/rules`/API, not merely reload exit status.
- [ ] V1 keeps writing new samples, V2 starts writing new samples, zero name/label collisions.
- [ ] Compared V1 vs. V2 aggregated to matching scope across multiple times and traffic profiles.
- [ ] Separately verified per-service/cluster coverage and `up`/expected inventory.
- [ ] Rule group evaluation failures, missed iterations, and durations within bounds.
- [ ] Canary dashboards and alerts emit zero duplicate pages to on-call.
- [ ] Avoided arbitrary `or` fallbacks masking partial V2 data.
- [ ] Checked evaluation windows so long-term consumers do not silently lack history.

### 19.3. During Cutover / Rollback

- [ ] Tiered migration schedule, owners, timestamps, and rollback configs prepared per consumer.
- [ ] No long-window alerts/SLIs switched before V2 holds enough history or an alternative is active.
- [ ] Alerting labels/routing/`for` tested; empty vectors never treated as "healthy".
- [ ] Data-presence alerts and independent source checks in place.
- [ ] Dashboards annotate rule/formula cutover points wherever semantics shifted.
- [ ] V1 kept running until all V1 consumers truly finish migrating and rollback window closes.
- [ ] If backfill is required, separate design, isolated storage testing, duplicate prevention, and sign-off completed.
- [ ] Post-rollback, never delete TSDB blocks directly; verify old consumers recovered.
- [ ] Updated runbooks, migration notes, SLO definitions, and deprecation dates.

## 20. Reference Sources and Conclusion

Official sources to verify syntax and behavior for your running Prometheus version:

- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — declaring `record`, `expr`, `labels`, and rule groups.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `rule_files`, `evaluation_interval`, and config loading.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` and test fixtures.
- [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `check rules`, `test rules`, and valid CLI usage.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, staleness, and metric identity.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time`, and reset semantics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregations, `or`, and vector matching.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/rules`, `query_range`, errors/warnings.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB, retention, and historical data management.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboards, query steps, and Query Inspector.

**Conclusion:** When changing recording rules, separate **available raw metric history** from **samples written by a recording rule**. Adding, renaming, or reloading a rule **does not automatically backfill the past**; stopping a rule does not fill missed points either. Changing metric names, labels, or semantics is a **data contract change** affecting dashboards, alerts, and dependent rules. The reliable path is **keep V1, create V2 independently, dual-run, compare at matching scope, canary test, migrate consumers per history needs, and only then retire V1**, backed by a clear rollback path. If backfill is mandatory, treat it as a dedicated data project protecting TSDB safety, not a side effect of reloading config.
