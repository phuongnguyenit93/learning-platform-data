# Monitoring Logs, Operational Metrics, and Git Resources

> **Module:** COLLABORATION_BITBUCKET — learn how to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases.  
> **Chapter:** Data Center Operations.  
> **Scope:** Self-managed Bitbucket Data Center, covering single node, cluster, Bitbucket Mesh, shared home, Git repositories, external database, remote OpenSearch, load balancers, and CI integrations. Sample logs, repository IDs, request IDs, hosts, and metrics in this lesson are illustrative data.  
> **Reference date:** December 15, 2026. Log names, retention, metrics, and behavior may vary by release; verify documentation for your exact running version before modifying configuration.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish application logs, access logs, audit logs, diagnostics logs, profiling logs, and Mesh logs.
2. Locate where logs are stored on each Bitbucket app node, Mesh sidecar, and remote Mesh node.
3. Read access logs to analyze HTTP/SSH, clone/fetch/push, response codes, bytes, latency, users, and cache behavior.
4. Use request IDs, session IDs, and Mesh execution IDs to correlate an operation across multiple logs.
5. Understand the scope and limitations of Audit logs, coverage levels, retention, the database record cap, and causes of missing events.
6. Monitor JVM, Git hosting, clone cache, back-pressure tickets, thread pools, database pools, webhook dispatch, SSH sessions, and cluster locks via JMX.
7. Enable JMX securely and collect metrics from both the Bitbucket application process and the Mesh sidecar.
8. Use in-product diagnostics, Prometheus, Grafana, and Troubleshooting and Support Tools to observe trends and detect errors.
9. Measure repository size, object/pack counts, storage/inodes, Git LFS, shared home, and Mesh disk usage at the proper layer.
10. Understand how Bitbucket manages Git repack/prune automatically and why you should not run `git gc` directly on Bitbucket-managed repositories.
11. Design dashboards, alerts, baselines, and operational check schedules.
12. Execute investigation workflows, collect support zips, protect sensitive data, and write evidence-backed incident reports.

## 1. Bitbucket Operational Observability Requires Multiple Layers

A slow request is not necessarily caused by the Bitbucket application itself. The root cause may lie in Git processes, Mesh, the database, search, storage, networking, reverse proxies, plugins, or CI clients. Multiple observability sources must be combined to avoid jumping to conclusions from a single log.

```mermaid
flowchart TB
    CLIENT["Developer / Git client / CI"] --> LB["Load balancer / reverse proxy"]
    LB --> APP["Bitbucket application node"]
    APP --> DB["External database"]
    APP --> SHARED["Shared home / repository storage"]
    APP --> MESH["Mesh sidecar / remote Mesh"]
    APP --> SEARCH["Remote OpenSearch"]
    APP --> HOOK["Webhook / CI integrations"]
    APP --> LOG["Application, access, audit, diagnostics logs"]
    MESH --> MLOG["Mesh application + access logs"]
    APP --> JMX["JMX / in-product diagnostics"]
    JMX --> APM["Prometheus / Grafana / APM"]
    LB --> EDGE["LB / proxy logs"]
    DB --> DBMON["DB metrics / slow query logs"]
    SHARED --> HOST["OS, filesystem, NFS, disk metrics"]
    MESH --> HOST
    SEARCH --> SMON["Search cluster metrics"]
```

| Layer | Observability Source | Questions to Answer |
| --- | --- | --- |
| Client/CI | Git client logs, job logs, timestamps | Is only one user/job failing, or the whole system? |
| Load balancer/proxy | Access/error logs, latency, 4xx/5xx, connection resets | Did requests reach Bitbucket? Are TLS, timeouts, or routing failing? |
| Bitbucket app | Application/access/audit/IPD logs, JMX | Is the app processing requests, waiting on threads, or waiting on DB? |
| Git/Mesh | Git hosting metrics, Mesh access/app logs, Mesh JMX | Are clones/fetches/pushes bottlenecked in Git processes or Mesh? |
| Database | Pool metrics, DB waits/slow queries, connections | Is the app waiting for connections or queries? |
| Storage | Disk free, inodes, IOPS, latency, NFS | Are repositories or shared home slow/full? |
| Search | OpenSearch logs, cluster health, indexing latency | Is code search/indexing broken while Git hosting works? |
| Integrations | Webhooks, Jenkins/Bamboo, event queues | Are build statuses, webhooks, or listeners rejected/lagging? |

**Principle:** Synchronize clocks via NTP across app nodes, Mesh nodes, DB, load balancers, and log collectors. If timestamps drift, request correlation and incident timelines become inaccurate.

## 2. Location and Purpose of Each Log Type

In Bitbucket Data Center, application logs typically reside under:

```text
$BITBUCKET_HOME/log/
```

Each app node keeps its own local logs. In a cluster, collect logs **from all nodes**, preserving node/host metadata to identify which node served each request.

| Log | Typical Location | Used For |
| --- | --- | --- |
| Application log | `log/atlassian-bitbucket.log` and rotated files | Application errors, exceptions, warnings, plugins, DB, schedulers |
| Access log | `log/atlassian-bitbucket-access.log` and rotated files | HTTP/SSH requests, users, repo paths, response/exit codes, bytes, duration |
| Audit log | `log/audit/atlassian-bitbucket-audit.log` and retention JSON files | Who changed permissions, branch restrictions, repository/project settings, user/admin actions |
| In-product diagnostics | `log/atlassian-bitbucket-ipd-monitoring.log` | Periodic metric/diagnostic samples |
| Profiler log | `log/atlassian-bitbucket-profiler.log` when profiling is enabled | Analyzing slow requests/operations |
| Mesh sidecar logs | `$BITBUCKET_HOME/mesh/logs/` | Bitbucket node's Mesh sidecar |
| Remote Mesh logs | `<MESH_HOME>/logs/` on each Mesh node | Requests, transactions, repository operations, and errors on the Mesh node |
| Legacy search log | `search/bitbucket_search.log` may appear in older search setups | Legacy search service logs; for versions using remote OpenSearch, inspect logs on search nodes |
| OS/service logs | `systemd`/`journald`, kernel, filesystem, NFS, container runtime | Process exits, OOM killer, disk/network/filesystem errors |

Do not assume every file in the table is always present. Some logs are generated only when the corresponding feature or diagnostics are enabled; paths can vary by deployment configuration.

### 2.1. Application Log

`atlassian-bitbucket.log` typically contains fields:

- Date and time.
- Log level: `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`.
- Thread name.
- Request ID if the log line occurs inside a request context.
- Logger/class name.
- Message and stack trace.

How to read:

