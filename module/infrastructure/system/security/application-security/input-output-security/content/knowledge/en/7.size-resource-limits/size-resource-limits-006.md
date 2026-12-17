# Timeouts, Memory Limits, and Concurrency Limits

## Objectives and Scope

An application can receive properly formatted data and still slow down, run out of memory, or tie up all workers if requests demand excessive work or spawn too many concurrent operations. Therefore, untrusted data controls must bound execution time, memory, and parallelism. These three limits reduce Denial of Service (DoS) risk, protect shared resources, and help systems recover when a dependency becomes slow or fails.

This lesson belongs to the **Size and Resource Limits** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides designing controls for untrusted data entering and exiting an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Timeout, memory, and concurrency controls complement validation: data may be syntactically valid yet still exceed the application's allowed resource budget, impacting APIs, file processing, logging, shells, or downstream services.

The three limit types answer three distinct questions:

- **Timeout limit**: how long is an operation allowed to run before being cancelled or terminated with an error?
- **Memory limit**: how much data may a single request, worker, or process retain in memory?
- **Concurrency limit**: how many operations may simultaneously use a resource?

No single value fits every application. Limits must be derived from SLAs, workload characteristics, deployment capacity, dependency latency, expected data sizes, and risk levels. Measure real loads, set budgets with headroom, monitor continuously, and adjust under control.

## 1. Why Resource Limits Are Needed

Requests can exhaust resources in several ways:

- Sending huge payloads, arrays with millions of elements, or deeply nested objects.
- Triggering unbounded queries, high-complexity regex, heavy input-processing algorithms, or CPU-intensive compression/decompression.
- Opening connections to slow services and holding workers, sockets, or connection pools for prolonged periods.
- Spawning thousands of concurrent tasks, each holding buffers, promises, threads, file handles, or database connections.
- Uploading small archives that expand into massive data, or sending images/documents that drive parsers to consume large memory.
- Letting requests queue without bounds when a dependency slows down, steadily inflating memory usage and latency.

Crucially, these limits interact with one another. Long timeouts let each task hold resources longer; high concurrency raises aggregate memory; overly low memory limits can cause the OS to kill workers; uncontrolled retries can multiply traffic to an already overloaded dependency.

For instance, if each request retains 8 MB of memory on average and the application permits 200 concurrent requests, temporary request memory alone can reach roughly 1.6 GB—excluding runtime overhead, caches, connection pools, and background components. This back-of-the-envelope calculation illustrates concurrency's impact; actual memory must be measured under representative load.

## 2. Timeouts: Limiting Processing Duration

Timeouts prevent operations from waiting indefinitely. Without timeouts, a hung network connection, slow query, or client that stops reading responses can tie up resources indefinitely. However, a timeout only works when enforced at the right layer and cancellation propagates to the underlying work.

### 2.1. Distinguishing Timeout Types

| Timeout Type | What It Limits | Application Example |
| --- | --- | --- |
| Connection timeout | Time to establish a connection to a dependency | TCP, TLS, or database connection. |
| Request/response timeout | Time waiting for a response or an HTTP request | Internal API or partner service call. |
| Read timeout | Time waiting for the next read data | Reading body from a socket or stream. |
| Write timeout | Time writing data to a socket | Sending a large request body or response. |
| Database statement timeout | Time a query is allowed to execute | Search, reporting, or update query. |
| Queue/job timeout | Time to process a message or background job | Document-processing worker or async task. |
| End-to-end deadline | Total time budget for the entire request | From receiving the request to returning the response. |

A timeout at one layer does not replace timeouts at others. For example, an HTTP client may hit a request timeout while the SQL query keeps running on the database after the client stops waiting. Configure limits at both the application and dependencies, and ensure queries or tasks are cancelled upon expiration when supported by the platform.

### 2.2. Using End-to-End Deadlines and Sub-Budgets

Establish an overall deadline for the request, then allocate sub-budgets to steps such as authentication, database queries, external calls, and response generation. Every step must know its remaining time rather than starting a fresh, unrelated timeout.

