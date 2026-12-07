# Textfile Collector for Local Task Results with Completion Timestamps

## Objective and Context

Not every job on a host runs as a persistent HTTP daemon. Many tasks run on a schedule: nightly backups, certificate checks, filesystem cleanup, file synchronization, RAID checks, or data verification. After a few seconds or minutes they **exit**, so when Prometheus comes to scrape, no running process remains to serve `/metrics`.

The **textfile collector** of **Prometheus Node Exporter** is designed for measurements **tied to a specific host** that are impractical to run on every HTTP scrape. The job writes its results to a metrics file; Node Exporter reads that file, exposes it over HTTP, and Prometheus scrapes it alongside other host metrics. For tasks with a clear completion point, record the **Unix timestamp of completion**, **last success**, **outcome**, and **duration** as Gauge values.

This lesson belongs to the **Exporter** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The textfile mechanism connects scrape/discovery/relabeling collection with label design, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality control.

After this lesson, you will be able to:

1. Explain how short-lived tasks expose metrics via a file after their process exits.
2. Enable the textfile collector with Node Exporter flags and configure Prometheus to scrape it.
3. Distinguish **completion time stored inside a Gauge value** from the **sample timestamp** recorded by Prometheus.
4. Design metrics for last completion, last success, exit status, and run duration.
5. Write `*.prom` files atomically so the exporter never reads partially written data.
6. Write PromQL and alerting rules for failed jobs, overdue schedules, never-run jobs, or missing telemetry.
7. Diagnose collector errors, stale files, clock skew, permissions, label cardinality, and jobs moving across hosts.

## 1. Data Flow from Cron to Prometheus

```mermaid
flowchart LR
    S["cron / systemd timer"] --> J["Backup / check script"]
    J --> F["Write temp file → rename *.prom"]
    F --> D[("Textfile collector directory")]
    D --> N["Node Exporter :9100/metrics"]
    P["Prometheus scrape"] --> N
    N --> P
    P --> T[("Prometheus TSDB")]
    T --> Q["PromQL / Rules / Grafana"]
    Q --> A["Alertmanager"]
```

Workflow:

1. The scheduler triggers the task on the host. The job runs its work and determines the **true business outcome**.
2. Once finished, a wrapper writes one or more metrics in **Prometheus text exposition** format to a `.prom` file.
3. Node Exporter configured with `--collector.textfile.directory` reads `*.prom` files whenever `/metrics` is scraped.
4. Prometheus scrapes **Node Exporter's HTTP endpoint**, never opening files on the target machine directly; samples enter TSDB with `job`, `instance`, and other target labels.
5. Dashboards and alerting rules use PromQL to calculate **result age**, detect recent failures, or spot overdue runs.

After the job exits, the `.prom` file remains on disk. Subsequent scrapes continue receiving the same **last Gauge value**, paired with a **fresh sample timestamp**. This is expected behavior and precisely why **freshness** must be checked explicitly.

### 1.1. Responsibilities of Each Component

| Component | Responsibility | Example |
|---|---|---|
| Script/cron | Executes task and evaluates success/failure | `backup-orders.sh` |
| Textfile directory | Holds the latest metrics snapshot for local tasks | `/var/lib/node_exporter/textfile_collector` |
| Node Exporter | Reads `.prom` files and serves metrics with host metrics | `http://host-a:9100/metrics` |
| Prometheus Server | Scrapes exporter, writes TSDB, runs PromQL/rules | `scrape_configs` |
| Alertmanager | Processes, routes, and delivers notifications | Alerts after rules enter firing state |

**Do not** put `--collector.textfile.directory` inside `prometheus.yml`: it is a **Node Exporter startup flag**. In `prometheus.yml`, only declare the job scraping Node Exporter.

### 1.2. When Should You Choose the Textfile Collector?

**Well-suited for:**

- Maintenance or backup cron jobs **tied to a specific machine**.
- Measurements too expensive to re-execute on every scrape.
- Local checks such as RAID status, last package update, or file verification results.
- Snapshot data that does not justify its own HTTP server.

**Consider alternatives when:**

- A batch job is **service-level** rather than host-tied and moves across different workers: evaluate Pushgateway with explicit metric cleanup or emit metrics directly from the scheduler/controller.
- A service runs continuously: instrument `/metrics` directly with a client library.
- You need per-event/per-request history, stdout/stderr, or transaction IDs: use logs or tracing, never turn individual IDs into metric labels.
- Running in containers with ephemeral storage and no shared volume to Node Exporter: design mounts/ownership upfront rather than assuming container files appear automatically in the exporter.

Node Exporter distinguishes the textfile collector for **machine-tied metrics** from Pushgateway for **service-level metrics** in appropriate cases. Do not pick a mechanism based solely on how long a job runs.

## 2. Enabling the Textfile Collector and Configuring Scraping