1. Start from the timestamp and timezone reported by the user/CI.
2. Find the request ID or timestamp in the access log.
3. Search for that same request ID in the application log of the **exact node**.
4. Read the first exception and root cause, not merely the last line of the stack trace.
5. Check preceding warnings: DB connection pools, thread starvation, filesystem, Mesh, plugins, or search.
6. Compare against other nodes at the same timestamp to distinguish node-local errors from cluster-wide errors.

Never enable `DEBUG`/`TRACE` across broad packages for extended periods in production without justification, scope, a change window, and disk/CPU impact assessment. Verbose logging increases I/O, generates large data volumes, and can record sensitive information.

### 2.2. Access Log

The access log is a key source for analyzing Git hosting and request performance. A complete entry typically includes:

1. Proxy-forwarded IP and direct connecting remote IP.
2. Protocol: HTTP, HTTPS, or SSH.
3. Request ID.
4. Username (often present only on the request-end record).
5. Timestamp.
6. Action: HTTP method/URL or SSH/Git command.
7. Request details: referrer/user-agent or client SSH version.
8. HTTP response code or SSH Git process exit code.
9. Bytes read.
10. Bytes written.
11. Labels classifying operations/caches.
12. Response time in milliseconds.
13. Session ID.

Illustrative example, not a real log:

```text
10.10.2.15 | https | o*NODE1x120x456x1 | alice |
2026-12-15 09:12:30,123 |
"POST /scm/commerce/checkout.git/git-upload-pack HTTP/1.1" |
"" "git/2.50.1" | 200 | 2048 | 12582912 |
clone,cache:miss | 1840 | session-abc
```

Key points to note:

- `i` marks request start; `o` marks request end. Match both records sharing the same request ID to read full duration and outcome.
- `*` in the request ID indicates a clustered request; the request ID ties to the node that handled it.
- The first IP may be the client address from `X-Forwarded-For`; the last IP is the direct remote peer. Trust `X-Forwarded-For` only when proxies are properly configured and trusted.
- HTTP 200 represents HTTP-layer success; for SSH, the Git process exit code is logged in place of an HTTP status code.
- `clone`, `fetch`, `push`, `shallow clone`, `refs`, and `archive` are useful labels to classify workload.
- `cache:hit`, `cache:miss`, and `cache:bypass` reflect cache/ref advertisement/clone cache behavior per operation; interpret the exact cache type accurately.
- `access-token:id:<id>` may appear in labels when a request uses an access token. This is an **ID**, not the token value.
- Requests using an Access Key may display a key label/identity instead of a human actor; do not assume a key's display name is a user's username.

### 2.3. Analyzing Access Logs for Bottlenecks

| Signal | Interpretation | Cross-Check Sources |
| --- | --- | --- |
| Many `refs` requests in short intervals | CI is polling to detect changes | Jenkins/Bamboo schedule, webhooks, ref advertisement cache |
| Rising `clone`/`fetch` duration | Pack generation, network, disk, cache, or large repo | Hosting JMX, CPU, I/O, Mesh, repo size |
| Spike in `cache:miss` | Cache unable to serve requests | SCM cache size, node restarts, repository updates |
| Rising `cache:bypass` | Certain requests bypass cache | Request types/configuration and application logs |
| Rising HTTP 5xx | App/proxy/backend errors | App logs, LB logs, DB, Mesh |
| Non-zero SSH exit code | Git operation failed; not an HTTP status | Client output, Git/Mesh logs, permissions |
| High bytes written | Server sending large data volumes to clients | Clone/fetch sizes, repeated CI clones, binary history |
| Many `NO_USER` entries | Unauthenticated requests or system activity | Endpoints, authentication flows, proxy |
| High response times on one node | Possible node-local resource/network issue | Node ID, JVM, host metrics, NFS path |

Atlassian notes that continuous CI polling against the ref advertisement endpoint increases load. When polling is observed, evaluate webhook/event-driven triggers and suitable caching instead of unnecessarily raising polling frequency.

### 2.4. Audit Log

The audit log serves **change tracking and administrative action auditing**; it does not replace access logs or Git history.

Common fields:

- Client IP and proxy chain.
- Event name.
- Responsible user.
- Timestamp (typically epoch milliseconds in file format).
- Affected entity.
- Event details.
- Request ID and session ID.

Data locations can include:

- `$BITBUCKET_HOME/log/audit/` containing JSON audit files.
- Database table `AO_C77861_AUDIT_ENTITY` storing audit records.

Operational notes:

- Audit settings reside in **Administration → Audit log → Settings**; check coverage level and retention.
- The database enforces a cap of roughly **10 million audit records** to protect performance. Audit events are also written to JSON files according to retention settings.
- Missing events can result from coverage level not enabling that event, rotated files, expired retention, or changes executed directly against the database.
- Direct database edits are not recorded as Bitbucket audit events; coordinate with DBAs to review database audit/query logs if appropriate.
- Audit logging is a separate pipeline. Changing `logback-spring.xml` for application/access logs **does not** alter Audit log retention/rolling policies.
- Never use the Audit log as complete proof of whether a Git request read all source code or that every OS-level action was recorded.

### 2.5. Mesh Logs

Bitbucket 8.0+ runs Git operations in the Mesh sidecar by default. Reading only the app log can miss the Git execution phase.

- Sidecar logs: `$BITBUCKET_HOME/mesh/logs/`.
- Remote Mesh logs: `<MESH_HOME>/logs/`.
- `atlassian-mesh-access.log`: gRPC requests, request/response IDs, username, operation, RPC status, bytes, duration.
- `atlassian-mesh.log`: application events, transactions, repository markers, and stack traces.

The Mesh access log contains both **Mesh execution ID** and **Bitbucket request ID**. Use both to trace requests from an app node to a Mesh node.

Repository markers follow an illustrative format:

```text
[p/0030/h/8a2a778e2d97e278f541/r/5]
```

The marker identifies partition, hierarchy, and repository ID. Combine this marker with your project/repository inventory to pinpoint the problematic repository; do not confuse the numeric repository ID with the display slug.

## 3. Retention, Rotation, and Log Centralization

Per Atlassian-published defaults for application/access logs:

| Log | Default Retention/Rotation | Notes |
| --- | --- | --- |
| `atlassian-bitbucket.log` | 31 days | Daily rotation |
| `atlassian-bitbucket-access.log` | 10 days | Rotated around 25 MB and by time |
| Audit log | Configured separately in Audit log settings | Not controlled by application log rolling policy |
| IPD monitoring | Follows app log rotation/configuration | Defaults to 60-second sampling |
| Mesh logs | Follows Mesh configuration/retention | Must collect from sidecars and remote Mesh nodes |

