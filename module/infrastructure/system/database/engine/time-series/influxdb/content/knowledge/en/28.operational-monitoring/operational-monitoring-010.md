# Authoring On-Call Operations Runbooks and Collecting Incident Evidence

> **Chapter:** Operational Monitoring  
> **Scope:** InfluxDB OSS 1.x, InfluxDB OSS 2.x, InfluxDB 3 Core/Enterprise/Cloud, and Telegraf. This lesson guides you through building on-call runbooks, executing controlled incident response, capturing technical evidence, verifying recovery, and performing shift handovers. Diagnostic endpoints and commands differ across generations; always verify the exact product, version, and topology before acting.

## 1. Learning Objectives

After this lesson, an on-call responder will be able to:

1. Identify InfluxDB incidents from alerts, logs, user reports, or missing-data indicators.
2. Classify impact severity and coordinate roles during an on-call shift.
3. Determine scope, timeline, dependent services, and impact start time.
4. Preserve evidence prior to restarts, failovers, config changes, or recovery actions.
5. Use health endpoints, Prometheus metrics, logs, system stats, and Telegraf self-metrics accurately by version.
6. Distinguish ingest, query, storage, resource, network, authentication, and downstream alerting failures.
7. Record timelines, hypotheses, actions, outcomes, and decisions in an incident record.
8. Verify recovery via end-to-end tests and live production data.
9. Hand over shifts cleanly and author post-incident reviews with measurable preventive actions.

## 2. Principles of On-Call Operations

A good runbook enables an on-call responder to handle incidents even without knowing every corner of the system. Each step should answer four questions: what to do, where to execute it, which evidence to save, and what criteria permit advancing to the next step.

### 2.1. Preserve Evidence Before Changing State

Database state can change or disappear after a restart:

- In-memory counters, queues, goroutines, caches, and certain node statistics may reset.
- Logs may rotate or containers may be replaced.
- In-flight requests, connections, and retry states vanish when the process stops.
- Failovers may change which node holds leadership or holds the latest data.

Before restarting, killing processes, scaling deployments, altering routing, running manual compactions, deleting files, or restoring backups, capture at minimum: UTC timestamp, health, version/build, metrics snapshot, log window, resource usage, disk state, network status, and recent changes. If the service poses immediate risk to data integrity or security, prioritize approved containment; record which evidence could not be captured and why.

### 2.2. Separate Observation from Intervention

During initial triage, favor read-only operations: health checks, metrics scrapes, log reads, process status, disk/network inspection, and time-bounded diagnostic queries. Do not run full-history queries, long profiles, or heavy data scans just to "poke around."

Every change should record:

- Who performed it and who approved it if required by policy.
- Start and end timestamps.
- Pre-change state and rationale.
- Observed outcome and rollback path.

### 2.3. Use Consistent Clocks and Timezones

Record timelines in UTC (ISO 8601), e.g., `2026-12-07T09:42:15Z`. If systems display local time, record the offset or timezone alongside it. Check NTP/clock skew across Telegraf, InfluxDB, proxies, message brokers, and application hosts. Clock drift can make data appear late, fall outside query ranges, or distort event ordering.

### 2.4. Never Treat One Health Check as Sufficient Proof

HTTP `200` or `status=pass` indicates only that certain health checks passed at probe time. It does not prove:

- All Telegraf agents are still collecting data.
- New data is reaching the right bucket/database.
- Application queries meet SLAs.
- Data is free from delays, loss, or duplicates.
- Alert notifications reach the right recipients.

Runbooks must verify the full data path from source to consumer.

## 3. Classifying Incident Severity

Severity reflects impact on services and users, not merely CPU percentage or log error volume. Tune specific thresholds to your organization's SLAs, RTO/RPO, and deployment scale.

| Level | Impact | Examples | On-Call Action |
|---|---|---|---|
| SEV-1 / Critical | Widespread ingest/query outage, risk of data loss/corruption, or severe security impact | Multiple apps cannot write; cluster unavailable; suspected token leak; failing data volume | Activate incident commander, notify incident channel, prioritize data preservation and service restoration |
| SEV-2 / High | Critical group impacted, elevated latency, or one node/tenant down with alternatives available | One region/sensor group losing data; query SLA breached; steadily growing backlog | Investigate immediately, assign technical lead, post periodic updates per policy |
| SEV-3 / Moderate | Bounded degradation with workaround and no evidence of data loss | Single Telegraf agent failing; slow dashboard; single broken alert rule | Create ticket/incident, resolve during shift or route to owning team |
| SEV-4 / Low | Isolated warning or minor drift without service impact yet | Single retry, disk projected near threshold, certificate nearing expiry | Log, monitor trend, schedule remediation |

### 3.1. Factors to Evaluate

- **Scope:** one sensor, one host, one bucket/database, one tenant, or the entire cluster.
- **Data impact:** is new data lost, duplicated, mis-timestamped, or merely delayed?
- **Read/write symmetry:** are writes, queries, UI, APIs, and exports affected equally?
- **Fallback options:** are alternate nodes, regions, replicas, local buffers, or replayable sources available?
- **Trajectory:** is the incident escalating rapidly, steady, or self-recovering?
- **Secondary risk:** full queues, disk exhaustion, retry storms, alert storms, or downstream overload.

Never downgrade severity solely because the health endpoint returns healthy while users still miss data or fail SLAs.

## 4. On-Call Shift Roles

In smaller setups, one person may wear multiple hats; for SEV-1/SEV-2, separating roles prevents confusion.

