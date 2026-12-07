# Risk of Losing Series Identity When Dropping Labels and Verification Using Control Data

## 1. Why can dropping a label corrupt data?

In **OBSERVABILITY_METRICS_PROMETHEUS** systems, relabeling helps standardize labels, select targets, limit cardinality, and control data written to the TSDB or sent to remote storage. These operations are used across the workflow from service discovery, scraping, and PromQL queries to recording/alerting rules and Grafana dashboards.

A small change such as dropping `method`, `queue`, `device`, `instance`, or `le` can cause two **originally distinct time series to end up with the same identity**. The dangerous consequence is that Prometheus does not sum series just because their labels match. Depending on the stage and collision scenario, data may be dropped, misinterpreted, cause ingestion errors, or lose portions silently without direct alerts.

This lesson belongs to the **Relabeling** chapter, focusing on two skills:

1. Identifying which labels genuinely distinguish measurement sources and evaluating whether a label transformation preserves series identity.
2. **Verification using control data**: keeping the original dataset as a baseline, running a test configuration branch, and comparing series counts, summed values, remaining labels, and error signals before deploying.

After this lesson, learners will be able to distinguish impacts of `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs`; recognize collisions caused by `labeldrop`, `labelkeep`, or `replace`; design safe verification tests; and choose PromQL aggregation when the true goal is summing metrics.

## 2. What is time series identity?

In Prometheus, a **time series** is identified by the metric name and the complete set of `key=value` label pairs. For regular measurements, samples are appended to that series over time:

```text
http_requests_total{job="checkout",instance="10.0.0.11:8080",method="GET",code="200"} 1200
http_requests_total{job="checkout",instance="10.0.0.11:8080",method="POST",code="200"} 450
```

These are **two distinct series** despite sharing the same metric name, `job`, `instance`, and `code`, because the `method` label differs. Both are independent counters. Having two samples of the same series at two different timestamps is normal; problems arise when **two distinct logical sources are transformed into the same metric name and label set**.

Identity can be expressed symbolically:

```text
Identity(s) = (__name__, labels)

Before relabel:
  A = (http_requests_total, {job=checkout, instance=i1, method=GET})
  B = (http_requests_total, {job=checkout, instance=i1, method=POST})
  A != B

After dropping method:
  F(A) = (http_requests_total, {job=checkout, instance=i1})
  F(B) = (http_requests_total, {job=checkout, instance=i1})
  F(A) = F(B)  <-- DISTINCTION LOST
```

**Identity safety condition** for the series set to preserve: if `A != B` before transformation, then `F(A) != F(B)` after transformation. Put differently, the transformation must preserve distinction among semantically distinct series. This is an *injective* (one-to-one) condition over the **relevant dataset**, not an automatic property of `labeldrop`.

A label may be redundant on one metric yet identity-critical on another. For instance, `owner_team` might just be unneeded metadata, while `le` on a classic histogram is indispensable for storing buckets. Therefore, **never conclude a `labeldrop` regex is safe merely because a few inspected metrics appear unaffected**.

## 3. At which layer does label dropping occur?

Relabeling uses rules of the same form running at different positions:

| Configuration location | Timing | Object modified | Characteristic risk |
| --- | --- | --- | --- |
| `scrape_configs[].relabel_configs` | After discovery, **before HTTP scrape** | Targets and target labels | Dropping target-distinguishing labels turns multiple targets into the same label set; can cause target deduplication, missed replicas, or conflicting data |
| `scrape_configs[].metric_relabel_configs` | After receiving/parsing metrics, **before TSDB ingest** | Scraped metric samples | Dropping labels distinguishing multiple series from the same target causes immediate collisions within a single scrape |
| `remote_write[].write_relabel_configs` | Before forwarding data via remote write | Series/samples on outbound remote path | Local TSDB data stays correct while data sent to remote system loses identity |
| `alert_relabel_configs` | Before sending alerts to Alertmanager | Alert label set | Can accidentally merge two distinct alerts or intentionally strip replica labels for an HA Prometheus pair |

**Distinction:** `metric_relabel_configs` does not apply to certain scraper-generated series such as `up`. Thus `up=1` indicates only that the scrape succeeded per the scraper; it **does not prove all original series survived relabeling intact**.

