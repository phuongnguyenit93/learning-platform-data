# Running Prometheus from a Binary with a Minimal Startup Configuration

## 1. Lab Objectives

Prometheus is a time-series metrics collection and storage system using a **pull** model: the Prometheus server actively makes HTTP calls to metrics-exposing endpoints on a schedule. Before configuring service discovery, relabeling, PromQL, recording/alerting rules, Grafana integration, or TSDB tuning, you need to know how to run a standalone Prometheus process and verify that it is collecting data.

This lesson builds a minimal environment using the officially released **binary**. We will configure Prometheus to self-scrape its own `/metrics` endpoint. This approach requires no Docker, Kubernetes, external database, or additional exporters, making it ideal for understanding the core components.

Target outcomes:

- Obtain the `prometheus` binary and `promtool` utility matching your OS/CPU architecture.
- Create a valid `prometheus.yml` file with **one job** and **one target**.
- Start Prometheus using the `--config.file`, `--storage.tsdb.path`, and `--web.listen-address` flags.
- Open the HTTP interface on `http://127.0.0.1:9090` and query `up{job="prometheus"}` returning `1` after a successful scrape.
- Distinguish between configuration errors, port-binding errors, TSDB write-permission errors, and scrape errors.

### Scope and Assumptions

The primary commands are illustrated on **Linux x86-64**, executed in a terminal inside the extracted Prometheus directory with write permissions to the working directory. On macOS, the workflow is similar after choosing the matching binary; on Windows, use `prometheus.exe` and PowerShell. This article does not hardcode a version number because releases change over time. Pick a system-compatible **stable release** from the official download page and substitute the corresponding filename in the examples.

**Environment note:** in this example, Prometheus and the HTTP client run on the same host and network context. Therefore, listening only on `127.0.0.1:9090` is sufficient for this lab; this interface will not be directly reachable from another machine.

## 2. Understanding the Minimal Model Before Installing

```mermaid
flowchart LR
    C["prometheus.yml<br/>global + scrape_configs"] --> P["Prometheus process"]
    P -->|"GET /metrics every 15s"| T["Target: 127.0.0.1:9090"]
    T -->|"HTTP metrics"| P
    P --> S["Local TSDB: ./data"]
    P --> U["Web UI and HTTP API<br/>127.0.0.1:9090"]
    U --> Q["PromQL: up, scrape_duration_seconds"]
```

In the diagram:

1. `prometheus.yml` declares the scrape configuration.
2. The `prometheus` binary is the server that collects metrics, evaluates queries, and stores time series.
3. The target is Prometheus's own HTTP endpoint at `127.0.0.1:9090/metrics`.
4. `scrape_interval` controls the sampling interval, e.g., every 15 seconds.
5. `./data` is the local TSDB directory. Data persists after the process stops cleanly and restarts with the same path.
6. The Web UI and HTTP API let you inspect targets, run PromQL, and observe process health.

This is the smallest learning model that still demonstrates the full path from **endpoint → scrape → time series → TSDB → query**.

## 3. Preparing the Environment and Selecting the Right Binary

### 3.1. Prerequisites

| Component | Lab Requirement | Why Needed |
|---|---|---|
| Operating System | Linux, macOS, or Windows with matching binary | Binaries are compiled per OS and CPU |
| Execute permissions | Permission to execute binaries and read config | Starting the Prometheus server |
| Write permissions | Ability to create and update the data directory | TSDB must write WAL, head, and blocks |
| HTTP port | `9090/tcp` not occupied by another process | Web UI, API, and self-scrape endpoint share this port |
| System time | System clock operating normally | Time-series data relies on timestamps |
| Browser or curl | Access `http://127.0.0.1:9090` | Verifying startup and running queries |

Root/Administrator privileges are not required just to bind port `9090` and write to a user-owned directory.

Check your platform on Linux:

```bash
uname -s
uname -m
```

