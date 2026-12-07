# Assessing the Impact of Changing Metric Names, Labels, or Scrape Intervals

## 1. A Small Exporter Change Can Break the Entire Monitoring Stack

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, learners operate the data pipeline from instrumentation, time-series metrics, scraping, service discovery, relabeling, PromQL, recording/alerting rules, and TSDB to Grafana, remote storage, and performance/cardinality management. Within the **Change Management** chapter, this lesson tackles a harder question than "is the config syntactically valid?": **what happens when a metric name, label key, label value, or scrape cadence changes while consumers, dashboards, and alerts already depend on them?**

Suppose the Checkout application currently emits:

```text
checkout_http_requests_total{service="checkout",route="/pay",code="500"} 1420
```

After an SDK upgrade, developers change it to:

```text
checkout_requests_total{service="checkout",route="/pay",status="500"} 1420
```

At the same time, the Platform team changes the scrape job from 15 seconds to 60 seconds:

```yaml
scrape_interval: 60s
```

These look like minor refactors, yet they can cause:

- Grafana dashboards querying the old metric name to return **No data**.
- 5xx error alerts to stop matching the `code` label even while error traffic continues.
- Recording rules to stop emitting new series, leaving downstream SLO queries and alerts empty/stale.
- A `rate(...[1m])` window to lack two samples when scraping every 60 seconds.
- Historical charts to display **one segment with the old name** and **one segment with the new name**, not a seamlessly renamed series.
- Cardinality, ingest rate, TSDB Head, WAL, and remote-write traffic to shift; dual-publishing both metric versions can also raise costs.
- Autoscalers, alert routers, runbooks, or third-party systems still relying on the old label to break unnoticed by the exporter team.

**Core focus of change management:** treat metric names, label sets, units, and scrape cadence as a **data contract** with consumers, version compatibility, costs, and rollback requirements. Renaming is safe only after evaluating **blast radius, transition plan, testing, and post-change verification**.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Explain how metric name + label set define a Prometheus time series identity.
2. Distinguish **metric rename**, **label-key rename**, **label-value normalization**, **label addition/removal**, **unit/type change**, and **scrape interval change**.
3. Assess impacts on PromQL selectors, joins, aggregations, `rate`/`increase`, `absent`, lookback/staleness, and TSDB history.
4. Inventory consumers: dashboards, variables, recording rules, alerts, SLOs, federation, remote write, API clients, and autoscaling.
5. Estimate changes in sample ingestion rate, TSDB storage, cardinality, query cost, and per-target limits.
6. Design bidirectional compatibility via dual-publish, compatibility layers, canaries, and versioned recording rules **without double-counting**.
7. Distinguish changing `scrape_interval` from `evaluation_interval`, `scrape_timeout`, Grafana query step, and alert `for`.
8. Write `promtool` tests, compare old/new series, and verify alerts do not go blind during transition.
9. Build a rollout/rollback plan with accountable owners, baselines, canary gates, and post-deploy verification.
10. Apply the workflow across native Prometheus, Prometheus Operator/`ServiceMonitor`, and OpenTelemetry/Micrometer.

**Lesson Scope:** All values, labels, and systems in examples are hypothetical. Read-only query commands do not prove a real system has been tested. Never modify production Prometheus, Operator configs, exporters, or remote storage without ownership and an approved change process.

## 2. Time Series Contract: What Changes When Names or Labels Change?

### 2.1. Time Series Identity Is Not Just a Chart Name

Prometheus defines each time series by its **metric name plus its set of label key/value pairs**.

Example of three distinct series:

```text
checkout_requests_total{service="checkout",route="/pay",status="200"}
checkout_requests_total{service="checkout",route="/pay",status="500"}
checkout_requests_total{service="checkout",route="/refund",status="200"}
```

Even with the same metric name, changing `status` or `route` creates a different series. Changing:

```text
checkout_http_requests_total{code="500"}
          ↓ metric name changes
checkout_requests_total{code="500"}
```

Prometheus has no automatic mechanism to "link old and new identities." The same business phenomenon creates **two separate series histories** in TSDB.

### 2.2. Metric Name Renaming Creates Independent History

Model:

```text
Time:       ─────────────┬─────────────────>
                        T_cutover
Old name:   ● ● ● ● ● ●  │ (stale / no further samples)
New name:               │ ● ● ● ● ● ● ● ●
```

At an instant query after cutover:

```promql
checkout_http_requests_total
```

may return empty because the old series went stale, while:

```promql
checkout_requests_total
```

returns the new series. Historical queries under the old name can still read old blocks **until retention expires or they are deleted**, but querying the new name does not automatically read the old name's history.

**Do not confuse:** renaming a series is not like a Counter reset on the **same series**. `rate()` handles Counter resets within a single matching series, not across two distinct metric names.

### 2.3. Label-Key Renaming Also Creates New Series

```text
Old: checkout_requests_total{service="checkout",code="500"}
New: checkout_requests_total{service="checkout",status="500"}
```

Even with the same metric name and count value, the entire label set changed. Consequently:

- `{code="500"}` no longer matches.
- `sum by(code)` and `sum by(status)` produce different output shapes.
- Binary vector matching `on(service,code)` fails to match the new side.
- Old and new series are stored under different identities.
- Alert labels/routing or Grafana variables relying on `code` may break.

### 2.4. Changing Label Values Also Splits History

```text
Old: status="HTTP_500"
New: status="500"
```

The label key `status` did not change, yet the key-value pair changed. `status=~"5.."` previously missed `HTTP_500` and now matches `500`; `status="HTTP_500"` now returns empty. Migration must evaluate **both label keys and allowed value sets**.

Specifically avoid uncoordinated changes like `GET`/`get`, `success`/`ok`, or `prod`/`production` without normalizing queries, dashboards, and groupings.

### 2.5. Adding a Label Is Not Always "Just Extra Metadata"

Example:

```text
Before: checkout_requests_total{service="checkout",instance="a"}
After:  checkout_requests_total{service="checkout",instance="a",tenant="gold"}
```

Prometheus treats them as different series. If `tenant` has 20 values per instance, series count can grow proportionally with active combinations.

Beyond TSDB storage, `sum by(instance)` may still produce a similar total, but `sum by(instance,tenant)` or joins using `on(tenant)` change shape. Never assume adding a label is completely backward compatible.

### 2.6. Removing a Label Can Cause Identity Collisions

Suppose two Pods emit:

```text
checkout_requests_total{service="checkout",instance="pod-a"} 100
checkout_requests_total{service="checkout",instance="pod-b"} 250
```

If `instance` is dropped at ingest from both sources:

```text
checkout_requests_total{service="checkout"} ...
checkout_requests_total{service="checkout"} ...
```

they collapse into the **same output identity**. Coming from multiple targets, this risks duplicate/out-of-order samples or corrupted data merging. Do not drop identifying labels just to save series; use intentional aggregation instead:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

Compute `rate()` **before summing** so counter resets are handled per instance.

### 2.7. Units, Types, and Histogram Schemas Belong to the Contract

It is not only names and labels: keeping `checkout_request_duration_seconds` while switching values from **seconds** to **milliseconds** without renaming will inflate charts and alerts by 1,000×.

| Contract Part | Example | What to Check on Change |
| --- | --- | --- |
| Metric name | `checkout_requests_total` | All selectors and history continuity |
| Metric type | Counter ↔ Gauge | `rate`/`increase`, reset semantics |
| Unit | milliseconds → seconds | Thresholds, Grafana axes, unit conversions |
| Label key | `code` → `status` | Selectors, aggregations, joins, templates |
| Label values | `HTTP_500` → `500` | Regex/allowlists, dashboard variables |
| Bucket boundaries | 0.1/0.5/1s → 0.2/0.8/2s | Quantile accuracy and `le` series |
| Histogram type | Classic → native | Functions/query engine/backend compatibility |
| Scrape interval | 15s → 60s | Samples per window, freshness, rule/alert timeliness |

**Conclusion:** metric names, labels, units, types, and cadences require versioned change records and migration plans.

## 3. Risk Classification Matrix

An initial matrix:

| Change | Technical Risk | Special Cases Requiring Attention |
| --- | --- | --- |
| Rename an internal-only Gauge | Medium | Are dashboards/rules/history consuming it? |
| Rename a Counter used for SLOs | **High** | Rate queries, recording rules, alert windows |
| Rename `status` → `code` | **High** | Selectors, `sum by`, vector matching, alert routing |
| Add a stable low-cardinality label | Medium | Splits series identity and output label shape |
| Add `request_id` or raw URL | **Very High** | Cardinality/TSDB/cost and privacy |
| Remove `instance`, `cluster` | **Very High** | Collisions, HA/remote write/dedup, missing identity |
| Change numeric unit while keeping metric name | **Very High** | Silent wrong values, thresholds/financial impact |
| Change scrape 15s → 30s | Medium–High | Resolution/rate windows/alert lag |
| Change scrape 15s → 60s for SLO-critical job | **High** | `rate[1m]`, lookback, `for`, dashboards |
| Change evaluation interval 30s → 2m | **High** | Alert pending/firing latency, missed iterations |
| Change label in target relabeling | **High** | `job`/`instance` identity, discovery/drop/auth |
| Leave dual-publish active too long | **High** | Double counting, `sample_limit`, TSDB/remote-write cost |

Severity levels are **heuristics**; adjust based on SLO tier, consumer count, silent-alert consequences, rollback capability, and dataset size.

### 3.1. Mandatory Classification Questions

1. Is this a **meaning-preserving rename**, or a **semantic change** (unit/type/buckets/label values) disguised under an old name?
2. What emits the data? App instrumentation, Node/JMX exporter, OTel Collector, relabeling, federation, or recording rules?
3. How many targets/instances and label combinations exist?
4. Will the change cause **two schemas to coexist** during a canary rollout?
5. Which parts cannot be cleanly rolled back because past data was stored under a different identity?
6. Which consumers might lie outside the exporter team's ownership?
7. If metrics disappear for 15 minutes, which P0 alerts go silent?
8. Is there an old/new version range that supports dual schemas concurrently?

### 3.2. Never Trust "PromQL Has No Syntax Error" as Safe

```promql
sum by (service) (
  rate(checkout_http_requests_total{code=~"5.."}[5m])
)
```

An expression can be **syntactically valid yet return an empty vector** after a rename. That is more dangerous than a parser error because dashboards may interpret No Data as 0 and alerts stop firing.

Verify **actual data outputs, label shapes, and non-empty expectations**, not just `promtool check rules`.

### 3.3. Change Management Is Not Just Editing the Exporter

A label change can originate from:

- Java Micrometer/Spring Boot versions or meter filters.
- OpenTelemetry SDK/Collector transformations/semantic conventions.
- Kubernetes `ServiceMonitor`/`PodMonitor` relabeling.
- Prometheus `relabel_configs`/`metric_relabel_configs`.
- Recording rule output `record: ...` or `sum by/without`.
- Remote write receivers, federation sources, multi-tenant query backends.

The same rename originating at different layers has **different rollback control points**. Identify who owns the **final contract stored in TSDB**.

## 4. Mapping Dependencies Before Renaming a Metric

A safe rename starts with a **consumer inventory**, not blind search-and-replace.

### 4.1. Propagation Diagram

```mermaid
flowchart TD
  SDK["Application SDK / exporter<br/>metric name + labels + unit"] --> SCR["Prometheus scrape<br/>discovery + relabeling + cadence"]
  SCR --> STORE["Local TSDB / WAL"]
  SCR --> REMOTE["Remote write backend"]
  STORE --> RULE["Recording rules / alerting rules"]
  STORE --> DASH["Grafana queries / variables"]
  STORE --> API["Prometheus HTTP API clients"]
  RULE --> SLO["SLO / error budgets / burn rates"]
  RULE --> ALERT["Alertmanager routing / silences"]
  RULE --> DASH
  STORE --> FED["Federation / query gateways"]
  REMOTE --> LONG["Historical reports / long-term queries"]
  API --> AUTO["Autoscaler / CI / runbook / data pipelines"]
```

**Not every arrow exists in every deployment.** The diagram reminds teams of indirect consumers, especially those outside the exporter's repository.

### 4.2. Mandatory Consumer Matrix

| Consumer | Where to Find References | Breakage Symptom | Accountable Owner |
| --- | --- | --- | --- |
| Raw dashboard panel | Grafana JSON/provisioning, query editor | No Data, wrong query aliases/units | Dashboard owner |
| Dashboard variable | Label-values/metric-name queries | Empty dropdown, wrong default | Dashboard owner |
| Recording rule | `rule_files`, `PrometheusRule.spec.groups` | Output series stale/absent | Monitoring owner |
| Alerting rule | Prometheus/Grafana-managed alerts | P0 fails to fire, pending resets | SRE/Service owner |
| SLO/burn-rate | Numerator/denominator rules | Wrong error budget, empty burn-rate | Reliability owner |
| Alertmanager | Routing/grouping/inhibit/silence labels | Alert goes to wrong team, silences break | On-call platform |
| Ad-hoc PromQL | Saved queries, notebooks, scripts | Empty selector or altered group shape | API consumer |
| Federation | `match[]`, federated recordings | Downstream metrics vanish | Federation owner |
| Remote write/query backend | Write relabel, metric indexes, tenant labels | Duplicate series, query mismatch | Backend owner |
| Autoscaling | HPA external metrics/KEDA adapter, custom metrics API | Fails to scale or scales wrongly | Platform/app owner |
| Instrumentation tests | Unit/integration test fixtures | Test contracts fail | SDK owner |
| Runbooks/docs | Commands, screenshots, examples | On-call investigates wrong metric | Documentation owner |
| Reporting/cost allocation | ETL, historical queries | Historical figures cannot stitch | Data owner |

No single `promtool` flag detects all these consumers. Combine **authorized repo code search, Grafana export/API where permitted, rule inventories, owner surveys, and query audit logs subject to privacy policy**.

### 4.3. Metadata for Each Metric Contract

Sample entry:

```yaml
contract_id: checkout-http-requests-v2
owner: checkout-platform
metric_old: checkout_http_requests_total
metric_new: checkout_requests_total
type: counter
unit: requests
labels_old: [service, instance, route, code]
labels_new: [service, instance, route, status]
allowed_status: ["200", "400", "404", "500", "503"]
scrape_old: 15s
scrape_new: 60s
critical_consumers:
  - checkout-5xx-rate-alert
  - checkout-slo-burn-rate
  - checkout-grafana-main
deprecation_owner: checkout-platform
rollback_owner: observability-platform
```

This is a **change-record template**, not a loadable Prometheus config file. Track these fields in your organization's change request/architecture registry, never copy them into `prometheus.yml`.

### 4.4. Text Search Will Not Catch Everything

Suppose source contains:

```promql
rate(checkout_http_requests_total[5m])
```

Yet a dashboard builds its query from a variable:

```text
$metric_name
```

or a client script queries the API using names loaded from external config. Searching literally for `checkout_http_requests_total` in a repo will **miss** those dynamic consumers.

Inspect:

- Dashboards and folders querying the datasource.
- Grafana alerting rules and variables, including metric/label query variables.
- Externally configured SLO engines/custom alerts.
- Remote query frontends and tenants outside the exporter team.
- API logs/query audits per access and retention policies.
- Autoscaling adapters or consumers managed by other platforms.

