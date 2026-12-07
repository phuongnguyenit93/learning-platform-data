# Adding, Removing, or Changing a Label Value Changes Series Identity in Prometheus

## 1. Lesson Objectives

In the **Data Model** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, the foundational rule to remember is:

> **The identity of a time series in Prometheus is defined by its metric name and its complete set of label (name, value) pairs.** Adding a non-empty label, removing a non-empty label, or changing any label value creates a different series identity.

This rule governs the entire data lifecycle: data emitted by exporters, scraped and relabeled, written into TSDB, queried with PromQL, aggregated for Grafana, and evaluated by recording/alerting rules. If labels change unexpectedly, dashboards may display split lines, queries may miss data, alerts may lose context, and storage costs may spike.

After this lesson, learners should be able to:

1. Compare two metric samples and determine whether they belong to the same series or two different series.
2. Distinguish changes in **sample value/timestamp** from changes in **series identity**.
3. Understand the consequences of changing labels at the application layer, discovery, target relabeling, or metric relabeling.
4. Analyze graph discontinuities, stale old series, churn, and cardinality growth.
5. Design stable labels, write PromQL queries, and validate label changes in a controlled manner.

## 2. Exact Definition of Series Identity

A metric sample in common text exposition format:

```text
http_requests_total{job="checkout",instance="api-1:8080",method="GET",code="200"} 125
```

Breakdown:

| Component | Example | Participates in Identifying the Series? |
| --- | --- | --- |
| Metric name | `http_requests_total` | **Yes** |
| Label names and values | `job="checkout"`, `instance="api-1:8080"`, `method="GET"`, `code="200"` | **Yes, the complete label set** |
| Sample value | `125` | **No** |
| Sample timestamp | Scrape time assigned by Prometheus or valid timestamp from source | **No** |
| Order in which labels are written | `job` before or after `instance` | **No** |

In short:

```text
series_identity = (metric_name, {label_name -> label_value})
sample          = (series_identity, timestamp, sample_value)
```

Logically, the label set is **unordered**. If the metric name and every label pair match, consecutive values at different timestamps still belong to the same series. Conversely, differing by a single label pair yields a different series, even if sample values are identical.

Prometheus internally represents the metric name using the special label `__name__`. Therefore, renaming `http_requests_total` to `http_server_requests_total` also creates a new series identity. Do not confuse the metric name with a business label named `name`.

Two easy-to-miss points:

- Label names and values are matched strictly and are case-sensitive: `env="prod"` differs from `env="Prod"` and from `environment="prod"`.
- In the Prometheus data model, **a label with an empty value is treated as equivalent to the label being absent**. For example, regarding identity alone, `{team=""}` and omitting the `team` label are equivalent. This is an important exception when stating “adding a label always creates a new series”: adding an empty label does not create a distinct identity.

## 3. Illustration: Six Operations on the Same Metric

Suppose initial series **A** is:

```text
http_requests_total{service="checkout",instance="api-1",method="GET",code="200"} 100
```

Compare each operation:

| Operation | Series After Operation (Abbreviated) | Is It a New Identity? | Explanation |
| --- | --- | --- | --- |
| Change sample value `100 → 140` | Labels unchanged, value `140` | **No** | Still series A, simply adding a sample at a new timestamp |
| Reorder labels | `{code="200",method="GET",instance="api-1",service="checkout"}` | **No** | The label set has not changed |
| **Add** `region="ap-southeast-1"` | A plus `region` label | **Yes: B** | B's complete label set differs from A's |
| **Remove** `method="GET"` | A without `method` label | **Yes: C** | Series C does not share the same label set as A |
| **Change value** `code="200" → "500"` | A with `code="500"` | **Yes: D** | The `code` label value is part of the identifying key |
| **Rename label** `service → app`, keep `"checkout"` | `{app="checkout",instance="api-1",method="GET",code="200"}` | **Yes: E** | Label names are also identifying components |

Important note: the table compares **possible changes to the label set**; it does not claim Prometheus mutates series A into B, C, D, or E. In TSDB, different label sets are managed under distinct identities. New samples are written to the matching identity; historical data is not automatically rewritten under new labels.

### Example with Two Coexisting Series

```text
http_requests_total{service="checkout",method="GET",code="200"} 830
http_requests_total{service="checkout",method="GET",code="500"} 21
```

