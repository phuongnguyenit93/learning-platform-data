# Collecting InfluxDB Metrics Using Version-Appropriate Endpoints or Tools

## Objectives and Scope

To operate InfluxDB reliably, you need visibility into both the InfluxDB process and the host running it. InfluxDB exposes different endpoints and internal metrics depending on the product generation; Telegraf and Prometheus can collect those metrics and forward them to an independent monitoring system for storage, dashboards, and alerting.

This lesson focuses on how to **collect metrics from InfluxDB itself**:

- **InfluxDB 1.x:** `/debug/vars` returns JSON runtime statistics; Telegraf `inputs.influxdb` is the right plugin. The `_internal` database stores self-monitoring metrics, though it can introduce overhead in production.
- **InfluxDB 2.x:** `/metrics` returns Prometheus exposition format; use Telegraf `inputs.prometheus` or Prometheus scraping.
- **InfluxDB 3 Core/Enterprise:** `/metrics` returns Prometheus-compatible server metrics over the HTTP API; use Telegraf `inputs.prometheus` or Prometheus. Enterprise provides a read-only system token dedicated to metrics.

Do not confuse metrics endpoints with health checks, nor InfluxDB process metrics with host CPU/RAM/disk metrics. These are distinct data sources that should be collected and retained intentionally.

After this lesson, you will be able to choose the right endpoint/plugin for each version, verify responses, configure Telegraf scraping, authenticate and ship metrics to a monitoring instance, use Prometheus where appropriate, distinguish server metrics/host metrics/usage telemetry, and troubleshoot authentication/TLS errors.

## 1. Metrics Collection Architecture

### 1.1. Recommended Data Flow

A basic monitoring system has three components:

1. **Target:** The InfluxDB instance being monitored, exposing a metrics endpoint.
2. **Collector:** Telegraf or Prometheus scraping the endpoint periodically.
3. **Monitoring backend:** InfluxDB/Prometheus/Grafana or another observability platform to store data, run queries, and trigger alerts.

```mermaid
flowchart LR
    A["InfluxDB server<br/>/debug/vars or /metrics"] --> B["Telegraf / Prometheus"]
    C["Host OS<br/>CPU, RAM, disk, network"] --> B
    B --> D["Separate monitoring InfluxDB"]
    B --> E["Prometheus TSDB"]
    D --> F["Dashboard / Alert"]
    E --> F
```

The collector can run on the same host as InfluxDB to scrape the loopback endpoint, but the backend receiving metrics should reside outside the monitored server's failure domain. If InfluxDB experiences an outage and is the sole place storing its own metrics, you may lose visibility right when you need it most for investigation.

### 1.2. Three Metric Groups to Distinguish

| Group | Source | Examples |
|---|---|---|
| InfluxDB server metrics | `/debug/vars` or `/metrics` | HTTP requests, writes, queries, storage, runtime, tasks |
| Host metrics | Telegraf system inputs or system exporter | CPU, RAM, filesystem, disk I/O, network, processes |
| Health/version | `/health`, `/ping`, or corresponding endpoint | Service readiness, version/build, process identity |

Server metrics answer how InfluxDB is handling its workload. Host metrics show whether OS resources are running low. Health checks reflect only serving status per the endpoint contract; an endpoint returning `200` does not prove write/query latency is healthy.

### 1.3. Choosing a Collector

- Choose **Telegraf** when you want to combine multiple input plugins, attach tags, filter metrics, and send to InfluxDB or various outputs.
- Choose **Prometheus** when your infrastructure already uses Prometheus and needs scrape service discovery, relabeling, and the PromQL/Alertmanager ecosystem.
- Both can be used together: Prometheus scrapes the metrics endpoint while Telegraf collects host metrics and sources without Prometheus exposition.

## 2. Metrics Format and Reading Them

### 2.1. Prometheus Exposition Format

The `/metrics` endpoint typically returns Prometheus text format:

```text
# HELP example_requests_total Total number of requests.
# TYPE example_requests_total counter
example_requests_total{handler="/write"} 1204

# HELP example_inflight_requests Current in-flight requests.
# TYPE example_inflight_requests gauge
example_inflight_requests 7
```

Each metric has a name, optional labels, and a value. The `HELP` and `TYPE` lines describe the metric:

| Type | Meaning | How to Observe |
|---|---|---|
| Counter | Monotonically increasing value, may reset on process restart | Compute rate of increase over time, not just the absolute value |
| Gauge | Value that can go up or down | Observe current value, min/max, and time above threshold |
| Histogram | Distribution of observations across buckets, count, and sum | Use buckets to analyze latency/size distributions |
| Summary | Quantiles and aggregate stats computed at instrumentation | Interpret per metric definition; do not sum quantiles across instances |

Do not directly subtract/add raw counters at arbitrary points to infer throughput without handling resets. For counters, compute deltas or rates over a time window and account for process-restart resets.

### 2.2. Labels and Cardinality

Prometheus labels are converted into tags when Telegraf parses metrics. Use labels with finite, stable value sets such as `instance`, `job`, `region`, `endpoint`, or `status_code` when analysis requires them. Avoid keeping labels that have nearly unique values per event, such as request IDs, trace IDs, or raw URLs containing user IDs; they cause cardinality to grow rapidly.

When scraping multiple servers, attach target identifiers so metrics do not collide:

- `instance` or `server` to identify the node.
- `cluster` to identify the cluster.
- `environment` to distinguish dev/staging/production.
- `role` if the architecture separates query nodes, ingest nodes, or processing nodes.

Do not use hostname as a tag if hostnames change continuously on every deployment without operational value.

## 3. InfluxDB 1.x: Debug Vars, Internal Database, and Telegraf

### 3.1. The Debug Vars Endpoint as a JSON Metrics Source

InfluxDB 1.x exposes runtime statistics at:

```http
GET http://localhost:8086/debug/vars
```

The response is JSON containing runtime and subsystem statistics. Telegraf `inputs.influxdb` is designed to read this endpoint; the plugin automatically maps metric groups into appropriate measurements and fields. The list of measurements and fields depends on the running InfluxDB version and may differ across releases.

