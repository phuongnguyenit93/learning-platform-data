# Target Missing Due to Service Discovery or Dropped by Relabeling

## 1. Scenario: The Application Is Running, Yet Prometheus Has No Target

The operations team deploys `checkout` into the `payments` namespace. The application returns HTTP 200 for `/metrics` when accessed from a monitoring Pod, yet the Prometheus **Status → Targets** table does not show `checkout`. The dashboard reports "No data"; the query:

```promql
up{job="checkout"}
```

returns an **empty vector**, not `0`.

There are at least two completely different investigation paths:

1. **Service discovery (SD) does not discover the object**: the job is not configured properly, the namespace/selector/RBAC does not allow finding the Pod/Service/EndpointSlice, the SD file does not contain the target, or the object does not have an endpoint yet.
2. **Service discovery found it, but target relabeling drops the object**: a `keep`, `drop`, `keepequal`, `dropequal`, or `hashmod` combined with `keep` rule resulted in dropping the target. That target is not scraped, so Prometheus **does not generate an `up` series for it**.

There is a third group to isolate: **the target still appears in Targets but in the DOWN state** due to an HTTP/TLS/auth/network/exporter error. This third group is not the primary focus of the "target missing" topic; modifying scrape timeout cannot recreate a target that was dropped beforehand.

### Scope and Objectives

This lesson belongs to the **Troubleshooting** chapter, titled **"Target Missing Due to Service Discovery or Dropped by Relabeling"**, in the `OBSERVABILITY_METRICS_PROMETHEUS` module covering the scrape model, discovery, relabeling, PromQL, rules, TSDB, Grafana, cardinality, and Prometheus operations. `SPECIAL_NOTE` is provided empty, with no additional special academic constraints.

After this lesson, learners can:

1. Draw the flow **SD → discovered target → target relabeling → active target → scrape → metric relabeling → TSDB**.
2. Separate the states **undiscovered**, **dropped**, **active but DOWN**, **UP but metric missing**, and **PromQL selecting wrong labels**.
3. Use **Status → Service Discovery**, **Status → Targets**, the `/api/v1/targets` API, and **Status → Configuration** to identify the stage where the failure occurs.
4. Read `discoveredLabels`, `labels`, `scrapePool`, `scrapeUrl`, `health`, and `lastError` in the API.
5. Explain why `keep` drops a target when the regex does not match, and `drop` drops a target when the regex matches.
6. Manually trace relabel steps in order, including `source_labels` concatenation, regex matching, `replace`, `labelmap`, and `__address__`.
7. Know the differences between `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs`.
8. Investigate Kubernetes SD/ServiceMonitor/PodMonitor via namespace, labels, named ports, EndpointSlices, RBAC, and Operator selectors.
9. Run a safe lab using `file_sd_configs`, keeping one target and dropping one target, then restoring it.
10. Design diagnostic queries and alerts that do not rely solely on `up == 0`.
11. Control configuration edits via one small change at a time, testing with `promtool check config`, observing before/after, and having a rollback plan.
12. Recognize mistakes that lose all targets or create double scraping/cardinality explosions when "quick fixing."

## 2. Target Processing Flow in Prometheus

```mermaid
flowchart TD
    CONFIG["scrape_config<br/>job + SD configuration"]
    SD["Discovery provider<br/>Kubernetes / file / DNS / static / Consul"]
    RAW["Discovered targets<br/>__address__ + __meta_* + user labels"]
    RELABEL["relabel_configs<br/>target-level: keep/drop/replace"]
    DROP["Dropped target<br/>No scrape, no up series"]
    ACTIVE["Active target<br/>final labels + scrape URL"]
    SCRAPE["HTTP GET /metrics"]
    DOWN["Scrape failed<br/>up=0 if scheduler operates"]
    OK["Scrape succeeded<br/>up=1"]
    METRIC["metric_relabel_configs<br/>filter/modify samples"]
    TSDB["TSDB / PromQL / Grafana"]

    CONFIG --> SD --> RAW --> RELABEL
    RELABEL -->|"relabel rejects"| DROP
    RELABEL -->|"target kept"| ACTIVE
    ACTIVE --> SCRAPE
    SCRAPE -->|"failure"| DOWN
    SCRAPE -->|"success"| OK --> METRIC --> TSDB
```

This is a **causal decision tree**; you should not jump straight from "Grafana doesn't see the metric" to increasing `scrape_timeout`.

### 2.1. Discovery Produces No Target

For example, `kubernetes_sd_configs` only watches the `monitoring` namespace while the application is in `payments`. Even though the app Pod is ready and the exporter is running, Prometheus never receives the Pod's metadata to evaluate relabeling.

**Failure location:** provider/scope/configuration/RBAC, or the object does not exist as expected.

### 2.2. Discovery Produces a Target, Relabel Drops It

For example, Prometheus discovers:

```text
__address__="10.42.5.11:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_annotation_prometheus_io_scrape="false"
```

but the rule:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    action: keep
    regex: "true"
```

will **drop** the object because the value is `false`. The target is dropped before the HTTP GET, so **there is no `up=0` for that target**.

**Failure location:** target relabeling, metadata/regex mismatch, or a changed target selection policy.

### 2.3. Target Exists, Scrape Fails

For example, the target remains active with `scrapeUrl="http://10.42.5.11:8080/metrics"` while the app listens on port 9090; the target shows DOWN, `lastError` may be `connection refused`, and:

```promql
up{job="checkout",instance="10.42.5.11:8080"}
```

is usually `0` if the scrape scheduler is running. This is a **scrape failure**, not a relabel drop.

### 2.4. Target Is UP, Yet the Metric Disappears

A target with `up=1` proves the scrape succeeded at the endpoint level. It does not prove the exporter has the metric `http_requests_total`; the metric may not be exposed, may be dropped by `metric_relabel_configs`, renamed, or have no samples because no activity has occurred yet.

### 2.5. Metric Has Data, Yet PromQL Filters Incorrectly

A job relabel rule might change `job="checkout"` to `job="kubernetes-pods"` or `namespace="payments"` to another label. The old query `up{job="checkout"}` returns empty while `up` actually still has series. Before concluding a target does not exist, query more broadly and inspect the final labels.

## 3. 60-Second Incident Triage Matrix

| Symptom | Visible in SD? | Target active? | `up` | Investigation direction |
| --- | --- | --- | --- | --- |
| Job missing from loaded configuration | No | No | Empty | `Status → Configuration`, reload |
| SD returns 0 objects | No | No | Empty | Namespace, selector, file contents, API/RBAC |
| Object appears but dropped by `keep` | Yes | No | Empty | `Service Discovery`, dropped targets, relabel |
| Active target but exporter error | Yes | Yes, DOWN | 0 | `lastError`, URL, DNS/TLS/auth |
| Active target, endpoint 200, metric filtered | Yes | Yes, UP | 1 | `metric_relabel_configs`, exposition |
| Target UP, wrong `job`/`instance` in query | Yes | Yes, UP | Present under other labels | Inspect target labels |
| `up` empty because job has no targets at all | No or dropped | No | Empty | Distinguish SD vs relabel |
| Prometheus server completely dead | Cannot query | Cannot query | No new samples | Independent observer/blackbox |
| Remote backend has no data, local has data | Yes | Yes | Present locally | Remote write/tenant/datasource, not SD |

**Practical rule:** before checking ports and TLS, answer the question "Did Prometheus **intend to attempt** scraping this endpoint?" using Targets/Service Discovery.

## 4. Two Key Screens: Service Discovery and Targets

### 4.1. Service Discovery

In the Prometheus UI, open **Status → Service Discovery** (menu names may vary by UI version). Inspect each discovered target group and the labels received from the provider before relabeling:

- `__address__`: intended target address.
- `__meta_*`: metadata generated by the SD provider.
- User-defined labels in static/file SD.
- Final state: **kept** or **dropped** after relabeling.

Starting in Prometheus **3.8.0**, the UI includes a **relabeling visualizer** allowing you to inspect each rule application step and before/after labels, helping pinpoint the rule that dropped a target. Older UIs/versions may only display before/after labels or lists without the visualizer. Do not rely on identical button names across all versions.

### 4.2. Targets

Open **Status → Targets** to inspect:

- **Active targets**: targets kept after target relabeling.
- `health`: up/down/unknown.
- `lastScrape`, `lastError`, `lastScrapeDuration`.
- `scrapeUrl`: the endpoint Prometheus actually calls.
- Final labels such as `job`, `instance`, `namespace`, `service`.

If a target is **not active** because `keep/drop` rejected it, it has no last scrape error. You cannot expect a `lastError` for a target that was never scraped.

### 4.3. When Dropped Targets Are Not Fully Displayed

Prometheus has `keep_dropped_targets` in `scrape_config`:

```yaml
scrape_configs:
  - job_name: example
    keep_dropped_targets: 100
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

According to current configuration documentation, the default value `0` means **no limit on the number of dropped targets kept in memory**, not "do not show dropped targets." Setting a finite limit, such as 100 or 1,000, is a way to reduce memory pressure when SD churn is high. When a limit is set, `droppedTargets` may only be **a subset**; a target's absence from the dropped list does not prove the provider never discovered it.

**Do not set `keep_dropped_targets` to unlimited on a cluster with tens of thousands of targets just to debug.** Choose a controlled limit, record the observation window, and reapply an appropriate retention policy.

## 5. Official API: Distinguishing Discovered and Relabeled Targets

Prometheus provides the HTTP API `GET /api/v1/targets`. Example:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Query only active or dropped targets:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

You can filter by scrape pool:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'scrapePool=checkout'
```

### 5.1. Fields to Read

| JSON field | Meaning | Condition |
| --- | --- | --- |
| `data.activeTargets` | Targets kept after relabeling | Typically always an array |
| `data.droppedTargets` | Targets dropped and retained for observation | May be capped |
| `discoveredLabels` | Labels provided by SD **before relabeling** | Active and dropped |
| `labels` | Labels **after relabeling** | Primarily active targets |
| `scrapePool` | Corresponding job/scrape pool | Present for target |
| `scrapeUrl` | Final URL used for scraping | Active target |
| `health` | Scrape health state | Active target |
| `lastError` | Most recent scrape error | Active target |
| `lastScrape` | Timestamp of the most recent HTTP scrape | Active target |

### 5.2. Simplified JSON Example

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.7:8080",
          "__meta_kubernetes_namespace": "payments",
          "__meta_kubernetes_pod_label_app": "checkout",
          "job": "checkout"
        },
        "labels": {
          "job": "checkout",
          "instance": "10.0.0.7:8080",
          "namespace": "payments"
        },
        "scrapePool": "checkout",
        "scrapeUrl": "http://10.0.0.7:8080/metrics",
        "lastError": "",
        "health": "up"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.8:8080",
          "__meta_kubernetes_namespace": "staging",
          "__meta_kubernetes_pod_label_app": "checkout"
        },
        "scrapePool": "checkout"
      }
    ]
  }
}
```