These two lines represent two distinct **coexisting** series because the application is measuring different response groups. This is completely normal: the `code` label provides the error-rate dimension. If `code` is removed while keeping the metric name and other labels identical, both inputs collapse into the same label set:

```text
http_requests_total{service="checkout",method="GET"} 830
http_requests_total{service="checkout",method="GET"} 21
```

Two samples with the same identity at the same scrape time can collide or fail ingestion; Prometheus **does not automatically sum them to 851**. To aggregate by method, use PromQL `sum by (service, method) (...)` or adjust metric emission at the source so the data remains semantically sound.

## 4. Why Can Changing Labels Cause Graphs to Break?

Consider a counter where, after a deploy, the `version` label changes from `v1` to `v2`:

```text
T1: orders_total{service="checkout",version="v1"} 120
T2: orders_total{service="checkout",version="v1"} 135
--- deploy to v2 ---
T3: orders_total{service="checkout",version="v2"} 4
T4: orders_total{service="checkout",version="v2"} 19
```

By identifying key, these are **two series**: `(orders_total, service=checkout, version=v1)` and `(orders_total, service=checkout, version=v2)`. Prometheus does not treat changing `version` as continuing the same series with “updated” labels on past data.

```mermaid
flowchart LR
    A["T1, T2<br/>series A<br/>version=v1"] --> B["Deploy / label change"]
    B --> C["T3, T4<br/>series B<br/>version=v2"]
    B --> D["Series A gets no new samples<br/>becomes stale"]
    C --> E["TSDB keeps historical data<br/>per retention"]
    D --> E
```

Expected consequences:

1. An instant query with `{version="v1"}` stops returning an active series once Prometheus detects the old series disappeared; its historical data can still be queried within the retention period.
2. `{version="v2"}` starts a fresh series. For counters, a label change **is not a counter reset of the same series**; it is a new series with an independent history.
3. In Grafana, a panel grouped by `version` may show two disconnected lines or two datasets across different intervals.
4. `rate(orders_total[5m])` on the new series can only compute a useful rate once the window has enough samples; right after the change, the new series may have no output yet.
5. Queries hardcoding `version="v1"` may go empty. Recording rules or alerts depending on the old selector will be affected even though the application is still running.

**Staleness does not mean data deletion.** When a series stops appearing in successful scrapes, Prometheus marks the old series as stale to prevent showing old values as current. In situations like interrupted scrapes or disappeared targets, when staleness is recognized depends on evaluation mechanics and available data; without a marker, the instant-query *lookback* window also limits how long old samples are used. Historical data remains in TSDB until retention expires or it is deleted via administrative mechanisms.

### Distinguishing Label Changes from Counter Resets

```text
Case 1: same labels, counter value 500 → 0 after restart
        = same identity; rate() handles resets

Case 2: labels change instance="pod-a" → instance="pod-b"
        = new identity; pod-a and pod-b are two different series

Case 3: both pod-a and pod-b run simultaneously
        = two valid concurrent series, not an error
```

With rollouts, autoscaling, or service discovery, changing instance counts is normal. What must be controlled is **which labels reflect instance lifecycles** and **which labels must remain stable at the service level**.

## 5. Where Do Labels Come From in the Collection Pipeline?

The final stored label set depends on more than just what the application emits. Prometheus can attach and transform labels at multiple stages.

```mermaid
flowchart TD
    S["Service discovery / static_configs<br/>targets and metadata"] --> T["relabel_configs<br/>determine targets, target labels"]
    T --> U["HTTP /metrics scrape<br/>app or exporter"]
    U --> V["Merge metric labels with target labels<br/>job, instance, custom labels"]
    V --> W["metric_relabel_configs<br/>filter / edit sample labels"]
    W --> X["TSDB<br/>metric name + final label set"]
    X --> Y["PromQL, rules, Grafana"]
```

