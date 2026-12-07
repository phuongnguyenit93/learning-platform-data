# Diagnosing Duplicate or Missing Targets After Infrastructure Changes

## 1. The Problem: Applications Are Running, Yet Prometheus's Target Set Changed

In the **Service Discovery** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, infrastructure changes happen daily: rollouts create new Pods, autoscalers scale replicas up/down, containers change IPs, DNS returns new records, or operations teams edit discovery files or update relabeling. Prometheus collects metrics only from targets passing through **discovery → target relabeling → scrape → TSDB ingest**. A flaw at any layer can leave Grafana dashboards empty, recording rules returning empty vectors, or alerts failing to fire as expected.

Two symptom groups are especially easy to confuse:

1. **Missing targets**: Prometheus does not receive the target from service discovery, or receives it yet drops it via `relabel_configs`. This differs from a target existing with `up=0`.
2. **Duplicate targets**: the same endpoint may be declared by multiple sources/jobs or pass through different label rules, leading to redundant scrapes, inflated series counts, and even double-counting the same events. Conversely, two completely identical definitions within the same scrape pool may be deduplicated into one target; do not infer scrape counts solely from inventory line counts.

**Diagnostic principle:** gather evidence at each layer, comparing **expected targets** against **discovered targets**, **post-relabeling targets**, **scrape health**, and **final time series**. Never assume "no `up=0` seen means no errors," nor assume "two inventory records guaranteed two scrapes."

### Learning Objectives

By the end of this lesson, you can:

- Distinguish targets that are **undiscovered**, **dropped**, **DOWN**, and **scraped successfully yet missing metrics**.
- Detect endpoints scraped twice across multiple jobs or due to unnecessary label splits.
- Use the Service Discovery/Targets UI, HTTP API, PromQL, logs, and relabeling configs to isolate root causes.
- Trace the impact of `job`, `instance`, `__address__`, `__meta_*`, discovery labels, and application labels.
- Troubleshoot issues after rollouts/autoscaling, file SD, Kubernetes/DNS, and configuration updates.
- Build a safe rollout checklist and alerts detecting **loss of expected targets** without false positives.

## 2. Mapping the Path from Inventory to Time Series

An exporter address only has meaning to Prometheus once selected and shaped by a `scrape_config`:

```mermaid
flowchart TD
    A["Inventory / Service discovery<br/>file, Kubernetes, DNS, cloud"] --> B["List of target groups<br/>discoveredLabels"]
    C["prometheus.yml<br/>scrape_configs"] --> B
    B --> D{"relabel_configs<br/>keep / drop / replace"}
    D -->|"Drop"| E["Dropped target<br/>not scraped"]
    D -->|"Keep"| F["Active target<br/>final labels + scrape URL"]
    F --> G{"HTTP scrape"}
    G -->|"Error"| H["up = 0<br/>lastError"]
    G -->|"Success"| I["up = 1<br/>read /metrics"]
    I --> J["metric_relabel_configs"]
    J --> K["TSDB: series by metric + labels"]
    K --> L["PromQL / rules / Grafana"]
```

A target can be lost at **A/B** if the discovery source does not provide it, lost at **D** via relabeling, or reach **F** yet fail at **G**. If an exporter emits malformed metrics or metrics are dropped by metric relabeling, the target can still show `up=1` while application metrics fail to appear at **K**.

### Key Terminology

| Term | Diagnostic meaning | Evidence to inspect |
| --- | --- | --- |
| **Expected target** | Endpoint/workload expected per inventory or ops policy | CMDB, expected file SD, desired replicas, orchestrator state |
| **Discovered target** | Target returned by SD **before** target relabeling | `discoveredLabels`, SD status |
| **Dropped target** | Target removed by relabeling pre-scrape | Dropped targets section when available in UI/API |
| **Active target** | Target kept for the scrape scheduler | `activeTargets`, final `labels`, `scrapeUrl` |
| **Scrape health** | Recent scrape status of the target | `up`, `health`, `lastError` |
| **Metric presence** | Whether a business metric family has data in TSDB | Raw metric and label queries compared to exposition |
| **Duplicate scrape** | Same data source fetched multiple times unintentionally | Matching scrape URLs across jobs/labels, target counts, samples, and cost |
| **Duplicate series** | Samples sharing the exact same metric name and final label set | Ingestion collision risks, insufficiently distinguishing label config |

**Note:** in Prometheus, **time-series identity** is determined by metric name plus all label pairs; sample values are not part of identity. One target across two jobs typically has different `job` labels and thus creates **two distinct series families**, even though both read the same endpoint and count the same events. Inspect actual post-relabeling labels to determine the duplication type.

## 3. Four Kinds of "Missing Target" to Distinguish Immediately

### Case A — Target Was Never Discovered

For example, inventory expects `api-3:9100` yet file SD currently holds only `api-1:9100` and `api-2:9100`. Prometheus cannot scrape a target that the discovery source did not return. In the active target set, there will be no `api-3` entry to measure `up=0`.

Causes include stale inventory, filename not matching glob, SD querying the wrong namespace/selector, missing API permissions, missing DNS records, or a controller failing to publish updates.

### Case B — Target Discovered Yet Dropped by Relabeling

For example, file SD emits `env="production"` while the job keeps only `env="prod"`:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

The target exists in the source yet is dropped **before scraping**. When inspecting dropped targets, look at `discoveredLabels` to confirm the source returned it. Depending on configuration/version, Prometheus may cap how many dropped targets it retains for display; not seeing a dropped entry does not prove the target was never discovered.

### Case C — Target Active Yet Scrape Fails

Target `api-3:9100` stays in the active list; DNS fails to resolve, a network policy blocks connections, or the exporter returns HTTP errors. Prometheus attempts scrapes and typically produces:

```promql
up{job="api",instance="api-3:9100"} == 0
```

Investigate `lastError`, `scrapeUrl`, timeouts, TLS, HTTP status, and networking from **Prometheus's network namespace**, not just from an operator's laptop.

### Case D — Scrape Succeeds Yet Business Metrics Are Missing

The exporter serves `/metrics` with `up=1`, yet `checkout_http_requests_total` vanishes due to renamed instrumentation, uninitialized metrics, or removal by `metric_relabel_configs`. This is a **telemetry** error, not necessarily a discovery error.

| Case | Active target? | `up` | `checkout_http_requests_total` present? | Layer to inspect |
| --- | --- | --- | --- | --- |
| Undiscovered | No | No current series for target | No | Inventory/SD source |
| Target relabel dropped | No | No current series for target | No | `relabel_configs` |
| Active, scrape failed | Yes | 0 after failed scrape | Usually no new samples | DNS/network/exporter/TLS |
| Active, scrape OK yet metric missing | Yes | 1 | No | Instrumentation/metric relabel |
| Active, scrape OK, metrics complete | Yes | 1 | Yes | Check semantics and dashboards |

Old series can remain in TSDB history after a target is removed; instant queries may reflect staleness/lookback behavior. Therefore, inspect both current target state and sample update times rather than relying solely on a historical graph.

## 4. Collecting Evidence Before Editing Configuration

During post-rollout incidents, prioritize **capturing current state** and comparing before/after rather than changing multiple settings and masking the root cause.

### Minimum Diagnostic Questions

1. What are the expected targets per the **source of truth**? How many replicas, in which service/namespace/env?
2. Which Prometheus instance/replica is affected? Are multiple Prometheis scraping the same region?
3. How does the target set **before the change** differ from **after the change** in addresses, labels, or jobs?
4. Is the target currently in active, dropped, or neither list?
5. If active: what do `up`, `lastScrape`, `lastError`, and `scrapeUrl` report?
6. If `up=1`: do business metrics, recording rules, and dashboards share the same labels?
7. If suspecting duplicates: in how many jobs/targets does the same scrape URL appear, and which labels differ?
8. Which infrastructure steps recently changed: Pod rollout, Service selector, ServiceMonitor, file SD, DNS, relabel, port, scheme, certificates, or permissions?

### Do Not Change Multiple Things at Once

If targets disappear after modifying both a Kubernetes selector and relabeling, isolate the two changes. Record diffs of `prometheus.yml` or source manifests, reload timestamps, and target counts at each step. Syntactically valid YAML can still alter discovery semantics, so **`promtool check config` passing does not guarantee the target list is right**.

## 5. Using the HTTP API and UI to Compare Both Label Sets

Prometheus provides the API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

In JSON, two primary arrays normally appear:

- `data.activeTargets`: post-relabeling targets managed for scraping.
- `data.droppedTargets`: targets excluded by relabeling, where Prometheus retains info for reporting.

For active targets, helpful fields include:

| API field | How to read |
| --- | --- |
| `discoveredLabels` | Labels provided by SD **before** relabeling |
| `labels` | Post-relabeling target labels used for series and target identity |
| `scrapePool` | Scrape group/job managing the target |
| `scrapeUrl` | Exact URL Prometheus attempts to scrape |
| `health` | Latest status, e.g., `up` or `down` |
| `lastError` | Most recent error if scraping failed |
| `lastScrape` | Timestamp of the last scrape |
| `lastScrapeDuration` | Duration of the last scrape |

**Simplified partial response example**, not the complete JSON structure:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "checkout:8080",
          "env": "prod",
          "service": "checkout"
        },
        "labels": {
          "job": "checkout",
          "instance": "checkout:8080",
          "env": "prod",
          "service": "checkout"
        },
        "scrapePool": "checkout",
        "scrapeUrl": "http://checkout:8080/metrics",
        "health": "up",
        "lastError": ""
      }
    ],
    "droppedTargets": []
  }
}
```

Available labels and fields depend on discovery type, relabeling pipeline, and Prometheus version. Do not write tooling assuming every field or metadata label is always present for every target kind.

### Other Inspection Endpoints

```bash
# Config loaded on the server, not the source file on your laptop.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# Currently loaded rules list.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'

# Verify server readiness to serve HTTP.
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

In the web UI, inspect **Status → Targets** and **Service Discovery** if available in your UI version. Targets shows scrape health; Service Discovery reveals pre- and post-relabeling labels. For containers or servers using TLS/auth, replace lab loopback addresses with valid endpoints and protect configuration/metadata details.

## 6. Quick Diagnostic PromQL: Active Targets and Labels

Run **each expression separately** in Prometheus:

```promql
# All active targets with current up samples
up
```

```promql
# Status of a specific job
up{job="checkout"}
```

```promql
# Active targets failing scrapes
up{job="checkout"} == 0
```

```promql
# Present targets in a job, including up=0
count(up{job="checkout"})
```

```promql
# Successful targets by service and env labels
sum by (service, env) (up{job="checkout"})
```

```promql
# Count targets by job and instance to spot multiple series per pair
count by (job, instance) (up{job="checkout"})
```

```promql
# Are two team labels attached to the same job/instance?
count by (job, instance, team) (up{job="checkout"})
```

**Distinguishing `count` and `sum`:**

- `count(up{job="checkout"})` counts **present `up` series**, including DOWN targets.
- `sum(up{job="checkout"})` sums 0/1 values, matching UP targets when each target has one `up` series.
- If the same endpoint is scraped twice with different labels, `count(up)` and `sum(up)` can **count both**, not independent workloads.
- `count by(job,instance) > 1` can signal **multiple series sharing job/instance yet differing in other labels**; inspect the raw vector. It does not prove Prometheus ingested duplicate samples with identical identities, nor does it catch duplicates across two different jobs.