| Role | Responsibilities |
|---|---|
| Incident commander (IC) | Confirms severity, coordinates responders, sets priorities, approves risky steps, and posts overall status updates |
| Technical lead / Database on-call | Investigates InfluxDB, Telegraf, storage, queries, networking, and proposes technical actions |
| Evidence recorder | Maintains timeline, saves snapshots, commands/outputs, log references, changes, and decisions |
| Service owner | Confirms business impact, critical data sets, recovery criteria, and backfill approval |
| Communications lead | Sends templated updates stating confirmed impact, workarounds, and next update time |
| Escalation owner | Engages infrastructure, storage, network, security, cloud provider, or vendor support teams |

Whoever executes a change should not unilaterally declare it successful without an independent check. The IC holds authority to advance from triage into containment/recovery during severe incidents.

## 5. Incident Response Lifecycle

~~~mermaid
flowchart TD
    A["Alert / user report"] --> B["Verify and create incident ID"]
    B --> C["Classify severity, assign roles"]
    C --> D["Capture initial evidence"]
    D --> E["Isolate: source, network, InfluxDB, consumer"]
    E --> F{"Confirmed evidence-backed hypothesis?"}
    F -->|No| G["Collect more read-only data"]
    G --> E
    F -->|Yes| H["Approved containment / workaround"]
    H --> I["Controlled recovery"]
    I --> J["End-to-end verification and monitoring"]
    J --> K{"Recovery criteria met?"}
    K -->|No| E
    K -->|Yes| L["Handover, close incident, postmortem"]
~~~

### 5.1. Confirming the Alert

1. Check whether the alert is a duplicate, stale, or self-resolved.
2. Identify which monitoring system emitted it, which metric, which hostname/instance, and the trigger condition.
3. Cross-verify via an independent source: health endpoint, client errors, Telegraf self-metrics, or a test write/read.
4. Assign a unique incident ID, e.g., `INC-2026-1207-0042`.
5. Record detection time, impact start time (if known), reporter, and initial severity.

Never close an alert simply because it cleared. Determine whether the metric genuinely recovered, scraping stopped, or the alerting pipeline broke.

### 5.2. Isolating the Scope

Trace the path:

`Sensor / Application → Telegraf / Collector → Network / Proxy → InfluxDB API → Storage → Query / Dashboard / Alert consumer`

At each hop, ask:

- Are requests being sent?
- Are responses arriving, with what status codes and latency?
- Do sent and received point/byte counts match?
- Are retries/backoffs rising?
- Does data appear in the target bucket/database?
- Is the consumer querying the right database, retention, measurement/table, and time range?

Distinguish "no data" from "cannot read data": data may already be persisted while queries use the wrong token, database, bucket, measurement, timezone, or retention window.

### 5.3. Formulating Testable Hypotheses

A strong hypothesis looks like:

> Starting at 09:10 UTC, Telegraf on host `sensor-gw-17` shows rising `metrics_dropped`; the InfluxDB endpoint still passes health checks. The fault likely lies in this agent's output/network/token. Checking output logs and TCP/TLS connectivity to the endpoint will distinguish an auth error from a reachability failure.

Avoid vague hypotheses like "InfluxDB is slow." Every hypothesis needs confirming signals, refuting signals, and a concrete read-only next step.

## 6. Preparing the Incident Record and Evidence Bundle

Every incident needs a folder or ticket linking to captured evidence. Never leave critical diagnostic data trapped in an engineer's local terminal.

### 6.1. Recommended Directory Structure

~~~text
INC-2026-1207-0042/
  00-summary/
    incident.yaml
    timeline.md
    impact.md
  01-health/
    influxdb-health.json
    readiness.txt
    ping-headers.txt
  02-metrics/
    influxdb-metrics-before.prom
    telegraf-internal-before.lp
    host-resources.txt
  03-logs/
    influxdb.log
    telegraf.log
    proxy.log
    application.log
  04-network/
    dns.txt
    connectivity.txt
    tls-handshake.txt
  05-data-checks/
    write-test.txt
    query-test.txt
    sample-window.csv
  06-changes/
    change-log.md
    config-diff-redacted.txt
  07-recovery/
    health-after.json
    metrics-after.prom
    end-to-end-check.md
  08-review/
    handover.md
    postmortem.md
~~~

This is a logical layout; ticketing systems or object storage can stand in for directories. Avoid storing raw payloads containing personal data or secrets unless required.

### 6.2. Mandatory Metadata in the Incident Record

| Field | Contents |
|---|---|
| Incident ID | Unique ID, never reused |
| Severity / Status | SEV-1…SEV-4; Investigating, Mitigating, Monitoring, Resolved |
| Service / Environment | Module, production/staging, region/cluster |
| Product / Version / Build | InfluxDB OSS v1/v2, 3 Core/Enterprise/Cloud; version/build/commit |
| Topology | Single node, HA/Enterprise cluster, proxy, container, Kubernetes, Cloud |
| Start / Detect / Resolve time | ISO 8601 UTC; distinguish impact onset from detection time |
| Reporter / IC / Technical lead | Assignee per role |
| Impact | Affected hosts, tenants, databases/buckets, measurements/tables, sources, and consumers |
| Data integrity | Lost, delayed, duplicated, out-of-order, unknown, or unverified |
| Last known good | Latest timestamp with confirmed healthy data |
| Recent changes | Deployments, configs, certificates, tokens, firewalls, storage, schemas, or traffic shifts |
| Evidence references | Paths/tickets/URIs and file checksums |

### 6.3. Initial Snapshot

Within the first 5–10 minutes, severity permitting, collect:

1. UTC timestamp, host, process/container/pod, and version/build.
2. Health/readiness/ping responses, including HTTP status, headers, and response body.
3. Metrics endpoint snapshot, if enabled and accessible.
4. Logs from InfluxDB, Telegraf, proxies, and applications over the relevant window.
5. CPU, memory, disk free/inodes, disk latency, network errors, and open file descriptors.
6. Queue/retry/drop counters on Telegraf or upstream collectors.
7. A small diagnostic query with bounded time range and row count.
8. Change logs and latest deployment status.

In Kubernetes, save pod/node states, events, and logs from the exact containers:

~~~bash
kubectl get pods -n telemetry -o wide
kubectl describe pod influxdb-0 -n telemetry
kubectl get events -n telemetry --sort-by=.lastTimestamp
kubectl logs influxdb-0 -n telemetry --all-containers=true --since=30m
~~~

Substitute your actual namespace, pod, and container names. When Telegraf runs as a Windows service, inspect Windows Event Logs in addition to the agent's configured log file.

### 6.4. Recording Commands and Outputs

Each command record should capture:

~~~text
Evidence ID: E-014
Incident: INC-2026-1207-0042
Captured at: 2026-12-07T09:42:15Z
Host: influxdb-01
Operator: oncall-db
Command: curl ... /health
Exit code: 0
Output file: 01-health/influxdb-health.json
SHA-256: <hash>
Interpretation: endpoint returned status=pass; end-to-end write/query not yet verified
~~~

Record both exit codes and stderr. If a command fails, the error output is evidence too—do not delete it and replace it with a later successful run.

### 6.5. Configuration and Change Evidence

Save the deployed configuration revision, commit/release ID, and redacted pre/post diffs. Redact:

- API tokens, passwords, client secrets, private keys, and certificate private material.
- Connection strings containing credentials.
- Emails, user IDs, public IPs, or sensitive payloads if required by policy.

Do not dump entire environment blocks or raw configs into tickets if they contain secrets. Record variable/setting names and whether they are configured, omitting secret values.

## 7. Evidence Integrity, Security, and Retention

### 7.1. Protecting Evidence

- Use storage/ticketing systems with access controls and audit logs.
- Separate incident evidence read permissions from edit/delete permissions.
- Keep immutable originals where required by security/compliance policies.
- Record SHA-256 checksums for key files; never modify originals after hashing.
- Document every redacted or reformatted copy.
- Apply retention per incident, privacy, and legal-hold policies.

### 7.2. Avoid Exposing Secrets During Investigations

Metrics labels, logs, and query strings may contain tenant names, hosts, emails, token fragments, or user data. Before sharing with vendors or external teams:

1. Redact secrets and personal data.
2. Preserve timestamps, error codes, field names, and structures needed to reproduce the fault.
3. Use consistent correlation IDs/host aliases so investigators can still trace events.
4. Note which files were redacted and by whom.

### 7.3. When to Escalate to Security

Trigger the security incident process if there are signs of leaked tokens, unauthorized access, tampered/deleted data, unexpected public exposure of admin endpoints, or modified logs/audits. Do not immediately rotate tokens or delete users before capturing scope and required evidence unless urgent containment is approved by the security lead.

## 8. Identifying Product, Version, and Topology Before Diagnosing

InfluxDB v1, v2, and v3 differ in APIs, data models, and diagnostic tools. Never apply one generation's commands to another.

### 8.1. Identifying the Version

For OSS v1/v2:

~~~bash
influxd version
~~~

For InfluxDB 3:

~~~bash
influxdb3 --version
~~~

Without shell access, call the generation-appropriate ping endpoint and save response headers. InfluxDB v1 typically returns version in the `X-Influxdb-Version` header; InfluxDB 3 Core/Enterprise/Cloud return version in the GET `/ping` body/headers depending on release.

Never guess versions from container names or dashboards. Record edition (OSS, Enterprise, Cloud), version, build/commit, and capture timestamp.

### 8.2. Documenting Topology

Sketch the components quickly:

~~~mermaid
flowchart LR
    A["Sensors / Applications"] --> B["Telegraf / Collectors"]
    B --> C["Proxy / Load balancer"]
    C --> D["InfluxDB nodes"]
    D --> E["Storage / Object store"]
    D --> F["Query clients / Dashboards"]
    F --> G["Alert / Notification system"]
~~~

Document:

- Hostname, role, and region of every node.
- Presence of reverse proxies/load balancers.
- Whether storage is local disk, network volume, or object storage.
- Whether Telegraf agents run on hosts, containers, or Kubernetes.
- Query/alert consumers and notification destinations.
- Backup/replication/HA setup.
- Which streams permit retries or replays.

## 9. Health, Readiness, and Metrics by Generation

### 9.1. Quick Comparison Table

| Product | Health / Version | Internal Metrics / Diagnostics | On-Call Notes |
|---|---|---|---|
| InfluxDB OSS v1 | `GET /ping`; `GET /health` on supported builds | `/metrics` Prometheus; `/debug/vars`; `SHOW STATS`; `SHOW DIAGNOSTICS`; `_internal` | `/ping` defaults to 204; `SHOW STATS` resets on restart; restrict debug endpoints |
| InfluxDB OSS v2 | `GET /health`; `GET /ready`; `GET /ping` | `GET /metrics` Prometheus; `/debug/pprof` | `/health` returns JSON checks; v2.10+ adds richer diagnostics; auth mode may hide checks/version from unprivileged callers |
| InfluxDB 3 Core / Enterprise | `GET /health`; `GET /api/v1/health`; `GET /ping` | `GET /metrics` Prometheus; logs/system tables; system metrics plugin if configured | `/health` and `/metrics` require auth by default per current docs; `/ping` requires GET, HEAD returns 404 |
| InfluxDB 3 Cloud | `GET /ping` | Service-provided APIs/telemetry and observability | `/health` unsupported; use `/ping` to verify reachability/version |

