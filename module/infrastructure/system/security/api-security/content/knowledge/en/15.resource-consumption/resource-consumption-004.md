# Limiting CPU, Memory, Connections, and Queues

## 1. Why must APIs limit resources?

An API can authenticate and authorize requests properly yet still be exploited to exhaust system capacity. Callers do not need to send malicious payloads or bypass validation; simply sending many legitimate requests, large requests, complex queries, or operations that trigger many backend calls is enough.

Every request consumes a slice of resources: CPU to parse, compute, and encrypt; memory to hold bodies, object graphs, and responses; connections to reach databases or dependencies; threads/workers to execute; queue slots to wait for processing; and bandwidth and storage to transfer or retain data. Without limits, one client or tenant can monopolize shared capacity and cause normal requests to slow down or fail.

The risk is not limited to denial of service. An overloaded system can also:

- Cause cascading timeouts, prompting clients and services to retry simultaneously.
- Hold database connections too long, exhausting pools and blocking other business flows from accessing data.
- Build large queues, retaining sensitive payloads longer and increasing task completion times.
- Trigger OOM kills, continuous restarts, or loss of unpersisted tasks.
- Inflate cloud, database, vendor API, and storage bills.
- Cause one tenant to degrade availability for other tenants.

Resource limits are part of the API threat model. Each endpoint needs an execution budget tailored to its business logic, inputs, and triggered dependencies. A single global requests-per-second figure is not enough to protect all resources.

## 2. Distinguishing types of limits

The mechanisms below complement one another:

| Mechanism | What does it limit? | Example |
|---|---|---|
| Request size limit | Input volume | Maximum 1 MB body |
| Work/complexity limit | Work a single request may ask for | Maximum 100 rows, 5 filters, query depth 4 |
| Rate limit | Request rate within a time window | Maximum 20 requests/second |
| Quota | Total usage over a cycle | Maximum 10,000 exports/month |
| Concurrency limit | Tasks running simultaneously | Maximum 4 active reports per tenant |
| Connection limit | Connections to a resource | Database connection pool cap |
| Queue capacity | Tasks allowed to wait | Maximum queue of 500 tasks |
| Timeout/deadline | Maximum time to finish a step or full request | Maximum 2 seconds for a database query |
| CPU/memory limit | Process/container compute resources | CPU quota and memory limit per workload |
| Egress/bandwidth limit | Outbound traffic | Download or dependency call caps |

Rate limits answer "how fast can requests arrive"; concurrency limits answer "how many tasks can run at once"; queue capacity answers "how many tasks can wait"; timeouts answer "how long can resources be held." No single mechanism replaces the others.

For example, a limit of 10 requests/second can still cause overload if each request holds a database connection for 30 seconds. Conversely, limiting to 10 connections is still insufficient if each request issues thousands of sequential queries or hogs CPU for a long time.

## 3. Setting a resource budget per endpoint

Before picking thresholds, trace the actual path of a request. A request may traverse a gateway, application service, database, cache, message broker, object storage, and external APIs. Each step has its own consumption profile and limits.

For each endpoint, document:

1. Maximum size of headers, body, files, and collection element counts.
2. Number of database queries, query types, rows read/written, and connection hold times.
3. CPU time, peak memory, and object graph/response size.
4. Number of dependency calls, timeouts, retries, and incurred costs.
5. Number of threads/workers and concurrent execution time.
6. Queue slots, wait times, and task retention duration.
7. Upload/download bytes and temporary file sizes.
8. Impact if the client disconnects or the request deadline expires.

Classify endpoints by consumption profile:

| Endpoint group | Usually dominant resources | Limits to consider |
|---|---|---|
| Read single object | Database connections, latency | Timeouts, query scope, response size |
| Search/list | CPU, DB I/O, memory | Page size, filter complexity, query timeout |
| Export/report | CPU, memory, storage, workers | Async queue, row limits, concurrency, file TTL |
| Upload/decompress | Bandwidth, memory, disk, CPU | Body size, decompressed size, entry count, scan timeout |
| Email/SMS sending | Dependency quotas, cost | Recipient count, rate, tenant quota, retry budget |
| AI/image/video | CPU/GPU, memory, tokens, cost | Input/output size, concurrency, budget, deadline |
| Bulk update | DB locks, transaction time, CPU | Batch size, chunking, transaction timeout |
| Webhook/callback | Outbound connections, retries, queues | Egress policy, concurrency, retry schedule |