```mermaid
flowchart TD
    D[Service discovery<br/>target candidates] --> TR[relabel_configs<br/>select and modify target labels]
    TR --> S[HTTP scrape from surviving targets]
    S --> EX[Metric exposition<br/>original series]
    EX --> MR[metric_relabel_configs<br/>modify or drop labels]
    MR --> TS[Local TSDB]
    TS --> P[PromQL / recording rules<br/>Grafana]
    TS --> WR[write_relabel_configs]
    WR --> RW[Remote storage]
    TR -.->|target identity lost| X1[Target collision / missing source]
    MR -.->|metric identity lost| X2[Pre-ingest collision]
    WR -.->|remote identity lost| X3[Receiver-side collision]
```

### 3.1. `labeldrop` and `labelkeep` operate on **label names**

```yaml
# Remove all labels named exactly method:
metric_relabel_configs:
  - action: labeldrop
    regex: method
```

```yaml
# Keep only labels whose names are in the list:
metric_relabel_configs:
  - action: labelkeep
    regex: '__name__|job|instance|route|code'
```

Both actions match **label names**, not label values. Relabeling regexes are normally anchored at both ends; e.g., `regex: method` matches exact name `method`. With `labelkeep`, all labels outside the list are removed; if a distinguishing label is omitted, the impact can spread across unexpected metrics.

In Prometheus, `__name__` is the special label representing the **metric name**. When using `labelkeep` at the metric layer, you must ensure `__name__` is retained; a config that strips the metric name can render samples invalid or no longer represent the intended metric. Do not apply a global `labelkeep` without listing essential labels for every metric family.

### 3.2. `replace` can also cause collisions

Risk is not limited to deletion actions. For example, setting all `region` values to `global` or normalizing originally distinct values onto one shared value is also a many-to-one mapping:

```yaml
metric_relabel_configs:
  - source_labels: [region]
    regex: .+
    target_label: region
    replacement: global
    action: replace
```

If two series are identical except for `region="us-east"` and `region="eu-west"`, after rewriting both become `region="global"`. This carries the same collision risk as `labeldrop`. Likewise, `labelmap` can cause conflicts when multiple distinct label names map onto the same name.

## 4. Control dataset 1 — two series within **one target**

Suppose an exporter on `queue-exporter:9100` exposes pending job counts by queue and worker:

```text
# HELP app_pending_jobs Number of jobs currently pending.
# TYPE app_pending_jobs gauge
app_pending_jobs{queue="high",worker="alpha"} 3
app_pending_jobs{queue="high",worker="beta"} 7
app_pending_jobs{queue="low",worker="alpha"} 2
```

Prometheus adds target labels `job="queue-exporter"` and `instance="queue-exporter:9100"`. The input has **3 series**, where `worker` distinguishes the two series with `queue="high"`.

If the goal is plotting the **total** jobs in the high-priority queue, the right result is `3 + 7 = 10`. However, the following configuration **does not perform addition**:

```yaml
scrape_configs:
  - job_name: queue-exporter
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - action: labeldrop
        regex: worker
```

### 4.1. Before-and-after control table

| Original series | Value | Remaining labels after dropping `worker` | Observation |
| --- | ---: | --- | --- |
| `app_pending_jobs{queue="high",worker="alpha"}` | 3 | `app_pending_jobs{queue="high"}` | Collides in identity with row below |
| `app_pending_jobs{queue="high",worker="beta"}` | 7 | `app_pending_jobs{queue="high"}` | Collides in identity with row above |
| `app_pending_jobs{queue="low",worker="alpha"}` | 2 | `app_pending_jobs{queue="low"}` | No collision in this dataset |

The `job` and `instance` labels are omitted from the table for readability; they are **identical** across all three samples because they come from the same target. After relabeling, both `high` rows share the **entire label set**. Consequently, an output `app_pending_jobs{queue="high"} 10` **does not appear automatically**.

Depending on context, how Prometheus handles collisions, and version, one sample may be kept while the other is dropped (sometimes **with no clear warning**); in other cases, duplicate-timestamp or out-of-order errors may appear. Never claim "Prometheus automatically sums to 10" or "every collision definitely makes `up=0`".

### 4.2. The right way when aggregation is needed

Preserve the original series and compute the sum at the PromQL layer:

```promql
sum by (queue) (app_pending_jobs{job="queue-exporter"})
```

From the example data, the result is:

```text
{queue="high"} 10
{queue="low"}   2
```

