# Managing Connection Counts, Timeouts, and Background Tasks

## Lesson Objectives

Nexus Repository simultaneously serves multiple workload types: developers downloading dependencies, CI uploading packages, proxy repositories calling upstreams, Docker clients pulling large layers, administrative APIs, and maintenance tasks such as cleanup, blob store compaction, or metadata calculation. These workloads share CPU, memory, network, database connections, Jetty request threads, and Blob Store I/O. When concurrent requests spike or heavy tasks run during peak hours, the system can slow down, time out, exhaust connections, or lengthen request queues.

Optimizing performance is not simply raising thread counts, increasing timeouts, or opening more database connections. Each limit protects a different resource. Increasing concurrency can overload CPU, database, or storage faster; raising timeouts can keep failing requests alive longer and tie up resources; poor task scheduling can contend for I/O with build/release traffic.

This lesson belongs to the **Performance** chapter in the Sonatype Nexus Repository operations module for managing and distributing artifacts across build/release pipelines. After this lesson, you will be able to:

- Distinguish inbound request concurrency, outbound connections/retries, PostgreSQL connection pools, and background task workloads.
- Recognize signs of Jetty thread saturation, database pool exhaustion, storage/network bottlenecks, and upstream timeouts.
- Understand the roles of the Jetty thread pool, JDBC pool, HTTP socket/request timeouts, and keep-alive.
- Interpret Sonatype's published defaults and handle differences across UI/API/versions.
- Calculate database connection budgets in single-node and HA setups.
- Choose timeouts/retries based on actual latency and failure modes.
- Schedule maintenance tasks to minimize resource contention.
- Measure baselines, run controlled load tests, and identify bottlenecks before tuning.
- Modify runtime configuration safely with rollback and post-restart verification.
- Build runbooks for slow requests, 503/504 errors, connection timeouts, and task backlogs.

> **Scope:** Sonatype Nexus Repository 3.x Self-Hosted, PostgreSQL, and Jetty runtime. Default values may vary by version, edition, UI/API, or deployment configuration. Configuration examples are illustrative only, not standard sizing for every system. Read the documentation for your running version and measure actual load before changing production.

## 1. Resource Map When Nexus Processes Concurrent Load

An incoming request to Nexus may require multiple resources: Jetty accepts the request, the application authenticates/authorizes it, reads metadata from the database, reads or writes the Blob Store, calls upstream on a proxy cache miss, and then returns data over the network. A background task can consume the same database, thread pool, CPU, and storage I/O.

~~~mermaid
flowchart TD
    Clients["Maven / npm / Docker / REST clients"] --> LB["Load balancer / reverse proxy"]
    LB --> Jetty["Nexus Jetty request threads"]
    Jetty --> App["Repository services"]
    App --> DB["PostgreSQL connection pool"]
    App --> Blob["Blob Store / object storage"]
    App --> Upstream["Remote repository / outbound HTTP"]
    Tasks["Scheduled background tasks"] --> App
    Tasks --> DB
    Tasks --> Blob
    App --> Response["HTTP response"]
~~~

Four primary layers must be distinguished:

| Layer | Controlling Limits | When Saturated |
|---|---|---|
| Inbound HTTP | Jetty request thread pool, load balancer limits | Request queue/latency grows, client timeouts |
| Database | JDBC connection pool and PostgreSQL `max_connections` | Waiting for connections, slow queries/transactions |
| Outbound HTTP | Connect/request timeouts, retries, keep-alive, proxy | Slow or failing proxy repository fetches |
| Background tasks | Schedule, duration, storage/DB resources | Task backlog, I/O contention with main traffic |

CPU/RAM, network, disk/object storage, and database query performance are underlying resources affecting all layers. A request timeout does not automatically prove Jetty is out of threads; the cause may be the database, blob store, or upstream.

## 2. Understanding Types of Concurrency and Connections

### 2.1. Inbound Request Threads

Jetty accepts HTTP requests from clients. A request being processed can occupy a request thread for part or all of its processing time. If requests are slow due to upstream or storage, threads are held longer and increasing concurrent requests puts pressure on the thread pool.

