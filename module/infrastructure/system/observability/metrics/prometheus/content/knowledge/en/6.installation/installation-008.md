# Organizing Configuration, Rule, and Data Directories for a Prometheus Test Environment

## Objectives and Scope

In the **Installation** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson aims to build a Prometheus test environment with a clear directory structure: knowing **which files are managed by the operator**, **which files Prometheus generates automatically**, how to mount them into containers, and how to validate configuration changes before applying them.

After this lesson, you will be able to:

1. Design a layout separating `prometheus.yml`, **recording/alerting rules** files, target inventories, TSDB data, and lab documentation.
2. Create a Docker Compose lab where Prometheus self-scrapes, writes data to a dedicated volume, and loads rules from a dedicated directory.
3. Distinguish three paths: **host paths**, **in-container paths**, and **TSDB paths**—preventing "file not found" errors, wrong mount points, or data loss.
4. Validate YAML, rule files, target discovery, scrape cadence, PromQL outputs, and data persistence across restarts.
5. Expand the layout toward Grafana, multiple exporters, and service discovery while keeping runtime data and sensitive information out of Git.

This is a **lab for a personal machine or test VM**. Examples use Docker Compose and expose Prometheus only on host loopback `127.0.0.1:9090`. No extra exporters or Alertmanager are needed to run the initial configuration.

## 1. Why Separate Configuration, Rules, and Data?

Prometheus performs multiple tasks: scraping targets across configured jobs, using labels to identify time series, writing samples into TSDB, executing PromQL ad-hoc or via recording/alerting rules, and serving Grafana or forwarding alerts to Alertmanager.

These activities are closely related yet have different file lifecycles:

| Component | Managed By | Source of Changes | Should It Be in Git? |
|---|---|---|---|
| `prometheus.yml` | Administrator | Jobs, discovery, relabeling, intervals, rule file patterns, storage-related settings | **Yes**, after separating credentials |
| `rules/*.rules.yml` | Administrator | Recording and alerting rules, thresholds, `for`, labels, annotations | **Yes**, review and validate |
| `targets/*.yml` | Administrator or discovery tooling | Endpoint addresses and target labels for file-based discovery | **Possible**, for static lab targets; never include secrets |
| `compose.yaml` | Lab administrator | Images, ports, mounts, volumes, startup args | **Yes** |
| TSDB directory `/prometheus` | Written by Prometheus itself | WAL, head chunks, blocks, indexes, metadata, lockfile | **No**; treat and protect like database data |
| Grafana JSON dashboards / provisioning | Administrator | Data sources, panels, alert visualization | **Yes** once credentials are removed |
| `.env` with secrets (if any) | Operator/secret manager | Passwords, tokens, or environment settings | **No** if containing secrets |

Two foundational principles:

- **Configuration and rules can be read, reviewed, tested, and redeployed.** TSDB is runtime data. Never manually edit files inside WAL or blocks; updating a YAML file is never done by "wiping" the database.
- **Paths must be interpreted according to the execution environment.** `./rules/alerts.rules.yml` on the host does not automatically exist at `/etc/prometheus/rules/alerts.rules.yml` inside the container unless mounted properly.

## 2. Recommended Directory Layout

Create a dedicated root folder for the lab:

```text
prometheus-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── targets/                      # optional: file-based service discovery
│       └── README-optional.txt      # not needed for starter lab
├── rules/
│   ├── recording.rules.yml
│   └── alerts.rules.yml
├── dashboards/                       # optional: Grafana JSON dashboards
├── data/                             # used only when running binary on host / bind mount
└── .gitignore
```

**In the Docker Compose lab below**, TSDB will reside in a **Docker named volume `prometheus_tsdb`**, so the host `data/` directory does not need to be created. It is shown to illustrate the alternative when running the Prometheus binary directly or intentionally bind-mounting data onto the host. Both storage options should not be used simultaneously by a single Prometheus process.

### Path Mapping

| Host (Relative to `compose.yaml`) | Inside Prometheus Container | Purpose |
|---|---|---|
| `./config/prometheus.yml` | `/etc/prometheus/prometheus.yml` | Main configuration |
| `./rules/recording.rules.yml` | `/etc/prometheus/rules/recording.rules.yml` | Recording rules |
| `./rules/alerts.rules.yml` | `/etc/prometheus/rules/alerts.rules.yml` | Alerting rules |
| Named volume `prometheus_tsdb` | `/prometheus` | TSDB: WAL, head, blocks |
| `./config/targets/*.yml` (if present) | `/etc/prometheus/targets/*.yml` | File-based discovery |

