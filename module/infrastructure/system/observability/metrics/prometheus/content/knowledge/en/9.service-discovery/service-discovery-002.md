# File-Based Discovery and Updating Target Lists Without Editing the Main Configuration

## 1. The Problem: Target Lists Change Faster Than Prometheus Configuration

In the **Service Discovery** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a very common challenge is that the list of hosts, containers, or exporters changes continuously. Prometheus needs to know the `/metrics` endpoints to scrape, yet you do not want to edit `prometheus.yml` and reload the server every time an instance appears or disappears.

**File-based service discovery** (abbreviated as **file SD**) solves this problem: the main configuration only declares where to find discovery files; an independent process can update the target list inside the declared JSON/YAML files. Prometheus watches for changes and synchronizes the target set to scrape.

Imagine the `checkout` service initially has two exporters:

```text
checkout-a.internal:9100
checkout-b.internal:9100
```

After scaling out, `checkout-c.internal:9100` is added. With `static_configs`, you typically have to edit the main config file and reload. With `file_sd_configs`, you can update the target file while leaving the job's scrape configuration untouched. This is an important separation between **collection rules** and **the list of objects to collect from**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish `static_configs` and `file_sd_configs`; understand target groups, labels, and file paths.
2. Create properly formatted JSON or YAML discovery files and reference them using globs.
3. Add, remove, or modify targets without editing `prometheus.yml` and without manually reloading the server.
4. Operate a Docker Compose lab with Prometheus and multiple exporters, observing the target set change live.
5. Design an **atomic** file-generation workflow with validation, access permissions, and rollback.
6. Handle relabeling, cardinality, staleness, alerting/no-data, and common network/path errors.

## 2. Where Does File SD Sit in the Metrics Collection Pipeline?

Prometheus does not scan every port on the network on its own. Before each scrape cycle, it needs a set of **targets** with addresses and labels. Service discovery mechanisms provide that target set. File SD is a relatively simple mechanism, useful when a separate inventory system, script, or controller is responsible for writing the target list.

```mermaid
flowchart LR
    I["Inventory / automation / operator"] -->|"Write JSON or YAML"| F["Target files<br/>file_sd/checkout*.json"]
    C["prometheus.yml<br/>job + file_sd_configs"] --> SD["Discovery"]
    F --> SD
    SD --> R["Target relabeling"]
    R --> S["HTTP scrape /metrics"]
    S --> M["Metric relabeling"]
    M --> T["Prometheus TSDB"]
    T --> Q["PromQL / recording & alerting rules"]
    Q --> G["Grafana / Alertmanager"]
```

Separating two types of information:

| Part | Where is it managed? | Common changes |
| --- | --- | --- |
| `scrape_interval`, `scrape_timeout`, `metrics_path`, auth/TLS, relabeling | Job in `prometheus.yml` | Changes collection rules; usually requires a **config reload** |
| Target `host:port` addresses | Discovery files | Add/remove/replace endpoints; file SD updates **without reloading main config** |
| Labels attached to targets (`env`, `service`, `team`) | `labels` in target group, then optionally via relabeling | Updates target context; changing labels creates new series identities |
| Metric names and labels emitted by exporters | `/metrics` HTTP response | Instrumentation changes; not a function of file SD |
| Time-series data | TSDB on Prometheus | Written via successful scrapes, not stored in discovery files |

File SD does **not** emit metrics itself, install exporters, or guarantee that a hostname is reachable. It only determines the **intended targets** for Prometheus to attempt scraping.

### Quick Comparison with Static Configuration

```yaml
# Static approach: adding a target requires editing prometheus.yml.
scrape_configs:
  - job_name: checkout-static
    static_configs:
      - targets:
          - checkout-a.internal:9100
          - checkout-b.internal:9100
```

```yaml
# File SD separation: only declare the rule for reading files.
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
        refresh_interval: 30s
```

These two snippets are **two illustrative alternatives**; do not combine them in the same file if you do not want to scrape the same endpoint twice. Key takeaway: once the `checkout-file-sd` job is loaded, updating the contents of files matching the glob does not require modifying this job.

## 3. Data Structure of a File SD File

File SD supports **JSON** and **YAML** containing a **list of target groups**. Each group contains:

- `targets`: list of target addresses, typically in `host:port` form.
- `labels`: shared labels attached to every target belonging to that group.

### 3.1. JSON Example

File `file_sd/checkout-prod.json`:

```json
[
  {
    "targets": [
      "checkout-a.internal:9100",
      "checkout-b.internal:9100"
    ],
    "labels": {
      "service": "checkout",
      "env": "prod",
      "team": "payments"
    }
  },
  {
    "targets": [
      "checkout-worker.internal:9200"
    ],
    "labels": {
      "service": "checkout-worker",
      "env": "prod",
      "team": "payments"
    }
  }
]
```

This is an **array**, not a single object. The first two targets share target labels `service="checkout"`, `env="prod"`, and `team="payments"`; the third target belongs to a different group and therefore has `service="checkout-worker"`.

### 3.2. Equivalent Content in YAML

File `file_sd/checkout-staging.yml`:

```yaml
- targets:
    - checkout-staging-a.internal:9100
    - checkout-staging-b.internal:9100
  labels:
    service: checkout
    env: staging
    team: payments

- targets:
    - checkout-batch-staging.internal:9200
  labels:
    service: checkout-worker
    env: staging
    team: payments
```