Illustrative example: an API has a 2-second total budget. After parsing and validating the request, the application allocates up to 500 ms for the primary query, 800 ms for downstream dependencies, and the remainder for logic/response. This is illustrative only; real figures depend on SLAs and latency distributions.

```text
Total deadline: 2,000 ms
  ├─ Parse + validation: max 100 ms
  ├─ Database: max 500 ms
  ├─ Auxiliary service: max 800 ms
  └─ Remaining logic + response: remaining budget
```

Do not stack independent timeouts such that total elapsed time exceeds the deadline. If a request has already spent 1.7 seconds, a downstream dependency call must not start with another 2-second timeout. Propagate deadlines or remaining time across layers and services.

### 2.3. Cancelling Work on Timeout

When a deadline expires, the system must stop or cease queuing additional work. Returning HTTP `504` while the query or background task keeps running still leaves resources tied up.

- Pass cancellation tokens or signals down to HTTP clients, database drivers, parsers, and workers where supported by APIs.
- Use database query cancellation/statement timeouts; verify the driver actually issues cancel commands.
- Check for cancellation inside long-running loops or application-controlled processing steps.
- When a client disconnects, consider cancelling work serving solely that request; do not cancel work already accepted and persisted as a durable job if the contract expects the job to continue.
- Close sockets, streams, file handles, and release locks in `finally`, `defer`, or equivalent resource management blocks.

Not every operation cancels instantaneously. Some libraries check cancellation only between steps; some queries require driver/database support. Identify real limits and avoid launching uncontrollable work on untrusted input.

TypeScript example illustrating signal propagation for an HTTP call:

```ts
async function loadProfile(userId: string, parentSignal: AbortSignal) {
  const remainingMs = getRemainingBudgetMs(parentSignal);
  if (remainingMs <= 0) throw deadlineExceeded();

  const signal = AbortSignal.any([
    parentSignal,
    AbortSignal.timeout(remainingMs)
  ]);

  const response = await fetch(buildProfileUrl(userId), { signal });
  if (!response.ok) throw dependencyError(response.status);
  return response.json();
}
```

`getRemainingBudgetMs`, `deadlineExceeded`, and `buildProfileUrl` are illustrative helper functions. In production applications, signals must derive from the request deadline and propagate throughout the call chain. If a runtime lacks `AbortSignal.any` or `AbortSignal.timeout`, use the platform's equivalent cancellation mechanism.

### 2.4. Timeouts, Retries, and Circuit Breakers

Retries improve resilience to transient errors, yet unbounded retries amplify load when a dependency is slow. If one request attempts three retries and each retry invokes multiple downstream services, total operations escalate rapidly.

A retry policy must:

- Retry only appropriate transient failures; never retry validation errors, authorization errors, or non-recoverable business errors.
- Cap retry attempts and total retry duration within the original deadline.
- Use exponential backoff with jitter so clients do not retry in lockstep.
- Retry only safe operations or those protected by idempotency keys/deduplication mechanisms.
- Respect `Retry-After` where appropriate and bound retries by the request deadline.
- Avoid retrying simultaneously across multiple layers without a shared budget; layered retries multiply call counts.

A circuit breaker temporarily halts calls to a dependency when error or timeout rates exceed thresholds, then probes recovery per policy. It avoids piling load onto a failing service. Circuit breakers, retries, and timeouts are complementary; configure them together so retries do not fire immediately while the breaker is open.

### 2.5. Endpoint-Specific Timeouts

Do not apply the same timeout to every request:

- Short interactive endpoints like reading a profile or toggling a flag typically require tight deadlines and fast responses.
- Large reports, exports, or document processing should move to background jobs with dedicated deadlines, status tracking, and cancellation mechanisms.
- Large uploads/downloads should use streaming and timeouts aligned with transfer rates, while bounding total duration or idle progress.
- WebSockets or long-lived connections need idle timeouts, heartbeats, and connection limits; short standard request timeouts do not fit.