### 2.1. On the Host Running Node Exporter

Create the directory (Linux example):

```bash
sudo install -d -m 0755 /var/lib/node_exporter/textfile_collector
```

In real environments, set permissions so **the job's user can write** and **Node Exporter's user can read**, while preventing untrusted users from tampering with files. You can assign a dedicated owner/group and tighter permissions than `0755`/`0644` where appropriate.

Start Node Exporter with the flag:

```bash
node_exporter \
  --collector.textfile.directory=/var/lib/node_exporter/textfile_collector
```

With systemd, containers, or a Kubernetes DaemonSet, add this flag to the actual startup configuration; the path must match **the path visible inside the Node Exporter process**. When job and exporter run in separate containers, mount the shared volume properly on both sides.

Initial check:

```bash
curl -fsS http://127.0.0.1:9100/metrics |
  grep '^node_textfile_'
```

A common self-monitoring collector metric:

```text
# HELP node_textfile_scrape_error 1 if there was an error opening or reading a file, 0 otherwise
# TYPE node_textfile_scrape_error gauge
node_textfile_scrape_error 0
```

When files are read cleanly, Node Exporter also emits `node_textfile_mtime_seconds{file="..."}` reflecting the **filesystem modification time**. Mtime does not automatically mean **the business job succeeded**.

### 2.2. On Prometheus

Excerpt of `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: node-exporter
    static_configs:
      - targets:
          - host-a:9100
          - host-b:9100
        labels:
          environment: production
```

The hostnames above are illustrative. Ensure DNS, networking, TLS, and auth work and targets serve `/metrics`. If service discovery and relabeling already exist for Node Exporter, reuse them rather than maintaining a static list.

## 3. `.prom` File Format and Timestamp Limits

A `backup_status.prom` file may contain:

```text
# HELP local_backup_last_completion_timestamp_seconds Unix time of the last completed backup run.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
# HELP local_backup_last_exit_code Exit code of the last completed backup run.
# TYPE local_backup_last_exit_code gauge
local_backup_last_exit_code 0
# HELP local_backup_duration_seconds Duration of the last completed backup run in seconds.
# TYPE local_backup_duration_seconds gauge
local_backup_duration_seconds 42
```

These values are **illustrative**, not real outputs. They follow **Prometheus text exposition format**:

- `# HELP` describes the metric; `# TYPE` declares the metric type.
- Samples have the form `metric_name{labels...} value`, with labels optional.
- Snapshots of completion time, status, and duration fit **Gauge**.
- Metric names should specify base units (`_seconds`, `_bytes`) and purpose, avoiding collisions with built-in Node Exporter metrics.
- Filenames must end in `.prom`, use UTF-8 encoding, valid label syntax, and LF (`\n`) line endings.
- Avoid emitting the same metric name and identical label set from multiple files; doing so causes duplicate or rejected metrics.

### 3.1. **Client-Provided Sample Timestamps Are Not Supported**

Prometheus text format generally supports explicit sample timestamps, yet **Node Exporter's textfile collector rejects trailing timestamps on samples**. **Wrong** example:

```text
local_backup_last_completion_timestamp_seconds 1765000000 1765000000000
```

The second number is a **client-side sample timestamp**, not an extra value. In Node Exporter's textfile collector, a file containing sample timestamps can be **rejected entirely**, setting `node_textfile_scrape_error` to `1`.

**Correct** example:

```text
# HELP local_backup_last_completion_timestamp_seconds Unix seconds of the last completed backup.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
```

Here:

| Element | Example value | Meaning |
|---|---|---|
| Gauge value | `1765000000` | Time the job **completed**, in Unix epoch **seconds** |
| TSDB sample timestamp | Assigned by Prometheus at scrape time | Time Prometheus **observed** the value in the file |

Prometheus may scrape every 15 seconds and record many points with the exact same value `1765000000`. That is **a snapshot of the last completion**, not a frozen-metric bug.

### 3.2. Why Use a Gauge?

A Unix timestamp is a state/point-in-time value, **not a cumulative count**. Use Gauges for timestamps, exit codes, and last run duration. A `_total` Counter fits a cumulative measurement **only if the job or durable store genuinely persists counter state across runs**. Never initialize a new Counter at `1` on every cron execution expecting a total run count: it resets on every invocation.

## 4. Designing Metrics Around Completion Status

A daily backup task needs to distinguish **completed**, **succeeded**, and **failed**:

| Metric | When updated | Question answered |
|---|---|---|
| `local_backup_last_completion_timestamp_seconds` | Every finished run that writes output | "When did the latest run finish?" |
| `local_backup_last_success_timestamp_seconds` | **Only** when the job truly succeeds | "How long since the last successful backup?" |
| `local_backup_last_exit_code` | Every finished run with a result | "What was the latest exit code?" |
| `local_backup_duration_seconds` | Every finished run with a result | "How long did the latest run take?" |
| `node_textfile_scrape_error` | Emitted by Node Exporter reading textfiles | "Did the collector encounter a file read/parse error?" |
| `node_textfile_mtime_seconds` | Emitted by Node Exporter per readable file | "When was the snapshot file last modified?" |

### 4.1. Example Across Consecutive Runs

| Run | Outcome | Completion | Success |
|---|---|---|---|
| Monday 01:00 | Succeeded | Updated | Updated |
| Tuesday 01:00 | Failed | **Updated** | **Keeps Monday's value** |
| Wednesday 01:00 | Scheduler did not trigger | **Unchanged** | **Unchanged** |

Looking only at `last_completion`, a newly finished failure can look "fresh and fine." Looking only at `last_success`, you see backups are overdue without knowing whether **the job ran and failed** or **the scheduler never ran**. Pairing both with exit code makes diagnosis clear.

**Success must reflect business criteria**, not merely a script returning cleanly: verify checksums, record counts, output files, or restore checks as appropriate. Never update `last_success` merely because a command exited `0` when the backup itself is incomplete.

### 4.2. Labels Should Not Identify Individual Runs

For per-machine jobs, Prometheus already attaches `instance` from the scrape target. You do not need a changing `host_id` label per run. You may add `task="backup"` when sharing a metric family across a **bounded list of tasks**, while avoiding `request_id`, `backup_id`, random file paths, or `timestamp` as labels.

Turning a timestamp into a **label** creates a brand-new time series on every run; storing the timestamp as a **Gauge value** updates the existing series cleanly and keeps cardinality minimal.

## 5. Why Must File Writes Be Atomic?

If a script writes directly to `backup_status.prom` while Node Exporter is reading it, the exporter can see:

- A newly truncated file before lines finish writing.
- A `# HELP` or `# TYPE` header missing its sample.
- A partial line or inconsistent metadata.
- Partial new state mixed with partial old state.

**Unsafe** example:

```bash
echo 'local_backup_last_exit_code 0' > /var/lib/node_exporter/textfile_collector/backup_status.prom
echo 'local_backup_duration_seconds 42' >> /var/lib/node_exporter/textfile_collector/backup_status.prom
```

Instead, do the following:

1. Create a temporary file **on the same filesystem**, with a name **not ending in `.prom`**.
2. Write the **complete metrics snapshot**, close the file, and grant Node Exporter read permission.
3. Rename the temp file to `*.prom` using an atomic rename.

Linux example:

```bash
out_dir=/var/lib/node_exporter/textfile_collector
tmp=$(mktemp "${out_dir}/.backup_status.XXXXXX")

{
  printf '# HELP local_backup_last_exit_code Exit code of last backup run.\n'
  printf '# TYPE local_backup_last_exit_code gauge\n'
  printf 'local_backup_last_exit_code %s\n' 0
} > "$tmp"

chmod 0644 "$tmp"
mv -f -- "$tmp" "${out_dir}/backup_status.prom"
```

Place the temp file on the **same filesystem** as the target directory because `mv` across filesystems degrades to **copy + delete**, losing atomicity. Never assume `/tmp` sits on the same filesystem as the textfile directory. Real scripts should include a `trap` to clean up temp files on error.

Atomic rename prevents the exporter from reading a **half-written file**; it does not equate to `fsync` durability across power loss or multi-file transactional updates. When strict durability is required, add appropriate sync guarantees.

## 6. Complete Bash Example: Running Backup and Writing Metrics

Suppose `/usr/local/bin/backup-orders` runs the real backup and returns nonzero whenever **success criteria fail**. This wrapper emits metrics after each completion:

```bash
#!/usr/bin/env bash
set -euo pipefail

metrics_dir="/var/lib/node_exporter/textfile_collector"
status_file="${metrics_dir}/backup_status.prom"
success_file="${metrics_dir}/backup_success.prom"

# Job needs write access; Node Exporter needs read access.
if [[ ! -d "$metrics_dir" || ! -w "$metrics_dir" ]]; then
  echo "Missing/unwritable directory: $metrics_dir" >&2
  exit 2
fi

tmp_status=""
tmp_success=""
cleanup() {
  if [[ -n "$tmp_status" ]]; then rm -f -- "$tmp_status"; fi
  if [[ -n "$tmp_success" ]]; then rm -f -- "$tmp_success"; fi
}
trap cleanup EXIT

started_at=$(date +%s)
exit_code=0

# Prevent set -e from exiting before failure metrics are emitted.
/usr/local/bin/backup-orders || exit_code=$?

finished_at=$(date +%s)
duration_seconds=$((finished_at - started_at))

# Status file: always updated when the job finishes, even on failure.
tmp_status=$(mktemp "${metrics_dir}/.backup_status.XXXXXX")
{
  printf '%s\n' '# HELP local_backup_last_completion_timestamp_seconds Unix seconds when backup last completed.'
  printf '%s\n' '# TYPE local_backup_last_completion_timestamp_seconds gauge'
  printf 'local_backup_last_completion_timestamp_seconds %s\n' "$finished_at"

  printf '%s\n' '# HELP local_backup_last_exit_code Exit status of last completed backup.'
  printf '%s\n' '# TYPE local_backup_last_exit_code gauge'
  printf 'local_backup_last_exit_code %s\n' "$exit_code"

  printf '%s\n' '# HELP local_backup_duration_seconds Duration of last completed backup in seconds.'
  printf '%s\n' '# TYPE local_backup_duration_seconds gauge'
  printf 'local_backup_duration_seconds %s\n' "$duration_seconds"
} > "$tmp_status"

chmod 0644 "$tmp_status"
mv -f -- "$tmp_status" "$status_file"
tmp_status=""

# Success file: ONLY updated when backup succeeds.
if (( exit_code == 0 )); then
  tmp_success=$(mktemp "${metrics_dir}/.backup_success.XXXXXX")
  {
    printf '%s\n' '# HELP local_backup_last_success_timestamp_seconds Unix seconds when backup last succeeded.'
    printf '%s\n' '# TYPE local_backup_last_success_timestamp_seconds gauge'
    printf 'local_backup_last_success_timestamp_seconds %s\n' "$finished_at"
  } > "$tmp_success"

  chmod 0644 "$tmp_success"
  mv -f -- "$tmp_success" "$success_file"
  tmp_success=""
fi

exit "$exit_code"
```

**Applicability conditions:** uses Bash and standard Unix utilities; directory must exist with proper permissions; the backup command must exist and return an exit code matching real business success. All commands are written for Linux hosts; do not run verbatim in Windows PowerShell.

### 6.1. Files After a Successful Run

```text
# HELP local_backup_last_completion_timestamp_seconds Unix seconds when backup last completed.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
# HELP local_backup_last_exit_code Exit status of last completed backup.
# TYPE local_backup_last_exit_code gauge
local_backup_last_exit_code 0
# HELP local_backup_duration_seconds Duration of last completed backup in seconds.
# TYPE local_backup_duration_seconds gauge
local_backup_duration_seconds 42
```

And `backup_success.prom`:

```text
# HELP local_backup_last_success_timestamp_seconds Unix seconds when backup last succeeded.
# TYPE local_backup_last_success_timestamp_seconds gauge
local_backup_last_success_timestamp_seconds 1765000000
```

If a later run fails, `backup_status.prom` gets the new completion timestamp, `last_exit_code != 0`, and new duration, while **backup_success.prom preserves the previous timestamp**. If the very first run fails, the success file **may not exist yet**.

### 6.2. Limitations of the Wrapper

1. Each file is atomically renamed **independently**; the two files do not update in one transaction. A scrape hitting the exact microsecond in between can observe the new status with the old success timestamp, or vice versa. Never couple two files assuming atomic cross-file snapshots.
2. If the scheduler never fires, the job is killed, or the host loses power **before writing files**, old snapshots remain on disk. You must configure alerts for **overdue completion/success**.
3. Two **overlapping** runs can overwrite files out of order. Use `flock`, systemd timer locking, or scheduler concurrency policies so only one instance runs at a time.
4. If writing metrics fails, the backup may succeed while metrics stay stale; inspect wrapper exit codes, logs, and file freshness.
5. Host clocks must stay accurate. Timestamps from `date +%s` are compared against Prometheus's `time()`; NTP skew can yield negative ages or false alerts.
6. `duration_seconds` above has 1-second resolution; for sub-second tasks, use higher-resolution timing, preferably a monotonic clock.

### 6.3. Example Cron Schedule

```cron
0 1 * * * /usr/local/bin/run-backup-with-metrics.sh
```

This runs daily at 01:00 in system timezone. The scheduler must run under a user with appropriate permissions and **never write sensitive info into metrics**. When using systemd timers, Kubernetes CronJobs, or other schedulers, verify missed-run, retry, and overlapping-run policies.

## 7. Checking Whether Node Exporter Read the File Properly

### 7.1. Checking on the Host

After running the wrapper:

```bash
ls -l /var/lib/node_exporter/textfile_collector/*.prom

curl -fsS http://127.0.0.1:9100/metrics |
  grep -E '^(local_backup_|node_textfile_)'
```

If valid, Node Exporter's response includes `local_backup_*` alongside collector self-metrics. If missing, check in order:

1. Is Node Exporter running with `--collector.textfile.directory` pointing to the **exact directory**?
2. Does the target filename end with `.prom` rather than `.tmp`, `.prom.tmp`, or `.txt`?
3. Does the Node Exporter process have permission to list the directory and read the file? Inside containers, is the path mounted into the exporter?
4. Is the payload valid Prometheus text exposition without client sample timestamps, with valid metric names and metadata?
5. Does `node_textfile_scrape_error` or Node Exporter logs report an error?

### 7.2. Textfile Collector Self-Monitoring Metrics

```promql
node_textfile_scrape_error{job="node-exporter"}

node_textfile_mtime_seconds{job="node-exporter"}
```

| Metric | Meaning | Do not misinterpret |
|---|---|---|
| `node_textfile_scrape_error` | `1` if collector encountered an error opening or parsing a file/directory; `0` otherwise | `0` **does not** mean the backup succeeded or the file is fresh |
| `node_textfile_mtime_seconds{file="..."}` | Modification time of a successfully read `.prom` file, in Unix seconds | Mtime is **when the filesystem changed**, not always when the business task succeeded |
| `up{job="node-exporter"}` | `1` when Prometheus successfully scraped Node Exporter | `up=1` does not confirm cron ran, files updated, or tasks passed |

Notably, `node_textfile_scrape_error=1` may be caused by **a single bad file** in the directory while metrics from other valid files still appear. Inspect exporter logs and all files to find the culprit; rejected files typically stop updating their `node_textfile_mtime_seconds` series.

### 7.3. Mtime Differs from Business Completion Timestamp

```promql
# Status file age (seconds), when file label matches path inside exporter
time() - node_textfile_mtime_seconds{
  job="node-exporter",
  file=~".*/backup_status[.]prom"
}

# Age of last successful backup
time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter"
}
```

When a job runs and **fails**, `backup_status.prom` updates to a fresh mtime while `backup_success.prom` keeps the old success timestamp. Thus a **recent mtime** on the status file never proves backups are healthy. Furthermore, if files are copied during a restore or migration, mtime can look brand new even though the metrics inside are stale.

For tasks with clear completion milestones, trust the Gauge timestamp emitted by **the job logic itself**, rather than relying solely on file mtime.

## 8. PromQL Queries: Is Data Fresh and Successful?

Assume the backup is scheduled **every 24 hours**. Leaving buffer for execution duration, scheduler jitter, and scrape delay, we pick a **26-hour** threshold. This is illustrative; production thresholds must align with real SLAs.

### 8.1. Age of Last Success

```promql
time() - local_backup_last_success_timestamp_seconds{job="node-exporter"}
```

`time()` returns current Unix timestamp in seconds at query evaluation time. Subtracting the **Gauge timestamp value** gives elapsed seconds:

```promql
time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter"
} > 26 * 3600
```

When the metric exists and the last success is older than 26 hours, the expression returns the offending series. This is the right way to alert on a timestamp stored **as a value**, instead of calling `timestamp(local_backup_last_success_timestamp_seconds)`: the `timestamp()` function returns when **Prometheus scraped the sample**, which stays fresh on every scrape even if the job stopped running.

### 8.2. Age of Last Completion

```promql
time() - local_backup_last_completion_timestamp_seconds{
  job="node-exporter"
} > 26 * 3600
```

If the job never ran, was killed before writing files, the scheduler broke, or the process hung, `last_completion` keeps its stale value and alerts once overdue (as long as the series remains exposed). Never guess the root cause from this expression alone.

### 8.3. Outcome of Last Run

```promql
local_backup_last_exit_code{job="node-exporter"} != 0
```

Any nonzero value shows the last completed run failed. Because this is a state Gauge, **never apply `rate()`**. If the job has never written metrics, this returns an empty vector rather than alerting.

### 8.4. Handling **Missing Metrics**

A common monitoring mistake is writing only a timestamp-age rule. If a host has never succeeded at backing up, `last_success` may **not be emitted at all**, so `time()-last_success > threshold` evaluates to **no series** instead of firing.

Assuming **every host in `job="node-exporter"` is required to run backups**, use:

```promql
up{job="node-exporter"} == 1
unless on (job, instance)
local_backup_last_success_timestamp_seconds{job="node-exporter"}
```

`unless` keeps `up` series of successfully scraped targets that **lack** a matching `(job, instance)` `last_success` series. This catches hosts that have never reported a successful backup. If only a subset of hosts run backups by design, **filter strictly to required hosts** via a `role` label or separate scrape job; otherwise non-backup hosts will false-alarm.

For a single specific target, you can use:

```promql
absent(local_backup_last_success_timestamp_seconds{
  job="node-exporter",
  instance="host-a:9100"
})
```

`absent()` signals when no matching series exists. It does not verify whole-fleet inventory if hosts can disappear from service discovery.

### 8.5. Collector Error vs. Prometheus Scrape Error