When using YAML files, explicitly using **string** values for labels is good practice. For values that a YAML parser might interpret as numbers or booleans, use quotes (e.g., `"01"`, `"true"`) rather than relying on type inference. Targets must have parseable addresses, and the exporter must serve an HTTP endpoint matching the job's `metrics_path` and `scheme`.

### 3.3. What Is a "Group"?

A group does not create "one scrape for the entire group." Prometheus still scrapes **each target individually**. Groups simply help you avoid repeating common labels:

```text
Group:
  targets = [A:9100, B:9100]
  labels  = {env="prod", service="checkout"}

After discovery:
  target A:9100 + env="prod" + service="checkout"
  target B:9100 + env="prod" + service="checkout"
```

Final labels also include `job`/`instance` produced by scraping/target relabeling. **Do not assign the same fixed `instance` label to all targets** if doing so causes multiple targets to end up with identical final label sets; you will lose source distinction or create unwanted collisions.

## 4. Configuring `file_sd_configs` and Glob Scope

Example job in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout-file-sd
    metrics_path: /metrics
    scheme: http
    scrape_interval: 10s
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
          - /etc/prometheus/file_sd/checkout-*.yml
        refresh_interval: 30s
```

**Explanation:**

1. `job_name` is the job name used in the `job` label and PromQL filters.
2. `files` is a list of file paths/patterns, interpreted **within the filesystem of the Prometheus process**. If running in Docker, that is the filesystem **inside the container**, not paths on your laptop.
3. `refresh_interval` is the periodic refresh interval. File SD also watches for file/filesystem changes to update; do not promise exact millisecond-level detection times.
4. `metrics_path: /metrics` and `scheme: http` apply to this job's targets unless relabeling intentionally changes the corresponding internal labels.
5. A file that does not match the declared name/extension pattern will not be picked up by this mechanism.

**Glob recommendation:** use simple patterns, such as `/etc/prometheus/file_sd/checkout-*.json`. Do not assume `**` syntax recursively traverses directories like some shells or glob libraries. Files should live in a clearly designated directory, and changing file names/patterns in `prometheus.yml` is a **main configuration change** requiring validation/reload.

During discovery, Prometheus manages file changes via filesystem watching and periodic refreshes. How files are written, volume mounts, filesystem behavior, and the Prometheus version can affect detection latency; therefore, always **verify the applied target set** rather than concluding solely from the host file having been edited.

### When Must the Main Configuration Still Be Reloaded?

| Change | Usually requires reloading `prometheus.yml`? | Reason |
| --- | --- | --- |
| Adding a target inside a file already matching the glob | **No** | File SD syncs automatically |
| Removing a target from a target group | **No** | File SD syncs automatically |
| Changing the `env` label in a file SD file | **No**, but impacts series | Changing target labels changes series identity |
| Adding a new file whose name matches the configured glob | **No** | Discovery updates when the file appears |
| Adding a new glob/discovery path to `file_sd_configs` | **Yes** | Changes job configuration |
| Changing `scrape_interval`/`metrics_path`/`relabel_configs` | **Yes** | Changes scrape behavior or target processing |
| Changing storage/port command-line flags | Config reload is not enough | Usually requires process restart/recreation |

If a file is malformed, do not assume Prometheus applied part of the new content. Check logs and discovery status; fix the file before evaluating results.

## 5. End-to-End Lab: Prometheus + Two Exporters in Docker Compose

This lab runs a Prometheus instance and **two minimal HTTP exporters** on the same Docker network. Initially, the file SD declares only exporter A, and then B is added by replacing the file; `prometheus.yml` is not edited, and Prometheus is neither restarted nor reloaded when updating the list.

The exporters use the Python standard library to expose a valid Gauge. They are only for demonstrating discovery; in production, you will use real exporters/instrumentation, service authentication, and policy-compliant network configuration.

### 5.1. Preparing the Directory Structure

On a Linux/macOS host or a shell supporting POSIX commands:

```bash
mkdir -p prometheus-file-sd-lab/config
mkdir -p prometheus-file-sd-lab/targets
mkdir -p prometheus-file-sd-lab/exporter
cd prometheus-file-sd-lab
```

Resulting layout after creating files:

```text
prometheus-file-sd-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── targets/
│   └── demo.json
└── exporter/
    └── exporter.py