Never infer cost solely from request byte count. A tiny query can scan millions of rows; a short URL can make the server download a massive file; a single request can fan out into dozens of service calls.

## 4. Setting input and complexity limits

Resource limits should begin at the request boundary. Rejecting oversized inputs early avoids unnecessary parsing or memory allocation.

### 4.1 Size limits

- Cap total request body and individual field sizes.
- Cap array element counts, file counts, page counts, and recipient counts.
- Cap string lengths, filenames, headers, and query parameters.
- Cap multipart part counts and total received file size.
- Cap response sizes, row counts, and download bytes.
- For compressed content, cap both compressed and post-decompression sizes.

Enforce limits at the reverse proxy/gateway for early rejection, and also check inside the application because requests may arrive via internal paths or alternate gateways. Never trust `Content-Length` alone; for streaming/chunked requests, count actual bytes while reading.

### 4.2 Query complexity limits

For search and query APIs:

- Require pagination and enforce a maximum page size.
- Cap the number of filters, sort fields, group-bys, includes/expands, and relation depths.
- Use cursor pagination for large or rapidly changing datasets.
- Limit scanned rows or set appropriate query timeouts.
- Prevent clients from submitting arbitrary SQL, expressions, or regular expressions.
- For GraphQL, cap depth, complexity, aliases, batch size, and node counts.
- For JSON:API or field-selection APIs, cap requested fields and relations.

A page size of 100 does not guarantee a cheap request: one page might join many tables or invoke resolvers per row. Measure actual query counts and complexity.

### 4.3 Upload and decompression limits

Small compressed files can decompress into huge datasets. Cap:

- Incoming bytes and post-decompression bytes.
- Entry counts in archives, directory depth, and per-entry sizes.
- Image pixel dimensions, frame counts, video duration, and audio length.
- Decoding, malware scanning, and format conversion durations.
- Concurrent files being processed and temporary storage capacity.

Process files via streaming whenever possible to avoid loading entire contents into heap. Store temporary files in an isolated area with quotas and cleanup on task completion or failure.

## 5. Protecting CPU

CPU is consumed by parsing/serialization, encryption, compression, regexes, computation, image processing, queries, and business logic. A request can tie up CPU for a long time even with a tiny body.

### 5.1 Avoiding unbounded work

- Cap input length for regexes and use safe engines to prevent catastrophic backtracking.
- Avoid algorithms whose complexity grows rapidly with client-controlled input sizes.
- Set bounds on loop iterations, workflow steps, and processed elements.
- Limit the number of parse/serialize or format conversion passes per request.
- Use libraries supporting timeouts or cancellation for long computations.
- Do not run long-running CPU-bound tasks on request-handling threads.

### 5.2 CPU limits in containers

In container environments, CPU requests/reservations and CPU limits mean different things depending on the platform. Reservations guide scheduler capacity allocation; limits restrict CPU time a container can use per period, causing throttling when exceeded. Setting CPU limits too low can increase latency and cause timeouts even without application bugs.

Do not set CPU limits based purely on average utilization. Measure peaks, bursts, replica counts, worker counts, and throttling duration. Monitor CPU usage, throttled time/periods, run queues, and p95/p99 latency.

### 5.3 Separating CPU-bound and I/O-bound work

CPU-bound tasks typically need worker counts aligned closely with actual CPU capacity. I/O-bound tasks can use more workers because most time is spent waiting on network/database calls, yet still require connection and memory caps. Sharing one thread pool across all work types lets a slow dependency starve threads needed by other flows.

Isolate executors or bulkheads by work type: request handling, exports, image processing, dependency calls, and background tasks. Each pool needs a bounded queue, bounded concurrency, and an explicit rejection policy.

## 6. Protecting memory

Memory can grow with concurrent requests, body sizes, loaded objects, buffers, responses, caches, and queues. A single large request can trigger an OOM; many moderate concurrent requests can also breach limits.

### 6.1 Controlling allocation

- Use streaming for large files and responses.
- Avoid loading entire tables or files into heap collections.
- Cap page sizes, batch sizes, and nested object counts.
- Do not retain request/response bodies in logs or traces.
- Set cache size limits and TTLs; avoid unbounded caches.
- Limit concurrent tasks with large memory footprints.
- Clean up buffers, temporary files, and object references upon completion.