### 4.5. Baseline Measurements Before Cutover

Record at minimum:

```text
Metric count and series count by job/namespace
Ingest samples/second and scrape duration
Head series / WAL / remote write throughput
Rule eval errors and missed iterations
SLO numerator/denominator and error ratio
Alert pending/firing states, labels/routing
Dashboard no-data/errors/latency
Effective scrape interval/timeout
Grafana data source scrape interval / Min step
Expected target count and metric last-sample age
```

These numbers let you say "series grew 42% post-migration" or "P0 alert was blind for 8 minutes" with evidence. Without a baseline, rollback decisions become guesswork.

### 4.6. Classifying Intolerable Signal Loss

Classify:

- **P0 / zero-gap tolerance:** alerts covering traffic loss, user-facing errors, data protection, critical SLAs.
- **P1 / continuity required:** on-call dashboards, SLO burn-rate, capacity/queue metrics.
- **P2 / announced gap acceptable:** research metrics, low-usage dashboards, debug counters.

For P0/P1, a renamed expression returning an empty vector is a **failure gate**, not a success just because the Prometheus HTTP API returned 200.

## 5. Renaming Metrics: Why Overlap Windows and History Must Be Managed

### 5.1. Cutover Model Without Dual-Publish

```text
                 T0                    T1
Old metric:  ● ● ● ● ● ● ● ● ─ stale
New metric:                   ● ● ● ● ● ● ● ●
Dashboard old selector: ██████████ → No data
Dashboard new selector: No data → ███████████
```

Deploying exporter and dashboard simultaneously without backward compatibility creates an "observability blind spot" as Pods roll out at varying speeds.

### 5.2. Dual-Publishing for Metric Name Migration

The application emits both old and new names for a **bounded period**:

```text
Old: checkout_http_requests_total{service="checkout",instance="a",code="500"} 1420
New: checkout_requests_total{service="checkout",instance="a",status="500"} 1420
```

Use the **same underlying source measurement** (identical Counter semantics) when possible rather than two independent counters updated via separate code paths. For instance, instrument once and expose compatibility aliases if the library supports it; still verify exporter registry behavior and duplicate metric names.

This window allows:

- Old dashboards/rules to retain data.
- New consumers to migrate before the old schema stops.
- Side-by-side output comparison over the same window.
- App/dashboard rollbacks without immediate No Data.

However, dual-publishing **is not free** and is not always straightforward across type/histogram changes.

### 5.3. Double-Counting Risk During Dual-Publish

Dangerous expression:

```promql
sum(
  rate(checkout_http_requests_total[5m])
)
+
sum(
  rate(checkout_requests_total[5m])
)
```

If both metrics represent the same requests, the sum is roughly **2×** during dual-publish.

In active queries, choose **one version as the primary data source** instead of adding both:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

and let legacy dashboards read the old version until migrated. If a compatibility expression must pick old/new per instance, enforce **matching keys** as shown in Section 5.4.

### 5.4. Series-Level Compatibility Query for Rolling Updates

Assuming old and new Counters share identical labels `service,instance,route,status` (post-normalization) with no unmatched distinguishing dimensions:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
  or on (service, instance, route, status)
  rate(checkout_http_requests_total[5m])
)
```

Idea: prefer the new rate for each key tuple; fall back to the old rate only for instances/routes/statuses **lacking a new rate**.

**Critical constraints:**

- If old uses `code` and new uses `status`, their label shapes are incompatible. Normalize first—do not pretend they match.
- The `on(...)` set must be the **exact unique granularity key** on both sides. Missing `cluster/namespace/pod/handler` can merge unrelated series; extra labels on only one side break matching.
- `rate()` requires enough samples in the window; initially the new metric may lack two samples, so the old fallback continues until the new rate appears.
- If old and new Counters differ in semantics, compatibility creates unexplained jumps.
- Never leave compatibility queries indefinitely without an owner and deprecation date.

**Correct order:** apply `rate()` per raw Counter first, then `or`/aggregate; never sum raw counters before `rate`, because per-instance counter resets will be masked.

### 5.5. Aggregate-Level Compatibility Has a Major Trap

Expression:

```promql
sum by (service) (rate(checkout_requests_total[5m]))
or
sum by (service) (rate(checkout_http_requests_total[5m]))
```

avoids double-counting at the **service output level** if both have the same label keys, yet when a 10% canary emits the new metric, the new branch produces a result for the service and **drops the entire old aggregate**. The result reflects **only 10% of traffic**—a severe undercount.

Therefore, do not treat aggregate-level `or` as a universally safe rolling-upgrade recipe. Use per-identity coalescing with normalized labels, or cleanly separate old-only/new-only phases with rollout gates.

### 5.6. Renaming Does Not Rewrite Historical Data

Once the old metric stops:

- Old raw TSDB blocks still retain the old metric name until retention expires.
- Remote write backends may also keep history under the old identity.
- The new name has zero data prior to its first emitted sample.
- New recording rules start recording from evaluation onward; they do not backfill history by default.

To display history across cutover, use query/mapping layers, dashboard migration annotations, or controlled backend transformations/backfills. **Never manually edit active TSDB block files** to rename metrics.

### 5.7. Backfill Is Not a Default Step

Prometheus provides `promtool tsdb create-blocks-from rules` to generate blocks from recording rules in special cases. However:

- It is a **historical data-write operation** carrying risks of overlapping data/duplicate blocks, requiring stop/merge/backup procedures and version compatibility.
- Backfill does not arbitrarily rename labels across all raw series.
- Never run it against live data paths or remote storage without owner approval.
- Dependent rule groups have limitations, and alerts are not backfilled like recording rules.

For most renames, **time-bounded dual-publish + consumer updates + historical boundary notes** is simpler and safer.

### 5.8. Do Not Forget Dependent Metric Families

When renaming a classic histogram:

```text
checkout_request_duration_seconds_bucket
checkout_request_duration_seconds_sum
checkout_request_duration_seconds_count
```

migrate the **entire family**. Never rename only `_bucket` while leaving old `_sum`/`_count` when dashboards and SLOs use all three. Similarly, Summaries have `_sum`/`_count` and quantile samples; native histograms have a different representation and require version support.

### 5.9. Sample Metric Name Migration Timeline

```text
D-14  Inventory / baseline / owner sign-off
D-10  SDK exposes both old and new in staging
D-7   Canary instances dual-publish; compare values and cardinality
D-5   Update recording rules and alerts with compatibility guardrails
D-3   Update Grafana panels, variables, API clients, SLO reports
D-1   Verify all P0/P1 consumers and rollback
D0    Enable new metric broadly, retain old compatibility
D+7   Audit old selector usage and rule health
D+21  Remove old alias only after explicit consumer sign-off
```

Day numbers are **illustrative milestones**, not mandatory durations. Organizations with 90-day retention or slow downstream consumers may need different deprecation windows.

## 6. Label Changes: Semantic Breaking Changes, Cardinality, and Vector Matching

### 6.1. Classify Label Changes Before Deployment

| Change Type | Example | Primary Risk |
| --- | --- | --- |
| Rename key | `code` → `status` | Old selectors/aggregations/joins/routing fail |
| Rename value | `ERROR` → `error` | Regexes, groupings, SLO numerators change |
| Add key | `tenant`/`region` | Series split, cardinality increases |
| Remove key | Drop `instance`/`cluster` | Collisions/lost identity, broken HA dedup |
| Change cardinality | `route="/orders/{id}"` → raw path | Explosive time series, cost/PII |
| Change label source | `service` from exporter → target relabeling | `honor_labels`, `exported_service`, identity shift |
| Change scope | `namespace` kube namespace → business domain | SLO/queries mix unrelated domains |

A label carries **meaning**, not just text. Changing `status` from raw HTTP codes to `2xx/5xx` classes is a semantic migration, not a pure rename.

### 6.2. Key Renaming Must Align Across Layers

Before:

```text
checkout_requests_total{service="checkout",instance="a",code="503"} 20
```

After:

```text
checkout_requests_total{service="checkout",instance="a",status="503"} 20
```

Consumers to audit:

```promql
# Old filter
rate(checkout_requests_total{code=~"5.."}[5m])
```

```promql
# New filter
rate(checkout_requests_total{status=~"5.."}[5m])
```

```promql
# Old aggregation
sum by (service, code) (rate(checkout_requests_total[5m]))
```

```promql
# New aggregation
sum by (service, status) (rate(checkout_requests_total[5m]))
```

Temporarily adding `status` while retaining `code` increases labels per sample and alters `without(code)` or vector-matching behavior. Audit the **entire label set**, not only selector filters.

### 6.3. Special Risks with Joins

Suppose the latency metric carries `code` while the info metric carries `status`:

```promql
rate(checkout_requests_total[5m])
* on (service, code) group_left(owner)
checkout_route_info
```

After rename, the left side no longer has `code` while the right still does. `on(service,code)` fails to match expected labels; worse, if multiple series lack `code`, matching can become many-to-many, causing execution errors rather than mere No Data.

For any join/`group_left`, write a **before/after join-key table**, verify uniqueness on the "one" side, and test against series from both schema versions.

### 6.4. `metric_relabel_configs` as a Conditional Transition Layer

If a legacy exporter cannot be upgraded yet, you can temporarily **copy** `code` to `status` before ingestion:

```yaml
scrape_configs:
  - job_name: checkout-legacy
    metrics_path: /metrics
    static_configs:
      - targets:
          - legacy-checkout.example.invalid:8080
    metric_relabel_configs:
      - source_labels: [code]
        regex: '(.+)'
        target_label: status
        replacement: '$1'
        action: replace
      - regex: 'code'
        action: labeldrop
```

**Apply this example only in a job dedicated to the legacy exporter**, after confirming no other metrics in that job need `code`. These rules apply to **all samples in the job**, not just `checkout_requests_total`. You can narrow scope with `__name__` or separate scrape jobs. Once the new exporter emits `status`, a `replace` rule could overwrite `status` with old `code` values—never apply blindly during a rolling rollout.

**Collision risk:** if two series differ only by `code`, dropping `code` without ensuring `status` preserves uniqueness merges them into one output identity. If an exporter emits **both old + new series**, mapping both to one identity can cause duplicate/out-of-order ingestion. Test output label uniqueness before enabling.

### 6.5. Never Assume `labeldrop` Is a Safe Migration

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: '(instance|pod|cluster)'
```

This is an example **not to apply** merely to cut cardinality. Dropping identifying labels merges series across targets; moreover, Prometheus-generated `up` is not affected by `metric_relabel_configs` in the same way as exporter samples. Use aggregated recording rules or better attribution design instead of destroying raw identity.

### 6.6. `honor_labels` and Exported Labels

When an exporter emits `job` or `instance` colliding with Prometheus target labels:

- `honor_labels: false` (typical default): conflicting exporter labels are renamed to `exported_job`/`exported_instance`, keeping target labels.
- `honor_labels: true`: retains exporter labels on conflict and drops the target's conflicting labels.

Changing `honor_labels` can alter **series identity across the entire target**, not just one metric—especially critical with federation/Pushgateway and `job`/`instance` joins. Inspect before/after labels via the Targets API and sample queries rather than assuming unchanged metric names imply continuous history.

### 6.7. Distinguishing `external_labels` from Local Query Labels

`global.external_labels` are normally attached when Prometheus communicates externally (remote write, federation, Alertmanager). They **do not mean labels automatically exist on every local stored series in instant PromQL**. Changing `external_labels.cluster`/`replica` can affect:

- HA dedup/grouping at the remote backend.
- Cross-cluster federation identity.
- Alert routing and grouping.
- Downstream tenant chargeback or cluster selectors.

Conversely, local Prometheus dashboard queries might not change as expected. Verify at the **exact query/backend vantage point**, not just by reading `external_labels` in YAML.

### 6.8. Cardinality Is the Product of Independent Dimensions

Suppose Checkout has:

```text
50 instances
10 route templates
5 HTTP status values
4 methods
```

If all combinations are active, series count for one Counter:

```text
50 × 10 × 5 × 4 = 10,000 series
```

Adding `tenant` with 20 values raises the upper bound to:

```text
10,000 × 20 = 200,000 series
```

Not every combination necessarily occurs; this is an **upper bound when labels are independent and all combinations receive data**. Yet a single high-cardinality label can multiply ingestion/storage/remote-write costs.

### 6.9. Classic Histograms Multiply Cardinality Further

If each label combination has a classic histogram with **10 finite bucket boundaries**, the metric family has:

```text
10 finite bucket series
1 +Inf bucket
1 _sum
1 _count
= 13 series per combination
```

Across 10,000 combinations, that is roughly **130,000 series**; adding 20 tenant values can reach 2.6 million series depending on actual metrics/label sets. Exemplars do not count as regular label series, yet carry their own storage/tracing requirements.

**Changing `route` from a route template to raw URL/order ID is a data-quality incident**, not an improvement in metric granularity.

### 6.10. Privacy and Dynamic Labels

Never add the following values to metric labels:

```text
user_id
email
session_id
request_id
raw_url_path_with_order_id
access_token
```

They inflate cardinality and can leak data through Prometheus HTTP APIs, dashboards, remote write, and snapshots/backups. Request-identifying attributes belong in privacy-governed logs/traces, not time-series Prometheus labels.

### 6.11. Checklist for a Label Migration

1. Are old/new keys and value sets documented in a contract?
2. Do any series collide after dropping/renaming?
3. Are all selectors, `sum by/without`, joins, and templates tested?
4. Does it increase labels/series/samples per scrape?
5. Do `instance`/`job`/`cluster`/`namespace` still uniquely identify targets?
6. Did Alertmanager grouping/routing/silence labels change?
7. Did federation/remote-write HA dedup identities change?
8. Is any user PII entering labels?
9. Can the producer be rolled back while old/new schemas coexist?

## 7. Unit, Type, and Histogram Migration: Do Not Disguise Them as Renames

### 7.1. Example: Converting Milliseconds to Seconds

Old metric:

```text
checkout_request_duration_milliseconds_sum 250000
checkout_request_duration_milliseconds_count 1000
```

Average latency:

```text
250000 ms / 1000 requests = 250 ms = 0.25 seconds
```

New metric:

```text
checkout_request_duration_seconds_sum 250
checkout_request_duration_seconds_count 1000
```

**Do not** merely rename `milliseconds` to `seconds` while keeping numeric value 250000. Values would be off by 1,000×, triggering p95 alerts or corrupting SLOs.

### 7.2. When Can a Recording Rule Convert Units?

For sum/count:

```promql
rate(checkout_request_duration_milliseconds_sum[5m]) / 1000
```

yields seconds/second; denominator:

```promql
rate(checkout_request_duration_milliseconds_count[5m])
```

keeps requests/second. Ratio:

```promql
(
  rate(checkout_request_duration_milliseconds_sum[5m]) / 1000
)
/
rate(checkout_request_duration_milliseconds_count[5m])
```

returns **seconds/request** when input semantics hold. However, never name a **rate** recording rule like a raw Counter ending in `_seconds_sum`; recording rule names must clearly reflect operations and aggregation levels.

### 7.3. Classic Histogram Buckets Cannot Change Units via Simple Rename

```text
Old: checkout_duration_milliseconds_bucket{le="100"} 500
New expected: checkout_duration_seconds_bucket{le="0.1"} 500
```