This is a simplified example to illustrate the fields; actual JSON includes additional fields/timestamps and may change across versions.

### 5.3. Key Interpretations

- If `discoveredLabels` contains the target Pod you are looking for, yet the target is in `droppedTargets` → **SD succeeded**, and the bug/policy lies in target relabeling.
- If `activeTargets` contains the target with `health=down` → **it was not dropped**.
- If `activeTargets` contains the target with unexpected `labels.job` → check job/relabel labels and PromQL selectors.
- If it appears in neither active nor dropped → SD may not have discovered it, the target left discovery, the dropped cache was capped, or you are looking at the wrong server/scrape pool.

## 6. Checking Which Configuration Prometheus Is Actually Running

A file in Git or on local disk is **not necessarily** the runtime configuration loaded by Prometheus.

### 6.1. Static Validation

```bash
promtool check config prometheus.yml
```

This command validates that YAML/schema/Prometheus config syntax is valid; it does **not** prove SD succeeds or relabeling keeps the target.

### 6.2. Loaded Configuration

In the UI open **Status → Configuration**, or via API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Look for `scrape_configs` containing the expected `job_name`, `file_sd_configs`/`kubernetes_sd_configs`, and active `relabel_configs`.

If Prometheus is using a different config from the file you just edited, investigate `--config.file`, ConfigMap/Secret mounts, Operator-generated configs, deployment controllers, or config reloads.

### 6.3. Reload Success

```promql
prometheus_config_last_reload_successful
```

`1` typically indicates the most recent reload succeeded; `0` indicates failure. If reload fails, the server may continue running the old configuration. Do not assume a new job is loaded just because a repository PR was merged.

### 6.4. Avoid Opening Admin APIs for Debugging

GET `/api/v1/status/config` typically requires only read API access; reload/admin permissions are separate. Do not enable `--web.enable-admin-api` or `--web.enable-lifecycle` merely to inspect targets. Protect config read access since its contents can expose topology.

## 7. Minimal Triage Decision Tree

```text
PromQL returns empty for up{job="checkout"}
          |
          v
[A] Does the Prometheus HTTP API respond?
  +-- No: check process/web/network/external observer.
  +-- Yes
       |
       v
[B] Is job checkout present in Status > Configuration?
  +-- No: deployment/config/reload/Operator selection.
  +-- Yes
       |
       v
[C] Is the target in activeTargets?
  +-- Yes:
  |    +-- health=down → Scrape URL/TLS/auth/network/exporter error.
  |    +-- health=up → Inspect labels + metric_relabel + query scope.
  +-- No
       |
       v
[D] Is it in droppedTargets or SD UI?
  +-- Yes: Inspect discoveredLabels, each relabel rule, and keep/drop.
  +-- No: SD source/scope/permissions, cache cap, or wrong scrapePool.
       |
       v
[E] Verify with config + provider object + logs, apply minimal fix.
       |
       v
[F] Reload, observe active target, up, sample count, and rollback plan.
```

**Do not rely on a single signal.** Combined cases exist: one ServiceMonitor may be ignored by the Operator while an older job of the same name scrapes a different target; or a target is discovered but dropped by a regex, and then a query uses the wrong job, sending diagnostics in circles.

## 8. Distinguishing "No Series" from "Series with Value 0"

### 8.1. A DOWN Target Has `up=0`

If a target is kept and the scrape scheduler runs but the HTTP scrape fails, Prometheus normally generates:

```text
up{job="checkout",instance="10.0.0.7:8080"} 0
```

In this case, `up == 0` can fire an alert.

### 8.2. A Dropped Target Has No `up`

If `relabel_configs` drops a target, the scrape scheduler sends no HTTP request to it and therefore produces no `up=0` **for that target**. If a target was previously active and then dropped, the old time series may remain in history and expire via staleness/lookback.

### 8.3. `absent` Checks the Expected Target Set

```promql
absent(up{job="checkout"})
```

If the entire job has no active series at query time, the result may be a single sample with value 1. However, it will not detect one missing Pod out of **10 Pods** if nine Pods still produce `up`. Per-target alerting requires an inventory/expected target series or exact instance identity.

### 8.4. `up` Remains While Business Metrics Disappear

```promql
up{job="checkout"} == 1
```

can still be true while:

```promql
http_requests_total{job="checkout"}
```

is empty because the exporter no longer exposes the family, metric relabel dropped it, no events have occurred yet, the metric name changed, or query labels are wrong. Do not classify this case as "target missing" before verifying Targets.

### 8.5. Queries Against Another Backend Do Not Reflect Local Target Inventory

Grafana may query Mimir/Thanos/VictoriaMetrics or another Prometheus with labels altered by remote write/federation. An active target in Prometheus A does not necessarily have `up` in backend B if remote write fails, the tenant differs, or remote labels differ. When debugging SD, **first inspect the API of the Prometheus actually performing the SD/scrape**.

## 9. Target Relabeling: Finding the Exact Rule That Drops the Target

`relabel_configs` runs **in order** on each discovered target. A rule can modify labels or drop the object. Once a rule drops a target, subsequent rules do not run for that target.

### 9.1. Configuration Fields to Understand

```yaml
relabel_configs:
  - source_labels: [label_a, label_b]
    separator: ";"
    regex: "(.*)"
    target_label: output_label
    replacement: "$1"
    action: replace
```

- `source_labels`: list of source labels; when multiple labels are specified, they are joined using `separator`, which defaults to `;`.
- `regex`: RE2 expression **anchored at the start and end of the string** per relabel semantics.
- `action`: operation such as `replace`, `keep`, `drop`, `labelmap`.
- `target_label`: destination label written when applicable to the action.
- `replacement`: replacement template, which may reference capture groups `$1`, `$2`.

### 9.2. `keep`: Drop When Not Matching

```yaml
- source_labels: [__meta_kubernetes_namespace]
  action: keep
  regex: payments
```

| Namespace | Matches `payments`? | Result |
| --- | --- | --- |
| `payments` | Yes | Keep |
| `monitoring` | No | Drop |
| `payments-v2` | No | Drop |
| Label missing | No | Drop |

### 9.3. `drop`: Drop When Matching

```yaml
- source_labels: [__meta_kubernetes_pod_phase]
  action: drop
  regex: "Succeeded|Failed"
```

A `Running` target is kept; a `Succeeded` or `Failed` target is dropped. This selects solely on **label value**, without checking HTTP readiness.

### 9.4. Annotation Rules Can Drop Every Pod

```yaml
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
  action: keep
  regex: "true"
```

If an application lacks the `prometheus.io/scrape=true` annotation, or the annotation is `True`/`false`/empty, the regex fails to match → the target is dropped. Prometheus does not report an error on its own: this may be a **valid opt-in policy**. Before editing, know who owns the metadata contract.

### 9.5. Concatenating Multiple `source_labels`

```yaml
- source_labels:
    - __meta_kubernetes_namespace
    - __meta_kubernetes_pod_label_app
  separator: ";"
  regex: "payments;checkout"
  action: keep
```

The actual value evaluated is `payments;checkout`. A regex `checkout` will **not** match the entire string; omitting `payments;` drops the target.

### 9.6. Regexes Are Fully Anchored

- `regex: checkout` does not match `checkout-v2`.
- `regex: "checkout.*"` matches `checkout` and `checkout-v2`.
- `regex: ".*"` even matches an **empty string**; a `drop` with this regex can drop all targets.
- `regex: ".+"` requires at least one character.
- `regex: "true"` does not match `True` because matching is case-sensitive.

RE2 expressions do not support all PCRE features. When a regex includes backslashes like `\d+`, YAML single quotes reduce escaping hazards.

### 9.7. `replace` Does Not Decide Keep/Drop by Itself

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
  action: replace
```

Its purpose is to copy metadata to a final label. To filter namespaces, you need a separate `keep/drop`. An empty label may be omitted when storing the labelset, but that does not mean a `replace` rule drops the target by default.

## 10. Special Labels and Mistakes Caused by Misunderstood Label Names

### 10.1. `__address__`, `__scheme__`, and `__metrics_path__`

- `__address__`: host:port of the target, e.g., `10.42.0.8:8080`.
- `__scheme__`: `http` or `https`.
- `__metrics_path__`: `/metrics`, `/actuator/prometheus`, etc.
- `__param_x`: query parameter `x` if used in the scrape.

To change the metrics path:

```yaml
- target_label: __metrics_path__
  replacement: /actuator/prometheus
  action: replace
```

A path mistake usually leaves the target **active but DOWN with 404**, rather than making it disappear from Targets.

### 10.2. Rewriting Address from Pod IP and Port Annotation

```yaml
- source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ";"
  regex: "(.+);([0-9]+)"
  target_label: __address__
  replacement: "$1:$2"
  action: replace
```

Pod IP `10.42.0.8` + port annotation `9090` → `10.42.0.8:9090`. If the annotation is missing, the regex does not match and the old address is kept; this can result in **wrong port while still active**. To enforce the port annotation, check for a valid value in a separate `keep` rule.

### 10.3. `__meta_*` Exist Only During the SD/Relabel Stage

Meta labels like `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_label_app`, and `__meta_kubernetes_pod_container_port_name` are internal. After relabeling, `__*` labels are typically stripped from final labels. To keep the namespace:

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
```

Not seeing `__meta_kubernetes_namespace` on `up` **does not prove SD lacked metadata**; inspect `discoveredLabels`.

### 10.4. `job` and `instance`

`job` starts from `job_name`, while `instance` defaults to the final `__address__` unless explicitly assigned. After relabeling, `job`/`instance` may differ from old dashboard values. Before troubleshooting PromQL, inspect the **relabeled labels**.

### 10.5. Temporary `__tmp_*` Labels

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: __tmp_namespace
  action: replace
- source_labels: [__tmp_namespace]
  regex: payments
  action: keep