### 6.2 Buffers and queues also consume memory

An in-memory queue holding 10,000 tasks with 1 MB payloads each can consume gigabytes before accounting for object and runtime overhead. Therefore, bounding queues solely by item count may be insufficient; consider capping both total bytes and per-message size.

Do not push large file payloads into queues. Instead, pass object references with ACLs, tenant context, checksums, and TTLs; workers fetch content from storage after verifying permissions.

### 6.3 Memory limits and OOM

Container memory limits can trigger OOM kills when exceeded. The JVM heap is not a container's entire memory footprint: there are also metaspace, thread stacks, direct buffers, native libraries, TLS buffers, and agent memory. Set max heap below the container limit with adequate headroom and measure under realistic load.

Monitor heap, non-heap, direct memory, GC pauses, allocation rates, RSS/container working set, and OOM events. Free heap space does not guarantee the container has enough memory left.

### 6.4 Limiting payloads before deserialization

If the framework deserializes JSON into an object graph before checking element counts or depth, memory is already spent. Enforce body limits at the gateway/server connector, configure parser depth/string/number limits, and use streaming parsers for large inputs. Business validation after deserialization remains essential but does not replace parser-level limits.

## 7. Limiting connections

Connections are finite resources across databases, HTTP clients, caches, message brokers, file descriptors, and sockets. Each request can hold multiple connections or hold one connection for a long time.

### 7.1 Database connection pools

Connection pools reuse connections to avoid repeated setup overhead. Pools must define:

- Maximum pool size aligned with database connection limits and total replica count.
- Connection acquisition timeout so requests do not wait indefinitely.
- Idle timeout, max lifetime, and keepalive matching database/network settings.
- Query/transaction timeout to avoid holding connections too long.
- Leak detection or metrics for active, idle, and pending connections.

Potential total connections must be calculated across all replicas and workers:

\[
\text{Total max connections}
= \text{replicas} \times \text{pool size per replica}
+ \text{job/worker connections}
\]

For example, 8 replicas with a max pool of 15 connections can open 120 connections, excluding migrations, monitoring, admin tools, and background workers. Larger pool sizes do not automatically make systems faster; they can overload the database and increase contention.

Never hold a database connection while waiting on external APIs, sending emails, or processing files. Finish queries/transactions before performing slow I/O whenever business logic allows.

### 7.2 HTTP client connection pools

When calling dependencies, limit:

- Total connections and connections per host.
- Concurrent in-flight requests.
- Connection pool acquisition wait time.
- Connect timeout, TLS handshake timeout, and response timeout.
- Idle connections and keep-alive duration.

Do not instantiate a new HTTP client per request when libraries require pool reuse. Conversely, an unbounded shared pool lets one dependency exhaust all connections. Isolating pools by dependency or business group provides bulkheading.

### 7.3 File descriptors and sockets

Every socket, file, and certain OS resources consume file descriptors. Leaked connections, unclosed response bodies, or unreleased temporary files can exhaust process limits. Use try-with-resources or equivalent close constructs; verify all error and cancellation paths.

Monitor descriptor counts, sockets in `CLOSE_WAIT`/`TIME_WAIT` states, connection resets, and "too many open files" errors. Never raise OS limits simply to mask a connection leak.

## 8. Concurrency and bulkheads

Concurrency limits ensure active work does not exceed system or dependency capacity. They can be applied at:

- System-wide level: Protects overall CPU, memory, and database.
- Dependency level: Protects each database or external API.
- Tenant level: Ensures fairness and limits cross-customer blast radius.
- User/API key level: Stops one principal from monopolizing tenant resources.
- Endpoint/job type level: Isolates heavy tasks from lightweight requests.

For example, a system might allow up to 3 running reports per tenant and 40 reports system-wide, while profile-read APIs use a separate pool. Actual numbers must come from benchmarks, not defaults taken from examples.

### 8.1 Semaphores and admission control

Semaphores cap concurrent tasks. Before starting work, the system tries to acquire a permit; if none is available within the wait budget, it rejects or queues within bounds. Permits must be released under all outcomes, including exceptions, timeouts, and cancellations.