These numbers are documentation defaults, not substitutes for organizational log retention policies. For long-term investigations or compliance, forward logs to a centralized logging/SIEM platform with suitable retention, access control, integrity, and backups.

### 3.1. Modify Rolling Policies with Caution

Atlassian documents application/access log rolling policies via:

```text
<BITBUCKET_INSTALLATION>/app/WEB-INF/classes/logback-spring.xml
```

Changes require a restart and may need re-application after upgrades because the file sits inside the installation directory. Changing `log.dir` may prevent logs from being automatically included in support zips and disable certain Bitbucket log-directory checks/warnings. Never relocate logs solely to "free disk space" without updating log collectors and support procedures.

**Do not apply Logback settings to the Audit log.** Audit logging uses a dedicated component; manage its retention via the corresponding UI/policy.

### 3.2. Centralized Logging

In a cluster, design log collectors to:

- Collect from **every app node**, sidecar, and remote Mesh node.
- Tag `host`, `node`, `service`, `environment`, `log_type`, and `timestamp`.
- Preserve request IDs, session IDs, Mesh execution IDs, and repository markers.
- Standardize on UTC timezone with NTP synchronization.
- Use TLS/mTLS and service identities when forwarding logs.
- Restrict log read access by least privilege.
- Configure separate retention for audit, application, access, and diagnostics logs.
- Alert if log collectors stop receiving logs or log disks near capacity.
- Redact credentials, cookies, personal data, or secrets before sharing externally.

Never grant read access to all of `$BITBUCKET_HOME/log` to every developer or vendor. Logs can contain usernames, IPs, repository slugs, query parameters, token IDs, and configuration details.

## 4. In-Product Diagnostics and System Health

Bitbucket includes diagnostics to detect configuration, component, and plugin issues. **Troubleshooting and Support Tools (ATST)** is installed/enabled by default in modern Data Center deployments.

### 4.1. Diagnostics for Apps and Incidents

Under Administration/Diagnostics, administrators can:

- View alerts by severity, component, app, node, and time.
- Inspect issue/alert details and data captured at the time of the alert.
- Distinguish:
  - **Error:** severe issue affecting stability/availability.
  - **Warning:** performance issue or risk of escalating into a larger incident.
  - **Info:** notable event.
- Spot recurring alerts by specific app/plugin and node.
- Correlate alerts against application logs, JMX, and release/plugin changes.

The *Diagnostics for third-party apps* documentation describes a 30-day alert summary grouped by issue and app. When multiple identical alerts occur within a very short window, the UI may display only one representative alert per time window.

### 4.2. Log Analyzer and Periodic Scans

ATST can:

- Scan logs against knowledge base signatures to detect known issues.
- Schedule periodic scans and summaries.
- Monitor instance health/configuration.
- Enable thread diagnostics and collect Java Flight Recorder recordings when needed.
- Generate support zips containing diagnostics/configuration/logs.

**System administrator** privileges are required to view/configure ATST. Log analyzer findings are diagnostic hints; always verify alerts using raw logs, metrics, and reproduction conditions.

## 5. JMX: Key Metrics for Bitbucket Data Center

JMX (Java Management Extensions) exposes MBeans to monitor the JVM and Bitbucket. Atlassian maintains an **Enabling JMX counters for performance monitoring** page per version; in Bitbucket 11.0, metric groups include hosting, webhooks, thread pools, repository/SCM, tickets, event queues, cluster locks, SSH, rate limiting, HikariCP, and storage.

### 5.1. Hosting Statistics and Git Workload

| MBean/Metric | Meaning | Usage |
| --- | --- | --- |
| `SshHostingStatistics` | Git hosting statistics over SSH | Track SSH requests and bytes |
| `HttpHostingStatistics` | Git hosting statistics over HTTP(S) | Track clones/fetches/pushes over HTTP(S) |
| `CloneRequestCount` | Count of clone requests | Cross-check against CI concurrency and access logs |
| `FetchRequestCount` | Count of fetch requests | Detect heavy CI polling/fetching |
| `CloneRead`, `CloneWritten` | Bytes read/written during clone operations | Estimate network and Git data throughput |
| `FetchRead`, `FetchWritten` | Bytes read/written during fetch operations | Spot heavy fetches or large repo histories |
| `CloneCacheHit` | Clones served from SCM cache | Cache hit ratio |
| `CloneCacheMiss` | Clones not served from cache | Cross-check cache capacity/repo patterns |
| `CloneCacheBypass` | Clones bypassing SCM cache | Identify operations/configs causing cache bypass |
| `Requests`, `TotalBytesRead`/`Written` | Total request and byte counters | Track workload trends |
| `Pulls`, `Pushes` | SCM pulls/pushes since JVM start | Analyze trends over time |

Many counters accumulate monotonically since JVM startup. When comparing, calculate **deltas over intervals** or rates rather than reading raw cumulative counts alone.

### 5.2. Tickets and Back-Pressure

Bitbucket uses tickets to limit concurrent SCM operations, protecting instances from overload.

- **Hosting tickets:** limit concurrent HTTP or SSH pushes/pulls.
- **Command tickets:** limit Git commands such as `git diff`, `git blame`, and `git rev-list`.

| Metric | Meaning |
| --- | --- |
| `Available` | Number of tickets still available |
| `Used` | Number of tickets currently in use |
| `Total` | Total concurrency allowed before back-pressure |
| `LastRejection` | Timestamp of most recent rejected request (if metric exists) |
| `OldestQueuedRequest` | Timestamp when the oldest waiting request entered the queue |

**Operational warning:** `Available` dropping near 0, `Used` consistently near `Total`, rising queues, or rejections indicate workload hitting concurrency limits. Check CPU, Git processes, Mesh, storage, and request durations before altering ticket limits. Never raise concurrency arbitrarily just to eliminate queuing; doing so can overload the app, DB, or Mesh further.

Since Bitbucket 8.0, Git operations run inside the Mesh sidecar by default; certain ticket metrics must be collected from **Mesh sidecar JMX**, not solely from the Bitbucket application process MBeans.

### 5.3. Event Queue, Cluster Locks, and Thread Pools