`le` is a **string label** representing the numeric upper bound; renaming the metric does not change label values. If querying:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_milliseconds_bucket[5m])
  )
)
```

the output is in **milliseconds**. You can divide the final quantile result by 1000 to display seconds:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_milliseconds_bucket[5m])
  )
) / 1000
```

You cannot simply rename the metric and pretend `le="100"` means 100 **seconds**. Moving raw histograms to seconds requires the SDK/exporter to emit the proper bucket boundaries and metadata.

### 7.4. Changing Bucket Boundaries Changes Accuracy

Example SLA at 300ms. Old schema buckets `0.1s, 0.3s, 0.5s`; new schema only `0.2s, 0.8s, 2.0s`. Even with identical request counts, `histogram_quantile` p95 shifts due to **linear interpolation** across wider buckets.

Comparing "old p95 = 290ms, new p95 = 410ms" does not mean real latency worsened if the histogram schema changed. Therefore:

- Maintain a dual-publish period if feasible without overload.
- Benchmark against raw latency distributions in test environments.
- Estimate bucket error rather than treating old/new p95 as the exact same instrument.
- Verify aggregations preserve the classic histogram `le` label.

### 7.5. Native Histogram Migration

Moving classic → native histogram changes **sample type and query capabilities**, not just metric suffixes:

- Backend/Prometheus/Grafana/remote write must support native histograms at matching versions.
- Functions like `histogram_quantile` and `rate` have different semantics with native inputs and mixed float/histogram ranges.
- Mixed queries may drop samples/series with warning annotations.
- Data retention/schema transitions can create visual discontinuities.

Run compatibility tests on a representative dataset, inspecting query API warnings, Grafana panels, and remote backends before retiring classic histograms. Never assume native histograms keep every old dashboard working unchanged.

### 7.6. Counter ↔ Gauge Are Incompatible Under the Same Name

`rate()` is built for Counters and includes reset correction. If an SDK converts a cumulative Counter into a "requests in the last minute" Gauge while keeping `_total`:

```promql
rate(checkout_requests_total[5m])
```

produces meaningless results; PromQL does not enforce metadata across all query paths. Assign a new metric name/type and update calculations/alerts with source tests.

### 7.7. A Safe Rule of Thumb

**Does the new data share the same meaning, unit, and emission semantics?**

- If yes: a rename with a transitional compatibility alias may work.
- If no: treat it as a **semantic version change**, test numerics, and mark the transition boundary; never mislead users with a new metric name backed by incompatible numbers.

## 8. Changing `scrape_interval`: Assessing Resolution, Data, `rate()`, and Latency

### 8.1. Scrape Cadence Is Part of the Data Contract

`scrape_interval` governs how often Prometheus schedules scrapes for each target. In config:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-api-metrics.example.invalid:8080
```

Job-level `scrape_interval=60s` overrides global 15s. `evaluation_interval=30s` still controls default rule evaluation and **does not automatically become 60s**. Also, `scrape_timeout` must be ≤ the effective interval.

In Prometheus Operator, `Prometheus.spec.scrapeInterval` sets the default, while `ServiceMonitor.spec.endpoints[].interval`/`PodMonitor.spec.podMetricsEndpoints[].interval` override per endpoint; inspect generated config/runtime instead of reading Helm values alone.

### 8.2. Theoretical Daily Scrape Count

For a target running all day:

```text
15s scrape:  86,400 / 15 = 5,760 times/day
30s scrape:  86,400 / 30 = 2,880 times/day
60s scrape:  86,400 / 60 = 1,440 times/day
120s scrape: 86,400 /120 =   720 times/day
```

Changing 15s → 60s cuts **scrape count to 1/4**. This is theoretical for an always-up target, excluding scrape failures, restarts, clock jitter, or SD churn.

If each scrape returns 5,000 samples from one target:

```text
15s: 5,000 / 15  ≈ 333.33 samples/s
60s: 5,000 / 60  ≈  83.33 samples/s
```

Ingest drops by ~**75%** assuming constant samples per scrape. Users must accept coarser samples and adjustments to window-based queries/alerts.

### 8.3. Missing Points Between Scrapes Are Not "0"

```text
Time (s):     0   15  30  45  60  75  90  105 120
Before 15s:   ●    ●   ●   ●   ●   ●   ●   ●   ●
After 60s:    ●            ●               ●
```

Prometheus does not interpolate timestamps at 15/30/45 when moving to 60s scrapes. An instant query between scrapes fetches the latest non-stale sample within lookback, making Gauge lines appear **flat** between scrapes; that does not mean the real value stayed constant.

Distinguish:

- **Sampling cadence:** actual ingested samples.
- **PromQL evaluation step:** timestamps evaluated by `query_range`/Grafana.
- **Range window:** samples aggregated by `rate`/`avg_over_time`.
- **Rule evaluation cadence:** how often expressions are evaluated.

Changing one does not automatically alter the others.

### 8.4. `rate()` Needs at Least Two Samples in the Range

`rate(v[window])` uses Counter samples inside the range vector to estimate per-second increase, handling resets and extrapolation. If only one valid sample exists, **no rate can be computed** for that series.

Assuming steady 60-second scrapes:

| Range Window | Typical Samples (No Errors) | Consequence |
| --- | --- | --- |
| `[1m]` | ~1 sample with left-open, right-closed window | `rate` usually empty |
| `[2m]` | ~2 samples | May compute, yet brittle under jitter/missed scrapes |
| `[4m]` | ~4 samples | More resilient than 1m, depending on use case |
| `[5m]` | ~5 samples | More headroom for brief gaps |
| `[15m]` | ~15 samples | Smoother, slower to react to spikes |

These are **approximations on uniform data**, not guarantees for every query timestamp. Specifically, PromQL range windows typically **exclude samples on the exact left boundary**; scrape jitter, missed scrapes, and exporter timestamps alter point counts.

### 8.5. `[1m]` Windows After Switching to 60s Scrape: Classic No Data Bug

Before change:

```promql
rate(checkout_requests_total[1m])
```

With 15s scrapes, 1 minute holds ~4 samples—plenty for `rate()`. After moving to 60s, a 1-minute window typically holds **one sample** → `rate()` returns an empty vector even with exporter and scrape `up=1`.

Fix direction:

```promql
rate(checkout_requests_total[5m])
```

However, **review alert sensitivity**: a 5m window smooths spikes and may miss brief error bursts. Never blindly replace `[1m]` with `[5m]` everywhere without re-evaluating SLOs/latency.

### 8.6. The 4× Rule Is a Heuristic, Not a Law

Given scrape interval S, choosing a range window of at least ~**4× S** for dashboard `rate()` helps avoid sparse samples and boundary alignment issues. However:

- If an exporter misses scrapes, 4× S can still drop to 1 sample.
- Alerts catching short spikes may need a **faster** scrape interval, not an ever-wider window.
- Low-traffic Counters may use wider windows for smoother curves at the cost of slower reaction.
- Recording rule evaluation or high-latency targets may need extra headroom.

Use **baseline scrape success, jitter, rule evaluation timing, and SLO requirements** to select windows rather than one rigid formula for every service.

### 8.7. `irate` and `increase` Are Affected Too

`irate(v[5m])` uses the last two samples, suited for volatile graphs yet **jitter-sensitive**; moving 15s → 60s widens the spacing between those two points, so the "instantaneous rate" effectively averages over a longer span.

`increase(v[5m])` estimates Counter increase over 5 minutes with extrapolation; changing cadence and missing samples increase estimation uncertainty. Do not treat `increase` as raw last minus raw first when analyzing resets/edge extrapolation.

For per-instance Counters, always compute `rate` before aggregation:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

### 8.8. Gauges Can Miss Spikes

Example 20-second CPU spike between scrapes:

```text
t=0s:   CPU 15%
t=20s:  CPU 95% (spike starts)
t=40s:  CPU 15% (spike ends)
t=60s:  CPU 15%
```

With 60s scrapes at 0s/60s, Prometheus **never sees the spike**. `max_over_time(cpu_usage[5m])` inspects only **collected** samples and cannot recover missed peaks. Detecting 20-second spikes cannot be "fixed in PromQL" after coarse sampling.

### 8.9. Detection Latency Can Increase

An outage occurring right after a successful scrape appears only around the next scrape cycle. Moving 15s → 60s increases **worst-case scrape-cadence detection delay** by roughly 45 seconds, before adding exporter, rule evaluation, `for`, and alert delivery delays.

This is not a hard SLA or sole upper bound on E2E latency because of jitter, scrape failures, rule scheduling, query windows, and Alertmanager grouping.

### 8.10. `scrape_timeout` Must Not Exceed `scrape_interval`

Before:

```yaml
scrape_interval: 30s
scrape_timeout: 10s
```

Lowering interval to 5s while keeping timeout 10s:

```yaml
scrape_interval: 5s
scrape_timeout: 10s
```

is invalid and rejected by Prometheus/`promtool`. Changing scrape cadence requires reviewing timeouts, exporter latency, API rate limits, and overload risk.

### 8.11. Higher Scrape Frequency Affects More Than TSDB Size

Changing scrape 60s → 15s:

- HTTP requests/exporter CPU rise ~4× if each scrape is identical.
- Samples/s, WAL writes, and remote write volume rise ~4×.
- Per-scrape `sample_limit` does not necessarily change, yet total throughput and TSDB head churn climb.
- Rule/query engines scan more samples per window and need more CPU/memory.
- Network/Service Mesh/Gateways see higher request rates and potential rate-limiting.

An endpoint taking 8 seconds to render cannot sustain 5-second scrapes; shortening intervals does not improve quality if exporters queue or time out.

## 9. Grafana: `$__rate_interval`, Step, Min Interval, and Dashboards After Cadence Changes

### 9.1. Two Distinct Grafana Concepts

| Setting | Where Applied | Role |
| --- | --- | --- |
| Data source **Scrape interval** | Grafana Prometheus data source | Input used to estimate the window for `$__rate_interval` |
| Per-query **Min step** | Query editor/panel | Can override the scrape interval input of the rate variable |
| Dashboard **Min interval** | Panel/time-series query | Lower bound on query step resolution, not necessarily scrape interval |
| `$__interval` | Grafana variable | Step/resolution derived from time range, max data points, and panel width |
| `$__rate_interval` | Grafana variable | Range window suited for `rate`/`increase` |
| Prometheus `scrape_interval` | Prometheus/Operator | Actual target scraping cadence |

Changing a Prometheus job to 60s while Grafana still assumes 15s is a **datasource metadata mismatch**, not TSDB corruption.

### 9.2. Current Grafana Formula

Per Grafana docs:

```text
$__rate_interval = max($__interval + scrape_interval, 4 × scrape_interval)
```

Example:

```text
Prometheus actual scrape interval = 60s
Grafana $__interval              = 30s
Candidate 1                      = 30 + 60 = 90s
Candidate 2                      = 4 × 60 = 240s
Result $__rate_interval          = 240s = 4m
```

If the datasource is still configured as 15s:

```text
max(30 + 15, 4 × 15) = max(45, 60) = 60s
```

Grafana queries:

```promql
rate(checkout_requests_total[1m])
```

and may return No Data even while 60-second scraping is healthy.

### 9.3. Practical Recommendation

In Grafana panels:

```promql
sum by (service) (
  rate(checkout_requests_total{service="checkout"}[$__rate_interval])
)
```

When a Grafana data source serves jobs with differing cadences, align the panel's scrape interval via **per-query Min step** or configure datasources by dataset characteristics. Never assume a single `$__rate_interval` derived from 15s covers 60s exporters.

### 9.4. `$__rate_interval` Cannot Be Used in Prometheus Recording Rules

It is a **Grafana-interpolated variable** not understood by the Prometheus rule engine:

```promql
rate(checkout_requests_total[$__rate_interval])
```

in standalone Prometheus rule YAML. Use a chosen, tested **literal duration**:

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
```

With 60s scrapes, a 5m window holds ~5 samples under steady cadence; still validate against missed scrapes, jitter, and delayed samples, especially for P0 alerts.

### 9.5. What to Check When a Panel Shows "No Data" After Cadence Changes

1. Is Prometheus `up=1` and are raw `checkout_requests_total` samples present?
2. Is the Grafana panel querying the old metric name?
3. Does the panel hardcode `[1m]` inside `rate()`?
4. What duration did `$__rate_interval` expand to in Query Inspector?
5. Do data source Scrape interval/Min step match the real job?
6. Are range/step/max data points and dashboard refresh delaying evaluation?
7. Does the panel use a remote backend datasource with scrape semantics differing from local?

Do not rush to add `or vector(0)` to hide errors, as No Data may signal a broken migration contract.

### 9.6. Grafana Alerting Does Not Always Match Prometheus Alert Rules

Grafana-managed alerting has its own query model, evaluation interval, pending period, no-data handling, and notification routing; never assume changing Prometheus scrape interval fixes Grafana rule configs automatically.

Check:

- Rule scheduler/evaluation groups in Grafana.
- Alert No Data / Error policies.
- Query labels/scope and data source.
- `rate` windows, reducer logic, thresholds, and sustain duration.
- Contact points/policies unaffected by label grouping shifts.

Do not assume `No Data = OK` or `No Data = ALERTING` fits every metric; decide by SLO and risk profile.

## 10. How `evaluation_interval`, Alert `for`, and Rule Dependencies Differ from Scrape Cadence

### 10.1. One Timeline, Four Clocks

```text
Application metric update:       continuous or event-driven
Prometheus scrape every:         60s
Recording rule evaluation every: 30s (or group override)
Alert for-duration:              5m
Alertmanager group_wait:         independent configuration
```

Key takeaway: changing `scrape_interval` does not automatically change `evaluation_interval`, `for`, or Alertmanager routing timers.

### 10.2. Example: Detecting a Scrape Failure

Alert:

```yaml
groups:
  - name: checkout-targets
    interval: 30s
    rules:
      - alert: CheckoutMetricsDown
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
```

At 15s scrapes, `up=0` appears within ~15s of a new failure. At 60s scrapes, the first `up=0` arrives later. The alert still requires **2 minutes of sustained true evaluations** before firing; total latency increases, though not trivially `2m + 60s` in all cases.

### 10.3. Pending State Can Reset When the Expression Goes Empty

If an alert uses:

```promql
rate(checkout_requests_total[1m]) == 0
```

and scraping slows from 15s → 60s, `rate` may turn empty due to lacking two samples. The alert **will not transition to firing after `for`** because the condition is not continuously true. It does not "wait a little longer."

Never interpret "alert not firing" as "service healthy" when rule inputs are missing. Maintain separate monitoring for scrape health, rule evaluation errors, and metric freshness.

### 10.4. Recording Rules Can Emit Sparser or Empty Output

Rule:

```yaml
- record: service:checkout_requests:rate1m
  expr: sum by (service) (rate(checkout_requests_total[1m]))
```

becomes empty if 60s scrapes fail to supply enough samples in the window. Downstream alerts:

```promql
service:checkout_requests:rate1m > 500
```

can silently stop working with zero syntax errors. During migration, provide a **new recording rule whose operation name matches the window**, rather than silently rewriting `rate1m`'s expression to `rate5m`.