When writing `rule_files` in `prometheus.yml`, use paths as seen by the **Prometheus process inside the container**, such as `/etc/prometheus/rules/*.rules.yml`, rather than Windows host paths like `C:\lab\rules`.

```mermaid
flowchart LR
    subgraph Host["Host: prometheus-lab/"]
        A["config/prometheus.yml"]
        B["rules/*.rules.yml"]
        C[("Docker named volume<br/>prometheus_tsdb")]
        D["compose.yaml"]
    end
    subgraph Container["Container: prometheus"]
        E["/etc/prometheus/prometheus.yml"]
        F["/etc/prometheus/rules/*.rules.yml"]
        G[("/prometheus<br/>TSDB")]
        H["Prometheus process"]
    end
    A -->|"read-only bind mount"| E
    B -->|"read-only bind mount"| F
    C <-->|"persistent volume"| G
    D -->|"runtime configuration"| H
    E --> H
    F --> H
    H -->|"read + write"| G
```

## 3. Creating the Directory Structure on the Host

Open a terminal in your practice directory. Example in **PowerShell** (Windows):

```powershell
New-Item -ItemType Directory -Force -Path .\prometheus-lab
Set-Location .\prometheus-lab
New-Item -ItemType Directory -Force -Path .\config, .\rules
```

On Linux/macOS with a POSIX-compatible shell:

```bash
mkdir -p prometheus-lab/config prometheus-lab/rules
cd prometheus-lab
```

Create the files with exact names per the code blocks below. You do not need to create `data/` in the named-volume example.

**Note for Windows and Docker Desktop:** the shell runs on Windows, yet paths like `/etc/prometheus` and `/prometheus` are Linux paths **inside the container**. Docker Compose maps host `./config` and `./rules` relative to `compose.yaml` onto those container paths.

## 4. Main File: `config/prometheus.yml`

Here is the complete content for the starter lab:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

# Current Prometheus versions support retention in YAML.
# If using an older version without this block, check matching
# docs and move retention settings to the appropriate CLI flags.
storage:
  tsdb:
    retention:
      time: 3d

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - localhost:9090
        labels:
          env: lab
          component: prometheus
```

### Meaning of Each Block

**`global`** specifies scraping roughly every 15 seconds, a 10-second timeout, and default rule evaluation every 30 seconds. Individual rule groups can define their own `interval`. Never confuse these intervals with Grafana refresh intervals or range query `step`.

**`storage.tsdb.retention.time`** sets a three-day time retention for Prometheus versions supporting this runtime configuration. Prometheus may write more or less data depending on series count and intervals. Retention is not a hard cap on total disk size including WAL/head; measure actual disk usage. The `--storage.tsdb.retention.time` and `--storage.tsdb.retention.size` flags used to be common but are marked deprecated in current version docs; always cross-check docs for your specific version.

**`rule_files`** instructs Prometheus to load every file ending in `.rules.yml` in the mounted directory. With this pattern, `recording.rules.yml` and `alerts.rules.yml` both match. A file named `alert.yml` **does not match the pattern** and will not be loaded.

**`scrape_configs`** defines a self-scrape job targeting `localhost:9090` **from inside the container itself**. This is convenient because Prometheus exposes metrics at `/metrics`, requiring no node-exporter to begin. Labels `env` and `component` are attached to the job's data to illustrate label design; both have low cardinality.

### Why Are There Both Config Files and Startup Flags?

Prometheus accepts two groups of configuration:

- `--config.file` points to the main YAML file; together with YAML, this declares scrape/discovery, rule files, and supported reloadable parameters.
- `--storage.tsdb.path` is a startup flag specifying where Prometheus stores its database; in the container example, `/prometheus`. Changing the storage location generally requires starting/recreating the service with matching mounts.

The storage path is **not `rule_files`** and is not where YAML files belong. Never move `prometheus.yml` into the directory where TSDB is being written.

## 5. Recording Rules: `rules/recording.rules.yml`

Create the file:

```yaml
groups:
  - name: lab-recording
    interval: 30s
    rules:
      - record: job:prometheus_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(prometheus_http_requests_total{job="prometheus"}[5m])
          )
        labels:
          source: prometheus-lab