To inspect scrape behavior:

```promql
scrape_duration_seconds{job="checkout"}
```

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

These scrape metrics report duration and sample counts before/after metric relabeling; they **do not** directly report targets dropped pre-scrape. Missing `up` series from dropped targets cannot be "fixed" with `rate` queries or retention changes.

## 7. Understanding Duplicate Targets: Four Different Scenarios

An IP/port appearing multiple times in inventory does not point to a single kind of error. Inspect **job and final label set**.

### 7.1. Same Endpoint in Two Scrape Jobs

```yaml
scrape_configs:
  - job_name: checkout-main
    static_configs:
      - targets: ["checkout:8080"]

  - job_name: checkout-shadow
    static_configs:
      - targets: ["checkout:8080"]
```

The two jobs have distinct `job` labels and can both scrape the exporter. If a dashboard runs:

```promql
sum(rate(checkout_http_requests_total[5m]))
```

it can sum both copies of the same data, causing **double counting**. Determine whether `checkout-shadow` is intentional (such as canary monitoring) or redundant config. For business metrics meant to aggregate a canonical source, maintain clear selectors/data routing.

### 7.2. Same Endpoint in One Job, Different Labels

```json
[
  {
    "targets": ["checkout:8080"],
    "labels": {"env": "prod", "team": "core"}
  },
  {
    "targets": ["checkout:8080"],
    "labels": {"env": "prod", "team": "shadow"}
  }
]
```

Because `team` differs, post-relabeling definitions produce two **distinct target identities** reading the same endpoint. Business series also differ by `team`, so aggregations omitting `team` can double-count the same data. If one entry is a mistake, fix the **inventory source or label normalization step**.

### 7.3. Exact Duplicate Within the Same Scrape Pool

If multiple discovery groups emit the same address and identical final labels, the target manager can recognize them as the same target rather than running two independent scrape loops for each record. Do not jump to "two lines = two scrapes." Inspect actual **`activeTargets` and `scrapeUrl`**, comparing post-relabeling labels and collected sample counts.

Likewise, recklessly collapsing labels via `labeldrop`/`replace` can force distinct targets into the same identity. That can cause unintended target merging or loss of source distinction; redesign labels before scraping.

### 7.4. One Exporter Scraped by Two Different Prometheus Instances

In HA setups, two Prometheus replicas scrape the same targets **intentionally**. This is not the same as a target duplicated inside **a single Prometheus**. However, if both forward data to centralized storage/PromQL, attach replica-distinguishing labels and apply backend-appropriate deduplication. Do not remove an HA replica merely because two copies appear in remote storage.

### Quick Identification Table

| Scenario | How it shows | Risk | Decision |
| --- | --- | --- | --- |
| Two jobs scraping one URL | Different `job`, same `scrapeUrl` | Double-counting in queries not filtering `job` | Remove redundant job or separate purpose clearly |
| One job, one URL, different labels | Same `job`, different `team`/`env` | Multiplies series, double counting, increases churn | Fix inventory/relabel |
| One job, identical final labels | Possibly just one active target | Duplicate metadata complicates management, may mask source | Deduplicate at input |
| Two HA Prometheis scraping one URL | Two separate servers | Copies sent to remote storage | Use replica labels/dedup policy |
| Two distinct endpoints forced to same `instance` | Different URLs, label identity collision | Mixed data sources or target conflicts | Restore target-distinguishing labels |

## 8. Labels That Determine Targets and Common Relabeling Mistakes

Labels operate across two layers:

1. **Internal discovery/target labels**: `__address__`, `__scheme__`, `__metrics_path__`, `__param_*`, and `__meta_*` provided by SD.
2. **Final labels**: `job`, `instance`, `service`, `env`, `cluster`, `namespace`, ... kept in scraped data.

Labels starting with `__` are primarily for internal processing and are normally stripped from public label sets after relabeling, except internal labels with special roles such as `__name__` during metric processing. Thus, to get a `namespace` label from SD metadata, **explicitly map it** where supported by the source.

### Mistake A — `keep` Filtering the Wrong Value

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

If SD emits `env="production"`, targets are dropped. Check `discoveredLabels.env`; do not randomly edit `up` expressions to hide the problem.

### Mistake B — Overwriting `__address__` by Mistake

```yaml
relabel_configs:
  - target_label: __address__
    replacement: localhost:9100
```

This rule **overwrites the scrape address for every target** in the job. If Prometheus runs in a container, `localhost:9100` is the **Prometheus container's** loopback, not exporters on the host or other Pods. Many targets can end up scraping the wrong single endpoint despite completely different inventory entries.

Rewrite `__address__` only for specific proxy/exporter patterns, and always verify `scrapeUrl` after relabeling.

### Mistake C — Hardcoding `instance` Across Multiple Targets

```yaml
relabel_configs:
  - target_label: instance
    replacement: checkout
```

If multiple targets share `job`/`env` and have no remaining distinguishing label, `instance="checkout"` destroys each exporter's individual identity. Never overwrite `instance` with a group value like `service` across replicas. Keep `instance` distinct or add a separate, stable, well-governed target label.

### Mistake D — Reversed Order of Relabel Rules

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
  - source_labels: [env]
    regex: production
    target_label: env
    replacement: prod
    action: replace
```

If `env="production"`, the target is dropped **at the first `keep` step**; the subsequent `replace` never gets a chance to fix it. The proper order is **normalize first, filter second**:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: production
    target_label: env
    replacement: prod
    action: replace
  - source_labels: [env]
    regex: prod
    action: keep
```