Admission control decides whether to accept incoming work based on current capacity. It can inspect queue depth, active workers, pending DB pool requests, CPU throttling, and dependency health. Rejecting early keeps the system healthier than accepting everything and letting requests time out.

### 8.2 Bulkheads

Bulkheads partition resources into independent pools so failures or high load in one flow do not cascade into others. Example:

~~~text
API requests
  |-- read pool ------> database read workload
  |-- write pool -----> database write workload
  |-- export pool ----> bounded export workers + queue
  |-- notification ---> bounded notification workers
  |-- external API ---> per-provider connection pool
~~~

Pool separation must reflect actual underlying resources. If all pools share the same database and combined connections exceed DB capacity, application-level bulkheads alone will not solve the bottleneck. Set an aggregate budget and monitor all pools together.

## 9. Bounded queues and backpressure

Queues decouple request arrival rate from processing rate, but queues do not create processing capacity. If producers outpace consumers over a sustained period, queues grow until full or until storage/memory is exhausted.

### 9.1 Always bound queue capacity

Limits to consider:

- Maximum message count.
- Total byte volume and per-message size.
- Maximum time a message may wait.
- Number of messages actively being processed by workers.
- Retry counts and dead-letter retention duration.
- Limits per tenant, job type, and system-wide.

In-memory queues require tight bounds because payloads consume heap. Persistent out-of-process queues still require storage quotas, retention policies, partitioning, and consumer scaling controls.

### 9.2 Backpressure

Backpressure signals upstream when consumers cannot keep up with producers. Depending on architecture, you can:

- Pause message consumption or reduce prefetch.
- Throttle producers.
- Reject new requests with an appropriate status code.
- Return 202 only after the task is durably persisted to the queue.
- Queue per tenant and apply quotas/fairness.
- Lower priority or disable non-essential tasks.

Never return 202 Accepted when holding a task only in volatile memory. APIs must define "accepted" clearly: the message is durably acknowledged by the broker or the job record is committed.

### 9.3 Estimating queue depth with Little's Law

In a steady-state system, Little's Law states:

\[
L = \lambda \times W
\]

Where `L` is the average number of items in the system, `λ` is the average arrival rate, and `W` is the average time an item spends in the system. With 20 jobs/second and an end-to-end duration of 5 seconds, the average number of in-flight jobs is roughly 100.

This is a steady-state average relationship, not a formula for setting peak capacity or predicting spikes. When arrival rate exceeds processing rate, the system becomes unstable and queues grow continuously. Benchmark bursts, p95/p99 processing times, and post-spike recovery.

### 9.4 Fairness across tenants

A shared queue can have all slots monopolized by a single tenant. Consider:

- Per-tenant queues or partitions when tenant count and infrastructure permit.
- Per-tenant concurrency limits and quotas.
- Weighted fair scheduling or round-robin across tenants.
- Caps on queued and running jobs per tenant.
- SLA-based task prioritization while preventing starvation of lower-priority tiers.

Never let clients set arbitrary priorities or routing keys. The server must derive priority from verified plans/permissions.

## 10. Timeouts, deadlines, and cancellation

Timeouts cap how long an operation can hold resources. Distinguish:

- Connection timeout: Time to establish a connection.
- Pool acquisition timeout: Time spent waiting for a pooled connection.
- Read/response timeout: Time spent waiting for data from a dependency.
- Query timeout: Database query execution duration.
- Request deadline: Total allowed time to process a request.
- Job deadline: Maximum runtime for a background task.

Deadlines should propagate across services so downstream steps know how much time remains. Dependency timeouts must be shorter than the remaining deadline, leaving headroom for error handling and response writing. Avoid setting all timeouts equal, as the request may expire before deeper layers stop working.

When a client disconnects or the deadline expires, cancel unneeded work if libraries support it. Ensure cancellation releases connections, semaphore permits, buffers, and temporary files. Client timeouts do not automatically mean the server or dependency has stopped executing.

For operations with side effects, timeouts leave outcomes uncertain. Use idempotency keys or operation IDs so clients can query status rather than resubmitting and creating duplicate transactions.

## 11. Retry budgets and dependency protection

Retries can recover from transient errors, yet also multiply load during overload. If the client, gateway, application, and SDK each retry 3 times, a single initial request can produce many attempts per layer.

Rules:

- Retry only recoverable errors; never retry validation, authorization, or quota-exceeded errors.
- Cap total retry attempts and total retry duration per request/job.
- Use exponential backoff and jitter.
- Respect Retry-After when appropriate without exceeding the deadline.
- Use circuit breakers to stop calling persistently failing dependencies.
- Use bulkheads so one dependency cannot exhaust all workers/connections.
- Use idempotency keys for operations with side effects.
- Never retry when it is unknown whether a prior attempt completed without a reconciliation mechanism.

Retry budgets should be tracked per business operation or dependency, not merely per library call. Monitor dependency calls per business request to catch fan-out or retry amplification.

## 12. Tenant limits and noisy-neighbor prevention

In multi-tenant APIs, one tenant can use many users, API keys, and IPs. Per-IP or per-user limits alone do not guarantee a tenant stays within its allocated share of resources.

Combine scopes:

| Scope | Goal |
|---|---|
| Global | Protect total service and dependency capacity |
| Tenant | Prevent one customer from monopolizing shared resources |
| User/client | Control specific applications or users causing abnormal load |
| Endpoint/job type | Reflect cost differences across features |
| Dependency | Stay within provider connection/quota limits |

Tenant quotas must come from verified tenant context. Never let clients submit their own plan, tier, or quota limits. When a tenant exceeds limits, reject or delay within that tenant's scope; do not degrade capacity for other tenants.

Distinguish contractual quotas from system-wide safety limits. Higher-paying tenants may receive higher throughput or concurrency, yet must never breach safety ceilings protecting databases, brokers, and dependencies. Weighted allocation can be used alongside a global ceiling.

## 13. Handling overload and graceful degradation

When approaching overload, apply deliberate load-reduction strategies:

- Reject new requests early instead of holding connections and timing out en masse.
- Disable or defer non-essential features like secondary reports, previews, or analytics.
- Serve cached data where appropriate without violating freshness or authorization.
- Reduce batch sizes or result counts.
- Lower concurrency toward overloaded dependencies.
- Halt retries and trip circuit breakers.
- Reserve capacity for health checks, logout, token revocation, and critical business flows.
- Apply load shedding by tenant/endpoint/priority.

Never gracefully degrade by skipping authorization, validation, or tenant checks. Under capacity strain, safe rejection is better than unchecked processing.

Health endpoints must reflect serviceability with clear semantics. Readiness probes can mark an instance unable to receive traffic when capacity is exhausted; liveness probes should not fail solely because a dependency is briefly slow if that triggers restart storms. Distinguish process liveness, instance readiness, and dependency health.

## 14. Application-layer limit configuration examples

Illustrative bounded executor in Java:

~~~java
ThreadPoolExecutor exportExecutor = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This pool has 4 workers and a queue of up to 100 tasks. When workers are busy and the queue is full, submissions are rejected. The application must catch rejections to return an error or report exhausted capacity; avoid blindly using `CallerRunsPolicy` on request threads, as it can drag lightweight requests into executing heavy exports.

Request limit configurations in Spring Boot must be applied at the server connector, gateway, or filter appropriate to your stack. Property names depend on server and version; never copy configuration keys without checking runtime documentation. Even with edge configuration, the application still needs limits on item counts, page sizes, parser depth, and actual work performed.

Example of a request service applying deadlines and timeouts:

~~~java
public Report createReport(
    TenantContext tenant,
    ReportRequest request,
    Duration remaining
) {
    Duration dbTimeout = min(remaining, Duration.ofSeconds(2));

    return transactionTemplate.execute(status -> {
        reportRepository.setQueryTimeout(dbTimeout);
        return reportService.buildForTenant(tenant.id(), request);
    });
}
~~~

This pseudocode illustrates deadline propagation; actual transaction and repository APIs depend on the framework. Ensure query timeouts are genuinely enforced and transactions do not hold connections while calling external services.

## 15. Example asynchronous export endpoint design

Suppose `POST /reports/exports` generates a report that scans multiple tables and builds a CSV file. This endpoint should not hold a request thread and database connection for the entire file generation duration.

Safe flow:

1. Authenticate principal and verify permissions on the report/dataset within the tenant.
2. Validate date ranges, filters, exported columns, and maximum row count.
3. Estimate work and check quota, budget, and per-tenant concurrency.
4. Admission control checks global worker/queue capacity.
5. Persist the job record and durably enqueue the message within a recoverable workflow.
6. Return 202 only after the job is durably accepted, along with an operation ID.
7. Worker reconstructs tenant context, fetches tenant-scoped data, and processes in batches.
8. Each batch enforces query timeout, row limits, and deadlines.
9. Write output to object storage under the tenant namespace with ACLs and TTL.
10. Update job status, release concurrency/quota reservations, and send notifications on a separate pool.
11. On timeout, cancel the job, clean up temporary files, and release resources.

If the queue is full, return a retryable error or instruct the user to try again later; never retain tasks in unbounded memory. If the client sends the same idempotency key, return the existing operation ID instead of creating duplicate reports.

## 16. API responses when limits are exceeded

Choose status codes by root cause:

| Situation | Typically appropriate response |
|---|---|
| Rate limit or usage quota exceeded | 429 Too Many Requests |
| Request body exceeds limit | 413 Content Too Large |
| Invalid content or schema limits exceeded | 400 Bad Request or 422 per contract |
| Queue/global capacity temporarily exhausted | 503 Service Unavailable |
| Dependency timeout | 504 Gateway Timeout at gateway or matching error per API contract |
| Client/server request deadline expired | 408 or contextual timeout error; do not use arbitrarily |

For 429 or 503, include `Retry-After` if a reasonable retry window is known. Do not expose internal configuration details, active connection counts, or anti-abuse thresholds to unauthorized callers.

Example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/json
~~~

~~~json
{
  "code": "CAPACITY_EXCEEDED",
  "message": "System is busy. Please try again later.",
  "retryAfterSeconds": 15
}
~~~

Clients should back off with jitter, honor `Retry-After`, and avoid rapid retries. APIs must distinguish requests rejected prior to acceptance from tasks already accepted and processing.

## 17. Monitoring resources and detecting abuse

Measure by service, instance, endpoint, tenant, dependency, and job type:

**CPU**

- CPU usage, throttling, run queue, and CPU-bound processing duration.
- p50/p95/p99 latency by endpoint.
- Percentage of requests rejected by admission control.

**Memory**

- Heap, non-heap, direct memory, RSS, and container working set.
- Allocation rate, GC pauses, full GC counts, and OOM kills.
- Request/response sizes and queue payload bytes.

**Connections**

- Active/idle/pending connections in every pool.
- Connection acquisition wait times, connection timeouts, and leaks.
- DB query duration, transaction duration, lock waits, and sockets/file descriptors.

**Queues and workers**

- Queue depth, oldest message age, and enqueue/dequeue rates.
- Active workers, worker utilization, task duration, and rejection counts.
- Retries, dead-letters, cancellations, and job timeouts.

**Dependencies**

- Request rate, concurrency, latency, error rate, and retry amplification.
- Circuit breaker state, pending connection pool counts, and provider quotas.

Alert on meaningful trends and thresholds—for example, continuously growing queues while workers are saturated, rising DB pool pending counts, CPU throttling coinciding with p99 spikes, or one tenant occupying most workers. Do not alert only when CPU hits 100%; many incidents start with connection waits or queue age.

Logs need correlation ID, internal tenant ID, endpoint, operation ID, resource budget, and admission decision. Never log tokens, sensitive bodies, or full queue payloads. In metrics, avoid unbounded user IDs or object IDs as labels, since high cardinality can overload the monitoring system.

## 18. Testing limits and overload scenarios

Tests must confirm the system rejects promptly, releases resources, and recovers after spikes.

| Test type | Scenario | What to verify |
|---|---|---|
| Request boundary | Bodies just below, at, and above limit | Rejected before large allocations |
| Complexity | Page size, filters, depth, and batch above threshold | No oversized queries or object graphs created |
| CPU saturation | Multiple concurrent compute-heavy tasks | Admission control and dedicated pools work |
| Memory pressure | Large uploads, large responses, many parallel requests | No OOM; buffers/queues stay bounded |
| DB pool exhaustion | Slow held connections or heavy query bursts | Acquisition timeout and pending limits take effect |
| HTTP pool exhaustion | Slow or disconnecting dependencies | Pools do not grow unbounded; circuit breakers trip |
| Queue full | Producers faster than consumers | Queue stays within capacity; producers receive backpressure |
| Tenant fairness | Tenant A submits far more jobs than B | B retains its policy share of capacity |
| Retry storm | Dependency returns 5xx/timeouts | Retry budget, backoff, and jitter curb amplification |
| Cancellation | Client disconnects or deadline expires | Connections, permits, buffers, and temp files are released |
| Recovery | Stop spike and observe system | Queues drain, pools recover, and no orphan tasks remain |
| Replica scaling | Increase instance count | Total connections/workers stay within system-wide budget |