At this layer, `sum by` genuinely performs addition, retains the raw series for per-worker debugging, and allows precomputing totals via recording rules if the query is used frequently. Core distinction: **dropping labels alters identity; aggregation operates mathematically on values**.

## 5. Control dataset 2 — losing labels that distinguish **targets**

Consider two instances of the `checkout` service:

```text
http_requests_total{job="checkout",instance="10.0.0.11:8080",code="200"} 10000
http_requests_total{job="checkout",instance="10.0.0.12:8080",code="200"} 1200
```

Each instance has its own counter. An error occurs if target relabeling intentionally sets every `instance` to the same value:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['10.0.0.11:8080', '10.0.0.12:8080']
    relabel_configs:
      - target_label: instance
        replacement: checkout
```

The two `__address__` addresses remain different, yet the final identifying labels can both become `{job="checkout",instance="checkout"}`. Within the same scrape pool, Prometheus may merge/deduplicate targets with completely identical label sets, leaving one source uncollected. In other configurations (e.g., multiple jobs producing colliding series labels), independent sources can contend over writing a single series in the TSDB and cause timestamp errors or erratic charts.

Do not set `instance` to a shared service name across multiple processes if doing so erases target identity. Use:

```text
job=checkout, service=checkout, instance=10.0.0.11:8080
job=checkout, service=checkout, instance=10.0.0.12:8080
```

Then aggregate with:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

For **counters**, apply `rate()` first and then `sum()` so counter resets are detected per series before summing rates. Losing `instance` at ingestion makes recovering per-process data later impossible.

**Easily missed detail:** if you merely `labeldrop` the `instance` label in `relabel_configs` without reassigning it, Prometheus normally auto-populates `instance` with the post-relabeling `__address__`. Therefore, to analyze risk, inspect **final active target labels** rather than assuming a `labeldrop` line always erases target identity.

## 6. Control dataset 3 — histograms, quantiles, and functional labels

Some labels not only distinguish sources, they also carry **metric-type semantics**.

Classic histograms emit multiple bucket series distinguished by `le`:

```text
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 340
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 400
```

If you use:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

All three buckets of the same metric collapse onto `{route="/orders"}`. The data can no longer represent a latency distribution; `histogram_quantile()` for classic histograms requires `le` when aggregating buckets. A config dropping `le` is not a valid histogram cost-reduction technique.

Similarly, Summaries can emit quantile series distinguished by `quantile`. Dropping `quantile` causes different quantiles to collide. For other metrics, `device`, `mountpoint`, `cpu`, `mode`, or `status` are essential labels separating measurements. Classify labels based on **actual metric semantics**, not label name length.

If bucket counts are too large, revisit bucket design during instrumentation, limit which metrics are collected, or build proper aggregated recording rules. Do not blindly delete structural labels and expect the TSDB to reconstruct distributions.

## 7. Verifying with control data: experimental setup

Suppose you have a test exporter returning the exact three `app_pending_jobs` series from Section 4. To verify in a **lab environment**, run **two temporary scrape jobs** against the same endpoint, with different `job_name` values so control and candidate series do not collide solely from sharing a target:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  # Control group: keep worker label on app_pending_jobs intact.
  - job_name: queue-control
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: app_pending_jobs
        action: keep

  # Candidate group: same exporter, same metric, but drop worker.
  - job_name: queue-candidate
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: app_pending_jobs
        action: keep
      - action: labeldrop
        regex: worker
```

In both jobs, the first `keep` rule retains only `app_pending_jobs`, scoping the experiment cleanly. Auto-generated scrape status metrics such as `up` may still appear. The two jobs create **two independent scrapes**; never double load on a production exporter just to test relabeling. Use a lab exporter or staging environment, and remove the test configuration afterward.

### 7.1. Verifying the input data source

Check directly from the network environment where Prometheus runs:

```bash
curl -fsS http://queue-exporter:9100/metrics
```

Confirm the exporter **actually returns** the series by `queue` and `worker`. For simple arithmetic comparison, use fixed values like `3`, `7`, `2` in the lab. If the exporter's values fluctuate continuously, compare over the same time range and treat results as trend checks; avoid comparing instant values at two different timestamps and blaming every difference on relabeling.

### 7.2. Validating syntax, reloading config, and checking target status

```bash
promtool check config prometheus.yml
```