```promql
node_textfile_scrape_error{job="node-exporter"} != 0

up{job="node-exporter"} == 0
```

- **Collector error:** Node Exporter still serves valid HTTP scrapes, yet one `.prom` file failed to open or parse. Business metrics may be missing.
- **Node Exporter unreachable:** Prometheus received no valid response due to network, port, auth, TLS, timeout, or stopped exporter.
- **Target disappeared from discovery:** the `up` series turns stale and disappears from instant queries. Pair with expected host inventory or independent scheduler/infra checks.

To avoid one root cause triggering redundant alerts, configure Alertmanager inhibition/routing without removing the underlying diagnostic signals.

## 9. Example Alerting Rules

Place rules in a dedicated file such as `/etc/prometheus/rules/local-backup.yml` and reference it under `rule_files` in `prometheus.yml`:

```yaml
groups:
  - name: local-backup.rules
    interval: 30s
    rules:
      - alert: LocalBackupLastRunFailed
        expr: local_backup_last_exit_code{job="node-exporter"} != 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Latest backup failed on {{ $labels.instance }}"
          description: "Check job logs and actual exit status."

      - alert: LocalBackupNoRecentCompletion
        expr: |
          time() -
          local_backup_last_completion_timestamp_seconds{job="node-exporter"}
          > 26 * 3600
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "No recent backup completion seen on {{ $labels.instance }}"

      - alert: LocalBackupNoRecentSuccess
        expr: |
          time() -
          local_backup_last_success_timestamp_seconds{job="node-exporter"}
          > 26 * 3600
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Last successful backup is overdue: {{ $labels.instance }}"

      - alert: LocalBackupNeverReportedSuccess
        expr: |
          up{job="node-exporter"} == 1
          unless on (job, instance)
          local_backup_last_success_timestamp_seconds{job="node-exporter"}
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "No backup success ever reported from {{ $labels.instance }}"

      - alert: NodeTextfileCollectorError
        expr: node_textfile_scrape_error{job="node-exporter"} != 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Node textfile collector read error on {{ $labels.instance }}"

      - alert: NodeExporterUnreachable
        expr: up{job="node-exporter"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Cannot scrape Node Exporter {{ $labels.instance }}"
```

**Assumption to adapt to your infrastructure:** every `node-exporter` target in this job **must run daily backups**. Otherwise, filter by a target label like `role` or create a dedicated scrape job solely for backup nodes. The 26-hour threshold also assumes a 24-hour schedule with a 2-hour buffer.

### 9.1. What These Rules Can Miss

- If `last_completion`/`last_success` never existed, age-comparison rules emit no series; add absence checks against expected targets.
- If Node Exporter is **removed from service discovery**, even `up==0` vanishes. Maintain target inventory and independent infrastructure/scheduler monitoring.
- If the backup host's clock skews, comparing `time()` against the Gauge can turn negative, drift widely, or fire falsely; enforce NTP sync.
- If a task runs very long, `last_completion` alone does not tell whether it is currently running. Add `last_start_timestamp_seconds` or use scheduler metrics to tell "running" apart from "never started."
- When Node Exporter hits read errors, business metrics may disappear; keep the `node_textfile_scrape_error` alert alongside business rules.
- If old files are restored after a host rebuild, an old success timestamp does not prove current backups are valid; pair with durable state and verification checks.

### 9.2. Validating the Rules File

```bash
promtool check rules /etc/prometheus/rules/local-backup.yml
```

Once loaded via `rule_files` and Prometheus reloads/restarts cleanly, inspect **Rules/Alerts** in the UI and test scenarios in the lab. `for: 10m` requires the condition to persist across evaluation cycles—it does not mean Prometheus waits until cron time to evaluate rules.

## 10. Multiple Tasks, Multiple Hosts, and Metric Lifecycle

### 10.1. Suggested File Layout

```text
/var/lib/node_exporter/textfile_collector/
  backup_status.prom
  backup_success.prom
  certificate_check.prom
  filesystem_audit.prom
```

Each file should own clearly named metric families. If two files emit the same metric name with identical labels, duplication or scrape errors occur. **Never treat a textfile as a multi-writer database**; when multiple jobs share one file, use a single sequential aggregator process or locking.

When **permanently retiring** a job, remove its `.prom` file as part of decommissioning and update alerts/host inventory. Leaving old files behind keeps Node Exporter publishing the old snapshot, triggering stale-age alerts. Conversely, never delete a `.prom` file simply to silence a failing job.

### 10.2. Shared Metric with a Bounded `task` Label

If appropriate, standardize multiple tasks under one metric with a `task` label:

```text
# HELP local_task_last_success_timestamp_seconds Unix time of last successful task run.
# TYPE local_task_last_success_timestamp_seconds gauge
local_task_last_success_timestamp_seconds{task="backup"} 1765000000
local_task_last_success_timestamp_seconds{task="certificate_check"} 1764990000
```

