# Monitoring Readiness, Process Status, and Host Resources

> **Chapter:** Operational Monitoring. **Scope:** Determining whether InfluxDB is running, ready to serve, whether the process is stable, and whether the host has sufficient resources. This lesson focuses on health/readiness endpoints, process/service supervisors, CPU, memory, disk, I/O, network, and internal metrics; using Telegraf to collect and store them in an independent monitoring system. Endpoints are distinguished across InfluxDB OSS 2.x, InfluxDB 3 Core, Enterprise, and Cloud. The emphasis is on availability and infrastructure observability; it does not go deep into query tuning or full dashboard design.

## 1. Why Is Multi-Layer Monitoring Necessary?

A running `influxd` or `influxdb3` process does not prove that InfluxDB is ready to accept writes. The HTTP server may respond while storage has not finished initializing; the health endpoint may return OK while applications still cannot write due to an invalid token permission, a missing bucket/database, or a full filesystem. Conversely, slow queries may stem from insufficient CPU, memory, disk IOPS on the host, or external object storage.

Operational monitoring must answer different questions:

1. **Process:** Does the process exist, is it restarting repeatedly, and is it consuming abnormal CPU/memory?
2. **Service:** Does systemd/Windows Service/container runtime report the service as running?
3. **Liveness:** Does the InfluxDB HTTP endpoint respond?
4. **Readiness:** Has InfluxDB completed startup and can it receive traffic?
5. **Functional availability:** Can a real client authenticate, write, and read data with the required permissions?
6. **Host resources:** Do CPU, RAM, swap, filesystem, inodes, disk I/O, and network still have sufficient headroom?
7. **Internal workload:** Does InfluxDB show signs of increasing HTTP, query/write, compaction, WAL, GC, or backlog errors?

No single signal answers all of these questions. A process may be alive while the service is not listening on its port; `/ping` may respond without testing an actual query path; low host CPU does not rule out high disk latency.

### 1.1. Layered Monitoring Model

```mermaid
flowchart TD
    A[Host / VM / Container] --> B[Process and service manager]
    A --> C[CPU, RAM, disk, I/O, network]
    B --> D[InfluxDB HTTP endpoints]
    D --> E[Health / readiness / ping]
    D --> F[Internal Prometheus metrics]
    C --> G[Telegraf host inputs]
    E --> H[Telegraf HTTP response probe]
    F --> I[Telegraf Prometheus input]
    G --> J[Independent monitoring backend]
    H --> J
    I --> J
    J --> K[Dashboards and alerts]
    L[Synthetic read/write probe] --> D
    L --> J
```

### 1.2. Distinguishing Liveness, Readiness, and Functional Probes

| Check Type | Question | Example | Action on Failure |
|---|---|---|---|
| Process liveness | Is the process still running? | PID, service state, container state | Check crash/restart, logs, and exit code |
| HTTP liveness | Is the HTTP server responding? | `/ping` or `/health` depending on edition | Report service unreachable; avoid restarting over a brief network glitch |
| Readiness | Should traffic be routed to this node? | `/ready` when supported by the product | Keep node out of the load balancer until ready |
| Functional probe | Can a real client read/write? | Write a test point and query it back | Check auth, resources, storage, query path |
| Resource telemetry | Does the host still have capacity? | CPU, memory, filesystem, I/O | Alert before resources are exhausted |

Liveness and readiness are typically used by systemd watchdogs, container orchestrators, or load balancers. Functional probes generally run slower and require dedicated credentials/permissions; they should not write data every second if doing so adds load or generates excessive test data.

## 2. Health Endpoints by Version and Edition

Endpoints differ across product generations. Identify the product and version before configuring probes; if an endpoint is not supported by the edition, `404` does not mean the server is dead.

| Product | Liveness / Status | Readiness | Internal Metrics | Notes |
|---|---|---|---|---|
| InfluxDB OSS 1.x | `GET /ping` typically returns `204`; v1.8+ has v2-style `GET /health` | No OSS 2.x-equivalent readiness API | `/debug/vars` and version/config-dependent metrics | Do not use v2 CLI commands to infer v1 behavior |
| InfluxDB OSS 2.x | `GET /ping` returns `204`; `GET /health` returns `200` healthy or `503` unhealthy | `GET /ready`: `200` when ready, `503` when starting/shutting down | `GET /metrics` Prometheus text | `/health` and `/ready` were improved in 2.10; check `health-auth-mode` |
| InfluxDB Cloud (TSM/v2) | `GET /ping` returns `204` | No self-managed process/host | Rely on Cloud UI, usage, and provided APIs | Managed service; no access to host filesystem/process CPU |
| InfluxDB 3 Core | `GET /health` and `GET /api/v1/health` return `OK` when service is running; `GET /ping` returns version/process info | Starting in Core 3.10.0, `GET /ready` returns `200` when object storage is reachable, `503` when not; older versions lack this endpoint | `GET /metrics` Prometheus-compatible | Server-information API lists health/ping/metrics; `/ready` was added in 3.10.0 release notes. Use GET for `/ping`, not HEAD |
| InfluxDB 3 Enterprise | `GET /health`, `GET /api/v1/health`, `GET /ping` | Starting in Enterprise 3.10.0, `GET /ready` returns `200` when object storage is reachable, `503` when not | `GET /metrics` Prometheus-compatible | Health/ping/metrics use system tokens or admin tokens depending on permissions |
| InfluxDB 3 Cloud | `GET /ping` to check reachability and version | No documented public readiness endpoint; `/health` returns `404` | Do not assume customer-facing host metrics endpoints exist | Use Admin UI instance state/usage and synthetic probes from the client network |

### 2.1. InfluxDB OSS 2.x: /ping, /health, /ready, /metrics

For OSS 2.x, the four endpoints serve distinct purposes:

- `GET /ping`: checks whether the instance responds. Returns HTTP `204 No Content` when available; suitable for simple uptime probes.
- `GET /health`: returns JSON containing `pass`/`fail` status, build information, and checks; HTTP `200` when healthy, `503` when unhealthy.
- `GET /ready`: checks whether the instance is ready to accept requests. HTTP `200` when ready; HTTP `503` while still starting or shutting down. The response may list unmet readiness gates.
- `GET /metrics`: exports internal metrics in Prometheus exposition format.

Example check on the host running InfluxDB:

```bash
curl --silent --show-error --fail http://127.0.0.1:8086/ping
curl --silent --show-error --fail http://127.0.0.1:8086/health
curl --silent --show-error --fail http://127.0.0.1:8086/ready
curl --silent --show-error \
  --header "Authorization: Bearer $INFLUX_METRICS_TOKEN" \
  http://127.0.0.1:8086/metrics | head
```

If the server enables HTTPS or requires authentication, replace the URL with HTTPS and add an Authorization header with the issued token. Do not use options that skip TLS verification to bypass certificate errors in production; install the proper CA for the client.

`/metrics` can be disabled via the `metrics-disabled` configuration option. If the endpoint is missing, verify the server version and configuration before treating it as a process failure.

#### Protecting Health Information Since InfluxDB 2.10

InfluxDB OSS 2.10 introduces `health-auth-mode`. When set to `required`, callers without operator permission can still use `/health` and `/ready` to inspect the HTTP status, but the response body is stripped: check messages, measure groups, version, and commit are omitted. This is useful because startup failure messages can expose raw errors and filesystem paths.

`hardening-enabled` also affects how `health-auth-mode = auto` restricts details. HTTP status codes remain unchanged, so unauthenticated probes can still rely on status codes for liveness/readiness.

The `startup-error-linger` option in 2.10+ keeps `/health` and `/ready` serving after a startup failure so operators have time to retrieve error details before the process exits. The default value is `0`; it can be set up to `30m`. Only increase this value when diagnosing overly fast container/orchestrator restarts, not as a fix for startup failures.

### 2.2. InfluxDB 3 Core: Health, Ping, and Versioned Readiness

InfluxDB 3 Core documents:

- `GET /health` and `GET /api/v1/health`: return `OK` if the service is running; do not return version info.
- `GET /ping`: returns JSON containing `version`, `revision`, `process_id`, and build/version headers. Must use `GET`; `HEAD /ping` returns `404`.
- `GET /metrics`: returns metrics in Prometheus format.
- Starting in Core 3.10.0, `GET /ready` returns `200 OK` when the server can access object storage and `503 Service Unavailable` when it cannot. Older Core versions do not have this endpoint.

Server-information endpoints (`/health`, `/ping`, `/metrics`) require authentication by default when Core starts with auth enabled. The v3 API uses Bearer tokens. For `/ready` from 3.10.0 onward, apply the auth policy of the deployed build; include a Bearer token in probes when the server requires authentication:

```bash
curl --request GET \
  "https://localhost:8181/health" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

curl --request GET \
  "https://localhost:8181/ping" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

curl --request GET \
  "https://localhost:8181/metrics" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

# Core 3.10.0+ only
curl --request GET \
  "https://localhost:8181/ready" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"
```

Core's `/health` only confirms that the service is running. It does not replace a query/write probe. `/ready` was added in Core 3.10.0 to check object-storage readiness; do not configure this endpoint for Core versions older than 3.10.0.

Core uses operator/named admin tokens rather than system-scoped resource tokens like Enterprise. If a token must be used to scrape `/metrics` or call `/health` (and `/ready` from Core 3.10.0+), store the token in a secret store and restrict network access to the endpoints; do not embed admin tokens in dashboards or source code.

### 2.3. InfluxDB 3 Enterprise: Health, System Tokens, and Object Storage Readiness

Enterprise supports `/health`, `/ping`, and `/metrics`. When authentication is enabled:

- `/health` requires a token with `system:health:read` permission or an admin token.
- `/ping` requires a token with `system:ping:read` permission or an admin token.
- `/metrics` requires system metrics permission or an admin token.
- Database-scoped tokens such as `db:telemetry:read` do not have permission to call `/health` or `/ping`; the server returns `403`.

Create a read-only system token for health:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "monitoring-health" \
  --expiry 90d
```

Create a separate token for metrics:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "monitoring-metrics" \
  --expiry 90d
```

And a separate token for ping/version:

```bash
influxdb3 create token \
  --permission "system:ping:read" \
  --name "monitoring-ping" \
  --expiry 90d
```

Store each token in a secret manager; the token string is shown only at creation time. System tokens are read-only and do not grant database read/write permissions. `--expiry 90d` is a policy example; replace it with the lifetime defined by your organization.

Starting in InfluxDB 3.10.0, `GET /ready` is available in Core and Enterprise, returning `200 OK` when the server can access object storage and `503 Service Unavailable` when it cannot. This is an important signal for load balancers/orchestrators because the process can be running while object storage is unavailable. Verify the auth policy for the exact deployed build; do not use a database token as a substitute for a system health token on `/health` and `/ping` in Enterprise.

### 2.4. InfluxDB Cloud: Using Supported Endpoints

InfluxDB 3 Cloud does not support `/health`; requests to `/health` return `404`. Use `GET /ping` to check instance reachability and retrieve version/build metadata. `HEAD /ping` is also invalid on this endpoint; use GET.

Cloud is a managed service. Users do not directly monitor PIDs, RSS, host CPU, filesystems, or disk IOPS of the nodes running the service. Use:

- Instance state and usage in the InfluxDB 3 Cloud Admin UI.
- The `/ping` API from the application network; the endpoint requires authentication by default, using a Cloud-issued Bearer token.
- Example:

  ```bash
  curl --request GET \
    "https://<CLOUD_HOST>/ping" \
    --header "Authorization: Bearer $INFLUX_CLOUD_TOKEN"
  ```

- Telegraf or a blackbox probe from the client network to measure DNS, TLS, connectivity, HTTP status, and response time.
- Synthetic write/query with a database token having appropriate permissions.
- The Overview in the Admin UI displays compute resources provisioned per component, CPU/memory per component, ingest/query rates, storage used, and object-storage request counts. Object-storage request counts are not the application's HTTP API request counts. These are managed-service telemetry, not host PIDs, filesystems, or disk I/O.

Do not set up alerts for host disk or process restarts on Cloud nodes if customers do not have that data; monitor service-level signals and contact the provider when infrastructure investigation is needed.

## 3. Functional Read/Write Checks Beyond Health Endpoints

A health endpoint is a cheap check, but it does not prove that the application path works. A functional probe needs to traverse the same network path, DNS, TLS, authentication, database/bucket, and query engine used by the application.

### 3.1. Synthetic Write/Read

Design a dedicated database/bucket for monitoring probes:

- A clear name such as `ops_probe` or `monitoring`.
- A dedicated token scoped to write and read only that test resource.
- Short retention so probe data does not accumulate indefinitely.
- A fixed measurement, for example `availability_probe`.
- Low-cardinality tags: `probe_name`, `environment`, `region`.
- Fields representing the test value and check ID; do not put timestamps or dynamic PIDs into tags.