Sonatype's Runtime Environment documentation describes Jetty as having a default of 400 threads in the pool in the documented configuration. This is a web container setting, not advice to raise threads to 400 for every workload or a guarantee of concurrent request capacity. (https://help.sonatype.com/en/configuring-the-runtime-environment.html)

### 2.2. Outbound HTTP Connections

When a proxy repository fetches metadata/artifacts from upstream, Nexus opens outbound connections. HTTP settings control timeouts, retries, keep-alive, proxy usage, and certain client behaviors. Outbound concurrency can rise when many cache misses occur simultaneously or when a remote is slow.

HTTP client keep-alive allows connection reuse for the configured duration. This is neither the database connection pool nor the inbound Jetty thread count.

### 2.3. PostgreSQL Connection Pool

The database pool limits how many connections Nexus uses to access PostgreSQL. If all connections are busy, requests or tasks needing the database must wait for a connection. Increasing the pool can help when the pool is genuinely too small and the database has spare capacity; if the database is CPU/IO-bound, adding connections can increase contention.

### 2.4. Background Task Concurrency

Maintenance tasks like cleanup, blob store compaction, repair/indexing, or repository metadata calculation can use the database/storage while clients are still downloading/uploading. Do not assume background tasks are "free" or run independently of request traffic by default.

Task schedules, durations, and resources must be managed as part of the capacity plan.

## 3. Reading Default Values Before Tuning

### 3.1. HTTP Request Settings

Sonatype's HTTP Request and Proxy Settings page publishes the following defaults:

| Setting | UI-Documented Default | Role |
|---|---:|---|
| Connection/Socket Retry Attempts | 2 | Number of automatic retries to remote on initial failure |
| Connection/Socket Timeout | 20 seconds | Wait time to establish initial connection |
| Request Timeout | 20 seconds | Wait time for response after connection is established |
| Keep Alive Duration | 30 seconds | Duration to keep connection open for reuse |
| Buffer Size | 8 KB | Buffer for reading/writing requests/responses |

Source: https://help.sonatype.com/en/http-request-and-proxy-settings.html