| Group | Metrics | What to Watch |
| --- | --- | --- |
| Event statistics | `QueueLength`, `QueueCapacity`, `RemainingQueueCapacity`, `RejectedCount`, `LastRejection` | Steadily growing queues or rejected events can delay listeners/integrations |
| Cluster locks | `LockedCount`, `QueuedThreadCount`, `TotalAcquireTimeMillis`, `TotalAcquireErrorCount` | Rising threads waiting on locks and acquisition times |
| Thread pools | `ActiveCount`, `PoolSize`, `MaximumPoolSize`, `QueueLength`, `CompletedTaskCount` | Sustained busy pools, rising queues, or stalled completions |
| SSH sessions | `ActiveSessionCount`, `MaxActiveSessionCount`, `SessionExceptionCount`, `SessionDisconnectedLimitCount` | SSH concurrency, connection failures, and session limits |
| Rate limiting | `RejectedRequestCount`, `UserMapSize` | Sudden spikes in rate-limited requests |

Do not conclude high queue length is a fault from a single snapshot. Compare against baselines, duration, request rates, and task completion rates.

### 5.4. Webhooks, Mail, and Integrations

| Metric | Meaning | Failure Signal |
| --- | --- | --- |
| `PublishCount` | Events eligible to trigger webhooks | Incoming event volume |
| `DispatchCount` | Webhook dispatches sent | Compare against publish volume |
| `DispatchSuccessCount` | Dispatches receiving HTTP success | Success rate |
| `DispatchFailureCount` | Receivers returning non-2xx | Receiver endpoint or contract error |
| `DispatchErrorCount` | Errors during dispatch | DNS, TLS, timeouts, network |
| `DispatchRejectedCount` | Dispatches rejected due to circuit breaker or overloaded queue | Back-pressure |
| `DispatchInFlightCount` | Dispatches awaiting processing | Growing backlog/in-flight |
| Mail `QueueUsage` / `QueuedMessagesCount` | Mail queue utilization | SMTP or queue backlog |

Growing webhook queues can delay build status/automation updates even while Git pushes succeed. Distinguish Git hosting failures from event delivery failures.

### 5.5. Database Pool and License

HikariCP MBean:

- `ActiveConnections`: connections currently in use.
- `IdleConnections`: idle connections.
- `ThreadsAwaitingConnection`: threads waiting for a connection.
- `TotalConnections`: total current connections.

If `ThreadsAwaitingConnection` rises persistently, inspect DB response times, connection pool max, DB connection limits, and long-running transactions. Never raise pool max when the DB is already saturated.

License MBeans expose `LicenseCapacity` and `LicensedUserCount`; monitor to detect license consumption nearing capacity.

### 5.6. Storage Metrics in JMX

Bitbucket 11.0 exposes local storage metrics such as:

| Metric | What It Measures |
| --- | --- |
| `storage.space.local.free.value` | Free space on local filesystem |
| `storage.space.local.used.value` | Used space on local filesystem |
| `storage.space.local.caches.value` | Size of `BITBUCKET_HOME/caches` |
| `storage.space.local.logs.value` | Size of `BITBUCKET_HOME/log` |
| `storage.space.local.tmp.value` | Size of `BITBUCKET_HOME/tmp` |

Local metrics do not cover shared home, external NFS, remote Mesh storage, or OpenSearch data. Combine them with OS/storage monitoring for those volumes.

## 6. Enabling JMX Securely

JMX allows monitoring systems to read MBeans. The endpoint must be secured because it exposes internal state and, depending on configuration, can permit JVM administration.

### 6.1. High-Level Steps

1. Open `$BITBUCKET_HOME/shared/bitbucket.properties`.
2. Enable:

```properties
jmx.enabled=true
```

3. Create JMX password/access files per Atlassian documentation.
4. Restrict owner and permissions; e.g., readable only by the Bitbucket service user, permission `600`.
5. Configure `set-jmx-opts.sh` to enable remote JMX authentication and the appropriate port.
6. Open the JMX port in firewalls strictly to authorized monitoring collectors.
7. Use TLS/SSL per security policy.
8. Restart nodes under maintenance procedures and verify connectivity using JConsole/JMX client.
9. Repeat for every app node.
10. For Bitbucket 8.0+, enable/collect JMX for the **Mesh sidecar** if full Git operation/ticket metrics are desired.

Example variable settings illustrated in Atlassian documentation (adjust port/hostname/path for real environments):

```bash
JMX_REMOTE_AUTH=password
JMX_REMOTE_PORT=3333
RMI_SERVER_HOSTNAME=-Djava.rmi.server.hostname=<monitorable-hostname>
JMX_PASSWORD_FILE=<protected-path>/jmx.access
```

**Never** disable JMX authentication or expose the JMX port directly to the internet. An unreadable password file can prevent Bitbucket from starting. Read documentation for your exact running version before editing startup scripts; this is an operational change requiring change approval.

## 7. In-Product Diagnostics and Prometheus/Grafana

### 7.1. IPD Monitoring

In-product diagnostics monitoring is enabled by default in Bitbucket 11.0. Per JMX documentation:

- Polling interval: **60 seconds**.
- Managed at **Administration → General configuration → Monitoring**.
- Log output: `atlassian-bitbucket-ipd-monitoring.log`.
- Default concise logging may be used; extended logging adds detail but warrants consideration before enabling.
- Metrics in JMX are exported in extended data format.
- Certain aggregated metrics use a ~5-minute sliding window and may reset on restart or when toggling monitoring.

For counters, observe 1-minute, 5-minute, and 15-minute rates rather than raw counts alone. For statistics, inspect median/95th/99th percentiles, max, mean, and standard deviation to capture latency tails and outliers.

### 7.2. Prometheus JMX Exporter

Prometheus JMX Exporter translates JMX MBeans into a metrics endpoint for Prometheus scraping. Atlassian describes the pattern:

```yaml
scrape_configs:
  - job_name: "Bitbucket app metrics"
    scheme: http
    metrics_path: "/metrics"
    static_configs:
      - targets: ["<jmx-exporter-host>:<port>"]
```

The target here is the **JMX exporter endpoint**, not Bitbucket's web URL. In a cluster, deploy/configure exporters and scrape each app node; if Git/Mesh ticket metrics are needed, configure collection for the Mesh sidecar per relevant guidance.

- Verify Prometheus Status → Targets for every node.
- Build Grafana dashboards covering JVM, hosting, tickets, database, webhooks, storage, and app metrics.
- Keep metrics endpoints on internal networks protected by appropriate firewalls/auth/proxies.
- Monitor performance overhead after enabling monitoring; if impact appears, adjust configuration or temporarily disable per guidance.

### 7.3. App Metrics

Application monitoring can measure plugin-specific performance, such as:

- Database transaction/DAO duration.
- Slow web resource/fragment conditions.
- Web template rendering.
- Cache flush/remove/reset.
- REST/SAL request duration.
- Long-running tasks and queued tasks.
- Plugin enable/disable counters.

