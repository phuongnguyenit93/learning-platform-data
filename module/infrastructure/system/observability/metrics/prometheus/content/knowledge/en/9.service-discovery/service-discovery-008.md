# Distinguishing Discovered, Dropped, and Active Targets

## 1. Why Separate the Three Target States?

In Prometheus, **service discovery** (SD) locates endpoints *capable* of providing metrics. However, not every discovered endpoint will be scraped. Prometheus also runs **target relabeling** to keep, drop, rewrite addresses, and attach labels before registering targets in the scrape schedule.

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, distinguishing these stages is foundational for operating scraping, discovery and relabeling, querying PromQL, designing recording/alerting rules, storing TSDB data, and visualizing in Grafana. Many incidents share the symptom "no metrics visible," yet their fixes are completely different:

- A Pod exists in Kubernetes, yet is not discovered because Prometheus uses the wrong role, namespace, or API permissions.
- A Pod is discovered, yet a `keep`/`drop` rule **drops** the target before any scrape ever happens.
- A target is **active**, yet HTTP scraping fails due to networking, authentication, URL, exporter, or timeouts.
- A target scrapes successfully (`up=1`), yet expected metrics are not emitted by the exporter or are dropped by `metric_relabel_configs` before writing to TSDB.

Lesson objective: accurately interpret **discovered**, **dropped**, and **active** states, pinpoint why targets vanish from scraping, inspect via the Prometheus UI and HTTP API, and design relabeling that avoids accidentally excluding workloads.

## 2. Three Key Concepts

| Concept | Stage | Does Prometheus attempt to scrape? | Typical information available | Common misconception |
| --- | --- | --- | --- | --- |
| **Discovered target** | Service discovery or static config builds candidate list, **before target relabeling** | **Undecided**; must pass filtering | Address, `job` label, `__meta_*` labels if present, discovery source info | "Found" does not mean "will be scraped" |
| **Dropped target** | Excluded during target relabeling (`keep`, `drop`, ...) or corresponding target checks | **No**, once dropped | Discovery labels; viewable in UI/API if dropped target data is retained | Not a `DOWN` or `up=0` target |
| **Active target** | Survived target relabeling and resides in the scraper's managed target set | **Scheduled/attempted scrapes**, barring special errors or limits | Final URL, post-relabel labels, health, last scrape, last error | "Active" **does not mean** "UP" or HTTP success |

**Key relationship:** *discovered* is the candidate state **before** selection; *active* and *dropped* are the two main outcomes afterward. One target may be discovered and become active; another may be discovered and be dropped. "Discovered" is not a network health status of the endpoint.

```mermaid
flowchart TD
    SD[static_configs / file SD / Kubernetes SD / ...] --> D[Discovered targets<br/>Candidates + initial labels]
    D --> R{Target relabeling<br/>relabel_configs}
    R -->|keep| A[Active targets<br/>Final URL and post-relabel labels]
    R -->|drop| X[Dropped targets<br/>Not scheduled for HTTP scrape]
    A --> S{Most recent scrape}
    S -->|Success| U[UP: up = 1]
    S -->|Failure| N[DOWN: up = 0]
    S -->|No result yet| I[Unknown / awaiting first scrape]
    U --> TS[Metrics ingested into TSDB]
```

This is a logical diagram, not a guarantee that every target stays visible in the UI forever. Service discovery changes lists as Pods are created/deleted, labels change, or jobs are reconfigured. Targets no longer returned by the SD source do not necessarily appear in the *dropped* list either.

## 3. Step 1 — Discovery Builds the Candidate Set

Prometheus supports multiple discovery sources:

| Source | How targets are formed | Initial label data |
| --- | --- | --- |
| `static_configs` | List of `host:port` and labels configured by operators | `__address__`, `job`, statically declared labels |
| `file_sd_configs` | Reads target groups from externally updated files | Addresses and labels in the file's target groups |
| `kubernetes_sd_configs` | Watches the Kubernetes API with a role such as `pod`, `endpointslice`, `service` | Numerous internal `__meta_kubernetes_*` labels reflecting resources and metadata |
| Cloud SD, e.g. EC2 | Discovers machines/instances via platform APIs | Metadata labels provided by the respective SD |