Endpoints may behave differently behind proxy rewrites, auth middleware, or hardening. Verify directly from the client network and save full response bodies/headers rather than merely writing "curl succeeded."

### 9.2. Interpreting Health and Readiness

- **Liveness:** is the process still responding?
- **Readiness:** is the instance ready to handle workloads?
- **Health:** how are internal checks passing/failing?
- **Metrics:** performance/resource trends and workload counters.
- **Synthetic checks:** small write/read exercises over the real API path.

Do not treat liveness as readiness. During startup/recovery, a process may be alive yet unready to serve queries/writes. Conversely, a health endpoint may report pass while a specific bucket or Telegraf agent is failing.

### 9.3. Metrics to Track

Organize metrics across four layers:

| Layer | Signal Group | Examples |
|---|---|---|
| Service | Availability, requests, errors, latency | health, HTTP 4xx/5xx, write/query request rates, p50/p95/p99 |
| Database | Query/write engine, cache, compaction, WAL/TSM/Parquet | query duration, rejected writes, queues, compaction backlog, file counts |
| Host / Runtime | CPU, memory, GC, goroutines/threads, file descriptors | RSS, heap, GC pauses, load, disk IOPS/latency, inodes |
| Pipeline | Collector, network, proxy, consumer | gathered/written/dropped metrics, retries, queue depth, scrape freshness |

Never look at absolute numbers alone. Compare against baselines for the same time of day, day of week, traffic volume, and node count. Counter growth is normal; what matters is rate of growth, error ratios, and correlation with latency/backlogs.

## 10. Diagnostic Procedure for InfluxDB OSS 1.x

### 10.1. Checking Process and Version

~~~bash
influxd version
sudo systemctl status influxdb
sudo journalctl -u influxdb --since "30 minutes ago" --no-pager
~~~

If installed via another package/service manager, use the deployment's exact service manager and log paths. Save exit codes, restart counts, and process start timestamps.

### 10.2. Ping and Version Header

~~~bash
curl -sS -D ping-headers.txt -o ping-body.txt \
  -w "http_code=%{http_code} total=%{time_total}\n" \
  http://127.0.0.1:8086/ping
~~~

InfluxDB v1 `/ping` usually returns `204 No Content`. The `X-Influxdb-Version` header identifies the version. If authentication and ping auth are enabled, requests require credentials; do not assume the service is down from HTTP 401.

### 10.3. SHOW STATS and SHOW DIAGNOSTICS

Run read-only InfluxQL queries via CLI:

~~~sql
SHOW STATS;
SHOW DIAGNOSTICS;
SHOW STATS FOR 'indexes';
~~~

`SHOW STATS` returns statistics for enabled components; values live in memory and reset on node restart. `SHOW DIAGNOSTICS` reports build info, uptime, hostname, config, memory, and Go runtime. Save outputs before restarting. On clusters, run against each node and label by hostname/role.

### 10.4. _internal and /debug/vars

InfluxDB v1 can write internal runtime/performance metrics to the `_internal` database; query via InfluxQL:

~~~sql
SHOW MEASUREMENTS ON "_internal";
SELECT * FROM "_internal".."httpd" WHERE time > now() - 15m LIMIT 20;
~~~

Actual measurements depend on version and enabled components; verify schemas before writing dashboard queries. `SHOW STATS` and `_internal` are not identical: `SHOW STATS` is an in-memory snapshot, whereas `_internal` is a time series stored over time.

`/debug/vars` returns internal stats; `/debug/pprof` provides runtime profiles. Debug endpoints may expose sensitive operational details and create load during profiling. Access only from management hosts/localhost, enforce auth/firewalls, and limit profiling to agreed durations.

**Production note:** InfluxDB v1 docs warn that storing `_internal` can add unnecessary overhead on busy clusters. Do not enable or increase internal metric collection frequency while a cluster is overloaded without evaluating impact. You can scrape `/metrics` to an external monitoring system to offload observability from the troubled database.

### 10.5. /metrics and pprof

`GET /metrics` exports Prometheus exposition format on supported builds. Check `ping-auth-enabled`, which affects authentication for `/ping`, `/metrics`, and legacy status endpoints; `pprof-auth-enabled` controls auth on debug endpoints where supported.

Never expose `/debug/pprof`, `/debug/vars`, or `/debug/requests` to the Internet. When capturing CPU/heap profiles, log start/end times and profile duration, and avoid capturing multiple concurrent profiles on an overloaded node.

## 11. Diagnostic Procedure for InfluxDB OSS 2.x

### 11.1. Health, Readiness, and Ping

~~~bash
curl -sS -D ping-headers.txt -o ping-body.txt \
  -w "http_code=%{http_code} total=%{time_total}\n" \
  http://127.0.0.1:8086/ping

curl -sS -D health-headers.txt -o health.json \
  http://127.0.0.1:8086/health

curl -sS -D ready-headers.txt -o ready.txt \
  http://127.0.0.1:8086/ready
~~~

When auth is enabled, pass the token from a protected secret/environment; never put literal tokens in tickets or command histories:

~~~bash
curl -sS \
  -H "Authorization: Bearer $INFLUX_TOKEN" \
  http://127.0.0.1:8086/health
~~~