Load tests must run through the gateway and realistic dependencies or faithful mocks. In-process method benchmarks alone cannot prove connection, queue, and database limits behave properly.

## 19. Common design mistakes

1. **Rate limits only:** Low request counts can still consume massive resources per request.
2. **Unbounded queues:** Shifts overload into memory or storage exhaustion.
3. **Oversized connection pools:** Multiple replicas combined exceed database capacity.
4. **Holding DB connections during dependency calls:** Ties up connections while waiting on the network.
5. **Missing timeouts:** Requests and workers hold resources indefinitely.
6. **Multi-layer retries:** Actual call attempts grow exponentially.
7. **Single shared executor:** Heavy exports starve workers needed by lightweight requests.
8. **Container memory limits only:** Leaves bodies, queues, and allocations unchecked inside the app.
9. **Validating size only after deserialization:** Memory is already allocated before rejection.
10. **Ignoring total replica count:** Each instance looks safe individually, but aggregate pools overflow.
11. **No per-tenant limits:** One customer causes noisy-neighbor degradation.
12. **Returning 202 before durable enqueue:** Jobs can be lost after the API acknowledges acceptance.
13. **Ignoring cancellation:** Clients abandon requests while servers keep consuming resources.
14. **Monitoring CPU only:** Misses pool pending counts, queue age, memory pressure, and dependency latency.

## 20. Process for designing endpoint resource limits

For each endpoint or job:

1. Map the request path and list CPU, memory, DB connections, HTTP connections, queues, storage, and dependencies.
2. Set request size, item count, and complexity limits before heavy processing.
3. Estimate typical and worst-case cost for a single request/job.
4. Select appropriate rate limits, quotas, concurrency, queue capacity, and timeouts.
5. Sum total connections/workers across all replicas and background workloads.
6. Isolate pools/bulkheads by dependency or work type with distinct characteristics.
7. Design admission control, backpressure, and queue/pool-full behaviors.
8. Set retry budgets, circuit breakers, cancellation, and idempotency.
9. Apply per-tenant quotas and global ceilings against noisy neighbors.
10. Define graceful degradation and status codes/`Retry-After`.
11. Write load/chaos tests for saturation, pool exhaustion, queue full, and recovery.
12. Set up metrics, alerts, audits, and tune thresholds from real traffic.

## 21. Review checklist

- [ ] Every endpoint enforces input size and complexity limits.
- [ ] Page size, batch size, query depth, row count, and response size are capped.
- [ ] CPU-bound and I/O-bound workloads are classified and bounded appropriately.
- [ ] Memory, heap, direct buffers, caches, queue payloads, and temporary files have budgets.
- [ ] DB/HTTP connection pools define max size, acquisition timeouts, and metrics.
- [ ] Total connections are accounted for across all replicas, workers, and operational tasks.
- [ ] Concurrency limits exist system-wide, per dependency, and per tenant.
- [ ] Queues are bounded by count/bytes with backpressure and dead-letter policies.
- [ ] Timeouts/deadlines propagate across services; cancellation releases resources.
- [ ] Retry budgets, exponential backoff, jitter, circuit breakers, and idempotency are enforced.
- [ ] Admission control and graceful degradation never skip authorization/validation.
- [ ] Tenant quotas and global capacity ceilings prevent noisy neighbors.
- [ ] 429/413/503/504 and Retry-After accurately reflect system state.
- [ ] Load tests cover CPU, memory, connections, queues, tenant fairness, and recovery.
- [ ] Metrics/alerts track pending pools, queue age, OOMs, throttling, and dependency amplification.

CPU, memory, connection, and queue limits must be designed as an end-to-end budget across requests, services, dependencies, and workers. Request size limits stop oversized inputs; timeouts cap resource hold times; pools and concurrency limits regulate active work; bounded queues with backpressure pace ingestion; tenant quotas preserve fairness; metrics and load tests verify limits work in practice. When these layers work together, an API can shed excess load safely and keep service stable for other tenants.