Once the configuration is valid, reload using an enabled mechanism (e.g., send SIGHUP, or POST `/-/reload` when Prometheus has `--web.enable-lifecycle`). Open **Status → Configuration** and **Status → Targets** to confirm both `queue-control` and `queue-candidate` are active and scraping cleanly.

**Limitation of `promtool check config`:** syntax/config validation is not proof that resulting series remain unique; `labeldrop` can be YAML-valid yet semantically broken. Post-scrape data comparison is required.

### 7.3. Querying the control group and candidate group

With the example series, query **series count per queue**:

```promql
count by (queue) (app_pending_jobs{job="queue-control"})
```

```promql
count by (queue) (app_pending_jobs{job="queue-candidate"})
```

Measure **summed value per queue**:

```promql
sum by (queue) (app_pending_jobs{job="queue-control"})
```

```promql
sum by (queue) (app_pending_jobs{job="queue-candidate"})
```

And inspect the concrete series set:

```promql
app_pending_jobs{job=~"queue-control|queue-candidate"}
```

With fixed raw data, expected **control comparison** outcomes:

| Measurement | `queue="high"` | `queue="low"` |
| --- | ---: | ---: |
| Control group series count | **2** | **1** |
| Control group value sum | **10** | **2** |
| Candidate output series count if `worker` dropped | **At most 1 remaining identity** | **1** |
| Business-accurate sum after intentional aggregation | **10** | **2** |

For `queue="high"`, the candidate **cannot represent two distinct workers under one identity**. Depending on Prometheus version and ingestion conditions, candidate queries may show only one of the original sample values, not 10; some cases log/increment error counters, while others do not. This is a **failing result** even though the config is valid and the target remains `UP`.

### 7.4. Reading samples **before → transform → after** to prove collisions

An explicit mapping table lets reviewers spot the root cause immediately instead of staring only at charts:

| Index | Metric name | Abbreviated original label set | Value | Label set after `labeldrop` | Collision? |
| ---: | --- | --- | ---: | --- | --- |
| 1 | `app_pending_jobs` | `queue=high,worker=alpha` | 3 | `queue=high` | Yes, with row 2 |
| 2 | `app_pending_jobs` | `queue=high,worker=beta` | 7 | `queue=high` | Yes, with row 1 |
| 3 | `app_pending_jobs` | `queue=low,worker=alpha` | 2 | `queue=low` | No, in this dataset |

For solid evidence, do not check only written series counts—enumerate **all input label pairs**. Two samples ending up with the same identity after transformation are direct proof that the configuration destroys identity, even if Prometheus logs no ingestion errors.

## 8. Observable signals and limits of each check

| Signal | What do you learn? | What can you NOT conclude? |
| --- | --- | --- |
| HTTP `/metrics` body | Raw data the exporter currently exposes | Does not confirm TSDB stored all series after relabeling |
| `up=1` | Target's latest scrape succeeded | Does not guarantee config preserved all metric series |
| `scrape_samples_scraped` | Number of samples fetched in the scrape | Does not confirm identities remained unique post-transform |
| `scrape_samples_post_metric_relabeling` | Number of samples after metric relabeling | Does not necessarily reflect all collisions from collapsing samples onto one identity |
| `count by (...)` on control group | Current series count along the verified dimension | Does not reveal dropped series unless control is retained |
| `sum by (...)` on control group | Accurate arithmetic sum across distinct series | Not proof that the candidate group still retains all sources |
| Logs and ingest error counters | Some duplicate/out-of-order errors | **Zero errors does not prove zero collisions** |

When suspecting timestamp conflicts, you can check counters exposed by Prometheus (verify exact names and support in your deployed version):

```promql
increase(prometheus_target_scrapes_sample_duplicate_timestamp_total[15m])
```

```promql
increase(prometheus_target_scrapes_sample_out_of_order_total[15m])
```

If a metric is absent in your version, check the appropriate documentation/internal metrics. Even if the result is 0, inspect the before/after label mapping table, because **collisions can be handled silently**, especially when two series from **the same scrape** are collapsed onto one identity by metric relabeling.

### 8.1. Overly broad label-matching patterns

