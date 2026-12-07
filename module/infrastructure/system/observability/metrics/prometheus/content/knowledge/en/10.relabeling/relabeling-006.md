# labelmap, labelkeep, and labeldrop in Label Set Management

## Lesson objectives

In Prometheus, a time series is identified by **the metric name and the entire label set**. Labels such as `job`, `instance`, `method`, `status_code`, `service`, and `namespace` allow filtering and grouping in PromQL, yet too many labels, labels with constantly changing values, or poorly chosen labels also inflate series count, consume RAM/TSDB, and create confusing dashboards.

Prometheus provides **relabeling** to process labels by rule. The three central actions of this lesson in the **Relabeling** chapter are:

- **`labelmap`**: finds **label names** matching a regex and **copies their values** to new labels named via `replacement`.
- **`labelkeep`**: **keeps** labels whose **names** match a regex, removing all remaining labels in the set being processed.
- **`labeldrop`**: **deletes** labels whose **names** match a regex, keeping the remaining labels.

This lesson belongs to the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting label set design with scraping, discovery, relabeling, PromQL queries, recording/alerting rules, and TSDB costs. After this lesson, you will be able to accurately predict label sets before/after each action, choose the right application stage, verify regexes, and detect risks of losing series uniqueness.

## 1. Why manage label sets?

Suppose a service's metric is:

~~~text
http_requests_total{
  job="checkout",
  instance="10.1.0.7:8080",
  method="POST",
  route="/pay",
  status_code="200",
  team="payments",
  pod_uid="7a3b...",
  build_sha="ad972f"
} 1250
~~~

Labels serve different roles:

| Group | Examples | When to keep |
|---|---|---|
| Target identification | `job`, `instance` | Locate failing instances, keep distinct target series distinguishable |
| Technical/business analysis dimensions | `method`, `route`, `status_code` | Query error rates, traffic, and latency by group |
| Ownership/responsibility | `service`, `team`, `environment` | Dashboards and alerts by service/team |
| Highly volatile operational metadata | `pod_uid`, `build_sha`, `container_id` | Keep only for critical use cases, understanding series churn impact |
| Per-event identifiers | `request_id`, `transaction_id`, `user_id` | **Do not put into metric labels**; use logs/traces or business stores |

Each unique combination of label names and values creates a separate series. Turning `request_id` with millions of values into a label can cause series counts to explode even for a single metric. However, **bulk-deleting labels at ingestion does not turn multiple samples into a valid aggregation**: series that previously differed only by the deleted label can collapse into **the same label set** and produce duplicate samples.

### 1.1. Where relabeling can be used

~~~mermaid
flowchart TD
    SD["Service discovery / static_configs"] --> TR["Target relabeling: relabel_configs"]
    TR --> SCRAPE["HTTP scrape /metrics"]
    SCRAPE --> MR["Metric relabeling: metric_relabel_configs"]
    MR --> TSDB["TSDB: time series"]
    TSDB --> QUERY["PromQL and recording/alerting rules"]
    TSDB --> WR["write_relabel_configs: remote write"]
    WR --> REMOTE["Remote metrics storage"]
    QUERY --> AR["alert_relabel_configs"]
    AR --> AM["Alertmanager"]
~~~

| Configuration | Object processed | Impact |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Target labels**, after discovery, before scrape | Decides which targets are scraped and which labels accompany targets/series |
| `scrape_configs[].metric_relabel_configs` | **Exporter sample labels**, after scrape, before writing to TSDB | Modifies application metric labels; does not apply to auto-generated metrics like `up` |
| `remote_write[].write_relabel_configs` | **Sample labels before sending** | Can alter label sets at remote storage; locally stored data is unchanged by this step |
| `alerting.alert_relabel_configs` | **Alert labels**, after adding external labels, before sending to Alertmanager | Affects alert routing/deduplication; does not change labels of all TSDB series |

The three actions `labelmap`, `labelkeep`, and `labeldrop` share the same core semantics wherever relabeling is used, yet **their operational outcomes differ** because they run at different stages. For example, `labeldrop` in target relabeling can remove a target label attached even to the `up` series; in metric relabeling, it does not remove labels from the auto-generated `up` series.

## 2. Common mechanism: all three actions evaluate label names

A relabeling rule typically looks like:

~~~yaml
- action: labeldrop
  regex: "build_sha|pod_uid"