Metric tags often carry plugin keys rather than display names. Use UPM/OSGi plugin details or REST summaries to map plugin keys to app/vendor names.

## 8. Operational Dashboards and Alerting

No single threshold fits every instance. Establish baselines around business hours, CI peaks, release windows, and repo-size distributions. The thresholds below are **starting points**; Atlassian's *Monitor application performance* guide gives examples such as heap free below 10% for 2 minutes, CPU above 80% for 2 minutes, blocked threads above 10%, and database connections near 90% for 5 minutes.

| Group | Dashboard/Alert | When to Investigate |
| --- | --- | --- |
| Availability | HTTP 5xx, failed health checks, node restarts, cluster membership | Rising errors or nodes leaving the cluster |
| Latency | p50/p95/p99 request duration, clone/fetch/push duration | p95/p99 diverging from baseline or rising persistently |
| JVM | Heap used/max, GC count/time, OOM, blocked threads | Heap persistently near max, rising Full GC, blocked threads > baseline |
| Git hosting | Clones/fetches/pushes, bytes, cache hit/miss/bypass | Rising clone concurrency/bytes or abnormal cache misses |
| Tickets | Hosting/command tickets available/used, oldest queued, rejections | Available near 0, rising queues, rejected requests |
| Thread pools | `ActiveCount`, `QueueLength`, completed tasks | Queues growing while completions lag |
| Database | Active/idle connections, waiters, query latency, DB CPU | Pool near max, threads awaiting connections, slow queries |
| Mesh | Sidecar/remote node health, RPC latency, repo repairs/errors, disk | Rising RPC errors/latency, disconnected nodes, low disk/inodes |
| Storage | Disk free, inodes free, IOPS, latency, NFS errors | Disk/inodes near exhaustion, rising I/O wait/NFS latency |
| OpenSearch | Cluster health, shard status, indexing/search latency | Search degraded while Git operations remain healthy |
| Webhooks | In-flight, rejected, error, non-2xx, failure ratio | Rising dispatch queues or failing endpoints |
| Audit/logging | Log ingestion lag, missing node streams, disk/retention | Collector dropping logs or retention failing policy |
| License | Licensed users / capacity | User count approaching license capacity |

### 8.1. Alerts Should Not Rely on Single Snapshots

Examples:

- A single CPU spike to 85% during a build burst is not necessarily an incident.
- Ticket availability dipping briefly for a few seconds may be a burst; sustained queues/rejections are a more serious signal.
- High heap right before GC differs from persistently high heap after GC.
- One webhook failure may be a transient receiver blip; thousands of dispatch failures indicate a backlog or integration outage.
- Increasing UI repository size does not imply Git objects grew identically; cross-check the filesystem and object counts.

Prioritize alerts by **duration, rate of change, saturation, and user impact**, with deduplication and clear owners.

## 9. Tracking Git Resources and Repository Capacity

### 9.1. Repository Data Location

In the traditional repository storage model, Git repository directories typically live under:

```text
$BITBUCKET_HOME/shared/data/repositories/<repo-id>/
```

`repo-id` is the internal repository ID, not the slug. When using Bitbucket Mesh, repository data may reside on Mesh node storage; confirm topology and mappings before inspecting the filesystem. Never edit files directly inside repository directories while Bitbucket manages them.

### 9.2. Repository Size in the UI Is Only an Estimate

Under Repository settings → **Repository Details → Retrieve Size Details**, Bitbucket displays an approximate repository size.

Atlassian describes the calculation:

1. If pack files exist, the approximate size sums the sizes of those pack files.
2. If no pack files exist, Bitbucket traverses loose objects and sums each object's size.
3. Loose-object traversal is time-capped at roughly **75 ms** for performance; large repos or slow volumes can produce incomplete/varying figures.
4. **Git LFS data is excluded** from that number.
5. Known issues exist where displayed repository size is inaccurate.

Therefore, do not use the UI figure as an exact measurement for capacity planning or chargeback. A full client clone also does not always equal server footprint: the server may hold objects awaiting GC, PR refs/objects, or data not fetched by standard clones.

### 9.3. Measuring Disk Usage on the Server

On an authorized managed node/volume, for traditional repositories:

```bash
# Disk usage per repository; run in an appropriate window/host.
du -sh "$BITBUCKET_HOME"/shared/data/repositories/*

# Sort to find the largest repositories.
du -sh "$BITBUCKET_HOME"/shared/data/repositories/* 2>/dev/null |
  sort -rh | head -20

# Check object/pack counts for an identified repository.
cd "$BITBUCKET_HOME/shared/data/repositories/<repo-id>"
git count-objects -vH

# Check integrity (read-only); run only per permissions and runbook.
git fsck --full --no-dangling
```

Notes:

- `du` on shared home measures only repositories stored on that volume; it automatically excludes remote Mesh storage, external LFS object stores, backups, or OpenSearch.
- `git count-objects` counts loose objects and packfiles, without replacing total filesystem usage.
- `git fsck` can be I/O-intensive on large repositories; consider running it on a copy or during a maintenance window when the instance is under load.
- Do not run these commands against unverified repository IDs or directories undergoing maintenance writes.
- Avoid scanning thousands of repos directly on production during peak hours; prefer filesystem metrics and targeted checks.

### 9.4. Database Size Inventory: Exercise Caution

Atlassian provides a KB illustrating querying the `bb_repo_size` table on PostgreSQL to list approximate repository sizes. However, database schemas can change, direct queries are not officially supported, and syntax may vary across database engines. Prefer public REST APIs for application data and supported UI tools; use best-effort DB queries only when confirmed appropriate by DBAs/Atlassian.

Never write directly to Bitbucket tables to "fix" repository sizes or GC metadata.

## 10. Git Object Growth, Pack Files, and Garbage Collection

Git stores data in objects. On new pushes, objects may be stored as loose objects before being repacked into packfiles. Accumulating many packfiles or loose objects can increase disk usage and degrade clone/fetch efficiency.

### 10.1. Monitoring the Object Store

Useful indicators/paths:

- `git count-objects -vH`: loose object count, loose size, packfile count, and pack size.
- `objects/pack/`: packfiles and index files.
- `objects/17/`: a fan-out directory used in some Atlassian GC threshold checks.
- `app-info/gc.log`: history/metadata of repository GC runs (if present).
- Repository filesystem usage and daily/weekly growth rate.

Per Atlassian guidance, conditions that can trigger automatic repacking include **more than 50 packfiles** or **more than 6,700 loose objects**, approximated by more than 27 objects in `objects/17`. Thresholds and algorithms can vary by release; verify documentation for your exact version before building alerts.