| Source or Stage | Example Change | Impact on Identity |
| --- | --- | --- |
| Application instrumentation | Adding `route` or changing `status` from `200` to `500` across measurements | Creates/maintains series with corresponding label sets |
| Exporter | After upgrade, metric is renamed or label structure changes | New series appear, old series stop being emitted |
| `static_configs.labels` | Changing `env="staging"` to `env="prod"` | Series scraped from those targets carry the new label set |
| Service discovery | Instance shifts from old Pod address to new Pod | `instance` or resource labels may change, creating new series |
| `relabel_configs` | Adding `team`, altering `instance` or `job` before scraping | Stored metrics inherit final target labels |
| `metric_relabel_configs` | `labeldrop` a label, `replace` a value, `drop` samples | Ingested series get a new identity or are dropped |
| PromQL aggregation | `sum by (service) (...)` drops other labels in **query results** | **Does not alter** raw series stored in TSDB |

Note that `metric_relabel_configs` does not affect self-generated series such as `up`. Conversely, target relabeling affects target labels and therefore can affect target-level self-generated series. This matters when investigating why `up` still appears while an application metric was filtered out.

Labels beginning with double underscores, such as `__address__`, `__scheme__`, and `__meta_*` metadata labels, are used during discovery/relabeling. Internal labels not mapped to regular labels are stripped during target preparation, so you cannot assume all `__meta_*` labels exist in PromQL.

### Example 1 — Adding a Stable Label at the Target Level

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
        labels:
          service: checkout
          env: prod
          team: payment
```

Suppose the exporter emits:

```text
http_requests_total{method="GET",code="200"} 100
```

After scraping, a typical series might look like:

```text
http_requests_total{job="checkout",instance="api-1:8080",service="checkout",env="prod",team="payment",method="GET",code="200"} 100
```

If you add the target label `team="payment"` for the **first time** to an already running job and reload configuration, application series from that target with old labels have a different identity from series with the new label. Prometheus does not backfill `team` onto previously stored samples.

With this stable label, operators can filter:

```promql
sum by (team) (rate(http_requests_total{job="checkout"}[5m]))
```

However, aggregating by `team` is only consistent over the portion of history that already carries the `team` label, unless you explicitly handle the transition window.

### Example 2 — Renaming a Label via Target Relabeling

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080"]
        labels:
          env: prod
          service: checkout
    relabel_configs:
      - source_labels: [env]
        target_label: environment
        action: replace
      - action: labeldrop
        regex: env
```

After relabeling, the `env` label on the target is renamed to `environment`. If the job previously stored metrics with `env="prod"`, series after this change carry a **new identity**. `{env="prod"}` queries will no longer match new series; dashboards and alerts must be updated together.

Avoid casually modifying foundational labels like `job`, `instance`, or `env`: many recording rules, alerts, and dashboards depend on them. Label renames require a migration plan, rollout timing, and verification of affected queries.

### Example 3 — Dropping Labels via Metric Relabeling and Collision Risk

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080"]
    metric_relabel_configs:
      - action: labeldrop
        regex: "request_id|trace_id"
```

If an application emits a new series per `request_id`, dropping the label before ingestion can reduce label combinations **only if remaining samples do not collide and retain measurement semantics**. However, if hundreds of metric lines in a single scrape differ solely by `request_id` and all lose that label, they collapse onto the exact same identity after relabeling. Prometheus does not automatically `sum` those colliding lines; ingestion errors may occur due to duplicate or conflicting samples.

Therefore, for metrics like request totals or latency, the proper design is to **aggregate measurements inside instrumentation** by bounded-cardinality labels (normalized `route`, `method`, `code`), instead of emitting per-request metrics and trying to patch them with `labeldrop`.

## 6. Same Identity Within One Scrape vs. Across Multiple Scrapes

Distinguish two commonly confused situations:

**One identity, samples at different timestamps:** this is normal time-series storage.

```text
t=10: http_requests_total{service="checkout",code="200"} 100
t=20: http_requests_total{service="checkout",code="200"} 130
t=30: http_requests_total{service="checkout",code="200"} 155
```

**Same identity after relabeling across multiple lines at the same timestamp:** this is a collision risk:

```text
# Before dropping route label
http_requests_total{service="checkout",route="/pay"}    100
http_requests_total{service="checkout",route="/refund"}  40