```

Changing rule order causes the `keep` rule to read a temporary label that has not been created yet; the target gets dropped.

## 11. Hand-Calculated Example: Four Targets, Three Filters

The Pod SD provider produces four discovered targets:

| Target | Namespace | App | Container port name |
| --- | --- | --- | --- |
| A | payments | checkout | metrics |
| B | payments | billing | metrics |
| C | monitoring | checkout | metrics |
| D | payments | checkout | http |

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: payments
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: checkout
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    action: keep
    regex: metrics
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

| Target | Rule 1 | Rule 2 | Rule 3 | Result |
| --- | --- | --- | --- | --- |
| A | Keep | Keep | Keep | Active |
| B | Keep | **Drop** | Not run | Dropped due to app |
| C | **Drop** | Not run | Not run | Dropped due to namespace |
| D | Keep | Keep | **Drop** | Dropped due to port name |

For A, after cleanup:

```text
job="kubernetes-pods"
instance="10.42.0.8:8080"
namespace="payments"
app="checkout"
```

`job` and address are illustrative; when applying this in practice, read the actual config and Pod IP/port. Rules four and five do not run for B/C/D because they were already dropped earlier.

### 11.1. A Single Port Name Change Can Lose a Target

If the app team renames the port from `metrics` to `http-metrics`, the `regex: metrics` filter drops the target even though the numeric port is still 8080 and the HTTP exporter works fine. Check the **declared container port name** and the SD role in use.

### 11.2. Do Not "Fix" Everything with `regex: ".*"` Across Rules

Doing so can scrape billing, monitoring, or unrelated ports, causing series/cardinality growth and violating data scope boundaries. Fix only the exact mismatched selector/metadata contract.

## 12. `labelmap`, `labeldrop`, and `labelkeep` Are Not Equivalent to `keep/drop`

### 12.1. `labelmap`

```yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(.+)"
  replacement: "$1"
```

Copies metadata labels to labels without the internal prefix. For example, Pod label `app=checkout` becomes target label `app=checkout`. It does not drop targets on its own; copying **all** Pod labels (UID/revision/hash) can increase cardinality.

### 12.2. `labeldrop`

```yaml
- action: labeldrop
  regex: "pod_template_hash|controller_revision_hash"
```

Deletes **labels whose names** match, not targets carrying those hash values. Accidentally deleting `job`/`instance` can make different workloads identical and cause sample collisions.

### 12.3. `labelkeep`

```yaml
- action: labelkeep
  regex: "job|instance|namespace|app"
```

Keeps those **label names** and drops other labels. If placed before a `keep` rule that reads `__meta_kubernetes_pod_label_app`, the later rule may receive only an empty string and drop everything. Action order determines the outcome.

### 12.4. `hashmod` and Sharding

```yaml
- source_labels: [__address__]
  modulus: 2
  target_label: __tmp_hash
  action: hashmod
- source_labels: [__tmp_hash]
  regex: "0"
  action: keep
```

Prometheus shard 0 only keeps a subset of targets. A target missing on shard 0 **may legitimately reside on shard 1**, rather than being an SD error. Inspect all shards and target allocation before disabling sharding.

### 12.5. `keepequal`/`dropequal`

Compares the concatenated value of `source_labels` against the value of `target_label`; not equivalent to regex `keep/drop`. A missing, misspelled, or previously modified `target_label` can skew all decisions.

## 13. Distinguishing Target Relabeling, Metric Relabeling, and Remote-Write Relabeling

| Configuration | When does it run? | Can it make a target disappear? |
| --- | --- | --- |
| `relabel_configs` | **Before scrape** | **Yes** via `keep/drop` |
| `metric_relabel_configs` | **After scrape**, before local ingest | No; affects metrics/samples only |
| `write_relabel_configs` | Before sending via remote_write | Does not drop local target |
| `alert_relabel_configs` | Before Alertmanager | Unrelated to scrape targets |

### 13.1. Target Relabel Drop

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: checkout
```

If `app` differs, no scrape occurs → no separate `up` series for the dropped target.

### 13.2. Metric Relabel Drop

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total"
    action: drop
```

The target can be **UP**, yet the `http_requests_total` metric disappears from local TSDB. Metric relabeling **does not apply** to auto-generated series such as `up`.

### 13.3. Remote-Write Relabel Drop

```yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/push"
    write_relabel_configs:
      - source_labels: [job]
        regex: checkout
        action: drop
```

Only samples going to remote storage are filtered; local Prometheus still has the target and local `up`. The URL is illustrative, not a production endpoint.

### 13.4. Triage Flow When Remote Grafana Misses a Metric

1. Is the target active in the scrape-owning Prometheus?
2. `up=1` but metric missing locally → exporter/metric relabel/naming.
3. Metric present locally but missing remotely → remote_write queue, write relabel, tenant, and query datasource.
4. Target not active → SD or target relabeling.

## 14. Concrete Value Table for Regex Debugging

| Source value | Regex | Action | Target kept? |
| --- | --- | --- | --- |
| `checkout` | `checkout` | keep | Yes |
| `checkout-v2` | `checkout` | keep | No |
| `checkout-v2` | `checkout.*` | keep | Yes |
| `checkout` | `.*checkout.*` | drop | No |
| Empty string | `.*` | keep | Yes |
| Empty string | `.+` | keep | No |
| `payments;checkout` | `checkout` | keep | No |
| `payments;checkout` | `payments;checkout` | keep | Yes |
| `True` | `true` | keep | No |
| `true` | `true` | keep | Yes |

### 14.1. Key Spelling Matters as Much as Value

`__meta_kubernetes_pod_label_app` (Pod) differs from `__meta_kubernetes_service_label_app` (Service/EndpointSlice). A `keep` rule reading the wrong meta label gets an empty string and can drop all targets after switching SD roles.

### 14.2. Normalize Before Comparing

```yaml
- source_labels: [__meta_kubernetes_pod_label_environment]
  target_label: __tmp_env
  action: lowercase
- source_labels: [__tmp_env]
  action: keep
  regex: prod
```

A Pod labeled `environment=Prod` is lowercased to `prod` and kept. Reversing these two rules leaves `__tmp_env` unset, and the target is dropped.

### 14.3. Do Not Accidentally Broaden Scope with Regex Wildcards

Only change a regex from `prod` to `.*prod.*` after reviewing values like `nonprod`, `preprod`, and `production`. An unintentionally broader match can increase ingestion, incur cost, or violate environment isolation.

## 15. Which Service Discovery Source, Which Object to Inspect?

"Discovery sees no target" has different causes depending on the provider. Identify **which provider the job actually uses** before running checks.

| Provider | Input objects | Common causes of 0 targets |
| --- | --- | --- |
| `static_configs` | `targets` in config | Wrong job, config not reloaded, target not in job |
| `file_sd_configs` | JSON/YAML files containing target groups | Wrong path, file not mounted, invalid JSON, empty group |
| `http_sd_configs` | HTTP endpoint returning JSON target groups | DNS/HTTP auth/non-200 status, invalid JSON, endpoint returns `[]` |
| `dns_sd_configs` | DNS A/AAAA/SRV records | Record missing, wrong domain, DNS resolver failure |
| `kubernetes_sd_configs` | Kubernetes Pod/Service/EndpointSlice/Ingress/Node | Wrong role/namespace/selector, missing RBAC, endpoints not generated |
| `consul_sd_configs` | Consul services | Registry/service tag filter, ACL token, health/namespace scope |
| `ec2_sd_configs` | Cloud instance inventory | Credentials/region/filter, missing IAM read, no instances yet |
| Other cloud SD | Provider-specific APIs | API permissions, scope, stale tags, response errors |

A `keep/drop` rule cannot drop an object that SD **never produced**. Conversely, you can configure SD completely right and still lose the target in relabeling.

### 15.1. Static Targets Have No External SD Provider

```yaml
scrape_configs:
  - job_name: checkout-static
    static_configs:
      - targets: ["checkout.internal:8080"]
```

If the job exists in runtime config and no `relabel_configs` drops the target, it must have an active target — even if HTTP scraping fails. If missing, check which server you are viewing, the scrape pool, config reload, and whether a config generator adds relabel rules.

### 15.2. File SD: Check File Contents, Not Just Filename

```yaml
file_sd_configs:
  - files:
      - /etc/prometheus/targets/checkout.json
    refresh_interval: 30s