When adjusting order, run `promtool check config` and test against actual discovery labels; `promtool` catches syntax errors yet cannot infer operational intent.

### Mistake E — Confusing Target Relabeling with Metric Relabeling

| Setting | Timing | Impact |
| --- | --- | --- |
| `relabel_configs` | Before HTTP scrape | Can drop/modify targets; affects `up` and target presence |
| `metric_relabel_configs` | After HTTP scrape, before sample ingest | Can drop samples or modify metric labels, yet cannot rescue a dropped target |
| `write_relabel_configs` | Before `remote_write` | Does not alter locally ingested raw data in the same way |

If `up=1` yet business metrics are missing, inspect `metric_relabel_configs`. If a target is absent from `activeTargets`, start at discovery and `relabel_configs` rather than metric relabeling.

## 9. Sources of Infrastructure Change: Finding the Root Layer

### 9.1. File-Based Service Discovery

A job commonly uses:

```yaml
scrape_configs:
  - job_name: checkout-file
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
        refresh_interval: 30s
```

When targets do not appear:

1. Does the new file match the glob? Is the path inside the **container/host running Prometheus**, not the writer's machine?
2. Is the JSON/YAML a valid **array of target groups**, and is each `targets` a list of `host:port`?
3. Did the publisher write partially or rename into the wrong directory?
4. Are read permissions, mounts, and file watcher/refresh working?
5. Was the target dropped by `relabel_configs` post-discovery?

With file SD, updating target lists inside files already matching the glob **does not require reloading main config**; changing `files`/`refresh_interval` in `prometheus.yml` requires validation and reload per procedure.

### 9.2. Kubernetes and Prometheus Operator

When Services/Pods change after rollouts, check the **discovery role** and metadata your config actually uses: `pod`, `service`, `endpoints`, `endpointslice`, and corresponding `__meta_kubernetes_*` labels. Never assume a Kubernetes Service existing means Prometheus automatically picks all Pods.

Common causes:

- Pod labels no longer match the Service selector or monitor configuration.
- Service has no ready endpoints due to failing readiness probes, wrong port names, or wrong `targetPort`.
- `ServiceMonitor`/`PodMonitor` namespace/label selectors no longer match the Prometheus Operator configuration.
- RBAC permissions prevent discovery from reading required resources.
- New relabeling rules drop targets by namespace, container port, phase, or annotation.
- Prometheus scrapes a different container port than the one the exporter actually listens on.

**Distinction:** `ServiceMonitor`/`PodMonitor` are custom resources in the Prometheus Operator ecosystem; controllers render them into scrape configurations. `kubernetes_sd_configs` is Prometheus's native service discovery mechanism. When using the Operator, inspect both **the monitor resources and the final rendered scrape config**, rather than treating them as a single file.

### 9.3. DNS-Based Discovery

With `dns_sd_configs`, targets depend on DNS records, record types, `refresh_interval`, and address/port mapping. If DNS returns multiple records or records vanish during an update window, the target set changes even though `prometheus.yml` stays untouched.

Check resolvers **from Prometheus's network environment**, not just your laptop. Distinguish:

- DNS does not return expected records: discovery source/TTL issue.
- DNS returns addresses, yet the exporter is not listening: active target may show `up=0`.
- DNS intentionally returns multiple records, yet inventory also adds them via static/file SD: can create duplicate scrapes.

### 9.4. Cloud/Consul or Other Dynamic Sources

For cloud discovery and service registries, verify credentials, API permissions, filters/tags/regions, registration/heartbeat state, returned endpoints/ports, and live resource counts. If a selector filter changes, discovery can return empty while config still parses cleanly. Evaluate post-relabeling target counts before tuning scrape intervals or TSDB retention.

## 10. Reproduction Lab: Missing Target, Dropped Target, DOWN, and Duplicate Scrape

This lab uses **one Prometheus container and its own metrics endpoint** to avoid third-party exporter dependencies. A `static_configs` self-scrape supports Prometheus diagnostics, while a separate `file_sd_configs` job reads a target file. Two jobs reading Prometheus's own metrics is **intentional for the lab**; do not copy this pattern verbatim into production unnecessarily.

### 10.1. Creating the Lab Directory

On a Linux/macOS host or compatible shell:

```bash
mkdir -p prometheus-target-diagnostics/config
mkdir -p prometheus-target-diagnostics/targets
cd prometheus-target-diagnostics
```

After the next steps:

```text
prometheus-target-diagnostics/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── targets/
    └── demo.json
```

On Windows/Docker Desktop, create the equivalent structure via File Explorer or PowerShell. Ensure bind mounts share the directory properly with Linux containers.