Do this only when `task` has a small, stable, owned value set. Never put `backup_id`, `user_id`, `request_id`, or per-run timestamps into labels; they create unbounded time series and bloat TSDB cardinality.

### 10.3. Jobs Moving Across Hosts

Suppose a scheduler moves a logical job from `host-a` to `host-b`:

- The old `.prom` file on `host-a` still exists and keeps reporting the old timestamp.
- `host-b` starts emitting metrics for the same task under a different `instance` label.
- `max()` or `sum()` across both hosts does not automatically prove service-level health is right; you must track **which host owns the job**.

When a job's lifecycle is not host-bound, emit metrics from the scheduler/controller or Pushgateway with explicit cleanup policies instead of treating a host's textfile collector as the sole source of truth.

With two HA Prometheus replicas scraping the same Node Exporter, each TSDB stores independent samples. When querying through a unified backend, configure **HA deduplication** to avoid duplicate series—and never sum two Gauge timestamps.

## 11. Common Pitfalls

| Symptom | Possible causes | How to check |
|---|---|---|
| `.prom` file exists yet metric is missing | Collector not enabled or pointing to wrong directory | Check process flags, mounts, permissions, and `/metrics` |
| `node_textfile_scrape_error=1` | Parse error, unreadable file, or client-side timestamp | Inspect exporter logs and raw files; do not stop at HTTP 200 |
| `up=1` yet backup is overdue | Node Exporter serves HTTP even when cron stopped | Query `time()-last_success` and `time()-last_completion` |
| Failed run updates success timestamp | Script updates success unconditionally | Write success file only when backup genuinely succeeds |
| Job never ran and no alert fired | Rules only compare existing metrics | Add `absent`/`unless` against expected hosts |
| Intermittent parse errors during job runs | Writing directly to `.prom` file | Write temp file on same filesystem, then rename atomically |
| Metrics appear to "jump backward" | Overlapping runs; older run overwrites later | Enforce locking or scheduler concurrency limits |
| File exists on host yet container exporter misses it | Volume not mounted or wrong container path | Verify mounts and read permissions inside exporter namespace |
| Collector error 0 yet business check failed | Valid exposition syntax with nonzero exit code | Separate collector health from business outcome metrics |
| Fresh mtime despite stale `last_success` | Status file updated by failed run or file copied | Trust job-emitted business success timestamp over mtime |
| Data vanishes after job config change | Metric relabeling dropped metric or wrong selector | Check target, query, labels, and relabeling |
| Decommissioned job still emits metrics | Leftover `.prom` file not cleaned up | Clean up cleanly on decommission and update rules/alerts |

### 11.1. Effective Troubleshooting Sequence

1. **Scheduler/job:** did the job run, what were its exit status, logs, concurrency lock, and success criteria?
2. **File:** `.prom` extension, correct directory, encoding, HELP/TYPE, Gauge values, no sample timestamps, atomic rename?
3. **Node Exporter:** collector flag, file/volume permissions, `node_textfile_scrape_error`, logs, `/metrics` response?
4. **Prometheus:** target `up`, `job`/`instance` labels, dropped by metric relabeling?
5. **PromQL/rules:** selector matches host, missing-metric handling, schedule-aligned freshness threshold, timezone, clock skew?
6. **Grafana/Alertmanager:** data source has metric, rules loaded, routing/inhibition not suppressing alerts?

If the metric is absent from Node Exporter's `/metrics`, tweaking Grafana will never fix the source.

## 12. Hands-On Lab: Monitoring a Daily Backup on One Host

**Context:** `host-a` runs `backup-orders` daily at 01:00; Prometheus scrapes Node Exporter every 15 seconds. Each backup has a start time, completion time, exit code, and business validation checks.

### 12.1. Execution Steps

1. Create the textfile directory and start Node Exporter with `--collector.textfile.directory`.
2. Configure scraping for `host-a:9100` in Prometheus and confirm `up=1`.
3. Run the Bash wrapper from Section 6, substituting a **successful** test command in the lab.
4. Inspect `backup_status.prom`, `backup_success.prom`, and all 4 `local_backup_*` metrics on `/metrics`.
5. Run again with a simulated **failing** command; verify `last_completion` updates, `last_exit_code != 0`, and `last_success` stays unchanged.
6. Pause the scheduler (lab only), shorten freshness thresholds temporarily, and observe the "no recent completion" alert condition.
7. Deliberately introduce a syntax error into one `.prom` file to verify `node_textfile_scrape_error`, then restore it.
8. Delete the success file in the lab to test `absent`/`unless`; never perform that deletion in live production.

### 12.2. Queries to Record