```

This rule reads Prometheus's internal HTTP request counter, calculates the average rate over a 5-minute window, and aggregates by `job`. Recording rules write a new metric `job:prometheus_http_requests:rate5m` into the **same TSDB** at each group evaluation timestamp.

Using the rule in practice:

- Right after startup, the `[5m]` window lacks sufficient samples; results may be empty briefly. Wait for additional data collection before concluding the rule is broken.
- `sum by (job) (rate(...[5m]))` evaluates `rate` **before** summing counter series, handling counter resets accurately compared to summing counters first.
- If a Prometheus version renames self-monitoring metrics/labels, query the source metric directly in PromQL before assuming the rule works. The lab uses widely present self-scrape metrics.

To distinguish the data model from directory layout: recorded metrics are **not saved into an output YAML file**—YAML defines the expression, while Prometheus writes output samples into TSDB.

## 6. Alerting Rules: `rules/alerts.rules.yml`

Create the file:

```yaml
groups:
  - name: lab-alerts
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 1m
        labels:
          severity: warning
          env: lab
        annotations:
          summary: "Prometheus failed to self-scrape"
          description: "Self-scrape target of job prometheus returned up=0."

      - alert: PrometheusRuleEvaluationMissed
        expr: |
          increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
        for: 1m
        labels:
          severity: warning
          env: lab
        annotations:
          summary: "A rule group missed an evaluation cycle"
```

This file helps illustrate alert **lifecycles**:

1. Prometheus evaluates expressions on the group's `interval` schedule.
2. When an expression yields matching series, an alert is created; `for: 1m` holds it in `pending` before transitioning to `firing` if the condition remains true.
3. Status is visible on `/alerts` or via API. **This lab does not configure Alertmanager**, so no email/Slack notifications are sent even when alerts fire.

Note regarding self-scrape failure: if the entire Prometheus process stops, Prometheus **no longer runs rules** to report its own outage. Real environments require external health checks or an independent monitoring system. The `up==0` rule is useful when the job is known yet scrapes fail while the process remains running.

Recording and alerting files are separated so they can be reviewed, edited, and tested independently. Separating files **does not create two TSDBs**; recording outputs are still written to the running Prometheus instance.

## 7. Docker Compose: `compose.yaml`

Create the file at the **root** of `prometheus-lab/`:

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    container_name: prometheus-lab
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus_tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    restart: unless-stopped

volumes:
  prometheus_tsdb:
```

**Why are these lines necessary?**

- `image` uses the official Prometheus image. `latest` is convenient for labs; for reproducible results, **pin a tested stable version or image digest** in your team's repository. Do not treat illustrative version numbers in articles as perpetual support commitments.
- `127.0.0.1:9090:9090` publishes the HTTP API/UI only to host loopback. Inside the container, Prometheus still listens on `0.0.0.0:9090` so other containers on the same network can connect if needed.
- `:ro` mounts configs and rules **read-only** inside the container, reducing the risk of the process accidentally mutating config. You still edit those files on the host.
- `prometheus_tsdb:/prometheus` mounts a **writable named volume**; Prometheus creates WAL, blocks, and indexes inside. Named volumes persist across ordinary container recreations.
- `command` explicitly specifies the required flags; when overriding the image's default command, you must supply all startup flags needed for your environment.
- `--web.enable-lifecycle` is not enabled in this lab. HTTP reload/quit endpoints remain disabled by default; when YAML updates are needed, we can restart/recreate the service after validation.

If another service already uses port 9090 on your machine, change the **host port portion** of the mapping, e.g., `"127.0.0.1:19090:9090"`, and open `http://127.0.0.1:19090`. **Do not change** the in-container self-scrape target `localhost:9090` to match the new host port.

## 8. Validating Before Launching

Inside `prometheus-lab/` (where `compose.yaml` resides):

**Step 1 — Validate Compose:**

```bash
docker compose config
```

The command should parse the Compose structure cleanly. It does not prove Prometheus YAML/PromQL contents are valid.

**Step 2 — Validate the Prometheus config file with `promtool` from the image:**

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