### 10.5. Changing Evaluation Interval Alters Recording Rule Latency and Sample Counts

Evaluating a recording rule every 30s yields ~2,880 output samples/day/series; changing to 2m yields ~720 samples/day/series. Querying:

```promql
rate(service:checkout_requests:rate5m[2m])
```

already makes no sense (taking `rate()` of a Gauge-like "request rate" metric) and becomes riskier after changing evaluation intervals. Never confuse **rate of a rate** with request throughput. Consumers must respect the recording rule's metric type and range alignment.

### 10.6. Intra-Group Rules vs. Cross-Group Dependencies

Rules within the **same group** execute sequentially in order at a shared evaluation timestamp. Different groups may run in parallel and carry **no guarantee of dependency execution order**.

Example:

```yaml
groups:
  - name: checkout-base
    interval: 1m
    rules:
      - record: service:checkout_requests:rate5m
        expr: sum by (service) (rate(checkout_requests_total[5m]))
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHighTraffic
        expr: service:checkout_requests:rate5m > 500
        for: 5m
```

Do not assume the second group always sees the **same-tick** output of the first group. If migration changes evaluation cadence/offsets, check staleness and ordering—consider placing dependent rules in the same group or accounting for measured lag.

### 10.7. Remote Ingest Delay and Rule Query Offset

If metrics reach TSDB with delay (remote write receivers, long-term query backends), rules may evaluate before new samples arrive. Prometheus supports `rule_query_offset`/group `query_offset` depending on version to evaluate further back in time.

Do not treat query offset as a magic fix: it alters timeliness and how alerts view data; define data freshness SLAs, measure ingest delay, and test query windows.

### 10.8. Alerts and Silences Have Identity Too

Adding/dropping labels on alert output (e.g., `team`, `cluster`, `service`) alters grouping, fingerprints, and Alertmanager silence/inhibition matching. Even if `expr` stays valid:

- A silence matching `team="checkout"` may stop applying.
- Notification policy may fall back to the default receiver.
- Alerts sharing a root cause may split into separate groups.
- A pending alert may be treated as a new alert instance when its label set shifts, affecting state transitions.

Therefore, alert label migrations require review with on-call/Alertmanager owners, **not only data pipeline owners**.

## 11. Budgeting Series, Sample Ingestion, WAL, and Remote Write Before Changes

### 11.1. Calculating Total Samples/Second for a Job

Let:

```text
N = number of target instances
S = post-metric-relabeling samples per target per scrape
I = scrape interval in seconds

samples_per_second ≈ N × S / I
samples_per_day    ≈ N × S × 86,400 / I
```

Assumes stable targets and constant samples/scrape. In reality, histogram bucket counts, metric relabeling drops, scrape failures, series churn, exemplars/native histograms, and heterogeneous jobs apply.

### 11.2. Cost Calculation Example: 15s → 60s

Assume:

```text
N = 500 targets
S = 2,000 samples/target/scrape
I_old = 15s
I_new = 60s
```

Before:

```text
500 × 2,000 / 15 ≈ 66,666.7 samples/s
66,666.7 × 86,400 ≈ 5.76 billion samples/day
```

After:

```text
500 × 2,000 / 60 ≈ 16,666.7 samples/s
16,666.7 × 86,400 ≈ 1.44 billion samples/day
```

A 75% reduction in **sample ingestion rate** if assumptions hold. However:

- **Active series in Head** may stay near 500 × 2,000 = 1 million, not drop 75%.
- Queries like `rate[1m]` may lose data.
- Scrapes succeed, yet Grafana/SLO visibility lags further.
- WAL/block compression and remote write payloads do not scale strictly linearly per sample in all cases.
- Series churn and metadata affect actual footprint/cost.

**Never equate samples/s with active series or disk bytes.**

### 11.3. Dual-Publish Can Reverse Cadence Savings

If each target rises from 2,000 to 4,000 samples by emitting both old and new during dual-publish:

```text
500 × 4,000 / 60 ≈ 33,333.3 samples/s
```

Still below 66,667 samples/s prior to the cadence change, yet **twice** the 16,667 expected for new-only. If renaming while keeping a 15s interval:

```text
500 × 4,000 / 15 ≈ 133,333.3 samples/s
```

doubling ingestion and potentially exceeding CPU/WAL/remote-write budgets.

### 11.4. Per-Target `sample_limit` Is Not a Total Ingest Budget

If each target emits 12,000 samples during dual-publish while the job sets:

```yaml
sample_limit: 10000
```

the **entire target scrape can fail**, rather than ingesting the first 10,000 samples. This is an especially dangerous trap: attempting safe dual-publish compatibility ends up **dropping both old and new metrics** by tripping a guardrail.

Measure:

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

along with `body_size_limit`, label count/length limits, and exporter render time/CPU. Limit applicability varies by schema/version; never assume every backend enforces them identically.

### 11.5. Active Series and Churn

Metrics to watch:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

During migration, four sets can coexist:

1. Active old series.
2. Active new series.
3. Retired old series still lingering in Head/storage until staleness/compaction.
4. New series with altered label cardinality.

Thus peak RAM during rollout can rise **before** old data ages out of Head. Do not treat a lower calculated `samples/s` as a guarantee of immediate RAM savings.

### 11.6. WAL/Remote Write Queues and Backends

When metric names/labels change:

- WAL records new identities.
- Remote write sends new sample series to receivers.
- Backend indexes must absorb new label sets; churn and compaction can climb.
- Queues/shards/retries may build backlogs during dual-publish.
- Long-term queries must bridge old/new schemas; query frontend cache keys/labels may be affected.
- HA replicas may continue emitting both schemas for varying durations.

If the environment includes remote write receivers/OTLP, also evaluate **temporality semantics, resource attributes, and tenant/cluster labels** instead of treating local scrape metrics as total ingestion.

### 11.7. Building a Change Budget

| Budget | Baseline | Canaries | Peak Dual-Publish | After Cleanup |
| --- | --- | --- | --- | --- |
| Targets | 500 | 500 | 500 | 500 |
| Samples/target | 2,000 | 2,000–4,000 | 4,000 | 2,000 |
| Scrape interval | 15s | 15s/60s | 60s | 60s |
| Samples/s | 66,667 | Measure | 33,333 | 16,667 |
| Head series | Measure | Measure | Likely higher | Measure |
| Exporter scrape duration | Measure p95 | Measure p95 | Measure p99 | Measure p95 |
| Rule evaluation time | Measure | Measure | Measure | Measure |
| Remote write pending/lag | Measure | Measure | Measure | Measure |
| Data freshness | Measure | Measure | Measure | Measure |

Numbers are **planning templates**; acceptance requires real measurements from the same Prometheus shard, traffic profile, deployment window, and sampling window.

### 11.8. Why Slowing Cadence Does Not Solve Label Explosion

A new `user_id` label can spawn millions of series on a single target. Even scraping 4× slower, Prometheus still indexes all those series and the exporter may stall rendering responses. The root fix is **eliminating unbounded-cardinality labels**, not lengthening scrape intervals to lower samples/s.

## 12. Before-and-After Measurement and Data-Driven Gates

### 12.1. Comparisons Must Share the Same Scope

If pre-rollout queries hit Prometheus replica A and post-rollout hit replica B with different jobs/tenants, results are incomparable. Match:

```text
cluster / namespace / job / service / instance
Prometheus replica/shard
query backend and datasource
time range, step, window
traffic profile/deploy versions
scrape interval and evaluation interval
```

### 12.2. Counting Raw Metric Series per Schema

```promql
count(
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count(
  checkout_requests_total{service="checkout"}
)
```

**Important:** `count()` counts **active instant-vector series at query time**, not all historical series in TSDB and not raw HTTP requests.

By stage:

- Old-only: old count > 0, new count = 0.
- Dual: both counts > 0, yet verify **label identity/value equivalence**.
- New-only: new count > 0, old count drops/empties after staleness.

Never interpret `count() = 0` as "historical series were deleted."

### 12.3. Comparing Request Rates Without Double Counting

Run **two separate expressions**:

```promql
sum by (service) (
  rate(checkout_http_requests_total{service="checkout"}[5m])
)
```

```promql
sum by (service) (
  rate(checkout_requests_total{service="checkout"}[5m])
)
```

Once dual-publish covers the identical target set, relative difference is:

```text
relative_diff = |new_rate - old_rate| / max(|old_rate|, ε)
```

Choose `ε` per traffic/unit policy; never pick an epsilon so tiny that near-zero traffic produces infinite percentages. At zero traffic, check **absolute difference** and confirm both series exist.

During a partial canary where only some Pods emit the new metric, comparing service-wide rates is invalid; **scope to the same canary instances** or coalesce per identity.

### 12.4. Comparing Labels and Identity Coverage

To spot missing instances:

```promql
count by (service, instance) (
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count by (service, instance) (
  checkout_requests_total{service="checkout"}
)
```

If old covers 20 instances while new covers 3, that may be normal during canary. If new still covers only 3 once fully migrated, the gate must FAIL.

Differing label keys `code`/`status` require verified normalization/query logic; never inspect counts alone while ignoring raw label values.

### 12.5. Detecting Metric Absence

```promql
absent(checkout_requests_total{service="checkout"})
```

alerts when **zero** new metric series match that selector, yet cannot catch one missing instance while others still report. Use expected-target inventories/source labels or compare matching keys against old-schema sources.

### 12.6. Comparing Dashboard Outputs Against Guardrails

Evaluate before/after panels for:

- Non-empty?
- Correct label shape (`service`/`route`/`status`/`cluster`)?
- Accurate units/axes/legends?
- Data freshness matching scrape cadence?
- Numeric delta within owner-approved tolerance?
- Do peak p95/99, error ratio, or burn rate shift due to semantic changes?
- Are query cost/latency and cardinality within budget?

A screenshot of a pretty chart is insufficient; inspect **raw query results and datasources**.

### 12.7. Query Stats and Performance Gate

Prometheus HTTP API:

```http
GET /api/v1/query
GET /api/v1/query_range
GET /api/v1/targets
GET /api/v1/status/config
```

Where supported, `stats=true` exposes query duration/sample counts. Never run full-TSDB historical scans just to "count everything"; scope by service/cluster and bounded time in authorized staging/read-only environments.

### 12.8. Do Not Confuse Metric Renames with Real Traffic Shifts

If request rate jumps from 100/s to 300/s during a flash sale, old and new rates will differ if compared across **different timestamps**. Prefer dual-publishing and comparing **same instance, same timestamp**; without dual-publish, use independently measured synthetic traffic in staging and document comparison limits.

### 12.9. PASS / FAIL / NOT TESTED Rule

A migration requires **evidence**:

```text
P0 alerts match new labels:        PASS/FAIL/NOT TESTED
SLO numerator/denominator:         PASS/FAIL/NOT TESTED
Grafana dashboards/variables:      PASS/FAIL/NOT TESTED
Target scrape health:              PASS/FAIL/NOT TESTED
New series coverage:               PASS/FAIL/NOT TESTED
Old/new value comparison:          PASS/FAIL/N/A/NOT TESTED
TSDB Head/remote write budget:     PASS/FAIL/NOT TESTED
Security/privacy label review:     PASS/FAIL/NOT TESTED
Rollback rehearsal:                PASS/FAIL/NOT TESTED
```

Never treat "no one complained" as PASS; most monitoring failures are **silent data loss**.

## 13. Federation, Remote Storage, OTel, and Autoscaling: Consumers Beyond Grafana

### 13.1. Federation `match[]` Can Stop Receiving Series

A federating Prometheus:

```yaml
scrape_configs:
  - job_name: checkout-federate
    metrics_path: /federate
    params:
      'match[]':
        - '{__name__="service:checkout_requests:rate5m",cluster="east"}'
    static_configs:
      - targets:
          - source-prometheus.monitoring.svc:9090
```

If the source renames the recording rule or `cluster` label, the federation selector turns empty even while `/federate` returns HTTP 200. Do not update only upstream panels; inspect **downstream federation jobs/configs**.

### 13.2. Remote Write Labels Affect Multi-Tenant Identity

When changing `cluster`, `tenant`, `job`, or `external_labels` on the sender:

- Receivers may treat incoming metrics as **different time series**.
- Query frontend filtering/tenant ACLs may need updates.
- HA dedup labels (e.g., `replica`/`cluster`) may break policy matching.
- Historical reports will need old/new cluster label mappings.
- You cannot expect receivers to retroactively rewrite history when sources rename labels.

In remote-write setups, **query backends can differ from local Prometheus** in retention, lookback, dedup, and caching; verify both planes.

### 13.3. OTLP/OpenTelemetry Semantic Convention Changes

An SDK/Collector upgrade can switch metric names from an older semantic convention to a newer one, e.g.:

```text
http.server.duration
http.server.request.duration
```

These illustrate common OTel migrations, yet the **final Prometheus metric name** also depends on exporter/Collector name translation, units, temporality, resource-to-label mapping, and target configuration.

To assess:

1. Record raw OTLP metric name/unit/attributes/temporality.
2. Record final Prometheus metric name/type/label set post-translation.
3. Inspect mapping configs and SDK/Collector versions.
4. Check classic/native histogram representation.
5. Verify PromQL/Grafana/SLO contracts on ingested samples.

Never assume raw Prometheus metric names automatically match an OTel semantic convention verbatim.

### 13.4. Micrometer and Spring Boot Upgrades

A new Spring Boot/Micrometer release can alter:

- Timer naming and base units.
- Tag/label conventions (e.g., route/status/exception).
- Histogram bucket publishing.
- `MeterFilter`s or registry behavior.
- `/actuator/prometheus` path, management port/security.

Even when Prometheus keeps `up=1`, metric names/labels can shift. Add **contract tests** at exporter exposition and downstream PromQL; pin dependency BOM/SDK releases per policy. Never cite `up=1` as proof of compatibility.

### 13.5. Autoscalers May Depend on Recording Metrics

An HPA custom/external metrics adapter or KEDA scaler might query:

```promql
service:checkout_queue_depth:sum{service="checkout"}
```

Renaming the recording rule or `service` label can starve the autoscaler of data or trigger fallback policies. This is an **availability/performance risk**, not merely a lost chart.

Therefore, inventories must cover **machine consumers** (autoscaling, reporting, deployment gates, security automations), not just human Grafana users.

### 13.6. API Clients, Runbooks, and Schema Registries

If an API client queries:

```http
GET /api/v1/query?query=checkout_requests_total
```

a rename breaks it just like PromQL UI panels. Maintain:

- An API/query contract owner.
- Dated deprecation notices and old→new mappings.
- Comparative tests on the same datasource/tenant.
- Version compatibility docs (metric type/unit/labels/status values).
- Updated examples in runbooks and provisioned dashboards.

**No Prometheus standard automatically notifies query consumers when a metric is renamed.** Contract governance must be engineered by the organization.

## 14. Prometheus Operator, `ServiceMonitor`, and GitOps: Edit the True Source

### 14.1. A Cadence Change Can Live at Two Levels

In native Prometheus config:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-metrics.example.invalid:8080
```

Job settings override `global.scrape_interval`. With Prometheus Operator, the source of truth spans the Prometheus CR (global default) and `ServiceMonitor`/`PodMonitor` endpoints (per-job override).

### 14.2. Example `ServiceMonitor` Moving to 60 Seconds

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: monitoring
  labels:
    release: observability
spec:
  namespaceSelector:
    matchNames:
      - shop
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 60s
      scrapeTimeout: 10s
```