# After dropping route, both share the form:
http_requests_total{service="checkout"} 100
http_requests_total{service="checkout"} 40
```

To sum both routes, query:

```promql
sum by (service) (http_requests_total{service="checkout"})
```

For **counters**, when computing total requests/second for a service, apply `rate` per series **before** `sum`:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Summing raw counters across multiple instances before attempting to take a rate can produce wrong results when individual counters reset on restart. A standard aggregation query **does not delete original series**; Prometheus simply computes a result vector with the grouped label set.

## 7. Cardinality and Churn: The Cost of Unstable Labels

**Cardinality** is the number of distinct series at a given time or within an observed scope. **Churn** is the rate at which new series appear and old series stop updating. The two concepts are related but not identical:

- A service with 200,000 stable series: high cardinality, while churn may be low.
- A service with only 1,000 concurrent active series that changes `session_id` every minute: instantaneous cardinality may be lower, yet churn and cumulative historical series created are very high.

Suppose a metric has 8 routes, 4 methods, 5 status code groups, and 20 instances. If every combination produces data, the theoretical limit for that metric is:

```text
8 routes × 4 methods × 5 codes × 20 instances
= 3,200 time series
```

Adding a `customer_id` label with 50,000 independent values pushes the theoretical maximum to `160,000,000` series. This figure is a **hypothetical combinatorial ceiling**, not a forecast of actual series; only combinations actually emitted consume resources. Still, the example shows why a high-value-count label poses a major risk.

With **classic histograms**, each business label combination is further multiplied into `_bucket` series per `le`, plus `_sum` and `_count`. Consequently, placing a high-churn label on a histogram can be far costlier than on a simple gauge.

### Operational Consequences

| Layer | Impact of Continuously Adding/Changing Labels | Real-World Symptom |
| --- | --- | --- |
| Instrumentation/exporter | Must maintain more label sets and more samples | `/metrics` payload grows, scrape duration rises |
| Scrape and ingestion | Higher sample volume to process, many new series | `scrape_samples_scraped` or post-relabel samples spike |
| TSDB head/WAL | Must track new series, indexes, samples, and related metadata | Memory, disk I/O, and write rate increase |
| Long-term storage | Old identities persist in history until retention expires | Storage footprint grows |
| PromQL/Grafana | Selectors scan more series; graphs render many lines | Slow queries, timeouts, unreadable legends |
| Recording/alerting rules | Labels shift, grouping sets shift | Alert churn, alerts splitting into multiple instances, lost continuity |

Key point: **removing a label in future scrapes does not immediately delete historical series already stored in TSDB blocks**. Old data stays within retention; changing labels can also create a period where both old and new data coexist in long-range queries.

### Which Labels to Use and Which to Avoid?

| Label Category | Examples | Assessment |
| --- | --- | --- |
| Stable service identity | `service="checkout"`, `env="prod"`, `cluster="east"` | Appropriate; supports aggregation and scoping |
| Bounded, decision-making dimensions | `method="GET"`, `code="500"`, `route="/orders/{id}"` | Appropriate when value count is controlled |
| Instance identity | `instance="api-1:8080"`, `pod="checkout-abc"` | Useful for replica-level debugging; accept instance-lifecycle churn |
| Release-changing labels | `version="2026.12.1"`, `build_sha="..."` | Add only if release comparison is needed; budget for churn and concurrent versions |
| Per-request/per-user data | `request_id`, `trace_id`, `session_id`, `user_id`, email | Avoid on aggregated metrics: high cardinality and potential sensitive data exposure |
| Dynamic paths | `path="/orders/934205"` | Normalize into route templates before emitting metrics |

There is no universal “fewer labels is always better” rule. Labels must preserve enough dimensions to troubleshoot incidents, yet each dimension needs a **clear purpose, bounded value space, and lifecycle plan**.

## 8. PromQL: Identifying Old Series, New Series, and Aggregated Results

Suppose job `checkout` just changed its `env` label from `staging` to `prod`. The following queries answer different questions:

```promql
# Current series of the job, unfiltered by environment
up{job="checkout"}

# Only targets currently carrying the prod label
up{job="checkout",env="prod"}

# Count active up series per environment
count by (env) (up{job="checkout"})

# Count samples appearing over 30 minutes for the old staging series
count_over_time(up{job="checkout",env="staging"}[30m])

# Count samples appearing over 30 minutes for the new prod series
count_over_time(up{job="checkout",env="prod"}[30m])
```

The lines above are **separate queries**; do not paste the entire commented block into a single Query input. `count_over_time` over a range vector can still observe historical samples of a series that disappeared from instant queries, provided the data lies within the queried window and hasn't expired from retention.

Another case: if a team renames a label from `env` to `environment`, both selectors and aggregations relying on the old label are affected:

```promql
# Old: matches only samples with env="prod"
up{job="checkout",env="prod"}