With Kubernetes, choosing the **role** determines what objects are discovered. For instance, `service` discovers endpoints by service/port, while `pod` discovers Pods/ports and `endpointslice` discovers endpoints inside EndpointSlices. Do not assume every role automatically returns running apps in the exact same way; check the specific role, labels, and relabel configuration.

### 3.1. Internal Labels Before Filtering

A Kubernetes target after discovery can carry illustrative labels:

```text
__address__="10.244.2.15:9090"
__scheme__="http"
__metrics_path__="/metrics"
job="checkout-pods"
__meta_kubernetes_namespace="shop"
__meta_kubernetes_pod_name="checkout-7dc9f9c5c9-2x6jf"
__meta_kubernetes_pod_annotation_prometheus_io_scrape="true"
__meta_kubernetes_pod_container_port_name="metrics"
```

Labels starting with `__meta_*` are supplied by service discovery to **make filtering decisions or promote into regular labels**. Most internal labels starting with `__` are stripped from the final label set after target relabeling; they do not naturally become PromQL query dimensions in TSDB.

For example, to query `up` by Pod, promote the internal label into a regular label:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
    action: replace
```

After this step, `pod` can appear on series from scraped targets. Promoting labels only works when the discovery source actually provides `__meta_kubernetes_pod_name`.

## 4. Step 2 — Target Relabeling Decides What to Keep or Drop

Inside `scrape_configs`, **`relabel_configs` runs before HTTP scraping**. Rules run in order from top to bottom. They can:

- `keep`: retain the target if the source value matches the regex; **drop** if it does not match.
- `drop`: **drop** the target if the source value matches the regex; keep if it does not match.
- `replace`: create or rewrite labels/addresses based on regular expressions.
- `labeldrop`, `labelkeep`, `labelmap`: adjust the set of label names; be careful not to inadvertently produce targets with indistinguishable labels.

A dropped target is never registered for scraping and never receives `/metrics` requests. Nor does it receive a new `up=0` metric merely for being dropped. Dropping a target via relabeling differs from an active target failing a scrape.

### 4.1. Complete Example with `static_configs`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1:8080', 'api-2:8080']
        labels:
          environment: production
          monitor: 'true'
      - targets: ['api-3:8080']
        labels:
          environment: production
          monitor: 'false'
      - targets: ['api-4:8080']
        labels:
          environment: development
          monitor: 'true'

    relabel_configs:
      - source_labels: [monitor]
        regex: 'true'
        action: keep
      - source_labels: [environment]
        regex: production
        action: keep
```

Suppose networking to `api-2:8080` is failing while `api-1` is healthy:

| Target | `monitor` | `environment` | Passes rule 1? | Passes rule 2? | Result |
| --- | --- | --- | --- | --- | --- |
| `api-1:8080` | `true` | `production` | Yes | Yes | **Active, UP** if scrape succeeds |
| `api-2:8080` | `true` | `production` | Yes | Yes | **Active, DOWN** if scrape fails |
| `api-3:8080` | `false` | `production` | **No** | Does not run | **Dropped** |
| `api-4:8080` | `true` | `development` | Yes | **No** | **Dropped** |

In this example, discovery finds **4 targets**, relabeling keeps **2 active**, and drops **2 dropped**. Only the two active targets enter the scrape schedule. The UP/DOWN status of the two active targets is determined solely by scrape results, not by relabeling regexes.

**Beware of missing label values:** if `source_labels` is absent, the value matched is usually an empty string. Thus regex `true` in `keep` also drops targets lacking the `monitor` label. A `keep` rule intended only to filter "wrong values" can accidentally drop an entire group of workloads when labels were not attached as expected.