~~~

With the three actions covered here, the regex is applied to the **name of each label** in the label set; label values are not matched the way `keep`, `drop`, or `replace` do.

| Action | Matched against | Result |
|---|---|---|
| `labelmap` | **Names** of all existing labels | Matching labels have their **values copied** to a new name; source labels still remain at that step |
| `labeldrop` | **Names** of all existing labels | Labels with matching names are deleted |
| `labelkeep` | **Names** of all existing labels | Labels whose names do **not** match are deleted |
| `replace` | Joined values from `source_labels` | Can write or update **one target label** |
| `keep` / `drop` | Joined values from `source_labels` | Keeps or drops the **target/sample** depending on placement |

**Common point of confusion:** `labelkeep` is **not** `keep`. `labelkeep` filters **labels**, not entire targets. `labeldrop` is **not** `drop`. To scrape only pods with the annotation `prometheus.io/scrape=true`, use `keep` with appropriate `source_labels`, not `labelkeep`.

### 2.1. RE2 regex and full-string matching behavior

Prometheus uses **RE2 regexes** and by default anchors relabeling regexes at both ends of the string. Interpretation:

| Regex | Matching label names | Non-matching |
|---|---|---|
| `team` | `team` | `team_owner`, `my_team` |
| `team|service` | `team`, `service` | `team_name` |
| `team.*` | `team`, `team_owner` | `my_team` |
| `.*team.*` | `team`, `my_team`, `team_owner` | `service` |
| `__meta_kubernetes_pod_label_(app|team)` | `__meta_kubernetes_pod_label_app`, `__meta_kubernetes_pod_label_team` | `__meta_kubernetes_pod_label_version` |

Parentheses `(...)` create a **capture group**. In `labelmap`, `replacement: '$1'` extracts the first group's content to form the new label name. Remember to use single-quoted YAML strings when values contain `$`, keeping the value exactly as intended in the configuration.

There is no need to add `^` and `$` in normal regexes because Prometheus already anchors expressions at both ends. To find label names **containing** a middle substring, use `.*substring.*`. Test regex patterns on sample label sets before deploying to production.

### 2.2. Rule order is execution order

Relabeling rules in a list execute **from top to bottom**. Later rules see the label set already modified by earlier rules:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"

  - action: labeldrop
    regex: "team"
~~~

If source label `__meta_kubernetes_pod_label_team="platform"`, the `labelmap` rule creates the copy `team="platform"`. The `labeldrop` rule immediately afterward deletes `team`. Enabling both actions does not mean the new label survives at the end.

If the order is reversed, `labeldrop` removes only any pre-existing `team` label; `labelmap` running afterward can recreate `team` from metadata. Review the **entire pipeline** rather than isolated rules.

## 3. labelmap: turning discovery metadata into regular labels

### 3.1. Meaning

`labelmap` scans **source label names**; when a name matches `regex`, it **copies that label's value** to a **new label name** computed from `replacement`.

Example of a temporary label set from Kubernetes discovery:

~~~text
__address__="10.1.0.7:8080"
job="kubernetes-pods"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_version="v2"
~~~

Rule:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"
~~~

Immediately after the rule, two new labels are added:

~~~text
app="checkout"
team="platform"
~~~

The source labels `__meta_kubernetes_pod_label_app` and `__meta_kubernetes_pod_label_team` **remain during relabeling**. After target relabeling finishes, internal `__*` labels not in the retained set are stripped by Prometheus, so `app` and `team` are the necessary copies to make them available in TSDB/PromQL.

**Note:** `__meta_kubernetes_namespace` does not match the expression above. If you want a `namespace` label, add a specific `replace` rule:

~~~yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
  action: replace
~~~

### 3.2. Why filter label names selectively?

A common configuration is:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(.+)"
  replacement: "$1"
~~~

This configuration copies **every pod label** into metric labels. That can drag in `pod-template-hash`, deployment-version labels, controller-added labels, or dynamic-valued labels. Consequences: series churn, storage cost, unstable dashboards, and even unexpected metadata leaks.

In operations, it is usually better to **allowlist** labels that truly serve filtering/grouping/routing:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(app|team|environment)"
  replacement: "$1"
~~~

In Kubernetes, original label names may be **normalized** in `__meta_*` names (certain punctuation/characters become `_`). Check **Discovered Labels** on the Targets page to verify the actual discovered metadata names before writing regexes.