# New: matches only samples with environment="prod"
up{job="checkout",environment="prod"}

# During transition, inspect series across both labels
count by (env, environment) (up{job="checkout"})
```

Note: selector `{env=""}` in PromQL can also match series **without an `env` label**, since an empty value is equivalent to an absent label. Do not treat `env=""` as proof that an exporter intentionally sent an empty string. To filter for **non-empty** values, use `env!=""`.

### Aggregating Across Frequently Changing Labels

Suppose `version` is only used for deployment diagnostics and you need total request rate at the service level:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

This expression groups series by `service` and drops `version` from the output, yet it **only sums series for which `rate` has sufficient samples in the window**. Changing labels still creates new series in TSDB; aggregation does not stitch history into a single underlying series and does not guarantee zero gaps at rollout boundaries.

If you need to compare versions:

```promql
sum by (service, version) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

When a chart splits by `version`, both label sets are retained and two separate lines are **expected behavior**, not a PromQL bug.

## 9. Self-Verification Lab: Change One Label, Observe Two Identities

This lab uses Prometheus's built-in `up` metric. No custom exporter is needed. You need a Prometheus instance able to scrape itself with permission to edit/reload its config. If running in a container, adjust `localhost:9090` to the address Prometheus sees from inside the container network.

### Step 1 — Start with Label `env="lab"`

Create a minimal Prometheus configuration, e.g., `prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: identity-lab
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          service: prometheus
          env: lab
```

Start or reload this config in your running Prometheus instance. Ensure it does not collide with an existing job and open `/targets` to confirm `identity-lab` is `UP`. After at least a few scrape cycles, run each query:

```promql
up{job="identity-lab"}
up{job="identity-lab",env="lab"}
count by (service, env) (up{job="identity-lab"})
```

Expected: at least one series with `service="prometheus"` and `env="lab"`, with value `up = 1` if scraping succeeds.

### Step 2 — Change Only One Label Value

Keep the auto-generated metric name `up`, `job_name`, target, and all other labels unchanged; modify only:

```yaml
labels:
  service: prometheus
  env: staging
```

Validate syntax with `promtool check config prometheus.yml` if `promtool` is available. Reload configuration via `SIGHUP` to the Prometheus process, or send HTTP `POST /-/reload` **if the server was started with `--web.enable-lifecycle`**. Do not wipe TSDB; deleting data removes evidence of the old series.

After several scrapes, check:

```promql
up{job="identity-lab",env="staging"}
up{job="identity-lab",env="lab"}
count_over_time(up{job="identity-lab",env="lab"}[15m])
count_over_time(up{job="identity-lab",env="staging"}[15m])
```

Expected results:

- The current series with `env="staging"` appears with `up = 1` when the target succeeds.
- The old `env="lab"` series stops receiving updates and disappears from active instant results once marked stale.
- Within a wide enough window (e.g., `[15m]` checked right after the change), `count_over_time` still sees old samples of `env="lab"`, proving Prometheus **does not rewrite historical labels**.
- Adding `team="platform"` creates yet another identity; removing `env` creates the identity corresponding to the label set without `env`.

If the old series does not appear in `[15m]`, verify scraping actually occurred before the change, pick the right time window, and ensure data was not deleted or expired. If `up = 0`, fix target connectivity before drawing conclusions about identity.

### Step 3 — Distinguish Identity from Value

In the lab, stopping/restarting the target makes `up` switch from 1 to 0 and back to 1 **without changing labels**: it remains the same `up{...}` identity. Meanwhile, changing `env` from `lab` to `staging` changes the identity even when `up` equals 1 in both phases.

Record results in a table:

| Time | Metric Name | `job` | `instance` | `env` | `up` Value | Identity |
| --- | --- | --- | --- | --- | --- | --- |
| Before label change | `up` | `identity-lab` | `localhost:9090` | `lab` | `1` | A |
| After label change | `up` | `identity-lab` | `localhost:9090` | `staging` | `1` | B |
| When B's target temporarily fails | `up` | `identity-lab` | `localhost:9090` | `staging` | `0` | **Still B** |