This is an **illustrative manifest**. `endpoints[].port` is the **Kubernetes Service port name**, not an arbitrary raw container port. Creating a `ServiceMonitor` does not guarantee the Prometheus CR selects it: verify `serviceMonitorSelector`, `serviceMonitorNamespaceSelector`, namespaces/labels, and Operator RBAC/watch scope.

### 14.3. Target Relabeling Differs from Instrumentation Renames

Prometheus config:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace
```

This only works when the job uses Kubernetes SD producing `__meta_kubernetes_namespace`; do not copy it into `static_configs` expecting labels.

Changing:

```yaml
target_label: k8s_namespace
```

alters **all target labels**, impacting `up`, every scraped metric, recording rules, Alertmanager labels, and remote write. Thus, a `target relabeling` change usually has a **wider blast radius** than renaming one Checkout metric label in the SDK.

### 14.4. Metric Relabeling Is a Constrained Compatibility Layer

`metric_relabel_configs` runs on exporter samples **before ingestion**; it can rename `__name__` into a new metric name:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: checkout_http_requests_total
    target_label: __name__
    replacement: checkout_requests_total
    action: replace
```

It **replaces the ingested sample's name**, rather than emitting **both old and new copies** into TSDB. If legacy consumers still read the old name, this rule blinds them right after deploy even though the exporter still emits the raw old name.

If the exporter emits both old and new simultaneously, a rule renaming old to new creates **duplicate series/collisions** when label sets collide. Verify comparative data and scope only to targeted legacy jobs/versions.

### 14.5. `honor_labels` and `external_labels` Must Be Reviewed Independently

Changing `honor_labels` alters conflict resolution between exporter and target labels, shifting `job`/`instance` identity. Changing `external_labels` affects remote write/federation/alerts without necessarily appearing in local PromQL selectors. Never lump these together as "just renaming a label."

### 14.6. Helm Values Are Not Prometheus Runtime Config

A chart may specify:

```yaml
prometheus:
  prometheusSpec:
    scrapeInterval: 30s
```

while a `ServiceMonitor` endpoint specifies `interval: 60s`. On the runtime job, the effective value is typically **60s**.

Therefore, follow this sequence:

1. Review/render Helm templates or GitOps-managed manifests.
2. Validate CRD/schema with appropriate tools.
3. Verify selectors/namespace/Service ports and labels.
4. Inspect the generated Prometheus config, not just values inputs.
5. Confirm runtime via Targets API `scrapeInterval`/`scrapeTimeout`.

### 14.7. Post-Reconciliation Runtime Checks

Read-only with proper authorization:

```http
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/targets?state=active
GET /api/v1/rules
```

PromQL:

```promql
prometheus_config_last_reload_successful
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

A merged PR with `interval: 60s` while runtime still shows `scrapeInterval: 15s` may mean sync/reconcile has not run, selectors mismatched, chart values were overridden, or you are inspecting the wrong job. Never declare success just because Git YAML looks right.

### 14.8. Never Patch Generated Secrets/StatefulSets Directly to Fix a Migration

The Operator/Config Reloader regenerates configs from CRs/Helm; patching generated objects directly risks overwrites and broken rollback trails. Under GitOps, version-control the source, gate via canary/approval, and diff before applying.

### 14.9. Do Not Forget Prometheus Self-Monitoring

During changes:

- Verify `up` on Prometheus self-scrape.
- Monitor Head series, samples appended, rule evaluation duration/errors.
- Monitor WAL/storage/remote-write queues/failed samples per version.
- Monitor target counts, scrape durations, sample/body limits.
- Cross-check at least one independent synthetic monitoring source for critical services.

A migration breaking the primary monitoring stack can blind rollback visibility; critical tiers need independent telemetry/incident alerting.

## 15. Multi-Stage Migration Workflow: Prepare → Dual → Migrate → Retire

### 15.1. Workflow Diagram

```mermaid
flowchart TD
  CR["Change request<br/>name/labels/cadence contract"] --> INV["Inventory consumers<br/>baseline + risk score"]
  INV --> TEST["Contract tests + staging<br/>old/new value and label shapes"]
  TEST --> CAN["Canary 1-5% targets<br/>no P0 gaps; capacity gate"]
  CAN --> DEC{"Gates PASS?"}
  DEC -->|No| RB["Rollback to approved configuration<br/>investigate with evidence"]
  DEC -->|Yes| DUAL["Dual-publish or compatibility bridge<br/>time-limited"]
  DUAL --> MIG["Migrate rules, dashboards,<br/>SLO, API consumers"]
  MIG --> VALID["Runtime verify<br/>data, alerts, backend, cost"]
  VALID --> CUT{"All owners sign off?"}
  CUT -->|No| MIG
  CUT -->|Yes| DROP["Remove old schema<br/>after deprecation window"]
  DROP --> AUDIT["Observe, document,<br/>monitor old usage and rollback"]
```

1–5% canary sizing is **illustrative**; actual scope must cover representative labels/routes/traffic/regions while keeping blast radius small.

### 15.2. Phase 0 — Change Request and Ownership

Record:

```text
Change ID:
Metric/source owner:
Prometheus/Operator owner:
New/old names:
Old/new unit & type:
Label key/value mapping:
Scrape/evaluation interval old/new:
Critical alerts/SLO/dashboard consumers:
Remote/federation/autoscaler consumers:
Baseline query and cardinality metrics:
Canary plan:
Dual-publish duration:
Cutover and deprecation owner/date:
Rollback trigger and exact source revision:
Validation evidence:
```

For critical alerts, require sign-off from the **alerting/on-call owner**, not just the instrumentation team.

### 15.3. Phase 1 — Preflight Tests and Staging

- Verify source metric naming/type/units/label contracts.
- Test old/new exporter exposition.
- Run `promtool check config` and `check rules`.
- Run `promtool test rules` with old-only, dual-publish, new-only, and missing/stale datasets.
- Test Grafana queries/panels/variables in staging.
- Verify SLO numerator/denominator and error-budget semantics.
- Measure samples/s, Head series, sample/body limits, scrape durations.
- Test Alertmanager routing/silence label changes and autoscaler consumers where authorized.

A unit test checking parser syntax alone is insufficient: test **semantic preservation** and **zero data loss**.

### 15.4. Phase 2 — Reversible Canary

Only a subset of targets/instances emits the new schema. Required:

- A stable **rollout cohort/version** label to compare canary instances without unbounded cardinality.
- Compare raw old/new values **on the same instances** when dual-publishing.
- Document discrepancies from scrape timestamp alignment, counter resets, or type conversion.
- Monitor P0 alerts across **both non-canary and canary** to avoid blind spots.
- Monitor exporter render time, Prometheus scrape health, samples/target, Head/remote write.
- Prepare exact rollback revisions and commands beforehand.

A low-traffic canary may not exercise rare routes/status codes. Supplement with authorized synthetic test traffic in staging.

### 15.5. Phase 3 — Bounded Compatibility Bridge

Options:

1. **Dual-publish in SDK/exporter:** same values/semantics, two names; raises samples/cost.
2. **Metric relabeling:** normalize into **one** schema pre-ingest without duplicating.
3. **Recording rule compatibility:** coalesce old/new into an intermediate metric with tested keys/scope.
4. **Consumer query migration:** update consumer queries once new data flows.
5. **Gateway/query frontend translation** if backend-supported, managing history/semantics carefully.

Pick **one source of truth per granularity** and set an end date for the bridge. Never sum raw old + new when both measure the same requests.

### 15.6. Phase 4 — Migrate Consumers with Evidence

Suggested order:

| Priority | Consumer | Mandatory Verification |
| --- | --- | --- |
| 1 | P0 alerts and alert routing | Non-empty + firing tests + silence/routing |
| 2 | SLO/burn-rate recording rules | Units, numerator/denominator, no double counting |
| 3 | Autoscaling/critical automation | Metrics API continuity, fallback |
| 4 | On-call dashboards | Variables/legends/time ranges/freshness |
| 5 | Historical reports/remote consumers | Old/new mapping and retention |
| 6 | Ad-hoc queries/docs | Deprecation notice and updated examples |

Order is a **governance guideline**, not universal; an autoscaler guarding production availability may need to precede SLO dashboards.

### 15.7. Phase 5 — Go/No-Go Gate

Example cutover acceptance criteria:

```text
P0/P1 alerts:       all validated / no missing series
SLO rates:          within agreed numerical tolerance
Canary coverage:    expected target/route/status combinations present
Scrape health:      no new persistent DOWN targets
Samples per scrape: within sample_limit with headroom
TSDB Head/remote:   within memory/lag budgets
Grafana:            no new No Data on critical panels
Security:           no new PII/high-cardinality labels
Rollback:           approved revision and owner available
```

Never turn examples into blind mechanical thresholds like "<2% on everything" without specific SLOs and baselines. For Counter traffic, compare identical cohorts/windows; for latency histograms, account for bucket/unit error.

### 15.8. Phase 6 — Deprecate and Remove Legacy

Retire the old metric only when:

- Owners of every critical consumer confirm migration.
- Query/audit logs (if available under privacy rules) show old usage has dropped/ceased.
- New-only CI/staging fixtures pass.
- Historical dashboards have a plan for the old schema period or transition annotations.
- P0 alerts and backup observability are intact.
- Rollback window and compatibility restoration steps are recorded.

Never rely solely on visible dashboards: a monthly cron report or rarely triggered autoscaler may still depend on the old metric.

### 15.9. Phase 7 — Post-Change Review

After cleanup, re-measure:

- Did samples/s and active series drop as projected?
- Did the old metric stop actively ingesting while history remains within retention?
- Are recording rules free of errors or gaps?
- Do Grafana variables and SLO queries use the right labels/units?
- Are remote write/HA backends free of duplicate series or unexpected costs?
- Did any incidents or manual rollbacks reveal missing test coverage?

Record old/new mapping, deprecation date, and change record links in runbooks so on-call can handle historical queries.

## 16. Rollback and Signal Recovery: Reverting Config Does Not Invert TSDB History

### 16.1. Four Distinct Rollback Scenarios

| Failing Change | Immediate Recovery | Not Automatically Restored |
| --- | --- | --- |
| Exporter stopped old metric too early | Re-enable old metric/dual-publish | Old metric samples missed during the gap |
| Relabel rename caused series collision | Roll back metric relabel and isolate job | Bad/duplicate historical data already written |
| Scrape 15s → 60s broke `rate[1m]` | Revert interval to 15s or review/fix queries | Unsampled points skipped at 60s cadence |
| `team`/`cluster` label change broke routing | Restore contract/rules and Alertmanager routes | Missed notifications or mismatched silences |

**Rollback restores future collection paths; it is not a full "undo" on historical data.**

### 16.2. Why Rolling Back the Exporter First Can Cause No Data

Suppose:

```text
T0: exporter old-only; dashboards use old
T1: exporter dual; dashboards switched to new
T2: exporter new-only
T3: new exporter breaks; rolled back straight to old-only
```

If dashboards already switched completely to new, rolling back at T3 leaves them empty. Plan a **version compatibility matrix**:

| Exporter | Old-Only Consumer | Compatibility Consumer | New-Only Consumer |
| --- | --- | --- | --- |
| Old-only | PASS | PASS if old fallback works | **FAIL** |
| Dual-publish | PASS | PASS if no double counting | PASS |
| New-only | **FAIL** | PASS if new branch works | PASS |

Therefore, **rolling the exporter back to a verified dual-publish version** can be safer than jumping straight to old-only, depending on the environment. Identify supported artifacts and bridge costs ahead of time.

### 16.3. Rolling Back Cadence Also Impacts Rules

If Prometheus scraping moved to 60s and recording rule `rate[1m]` changed to `rate[5m]`, rolling scrape interval back to 15s means:

- `rate[5m]` still works, yet reacts slower than the legacy rule.
- If the record name changed from `rate1m` to `rate5m`, consumers may need to revert or stay on the new name.
- TSDB still holds 60s-spaced samples from before rollback.
- Grafana datasource Scrape interval/Min step may still be 60s and need review.

Do not assume reverting `scrape_interval` restores **all pre-migration semantics**.

### 16.4. Never Delete TSDB/PVC to "Reset a Rename"

Schema changes create new series, **never a valid reason to wipe local TSDB**. Deleting PVC/block files destroys historical data and disrupts retention, backups, and remote-write replay. History rewrites/backfills belong to dedicated data-engineering workflows, not ad-hoc deletes on a live server.

### 16.5. Explicit Rollback Triggers

Example:

```text
ROLLBACK IMMEDIATELY when:
  - P0 alert/critical SLO rule returns no data
  - target scrape DOWN due to sample/body limit after dual-publish
  - new schema silently undercounts by > agreed tolerance
  - unexpected cluster/tenant label collision or PII exposure
  - rule evaluation failures/missed iterations increase beyond policy
  - remote write lag/TSDB memory threatens availability
  - autoscaler custom metrics cannot be queried reliably
```

Exact numeric thresholds must be defined by SLO/on-call owners **before deploy**, never invented mid-incident without baseline data.

### 16.6. Sample Rollback Runbook

1. Record change ID, timestamp, affected shards/targets.
2. Identify the failed gate and raw evidence (no secret leaks).
3. Halt further rollout/cleanup and preserve investigative artifacts.
4. Select a verified **producer + consumer combination** (prefer dual bridge if needed).
5. Execute rollback via authorized GitOps/Operator source of truth.
6. Verify generated config/reload, Targets, and sample ingestion.
7. Verify P0/P1 rules and notification delivery paths.
8. Re-measure TSDB/remote write/cardinality across multiple scrape cycles.
9. Document unrecoverable historical gaps and notify report/SLO owners.
10. Write regression tests so the failure cannot recur.

### 16.7. When Should You Not Immediately Roll Back?

If producers and consumers have been fully new-only for weeks, reverting to old-only could break more consumers than the current bug. A **forward fix** or temporary source compatibility alias may be better. Decide using the **version compatibility matrix and blast radius**, not a reflex to "revert the last git commit."

## 17. Testing Changes with `promtool`: An Old → Canary → New Fixture

### 17.1. Test Goals

We want to prove:

- An old-only producer is still computed accurately by the **compatibility** consumer.
- When one Pod is new-only and one is old-only, there is **no undercount**.
- When both Pods are new-only, the result is accurate.
- During dual-publish, the same data is never summed twice.
- An alert for "new metric absent" is useful only during onboarding checks, not as a permanent production error prior to migration.

### 17.2. Three-File Lab Layout

```text
monitoring/
├── prometheus.yml
├── rules/
│   └── checkout-compat.rules.yml
└── tests/
    └── checkout-compat.test.yml
```

This is an **illustrative structure** for learners to build in an authorized sandbox, not files created by this lesson in the workspace.

### 17.3. Standalone Rule File

Assume old and new metrics are both **Gauges for "inflight requests"** with **one series per service+instance**, and no extra `route`/`status`/`tenant` labels:

```yaml
groups:
  - name: checkout-metric-compat
    interval: 1m
    rules:
      - record: service:checkout_active_requests:sum
        expr: |
          sum by (service) (
            checkout_active_requests{service="checkout"}
            or on (service, instance)
            checkout_inflight_requests{service="checkout"}
          )

      # Use only during onboarding verification of the new metric.
      - alert: CheckoutNewMetricAbsent
        expr: absent(checkout_active_requests{service="checkout"})
        for: 2m
        labels:
          severity: warning
          team: observability