### 3.3. Kubernetes job example

Suppose Pod discovery has selected Pods with suitable metrics endpoints. Part of the job might look like:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Keep only targets with the opt-in scrape annotation.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      # Intentionally copy app and team labels.
      - action: labelmap
        regex: "__meta_kubernetes_pod_label_(app|team)"
        replacement: "$1"

      # Extract namespace from discovery metadata.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace
~~~

This is an **illustrative relabeling example**; scraping successfully in a real cluster also requires configuring discovery roles/ports/paths, RBAC, networking, TLS, and proper pod selection policies. Do not assume every container/pod always exposes `/metrics` on a default port.

### 3.4. Risks of overwriting labels and creating invalid label names

Because `labelmap` creates destination labels with derived names, several risks exist:

- **Overwriting existing label names:** e.g., the label set already has `team="api"`, while metadata also produces `team="platform"`. Within the same relabel step, the destination can be overwritten; define a clear source of truth.
- **Multiple sources mapping to the same name:** if normalized/captured names collide, ordering and behavior become unpredictable; strictly restrict accepted names.
- **New labels increasing cardinality:** `labelmap` does not aggregate values; it only copies. Copying `instance_id` or `request_id` still creates new label combinations.
- **Label name characters:** depending on versions/protocols, different tools enforce label-name constraints; verify compatibility with clients, remote storage, and dashboards.

**Principle:** copy only labels with long-term value and bounded value sets, and verify final names/values via Targets and PromQL.

## 4. labeldrop: removing labels whose names match

### 4.1. Meaning and example

`labeldrop` applies a regex to **label names**. Given the label set:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
method="POST"
status_code="200"
build_sha="ad972f"
pod_uid="7a3b..."
team="payments"
~~~

A rule in `metric_relabel_configs`:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "build_sha|pod_uid"
~~~

After the rule, `build_sha` and `pod_uid` are deleted; other labels remain. When querying `http_requests_total`, you can still group by `job`, `instance`, `method`, `status_code`, or `team`.

You do not need `source_labels` or `target_label` for `labeldrop`, because this action inspects all current **label names**. Specifying `source_labels` and expecting the regex to compare label **values** reflects a misunderstanding of the mechanism.

### 4.2. labeldrop is not aggregation

Suppose an exporter emits two samples with the same timestamp:

~~~text
orders_processed_total{job="checkout",instance="a:8080",customer_id="c1"} 17
orders_processed_total{job="checkout",instance="a:8080",customer_id="c2"} 9
~~~

If you use:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "customer_id"
~~~

Both samples now share the same label set:

~~~text
orders_processed_total{job="checkout",instance="a:8080"}
~~~

Prometheus **does not add** 17 + 9 into 26 by deleting a label. Within the same scrape, samples with duplicate series/timestamps may be rejected or render the scrape invalid. If two metrics are slices that should be summed, instrument a counter **already summed at the source** or design appropriate metrics instead of relying on `labeldrop`.

At other stages, such as `write_relabel_configs`, collapsing labels can cause series collisions **on the remote system**, even though the local TSDB still preserves the original labels. Check every label distinguishing series before dropping.

### 4.3. When is labeldrop appropriate?

It can be used for supplemental labels not needed in queries and not distinguishing between samples—for example `build_sha` per replica if at any given time each target emits only a unique set of metrics. Even then, dropping `build_sha` causes consecutive deployment phases of the same target to merge into one continuous series; do this only if metric semantics allow it.

Labels requiring careful consideration before deletion:

- `instance`, `pod`, `namespace`: can cause data from different targets to collide onto the same label set.
- `method`, `status_code`, `route`: can cause slices of a business metric to collide within the same scrape.
- `le` on classic histograms: if deleted, distinct buckets collapse onto the same series, breaking `histogram_quantile()`.
- `quantile` on summaries: deletion can make distinct quantiles collide onto the same series.
- `__name__` in metric relabeling: the special label holding the metric name; if deleted, the sample loses its proper metric identity.

For most "fewer labels" requirements, handling it in **instrumentation or the exporter** is clearer and less risky than arbitrarily dropping labels at ingestion.

## 5. labelkeep: using an allowlist of label names

### 5.1. Meaning