Do not endlessly increase timeouts just to let a heavy request finish. If work is inherently long-running, architect it as a job with bounded resources, queues, and status observability.

## 3. Memory Limits: Bounding Memory Usage

Memory limits cap how much RAM a request, worker, container, or process may consume. When memory runs out, runtimes throw allocation errors, garbage collectors thrash continuously, containers get OOM-killed, or the entire service stops accepting new requests.

### 3.1. Layers of Memory Limits

Memory should be bounded across multiple layers:

| Layer | Example Limits | Purpose |
| --- | --- | --- |
| Request | Body size, field count, JSON depth, element count | Prevent a single request from claiming excessive memory. |
| File/stream | Upload size, buffers, chunk count, decompressed size | Prevent large files or archives from exhausting RAM/disk. |
| Worker/task | Records in flight, batch size, active data-holding tasks | Keep per-job consumption within budget. |
| Process/container | Heap, RSS, or container memory limit | Protect the host and co-located services. |
| Cache | Total capacity, TTL, and eviction policy | Prevent unbounded cache growth. |

Request limits do not replace process memory limits. A logic bug or library issue can retain unexpected objects even from a small body. Conversely, container memory limits do not prevent one request from consuming most of the RAM and starving sibling requests. Both local and aggregate limits are necessary.

### 3.2. Limiting Size Before Parsing

Check sizes early, before reading the entire body into RAM:

- Set maximum request body sizes at the reverse proxy/API gateway and application; do not rely solely on `Content-Length`, as requests may be chunked or carry untrusted headers.
- Limit individual field size, field count, array element count, and JSON depth.
- Reject payloads exceeding limits with appropriate errors, such as HTTP `413 Payload Too Large`.
- Limit multipart fields, file counts, per-file sizes, and total size.
- Choose streaming or incremental parser modes whenever possible; avoid reading full content and creating multiple in-memory copies.

Excessive JSON depth can trigger stack overflows or high CPU usage during parsing/validation. An array of many small elements can still instantiate millions of objects. Hence, bound bytes, node/element counts, and depth—not just total size.

### 3.3. Using Streaming and Backpressure

Streaming processes data chunk by chunk rather than loading entire payloads into memory. Backpressure lets a receiver signal a sender to slow down when downstream consumers cannot keep pace.

Upload example:

```text
Client
  │ streams chunks
  ▼
HTTP gateway (limits total bytes and rate)
  │
  ▼
Application stream (counts bytes, checks deadline)
  │ backpressure
  ▼
Storage/quarantine (writes chunks)
```

Do not buffer an entire stream merely to inspect file type. You can read a small header prefix for preliminary detection, then continue streaming into quarantine and run dedicated parsers/scanners per policy. If random access or decompression is needed, bound output size and process in an isolated environment.

Backpressure also matters when generating responses, proxying data, or writing logs. If a producer emits data faster than a consumer drains it, unbounded queues/buffers convert throughput mismatch into growing RAM. When downstream is slow, pause the producer, bound queues, or reject new work.

### 3.4. Handling Archives and Expanding Files

An archive bomb is a small compressed file that expands into massive data. Likewise, a file can cause image, PDF, XML, or office document parsers to build in-memory structures far larger than the file size.

When processing untrusted files:

- Limit compressed bytes, decompressed bytes, maximum compression ratio, entry count, and directory depth.
- Limit image pixel counts, canvas dimensions, page counts, object counts, and parse duration per file type.
- Block archive entries containing absolute paths, `..`, symlinks, or paths escaping the destination directory.
- Run parsing, rendering, or scanning in workers/containers with dedicated memory, CPU, and timeout limits.
- Avoid holding the original, decompressed, converted, and preview versions simultaneously when sequential or streamed processing works.
- Quarantine unverified content; publish or allow downloads only after all required checks complete.