### 4.2. `keep` and `drop` Are Easy to Confuse

Example:

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: production
    action: keep
```

This rule **keeps only** targets with `environment=production`, dropping all others. Whereas:

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: production
    action: drop
```

The second rule **drops production** and keeps other values. If the goal is "scrape only the production environment," use `action: keep` with the right regex; mistaking it for `drop` can cause the system to monitor every wrong environment instead.

### 4.3. Changing an Address Does Not Necessarily Drop a Target

A `replace` rule can update `__address__`, `__scheme__`, or `__metrics_path__` to point to the real scrape location. The target remains **active** after relabeling, yet may send HTTP requests to a URL different from its initial candidate address. When debugging, always compare **initial discovered labels** against **final scrape URL**; never infer the exact endpoint from Pod name alone.

## 5. Step 3 — Active Targets Are Scheduled for Scraping and Track Individual Health

An active target is one surviving relabeling and managed by Prometheus in the job's scrape pool. It carries a health status in the API/UI, usually one of:

| Health | Common meaning | `up` in PromQL | Investigation direction |
| --- | --- | --- | --- |
| **UP** | Most recent scrape succeeded | `up=1` | Check business metrics if app errors occur |
| **DOWN** | Most recent scrape failed | `up=0` once series is recorded | DNS, port, TLS, auth, HTTP, timeout, exposition format, ingest limits |
| **UNKNOWN** | No scrape result yet to determine health | `up` series may not exist yet | Check when target was registered and scrape schedule |

An active target that is DOWN **is still active**; it does not turn into a dropped target just because HTTP failed. Likewise, `up=1` does not mean business logic is completely healthy: `/metrics` can return 200 while the main API returns 500s.

**Example PromQL output** after a few cycles for the configuration in Section 4:

```text
up{job="api",instance="api-1:8080",environment="production",monitor="true"} 1
up{job="api",instance="api-2:8080",environment="production",monitor="true"} 0
```

You will **not** see new `up` samples created for `api-3` or `api-4` by this job, as they were dropped before scraping. If those two targets were previously active, old data can remain in TSDB within retention, yet historical data must not be treated as an active collection signal.

### 5.1. `target_limit` Is a Special Case

A job can configure `target_limit` to cap post-relabeling targets. If exceeded, Prometheus may mark targets failed **without actually scraping them** (behavior documented as experimental and subject to change across versions). Therefore, even "active" should be understood as "managed as a target to scrape," rather than a guarantee an HTTP GET was always sent.

## 6. Missing from Discovery Differs from Dropped by Relabeling

Three situations must be clearly distinguished:

1. **The SD source does not return the target:** for example, the Pod was deleted, the namespace is out of discovery scope, Prometheus lacks API read permissions, or the discovery role does not fit. Here, the target **never enters the current discovered set** and has no reason to appear in that discovery pass's dropped list.
2. **The SD source returns the target, yet relabeling drops it:** the target was **discovered and then dropped** because `keep` did not match or `drop` matched. You can inspect input labels in the dropped list if Prometheus still retains them.
3. **The SD source returns the target, relabeling keeps it, yet scraping fails:** the target is **active and DOWN**; investigate the HTTP path or response content rather than blaming `keep/drop` regexes first.

In Kubernetes, for example, if a Pod is completely deleted, do not expect it to stay forever in the dropped list. Dropped represents **the filtering outcome for a currently existing candidate**, not a historical archive of every workload that ever existed.

### 6.1. What Happens to TSDB Data When a Target Disappears?

When a target stops being scraped (removed from SD, dropped by relabeling, or removed from config), Prometheus can write *staleness markers* for associated series, with timing and behavior influenced by target lifecycle and restarts. Subsequent instant queries generally stop treating old values as current. Range queries can still see historical data within retention.