```

Valid YAML/JSON must follow the target group format. JSON example:

```json
[
  {
    "targets": ["checkout-1.internal:8080"],
    "labels": {
      "env": "prod",
      "team": "payments"
    }
  }
]
```

If the file contains `[]`, there are no discovered targets. If the volume mount lacks the file or the path changed, check the process filesystem namespace and provider logs. `promtool check config` validates syntax but **does not guarantee all targets will appear at runtime when provider data changes**.

### 15.3. HTTP SD Requires HTTP 200 and Valid JSON Schema

Example provider response:

```json
[
  {
    "targets": ["10.20.0.9:8080"],
    "labels": {"env": "prod"}
  }
]
```

If an HTML login page returns HTTP 200, schema parsing still fails; if `[]` is returned successfully, there are no targets, though not necessarily a network error. Inspect the provider endpoint from Prometheus's own network namespace, along with HTTP auth, content-type, and logs. Do not log access tokens in terminals or chat.

### 15.4. DNS Discovery

With `dns_sd_configs`, names/record types/ports must match. An empty record set or DNS resolver outage yields an empty discovered set. Manually running `curl /metrics` against a hostname does not prove Prometheus DNS SD uses the same record type or resolver.

### 15.5. Provider-Side Metadata Errors or Filtering

Kubernetes `selectors`, Consul tag filters, or cloud `filters` **filter objects at the API/discovery stage**. When a target is not returned by the provider, it will not appear as "dropped by relabel." Distinguish provider filtering from `relabel_configs`.

## 16. Kubernetes SD: Inspect by Exact Role and Namespace

Example Pod SD job:

```yaml
scrape_configs:
  - job_name: kubernetes-pods-checkout
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["payments"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

This assumes the Pod has label `app=checkout` and declares a container port **named** `metrics`. If the Pod lacks a matching declared/named port, the `metrics` port filter drops the targets generated by the Pod role.

### 16.1. Does the Pod Exist in the Right Namespace?

```bash
kubectl -n payments get pods -l app=checkout -o wide
kubectl -n payments get pod checkout-example -o yaml
```

`checkout-example` is an illustrative name; substitute the actual Pod. Check:

- The Pod exists in the right namespace.
- `metadata.labels.app` is exactly `checkout`.
- `spec.containers[].ports[].name` is `metrics`.
- Whether the container actually listens on that port — **this matters once the target is active**.
- Pod annotations match if the job also uses annotation-based `keep` rules.
- Pod `Ready` status and endpoint metadata if using Service/EndpointSlice roles.

### 16.2. Namespace Discovery Scope and Relabeling Are Two Different Layers

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["monitoring"]
```

A checkout Pod in `payments` will **never enter relabeling**, even if `keep namespace=payments` is written properly. Fix `namespaces.names` scope or namespace selection architecture first.

### 16.3. Server-Side Selectors

Example:

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
    selectors:
      - role: pod
        label: "app=checkout"
```

If the Pod label is `app=checkout-v2`, the Kubernetes API selector does not select it → **it does not appear in droppedTargets**. This differs from a `relabel_configs keep regex checkout` executed **after** the Pod is returned by the provider.

Server-side selectors help reduce API load when scoped properly, but do not replace Kubernetes RBAC. Do not widen to an all-namespaces watch merely to see more dropped targets unless required.

### 16.4. Does RBAC Actually Allow list/watch?

Prometheus in-cluster typically runs under a ServiceAccount. Use the **exact identity** to verify permissions:

```bash
kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

SA `monitoring/prometheus` is only an example. If the checking account lacks impersonation rights, the command may report **the checker's own permission error**; do not grant cluster-wide `impersonate` indiscriminately. Ask an admin to check per policy or run with an appropriately privileged identity.

### 16.5. `401` and `403` Are Not Relabel Filters

- HTTP `401 Unauthorized` calling the Kubernetes API: verify ServiceAccount token/authentication, CA, expiration, and mounted credentials.
- HTTP `403 Forbidden` on `pods list/watch`: verify Role/RoleBinding/ClusterRole and namespace scope.
- API returns the right Pods, yet the target is dropped: inspect discovered metadata and relabel rules.
- Active target yet HTTP scrape `401/403` against the app: **target HTTP auth** is separate from Kubernetes API discovery auth.

### 16.6. Do Not "Fix" with cluster-admin

For Pod SD in `payments`, read-only Pod API resources in the target namespace are usually sufficient. Granting `cluster-admin` to the Prometheus runtime enlarges the blast radius without fixing a bad annotation or port regex.

## 17. EndpointSlice, Endpoints, and Service: Check the Right Metadata

Pod SD differs from the `service`, `endpoints`, and `endpointslice` roles.

| Kubernetes role | Primary objects read | Typical port meta label |
| --- | --- | --- |
| `pod` | Pod/container ports | `__meta_kubernetes_pod_container_port_name` |
| `service` | Service | `__meta_kubernetes_service_port_name` |
| `endpoints` | Endpoints, plus related Pod/Service metadata | `__meta_kubernetes_endpoint_port_name` |
| `endpointslice` | EndpointSlices (`discovery.k8s.io` group) | `__meta_kubernetes_endpointslice_port_name` |

### 17.1. Checking the Service Selector

```bash
kubectl -n payments get services -l app=checkout
kubectl -n payments get service checkout -o yaml
kubectl -n payments get pods -l app=checkout -o wide
```

These must align:

- Service metadata labels so ServiceMonitor selects the **Service object**.
- Service `spec.selector` to select the **actual Pods**.
- Port name and targetPort in Service/Pods.

An existing Service whose `spec.selector` matches no Pods can produce EndpointSlices with no serving endpoint addresses.

### 17.2. Checking EndpointSlices

```bash
kubectl -n payments get endpointslices \
  -l kubernetes.io/service-name=checkout

kubectl -n payments describe service checkout
```

If there is no EndpointSlice or ready endpoint, check Service selector, Pod readiness, EndpointSlice controller, and port info. An EndpointSlice with metadata whose endpoint conditions are not-ready may be filtered out depending on job rules; do not equate "EndpointSlice exists" with "target active."

### 17.3. Endpoints Permissions Differ from EndpointSlice Permissions

`endpoints` belongs to the core API group `""`; `endpointslices` belongs to `discovery.k8s.io`. An SA permitted to `list endpoints` is **not automatically** allowed to `list endpointslices`.

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

When switching a job from Endpoints to EndpointSlice role, verify both RBAC and meta label names together.

### 17.4. Wrong Meta Label Type After Migration

The rule:

```yaml
- source_labels: [__meta_kubernetes_endpoint_port_name]
  action: keep
  regex: metrics
```

fits the Endpoints **role**, but when migrating to the EndpointSlice role, verify the actual meta labels provided. Typically `__meta_kubernetes_endpointslice_port_name` is needed. Reading the missing old meta label causes `regex: metrics` to fail to match → all targets are dropped.

### 17.5. `__address__` Errors After Port Rewriting

If a Service container exposes port 9090 while the Service port is 8080, do not confuse Service port, targetPort, and container port. Inspect `scrapeUrl` of an active target to see which host:port Prometheus actually calls; if the endpoint is kept but DOWN, that is a scrape endpoint failure, not a discovery drop.

## 18. Prometheus Operator: ServiceMonitor Exists, Yet Job Is Missing

With Prometheus Operator, there is an **additional selection/reconciliation layer** before Kubernetes SD and target relabeling.

```mermaid
flowchart TD
    CR["Prometheus CR"]
    NS["serviceMonitorNamespaceSelector<br/>namespace holding ServiceMonitor"]
    SEL["serviceMonitorSelector<br/>labels on ServiceMonitor"]
    SM["ServiceMonitor CR"]
    SNS["ServiceMonitor.spec.namespaceSelector<br/>namespace holding Services"]
    SSEL["ServiceMonitor.spec.selector<br/>labels on Services"]
    SVC["Kubernetes Service"]
    EP["Endpoints / EndpointSlices"]
    SD["Generated scrape config / SD"]
    REL["target relabel_configs"]

    CR --> NS --> SEL --> SM
    SM --> SNS --> SSEL --> SVC --> EP --> SD --> REL
```

### 18.1. Four Selectors to Distinguish

1. **Prometheus `spec.serviceMonitorNamespaceSelector`:** selects namespaces **containing ServiceMonitor objects**.
2. **Prometheus `spec.serviceMonitorSelector`:** selects **ServiceMonitor objects** by metadata labels.
3. **ServiceMonitor `spec.namespaceSelector`:** selects namespaces **containing Services to monitor**.
4. **ServiceMonitor `spec.selector`:** selects **Kubernetes Service objects** by labels.

Then `Service.spec.selector` selects Pod endpoints. This is a multi-layered chain and cannot all be fixed via `metric_relabel_configs`.

### 18.2. Matching Service/ServiceMonitor Example

Kubernetes Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: payments
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 8080
      targetPort: metrics
```

ServiceMonitor:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: observability
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
```

Condition in the Prometheus CR to select the Monitor above (excerpt, not a full CR):

```yaml
spec:
  serviceMonitorNamespaceSelector:
    matchNames:
      - payments
  serviceMonitorSelector:
    matchLabels:
      team: observability
```

**This is an example label contract.** Real Helm charts may attach release-label selectors or manage defaults differently. Do not assume all ServiceMonitors are selected merely because they exist.

### 18.3. Port Name Mistake: ServiceMonitor Looks at the Service Port, Not the Number

`endpoints.port: metrics` references the **port name in Kubernetes Service `spec.ports[].name`**. If the Service port is named `http` while the Pod container port is named `metrics`, set `endpoints.port: http` matching the Service port. Do not enter `"8080"` just because the port number is 8080.

### 18.4. Operator Investigation Layer

Use permitted read commands (in an authorized environment):

```bash
kubectl -n payments get servicemonitors
kubectl -n payments get servicemonitor checkout -o yaml
kubectl -n payments get service checkout -o yaml
kubectl -n monitoring get prometheus
```

Then check `Status → Configuration` on **the exact Prometheus server managed by the Operator**. If the Monitor's generated job is absent, fix **selectors/reconciliation/namespace**; you have not yet reached the `relabel_configs` stage.

### 18.5. When the Job Exists, Yet SD Sees No Service

Check whether `ServiceMonitor.spec.selector` matches the **Service**'s labels, and whether `spec.namespaceSelector` includes the namespace holding the Service. Pod labels/annotations alone will not cause a ServiceMonitor to select a Service if the Service metadata labels do not match.

### 18.6. When the Service Exists, Yet Has No Endpoints

Check that `Service.spec.selector` matches Pods, Pod readiness, and EndpointSlices. Without valid endpoints on the Service, discovery has no real candidate to scrape, or the job has inactive candidates depending on role/config.

### 18.7. Operator SA and Runtime Prometheus SA Are Two Identities

The Operator controller has permissions to manage CRDs/generate config; the **Prometheus runtime SA** needs list/watch permissions on Pod/Service/EndpointSlice to run Kubernetes SD. A ServiceMonitor selected by the Operator **does not** prove the runtime SA has permissions to discover targets.

### 18.8. PodMonitor Differs from ServiceMonitor

`PodMonitor` selects Pods directly by Pod labels and `podMetricsEndpoints`, bypassing Kubernetes Service selectors. If PodMonitor uses a port name, that is the **Pod's named container port**. Do not carry ServiceMonitor `endpoints.port` assumptions straight to PodMonitor without understanding the port object.

## 19. Prometheus Relabeling Visualizer: Finding the Exact Drop Step

Prometheus 3.8+ adds a tool in **Service Discovery** to inspect the result of each relabel rule.

Suggested steps:

1. Open the Prometheus UI of the **correct** scrape owner.
2. Navigate to **Service Discovery**.
3. Locate the discovered target with the expected Pod/Service/namespace or `__address__`.
4. Open **show relabeling** (if supported by the version).
5. Read in order: discovered labels → rule/action/source labels → label changes → **kept/dropped**.
6. Record the **first rule that drops the target** or transforms a label incorrectly.
7. Compare that rule against actual source metadata, not just a regex that "looks right."
8. Apply the minimal change and re-verify the active target.

If an older Prometheus release lacks the visualizer, use the manual trace table as in Section 11 along with `/api/v1/targets` and `promtool check service-discovery` in the next section.

## 20. CLI Tool: `promtool check service-discovery`

Alongside `promtool check config`, Prometheus provides:

```bash
promtool check service-discovery prometheus.yml kubernetes-pods-checkout
```

The first argument is the Prometheus config file; the second is the **job_name** to run SD for. The command executes discovery and **reports the results, including relabeling**, helping separate selector/metadata issues from HTTP scraping.

### 20.1. When Is This Command Helpful?

- The job is in config, yet runtime Prometheus lacks expected targets.
- You want to test relabeling and inspect discovered targets without waiting for a production reload.
- File SD or Kubernetes SD has many selectors and labels are hard to predict.
- You want to verify changes in a lab environment before deploying.

### 20.2. Execution Environment Notes

The command requires access to config/SD inputs, Kubernetes API credentials, and appropriate network reachability. Running it on a laptop without kubeconfig or Kubernetes API access may produce different results than the Prometheus Pod, which does not mean runtime Prometheus is broken.

### 20.3. Timeout Option

```bash
promtool check service-discovery \
  --timeout=30s \
  prometheus.yml \
  kubernetes-pods-checkout
```

If SD takes time to sync, too short a timeout may return incomplete results. Do not use very long timeouts to mask RBAC errors or invalid watches.

### 20.4. Limitations

`promtool check service-discovery` does not prove the exporter `/metrics` returns HTTP 200, does not check TSDB ingest/recording rules, and does not guarantee runtime Prometheus is using **the same config/credentials** as your test machine.

## 21. Isolated Lab: File SD Generates Targets, Relabel Keeps One and Drops Two

This lab is designed to **require no Kubernetes, external exporters, or production changes**. Prometheus exposes `/metrics` on loopback itself, so target `127.0.0.1:19090` can be scraped if the process runs with the right config. The other two targets intentionally point to other addresses and are dropped by relabeling **before scraping**, so no services need to run on those ports.

**The worker does not execute the lab** and creates no lab files outside the repository; the section below guides learners to run it on a test machine with `prometheus` and `promtool` binaries.

### 21.1. Measurable Goals

1. File SD returns **three discovered targets**.
2. Two `keep` rules retain exactly one target `env=prod,app=checkout`.
3. `/api/v1/targets` shows **one active target** and **two dropped targets**.
4. `up{job="lab-file-sd"}=1` for the retained target once self-scrape succeeds.
5. Changing label `prod→Prod` removes the target from the active set without producing `up=0`.
6. Restoring metadata brings the active target back.
7. Changing the active target address to an unlistened port makes the target **active DOWN/up=0**, contrasting with a relabel drop.
8. Test `promtool check service-discovery` and compare against the API/UI.
9. Ensure production TSDB is untouched and roll back by restoring the original lab file.

### 21.2. Prepare a Dedicated Directory

Learners run on a Linux/WSL/macOS environment with `prometheus`/`promtool` in PATH:

```bash
LAB="/tmp/prom-sd-target-debug"

test ! -e "$LAB" || {
  echo "Lab folder already exists; choose a fresh lab path" >&2
  exit 1
}
mkdir -p "$LAB/data"
```

If the folder exists, **choose another path**; do not delete a TSDB directory used by another process. Port `19090` must have no other listener, and all commands must run on the same host/network namespace.

### 21.3. Create the Discovery JSON File

Save `/tmp/prom-sd-target-debug/targets.json`:

```json
[
  {
    "targets": ["127.0.0.1:19090"],
    "labels": {
      "env": "prod",
      "app": "checkout",
      "team": "payments"
    }
  },
  {
    "targets": ["127.0.0.1:19999"],
    "labels": {
      "env": "staging",
      "app": "checkout",
      "team": "payments"
    }
  },
  {
    "targets": ["127.0.0.1:19998"],
    "labels": {
      "env": "prod",
      "app": "billing",
      "team": "payments"
    }
  }
]
```

Here:

- Target A: `env=prod` and `app=checkout` → should be kept.
- Target B: `env=staging` → dropped at rule 1.
- Target C: `env=prod` yet `app=billing` → dropped at rule 2.

Use JSON without comments for standard parser compliance. Do not place endpoint credentials or PII in `labels`.

### 21.4. Create the Prometheus Config

Save `/tmp/prom-sd-target-debug/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: lab-file-sd
    metrics_path: /metrics
    keep_dropped_targets: 10
    file_sd_configs:
      - files:
          - /tmp/prom-sd-target-debug/targets.json
        refresh_interval: 10s

    relabel_configs:
      - source_labels: [env]
        action: keep
        regex: "prod"

      - source_labels: [app]
        action: keep
        regex: "checkout"
```

`keep_dropped_targets: 10` caps memory for lab dropped targets. Initially there are only 2 dropped targets, below the limit, so both are expected to appear. The config uses a fixed lab absolute path; if you choose a different directory, update `file_sd_configs.files` in YAML accordingly.

### 21.5. Validate Config Before Starting

```bash
promtool check config "$LAB/prometheus.yml"
promtool check service-discovery "$LAB/prometheus.yml" lab-file-sd
```

The `service-discovery` command reads the SD file and evaluates relabeling for the job; output formatting may vary by version. No exporters are needed on 19999/19998 because those two targets are dropped before HTTP scraping.

### 21.6. Run Lab Prometheus

```bash
prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/data" \
  --web.listen-address="127.0.0.1:19090"
```

Keep the process running in Terminal A. Do not enable the admin API, lifecycle endpoints, or remote-write/OTLP write receivers just to practice discovery.

### 21.7. Observe via API

Terminal B:

```bash
curl -fsS \
  'http://127.0.0.1:19090/api/v1/targets?state=any'
```

Expected:

| Target | In `activeTargets`? | In `droppedTargets`? |
| --- | --- | --- |
| `127.0.0.1:19090` | Yes | No |
| `127.0.0.1:19999` | No | Yes |
| `127.0.0.1:19998` | No | Yes |

If `jq` is available:

```bash
curl -fsS 'http://127.0.0.1:19090/api/v1/targets' \
  | jq '.data | {
      active: [.activeTargets[] |
        {url: .scrapeUrl, labels: .labels, health: .health, error: .lastError}],
      dropped: [.droppedTargets[] |
        {pool: .scrapePool, discovered: .discoveredLabels}]
    }'