Inspect `status` and `checks` in the JSON. InfluxDB OSS 2.10 improves health/startup diagnostics; with `health-auth-mode` or `hardening-enabled`, callers lacking operator permissions may not see check messages, measure groups, version, or commit. An HTTP status code alone is insufficient to interpret health payloads.

### 11.2. Metrics Endpoint

~~~bash
curl -sS \
  -H "Authorization: Bearer $INFLUX_TOKEN" \
  http://127.0.0.1:8086/metrics \
  -o influxdb-metrics.prom
~~~

`/metrics` outputs Prometheus text format and may include BoltDB, Go runtime, HTTP API, objects/queries, services, storage, and tasks groups depending on version. The endpoint can be disabled with `metrics-disabled`. On 404 or missing data, verify version, endpoint config, proxy paths, and access permissions before assuming database failure.

### 11.3. Logs and Runtime Diagnostics

~~~bash
sudo journalctl -u influxdb --since "30 minutes ago" --no-pager
~~~

Inspect logs for startup, query/write errors, compaction, storage, task scheduler, token/auth, and connection failures. Enable debug logs or pprof only to test a specific hypothesis; overly verbose logs may expose query text, hostnames, or sensitive metadata while adding disk I/O.

### 11.4. Reading Metrics by Trend

Questions to answer:

- Did the request rate drop abnormally, or did upstream stop sending?
- When did write/query error rates begin climbing?
- Does latency rise alongside CPU, disk I/O, or queueing/backpressure?
- Is heap/RSS climbing steadily or merely tracking traffic?
- Are tasks/compactions building backlogs?
- Are bulk token/auth errors appearing after a rotation?

Never treat a single metric as the root cause. Align time series from the server, host, Telegraf, and applications along a single UTC timeline.

## 12. Diagnostic Procedure for InfluxDB 3 Core, Enterprise, and Cloud

### 12.1. InfluxDB 3 Core / Enterprise

The Server Information API provides:

- `GET /health` or `GET /api/v1/health`: checks whether the service is running; returns `OK` on success.
- `GET /metrics`: Prometheus-compatible server metrics.
- `GET /ping`: version/build/process details.

Examples:

~~~bash
curl -sS -D health-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/health

curl -sS -D metrics-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/metrics \
  -o influxdb3-metrics.prom

curl -sS -D ping-headers.txt \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  https://localhost:8181/ping \
  -o ping.json
~~~

Current Core documentation requires authentication by default for the health endpoint; metrics endpoints must also respect your release's auth policy. Some releases permit opting out of auth for health/ping/metrics; do not open public unauthenticated access just to make scraping easier. `/ping` requires GET; HEAD can return 404, so never use HEAD to probe v3.

### 12.2. InfluxDB 3 Cloud

InfluxDB 3 Cloud does not support `/health` the way Core/Enterprise do; that endpoint returns 404. Use GET `/ping` to check reachability and version. Cloud endpoints require authentication per docs; if `/ping` works while queries fail with 403, inspect token permissions and database scope.

On managed Cloud, responders cannot access backend host logs, processes, or filesystems. Evidence bundles should focus on API responses, client/Telegraf logs, request timings, token scopes (never the tokens themselves), control-plane service status/usage, and provider support references.

### 12.3. System Metrics Plugin and Processing Engine Logs

InfluxDB 3 Core offers a System Metrics Plugin to gather host CPU, memory, disk, and network metrics. It is an optional plugin/trigger requiring setup—never assume every Core instance has it active.

When deployed, trigger logs may be stored in `system.processing_engine_logs` within the trigger's database:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'system_metrics_trigger'
ORDER BY event_time DESC
LIMIT 20;
~~~

Confirm the database and trigger names match your deployment. If trigger intervals are too short or monitor too many disk partitions, the plugin itself can increase CPU usage. When CPU spikes coincide with trigger runs, inspect trigger intervals and plugin logs before blaming the query engine.

Do not confuse usage telemetry sent to InfluxData with the local metrics endpoint. Usage telemetry captures product usage metrics under the telemetry policy; `/metrics` is the local API for instance monitoring.

## 13. Monitoring Telegraf and the Collector Pipeline Itself

InfluxDB can be healthy while Telegraf has stopped collecting, filled its queues, or stalled in output retries. Every agent needs self-monitoring and centralized logs.

### 13.1. Enabling the Internal Input Plugin

~~~toml
[[inputs.internal]]
  ## Collect Telegraf memory statistics.
  collect_memstats = true

  ## Collect Go runtime metrics if needed.
  collect_gostats = false

  ## Separate stats per plugin instance.
  per_instance = true
~~~

Useful measurements:

| Measurement | Field / Signal | Diagnostic Meaning |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Metrics collected by the agent |
| `internal_agent` | `metrics_written` | Metrics written through output pipelines |
| `internal_agent` | `metrics_dropped` | Metrics discarded/dropped |
| `internal_agent` | `gather_errors` | Input plugins encountering gather errors |
| `internal_agent` | `gather_timeouts` | Input gather timeouts |
| `internal_gather` | `gather_time_ns` | Gather duration per input |
| `internal_gather` | `gather_timeouts` | Timeouts per input |
| `internal_write` | `buffer_size` / `buffer_limit` | Output buffer usage and buffer cap |
| `internal_write` | `metrics_dropped` | Metrics dropped in the output pipeline |

Exact measurement/field names may vary across Telegraf versions and plugins. Verify live output metrics on the target agent before writing alerts. `buffer_size` climbing toward `buffer_limit` shows the output cannot keep up with gather rates; once full, metrics can be dropped.

### 13.2. Distinguishing Gather Errors from Write Errors