Check workflow:

1. Write a point with the current timestamp.
2. Query the written point back over a short time window.
3. Verify that the read value matches the sent value.
4. Record write latency, query latency, and outcome.
5. If governed by policy, clean up old test data via retention.

Do not run write/read probes too frequently. For most systems, a 30–60 second interval is a reasonable starting point; adjust according to SLA and load. Probes should not consume a significant share of the write/query workload.

### 3.2. Why Separate Health and Functional Probes?

| Health Probe | Functional Probe |
|---|---|
| Low overhead, usually calls only an internal endpoint | Performs real writes/queries |
| Checks service/process readiness | Checks the end-to-end application path |
| Can use a read-only system token | Requires a token with write/read permissions on the test bucket/database |
| Suitable for probing every few seconds | Should run less frequently with explicit timeouts |
| Does not prove application permissions are correct | Detects broken tokens, buckets/databases, or query paths |

If `/health` returns `200` but synthetic write/read fails, do not immediately conclude the process is dead. Classify failures across auth, network, write API, query API, resource scope, storage, and latency.

## 4. Monitoring Processes and Service Managers

### 4.1. Process State

Monitor at minimum:

- Process exists with the expected executable/service.
- PID and process start time.
- Restart/crash count within a time window.
- Process CPU, resident memory (RSS), virtual memory, thread count, and file descriptors if provided by the OS.
- Process status, zombie processes, or abnormal child processes.
- Exit code and stop reason from the service manager/container runtime.

PIDs can change after a restart. Do not use PID as a long-lived tag in time-series schemas; use `host`, `service`, and `environment` as stable tags and keep PID in a field if needed for investigation.

### 4.2. Linux systemd

On Linux, inspect status manually:

```bash
systemctl status influxdb
systemctl is-active influxdb
systemctl show influxdb \
  --property=ActiveState,SubState,MainPID,NRestarts,ExecMainStatus
```

The unit name may vary by installation method, for example `influxdb.service` for OSS 2.x or a custom unit for InfluxDB 3. Use the exact unit on the host instead of assuming all systems share the same name.

Telegraf `inputs.systemd_units` collects systemd unit state over D-Bus, supports Linux only, and requires systemd v230 or later. By default the plugin collects only unit state; set `details = true` to retrieve additional information such as memory usage, restart count, and PID. Scope `pattern` to the units that need monitoring; using unnecessary wildcards like `*` can increase overhead when the plugin loads many units.

```toml
[[inputs.systemd_units]]
  pattern = "influxdb.service telegraf.service"
  unittype = "service"
  scope = "system"
  details = true
```

### 4.3. Monitoring Process CPU and Memory

Telegraf `inputs.procstat` can filter by executable, PID file, systemd unit, cgroup, or Windows service. The plugin collects CPU/memory per process and can aggregate when the filter matches multiple PIDs.

Linux example for OSS 2.x:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
```

Example for InfluxDB 3 when the process executable is named `influxdb3`:

```toml
[[inputs.procstat]]
  exe = "influxdb3"
  properties = ["cpu", "memory"]
```

Verify the actual executable name via `ps`, the systemd unit, or the container image. On Windows, you can filter by `win_service` (service name) or the corresponding executable:

```toml
[[inputs.procstat]]
  win_service = "InfluxDB"
  properties = ["cpu", "memory"]
```

`InfluxDB` is only an example; use the service name registered on the machine. Do not enable heavy properties such as `mmap` unless needed, as they can increase collection overhead.

### 4.4. Process Count and Zombie State

Telegraf `inputs.processes` records the number of processes by state such as running, sleeping, stopped, or zombie. Use this plugin to detect hosts with many zombies or abnormal process growth. It does not replace `procstat`, because `processes` observes the entire host whereas `procstat` filters InfluxDB processes.

### 4.5. Containers and Orchestrators

If InfluxDB runs in Docker/Kubernetes:

- Monitor container state, restart count, OOMKilled, exit code, and readiness probes.
- Collect CPU/memory per container/cgroup, not only total host usage.
- Configure the readiness probe using the endpoint supported by that edition.
- Use a separate liveness probe; do not restart the process immediately on a brief readiness failure.
- Check volume mounts, filesystem capacity, and permissions on the data directory.
- Do not let probes read/write large datasets or use admin tokens when the endpoint only needs liveness.

A pod may be `Running` while the process inside the container is not ready; a container may restart successfully while the mounted volume remains out of space. Combine container state, HTTP health, and host/storage metrics.

## 5. Monitoring Host Resources

### 5.1. CPU and Load Average

Collect:

- CPU user, system, idle, iowait, steal.
- Total and per-core CPU utilization when needed.
- 1/5/15-minute load averages.
- InfluxDB process CPU.

Sustained high CPU usage may result from query concurrency, write workload, compaction, cardinality, GC, or background tasks. High `iowait` suggests the CPU is waiting on storage; in that case, increasing CPU quota alone may not resolve the root cause.

Load average must be interpreted alongside the logical CPU count. A load of 8 on an 8-vCPU machine means something different from a load of 8 on a 64-vCPU machine. Use baseline-based thresholds and sustained duration rather than alerting on a single sample.

### 5.2. Memory, Swap, and Memory Pressure

Collect:

- Total, available, and used memory.
- InfluxDB process RSS.
- Swap used and swap-in/swap-out rates.
- Page faults, OOM kills, and memory pressure if provided by the OS.
- Go heap/GC metrics on OSS 2.x; corresponding process/runtime metrics on the InfluxDB version in use.

Distinguish process memory from host memory. Growing RSS that stabilizes may be normal cache/runtime behavior; continuously rising RSS without dropping, increasing swap-in, and rising latency together warrant investigation.

Do not set alerts based solely on RAM `used_percent`. Linux uses free RAM for the page cache; `MemAvailable`, swap activity, and memory pressure are usually more useful for determining whether the host is genuinely short on memory.

### 5.3. Filesystem, Capacity, and Inodes

Monitor filesystems separately for:

- Data directory.
- WAL directory.
- InfluxDB 2.x engine/TSM files.
- Local cache, temporary files, and log directories.
- Local WAL/metadata/cache directories of self-managed InfluxDB 3.

Key signals:

- Free space in bytes and percentage.
- Remaining inodes.
- Read-only filesystem or vanished mounts.
- Hourly/daily disk usage growth rate.
- Age of temporary or log files if rotation behaves abnormally.

A full disk can cause writes to fail, compactions to stall, or the process to fail to start. Track trends and estimate time-to-full; alert while enough lead time remains to expand volumes or shed load.

Telegraf `inputs.disk` collects filesystem capacity; `inputs.diskio` collects device activity. The plugin's `inputs.disk.used_percent` is calculated as `used / (used + free)`, which does not always match `used / total` reported by `df` due to filesystem reserved blocks.

### 5.4. Disk I/O and Latency

Collect per device:

- Read/write bytes and operations per second.
- Read/write time or latency.
- I/O time, queue depth, and utilization if provided by the OS.
- Disk await/average request time and I/O pressure on Linux.

InfluxDB OSS 2.x uses the TSM/WAL storage engine; writes and compactions can generate significant I/O. Self-managed InfluxDB 3 can use local WAL/cache and object storage; distinguish local disk pressure from object storage access latency.

A filesystem with 70% free space can still cause slow queries/writes if disk latency spikes. Monitor both capacity and performance.

### 5.5. Network and Connectivity

Collect:

- Bytes/packets sent/received.
- Interface errors, drops, retransmits.
- TCP connection counts and listen backlog if available.
- DNS resolution latency, TLS handshake, and HTTP response time from the client network.
- Packet loss/latency to object storage or dependent endpoints.

When InfluxDB sits behind a reverse proxy/load balancer, probes from localhost only test the loopback path. Run at least one probe from the same network as the applications to detect DNS, firewall, routing, TLS certificate, and proxy timeout issues.

### 5.6. File Descriptors and OS Limits

Track open file descriptors relative to `ulimit -n`/systemd `LimitNOFILE`, open sockets, and `too many open files` errors. InfluxDB can open many TSM/Parquet/WAL files, sockets, and log files. If you monitor only CPU/RAM, descriptor exhaustion can strike suddenly even when the host still has plenty of resources.

Check on Linux:

```bash
systemctl show influxdb --property=LimitNOFILE
cat /proc/$(pidof -s influxd)/limits
ls /proc/$(pidof -s influxd)/fd | wc -l
```

Substitute the actual service/process for your machine. These commands are read-only; do not blindly raise limits without evaluating OS limits and workload behavior.

## 6. Monitoring Internal InfluxDB Metrics

### 6.1. Prometheus Exposition Format

`/metrics` returns lines containing metric name, labels, and value. `HELP` lines describe the meaning; `TYPE` indicates whether the metric is `counter`, `gauge`, `histogram`, or `summary`.

Example:

```text
# HELP go_goroutines Number of goroutines that currently exist.
# TYPE go_goroutines gauge
go_goroutines 1566