`labelkeep` retains labels whose **names** match the regex and removes **every non-matching label**. It is suitable when you know the exact set of label names permitted to pass, though it is a broad-impact action.

For example, keeping only certain labels after scraping:

~~~yaml
metric_relabel_configs:
  - action: labelkeep
    regex: "__name__|job|instance|service|method|status_code|route|le|quantile"
~~~

Label set before:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
service="checkout"
method="POST"
route="/pay"
status_code="200"
team="payments"
build_sha="ad972f"
~~~

Label set after:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
service="checkout"
method="POST"
route="/pay"
status_code="200"
~~~

The two labels `team` and `build_sha` are deleted because their names are not in the allowlist. This **differs** from `labeldrop`: with `labelkeep`, any new label introduced in the future will also be deleted **unless added to the allowlist**.

### 5.2. Why preserve __name__, le, and quantile?

In `metric_relabel_configs`, examples include `__name__` in the regex to retain the metric name. Other critical special labels to watch:

| Label name | Meaning | If deleted indiscriminately |
|---|---|---|
| `__name__` | Metric name | Sample loses valid metric identity, risks being dropped or invalid |
| `job` | Job identifier | Metrics from multiple jobs can collide |
| `instance` | Target distinguisher | Series from different instances can collapse onto the same label set |
| `le` | Bucket boundary of **classic histogram** | Buckets become indistinguishable; `histogram_quantile()` breaks |
| `quantile` | Quantile of **summary** | Distinct quantiles collapse into the same series |
| `method`, `route`, `status_code` | Application dimensions | Distinct observed combinations collide, breaking queries/rules |

`labelkeep` **does not understand individual metric type semantics** to preserve important labels automatically. A generic regex applied across multiple applications might work for a counter while breaking classic histograms or summaries if `le`/`quantile` are forgotten.

### 5.3. labelkeep in target relabeling requires extra caution

An unsafe example:

~~~yaml
relabel_configs:
  - action: labelkeep
    regex: "job|service|team"
~~~

At the target relabeling stage, the label set can contain `__address__`, `__scheme__`, `__metrics_path__`, and internal discovery metadata. Removing `__address__` or other control labels too early can leave targets without a valid scrape address. Removing metadata before downstream `replace`/`keep` rules also starves them of source data.

Therefore, **do not apply a tiny allowlist directly to target labels** without understanding internal labels and processing order. It is usually much easier to control by:

1. Using `keep` to select the right targets.
2. Using `replace` or `labelmap` to build stable labels.
3. Letting Prometheus automatically strip internal metadata labels after target relabeling.
4. When minimizing application labels is needed, evaluating `metric_relabel_configs` **per metric/job**, preserving required identifying and histogram labels.

`labelkeep` operates on **label names**; it does not guarantee "keeping valid metric types" or "keeping targets healthy". Choose it when you have a strict label-set schema contract and can test every affected metric.

## 6. Combined example of labelmap, labeldrop, and labelkeep

Consider a target with the following metadata after discovery:

~~~text
job="kubernetes-pods"
__address__="10.1.0.7:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_build_sha="ad972f"
__meta_kubernetes_pod_label_version="v2"
~~~

Suppose we have the rules:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team|build_sha)"
    replacement: "$1"

  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - action: labeldrop
    regex: "build_sha"
~~~

Step-by-step table:

| Step | Labels added or removed | Key labels remaining |
|---|---|---|
| Before relabel | Only target metadata | `__address__`, `job`, `__meta_*` |
| After `labelmap` | Adds `app="checkout"`, `team="platform"`, `build_sha="ad972f"` | Source metadata still present |
| After `replace` | Adds `namespace="payments"` | Can query by namespace |
| After `labeldrop` | Deletes the `build_sha` copy | `app`, `team`, `namespace` remain |
| End of target relabeling | Internal `__meta_*` labels are stripped automatically | Target retains `job`, `instance` (via default mechanism), `app`, `team`, `namespace`, and needed labels |

If you want to exclude `build_sha`, it is better **not to copy it in the first place**. This example intentionally copies and then drops it to illustrate rule ordering and differences among actions.

Next, the scraped application exposes:

~~~text
http_requests_total{method="POST",status_code="200",route="/pay",debug_trace="trace-123"} 1250
~~~

Target labels are attached to the sample. If `metric_relabel_configs` adds:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "debug_trace"

  - action: labelkeep
    regex: "__name__|job|instance|app|team|namespace|method|status_code|route|le|quantile"