The HTTP Configuration API currently publishes a default Connection/Socket Timeout of 30 seconds in the API table, whereas the UI page describes 20 seconds. Therefore, read the effective configuration from your exact instance and version before calculating wait times or writing automation; do not treat a single default table as valid for every deployment. (https://help.sonatype.com/en/http-configuration-api.html)

### 3.2. Jetty Thread Pool

Sonatype describes the default Jetty thread pool as 400 threads in the Runtime Environment documentation. The thread pool is an inbound processing limit at the web server layer; it is not a limit on database connections or outbound requests.

Increasing `maxThreads` can allow more requests to execute simultaneously, but also increases work competing for CPU/database/storage. If the bottleneck is disk or PostgreSQL, adding threads can deepen downstream queues without improving throughput.

### 3.3. PostgreSQL Pool

Sonatype's PostgreSQL installation documentation states Nexus uses a default connection pool of 100. The documentation also allows configuring `maximumPoolSize` through supported configuration mechanisms. In HA setups, you must sum the connection pools across all nodes and ensure the total does not exceed PostgreSQL `max_connections`, while leaving headroom for admin, monitoring, migrations, and other connections. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

Do not treat 100 as a cluster-wide connection count: the pool is applied at the Nexus runtime/node level per architecture. With 3 nodes at a pool of 100 each, the database may have to supply up to around 300 connections from Nexus when pools are full, plus other overhead.

## 4. Measuring a Baseline Before Making Changes

### 4.1. Choosing Representative Windows

Measure at multiple times:

- Normal hours.
- Peak CI build/release hours.
- When large Docker images are pushed/pulled.
- When cleanup/compact/index tasks run.
- When upstreams/proxies experience high latency.

Record client counts, protocols/formats, requests/second, artifact sizes, and cache hit ratios. A benchmark using only small files or a warm cache does not represent Docker layer workloads or cache misses.

### 4.2. Baseline Metrics to Save

| Group | Observed Metrics |
|---|---|
| HTTP | Request rate, active/queued requests if metric exists, p50/p95/p99 latency, 4xx/5xx statuses |
| JVM | Heap/non-heap, GC pause/time, thread count, CPU |
| Host/container | CPU, memory, load, file descriptors, disk IOPS/latency, network throughput |
| PostgreSQL | Active/idle connections, pool wait, query latency, locks, CPU/IO, max connections |
| Blob Store | Throughput, latency, error rate, free capacity |
| Outbound | Remote latency, timeouts, retries, 429/5xx, proxy errors |
| Tasks | Start/end, duration, result, overlaps, bytes/components processed |

If a specific metric is unavailable in the UI/version, gather it from JMX/Prometheus/APM, PostgreSQL monitoring, reverse proxy/load balancer, or host-level metrics per deployment. Do not assume fixed metric names across all Nexus versions.

### 4.3. Setting SLIs and Alert Thresholds

Example internal targets (must align with your SLA, not Sonatype defaults):

- HTTP 5xx rate below alert threshold in a rolling window.
- p95 download latency below target per format/size.
- No prolonged database pool waits.
- PostgreSQL does not hit `max_connections`.
- Blob Store and data volumes have sufficient free capacity.
- Maintenance tasks complete before peak build windows.

Separate small downloads, large Docker layers, metadata requests, and large uploads into distinct groups; latencies across these request types cannot be compared directly.

## 5. Tuning the Jetty Request Thread Pool

### 5.1. When to Consider It?

Symptoms that may point to the thread pool:

- Inbound request latency/queuing rises while CPU, DB, and storage have spare headroom.
- Thread dumps show many request threads waiting on the same type of resource.
- Request timeouts at the reverse proxy increase alongside concurrent requests.
- Throughput stops increasing even as the load balancer sends more requests.

Downstream bottlenecks must be ruled out first. If many threads are waiting for database connections, increasing Jetty threads may just increase the number of waiters.

### 5.2. Configuration per Runtime Documentation

Sonatype documents changing `maxThreads` in the Jetty configuration at:

~~~text
$install-dir/etc/jetty/jetty.xml
~~~

Illustrative configuration snippet:

~~~xml
<Arg name="threadpool">
    <New id="threadpool" class="org.sonatype.nexus.bootstrap.jetty.InstrumentedQueuedThreadPool">
        <Set name="maxThreads">400</Set>
    </New>
</Arg>
~~~

The value `400` is used as an example/documentation value; do not copy it if the current file already has custom configuration. Sonatype notes that changing the thread pool is not a sustainable scaling strategy and advises caution because each additional thread can increase concurrent workload inside Nexus Repository. This setting requires restarting Nexus to take effect. (https://help.sonatype.com/en/configuring-the-runtime-environment.html)

### 5.3. Change Procedure

1. Measure baseline and identify the bottleneck.
2. Verify CPU/RAM/thread state/database/storage capacity.
3. Record the currently running Jetty configuration.
4. Pick a small, justified, reviewed increment.
5. Test in staging with a representative load.
6. Restart within a change window and check health.
7. Run the same before/after workload.
8. Monitor queues, latency, error rates, and downstream saturation.
9. Roll back if throughput does not improve or downstream contention worsens.

Do not change multiple parameters in the same trial; changing the thread pool, timeouts, and DB pool simultaneously makes it hard to determine which change had the effect.

## 6. Tuning the PostgreSQL Connection Pool

### 6.1. Signs of an Undersized Connection Pool

- Nexus requests wait for database connections or hit pool timeouts.
- Active pool connections frequently hit the maximum.
- Database CPU/IO still has headroom and query latency is stable.
- Total PostgreSQL connections remain below allocatable limits.
- Increasing the pool can reduce queuing without overloading the DB.

If PostgreSQL already has high CPU, high disk latency, lock contention, or slow queries, increasing the pool usually will not cure the root cause. Optimize queries, indexes, vacuuming, database sizing, or storage first.

### 6.2. Configuring `maximumPoolSize`

Sonatype documentation allows setting `maximumPoolSize` through published configuration methods, for example:

~~~properties
maximumPoolSize=200
~~~

Or as an advanced property:

~~~properties
advanced=maximumPoolSize=200
~~~

The PostgreSQL installation documentation also provides examples via environment variables and JVM arguments. Precedence/configuration sources may vary by version; do not declare the same setting in multiple places and lose track of which value takes effect. Check Data Store/UI and documentation for your running version. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html; https://help.sonatype.com/en/data-store.html)

The example `200` only illustrates setting syntax, not a recommendation to raise the default pool to 200. Before changing, calculate total connections across all Nexus nodes and other applications.

### 6.3. Connection Budget in HA

Simple planning formula:

~~~text
Nexus DB connection budget =
  number of Nexus nodes
  x maximum pool size per node
  + admin/monitoring/migration headroom
  + other applications
~~~

Example with 3 nodes, 100 pool/node:

~~~text
3 x 100 = up to 300 Nexus pool connections
~~~

If PostgreSQL `max_connections` is only 250, this configuration is unviable when all nodes reach maximum pool usage simultaneously. Adjust pool/node, database `max_connections`, and headroom together; simply raising `max_connections` without checking PostgreSQL memory/CPU can overload the database.

### 6.4. Max Lifetime

For database connections passing through container orchestration, managed databases, or infrastructure with connection lifetime limits, Sonatype recommends setting `maxLifetime` a few seconds shorter than the infrastructure limit. The documentation mentions a 30-minute default in the described context. An example like `840000` ms is a configuration sample, not a value for every environment. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

### 6.5. Database Maintenance

Sonatype recommends periodic PostgreSQL vacuuming and potentially reindexing depending on database condition; database maintenance tasks should run outside normal operating hours as they can affect performance. Use PostgreSQL metrics/logs to monitor autovacuum, lock waits, and query latency. Do not schedule `REINDEX`/`VACUUM FULL` arbitrarily without understanding lock/impact. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

## 7. Timeouts, Retries, and Keep-Alive for Outbound Requests

### 7.1. Distinguishing Connect Timeout and Request Timeout

- **Connect/socket timeout:** wait time to establish the initial connection to the remote.
- **Request timeout:** wait time for a response after connecting.
- **Retry attempts:** number of automatic retries for configured/supported error types.
- **Keep-alive duration:** duration a connection is held for reuse.

A connect timeout that is too short can cause false failures when upstreams/proxies have variable latency. A request timeout that is too short fails slow metadata/package downloads; too long keeps resources tied up when a remote hangs. Too many retries prolong failure time and multiply load on a failing upstream.

### 7.2. Calculating Total Wait Time

Total wait time is not simply connect timeout times retries. A request goes through DNS, connect, TLS handshake, request/response, redirects, backoff, and multiple HTTP exchanges. An operational estimate for a single attempt:

~~~text
Attempt duration ≈ DNS + connect/TLS + response wait + transfer time
Total wall time ≈ sum(attempt durations) + retry/backoff delays
~~~

Use `outbound-request` logs and client timings to measure each segment. Do not set reverse proxy/client timeouts much lower than valid Nexus operation durations, otherwise clients may abandon requests while Nexus is still processing them.

### 7.3. Timeouts Must Match the Workload Type

| Workload | Considerations When Choosing Timeouts |
|---|---|
| Small metadata/checksums | Expect fast responses; reasonably short timeout after measuring |
| Medium Maven/npm packages | Account for both upstream fetch and Blob Store read/write |
| Large Docker layers | Transfer time depends on size, network throughput, and storage |
| Slow/rate-limited upstreams | Review retries, caching, and backoff; avoid unbounded timeouts |
| Health/status endpoints | Require short, stable responses; never use artifact download endpoints as health probes |

Do not enforce one short timeout across all operations if large Docker layers or long uploads are valid workloads. Likewise, do not extend timeouts to hours to mask an unresponsive upstream.

### 7.4. Selective Retries

Sonatype HTTP settings describe retry attempts for remote requests and list certain non-retried exceptions. Check your version's UI/API before modifying; do not assume all HTTP 4xx/5xx errors are retried. Retrying upload/write requests can have different semantics than GET; verify protocol/client behavior before retrying side-effecting operations.

If an upstream returns 429 or 503, examine retry policies, request rates, and caching. Immediate repeated retries can worsen rate limiting. Adjust upstream rate/concurrency or use controlled backoff in clients/pipelines where appropriate.

### 7.5. Keep-Alive and Connection Reuse

Keep-alive supports reusing connections to remotes. Too short a duration can increase TCP/TLS handshakes; too long through proxies/load balancers with shorter idle timeouts can cause connection resets. Compare keep-alive duration against proxy/firewall limits and observe resets/reconnects before changing.

## 8. Per-Repository HTTP Settings and Global Settings

Nexus has global HTTP settings and may have repository-level configurable fields that override certain global settings, such as connection retries, timeouts, User-Agent, and redirects/cookies in supported cases. When debugging a proxy repository, inspect repository-specific settings as well; changing a global setting will not necessarily change an overridden endpoint's behavior. (https://help.sonatype.com/en/configurable-repository-fields.html)

Workflow:

1. Identify the specific slow repository.
2. Check its remote URL, authentication, and repository-level HTTP settings.
3. Compare against global Settings → HTTP.
4. Check outbound proxies and TLS if the remote is HTTPS.
5. Create a controlled cache-miss test.
6. Read `outbound-request` logs and remote proxy logs.
7. Change only the setting at the failing layer.

Do not enable circular redirects/cookies globally just to fix one quirky upstream; those settings alter HTTP behavior and may be unnecessary elsewhere.

## 9. Managing Background Tasks and Schedules

### 9.1. Task Lifecycle

Nexus can schedule tasks as Manual, Once, Hourly, Daily, Weekly, Monthly, or Advanced CRON. The Tasks table displays status, schedule, next run, last run, and last result. Only users with the `nexus-tasks` privilege can manage Tasks. (https://help.sonatype.com/en/tasks.html)

Tasks to consider:

- Repository cleanup per associated policies.
- Cleanup unused asset blobs.
- Compact blob store.
- Rebuild/reconcile/indexing or repair tasks per deployment.
- Sync/replication tasks if used.
- Custom or plugin-provided tasks.

Each task type has a distinct workload; inspect task-specific documentation before scheduling.

### 9.2. Avoiding Collisions and Heavy Task Overlap

Do not schedule all maintenance for the exact same minute. Repository cleanup, unused asset cleanup, and compact blob store have data dependencies; preserve the proper dependency order. Compaction/repair/indexing can contend for I/O with Docker pulls/pushes or database queries.

Build a maintenance calendar:

| Window | Suggested Activity | Controls |
|---|---|---|
| Peak hours | Serve builds/deploys/downloads | Restrict heavy tasks |
| After business hours | Repository cleanup per policy | Monitor duration/results |
| After cleanup | Cleanup unused assets where appropriate | Respect upload delay |
| Maintenance window | Compact blob stores as planned | Monitor I/O and free space |
| Off-peak | DBA-approved PostgreSQL maintenance | Monitor locks/impact |
| Post-upgrade/change | Verification/smoke tests | Do not overlap with other heavy tasks |

### 9.3. Do Not Arbitrarily Delete Auto-Created Tasks

Some tasks are automatically created and scheduled by Nexus by default. For instance, repository cleanup is auto-created after server restart with a documented default schedule of daily at 1:00 AM server time; admins can disable/reschedule it. Cleanup unused asset blobs has per-format tasks and its own schedule. Verify your instance's actual schedule before modifying. (https://help.sonatype.com/en/tasks.html)

### 9.4. Measuring Task Duration and Impact

Monitor:

- Task start/end and duration.
- Number of components/assets/blobs processed if logged.
- CPU, I/O latency, and database load during execution.
- Concurrent request latency/error rate.
- Task overlaps/queues or skipped runs.
- Storage free space before/after if compacting.

If a task spills into peak build hours, shift the schedule or split scope by repository/blob store where the task supports it. Do not run multiple compactions concurrently on the same storage without verification.

### 9.5. Tasks API and Cancellation

The Tasks API has an endpoint to stop a task by ID, though not every task responds to cancellation. For example, a task no longer running may return 409. Before calling stop:

1. Identify the exact task ID/name.
2. Confirm the task is running and assess current impact.
3. Read task logs to understand its state.
4. Use the stop endpoint only when the task type supports it and the runbook permits.
5. Verify status after the request.
6. Never kill the JVM/process or delete data files to stop a task. (https://help.sonatype.com/en/tasks-api.html)

## 10. Designing Concurrency for Producers and Consumers

### 10.1. Limiting Load from CI

CI can generate bursts of hundreds of simultaneous jobs. These bursts cause:

- Many concurrent metadata lookups.
- Cache misses on the same dependency.
- Many package/layer uploads.
- High connection counts from runners.
- Contention across Jetty/DB/Blob Store.

Use CI concurrency controls to limit parallel jobs per repository/team; stagger nightly build schedules; cache dependencies on runners appropriately while maintaining a trusted source of truth; avoid having all runners refresh dependencies at the exact same moment.

### 10.2. Separating Download and Upload Paths

Use group/proxy endpoints for reads and separate hosted endpoints for publishing. Permissions and traffic can be separated by workload, though all may still share the same node/storage/DB. Separating repositories does not automatically create resource isolation.

### 10.3. Reducing Unnecessary Cache Misses

- Use lockfiles and sensible dependency caching.
- Avoid overly broad dynamic/latest versions when unnecessary.
- Avoid purging proxy caches on a schedule without reason.
- Check negative cache/metadata TTLs by format.
- Use stable mirrors/groups across runners.
- Do not invalidate/rebuild all caches simultaneously during peak hours.

### 10.4. Rate Limiting at the Appropriate Layer

If one team generates massive bursts, concurrency can be throttled at CI, the API gateway/reverse proxy, or the network layer as architecture permits. Ensure legitimate multi-part uploads or Docker manifest/layer requests are not blocked. Nexus repository-specific HTTP settings are not a general inbound client rate limiter.

## 11. Blob Store, Database, and Network as Common Bottlenecks

### 11.1. Blob Store Latency

Sonatype emphasizes that storage performance strongly affects Nexus. Blob Stores should be located with low latency to Nexus. Cross-region object storage can be very slow; Storage Planning documentation warns that cloud object stores can be up to three times slower than file-based blob stores in some measurements/architectures and depend on the network between Nexus and the object store. This is not a fixed ratio across all vendors/workloads. (https://help.sonatype.com/en/storage-planning.html)

Verify:

- Blob Store is in the same region as Nexus when using cloud object storage.
- Network latency/throughput and request errors.
- Disk IOPS/latency if file-based.
- Object-store request rate/throttling.
- Blob Store free capacity and lifecycle policies.
- Never edit/delete files inside the blob directory with tools outside Nexus.

### 11.2. PostgreSQL Latency

Measure active connections, connection waits, query duration, locks, checkpoints/autovacuum, CPU/IO, and storage latency. Sonatype recommends vacuuming and routine reindexing depending on state; heavy database maintenance should run off-hours. Enable slow query logging in a controlled manner without logging unnecessary sensitive statements. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

### 11.3. Network and Upstreams

Correlate `request.log`, `outbound-request.log`, proxy access logs, DNS, TLS, and firewalls. A slow inbound GET may be waiting on upstream during a cache miss, yet be fast on a cache hit. Measure both cases.

## 12. Capacity Planning and Sizing

Sonatype system requirements use sizing profiles based on request rate and provide CPU/RAM recommendations from Extra-Small to Extra-Large. For example, documentation publishes profiles ranging from roughly 100 sustained requests/second for XS to 15,000 for XL, each with corresponding spike targets and node/vCPU/memory counts. These are sizing guidelines for reference architectures, not replacements for load testing your real workload. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

When sizing, determine:

- Sustained requests/second and bursts.
- GET/HEAD/PUT/POST ratios.
- Artifact size distribution.
- Docker layer sizes and concurrency.
- Cache hit ratio.
- Number of repositories/groups/proxies and metadata load.
- Number of CI agents and cadence.
- Blob Store backend/region/latency.
- Database mode/connection budget.
- Task schedules and peak maintenance work.
- HA nodes, failover capacity, and PostgreSQL `max_connections`.

### 12.1. Do Not Look at CPU Alone

Nexus performance typically depends more on disk and network I/O than on CPU, per system requirements documentation. CPU still matters for long-running workloads, indexing, compression, TLS, and thread counts. If CPU is low while requests are slow, check storage/network/database before adding vCPUs. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

### 12.2. Headroom and Failover

An HA cluster needs enough capacity when one node stops or fails over. Do not calculate capacity assuming all nodes are healthy and ignore load shifting onto remaining nodes. Ensure PostgreSQL `max_connections` and storage/network can handle failover traffic.

## 13. Step-by-Step Tuning Workflow

~~~mermaid
flowchart TD
    Symptom["Observe performance symptom"] --> Scope["Classify inbound / outbound / DB / storage / task"]
    Scope --> Baseline["Collect baseline metrics and logs"]
    Baseline --> Hypothesis["Form one bottleneck hypothesis"]
    Hypothesis --> Change["Change one setting or schedule"]
    Change --> Test["Repeat representative load test"]
    Test --> Better{"SLO and downstream healthy?"}
    Better -->|Yes| Record["Document effective config and monitor"]
    Better -->|No| Rollback["Restore previous setting"]
    Rollback --> Baseline
~~~

Workflow:

1. Describe a measurable symptom: rising p95, 503s, pool waits, task overlap, blob latency.
2. Define scope: endpoint/repository/node/time/workload.
3. Collect baseline under the same load profile.
4. Identify the bottleneck with evidence.
5. Pick the smallest single change.
6. Test in staging or canary.
7. Re-run the same benchmark/load profile.
8. Compare throughput, tail latency, error rates, and downstream metrics.
9. Keep the change only if improvement is clear and no new bottleneck appears.
10. Save config diff, version, owner, results, and rollback command.

Do not tune by intuition or simultaneously alter thread pools, DB pools, timeouts, and task schedules.

## 14. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Many requests time out simultaneously | Busy Jetty threads, database waits, slow storage/network | Correlate request latency, thread dumps, DB pool, I/O |
| 503/504 during CI bursts | Inbound saturation or reverse proxy timeout | Measure request rate/queue, proxy timeouts, and downstream |
| 407/502 from proxy repository | Outbound proxy/auth/upstream timeout | Read outbound logs, proxy logs, and remote status |
| PostgreSQL connection timeout | Pool exhausted or DB `max_connections` reached | Compare pool active/wait with DB connections |
| Increasing Jetty threads does not raise throughput | Bottleneck in DB/storage/CPU/upstream | Roll back, identify downstream saturation |
| Slow Docker pulls | Blob Store/network/object storage latency or concurrency burst | Measure layer sizes, storage throughput, and node network |
| Task runs into build hours | Poor schedule or prolonged task execution | Read task logs, move maintenance window |
| Cleanup/compact raises latency | Blob Store/database I/O contention | Adjust schedule, run tasks sequentially per dependencies |
| Intermittent upstream timeouts | Remote latency, DNS/TLS, unsuitable timeout/retry | Compare connect vs response time and failure types |
| Connection reset after idle | Keep-alive longer than proxy/LB idle timeout | Compare timeouts across Nexus, proxy, and firewall |
| High database CPU after enlarging pool | Too many concurrent queries/lock contention | Lower pool, find slow queries/locks |
| Heap/GC climbs with concurrency | Many concurrent request/response buffers or tasks | Inspect heap, GC, artifact sizes, and task overlap |

### 14.1. Single Slow Request

1. Record request URI, repo, user, node, and timestamp.
2. Check `request.log` for status/elapsed time.
3. If proxy cache miss, check `outbound-request.log`.
4. Check `nexus.log` around that timestamp.
5. Cross-check PostgreSQL query/connection metrics.
6. Check Blob Store/network latency.
7. Classify slowness into connect, response wait, or file transfer.

### 14.2. Entire System Slow During CI Hours

1. Correlate CI concurrency and request rate.
2. Check Jetty active/queued threads if metrics exist.
3. Check database pool and PostgreSQL `max_connections`.
4. Check CPU, GC, disk IOPS, and Blob Store throughput.
5. Identify any maintenance tasks running at the same time.
6. Throttle CI bursts or shift heavy tasks before raising server limits.

### 14.3. Background Tasks Slowing Storage

1. Locate the task and execution logs.
2. Identify the repository/blob store being processed.
3. Check if the task overlaps with other cleanup/compact/backup jobs.
4. Monitor disk/object-store latency and DB load.
5. Reschedule or split scope if the task supports it.
6. Never kill processes or manually delete locks/blobs.

## 15. Hands-On Exercises

### Exercise 1 — Measure Download Baseline

Create a test Maven repository with one small artifact and one large artifact. Measure 10/50/100 concurrent clients; save throughput, p50/p95/p99, error rate, CPU, memory, and Blob Store latency. Repeat for cache hits and cache misses to observe the difference.

### Exercise 2 — Separate Connect Timeout and Request Timeout

Use a staging test upstream with simulated latency. Create a slow-connect scenario and a connected-successfully-but-slow-response scenario. Observe outbound logs and verify which timeout triggers. Do not introduce test delays against production remotes.

### Exercise 3 — PostgreSQL Pool Budget

With a 3-node cluster and a pool of 100/node, calculate maximum Nexus connections. Put `max_connections`, monitoring/admin headroom, and other applications into a table. Prove the budget does not exceed DB limits; observe pool waits in staging.

### Exercise 4 — Jetty Thread Saturation

Generate bounded concurrent load in staging. Capture thread dumps/metrics if available; distinguish request threads burning CPU vs waiting on DB vs waiting on I/O. Do not increase `maxThreads` until downstream capacity is verified. Test a small single-parameter increase, compare throughput and tail latency, then roll back.

### Exercise 5 — Background Task Schedule

Build a maintenance calendar for repository cleanup, unused asset cleanup, and blob store compaction. Intentionally schedule two heavy tasks at the same hour in staging, measure latency, then stagger them and compare. Confirm dependent tasks run in the right order.

### Exercise 6 — Retry Storm

Simulate an upstream returning 429/503 in a test environment. Observe retry behavior and request volume. Tune client concurrency/backoff or upstream policy in a controlled way; avoid infinite retries.

### Exercise 7 — Blob Store Backend

Compare the same workload on file-based and object storage in a same-region test environment. Record throughput/latency/error rate; check whether cross-region object storage causes slowdowns. Do not extrapolate benchmark results from a single run.

## 16. Acceptance Checklist

- [ ] Distinguished Jetty threads, outbound HTTP settings, DB pool, and task workloads.
- [ ] Identified Nexus version, deployment model, and effective configuration.
- [ ] Measured baselines for normal hours, peak hours, and maintenance windows.
- [ ] Captured p50/p95/p99, throughput, error rate, and artifact sizes per workload.
- [ ] Captured CPU, memory/GC, disk/network, Blob Store, and PostgreSQL metrics.
- [ ] Chosen timeouts/retries/keep-alive based on actual latency and upstream limits.
- [ ] Not mistaking HTTP timeouts for DB/Jetty timeouts.
- [ ] Checked per-repository HTTP overrides when proxies are slow.
- [ ] Jetty thread pool only increased with evidence and tested downstream capacity.
- [ ] PostgreSQL `maximumPoolSize` calculated against total Nexus nodes and `max_connections`.
- [ ] Headroom reserved for admin, monitoring, migrations, and other applications.
- [ ] `maxLifetime` aligned with infrastructure connection limits.
- [ ] Maintenance tasks do not overlap unintentionally; task dependencies respected.
- [ ] Task logs/duration/results monitored and scheduled in server timezone.
- [ ] CI concurrency and bursts controlled.
- [ ] Blob Store placed close to Nexus with sufficient latency/throughput.
- [ ] Tuning tested in staging/canary, changing one parameter at a time.
- [ ] Change record, rollback, and post-change monitoring in place.
- [ ] Representative load tests and failure/retry tests executed.
- [ ] Not using higher thread/pool/timeout limits to hide unidentified bottlenecks.

## Official References

1. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): retry, connection/socket timeout, request timeout, keep-alive, and buffer defaults.
2. [Sonatype — HTTP Configuration API](https://help.sonatype.com/en/http-configuration-api.html): outbound settings API and API-published default values.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): repository-level HTTP settings that can override global settings.
4. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): Jetty thread pool, runtime configuration, and warning against scaling merely by adding threads.
5. [Sonatype — Install Nexus Repository with a PostgreSQL Database](https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html): `maximumPoolSize`, `maxLifetime`, PostgreSQL maintenance, and logging.
6. [Sonatype — Data Store](https://help.sonatype.com/en/data-store.html): database connection configuration and precedence.
7. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task schedules, default maintenance tasks, task status, and notifications.
8. [Sonatype — Tasks API](https://help.sonatype.com/en/tasks-api.html): task control/stop endpoints and CRON scheduling.
9. [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): profile-based CPU/memory/request-rate sizing.
10. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): Blob Store latency, region placement, and object storage performance.