# HELP go_memstats_alloc_bytes Number of bytes allocated and still in use.
# TYPE go_memstats_alloc_bytes gauge
go_memstats_alloc_bytes 2.27988488e+08
```

Read `HELP` and `TYPE` from the exact version being run. Metric names, labels, and subsystems can vary by version/edition; avoid building alerts from a metric name taken from a different server without verifying it.

### 6.2. Metric Groups to Observe

| Group | Signals to Observe | Operational Meaning |
|---|---|---|
| HTTP API | Request rate, status/error counts, latency, response bytes | Can clients call the API? Are errors/latency rising? |
| Query | Query count, duration, concurrency, cancellation/timeout | Is the query workload exceeding capacity? |
| Write | Write requests, accepted/rejected points/bytes, latency | Is ingest bottlenecked or rejecting data? |
| Storage | WAL, cache, TSM/Parquet files, compaction/flush, storage operations | Does the storage engine have a backlog or errors? |
| Go runtime (OSS 2.x) | Heap, allocations, GC pause, goroutines | Is the process experiencing memory pressure or abnormal GC? |
| Task/background jobs | Task runs, failures, duration | Are background tasks failing or running slowly? |
| InfluxDB 3 | Process/resource, query/write, cache/compaction, and storage/object-store metrics per edition | Distinguish compute, local storage, and remote object storage bottlenecks |

You do not need to put every metric on a dashboard. Select signals tied to operational questions, keep label cardinality reasonable, and avoid storing all raw scrapes without a purpose.

### 6.3. Counters, Gauges, and Histograms

- `counter`: monotonically increasing (may reset on process restart). Alerts/rates should be based on the rate of increase over a time window, not on the absolute cumulative value.
- `gauge`: can increase or decrease, such as memory bytes, goroutines, or concurrent queries.
- `histogram`: includes bucket/count/sum; used to compute percentiles according to how the metrics system provides them.
- `summary`: may provide client/application-computed quantiles; cannot always be accurately aggregated across multiple instances.

When a process restarts, counters can reset to 0. Dashboards must handle resets to avoid misinterpreting a counter drop as a workload drop.

### 6.4. What Metric Groups Does OSS 2.x Provide?

InfluxDB OSS 2.x documentation lists groups such as BoltDB, Go runtime, HTTP API, InfluxDB objects/queries (including query controller), services, storage, and tasks. Use them to determine:

- Are HTTP requests rising while responses/errors rise alongside them?
- Does the query controller have many active or timed-out queries?
- Are Go GC pauses/goroutines increasing along with RSS?
- Are storage flushes/compactions slowing down?
- Are task failures appearing after workload increases?

Specific metric names must be checked against `HELP`/`TYPE` on the exact 2.x release. Do not carry over TSM/Go runtime metric names to InfluxDB 3.

### 6.5. InfluxDB 3 Core and Enterprise

Core and Enterprise expose `/metrics` in Prometheus format. Enterprise adds system token permissions and edition-specific telemetry. When monitoring Enterprise:

- Create a dedicated `system:metrics:read` token for the scraper.
- Create a `system:health:read` token for health probes.
- Create a `system:ping:read` token for ping/version probes.
- Do not reuse a database read token; it will receive `403` on `/health` and `/ping`.

For an Enterprise cluster, observe node/service roles and object storage/compaction status according to the deployment architecture. One node with a healthy process does not prove the entire cluster has enough nodes or that the storage backend is healthy.

## 7. Collecting with Telegraf

Telegraf separates input plugins (collection), processors/aggregators (transformation), and output plugins (delivery). Most input plugins poll on an `interval`; some service inputs listen continuously. Plugin configurations should use appropriate intervals and not scrape every endpoint every second unless required.

### 7.1. Collecting Host Metrics

Basic Linux example:

```toml
[global_tags]
  environment = "production"
  service = "influxdb"