### 10.2. How Does Bitbucket Manage GC?

Bitbucket does not simply run `git gc` across every repository. It uses lower-level operations such as:

- `git pack-refs`: consolidates loose refs.
- `git repack`: packs objects into compressed packfiles.
- `git prune`: removes unreachable objects when eligible.

Normally, **let Bitbucket manage GC automatically**. Never run `git gc` directly on repositories managed by Bitbucket; doing so can conflict with internal GC mechanisms.

For repositories with forks, Bitbucket uses Git alternates; a fork may still rely on objects in the parent repo. Consequently, the system may repack yet **not prune** the parent repo. Atlassian also enforces a default repack/prune cooldown (current documentation cites 16 hours).

### 10.3. When Should Manual GC Even Be Considered?

Consider it only when:

- A repository grows abnormally due to loose objects.
- Clones/fetches are slow due to excessive packfiles.
- History was rewritten to purge secrets/binaries and unreachable objects must be evaluated.
- Evidence confirms automatic GC is failing to resolve the issue.

Before proceeding:

1. Obtain approval from the repository/platform owner.
2. Back up the repository and verify restore.
3. Identify forks/alternates and downstream consumers.
4. Test on a copy to estimate benefits and duration.
5. Stop Bitbucket or establish a maintenance window free of active pushes.
6. Follow the exact Atlassian runbook for your running version, executing as the Bitbucket service user.
7. Verify `git fsck`, object counts, repository cloning, and application health.
8. Record before/after metrics and a rollback path.

`git prune` can permanently delete unreachable objects. Never run arbitrary prune or repack commands copied from the internet in production. When forks exist, never prune objects still referenced by forks. If corruption is suspected, preserve evidence and contact Atlassian Support.

## 11. Monitoring Mesh, Shared Home, Disk, and Git LFS

Bitbucket 8.0+ uses the Mesh sidecar for Git operations by default. Dashboards watching only the app JVM can therefore miss resource consumption inside the Mesh process.

Track separately:

- Mesh sidecar JVM CPU, heap, GC, threads, and restarts.
- Remote Mesh node CPU, RAM, disk, inodes, and network.
- Mesh access request duration, RPC errors, bytes read/written.
- Repository markers, transaction IDs, repair operations, and GC logs.
- Shared home/NFS latency, IOPS, errors, and free space.
- Local cache/log/tmp on each app node.
- Git LFS object storage/quotas/endpoints if LFS is used.

**Do not conflate** Git repository packfiles, LFS objects, Pipelines artifacts, package registries, backups, and OpenSearch indexes. They have distinct lifecycles, quotas, backups, and metrics.

## 12. Runbook: Investigating a Slow Git Clone

### 12.1. Intake Symptoms

Gather:

- Start/end timestamps and timezone.
- User/CI job, client OS, and Git version.
- Protocol: HTTP(S) or SSH.
- Workspace/project/repository slug.
- Full clone vs. shallow clone, branch/ref, and estimated repo size.
- App node/region if known.
- Whether all users or only one specific client sees the issue.

### 12.2. Correlate Logs

1. Locate the request in `atlassian-bitbucket-access.log` across app nodes.
2. Record request ID, node ID, protocol, user, action, status/exit code, bytes, and duration.
3. Search for that same request ID in `atlassian-bitbucket.log`.
4. If the Git request was served by Mesh, look up the Bitbucket request ID/Mesh execution ID in Mesh access/application logs.
5. Correlate timestamps with LB/proxy logs and CI job logs.
6. If only one repo is affected, check repository disk/object counts and fork status.
7. If multiple repos on one node are affected, check node CPU/RAM/disk/NFS/DB.
8. If all nodes are affected, check shared DB, shared home, network, Mesh cluster, or external dependencies.

### 12.3. Cross-Check Metrics

- Clone request counts/bytes and cache hit/miss/bypass.
- Hosting tickets available/used/queued/rejected.
- Git process CPU/RSS and node I/O wait.
- Mesh RPC latency, errors, and disk.
- Database pool active/idle/waiting.
- Thread pool queued/active counts.
- NFS latency and shared storage free space.
- CI concurrency and ref polling rates.

### 12.4. Actions

| Finding | Next Action |
| --- | --- |
| High clone cache misses | Assess SCM cache, cache capacity, and node restarts |
| Hosting tickets exhausted | Identify workload bursts and bottlenecks before changing concurrency |
| Slow Mesh RPC | Check Mesh node CPU/disk/network and logs |
| High NFS latency | Work with storage/network owners to identify volume/route issues |
| High DB pool wait | Have DBA inspect connections, waits, and long queries |
| One repo has excessive packfiles/loose objects | Evaluate GC per runbook; never run `git gc` directly |
| Excessive `refs` from CI polling | Optimize triggers/webhooks and suitable ref advertisement caching |
| App/plugin thread pool bottleneck | Inspect JMX/IPD app diagnostics and vendor logs |

## 13. Runbook: Missing Audit Events or Empty Logs

1. Identify the event, UTC timestamp, actor, resource, and request/session ID.
2. Check whether the Audit coverage level enables that event.
3. Check the oldest retained audit file and most recent database audit record.
4. Verify retention/rotation and check whether log collectors missed any node.
5. If changes were applied directly in the DB, ask DBAs for DB audit/query logs.
6. Use access logs to verify whether the request reached Bitbucket; use app logs for execution results.
7. For Git activity, combine Git refs/commit history, PR history, and CI records.
8. Clearly document which data is verifiable and which lacks coverage.
9. Never conclude "no activity occurred" solely because no Audit log record exists.

## 14. Support Zips and Sharing Diagnostics

ATST can generate a support zip for a single node or multiple cluster nodes. Support zips typically contain logs and diagnostic/configuration data helpful to Atlassian Support.

Current defaults of the Support Zip app:

- Selected log files are typically limited to files modified within the **last 5 days**.
- Default **100 MB per file**; customizable.
- Certain files such as thread dumps and Tomcat access logs are excluded from default selection; they can be added manually.
- ATST attempts to scrub usernames/passwords from configuration files, yet **does not scrub all usernames or sensitive data inside logs**.
- If logs were moved to another directory, the support zip may fail to collect them automatically.

Before sending externally:

1. Inspect the file list and time range.
2. Ensure support zips are collected from all relevant nodes.
3. Redact access tokens, personal data, customer data, and internal hostnames/IPs per policy.
4. Never alter or delete original evidence.
5. Retain a copy in a secure evidence store.
6. Submit through the approved Atlassian Support portal; never post logs to public forums.

## 15. Case Study: Slow CI Clones and Rapid Repository Disk Growth