Having no new `up=0` samples for a target removed from the scrape pool **does not mean** the target is healthy. Conversely, `up=0` denotes a target still under management whose latest scrape failed. That is why a dashboard computing only `sum(up)` cannot prove the system is monitoring the **expected replica count**.

## 7. Using the Prometheus UI to Locate Where a Target Stands

In the Prometheus UI, two pages are especially helpful:

**Status → Service Discovery:** inspect targets/labels supplied by discovery sources and whether they were kept or dropped during relabeling. Menu names and layout vary across Prometheus versions; when the UI lacks sufficient detail, use the HTTP API.

**Status → Targets:** inspect **active** targets, final scrape URLs, post-relabel labels, health status, last scrape time, duration, and errors. This is the first place to check why `up=0` occurs or why a scrape endpoint differs from expectations.

Inspection workflow:

1. Find the exact `job_name` and SD source in the currently loaded configuration.
2. Check **discovered** count and initial labels. If there are no candidates, check the SD source or API permissions first.
3. Check whether the target is under **dropped**. If so, trace each `relabel_configs` rule in order, especially `keep`/`drop` and missing label values.
4. If under **active**, verify final labels and scrape URL match the right Pod:port/path/scheme.
5. Inspect health/`lastError`; if DOWN, inspect the HTTP path, exporter, and scrape limits.
6. If UP yet missing metrics, inspect exporter exposition, `metric_relabel_configs`, and PromQL queries.

## 8. Using the HTTP API to Compare Active and Dropped

Prometheus exposes the endpoint:

```http
GET /api/v1/targets
```

The API returns both `activeTargets` and `droppedTargets` by default. You can filter with the `state` parameter:

```bash
# View both active and dropped
curl -s 'http://localhost:9090/api/v1/targets'

# Active only
curl -s 'http://localhost:9090/api/v1/targets?state=active'

# Dropped only
curl -s 'http://localhost:9090/api/v1/targets?state=dropped'
```

The abridged response below is an **illustrative example**, simplified for readability:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "api-1:8080",
          "job": "api",
          "monitor": "true",
          "environment": "production"
        },
        "labels": {
          "job": "api",
          "instance": "api-1:8080",
          "monitor": "true",
          "environment": "production"
        },
        "scrapeUrl": "http://api-1:8080/metrics",
        "health": "up",
        "lastError": ""
      },
      {
        "discoveredLabels": {
          "__address__": "api-2:8080",
          "job": "api",
          "monitor": "true",
          "environment": "production"
        },
        "labels": {
          "job": "api",
          "instance": "api-2:8080",
          "monitor": "true",
          "environment": "production"
        },
        "scrapeUrl": "http://api-2:8080/metrics",
        "health": "down",
        "lastError": "connection refused"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "api-3:8080",
          "job": "api",
          "monitor": "false",
          "environment": "production"
        },
        "scrapePool": "api"
      }
    ]
  }
}
```

`activeTargets` can also include fields like `scrapePool`, `lastScrape`, `lastScrapeDuration`, `scrapeInterval`, and `scrapeTimeout`. `discoveredLabels` shows labels **before** relabeling; `labels` shows labels **after** relabeling. `scrapeUrl` shows the actual URL Prometheus scrapes. `lastError` is useful for DOWN targets; exact error strings in an example need not match verbatim across versions.

If `jq` is installed, you can quickly inspect:

```bash
curl -s 'http://localhost:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job, .labels.instance, .health, .scrapeUrl, .lastError] | @tsv'
```

**Note on dropped targets:** the returned list may be capped by the job's `keep_dropped_targets` option if a limit is configured. A value of `0` for this option means **no limit is enforced**, not "keep zero targets." Therefore, do not treat the count in `droppedTargets` as an exact audit figure if a retention cap is enabled or the SD source stopped returning some targets.

When there are many candidates and you want to limit memory used for storing dropped target metadata:

```yaml
scrape_configs:
  - job_name: api
    keep_dropped_targets: 100
    static_configs:
      - targets: ['api-1:8080']