```promql
local_backup_last_exit_code{
  job="node-exporter",instance="host-a:9100"
}

time() - local_backup_last_completion_timestamp_seconds{
  job="node-exporter",instance="host-a:9100"
}

time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter",instance="host-a:9100"
}

node_textfile_scrape_error{
  job="node-exporter",instance="host-a:9100"
}
```

### 12.3. Expected Results

| Scenario | Completion | Success | Exit code / collector |
|---|---|---|---|
| Backup succeeded | Updated | Updated | `exit_code=0`, collector healthy |
| Backup failed | Updated | Keeps old value | `exit_code!=0`, collector still healthy |
| Scheduler did not run | Unchanged | Unchanged | Exit code retains old value, both timestamp ages rise |
| Status file parse error | May lose current status metrics | Success file may still parse | `node_textfile_scrape_error=1` |
| Node Exporter unreachable | No new samples | No new samples | `up=0` while target remains present |

### 12.4. Self-Check Questions

**Q1.** Why can a short-lived cron job be monitored by Prometheus through Node Exporter?

**Answer:** The job writes metrics to a `.prom` file before exiting; Node Exporter stays running and serves the file snapshot when Prometheus scrapes.

**Q2.** Does `local_backup_last_success_timestamp_seconds 1765000000` attach a client-side sample timestamp?

**Answer:** No. That number is the **Gauge value**. Prometheus assigns the sample timestamp at scrape time.

**Q3.** Why not emit `local_backup_last_success_timestamp_seconds 1765000000 1765000000000`?

**Answer:** The second number is a client-side sample timestamp. The textfile collector **does not support it** and may reject files containing it.

**Q4.** Should a failed backup refresh `last_success`?

**Answer:** No. Update only `last_completion`, `last_exit_code`, and `duration`; leave the success timestamp untouched so overdue alerts trigger.

**Q5.** Why should temporary-file renaming happen on the same filesystem?

**Answer:** Atomic rename guarantees Node Exporter sees either the complete old snapshot or the complete new snapshot, never a half-written file.

**Q6.** Do `node_textfile_scrape_error=0` and `up=1` prove the backup job succeeded?

**Answer:** No. Those reflect HTTP scrape and collector file-reading health, not backup outcome. Check success age and exit code.

**Q7.** If the success file has never been created, does `time()-last_success > 26*3600` fire automatically?

**Answer:** No. A missing metric produces an empty vector; pair it with `absent()` or `unless` against expected targets.

**Q8.** Is a job migrating across hundreds of ephemeral workers a good default fit for the textfile collector?

**Answer:** Usually not. You would have to manage shared volumes, job lifecycle, and cleanup; if the job is **service-level** rather than host-tied, consider scheduler/controller metrics or Pushgateway with proper lifecycle policies.

**Completion criteria:** emit completion timestamps as Gauges without client-side sample timestamps; write `.prom` files safely; separate completion from success; write alerts for failure, staleness, and missing metrics; and understand the machine-tied scope of the textfile collector.

## 13. Key Takeaways

- **Node Exporter's textfile collector** reads `*.prom` files for machine-tied metrics. Jobs write files, the exporter serves HTTP, and Prometheus scrapes the exporter.
- For tasks with clear completion milestones, store **Unix epoch seconds as a Gauge value**. **Never** append client-side sample timestamps: Node Exporter's textfile collector rejects them.
- Track at least `last_completion`, `last_success`, and `last_exit_code` to tell "never ran" apart from "ran and failed." **Failures must never refresh the success timestamp**.
- **Write to a temp file and rename atomically** on the same filesystem; prevent overlapping runs and verify exporter read permissions.
- `node_textfile_scrape_error=0` and `up=1` do not prove task success. `node_textfile_mtime_seconds` tracks file mtime, not business completion time.
- Alerts must cover **last success/completion age, outcome, missing metrics, collector errors, and scrape failures**, scoped strictly to hosts expected to run the job.
- Control labels, avoiding new series per request/file/run; clean up retired files and put detailed execution history in logs/tracing.

## References

- [Prometheus Node Exporter — Textfile Collector](https://github.com/prometheus/node_exporter#textfile-collector): `--collector.textfile.directory` flag, `*.prom` files, atomic writes, machine-tied scope, and client-side timestamp restriction.
- [Node Exporter — textfile collector source](https://github.com/prometheus/node_exporter/blob/master/collector/textfile.go): file parsing, sample timestamp rejection, `node_textfile_mtime_seconds`, and `node_textfile_scrape_error`.
- [Prometheus Python client — Writing to textfile](https://github.com/prometheus/client_python/blob/master/docs/content/exporting/textfile.md): `CollectorRegistry`, `write_to_textfile()`, and atomic file output.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, base units, and cardinality control.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): text format syntax and HELP/TYPE metadata.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `time()`, `absent()`, and handling missing series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, and annotations.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): comparing machine-tied batch metrics with service-level batch jobs.