```

On Docker Desktop/Windows, you can create the equivalent directories via File Explorer or PowerShell. `mkdir -p` and redirection syntax vary across environments; what matters is placing files in the proper Compose structure.

### 5.2. Writing a Simple HTTP Exporter

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

started = monotonic()


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        uptime = monotonic() - started
        body = (
            "# HELP demo_uptime_seconds Time since demo exporter started.\\n"
            "# TYPE demo_uptime_seconds gauge\\n"
            f"demo_uptime_seconds {uptime:.3f}\\n"
        ).replace("\\n", "\n").encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

`demo_uptime_seconds` is a Gauge tracking the exporter's uptime. Two different targets with the same metric name create distinct series thanks to the `instance` target label. This is **not a built-in Prometheus metric**, but a custom metric created for the lab.

### 5.3. Writing the Main Configuration Once

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-file-sd
    scrape_interval: 5s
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

The configuration **keeps only targets with the label `env="lab"`** during target relabeling. This is an intentional condition in the lab: if a target has another label or lacks the `env` label, it will be dropped before scraping. Do not copy this filter into a real environment without defining the valid target scope.

Notably, `file_sd_configs` only reads `/etc/prometheus/file_sd/*.json`. After startup, we will **not modify this file again** while adding exporter B.

### 5.4. Initializing the Discovery File with Only Exporter A

Create `targets/demo.json`:

```json
[
  {
    "targets": ["demo-a:8000"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

Target `demo-a:8000` uses the service name resolved by Docker Compose DNS within the project network, **without** needing to publish exporter ports to the host. Both exporters are started, but only A is in the target set initially discovered by Prometheus.

### 5.5. Declaring Docker Compose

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
    depends_on:
      - demo-a
      - demo-b

  demo-a:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

volumes:
  prometheus-data:
```

The tags above are **versioned examples** to make the lab reproducible; before real deployment, verify tag availability, security patches, and consider digest pinning. Do not treat an illustrative tag as the latest Prometheus/Python version.

In Compose:

- `./config/prometheus.yml` is mounted **read-only**, because updating targets does not require writing to config.
- `./targets` is mounted **read-only into the container**; the host or automation can still update files depending on host permissions. Keeping it read-only intentionally limits the Prometheus process from modifying the inventory itself.
- The named volume `prometheus-data` is used for the TSDB, decoupled from container lifecycle.
- Prometheus's web port is published to `127.0.0.1` on the host to avoid accidentally exposing the API to the Internet during the lab.
- `depends_on` only orders container startup; it **does not guarantee the exporter is ready**. Prometheus will try scraping and show `up=0` if the exporter is not ready yet at that moment.

## 6. Running the Lab and Proving Target A Is Discovered

In the lab directory:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Then open `http://127.0.0.1:9090` from the host. On **Status → Targets**, jobs `prometheus` and `demo-file-sd` should appear. After a few discovery/scrape cycles, job `demo-file-sd` initially has only one target, `demo-a:8000`.

Run each PromQL expression **individually**:

```promql
up{job="demo-file-sd"}
```

```promql
demo_uptime_seconds{job="demo-file-sd"}
```

```promql
count(up{job="demo-file-sd"})
```

Expected after exporter A is ready:

| Observation | Expected result | Interpretation |
| --- | --- | --- |
| `up{job="demo-file-sd"}` | One series with `instance="demo-a:8000"`, value 1 | Target scraped successfully |
| `demo_uptime_seconds{job="demo-file-sd"}` | One series carrying `service="demo"`, `env="lab"` | Metrics ingested |
| `count(up{job="demo-file-sd"})` | 1 | One `up` target present at query time |
| `up{job="prometheus"}` | 1 | Self-scraping works independently |

If the target does not appear, check `targets/demo.json` and Prometheus logs; if the target appears with `up=0`, check DNS/port or the exporter process. `up=0` is **a different result** from having no `up` series at all for the job.

You can inspect the runtime JSON via API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

The API output typically distinguishes **discovered** labels from **post-relabeling** labels. Do not judge success solely because the file contains the target; verify final labels and scrape health.

## 7. Adding Exporter B Without Editing `prometheus.yml`

This is the key step. **Leave** `config/prometheus.yml` and `compose.yaml` **unchanged**; only replace the contents of `targets/demo.json` with:

```json
[
  {
    "targets": [
      "demo-a:8000",
      "demo-b:8000"
    ],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

After saving the file, Prometheus uses file SD to update the target set. Do not run `docker compose restart prometheus`, send `SIGHUP`, or call `/-/reload` for this list change. **Editing with an editor is convenient for quick testing; for automated file writing, use atomic writes as shown in Section 9.**

Wait for file SD synchronization and one scrape, then run:

```promql
up{job="demo-file-sd"}
```

```promql
count(up{job="demo-file-sd"})
```

```promql
demo_uptime_seconds{job="demo-file-sd"}
```

Expected: two `up` series and two `demo_uptime_seconds` series, each with a different `instance`. `count(up{job="demo-file-sd"})` is expected to be **2** once both targets are synced; each target's `up` value is 1 when scraping succeeds.

### What Actually Changed?

```text
Before:
  prometheus.yml --> file_sd/*.json --> demo-a:8000

After:
  prometheus.yml --> file_sd/*.json --> demo-a:8000
                               \-----> demo-b:8000
```

`prometheus.yml` remains untouched. Prometheus only swaps the **discovered target set**, without restarting the server, losing the TSDB, or recreating rules. A new target usually starts producing samples after the first scrapes, though `rate(...[5m])` queries may need additional data before returning results.

### Testing Removal of Target A

To understand the reverse direction, change the file to:

```json
[
  {
    "targets": ["demo-b:8000"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

After synchronization, only B remains as a current target. Historical data for A is not immediately deleted from the TSDB; however, A is no longer scraped, so A's series can become **stale** and disappear from instant queries. This behaves differently from A still being in discovery while its endpoint fails (`up=0`).

## 8. File Updates Do Not Always Take Effect Immediately

File SD is not a message queue guaranteeing updates within a fixed latency. Distinguish between:

1. **When the file is written on the host**.
2. **When the change appears in the Prometheus process's filesystem**.
3. **When the watcher/refresh mechanism reads and parses the new version**.
4. **When targets are created/removed after relabeling**.
5. **When a scrape succeeds and new samples appear in the TSDB**.

With `refresh_interval: 15s`, you have a periodic refresh cycle, while a file watcher may receive events faster. However, actual latency also depends on OS, bind mounts, network filesystems, batch updaters, load pressure, and scrape schedule. **Do not promise "edit the file and metrics appear in exactly 15 seconds" in an operations runbook.**

If strict update timing is required, measure actual convergence latency, periodically inspect the Targets API, and design an appropriate SLA; do not infer from a single configuration parameter.

### Impact of Invalid/Partial Writes

An automation script writing directly to a JSON file as follows is risky:

```text
Open demo.json in truncate mode
 -> file is temporarily empty
 -> write partial JSON content
 -> complete
```

If Prometheus reads the file while it is empty or contains incomplete JSON, parsing can fail and cause a discovery discrepancy window. A better approach is to **create a valid temporary file, validate it, and then replace the destination file using an atomic rename/replace operation** on the same filesystem, combined with a rollback mechanism.

## 9. Writing Target Files Atomically with Validation

When target lists are generated from a CMDB, inventory, or orchestration system, avoid having every workflow write directly to the file Prometheus is reading. A good publisher follows these steps:

1. Collect the target list from a defined source of truth.
2. Normalize addresses and labels, constraining allowed values.
3. Deduplicate entries with duplicate addresses/label sets according to policy.
4. Generate complete JSON/YAML into a temporary file **that does not match the discovery glob**.
5. Validate syntax, schema, target count, and before/after diff.
6. Flush to disk as supported by the filesystem, then **atomically replace** the destination file.
7. Verify Prometheus applied the new list and provide rollback on anomalies.

### Example Python Publisher Using the Standard Library

Create `publish_targets.py` in the lab directory. The script illustrates updating the list to **two targets**; you do not need to run it to understand the principle, though you can use it instead of manual editing in Section 7.

```python
import json
import os
import tempfile
from pathlib import Path

destination = Path("targets/demo.json")

# Simulated data after fetching from a trusted inventory.
groups = [
    {
        "targets": ["demo-a:8000", "demo-b:8000"],
        "labels": {
            "service": "demo",
            "env": "lab",
            "team": "platform",
        },
    }
]

# Basic validation before writing.
if not isinstance(groups, list):
    raise ValueError("Discovery document must be a list")

for group in groups:
    targets = group.get("targets")
    labels = group.get("labels", {})
    if not isinstance(targets, list) or not targets:
        raise ValueError("Every lab group must contain targets")
    if not isinstance(labels, dict) or labels.get("env") != "lab":
        raise ValueError("Unexpected discovery labels")
    if len(targets) != len(set(targets)):
        raise ValueError("Duplicate targets within group")
    for target in targets:
        if not isinstance(target, str) or not target.endswith(":8000"):
            raise ValueError(f"Unexpected lab target: {target!r}")

destination.parent.mkdir(parents=True, exist_ok=True)

# Temp file stays in the same directory/filesystem so os.replace can be atomic.
# The .tmp extension does not match *.json in file_sd_configs.
fd, temp_name = tempfile.mkstemp(
    prefix=".demo-",
    suffix=".tmp",
    dir=destination.parent,
)

try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(groups, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

    # Replace destination only after full content has been written.
    os.replace(temp_name, destination)
except BaseException:
    try:
        os.unlink(temp_name)
    except FileNotFoundError:
        pass
    raise

print(f"Published {destination}")
```

This is **lab code, not a production inventory controller**. Checking the `:8000` suffix only fits the two exporters in this lesson. In production, you need an address parser/allowlist, target count limits, label validation, source trust verification, write permissions, concurrency control, and protection against invalid data or unintended endpoints.

`os.replace` normally replaces the destination atomically when source and destination reside on the same supporting filesystem, though visibility and event timing can vary across Docker Desktop, Windows, NFS, and other filesystems. For power-loss durability requirements, directory `fsync` and backup strategies must also be considered; **atomic rename alone does not guarantee all durability conditions**.

### Validating JSON Files Before Publishing

If editing manually, in the lab directory:

```bash
python -m json.tool targets/demo.json
```

This command only checks that the JSON parses. It does **not** check whether endpoints exist, ports are reachable, labels violate a contract, or target counts exceed budgets. Semantic checks must be added to the publisher or CI.

### Concurrent Updates from Multiple Publishers

If two processes write to the same `demo.json`, per-file atomic operations **do not solve coordination races**: a later write can overwrite an earlier one. Use a single owner for the target set or a lock/version/compare-and-swap mechanism at the data source. A publisher should write a new file from a **full snapshot of the inventory**, rather than using an "each script appends a JSON line" strategy.

## 10. Target Labels, Relabeling, and Time-Series Identity

File SD only generates initial targets and labels; next, Prometheus performs **target relabeling**. Internal labels such as `__address__` are used to construct scrape addresses; internal metadata is normally not kept in series after relabeling finishes.

Example:

```yaml
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files: ["/etc/prometheus/file_sd/checkout-*.json"]
    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep
      - source_labels: [team]
        target_label: owner_team
        action: replace
```

Here:

- Only targets with `env="prod"` are kept. This label must exist in the target group.
- `owner_team` is copied from `team`, allowing queries by owner if truly needed.
- Labels `service`, `env`, and `team` from the file can flow into scraped series unless relabeling modifies/drops them.
- If you change `env` or `service` for a target, **the identities of series from that target can change** even when the hostname and exporter stay the same.

Better practice is to pick a clear ownership boundary: automation/CMDB owns `service`/`env`/`team`, while the exporter owns business labels like `route`/`method`/`code`. Avoid defining the same label with different meanings in instrumentation and file SD.

### Very Common Mistake: `keep` Makes Targets "Disappear"

Suppose you have:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

but the discovery file contains `env="production"`. Targets are dropped **before scraping**. This does not produce `up=0` like a failed scrape; the targets are simply absent from the active set. Check discovered labels and dropped targets in the API/UI when your Prometheus version provides that view.

If you want to normalize `production` to `prod`, design a consistent mapping at the source or an explicit relabel rule **before** the `keep` rule, then test it. Do not silently change label vocabularies across environments because Grafana/alerts may rely on the old selector.

### Target Relabeling vs. Metric Relabeling

| Stage | What is processed? | Example |
| --- | --- | --- |
| `relabel_configs` | Target list/target labels **before scraping** | Keep targets with `env="prod"` |
| HTTP scrape | Reads metric samples from `/metrics` | `checkout_requests_total{code="200"} 12` |
| `metric_relabel_configs` | Metric samples/labels **after scraping, before ingestion** | Drop metrics not needed for storage |
| PromQL | Ingested data | `sum by(service)(rate(...[5m]))` |

A `metric_relabel_configs` filter neither prevents Prometheus from connecting to a target nor fixes discovery dropping a target. Conversely, dropping a target in `relabel_configs` prevents scraping it and does not generate `up=0` for the dropped target.

## 11. Avoiding Duplicate Targets and Controlling Cardinality

Each scraped target can generate hundreds or thousands of time series from exporter-exposed metrics. A file SD change increasing targets from 10 to 100 can significantly increase TSDB resource usage even though the main config has not changed.

Rough estimate:

```text
20 targets × 1,500 series/target = roughly 30,000 series
80 targets × 1,500 series/target = roughly 120,000 series
```

This is an **illustrative estimate**. Actual counts also depend on the exporter's metric set, labels, event-triggered samples, histogram buckets, relabeling, and target lifecycle.

### Two Easy Ways to Create Unwanted Data

1. **The same target appears in multiple jobs** with different label sets: Prometheus may scrape the endpoint multiple times, increasing exporter load and generating unnecessary series.
2. **Target names change continuously** while pointing to the same workload (`ip:port` changes per rollout): the `instance` label churns, creating churn and extending the history of many identities in the TSDB.

If multiple files declare the same target, enforce input deduplication policies and inspect final labels. Do not assume Prometheus will automatically sum, merge, or "fix" every duplicate definition. Especially avoid forcing multiple targets to share the same `instance` label when remaining labels cannot distinguish sources.

### Labels in File SD Must Have Controlled Value Domains

Reasonable labels: `env`, `service`, `cluster`, `team`, `region` if these dimensions aid filtering/grouping and have managed vocabularies. Values to avoid: `request_id`, `trace_id`, `user_id`, URLs with dynamic IDs, or free-form error message strings.

File SD is **a metric design layer**, not just an IP list. Every new label can multiply series count; if automation injects per-run dynamic metadata into labels, it can trigger high cardinality and churn affecting WAL, RAM, disk, `remote_write`, and query latency.

### Monitoring Growth After File Updates

```promql
count(up{job="demo-file-sd"})
```

```promql
count by (service, env) (up{job="demo-file-sd"})
```

```promql
scrape_samples_scraped{job="demo-file-sd"}
```

```promql
prometheus_tsdb_head_series
```

These expressions return different things: `count(up)` counts present target series (even `DOWN` targets still have `up=0`); `scrape_samples_scraped` shows the number of samples returned by the exporter; `prometheus_tsdb_head_series` is the head series count for the **entire Prometheus server**, not just a single job. Watch both internal dashboards and the raw target list to trace growth causes.

## 12. When Removing Targets: `up=0`, No-Data, and Staleness Are Three Different Things

### Case A — Target Remains in File but Cannot Be Scraped

```text
targets/demo.json: ["demo-a:8000"]
demo-a container stops or port is unreachable
=> target still exists in discovery
=> after scrape failure, up{instance="demo-a:8000"} = 0
```

An `up == 0` alert can detect this situation if the rule is loaded, evaluated, and Prometheus is still running.

### Case B — Target Is Removed from the Discovery File

```text
targets/demo.json: ["demo-b:8000"]
demo-a is no longer in the target set
=> Prometheus stops scraping demo-a
=> no active up=0 series exists just to announce "it was removed"
=> old series become stale / no longer match current instant queries
```

Do not interpret "no `up=0` seen" as "all targets are healthy." This is especially critical when automation or administrators have permission to **remove targets from inventory**.

### Case C — Target Has Data but Business Metrics Vanish

An exporter can still return HTTP 200 (`up=1`) while not emitting `checkout_requests_total` due to instrumentation changes, metric filtering, or label errors. Separate alerts for **metric presence** or telemetry design checks are needed, not just `up`.

| Phenomenon | `up` | Observability | Response |
| --- | --- | --- | --- |
| Target discovered and scraped successfully | 1 | Metrics present if emitted by exporter | Check metric content and semantics |
| Target discovered but scrape failed | 0 | Target-specific error | Investigate network, exporter, path, timeout |
| Target no longer discovered | Target's `up` series absent from instant query | May not trigger `up==0` alert | Compare against expected inventory/target count |
| Scrape succeeded but metric missing | 1 | Business metric absent | Investigate instrumentation and metric relabeling |

**Note:** when a series disappears in instant queries also depends on staleness/lookback and evaluation schedules. Historical data is not deleted the moment a target is removed from file SD; it remains queryable in the past until retention expires.

## 13. Designing Alerts for Discovery and Scrape Health

For the lab, a rule detecting exporters still discovered but failing scrapes:

```yaml
groups:
  - name: file-sd-lab
    interval: 15s
    rules:
      - alert: DemoTargetDown
        expr: up{job="demo-file-sd"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter discovered but scrape failed"
          description: "Check target, /metrics endpoint, and Docker network."
```

This rule **does not automatically detect all** cases where a target is removed from the file. For the lab, which **expects exactly two targets**, you can also use:

```yaml
groups:
  - name: file-sd-inventory-lab
    interval: 15s
    rules:
      - alert: DemoTooFewDiscoveredTargets
        expr: |
          (count(up{job="demo-file-sd"}) or vector(0)) < 2
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Demo target count is below two"
          description: "Compare file SD, target relabeling, and expected target count."
```

This is a **fixed threshold only for the lab after completing the step to add B**. When first starting the lab with only A declared, this alert will reflect "missing target" against the two-target budget. In production autoscaling, replica counts can legitimately scale up/down; do not hardcode `< 2` unless the source of truth requires at least two.

A better production design typically uses **desired target count** from an inventory/control plane, comparing the discovered target set against expected counts/sets and monitoring complete job disappearance. If per-endpoint reconciliation is needed, an inventory management system can emit an "expected target" metric with controlled labels and compare via appropriate PromQL vector matching.

### Do Not Arbitrarily Mask Missing Data with Zeros

A Grafana panel having no `up` series because a job is no longer in discovery is fundamentally different from a panel having `up=0`. Using `or vector(0)` is useful **in specific expressions designed to count targets**, but should not be added indiscriminately to traffic/availability queries: it can turn lost telemetry into a "normal value."

### Testing Alerts in Practice

After adding rules to `prometheus.yml` via `rule_files`, validate and reload using the proper procedure. Editing a file SD target file **does not reload** rule configurations; these are two distinct workflows. Check `/api/v1/rules`, `/alerts`, evaluation failures, and Alertmanager when using production notifications. If Prometheus stops running completely, it cannot evaluate alerts itself; external monitoring is needed.

## 14. Configuration Checking, Discovery Files, and CI Workflows

A file SD publishing pipeline should have two separate sets of checks:

**A. Main configuration changes**: validate `prometheus.yml` and rules, then reload.

**B. Target list changes**: validate JSON/YAML contents, labels, and endpoints, publish the file atomically, then verify target convergence. No config reload is needed if the file already matches the glob.

### Validating the Main Configuration

On a host with `promtool` matching the Prometheus version:

```bash
promtool check config config/prometheus.yml
```

For the Compose lab, run the tool from the image with appropriate mounts:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Note: `promtool check config` validates Prometheus configuration, which does not mean every file SD file will parse cleanly **in the future** or that every endpoint is reachable. Target files generated later by controllers need **separate** validators and monitoring.

### Validating JSON Discovery

```bash
python -m json.tool targets/demo.json
```

Add business validation in CI/publisher:

| Check | Why is it needed? |
| --- | --- |
| Document is a list of target groups | Matches file SD schema |
| Each group has valid `targets` and `labels` | Prevents parse errors/missing labels |
| Host/port within inventory/allowlist | Prevents scraping unintended endpoints |
| Target count within valid budget | Detects sudden empty inventory or cardinality explosions |
| No unwanted duplicate targets | Prevents redundant scrapes/identity collisions |
| `env`, `service`, `team` match vocabulary | Prevents label identity changes and relabel errors |
| Temp file does not match glob | Prevents watcher from reading incomplete files |
| Targets API output converges after publish | Verifies data was loaded, not just written to disk |

### Validation in CI/CD

```mermaid
flowchart LR
    A["Inventory snapshot"] --> B["Generate + validate target groups"]
    B --> C["Check diff, duplicate, limits"]
    C --> D["Write temp file + atomic replace"]
    D --> E["Observe discovery targets / up"]
    E -->|PASS| F["Record revision"]
    E -->|FAIL| G["Rollback target file + investigate"]
```

For multi-Prometheus setups, each replica must receive the same matching version of target files when required to scrape the same inventory. Do not assume changing a file on host A automatically updates host B. Use consistent distribution/config management and monitor update lag between replicas.

## 15. Security When Target Files Are Generated by Automation

File SD grants influence over where Prometheus sends HTTP requests. If an untrusted source can arbitrarily populate `targets`, it could cause Prometheus to attempt connections to internal addresses or unauthorized services. This is why target files must be managed as **high-trust configuration inputs**.

Practical measures:

1. **Restrict write permissions** on the target directory to trusted publishers; Prometheus only needs read access.
2. Validate/allowlist hostnames, ports, schemes, and environments; do not allow arbitrary user-supplied values into `targets`.
3. Do not place tokens, passwords, emails, or personal data in labels. Labels can be exposed via APIs, TSDB, and remote storage systems.
4. When auth/TLS is needed for exporters, manage credentials using approved secret mechanisms; do not embed credentials into `host:port` addresses in file SD.
5. Separate production and staging inventories via namespaces/directories/ACLs and consistent `env` labels, preventing a lab update from altering production targets.
6. Review DNS, network policies, firewalls, and Prometheus container access; do not assume every internal target is safe to scrape.
7. Maintain an audit trail: who or what automation published, when, and how target counts changed.
8. Have a revocation and rollback procedure if a target file is modified unexpectedly.

If a discovery file is generated from Kubernetes, Consul, cloud APIs, or a CMDB, file SD is solely an **adapter** between that managed source and Prometheus. The source system is responsible for inventory and consistency; file SD does not add auth or guarantee ground-truth accuracy.

## 16. Runbook When File SD Does Not Update or Scrapes Lose Data

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| Target added to file but Targets page unchanged | File does not match glob, wrong path/container mount | Compare `file_sd_configs.files`, filename, and Docker mount |
| After editing file, discovery fails | Malformed JSON/YAML, partial editor write, wrong label type | Validate file, check logs, use atomic replace |
| File correct on host but Prometheus does not see it | Host mount differs from container, read permissions, bind mount not updating | Inspect mounts, file state inside Prometheus environment |
| Target name appears but `up=0` | DNS, port, network, exporter not running, wrong path/scheme/TLS | Check `lastError` in Targets API, test connectivity from Prometheus network |
| New target disappears after relabeling | `keep`/`drop` rule or missing/mismatched source label | Compare discovered labels and final labels; inspect dropped targets |
| `up=1` but business metric missing | Exporter not emitting metric, renamed, dropped by metric relabel | Compare `/metrics` response with PromQL and relabel config |
| Target lost without `up==0` alert | Target removed from discovery, no `up` series left | Compare expected inventory, use separate missing-target alert |
| Alert keeps firing after autoscale | Hardcoded expected replica count or label churn | Design dynamic desired target count and stable conditions |
| `count(up)` grows after each update | Duplicates across files/jobs, old targets not yet removed | Check inventory, globs, and job definitions |
| `prometheus_tsdb_head_series` spikes suddenly | Too many targets or dynamic labels | Inspect series/target and newly added labels |
| Target added but `rate` is empty | Counter just started, insufficient samples | Wait for enough scrape samples and check `up`, raw series |
| Edited `prometheus.yml` and file SD behaves unexpectedly | Config not reloaded or reload failed | `promtool check config`, reload metrics, and config status API |
| Editing files over shared network filesystem is delayed | Watcher misses events or refresh is slow | Check refresh, mount propagation, actual convergence time |

### Layered Investigation Process

**Step 1 — Source:** does the inventory contain this target, which snapshot/revision was published, and is the JSON/YAML file valid?

**Step 2 — Path:** does the `files` pattern match the filename, and is the directory mounted/readable inside the **Prometheus container**?

**Step 3 — Discovery:** inspect `/api/v1/targets?state=any` to compare initial labels with final labels. Was the target filtered by `keep/drop`?

**Step 4 — Scrape:** if the target is active, check `up` and scrape errors. `up=0` points to network/exporter/HTTP, not TSDB errors.

**Step 5 — Metrics:** if `up=1` yet metrics are missing, compare exporter `/metrics`, `metric_relabel_configs`, and PromQL selectors.

**Step 6 — Rules/Grafana:** verify recording/alerting rules and dashboards still use matching `job`, `service`, `env` labels.

**Step 7 — Resources:** if targets grow rapidly, monitor series counts, scraped samples, TSDB head, WAL, and scrape duration. Set budgets based on real scale.

### Do Not Try Unrelated Fixes

- Do not increase `--storage.tsdb.retention.time` to fix a `DOWN` target.
- Do not delete WAL or blocks when a target disappears; TSDB history is not why target discovery is missing.
- Do not enable `--web.enable-admin-api` just to "refresh" file SD.
- Do not blindly add `or vector(0)` to panels to hide missing metric errors.
- Do not restart Prometheus every time a discovery file changes if file SD is functioning normally; first check the watcher, refresh, and file format.

## 17. Practice Exercises and Suggested Answers

### Exercise 1 — Choose the Correct Structure

Among the three files below, which structure is valid for file SD?

**A:**

```json
{"targets": ["a:9100", "b:9100"], "labels": {"env": "prod"}}
```

**B:**

```json
[
  {
    "targets": ["a:9100", "b:9100"],
    "labels": {"env": "prod"}
  }
]
```

**C:**

```json
["a:9100", "b:9100"]
```

**Answer:** B. The root must be a list of target groups, each with `targets` and optional labels. A lacks the outer array, and C does not present target groups according to the schema.

### Exercise 2 — Is a Reload Needed?

A job has:

```yaml
file_sd_configs:
  - files: ["/etc/prometheus/file_sd/checkout-*.json"]
    refresh_interval: 30s
```

An operator adds a valid `checkout-d.json` matching the glob to the mounted directory. Does SIGHUP need to be sent?

**Answer:** no, because file SD watches files matching the pattern; the target list updates independently. However, you must verify Prometheus read the file, targets passed relabeling, and scraping succeeded; do not assert an exact fixed detection time in seconds.

### Exercise 3 — Missing Target Without an Alert

After removing `checkout-a:9100` from file SD, `up{instance="checkout-a:9100"}` disappears from instant queries; alert `up == 0` does not fire. Is this a bug?

**Answer:** not necessarily. The target was removed, so it no longer has a current `up` series to compare against 0. To detect **unexpected target loss**, expected targets/replicas must be tracked separately and compared with discovery. Historical series may remain in TSDB until retention expires.

### Exercise 4 — Evaluating a Relabel Filter

Config:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

File SD contains `env="production"`. Why is the target missing?

**Answer:** `keep` retains only values matching `prod`; `production` is dropped **before scraping**. Normalize environment names at the source or in relabeling in the proper order, and verify discovered/final labels and related dashboard selectors.

### Exercise 5 — Designing a Publisher to Avoid Partial Writes

A script does:

```python
with open("targets/demo.json", "w") as f:
    f.write(json_content)
```

Why does this need improvement?

**Hint:** mode `"w"` truncates the file immediately; the watcher can read it while incomplete. Write to a temporary file not matching the glob, validate content, then use `os.replace` on the same filesystem; handle concurrency, permissions, rollback, and verify convergence. Atomic replace does not substitute for syntax and target health checks.

### Exercise 6 — Calculating the TSDB Impact Budget

A job scrapes 40 exporters, each publishing an average of 2,000 series. Automation scales it to 150 exporters without changing the metric set.

```text
Before: 40 × 2,000 = roughly 80,000 series
After:  150 × 2,000 = roughly 300,000 series
Increase: roughly 220,000 series
```

**Question:** besides TSDB disk capacity, what else needs checking?

**Hint:** scrape I/O and HTTP timeouts, network, CPU/memory, label cardinality, WAL, compaction, recording rule evaluation, `remote_write`, Grafana panels, and alert thresholds. This is a simplified estimate; actual series counts depend on labels and whether samples are emitted.

### Exercise 7 — Separating Three Types of Actions

Classify:

1. Adding `demo-c:8000` to `targets/demo.json`.
2. Changing `scrape_interval` from 10s to 5s in `prometheus.yml`.
3. Changing `--storage.tsdb.retention.time` from 15d to 30d in Compose.

**Answer:** (1) file SD update, no main config reload; (2) main configuration edit, validate then reload; (3) command-line flag change, requires recreating/restarting the process according to procedure, not just sending SIGHUP.

### Exercise 8 — Designing Alerts for an Autoscaling Inventory

The operations team wants an alert if a Pod disappears from discovery, yet legitimate Pod counts fluctuate between 3 and 20 under autoscaling. Should `count(up) < 20` be used?

**Answer:** no. A fixed threshold of 20 will produce false alarms whenever the autoscaler legitimately scales down. Obtain **desired/current expected targets** from an authoritative source, compare against discovered targets using appropriate labels, add stabilization time, and handle rolling deployment windows. The `up == 0` alert continues to detect **discovered targets failing scrapes**.

## 18. File SD Operations Checklist and Summary

Before using file SD for an important job:

- [ ] `prometheus.yml` correctly declares `file_sd_configs.files` and `refresh_interval`.
- [ ] Discovery files are valid lists of target groups; target addresses and labels follow the schema.
- [ ] Patterns match only the intended inventory scope, without assuming recursive globs.
- [ ] Inside containers, target file paths exist and are readable; volumes should be mounted read-only for Prometheus.
- [ ] The publisher automation has a trusted data source, validation, deduplication, cardinality budgets, and a single update owner.
- [ ] The publisher writes a temp file not matching the glob and replaces atomically; a rollback plan exists.
- [ ] `service`, `env`, and `team` labels are stable; `keep/drop` relabeling has been tested against real values.
- [ ] Post-publish verification uses the Targets API, `up`, and business metrics, not just checking files on the host.
- [ ] Distinction is clear between targets missing from discovery, `up=0` targets, and missing business metrics when `up=1`.
- [ ] Missing-target alerts are based on expected inventory or sensible target count policies.
- [ ] Scrape samples, series count, TSDB head, and churn are monitored as target counts grow.
- [ ] File access permissions and scrape networking are restricted; no secrets or sensitive info are placed in labels.
- [ ] It is clear which changes only edit file SD, which require reloading `prometheus.yml`, and which require a restart.

**Conclusion:** `file_sd_configs` is a simple yet powerful mechanism to decouple **the list of endpoints to scrape** from **collection rules**. When applications or platform teams update valid JSON/YAML files, Prometheus automatically synchronizes targets without modifying the main configuration. Reliable operation requires combining file watching/refreshing with atomic writes, schema/label contracts, post-relabeling verification, proper no-data alerting, and TSDB resource protection. Done well, file SD forms a clean bridge between automated inventory and Prometheus's **discovery → scrape → TSDB → PromQL → rules → Grafana** pipeline.