### 15.1. Hypothetical Scenario

An organization runs a three-app-node Bitbucket Data Center cluster, two remote Mesh nodes, and Jenkins. After scaling up pipeline parallelism:

- Clone duration p95 jumped from 35 seconds to 140 seconds.
- Bytes written spiked sharply at 09:00 and 14:00.
- `CloneCacheMiss` increased while `CloneCacheHit` did not grow proportionally.
- Hosting tickets `Available` dropped low repeatedly.
- One large repository showed a rapid increase in packfiles.
- Application logs showed no critical errors.

### 15.2. Investigation

1. Filter access logs by time, clone operation, request ID, repo slug, and node.
2. Compare duration, bytes, and cache labels; determine whether clones come from Jenkins or developers.
3. Use Mesh execution IDs to search Mesh access logs; inspect RPC durations and bytes.
4. Cross-check `CloneCacheHit`/Miss, hosting tickets, and thread pool queues.
5. Check OS metrics: CPU, Git process RSS, disk latency, inodes, NFS/remote Mesh throughput.
6. For the repo with many packfiles, collect `git count-objects -vH`, `du`, and GC logs via read-only/approved procedures.
7. Inspect Jenkins job parallelism and polling/ref advertisement frequency.
8. Compare nodes: if only one Mesh node shows high latency, suspect local storage/network.

### 15.3. Controlled Remediation

- Temporarily cap CI concurrency to match real capacity.
- Tune triggers to eliminate excessive polling.
- Inspect SCM cache hit/miss ratios and cache configuration per documentation.
- Fix storage/network bottlenecks if Mesh/NFS latency is elevated.
- If the repo requires repacking, take a backup, verify forks and a maintenance window, and follow the Bitbucket GC runbook.
- Re-measure p95/p99, cache hit ratios, ticket availability, and bytes per clone.

### 15.4. Recovery Confirmation Criteria

- p95 clone duration near baseline or within internal target.
- No sustained queuing/rejections on hosting tickets.
- Mesh RPC and storage latency stabilized.
- Cache hit/miss aligned with workload.
- No Git integrity errors after maintenance.
- No abnormal disk growth across multiple observation cycles.
- CI release jobs, PR operations, and developer clones/fetches operating normally.

Case study figures are hypothetical for practice, not Atlassian SLOs.

## 16. Hands-on Exercise: Building Dashboards and Analyzing Repositories

### 16.1. Objective

Learners design dashboards for a Bitbucket Data Center cluster and diagnose a sudden surge in Git workload.

### 16.2. Hypothetical Inventory

```text
Deployment: Bitbucket Data Center 11.0
App nodes: bb-app-01, bb-app-02, bb-app-03
Mesh: bb-mesh-01, bb-mesh-02
Database: external PostgreSQL
Search: remote OpenSearch
CI: Jenkins
Repository: commerce/checkout-api (hypothetical repo-id 1842)
Peak clone concurrency: 16
Audit retention: 180-day internal policy
Log collector: internal SIEM
```

### 16.3. Tasks

1. Diagram log sources from app nodes, Mesh nodes, DB, LB, and CI.
2. List log files to collect for clone/fetch/push and admin changes.
3. Build a JMX dashboard covering HTTP/SSH hosting, `CloneCacheHit`/Miss, tickets, thread pools, HikariCP, webhooks, cluster locks, and SSH sessions.
4. Add an OS dashboard for CPU, heap/RSS, GC, disk free, inodes, IOPS, network, and NFS.
5. Design alerts when hosting tickets exhaust, DB pool awaits connections, event queue rejects, webhook dispatches error, or disks approach full.
6. Locate a hypothetical request in the access log and correlate the application log + Mesh access log using request IDs.
7. Measure repository 1842 via UI approximate size, filesystem usage, and `git count-objects -vH`; explain why the numbers differ.
8. Inspect GC logs, pack count, and loose object count; determine whether to let Bitbucket manage GC automatically or open a change request.
9. Generate a support zip from relevant nodes in the lab and write a redaction checklist.
10. Draft an incident report with timeline, evidence, root cause hypothesis, impact, and action owners.

### 16.4. Simulated Dashboard Data

| Metric | Baseline | Simulated Incident | Question |
| --- | ---: | ---: | --- |
| Clone p95 | 35 s | 140 s | Which requests are slow? |
| `CloneCacheHit` ratio | 78% | 24% | Why did cache hits drop? |
| Hosting tickets available | 18 | 1 | Is back-pressure occurring? |
| Hikari threads awaiting | 0 | 12 | DB pool or DB server? |
| Mesh RPC p95 | 120 ms | 1.8 s | Mesh, storage, or network? |
| Disk free | 42% | 12% | Which volume is growing rapidly? |
| Webhook failures | 0.3% | 8% | Receiver or dispatch queue? |

### 16.5. Assessment Rubric

| Criterion | Required Evidence |
| --- | --- |
| Log inventory | Accurately identifies app/access/audit/IPD/Mesh logs |
| Correlation | Uses request ID and Mesh execution ID |
| Access log | Interprets protocol, status, bytes, duration, and labels |
| Audit | Understands coverage, retention, and record limit |
| JMX | Tracks hosting, tickets, pools, queues, locks |
| Mesh | Does not omit sidecar/remote Mesh metrics/logs |
| Git storage | Distinguishes UI approximate, filesystem, and clone sizes |
| GC | Never runs `git gc` directly; includes backup/maintenance gates |
| Dashboard | Includes baselines, rates, percentiles, and alerts |
| Support zip | Selects nodes/time ranges and redacts data |
| Incident report | Includes evidence, owners, actions, and verification |

## 17. Self-Check Questions