~~~

Expected result for the **illustrative sample**: the metric keeps `job`, `instance`, `app`, `team`, `namespace`, `method`, `status_code`, `route`; `debug_trace` is gone. If any other label existed outside the allowlist, it would also be dropped.

**Do not treat this as a copy-paste production template for all metrics.** For metrics from other libraries carrying semantic labels (such as `handler`, `grpc_code`, or `device`), the allowlist can delete essential labels and cause sample collisions. Inspect actual exposed metrics before applying.

### 6.1. Why not use both labeldrop and labelkeep by default?

Both actions can appear in the same list, but choosing **one clear policy** is usually simpler:

- If there are only 2–3 labels known to be unneeded, prefer `labeldrop` with exact regexes.
- If a data source has a small, stable label contract and must **block any new labels**, consider `labelkeep` with thorough testing.
- If source labels are unstable and you only want to copy a few meaningful discovery labels, use `labelmap` with an allowlist regex or individual `replace` rules.

Each additional rule makes review harder. In particular, using `labelmap` to copy en masse and then `labelkeep` to clean up can accidentally strip critical target/sample labels.

## 7. Designing label policies from PromQL questions

A label should be kept if it serves one of these purposes:

- **Identification:** `instance`, `namespace`, `pod` when replica-level failure analysis is needed.
- **Operational analysis:** `service`, `method`, `route`, `status_code`, `provider` when powering dashboards and SLOs.
- **Ownership and alerting:** `team`, `environment`, `cluster` when serving routing and group aggregation.
- **Bucket/quantile distinction:** `le` and `quantile` when required by metric types.

PromQL example calculating error ratio by `service` before and after dropping `team`:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
~~~

This query does not need `team` if every metric carries `service` and groups properly. However, an alert routed by `team` will lose routing metadata if that label is deleted. Thus, a label may be **unneeded on one dashboard** yet **essential at the alerting/routing step**.

### 7.1. Placing relabeling actions at the right stage

| Need | Suitable configuration | Reason |
|---|---|---|
| Select pods with scrape annotation | `relabel_configs` with `keep` | Avoid sending requests to unneeded targets |
| Convert Kubernetes pod label `app` into `app` label | `relabel_configs` with `labelmap` | `__meta_*` metadata is about to be stripped after target relabeling |
| Remove debug label from app metrics before TSDB | `metric_relabel_configs` with `labeldrop` | Reduce labels/samples at ingestion |
| Enforce allowlist of labels on a fixed-schema job | `metric_relabel_configs` with `labelkeep` | Enforce a tested label schema |
| Drop a label only at remote storage | `write_relabel_configs` with `labeldrop` | Local data remains intact; remote receives adjusted label set |
| Make two HA Prometheus instances send identical alert labels | `alert_relabel_configs` with `labeldrop` on replica label | Affects only alerts sent to Alertmanager; does not alter TSDB |

Alert relabeling example:

~~~yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: "replica"
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

In an HA pair of two Prometheus servers differing only in `replica`, dropping that label before sending alerts helps Alertmanager receive uniform labels for deduplication. **Do this only when both truly monitor the same data set with identical alert semantics**. Dropping `cluster` or `environment` could falsely merge alerts from independent systems.

### 7.2. Special label classes

- `__meta_*`: temporary metadata supplied by service discovery; normally stripped automatically after target relabeling.
- `__address__`, `__scheme__`, `__metrics_path__`: labels controlling scrape address/protocol/path at the target stage.
- `__tmp*`: intermediate labels used across rules in a relabeling list; Prometheus does not reserve this namespace for other internal purposes.
- `__name__`: special label for **metric name** when processing metric series; do not delete it with an overly narrow `labelkeep`.
- `le`, `quantile`: **regular yet semantically vital** labels for classic histograms and summaries.

Do not apply the same allowlist across **every stage**: target relabeling contains control labels that do not exist at metric ingestion; metric relabeling has `__name__` and application-exposed labels; alert relabeling contains only alert labels.

## 8. Cardinality and limits of label deletion

### 8.1. Estimating series count

Suppose a metric has:

- 4 values of `method`,
- 5 values of `status_code`,
- 3 values of `region`,
- 10 values of `service`.