[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  flush_jitter = "2s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "overlay", "squashfs"]

[[inputs.diskio]]

[[inputs.net]]
  interfaces = ["eth*", "ens*", "enp*"]

[[inputs.system]]
```

Adjust interface patterns to match actual NIC names. If the host has important filesystems, do not exclude them from `inputs.disk`; add tags/processors to identify the data/WAL mountpoints. A 10-second interval is an example, not a universal requirement for every host.

### 7.2. Monitoring the InfluxDB Process

For OSS 2.x:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
```

For InfluxDB 3, change the filter to match the actual executable:

```toml
[[inputs.procstat]]
  exe = "influxdb3"
  properties = ["cpu", "memory"]
```

Verify the actual executable name using `ps`, the systemd unit, or the container image. On Windows, you can filter by `win_service` (service name) or the appropriate executable:

```toml
[[inputs.procstat]]
  win_service = "InfluxDB"
  properties = ["cpu", "memory"]
```

`InfluxDB` is only an example; use the service name registered on the machine. Do not enable heavy properties like `mmap` unless needed, because they can increase collection overhead.

### 7.3. Scraping /metrics with Telegraf

Telegraf `inputs.prometheus` reads Prometheus exposition endpoints. OSS 2.x example:

```toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"
```

The plugin's `bearer_token` is the path to a file containing the token; the file must be protected with permissions readable only by Telegraf. Use a token accepted by the metrics endpoint per the server configuration; since metrics can reveal whole-instance state, allow only internal scrapers to access it and do not expose the endpoint to the Internet:

```toml
[[inputs.prometheus]]
  urls = ["https://127.0.0.1:8181/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"
  tls_ca = "/etc/telegraf/ca/influx-ca.pem"
```

The second example fits a v3 endpoint protected by TLS and a Bearer token, provided the CA certificate is installed at that path. Do not enable skipping TLS verification.

`metric_version = 1` keeps the metric name as the measurement and labels as tags, which is useful when storing Prometheus metrics across multiple measurements. `metric_version = 2` maps multiple metric names as fields in a single shared measurement, producing a sparser schema; choose based on your query and output needs.

### 7.4. Probing HTTP Status and Response Time

`inputs.http_response` generates metrics from HTTP responses, including status code, response time, and connection result. OSS 2.x health probe example:

```toml
[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200
```

Core 3 probe example with authentication:

```toml
[[inputs.http_response]]
  urls = ["https://127.0.0.1:8181/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200
  token = "@{influx_monitor:health_token}"
  tls_ca = "/etc/telegraf/ca/influx-ca.pem"
```

The `influx_monitor` secret store must be declared and granted permissions for Telegraf. For this plugin, `token` is a Bearer token. You can set `response_string_match` to check the body if the endpoint returns a known string; do not assume OSS 2.x and v3 bodies are identical.

The `response_status_code` option compares the HTTP status against the expected code and emits a `response_status_code_match` field of 1 or 0; use this field in alerts. It does not replace observing the plugin's `result`, `result_code`, and `response_time` fields.

For OSS 2.x, you can additionally probe `/ready` to track startup/shutdown. For Core 3.10.0+ and Enterprise 3.10.0+, probe `/ready` to verify object storage reachability. For Core older than 3.10.0 and Cloud, do not configure `/ready` as the endpoint is not provided.

### 7.5. Monitoring the Telegraf Agent

Enable `inputs.internal` to collect the health of Telegraf itself:

```toml
[[inputs.internal]]
  collect_memstats = true
```

Observe metrics gathered, metrics written, buffers, write errors, and gather time. If InfluxDB is healthy while Telegraf fails to scrape, the host dashboard will show gaps; if Telegraf scrapes successfully but the output backend fails, you need a separate alert for the agent/output.

### 7.6. Sending Data to an Independent Monitoring Backend

For InfluxDB OSS 2.x:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://monitoring.example.internal:8086"]
  organization = "operations"
  bucket = "infrastructure"
  token = "@{monitoring:write_token}"
```

For InfluxDB 3 Core/Enterprise and Telegraf v1.38+:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://monitoring3.example.internal:8181"]
  database = "infrastructure"
  token = "@{monitoring3:write_token}"
```

`outputs.influxdb_v3` was introduced in Telegraf v1.38. If running an older Telegraf, verify the output plugin and API compatibility supported by the edition before configuring. The destination backend should reside outside the failure domain of the monitored InfluxDB instance.

### 7.7. Why Should Monitoring Not Write Only to the Monitored InfluxDB?

If InfluxDB stops, runs out of disk, loses network connectivity, or rejects writes, the alerting metrics themselves will not be saved. This creates a circular failure: observability is needed most during an outage, yet telemetry disappears.

Safer design:

- Run a Telegraf agent on the host/sidecar sending to a second monitoring backend.
- Use an independent Prometheus/remote monitoring system or external observability service.
- Keep Telegraf buffers within controlled disk limits.
- Run probes from a network outside the host to detect complete host/network loss.
- Alert on stale telemetry, not only when metric values cross thresholds.

You can write an extra copy of metrics into the monitored InfluxDB itself for internal analysis, but never treat it as the sole alerting source.

### 7.8. Built-in System Metrics Plugin in InfluxDB 3

InfluxDB 3 Core and Enterprise include the official System Metrics Plugin in the plugin library. The plugin is not enabled automatically upon server installation: you must enable the Processing Engine, start the server with a plugin directory, create the target database, and install the Python packages `influxdata-plugin-utils>=0.4.0` and `psutil`:

```bash
influxdb3 install package "influxdata-plugin-utils>=0.4.0"
influxdb3 install package psutil
influxdb3 create database system_monitoring
```

Once prerequisites are ready, create a scheduled trigger to collect:

- Total and per-core CPU, load average.
- Memory, swap, page faults.
- Filesystem usage and disk I/O.
- Network interface throughput and errors.

Options such as `include_cpu`, `include_memory`, `include_disk`, and `include_network` let you disable unneeded groups; `max_retries` limits retry attempts when the collector errors. Example creating a trigger every 30 seconds:

```bash
influxdb3 create trigger \
  --database system_monitoring \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:30s" \
  system_metrics_trigger
```

The plugin writes metrics into the database through the local plugin API, making it convenient to analyze resource data alongside telemetry data.

This plugin runs inside InfluxDB. If the process stops or the server cannot write data, the plugin can no longer deliver telemetry either. Therefore, use it as a complement to Telegraf/external monitoring; `procstat`, service state, and external `/ping` are still required to detect a dead process.

## 8. Schema Design for Operational Data

### 8.1. Tags and Fields

Tags are suited for relatively low-cardinality filter dimensions:

- `host`
- `environment`
- `region`
- `service`
- `device`
- `mountpoint` (if mount count is stable and controlled)

Fields are suited for values that change over time:

- `cpu_usage`
- `memory_rss`
- `disk_free_bytes`
- `disk_used_percent`
- `response_time`
- `http_response_code`
- `process_count`
- `restart_count`

Do not turn PIDs, request IDs, string timestamps, or dynamic command lines into tags without a clear reason. PIDs change on process restart and create new series; command lines may contain varying paths/arguments.

### 8.2. Line Protocol Example

```text
host_cpu,host=db-01,environment=production usage_user=12.4,usage_system=4.2,usage_idle=83.4 1796631330000000000
host_mem,host=db-01,environment=production available_bytes=12884901888i,used_percent=62.5 1796631330000000000
process,host=db-01,service=influxdb,environment=production cpu_usage=18.2,memory_rss=2147483648i 1796631330000000000
http_response,host=db-01,endpoint=health result_code=0i,response_time=0.0042,http_response_code=200i 1796631330000000000
```

The values and timestamps above are illustrative data only. Keep measurement/field names stable, standardize units (bytes, seconds, percent), and use consistent naming conventions across hosts.

## 9. Operational Dashboards and Alerts

### 9.1. Which Panels Should a Dashboard Have?

| Panel Group | Contents | Purpose |
|---|---|---|
| Availability | `/ping`, `/health`, `/ready`, synthetic read/write | Quickly see if the node can serve traffic |
| Process | Service state, PID changes, restart count, CPU/RSS | Detect crashes/restarts and abnormal processes |
| CPU | Total/per-core, iowait, load average | Identify compute pressure and I/O wait |
| Memory | Available, swap, RSS, GC | Detect memory pressure/OOM |
| Disk | Free bytes, used %, inodes, growth rate | Early warning of full filesystems |
| Disk I/O | Read/write latency, queue, utilization | Distinguish capacity from performance bottlenecks |
| Network | Throughput, errors, drops, probe latency | Detect network/TLS/DNS issues |
| InfluxDB internal | HTTP errors, query/write rate/latency, storage/compaction | Identify internal workload and errors |
| Telegraf | Gather/write errors, buffer, last successful output | Ensure the monitoring pipeline itself is functioning |

Add host/service/environment variables to the dashboard to filter nodes. Use consistent units and aligned time ranges across related panels.

### 9.2. Availability Alerts

Example initial policy:

- `/health` or `/ready` fails consecutively for 2–3 probes: critical alert.
- `/ping` does not respond from at least two vantage points: service/network unavailable alert.
- Synthetic write succeeds while query fails: query path or auth/resource alert.
- No new telemetry for longer than 3–5× the scrape interval: stale monitoring pipeline alert.

A single failed probe may stem from packet loss or a brief restart. Use retry/pending durations and distinguish `connection_failed`, `timeout`, `401/403`, `404`, and `5xx`.

### 9.3. Resource Alerts

The thresholds below are starting points to calibrate against baselines, not InfluxDB defaults:

| Signal | Warning to Investigate | Critical Requiring Action |
|---|---|---|
| Total CPU | > 80–85% sustained for 10 minutes | > 95% sustained and latency/errors rising |
| CPU iowait | Significantly above baseline | Sustained alongside disk latency/query timeouts |
| Memory available | < 15–20% | < 5–10%, swap/OOM increasing |
| Data/WAL filesystem | > 80% used or growing rapidly | > 90–95% or insufficient free bytes for growth |
| Inodes | < 15% remaining | < 5% remaining |
| Disk latency | Multiple times baseline | Sustained alongside write errors/timeouts |
| Network errors/drops | Continuously increasing | Lost connectivity to clients/object storage |
| Process restarts | Restart outside maintenance | Restart loop or process repeatedly disappearing |
| File descriptors | Approaching configured limit | Descriptor exhaustion or `too many open files` errors |

Do not alert solely on 85% CPU in a single sample. Correlate with query/write latency, error rate, load average, and host capacity. Disk free alerts should consider both percentage and remaining bytes; a very large filesystem may reach 90% with multiple TB left, whereas a small volume can fill rapidly even at lower percentages.

### 9.4. Alerting by Metric Type

- HTTP error counters: compute rate/delta over a time window, divided by total requests if you want an error ratio.
- Memory/disk gauges: use current value and trend.
- Latency histograms: compute p95/p99 properly from buckets; do not arbitrarily average buckets.
- Process restart counters: alert on non-zero increases outside maintenance windows.
- Telemetry freshness: compare the latest timestamp against current time rather than only checking series existence.

### 9.5. Avoiding Alert Storms

- Use pending durations so conditions must persist long enough.
- Group alerts sharing a root cause—for example, a full disk can trigger write errors and readiness failures.
- Use maintenance windows during planned upgrades/restarts.
- Tier severity: critical for availability symptoms, warning for resources, informational for trends.
- Alert separately on the monitoring backend and Telegraf output.
- Test alerts by simulating conditions in staging; never deliberately fill a production disk to test.

## 10. Diagnostic Procedure When InfluxDB Is Unavailable

Proceed from cheap, non-invasive checks to deep inspection:

1. **Identify scope:** one host, one node, the entire cluster, or only a specific client/network path?
2. **Check service manager:** is systemd/Windows Service/container running? PID/restart count/exit code?
3. **Check HTTP liveness:** call the edition-appropriate endpoint from localhost and from the client network.
4. **Check readiness:** OSS 2.x `/ready`; Core 3.10.0+ and Enterprise 3.10.0+ `/ready` for object storage. Do not use endpoints from another edition.
5. **Check auth:** `401`/`403` may indicate a missing or mis-scoped token; do not conclude the process is unhealthy solely from `403`.
6. **Check host:** disk free/inodes, read-only mounts, CPU, memory, swap, I/O latency, network.
7. **Read logs:** systemd journal, container logs, InfluxDB logs; correlate timestamps with probe failures.
8. **Check internal metrics:** HTTP errors, query/write, compaction/WAL, Go runtime, or storage metrics depending on version.
9. **Run synthetic read/write:** use a probe token and dedicated bucket/database once the service is ready.
10. **Recover by root cause:** free/expand storage, fix TLS/auth/network, shed query load, or resolve dependencies; do not restart repeatedly while the root cause is unknown.

### 10.1. Symptom and First-Check Table

| Symptom | Common Cause | First Check |
|---|---|---|
| Process does not exist | Crash, OOM kill, wrong unit, or broken executable | Service manager, exit code, kernel log |
| Process running but `/ping` times out | Port binding, firewall, TLS/proxy, or overloaded event loop | Listening socket, local curl, CPU, logs |
| `/ping` OK but `/ready` 503 | Startup incomplete or object storage unreachable (Core 3.10.0+/Enterprise 3.10.0+) | Readiness checks, object-store connectivity, startup logs |
| `/health` 503 on OSS 2.x | A health check failed | JSON `checks`, message, and startup/storage logs |
| `/health` 404 on InfluxDB 3 Cloud | Endpoint not supported by Cloud | Use `GET /ping` |
| `/health` 403 on Enterprise | Database token used without system permission | Create/use `system:health:read` |
| `/metrics` 401 | Scraper missing token or wrong scheme | Bearer token, secret file, endpoint policy |
| `/metrics` 403 on Enterprise | Token missing `system:metrics:read` | System token scope |
| Writes fail while health OK | Token/bucket/database, payload, write path, or storage | Synthetic write and response body |
| Queries fail while writes OK | Query token, query engine, query timeout/concurrency | Synthetic query, query metrics, logs |
| Low CPU but high latency | Disk I/O, object storage, network, or lock/contention | iowait, disk latency, remote storage |
| RSS growing steadily | Cache/workload/GC or memory leak | RSS, heap/runtime metrics, GC trend |
| Telegraf produces no samples | Input plugin error, service env/permission, output backend down | Telegraf logs, `inputs.internal`, `--test` |
| Telemetry stops with InfluxDB | Monitoring backend in the same failure domain | External probe/second backend |

### 10.2. Reading HTTP Status Codes Carefully

- `401`: typically missing/invalid authentication.
- `403`: authenticated but insufficient permissions; Enterprise health endpoints can return `403` for a database token.
- `404`: endpoint may not exist in that edition (e.g., `/health` on InfluxDB 3 Cloud) or wrong path.
- `429`: rate limiting if present at proxy/service layer.
- `500`/`503`: service or dependency unavailable; inspect response body/logs.
- Timeout/DNS/TLS errors: may occur before the request reaches InfluxDB.

HTTP status codes must be interpreted alongside endpoint, edition, auth policy, and probe location.

## 11. Lab: Building a Monitoring Setup for InfluxDB

### Scenario

A Linux host runs InfluxDB OSS 2.x, Telegraf, and a separate monitoring backend. You will verify health/readiness, scrape `/metrics`, collect host/process metrics, and design alerts.

### Step 1 — Verify Version and Endpoints

```bash
influxd version
curl --silent --show-error --fail http://127.0.0.1:8086/ping
curl --silent --show-error --fail http://127.0.0.1:8086/health
curl --silent --show-error --fail http://127.0.0.1:8086/ready
```

Record the version and HTTP status codes. If using OSS 2.10+, inspect `health-auth-mode` and `hardening-enabled` to understand why the response body may be stripped. If the server is starting up, `/ready` may return `503`; wait for startup gates to complete and check logs rather than restarting immediately.

### Step 2 — Inspect Metrics Exposition

```bash
curl --silent --show-error \
  http://127.0.0.1:8086/metrics \
  --header "Authorization: Bearer $INFLUX_METRICS_TOKEN" \
  | head -n 40
```

Locate `HELP`/`TYPE` lines and identify Go runtime, HTTP API, storage, query, and task groups. Do not copy full outputs into logs if sensitive labels are present or the output is very large.

### Step 3 — Configure Telegraf

Create a configuration file containing only the required plugins:

```toml
[global_tags]
  environment = "lab"
  service = "influxdb"

[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"

[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200

[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/ready"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "overlay", "squashfs"]

[[inputs.diskio]]

[[inputs.net]]

[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]

[[inputs.system]]

[[inputs.internal]]
  collect_memstats = true

[[outputs.influxdb_v2]]
  urls = ["https://monitoring.example.internal:8086"]
  organization = "operations"
  bucket = "infrastructure"
  token = "@{monitoring:write_token}"
```

This is a Linux/OSS 2.x template. Declare the `monitoring` secret store and write token before running; replace the backend URL and organization/bucket with your lab environment. If running on Windows, replace systemd inputs with `procstat.win_service`/appropriate service monitoring. If monitoring InfluxDB 3, change input URLs/auth scheme and output plugin according to the edition.

### Step 4 — Test Telegraf Configuration Before Deployment

```bash
telegraf --config /etc/telegraf/telegraf.conf --test
```

Verify that metrics are collected, `host`/`environment` tags are present, and no plugin errors appear. `--test` verifies gathering but does not prove the output backend writes successfully; afterwards, run the Telegraf service and check output logs.

### Step 5 — Build Dashboards

Create panels for:

1. Health/readiness response code and response time.
2. Process CPU/RSS and restart count.
3. CPU total/iowait/load average.
4. Memory available/swap.
5. Disk free/inodes for data and WAL filesystems.
6. Disk I/O latency/throughput.
7. HTTP API/query/write metrics.
8. Telegraf gather/write errors and last successful output.

Switch the time range between 15 minutes, 6 hours, and 7 days. Check whether the dashboard shows data gaps when the agent stops.

### Step 6 — Controlled Readiness and Failure Testing

In a lab environment, only with administrative access and a maintenance window, stop the service to observe behavior:

```bash
sudo systemctl stop influxdb
systemctl is-active influxdb
```

Confirm that process/service state and HTTP probes transition to failing. Then restart:

```bash
sudo systemctl start influxdb
curl --silent --show-error http://127.0.0.1:8086/ready
```

Observe the `starting`/503 state during startup if present, followed by ready/200. Do not run service-stop tests in production.

### Step 7 — Adapting the Model to InfluxDB 3

For Core:

- Use `GET /health`, `GET /ping`, and `GET /metrics` on Core's port/API.
- Use `Authorization: Bearer ...`.
- Use `GET /ready` from Core 3.10.0+; older versions lack this endpoint.
- Use host/process metrics from Telegraf.

For Enterprise 3.10.0+:

- Create separate system tokens for health, ping, and metrics.
- Use `/ready` to verify object storage reachability.
- Do not use database tokens for `/health`/`/ping`.
- Include object storage latency/errors on the dashboard if appropriate metrics are available.

For Cloud:

- Use `GET /ping`; `/health` returning `404` is documented behavior.
- Monitor instance state and usage in the Admin UI.
- Use probes from the client network and synthetic read/write for end-to-end verification.
- Do not attempt to collect CPU/RAM/filesystem metrics of the managed host.

## 12. Periodic Operations Checklist

- [ ] Recorded exact edition/version and supported endpoints.
- [ ] Process/service state, PID/start time, and restart count collected.
- [ ] Liveness probes configured from localhost and from the client network.
- [ ] Readiness probe configured for the edition's supported endpoint.
- [ ] Separate synthetic read/write probe running at a reasonable interval.
- [ ] Telegraf host inputs configured for CPU, memory, disk, diskio, network, and system.
- [ ] Process metrics collected for `influxd`/`influxdb3`.
- [ ] Linux systemd units monitored using explicit patterns.
- [ ] Scraping `/metrics` and recording metric `HELP`/`TYPE`/version on server upgrades.
- [ ] Alerts configured for disk bytes, used %, inodes, and disk latency.
- [ ] Alerts configured for memory pressure, swap, OOM, and process RSS.
- [ ] Alerts configured for HTTP errors/latency and query/write degradation.
- [ ] Telegraf agent/output health and telemetry freshness monitored.
- [ ] Monitoring backend resides outside the failure domain of the monitored InfluxDB.
- [ ] Monitoring tokens have least-privilege scope, are stored in a secret store, and have a rotation schedule.
- [ ] `/metrics`, health details, and admin tokens are not exposed on public networks.
- [ ] Alerts tested in staging and maintenance suppression configured.
- [ ] Runbook clearly documents how to inspect logs, services, storage, network, and rollback.

## 13. Key Takeaways and References

- Process running, service active, HTTP liveness, readiness, and functional read/write are distinct signals.
- InfluxDB OSS 2.x provides `/ping`, `/health`, `/ready`, and `/metrics`; `/ready` returns `503` during startup/shutdown.
- InfluxDB OSS 2.10 adds `health-auth-mode` and `startup-error-linger` to control health detail exposure and aid startup diagnostics.
- InfluxDB 3 Core provides `/health`, `/api/v1/health`, `/ping`, and `/metrics`; `/ping` requires GET, not HEAD. `/ready` was added in Core 3.10.0 to check object storage.
- InfluxDB 3 Enterprise 3.10.0+ also provides `/ready`; system tokens `system:health:read`, `system:ping:read`, and `system:metrics:read` map to their respective endpoints.
- InfluxDB 3 Core/Enterprise include an optional System Metrics Plugin; it requires the Processing Engine and Python packages, and writes metrics into InfluxDB itself, so it does not replace external probes/process monitoring.
- InfluxDB 3 Cloud does not support `/health`; use `/ping`, the Admin UI (per-component CPU/memory, ingest/query, storage, and object-store requests), and synthetic client probes. Managed host PIDs, filesystems, and disk I/O are not accessible.
- Telegraf `inputs.prometheus` scrapes `/metrics`; `inputs.http_response` checks status/response time; `procstat`, `systemd_units`, and host inputs provide process/service/resource metrics.
- Monitor both capacity and performance: disk free/inodes and disk latency; memory available/swap and process RSS; CPU utilization and iowait.
- Send telemetry to an independent monitoring backend so observability remains intact when InfluxDB fails.
- Rely on `HELP`/`TYPE` and metrics from the exact running version; do not assume metric names are consistent between TSM/OSS 2.x and InfluxDB 3.

Official documentation:

1. [InfluxDB OSS 2 — Health API](https://docs.influxdata.com/influxdb/v2/api/health/) — pass/fail status, HTTP 200/503, and health checks.
2. [InfluxDB OSS 2 — Ready API](https://docs.influxdata.com/influxdb/v2/api/ready/) — startup readiness, HTTP 200/503.
3. [InfluxDB OSS 2 — Metrics API](https://docs.influxdata.com/influxdb/v2/api/metrics/) — Prometheus exposition endpoint.
4. [InfluxDB OSS 2 — System information endpoints](https://docs.influxdata.com/influxdb/v2/api/system-information-endpoints/) — `/ping` and `/ready`.
5. [InfluxDB OSS 2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `health-auth-mode`, `startup-error-linger`, and hardening.
6. [InfluxDB OSS 2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — BoltDB, Go runtime, HTTP API, query, storage, and tasks groups.
7. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — `/health`, `/api/v1/health`, `/ping`, `/metrics`.
8. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer/Token authentication per API.
9. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — health, ping, and metrics endpoints.
10. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — system token permissions for health, ping, and metrics.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — Core 3.10.0 introduces `GET /ready` for object storage reachability; Enterprise includes Core changes.
12. [InfluxDB 3 Cloud — Server information](https://docs.influxdata.com/influxdb3/cloud/api/server-information/) — Cloud uses `/ping`, does not support `/health`.
13. [Telegraf — Prometheus input](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scraping Prometheus metrics and Bearer token files.
14. [Telegraf — HTTP Response input](https://docs.influxdata.com/telegraf/v1/input-plugins/http_response/) — status code, response time, timeout, and TLS.
15. [Telegraf — Procstat input](https://docs.influxdata.com/telegraf/v1/input-plugins/procstat/) — monitoring CPU/memory/processes by executable, unit, or service.
16. [Telegraf — Systemd Units input](https://docs.influxdata.com/telegraf/v1/input-plugins/systemd_units/) — systemd unit states on Linux.
17. [Telegraf — CPU input](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/) — per-core and total CPU.
18. [Telegraf — Disk I/O input](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/) — storage device throughput and timing.
19. [Telegraf — Monitor system metrics](https://docs.influxdata.com/telegraf/v1/examples/monitor-system-metrics/) — configuring CPU, memory, disk, network, and InfluxDB 3 output.
20. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — sending host metrics to InfluxDB 3.
21. [InfluxDB 3 Core — System Metrics Plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/) — scheduled collection for CPU, memory, disk, and network.
22. [InfluxDB 3 Enterprise — System Metrics Plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/system-metrics/) — configuring host resource collection in Enterprise.
23. [InfluxDB 3 Cloud — Monitor your instance](https://docs.influxdata.com/influxdb3/cloud/admin/monitor-instance/) — Overview, per-component CPU/memory, ingest/query, storage, and object-storage requests.