**Step 3 — Validate each rules file:**

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check rules /etc/prometheus/rules/recording.rules.yml /etc/prometheus/rules/alerts.rules.yml
```

Both commands reuse the volumes declared in Compose. `check config` validates the main configuration and referenced files per `promtool`'s scope; `check rules` surfaces YAML or expression/rule errors more clearly. If the container image is not cached locally, Docker will need network access to pull it.

**Step 4 — Start Prometheus:**

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
```

If logs report failure to open `/etc/prometheus/prometheus.yml` or failure to create `/prometheus`, check in order: host file exists, mount path matches, config read permissions, and volume write permissions.

**Step 5 — Check readiness over HTTP:**

```bash
curl -fsS http://127.0.0.1:9090/-/ready
```

Open a browser at `http://127.0.0.1:9090`, go to **Status → Targets**, and verify the `prometheus` job is `UP` after at least one scrape. In some UI versions, Targets is at `/targets` and Rules is at `/rules`.

Useful endpoints:

| Endpoint | What to Verify |
|---|---|
| `/-/healthy` | HTTP process is alive (health); does not confirm scrapes succeed |
| `/-/ready` | Server is ready to serve queries |
| `/api/v1/targets` | Active targets and scrape status |
| `/api/v1/rules` | Loaded recording/alerting rules and evaluation errors |
| `/api/v1/query?query=up` | Instant PromQL query |
| `/metrics` | Prometheus's self-exposed metrics |

You can also run each expression under **Query**:

```promql
up{job="prometheus"}
prometheus_build_info
prometheus_tsdb_head_series
prometheus_rule_group_iterations_missed_total
job:prometheus_http_requests:rate5m
```

Once self-scrape starts, `up{job="prometheus"}` typically equals `1`. The recording metric may appear later because it needs enough samples for the `rate[5m]` window and must wait for an evaluation cycle. Do not mistake that initial gap for a TSDB failure.

## 9. Where Does TSDB Live and What Does It Contain?

Prometheus stores samples in **local TSDB**, separate from operator-managed YAML. In the Docker Compose model above, `--storage.tsdb.path=/prometheus` points to the named volume `prometheus_tsdb`.

The Prometheus-generated data directory layout typically resembles:

```text
/prometheus/
├── wal/                        # write-ahead log recording incoming data
│   ├── 00000000...
│   └── checkpoint.000...
├── chunks_head/                # head chunks data
├── 01.../                      # a TSDB block identified by ULID
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones              # optional, depending on block
└── lock                        # lock file while server uses storage
```

Actual files vary with uptime, version, and compaction timing. Do not expect a `01...` block directory within the first few seconds of running the lab: the first roughly two-hour blocks appear when data is closed/compacted.

- **WAL** lets Prometheus recover samples not yet flushed into finalized blocks after a restart.
- **Head/chunks_head** holds recent data actively being ingested.
- **Blocks** hold chunks, index, and `meta.json` for querying compacted data.
- **Tombstones** mark logical deletions from API delete operations (if enabled)—not equivalent to manually deleting block files.
- **Retention** deletes old blocks per configured time/size limits; cleanup has latency and requires free disk space for compaction.

### Named Volume vs. Bind-Mounted Data?

| Option | Lab Advantages | Points to Watch |
|---|---|---|
| Named volume `prometheus_tsdb:/prometheus` | Fewer host permission hurdles; keeps data out of Git; survives container recreate | Physical files managed by Docker, not in `./data` |
| Bind mount `./data:/prometheus` | Easy to inspect host path and back up manually in lab | Write permissions, filesystem, Windows Docker Desktop; easy to accidentally add TSDB to Git |
| No persistent mount for `/prometheus` | Quick for disposable trials | Data lost when replaced by a new container; unsuitable for persistence/retention labs |

This example chooses a **named volume**. Never declare both `./data:/prometheus` and `prometheus_tsdb:/prometheus` simultaneously: conflicting mounts overwrite rather than creating "two copies".

**Important:** `docker compose stop` followed by `docker compose start` preserves containers and data. `docker compose down` typically removes containers and networks while **preserving named volumes**. `docker compose down --volumes` (or `-v`) **deletes project named volumes and all TSDB data inside**, so use it only when intentionally clearing test data. Never use that flag while testing data persistence.

## 10. Verifying Data Persistence Across Restarts

After Prometheus runs for a few minutes and records `up` samples, try:

1. Note a timestamp and inspect the `up{job="prometheus"}` graph over a recent window.
2. Stop the service with `docker compose stop prometheus`; while stopped, Prometheus neither scrapes nor evaluates rules.
3. Start again with `docker compose start prometheus`, verify `/-/ready`, then query the graph covering the window prior to stopping.
4. Confirm samples **before stopping** remain intact; the stopped interval shows a gap. This proves TSDB persists on the named volume.
5. To verify container recreation, you can run `docker compose up -d --force-recreate prometheus` in the lab and re-query. Recreation replaces the container while keeping the attached volume.

Stopping/restarting does not turn historical data into 0. Querying during the stopped window shows no new samples; how long historical samples remain depends on retention.

Never open the same TSDB path from **two concurrent Prometheus processes**. Prometheus uses storage locking and a single-node local storage design; it is not a multi-writer database volume.

## 11. Organizing Service Discovery and Relabeling as the Lab Grows

For a single self-scrape target, `static_configs` suffices. As the lab adds exporters, place target inventories in `config/targets/` instead of bloating `prometheus.yml` with long lists.

**Optional extension** example (enable only when a real Node Exporter is running and reachable from the container):

**Add to `scrape_configs` in `config/prometheus.yml`:**

```yaml
  - job_name: node-lab
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/*.yml
        refresh_interval: 30s
    relabel_configs:
      - source_labels: [__address__]
        target_label: exported_endpoint
```

**Example `config/targets/nodes.yml`:**

```yaml
- targets:
    - host.docker.internal:9100
  labels:
    env: lab
    team: observability
```

`host.docker.internal` is available in several Docker Desktop setups, yet may not resolve on Linux Docker Engine; replace it with the hostname/IP reachable from the **container network** to the actual exporter. If no exporter is running, the target will be `DOWN`—the expected outcome of a connectivity check, not a rules directory error.

Points to keep in mind:

- `file_sd_configs` loads **targets/labels**, not recording rules. It has its own inventory file watcher; file updates are detected via watch/refresh mechanisms.
- `relabel_configs` operates on target labels **before** scraping. `metric_relabel_configs` filters/mutates metrics **after** scraping prior to TSDB ingestion. Both live inside scrape jobs, not `rules/`.
- Volatile labels like `request_id`, `session_id`, or URLs containing unique IDs must not be added to metrics due to high cardinality. Stick to stable labels like `env`, `team`, `job`, and `instance` in the lab.
- When migrating from static discovery to file-based discovery, carefully avoid duplicating targets across two scrape jobs unless double collection is intentional.

## 12. Workflow for Changing Config and Rules

After editing `config/prometheus.yml` or a file under `rules/`, follow this sequence:

```text
Edit file on host
       ↓
docker compose config
       ↓
promtool check config
       ↓
promtool check rules
       ↓
Reload config or restart service
       ↓
Inspect logs + Targets + Rules + PromQL queries
```

**Simple, reproducible lab commands:**

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check rules /etc/prometheus/rules/recording.rules.yml /etc/prometheus/rules/alerts.rules.yml
docker compose restart prometheus
docker compose logs --tail=50 prometheus
```

Restarting is fine for test environments; production typically uses **non-disruptive reloads** when only YAML/rules change. Prometheus supports `SIGHUP` or HTTP `POST /-/reload` when `--web.enable-lifecycle` is enabled. If the new config is invalid, Prometheus rejects the reload. The lab leaves lifecycle endpoints off by default. Example sending `SIGHUP` to the container (only when process orchestration behavior is understood):

```bash
docker compose kill --signal=SIGHUP prometheus
```

`kill --signal=SIGHUP` sends a signal caught by Prometheus to trigger reload; this is **not** a container termination command like `SIGKILL`. Inspect logs and `prometheus_config_last_reload_successful` afterward. When changing **image, mounts, ports, or command in `compose.yaml`**, run `docker compose up -d` so Compose recreates the container as needed; `docker compose restart` does not apply Compose spec changes.

**Never trust "process is running" alone.** A rule with a mismatched label selector can be syntactically valid yet return an empty vector. Always check query outputs, labels, and rule status after reloading.

## 13. Git, File Permissions, and Sensitive Information

Learning environments are often stored in repositories so anyone can reproduce them. Sample `.gitignore`:

```gitignore
# Do not commit runtime data when running host binary / bind mounts.
data/

# Real env files may contain tokens or passwords.
.env
.env.local