```

This is a **read-only API query**; it modifies no config. If your Prometheus version or JSON fields differ, inspect the response directly.

### 21.8. Check `up`

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="lab-file-sd"}'
```

After a few `scrape_interval`s, the active target self-scrapes the lab Prometheus, so `up=1` is expected. Additional labels `env=prod,app=checkout,team=payments,instance=127.0.0.1:19090` may be present. No `up` exists for B/C since they were never scraped.

### 21.9. Evaluate Rules Manually

Expected table:

| Target | Rule 1 `keep env=prod` | Rule 2 `keep app=checkout` | Result |
| --- | --- | --- | --- |
| A | Match | Match | Active |
| B | **No match** | Not run | Dropped |
| C | Match | **No match** | Dropped |

If results differ from the table, inspect **the actual JSON being read by Prometheus**, not just the file in your editor. If `promtool` uses a different path than the server process, the two inputs may diverge.

## 22. Negative Lab A: Changing Metadata Makes the Target Disappear Before Scraping

In **the lab `targets.json` file**, temporarily modify Target A:

```json
{
  "targets": ["127.0.0.1:19090"],
  "labels": {
    "env": "Prod",
    "app": "checkout",
    "team": "payments"
  }
}
```

This is the **first JSON element** after editing; keep the remaining two elements. Do not replace the entire array with this single object unless intentional.

### 22.1. Expected After Refresh

File SD refreshes/notifies of the change, and target A now has `env=Prod`. Regex `prod` is case-sensitive → A is dropped at rule 1. B is still dropped at rule 1; C is dropped at rule 2.

**Expected:** zero active targets for `lab-file-sd`, three discovered targets all dropped.

### 22.2. Query `up`

```promql
up{job="lab-file-sd"}
```

Once the prior target transitions via staleness/lookback, the instant query may return empty. **Do not expect `up=0`** solely because target A was dropped by relabeling. Historical `up=1` before the change remains in TSDB for range queries.

### 22.3. Proper Investigation

- Service Discovery: A is still discovered by the provider with `env=Prod`.
- Dropped list: A and the cause are visible after inspecting the visualizer/rules.
- Relabel rule 1: `regex: prod` does not match `Prod`.
- Fix in the metadata contract or normalize via `lowercase` **before** `keep` if policy permits.

### 22.4. Restore

Change `env: "prod"` back on A in the JSON. Wait for file SD refresh; expect one active and two dropped targets again. There is no need to relax regexes across all environments.

## 23. Negative Lab B: Target Is Active, Yet HTTP Scrape Fails

Keep A's labels as `env=prod,app=checkout`, but temporarily change A's address:

```json
{
  "targets": ["127.0.0.1:19997"],
  "labels": {
    "env": "prod",
    "app": "checkout",
    "team": "payments"
  }
}
```

Assume port `19997` has no listener on the lab machine.

### 23.1. Expected

- Target A still **passes both keep rules**.
- It appears in `activeTargets` with `scrapeUrl=http://127.0.0.1:19997/metrics`.
- The HTTP scrape fails with `connection refused` or timeout.
- `up{job="lab-file-sd",instance="127.0.0.1:19997"}` is usually `0` while the scheduler runs.
- Being DOWN does not move it into `droppedTargets`.

### 23.2. Comparison with Negative Lab A

| Symptom | A dropped by relabel | A active with wrong port |
| --- | --- | --- |
| Discovery has A? | Yes | Yes |
| Active target? | No | **Yes** |
| Dropped target? | Yes | No |
| `lastError` | No scrape error | Present, from HTTP scrape |
| New `up` | No series for dropped target | `0` on active target |
| Fix direction | Metadata/regex/policy | Address/port/network/exporter |

### 23.3. Restore

Change A's address back to `127.0.0.1:19090`. After refresh/scrape, expect `up=1`. Do not open port 19997 or disable TLS/auth just to avoid an error; fix the target address properly.

## 24. Negative Lab C: Target Is UP, Yet Metric Is Dropped After Scrape

To distinguish target relabeling from metric relabeling, in **a copy of the lab config**, add to the job:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "process_cpu_seconds_total"
    action: drop