- `metrics_gathered` drops: check input plugins, OS/API read permissions, DNS, sensor gateways, and gather schedules.
- `gather_errors` rises: inspect logs for the corresponding input and source endpoint.
- `metrics_dropped` rises: check filters, processors, output queues/backpressure, and output errors.
- `metrics_written` trails `metrics_gathered` persistently: check output plugins, retries, network, and server responses.
- `internal_write.buffer_size` approaches `buffer_limit`: check output latency, retries, rate limits, and destination capacity.
- Gather looks healthy yet no new points appear in the database: check output URL, bucket/database, token scope, timestamps, and retention.

Do not rely solely on fleet-wide aggregates. Use `host`/`plugin`/`instance` tags to isolate one broken agent among hundreds of healthy ones.

### 13.3. Checking Outputs and Logs

~~~bash
sudo journalctl -u telegraf --since "30 minutes ago" --no-pager
~~~

In containers:

~~~bash
docker logs --since 30m telegraf-agent
~~~

Save logs before restarting the agent. Check retry counts, HTTP statuses, TLS/auth errors, queue capacity, and the last successful output timestamp. Never copy tokens or Authorization headers into incident records.

## 14. Common Scenario Playbooks

### 14.1. Ingest Stalled or Data Arriving Late

**Symptoms:** no new data appears; write requests fail; Telegraf gathered vs. written diverge.

**Investigation sequence:**

1. Pinpoint the last-known-good UTC timestamp and identify affected sources/hosts.
2. Compare `internal_agent` or collector counters across gathered, written, dropped, and `gather_errors`.
3. Inspect Telegraf input/output logs over that exact window.
4. Test DNS, TCP/TLS, proxies, HTTP statuses, and token scope from the agent host.
5. Check InfluxDB health and metrics; inspect write request/error rates and storage pressure.
6. Run a time-bounded query on the target database/bucket to verify whether data landed.
7. If upstream keeps local buffers, verify capacity and replay policies before triggering replays.

**Do not:** restart the entire agent fleet at once; run unbounded replays before estimating duplicate/volume impact; or push new tokens/URLs fleet-wide without testing a canary agent first.

**Evidence to capture:** host/agent ID, last success, error codes, queue depth, gathered/written/dropped counts, DNS/TLS checks, write responses, and verification queries.

### 14.2. Slow Queries or Timeouts

**Symptoms:** rising dashboard/API latency, timeouts, high query concurrency, or CPU spikes.

**Investigation sequence:**

1. Record query/request ID, timestamp, database/bucket, range, and caller (redacted).
2. Measure p50/p95/p99 latency and error rates; compare against traffic-matched baselines.
3. Check whether queries open overly wide time ranges, scan too many measurements/tables, or hit high cardinality.
4. Correlate query latency with CPU, memory/GC, disk I/O, caches, compaction, and concurrent requests.
5. Run one small, time-bounded test query; avoid repeatedly re-running heavy queries.
6. Review recent deployments/config changes, schema/tag explosions, and traffic shifts.
7. If profiling is needed, get IC/technical lead approval, cap duration, and archive profiles with timestamps.

**Evidence to capture:** redacted query shape, range, request ID, latency, errors, resource snapshot, pre/post metrics, and dashboard/app version.

### 14.3. Health Failure or API Unreachable

**Investigation sequence:**

1. Check process/service/container/pod state and restart counts.
2. Check bind addresses/listeners, DNS, routes, firewalls, security groups, and TLS handshakes.
3. Probe the product/version-appropriate health/readiness/ping endpoint.
4. Read startup/error logs in the time window; look for full disks, permissions, certificates, auth, or storage mounts.
5. If the process is running while health fails, identify which check failed and which dependency it involves.
6. Restart only after saving evidence and confirming a safe restart path; in clusters, verify quorum/replication/failover first.

**Evidence to capture:** process status, version, health body, response headers, listener state, disk/mount state, logs, cluster membership, and latest restart timestamp.

### 14.4. Full Disk or Abnormal Storage Growth

**Investigation sequence:**

1. Capture disk free, inodes, mounts, filesystem errors, and growth rate.
2. Identify which volumes hold data, WAL, logs, cache, backups, or temp files.
3. Correlate ingestion rates, retention policies, compaction backlogs, and backup jobs.
4. Inspect large files read-only; never manually delete TSM/Parquet/WAL files.
5. Verify latest backup integrity and where volume expansion is possible.
6. Adjust retention or scale storage only with data owner approval and full impact awareness.

**Evidence to capture:** disk/inode snapshots, mount info, file/volume growth, redacted retention settings, compaction logs, backup status, and projected time-to-full.

### 14.5. Alerts Not Firing or Notifications Missing

**Investigation sequence:**

1. Verify whether the alert condition truly occurred and whether the underlying query returns data.
2. Check alert rule evaluations, task/monitor logs, and scheduler state.
3. Check notification endpoints, DNS/TLS, credentials, rate limits, and HTTP responses.
4. Verify the alert was not silenced, misrouted, deduplicated, or pointed at an old channel.
5. Send a controlled test notification per procedure without spamming user channels.
6. Cross-check an independent monitoring system to rule out watcher-of-watcher failures.

**Evidence to capture:** alert ID, rule revision, evaluation timestamp, result, notification attempt, response status, and receiver.

### 14.6. Suspected Data Loss, Duplication, or Wrong Timestamps

**Investigation sequence:**