If every combination exists, at most **4 × 5 × 3 × 10 = 600 series** exist for one metric in that scope. Adding a `user_id` label with 100,000 values can expand combinations massively. In practice, actual series depend on **which label combinations actually appear**, target count, and series lifecycle.

`labelmap` does not immediately create extra series if it only copies a label with a deterministic value per target, though it can **pull many new metadata values into series identity** and increase churn when metadata changes. Conversely, `labeldrop` or `labelkeep` can reduce label sets, **yet do not perform valid aggregation**.

### 8.2. Risk of creating collisions

A time series is the pair **metric name + label set**. When a label distinguishing samples or targets is removed, two series can collapse into one:

~~~text
queue_depth{job="worker",instance="pod-a",queue="fast"} 7
queue_depth{job="worker",instance="pod-a",queue="slow"} 12
~~~

If `queue` is dropped, both samples share the identity `queue_depth{job="worker",instance="pod-a"}` at the same timestamp. Prometheus cannot decide whether the value should be 7, 12, or 19; some data may be rejected as duplicate. If you need total queue depth, instrument a total gauge or query `sum without (queue) (queue_depth)` after valid series are stored.

Similarly, dropping `instance` can make two targets write to the same identity at close or different timestamps, breaking counter reset detection and yielding unreliable data. Preserving **series uniqueness** is the primary constraint when applying `labeldrop`/`labelkeep`.

### 8.3. Reducing costs at the right place

- **Before scrape:** dropping unneeded targets via `keep`/`drop` in `relabel_configs` reduces requests and ingestion.
- **At the exporter:** eliminating dynamic metrics/labels at the source reduces payload generation cost and network bandwidth.
- **After scrape:** `metric_relabel_configs` reduces data entering the TSDB, yet the response has already been transferred.
- **Before remote write:** `write_relabel_configs` can reduce outbound data, yet does not reduce costs already incurred in the local TSDB.
- **At query time:** `sum by (...)`/`sum without (...)` aggregates data **after ingestion**, still consuming storage for original series.

Every choice must balance label utility, cost, and data accuracy.

## 9. Verifying relabeling results before deployment

### 9.1. Syntax checking with promtool

With `prometheus.yml` prepared in a test environment:

~~~bash
promtool check config prometheus.yml
~~~

Use **the same `promtool` version as the Prometheus server you plan to deploy** so parser and options match. If using service discovery, the following command inspects discovery and target relabeling output by job name:

~~~bash
promtool check service-discovery prometheus.yml kubernetes-pods
~~~

Permissions/access to the discovery infrastructure are required; the command may fail to fetch live targets if run outside the cluster. A **check config PASS proves only syntax/type validity**, not that post-relabeling labels and samples are semantically right.

### 9.2. Inspecting labels before and after target relabeling

In the Prometheus UI, go to **Status → Targets**, pick a target in the job under test, and check:

- **Discovered Labels**: labels received from discovery, including `__meta_*`.
- **Labels**: final label set on the target after relabeling.
- **Endpoint** and **Last Scrape Error**: confirm scrape address and runtime health.

You can check the API:

~~~bash
curl -fsS http://localhost:9090/api/v1/targets
~~~

The API returns target details including `discoveredLabels` and `labels`. Compare these two objects to verify `labelmap` created the intended labels and which labels `labeldrop`/`labelkeep` removed. `localhost:9090` works only when executed where Prometheus is reachable; from another container, use the appropriate DNS/URL.

If you used `labelmap` yet do not see `app`/`team`:

1. Verify `__meta_*` labels actually exist in discovery.
2. Match the regex against label **names**, especially underscores normalized by Kubernetes.
3. Check whether a subsequent `labelkeep` or `labeldrop` rule removed the newly created label.
4. Confirm changes reloaded successfully and you are inspecting the right job/target.

### 9.3. Inspecting labels of ingested samples

To check which labels stored series carry in Prometheus:

~~~promql
http_requests_total{job="checkout"}
~~~

Or query the HTTP API and inspect names/labels:

~~~bash
curl -G -fsS \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  http://localhost:9090/api/v1/series
~~~

The API returns label sets of matching series. Do not assume every series still has active samples in instant queries just because it appears across an arbitrary API time range; set `start`/`end` to the investigation window and cross-check PromQL at the time of inspection.

To count active series for a metric:

~~~promql
count(http_requests_total{job="checkout"})
~~~

Break down series count by service:

