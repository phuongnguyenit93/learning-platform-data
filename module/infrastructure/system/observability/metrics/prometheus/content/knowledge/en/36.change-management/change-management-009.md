# Post-Deployment Verification with Canonical Queries, Test Targets, and Operational Records

## Lesson Objectives and Change Scope

In the **Change Management** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, the critical task after deployment is not merely proving Prometheus starts cleanly. A change can pass YAML linting and still drop targets through relabeling, alter series labels, create duplicate time series, leave recording rules empty, break Grafana charts, or lag Remote Write. You therefore need a **repeatable verification workflow** built on **canonical PromQL queries**, **test targets with predictable output**, and **operational records capturing complete evidence** to decide whether to proceed or roll back.

This lesson enables learners to:

1. Define the scope, hypothesis, risks, and acceptance criteria of a Prometheus change.
2. Distinguish **pre-deployment checks**, **loaded config verification**, **target scraping**, **stored series**, **working queries/rules**, and **monitoring service SLO compliance**.
3. Build a set of **canonical queries** with labels, units, time windows, controls, expected results, and No-Data conditions.
4. Design a **canary/test target** free of sensitive data and high cardinality.
5. Compare pre- and post-deployment results using identical time ranges, datasources, label identities, and valid traffic baselines.
6. Verify relabeling, service discovery, scrape metrics, limits, recording/alerting rules, TSDB, and the Remote Write path.
7. Query Prometheus lifecycle, readiness, config, and rules endpoints appropriately without confusing HTTP 200 for data quality.
8. Distinguish a target being `UP`, a brand-new Counter lacking enough samples for `rate`, and genuine data loss.
9. Produce an operational change record containing versions, commits/hashes, timestamps, approvers, queries executed, results, impact, decision, and rollback details.
10. Structure Go/No-Go gates with `PASS`, `FAIL`, and `INSUFFICIENT_DATA` states plus safeguards that never mask error signals.
11. Practice staging/canary verification using PromQL, HTTP APIs, `promtool`, rule fixtures, Grafana, and simulated failure modes.
12. Apply runbooks, checklists, and exercises to govern changes safely across large or HA Prometheus deployments.

**Context:** The `OBSERVABILITY_METRICS_PROMETHEUS` course covers scraping, service discovery, relabeling, time-series labels, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. Guidance focuses mainly on **Prometheus Server mode**; Prometheus Agent runs no local query or recording-rule engine, so queries must be verified against the **receiving backend**. When using Thanos, Mimir, Cortex, VictoriaMetrics, or another query frontend, clarify where queries actually execute and how HA deduplication and downsampling behave.

All service names, hostnames, addresses, thresholds, and application metrics in examples are **illustrative**. Expected `PASS` outcomes here represent **reference targets for learners to verify**, not live test runs from a real cluster. Never expose admin endpoints publicly, generate abusive traffic, or alter production outside approved workflows.

## 1. Why a "Green Deployment" Can Still Be a Monitoring Outage

### 1.1. One Change Typically Touches Multiple Layers

A single pull request can alter:
- `prometheus.yml`, `scrape_configs`, `job_name`, scrape intervals, and timeouts.
- `kubernetes_sd_configs`, `file_sd_configs`, `http_sd_configs`, and service discovery.
- `relabel_configs` (deciding which targets get scraped and their target labels) or `metric_relabel_configs` (filtering/modifying **samples prior to TSDB ingestion**).
- `external_labels`, HA replica labels, and Remote Write configs/queues.
- Rule files containing PromQL recording and alerting expressions.
- Grafana datasources, dashboard variables/queries, and alert routing.
- Exporters/app instrumentation, label sets, metric types, and histogram buckets.
- Resources/capacity, TSDB retention, WAL compression, and remote storage.

These layers do not share a single success predicate. For instance, `/-/ready` may return HTTP 200 while a misconfigured `keep` rule wipes out every target in a job; or targets stay `UP` while metric relabeling drops the Counter a dashboard needs.

### 1.2. Evidence Chain Map

```mermaid
flowchart TD
    G["PR/commit/config + plan"] --> V["Static validation / promtool"]
    V --> D["Deploy canary / reload"]
    D --> A["Effective config/flags/rule state"]
    A --> SD["Service discovery + target identity"]
    SD --> S["Scrape success + samples"]
    S --> TS["TSDB series freshness + cardinality"]
    TS --> Q["Canonical PromQL results"]
    Q --> R["Recording/alerting rules + Alertmanager"]
    R --> DB["Grafana + remote backend"]
    DB --> E["Evidence ledger + GO / ROLLBACK"]
    S --> E
    A --> E
```

**Rule:** "Config valid," "ready," "up," "query succeeded," "rules healthy," and "user dashboard accurate" are **distinct checks**—never let a single `PASS` column stand in for all of them.

### 1.3. Common False Positives

| Green Signal | Why It Is Insufficient | Additional Evidence Required |
| --- | --- | --- |
| Pod Running | Process may not be ready or may run old config | `/-/ready`, loaded config/version |
| `/-/healthy` HTTP 200 | Health endpoint reports process liveness, **not full scrape/query semantics** | Readiness, targets, query probes |
| `/-/ready` HTTP 200 | Server can serve HTTP queries, not proof a new job is scraped | `/api/v1/targets` + `up` + test series |
| `promtool check config` pass | Valid YAML guarantees neither discovered targets, network auth, metric relabel, nor remote write | Live targets, results, and counters |
| `up=1` on canary | Scrape succeeded, yet critical samples may be dropped | Query canary metrics + sample counts |
| Query `up` returns series | Does not prove recording rules and Grafana metrics are healthy | Rule, API, and Grafana checks |
| `rate(...[1m])` returns No Data | A new Counter may hold only one sample so far | `count_over_time` / scrape interval |
| Recording rule query has data | Could return stale samples still inside lookback | `timestamp` freshness and rule health |
| Remote Write configured | Queue may lag or hit an unreachable/wrong endpoint | Pending/failed/lag metrics + downstream query |
| Alertmanager API reachable | Routing, inhibition, or notification templates may be wrong | Controlled end-to-end test alert |

### 1.4. Failure Conditions Must Be Forecast Up Front

Before deploying, write a **contract table**: "When modifying `relabel_configs`, `job=api` must keep all expected targets, every target must carry `cluster/service/instance`, the `http_requests_total` Counter must remain present, and recording/alerting rules must evaluate cleanly." Without pre-defined expectations, post-deploy shifts cannot be judged as acceptable or broken.

## 2. Establishing the Change Contract and Baseline Before Deployment

### 2.1. Change Contract Template

| Field | Illustrative Example |
| --- | --- |
| Change ID | `CHG-PROM-2026-1206-09` |
| Scope | Migrate `job=checkout-api` from static discovery to Kubernetes SD |
| Objective | Zero lost targets and preserve `cluster/namespace/service/instance` labels |
| Implementer / Reviewer | SRE on-call and delegated reviewer |
| Git commit / image digest | Hash of approved config and Prometheus container image |
| Failure domain | Prometheus replica A first, replica B second |
| Canary | `job=prometheus-canary`, dedicated synthetic exporter |
| Baseline window | 30 minutes prior to deploy, excluding outages or abnormal bursts |
| Observation window | Multiple scrape and evaluation intervals plus SLO buffer |
| Mandatory invariants | Config loaded, expected target inventory, zero series loss, rule health |
| Rollback triggers | Missing canary, missing targets, rule evaluation errors, surging remote queue |
| Data owner | App team for metric contract; SRE for scrape/query path |
| Evidence store | Ticket/PR/incident links, queries, timestamps, and observations |
| Rollback plan | Revert commit/version, validate, and reload/roll out via Operator |

**Never copy illustrative thresholds verbatim.** For example, `target up >= 99%` makes no sense for a single mandatory canary target; for a single canary, even one `up=0` after stabilization can be a blocker depending on SLO.

### 2.2. Classifying Change Types

| Change Class | Key Risks | Additional Canonical Queries |
| --- | --- | --- |
| Scrape/discovery | Missing/duplicate targets, timeouts | `up`, target counts, `scrape_duration_seconds` |
| Target relabel | Broken label identity, cluster misrouting | `count by(job,instance,cluster)`, API discovered labels |
| Metric relabel | Dropped/renamed metrics, cardinality shifts | Canary metric presence, `scrape_samples_post_metric_relabeling` |
| Instrumentation | Metric type/name/label shifts, resets | Raw Counter, HELP/TYPE, `rate`, `resets` |
| Recording rules | Query errors, output label bugs, slow evaluations | `/api/v1/rules`, output values, rule failures |
| Alerting rules | Missed firing, false pages, misrouting | Rule states, Alertmanager test path |
| TSDB/retention | Head series growth, storage pressure, missing history | `prometheus_tsdb_head_series`, WAL/disk metrics |
| Remote Write | Pending backlog, sample loss/lag | Remote storage counters + downstream probe |
| Grafana datasource | Wrong backend, wrong step/range, auth errors | Query Inspector + identical PromQL on both paths |
| HA/scale | Replica skew, double-counting | Per-replica checks, dedup contract, readiness |

### 2.3. Freezing Baseline Labels and Timestamps

For every test query, record:
- **Exact expression**, not just a dashboard screenshot.
- Datasource UID/URL or backend identity, plus tenant/cluster.
- UTC timestamp or window `start`/`end`/`step`.
- `job`, `cluster`, `namespace`, `service`, and `instance` selectors.
- Result type, series count, units, values, and No-Data handling.
- Prometheus version, config hash, rule version, and HA replica.
- When comparing before/after numbers across varying traffic, **corroborate** against ingress logs or a steady canary workload; never insist raw QPS stay equal regardless of organic traffic changes.

### 2.4. Baselines Must Prevent One Healthy Replica from Masking a Broken Peer

When Prometheus A and B form an HA pair:
- Inspect `up`, rule failures, and TSDB health **per replica**.
- Verify `external_labels` and backend deduplication rules.
- Never trust a cluster-wide `sum(rate(...))` alone as proof that scrapes succeeded everywhere.
- Never treat queries through a load balancer or Thanos as proof that both A and B loaded the same config version.

### 2.5. "Before/After" Is Not a Controlled Experiment If Traffic Changes

For example:
- Pre-deploy checkout traffic was 100 req/s.
- Post-deploy, a marketing campaign raises traffic to 180 req/s.
- An 80% `rate` jump does not prove a config defect.

Use a canary with **predictable output**, or compare error ratios, scrape health, and sample presence alongside external traffic logs. Baselines should lock **verifiable engineering tolerances**, not a rigid QPS number.

## 3. Verification Chain from Static Validation to the Data Path

### 3.1. Pre-Deployment Checks

```bash
prometheus --version
promtool --version
promtool check config prometheus.yml
promtool check rules rules/*.yml
```

Examples assume a local file layout. `promtool check config` requires read access to referenced paths; depending on version, `--syntax-only` validates syntax while skipping included rule files. **Never** mistake `check config --syntax-only` for rule or semantic validation.

When changing service discovery:
```bash
promtool check service-discovery prometheus.yml checkout-api
```

`service-discovery` lets you inspect discovery and relabel results for a job, though you still must verify **live deployed** networking, labels, and scraping. Match your `promtool` version to the target Prometheus binary.

### 3.2. Verifying the Config Actually Loaded

After rollout or reload, using authorized APIs:

```text
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/rules
GET /api/v1/targets
```

`/api/v1/status/config` returns the active YAML (stripped of comments); `/api/v1/status/flags` returns live CLI flags, many of which cannot change on a reload. Compare the **effective config** against the intended commit rather than trusting repository files alone.

Watch access controls: the config endpoint can reveal internal scrape targets and remote URLs. Query it strictly internally over authenticated transports, and record **redacted diffs** instead of pasting secrets into tickets.

### 3.3. Health and Readiness Are Not Synonyms

Per the official management API:
- `GET /-/healthy` returns HTTP 200 to signal process health; it **never proves** targets are healthy.
- `GET /-/ready` returns 200 when Prometheus is ready to serve traffic and queries.
- `POST /-/reload` or `PUT /-/reload` triggers a config/rules reload **only when `--web.enable-lifecycle` is enabled**; `SIGHUP` can also trigger reloads depending on deployment setup.
- `/-/quit` terminates the process and must never be used in verification.