```

Explanation:

- `checkout_active_requests` is the **new name**; `checkout_inflight_requests` is the old name.
- `or on(service,instance)` prefers left/new per instance key, falling back to old only when new is absent **for that instance**.
- `sum by(service)` after coalescing prevents double counting service totals.
- This pattern is **unsafe** if either side has multiple series per service+instance (e.g., distinct routes/statuses) or differing semantics; expand matching keys and unit tests accordingly.
- `CheckoutNewMetricAbsent` fires only when **every** new metric series is absent; it does not catch a single missing instance while others emit. **Disable/adjust it per rollout stage.**

### 17.4. Full Unit-Test Fixture

Assume 1-minute intervals and evaluations. Instances `a` and `b` migrate sequentially to the new metric at t=3m and t=5m.

```yaml
rule_files:
  - ../rules/checkout-compat.rules.yml

evaluation_interval: 1m

tests:
  - name: mixed-schema-rolling-upgrade
    interval: 1m
    input_series:
      - series: 'checkout_inflight_requests{service="checkout",instance="a"}'
        values: '2x8'
      - series: 'checkout_inflight_requests{service="checkout",instance="b"}'
        values: '5x8'
      - series: 'checkout_active_requests{service="checkout",instance="a"}'
        values: '_ _ _ 3x5'
      - series: 'checkout_active_requests{service="checkout",instance="b"}'
        values: '_ _ _ _ _ 6x3'

    promql_expr_test:
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 7
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 3m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 8
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 9
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 8m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 9

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutNewMetricAbsent
        exp_alerts: []
      - eval_time: 2m
        alertname: CheckoutNewMetricAbsent
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: observability
      - eval_time: 3m
        alertname: CheckoutNewMetricAbsent
        exp_alerts: []
```

**This fixture is written to Prometheus rule unit test syntax** and was not executed with `promtool` during authoring of this lesson. When used in a real repo, run against a binary matching your target Prometheus server and never claim PASS without running it.

### 17.5. Hand-Tracing Each Timestamp

| Time | Old a | Old b | New a | New b | Rule Output | Explanation |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0m | 2 | 5 | – | – | 7 | Old a + old b |
| 1m | 2 | 5 | – | – | 7 | New-absent alert pending |
| 2m | 2 | 5 | – | – | 7 | New-absent alert firing |
| 3m | 2 | 5 | 3 | – | 8 | New a + old b |
| 4m | 2 | 5 | 3 | – | 8 | Old a excluded |
| 5m | 2 | 5 | 3 | 6 | 9 | New a + new b |
| 8m | 2 | 5 | 3 | 6 | 9 | Dual schemas coexist, no double count |

Old data continues until t=8m to simulate dual-publish. New series arrive gradually, and `or on(service,instance)` drops the old copy for any instance already emitting new. This is a **Gauge coalescing pattern**; Counters must apply `rate()` first before coalescing.

### 17.6. An Anti-Pattern Unit Tests Should Catch

If someone rewrites the rule as:

```promql
sum by (service) (checkout_active_requests)
or
sum by (service) (checkout_inflight_requests)
```

at t=3m, the new branch yields 3 for the service and drops the old aggregate (7). Output becomes 3 instead of **8**, so the test expecting 8 fails. This proves testing **mixed rollouts** catches bugs that separate old-only/new-only tests miss.

Using:

```promql
sum by (service) (
  checkout_active_requests
  or checkout_inflight_requests
)
```

without explicit matching keys risks duplicates or undercounting depending on label sets and metric names; keep canonical identity and explicit tests.

### 17.7. Running the Test Suite in the Lab

```bash
cd monitoring

promtool --version
promtool check rules rules/checkout-compat.rules.yml
promtool test rules tests/checkout-compat.test.yml
```

With `prometheus.yml` referencing the rules:

```bash
promtool check config prometheus.yml
```

When CI uses `--lint=all --lint-fatal`, lint errors must block deployment. Never run tests against production TSDB: `promtool test rules` uses offline fixtures.

### 17.8. Extra Cases Needed for a Counter Rename Suite

In a Counter migration:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
  or on (cluster, namespace, service, instance, route, status)
  rate(checkout_http_requests_total[5m])
)
```

Valid only when **old/new labels are normalized**, matching keys are unique per series, and metric meanings match. Fixtures should cover:

- Steady Counter growth, Counter resets, restarts right at cutover.
- New series initially has only 1 sample → `rate` empty; old fallback works.
- Partial rollout across instances/routes/statuses.
- One target scrape failing/stale so new series loses samples.
- Remote write lag or timing gaps.
- Distinct `cluster`/`namespace` labels sharing an `instance` name.
- Unit conversions if the metric is not a pure rename.

**Never treat a passing Gauge fixture as proof that all Counter/histogram migrations are safe.**

### 17.9. Negative Tests for Alert/Silence Routing

Write fixtures verifying:

- Is `team="checkout"` preserved in output or dropped?
- Does `for: 5m` reset due to No Data after rename?
- Does `absent(new_metric)` resolve as soon as a single target emits the new metric?
- Does `severity=page` routing stay intact when recording rule label sets change?
- Does losing `cluster`/`region` on an alert break Alertmanager grouping?

Prometheus rule tests validate rule logic/labels/annotations only; delivery/silences must be verified with separate Alertmanager tests in staging.

## 18. Read-Only Lab: Writing an Impact Report for Metric, Label, and Scrape Cadence Changes

**Goal:** learners compile an **impact assessment record** using narrowly scoped read-only APIs/PromQL and offline fixtures for unapproved changes. During authoring of this lesson, no live Prometheus connection was made and no production changes or load were generated.

### 18.1. Step 1 — Define the Change Scope

Fixture:

```text
Service:              checkout
Namespace:            shop
Cluster:              lab-east
Old metric:           checkout_http_requests_total
New metric:           checkout_requests_total
Label mapping:        code -> status
Old scrape interval:  15s
New scrape interval:  60s
Type/unit:            Counter / requests
Targets:              20
Consumers:            SLO, on-call dashboard, 5xx alert, remote write
```

Record files/revisions/owners for producer, Prometheus, Grafana, rules, and remote backend. Never assume a real metric exists at any endpoint without checking.

### 18.2. Step 2 — Check Versions and Permissions

In an authorized lab:

```http
GET /api/v1/status/buildinfo
```

Confirm Prometheus/Operator/Grafana versions to know config schemas, labels, and native histogram support. Without read API access, mark `NOT TESTED` rather than guessing from old Helm values.

### 18.3. Step 3 — Read the Effective Scrape Interval

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      select(.labels.job == "checkout-api") |
      {scrapePool, scrapeUrl, scrapeInterval, scrapeTimeout,
       health, lastError, labels}'
```

`localhost` is a hypothetical lab endpoint. Verify `scrapeInterval` from the **running target**, rather than assuming the job inherits `global.scrape_interval`.

### 18.4. Step 4 — Read Runtime Configuration

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml'
```

**Save only redacted relevant sections**: job intervals, `rule_files`, relabeling, selectors. Config output can contain sensitive metadata/paths; never paste full files into public tickets/logs.

### 18.5. Step 5 — Capture Baseline Old/New Series Counts

```promql
count(checkout_http_requests_total{service="checkout"})
```

```promql
count(checkout_requests_total{service="checkout"})
```

Record query time and cluster/job/instance scope. Pre-change, new may be empty; post-canary, counts must reflect rollout coverage. Never treat a zero result as deleted history.

### 18.6. Step 6 — Compare Label Keys and Values

```promql
count by (service, instance, code) (
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count by (service, instance, status) (
  checkout_requests_total{service="checkout"}
)
```

Check `code→status` mapping, route/method/status cardinality, instances emitting the new metric, and any unbounded labels like request IDs or raw URLs. Two series sharing a name and labels from different targets risk collision—verify target identities.

### 18.7. Step 7 — Compare Rates on the Same Cohort

In dual-publishing staging:

```promql
sum by (service) (
  rate(checkout_http_requests_total{
    service="checkout",
    instance=~"canary-.*"
  }[5m])
)
```

```promql
sum by (service) (
  rate(checkout_requests_total{
    service="checkout",
    instance=~"canary-.*"
  }[5m])
)
```

Use `instance=~"canary-.*"` only if **that naming convention actually exists**. If labels carry Pod/replica IDs, select the cohort via a stable reviewed label. Never compare canary new totals against cluster-wide old totals.

### 18.8. Step 8 — Calculate Samples for 1-Minute and 5-Minute Windows

At 15s scrape:

```text
1m window typically holds ~4 samples
5m window typically holds ~20 samples
```

At 60s scrape:

```text
1m window typically holds ~1 sample
5m window typically holds ~5 samples
```

**Answer on paper:** `rate(...[1m])` at 60s scrapes usually returns empty because at least two samples are required; `rate(...[5m])` is more likely to succeed yet alters spike sensitivity. Never induce missed scrapes in production just to prove this.

### 18.9. Step 9 — Inspect Grafana Query Inspector

For a panel containing:

```promql
rate(checkout_requests_total[$__rate_interval])
```

use Query Inspector to see whether Grafana expanded the variable to `[1m]`, `[4m]`, or another duration. Cross-check datasource Scrape interval, per-query Min step, panel width/step, and actual Prometheus interval. Without Grafana access, record `NOT TESTED`.

### 18.10. Step 10 — Check Rules and Alerts

```http
GET /api/v1/rules
GET /api/v1/alerts
```

Measure:

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Verify recording rule outputs still emit with accurate labels and units. If a rule fails due to missing metrics, never treat an empty alerts list as a healthy service.

### 18.11. Step 11 — Measure Samples and Head Series

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Record before/after on the **same shard/replica** under a similar traffic profile. Never sum two HA replicas and call that the unique series count.

### 18.12. Step 12 — Calculate Canary/Dual-Publish Cost on Paper

Fixture:

```text
20 targets
Old 2,000 samples/target
Dual 4,000 samples/target
Scrape 15s before, 60s after
```

Math:

```text
Old ingest = 20 × 2,000 / 15 ≈ 2,666.7 samples/s
Dual at 60s = 20 × 4,000 / 60 ≈ 1,333.3 samples/s
New-only at 60s = 20 × 2,000 / 60 ≈ 666.7 samples/s
```

Even though dual-publish at 60s lowers average samples/s vs. old 15s, active series during overlap are higher. If `sample_limit=3000`, every dual target at 4,000 samples will **fail scraping completely**. Never raise production limits just to test hypotheses.

### 18.13. Step 13 — Offline Unit Test for Partial Rollout

In an **authorized isolated sandbox**, create the fixtures from Sections 17.3–17.4 and run:

```bash
promtool --version
promtool check rules rules/checkout-compat.rules.yml
promtool test rules tests/checkout-compat.test.yml
```

Theoretical expected outputs are `7,8,9,9` at 0m/3m/5m/8m. This tests a **Gauge migration**: never apply the same expression to a Counter without adding `rate()` and checking labels/keys. During authoring of this lesson, `promtool` was not executed.

### 18.14. Step 14 — Check Rollback Compatibility

On paper, fill the matrix:

| Producer Release | Old-Only Consumer | Compatibility | New-Only Consumer |
| --- | --- | --- | --- |
| Old-only | PASS | PASS if fallback works | FAIL |
| Dual | PASS | PASS if no double counting | PASS |
| New-only | FAIL | PASS if new branch works | PASS |

Pick a rollback target compatible with the **consumer versions currently deployed**. Record Git SHA/image/chart revision and responsible owners. Never test rollbacks against unauthorized systems.

### 18.15. Step 15 — Acceptance Report

```text
CHANGE_ID: CHG-CHECKOUT-METRIC-2026
SERVICE: checkout
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LANG: en
OLD_METRIC:
NEW_METRIC:
OLD_LABELS:
NEW_LABELS:
OLD_SCRAPE:
NEW_SCRAPE:

SOURCE_OWNER:
PROMETHEUS_OWNER:
SLO_ALERT_OWNER:
GRAFANA_OWNER:
REMOTE_CONSUMER_OWNER:

CONFIG_EFFECTIVE: PASS/FAIL/NOT TESTED
SERIES_COVERAGE: PASS/FAIL/NOT TESTED
OLD_NEW_NUMERIC_DIFF: PASS/FAIL/N/A/NOT TESTED
RULE_UNIT_TESTS: PASS/FAIL/NOT TESTED
CRITICAL_ALERTS: PASS/FAIL/NOT TESTED
GRAFANA_RATE_INTERVAL: PASS/FAIL/NOT TESTED
TSDB_CARDINALITY_BUDGET: PASS/FAIL/NOT TESTED
REMOTE_BACKEND: PASS/FAIL/N/A/NOT TESTED
ROLLBACK_MATRIX: PASS/FAIL/NOT TESTED
SECURITY_PRIVACY: PASS/FAIL/NOT TESTED

EVIDENCE:
ROLLBACK_REVISION:
DEPRECATION_OWNER_DATE:
APPROVER:
```

**Never mark PASS for checks not actually verified.** This lab demonstrates **impact assessment**, not taking down a real Prometheus or running uncontrolled cardinality experiments.

## 19. Case Studies: Six Syntactically Valid Changes with Broken Impact


### 19.1. Case A — Partial Rollout Makes SLO See Only 10% of Traffic

**Hypothetical Context:** Checkout has 20 instances. Two instances already emit `checkout_requests_total`; 18 still emit `checkout_http_requests_total`. A consumer updates to:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
or
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
```

**Observation:**

```text
Old total rate (all 20): ≈ 1,000 req/s
New rate (2 canaries):   ≈   100 req/s
Query with aggregate OR: ≈   100 req/s
```

Explanation: the left/new branch returns one series for service Checkout; the old aggregate has the identical label set and gets discarded. **The old branch still holds 18 unmigrated instances, yet their entire contribution vanishes** at the aggregate level.

**Consequence:** SLO request denominator plunges, error ratio skews, Grafana thinks traffic dropped 90%, and autoscalers may scale down replicas.

**Fix:**

1. Verify old/new coverage per instance and route/status.
2. If only metric names differ with identical canonical labels/units, coalesce **before aggregation** using `or on(keys)`.
3. If label key `code→status` changed, perform controlled normalization before coalescing.
4. Never add old+new directly when an instance dual-publishes.
5. Add unit tests for **mixed rollouts**, not just old-only/new-only.

**Gate:** during canary, compare an identical target-key subset and service totals; if error exceeds tolerance, roll back consumers before impacting SLOs.

### 19.2. Case B — Changing Scrape 15s → 60s Silences a P0 Alert

**Context:** Prometheus Operator updates the `ServiceMonitor`:

```yaml
endpoints:
  - port: metrics
    interval: 60s
    scrapeTimeout: 10s