1. Identify measurement/table, tag set, time range, and originating data source.
2. Compare upstream counts/sequences with queried point counts; document counting methodology and caveats.
3. Check clocks/NTP, timestamp precision, timezone conversions, and retry semantics.
4. Determine whether write retries resend identical `series+timestamp+field` or generate new timestamps.
5. Check retention/deletions, downsampling, duplicate-merge rules, and backfills.
6. Save minimal redacted data samples and the exact queries revealing discrepancies.
7. Never run bulk deletes, overwrites, or full backfills until the service owner confirms the authoritative source data.

**Evidence to capture:** redacted sample line protocol/rows, raw timestamps, precision, source sequence IDs, write logs, queries, and expected-vs-observed counts.

## 15. Recovery Criteria and End-to-End Verification

An incident moves to Resolved only when all agreed criteria are satisfied. Passing health checks is necessary, not sufficient.

### 15.1. Verification Matrix

| Layer | Check | Criterion |
|---|---|---|
| Service | Health/readiness/ping | Version-appropriate endpoints stable across multiple checks |
| Network | DNS/TCP/TLS/API | Production clients connect without bypassing policy |
| Ingest | Telegraf gathered/written/dropped; write responses | No rising errors; queues/backlogs drained to normal levels |
| Storage | Disk/inodes/compaction/volumes | Headroom meets capacity policy; no new storage errors |
| Query | Synthetic queries and application queries | Latency/errors back within SLA |
| Data integrity | Sample windows, freshness, duplicates/gaps | Service owner confirms new data is accurate and gaps are addressed or accepted |
| Alerting | Test notifications and alert evaluations | Alerts reach proper receivers without unintended mutes |
| Operations | Logs/restarts/cluster state | No restart loops, rising backlogs, or error storms |

### 15.2. Synthetic Write/Read

Use a dedicated test measurement/table and tags to avoid polluting business data. Example for InfluxDB 2.x:

~~~bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_TEST_BUCKET&precision=ns" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-binary "ops_probe,probe_id=incident-check value=1i $(date +%s%N)"
~~~

After writing, query the exact bucket/time range using the official API or client and confirm one probe point appears. This example requires a token with appropriate write and query permissions; use a separate test bucket and never write into production measurements without prior convention.

For InfluxDB v1, use a test database with `/write` and `/query` via InfluxQL. For InfluxDB 3, use `/api/v3/write_lp` or the client's compatible API, then query via SQL/InfluxQL in a test database. Never apply one identical API syntax across all generations.

### 15.3. Confirming Freshness and Backlogs

Pick one or more reference sources with timestamps/event IDs. Compare:

- Event time from sensor/application.
- Receive time at Telegraf/collector.
- Write accepted time from InfluxDB response/log.
- Query visible time at the consumer.

Differences across hops reveal whether delays sit at the source, collector, network, write queue, or query visibility layer. Never substitute server ingestion time for event time when business requirements measure latency from the sensor.

### 15.4. Post-Recovery Monitoring

Keep the incident in `Monitoring` long enough to cover at least one meaningful traffic/collection/alert cycle. Watch error rates, queues, disk growth, query latency, restart counts, and freshness. Close only when zero signs of recurrence appear and the service owner signs off.

## 16. Shift Handover

If an incident remains open at shift end, perform both a written handover and a live verbal handoff to the incoming responder.

### 16.1. Minimum Handover Template

~~~text
Incident ID / Severity / Status:
Current impact:
Start time / Last known good:
Affected nodes, buckets/databases, agents and consumers:
Confirmed facts:
Current hypotheses and evidence for/against:
Actions already taken (who / when / result):
Actions in progress:
Risks / rollback point:
Next action and owner:
Next update due:
Evidence folder / ticket links:
Secrets redacted: yes/no
~~~

### 16.2. Never Rely on Verbal Handover Alone

The incoming responder must confirm understanding of severity, impact, current state, and next actions. Explicitly designate who holds authority to approve the next change. Never leave critical background commands or terminal sessions running solely on the outgoing responder's local machine.

## 17. Closing Incidents and Post-Incident Reviews

Postmortems examine how systems and processes allowed the incident to happen, not who to blame.

### 17.1. Postmortem Structure

1. **Summary:** impact, duration, severity, affected services, and affected users.
2. **Timeline:** detection, confirmation, containment, recovery, validation, and closure.
3. **Impact:** count of agents/hosts/tenants, window of delayed/lost data, impacted queries/APIs.
4. **Root cause:** technical mechanism verified by evidence; separate root cause from contributing factors.
5. **Detection:** which alerts fired, which were missing or late.
6. **Response:** what worked well, which steps slowed response or added risk.
7. **Recovery:** workarounds, replay/backfill, data validation, and rollbacks.
8. **Follow-up:** action items, owners, due dates, success metrics, and priorities.

### 17.2. Writing Verifiable Action Items

Avoid vague actions like "improve monitoring." Write:

| Too Vague | Verifiable Action |
|---|---|
| Monitor Telegraf better | Alert when `metrics_dropped` rises for 3 consecutive cycles and include host/plugin in notifications |
| Improve disk alerts | Alert on projected time-to-full using 24-hour growth rate rather than static percentage thresholds |
| Check queries | Track p95 latency by query class and alert when breaching SLA across N consecutive windows |
| Improve on-call process | Add pre-restart evidence checklist to runbook, run a drill, and verify every field is logged |

Every action item needs an owner, due date, acceptance criteria, and a link to the originating incident.

## 18. Quick Responder Checklist

### Upon Receiving an Alert