Verify the endpoint:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:8086/debug/vars
```

If HTTP authentication is enabled, configure a username/password or authentication method appropriate for the endpoint. Do not expose `/debug/vars` to the Internet; restrict access to collectors from management networks only.

### 3.2. Collecting with Telegraf

Example Telegraf configuration on an InfluxDB 1.x node:

```toml
[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"

[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
  # If the endpoint requires HTTP Basic Authentication:
  # username = "SERVICE_USER_FROM_SECRET_STORE"
  # password = "SERVICE_PASSWORD_FROM_SECRET_STORE"

[[outputs.influxdb]]
  urls = ["https://monitor.example.internal:8086"]
  database = "influxdb_ops"
  username = "MONITOR_DB_USER_FROM_SECRET_STORE"
  password = "MONITOR_DB_PASSWORD_FROM_SECRET_STORE"
```

`inputs.influxdb` reads JSON from `/debug/vars`. `interval` controls the collection cycle; `timeout` limits how long to wait for the endpoint; `outputs.influxdb` sends metrics to an independent monitoring InfluxDB instance.

The `*_FROM_SECRET_STORE` strings are placeholders. Replace them with secret references supported by your Telegraf environment; never commit real passwords/tokens into config files.

If the monitoring backend requires TLS, use trusted CAs/certificates. Do not disable certificate verification to bypass TLS configuration errors.

### 3.3. The Internal Database

By default, InfluxDB 1.x writes internal runtime/performance metrics into the `_internal` database. The database is created automatically if absent, with a default retention policy of seven days. You can list existing measurements:

```sql
SHOW MEASUREMENTS ON "_internal";
```

Or inspect statistics:

```sql
SHOW STATS;
SHOW DIAGNOSTICS;
```

Common measurements depending on version and subsystem include `httpd`, `write`, `queryExecutor`, `runtime`, `shard`, `tsm1_engine`, and `database`. Do not assume every measurement always exists: some series are created only after the corresponding subsystem has run.

### 3.4. Why Production Should Collect Externally

`_internal` is useful for development and diagnostics, but writing internal metrics also consumes resources. InfluxData does not recommend relying on `_internal` in busy production clusters because the overhead can further burden an already loaded server.

For production:

- Use Telegraf `inputs.influxdb` to read `/debug/vars`.
- Send metrics to a separate monitoring instance.
- Disable `[monitor].store-enabled` only after an external monitoring pipeline is in place and verified.

Configuration:

```toml
[monitor]
  store-enabled = false
```

`store-enabled` defaults to `true`; the corresponding environment variable is `INFLUXDB_MONITOR_STORE_ENABLED`. Configuration changes must be applied following the deployment's restart/configuration procedure. Disabling `_internal` does not remove the `/debug/vars` endpoint; they are separate mechanisms.

### 3.5. Prometheus Metrics Endpoint in InfluxDB 1.x

InfluxDB 1.x also exposes `/metrics` in Prometheus exposition format, but this endpoint primarily exports Go runtime metrics. It is helpful for tracking goroutines, memory allocations, and runtime behavior; it does not mean all InfluxDB internal metrics from `/debug/vars` have been ported to Prometheus format.

If you want Go runtime metrics via Prometheus, scrape `/metrics`. If you need InfluxDB subsystem metrics, use `/debug/vars` with Telegraf `inputs.influxdb`.

## 4. InfluxDB 2.x: Prometheus Endpoint

### 4.1. Endpoint and Contents

InfluxDB OSS 2.x exposes:

```http
GET http://localhost:8086/metrics
Authorization: Bearer <INFLUX_TOKEN>
```

The endpoint returns Prometheus plain-text exposition format, covering metric groups such as:

- BoltDB.
- Go runtime.
- HTTP API.
- InfluxDB objects and queries, including the query controller.
- InfluxDB services.
- Storage.
- Tasks.

Verification example:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer INFLUX_METRICS_TOKEN" \
  http://127.0.0.1:8086/metrics
```

A `200` response contains text-format metrics; if you get `401` or `403`, check the token and authentication configuration rather than assuming the endpoint is unsupported.

### 4.2. Configuring Telegraf Prometheus Input

Telegraf uses the Prometheus input plugin to scrape the endpoint:

```toml
[agent]
  interval = "15s"
  round_interval = true

[[inputs.prometheus]]
  urls = ["https://influxdb2.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb2-metrics.token"
  tls_ca = "/etc/telegraf/certs/monitoring-ca.pem"
  timeout = "5s"

[[outputs.influxdb_v2]]
  urls = ["https://monitor.example.internal:8086"]
  token = "MONITOR_INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "operations"
  bucket = "influxdb-monitoring"
```

`bearer_token` points to a file containing the raw token without a `Bearer` prefix. Telegraf constructs the Authorization header automatically. The plugin also supports secret stores and `bearer_token_string`; prefer files/secret stores over putting tokens directly in TOML.

`metric_version` determines how Telegraf maps Prometheus metrics into Telegraf metrics. `1` is generally appropriate when you want each metric family as a separate measurement; inspect the output schema before standardizing dashboards.

### 4.3. Checking Metrics Endpoint Configuration

In InfluxDB 2.x, the `metrics-disabled` option controls the HTTP `/metrics` endpoint:

| Setting | Default Value |
|---|---|
| `metrics-disabled` | `false` |
| Environment variable | `INFLUXD_METRICS_DISABLED` |
| CLI flag | `--metrics-disabled` |

If the endpoint returns `404` or no metrics appear, check this option and the active runtime configuration. Do not try to re-enable the endpoint by editing a config file that the service does not actually read; verify the real configuration source (config file, environment variables, container arguments).

### 4.4. Health Checks Are Not Metrics Scrapes

InfluxDB 2.x provides `/health` to return a JSON health summary. Use this endpoint for liveness/readiness checks; use `/metrics` to collect performance time-series metrics. A `/health` response returning `pass` is no substitute for dashboards tracking query latency, write throughput, or memory.

## 5. InfluxDB 3 Core and Enterprise: Prometheus Endpoint

### 5.1. Server Metrics Endpoint

InfluxDB 3 Core and Enterprise provide a Prometheus-compatible endpoint:

```http
GET https://localhost:8181/metrics
Authorization: Bearer <INFLUX_TOKEN>
```

The endpoint uses the InfluxDB 3 HTTP API port (commonly `8181` by default) and returns server metrics. Use HTTPS/TLS in production networks; if TLS termination occurs at a reverse proxy, configure scraping against the actual endpoint and secure internal transit.

Check:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer INFLUX_METRICS_TOKEN" \
  https://localhost:8181/metrics
```

### 5.2. Scoping Scrape Permissions in Enterprise

InfluxDB 3 Enterprise supports system resource tokens. To scrape metrics, create a token with read-only access to the `metrics` resource:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "telegraf-influxdb-metrics" \
  --expiry 1y \
  --token INFLUX_ADMIN_TOKEN
```

This token only reads system metrics. Do not use a database token such as `db:operations:read` for `/metrics`; database permissions are not equivalent to system permissions.

### 5.3. InfluxDB 3 Core and Admin Token Scope

InfluxDB 3 Core uses admin tokens with broad system permissions. On a server with default authentication enabled, `/metrics` requires a valid token. Do not share operator/admin tokens across multiple collectors or users.

If your Core version/deployment does not yet support system-scoped tokens, provision a dedicated administrative credential for the collector, restrict secret read access, and lock down network access. Only consider configuring an unauthenticated metrics endpoint if you have verified that capability exists in the running release and the endpoint is reachable only from a trusted monitoring network. Never expose unauthenticated endpoints to the Internet or user networks.

### 5.4. Distinguishing Health, Ping, and Metrics

| Endpoint | Purpose | Content |
|---|---|---|
| `/health` | Check whether the service is running | `OK` or error; does not replace metrics |
| `/ping` | Retrieve version/build/process info | Version, revision, process ID, and response headers |
| `/metrics` | Collect server metrics | Prometheus exposition format |

In Core and Enterprise, these endpoints require authentication by default in their respective releases; use a Bearer token. Enterprise can issue separate `system:health:read`, `system:ping:read`, and `system:metrics:read` tokens for each purpose.

### 5.5. Host Metrics and the System Metrics Plugin

`/metrics` contains metrics exposed by the server; do not assume this endpoint covers all information about host filesystems, disk I/O, NICs, or individual CPU cores. Collect host metrics separately using Telegraf `inputs.cpu`, `inputs.mem`, `inputs.disk`, `inputs.diskio`, `inputs.net`, `inputs.system`, or an OS exporter.

InfluxDB 3 also offers an official System Metrics plugin to collect CPU, memory, disk, and network metrics into a database via the Processing Engine. This plugin is a separate host-metrics collection path, not an alias for the server's `/metrics` endpoint. When using the plugin, pick a suitable interval and monitor plugin logs to ensure collection itself does not add significant CPU load.

Example creating a scheduled trigger in InfluxDB 3 Core:

```bash
influxdb3 create trigger \
  --database system_monitoring \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:30s" \
  system_metrics_trigger
```

The System Metrics plugin requires the Processing Engine to be enabled. The plugin collects CPU, memory, disk, and network from the host where the process runs; on the first run or after a trigger restart, some rate/delta metrics require two consecutive collections before producing data. If you need host metrics from multiple nodes, deploy a collector/plugin on each node to be observed and attach distinct hostnames/roles.

## 6. Configuring Telegraf by InfluxDB Version

### 6.1. Input Plugin Selection Table

| InfluxDB | Source Endpoint | Telegraf Input | Format |
|---|---|---|---|
| 1.x | `/debug/vars` | `inputs.influxdb` | InfluxDB-formatted JSON |
| 1.x Go runtime | `/metrics` | `inputs.prometheus` | Prometheus text |
| 2.x | `/metrics` | `inputs.prometheus` | Prometheus text |
| 3.x Core/Enterprise | `/metrics` | `inputs.prometheus` | Prometheus-compatible text |

Do not use `inputs.influxdb` for v2/v3 `/metrics`; that plugin is intended for InfluxDB-formatted JSON endpoints such as v1 `/debug/vars`.

### 6.2. One Telegraf Agent Collecting Multiple Targets

You can configure multiple plugin instances to collect from multiple InfluxDB nodes:

```toml
[global_tags]
  environment = "production"
  role = "influxdb"

[agent]
  interval = "15s"
  flush_interval = "15s"
  round_interval = true

[[inputs.prometheus]]
  urls = ["https://influxdb-a.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb-a.token"
  url_tag = "scrape_url"
  timeout = "5s"

[[inputs.prometheus]]
  urls = ["https://influxdb-b.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb-b.token"
  url_tag = "scrape_url"
  timeout = "5s"

[[outputs.influxdb_v2]]
  urls = ["https://monitor.example.internal:8086"]
  token = "MONITOR_INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "operations"
  bucket = "influxdb-monitoring"
```

The example above illustrates two InfluxDB 2.x nodes. If a node runs InfluxDB 3, change the input URL/port and token per Section 5; if running InfluxDB 1.x, add `inputs.influxdb` for `/debug/vars`.

### 6.3. Sending Metrics to InfluxDB 3

If the monitoring backend is InfluxDB 3, Telegraf needs `outputs.influxdb_v3` (Telegraf v1.38.0 or later):

```toml
[[outputs.influxdb_v3]]
  urls = ["https://monitor-v3.example.internal:8181"]
  token = "MONITOR_V3_TOKEN_FROM_SECRET_STORE"
  database = "operations"
```

When scraping Prometheus metrics and writing them into InfluxDB 3, set `metric_version = 1`. Telegraf decodes each Prometheus metric into its own Telegraf metric. `metric_version = 2` packs all metric names as fields into one wide, sparse measurement; this can yield an awkward schema and slower queries in InfluxDB 3.

### 6.4. Filtering Unnecessary Metrics

After the first scrape, inspect the actual measurement, field, and tag names. Use `namepass`/`namedrop`, `fieldinclude`/`fieldexclude`, and `taginclude`/`tagexclude` to retain only operationally useful metrics. Do not drop important counters/gauges before confirming whether dashboards or alerts rely on them.

Keep high-cardinality tags to a minimum. For Prometheus labels, especially avoid request IDs, trace IDs, session IDs, and dynamic URLs.

## 7. Direct Scraping with Prometheus

If you already operate Prometheus, you can scrape endpoints directly instead of routing through Telegraf. Conceptual configuration example:

```yaml
scrape_configs:
  - job_name: influxdb-v2
    metrics_path: /metrics
    scrape_interval: 15s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/influxdb-v2.token
    static_configs:
      - targets:
          - influxdb-a.example.internal:8086
          - influxdb-b.example.internal:8086

  - job_name: influxdb-v3
    metrics_path: /metrics
    scrape_interval: 15s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/influxdb-v3-metrics.token
    static_configs:
      - targets:
          - influxdb3.example.internal:8181
```

This is an example Prometheus scrape config; confirm that your Prometheus version supports `authorization.credentials_file`. For InfluxDB 3 Enterprise, the v3 job token can be `system:metrics:read`. For InfluxDB 3 Core, use an authentication/token method appropriate to the release and internal policy.

Prometheus scraping `/metrics` on InfluxDB 1.x retrieves only Go runtime metrics; to collect InfluxDB 1.x subsystem metrics from `/debug/vars`, use Telegraf `inputs.influxdb` or a suitable JSON exporter/parser.

## 8. Verifying Collection and Stored Data

### 8.1. Check the Endpoint Before Enabling the Service

Follow this sequence:

1. Identify the InfluxDB version/edition and port.
2. Call the exact endpoint with `curl`.
3. Confirm the HTTP status is `200`.
4. Inspect the content type and response format.
5. Confirm the token/username has permission to read the endpoint.
6. Test the Telegraf input.
7. Verify data appears in the monitoring backend.

Do not test endpoints in a personal browser if the URL requires a token; never paste tokens into URL query strings.

### 8.2. Testing the Telegraf Input

Telegraf `--test` runs the input and prints collected metrics to stdout:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --input-filter prometheus \
  --test
```

For InfluxDB 1.x:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --input-filter influxdb \
  --test
```

`--test` validates input collection, parsing, authentication, and TLS. It does not prove the output succeeded in writing to the monitoring database. After input tests pass, run the agent normally or use `--once` to verify end-to-end delivery once.

### 8.3. Verifying Data in the Backend

In InfluxDB 2.x, query the monitoring bucket using Flux:

```flux
from(bucket: "influxdb-monitoring")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "go_goroutines")
    |> last()
```

Exact measurement names depend on the metric exposition and Telegraf `metric_version`; before relying on a query, explore existing measurements in the bucket.

In InfluxDB 3, use SQL against the configured database:

```sql
SHOW TABLES;
```

Then query an actual metric table:

```sql
SELECT *
FROM go_goroutines
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
```

The table name is illustrative; replace it with a table created from scraped metrics. Verify that timestamps advance steadily at the scrape interval and that `scrape_url`/`host` tags distinguish targets.

### 8.4. Designing the Monitoring Bucket/Database

Create a dedicated store for monitoring metrics to:

- Set retention tailored to investigation goals.
- Avoid mixing operational metrics with business metrics.
- Grant independent read/write permissions to Telegraf, dashboards, and alerting services.
- Easily swap collectors or migrate backends without affecting application data.

Do not retain raw metrics indefinitely by default. Choose retention based on scrape frequency, target count, metric family count, cardinality, and required investigation window.

## 9. Operational Metrics to Watch

When building dashboards for InfluxDB, group metrics by operational question:

| Group | Question to Answer | Indicators to Look For in Endpoint/Metrics |
|---|---|---|
| Availability | Is the server still serving? | Health checks, scrape success, process uptime |
| HTTP | Are requests failing more or waiting long? | Request counts, status/error counters, active requests, duration |
| Write path | Is ingest bottlenecked? | Write request/line counters, write errors, write latency if exposed |
| Query path | Are queries slow or queued? | Query count, query duration, active/queued queries if exposed by version |
| Storage | Is the engine having flush/compaction issues? | Shard/storage/TSM metrics in v1/v2; storage/file metrics in v3 |
| Runtime | Is the process starved for resources? | Heap/allocated memory, GC, goroutines, CPU, and RSS |
| Host | Is the host running out of resources? | CPU, RAM, disk free, disk I/O latency, network |

Exact metric names vary by version and build. Always read `HELP`/`TYPE` in the exposition or inspect Telegraf output instead of copying metric names from another version.

### 9.1. Counters and Rates

Counters are typically cumulative totals since process startup. To observe requests/second or bytes/second, compute a rate/delta over a time window and handle resets on process restart. Do not alert solely on an absolute counter value.

### 9.2. Gauges and Thresholds

Gauges reflect state at scrape time, such as current goroutines or active requests. For gauges, use a sustained time window to avoid alerting on a very brief spike if it does not represent an ongoing incident.

### 9.3. Histograms and Latency

If the endpoint exposes histograms for latency, use bucket/count/sum to calculate percentiles via the method supported by your metrics system. Do not average per-instance p95 values and treat the result as a cluster-wide p95.

## 10. Independent Monitoring and Collector Reliability

### 10.1. Watcher of Watchers for InfluxDB 1.x

The watcher-of-watchers pattern places a monitoring TICK stack on hardware independent from the monitored cluster. Telegraf runs on each primary node, reads `/debug/vars`, and forwards data to the monitor. This reduces reliance on `_internal` and prevents losing monitoring history when the primary cluster fails.

### 10.2. Telegraf Must Be Fault-Tolerant

Verify:

- `interval` is not too short relative to response size and server capacity.
- `timeout` is shorter than or appropriate for the interval.
- Output has adequate retries/buffering when the monitoring backend is temporarily unavailable.
- Disk buffer capacity covers expected outages if persistent queues are enabled.
- Two duplicate collectors are not configured against the same target unnecessarily.

If a collector stops working, dashboards may show stale data without clearly indicating that the target went missing. Also monitor scrape success/last sample age and Telegraf agent health to detect data gaps.

### 10.3. Scrape Interval

A 10–30 second interval is a common starting point for many workloads, not a rigid standard. Choose an interval based on:

- Required sensitivity for incident detection.
- Size of the `/metrics` response.
- Number of nodes and collectors.
- Storage cost and cardinality.
- Load added to the server by the metrics endpoint.

Scraping every second can generate more requests and data than necessary. If detecting multi-minute trends suffices, 15- or 30-second intervals are usually easier to operate.

## 11. Securing Endpoints and Credentials

- Keep metrics endpoints on management networks; do not expose them publicly.
- Use HTTPS and valid CAs/certificates across networks.
- Issue read-only metrics tokens if the edition supports them (InfluxDB 3 Enterprise).
- For InfluxDB 2.x, use a dedicated token for the collector; avoid Operator/admin tokens if unnecessary.
- For InfluxDB 3 Core, admin tokens hold broad privileges; protect them like system administration credentials.
- Read secrets from files or a secret manager; never store tokens in repositories, command histories, or logs.
- Allow only collector IPs/identities to access `/metrics` and `/debug/vars`.
- If unauthenticated metrics endpoints are unavoidable, restrict binds/firewalls to trusted networks and confirm the exact release behavior.

The Telegraf Prometheus input supports `bearer_token` (reading the token from a file), `bearer_token_string`, HTTP Basic Authentication, and TLS client configuration. Do not put a `Bearer` prefix inside the token file because the plugin builds the Authorization header itself.

## 12. Distinguishing Usage Telemetry from Metrics Endpoints

InfluxDB 3 Core and Enterprise also include usage telemetry sent to InfluxData. This is a separate mechanism, not Prometheus `/metrics` scraping:

- Collects product usage metrics such as process CPU/memory, write/query counts, Parquet file/row counts, and Processing Engine trigger counts.
- Certain metrics are sampled every 60 seconds, and telemetry is uploaded roughly once per hour.
- According to product documentation, usage telemetry does not send database contents, query text, or user data.
- Can be opted out via `--disable-telemetry-upload` or `INFLUXDB3_DISABLE_TELEMETRY_UPLOAD=true`.

Disabling usage telemetry does not disable the `/metrics` endpoint. Conversely, scraping `/metrics` with Telegraf neither enables nor disables usage telemetry.

## 13. Common Error Matrix

| Symptom | Possible Cause | Resolution |
|---|---|---|
| InfluxDB 1.x `/debug/vars` returns 404 | Wrong port/path, HTTP endpoint disabled, or reverse proxy not forwarding path | Check local endpoint, bind address, and proxy route |
| Telegraf `inputs.influxdb` fails to parse `/metrics` | JSON plugin used on Prometheus text | Use `inputs.prometheus` for `/metrics` |
| InfluxDB 2.x `/metrics` returns 404 | `metrics-disabled` enabled or endpoint blocked by proxy | Check `INFLUXD_METRICS_DISABLED`, CLI flags, and proxy |
| `/metrics` returns 401 | Missing/invalid token or wrong Authorization scheme | For v2/v3 use Bearer token per API docs; check secret file |
| `/metrics` returns 403 on Enterprise 3 | Token is a database token instead of a system token | Issue `system:metrics:read` |
| Telegraf reports TLS handshake error | CA/SAN/hostname mismatch or expired certificate | Update CA/certificate and use matching hostname in URL |
| Scrape succeeds but no new data arrives | Output error, invalid write token, or wrong backend/bucket/database | Check Telegraf output logs and query the backend |
| Data appears as one overly wide table in InfluxDB 3 | Prometheus `metric_version = 2` creates a sparse wide table | Choose `metric_version = 1` when writing to InfluxDB 3 |
| Abnormal cardinality growth | Dynamic Prometheus labels or tags with unique values | Drop unneeded labels, use taginclude/tagexclude |
| Gaps in dashboard | Collector stopped, scrape timeout, or backend disconnected | Monitor last sample age, Telegraf health, and output retries |
| InfluxDB CPU spikes after enabling monitoring | Interval too short or oversized metrics response | Increase interval, filter metrics, move collection off-node |
| `_internal` overloads cluster | Writing self-monitoring metrics on busy production workload | Use external Telegraf watcher and consider `store-enabled = false` |

## 14. Practice Exercises

### Exercise A — Choosing the Right Plugin for InfluxDB 1.x

An InfluxDB 1.x instance exposes `/debug/vars` in JSON format. Which Telegraf input should you use?

**Answer:** `[[inputs.influxdb]]` with `urls = ["http://localhost:8086/debug/vars"]`. `inputs.prometheus` is used only when scraping Prometheus text endpoints such as `/metrics`.

### Exercise B — Choosing the Right Plugin for InfluxDB 2.x

An InfluxDB 2.x instance exposes `/metrics` and requires a token. Which configuration fits?

**Answer:** `[[inputs.prometheus]]`, URL `/metrics`, `metric_version = 1`, and `bearer_token` pointing to a secret file containing the token. Check `metrics-disabled` if the endpoint does not respond.

### Exercise C — Granting Metrics Permissions on Enterprise 3

Telegraf only needs to read `/metrics` on InfluxDB 3 Enterprise. Should you grant a database token `db:ops:read`?

**Answer:** No. Create a `system:metrics:read` system token. Database tokens do not have permission to call the system metrics endpoint.

### Exercise D — Why Not Rely Solely on the Internal Database?

An InfluxDB 1.x cluster is overloaded. The operations team wants to monitor the cluster using `_internal`. What risk must be considered?

**Answer:** Writing internal metrics adds overhead on an already busy cluster. Use Telegraf to read `/debug/vars` and forward to an independent monitoring instance; consider disabling `store-enabled` once external collection is verified.

### Exercise E — Metrics Not Landing Cleanly in InfluxDB 3

Telegraf scrapes successfully, yet the monitoring database shows a wide table with many null columns. What is a likely cause?

**Answer:** The Prometheus input is using `metric_version = 2`. Switch to `metric_version = 1` when writing to InfluxDB 3 so each Prometheus metric is stored as a separate measurement/table.

## 15. Production Deployment Checklist

- [ ] Identified exact InfluxDB version, edition, and endpoints.
- [ ] Selected `/debug/vars` or `/metrics` according to the format.
- [ ] Distinguished server metrics, host metrics, and health checks.
- [ ] Verified endpoint with an HTTP request before configuring collectors.
- [ ] Used the Telegraf input plugin matching the version.
- [ ] Authenticated using a least-privilege token/credential.
- [ ] Enabled TLS and valid CAs/certificates.
- [ ] Configured appropriate scrape intervals and timeouts.
- [ ] Filtered unnecessary metrics/labels and controlled cardinality.
- [ ] Selected `metric_version = 1` if writing Prometheus metrics to InfluxDB 3.
- [ ] Forwarded metrics to an independent monitoring backend.
- [ ] Verified output and timestamps in the backend.
- [ ] Monitored collector health and last sample age.
- [ ] Accounted for `_internal` overhead in InfluxDB 1.x production.
- [ ] Separated InfluxDB 3 usage telemetry from the `/metrics` endpoint.
- [ ] Created dashboards/alerts for scrape failures, write/query, runtime, and host resources.

## 16. Official Documentation References

1. [InfluxDB 1 OSS — internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — internal metrics, internal database, overhead, and external monitoring.
2. [InfluxDB 1 OSS — Configure a watcher of watchers](https://docs.influxdata.com/influxdb/v1/administration/monitor/external-monitor-setup/) — Telegraf on each node, `/debug/vars`, and independent monitoring instance.
3. [InfluxDB 1 OSS — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/) — `SHOW STATS`, internal database, and `/metrics`.
4. [Telegraf — InfluxDB input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/influxdb/) — scraping `/debug/vars` for InfluxDB v1 and recommending Prometheus input for v2.
5. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/api/metrics/) — `/metrics`, Bearer token, and Prometheus exposition.
6. [InfluxDB OSS v2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — BoltDB, Go runtime, HTTP API, storage, services, and tasks metric groups.
7. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `metrics-disabled`.
8. [Telegraf — Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scrape URLs, bearer token, TLS, and metric version.
9. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — `/health`, `/ping`, and `/metrics`.
10. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — server metrics endpoint and health authentication.
11. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — `system:metrics:read` system token.
12. [InfluxDB 3 Core — Usage telemetry](https://docs.influxdata.com/influxdb3/core/reference/telemetry/) — usage telemetry data, frequency, and opt-out.
13. [Telegraf — Scrape Prometheus endpoints](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/) — `metric_version = 1` when writing Prometheus metrics into InfluxDB 3.
14. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — Telegraf 1.38.0+ requirement, token, and database.
15. [InfluxDB 3 Core — System Metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/) — plugin collecting CPU, memory, disk, and network via Processing Engine.
16. [InfluxDB 3 Enterprise — System Metrics plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/system-metrics/) — triggers, package dependencies, metric groups, and troubleshooting.

**Remember:** InfluxDB 1.x uses `/debug/vars` with Telegraf `inputs.influxdb` for subsystem metrics; v1 `/metrics` is primarily Go runtime. InfluxDB 2.x and 3.x use Prometheus-compatible `/metrics` with `inputs.prometheus`. InfluxDB 3 Enterprise can issue a `system:metrics:read` system token; Core follows the authentication model of the running release and requires protecting admin credentials. Collect metrics into an independent monitoring backend, monitor both the collector and host, and verify data actually arrives before considering monitoring operational.