A regex that accidentally covers too many labels:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: '.*id.*'
```

This may remove `request_id`, which should not be a metric label anyway, yet it can also strip `device_id`, `tenant_id`, or labels exporters rely on to distinguish series. **A label having high cardinality does not automatically prove it is useless**. Understand the metric design and decide whether to keep/drop the metric, adjust instrumentation, or aggregate semantically.

### 8.2. Dropping labels at remote write

Suppose the local TSDB holds two series:

```text
queue_depth{cluster="prod-a",queue="critical"} 3
queue_depth{cluster="prod-b",queue="critical"} 7
```

If `remote_write.write_relabel_configs` drops `cluster`, outbound data can collide onto `queue_depth{queue="critical"}` at the receiver. Local dashboards continue working normally, while the remote system may lose samples or raise errors. Editing `metric_relabel_configs` will not fix a fault occurring **after** the TSDB; look at the exact layer where the label was modified.

For HA Prometheus sources, deduplication and `replica` labels must be designed per remote storage backend requirements. Never strip the `replica` label arbitrarily just to "merge" data from multiple Prometheus servers.

## 9. Safe procedure before dropping labels in production

1. **Lock down the goal:** reduce series count, hide a label from dashboards, standardize labels, or calculate a sum? If the goal is summing values, prefer PromQL/recording rules.
2. **List affected metrics:** identify which label names the regex touches and every metric family carrying them. Check counters, gauges, classic/native histograms, and Summaries.
3. **Identify original identity keys:** for each metric family, write down the labels truly distinguishing series. Pay special attention to `instance`, `pod`, `cpu`, `device`, `method`, `code`, `le`, and `quantile`.
4. **Build a before/after mapping table:** sample real data covering all label combinations; flag any pair of distinct series mapping onto the same identity. The pass criterion is **zero colliding pairs** across retained series.
5. **Create an independent control:** use a test environment or separate scrape job with a distinct `job` name to preserve the baseline; test the candidate config against the corresponding data/endpoint.
6. **Compare PromQL and ingest health:** inspect series count, summed values, remaining labels, duplicate/out-of-order errors, `up`, and sample counts. Compare before/after over the same time window.
7. **Assess downstream impact:** check whether recording rules, alerting rules, Grafana dashboards, and remote write filter or group by the label slated for deletion. Expressions can turn empty or shift meaning even when scrapes succeed.
8. **Roll out under control:** run `promtool check config`, reload config, monitor errors and outputs, and keep a rollback ready. Avoid rolling out to all jobs simultaneously without verification.

**Note on history:** after changing a series' labels, Prometheus treats the output as **a different series**. The old series remains in the TSDB until retention expires; querying a time range spanning the change can show both old and new series or data gaps. A label change that breaks uniqueness is even more dangerous because it destroys source information unrecoverable by PromQL.

## 10. Three alternatives when the goal is cost reduction

### 10.1. Aggregating via PromQL and recording rules

To cut repeated query evaluation cost and obtain total metrics by queue, keep detailed series and add a recording rule:

```yaml
groups:
  - name: queue-aggregation
    interval: 30s
    rules:
      - record: app_pending_jobs:sum_by_queue
        expr: sum by (queue) (app_pending_jobs{job="queue-exporter"})
```

The rule generates **new aggregated series** with meaningful computed values. However, recording rules do not automatically delete detailed data and add modest storage cost. Saving resources requires measuring and designing the whole pipeline rather than treating recording rules as free TSDB compression.

For counters:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

The **`rate()` before `sum()`** rule ensures each counter's resets are handled before summing rates.

### 10.2. Dropping **entire metrics/series** when genuinely unneeded

If a group of debug metrics serves no operational need, use `drop` on `__name__` to exclude all corresponding series:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

`drop` removes matching samples from ingestion, unlike `labeldrop` which strips only a label while still attempting to store samples. Even so, the exporter still builds and sends the payload; to save exporter load, adjust instrumentation/collector at the source.

### 10.3. Dropping only truly redundant metadata

A label can be dropped safely if verification proves it **does not distinguish any two series that must be retained**, carries no essential semantics, and no rule/dashboard/downstream system uses it. For example, a `display_group` label sharing the exact same value across every relevant series—while `job` and `instance` already distinguish sources and no pipeline references `display_group`—can be a reasonable candidate. Still, safety must be proven across all affected series, not inferred from a single sample.

## 11. Hands-on exercise: identifying collisions and building a control

A lab exporter exposes:

```text
disk_io_ops_total{device="sda",direction="read"} 500
disk_io_ops_total{device="sda",direction="write"} 200
disk_io_ops_total{device="sdb",direction="read"} 900
disk_io_ops_total{device="sdb",direction="write"} 100
```

Assume the same target, `job`, and `instance`. An engineer plans to drop the `direction` label to "reduce cardinality", applied to this metric:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: disk_io_ops_total
    action: keep
  - action: labeldrop
    regex: direction
```