- [ ] Verify alert, create incident ID, and record UTC timestamp.
- [ ] Classify severity and assign IC/technical lead/recorder.
- [ ] Identify InfluxDB product, version, edition, and topology.
- [ ] Identify affected data sources, agents, buckets/databases, and consumers.
- [ ] Record last-known-good and impacted time window.

### Before Restarting or Changing Anything

- [ ] Save health/readiness/ping bodies and headers.
- [ ] Save metrics snapshot and Telegraf self-metrics.
- [ ] Save log windows from InfluxDB, Telegraf, proxies, and applications.
- [ ] Save CPU/memory/disk/network snapshots.
- [ ] Save redacted version/build/config revision.
- [ ] Document hypothesis, rationale, approver, and rollback plan.

### Before Closing the Incident

- [ ] Health/readiness stable across multiple checks.
- [ ] Synthetic write/read test succeeded.
- [ ] Freshness, backlogs, and error rates returned to baseline/SLA.
- [ ] Lost/delayed/duplicated data quantified and owner accepted the plan.
- [ ] Query consumers and alert notifications operational.
- [ ] Incident timeline/evidence archived and protected.
- [ ] Handover/postmortem actions have owners and due dates.

## 19. Practice Drill: Telegraf Write-Failure Incident

**Scenario:** A factory dashboard shows no new data for 12 minutes. The InfluxDB OSS 2.x health endpoint returns pass. A group of Telegraf agents reports output retries.

### Step 1 — Create Incident Record

Generate an ID, record detection time, last-known-good, affected sites/hosts, and initial severity. Assign a timeline recorder.

### Step 2 — Capture Evidence

Save `/health`, `/metrics`, Telegraf logs, InfluxDB logs, DNS/TCP/TLS tests, and resource snapshots. Record redacted version/build and config revision.

### Step 3 — Compare Self-Metrics

Locate agents where `metrics_gathered` keeps rising while `metrics_written` is flat and `metrics_dropped` or output errors climb. Confirm which input plugins remain active.

### Step 4 — Test Connectivity Path

From an affected agent, test DNS, ports, TLS, and API response to the endpoint. Do not print tokens. Compare against a healthy agent in the same subnet.

### Step 5 — Inspect InfluxDB

Check write rate/error metrics, write endpoint logs, and disk pressure. If the database still accepts writes from healthy agents, a server-wide outage hypothesis weakens; focus on the agent, proxy route, or token scope.

### Step 6 — Test Fix on a Canary Agent

Once the root cause is identified, update one agent first, record the config diff, verify write/read, and watch its queue. Roll out to remaining agents only after the canary stabilizes.

### Step 7 — Verify Data

Compare event timestamps, expected sample counts, and query results across the gap window. Determine whether local buffers can replay; verify duplicate semantics before backfilling.

### Step 8 — Close and Review

Document the timeline, confirmed root cause, impact, evidence, and owned action items to alert on output queues/dropped metrics.

## 20. Self-Assessment Questions

1. Why must `SHOW STATS` be saved before restarting InfluxDB v1?  
   **Answer:** In-memory statistics reset when the node restarts; without saving them, pre-incident state evidence is lost.

2. Does a passing health endpoint prove Telegraf is writing data?  
   **Answer:** No. You must inspect Telegraf self-metrics/logs and end-to-end write/read behavior.

3. Does InfluxDB 3 Cloud use `/health` like Core?  
   **Answer:** No. Use GET `/ping` to check reachability/version per Cloud docs.

4. Why record UTC timestamps in incident timelines?  
   **Answer:** To align logs and metrics across hosts, regions, and timezones without misordering events.

5. When should the security incident process be triggered?  
   **Answer:** Whenever signs appear of leaked tokens, unauthorized access, tampered/deleted data, or unexpected public exposure of admin endpoints.

6. What should be checked when Telegraf `metrics_dropped` rises?  
   **Answer:** Filters/processors, output queues/backpressure, output errors, and destination endpoint responses.

7. Why shouldn't data be replayed blindly as soon as ingest recovers?  
   **Answer:** You must verify buffers, time ranges, duplicate semantics, and capacity to avoid duplicate writes or causing overload.

8. What conditions allow closing an incident?  
   **Answer:** Stable health, end-to-end ingest/query/alerting within SLA, normal backlogs/freshness, verified data integrity, and owner sign-off.

## 21. Official References

1. [Monitor InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/monitor/).
2. [InfluxDB v1 system information API](https://docs.influxdata.com/influxdb/v1/api/system-information/).
3. [InfluxDB v1 internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/).
4. [InfluxQL SHOW STATS and SHOW DIAGNOSTICS](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
5. [InfluxDB OSS v2 FAQ — service health](https://docs.influxdata.com/influxdb/v2/reference/faq/).
6. [InfluxDB OSS v2 health API](https://docs.influxdata.com/influxdb/v2/api/health/).
7. [InfluxDB OSS v2 metrics API](https://docs.influxdata.com/influxdb/v2/api/metrics/).
8. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
9. [InfluxDB 3 Core server information API](https://docs.influxdata.com/influxdb3/core/api/server-information/).
10. [InfluxDB 3 Cloud server information API](https://docs.influxdata.com/influxdb3/cloud/api/server-information/).
11. [InfluxDB 3 Core system metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/).
12. [InfluxDB 3 Core usage telemetry](https://docs.influxdata.com/influxdb3/core/reference/telemetry/).
13. [Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/).
14. [Telegraf internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
15. [InfluxDB 3 Core API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/).

**Closing principle:** An incident is handled well when the service has recovered, data has been verified, evidence suffices to explain what happened, and preventive actions have assigned owners. Never rely on a single health check, a restart, or a green dashboard as sole proof to close an incident.