Checking only client-declared file extensions or MIME types fails to bound parse cost. Determine actual formats using safe parsers and apply resource budgets to those parsers.

### 3.5. Caches and In-Memory Data Structures

Caches, maps, local session stores, and buffers must enforce capacity bounds and eviction policies. Never cache by client-supplied input keys without quotas; attackers can send endless unique keys to grow caches indefinitely.

- Set maximum entries or maximum bytes, TTL, and an eviction policy.
- Normalize keys per contract; limit key length and cardinality.
- Avoid retaining requests, responses, exceptions, or large objects inside closures, listeners, and queues after tasks finish.
- Release streams, file handles, transactions, and listeners across all error paths.
- Monitor heap, RSS, allocation rate, garbage collection, and OOM counts.

Memory leaks typically appear as steadily rising memory under stable traffic. By contrast, a memory spike can result from a single oversized request or batch. Distinguish the two via metrics broken down by process, worker, and task type.

## 4. Concurrency Limits: Bounding Parallel Execution

Concurrency is the number of tasks executing simultaneously. Unbounded concurrency can overload thread pools, event loops, database pools, outbound sockets, or auxiliary services. A system may handle one request swiftly in isolation yet collapse under thousands of simultaneous requests.

### 4.1. Distinguishing Concurrency, Rate, and Queues

- **Concurrency limit** caps the number of operations executing at the same time.
- **Rate limit** caps the number of operations over a time interval, such as requests per second or minute.
- **Queue limit** caps the number of tasks waiting to execute.

These three limits do not substitute for one another. Rate limits can allow bursts of concurrent arrivals; concurrency limits cap active simultaneous execution; queue limits prevent pending work from accumulating indefinitely.

| Mechanism | Example | When Exceeded |
| --- | --- | --- |
| Concurrency | Max 20 concurrent rendering tasks | Wait in a bounded queue or reject. |
| Rate | Max 60 requests/minute per API key | Return HTTP `429`, optionally with `Retry-After`. |
| Queue | Max 100 queued jobs | Reject new jobs or return overloaded status. |

### 4.2. Semaphores and Worker Pools

A semaphore limits how many tasks may hold a resource concurrently. A worker pool uses a fixed set of workers pulling jobs from a queue. These are two common patterns for controlling concurrency:

```text
Incoming jobs
    │
    ▼
Bounded queue (max Q jobs)
    │
    ▼
Worker pool (max N workers)
    │
    ▼
Dependency / CPU / file parser
```

When the queue is full, the system must have explicit behavior: reject, return an overload error, ask the client to retry later, or persist to a durable quota-bounded queue. Never hide overload behind an unbounded in-memory queue.

Pseudocode example for a semaphore:

```ts
const renderSlots = new Semaphore(4);

async function renderDocument(input: DocumentInput, signal: AbortSignal) {
  const release = await renderSlots.acquire({ signal, timeoutMs: 200 });
  try {
    return await renderWithLimits(input, {
      signal,
      timeoutMs: 5000,
      maxMemoryBytes: 128 * 1024 * 1024
    });
  } finally {
    release();
  }
}
```

`Semaphore`, `renderWithLimits`, and the parameters above are illustrative, not built-in TypeScript APIs. `acquire` must support cancellation when a request's deadline expires; `release` must always execute in `finally`, even if the parser throws or times out. Slot acquisition wait timeout and execution timeout are two separate budgets.

### 4.3. Dependency-Based Limits and Bulkheads

Do not share a single concurrency limit across the entire application. If a search service slows down, it must not consume all workers and block login or payment endpoints. Use bulkheads: partition pools, queues, and connections by dependency or workload class.

Resources that should be isolated when contention risks exist:

- Database connection pools and concurrent query counts.
- Each external HTTP service, with dedicated limits per host or API.
- CPU-bound parsers, image processing, exports, and encryption.
- Background workers segmented by job type and priority.
- Heavy tasks from one tenant or user to prevent noisy-neighbor impact on other tenants.