```

This is a **snippet inside the lab `scrape_configs` item**, not a complete config file.

### 24.1. Expected

- A remains active because `relabel_configs` did not change.
- Self-scrape succeeds, `up{job="lab-file-sd"}=1`.
- `process_cpu_seconds_total{job="lab-file-sd"}` receives no new samples after relabeling.
- History before the edit may remain; check timestamps/time window.
- `scrape_samples_scraped` may exceed `scrape_samples_post_metric_relabeling`.

### 24.2. Reload and Rollback

Validate config with `promtool check config`, then reload via an organization-approved mechanism (SIGHUP/Operator reconciliation or a protected lifecycle endpoint if enabled). Do not expose a public lifecycle endpoint. After observing the result, **remove the demo drop rule** from the lab and reload again.

### 24.3. Takeaway

Using `metric_relabel_configs` to drop a family makes the metric absent even though the target is UP. It **is not why a target disappears from Targets**, so do not alter Kubernetes discovery for this symptom.

## 25. Negative Lab D: Missing Targets Because File SD Is Empty

In **a copy of the lab file**, replace the entire JSON with:

```json
[]
```

### 25.1. Expected

- No discovered targets from file SD.
- No active/dropped candidates from the new file after refresh.
- Job `lab-file-sd` still exists in runtime config.
- `up{job="lab-file-sd"}` loses new series after staleness; there is **no** per-target `up=0` because there is no target to scrape.
- `promtool check config` can still PASS because the config is valid and `[]` is valid JSON for HTTP/file SD.

### 25.2. Comparison with Relabel Drop

| Case | Provider discovery | Relabel | Active |
| --- | --- | --- | --- |
| File `[]` | 0 candidates | Runs on no targets | 0 |
| File with 3 targets, all dropped | 3 candidates | Three targets dropped | 0 |
| File with 3 targets, one kept | 3 candidates | One passes | 1 |

This is a practical way to distinguish **provider/input errors** from **relabel errors** without needing Kubernetes.

### 25.3. Restore

Restore the three-target array as in Section 21.3, and verify one active and two dropped. Do not delete TSDB or restart the machine to "fix" an empty SD file.

## 26. Lab Checklist and Acceptance Table

| Test case | Discovered | Active | Dropped | Expected `up` |
| --- | ---: | ---: | ---: | --- |
| Baseline `prod/checkout` | 3 | 1 | 2 | `1` on A |
| Change A `prod→Prod` | 3 | 0 | 3 | Empty after staleness |
| Change A address to dead port | 3 | 1 | 2 | `0` for active A |
| Metric relabel drops CPU family | 3 | 1 | 2 | `1` yet CPU metric absent |
| File `[]` | 0 | 0 | 0 | Empty after staleness |

**These values assume no other process modifies files/config or scrapes the same job**, and the dropped cache is large enough. Actual results must be verified in the lab; STEP 4 only writes content and does not run commands.

## 27. Production Runbook: Target Disappears After Changing Labels/Annotations

**Symptom:** before rollout there were 24 checkout Pods; after rollout only 18 targets are active. Exporters still return HTTP 200 when operators hit them directly.

### Step 1 — Determine Affected Scope

Record:

- Which Prometheus server/replica/shard is missing targets.
- Which job/scrape pool; which Pod/Service/namespace.
- Time of change and deploy version.
- Target count before/after, and changed labels.
- Whether the issue affects one namespace or all namespaces.

Do not take results from remote Grafana and immediately assume a target was dropped on a specific Prometheus.

### Step 2 — Verify Runtime Config

Open `Status → Configuration` or `GET /api/v1/status/config`; check the actual job and `relabel_configs`. If deployed via Operator, verify whether the generated job appears.

### Step 3 — Compare Active/Dropped

```bash
curl -G -fsS 'http://prometheus.example.net/api/v1/targets' \
  --data-urlencode 'scrapePool=kubernetes-pods-checkout' \
  --data-urlencode 'state=any'
```

The URL is an example; use your environment's authenticated endpoint. Inspect `discoveredLabels` of the affected Pod and compare against Pod labels/annotations in Kubernetes. Do not copy tokens or JSON containing sensitive labels to public places.

### Step 4 — Identify the Rule Causing the Drop

Use the Prometheus 3.8+ relabel visualizer when available. On older UIs, evaluate in sequence:

1. Do `source_labels` exist?
2. What is the value joined by `separator`?
3. Does the regex match the **entire string**?
4. Is the action `keep` or `drop`?
5. Did earlier rules modify/delete needed metadata?

Record "target dropped at rule #N because input=... regex=...", not just "selector looks wrong."

### Step 5 — Fix the Metadata Contract

For example, an application deployment changed:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
```

while the job still reads `__meta_kubernetes_pod_label_app`. App and monitoring teams must agree on the authoritative label, update the source label to the appropriate meta label, or retain the old label during a planned migration.

Do not "quick fix" with `regex: ".*"` just to make all Pods reappear.

### Step 6 — Validate and Perform Controlled Rollout

```bash
promtool check config prometheus.yml
promtool check service-discovery prometheus.yml kubernetes-pods-checkout
```

Then deploy/reload via GitOps/Operator change control. Do not enable the Admin API or directly edit generated Secrets in production if management policy forbids it.

### Step 7 — Acceptance Verification

- The expected Pods are discovered and kept.
- Target count returns to the expected level.
- No out-of-scope targets are added.
- `up=1` on recovered targets.
- Exported metric families have new samples.
- TSDB cardinality/samples appended do not spike unexpectedly.
- Grafana/alerting/recording rules query the right post-relabel labels.

### Step 8 — Write Postmortem

Document which layer failed, before/after query/API evidence, why CI/unit tests missed it, and add a label-contract test case for future deployments.

## 28. Production Runbook: ServiceMonitor Exists, Yet No Target Appears

### Step 1 — Verify the Prometheus CR Selects the ServiceMonitor

```bash
kubectl -n monitoring get prometheus
kubectl -n payments get servicemonitor checkout -o yaml
```

Inspect `serviceMonitorNamespaceSelector` and `serviceMonitorSelector` in the **correct Prometheus CR**. A ServiceMonitor can validly exist without being selected by any Prometheus instance.

### Step 2 — Find the Generated Job

In Prometheus **Status → Configuration**, look for the corresponding job/namespace/ServiceMonitor name. If absent, investigate Operator selectors, reconciliation errors, namespace, or the CR object; **it is not target relabeling yet**.

### Step 3 — Which Service Does the ServiceMonitor Select?

Inspect `ServiceMonitor.spec.selector.matchLabels` and `spec.namespaceSelector`, then:

```bash
kubectl -n payments get services -l app=checkout
kubectl -n payments get service checkout -o yaml
```

`ServiceMonitor`'s `spec.selector` selects **`Service.metadata.labels`**. If Pods have `app=checkout` yet `Service.metadata.labels` lacks it, the ServiceMonitor will not select the Service.

### Step 4 — Which Pods Does the Service Select?

```bash
kubectl -n payments get pods -l app=checkout -o wide
kubectl -n payments get endpointslices \
  -l kubernetes.io/service-name=checkout
```

`Service.spec.selector` must match Pods. Check readiness/targetPort; a Service existing does not guarantee ready endpoints.

### Step 5 — Named Port

`ServiceMonitor.spec.endpoints[].port` must reference the **name of the Service port**. If the Service port name is `web` while the ServiceMonitor specifies `metrics`, fix the contract on the Service or Monitor; do not use a port number as a port name.

### Step 6 — RBAC and Role

Does the generated scrape config use `role: endpoints` or `endpointslice`? Does the runtime Prometheus SA have list/watch permissions on that resource in the target namespace? Use `kubectl auth can-i` with the right identity.

### Step 7 — Target Relabeling

If SD discovered the Service/EndpointSlice yet the target is still dropped, inspect the Operator-generated relabel rules. These rules may check Service labels, EndpointSlice ports, namespace, and endpoint readiness.

### Step 8 — Acceptance Verification

Correct ServiceMonitor selected → generated job appears → discovered targets exist → relabel keeps the right target → target UP → real metrics have data. Do not stop at "the ServiceMonitor YAML was created."

## 29. Production Runbook: Kubernetes API Returns Forbidden

A Prometheus instance may know the job yet fail to list/watch Pods or EndpointSlices.

### 29.1. First Identify the API Resource

Example log:

```text
endpointslices.discovery.k8s.io is forbidden:
User "system:serviceaccount:monitoring:prometheus"
cannot list resource "endpointslices"
in API group "discovery.k8s.io"
in the namespace "payments"
```

This is an illustrative log. Key information:

- **Identity:** `monitoring/prometheus`.
- **Verb:** `list`.
- **Resource:** `endpointslices`.
- **API group:** `discovery.k8s.io`.
- **Namespace:** `payments`.

### 29.2. Verify the Exact Identity

```bash
kubectl -n monitoring get pods -l app=prometheus
kubectl -n payments get rolebindings
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

The `app=prometheus` label is just an example; Operator-managed workloads may use another label. To confirm the ServiceAccount, inspect `spec.serviceAccountName` on the actual running Prometheus Pod rather than inferring from the Service name.

### 29.3. Grant Only the Needed Permissions

If the job requires EndpointSlice SD in `payments`, grant read-only `get/list/watch` on `endpointslices.discovery.k8s.io` within scope, while also checking Service/Pod metadata needs. Do not grant `cluster-admin` or `list secrets` to fix discovery.

### 29.4. Do Not Confuse Target HTTP 403

A 403 when GETting `http://app:8080/metrics` is a **target scrape error**, not a Kubernetes API `list/watch` denial. Inspect `lastError`, address, and logs; do not alter Kubernetes RBAC if SD already produced an active target.

## 30. When Should You Observe Self-Monitoring Metrics?

Prometheus self-metrics can help detect SD failures or changes in target counts. However, metric family names and labels depend on provider and version.

### 30.1. Prioritize Direct Evidence from the Targets API

- Total `activeTargets` by `scrapePool`.
- Total retained `droppedTargets`.
- `discoveredLabels` and post-relabel labels.
- `health` and `lastError`.

A `droppedTargets` count is not an absolute total when capped by `keep_dropped_targets`. If an exact inventory is needed, combine with provider API/source of truth.

### 30.2. Count Scraped Targets

```promql
count by(job) (up)
```

Shows the number of currently present `up` series, typically reflecting recently retained targets. Does not measure **total discovered before relabel**; cannot automatically detect a target disappearing from discovery without knowing the expected count.

### 30.3. Count DOWN Targets

```promql
sum by(job) (up == 0)
```

Counts present targets with value 0 in the vector; does not count dropped targets or targets never created by discovery. When no series exist, the result may be empty rather than `0`.

### 30.4. Minimum Inventory Alert

If a job must have **at least 3 targets**:

```promql
(
  count(up{job="checkout"})
  or vector(0)
) < 3
```