# Editor temp files / test logs.
*.log
*.tmp
```

Commit `compose.yaml`, `config/prometheus.yml`, `rules/*.rules.yml`, guides, and safe inventory files. **Never commit** WAL, TSDB blocks, credentials, bearer tokens, private TLS keys, or sensitive internal endpoints to public repositories.

If using bearer tokens, TLS client keys, or basic auth for exporters or remote write, isolate secrets separately (dedicated files/mounts/secret managers) with least-privilege container permissions. The lesson's examples require no secrets.

### Mount Permissions

- `prometheus.yml` and `rules/*.rules.yml` must be **readable** by the Prometheus process inside the container.
- The volume mounted at `/prometheus` must be **writable**. With `./data` bind mounts on Linux, host user/group ownership and directory permissions are common failure points.
- On SELinux-enabled hosts, bind mounts may require appropriate SELinux labels; follow Docker/host guidance rather than loosening filesystem permissions globally just to get a lab running.
- Store local TSDB on an appropriate local filesystem; Prometheus does not recommend NFS for local TSDB storage due to filesystem semantic risks.

## 14. Expanding Toward Grafana and Alertmanager

Organize each component into its own configuration scope, e.g.:

```text
observability-lab/
├── compose.yaml
├── prometheus/
│   ├── prometheus.yml
│   ├── rules/
│   └── targets/
├── grafana/
│   ├── provisioning/
│   │   └── datasources/
│   └── dashboards/
└── alertmanager/
    └── alertmanager.yml
```

In this expanded layout, **update volume mounts and `rule_files` to match the new structure**. Do not copy relative paths verbatim from the earlier structure and assume they still align.

Grafana should use Prometheus as a **data source**, never reading WAL/blocks directories directly. If Grafana runs on the **same Docker Compose network**, the data source URL can be `http://prometheus:9090` (service name), whereas Grafana running on the host can use `http://127.0.0.1:9090`. Do not use `localhost:9090` inside the Grafana container to refer to Prometheus, because `localhost` there means the Grafana container itself.

Alertmanager has its **own configuration**; do not put receivers inside recording rule files. Prometheus uses `alerting.alertmanagers` in `prometheus.yml` to send active alerts to Alertmanager; Alertmanager handles grouping, routing, silences, and notifications.

Neither service is required to complete the initial directory-organization lab.

## 15. Troubleshooting Common Errors by File Location

| Symptom | Likely Cause | How to Check and Fix |
|---|---|---|
| `Error loading config`, `/etc/prometheus/prometheus.yml` not found | Wrong `./config` mount or host file doesn't exist yet | Inspect host layout and `docker compose config` output |
| `rule_files` fails to load expected file | Wrong `*.rules.yml` pattern or rules not mounted at expected path | Match YAML glob against container file path; run `promtool check rules` |
| Valid YAML yet recording metric absent | Counter lacks enough samples, selector mismatch, rule group error, or hasn't reached evaluation cycle | Query source metric, check `/rules` and `rate` window |
| `up{job="prometheus"} = 0` | Self-scrape failed | Ensure in-container target uses `localhost:9090` and Prometheus is running |
| Even the `up` series is absent for a job | Job unconfigured or dropped by relabeling | Inspect Targets/Service Discovery and active loaded config |
| Cannot write `/prometheus` | Volume not writable or wrong storage path | Check mount mode, host UID/GID permissions, logs, and disk |
| Data vanishes after container recreation | TSDB lacks persistent volume or `down -v` was used | Check named volume, `--storage.tsdb.path`, and teardown commands |
| Edited config yet behavior unchanged | Not reloaded/restarted or edited wrong host file | Run `promtool`, reload, check `prometheus_config_last_reload_successful` and Status → Configuration |
| HTTP port 9090 unreachable | Different host port, container not ready, or port conflict | Check `docker compose ps`, logs, port mapping, readiness |
| Rapidly growing series/disk usage | High-cardinality labels, overly tight scrapes, rules generating high output | Check `prometheus_tsdb_head_series`, `scrape_samples_scraped`, intervals, and labels |
| Grafana connection error | `localhost` used inside Grafana container | Use service DNS `http://prometheus:9090` when sharing Compose network |

### A Quick Operational Query Set

```promql
# Target healthy?
up{job="prometheus"}

# How many active series in TSDB head?
prometheus_tsdb_head_series

# Did the most recent config reload succeed?
prometheus_config_last_reload_successful

# Did any rule group miss evaluation iterations?
increase(prometheus_rule_group_iterations_missed_total[10m])

# Output of the lab recording rule?
job:prometheus_http_requests:rate5m
```

If `promtool check config` passes yet the UI lacks expected targets/rules, inspect **which Prometheus instance is serving**, which files are actually mounted in the container, and reload status. A syntactically valid file does not guarantee the right environment or data.

## 16. Lab Exercise: Build and Verify from Scratch

**Scenario:** You need a lab where anyone can check out configs/rules from a repository, start Prometheus, preserve samples across restarts, and safely edit rules without touching TSDB.

**Task A — Build from scratch.** Create `prometheus-lab/` with the three YAML files `prometheus.yml`, `recording.rules.yml`, `alerts.rules.yml`, plus `compose.yaml`. Run the three validation checks, then `docker compose up -d`. Expected outcome: one self-scrape target `UP`, rule groups visible on the Rules page.

**Task B — Map paths.** Identify the host file corresponding to `/etc/prometheus/rules/alerts.rules.yml` and the named volume holding `/prometheus/wal`. Explain why YAML edits must never modify WAL directly.

**Task C — Verify persistence.** Wait for samples to be written, stop and start the service, and query the `up{job="prometheus"}` chart covering the time before stopping. Explain why TSDB retains prior data while the downtime window lacks samples.

**Task D — Edit a recording rule.** Change label `source: prometheus-lab` to `source: prometheus-lab-v2`, run `promtool`, reload/restart, and observe the output series with the new label. Remember that changing labels creates a **new time-series identity** and the old series may remain in history.

**Task E — Induce a controlled error.** In the lab, intentionally misconfigure `rule_files` to `/etc/prometheus/unknown/*.rules.yml` and start/reload per procedure. Distinguish between "file glob matched nothing and no rules loaded" versus "YAML file exists with syntax errors". Revert the file and verify Rules return. **Never edit TSDB contents to troubleshoot config errors.**

### Self-Check Questions

1. Why shouldn't `prometheus.yml`, `rules/*.rules.yml`, and `/prometheus/wal` share a directory with the same Git lifecycle?
2. Under Docker Compose, which two contexts do `./rules` and `/etc/prometheus/rules` represent?
3. Why might `docker compose restart` after editing `compose.yaml` fail to apply new ports or volumes?
4. What happens to historical samples if you only restart Prometheus when using a named volume?
5. If Prometheus self-scrapes `localhost:9090` successfully yet the recording metric is empty right after startup, what should you check?
6. When Grafana runs in a separate container in the same Compose stack, which service does `localhost:9090` point to?

**Guiding answers:** (1) YAML is declarative config while WAL is runtime data; (2) host path vs. container path; (3) restarting the process does not recreate from updated Compose spec; (4) pre-restart data stays in the volume unless expired by retention; (5) source metric, sufficient samples for the window, rule group, and expression; (6) the Grafana container itself—use the Prometheus service name instead.

## 17. Pre-Completion Checklist for the Lab

- [ ] A reproducible root directory containing `compose.yaml`, `config/`, and `rules/`.
- [ ] `prometheus.yml` clearly defines scrape jobs, intervals, retention, and `rule_files` using in-container paths.
- [ ] Recording and alerting rule files are separated and match the configured glob.
- [ ] Docker Compose mounts config/rules read-only and TSDB onto a writable named volume.
- [ ] `docker compose config` and `promtool check config/rules` succeed.
- [ ] Prometheus is ready, self-scrape is `UP`, rule groups are loaded, and queries return valid samples.
- [ ] Historical data persists after stop/start or container recreation without deleting volumes.
- [ ] `.gitignore` excludes data, secrets, and runtime files; the repository contains only files needed to rebuild the lab.
- [ ] When expanding to Grafana/exporters/Alertmanager, all URLs and paths are scoped to the right host/container context.

## References

- [Prometheus — Installation](https://prometheus.io/docs/prometheus/latest/installation/): Docker images, bind mounts, and data volumes.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `scrape_configs`, service discovery, TSDB storage settings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, intervals, and syntax checking.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, and alert states.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): WAL, blocks, retention, filesystem requirements, and persistence.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, and `/-/reload`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configurations and rules.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volume lifecycle.