The `instance` label in the table assumes Prometheus runs directly and scrapes itself at `localhost:9090` as configured in the example. If running in a container or using another target, the actual `instance` value will differ; **record the actual value**, rather than copying blindly.

## 10. Safe Label Change Plan in Production

Label changes must be treated as schema changes for queries and monitoring rules. A pragmatic process includes:

1. **Inventory label usage:** audit Grafana panels/variables, PromQL in recording rules, alerting rules, API scripts, and downstream remote write. Identify which labels act as grouping keys or selectors.
2. **Estimate cardinality:** list expected new values; specifically calculate impacts on histograms and instance counts. Avoid per-request or unbounded ID labels.
3. **Define scope:** does the change affect one job, one service, one exporter version, or the whole cluster? Will old and new targets run side by side?
4. **Plan the transition:** support both old and new selectors where needed; update recording rules, dashboards, and alerts in the proper sequence. For critical rules/alerts, check “No data” conditions during label transitions.
5. **Test in staging:** compare a target before/after the change; inspect `/targets`, actual labels, total series, scrape duration, and critical queries.
6. **Monitor post-rollout:** verify there are no duplicate series, ingestion errors, targets down, or sudden spikes in head series; monitor until old data ages past critical query windows.
7. **Rollback plan:** restore the tested label configuration if needed. Note that rolling back can create another identity transition and does not delete intermediate series.

For long-term label renames, you can sometimes transition dashboards/recording rules around stable service-level aggregated labels. Still, verify label sets, counter semantics, and data windows before using aggregation to paper over instrumentation differences.

### Quick Verification Checklist

| Question | Desired Answer |
| --- | --- |
| Did the metric name change? | If yes, this is a new identity even if all labels stay identical |
| Was any non-empty label added, removed, renamed, or changed in value? | If yes, the identity of affected series changes |
| Did only numeric values or timestamps change while labels stayed identical? | Still the same series identity |
| Do multiple lines share the same identity after relabeling? | Check for duplicate/conflicting sample risk; do not expect automatic summation |
| Do PromQL/Grafana/alerts depend on this label? | Update and test before rollout |
| Does the new label change per request, user, or Pod? | Estimate cardinality and churn; avoid unbounded values |
| Did the old series vanish from instant queries? | Check staleness and run range queries over historical data |
| Need to combine series at the service level? | Use PromQL aggregation with proper semantics and function ordering |

## 11. Comprehension Self-Check

**Scenario A.** Do the following two samples share the same identity?

```text
cpu_usage_ratio{service="api",node="n1"} 0.55
cpu_usage_ratio{node="n1",service="api"} 0.72
```

**Answer:** Yes. The metric name and label set match; differing label order and sample values do not create a new series. If both samples carry the same timestamp with different values, that is a sample conflict issue, not a new identity.

**Scenario B.** After a deployment, `http_requests_total{version="v1"}` stops returning data in instant queries while `http_requests_total{version="v2"}` appears. Did Prometheus rewrite the labels on old data?

**Answer:** No. The two versions are two distinct identities. `v1` data remains queryable over time ranges within retention; `v2` only accumulates new samples.

**Scenario C.** An exporter emits two histogram buckets differing only by `route`. Can `metric_relabel_configs` be used to drop `route` and expect Prometheus to sum the buckets automatically?

**Answer:** No. The two series may collide in identity after dropping the label, causing sample errors. The proper approach is keeping the needed label and using `sum by (le, ...) (rate(..._bucket[5m]))` in PromQL to aggregate classic histograms accurately, or fixing instrumentation at the source.

**Scenario D.** A counter with the same metric name and identical labels goes from 500 to 0 after a restart. Is it a new series?

**Answer:** No, the identity has not changed; this is likely a counter reset. Use `rate`/`increase` to compute growth over time instead of raw subtraction.

**Scenario E.** Are a series with `env=""` and a series without `env` guaranteed to have different identities?

**Answer:** No. In the Prometheus model, an empty label is treated as equivalent to an absent label. This is the exception to the statement that adding a label pair creates a new identity.

The core rule to carry into scraping, discovery/relabeling, PromQL, recording/alerting rules, Grafana, and TSDB optimization is: **changing the label set changes the identifying key of time-series data**. Only make such changes after understanding their impact on current data, historical data, queries, and operational cost.