The expression must run on a live rule evaluator and assumes the job lives in that datasource. It detects missing targets after relabeling, **without automatically diagnosing** whether the cause is the provider or relabeling. If sharding/replicas change, apply the threshold of 3 per cluster/zone/scope as appropriate rather than hardcoding a single global number.

### 30.5. When `up == 0` and Target Count Drop Together

For example, 10 expected targets, currently 7 active; of the 7, 2 are DOWN. This represents **two potentially concurrent issues**: 3 lost due to SD/relabel/discovery, and 2 failing scrapes. Counting only `up == 0` misses the first 3 targets.

### 30.6. SD Provider Failures

Metrics may follow patterns like `prometheus_sd_*` or be provider-specific, but do not assume exact names up front. Check `/metrics` of the running Prometheus and logs for Kubernetes watches, file/HTTP SD refresh failures, DNS resolver errors, throttling, and target sync delays. Verify actual metrics on the binary/version before adding alerts.

## 31. Testing Config and Relabel Rules Before Deployment

### 31.1. Unit-Test Relabel Logic with a Decision Table

Build a table for each candidate:

| Input | Expected value | Rule causes drop? |
| --- | --- | --- |
| payments / checkout / metrics | Keep | No |
| payments / billing / metrics | Drop | App rule |
| monitoring / checkout / metrics | Drop | Namespace rule |
| payments / checkout / http | Drop | Port name rule |
| payments / checkout / empty port | Drop | Port name rule |

Compare manually with the visualizer or `promtool check service-discovery` output. At minimum, include **positive cases and negative cases** so a broken regex does not silently yield 0 targets.

### 31.2. Static Validation Does Not Prove Runtime Selection

```bash
promtool check config prometheus.yml
```

PASS means the config parses/validates, **not** that Kubernetes API list permissions exist or that a target matches selectors.

### 31.3. Discovery Test

```bash
promtool check service-discovery prometheus.yml checkout
```

Use a job name present in the config. With the Kubernetes role, the command needs proper network/API identity; running on a laptop without credentials may yield results different from the runtime Prometheus Pod.

### 31.4. Post-Rollout Integration Check

Verify in order:

1. Job is loaded.
2. SD source has objects.
3. Target relabel keeps expected objects.
4. Final scrape URL is correct.
5. Target is UP.
6. Important metrics are newly ingested.
7. Alerts/recording rules/Grafana queries use the right labels.

An integration test that only runs `curl /metrics` from another host does not verify this entire pipeline.

## 32. Safety Checklist During Incident Remediation

- Do not directly edit production generated configs if Operator/GitOps is the owner.
- Do not remove all `keep/drop` rules just to make the target count go up.
- Do not use `regex: ".*"` indiscriminately, which can select all workloads/namespaces.
- Do not open wildcard Kubernetes RBAC or grant `cluster-admin` to fix a wrong source label.
- Do not change `scrape_timeout` when the target has not been discovered or was already dropped.
- Do not edit `metric_relabel_configs` to recreate a pre-scrape target.
- Do not delete `job`, `instance`, or identifying labels to mask target collisions.
- Do not equate `ServiceMonitor.spec.selector` with Pod selectors.
- Do not replace a port name with a port number if ServiceMonitor requires a Service port name.
- Do not open Prometheus admin/lifecycle APIs just to run triage.
- Do not share API dumps containing internal targets, tokens, or sensitive annotations.
- Do not repeatedly restart Prometheus instead of verifying config/SD.
- Do not delete TSDB/WAL just because a target is not showing up.
- Always save before/after configs, with rollback, owner, and canary targets.
- Verify cardinality/ingest load after broadening target filters.
- When running multiple shards, inspect all shards before concluding a target is missing.

## 33. Reasoning Exercises with Answers

Use the knowledge and examples in this lesson; no real cluster is needed to answer.

### Exercise 1 — Empty `up`

PromQL:

```promql
up{job="checkout"}
```

returns an empty vector. Is the checkout exporter definitely down?

*Answer:* No. The job/target may not have been produced by discovery, may have been dropped by target relabeling, may carry a different `job`, or the query may hit a different backend. If an active target is down and the scheduler runs, `up=0` is normally present.

### Exercise 2 — Target Active Yet Health DOWN

`/api/v1/targets` returns an active target with `health="down"`, `lastError="connection refused"`. Which layer should be checked first?

*Answer:* Scrape URL/port/network/exporter, not `keep/drop`; the target already passed relabeling.

### Exercise 3 — Kubernetes Pod Missing Annotation

Rule `keep regex="true"` reads `__meta_kubernetes_pod_annotation_prometheus_io_scrape`, and the Pod lacks the annotation. Result?

*Answer:* Empty source value, does not match `true`, target is dropped.

### Exercise 4 — Anchored Regex

Does `regex: checkout` match `checkout-v2` in target relabeling?

*Answer:* No. Regexes are anchored to the full string; `checkout(-v2)?` can be used if the contract permits.

### Exercise 5 — Multiple Source Labels

Two source values are `payments` and `checkout`, default separator `;`. Does regex `checkout` match?

*Answer:* No. The actual string compared is `payments;checkout`.

### Exercise 6 — `keep` vs `drop`

Does rule `action: drop, regex: "prod"` with source value `prod` keep the target?

*Answer:* No; matching drops it.

### Exercise 7 — Wildcard Regex

Does `drop regex: ".*"` drop a target when the source label does not exist at all?

*Answer:* Yes, because `.*` matches the empty string; this can wipe out all targets.

### Exercise 8 — Metadata Cleanup

`__meta_kubernetes_namespace` does not appear on `up` labels after scraping. Does this prove Kubernetes SD did not provide the namespace label?

*Answer:* No. `__meta_*` are internal labels; to keep it, copy it to `namespace` using `replace`.

### Exercise 9 — `instance` Label

The final target address is `10.42.2.8:9090`, with no explicit instance relabel rule. What is `instance` usually?

*Answer:* `10.42.2.8:9090`, from the final `__address__` after relabeling.

### Exercise 10 — Does the Third Rule Run?

A target is dropped by the second rule (`keep`). Does the third rule attaching `namespace` run?

*Answer:* No. The target is discarded immediately at the rule that drops it.

### Exercise 11 — `labelmap`

Does `action: labelmap` on Pod labels drop Pods with `app=billing` by itself?

*Answer:* No, it copies/renames labels. Separate `keep/drop` rules are needed to filter targets.

### Exercise 12 — `labeldrop`

Will `action: labeldrop, regex: "pod"` drop a target that has a `pod` label?

*Answer:* No; it deletes the **label name `pod`**, which can cause identity loss and collisions.

### Exercise 13 — Target vs Metric Relabeling

Target is UP, yet `process_cpu_seconds_total` is missing after enabling a `metric_relabel_configs` rule dropping that metric name. Should you fix Kubernetes SD?

*Answer:* No. The target exists and scrapes successfully; check metric relabel/filters or the exporter.

### Exercise 14 — Generated `up`

Does `metric_relabel_configs` dropping a metric family also drop `up` for the target?

*Answer:* No; metric relabeling does not apply to generated `up`.

### Exercise 15 — Remote Write

Local Prometheus has `up` and `http_requests_total`, while remote Grafana is empty. Which layer should be investigated?

*Answer:* The remote write pipeline, `write_relabel_configs`, tenant/permissions, queue/backlog, and datasource — do not blame SD automatically.

### Exercise 16 — File SD Lab

In the lab there are three discovered targets: A=prod/checkout, B=staging/checkout, C=prod/billing. Two `keep` rules for `env=prod` and `app=checkout` retain how many?

*Answer:* One active (A), two dropped (B/C).

### Exercise 17 — Changing Case

Change A `env=prod` to `Prod` in the lab, with regex `prod`. Expected?

*Answer:* A is dropped, and B/C are also dropped; zero active targets and no new `up=0` for the dropped targets.

### Exercise 18 — Changing to a Wrong Port

Keep A's labels right, yet change its address to an unlistened port. Expected?

*Answer:* A is **active yet health down**, has `lastError`, and typically `up=0`.

### Exercise 19 — File SD `[]`

The file provider returns array `[]`. Is this a target relabel drop?

*Answer:* No. The provider produces 0 candidates; relabeling runs on no targets.

### Exercise 20 — Dropped Cache

`keep_dropped_targets: 10`, yet 100 targets were dropped. The API only shows 10. Can you conclude the other 90 targets were never found by SD?

*Answer:* No. The dropped cache is capped and cannot serve as an inventory of all candidates.

### Exercise 21 — `keep_dropped_targets` Value `0`

In current Prometheus configuration, does `keep_dropped_targets: 0` mean no dropped targets are retained?

*Answer:* No. Per the docs, `0` means **unlimited** dropped targets retained in memory; consider memory impact if churn is high.

### Exercise 22 — Prometheus Operator Selectors

A ServiceMonitor exists in `payments`, yet the Prometheus CR does not select the namespace holding the Monitor. Can you fix the job's `relabel_configs` to discover the ServiceMonitor?

*Answer:* No, because the generated scrape job may not exist yet. Fix Prometheus CR selectors/Operator reconciliation at the preceding layer.

### Exercise 23 — ServiceMonitor Port

The Service port is named `web`, port number `8080`; ServiceMonitor has `endpoints.port: metrics`. What should replace it?

*Answer:* The name `web` if that Service port serves metrics, or change the Service port name per contract. Do not enter a port number in the port name field.

### Exercise 24 — Service vs Pod Labels

The Pod has `app=checkout` while `Service.metadata.labels` lacks `app=checkout`; ServiceMonitor selects `selector.matchLabels.app=checkout`. Is the Service selected?

*Answer:* No. ServiceMonitor selects Service objects by **Service metadata labels**, not Pod labels directly.

### Exercise 25 — EndpointSlice Migration

Switched `role: endpoints` to `role: endpointslice`; Pod/Service still exist, yet the job has no targets. Two areas to check?

*Answer:* RBAC `endpointslices.discovery.k8s.io` and meta label names in relabeling, e.g., `__meta_kubernetes_endpointslice_port_name` instead of `__meta_kubernetes_endpoint_port_name`.

### Exercise 26 — API RBAC 403

Kubernetes API reports `cannot list endpointslices`. Does increasing `scrape_timeout` help?

*Answer:* No. Grant read-only list/watch on the right resource/API group/namespace to the runtime Prometheus ServiceAccount.

### Exercise 27 — Server-Side Selectors

A Kubernetes SD `selectors.role=pod,label=app=checkout` does not see the `app=billing` Pod. Was the billing Pod dropped by `relabel_configs`?