Set both global limits and per-group limits. Even if every group has its own pool, if the sum of workers exceeds machine capacity, those pools can still exhaust host resources. Account for total connections, threads, file descriptors, and memory.

### 4.4. Fairness Across Users and Tenants

Global limits protect the system overall, yet still allow one tenant to monopolize capacity. For multi-tenant APIs, consider quotas or concurrency limits per user, tenant, API key, and job class. Pair per-actor quotas with global caps so one group cannot starve others.

Policies must avoid creating unbounded keys or counters keyed by client-invented IDs. Key limits only on authenticated principals/keys, cap retained buckets, and set TTLs. For long-running tasks, persist ownership and quotas in durable queues.

### 4.5. Behavior Under Overload

When capacity is exhausted, the application must respond predictably:

- Return HTTP `429 Too Many Requests` for client/user-level limits when appropriate.
- Return HTTP `503 Service Unavailable` when the service temporarily cannot accept more work; optionally include `Retry-After`.
- Never hold connections and workers indefinitely merely waiting for a slot.
- Never return stack traces, internal diagnostics, or sensitive dependency states.
- Emit metrics on rejection counts, queue depth, wait times, and reasons.
- Maintain prioritization policies for health checks, administrative traffic, or recovery operations if required by architecture, while avoiding uncontrolled bypasses.

Never return `200 OK` when work has not been accepted or was dropped. For asynchronous job APIs, return a clear code and status—such as `202 Accepted` with a job ID—only once the job is durably stored and the system has committed to processing it.

## 5. Combining the Three Limits into a Resource Budget

Timeouts, memory, and concurrency must be designed together. Budgets can be defined per workload type:

| Workload Type | Timeout/Deadline | Memory | Concurrency/Queue |
| --- | --- | --- | --- |
| Short read API | Tight deadline per SLA | Bounded body/response and record counts | Concurrent request cap, DB pool |
| Search/reporting | Dedicated deadline; query statement timeout | Bounded page size and exported rows | Dedicated pool, bounded queue, or offload to background |
| File upload | Total duration and idle timeout | Streaming, max bytes, small buffers | Concurrent uploads per user and globally |
| File parse/conversion | Deadline per file type | Bounded parser, pixels/pages/archive expansion | Isolated worker pool, bounded queue |
| Background job | Job deadline and heartbeat | Memory limit per worker/job | Worker count and queue quota |

Illustrative example: a PDF conversion service can cap input file size, page count, parse duration, memory per worker, and concurrent workers. Limiting upload size alone without capping page count or concurrency still lets several medium-sized files exhaust memory.

### 5.1. Estimating Capacity

An initial estimate for request memory is:

\[M_{requests} \approx C \times M_{per\ request}\]

Where `C` is the number of concurrent requests in flight and `M_per request` is the average or appropriate percentile peak memory per request. Add baseline heap, caches, connection pools, buffers, workers, and headroom for spikes.

For a dependency, throughput roughly relates to concurrency and average processing time via Little's Law:

\[L = \lambda W\]

Where `L` is the average number of items in the system, `λ` is throughput, and `W` is average time spent in the system. When latency rises, in-flight work grows if arrival rate stays constant. This is why queues must be bounded and timeouts enforced.

Formulas provide initial estimates only. Measure p95/p99 latency, peak memory, CPU, queue wait time, connection counts, and error rates under representative load. Never choose concurrency solely from CPU core counts when workloads are I/O-bound or each job consumes substantial RAM.

### 5.2. Preventing Cascading Failures from Timeouts and Retries

When a dependency slows down, upstream requests wait longer, tying up connections and workers; queues grow; clients time out and retry; the dependency receives even more load. This feedback loop can trigger a cascading failure.

Reduce the risk by:

1. Enforcing end-to-end deadlines and per-dependency timeouts.
2. Limiting concurrency and queue depth at every boundary.
3. Cancelling work when callers no longer need results, where operations can cancel safely.
4. Applying bounded retries with backoff, jitter, and idempotency.
5. Using circuit breakers and bulkheads to isolate failing dependencies.
6. Failing fast on overload instead of piling up unprocessable work.