`/-/reload` is a **state-mutating operation**, not a read-only check. Never invoke it merely to "test deployment," and never expose lifecycle endpoints publicly.

### 3.4. Confirming a Reload Applied

Combine:
1. Reload status from your deployment controller (Operator, Config Reloader, `SIGHUP` handler).
2. `prometheus_config_last_reload_successful` and `prometheus_config_last_reload_success_timestamp_seconds` if exposed by your version.
3. `/api/v1/status/config` for effective YAML.
4. `/api/v1/rules` for loaded rule expressions and health.
5. `/api/v1/targets` for post-config discovery and health.
6. Canonical PromQL queries against **newly scraped** samples.

`prometheus_config_last_reload_successful=1` **does not prove** the intended revision loaded; if reload never ran, it can still show 1 from yesterday's reload. Always cross-check reload timestamps, commit/version hashes, and effective config.

### 3.5. HTTP 200 from the Query API Does Not Mean "Series Present"

The HTTP API can return:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

This is a **successful query returning zero samples**. If an expected target or canary must exist, treat this as a **data gate FAIL**, never a PASS just because HTTP returned 200.

Conversely, `up=0` is an **active series with value 0** meaning a scrape failed; it is distinct from a **target never discovered that lacks an `up` series altogether**.

### 3.6. Wait for Observation Conditions, Not Just a Fixed Timer

After adding a target scraped every 30s:
- T0: config/reload succeeds.
- T1: target discovered, first scrape may still be pending.
- T2: `up=1` and gauge metrics emit initial samples.
- T3: Counter gathers **at least two samples** so `rate(counter[2m])` returns output.
- T4: recording/alerting rules complete at least one evaluation cycle and outputs refresh.
- T5: for Remote Write, samples transmit and appear downstream subject to queue, network, and ingest latency.

**Never write "wait 30 seconds -> PASS"** across jobs with mixed scrape/rule intervals; gate on sample counts, `lastScrape`/evaluation timestamps, and downstream visibility instead.

## 4. Canonical Query Suite: Structure, Units, and Evidence Recording

### 4.1. What Makes a Query Canonical?

A canonical query defines **purpose, scope, expression, prerequisites, expected labels/values, window, threshold, and No-Data handling**—never a bare PromQL string.

Template example:

```yaml
id: CANARY_SCRAPE_UP
owner: observability
purpose: verify canary target is scraped successfully
promql: 'up{job="prometheus-canary",instance="canary-1:9105"}'
evaluation: instant
expected_series: 1
expected_value: 1
required_labels:
  - job
  - instance
data_absent_result: FAIL
value_zero_result: FAIL
observation: after target discovery and at least one scrape
evidence:
  - utc_eval_time
  - prometheus_version
  - cluster
  - replica
  - query_response_redacted
```

This is **check specification metadata**, not native `promtool`/Prometheus syntax; store it in tickets or CI templates, never inside `prometheus.yml`.

### 4.2. Distinct Check Categories

| Category | Query / Probe | Expected | Never Infer |
| --- | --- | --- | --- |
| Availability | `up{job="prometheus-canary"}` | Exact expected targets, value 1 | Exporter exposes all app metrics |
| Sample presence | `prom_canary_build_info` | Expected labels and value | Counter already has ≥2 samples |
| Rate readiness | `count_over_time(counter[W])` | At least 2 | Zero resets or duplicates |
| Counter rate | `rate(counter[W])` | Valid units/s over window | Exact per-request live traffic |
| Relabel identity | `count by(job,instance,cluster)(up)` | Keys match contract | Zero duplicate logical sources downstream |
| Rule health | Rule failure counter / rule API | Zero failure bump post-deploy | Alertmanager actually delivered pages |
| Remote Write | Pending/failed samples | No sustained backlog growth | All downstream queries see data |
| Storage health | Head series / WAL / disk | Within budget | Zero dropped samples |
| Dashboard | Identical query/time/step on datasource | Consistent values and labels | Every Grafana user has valid RBAC |
| Security | Endpoint access probe | Sensitive config not public | Any HTTP 401 implies complete hardening |

### 4.3. Five Mistakes When Writing Canonical Queries

1. Leaving `job/cluster/instance` unconstrained so the query picks up another environment's series and falsely passes the canary.
2. Checking `sum(up) > 0`: one UP target masks ten missing targets.
3. Relying on `absent(up)` expecting it to detect individual missing targets in a multi-target job.
4. Running `rate(counter[30s])` on a 60s scrape interval and blaming a missing Counter.
5. Wrapping queries in `or vector(0)`, erasing the difference between a failed scrape, a dropped target, and zero traffic.

Below we build a **concrete canonical query suite** used throughout the rest of the workflow.

## 5. Canonical PromQL Query Catalog for Post-Deployment Checks

Adapt all selectors and thresholds to your **live label schema**. Execute them against the Prometheus/backend hosting the target under test, recording **actual results and timestamps**, not only expressions. Use Table view to compare labelsets instead of summing across the fleet immediately.

### 5.1. C01 — Confirm Target Count and Scrape State

```promql
up{job="prometheus-canary"}

count by (job) (
  up{job="prometheus-canary"}
)

sum by (job) (
  up{job="prometheus-canary"}
)
```

**Expected for a single canary target:**
- `up` returns **exactly one series**.
- `count by(job)` = **1** (series present for the job).
- `sum by(job)` = **1** (series with value 1 when all scrapes succeed).

If **`count=1` yet `sum=0`**, the target exists but scrapes fail. If **zero output returns**, the target was never discovered or went stale—that is **not** equivalent to zero.

**Note:** `sum(up)=1` can still mask a down target when 2 targets were expected. Compare against the **expected target inventory** and group by cluster/job/instance.

### 5.2. C02 — Inspect Every Target Individually, Never Just Sums

```promql
up{job="checkout-api"}

count by (job, cluster, namespace, instance) (
  up{job="checkout-api"}
)
```

**Expected:** target set and labels match the deployment contract. `up` always carries `job`/`instance`; `cluster`/`namespace` appear only if scrape/relabel configs actually inject them. Never assume `cluster` exists in local TSDB just because `external_labels` sets it for Remote Write.

If 3 instances were expected and only 2 appear, never claim "100% of targets UP" merely because those 2 equal 1.

### 5.3. C03 — Detect Expected Inventory Targets Missing an `up` Series

Assume an independent inventory metric exists:

```text
prom_expected_scrape_target{cluster="stage",job="checkout-api",instance="checkout-a:8080"} 1
prom_expected_scrape_target{cluster="stage",job="checkout-api",instance="checkout-b:8080"} 1
```

Query:

```promql
prom_expected_scrape_target
unless on (cluster, job, instance)
up{job="checkout-api"}
```

**Expected:** an **empty** vector when all expected keys have `up`, or the list of expected targets **lacking an `up` series**. Because `up=0` still emits a series, `unless` **does not catch failed scrapes**; pair it with `up == 0`. If the inventory source is not independent and disappears alongside targets, it cannot guarantee availability.

Without an inventory metric, inspect `/api/v1/targets` against an **operator-supplied manifest or service-discovery expected list**.

### 5.4. C04 — Scrape Failures and Continuity

```promql
up{job="checkout-api"} == 0

min_over_time(
  up{job="checkout-api"}[10m]
)

count_over_time(
  up{job="checkout-api"}[10m]
)
```

`up==0` surfaces targets failing scrapes **at evaluation time**. `min_over_time` returns 0 if any scrape failed within the window for present targets; `count_over_time` counts `up` samples rather than application HTTP requests. Never treat `No data` as "up=1"; check inventory whenever targets disappear from discovery.

### 5.5. C05 — Scrape Duration and Sample Counts

```promql
scrape_duration_seconds{job="prometheus-canary"}

scrape_samples_scraped{job="prometheus-canary"}

scrape_samples_post_metric_relabeling{job="prometheus-canary"}
```

Per Prometheus instrumentation:
- `scrape_duration_seconds` measures scrape time.
- `scrape_samples_scraped` counts raw samples scraped from the target.
- `scrape_samples_post_metric_relabeling` counts samples surviving `metric_relabel_configs` before ingestion.

If post-relabel count plunges while `scrape_samples_scraped` stays steady, suspect `metric_relabel_configs` dropped series. Do not rely purely on subtracting those two gauges—inspect the canary series directly.

### 5.6. C06 — Canary Gauge Must Appear with Contract Labels

```promql
prom_canary_info{
  job="prometheus-canary",
  scenario="post_deploy",
  contract="v1"
}
```

**Expected:** exactly one sample with **value 1** and contracted `job,instance,cluster` and `scenario/contract` labels. This confirms **end-to-end travel from exporter through relabeling into TSDB**. `up=1` with an empty `prom_canary_info` means scraping succeeded while the metric was dropped, renamed, or omitted by the exporter.

**Never assume `prom_canary_info` is a built-in Prometheus metric:** it exists only when your lab canary exporter actually emits it.

### 5.7. C07 — Check Sufficient Counter Samples Before Reading Rates

```promql
count_over_time(
  prom_canary_events_total{
    job="prometheus-canary"
  }[5m]
)

rate(
  prom_canary_events_total{
    job="prometheus-canary"
  }[5m]
)
```

A newly added Counter needs **at least two samples sharing the exact labelset** before `rate` yields output. With only one sample, `rate` **returns nothing**; do not fail the deploy in minute one before the observation gate expires. After multiple scrape cycles, however, fewer than 2 samples is a **data freshness / rate readiness FAIL**.

Do not assert an exact fixed rate unless the canary controls Counter tick cadence. With a synthetic tick generator, document the expected tick rate and tolerance.

### 5.8. C08 — Freshness of Gauge and Counter Samples

```promql
time() - timestamp(
  prom_canary_info{
    job="prometheus-canary"
  }
)
```

Units are **sample age in seconds** relative to evaluation time. Freshness thresholds depend on scrape interval, jitter, lookback, and target behavior. Near-zero age matches recent scrapes; No Data indicates staleness or absence. If the exporter attaches explicit timestamps, inspect `honor_timestamps` and clock skew.

### 5.9. C09 — Uniqueness of Target Identity

```promql
count by (job, instance, cluster) (
  up{job="prometheus-canary"}
)
```

If two targets share identical `job,instance,cluster` on one backend via relabel collision, duplicate or out-of-order ingestion errors, duplicated targets, or silent drops can occur. **Never** rely solely on `count by(...)=1` to rule out duplicate scrapes; two writers sharing identical labelsets can collide at ingestion before this query counts two rows. Cross-check **active targets and discovered labels** in the Targets API alongside logs.

### 5.10. C10 — Counting Series per Service/Metric for Cardinality Control

```promql
count by (job, cluster, service) (
  http_requests_total{job="checkout-api"}
)

prometheus_tsdb_head_series
```

`count` checks labelset proliferation for one metric family, whereas it **does not** capture all active series across Prometheus. `prometheus_tsdb_head_series` reflects the entire local TSDB head and shifts with unrelated workloads or compaction. Compare before/after per canary source and against cardinality budgets rather than staring at one global cluster gauge.

### 5.11. C11 — Detecting Abnormal Counter Resets

```promql
resets(
  prom_canary_events_total{
    job="prometheus-canary"
  }[15m]
)

resets(
  http_requests_total{
    job="checkout-api"
  }[15m]
)
```

A steadily ticking test Counter should not reset outside authorized restarts. In real apps, resets naturally accompany rolling restarts; correlate with `process_start_time_seconds` or Pod restart logs. Note that `resets=0` does not guarantee a process stayed alive between scrapes if counters persisted or restarts were missed.

### 5.12. C12 — Checking Normalized Traffic and Error Throughput

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api"
    }[5m]
  )
)

sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api",
      code=~"5.."
    }[5m]
  )
)
```

**Always apply `rate` to each Counter series before `sum`** so per-instance resets are handled cleanly. Run both queries on matching windows; with live uncontrolled traffic, compare against ingress logs and baselines instead of demanding unchanged QPS.

### 5.13. C13 — Error Ratio with a Valid Denominator

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

When the numerator has zero series (zero errors), the expression can return **empty**, not 0 automatically. When the denominator is 0, the ratio can yield `NaN`/`+Inf`. Test availability and minimum traffic separately, and check label contracts (`status` vs. `code`).

### 5.14. C14 — Histogram Latency After Bucket Config Changes

For classic histograms:

```promql
histogram_quantile(
  0.95,
  sum by (le, cluster, service) (
    rate(
      http_request_duration_seconds_bucket{
        job="checkout-api"
      }[5m]
    )
  )
)