```

This limit applies only to **keeping dropped target info in memory**; it never makes a relabel-dropped target active and is not a mechanism for limiting samples in TSDB. In large systems, balance debugging visibility against memory usage.

## 9. Kubernetes Example: Target Discovered Yet Dropped by a Rule

Suppose a `shop` namespace has multiple Pods: some expose metrics on a port named `metrics`, some only have port `http`, and some are not permitted for scraping. You can use Kubernetes Pod discovery with target relabeling:

```yaml
scrape_configs:
  - job_name: shop-pods
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]

    relabel_configs:
      # Keep only Pods permitted for scraping.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: 'true'

      # Keep only container ports named metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # Keep only Pods in Running phase.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running

      # Retain metadata to query by namespace and Pod.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Illustrative outcome:

| Pod/port produced by discovery | Scrape annotation | Port name | Pod phase | Outcome |
| --- | --- | --- | --- | --- |
| `checkout-a:metrics` | `true` | `metrics` | `Running` | **Active**; UP/DOWN depends on scrape |
| `checkout-b:http` | `true` | `http` | `Running` | **Dropped** due to wrong port name |
| `checkout-c:metrics` | Missing | `metrics` | `Running` | **Dropped** for not matching `true` |
| `checkout-d:metrics` | `true` | `metrics` | `Pending` | **Dropped** for not matching `Running` |

Note that the example only describes candidates **assuming the discovery source produces those targets/ports**. A Pod/port never emitted by discovery is a pre-relabeling issue. Also, `Running` does not guarantee a Pod is `Ready` or its metrics endpoint works. You can filter `__meta_kubernetes_pod_ready` if you intentionally want only Ready Pods, yet doing so risks **removing failing Pods from monitoring**, making `up` alerts blind to them. When the goal is detecting failing Pods, consider keeping targets to observe scrape DOWN and combining workload state from Kubernetes/`kube-state-metrics`.

**RBAC note:** Pod discovery requires Prometheus to have API permissions for the appropriate Kubernetes resources; missing permissions can prevent discovery from returning targets. That is a discovery failure, not a `keep`/`drop` rule.

## 10. Distinguishing Target Relabeling from Metric Relabeling

These two stages share syntax yet operate on completely different objects:

| Criterion | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Target object | Targets and target labels | Exporter samples/series |
| Timing | **Before HTTP scrape** | After receiving/parsing metrics, **before TSDB ingest** |
| Using `drop` | Does not scrape the target | Still scrapes the target, yet discards matching samples |
| Effect on `up` | Dropped targets get no new `up` | `up` generated by Prometheus is still recorded, not filtered like exporter metrics |
| Inspection clue | Target appears in active or dropped | Target is UP yet certain metrics are missing from TSDB |

Example where target is active, yet debug metrics are dropped:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Target `api-1` can still be **active and UP**, even though `debug_*` metrics do not appear in PromQL. Because `metric_relabel_configs` runs after HTTP, it also does not avoid the exporter's cost of generating and transmitting filtered metrics. Do not look for a target under dropped simply because one of its metrics was dropped.

## 11. When to Monitor with PromQL, and When to Use the API/Discovery?

For the `api` job in the example:

```promql
# List status of each target still being scraped
up{job="api"}
```

```promql
# Count up series currently present in instant query results
count(up{job="api"})
```

```promql
# Count targets whose latest scrape succeeded
sum(up{job="api"})
```

```promql
# Select only targets with failed scrapes
up{job="api"} == 0
```

```promql
# Over 10 minutes, inspect the ratio of up=1 samples per series
avg_over_time(up{job="api"}[10m])
```

Comments starting with `#` explain the examples. In dashboards, only the expressions are needed. Some aggregate queries return empty when no series exist; never automatically interpret an empty result as "0 failed targets."