## 6. Resource Limits at Deployment Boundaries

Controls must be enforced across layers because each layer observes a different slice of the workload:

- **CDN/WAF/API gateway**: limit request rates, header/body sizes, connection counts, header/body read times, and abnormal traffic patterns.
- **Reverse proxy/web server**: limit request bodies, buffers, connections, idle timeouts, and response write times.
- **Application server**: limit concurrent requests, queues, thread/event-loop workloads, parsers, and deadlines.
- **Database**: connection pools, statement timeouts, transaction timeouts, query/resource governors, and result limits.
- **Message broker/worker**: queue quotas, consumer counts, prefetch, job timeouts, retry/dead-letter policies, and payload limits.
- **Container/orchestrator/OS**: memory/CPU quotas, processes/threads, file descriptors, ephemeral storage, and restart policies.

Do not rely on a single layer. The gateway may cap bodies while background workers still pull malicious jobs from a queue; a container memory limit does not stop an internal queue from growing unbounded; database statement timeouts do not eliminate the need for application deadlines and cancellation handling.

## 7. Observability and Operations

Limits are only effective when measured and operated properly. Monitor:

- Request duration p50/p95/p99, timeout counts, and cancellation rates.
- In-flight requests, active slots, queued tasks, and queue wait times.
- Heap, RSS/container memory, allocation rates, garbage collection pauses, and OOM events.
- CPU, event-loop lag, thread pool saturation, and file descriptor/socket counts.
- Active database connections, pool wait times, query durations, and statement timeouts.
- Dependency latency/errors, retry counts, circuit breaker states, and HTTP `429`/`503` responses.
- Upload bytes, decompressed bytes, page/pixel/entry counts, and parse duration per file type.

Use metrics with controlled labels such as endpoint, job type, and dependency. Avoid high-cardinality labels like user ID, tenant ID, full URL, or arbitrary input; those can cause the observability system itself to run out of memory. Detailed identifiers belong in structured logs with proper access controls and redaction.

Timeout and overload logs need enough context for investigation without recording tokens, cookies, file contents, personal data, or sensitive payloads. Return stable errors to clients while keeping technical details in internal telemetry.

### 7.1. Configuring and Changing Limits

Store limits under controlled configuration specifying clear units, scope, and defaults. Names like `request_timeout_ms`, `max_body_bytes`, `max_json_depth`, and `max_concurrent_exports` are far easier to review than unitless numbers.

When changing limits:

- Assess impact on peak memory, CPU, latency, dependencies, and cost.
- Roll out by environment or canary when appropriate; monitor OOMs, queues, and timeouts afterward.
- Never allow clients to pass timeout, memory, or concurrency values directly for server enforcement.
- Maintain hard server-side maximums so a configuration mistake cannot open unbounded limits.
- Record who changed what, why, and how to roll back.

Do not reflexively increase concurrency or memory endlessly when queues grow. Doing so often shifts bottlenecks from the application onto databases or dependencies. Identify the bottleneck first, then tune one limit with measurement.

## 8. Bounded Processing Flow Example

Suppose an endpoint accepts requests to generate a preview for a user-uploaded document. A controlled design works as follows:

```text
1. Gateway checks request size, upload speed, and idle timeout.
2. Application authenticates actor, checks quota and metadata schema.
3. Content streams into quarantine; total bytes are counted and aborted if exceeded.
4. File enters a bounded queue; if the queue is full, intake is rejected.
5. Worker pool runs the parser inside a container with dedicated CPU, memory, and deadline.
6. Parser bounds page/pixel/entry counts and checks for cancellation.
7. Output is stored after validation; response returns only the job ID/required status.
8. Metrics record duration, peak memory, queue wait, and outcome without logging secrets.
```