Common examples: `Linux` and `x86_64` correspond to the `linux-amd64` package; `aarch64` usually corresponds to `linux-arm64`. On macOS, choices typically include `darwin-amd64` or `darwin-arm64`. On Windows, select the package matching the architecture supported on the release page.

### 3.2. Downloading from the Official Source

Visit **[Prometheus Downloads](https://prometheus.io/download/)**, locate the **prometheus** component, and select a **stable release** and matching asset:

- Linux x86-64: package typically ends with `linux-amd64.tar.gz`.
- Linux ARM64: package typically ends with `linux-arm64.tar.gz`.
- macOS: package ends with `darwin-amd64.tar.gz` or `darwin-arm64.tar.gz`.
- Windows: corresponding package is usually a `.zip` file containing `prometheus.exe`.

The download page publishes asset names and SHA256 checksums. Record the exact checksum matching the **exact file and version** you chose. Do not use the checksum of another release or architecture.

Do not use random download links from third-party websites when official releases exist; do not use a binary for a different architecture just because the name looks similar.

## 4. Verifying SHA256 Before Extracting

Checksums help detect corrupted files or mismatches with the published release. This is an important step, especially when downloading binaries to run on operational servers.

Inside the directory containing the downloaded package, on Linux:

```bash
sha256sum prometheus-*.tar.gz
```

On macOS:

```bash
shasum -a 256 prometheus-*.tar.gz
```

On Windows PowerShell, from inside the directory containing the ZIP file:

```powershell
Get-FileHash .\prometheus-*.zip -Algorithm SHA256
```

The command returns a hex hash string. **Compare the entire hash string** against the published SHA256 value for that exact asset on the release page. If it does not match, do not run that binary; re-download and investigate the cause.

The commands using `*` above assume the directory holds **only the one Prometheus package being verified**. If multiple versions are present, specify the exact filename to avoid checking the wrong file.

Checksums verify alignment with the published value; in high-assurance environments, you must also protect the download source, receiving system, and software supply chain.

## 5. Extracting and Identifying Required Files

Linux example, given a downloaded and verified `prometheus-<version>.linux-amd64.tar.gz` archive:

```bash
# Replace <version> with the actual stable version downloaded.
tar -xzf prometheus-<version>.linux-amd64.tar.gz
cd prometheus-<version>.linux-amd64

./prometheus --version
./promtool --version
```

The `<version>` placeholders are documentation substitutions, not literal strings to type into the shell. On macOS, use the corresponding `darwin-amd64` or `darwin-arm64` directory name. If you do not see the example directory name, inspect the actual extracted directory name.

A typical release bundle contains these notable files:

| File | Role |
|---|---|
| `prometheus` (or `prometheus.exe`) | Runs the metrics collection, query, and storage server |
| `promtool` (or `promtool.exe`) | Validates configs, rules, and assists diagnostics |
| `prometheus.yml` (if included as an example) | Starter configuration usable for reference |
| `LICENSE` / `NOTICE` or accompanying release files | Legal/auxiliary information, depending on the package |

Initially, you can run the binary directly inside the extracted directory. Installing into `/usr/local/bin` or creating a systemd service is not required.

If the shell reports `Permission denied` when running `./prometheus`, check the execute permissions of the **verified file**:

```bash
ls -l ./prometheus
```

In environments with specific security policies, execute permissions and OS protections must be handled according to host rules. Do not disable OS security mechanisms just to force an unverified binary to run.

### 5.1. Note for Windows

After extracting the ZIP, open PowerShell in the directory containing `prometheus.exe` and `promtool.exe`:

```powershell
.\prometheus.exe --version
.\promtool.exe --version
```

The startup commands in later steps use the same configuration flags, though paths and line-continuation syntax in PowerShell differ from Bash. Lesson examples focus on Bash; in PowerShell, you can place all flags on a single line.

## 6. Writing a Minimal `prometheus.yml` for Self-Scraping

Create or replace the contents of `prometheus.yml` **in the lab directory**, at the same location from which you will run the binary:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - "127.0.0.1:9090"
```

This is a complete YAML configuration sufficient to run Prometheus in standard server mode. The file does not need to declare a database engine or external exporters.

Field explanations:

| Field | Meaning |
|---|---|
| `global` | Default settings applied across jobs |
| `scrape_interval: 15s` | Prometheus scrapes each target roughly every 15 seconds |
| `evaluation_interval: 15s` | Default interval for evaluating recording/alerting rules, when rules exist |
| `scrape_configs` | List of metrics collection jobs |
| `job_name: prometheus` | Job name, normally becoming the label `job="prometheus"` |
| `static_configs` | Statically declared target source |
| `targets: ["127.0.0.1:9090"]` | HTTP endpoint Prometheus will scrape |

Because neither `metrics_path` nor `scheme` is specified, Prometheus defaults to `/metrics` and `http`. Therefore, the actual scrape URL in this example is:

```text
http://127.0.0.1:9090/metrics
```

With this configuration, resulting series carry the target labels:

```text
job="prometheus"
instance="127.0.0.1:9090"
```

By default, `instance` takes the target address after target relabeling. Because this example uses neither dynamic service discovery nor relabeling, it is simply the declared address.

### 6.1. Why Isn't `rule_files` Needed Immediately?

`rule_files` loads recording and alerting rules. They are not required for Prometheus to start or self-scrape. When you need to practice rules in subsequent lessons, you can add:

```yaml
rule_files:
  - "rules/*.yml"
```

However, **do not add this snippet to the minimal config** if the required rule files do not exist yet; avoid making an installation exercise depend on uncreated directories or files.

### 6.2. Checking Indentation Syntax

YAML uses spaces for indentation. Top-level keys `scrape_configs` and `global` must be at the root level; job list items begin with `-`; `targets` sits inside a group list item under `static_configs`.

**Structurally invalid** example:

```yaml
scrape_configs:
  job_name: prometheus # WRONG: scrape_configs expects a list of jobs
  static_configs:
    targets: ["127.0.0.1:9090"]
```

Syntax errors should be caught with `promtool` before starting the server.

## 7. Validating Configuration with `promtool` Before Running

In the directory containing the binary and `prometheus.yml`, run:

```bash
./promtool check config ./prometheus.yml
```

If the configuration is valid, the command reports success and returns a zero exit code. Exact log wording may vary across versions.

If it fails:

1. Read the line number and reason reported by `promtool`.
2. Check `:`, `-`, brackets, and YAML indentation.
3. Verify `job_name` and `static_configs` are at the proper nesting levels.
4. Re-run `promtool check config` after fixing.

**Distinction:** a syntactically valid configuration does not guarantee the target endpoint works. `promtool` validates configuration correctness, while `up` and the Targets page report scrape results once the server is actually running.

If `rule_files` is declared, config checking may also inspect referenced files depending on the command and version. With the minimal config here, there are no dependent rule files.

## 8. Starting Prometheus from the Binary

In the terminal, run:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

Key flags:

| Flag | Lab Value | Purpose |
|---|---|---|
| `--config.file` | `./prometheus.yml` | Points to the configuration file to load |
| `--storage.tsdb.path` | `./data` | Where TSDB and internal files are stored |
| `--web.listen-address` | `127.0.0.1:9090` | Exposes UI/API only on the current machine's loopback |

With PowerShell on Windows, you can use a single line (inside the directory with the binary and YAML):

```powershell
.\prometheus.exe --config.file=.\prometheus.yml --storage.tsdb.path=.\data --web.listen-address=127.0.0.1:9090
```

On Linux/macOS, the terminal prints process logs. Expected indicators include loading config, initializing TSDB, and a message that the server is ready to accept web requests. Do not rely on matching one exact log string, as log wording can vary by version.

When run directly in the foreground, this terminal holds the Prometheus process. To test HTTP, **open a second terminal** or use a browser. Closing the terminal or pressing Ctrl+C stops the foreground process.

### 8.1. Two Reasons for Choosing Localhost in the Lab

- `127.0.0.1` allows access from the local host while reducing the risk of exposing the management interface to external networks before authentication, TLS, and access controls are configured.
- Because Prometheus self-scrapes, the same endpoint `127.0.0.1:9090` serves as both the Prometheus server and the target declared in YAML.

Do not confuse the two uses of the address: `--web.listen-address` specifies the address **the Prometheus server listens on**, while `targets` in YAML specifies the address **Prometheus connects to for scraping**. In this lesson, the two addresses are intentionally identical.

### 8.2. Where Data Is Written

Because `--storage.tsdb.path=./data` is used, Prometheus creates/updates TSDB data inside the `data` folder under the current working directory. This folder may contain WAL, head data, and blocks created/compacted over time.

Running the binary from a different working directory with relative paths can cause Prometheus to use a **different** `./data` folder. For long-term administration, use absolute paths for both config and storage to prevent mistakes.

## 9. Confirming Readiness and Successful Self-Scrape

Simply seeing the web page load is not enough to confirm Prometheus is collecting data. You must verify **server readiness** and **scrape results**.

### 9.1. Checking HTTP and Health Endpoints

From another terminal on the same machine:

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

These endpoints help check server health. `/-/healthy` reflects basic health; `/-/ready` reflects readiness to serve requests. Neither endpoint replaces checking target scrapes.

If `curl` reports connection failure, check the Prometheus terminal, port `9090`, and the listen address flag.

### 9.2. Checking the Metrics Endpoint

Open:

```text
http://127.0.0.1:9090/metrics
```

Or run:

```bash
curl -fsS http://127.0.0.1:9090/metrics
```

You will see many text/OpenMetrics metric lines exposed by Prometheus itself. Output typically includes Go runtime, HTTP, TSDB, and process metrics; exact metric lists vary by version.

Seeing `/metrics` proves the server is **exposing** metrics. Proving it is **scraping** itself requires the next step.

### 9.3. Checking the Targets Page

Open the UI:

```text
http://127.0.0.1:9090
```

Locate **Targets** in the UI (menu placement may differ by version). With the minimal config, the expected output is:

| Property | Expectation |
|---|---|
| Job | `prometheus` |
| Scrape target | `http://127.0.0.1:9090/metrics` |
| Labels | `job="prometheus"`, `instance="127.0.0.1:9090"` |
| State | `UP` after a successful scrape |
| Last scrape | Shows a recent scrape timestamp |
| Error | No active scrape errors |

This information helps distinguish whether a target was configured/discovered and whether the endpoint is working.

### 9.4. Verifying with PromQL

In the PromQL query interface, run:

```promql
up{job="prometheus"}
```

When scraping succeeds, a sample will have value `1`:

```text
up{instance="127.0.0.1:9090", job="prometheus"} 1
```

This is an illustrative representation of the query result, not necessarily identical to the exact raw UI display.

- `up = 1`: the most recent scrape succeeded.
- `up = 0`: the target is being monitored, but the most recent scrape failed.
- No matching `up` series: the target may not be configured, was dropped, or has no data at query time; check Targets and configuration.

Try next:

```promql
scrape_duration_seconds{job="prometheus"}
```

```promql
scrape_samples_scraped{job="prometheus"}
```

```promql
prometheus_tsdb_head_series
```

These metrics respectively let you inspect scrape duration, sample count collected from the target, and series count in the TSDB head.

**Timing note:** after initial startup, wait for at least one scrape interval—and several cycles if needed. A server returning `/-/ready` successfully may not immediately have `up` data.

### 9.5. Verifying via HTTP API

You can also query without opening a browser:

```bash
curl -fsS -G \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query
```

A successful JSON response contains a `status` field indicating the API request completed and data containing an instant vector. Verify the sample value is `"1"` to confirm a successful self-scrape; `status="success"` from the HTTP API **does not automatically mean the target is UP**.

## 10. Interpreting the Status and Meaning of a Self-Monitoring Job

The configuration has only one job:

```yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

From this:

- Prometheus creates a target belonging to `job="prometheus"`.
- `instance` defaults to `127.0.0.1:9090`.
- On each successful HTTP scrape, Prometheus collects the metrics returned by the endpoint and stores them as time series.
- Prometheus automatically generates `up` and scrape-related metrics for the target.
- Locally stored metrics can be queried via PromQL and later serve as the source for Grafana dashboards or recording/alerting rules.

This is only the collection baseline. Do not infer that all business services are healthy just because `up{job="prometheus"} == 1`. It only reflects the ability to scrape the Prometheus endpoint.

During learning, you can practice adding an exporter target in a subsequent lesson; Prometheus uses the same mechanism to collect data from external endpoints.

## 11. Changing Configuration and Reloading Safely

After editing `prometheus.yml`, changes do not automatically apply to a running process unless a corresponding reload mechanism is triggered.

Simple workflow:

1. Save the new YAML file.
2. Re-run `./promtool check config ./prometheus.yml`.
3. If valid, reload configuration using one of the supported methods.
4. Check Prometheus logs and the Targets page after loading.
5. Confirm `up` queries and `job`/`instance` labels remain accurate.

### 11.1. Two Common Ways to Apply Configuration

**Easy-to-follow lab approach:** stop the foreground process with Ctrl+C, then run the same command again. This introduces a brief gap, but involves fewer moving parts and is easy to observe.

**Live reload while the server is running:** on operating systems supporting signals, send `SIGHUP` to the Prometheus process. Prometheus also supports HTTP `POST /-/reload` when `--web.enable-lifecycle` is explicitly enabled. Lifecycle endpoints mutate process state, so do not expose them publicly without access controls.

For minimal local runs, `--web.enable-lifecycle` is unnecessary. When configurations grow complex and downtime cannot be tolerated, design reloads via a process manager and verify status afterward.

### 11.2. Example: Adding a Second Target to Observe `job`/`instance`

If a **node exporter is genuinely running** on the same host at `127.0.0.1:9100`, you can extend the config:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: node-exporter
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

This is only an illustrative extension. **This lesson does not install node exporter**; if no process is exposing metrics on port `9100`, the `node-exporter` target will fail to scrape. Therefore, to complete the basic installation exercise, keeping a single `prometheus` job is sufficient.

`127.0.0.1` is always loopback **from the Prometheus process's perspective**. In containers, VMs, or isolated network environments, loopback may not point to an exporter on the host as expected.

## 12. Stopping and Restarting: Understanding the Data Lifecycle

### 12.1. Stopping the Foreground Process

In the terminal running Prometheus, use Ctrl+C to request a stop. Prometheus needs to finish ongoing storage operations; do not delete `./data` just because you want to shut down the server.

After stopping, run again with the **same `--storage.tsdb.path`** to continue using existing data:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

Historical series remain stored according to the retention policy and TSDB readability. Data not scraped while the process was stopped will not magically appear after restarting.

### 12.2. Avoiding Two Prometheus Processes on the Same TSDB Directory

Never run two Prometheus processes simultaneously writing to the **same** TSDB directory. Besides web port conflicts, they can conflict over locks and data writes. Each Prometheus instance needs its own storage path or an appropriately designed storage architecture.

If you see an error stating the data directory cannot be locked, check for running processes and configured paths; do not manually delete data or lock files before determining process state.

### 12.3. Retention Differs from Storage Directory

`--storage.tsdb.path` specifies **where to store data**. Retention flags like `--storage.tsdb.retention.time` specify **how long to keep data**. Those are two separate decisions.

Example strictly for test environments with non-critical data:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=127.0.0.1:9090
```

A short retention setting can delete historical data older than the configured window. For real environments, calculate based on disk capacity, sample rate, retention requirements, and backup capability before deciding.

## 13. From Manual Execution to a Long-Running Service

Running in the foreground works well for learning and diagnostics; however, on production servers, the process usually needs to auto-start after reboot, have centralized logs, and maintain stable permissions. This is typically handled with systemd or the platform's process manager.

### 13.1. Paths That Should Be Separated

Example Linux layout:

```text
/usr/local/bin/prometheus
/usr/local/bin/promtool
/etc/prometheus/prometheus.yml
/var/lib/prometheus/
```

Rationale:

- Binaries live in a directory modifiable only by administrators.
- Configurations reside in a clearly managed location with a review process.
- TSDB data resides in a durable directory writable by the service account.
- Avoid letting the TSDB directory depend on temporary folders or accidental working directories.

### 13.2. Reference systemd Unit Example

Assume the administrator **has already created** the `prometheus` system account, installed the binary at `/usr/local/bin/prometheus`, placed the YAML file at `/etc/prometheus/prometheus.yml`, and granted write access on `/var/lib/prometheus` to that account. An illustrative unit:

```ini
[Unit]
Description=Prometheus metrics server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=prometheus
Group=prometheus
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

This is a reference configuration, **not a required step to complete the lab**. If using systemd, save the unit in the appropriate service path, reload systemd configuration, enable, and start the service with administrative privileges per environment procedures. Directory ownership, accounts, and resource limits must be verified separately.

Once the service is running, inspect logs and status using process management tools; then still verify `/-/ready` and `up` as in the earlier section. A systemd "active" status does not replace evidence of successful scraping.

### 13.3. Securing the Web UI and Metrics

In the lab example, `--web.listen-address=127.0.0.1:9090` permits only local access. If remote access from another network is required, design an appropriate protection layer, such as a reverse proxy with TLS/authentication, a dedicated management network, and firewall rules.

Do not immediately switch to `0.0.0.0:9090` just to "make it reachable remotely" without network controls. The Web UI/API port and certain operational endpoints should be treated as administrative interfaces.

## 14. Common Troubleshooting Table

| Symptom | Possible Cause | Checks and Resolution |
|---|---|---|
| `./prometheus: No such file or directory` | Wrong directory, wrong binary name, wrong architecture downloaded, or file cannot execute on current OS | Verify `pwd`, filename, `uname -m`, and matching platform download |
| `Permission denied` running binary | Missing execute permission or blocked by OS policy | Check file permissions, download source, and OS policy; never bypass checksum verification |
| `promtool check config` reports YAML error | Wrong indentation, missing `:`, invalid list structure | Fix reported line, re-run promtool |
| `prometheus.yml` not found | `--config.file` points to wrong path or different working directory | Check current path and use absolute paths when needed |
| `bind: address already in use` | Port `9090` already used by another process | Identify process occupying port, stop appropriate process, or choose a consistent port for listener and self-scrape target |
| Web UI unreachable from another machine | Listener bound to `127.0.0.1` | Intentional behavior for local lab; remote access requires proper security and routing design |
| Web UI loads but `up=0` | Target `/metrics` unreachable, wrong address/path configured, scrape error | Inspect Targets page, last scrape error, URL, and listening port |
| `up` not visible right after startup | First scrape hasn't run, job not loaded, or wrong matcher | Check config, Targets, wait a scrape interval, and run bare `up` without matchers |
| Cannot write TSDB | `./data` lacks write permission, disk full, or locked | Check permissions/disk space, exact path, and active processes |
| Logs report data lock error | Another process may already have the same TSDB open | Identify Prometheus processes and storage paths before intervening |
| After editing YAML, targets remain unchanged | Process not reloaded or restarted | Run promtool, reload/restart, then check Targets |
| `curl /-/healthy` succeeds but expected metrics missing | Server health differs from self-scrape result | Check `/metrics`, Targets, and `up` as well |
| After restart, historical data missing | Changed `--storage.tsdb.path`, different working directory, or retention deleted old data | Cross-check data path, TSDB logs, and retention policy |

### 14.1. Ordered Diagnostic Workflow

When data is missing, proceed from the bottom layer upward:

1. **Process:** is the binary running and alive? Any errors in the terminal?
2. **Configuration:** does `promtool check config` PASS? Does `--config.file` point to the right YAML?
3. **HTTP:** do `127.0.0.1:9090/-/ready` and `/metrics` respond?
4. **Discovery/targets:** does the Targets page list `127.0.0.1:9090`?
5. **Scrape:** is `up{job="prometheus"}` equal to `1`, `0`, or absent?
6. **TSDB:** is `./data` writable with enough disk space?
7. **PromQL:** do matchers use the right `job` and `instance` labels after relabeling?

For example, `up=0` while the Web UI still works could stem from mistakenly setting `targets: ["localhost:9100"]` when no exporter listens on that port. The proper diagnosis is fixing the target address, not reinstalling all of Prometheus.

## 15. Self-Check Lab Exercise

Complete the following steps in a test environment:

1. Download the stable release matching your architecture and verify SHA256.
2. Extract, then run `./prometheus --version` and `./promtool --version`.
3. Create `prometheus.yml` containing only one job `prometheus` scraping `127.0.0.1:9090` every 15 seconds.
4. Run `./promtool check config ./prometheus.yml`.
5. Start the binary with `--storage.tsdb.path=./data` and a loopback listener.
6. Verify `/-/ready`, `/metrics`, Targets, and `up{job="prometheus"} == 1`.
7. Inspect `scrape_duration_seconds` alongside `prometheus_tsdb_head_series`.
8. Stop with Ctrl+C and restart with the exact same storage path; verify Prometheus continues operating.

### Thought Questions

**Q1.** Why can a `127.0.0.1:9090` target work fine when running a binary directly yet fail inside a container?

*Hint:* `127.0.0.1` always refers to the process's network namespace; where Prometheus runs determines which host is "localhost".

**Q2.** If the YAML is valid yet the Targets page shows `DOWN`, is `promtool check config` enough to conclude the system is healthy?

*Hint:* No. Valid configuration and successful HTTP scrape connectivity are two separate checks.

**Q3.** Which flag sets the web port, which flag sets where TSDB stores data, and which YAML field sets the scrape interval?

*Hint:* `--web.listen-address`, `--storage.tsdb.path`, and `global.scrape_interval`.

**Q4.** Why does `/-/ready` returning a success status code not prove `up=1`?

*Hint:* The ready endpoint measures server readiness; `up` measures the scrape of a specific target.

**Q5.** After restarting Prometheus from a different directory, a learner sees an empty TSDB. What should they check first?

*Hint:* Relative path `./data` is resolved relative to the working directory. Check `--storage.tsdb.path` and the actual data path.

## 16. Key Takeaways

- A minimal installation requires only the **Prometheus binary**, a valid `prometheus.yml`, and a writable TSDB directory.
- `promtool check config` validates configuration before startup. After starting, you must also check **HTTP readiness, Targets, and PromQL `up`**.
- `job_name: prometheus` produces `job="prometheus"`; target `127.0.0.1:9090` produces `instance="127.0.0.1:9090"` by default.
- `--config.file` specifies YAML; `--storage.tsdb.path` specifies data path; `--web.listen-address` specifies the Web UI/API listen address.
- Use a listener on `127.0.0.1` for local labs. In production, secure endpoints, TSDB write permissions, startup management, retention, and monitoring of Prometheus itself.
- Having Prometheus **UP** is only the first step: subsequent lessons expand to exporters, service discovery, relabeling, PromQL, rules, Grafana, and cardinality management.

### Official References

- [Prometheus — Download](https://prometheus.io/download/): choose a stable binary by OS, architecture, and verify SHA256.
- [Prometheus — First steps](https://prometheus.io/docs/introduction/first_steps/): installing the binary, configuring a self-scrape job, and first queries.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): basic Prometheus setup and execution.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML configuration, reloads, and scrape jobs.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): meaning of startup flags.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): configuration validation and diagnostic tools.