**Limitation of PromQL:** `up` reflects only targets whose series were created by the scraper; it does not directly list candidates dropped by relabeling. For instance, if 10 Pods exist in Kubernetes yet relabeling keeps 2 targets and both have `up=1`, `sum(up)=2` only means **2 targets were scraped successfully**. It does not prove the other 8 Pods need no monitoring. Compare against a source of truth for desired workload counts and against the targets/discovery API.

When alerting on expected replica monitoring coverage, you can combine Kubernetes data from `kube-state-metrics` (if available) with active targets; align `namespace`, `deployment`, `pod/instance` labels, and metric semantics, since one Pod can have multiple endpoints or an app can have multiple containers. Avoid fixed count thresholds if autoscaling frequently changes replica counts.

## 12. Investigation Flowchart When "Target/Metric Is Missing"

```mermaid
flowchart TD
    A[Expected metric / target missing] --> B{Candidates in SD source?}
    B -->|No| C[Check role, namespace, SD permissions,<br/>whether Pod/VM exists, discovery config]
    B -->|Yes| D{Target dropped by relabeling?}
    D -->|Yes| E[Read discoveredLabels and order of<br/>keep/drop, regex, source labels]
    D -->|No| F{Active target UP?}
    F -->|No| G[Check scrapeUrl, DNS, port,<br/>auth, TLS, timeout, exposition]
    F -->|Yes| H{Metric present at /metrics?}
    H -->|No| I[Check instrumentation / exporter]
    H -->|Yes| J[Check metric_relabel_configs,<br/>query labels, timestamps, ingestion]
```

Common errors and reasoning:

| Symptom | Likely cause | How to confirm |
| --- | --- | --- |
| No targets in discovery list | SD failed to discover or lacks source permissions | Check job/role/namespace/API and Prometheus logs |
| Present in discovery, appears in dropped | Relabeling rules excluded it | Compare `discoveredLabels`, `keep`/`drop`, regexes in order |
| Active yet DOWN | Scrape failed | Inspect `scrapeUrl`, `lastError`, timeout, and HTTP response |
| Active and UP yet missing metric | Instrumentation or `metric_relabel_configs` | Compare `/metrics` body against PromQL data |
| `up` used to exist yet disappeared | Target left SD/dropped or series went stale | Check current active/dropped lists and workload state |
| Dropped target count jumps suddenly | Labels/annotations changed or filter too strict | Compare recent deploy and discovered metadata labels |
| API reports fewer dropped than expected | `keep_dropped_targets` cap or candidates no longer discovered | Inspect dropped retention config and actual SD source |
| All active targets `up=1` yet deployment lacks replicas | Insufficient coverage, over-strict job filter, or missing replicas | Reconcile desired replicas, discovery, `activeTargets`, and labels |

## 13. Practice Exercise: Finding Why Some Targets Are Not Collected

### 13.1. Problem Statement

You have job `payments`:

```yaml
scrape_configs:
  - job_name: payments
    scrape_interval: 20s
    scrape_timeout: 5s
    static_configs:
      - targets: ['pay-a:9100', 'pay-b:9100']
        labels: {environment: production, scrape: 'yes'}
      - targets: ['pay-c:9100']
        labels: {environment: production, scrape: 'no'}
      - targets: ['pay-d:9100']
        labels: {environment: development, scrape: 'yes'}
      - targets: ['pay-e:9100']
        labels: {environment: production}
    relabel_configs:
      - source_labels: [scrape]
        regex: 'yes'
        action: keep
      - source_labels: [environment]
        regex: production
        action: keep
```

Suppose `pay-a` runs normally yet `pay-b:9100` refuses connections. Answer:

1. How many targets are discovered, how many active, and how many dropped?
2. Which target is active and UP, and which is active and DOWN?
3. Why is `pay-e` dropped even though its environment is production?
4. Which API inspects pre/post-relabeling labels and health?
5. If `pay-b` is completely removed from `static_configs`, is it still guaranteed to appear in `droppedTargets`?
6. If `pay-a` stays UP yet the exporter returns only half its metrics due to a `metric_relabel_configs` rule, does it move from active to dropped?