In this design, accepting an upload does not immediately invoke the parser on the request thread. Bounded queues prevent uncontrolled buildup; isolated workers contain the blast radius of malformed files; deadlines and cancellation prevent holding resources after expiration.

## 9. Common Design Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| No timeout on outbound calls | Workers/sockets held indefinitely when dependencies hang. | Connection/read/request timeouts and end-to-end deadlines. |
| Returning `504` without cancelling work | Queries or tasks keep running and consuming resources. | Propagate cancellation and configure dependency timeouts. |
| Unbounded retries or multi-layer retries | Amplifies load and triggers cascading failures. | Bound retries within deadline, use backoff, jitter, and idempotency. |
| Buffering entire uploads in RAM | One large file or concurrent uploads exhaust memory. | Byte limits, streaming, and backpressure. |
| Limiting only compressed archive size | Archive bombs generate massive decompressed outputs. | Bound decompressed bytes, entries, ratio, and parse duration. |
| Unbounded queues | Pending work piles up and heap grows steadily. | Bounded queues, quotas, and early rejection. |
| No per-dependency concurrency caps | One slow service exhausts all connections/workers. | Semaphores, separate pools, and bulkheads. |
| Rate limits only | Bursts can still spawn excessive concurrency or huge queues. | Combine rate, concurrency, and queue limits. |
| Relying solely on container memory limits | One request can degrade the whole process before OOM-kill. | Per-request/per-worker budgets plus aggregate limits. |
| Using arbitrary IDs as metric labels | High cardinality exhausts monitoring system memory. | Use finite labels; record detailed IDs in controlled logs. |

## 10. Testing and Review Checklist

Limit tests must verify normal behavior, exceedance cases, and recovery after load subsides. A review checklist:

- [ ] End-to-end request deadlines and appropriate timeouts exist for connect/read/write, database statements, and background jobs.
- [ ] Deadlines or cancellation propagate to child calls; cancellable work halts on expiration.
- [ ] Retries are bounded with backoff/jitter, idempotency, and fit inside the original time budget.
- [ ] Bodies, headers, JSON depth, element counts, multipart payloads, and uploads have explicit limits at gateway and application.
- [ ] Parsers/file processors enforce memory, CPU, time, page/pixel/entry count, and decompressed size limits.
- [ ] Large data is streamed where appropriate; buffers and queues have backpressure/bounds.
- [ ] Caches, sessions, queues, and in-memory structures enforce quotas, TTLs, or eviction.
- [ ] Concurrency is bounded per endpoint, dependency, worker pool, and system-wide.
- [ ] Dedicated rate limits and queue limits exist; `429`/`503` or job rejection behaviors are defined.
- [ ] Fair per-user/tenant quotas exist where needed alongside global caps.
- [ ] Database pools, outbound connections, threads/event loops, and file descriptors are monitored.
- [ ] Metrics avoid high-cardinality arbitrary inputs as labels; logs omit secrets.
- [ ] Tests cover concurrent load, slow dependencies, client disconnects, full queues, oversized payloads, archive bombs, and worker OOMs.
- [ ] After overload ends, queues and latency return to normal without requiring manual restarts outside policy.

During load tests, ramp traffic gradually to observe saturation points rather than jumping straight to extreme loads. Track p95/p99 latency, peak memory, queue depth, and error rates. Simulate slow or unreachable dependencies; confirm timeouts, circuit breakers, and bulkheads activate. Send limit-exceeding payloads to confirm requests reject before consuming significant resources. Verify workers are freed after timeouts and concurrency slots are returned even when exceptions occur.

## Conclusion

Timeouts, memory limits, and concurrency limits form three complementary control layers protecting applications against untrusted workloads and dependency failures. End-to-end deadlines paired with cancellation limit how long resources are held; body limits, streaming, backpressure, and memory budgets control data in RAM; semaphores, worker pools, and bounded queues regulate active and pending work. Combining them with rate limits, budgeted retries, bulkheads, quotas, and telemetry enables systems to shed excess load gracefully instead of letting overload escalate into a service-wide outage.