```

Legacy alert:

```promql
sum by (service) (
  rate(checkout_requests_total{status=~"5.."}[1m])
) > 20
```

**Observation:**

```text
Target up=1
ScrapeInterval=60s
Raw checkout_requests_total exists
Alert result: empty vector
No firing notifications
```

Reason: `rate(...[1m])` usually lacks two samples at 60s scrapes. The alert condition evaluates neither true nor false at 0—**no series is produced at all**.

**Wrong fix:** adding `or vector(0)` and treating No Data as 0 errors, or raising alert `for` from 5m to 30m without fixing the rate window.

**Fix:**

1. Measure sample spacing and choose an adequate range window (e.g., `[5m]` for 60s scrapes).
2. Re-evaluate detection latency and spike visibility, accepting reduced sensitivity or reverting to 15s scrapes if the SLO requires it.
3. Update Grafana datasource Scrape interval/Min step and test in Query Inspector.
4. Update recording rules if their names include `rate1m` and the window changes semantically.
5. Verify P0 alert firing fixtures and rule evaluation health before/after cutover.

**Gate:** never deploy a new cadence if a P0 alert input becomes an empty vector or misses detection SLOs.

### 19.3. Case C — Adding `order_id` Trips `sample_limit` and Breaks the Whole Scrape

**Context:** The SDK adds:

```text
checkout_requests_total{service="checkout",route="/orders",order_id="10392"}
checkout_requests_total{service="checkout",route="/orders",order_id="10393"}
...
```

Samples per target jump from 7,000 to 30,000. The job sets:

```yaml
sample_limit: 10000
```

**Observation:** the exporter still returns HTTP 200, yet Targets `lastError` reports sample limit exceeded and `up=0`, causing **all critical metrics** to fail ingestion on every erroring scrape.

**Root cause:** unbounded label cardinality. `sample_limit` is a fail-safe, not a fix for exporters generating excessive series.

**Fix:** remove `order_id` from metric labels, use route templates and privacy-governed traces/logs; re-measure sample counts/Head series/response bytes rather than blindly bumping `sample_limit` to millions. During dual-publish renames, budget for both schemas combined.

**Gate:** forbid new dynamic labels containing PII/request IDs; verify cardinality and `sample_limit` headroom against baseline.


### 19.4. Case D — Switching Histogram Milliseconds to Seconds Makes p95 "Jump 1000×"

**Context:** Exporter renames:

```text
checkout_duration_milliseconds_bucket{le="500"} ...
            ↓
checkout_duration_seconds_bucket{le="500"} ...
```

Yet `le="500"` still represents **500 milliseconds**, while the dashboard labels it "seconds." A panel:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
```

returns numbers around 500 from **numeric bucket boundaries**, interpreted as 500 seconds.

**Fix:** update boundaries in instrumentation/exporter to seconds (e.g., `le="0.5"` instead of `500`), align `_sum`/`_count`, version the schema, and test `histogram_quantile` against reference data. As a temporary bridge for historical ms data, compute quantile on the ms buckets and divide the **final result** by 1000.

**Gate:** never inspect only metric names; verify units, types, bucket definitions, and SLO thresholds.

### 19.5. Case E — Changing `external_labels.cluster` Breaks HA Remote Queries

**Context:** Two Prometheus replicas send data to a backend previously using `cluster="east"`, then only one switches to `cluster="prod-east"`:

```text
prometheus-A: cluster="prod-east", replica="a"
prometheus-B: cluster="east",      replica="b"
```

**Observation:** local dashboards on Prometheus A and B look normal; the remote query backend sees data under **two cluster identities** and stops deduplicating per configured policy.

**Consequences:**

- Queries for `cluster="east"` miss new data from A.
- Queries without a cluster filter can double-count both replicas.
- HA dedup/grouping or alert routing diverges.
- Historical reports split across two cluster labels before/after.

**Resolution:** govern `external_labels` as a dedicated identity schema; test on the real remote backend, ensure **both replicas update synchronously** per approved canary/HA strategy; avoid accidentally merging genuinely separate clusters in query normalization.

**Gate:** remote dedup/tenant routing, alert labels, and query results PASS at both local and backend levels.

### 19.6. Case F — Renaming a Recording Rule Forgets the Autoscaler

**Context:** Platform renames:

```text
service:checkout_queue_depth:sum
            ↓
service:checkout_pending_jobs:sum
```

Dashboards were updated; Prometheus `/rules` reports zero errors. Yet a KEDA scaler/adapter still queries the old metric.

**Consequences:** the autoscaler receives No Data, stops scaling by queue depth, or enters fallback behavior depending on adapter/scaler configuration.

**Fix:** include autoscalers in the dependency inventory, keep a deliberate versioned rule alias, run canary custom/external metric queries, and verify fallback behavior. Never treat green dashboards as authorization to delete an old recording rule.

### 19.7. Case Comparison Table

| Case | Change | Primary Failure Axis | Required Evidence |
| --- | --- | --- | --- |
| A | Partial old/new metric coexistence | Aggregation undercount | Per-instance coverage and numeric tests |
| B | Scrape 15s → 60s | Rate window lacks samples/empty alert | Effective scrape interval, rate window, alert tests |
| C | `order_id` label | Cardinality, `sample_limit`, PII | Scrape counts, Head series, label values |
| D | ms → seconds histogram | Unit and bucket schema mismatch | Numeric conversion/unit tests |
| E | External `cluster` label | Remote identity/dedup/HA | Downstream queries and replica labels |
| F | Recording rule rename | Unmigrated machine consumer | Autoscaler/adapter query evidence |

**Conclusion:** a PromQL expression can parse validly and targets can stay `up=1`, yet a schema or cadence change still causes severe failures. Always verify **impact on data consumers**, not just raw metric presence.


## 20. Applied Exercises with Answers

### Exercise 1 — Is a Metric Name Just a Display Label?

Two samples have identical labels but metric names `checkout_http_requests_total` and `checkout_requests_total`.

**Answer:** They are **two distinct series identities**. Prometheus does not automatically stitch history between old and new names. Dashboards/rules must use the exact names or verified compatibility logic.

### Exercise 2 — Does Renaming a Metric Delete Old Data?

After a rename, an instant query on the old metric returns empty, leading users to think old history vanished.

**Answer:** Not necessarily. Historical TSDB blocks retain old metric samples until retention expires. An instant query past staleness returns empty now, yet range queries over past windows still find the history. The new name has no samples prior to cutover.

### Exercise 3 — Changing `code` to `status`

Old query:

```promql
rate(checkout_requests_total{code=~"5.."}[5m])
```

The new exporter emits only `status`.

**Answer:** The query returns empty even while the metric ingests. Update the selector to `status=~"5.."` and audit aggregations, joins, alert templates, and Grafana variables referencing `code`.

### Exercise 4 — Renaming a Label Value

Label `status="HTTP_503"` becomes `status="503"`, yet the rule filters `status="HTTP_503"`.

**Answer:** The rule goes silent because the selector stops matching. Document label value mappings in the contract and update consumers, not only label keys.

### Exercise 5 — Adding a `tenant` Label with 20 Values

A Counter has 50 instances, 10 routes, 5 status codes, and 4 methods. Assume every combination occurs.

**Answer:** Before: `50×10×5×4 = 10,000 series`. After adding 20 tenant values: upper bound `200,000 series` (20×). This is an upper bound; not every combination is guaranteed to exist.

### Exercise 6 — Classic Histogram Multiplier

A histogram has 10 finite bucket boundaries across 10,000 label combinations. Maximum series if all combinations emit?

**Answer:** 10 finite buckets + `+Inf` bucket + `_sum` + `_count` = 13 series/combination → `130,000 series`. Adding 20 tenant values yields an upper bound of ~2.6 million.

### Exercise 7 — Dropping `instance` Before Ingest

Two Pods emit a Counter with identical name and labels except `instance`. The team applies `labeldrop(instance)`.

**Answer:** Both sources collide into one output identity, causing duplicate/out-of-order samples or corrupted counts. Preserve identifying labels at ingestion and aggregate after computing `rate()` per series.

### Exercise 8 — `honor_labels` Switched from `false` to `true`

Both exporter and Prometheus supply a `job` label.

**Answer:** Conflict resolution flips: `false` typically renames the exporter's label to `exported_job`, whereas `true` keeps the exporter's value. This alters series identities, PromQL filters, and routing. Compare effective labelsets before/after.

### Exercise 9 — What Does `external_labels.cluster` Affect?

Local dashboards look normal, yet the remote backend sees two `cluster` values post-change.

**Answer:** External labels apply to external communication (remote write/federation/alerts); changing `cluster` splits identity/HA dedup remotely. Local TSDB queries do not share the same behavior. Inspect at the exact backend/replica scope.

### Exercise 10 — Dual-Publishing Without Cost Modeling

Each target emits 2,000 samples before and 4,000 during dual-publish, with an unchanged scrape interval.

**Answer:** Average job sample ingestion roughly doubles under equal targets/traffic; exporter CPU/body size, Head series, and remote write also rise. Never assume backward compatibility is free.

### Exercise 11 — Adding Old and New Counters Measuring the Same Data

```promql
sum(rate(old_requests_total[5m]))
+
sum(rate(new_requests_total[5m]))
```

**Answer:** During dual-publish, both metrics count the same requests, nearly doubling the result (~2×). Pick a single source per identity or coalesce before aggregation.

### Exercise 12 — Aggregate `or` in a 10% Canary

Old service total = 1,000 req/s across all instances; new = 100 req/s from 10% canary instances.

**Answer:** `sum(rate(new[5m])) or sum(rate(old[5m]))` returns ~**100 req/s**, discarding the old aggregate because the left side exists. Coalesce per identity before aggregation or use clean old-only/new-only rollout gates.

### Exercise 13 — Is `or on(service,instance)` Always Safe?

The metric also has `route` and `status` (multiple series per service+instance).

**Answer:** No. Matching solely on `service,instance` is insufficiently granular to separate `route`/`status`, potentially suppressing old series not yet replaced by new ones. Use unique, normalized granularity keys and test mixed rollouts.

### Exercise 14 — Counter Resets and Aggregation Order

Should you use `rate(sum by(service)(requests_total)[5m])` or `sum by(service)(rate(requests_total[5m]))`?

**Answer:** Apply **`rate` per raw Counter series first, then `sum`**. Summing Counters beforehand masks per-instance resets (and `rate` requires a range vector, forcing subquery syntax if written the other way).

### Exercise 15 — Metric Moving from Milliseconds to Seconds

Old `checkout_duration_milliseconds_sum=250000` with `count=1000`. What should the new `_seconds_sum` be?

**Answer:** `250000/1000 = 250 seconds`, mean `0.25 seconds/request`. Never rename the metric while keeping numeric 250000.

### Exercise 16 — Histogram Bucket Label `le`

Old bucket `le="500"` was in milliseconds. New metric uses suffix `_seconds_bucket` yet keeps `le="500"`.

**Answer:** Schema unit mismatch; `histogram_quantile` interpolates at numeric boundary 500, interpreted as 500 seconds. Have the exporter emit `le="0.5"` seconds, or compute the quantile on old ms buckets and divide the final result by 1000 as a bridge.

### Exercise 17 — Converting Counter to Gauge

An SDK converts a cumulative metric into "requests in the past minute" while keeping `_total` and `rate()`.

**Answer:** Semantic error; `rate()` is valid only for cumulative Counters. Assign a new metric name/type/unit, update consumer math, and test with data.

### Exercise 18 — Scrapes per Day

Calculate theoretical scrapes/day for one target at 15s and 60s.

**Answer:** `86,400/15 = 5,760`; `86,400/60 = 1,440`. The new cadence is 1/4, ignoring failures/jitter.

### Exercise 19 — Samples per Second

500 targets, 2,000 samples/target/scrape, changing from 15s to 60s.

**Answer:** Before ≈ **66,667 samples/s**; after ≈ **16,667 samples/s**, ~75% drop if per-scrape volume stays constant.

### Exercise 20 — Do Active Series Drop 75% When Scraping Slows Down?

**Answer:** No. `500 targets × 2,000 series/target` still leaves ~**1 million active series**. Samples/s drops, yet Head series, label cardinality, and per-series memory do not shrink proportionally right away.


### Exercise 21 — Why Is `rate(counter[1m])` Empty After Switching to 60s Scrapes?

**Answer:** A 1-minute window typically contains about **one sample** at 60s scrapes, while `rate` requires at least two samples. Never treat an empty vector as `rate=0` or a healthy service.

### Exercise 22 — Calculating Grafana `$__rate_interval`

Actual scrape 60s, Grafana `$__interval=30s`, Grafana datasource scrape interval properly set to 60s.

**Answer:** `max(30+60, 4×60) = max(90, 240) = 240s = 4m`. If Grafana still had 15s configured, it could compute 60s and miss samples.

### Exercise 23 — Using `$__rate_interval` in Recording Rules

Rule YAML contains `rate(checkout_requests_total[$__rate_interval])`.

**Answer:** Invalid: `$__rate_interval` is a **Grafana-interpolated** variable; Prometheus rules require a reviewed literal duration such as `[5m]`.

### Exercise 24 — Valid Scrape Timeout?

Scrape interval shrinks to 5s while keeping `scrape_timeout=10s`.

**Answer:** Invalid because timeout exceeds scrape interval. `promtool check config`/Operator validation should reject it; adjust timeout and exporter resource budgets.

### Exercise 25 — Are Changing Scrape Interval and Evaluation Interval the Same?

Global evaluation is 30s; `ServiceMonitor` overrides scrape to 60s.

**Answer:** No. Targets scrape every 60s, while rule groups evaluate on their group/global evaluation interval (30s here) unless overridden. Changing scrape cadence does not automatically change rule cadence.

### Exercise 26 — Does Alert `for` Keep Counting When a Metric Disappears?

An alert requires a condition true for 5m, but after a rename the input query returns an empty vector.

**Answer:** No. When the expression stops returning series, pending alert state resets/clears per rule semantics; missing is never treated as true or zero. Check target/metric freshness and alert unit tests.

### Exercise 27 — Recording Rule Named `rate1m` with Expr Changed to `[5m]`

**Answer:** That is a semantic change hidden behind an unchanged name; consumers misread the time resolution. Use a new record name or reviewed contract versioning, update SLO/dashboard/alert consumers, and note the transition window.

### Exercise 28 — Remote HA Dedup Broken by Label Rename

Two replicas emit `cluster="east"` and `cluster="prod-east"` due to unsynchronized deploy.

**Answer:** The backend treats them as two cluster identities and stops deduplicating, causing double counts or missing series under filters. External label changes require HA/cross-backend coordination, not just local Prometheus checks.

### Exercise 29 — Autoscaler Relying on Old Metric

Dashboards updated the recording rule name, yet a KEDA scaler did not.

**Answer:** That is a **machine consumer** that belongs in the dependency inventory. Verify adapter/KEDA queries and fallbacks, keep a bounded alias or coordinate releases; never declare success just because Grafana is green.

### Exercise 30 — Dual-Publish Exceeds `sample_limit`

An old target emits 7,000 samples, dual jumps to 12,000; `sample_limit=10000`.

**Answer:** The entire scrape fails post-metric-relabeling rather than ingesting the first 10,000 samples. Fix source/cardinality or governed budgets before enabling dual-publish.

### Exercise 31 — Comparing Old/New Rates in Canary

Old query reads 20 instances; new query reads 2 canary instances.