*Answer:* No. It was filtered in the API discovery request before relabeling; it never became a discovered target to appear in the dropped list.

### Exercise 28 — Sharding

A Prometheus instance has `hashmod modulus: 2` and `keep regex: "0"`. A target is not visible on shard 0. Is that a bug?

*Answer:* Not necessarily. It may belong to shard 1. Check both shards and target allocation data.

### Exercise 29 — `promtool check config`

Config YAML PASSes, yet Kubernetes SD has no targets. Is this abnormal?

*Answer:* Not necessarily. `check config` does not prove namespace RBAC, ServiceMonitor selection, Pod metadata, or runtime relabeling.

### Exercise 30 — `promtool check service-discovery`

Does this command perform an HTTP scrape of metrics to prove the endpoint works?

*Answer:* No. It checks discovery and relabel results for the job; HTTP exporter/scrape behavior must be tested separately.

### Exercise 31 — Target Count

`count(up{job="checkout"})` drops 10→7, yet `sum(up == 0)` is only 1. Can you conclude only one target failed?

*Answer:* No. Three targets may have disappeared from the active set while one of the remaining seven is DOWN; inspect inventory/SD.

### Exercise 32 — Service Discovery Visualizer

A target is dropped at rule 4. Do you need to debug all rules after rule 4 to find the drop?

*Answer:* Not to find the **direct drop cause**; rule 4 is where it stops. You should still review all rules after fixing so the kept target does not get wrong labels/URL in later steps.

### Exercise 33 — K8s Annotation Metadata

Container port name is `http`, rule keeps `__meta_kubernetes_pod_container_port_name=metrics`. The actual metrics endpoint returns 200 if curled directly on the numeric port. Does SD keep the target?

*Answer:* No. The port name mismatch causes `keep` to drop it before scraping; fix the named port contract or selector.

### Exercise 34 — Wrong Backend

Local Prometheus has an active target with `up=1`, yet Grafana querying remote Mimir sees nothing. Should you relax Kubernetes selectors?

*Answer:* Not before proving it is missing locally. Check remote write/tenant/labels/datasource.

### Exercise 35 — `target_limit`

A job has too many targets after relabeling and hits `target_limit`, so Prometheus may mark targets failed without scraping. Is this the same as a `keep` drop?

*Answer:* No. `target_limit` caps accepted targets for a scrape config and can mark targets failed **after** relabeling; check the limit and why target count grew.

## 34. Operations Engineer Interview Questions

**1.** Distinguish service discovery, target relabeling, and metric relabeling.

*Hint:* Provider produces candidates → relabel keeps/modifies targets → scrape → metric relabel filters samples.

**2.** Why does empty `up{job="checkout"}` not prove by itself that the exporter is dead?

*Hint:* Either no active target exists or selector labels are wrong; `up=0` requires the scheduler to fail scraping an active target.

**3.** Why does a dropped target have no `lastError`?

*Hint:* No HTTP scrape is performed, so there is no scrape error.

**4.** In `/api/v1/targets`, how do `discoveredLabels` and `labels` differ?

*Hint:* Before and after target relabeling.

**5.** What common `keep` mistakes cause lost targets?

*Hint:* Missing label, changed role metadata, anchored regex, source concatenation, case sensitivity.

**6.** How should `keep_dropped_targets=0` be interpreted in current versions?

*Hint:* Unlimited dropped targets retained in memory; consider memory/churn impact.

**7.** Does ServiceMonitor select Services or Pods? Where is its port name defined?

*Hint:* Selects Service objects by metadata labels; `endpoints.port` is the named Service port.

**8.** Why does sufficient Operator SA permission not guarantee Prometheus Kubernetes SD runs?

*Hint:* Runtime Prometheus has its own ServiceAccount that needs list/watch access to resources.

**9.** What two layers must be checked during an EndpointSlice migration?

*Hint:* API group RBAC and meta label names/port readiness.

**10.** How does `promtool check service-discovery` differ from `promtool check config`?

*Hint:* Evaluates SD/relabeling for a job vs static schema/config check.

**11.** How do you detect one missing target out of 20 if `absent(up{job="checkout"})` does not fire?

*Hint:* Expected inventory count/labels from a source of truth, per-instance monitoring, and integration checks.

**12.** How do you fix an "all targets lost" incident without causing an ingestion/cardinality explosion?

*Hint:* Find the first dropping rule, collect real metadata, change the minimal selector, validate/test/canary, and observe target cardinality.

## 35. Four Short Case Studies for Decision Practice

### 35.1. Case A — Pod Label Contract Changed After Rollout

Before rollout, Pods had `app=checkout`. After rollout, the app team switched to `app.kubernetes.io/name=checkout`; the job still had `keep __meta_kubernetes_pod_label_app=checkout`.

**Diagnostic path:** Pod exists → SD sees Pod → `discoveredLabels` has the new label and lacks the old label → `keep` reads empty → drop.

**Remediation:** align on the contract, updating the source to the new normalized metadata label in Kubernetes SD; consider a transition window allowing both forms **only if reviewed**, then retire the old label and add relabel tests.

### 35.2. Case B — ServiceMonitor Selected, Yet Wrong Port Name

ServiceMonitor exists, generated job is present, Kubernetes Service has `ports[].name=http`, yet ServiceMonitor has `endpoints.port=metrics`.

**Diagnostic path:** Operator selection PASS → Service selector PASS → fails to match named Service port in monitor-generated discovery/relabel → missing targets.

**Remediation:** fix `endpoints.port` to the correct named Service port without using a port number; verify the active target after Operator reconciliation.

### 35.3. Case C — Sharded Prometheus Missing One Target in Shard A

The team uses `hashmod modulus 2` and keeps 0/1 across two Prometheus shards. The checkout target disappears from shard 0 after a Pod IP change.

**Diagnostic path:** SD on shard 0 still sees the candidate, `__address__` hash key changed with the Pod IP so shard assignment shifted; the target now belongs to shard 1.

**Remediation:** inspect both shards, ensuring each logical target has exactly one owner and output metrics are not duplicated. Do not disable sharding on all instances just to regain one target.

### 35.4. Case D — Dropped List "Disappears" in UI on a Large Cluster

A job has 50,000 targets with discovery churn and `keep_dropped_targets: 1000`. A Pod under debugging does not appear in `droppedTargets` API.

**Diagnostic path:** you cannot infer from a capped cache that the Pod was never discovered. Check provider source API, runtime selectors, logs, and promtool/visualizer output when available.

**Remediation:** use time-boxed/filtered observation and avoid raising the dropped cache to unlimited and causing RAM pressure. To investigate one specific Pod, gather its metadata and test the policy against a small dataset.

## 36. Summary and References

### 36.1. Key Takeaways

1. **A missing target** may result from the SD provider not producing a candidate **or** relabeling dropping it before scraping. Both require different fixes.
2. An active target with an HTTP failure normally has `up=0`, `lastError`, and `scrapeUrl`; a dropped target never gets scraped to produce these fields.
3. Use **Status → Service Discovery**, **Status → Targets**, **Status → Configuration**, and `/api/v1/targets`, inspecting the server that actually owns the scrape.
4. `discoveredLabels` shows metadata **before relabeling**; `labels` shows the final labels of an active target.
5. `keep` drops when the regex does not match; `drop` drops when it matches. Regexes are anchored, case-sensitive, and multiple source labels join with `;`.
6. `__meta_*` labels are internal; to export them as metric labels, copy them to regular labels. A wrong meta label after changing discovery roles often leaves `keep` reading an empty string.
7. `labelmap` copies label names, and `labeldrop/labelkeep` filter **label names**, not targets by app/namespace values.
8. `metric_relabel_configs` does not remove a target from Targets and does not apply to auto-generated `up`; `write_relabel_configs` affects remote write only.
9. Kubernetes SD has three crucial layers: **provider scope/selector/RBAC**, **Pod/Service/EndpointSlice objects**, and **target relabeling**.
10. A ServiceMonitor is selected by Prometheus CR selectors, and then selects **Service labels** and a named **Service port**, not Pods directly.
11. EndpointSlice belongs to API group `discovery.k8s.io`; migrating from Endpoints requires checking both RBAC and meta label names.
12. Prometheus 3.8+ offers a relabeling visualizer; `promtool check service-discovery` evaluates discovery and relabeling before scraping.
13. `keep_dropped_targets=0` per docs means no limit on the dropped targets cache; a finite setting can leave the dropped list incomplete.
14. `up == 0` does not detect completely disappeared targets; use inventory/count/`absent` appropriately when the rule evaluator is alive.
15. The file SD lab uses three candidates designed so learners observe firsthand that **1 active/2 dropped**, **0 active/3 dropped**, **1 active DOWN**, and **0 discovered** are distinct conditions.
16. Change the minimal label/rule causing target loss, validate, and verify end-to-end from provider to PromQL; never open wildcard selectors/RBAC or delete TSDB to cure "No data."
17. This lesson follows **STEP 4 NEW** and has not yet undergone live lab execution or STEP 6 subject-matter Content QA.

### 36.2. Official Sources and References

- [Prometheus — Configuration / scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): `static_configs`, `file_sd_configs`, `kubernetes_sd_configs`, `relabel_configs`, `keep_dropped_targets`.
- [Prometheus — Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `keep/drop/replace`, RE2 regex, internal labels, action ordering.
- [Prometheus — Configuration / Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): Pod, Service, Endpoints, EndpointSlice roles and `__meta_*` labels.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): `/api/v1/targets`, `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`.
- [Prometheus — HTTP API / Configuration](https://prometheus.io/docs/prometheus/latest/querying/api/#config): `/api/v1/status/config`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` and `check service-discovery`.
- [Prometheus — Visualizing Target Relabeling Rules in 3.8.0](https://prometheus.io/blog/2025/12/02/visualizing-target-relabeling-rules-in-the-prometheus-ui/): step-by-step relabeling, source/target labels, and drop status in the UI.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labels, target identity, and time series.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): `up` selectors, staleness, absent lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, and missing-data analysis functions.
- [Prometheus — Target health](https://prometheus.io/docs/prometheus/latest/getting_started/): target status, `up`, and scrape configuration.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor labels, Prometheus selectors, named Service port, generated configuration.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`, `PodMonitor`, and Prometheus CR selectors.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Service selector, ports, targetPort.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint metadata/readiness and API group.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `Role`, `RoleBinding`, `get/list/watch`, and namespaced scope.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): verifying ServiceAccount permissions.