**Questions:**

1. How many series exist before dropping the label? How many **distinct identities** remain after transformation?
2. Which pairs collide?
3. What are the true values if you want **total read + write per device**?
4. Why does Prometheus potentially staying `up=1` not prove all data was preserved?
5. Propose a control query and a proper solution.

### 11.1. Solution and control data

| Original series | Value | Series after dropping `direction` |
| --- | ---: | --- |
| `disk_io_ops_total{device="sda",direction="read"}` | 500 | `disk_io_ops_total{device="sda"}` |
| `disk_io_ops_total{device="sda",direction="write"}` | 200 | `disk_io_ops_total{device="sda"}` |
| `disk_io_ops_total{device="sdb",direction="read"}` | 900 | `disk_io_ops_total{device="sdb"}` |
| `disk_io_ops_total{device="sdb",direction="write"}` | 100 | `disk_io_ops_total{device="sdb"}` |

**Before transformation:** 4 series. **After transformation:** only 2 identities remain: each `device` has one identity, while both `read`/`write` directions try to write into it. `sda/read` and `sda/write` collide; `sdb/read` and `sdb/write` also collide.

For counters, cumulative totals since startup per device are `sda=700` and `sdb=1000` **at the exact snapshot shown in the prompt**. When **I/O rate per second** is needed, use:

```promql
sum by (device) (
  rate(disk_io_ops_total[5m])
)
```

Query the raw data directly to verify series count:

```promql
count by (device) (disk_io_ops_total)
```

The expected control result is `2` series per device before changes. When running the candidate config on a separate test job, seeing only one series per device provides direct evidence of lost distinguishing labels. `up` reflects target scrape status, not whether all distinct samples survived relabeling.

**Design answer:** keep `direction` on the original metric; use `sum by (device) (rate(...))` or an intentionally designed recording rule. If one direction truly does not need observation, drop entire series by `direction` using `action: drop` after confirming business requirements, rather than deleting the label and causing series collisions.

## 12. Final verification checklist

| Verification question | Passing criterion |
| --- | --- |
| Identified relabel scope? | Know whether the rule runs **before scrape**, **before ingest**, or **before remote write** |
| Identified identity-bearing labels? | Have list of essential labels per affected metric family |
| Have before/after control data? | Have concrete mapping table and queries comparing series counts/values |
| Do any two distinct series share an identity after transform? | **No** across series to retain; if yes, fix design |
| Verified histogram/Summary/counter semantics? | Labels like `le`, `quantile`, and counter-distinguishing labels remain intact |
| Checked for errors and silent sample drops? | Cross-checked raw data, TSDB, `up`, sample counts, logs/ingest counters; never rely on one metric alone |
| Verified dashboards/rules/remote write? | Filters, aggregations, and alerts keep accurate meaning |
| Have a rollback plan? | Saved old config, `promtool` validation, and reload/rollback plan ready |

## 13. Conclusion

**Deleting a label is not aggregation.** A `labeldrop` or `labelkeep` change can collapse two distinct series into a single identity. In target relabeling, this can cause lost targets or source conflicts; in metric relabeling, silent sample drops or ingest errors; in remote write, issues appearing only at the remote backend.

To protect metric accuracy, verify against **raw data with clear identities**, simulate **post-transform labels**, detect every many-to-one mapping, and compare **control/candidate** via PromQL. When a total figure is needed, use proper aggregation and preserve traceability back to the original series.

### References

- [Prometheus — Configuration: Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `labeldrop`, `labelkeep`, `replace` actions and label uniqueness requirements.
- [Prometheus — Metric relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#metric_relabel_configs): pre-ingestion timing and exception for auto-generated metrics like `up`.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `count`, and `by`/`without` grouping.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` and counter reset handling.
- [PromLabs — Understanding Duplicate Samples and Out-of-order Timestamp Errors in Prometheus](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): examples of series collisions and cases where metric relabeling causes silent sample drops.