### 10.2. Prometheus Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: inventory-demo
    metrics_path: /metrics
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/*.json
        refresh_interval: 15s
    relabel_configs:
      - source_labels: [env]
        regex: lab
        action: keep
```

Here, job `inventory-demo` **keeps only targets with `env="lab"`**. Using `localhost:9090` in job `prometheus` works because Prometheus self-scrapes its own container; in file SD, `prometheus:9090` is the Docker Compose service name on the same network.

### 10.3. Initial Discovery File

Create `targets/demo.json`:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "core"
    }
  }
]
```

This document is an **array of target groups**. The `team="core"` label lets us simulate two inventory entries assigning different labels to the same endpoint in the next step.

### 10.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./targets:/etc/prometheus/file_sd:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090

volumes:
  prometheus-data:
```

The tag `prom/prometheus:v3.5.0` is an **illustrative version pinned for the lab**, not guaranteed to be the latest Prometheus release or still supported when read. For production, review release notes, security patches, and pin verified digests.

The container mounts `./targets` **read-only**, while the operator updates files on the host. TSDB data resides in an independent named volume; updating file SD does not require deleting or restarting the container.

### 10.5. Starting and Establishing a Baseline

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Access from host: `http://127.0.0.1:9090`. After the first discovery and scrape cycle:

```promql
up{job="inventory-demo"}
```

```promql
count by (job, instance, team) (up{job="inventory-demo"})
```

Expected: one target `instance="prometheus:9090"` with `team="core"` and `up=1`. If `up=0`, check logs, Docker DNS, scrape URL; if no target appears, check bind mount, file format, and relabeling.

### 10.6. Scenario 1 — Duplicate Endpoint with Different `team`

Edit **only** `targets/demo.json` to:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "core"
    }
  },
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "shadow"
    }
  }
]
```

Do not edit `prometheus.yml` or reload. After file SD refreshes, run:

```promql
up{job="inventory-demo"}
```

```promql
count by (job, instance) (up{job="inventory-demo"})
```

```promql
count by (job, instance, team) (up{job="inventory-demo"})
```

Expected: two `up` series distinguished by `team="core"` and `team="shadow"`, both having `instance="prometheus:9090"`. `count by(job,instance)` shows **2** for that job/instance pair once both targets are scraped. Both read the same endpoint, so a dashboard aggregating `sum without(team)` on business metrics can count **the same observation twice**.

Note: since the lab scrapes **Prometheus itself**, some internal metrics increase from extra scrape traffic; do not use "two lines with identical values at every point" as your criterion. Use matching `scrapeUrl` values and differing labels as your primary evidence.

**Fix:** delete the redundant group or fix the inventory publisher, restoring a single owner of `team`. Before fixing, confirm this is not an intentional canary/HA setup.

### 10.7. Scenario 2 — Target Discovered Yet Dropped

Change `targets/demo.json` to:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "production",
      "team": "core"
    }
  }
]
```

`relabel_configs` in the lab keeps only `env="lab"`. Thus the target is dropped pre-scrape. Check `/api/v1/targets?state=any` or Service Discovery: the target can appear in `droppedTargets` with initial label `env="production"`, yet is absent from `activeTargets`.

```promql
up{job="inventory-demo"}
```

Expected: **no current `up` series** for this job once converged; this is **not** `up=0`. The independent self-scrape job `prometheus` keeps working.

**Fix:** confirm whether policy expects `lab` or `production`, standardize label values, or update the `keep` rule carefully. Never alter relabeling just to force a target to appear if it belongs to a disallowed environment.

### 10.8. Scenario 3 — Target Active Yet DOWN

Change the discovery file to:

```json
[
  {
    "targets": ["missing-exporter:9100"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "core"
    }
  }
]
```

This target passes `keep env=lab` and becomes active, yet `missing-exporter` **is not defined in the Compose lab**. After the failed scrape, expect:

```promql
up{job="inventory-demo"} == 0
```

The target appears in `activeTargets` with `lastError` describing a DNS or connection error. If your machine's DNS happens to resolve that name, exact error details may differ; the key is that the target was **kept for scraping** yet the endpoint **failed to serve expected metrics**.

**Fix:** fix the address/port/exporter or network policy—not retention or TSDB settings. Do not conflate this case with a relabel-dropped target.

### 10.9. Scenario 4 — Target Vanishes at the Discovery Source

Change the file to:

```json
[]
```

This is an **empty** list of target groups, valid per file SD schema yet containing zero targets. After syncing, the `inventory-demo` target disappears from `activeTargets`; nor does it appear in `droppedTargets` because **the SD source no longer supplies it**.

```promql
up{job="inventory-demo"}
```

Expected: empty vector (after proper staleness handling), not an `up=0` series. An alert `up{job="inventory-demo"} == 0` **is insufficient** to detect an empty inventory.

**Fix:** inspect the file SD publisher, write permissions, inventory revisions, file/filter contents, and expected target counts; restore a valid snapshot if target removal was unintended.

### 10.10. Restoring the Lab

Reset `targets/demo.json` back to its initial contents with `prometheus:9090` and `env="lab"`, verify `up=1`, then stop:

```bash
docker compose down
```

This command does not delete the named volume unless `--volumes` is added. Do not delete volumes/TSDB in environments holding important data just to clean up a lab.

## 11. Why Can Label Changes Look Like a "Missing Target" Incident?

On a dashboard, a selector matches **label names and values**. Suppose before a deploy:

```text
up{job="checkout",service="checkout",env="production",instance="10.0.0.1:8080"} 1
```

After a controller changes a value:

```text
up{job="checkout",service="checkout",env="prod",instance="10.0.0.1:8080"} 1
```

Prometheus still has the active target and scrapes it, yet the query:

```promql
up{job="checkout",env="production"}
```

no longer matches the new series. This is a **label/query contract mismatch**, not necessarily a discovery failure. Compare raw `up{job="checkout"}`, post-relabeling labels, and Grafana dashboard variables.

Similarly, renaming `job_name` from `checkout` to `checkout-v2` breaks all legacy selectors using `job="checkout"`. Do not rush to add `or vector(0)` to "pretty up" panels: an empty vector from lost telemetry is fundamentally different from a numeric value of 0.

### Churn When IPs or Pod UIDs Change

After each rollout, `instance` can change from an old IP/port to a new IP/port. TSDB history for the old instance remains until retention; instant queries focus on the new instance. That can be **normal behavior** if service-level aggregations stay smooth and expected replicas are met.

Treat churn as an incident only when it exceeds budgets, breaks queries/alerts, or points to deployment instability. Distinguish **valid replica replacement** from **double-scraping both old and new replicas longer than expected**.

## 12. Designing Duplicate Checks Without False Alarms

### Within One Job, Detecting Multiple `up` Series Sharing `job`/`instance`

```promql
count by (job, instance) (
  up{job="inventory-demo"}
) > 1
```

Useful when the label contract mandates **at most one target per `job`/`instance` pair**. It catches multiple `up` series differentiated by another label such as `team`, `env`, or `cluster`. However, if `instance` is intentionally non-unique by design, this rule can false-fire and needs additional grouping dimensions.

### Across Multiple Jobs, Checking the Same `instance`

```promql
count by (instance) (
  up{job=~"checkout-main|checkout-shadow"}
) > 1
```

This is solely an **investigation signal**: two jobs can be valid if they measure different endpoints or serve different purposes. `instance` can also be relabeled or fail to fully reflect `scrapeUrl`, so inspect the Targets API and job configs before removing anything.

### Do Not Turn Aggregations into a "Duplicate Workaround"

Suppose an endpoint is scraped twice:

```promql
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
```

If two series differ by a label yet carry the same underlying counter, `sum` **double-counts**. Swapping in `max` or `avg` is not a general fix: it gives wrong results when instances genuinely differ, Counters reset, or traffic is skewed. The right fix is **eliminating duplicate targets at the source or establishing a canonical scrape stream**, then verifying dashboards, recording/alerting rules, and remote storage.

With multiple HA Prometheus replicas, deduplication belongs at the appropriate centralized query/storage tier. Never delete production targets solely based on `count by(instance)>1` without checking Prometheus replica identity.

## 13. Alerting: DOWN, Missing Expected Targets, and Duplicates

Three distinct alert groups require different inputs.

### 13.1. Target Active Yet Scrape DOWN

```yaml
groups:
  - name: discovery-diagnostics
    interval: 30s
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape checkout target"
          description: "Inspect target lastError, scrape address, and network."
```

This rule applies only while an active target's `up` series exists. If all targets vanish from discovery, it may **not fire**.

### 13.2. Target Count Below Expected Threshold

For a lab requiring **at least one** active target, for instance:

```yaml
groups:
  - name: inventory-presence-lab
    interval: 30s
    rules:
      - alert: InventoryDemoNoActiveTarget
        expr: |
          (count(up{job="inventory-demo"}) or vector(0)) < 1
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "No active targets left for inventory-demo"
```

`or vector(0)` is used **intentionally inside target counting** to represent 0 when no `up` exists in the job. This is not a reason to pad zeros onto traffic/latency or error ratios. Under autoscaling, static thresholds easily false-fire; use desired replicas/expected targets from a source of truth or a meaningful business minimum.

### 13.3. Comparing Expected Targets to Active Targets by Label

Suppose a **separate** inventory system exposes a Gauge:

```text
expected_scrape_target{job="checkout",instance="checkout-a:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-b:9100"} 1
```

This metric **is not built into Prometheus**; a reliable controller/exporter must emit it while maintaining canonical labels and access control. With current expected data, you can find expected targets missing `up`:

```promql
(expected_scrape_target{job="checkout"} == 1)
unless on (job, instance)
up{job="checkout"}
```

`unless` performs set exclusion on matching labels; it does not distinguish undiscovered targets from dropped targets. If `up=0`, the series is still present on the right-hand side, so that target does **not** appear in the `unless` result; DOWN states are handled by the `up==0` alert.

**Critical condition:** `job` and `instance` labels from inventory and Prometheus must align after relabeling. If Prometheus rewrites `instance` to an alias while inventory uses IPs, the comparison will misfire. In autoscaling environments, expected targets must track Pod/endpoint lifecycles and account for convergence latency.

### 13.4. Scoped Duplicate Alert

```yaml
groups:
  - name: duplicate-target-lab
    rules:
      - alert: InventoryDemoDuplicateInstance
        expr: |
          count by (job, instance) (
            up{job="inventory-demo"}
          ) > 1
        for: 2m
        labels:
          severity: info
        annotations:
          summary: "Multiple up series for the same job/instance"
          description: "Check team/env and scrapeUrl before acting."
```

This is a **lab template**: one `job/instance` pair must not have multiple `up` series. In production, review your label contract and HA/canary cases before enabling this alert to avoid false alarms.

## 14. Controlling Cardinality and TSDB Cost When Targets Are Duplicated

Suppose an exporter exposes roughly **1,200 time series**. If 50 targets are scraped once:

```text
50 targets × 1,200 series/target = roughly 60,000 series
```

If file SD and a secondary job scrape those same 50 endpoints under another `job` label:

```text
2 × 50 targets × 1,200 series/target
= roughly 120,000 series
```

This is a hypothetical estimate. Real TSDB impact also depends on exported metrics, labels, classic histogram buckets, active states, and metric relabeling. Duplicates do not only double storage: they can multiply **requests to exporters, ingested samples, WAL, memory, `remote_write` costs, and series scanned by Grafana**.

If duplicate targets appear only within the same scrape pool with **identical final labels**, do not automatically apply the 2× multiplier above; verify whether the target manager actually scrapes twice or deduplicates them.

### Observation Queries

```promql
# Total head series across the entire Prometheus server.
prometheus_tsdb_head_series
```

```promql
# Scraped samples per target in the job.
scrape_samples_scraped{job="inventory-demo"}
```

```promql
# Scrape duration per target.
scrape_duration_seconds{job="inventory-demo"}
```

```promql
# How many series of one metric are present after ingestion?
count(prometheus_http_requests_total{job="inventory-demo"})
```

`prometheus_tsdb_head_series` is a server-wide total, not a direct measure of duplicates in one job. To trace the source, compare `activeTargets`, series counts by metric/instance/job, and pre/post-deploy metrics. Also monitor **churn** when `instance` or metadata labels shift continuously, not just point-in-time series counts.

## 15. Infrastructure Change Workflow and Pre/Post-Rollout Verification

A safe infrastructure change needs quantitative criteria rather than merely "deploy succeeded."

### Before Deployment

1. Record **expected target inventory**: service, namespace, environment, replica/endpoint counts, and owner.
2. Snapshot **`activeTargets`** and **`droppedTargets`**, checking pre/post-relabeling labels.
3. Record `count(up)`, `sum(up)`, `scrape_samples_scraped`, sample business metrics, and series counts.
4. Audit all config sources targeting the workload: `static_configs`, `file_sd_configs`, cloud/Kubernetes/DNS SD, and overlapping jobs.
5. Review diffs to `job_name`, `relabel_configs`, `metric_relabel_configs`, ports/paths, and `env`/`service`/`instance` labels.
6. Run `promtool check config` and check rules whenever **main configuration changes**; test selector/alert logic in staging.
7. Prepare a rollback plan that neither wipes TSDB history nor breaks running configuration.

### During Rollout or Autoscale

1. Watch new targets enter discovery and old targets leave discovery within reasonable latency.
2. Verify `up=1` for active targets **once exporters are ready**; distinguish readiness issues from selector mistakes.
3. Count duplicated `job/instance` pairs and inspect `scrapeUrl`; note overlapping Pods during rolling deployments can be temporarily valid.
4. Check final labels on raw series as well. A renamed `job` or `env` can blank out old dashboards.
5. Monitor exporter/Prometheus load, scrape duration, cardinality, and business error rates.

### After Rollout

1. Compare **expected targets** and **active targets** per service/env/cluster rather than against the global total.
2. Confirm no legacy targets continue being scraped unintentionally past the grace period.
3. Confirm no duplicate scrape URLs exist outside designed HA/canary architectures.
4. Confirm recording/alerting rules and Grafana receive expected series; verify label filters remain compatible.
5. Mark complete only when both service-level queries and per-instance drill-downs work accurately.

## 16. Symptom-Based Troubleshooting Runbook

| Symptom | Primary suspect | Evidence | Action |
| --- | --- | --- | --- |
| Target missing from both active and dropped | SD source not returning it, glob mismatch, not synced | Compare inventory, file/CRD/DNS, and SD state | Fix source/permissions/selector, check convergence |
| Target in dropped | `keep/drop` or regex/relabel mismatch | `discoveredLabels` vs `relabel_configs` | Fix rule/label per policy, re-test |
| Target active, `up=0` | DNS/network/TLS/exporter/timeout | `lastError`, `scrapeUrl`, logs | Fix connectivity or endpoint |
| Target active, `up=1` yet missing metrics | Metric renamed, child uninitialized, metric relabel drop | `/metrics` exposition vs PromQL | Fix instrumentation/metric relabeling |
| `count by(job,instance)(up) > 1` | Same job/instance with differing extra labels | Raw `up`, `team`/`env`, and `scrapeUrl` | Remove duplicate record, standardize labels |
| Two jobs sharing the same scrape URL | Redundant scraping | `scrapePool` and `scrapeUrl` in API | Pick canonical job or keep intentionally |
| Two distinct targets sharing the same `instance` | Relabeling forces `instance` to one value | Final `labels`, source `__address__` | Restore distinct target identifiers |
| New Pod not scraped after rollout | Service selector, endpoint readiness, `ServiceMonitor`/`PodMonitor`, RBAC | Kubernetes resources, discovered labels | Fix selector/port/RBAC or monitor |
| Target "vanished" in Grafana yet `up=1` | Dashboard filter still uses old label | Compare raw `up` with Grafana query | Update label/query contract |
| `up==0` alert silent when inventory empties | No `up` series left to equal 0 | `count(up)` and expected inventory | Add presence alert based on expected targets |
| TSDB head grows sharply after deploy | Duplicate jobs, label churn, added targets | `activeTargets`, series/target, head metric | Audit duplicates and cardinality |
| File SD has new target yet not active | File not loaded, parse error, relabel drop | Logs, mount, watcher, API | Validate and publish atomically, check dropped |

### Step-by-Step Order During an Incident

**Step 1 — Scope the issue:** one job, one cluster, one service, or all of Prometheus? Do other Prometheus replicas still see the target?

**Step 2 — Compare inventory:** should the target exist, or did an autoscaler legitimately delete it? Pull expected targets from an authoritative source.

**Step 3 — Check discovery:** query `/api/v1/targets?state=any`, comparing `discoveredLabels` and `labels`. If missing from both active and dropped, go back to the SD source.

**Step 4 — Check relabeling:** trace `keep/drop/replace` order, `__address__`, and `job/instance/service/env` labels. Check for unintended drops or identity collisions.

**Step 5 — Check scraping:** for active targets, inspect `up`, `health`, `lastError`, `scrapeUrl`, and connectivity from Prometheus's environment.

**Step 6 — Check ingestion and queries:** `up=1` yet metrics missing? Compare `/metrics`, `metric_relabel_configs`, raw PromQL, recording rules, and Grafana.

**Step 7 — Check volume:** for duplicate targets, tally repeated scrape endpoints, samples, head series, network, and remote write. Never fix by increasing retention or RAM before understanding the duplication source.

**Step 8 — Recover and prevent:** fix the source of truth, validate, and roll out cleanly; add label contracts, expected-target alerts, CI checks, and discovery monitoring dashboards.

## 17. Applied Exercises and Suggested Answers

### Exercise 1 — Distinguishing Kinds of Target Loss

A Pod exists in Kubernetes yet is absent from `activeTargets`, while `droppedTargets` has an entry with `env="staging"`. Relabeling keeps only `env="prod"`. State the cause and fix.

**Answer:** discovery returned the Pod, yet target relabeling dropped it because `env` did not match. Check policy: if the Pod truly is staging, **do not** modify the prod filter to scrape it. If it is prod with a wrong label, normalize metadata/inventory or map before `keep`. Do not try to fix it via `metric_relabel_configs`, as the target was never scraped.

### Exercise 2 — Why Didn't `up=0` Fire When a Target Was Deleted?

File SD previously listed `api-2:9100`, yet the new version lists only `api-1:9100`. Alert `up{job="api"} == 0` did not fire.

**Answer:** `api-2` is no longer an active target, so it gets no new `up=0` series. You need an alert comparing active targets against expected inventory or expected replica counts. Historical data may exist yet does not represent a current target.

### Exercise 3 — Duplicate Counting After Changing the `team` Label

A job has two series:

```text
up{job="api",instance="api:9100",team="core"} 1
up{job="api",instance="api:9100",team="shadow"} 1
```

Question: what does `count by(job,instance)(up{job="api"})` return, and what should you do?

**Answer:** one element tagged `job="api",instance="api:9100"` with value **2**. Inspect `scrapeUrl` and post-relabeling labels to confirm whether the same exporter is being scraped twice. If unintentional, fix inventory/label mapping rather than arbitrarily using `sum` or `max` on business metrics.

### Exercise 4 — Using `scrapeUrl` to Find a Bug

Two targets have distinct `instance` labels, yet both show `scrapeUrl` as `http://localhost:9100/metrics` after a `replacement: localhost:9100` rule.

**Answer:** the rule overwrote `__address__` across multiple targets. `localhost` is the Prometheus process/container loopback, not two separate exporters. Fix relabeling to preserve intended scrape addresses; verify `scrapeUrl` and `up` afterward.

### Exercise 5 — "No data" After Renaming `job_name`

After a deploy, `up{job="checkout"}` is empty while `up{job="checkout-v2"}` equals 1. What error is this?

**Answer:** the selector uses the old job name; targets were not necessarily lost. Changing `job_name` alters the label contract and series identity. Audit dashboards/rules, consider compatibility/migration, and never pad zeros to hide the gap.

### Exercise 6 — Calculating Duplicate Impact

A job has 30 targets, roughly 2,000 series each. After adding a second job scraping those exact exporters under another job label, estimate series count assuming no metric filtering and both jobs active.

```text
Before: 30 × 2,000 = 60,000 series
After:  2 × 30 × 2,000 = 120,000 series
Increase: roughly 60,000 series
```

**Explanation:** this is an estimate depending on metric sets, label cardinality, and actual scraping/ingestion. Besides memory/disk, check exporter load, scrape CPU, WAL, network, and queries summing across both jobs. If using Prometheus HA, replica deduplication belongs in the proper architectural tier.

### Exercise 7 — Designing Alerts for Autoscaling

The `checkout` service scales between 3 and 15 replicas under load. Should `count(up{job="checkout"}) < 15` always fire whenever fewer than 15 exist?

**Answer:** no. That threshold produces false alerts whenever the autoscaler legitimately scales down. Use desired replica/endpoint counts or expected targets from a control plane, include a grace period for rolling updates, and keep a separate `up==0` alert for active targets failing scrapes.

### Exercise 8 — Investigation Order

Someone suggests increasing `--storage.tsdb.retention.time` because some metrics disappeared after a rollout. Propose an alternative path.

**Answer:** check expected inventory → SD source → active/dropped targets → relabeling → `up`/`lastError` → exporter `/metrics` → metric relabeling → PromQL/Grafana. Retention controls **how long history is kept**, and will never bring back a dropped target.

## 18. Completion Checklist and Key Principles

Before closing a duplicate/missing-target incident after infrastructure changes, confirm:

- [ ] An **expected** target list exists from a source of truth, not inferred solely from `up`.
- [ ] Clearly distinguished **undiscovered**, **dropped**, **active DOWN**, and **active UP yet missing metrics**.
- [ ] Compared `discoveredLabels`, `labels`, and `scrapeUrl` for affected targets.
- [ ] `keep/drop` conditions are in the right order, and `env/service/namespace` value vocabularies align.
- [ ] No rule unintentionally overwrites `__address__` or `instance` causing duplicate endpoints or identity collisions.
- [ ] Checked for duplicates both within the same job **and** across multiple jobs/Prometheus replicas where relevant.
- [ ] No aggregator unintentionally sums two copies of the same event.
- [ ] For file SD, files are valid, path/glob/mount match, updates are atomic, and post-publish convergence is verified.
- [ ] For Kubernetes, selectors/ports/readiness/RBAC/monitor CRDs have been audited.
- [ ] `up`, business metrics, recording/alerting rules, and dashboards all emit accurate signals.
- [ ] Alerts for target DOWN **and** alerts for missing expected targets are designed independently.
- [ ] Impacts on series count, scrape load, WAL, remote storage, and Grafana stay within budget.
- [ ] Documented root cause, deployment diff, corrective action, rollback criteria, and regression tests.

**Key takeaway:** discovery incidents must be diagnosed along **target source → relabeling → scrape URL → TSDB data → queries**. A nonexistent target differs from `up=0`; scraping one endpoint multiple times differs from multiple valid replicas; and "No data" in Grafana does not prove an application is DOWN. Reconciling expected lists against active/dropped targets and label contracts pinpoints root causes, prevents silent alert gaps, and curbs cardinality costs in Prometheus.