~~~promql
count by (service) (http_requests_total{job="checkout"})
~~~

These counts represent **the number of vector elements at query evaluation time**. They are not the total historical series ever created in the TSDB, and do not replace measuring series churn when labels change.

### 9.4. Measuring impact on scrapes and TSDB

Useful auto-generated metrics:

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

~~~promql
scrape_series_added{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

**Note:** `labeldrop` and `labelkeep` typically alter only **present label names/values**, not necessarily sample counts before/after relabeling. Thus, seeing `scrape_samples_scraped` equal to `scrape_samples_post_metric_relabeling` **does not prove labels were unchanged**. If deleting labels causes series to collide, scrapes can fail or samples be rejected; inspect `up`, Last Scrape Error, and logs.

### 9.5. Safe rollout procedure

1. **Inventory:** List labels from discovery and instrumentation, dashboards/alerts depending on labels, and classic histogram/summary metrics.
2. **Simulate:** Build a **before → after** label table for at least one representative target and metric, including pairs differing only by the label slated for deletion.
3. **Validate YAML:** Run `promtool check config`, verify regexes/actions are in the right stage and rule order.
4. **Staging/canary trial:** Enable on one job or small target subset; compare Labels vs Discovered Labels; monitor `up`, sample counts, and series.
5. **Evaluate queries:** Re-run PromQL from dashboards and recording/alerting rules; check `by/without` behavior and alert routing labels.
6. **Observe TSDB:** Compare active series, series churn, memory, and remote write against pre-deploy baseline.
7. **Expand:** Once compatibility is confirmed, roll out gradually. Keep the old config for rollback and re-verify data after reload.

Prometheus can reload configuration via SIGHUP, or via `POST /-/reload` if enabled and access-controlled. **Never assume a file on disk is the active configuration** until reloaded and confirmed via API/Targets.

## 10. Common errors

| Symptom | Common cause | Action |
|---|---|---|
| Missing `app` label after `labelmap` | Regex did not match actual `__meta_*` name or config not reloaded | Check Discovered Labels and match regex by name |
| `labelmap` creates too many labels | Used `(.+)` regex across all pod labels | Switch to an allowlist of required labels |
| Newly created `team` label disappears again | Subsequent `labeldrop` or `labelkeep` removed it | Read rules strictly in order |
| `labeldrop` fails to delete label | Regex expected to match **value** rather than name, or placed in wrong stage | Check label name and `metric_relabel_configs`/`relabel_configs` placement |
| After `labelkeep`, metrics vanish or scrapes fail | Lost `__name__`, identifying labels, or target control labels | Keep required labels, inspect targets/samples |
| Histogram cannot compute p95 | Deleted `le` on classic histogram or broke bucket label set | Preserve `le`, inspect `_bucket` series |
| Duplicate data or series conflicts | Two previously distinct series differed only by the deleted label | Restore distinguishing label or instrument aggregated metric at source |
| `up=1` yet metrics look wrong | Metric relabel altered labels or dropped samples; auto-generated `up` unaffected | Check raw endpoint, ingested series, and rules |
| Abnormal totals by service | Deleted `instance`/`status_code`/`route` dimension or wrong aggregation | Restore required labels; fix query over raw data |
| Alerts from multiple clusters merged | `alert_relabel_configs` deleted `cluster` or distinguishing label | Drop only `replica` for the matching HA pair |
| Remote storage differs from local Prometheus | `write_relabel_configs` applies only before remote write | Compare local and remote labels |
| Head series/churn rises after labelmap | Copied labels whose values change per pod/version/deployment | Reduce mapped labels and stabilize instrumentation |

### 10.1. Debugging sequence when metrics are missing

First check whether the target still exists and `up=1`. Next inspect the raw metric on the `/metrics` endpoint, search for it in an instant query, and inspect `metric_relabel_configs` and post-ingest results. If the issue occurs only in remote storage, inspect `write_relabel_configs` and remote write status.

A `labelkeep` rule can remove a label and cause **existing PromQL selectors to stop matching**, even while the metric is still ingested. For example, a dashboard querying `http_requests_total{team="payments"}` returns no data if `team` was deleted. Distinguish query selector mismatches from actual scrape failures.

## 11. Practice exercises with answers

### Exercise A — labelmap on Kubernetes metadata

Given temporary labels:

~~~text
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_build_sha="abc"
~~~

And configuration:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(app|team)"
  replacement: "$1"
~~~

**Question:** Which new label names and values are created, and is `build_sha` created?

**Answer:** Creates `app="checkout"` and `team="platform"`, does not create `build_sha` because the regex permits only `app` and `team`. Source metadata labels remain during relabeling, then are stripped automatically after target relabeling unless part of retained internal labels.

### Exercise B — Does labeldrop add two samples?

Input:

~~~text
jobs_total{service="queue",queue="fast"} 10
jobs_total{service="queue",queue="slow"} 20
~~~

Use `labeldrop` with `regex: "queue"`.

**Question:** Does Prometheus produce a single series `jobs_total{service="queue"} 30`?

**Answer:** **No.** Both samples collapse onto the same label set, risking duplicates at the same timestamp. To aggregate, keep the source label and query:

~~~promql
sum without (queue) (jobs_total)
~~~

For counters, when rate of processing is needed, prefer `sum without (queue) (rate(jobs_total[5m]))` to handle counter resets per series before summing.

### Exercise C — labelkeep breaking a histogram

A job exposes a classic histogram:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 20
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 40
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 50
~~~

Configuration:

~~~yaml
metric_relabel_configs:
  - action: labelkeep
    regex: "__name__|job|instance|service"
~~~

**Question:** What is the problem?

**Answer:** The regex **does not keep `le`**. Different buckets end up with the same metric name and label set, causing histogram ingestion/queries to fail or be rejected. Applying `labelkeep` to classic histograms must keep `le`; for summaries, keep `quantile`. Scope allowlist policies strictly to tested metrics/jobs.

### Exercise D — Matching name or value?

Input:

~~~text
team="payments"
team_owner="platform"
service="checkout"
~~~

Rule:

~~~yaml
- action: labeldrop
  regex: "team"
~~~

**Question:** Which labels remain?

**Answer:** `team_owner` and `service` remain. The regex is anchored at both ends, so `team` matches only the exact name `team`. Using `regex: ".*team.*"` would drop both `team` and `team_owner`.

### Exercise E — Choosing the stage to normalize HA alerts

Two Prometheus replicas use identical `external_labels` except `replica=prom-a`/`replica=prom-b`. Alertmanager needs to treat duplicate copies of the same alert as one alert.

**Question:** Where should the rule be placed?

**Answer:** You can use `alerting.alert_relabel_configs` with `action: labeldrop` and `regex: "replica"` before sending to Alertmanager. Do not delete `cluster`, `environment`, or labels distinguishing independent systems; verify actual HA/deduplication configuration.

## 12. Pre-production checklist

- [ ] Clearly state the purpose and stage of each `labelmap`, `labelkeep`, and `labeldrop` action.
- [ ] Verify regexes against **label names**, accounting for RE2 and default full-string matching.
- [ ] `labelmap` copies only needed metadata; checked destination name collisions and dynamic labels.
- [ ] `labeldrop` does not delete labels that cause samples/targets to collapse into the same series.
- [ ] `labelkeep` preserves `__name__`, `job`, `instance`, and required metric dimensions within its scope.
- [ ] Classic histograms keep `le` and summaries keep `quantile` if present in the job.
- [ ] Did not accidentally strip `__address__` or metadata needed by downstream target rules.
- [ ] Metrics with per-event ID labels are fixed in instrumentation when needed, not merely scrubbed post-scrape.
- [ ] `promtool check config` PASSES and target discovery is verified in a live environment.
- [ ] Monitored `up`, raw metrics, post-relabel samples, series churn, and TSDB head series.
- [ ] Tested PromQL, recording/alerting rules, and Grafana dashboards against the new label set.
- [ ] Remote write and alert routing/deduplication are unaffected unintentionally.
- [ ] Previous configuration backed up for rollback and reload confirmed successful.

**Key takeaway:** `labelmap` **copies values by source label name**, `labeldrop` **deletes matching label names**, and `labelkeep` **keeps only matching label names**. All three operate on **label names**. The decisive factors are **where they are applied**, **execution order**, and **which labels must remain so series stay unique and meaningful**.

## References

1. [Prometheus — Configuration: relabel_config and relabel actions](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
3. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
4. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
5. [Prometheus — Instrumentation: cardinality](https://prometheus.io/docs/practices/instrumentation/)
6. [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
7. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