sum by (cluster, service) (
  rate(
    http_request_duration_seconds_count{
      job="checkout-api"
    }[5m]
  )
)
```

Pair p95 with observation rates; never declare success from a low p95 during zero traffic. If migrating to native histograms, `_bucket` queries no longer fit—use native-compatible syntax rather than coercing empty results to 0.

### 5.15. C15 — Recording Rule Output and Expected Labels

Assuming a rule emits:

```promql
service:http_requests:rate5m{
  cluster="stage",
  service="checkout"
}
```

**Expected:** series present, labels intact, and values matching the underlying source expression. A recording rule that evaluates cleanly with an empty result **writes no series** when inputs are missing or selectors mismatch. Never rely on stale historical samples as proof a rule just ran; inspect Rule API fields (`health`, `lastEvaluation`, `evaluationTime`, `lastError`) and output freshness.

### 5.16. C16 — Rule Evaluation Failures and Missed Iterations

```promql
increase(
  prometheus_rule_evaluation_failures_total[15m]
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Metric availability and labels vary across versions and deployment scope. `increase(...[15m])` needs sufficient samples and should be checked per replica/group; never read an absent metric as `0`. A duration/interval ratio shows whether a rule group risks overrunning its evaluation cycle—**it is not CPU utilization**.

### 5.17. C17 — Reload State and Config Source

```promql
prometheus_config_last_reload_successful

prometheus_config_last_reload_success_timestamp_seconds
```

**Expected:** `success=1`, timestamp updated to the deployment's reload time, and `/api/v1/status/config` matching the target revision. If the deployment performs restarts rather than reloads, capture restart timestamps, image digests, and effective config instead of expecting a reload counter bump.

### 5.18. C18 — WAL/TSDB and Remote Write Health

```promql
prometheus_tsdb_head_series

prometheus_tsdb_head_samples_appended_total

prometheus_remote_storage_samples_pending

rate(
  prometheus_remote_storage_failed_samples_total[5m]
)
```

Metric names and labels vary by Prometheus version, protocol, Remote Write mode, and Agent vs. Server deployment. Query only metrics exposed on your running binary. A brief spike in `samples_pending` does not prove data loss; **sustained growth alongside failures, retries, lag, and missing downstream query results** signals a real fault.

### 5.19. Ticket-Ready Canonical Query Matrix

| ID | Objective | PASS Condition | FAIL Condition |
| --- | --- | --- | --- |
| C01 | Canary target UP | Exactly 1 series, value=1 | 0, missing, or unexpected multiple series |
| C02 | Target inventory | Labels match contract | Missing targets or wrong labels |
| C03 | Expected target presence | `unless` empty with healthy inventory | Expected key lacks `up` |
| C04 | Scrape failures | Zero `up==0` over observation window per SLA | Target scrape failed |
| C05 | Scrape samples | Duration/samples within budget | Timeouts or metric-relabel drops |
| C06 | Canary metric | `prom_canary_info` labels/value=1 exact | No data or wrong labels |
| C07 | Counter readiness | ≥2 samples, rate matches tick generator | Observation elapsed without samples |
| C08 | Freshness | Sample age within budget | Stale, old, or absent |
| C09 | Target identity | Stable unique labels in API | Label collision or duplicate target |
| C10 | Cardinality | Series within budget, schema stable | Series explosion or lost required series |
| C11 | Counter resets | No unexpected resets | Uncontracted or uncorrelated resets |
| C12 | QPS/error throughput | Valid population/units, no double-count | Bad aggregation or missing HA dedup |
| C13 | Error ratio | Valid numeric output above traffic floor | `Inf`/`NaN` or missing denominator |
| C14 | Histogram latency | Valid buckets/volume/quantiles | Dropped buckets or type mismatch |
| C15 | Recording output | Fresh output and matching labels | Missing, stale, or rule errors |
| C16 | Rule health | No new failures/misses vs. baseline | Failures/misses climb |
| C17 | Effective config | Matches approved version | Stale, old, or wrong config |
| C18 | TSDB/Remote Write | No sustained backlog/errors/data loss | Downstream gaps or growing queue |

**`PASS`, `FAIL`, and `INSUFFICIENT_DATA` must remain three separate states.** Never log `PASS` just because a query returned empty ("no errors seen").

## 6. Designing a Meaningful Canary Target

### 6.1. A Canary Must Never Mimic Production Application Data

A solid test target is:
- Dedicated to QA/observability with least privilege and zero PII or secrets.
- Serving `/metrics` with simple, properly typed metrics.
- Tagged with stable, bounded-cardinality labels (no random `request_id` or timestamp labels).
- Scraped through the exact SD/relabeling pipeline under test, or a dedicated mirror path validating the change.
- Emitting a fixed Gauge confirming **presence and label preservation**.
- Emitting a controllable Counter in test mode to exercise rates and resets with small increments.
- Isolated to its own namespace/lifecycle for easy cleanup post-rollout, receiving zero real user traffic.

### 6.2. Sample Exposition (Illustrative, Not Yet Deployed)

```text
# HELP prom_canary_info Post-deployment canary identity probe.
# TYPE prom_canary_info gauge
prom_canary_info{scenario="post_deploy",contract="v1"} 1

# HELP prom_canary_events_total Number of synthetic canary ticks.
# TYPE prom_canary_events_total counter
prom_canary_events_total{scenario="post_deploy"} 40

# HELP prom_canary_heartbeat_timestamp_seconds Last generated tick Unix time.
# TYPE prom_canary_heartbeat_timestamp_seconds gauge
prom_canary_heartbeat_timestamp_seconds{scenario="post_deploy"} 1796529600
```

`prom_canary_info` stays fixed at 1. `prom_canary_events_total` must increment **monotonically** from a test loop to verify `rate`; a static value of 40 cannot demonstrate a rate. The heartbeat gauge helps when updated per tick; compare clock skew against `time()` and never hardcode example timestamps in live operations.

### 6.3. Isolated Canary Scrape Config

```yaml
scrape_configs:
  - job_name: prometheus-canary
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'canary-1:9105'
        labels:
          cluster: stage
          team: observability
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'prom_canary_.*'
        action: keep
```

This configuration **illustrates the path and data flow only—never paste it blindly into production**:
- `metric_relabel_configs` `keep` here **retains only** matching canary metrics; putting it on a real job would drop all application metrics.
- `up` and scrape-generated metrics bypass ordinary metric relabeling in the same pipeline way, so `up=1` does not verify application metrics survived.
- `canary-1:9105` is an example address without real DNS guarantees.
- When testing Kubernetes SD, replace `static_configs` with `kubernetes_sd_configs` matching your namespace, label, port, and annotation selectors.

### 6.4. The Canary Path Must Exercise the Exact Change Under Test

If your change alters:
- **Kubernetes discovery:** a static canary in another job **proves nothing** about the new Kubernetes SD path. Deploy a canary Pod/Service discovered by the modified selectors and relabel rules.
- **Metric relabeling:** test metrics must pass through the modified `metric_relabel_configs`.
- **Authentication/mTLS:** test TLS/auth over the real scrape path instead of bypassing on localhost HTTP.
- **Remote Write:** probe through the same route/tenant/labels and query the downstream backend, not just local TSDB.
- **Grafana datasources:** verify the live datasource and user ACLs rather than just curling local Prometheus.

**Design the test so it fails if the change breaks.** A canary sitting outside the changed path only verifies that the old path still works.

### 6.5. Dynamic Canary Ticks: Expected Rates Need Not Equal 1/s

Suppose a tick controller increments the Counter by **5 events every 15 seconds**, scraped every 15 seconds with zero drops:
- Expected rate is roughly `5/15 = 0.3333 events/s` based on sample timestamps.
- Once filled, `rate(...[2m])` hovers near that value.
- Phase misalignment between ticks and scrapes causes slight variation; never gate on exact equality `0.333333333`.
- If an intentionally idle canary stays flat, `rate=0` is valid—check Gauge presence and sample counts first.
- If a tick drops, separate test-controller glitches from Prometheus scrape gaps.

### 6.6. Verifying Both Metric Presence and Freshness

```promql
prom_canary_info{job="prometheus-canary"} == 1

time() - timestamp(
  prom_canary_info{job="prometheus-canary"}
)

count_over_time(
  prom_canary_events_total{
    job="prometheus-canary"
  }[2m]
)
```

Never let `up` stand in for all three. Give new canaries an appropriate observation window across several scrapes instead of failing permanently on minute-one empty `rate`.

### 6.7. Canaries Under HA

When two Prometheus replicas scrape the same canary:
- Each replica needs `up=1` and present canary metrics.
- Preserve `prometheus_replica` or an explicit replica identifier on the **proper observation source** (`external_labels` may appear only at remote boundaries).
- If downstream queries deduplicate replicas, verify both the remote path **and** each local replica.
- Never `sum(rate(canary_events_total))` across non-deduplicated HA peers and mistake double-counting for a doubled tick rate.
- If one replica breaks while the backend returns the healthy peer's series, a green backend chart **does not prove** both Prometheus replicas are healthy.

## 7. Service Discovery and Relabeling: Auditing the Real Test Target

### 7.1. Three Label Stages to Keep Distinct

- **Discovered labels:** raw metadata from SD prior to relabeling, typically `__meta_*` internal labels.
- **Target labels post-`relabel_configs`:** `job`, `instance`, `cluster`, `namespace`, etc., controlling scrapes; internal `__*` labels drop after this stage.
- **Sample labels post-`metric_relabel_configs`:** final labels persisted into TSDB series; rules and dashboards see **sample labels**, not necessarily raw discovered metadata.

A `relabel_configs` bug drops **the entire target**, whereas a `metric_relabel_configs` bug typically drops **specific metrics** while `up=1` stays green. Keep those two failure classes separate.

### 7.2. Target Discovery and State API

Endpoints:

```text
GET /api/v1/targets?state=active
GET /api/v1/targets?state=dropped
GET /api/v1/targets?state=any
```

Target entries expose `discoveredLabels`, `labels`, `scrapeUrl`, `health`, `lastScrape`, `lastError`, `scrapeInterval`, and `scrapeTimeout` depending on version.

**Checks:**
1. Does the expected canary appear in `activeTargets`?
2. If absent, did relabeling move it to `droppedTargets`?
3. Do `discoveredLabels` carry the right Pod/Service/port metadata?
4. Do post-relabel `labels` carry exact `job/instance/cluster/namespace` tags?
5. Does `scrapeUrl` use the expected scheme/host/path without leaking credentials into tickets?
6. Does `health` show `up` with a recent `lastScrape`?
7. Does `lastError` show TLS, auth, timeout, or format issues?
8. Do two jobs collide on the same logical target identity?

### 7.3. Target-Path Failure Signatures

| Failure | Targets API | PromQL | Action |
| --- | --- | --- | --- |
| Bad `keep` filter | Target in `dropped` (if retained) | Zero `up` series | Fix discovered-label regex |
| Bad address/path | Active target, health `down` | `up=0` | Fix DNS, `__address__`, or `__metrics_path__` |
| Bad TLS/auth | Active + `lastError` | `up=0` | Fix CA, client credentials, or RBAC |
| `metric_relabel` drops metric | Active / UP | `up=1` yet canary metric empty | Check post-relabel counts and regexes |
| Duplicate target | Multiple active endpoints for one logical source | Potential duplicates or label clashes | Compare identities, labels, and logs |
| Renamed label | Active / UP | Legacy query selector returns empty | Diff before/after label schemas |
| Fresh Counter lacks samples | Active / UP | `rate` empty while raw Counter exists | Check `count_over_time` and wait |

### 7.4. Querying Labels Post-Relabel

```promql
count by (job, instance, cluster, namespace, service) (
  up{job="checkout-api"}
)

prom_canary_info{job="prometheus-canary"}
```

If `up{job="checkout-api"}` returns empty, **never** simply widen `count_over_time`—inspect target discovery. If `up` exists without `cluster`, cross-cluster recording aggregations may break silently. Inspect live series labels rather than assuming config syntax took effect.

### 7.5. Distinguishing Legitimate Shards from Duplicate Logical Sources

Two `UP` targets with `instance="a"` and `"b"` are valid if they represent **two independent instances**. If both scrape the **same logical exporter** via overlapping discovery rules, `sum(rate(...))` double-counts traffic. Worse, two targets producing **identical full labelsets** trigger ingestion collisions and out-of-order warnings instead of showing two `up` series.

Verify all four:
- Targets API: URLs, discovered labels, `scrapePool`/`job`, and target identity.
- Persisted TSDB labels post-relabeling.
- `up` and app metric series per source.
- Ingestion warnings and duplicate/out-of-order metrics if exposed.
- HA deduplication architecture to separate redundant scrapers from distinct shards.

### 7.6. Intentional Relabel-Drop Test in Staging

In an authorized lab, build a **discovery fixture** where one target is deliberately excluded via `keep` or `drop`, then confirm:
- The target lands in dropped SD output.
- Zero `up` series appear for that target.
- Zero canary metrics arrive from it.
- Other targets remain unaffected.

**Never inject faults into production jobs.** Without a staging harness, record `NOT_RUN` and validate against target lists and config diffs.

### 7.7. Never Blindly Expect `external_labels` in Local Selectors

`external_labels` apply to federation and Remote Write boundaries; they are normally absent from local TSDB series. If a local Grafana query `up{cluster="stage"}` returns empty while a remote query returns data, the **`cluster` label may exist only downstream**. Inspect live local target labels before declaring a relabel failure.

## 8. Config/Reload Changes: Confirming Exact Commit and Rollout Path

### 8.1. Three Typical Rollout Mechanisms

| Mechanism | Action | Post-Deploy Evidence |
| --- | --- | --- |
| `SIGHUP` | Reloads config and rule files | Reload logs/metrics, effective config, targets/rules |
| `/-/reload` (only if enabled) | HTTP lifecycle reload request | HTTP response + reload timestamp + effective config |
| Rolling restart / Operator | New Pod/binary/ConfigMap/Secret | Image/config digests, readiness, per-replica effective config |

Never assume every CLI flag updates on a reload. Flags like TSDB path, retention, and query concurrency take effect at startup and require restarts per deployment mechanics. Verify `/api/v1/status/flags` alongside `/api/v1/status/config`.

### 8.2. A Green Reload Status Does Not Guarantee Valid Rule Outputs

- Valid rule syntax can reference selectors matching zero series.
- `/api/v1/rules` reports syntax/evaluation errors, yet empty vector results rarely increment error counters.
- `prometheus_config_last_reload_successful=1` can reflect an earlier reload.
- A canary target may be discovered while metric relabeling drops its metric family.
- Grafana query frontends can serve cached results.

**Always anchor reload evidence to fresh scrapes, rule evaluations, and downstream queries.**

### 8.3. Reload Gate Flow

```mermaid
flowchart TD
    A["Approved config commit"] --> B["promtool check config/rules"]
    B --> C["Controller reload / rollout"]
    C --> D{"Reload success + effective config matches?"}
    D -->|No| RB["ROLLBACK / fix config"]
    D -->|Yes| E{"Canary target & metric UP/present?"}
    E -->|No| RB
    E -->|Yes| F{"Rules/remote write/Grafana accurate?"}
    F -->|No| RB
    F -->|Yes| G["GO + archive evidence"]
```

When observation lacks sufficient scrape/rule cycles, mark **`WAIT_FOR_OBSERVATION`** or **`INSUFFICIENT_DATA`** instead of guessing `PASS` or `FAIL`. If a hard rollback trigger hits, act immediately rather than stalling for extra samples.

### 8.4. Securing the Lifecycle API

`/-/reload` and `/-/quit` are administrative endpoints requiring strict network, auth, and RBAC restrictions. Never:
- Expose `--web.enable-lifecycle` to the Internet for QA convenience.
- Call `/-/reload` repeatedly as a debugging shortcut.
- Probe `/-/quit` as a health check.
- Paste unredacted secrets or internal configs into tickets or public chats.
- Equate `/-/healthy` with end-to-end monitoring health.

## 9. Recording and Alerting Rules: Verifying Post-Reload Results

### 9.1. Passing Syntax Does Not Guarantee Data Output

- `promtool check rules` verifies syntax, not live data matches.
- `promtool test rules` checks declared fixtures, not live service discovery.
- `GET /api/v1/rules` exposes rule health, `lastEvaluation`, `lastError`, and expressions depending on version.
- `GET /api/v1/alerts` shows active pending/firing states.
- Query the resulting recording metric directly to verify labels, timestamps, values, and cardinality.

A new recording rule can evaluate **cleanly with zero errors yet emit nothing** if `metric_relabel_configs` dropped its input. Keep an explicit **output presence gate**.

### 9.2. Sample Recording Rules and Parity Verification

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{job="checkout-api"}[5m]
            )
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )
```

Post-deploy checks:

```promql
service:http_requests:rate5m{
  cluster="stage",service="checkout"
}

sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api",cluster="stage",service="checkout"
    }[5m]
  )
)
```

Both expressions must span matching populations and labels, keeping `rate` inside `sum` to handle per-Counter resets. Small deltas occur because rule groups evaluate on their `interval` while ad-hoc queries evaluate at query time; verify output timestamps/freshness and use reasonable tolerances on variable traffic.

### 9.3. Rule Health, Missed Iterations, and Evaluation Budgets

```promql
increase(
  prometheus_rule_evaluation_failures_total[15m]
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Inspect `instance` and `rule_group` labels individually, not just fleet totals. A duration/interval ratio >1 flags groups struggling to finish within their cycle—**not CPU utilization**. `increase` requires adequate samples; never read an absent series as zero.

### 9.4. Alert Routing Is Separate from PromQL Evaluation

An alert can be **firing inside Prometheus** yet silenced or inhibited by Alertmanager, or misrouted due to altered `team`, `cluster`, or `severity` labels. Verify by layer:
1. `promtool test rules` with input series testing `for` transitions (`pending` -> `firing`) and labels/annotations.
2. Runtime `/api/v1/rules` and `/api/v1/alerts`.
3. Alertmanager route tree, receivers, silences, and inhibitions against policy.
4. When delivery confirmation is required, use an **approved non-paging test receiver**.
5. Archive redacted timestamp/route/test-message IDs and clean up afterward.

**Never fire synthetic critical alerts into live on-call channels** just to tick a checklist box.

### 9.5. Keep Safeguard Alerts Independent of the Rules Under Change

If a deployment drops `http_requests_total`, an SLO alert fed by a recording ratio can **silently vanish**. Keep independent guards for `up==0`, expected targets `unless` checks, raw metric presence, and sample counts. If Prometheus itself dies, rely on an external observer or HA peer.

## 10. TSDB, Remote Write, and Query Backends: Checking the Entire Data Pipeline

### 10.1. Storage Pipeline

```mermaid
flowchart LR
    A["Canary exporter"] --> B["Prometheus scrape"]
    B --> C["TSDB head / WAL"]
    C --> Q["Local PromQL / rules"]
    C --> D["Remote write queues"]
    D --> E["Remote backend"]
    E --> F["Grafana / frontend"]
```

`up=1` proves target scraping succeeded—it **never proves** the remote backend received samples or that Grafana queries the right tenant.

### 10.2. TSDB Self-Metrics

```promql
prometheus_tsdb_head_series

rate(
  prometheus_tsdb_head_samples_appended_total[5m]
)

prometheus_tsdb_storage_blocks_bytes
```

Metric names and labels vary slightly by release. `head_series` tracks active head series and fluctuates with lifecycle and compaction. `samples_appended_total` counts metric samples rather than application HTTP requests. Compare baselines per metric family/job and overall capacity instead of expecting instant drops in `head_series` the second a target is removed.

### 10.3. Remote Write Metrics by Version

```promql
prometheus_remote_storage_samples_pending

rate(
  prometheus_remote_storage_failed_samples_total[5m]
)

rate(
  prometheus_remote_storage_retried_samples_total[5m]
)
```

Verify exact metric names on your running binary's `/metrics`. A transient queue bump that drains promptly does not mean data loss; **sustained pending/failed/retried growth**, remote freshness breaching SLO, or missing downstream queries requires action.

### 10.4. End-to-End Remote Canary Verification

1. Capture `prom_canary_info` sample, labels, and timestamp on local Prometheus.
2. Confirm scrape health and post-relabel survival.
3. Check remote queue metrics and endpoint status (redacting credentials).
4. Query the same logical canary on the remote backend for the target tenant/cluster.
5. Measure sample freshness lag accounting for clock skew, caching, and ingest delay.
6. With HA deduplication, verify **both local A and B** alongside the deduplicated remote view.
7. Mark `REMOTE_PATH` `PASS` only with **downstream evidence**; without downstream query access, log `INSUFFICIENT_DATA`.

### 10.5. Cardinality Growth and Storage Rollback

Adding a `build_sha` or `request_id` label to every sample spikes series churn and cardinality; old series linger in the TSDB head even after a bad target is fixed. Remote backends enforce their own retention and downsampling. **Never delete TSDB, WAL, or PVCs** to "undo" an un-diagnosed spike; roll back the instrumentation or relabel change and re-check sample rates and capacity first.

## 11. Grafana: Confirming Users Actually See Accurate Data

### 11.1. Datasources May Differ from Local Prometheus

Grafana may point to local Prometheus, a load balancer over HA peers, a Thanos/Mimir/Cortex frontend, or a tenant-scoped backend. A passing local `curl` does not prove dashboards hit the same backend. Always record **datasource UID/name**, tenant/cluster, time range, and query mode.

### 11.2. Query Inspector as Audit Evidence

For each affected panel, capture:
- The query **after macro expansion**.
- UTC `start`, `end`, `step`, Instant vs. Range mode, and `maxDataPoints`/Min step.
- Response type, labels, values, errors, and datasource UID.
- Direct comparison against the canonical PromQL executed at identical timestamps on the same backend.
- Any panel transformations or reducers (`Last`, `Mean`, `Max`) that might conceal recent gaps.
- TLS, proxy, or RBAC errors whenever direct API queries succeed yet the UI fails.

### 11.3. `$__rate_interval` After Scrape Interval Changes

Grafana computes:

\[
\$__rate\_interval = \max(\$__interval+S,\;4S).
\]

`S` comes from the Grafana datasource's configured scrape interval / Min step, not per-job overrides inside `prometheus.yml`. If a job scrapes every 60s while Grafana assumes 15s, `[1m]` can enclose only one sample, causing `rate` panels to display No Data even while `up=1`. Align datasource settings, Min step, or query ranges instead of zero-filling.

### 11.4. Distinguishing Panel Bugs from Prometheus Failures

| Panel Symptom | What to Verify |
| --- | --- |
| No Data | Empty HTTP 200 vs. API error; selectors, variables, staleness? |
| Delayed data | Remote queue lag, rule interval, backend cache/downsampling? |
| QPS spike | Counter resets, step/window mismatch, HA deduplication? |
| Weird histogram p95 | Bucket schema, classic vs. native mismatch, zero-traffic window? |
| One service gone | Relabeling, job selector, cluster labels, recording rule output? |
| `Last` value stays green | Reducer masking a trailing data outage? |

Test with a focused canary dashboard refreshed at realistic scrape/rule cadences instead of hammering 100 heavy panels every 5 seconds.

## 12. Security, Access Control, and Auditing Operational Records

### 12.1. Archive Only Shareable Evidence

`/api/v1/status/config`, logs, and labels can carry internal URLs, token refs, tenant metadata, or PII. Operational records should hold **redacted commits/hashes and diffs**, ACL-protected links, status summaries, and anonymized sample keys. Never paste bearer tokens, cookies, private keys, or kubeconfigs into tickets.

### 12.2. Canaries Must Not Introduce Risk

- Emit synthetic metrics with zero customer data.
- Keep labels static and low-cardinality; never inject `request_id` or random UUIDs.
- Avoid stress/load floods or unbounded high-cardinality history queries.
- Assign an owner, TTL, cleanup schedule, and rollback plan.
- Never expose `/-/reload`, `/-/quit`, or raw config endpoints publicly.
- Restrict alert delivery tests strictly to approved sandbox receivers.
- Classify ConfigMap/Secret edits, reloads, and fault injections as **state-changing operations**, never read-only.

### 12.3. Roles and Responsibilities

| Role | Scope |
| --- | --- |
| Change owner | Scope, risk, SLOs, ownership, rollback |
| Reviewer | Static checks, test contracts, security review |
| Implementer | Deployment/rollback through approved pipeline |
| Observer / SRE | PromQL checks, targets, rules, remote/Grafana evidence |
| App owner | Metric types, expected labels, presence, traffic semantics |
| On-call / approver | Go/No-Go decision and formal risk exceptions |
| Security | ACLs, redaction, audit log retention |

Finishing this study guide does not equate to production deployment approval.

## 13. Go / No-Go / Rollback Decision Gates

### 13.1. Six Gates

| Gate | Purpose | Evidence |
| --- | --- | --- |
| G0 Scope | Owner, risk, rollback, expected inventory | Approved change ticket |
| G1 Preflight | Config/rule syntax, unit fixtures | `promtool` versions and outputs |
| G2 Loaded | Active config, flags, rule revisions | Status API, reload/restart logs |
| G3 Data | Canary target, samples, labels, freshness | Targets API, C01–C10 |
| G4 Behavior | Rules, Remote Write, Grafana, SLOs | C11–C18 + downstream checks |
| G5 Handoff | Operational record, cleanup, ownership | Ticket and evidence index |

Record `PASS`, `FAIL`, or `INSUFFICIENT_DATA` for each gate. When a fresh Counter still lacks two samples, hold inside a bounded **observation window** matching scrape/evaluation intervals—never equate missing data with `PASS`.

### 13.2. Decision and Rollback Flow

```mermaid
flowchart TD
    A["Approved change"] --> B{"Preflight PASS?"}
    B -->|No| STOP["Do not deploy"]
    B -->|Yes| C["Canary rollout / replica A"]
    C --> D{"Effective config accurate?"}
    D -->|No| RB["Rollback / restore config"]
    D -->|Yes| E{"Canary target & metrics PASS?"}
    E -->|No| RB
    E -->|Yes| F{"Rules/remote/Grafana PASS?"}
    F -->|No| RB
    F -->|Yes| G["Expand rollout"]
    G --> H["Per-replica verify + evidence"]
    H --> I["GO + monitor"]
```

Trigger policy rollback on wrong config, missing expected targets, critical rule errors, Remote Write lag/loss risk, cardinality/storage overload, or broken dashboards/Alertmanager routing. Do not roll back purely for expected rolling-restart Counter resets that do not breach SLOs.

### 13.3. Complete HA A/B Rollout and Rollback

1. Capture separate pre-change baselines for A and B rather than querying only via a load balancer.
2. Deploy the canary/change onto A using version-compatible procedures.
3. Verify G2–G4 on A; confirm B is not hiding A's errors downstream.
4. Advance to B only after A passes and approval holds.
5. Verify G2–G4 on B plus shared frontends and Remote Write.
6. On rollback, restore the prior commit/image/config via the deployment controller; re-verify effective configs and rule outputs.
7. Document that label changes leave both old and new series in TSDB; rollback does not erase historical series.
8. Record owner, RCA, rollback validation, remote queue drain, and follow-ups.

Do not force an A-then-B sequence when version skew or Operator CRDs dictate a different safe rollout; specify the rollout order explicitly in the change plan.

## 14. Operational Records: Turning Query Outputs into Auditable Evidence

### 14.1. Every Evidence Line Answers Six Questions

Each recorded assertion includes:
1. **What:** exact query/action and test ID?
2. **Where:** Prometheus/backend, cluster, replica, job, and tenant?
3. **When:** UTC timestamp/window and scrape/evaluation cycle?
4. **Expected:** series count, labelset, value/threshold, and No-Data policy?
5. **Observed:** exact redacted output and evidence reference?
6. **Decision:** `PASS`/`FAIL`/`INSUFFICIENT_DATA`, verifier, and next action?

Logging a bare `value=1` without query, labels, and timestamp leaves no proof of whether it came from the new canary or an unrelated stale target.

### 14.2. Complete Change Record Template (Not a Prometheus Config)

```yaml
change_id: CHG-PROM-EXAMPLE-009
service: OBSERVABILITY_METRICS_PROMETHEUS
environment: staging
scope:
  summary: "Migrate checkout-api job to Kubernetes SD"
  change_type: [scrape, service_discovery, relabeling]
  expected_canary_job: prometheus-canary
  expected_production_job: checkout-api
release:
  git_commit: "<approved-commit-hash>"
  prometheus_version: "<captured-binary-version>"
  config_fingerprint: "<hash-of-approved-effective-config>"
  rule_fingerprint: "<hash-of-approved-rule-bundle>"
  deployment_ref: "<pipeline-run-or-operator-revision>"
ownership:
  implementer: "<assigned-role-or-team>"
  reviewer: "<reviewer-role>"
  rollback_owner: "<on-call-role>"
times:
  baseline_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
  applied_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
  verified_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
baseline:
  target_count: "<measured-per-job-and-replica>"
  scrape_up: "<measured-per-target>"
  canary_metric_present: "<measured>"
  rule_failures: "<measured>"
  head_series: "<measured>"
verification:
  - test_id: C01
    datasource: "<prometheus-replica-a>"
    eval_time_utc: "<timestamp>"
    expression: 'up{job="prometheus-canary"}'
    expected: "exactly one sample, value 1"
    observed: "<redacted-response-summary>"
    evidence_ref: "<restricted-log-or-ticket-link>"
    verdict: INSUFFICIENT_DATA
  - test_id: C06
    datasource: "<prometheus-replica-a>"
    eval_time_utc: "<timestamp>"
    expression: 'prom_canary_info{job="prometheus-canary"}'
    expected: "one sample, correct labels and value 1"
    observed: "<redacted-response-summary>"
    evidence_ref: "<restricted-link>"
    verdict: INSUFFICIENT_DATA
decision:
  result: PENDING
  reason: "Await verified observations"
  approved_by: "<authorized-approver>"
rollback:
  trigger: "<preapproved-failure-condition>"
  revision: "<prior-good-version>"
  validation: "<verification-after-rollback>"
  owner: "<on-call-role>"
follow_up:
  actions: []
  canary_cleanup_due_utc: "<timestamp>"
```

`<...>` strings are **template placeholders**, not completed entries or test runs. Never place this YAML inside `prometheus.yml`. Here, `INSUFFICIENT_DATA` serves as the **initial placeholder state** to be replaced by real observations during testing.

### 14.3. Never Adjust PASS Thresholds Retroactively After Viewing Outputs

Suppose a canary contract requires **1 series with value 1**:
- If runtime returns 0.9 or 0.5, never edit `expected` down to 0.5 to turn the check green.
- If semantics legitimately changed across versions, open a contract PR explaining why.
- For live app QPS, define expected criteria relative to traffic controls (e.g., within X% of ingress traffic) rather than a brittle fixed integer.
- Lock thresholds **before** deploying; post-deploy exceptions require approver sign-off and documented evidence.

### 14.4. Permitted Evidence Artifacts and Redaction

| Evidence | Strength | What to Redact |
| --- | --- | --- |
| `promtool` stdout / exit code | Syntax and unit fixtures | Local paths or secret refs |
| `/api/v1/status/config` diff | Effective YAML loaded | Auth endpoints and secret refs |
| `/api/v1/status/flags` | Immutable runtime flags | Internal deployment paths/values |
| Targets API output | Discovery, health, labels | Internal IPs, credentials, raw URLs |
| PromQL JSON response | Labels, values, timestamps | Tenant or PII labels |
| Grafana Query Inspector | End-user path, step, rendered data | Browser cookies, datasource tokens |
| Rules API / Alertmanager route | Evaluation state and delivery route | Receiver webhooks/contacts |
| Remote Write / TSDB metrics | Backend health and lag | Internal tenant/cluster tags |
| Deployment controller logs | Applied revision and rollback actions | Environment secrets |
| Change ticket audit | Approvers, owners, final sign-off | Personal/account tokens per policy |

### 14.5. A Config Checksum Alone Does Not Prove Running Behavior

Hashing `prometheus.yml`:
- Proves which revision you hashed on disk.
- Does not prove the live process **loaded** that file.
- Does not prove referenced rule files updated cleanly.
- Does not prove post-SD/relabel labels or canary outputs match.

Correlate approved bundle hashes against live `/api/v1/status/config`, reload logs, Targets/Rules APIs, and canonical PromQL checks. In Kubernetes, an updated ConfigMap that a config reloader failed to sync is a common real-world failure.

### 14.6. Record `FAIL` and `NOT_RUN` Explicitly

Never mark unauthorized or unsupported metrics as zero/green. Use exact states:
- `PASS`: observed evidence satisfies contract expectations.
- `FAIL`: observed evidence violates expectations.
- `INSUFFICIENT_DATA`: insufficient elapsed time, samples, or source visibility to conclude.
- `NOT_RUN`: skipped due to permissions, absent staging harness, or out-of-scope components.

Keep `NOT_RUN` distinct from `PASS` with an assigned follow-up owner, and never declare `GO` while a critical gate remains unverified.

## 15. Read-Only Verification Commands via CLI and HTTP API

### 15.1. Preparing Endpoints and Proper Authorization

Examples below reference `http://127.0.0.1:9090` assuming an **authorized local/staging lab**. Production typically requires HTTPS/mTLS/SSO and read-only RBAC; never disable TLS checks with `curl -k` or leak bearer tokens into shell history.

Distinguish HTTP transport success from JSON `status` and `data.result` contents. Without access privileges, mark `NOT_RUN` instead of substituting unauthorized endpoints.

### 15.2. Health, Readiness, Config, and Flags

```bash
curl -sS -i 'http://127.0.0.1:9090/-/healthy'
curl -sS -i 'http://127.0.0.1:9090/-/ready'

curl -sS 'http://127.0.0.1:9090/api/v1/status/config'
curl -sS 'http://127.0.0.1:9090/api/v1/status/flags'
```

The first two verify process health and query readiness. The second two return active configuration; strip secrets before attaching diffs to tickets.

**Never call `POST /-/reload` merely to "check health."** Read reload metrics and `/api/v1/status/config` instead.

### 15.3. Targets and Rule States

```bash
curl -sS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

curl -sS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'

curl -sS \
  'http://127.0.0.1:9090/api/v1/rules'
```

Capture summaries:
- Target counts per job and replica.
- Whether the expected canary is active with healthy `lastScrape` and empty `lastError`.
- Discovered labels vs. post-relabel target labels.
- Rule group health and `lastEvaluation` timestamps.
- Whether any dropped or missing expected targets align with the change plan.

### 15.4. Instant Query at a Fixed Timestamp

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-canary"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'

curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prom_canary_info{job="prometheus-canary"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'
```

Timestamps here are examples only—do **not** assume data exists at that literal time. Choose UTC timestamps after reload and sufficient scrapes, matching timestamps across replicas when comparing HA peers.

### 15.5. Range Query for Continuity

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus-canary"}' \
  --data-urlencode 'start=2026-12-06T04:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:10:00Z' \
  --data-urlencode 'step=30s'
```

`query_range` evaluates the expression at **step timestamps** rather than returning raw unaligned scrape events verbatim. Use TSDB tools when inspecting raw sample timestamps directly, keeping lookback/staleness rules in mind.

### 15.6. Checking Post-Relabel Metrics After Target `UP`

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count_over_time(prom_canary_events_total{job="prometheus-canary"}[5m])'
```

If count equals 1, `rate` needs another sample. If count returns empty despite `up=1`, inspect canary exporter exposition, metric relabeling, and schema rather than blaming PromQL over a short window.

### 15.7. Using `promtool` Before Deploying Changes

```bash
promtool --version
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
promtool check service-discovery prometheus.yml checkout-api
```

Filenames are illustrative; `promtool check service-discovery` may require staging network access and SD credentials. Without fixture files, test commands will not pass—never forge `PASS`. Keep `promtool` aligned with the cluster's Prometheus version.

## 16. Failure Modes Matrix: From False Green to Real Defects

| Symptom | Likely Cause | Distinguishing Query / Evidence | Action |
| --- | --- | --- | --- |
| `Ready=200`, canary gone | SD or relabel drop | Targets API, `up`, `prom_canary_info` | Block rollout, fix selectors |
| Canary `up=1`, metric empty | Metric relabel drop or missing exposition | `scrape_samples_post_metric_relabeling`, raw `/metrics` | Fix source or relabel rule |
| Effective config stays stale | Reloader/restart did not apply | Status config, reload timestamp | Inspect controller, roll back |
| `up=0` on active target | TLS/auth/network/exporter fault | `lastError`, scrape duration | Fix endpoint or credentials |
| Zero `up` series | Target never discovered or stale | Expected inventory, Targets API | Inspect SD, namespace, keep/drop |
| Recording output empty | Empty input selector or too few samples | `count_over_time`, Rules API | Fix selector or wait/adjust window |
| Rule error count rises | PromQL runtime or many-to-many error | Rule `lastError` + fixture test | Fix expression or label uniqueness |
| Remote backend No Data | Queue, tenant, auth, or lag issue | Pending/failed metrics, downstream query | Fix Remote Write path |
| Remote count doubled | Un-deduplicated HA replicas | Per-replica series and labels | Fix HA deduplication |
| Grafana No Data, local PASS | Different datasource or wrong variable | Query Inspector, UID, time bounds | Fix datasource or ACLs |
| `rate` initially missing | New Counter has only 1 sample | `count_over_time` | Wait inside bounded observation window |
| `head_series` spikes suddenly | Label churn / high cardinality | Per-metric counts and label inspection | Halt change, fix/clean up source |
| Alert firing, zero notification | Silence, inhibition, or misrouting | Alertmanager routes + test receiver | Fix alerting pipeline |
| HTTP 200, `result=[]` | Valid syntax matching zero series | JSON `data.result`, raw input check | Mark Data gate `FAIL` |
| All-green fleet, A broken | B masks A behind LB/dedup | Per-replica probes | Separate A and B checks |
| Post-rollback dashboard broken | Cache, stale series, or rule window | Freshness timestamps, datasource | Validate layer by layer |

### 16.1. Never Collapse Gates into One "Health Score"

A `90/100` score can hide a fatal defect (e.g., losing all critical alerts while 9/10 scrape probes pass). Classify checks strictly:
- **Critical gates:** config integrity, expected data, rule health, security/data loss.
- **Supporting metrics:** QPS trends, CPU, `head_series` within budgets.
- **Informational:** synthetic tick visuals, screenshots, ad-hoc debug notes.

A single critical `FAIL` mandates `NO-GO`/`ROLLBACK` per policy regardless of how many unrelated checks passed.

## 17. Staging Lab: Exercising Every Gate Without Risking Production

### 17.1. Starting Prerequisites

Operate only inside an authorized staging/test cluster with:
- A staging Prometheus Server or query backend with read API permissions.
- A managed canary exporter exposing `prom_canary_info` and synthetic Counters.
- An approved Git revision / config / rule bundle.
- Expected target inventory and per-replica baselines.
- Explicit authorization before performing any rollout or reload actions.
- Redacted evidence storage and a verified rollback plan.

**Authoring this lesson executes zero live commands or cluster tests.** Learners must record observed outputs from their own runs.

### 17.2. Step 1 — Lock Change ID and Pre-Change Baseline

Record change ID, scope, owner, UTC start, config revision, live flags, and target inventory. Run canonical queries C01–C18 against the **pre-change** baseline, logging values, labels, units, and marking unapplicable metrics as `NOT_APPLICABLE`.

### 17.3. Step 2 — Static Preflight Checks

Run `promtool check config`, `check rules`, and `test rules` against the candidate revision. Capture exit codes and tool versions; abort if anything fails. Never rely on syntax-only checks to prove targets will scrape.

### 17.4. Step 3 — Verify Canary Exporter Independently

Confirm `/metrics` emits `prom_canary_info=1` and synthetic Counters with bounded labels, clean `HELP`/`TYPE` headers, and zero sensitive data. Never enable stressful load generators.

### 17.5. Step 4 — Deploy Canary via Authorized Pipeline

The implementer triggers the standard CI/Operator pipeline (handling HA mixed-version compatibility if applicable). Observers read deployment revisions and readiness without issuing ad-hoc reloads.

### 17.6. Step 5 — Verify Effective Config, Flags, and Reload Status

Query `/api/v1/status/config`, `/api/v1/status/flags`, reload success/timestamps, and controller logs. Match exact revisions/commits rather than trusting `/-/ready=200`.

### 17.7. Step 6 — Verify Discovery and Scraping

Inspect active and dropped targets for canary job, instance, address, labels, scheme, and path. Follow with `up`, `scrape_duration_seconds`, and `scrape_samples_scraped`. Distinguish missing targets from `up=0`.

### 17.8. Step 7 — Verify Canary Series and Freshness

Query `prom_canary_info` and `time()-timestamp(...)`. Confirm exact expected labelsets including `cluster`/`namespace`. If `up=1` yet the metric is absent, debug exposition and `metric_relabel_configs`.

### 17.9. Step 8 — Verify Counter Rate Readiness

Run `count_over_time(prom_canary_events_total[W])`. Hold as `WAIT_FOR_OBSERVATION` within budget until ≥2 samples arrive, then verify `rate` and `resets` against the tick contract.

### 17.10. Step 9 — Verify Rules and Alerting

Match `/api/v1/rules` against the deployed revision, query recording outputs, check failure/missed-iteration counters, inspect alert states, and verify approved test-receiver routing. Never page production on-call just for test proof.

### 17.11. Step 10 — Verify Remote Write and Storage

Check pending/failed/retried rates, TSDB head/cardinality, and downstream canary freshness. If backend read access is missing, log `INSUFFICIENT_DATA` rather than `PASS`.

### 17.12. Step 11 — Verify the Grafana User Path

Inspect the canary dashboard / Explore view for datasource UID, macro-expanded query/time/step, and user RBAC. Cross-check C01/C06/C15 at identical UTC timestamps against direct API calls rather than diagnosing from blank screenshots alone.

### 17.13. Step 12 — Decide and Clean Up

Review all gate verdicts, owner/approver sign-offs, and evidence; if passing and SLOs hold, expand rollout per schedule. On `FAIL`, execute rollback and **re-run verification probes** to confirm recovery. Retire temporary canaries and test alerts on TTL schedule.

### 17.14. 16-Case Test Matrix

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Config syntax error | Preflight halts; no deploy |
| T02 | `Ready=200`, canary target absent | Data gate `FAIL` |
| T03 | Active target `up=0` | Reports scrape failure, not missing target |
| T04 | Active target `UP`, canary metric dropped | Metric relabel / exporter `FAIL` |
| T05 | New canary Counter has only 1 sample | `rate` empty -> `WAIT_FOR_OBSERVATION` |
| T06 | Canary samples steady and ticking | Rate matches tick contract within tolerance |
| T07 | Wrong `namespace`/`cluster` label | Label contract `FAIL` |
| T08 | Two discovered targets share logical source | Flags duplicate/HA identity collision |
| T09 | Reload metric=1 yet old config active | Effective config `FAIL` |
| T10 | Recording rule parses cleanly yet empty | Rule output / data gate `FAIL` |
| T11 | Alert firing yet test receiver gets nothing | Alertmanager / routing `FAIL` |
| T12 | Remote pending rises, downstream stale | Remote path `FAIL` |
| T13 | Grafana hits different datasource than local | Trace UID/proxy/tenant; no false PASS |
| T14 | Head series jumps sharply over budget | Cardinality gate `FAIL` |
| T15 | HA A broken while B serves queries | Per-replica probes catch A |
| T16 | Rollback done yet window data still stale | Requires post-rollback checks, not just git revert |

Never break production to exercise T02–T16; use isolated staging fixtures or simulations, or record `NOT_RUN`.

## 18. `promtool test rules` Example for Change Gating

### 18.1. Why Run Unit Tests Alongside Canary Probing?

Canaries exercise the **live pipeline** (SD -> scrape -> TSDB), whereas `promtool test rules` tests **PromQL semantics and alert state transitions** on deterministic inputs. Both complement each other:
- Unit tests pass even when production relabeling drops inputs.
- Canaries stay UP even when a rule expression mismatches labels or hits many-to-many errors.
- Safe deployments pair syntax/unit validation with live data-path checks.

### 18.2. Illustrative Rule File `change-gate.rules.yml`

```yaml
groups:
  - name: change-gate
    interval: 1m
    rules:
      - record: canary:request_rate:by_service
        expr: |
          sum by (job, service) (
            rate(change_requests_total[5m])
          )

      - alert: CanaryTargetScrapeFailed
        expr: |
          up{job="prometheus-canary"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Canary scrape failed"
```

`change_requests_total` is a synthetic fixture-only Counter, not a built-in Prometheus metric. Note that `CanaryTargetScrapeFailed` catches targets reporting **`up=0`**, not targets dropped out of discovery without an `up` series—pair it with expected inventory or Targets API checks.

### 18.3. Test File `change-gate.test.yml`

```yaml
rule_files:
  - change-gate.rules.yml

evaluation_interval: 1m

tests:
  - name: independent-counters-aggregate-after-rate
    interval: 1m
    input_series:
      - series: 'change_requests_total{job="canary-sim",service="checkout",instance="a"}'
        values: '0+60x10'
      - series: 'change_requests_total{job="canary-sim",service="checkout",instance="b"}'
        values: '100+120x10'
    promql_expr_test:
      - expr: 'canary:request_rate:by_service'
        eval_time: 10m
        exp_samples:
          - labels: 'canary:request_rate:by_service{job="canary-sim",service="checkout"}'
            value: 3
      - expr: 'sum(count_over_time(change_requests_total{instance="a"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{}'
            value: 5

  - name: canary-up-zero-triggers-alert-after-for
    interval: 1m
    input_series:
      - series: 'up{job="prometheus-canary",instance="canary-1:9105"}'
        values: '1 1 0 0 0 0'
    alert_rule_test:
      - eval_time: 1m
        alertname: CanaryTargetScrapeFailed
        exp_alerts: []
      - eval_time: 4m
        alertname: CanaryTargetScrapeFailed
        exp_alerts:
          - exp_labels:
              job: prometheus-canary
              instance: 'canary-1:9105'
              severity: warning
            exp_annotations:
              summary: "Canary scrape failed"

  - name: missing-target-is-not-up-zero
    interval: 1m
    input_series:
      - series: 'prom_expected_scrape_target{job="prometheus-canary",instance="canary-1:9105"}'
        values: '1 1 1'
    promql_expr_test:
      - expr: 'up{job="prometheus-canary"} == 0'
        eval_time: 1m
        exp_samples: []
      - expr: |
          prom_expected_scrape_target
          unless on (job, instance)
          up{job="prometheus-canary"}
        eval_time: 1m
        exp_samples:
          - labels: 'prom_expected_scrape_target{job="prometheus-canary",instance="canary-1:9105"}'
            value: 1
```

**Verify directly with `promtool`:**
- Across two independent instances adding 60/min and 120/min, steady aggregate rate equals **3 events/s**.
- `count_over_time(...[5m])` at `10m` over 1m-spaced inputs selects samples in **`(5m, 10m]`**, returning **5 samples**, not 6.
- With `up=0` starting at `2m` and `for: 2m`, the alert fires at `4m` under continuous evaluation.
- When `up` disappears completely, `up==0` returns empty while `expected unless up` flags the missing key.
- Recording output preserves `job,service` under metric `canary:request_rate:by_service`.
- Unit fixtures test logic only without hitting real canary exporters end-to-end.

### 18.4. Verification Commands (Authorized Test Environments Only)

```bash
promtool check rules change-gate.rules.yml
promtool test rules change-gate.test.yml
```

These example files are **illustrative lesson fixtures**; no extra test files were created outside this doc and `promtool` was not run here. If real test output diverges, debug version semantics or timestamps rather than altering `exp_samples` to force green tests.

### 18.5. Boundary Cases to Add

Beyond the three core fixtures above, add tests for:
- `up=1` with `prom_canary_info` dropped by metric relabeling.
- `up` stale / removed compared to expected inventory.
- New Counter with only 1 sample yielding empty `rate`.
- Duplicate target identity spiking cardinality or failing ingestion.
- Rule expecting `status` when the metric emits `code`.
- Alert missing `team`/`cluster` causing misrouting.
- Native histogram schemas during instrumentation changes.
- HA peers emitting matching logical series requiring deduplication instead of summation.

## 19. Case Studies: Anatomy of False-Green Deployments

### 19.1. Case A — Config Reload Succeeds Yet a Job Vanishes

`relabel_configs` `keep` regex matches `app=checkout`, while actual canary Pods carry `app=checkout-api`.

**Evidence:**
- `promtool check config` PASS.
- `prometheus_config_last_reload_successful=1` with a current timestamp.
- `/-/ready` returns 200.
- `/api/v1/targets?state=dropped` lists the canary (when dropped targets are retained).
- `up{job="checkout-api"}` lacks the canary series; `prom_canary_info` is absent.

**Decision:** G2 PASS, G3 FAIL -> **`NO-GO`/rollback per policy**. Do not stall waiting for more scrapes when the target was completely filtered out.

### 19.2. Case B — Target `UP` Yet Histograms Disappear

Updated `metric_relabel_configs` keep only `http_requests_.*`, accidentally dropping `http_request_duration_seconds_bucket`.

**Evidence:** `up=1`, `scrape_samples_scraped` normal, `scrape_samples_post_metric_relabeling` drops, histogram queries return empty, dashboard p95 goes blank. **Never** pass the data gate on `up=1`; audit regexes and fix keep/drop rules.

### 19.3. Case C — Remote Write Queue Climbs While Grafana Looks Green

Grafana points to local Prometheus so canary panels show `UP`; meanwhile Remote Write fails authentication and the long-term backend stops ingesting.

**Evidence:** `prometheus_remote_storage_samples_pending`, failed, and retried counters climb; remote canary queries turn stale/missing. **Decision:** local path PASS, remote path FAIL—resolve per remote SLO before final `GO`.

### 19.4. Case D — HA Masks a Peer That Missed Config Reload

Prometheus A reloaded and scrapes the canary; Prometheus B still runs the old revision. Load-balanced queries hit A and look green.

**Evidence:** per-replica config hashes diverge, B lacks the canary target, and remote deduplication masks the gap. **Decision:** G2/G3 FAIL for B; never trust fleet queries alone.

### 19.5. Case E — Rule Health Green Yet Recording Output Vanishes

A rule runs `sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))`; the app renames label `code` to `status`.

**Evidence:** rule parses and evaluates cleanly with an empty vector; `rule_evaluation_failures_total` stays flat; recording series go stale while raw `status` series remain healthy. **Decision:** data/behavior gate FAIL; update expressions and unit tests without faking zeros.

### 19.6. Case F — Dynamic Label Multiplies Cardinality 10×

The canary looks fine, yet a production exporter adds a `session_id` label spawning one series per request.

**Evidence:** `prometheus_tsdb_head_series` climbs alongside per-metric series counts, memory/WAL usage, and query latency. **Decision:** fail cardinality/capacity gates even with `up=1` and error-free rules. Fix instrumentation/relabeling; never delete TSDB.

### 19.7. Case G — Grafana No Data from Datasource/Step Mismatch

Local `prom_canary_info` shows samples, yet Grafana hits a different Mimir tenant and uses `[$__rate_interval]` against a wrong datasource scrape interval.

**Evidence:** Query Inspector shows the wrong UID/tenant and `[1m]` macro expansion over a 60s scrape (`count_over_time=1`). **Decision:** do not blame local Prometheus; fix datasource, permissions, and intervals with the right owner.

### 19.8. Case H — Config Rollback Succeeds Yet Data Has Not Recovered Yet

After a bad metric-relabel change, the team reverts the config. `/-/ready` turns green, yet `rate(counter[5m])` remains empty with only one new sample, recording outputs remain stale, and Remote Write queues are still draining.

**Evidence:** reverted effective config loaded, targets UP, raw metrics present, `count_over_time[5m]=1`, rule outputs stale. **Decision:** G2 PASS, G3/G4 **`WAIT_FOR_OBSERVATION`** within budget; do not mark "rollback complete" until SLOs recover or escalate.

## 20. 20-Step Runbook for Broken Rollouts

### 20.1. On-Call Triage Sequence

1. **Lock Change ID:** UTC timestamp, approved commit/image digest, scope, owner/approver.
2. **Identify Query Path:** local Server, Agent -> remote backend, HA LB, or query frontend.
3. **Log User Impact:** Grafana, alerts, scraping, Remote Write, capacity SLOs.
4. **Verify Preflight Evidence:** did `promtool check config/rules/test` pass on the candidate revision?
5. **Check Controller State:** deployed image/config revision, Pod readiness, restarts.
6. **Inspect Effective Config:** compare `/api/v1/status/config` against the redacted expected revision.
7. **Inspect Flags:** check `/api/v1/status/flags`, especially non-reloadable startup flags.
8. **Check Reload State:** verify reload success, timestamp, and logs relative to change start.
9. **Audit Active/Dropped Targets:** check expected inventory, discovered vs. target labels, URL, health, and `lastError`.
10. **Check `up` per Target:** separate `up=0` from absent series per replica; never trust `sum(up)`.
11. **Check Canary Metric:** confirm `prom_canary_info` labels/value and sample freshness age.
12. **Check Counter Coverage:** run `count_over_time` before `rate`; spot fresh single-sample counters.
13. **Audit Metric Relabeling:** compare scraped vs. post-relabel sample counts and metric schemas.
14. **Inspect Recording Rules:** verify loaded names, `lastError`/`lastEvaluation`, and output freshness/labels.
15. **Check Alert Routing:** inspect pending/firing states, silences, inhibitions, and approved test receivers.
16. **Inspect TSDB / Remote Write:** review series budget, queues/failures, and downstream canary visibility.
17. **Verify Grafana:** check datasource UID, expanded query/time/step, and panel reducers.
18. **Classify Root Cause:** stale config, SD drop, scrape error, dropped samples, empty/failing rules, remote lag, cardinality explosion, or UI mismatch.
19. **Decide GO/ROLLBACK:** enforce critical gates and risk budgets; roll back via approved pipelines and re-verify.
20. **Hand Off:** update ticket/owner, attach redacted evidence, UTC timeline, user impact, caveats, canary cleanup, and follow-ups.

### 20.2. Quick Symptom Routing

| Symptom | Check First | What Not to Do |
| --- | --- | --- |
| Target missing | SD + relabel + expected inventory | Just lengthen `rate` window |
| Target `up=0` | `lastError`, DNS, TLS, auth, scrape timeout | Call it a missing/undiscovered target |
| UP yet app metric gone | Exposition + `metric_relabel_configs` | Declare scrapes fully healthy |
| Recording rule stale | Raw inputs + Rules API | Lower alert thresholds to silence No Data |
| Remote stale | Queues + downstream query + tenant | Pass the deploy because local is UP |
| Grafana wrong | UID/tenant/query range/step | Edit local Prometheus out of scope |
| Cardinality spike | Per-family labels + deploy diff | Delete WAL or TSDB blocks |
| HA A broken | Query A and B individually | Average/LB fleet to hide A |
| Rollback still lacking data | Sample counts, freshness, rule cycles | Mark rollback complete just on Pod ready |

### 20.3. Concise Triage Template

```text
CHANGE_ID:
UTC_INCIDENT_WINDOW:
APPROVED_REVISION / EFFECTIVE_REVISION:
PROMETHEUS_VERSION / REPLICA / QUERY_BACKEND:
EXPECTED_TARGETS / ACTIVE_TARGETS / DROPPED_TARGETS:
UP_PER_TARGET / LAST_SCRAPE / LAST_ERROR:
CANARY_INFO / SAMPLE_AGE / COUNT_OVER_TIME:
SCRAPED_VS_POST_RELABEL_SAMPLE_COUNTS:
RULE_HEALTH / ERRORS / OUTPUT_FRESHNESS:
TSDB_SERIES / REMOTE_WRITE_QUEUE / DOWNSTREAM_RESULT:
GRAFANA_DATASOURCE_UID / EXPANDED_QUERY / STEP:
SLO_IMPACT / DATA_LOSS_RISK:
FAILED_GATE:
GO_NO_GO_ROLLBACK_DECISION:
ROLLBACK_VALIDATION:
OWNER / APPROVER / EVIDENCE_LINKS (redacted):
FOLLOW_UP / CANARY_CLEANUP:
```

**Never** mark an item `PASS` when the underlying data source is inaccessible. Record `NOT_RUN` or `INSUFFICIENT_DATA` along with its impact on the `GO` decision.

## 21. Scenario Exercises with Answers

All scenarios are **training hypotheticals**, not live test outcomes. Answers emphasize evidence and decision gating.

### Exercise 1 — Green Deployment Yet Target Missing

`promtool check config` passes and `/-/ready` returns HTTP 200, yet the canary does not appear in `/api/v1/targets`. Conclude GO?

**Answer:** No. Static and readiness gates passed, while the data gate failed: the target was dropped by relabeling or never discovered. Check expected inventory, SD discovered labels, and keep/drop rules, then roll back or fix per policy.

### Exercise 2 — `up=0` vs. Absent `up`

Target A reports `up=0` while target B has no `up` series at all. Can both be lumped under "scrape timeout"?

**Answer:** No. A was discovered and failed scraping; B was dropped, undiscovered, or stale. Check `/api/v1/targets` and independent inventory; raising scrape timeouts will not rescue an undiscovered target.

### Exercise 3 — `up=1` While Canary Metric Is Absent

Canary target is `UP`, yet `prom_canary_info` stays absent across multiple scrapes. Does that prove the job is healthy?

**Answer:** It only proves the HTTP scrape returned cleanly. The exporter might omit the metric, metric relabeling dropped it, or selectors/labels changed. C06 fails—inspect raw exposition, post-relabel counts, and target labels.

### Exercise 4 — Post-Deploy Counter Holds Only One Sample

`prom_canary_events_total` exists with `count_over_time(...[2m])=1` and empty `rate(...[2m])`. Roll back immediately?

**Answer:** Not automatically. `rate` needs ≥2 samples on the same series. If only one scrape ran so far, record `WAIT_FOR_OBSERVATION` within budget; if it remains stuck at 1 across multiple intervals past deadline, mark `FAIL`.

### Exercise 5 — Distinct Roles of Gauge vs. Counter Canaries

You want to test sample presence and rates. Should you use only `prom_canary_events_total`?

**Answer:** No. A stable Gauge (`prom_canary_info=1`) verifies presence and label identity immediately, while a monotonically ticking Counter tests `rate` and resets once ≥2 samples arrive. Together they cover both checks.

### Exercise 6 — `sum(up)` Misleads Decisions

Three targets are expected, two exist, and both are `UP` (`sum(up)=2`). The team claims "100% of targets healthy." Correct?

**Answer:** No. Three were expected and only two exist; the missing target emits no `up` series. Always compare against an expected inventory and Targets API rather than only counting currently active series.

### Exercise 7 — Does `absent(up)` Catch One Missing Instance?

In a 5-target job, one target disappears. Does `absent(up{job="api"})` fire?

**Answer:** No, so long as at least one `up` series remains for that job. Query specific instance selectors or run `expected_inventory unless on(job,instance) up` to catch individual missing keys.

### Exercise 8 — Reload Metric = 1 Proves the New Revision Loaded?

After deploying config changes, `prometheus_config_last_reload_successful=1`, yet its timestamp is from yesterday. Mark G2 `PASS`?

**Answer:** No. `1` reflects the prior reload. Compare reload timestamps, controller logs, and `/api/v1/status/config` against the approved revision; otherwise mark `FAIL` or `INSUFFICIENT_DATA`.

### Exercise 9 — `/-/healthy` vs. `/-/ready`

`/-/healthy` returns 200 while `/-/ready` fails. Consider Prometheus ready?

**Answer:** No. `healthy` only checks basic process liveness; `ready` indicates readiness to handle requests and queries. And even `ready=200` does not verify targets or rules.

### Exercise 10 — Changing CLI Flags via Config Reload

A team edits `--query.max-concurrency` in a YAML file, hits reload, and claims the flag updated. What do you verify?

**Answer:** Most CLI flags are read only at process startup and ignore config reloads. Inspect `/api/v1/status/flags`, startup args, and deployment revisions; a rolling restart may be required per policy.

### Exercise 11 — Rule Parses Cleanly Yet Outputs Nothing

The app renamed `code` to `status`; the recording rule still queries `code=~"5.."`, and failure counters stay flat. `PASS`?

**Answer:** No. Rules can evaluate cleanly to an empty vector. G4 fails on missing/stale output and broken input contracts. Migrate selectors and add unit fixtures.

### Exercise 12 — Alert Firing Yet No Notification Delivered

`/api/v1/alerts` shows firing; Alertmanager has an active silence. Pass the notification gate?

**Answer:** No. Verify routing, silences, and inhibitions using an approved test receiver. Never send synthetic critical pages to production responders.

### Exercise 13 — New Config Includes Remote Write Yet Remote Grafana Is Empty

`up=1` and local canary queries pass, while the remote backend lacks series. Go?

**Answer:** If the remote path is critical, hold (`NO-GO`). Inspect pending/failed/retried metrics, auth/tenant/latency, and downstream freshness. Local scrapes do not prove remote ingestion.

### Exercise 14 — Brief Remote Pending Spike

Post-rollout `prometheus_remote_storage_samples_pending` rises to 50 and drains back to 0 while downstream stays fresh. Data loss?

**Answer:** Not yet. Queues absorb brief bursts. Check trends across pending/failed/retries, WAL retention, and downstream queries before paging over a single `pending > 0` blip.

### Exercise 15 — Two HA Replicas Double Reported Canary Rate

The backend reports ~0.67/s while the test controller emits 5 ticks per 15s (~0.33/s) with both Prometheus replicas scraping. Hypothesis?

**Answer:** Likely un-deduplicated HA replicas causing **double-counting**. Compare local A and B individually, `external_labels`, HA dedup settings, and query semantics rather than trusting raw sums across peers.

### Exercise 16 — Load Balancer Hides One Broken Replica

A scrapes the canary while B lacks it; the load balancer and Grafana always route to A. Mark "HA cluster PASS"?

**Answer:** No. G2/G3 fail on B even if LB queries look green. Always audit effective configs, targets, and metrics per replica before `GO`.

### Exercise 17 — TSDB Series Doubled After Deploy

`prometheus_tsdb_head_series` jumps 2× after adding `session_id`; canary stays UP and QPS looks normal. Ignore it?

**Answer:** No. Cardinality/TSDB/Remote Write blowups can trigger outages later. Audit per-family label churn and `head_series`, roll back bad instrumentation or relabeling, and never purge TSDB/WAL.

### Exercise 18 — Metric Relabel Drops Series While `up` Stays Green

A `metric_relabel_configs` `keep` drops histogram buckets, yet `up=1` persists. Contradiction?

**Answer:** No. `up` is a scrape-generated target metric unaffected by ordinary `metric_relabel_configs` in the same way as exporter series. Inspect histogram series and post-relabel counts directly.

### Exercise 19 — `$__rate_interval` Too Narrow

Target scrapes every 60s while the Grafana datasource assumes 15s; the macro resolves to `[1m]` and `rate` returns empty. Lost Counter?

**Answer:** Not yet. `[1m]` with open intervals can hold just 1 sample; inspect raw Counters and `count_over_time`. Fix datasource scrape interval / Min step / range.

### Exercise 20 — Traffic Campaign Shifts Baseline QPS

Pre-deploy QPS was 100/s and post-deploy is 160/s while ingress logs confirm a marketing spike. Did the deploy cause a 60% QPS jump?

**Answer:** No. Before/after comparisons lose causality when organic workload shifts. Validate with synthetic canaries and ingress controls, focusing on target/rule/label integrity rather than rigid QPS equality.

### Exercise 21 — Local Access Only, No Remote Backend Read Access

Local checks pass, yet a required remote long-term SLA backend cannot be queried. What verdict do you log?

**Answer:** `INSUFFICIENT_DATA` for the remote gate, documenting the permission gap and next steps. Never mark `PASS` simply because local metrics raised no alarms.

### Exercise 22 — HTTP 200 with `result=[]`

A canonical query returns HTTP 200 (`status="success"`, `data.result=[]`) when one canary gauge series was contracted. `PASS`?

**Answer:** No. Query execution succeeded, yet the **required series is missing**: data gate `FAIL`. Inspect raw exposition, labels, timestamps, retention, and SD.

### Exercise 23 — Does a Static Canary Validate Kubernetes SD?

You updated Kubernetes SD/relabeling for `checkout-api`, while a standalone static canary job stays `UP`. Sufficient proof?

**Answer:** No. Canaries must traverse the **changed path** (Kubernetes SD selectors, relabels, auth). A static canary proves only that the untouched static path works.

### Exercise 24 — Closing the Incident Immediately After Config Revert

After reverting YAML, `/-/ready=200` and targets are UP, yet recording ratios remain stale from a 1-sample Counter and Remote Write queues are draining. Close as "recovered"?

**Answer:** Not yet. Verify effective revision, ≥2 samples for `rate`, fresh recording outputs, downstream remote ingestion, and Grafana SLOs. Recovery currently sits in bounded `WAIT_FOR_OBSERVATION`.

### Exercise 25 — Canonical Result Missing UTC and Context

An engineer logs `up{job="canary"}=1` with no datasource, timestamp, or full labels. Sufficient for audit?

**Answer:** No. You cannot tell which replica or time answered, or whether an old target responded. Record test ID, query, expected/observed, labels, UTC time, source/commit, redacted evidence ref, and verdict.

### Exercise 26 — No Permission for Fault Injection

Staging forbids stopping scrapes or killing Pods to test alerts. Trigger failures in production for evidence?

**Answer:** Never. Use `promtool` fixtures or an isolated harness, or log `NOT_RUN` with risk-owner sign-off. Never disrupt production to finish a checklist.

### Exercise 27 — Missing-Metrics Guard Built Only on a Recording Ratio

A team alerts on missing metrics using `service:http_error_ratio:rate5m`; when the source drops, both the ratio and guard vanish together. How to fix?

**Answer:** Separate independent guards tracking expected target inventory, `up`, raw source presence, and rule evaluation failures. Never tie data-quality alerts strictly to outputs that vanish when inputs disappear.

### Exercise 28 — When Is `GO` Valid?

G0/G1/G2 pass, G3 canary gauge passes, yet remote queries remain unchecked on a Remote-Write-critical change (G4 `INSUFFICIENT_DATA`). Declare `GO` because "most checks are green"?

**Answer:** No—not on critical gates. G4 is `INSUFFICIENT_DATA` and requires downstream proof or an authorized policy risk exception before `GO`. Never average check counts to override mandatory gates.

## 22. Post-Deployment Prometheus Acceptance Checklist

### 22.1. Pre-Deployment

- [ ] Change ID, scope, owner, reviewer, approval, and rollback revision defined.
- [ ] **Expected targets, labels, metrics, rules**, and SLOs/budgets locked prior to inspecting results.
- [ ] Change classified across scrape/SD/relabel/rules/remote/Grafana/TSDB/security.
- [ ] Per-replica baselines and exact backend/datasource identities recorded.
- [ ] `promtool check config` run on candidate config including referenced rule files.
- [ ] `promtool check rules` and relevant unit fixtures executed.
- [ ] Canary target routes through the **exact changed path**, not outside scope.
- [ ] Canary emits synthetic metrics with stable low-cardinality labels and zero PII.
- [ ] Critical gates, observation deadlines, and rollback triggers approved.
- [ ] `--syntax-only` never substituted for full rule or data-path checks.

### 22.2. Config, Runtime, and Target Discovery

- [ ] `/-/healthy` and `/-/ready` checked per semantics without substituting one for everything.
- [ ] `/api/v1/status/config` matches expected effective config.
- [ ] `/api/v1/status/flags` matches expected startup flags (no assuming reloads change CLI flags).
- [ ] Reload/restart timestamps and controller evidence belong to **this change**.
- [ ] Active/dropped targets from Targets API cross-checked against expected inventory.
- [ ] Discovered labels, post-relabel labels, `scrapeUrl`, and `job`/`instance` identities verified.
- [ ] Zero unexpected target drops, duplicate logical sources, or cross-cluster label collisions.
- [ ] `up=0` distinguished cleanly from **absent `up` series** via independent inventory.
- [ ] Scrape duration, timeouts, errors, and `scrape_samples_scraped` within budget.
- [ ] Metric relabeling checked via canary presence and post-relabel sample counts.

### 22.3. Canonical Queries and Outputs

- [ ] C01–C18 logged with test IDs, expressions, datasources, UTC timestamps, windows, and steps.
- [ ] `prom_canary_info` matches **expected labels, series count, and value 1**.
- [ ] `time()-timestamp(canary)` proves fresh scrapes rather than stale cached data.
- [ ] New Counters have ≥2 samples before evaluating `rate`; `count_over_time` recorded.
- [ ] `status=success, result=[]` never accepted as metric-presence `PASS`.
- [ ] Absent series never coerced via `or vector(0)` into healthy zeros.
- [ ] `rate` precedes `sum`; HA deduplication vs. independent shards matches data contracts.
- [ ] Error numerator and denominator share the same population; zero/absent denominators handled safely.
- [ ] Classic/native histograms and observation counts paired with p95/p99 latency.
- [ ] `cluster`, `namespace`, `service`, `team`, and `instance` preserved through rules and dashboards.
- [ ] `resets`, process restarts, and label churn checked after Counter rollouts.

### 22.4. Rules, Alertmanager, Storage, and Grafana

- [ ] `/api/v1/rules` shows expected rule groups, versions, and clean health.
- [ ] Recording outputs fresh with expected labels, values, counts, and timestamps.
- [ ] No abnormal spike in rule failures or missed iterations per replica/group.
- [ ] Alert `for` durations, labels, annotations, and routes match fixtures and runtime checks.
- [ ] End-to-end delivery tests (if run) hit approved test receivers only.
- [ ] `prometheus_tsdb_head_series`, ingest rates, and storage stay within budget.
- [ ] Remote Write pending/failed/retried trends and downstream canary freshness checked.
- [ ] HA A and B checked independently so backend dedup never hides a broken peer.
- [ ] Grafana datasource UID, Query Inspector, macro-expanded windows, and step verified.
- [ ] Dashboard No-Data/errors categorized accurately without rounding or zero-filling gaps.

### 22.5. Records and Final Decision

- [ ] Ticket/evidence index records commits/hashes, image digests, UTC timestamps, owners, and approvers.
- [ ] Expected, observed, thresholds, and `PASS`/`FAIL`/`INSUFFICIENT_DATA`/`NOT_RUN` verdicts recorded per test.
- [ ] Sensitive configs, labels, logs, and credentials redacted; ACLs and retention enforced.
- [ ] All critical gates passed or covered by formal policy exceptions (never self-waived).
- [ ] On rollback, re-verified config, targets, samples, rules, remote path, and Grafana.
- [ ] Canary cleanup/TTL, follow-ups, and post-deploy watch window scheduled.
- [ ] Never delete TSDB/WAL or inject production faults to check off guide exercises.
- [ ] Authoring this instructional Markdown is never presented as **having run staging tests or STEP 6 Content QA**.

## 23. Official Documentation References

Consult docs matching your **live Prometheus, Prometheus Operator, and Grafana versions**. CLI flags, HTTP API fields, and self-metrics evolve across releases.

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `rule_files`, reload semantics.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload`, `SIGHUP`, and lifecycle safety.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `targets`, `rules`, `alerts`, `status/config`, `status/flags`.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `check service-discovery`, `test rules`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `input_series`, `promql_expr_test`, `alert_rule_test`, expected labels and values.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation groups, recording output, syntax validation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations, and rule evaluation.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness, range query steps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `timestamp`, `count_over_time`, `absent`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on`, `ignoring`, `unless`, aggregate cardinality.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention, and storage considerations.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): Remote Write queues, resource budgets, lag, and restart/connection behavior.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric naming/types, canary instrumentation, avoiding cardinality pitfalls.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource identity, query path, authentication, and troubleshooting.
- [Grafana — Template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` and its relationship with scrape interval / Min step.
- [Grafana — Query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): range/instant queries, panel steps, and Query Inspector.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`, `PodMonitor`, `PrometheusRule`, labels/selectors in Kubernetes.

**Closing takeaway:** After any Prometheus change, **the strongest proof is never just a green deploy button**, but an unbroken verification chain: "right config loaded -> right targets discovered -> fresh and sufficient samples ingested -> accurate PromQL/rules -> accurate downstream/Grafana views -> complete records and accountable owners." Whenever any link is missing, operational decisions must explicitly reflect that uncertainty rather than rubber-stamping the change.