### 13.2. Solution

| Target | Rule `scrape=yes` | Rule `environment=production` | Outcome |
| --- | --- | --- | --- |
| `pay-a` | Matches | Matches | **Active; UP** if scrape succeeds |
| `pay-b` | Matches | Matches | **Active; DOWN** due to connection refused |
| `pay-c` | Does not match (`no`) | Not evaluated | **Dropped** |
| `pay-d` | Matches | Does not match (`development`) | **Dropped** |
| `pay-e` | Does not match (missing label, empty value) | Not evaluated | **Dropped** |

There are **5 discovered → 2 active + 3 dropped**. `pay-e` is dropped by the first rule due to the missing `scrape` label. Inspect `/api/v1/targets?state=active` and `/api/v1/targets?state=dropped`, comparing `discoveredLabels` with `labels` and `health` for active targets. When `pay-b` is removed from config, it is no longer a candidate; hence it is **not** guaranteed to appear in `droppedTargets`. And `metric_relabel_configs` filters `pay-a`'s metrics post-scrape, so it **does not turn** target `pay-a` into dropped.

### 13.3. Validating Configuration Before Applying

For a saved `prometheus.yml` file, validate syntax:

```bash
promtool check config prometheus.yml
```

Reload configuration using your deployment's mechanism, such as SIGHUP or HTTP POST `/-/reload` **if** `--web.enable-lifecycle` is enabled and the endpoint is properly secured. Afterward, inspect **Status → Configuration**, **Status → Service Discovery**, **Status → Targets**, or the API to confirm actual results. Do not intentionally break a production exporter to test the questions above; use a test environment if you want to simulate `up=0`.

## 14. Operational Impact: Cardinality, TSDB, and Alerting

Selecting the right targets is also a performance decision:

- **Many discovered, many dropped:** can consume SD resources and memory for dropped metadata; however, dropped targets incur no HTTP scrapes or metric samples via that job.
- **Many active:** Prometheus performs more scrapes, producing more time series and samples; cost scales with target count, series per target, and scrape frequency. Use meaningful labels, bound cardinality, and set retention to match need.
- **Active DOWN:** the scraper continues scheduled scrape attempts and records scrape status; this is a vital signal for alerting rules like `up == 0`.
- **Targets vanish from discovery:** alerts relying solely on `up == 0` may **not detect this**. Reconcile replica counts, SLO targets, and monitoring coverage with an independent state source.
- **Metrics dropped post-scrape:** reduces stored samples yet does not eliminate exporter generation or network transfer costs. Distinguish target relabeling from metric relabeling when optimizing TSDB.

An important system design lesson: **do not filter out failing workloads just to keep `up` charts green**. For example, keeping only `Ready=true` Pods can hide unready Pods from `up` monitoring, even though those very Pods need investigation. If you want to avoid scraping unready Pods, add alerts on readiness, replica counts, and target discovery so you do not go blind.

## 15. Summary of Key Concepts

**Discovered** means the SD source generated a candidate. **Dropped** means the target was excluded during target filtering and is not scraped. **Active** means the target remains in the scrape pool and can be **UP**, **DOWN**, or awaiting its first result. A target vanishing from discovery **differs** from a target still discovered yet dropped by relabeling. `up` observes scrape health only for managed targets, not a complete inventory of every workload in the system.

When metrics are missing, investigate **in order: discovery → target relabeling → active scrape → metric relabeling/TSDB**. Targeting the right layer prevents tweaking PromQL or Grafana when the real problem is a Pod filtered out of the scrape schedule.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, discovery, target/metric relabeling, `keep_dropped_targets`, target limits.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): structure of `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`, `health`, and `state` parameter.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): concepts of job, instance, and the `up` metric.
- [Prometheus — Relabeling concepts](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): order and application of relabel actions.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant queries, series labels, and lookback windows.