1. Why must a Bitbucket cluster collect logs from every app node?
2. How does the purpose of the application log differ from the access log?
3. How does the audit log differ from the access log?
4. What can the access log request ID be used for?
5. What do the letters `i` and `o` in a request ID signify?
6. Why must NTP be synchronized between app nodes and Mesh nodes?
7. Which fields in the access log indicate clone/fetch/push operations?
8. How do HTTP status codes differ from SSH exit codes?
9. How do bytes read/written help analyze clone performance?
10. What do `cache:hit`, `cache:miss`, and `cache:bypass` represent?
11. Why can numerous `refs` requests indicate CI polling?
12. Where is the audit log stored besides the filesystem?
13. What record cap does the audit database table enforce?
14. Why does a direct database modification not appear in the Bitbucket audit log?
15. Why does Logback configuration not change Audit log retention?
16. Where are Mesh sidecar logs located?
17. Where are remote Mesh logs located?
18. Which protocol does the Mesh access log record?
19. How does a Mesh execution ID link to a Bitbucket request ID?
20. Why is checking only app JMX insufficient to monitor Git operations since Bitbucket 8.0?
21. What can cause `CloneCacheMiss` to increase?
22. Which workloads do Hosting tickets and Command tickets limit?
23. What does `Available` tickets nearing 0 signify?
24. What does rising `RejectedCount` on EventStatistics indicate?
25. Which problem does HikariCP `ThreadsAwaitingConnection` reveal?
26. How does `DispatchRejectedCount` differ from `DispatchFailureCount`?
27. What should be investigated when ClusterLocks `QueuedThreadCount` rises?
28. How do cumulative JMX counters differ from sliding-window statistics?
29. Why must deltas/rates be used instead of reading raw cumulative totals?
30. What is the default polling interval for in-product diagnostics?
31. Which log contains in-product diagnostics metrics?
32. Why must the JMX password file have strict permissions?
33. Why should the JMX endpoint never be exposed to the internet?
34. How does a Prometheus JMX exporter endpoint differ from Bitbucket's web endpoint?
35. Is Repository Details Retrieve Size Details an exact measurement?
36. Why can UI repository size miss loose objects?
37. Is Git LFS data included in the approximate repository size?
38. Why does server repository size differ from local clone size?
39. What information does `git count-objects -vH` provide?
40. Which Git operations does Bitbucket use to manage GC?
41. Why should you not run `git gc` directly on Bitbucket-managed repositories?
42. Why may forked repositories not be pruned?
43. Why does manual GC require backups and a maintenance window?
44. Which time range do support zips collect logs from by default?
45. Why must support zips be inspected/redacted before sending to Atlassian?
46. Does a log entry without a request ID mean no request existed?
47. When clones are slow on only one Mesh node, which sources should be checked?
48. When both ticket queues and database waiters rise, in what order should you investigate?
49. Why should you avoid parsing gigabytes of access logs directly on production?
50. What evidence and actions should an operational incident report record?

## 18. Official Reference Documentation

### Logs, Audit, and Support Diagnostics

- [Atlassian — How to read the Bitbucket Data Center Log Formats](https://support.atlassian.com/bitbucket-data-center/kb/how-to-read-the-bitbucket-data-center-log-formats/): access/application/audit/Mesh log fields, request IDs, and repository markers.
- [Atlassian — Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/): application/access log rotation, retention, and Audit log limits.
- [Atlassian — Entries for changes made are missing from the audit logs](https://support.atlassian.com/bitbucket-data-center/kb/entries-for-changes-made-are-missing-from-the-audit-logs-in-bitbucket-data-center/): audit coverage, rotation, DB record cap, and direct DB edits.
- [Atlassian — Find user-specific repository access](https://support.atlassian.com/bitbucket-data-center/kb/find-user-specific-information-on-projects-repositories-access-in-bitbucket/): access logs and audit evidence.
- [Atlassian — Troubleshooting and Support Tools](https://confluence.atlassian.com/support/troubleshooting-and-support-tools-790796813.html): instance health, log analyzer, periodic scans, thread diagnostics, and JFR.
- [Atlassian — Create a Support Zip](https://confluence.atlassian.com/support/create-a-support-zip-790796819.html): contents, time range, file size, and redaction.

### JMX, IPD, and Monitoring

- [Atlassian — Enabling JMX counters for performance monitoring (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html): hosting, tickets, webhooks, threads, events, locks, SSH, HikariCP, storage, and IPD metrics.
- [Atlassian — Monitor application performance](https://confluence.atlassian.com/bitbucketserver/monitor-application-performance-1167692894.html): JMX exporter and application monitoring.
- [Atlassian — Monitor Bitbucket with Prometheus and Grafana](https://confluence.atlassian.com/bitbucketserver/monitor-bitbucket-with-prometheus-and-grafana-1167692896.html): Prometheus scraping and Grafana dashboards.
- [Atlassian — Application metrics reference](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html): app performance metrics and example alerts.
- [Atlassian — Diagnostics for third-party apps](https://confluence.atlassian.com/bitbucketserver/diagnostics-for-third-party-apps-1822592005.html): alert severity and issue/app grouping.
- [Atlassian — Pass JVM arguments to the Mesh sidecar](https://support.atlassian.com/bitbucket-data-center/kb/how-to-pass-jvm-arguments-to-the-mesh-sidecar/): JMX, heap dumps, and GC logging for the sidecar.

### Git Repository Sizing and Maintenance

- [Atlassian — Repository Sizing and Health Check Guide](https://support.atlassian.com/bitbucket-data-center/kb/bitbucket-data-center-repository-sizing-and-health-check-guide/): repository object counts, packfiles, and GC conditions.
- [Atlassian — Find the size of a repository hosted on Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-find-the-size-of-a-repository-hosted-on-bitbucket-datacenter/): UI, database, and filesystem sizing.
- [Atlassian — How approximate repository size is calculated](https://support.atlassian.com/bitbucket-data-center/kb/how-is-the-approximate-repository-size-calculated-in-bitbucket-data-center/): 75 ms loose-object traversal, packfiles, and LFS exclusion.
- [Atlassian — Perform manual garbage collection](https://support.atlassian.com/bitbucket-data-center/kb/how-to-perform-manual-garbage-collection-on-a-repository-in-bitbucket-server/): repack/prune, forks, backups, and maintenance windows.
- [Atlassian — Understanding git repack and git prune options](https://support.atlassian.com/bitbucket-data-center/kb/understanding-git-repack-and-git-prune-options-in-bitbucket-data-center/): how low-level commands affect object retention and repository size.
- [Git — git-count-objects](https://git-scm.com/docs/git-count-objects): loose objects and packfile statistics.
- [Git — git-fsck](https://git-scm.com/docs/git-fsck): object integrity checking.
- [Git — git-repack](https://git-scm.com/docs/git-repack): pack object storage.
- [Git — git-prune](https://git-scm.com/docs/git-prune): unreachable objects and data deletion risks.

> **Key Takeaway:** To operate Bitbucket Data Center effectively, combine **application/access/audit/Mesh logs**, **JMX/IPD metrics**, **OS/database/storage monitoring**, and **Git object/repository measurements**. Use request IDs and Mesh execution IDs for end-to-end tracing. Measure repository size at the right storage layer; the UI provides only an estimate and excludes LFS. Let Bitbucket manage Git GC by default; **never run `git gc` directly** on Bitbucket-managed repositories. When manual repack/prune is needed, require backups, fork checks, a maintenance window, approver sign-off, and post-action verification. Collect support zips selectively and redact before sharing.