**Answer:** You cannot require equal total rates across different cohorts. Compare **the same canary instance set, same window, same unit/labels**, or use tested per-identity coalescing.

### Exercise 32 — Migration Fixture Outputs at t=0m/3m/5m

Old gauges: a=2, b=5; new a=3 from 3m, new b=6 from 5m. Recording rule prefers new via `or on(service,instance)` before `sum by(service)`.

**Answer:** 0m → **7**; 3m → **8** (new a + old b); 5m → **9** (new a + new b). At 8m still **9**, never summing both old and new.

### Exercise 33 — Does `absent(new_metric)` Catch Every Pod Missing the New Metric?

The new metric appears on canary instance `a`, while instance `b` is still old-only.

**Answer:** No. `absent(new_metric)` turns empty once **at least one** matching series exists. Use per-expected-instance inventories or identity-set comparisons to detect unmigrated `b`.

### Exercise 34 — Rolling Back Exporter to Old-Only While Dashboards Are New-Only

**Answer:** Causes No Data. Before rolling back, select a **compatible producer–consumer pair**; roll back to a verified dual-publish build or revert compatibility queries simultaneously. Rollback does not restore skipped historical samples.

### Exercise 35 — Outline the Full Impact Assessment Process for a Change

Proposal: rename Counter, change `code→status`, and change scrape 15s→60s.

**Answer:**

1. Define old/new contract for name/type/unit/labels/values/cadence.
2. Inventory all consumers: critical alerts/SLOs, Grafana, remote/federation, autoscaling, scripts/runbooks.
3. Measure baseline: series/samples/s, scrape duration, rules, target health, dashboard freshness.
4. Model cadence 15→60 lowering samples/s while risking empty `rate[1m]` and delayed alerts.
5. Test `code`/`status` labels and identity matching/aggregation, checking for PII/cardinality spikes.
6. Design time-bounded dual-publish/compatibility preventing duplicates and partial-rollout undercounts.
7. Test PromQL, rules, negative scenarios, and alerts in staging with fixtures.
8. Run a comparable, reversible canary assessing TSDB/remote write budgets and SLOs.
9. Migrate consumers by ownership, reviewing Grafana intervals and alert routes.
10. Cut over through gates; retire old schema only after deprecation sign-off.
11. Verify runtime post-change, document historical gaps, and archive regression tests and rollback plans.

**Passing criteria:** no loss of critical observability, accurate units/rates/labels, within cost/security limits, and stage-by-stage evidence.


## 21. Production Checklist: Go/No-Go for Metric, Label, and Cadence Migrations

A change request qualifies only with accountable owners and evidence, not a single line saying "Prometheus config valid."

### 21.1. Detailed Checklist

| Item | Question to Answer | Evidence/Owner |
| --- | --- | --- |
| Change ID | Is there a versioned change ticket/PR and diff? | Change manager |
| Metric contract | Are old/new names, types, units, labels, values documented? | Instrumentation owner |
| Semantic change | Is this truly a pure rename? | SDK/SRE reviewer |
| Counter behavior | Did cumulative semantics, resets, or timestamps change? | Exporter tests |
| Histogram buckets | Are `le`/`_sum`/`_count`, units, and native support accurate? | Histogram tests |
| Series identity | What new identities do label renames/adds/drops create? | Raw metrics comparison |
| Old history | Is there a plan for historical queries/retention? | TSDB owner |
| Critical consumers | Are all P0/P1 rules/SLOs listed? | On-call/SLO owner |
| Recording rule names | Are output names/aggregation labels properly versioned? | Monitoring owner |
| Alert labels | Do `team`/`severity`/`cluster`/routes keep routing intact? | Alertmanager owner |
| Silences/inhibitions | Are matchers/groupings migrated if labels changed? | Alertmanager owner |
| Dashboard panels | Are queries/legends/units/No Data accurate? | Grafana owner |
| Grafana variables | Are metric/label value selectors updated? | Dashboard owner |
| Data source scrape | Do Grafana Scrape interval and Min step match? | Grafana owner |
| `$__rate_interval` | Does Query Inspector expand to a window with enough samples? | Panel tests |
| PromQL rate windows | Does `[1m]` still retain at least two samples? | Query tests |
| Binary matching | Are `on`/`ignoring`/`group_left` keys unique? | PromQL reviewer |
| Aggregation | Any double- or under-counting during dual-publish? | Mixed rollout fixture |
| Missing/stale | Is No Data disguised as 0? | Negative tests |
| `for`/evaluation | Do detection latency/pending timers still meet goals? | Alert unit tests |
| Scrape interval | Are job overrides distinguished from global defaults? | Targets API |
| Scrape timeout | Is effective timeout ≤ interval with headroom? | Config validation |
| Rule evaluation | Are group intervals/`query_offset`/dependencies sound? | Rule config/runtime |
| Target discovery | Do `ServiceMonitor`/`PodMonitor`/Service ports still match? | Operator/Targets |
| Target relabeling | Is `job`/`instance`/`cluster`/`namespace` identity intact? | Target labels |
| Metric relabeling | Any duplicates/collisions or premature drop of old names? | Raw/post-scrape samples |
| Sample limit | Does dual-publish exceed per-target limits? | `scrape_samples_*` |
| Body/label limits | Do response bytes/label counts have headroom? | Scrape `lastError` |
| Cardinality | Does any added label have a bounded value set? | Count/TSDB metrics |
| Privacy | No IDs/emails/tokens/raw URLs added to labels? | Security review |
| Total ingest | Are samples/s before/canary/dual/new-only budgeted? | Capacity model |
| Head series | Are active/churn/peak memory measured? | Self-monitoring |
| WAL/disk | Are throughput/retention/PVC budgets sufficient? | Platform owner |
| Remote write | Are queues/backlogs/receiver quotas within budget? | Remote backend owner |
| Federation | Are `match[]`/output labels preserved? | Federating queries |
| HA labels | Is replica/cluster dedup identity intact? | Remote query verification |
| OTel translation | Are semantic conventions, units, temporality confirmed? | OTel owner |
| Micrometer/Spring | Does SDK/BOM/registry behavior match version? | App owner |
| Autoscaling | Do KEDA/HPA metric adapters still receive schema? | Platform owner |
| CI coverage | Did `promtool check config/rules/test rules` actually run? | CI artifacts |
| Fixture old-only | Do rules/consumers return accurate values on old schema? | Unit tests |
| Fixture mixed | Does mixed canary avoid double/undercounting? | Unit tests |
| Fixture new-only | Do rules/consumers work after old retirement? | Unit tests |
| Fixture absent/stale | Do P0 alerts avoid going silent when series vanish? | Negative tests |
| Unit conversion | Do old/new figures match on identical samples/traffic? | Numerical tests |
| Canary cohort | Is scope representative with a stable, low-cardinality label? | Rollout plan |
| Baseline | Are pre-change timeseries/traffic/rule/alert metrics saved? | Recorded dashboard |
| Data compare | Do old/new match on same identity/time within tolerance? | Query report |
| Go/no-go gates | Are FAIL triggers and decision authority defined? | Change approval |
| Rollback | Are revisions and producer–consumer pairs rehearsed? | Rollback rehearsal |
| Deprecation | Are old-schema owner/date and consumer sign-offs recorded? | Deprecation notice |
| Runtime effective | Did GitOps/Operator reconcile and config reload succeed? | Status API |
| Target health | Are `up`, `lastError`, and scrape duration stable? | Targets API |
| Critical rules | Did rule eval failures/missed iterations stay flat? | Rules/API/metrics |
| End-to-end alerts | Are Alertmanager routing/receivers tested? | Staging notification test |
| Post-change window | Observed across multiple scrape/eval cycles? | Monitoring evidence |
| Historical note | Are gaps/cutover boundaries documented? | Report/runbook |
| Final report | Do PASS/FAIL/NOT TESTED reflect real evidence? | Change manager |

### 21.2. Method Selection Matrix

| Change Type | Recommended Transition | What to Avoid |
| --- | --- | --- |
| Rename metric, same semantics | Time-bounded dual-publish or per-identity coalescing | Summing two Counters measuring identical requests |
| Rename label key | Normalize at source/scoped bridge, update consumers | Dropping identifying labels causing collisions |
| Rename label values | Explicit mapping, test selectors/regexes | Assuming `ERROR` and `error` match identically |
| Add low-cardinality label | Canary + head/series budget + label contract | Assuming active history does not split |
| Add high-cardinality ID | Reject; fix instrumentation | Raising `scrape_interval` or `sample_limit` as a workaround |
| Change units/type | Semantic version + numeric tests, new metric name | Renaming without converting numbers |
| Change histogram buckets | Compare quantile accuracy and `le` labels | Comparing p95 as if the instrument did not change |
| Slower scrape | Review `rate` windows/Grafana/alert lag | Keeping `rate[1m]` at 60s scrapes |
| Faster scrape | Benchmark exporter/network/ingest cost | Scraping every 5s when exporter takes 8s |
| Change evaluation interval | Test rule dependencies/`for`/freshness | Assuming it equals `scrape_interval` |
| Change external labels | Verify remote backend/HA/tenancy | Testing local dashboards only |
| Rename recording rule | Budgeted dual rule/consumer compatibility | Forgetting autoscalers/remote consumers |

### 21.3. Go/No-Go Decision Template

```text
CHANGE_ID:
CHANGE_OWNER:
TARGET_SERVICE:
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
CHAPTER: Change Management
LESSON: Assessing the Impact of Changing Metric Names, Labels, or Scrape Intervals

PRE_CHANGE_BASELINE:
OLD_METRIC/LABEL/UNIT/TYPE/SCRAPE:
NEW_METRIC/LABEL/UNIT/TYPE/SCRAPE:
CANARY_COHORT:
DUAL_PUBLISH_WINDOW:
NEW_SERIES_COVERAGE:
NUMERICAL_TOLERANCE_AND_RESULT:
SCRAPE_SUCCESS_AND_SAMPLES:
QUERY_WINDOW_AND_ALERT_DELAY:
GRAFANA_QUERY_INSPECTOR_RESULT:
RECORDING/ALERT_EVAL_ERRORS:
REMOTE_WRITE/TSDB_HEAD_BUDGET:
AUTOSCALER/FEDERATION_CHECK:
SECURITY/PRIVACY_REVIEW:
ROLLBACK_SOURCE_REVISION:
PRODUCER_CONSUMER_COMPATIBILITY:
DEPRECATION_OWNER_DATE:

STATIC_VALIDATION: PASS/FAIL/NOT TESTED
RULE_UNIT_TESTS: PASS/FAIL/NOT TESTED
MIXED_ROLLOUT_TEST: PASS/FAIL/NOT TESTED
P0_ALERT_CONTINUITY: PASS/FAIL/NOT TESTED
SLO_NUMERIC_ACCURACY: PASS/FAIL/NOT TESTED
DATA_FRESHNESS: PASS/FAIL/NOT TESTED
CARDINALITY_BUDGET: PASS/FAIL/NOT TESTED
REMOTE_BACKEND: PASS/FAIL/N/A/NOT TESTED
GRAFANA: PASS/FAIL/NOT TESTED
SECURITY: PASS/FAIL/NOT TESTED
ROLLBACK_READINESS: PASS/FAIL/NOT TESTED

DECISION: GO/NO-GO
APPROVER:
EVIDENCE_LINKS:
POST_CHANGE_MONITORING_OWNER:
```

**Never mark GO when a mandatory P0 check is `NOT TESTED`**, unless explicitly approved via an authorized risk-acceptance process; never turn assumptions into runtime results.

## 22. Summary and References

### 22.1. Five Questions You Must Always Answer

1. **Which identity changed?** Metric name, label key, label value, unit/type, bucket schema, or cadence?
2. **Who is impacted?** PromQL/recording/alerts, Grafana variables, SLOs, remote/federation, autoscaling, and API clients?
3. **How can the data break?** Series split/stale, double-count, undercount, No Data, wrong units, missed spikes, insufficient samples for `rate`?
4. **How do we catch it before deploy?** Baselines, same-cohort canaries, old/dual/new unit tests, quota/cardinality checks, and consumer sign-offs?
5. **How do we recover if it breaks?** Producer–consumer compatibility matrix, GitOps rollback, post-rollback data/alert verification, and un-undoable history notes?

### 22.2. Summary Model

```text
                    METRIC CHANGE CONTRACT
                                |
                  +-------------+-------------+
                  |             |             |
             Metric name      Labels       Scrape cadence
                  |             |             |
             New series     New labelset     Sample spacing
                  |             |             |
                History       Matching       rate/irate/gauge
                  |             |             |
                  +-------------+-------------+
                                |
                       Consumers + costs
                     rules / alerts / SLO
                     Grafana / remote / HPA
                                |
                      Canary + regression
                                |
                     Go/No-go + rollback
                                |
                     Runtime verification
```

**No single Prometheus command proves a schema change is safe.** Parser/schema checks are only one layer; operational quality depends on contract correctness, consumers, resource budgets, and post-deploy evidence.

### 22.3. Official References

- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, base units, labels, and series identity/cardinality.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): curbing high-cardinality labels and choosing business-meaningful metrics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series identity, metric names, and label dimensions.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, scrape diagnostics, and sampling.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, relabeling, `honor_labels`, `external_labels`, and scrape limits.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selectors, lookback, instant series, staleness, and query costs.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `irate`, `increase`, `absent`, `histogram_quantile`, and reset handling.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `or`, `on/ignoring`, aggregations, matching keys, and label behavior.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation interval, rule groups, query offsets, and output series.
- [Prometheus — Recording rule naming best practices](https://prometheus.io/docs/practices/rules/): `level:metric:operations`, aggregate/ratio semantics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, annotations, and alert states.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): fixtures, `input_series`, expected outputs/alerts, and timestamps.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`/`rules`/`test rules` and TSDB-related tools.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB Head/WAL/blocks, retention, and recording rule backfill limitations.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`, `query_range`, targets, rules, runtime config, and stats.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule`, intervals/limits/selectors.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): reconciliation and generated configuration.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` formula, min step, scrape interval.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): datasource interval and query/editor configuration.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No Data, scrape interval mismatch, and rate windows.
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/): metric/attribute names and versioned migration conventions.
- [OpenTelemetry — Prometheus exporter](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/prometheus/): metric mapping and exporter semantics.
- [Kubernetes — Service/Pod and NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/service/): service discovery/port mapping in Operator deployments.

### 22.4. Completion Criteria

Learners can consider this topic mastered when they can:

- Explain why renames create new time series without automatically stitching history.
- Calculate samples/s costs before/after cadence changes and recognize cardinality as an orthogonal axis.
- Spot double-counting and undercounting bugs in dual-publish, especially during partial rollouts.
- Explain why `rate[1m]` can go empty at 60s scrapes and inspect `$__rate_interval` in Grafana.
- Design old-only/dual/new-only fixtures with proper matching keys.
- Inventory critical consumers, canary gates, deprecation owners, and rollback matrices.
- Verify changes against runtime rather than only PRs/Helm values.

**Final conclusion:** changing metric names, labels, or scrape cadence is **changing the observability data interface**, not a simple string replacement. A migration succeeds only when calculations remain accurate, alerts and SLOs stay continuous, costs stay within budget, every critical consumer is compatible, and rollback readiness is backed by evidence.
