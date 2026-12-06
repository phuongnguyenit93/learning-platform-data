# Building a Time Budget for Connection, Processing, and the Entire Operation

An API can be fast in a development environment yet frequently time out when passing through the network, gateway, authentication layer, database, and dependent services. The cause is not necessarily a single slow handler function. Each layer can independently set timeouts, retries, wait on a connection pool, or queue requests; therefore, **the time from when the client starts until it receives the full response** can be much longer than the backend handler's own execution time.

Suppose a sales application wants users to wait at most **5 seconds** to confirm an order. If the client, gateway, Orders Service, and Inventory Service all set a 10-second timeout without coordination, the system **cannot guarantee** the call completes within 5 seconds. If the gateway closes the connection while the backend still persists the order, the client may also mistakenly assume the transaction failed and resend it.

We need to build a **time budget** for the entire journey: an intentional overall wait limit, component-level limits, reserve time, a mechanism to propagate the deadline across each hop, a retry policy, and a way to interpret **uncertain outcomes** when a request has side effects.

The lesson **"Building a Time Budget for Connection, Processing, and the Entire Operation"** belongs to the **Reliability and Failure Handling** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The content approaches timeouts and deadlines as **part of the API communication contract** — tied to the HTTP request–response model, security, reliability, performance, and cross-system integration — rather than just a few configuration numbers.

After this lesson, you should be able to:

1. Distinguish between **latency**, **timeout**, **deadline**, **remaining budget**, **SLO**, and business deadlines.
2. Identify the phases of DNS, TCP, TLS, sending the body, gateway, queue, handler, DB, downstream calls, and downloading the response.
3. Design an overall budget and allocate it by remaining time rather than resetting timeouts at each layer.
4. Calculate the cost of fan-out, retries, backoff, reconnections, and queued work.
5. Properly handle timeouts, cancellation, rollbacks, and transaction states that may have already committed.
6. Design asynchronous APIs, telemetry, HTTP errors, and cross-layer testing.

## 1. "5-Second Timeout" Is an Incomplete Statement

Before writing configuration, you need to answer:

- **Who** sets the limit: client, gateway, service, database, or worker?
- **When does it start counting:** before DNS, after connecting, when the full body arrives, or when entering the handler?
- **When does it stop:** at the status line, the first byte, or when the full body is downloaded?
- **Scope:** a single attempt, a single RPC, all retries, or a multi-minute workflow?
- **Behavior on expiration:** stop waiting, cancel the operation, return an HTTP error, roll back, or continue in the background?
- **Certainty:** can the client know whether the transaction happened or not?

A clearer statement:

> The client spends at most 5 seconds on the synchronous call from the start of the operation. All attempts stay within this deadline. The gateway and backend use the remaining time after subtracting the necessary reserve. If the response does not arrive in time for a write operation, the client reconciles using the idempotency key or status resource, without assuming it was not written.

The numbers here are **design examples only**, not standard HTTP time limits.

### Key Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **Latency** | Actual elapsed time | Request completes in 740 ms |
| **Timeout** | Maximum wait for an operation or layer | Connect timeout 500 ms |
| **Deadline** | Final point in time for a scope of work | Stop waiting within 5 seconds |
| **Remaining budget** | Time remaining until the deadline | After 1.5 seconds, 3.5 seconds remain |
| **Per-attempt timeout** | Wait limit for an individual attempt | Each attempt at most 800 ms |
| **End-to-end deadline** | Limit for the entire call including retries | Total no more than 5 seconds under the control mechanism |
| **Idle timeout** | Inactivity limit between events/bytes | No new bytes received for 20 seconds |
| **SLO** | Quality target over an evaluation window | 99% of read requests below the set threshold |
| **Job deadline** | Time limit for work that may run after the HTTP request | Export job completes within the published window |

**Timeout is a mechanism to stop waiting; deadline is a coordination boundary; SLO is a quality target.** These three terms should not be used interchangeably.

## 2. Breaking Down the Timeline from the Client's Perspective

Consider an order creation call:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Idempotency-Key: create-order-7821

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

A typical journey includes:

~~~mermaid
flowchart LR
    A["DNS / connection pool"] --> B["TCP / TLS if needed"]
    B --> C["Send request body"]
    C --> D["Gateway / auth / route"]
    D --> E["Queue / admission"]
    E --> F["Orders handler"]
    F --> G["Inventory / DB"]
    G --> H["Commit + response"]
    H --> I["Client receives full body"]
~~~

Steps may overlap: HTTP/2 reuses connections and multiplexes; streaming uploads may be processed before the entire body arrives; some downstream calls run in parallel. Still, the diagram is useful to remind us that **request latency does not equal handler duration alone**.

Example of a request completing in 2,470 ms:

| Stage on the illustrative execution path | Time |
| --- | ---: |
| Acquire connection + TCP/TLS setup | 180 ms |
| Send request | 80 ms |
| Gateway auth/routing | 70 ms |
| Backend queue | 260 ms |
| Orders logic and data reads | 380 ms |
| Inventory/DB on the critical path | 1,100 ms |
| Commit/serialize/receive response | 400 ms |
| **Total** | **2,470 ms** |

The table assumes **non-overlapping** phases for illustration. When there is fan-out, calculate the critical path rather than summing every individually recorded span.

### Why does the handler measure 300 ms while the client waits several seconds?

The discrepancy may lie in DNS, TLS, connection pool, gateway, network, queueing, DB locks, body transfer, or response buffering. A single service's dashboard cannot represent the end-to-end experience if other phases are not measured.

## 3. One Total Budget, Multiple Portions for Different Work

With **5,000 ms** for a call, a projected allocation:

| Component | Reference budget |
| --- | ---: |
| DNS/connection/TLS/pool | 500 ms |
| Upload + gateway | 350 ms |
| Queue/admission | 300 ms |
| Auth, data validation, and Orders reads | 700 ms |
| Downstream on the critical path | 1,700 ms |
| Commit and response creation | 750 ms |
| Response transmission and reserve | 700 ms |
| **Total** | **5,000 ms** |

**This is a projected budget, not seven self-resetting clocks.** A fast stage can yield time to a slow stage, provided total budget remains and each operation's safety cap is not exceeded.

Example:

~~~text
Total deadline:                              5,000 ms
Used for connection, gateway:                  900 ms
Remaining:                                   4,100 ms
Queue + data reads used additionally:          800 ms
Remaining:                                   3,300 ms
Hold reserve for commit/response:              400 ms
Max usable budget for downstream:            2,900 ms
~~~

### Organizing Formula

With total budget `B`, elapsed time `E`, and reserve `R`:

~~~text
remaining = max(0, B - E)
usable_for_next_step = max(0, remaining - R)
~~~

You do not necessarily set every timeout to exactly `usable_for_next_step`. An RPC has its own smaller cap to avoid holding resources for too long.

### Where Is Reserve Important?

Reserve may be needed for:

- Completing the transaction or recording processing state.
- Serializing, sending the response, and passing through the gateway.
- Cleanup/cancellation when appropriate.
- Returning a structured response instead of abruptly cutting the connection.
- Recording idempotency and correlation.

Reserve **does not guarantee** rollback of side effects already sent externally.

## 4. Deadlines Must Cross Layers, Not Reset at Every Hop

An error-prone configuration:

~~~text
Client total timeout:           5 s
Gateway upstream timeout:       5 s
Orders RPC timeout:             5 s
Inventory per-attempt timeout:  5 s
Inventory retries:              3
~~~

If Orders retries Inventory three times sequentially, just one dependent branch can far exceed the client deadline. Once the client has given up, the backend can still generate additional load.

Design direction:

~~~text
Client end-to-end deadline: 5 s
    ↓  subtract elapsed time and reserve
Gateway upstream budget: <= remaining time
    ↓
Orders processing budget: <= remaining time
    ↓
Inventory attempt: <= min(per-attempt cap, remaining - reserve)
~~~

**Each hop must compute remaining time from the same deadline intent**, not grant a brand-new 5 seconds.

A system cannot promise every process stops to the exact millisecond when the deadline arrives: kernel scheduling, GC pauses, the network, and dependencies that do not support cancellation can still cause delays. The contract should describe **when a component stops waiting, how it reports it, and the SLO**, without claiming instant rollback.

## 5. How Do SLO, Percentile, and Timeout Differ?

Example SLO:

~~~text
99% of valid GET /v1/orders/{id}
complete response within 800 ms
measured at the public gateway
over the published evaluation window.
~~~

This is only an **example**, not a real product's SLO. To use it, you must specify:

- Is the denominator all requests or only valid requests?
- Measured at the client, gateway, or handler?
- Counted to TTFB or full body?
- Does it include cold connections?
- Are percentiles computed per region or across all regions?
- Which metrics count timeouts and errors?

### Understanding p50, p95, p99

If `p99 = 1.6 s`, most samples in the measured set are below or around that threshold, but there is still a **slower tail**. p99 is not a guaranteed maximum time. Setting a timeout too low cuts off many valid requests; setting it too high holds resources and increases tail latency under heavy load.

Choosing a timeout should consider **latency distribution, false-timeout cost, load, network, operation type, and retry/response budget**. Do not take a single p95 number and apply it unconditionally to every route.

### Error Budget vs. Time Budget

- **Time budget:** remaining milliseconds for a call/job.
- **SLO error budget:** allowed count/rate of quality violations within a measurement window.

The two "budgets" have different units and meanings. Having remaining SLO error budget does not allow a request to arbitrarily exceed its designated deadline.

## 6. Connection Budget: DNS, Pool, TCP, and TLS

A fresh HTTP client call may require:

~~~text
Resolve hostname
  → wait for connection in pool or create socket
  → TCP connect
  → TLS handshake
  → send headers/body
  → wait for response headers/body
~~~

Actual conditions depend on the library and protocol:

| Phase | Can be slow due to | What to do |
| --- | --- | --- |
| DNS resolution | Resolver, cache miss, DNS timeout | Measure DNS separately when the library supports it |
| Pool acquisition | Exhausted slots, connection leak | Limit pool wait time and monitor saturation |
| TCP connect | Network, backlog, packet loss | Explicit connect timeout |
| TLS handshake | Certificate, network, negotiation | Verify timeouts suitable for the stack |
| Request write | Large body, receiver not reading fast enough | Write limit/backpressure |
| Response read | Slow upstream or idle stream | Distinguish read/idle from total |
| Whole request | Sum of all phases and retries | End-to-end deadline |

**Connect timeout does not automatically include all of DNS and TLS in every library.** Read the timeout semantics of the HTTP client you are using, especially when connections are reused.

### Cold and Warm Connections

With HTTP keep-alive, HTTP/2, or HTTP/3, requests can reuse an existing connection without a new handshake. Latency on a warm connection can be much lower. Testing only with a warm connection can miss cold starts, pool waits, and timeouts caused by dead connections.

## 7. Connection Pool Wait Is Also Part of User Wait Time

Suppose:

~~~text
Pool only has 20 connections
20 requests are holding all slots
The 21st request waits 1,200 ms
Actual backend processing is only 150 ms
→ Total at least ~1,350 ms, excluding other steps
~~~

The backend may not even see the request during the first 1.2 seconds; therefore, the backend dashboard cannot explain the latency measured by the client.

You should not solve this by increasing the connection pool infinitely, because upstream services and databases also have limits. Measure **pool acquisition wait, connections in use, pending count, timeouts, and leaks**.

### Keep-Alive Connections Dying Between Calls

An idle connection may be closed by a proxy; the client reuses it and gets a reset. Use an HTTP client with proper pool management, detect broken connections, and only retry safely. For a POST with side effects, a connection reset **does not guarantee** the backend never received the request; if bytes were sent, the outcome must be treated as potentially undetermined.

## 8. Upload, Download, TTFB, and Streaming

A simplified formula:

~~~text
T_total ≈ T_connect + T_upload + T_server + T_download
~~~

Phases can overlap with streaming, but the formula clarifies why fast response headers do not prove the full data has been received.

- **TTFB:** until the first response byte at the measurement point.
- **Download duration:** time to receive the full body.
- **Total elapsed:** from when the client starts until the required result is ready.

### Read Timeout Is Sometimes Only an Idle Timeout

If `read_timeout = 2s` is configured, a server sending one byte per second can hold the connection open for a long time without triggering the *per-read inactivity timeout* of some libraries. When you need to limit the entire download, you must have an independent **total deadline**.

### Streaming APIs Need Multiple Timeout Types

For SSE, gRPC streaming, WebSockets, or long file downloads:

- Handshake/setup deadline.
- Idle timeout and heartbeat.
- Session lifetime if applicable.
- Transfer deadline or throughput floor per use case.
- Cancellation/reconnection.
- Cursor/range/resume to continue if supported.

**A heartbeat only proves the transport channel is still active under certain conditions; it does not mean business work is progressing.**

## 9. Queue Wait Is Part of the Budget, Even Before the Handler Runs

Queues can appear before the gateway handler, in thread pools, before a DB connection, or before an execution worker.

~~~text
Under low load:
  queue = 20 ms, processing = 180 ms → total ≈ 200 ms

Under overload:
  queue = 3,000 ms, processing = 200 ms → total ≈ 3,200 ms
~~~

It is the same 200 ms handler, yet the user experience has become terrible. Measure **queue age, admission latency, concurrent work, and rejected count**.

### Do Not Start Work Without Enough Remaining Budget

If a request has waited too long and only has 80 ms left when its turn arrives, while the operation minimally needs 500 ms, the service can reject early or use a published job mechanism. Starting a multi-step write operation when it cannot return a result within the deadline easily increases **orphan work**.

Time estimates are only estimates; the server needs to combine business risk, processing capacity, and policy when deciding to fail fast.

## 10. Database Query, Lock, Transaction, and Commit Have Different Timings

An operation may consist of:

~~~text
Validate → authorization → SELECT
→ Inventory RPC → UPDATE
→ COMMIT → outbox/event → response
~~~

Timings to monitor:

| Item | Meaning |
| --- | --- |
| DB connection wait | Waiting to be granted a connection |
| Lock wait | Waiting for a resource held by another transaction |
| Query duration | Statement execution time |
| Transaction duration | From transaction start to end |
| Commit latency | Time to complete the commit |
| Serialization conflict retry | Cost of rerunning a transaction when needed |
| External side effect | Calling a partner/queue outside the DB transaction boundary |

### Deadline Expiring During Commit

Never assume an HTTP timeout or socket close rolls back the database. The transaction may have committed while the response was not sent. Cancellation can stop an unfinished statement; it cannot automatically undo an external payment already processed.

A conditional update statement:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'ready'
  AND version = :expected_version;
~~~

The condition helps avoid writing over stale state; **idempotency and transaction management** are still needed when there are retries and distributed side effects.

## 11. Sequential vs. Parallel Fan-Out Yields Different Critical Paths

Suppose Orders needs to call three services:

~~~text
Pricing          400 ms
Inventory        700 ms
Shipping quote   500 ms
~~~

- **Sequential:** at least ~1,600 ms on the critical path, excluding overhead.
- **Independent parallel:** at least ~700 ms, plus coordination/overhead.

~~~mermaid
flowchart LR
    O["Orders"] --> P["Pricing 400ms"]
    O --> I["Inventory 700ms"]
    O --> S["Shipping 500ms"]
    P --> J["Join"]
    I --> J
    S --> J
    J --> R["Response"]
~~~

Do not sum three parallel spans and call that the end-to-end latency. However, parallel fan-out consumes more connections and downstream load, which can increase tail latency or let one slow dependency block the entire join.

**Do not parallelize side effects that have mandatory business ordering** just to reduce latency. Many write operations require explicit transactions/sagas/compensation and must not be executed arbitrarily.

## 12. Propagating Remaining Budget Across Hops

A policy pattern:

~~~text
Client deadline D
  ↓
Gateway sets limit <= remaining(D) - edge reserve
  ↓
Orders sets limit <= remaining - response reserve
  ↓
Inventory attempt <= min(local cap, remaining - reserve)
~~~

### Relative Timeout vs. Absolute Deadline

**Relative:** internal message carries `remainingBudgetMs = 1800`. The receiver starts counting upon receipt; must account for the value becoming stale due to transit time.

**Absolute:** message carries `deadlineUtc = 2026-11-27T10:00:05Z`. The receiving host can calculate against current time, but must consider clock skew and time synchronization.

There is no single optimal method for every infrastructure. If using a framework with standard deadline propagation, follow the framework's semantics rather than inventing multiple conflicting custom headers.

### Safety Rules

- Within a process, use a **monotonic clock** to measure elapsed time.
- Across hops, choose a deadline propagation protocol with clear units and clock model.
- Receiver applies **min(local cap, caller remaining)** and subtracts reserve.
- Do not let a public client raise server caps via arbitrary headers.
- If remaining time is insufficient for useful work, reject or redirect in a controlled manner.
- Do not allow a negative or expired deadline to silently turn into a long default timeout.

## 13. Retries Also Consume the Time Budget

Suppose **2,800 ms** is available for Inventory after subtracting other portions:

| Step | Illustrative budget |
| --- | ---: |
| Attempt 1 | 800 ms |
| Backoff 1 | 150 ms |
| Attempt 2 | 800 ms |
| Backoff 2 | 250 ms |
| Attempt 3 | 650 ms |
| Reserve | 150 ms |
| **Total** | **2,800 ms** |

This is an illustrative upper-bound allocation when attempts consume their full quota. At runtime, **recompute remaining** after each attempt; do not re-grant 2.8 seconds in a loop.

### Preconditions Before Retrying

1. The error type is recoverable.
2. The operation is safe to resend according to HTTP and **business intent**.
3. Deadline, attempt budget, and backoff budget remain.
4. Jitter/backoff is applied and `Retry-After` is respected when appropriate.
5. No rate limit or circuit breaker policy blocks sending.
6. A reconciliation path exists if the previous attempt may have committed.
7. Multiple layers are not simultaneously retrying and inflating request counts.

A retry when 100 ms remains while an attempt minimally needs 300 ms is rarely useful; stop according to policy rather than forcing a send.

## 14. Retry Amplification: Multiple Layers Can Multiply Load

Suppose:

~~~text
Client max 3 attempts
Gateway max 3 upstream attempts per client attempt
Orders max 3 Inventory attempts per call

Extreme case: 3 × 3 × 3 = 27 Inventory attempts
~~~

This is a **theoretical bound in a hypothetical scenario**, not what always happens. It shows how uncoordinated retries can overload an already overloaded service further.

### Assigning Retry Responsibility

- The client may retry safe GETs within budget and according to status/error.
- The gateway may retry certain connection errors before sending the request, but must be cautious once the body is forwarded.
- The backend understands idempotency and downstream side effects, and can own business retries.
- There should be **one primary layer responsible for retries** per error type, or at least one coordinated total budget.
- Observe total attempts, combine backoff with jitter, and limit concurrency.

### Hedging Is Not a Free Retry

A hedged request sends an additional parallel attempt when the first attempt is slow to reduce tail latency. This increases load and risks multiplying side effects; only consider it when the operation is safe/idempotent, shares a common budget, and downstream costs are understood.

## 15. Timeout After Commit: HTTP and Business Outcomes Can Differ

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Database
    C->>G: POST /orders + Idempotency-Key K
    G->>O: Forward
    O->>D: Insert order + COMMIT
    D-->>O: COMMIT succeeds
    Note over G: Gateway wait for upstream expires
    G-->>C: 504 Gateway Timeout
    O--xG: 201 Created arrives too late
    C->>G: Reconcile or retry with same K
    G->>O: Look up result per contract
    O-->>G: Recorded result
    G-->>C: Verified response
~~~

**`504 Gateway Timeout` does not prove the order was not created.** The gateway only knows it did not receive a response in time. The client experiences a communication error, while the backend may have succeeded.

### Idempotency Contract Details to Clarify

- Which principal, tenant, operation, or resource the key is scoped to.
- What result is returned for the same key and equivalent payload.
- How the same key with a different payload will be rejected.
- TTL of the key and the stored result record.
- How concurrent requests with the same key are synchronized.
- Whether payment/inventory partners apply an equivalent mechanism.
- How the client looks up the result if it did not receive the initial response.

`Idempotency-Key` is an **application convention**; it has no effect unless the server implements proper deduplication where side effects are created.

### The UI Should Not Draw the Wrong Conclusion

When timing out after a write POST, instead of displaying "Order creation failed," the client can inform the user: **"Could not verify outcome; checking status."** This is more accurate when the actual result is uncertain.

## 16. Timeout, Cancellation, and Rollback Are Three Different Mechanisms

| Mechanism | Effect | What must not be inferred |
| --- | --- | --- |
| **Timeout** | A component stops waiting after a limit | Work on the other side has stopped |
| **Cancellation** | Sends a signal requesting a stop | Dependency has successfully aborted |
| **Rollback** | Reverses changes within a supported transaction scope | External side effects are also undone |

The client closing the socket may cause the backend to receive cancellation, yet the backend may already be committing to the DB or calling a third party. When cancellation is appropriate, you should:

- Stop reads/computations that are no longer useful.
- Release resources and connections in a controlled manner.
- Finish/roll back the transaction according to actual semantics.
- Avoid leaving orphan work running indefinitely.
- Record what happened for reconciliation if needed.
- Never fabricate a "cancelled" status when the dependency has not confirmed it.

Work that has become a **background job with its own lifecycle** is not automatically cancelled when the HTTP request that created the job ends. A separate job-cancellation contract is needed if the product requires it.

## 17. Distinguishing HTTP 408, 429, 503, 504, and Client-Side Timeouts

Not every "waited too long" situation returns the same HTTP status.

| Situation | Possible status/outcome | Semantics |
| --- | --- | --- |
| Server did not receive complete request in time | `408 Request Timeout` | Issue during request reception phase |
| Gateway did not receive upstream response in time | `504 Gateway Timeout` | Uncertain whether backend side effects occurred |
| Service overloaded, temporarily unavailable | `503 Service Unavailable` | May reject early and guide retry |
| Caller exceeded rate limit | `429 Too Many Requests` | Rate or request volume limit per policy |
| Gateway received invalid response from upstream | `502 Bad Gateway` | Different from timing out waiting for upstream |
| Backend encountered an unexpected error | `500 Internal Server Error` | Should not be used generically for every timeout |
| Client hit DNS/socket/read timeout | **May have no HTTP response** | Client-side transport error |
| Job accepted to run later | `202 Accepted` | Acceptance only, not completion |

**`408` is not a generic name for a slow handler.** The HTTP status reflects the cause at the layer emitting the response. In integrations with multiple proxies, you must know whether the response was generated by the gateway or the backend.

Example of a service proactively rejecting due to overload:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/service-overloaded",
  "title": "Service temporarily overloaded",
  "status": 503
}
~~~

`Retry-After: 15` indicates 15 seconds in this example, though not every `503` or `429` includes this header. Retries still need to be safe by operation, idempotency, deadline, and attempt budget.

If the client has not received an HTTP response, the SDK must not fabricate `status=504` as if the gateway sent it. A distinct `transport_timeout` or `connection_error` branch is needed.

## 18. Fail Fast, Admission Control, and Backpressure

During overload, if the server keeps accepting requests into an unbounded queue, every request may wait a long time and then time out. This ties up connections, threads, and memory, pushing even completable requests into failure.

~~~mermaid
flowchart TD
    A["Request arrives"] --> B{"Queue/concurrency capacity available?"}
    B -->|"No"| C["Reject early per policy"]
    B -->|"Yes"| D{"Useful time remaining?"}
    D -->|"No"| E["Do not start expensive work"]
    D -->|"Yes"| F["Execute with remaining deadline"]
    F --> G["Actual outcome + telemetry"]
~~~

Techniques:

- **Bounded queue** prevents requests from waiting indefinitely.
- **Concurrency limit** caps the number of in-flight tasks.
- **Backpressure** signals producers that consumers cannot keep up.
- **Circuit breaker** avoids continuing to overload a persistently failing dependency.
- **Load shedding** proactively drops excess requests based on controlled priority.
- **Bulkhead** isolates resources for batch vs. critical operations.
- **Retry budget** blocks multi-layer retry storms.

Early rejection can return `503` or an appropriate status for the cause. **Never return `200` for unfinished work, nor pretend it failed if it already caused side effects requiring reconciliation.**

## 19. Long Tasks Need Their Own Budget After HTTP Returns

A data export report taking 2 minutes does not fit an HTTP connection where the UI only wants to wait 5 seconds. Use an asynchronous job:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant Q as Queue
    participant W as Worker
    C->>A: POST /v1/export-jobs
    A->>Q: Persist and enqueue job
    A-->>C: 202 Accepted + jobId
    Q->>W: Dispatch work
    W->>W: Process within job deadline
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=running
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=completed
~~~

Distinguish:

| Budget type | Scope | Example |
| --- | --- | --- |
| **HTTP acceptance budget** | Authenticate, validate, persist job, and return URI | 5 seconds |
| **Job completion budget** | Queue, worker, retries, and produce result | 10 minutes |

`202 Accepted` does not guarantee the job will succeed. The client needs a status-reading API, while the worker needs a deadline, retry budget, idempotency, terminal states, and auditing. A successful job-status GET can return `200 OK` even when `status=failed`.

Do not store user bearer tokens in a long-lived queue without a secure mechanism. Workers can use workload identity and verified business context according to the contract.

## 20. Business Deadlines Are Not Request Timeouts

Some deadlines belong to the business domain:

- An inventory hold is only valid for 15 minutes.
- Payment must complete before checkout expires.
- Data export requests must be processed within the published SLA window.
- Order approval must finish before warehouse cutoff time.

Separate:

| Layer | Scope | Example |
| --- | --- | --- |
| HTTP request | Waiting for one response | 5 seconds |
| Job/workflow | Multiple steps and retries | 10 minutes |
| Business deadline | Point at which the task still has value | Before inventory hold expires |

An HTTP request can time out yet the task was accepted and remains valid. Conversely, a successful `202` does not prove the job will meet the business deadline. The contract must specify when conditions are checked and how expiration is represented.

## 21. Each Operation Has Its Own Budget Profile

| Operation | Characteristics | Design direction |
| --- | --- | --- |
| `GET /orders/{id}` | Small read | Short deadline, cache if safe |
| `GET /orders?limit=100` | List/filter/sort | Query budget, page size cap |
| `POST /orders` | Write with side effects | Idempotency, reserve, and reconciliation |
| `POST /payments` | Financial side effects | Careful retries, strict reconciliation |
| `POST /export-jobs` | Accept background work | Fast acceptance, separate job deadline |
| `GET /export-jobs/{id}/result` | Large file | Stream/idle/transfer policy |
| Inbound webhook | Receive event | Fast ack, idempotent background processing |
| SSE/WebSocket | Long stream | Handshake, idle, and session limits |

Do not apply one uniform timeout across all routes: data sizes, UX expectations, access controls, and business impacts differ. Interactive reads, critical writes, batch work, and streaming can be isolated into separate resource pools so batch jobs do not starve latency-sensitive requests.

## 22. A Client-Supplied Deadline Is Not a Command to Grant Extra Resources

A client might send:

~~~http
X-Timeout-Ms: 99999999
X-Priority: system-critical
~~~

That **does not grant permission** to hold connections for hours or take priority over other tenants. If the API supports deadline hints, the server must:

1. Enforce caps by route, tenant, client, and operation type.
2. Never allow an untrusted header to raise the maximum deadline.
3. Define semantics for empty, negative, 0, and oversized values.
4. Never let clients self-assign high priority via a plain string.
5. Enforce rate limits/concurrency and authorization independently of timeouts.
6. Propagate internal deadline info across authenticated boundaries rather than trusting any raw header as trusted context.

### Deadlines Are Also Abuse Protection

Overly long timeouts tie up sockets, memory, and workers; overly short timeouts can trigger retry storms. Gateways may need header/body-read timeouts to protect against slow clients, while backends need concurrency limits and dependency deadlines. **Wait time is a resource that must be managed**, not just a UX parameter.

## 23. Monotonic Clocks and Cross-Machine Clock Skew

To measure elapsed time within the same process, use a **monotonic clock**:

~~~python
from time import monotonic

deadline = monotonic() + 5.0

def remaining_seconds() -> float:
    return max(0.0, deadline - monotonic())
~~~

`monotonic()` is useful because it is not subject to wall-clock adjustments in the same way; **never compare a monotonic value from host A directly against host B**.

When propagating across services:

~~~text
Internal local: monotonic deadline
Cross-service: relative remaining duration
            or absolute UTC deadline with a clock-skew policy
~~~

- Relative timeouts reduce clock-skew issues, but elapsed time must be subtracted at every hop.
- Absolute UTC timestamps describe a shared point in time, but require accounting for clock skew, precision, and transmission delay.
- Frameworks with built-in deadline propagation are generally safer than defining disparate custom headers.

### Units Are Part of the Contract Too

`timeout=1000` could mean 1000 ms or 1000 seconds if undefined. Explicitly state units, bounds, rounding, defaults, and handling of already-expired deadlines. Never treat browser-reported timestamps as trustworthy proof for a business policy.

## 24. Multiple Proxies Can All Cause Timeouts

The request path may be:

~~~text
Client → CDN → WAF → API Gateway → Ingress → Service Mesh → Service
~~~

Each component has its own connection timeout, request/header timeout, upstream wait, idle timeout, and retry/buffering behavior.

For example, if the CDN cuts off after 4 seconds while the gateway is set to 8 seconds, Orders can still be running after the user has given up. Changing the gateway threshold alone will not necessarily fix the issue.

An illustrative allocation:

~~~text
Client total deadline:      5,000 ms
Edge total bound:           <= 4,700 ms remaining
Gateway upstream bound:     <= 4,300 ms remaining
Service bound:              <= 3,900 ms remaining
Response reserve:           based on actual load and network
~~~

These numbers **must not be summed as independent budgets**; each hop must subtract elapsed time. Nor should every timeout be set to exactly 5 seconds, because a response finishing right at the backend threshold may still fail to reach the client on time.

### Gateways Can Alter Error Formats

A WAF might return HTML, a CDN might close the connection, or a gateway might return `504` even though the backend intended `201`. The SDK must have a fallback based on the actual received HTTP status and a **no-response** branch, rather than always assuming it can parse Problem Details JSON.

Telemetry needs to distinguish **where the error originated** and whether the request ever reached the handler.

## 25. Fallbacks and Partial Results Must Be Declared

Suppose an inventory search API queries two regions; one region times out. Options:

- **Fail completely** if correctness requires both regions.
- **Return a partial response** if the contract allows it and includes complete metadata.
- **Use stale/cached data** within published bounds.
- **Switch to a job** if the work is long and unsuitable for a synchronous response.

Example of a partial response with an explicit contract:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"sku":"SKU-RED-01","available":true}
  ],
  "completeness": "partial",
  "sources": [
    {"name":"warehouse-a","status":"ready"},
    {"name":"warehouse-b","status":"timed_out"}
  ]
}
~~~

`completeness` and `sources` are **illustrative application fields**, not an HTTP standard. If the API promises complete data, returning 200 while silently omitting one source can lead to bad business decisions.

**Partial reads do not mean partial writes are acceptable.** For distributed side effects, explicit business states, sagas/compensation, or defined reconciliation are required.

## 26. Python Example: One Shared Deadline Across Attempts

The illustrative code below creates the deadline once, assigns timeouts from remaining time, and accounts for backoff:

~~~python
from dataclasses import dataclass
from time import monotonic, sleep
from typing import Callable, TypeVar

T = TypeVar("T")

class DeadlineExceeded(Exception):
    pass

class RetryableDependencyError(Exception):
    pass

@dataclass(frozen=True)
class Deadline:
    expires_at: float

    @classmethod
    def after_seconds(cls, seconds: float) -> "Deadline":
        if seconds <= 0:
            raise ValueError("seconds must be positive")
        return cls(monotonic() + seconds)

    def remaining(self) -> float:
        return max(0.0, self.expires_at - monotonic())

    def usable(self, reserve: float) -> float:
        return max(0.0, self.remaining() - reserve)

def invoke_with_budget(
    call: Callable[[float], T],
    deadline: Deadline,
    *,
    max_attempts: int = 3,
    reserve_seconds: float = 0.2,
) -> T:
    """
    Apply only to operations verified as retry-safe.
    call(timeout_s) must enforce the per-attempt timeout itself.
    """
    for attempt in range(max_attempts):
        usable = deadline.usable(reserve_seconds)
        if usable < 0.1:
            raise DeadlineExceeded()

        slots_left = max_attempts - attempt
        timeout = min(usable, max(0.1, usable / slots_left))

        try:
            return call(timeout)
        except RetryableDependencyError:
            if attempt == max_attempts - 1:
                raise

            # Illustrative backoff; production should use jitter,
            # Retry-After, and cancellation per policy.
            backoff = 0.1 * (2 ** attempt)
            if deadline.usable(reserve_seconds) <= backoff:
                raise DeadlineExceeded()
            sleep(backoff)

    raise DeadlineExceeded()
~~~

**This is not a production HTTP SDK**: it still lacks real error classification, cancellation, logging, retry policy, write-safety mechanisms, and HTTP library integration. Do not use this function for payments or POSTs with side effects without proper idempotency/reconciliation.

Key takeaway: the deadline is created **once**; per-attempt timeouts and backoff sleep all draw from the same budget. The wrapper also cannot cancel a dependency that does not support cancellation.

## 27. Case Study: Confirming an Order in 5 Seconds

Sales Portal wants to confirm `ord_517`; Orders checks permissions/state, calls Inventory, and commits.

~~~mermaid
sequenceDiagram
    participant C as Sales Portal
    participant G as Gateway
    participant O as Orders Service
    participant I as Inventory Service
    participant D as Orders DB
    C->>G: POST /orders/ord_517/confirmations + key
    G->>O: Verified context + remaining deadline
    O->>D: Read order/version by tenant
    D-->>O: State + version
    O->>I: Reserve within remaining budget
    I-->>O: Reservation result
    O->>D: Conditional commit + idempotency record
    D-->>O: COMMIT
    O-->>G: 201 Created
    G-->>C: 201 Created
~~~

An illustrative execution:

| Phase | Elapsed |
| --- | ---: |
| Client connect/upload | 220 ms |
| Gateway auth/routing | 80 ms |
| Orders queue | 180 ms |
| DB read + authz/state | 320 ms |
| Inventory RPC | 1,400 ms |
| Orders commit | 500 ms |
| Response to client | 200 ms |
| **Total** | **2,900 ms** |

About 2,100 ms of budget remains against the 5-second deadline, serving as margin or for retries **if safe**.

If only 250 ms remains when reaching Inventory while reserving stock minimally needs nearly 500 ms, do not initiate an uncontrollable side effect. If the backend already committed and the gateway returns `504` afterward, the client reconciles or retries with the same idempotency key — never creating a new confirmation with a new key.

Lesson from the case study: **a response timeout can coexist with a succeeded transaction**, and only a reliable reconciliation mechanism resolves that ambiguity.

## 28. Designing HTTP Error Responses and Problem Details

An API can use Problem Details when errors are represented as JSON.

Overloaded service rejecting early:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
X-Request-Id: req_82a

{
  "type": "https://api.example.com/problems/service-overloaded",
  "title": "Service temporarily overloaded",
  "status": 503,
  "requestId": "req_82a"
}
~~~

Gateway not receiving upstream response in time:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
X-Request-Id: req_82b

{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Dependent service timed out",
  "status": 504,
  "detail": "Unable to confirm processing outcome.",
  "requestId": "req_82b"
}
~~~

In Problem Details, `type`, `title`, `status`, and `detail` have standard meanings; `requestId` is an **API-defined extension**. Some responses may omit optional fields. Clients must not parse prose in `detail` to make decisions, relying instead on HTTP status, contract-stable problem types/extensions, and idempotency policy.

### Points to Align Across Layers

- Gateway and backend must not return a `status` in the body that contradicts the actual HTTP status received.
- `401` comes with an appropriate `WWW-Authenticate`; `405` includes `Allow`.
- `429`/`503` may use `Retry-After` when determinable, though it is not mandatory in every case.
- Do not promise every error is JSON if a WAF/CDN may return HTML or close the connection.
- Never return stack traces, hostnames, SQL, tokens, or another tenant's data in `detail`.
- Use correlation IDs to trace across logs; this ID **does not grant permission** to view sensitive data.

Do not lump `503` from overload and `504` from gateway timeout under the same "server error" signal if clients need different retry/reconciliation policies.

## 29. OpenAPI Documentation Needs to Publish Timeout Semantics

An OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

paths:
  /v1/orders:
    post:
      summary: Create an order
      description: >
        The call has a synchronous time limit per contract.
        If no response is received due to timeout, the order creation
        outcome may be undetermined. Clients should reconcile or retry
        with the same Idempotency-Key and payload per policy.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            maxLength: 128
          description: >
            Deduplication key scoped to the published principal,
            tenant, and business intent.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Order created successfully
        '202':
          description: Work accepted for later processing if supported
        '400':
          description: Invalid data
        '409':
          description: State or idempotency conflict
        '429':
          description: Rate limit exceeded
        '503':
          description: Service overloaded/temporarily unavailable
        '504':
          description: Gateway timed out waiting for upstream
~~~

This is an **illustrative excerpt**, lacking full response schemas, security, result-lookup resources, error schemas, and specific SLO specs. OpenAPI by itself does not configure end-to-end timeouts for all proxies and services.

### What Integration Docs Should Also State

1. From when to when counts as **request elapsed time**.
2. Recommended wait times for each operation type.
3. How gateway timeouts differ from client-side timeouts.
4. How to look up write operation status after a `504`/socket reset.
5. Idempotency keys: scope, TTL, same key/same payload, and different payload.
6. Retry-safe operations, retry budget, backoff, and quotas.
7. `202`/job status and workflow completion deadlines if supported.
8. Problem Details error policy and fallbacks when JSON is absent.

Do not assume that writing `timeout=5000` in a description guarantees all client libraries use the exact same configuration.

## 30. Observability: Measure the Whole Path, Not Just the Handler

An illustrative trace:

~~~text
client total:                  2,900 ms
  connect + upload:              220 ms
  gateway auth/routing:           80 ms
  backend queue:                 180 ms
  Orders work:                 2,220 ms
    DB read/authz:               320 ms
    Inventory RPC:             1,400 ms
    DB commit:                   500 ms
  response transit/read:         200 ms
~~~

This is a **simplified sequential timeline**, not an arbitrary sum of spans. In real systems, spans may overlap or instrumentation may be missing. Identify the critical path.

| Layer | Metrics to measure |
| --- | --- |
| Client | Total, DNS, connect, pool wait, TTFB, full body, transport timeouts |
| Gateway | Queue, auth, upstream wait, retries, generated 429/503/504 |
| Orders | Remaining deadline at entry/exit, validation, business work, commit |
| Database | Pool wait, lock wait, query, transaction/commit |
| Dependency | RPC duration, attempts, cancellation/circuit state |
| Worker | Queue age, job runtime, retry count, deadline breach |
| End-to-end | Latency percentiles, error rate, late completion after timeout |

### Tracking "Timed Out Yet Committed Successfully"

An investigation may need to correlate:

~~~text
gateway_timed_out = true
orders_transaction_committed = true
same_operation_or_idempotency_key = true
~~~

This is a scenario requiring **idempotency/reconciliation**, not merely raising the gateway timeout. Record via authorized correlation/tracing with appropriate retention; never put bearer tokens in logs.

### Different IDs

- `requestId`: links a single HTTP request.
- `traceId`: links spans across multiple services.
- `idempotencyKey`: identifies a write intent within contract scope.
- `orderId`: business resource.

They do not share the same meaning and cannot replace one another.

## 31. Quality Monitoring Is Not Based Only on `5xx`

A system can have few `5xx` responses while clients frequently time out before receiving a response; the gateway/backend might log "succeeded" later, while users never got the result on time.

You should monitor:

- p50/p95/p99 latency at the **SLO measurement point**.
- Client deadline-exceeded rate.
- Socket/DNS/pool timeouts without an HTTP response.
- Gateway `504` paired with backend commits.
- Attempts per request, retry amplification, and backoff.
- Queue wait and concurrency saturation.
- Cancellation rate and orphan work.
- Jobs exceeding completion/business deadlines.
- Partial results or stale data served.

**Do not use a pretty p50 to conclude tail latency has no issues.** Nor should you alert on a single isolated percentile over very few requests without considering sample size and the evaluation window.

### Value of Remaining Deadline Budget at Entry

If the backend consistently receives requests with `remaining < 100 ms` even though the handler needs 300 ms, the problem likely lies in the **gateway queue or earlier hops**, not just DB queries. Recording remaining budget at entry can reveal when an upstream layer is consuming too much time before work even begins.

## 32. Cross-Layer Time Budget Testing Matrix

| Scenario | How to test | Expected |
| --- | --- | --- |
| Cold connection | Uncached DNS/TCP/TLS | Included in total if contract specifies |
| Warm keep-alive | Connection reuse | Does not assume new handshake |
| Pool exhausted | Hold all connection slots | Measure pool wait and wait limit |
| Slow DNS | Add resolver latency | Classify DNS/timeout errors accurately |
| Slow TLS | Delay handshake | Does not exceed configured threshold uncontrollably |
| Slow upload | Send large body on weak network | Appropriate total/upload policy |
| Slow continuous streaming | Chunks arrive before idle deadline | Do not confuse idle with total |
| Long backend queue | Saturate worker pool | Proper queue age/fail-fast |
| DB lock wait | Hold lock on record | Statement/transaction budget |
| Slow downstream | Delay Inventory | Remaining decreases and propagates |
| Parallel fan-out | Three RPCs of different durations | Trace shows critical path |
| Retry + backoff | Inject continuous retryable errors | Total attempts stay within deadline |
| Retry storm | Enable retries across layers | Amplification is bounded |
| Client claims huge deadline | Untrusted header | Server cap remains enforced |
| Clock skew | Simulate host UTC drift | Correct propagation or safe failure |
| Gateway `504` after commit | Delay response after DB commit | Reconcile, no duplicate creation |
| Client socket timeout | Close before response | SDK does not fabricate HTTP status |
| Cancellation | Abort while handler waits on DB | Clean cleanup; no false rollback claim |
| Circuit breaker open | Persistent dependency failures | Fail fast per policy |
| Long-running job | POST job then slow worker | Fast `202`, clear status resource |
| Job misses deadline | Worker does not finish | Terminal status/action |
| Partial response | One source times out | Proper fail or partial contract |
| WAF returns HTML | Gateway returns non-JSON error | SDK fallback |
| Rate limit exceeded | Rapid burst of requests | `429`/`Retry-After` per contract |
| Multi-tenant burst | One tenant runs large batch | No out-of-policy starvation of other tenants |
| Deadline rollout | Change gateway timeout | End-to-end compatibility testing |

### The Most Important Test for Write Operations

Deliberately have the backend **commit successfully**, then delay sending the response so the gateway returns `504`. Retry with **the same idempotency key and payload**. Verify:

1. No two orders are created for the same intent.
2. No duplicate stock reservation or payment downstream.
3. Final state can be queried.
4. Both gateway timeout and backend commit appear in their respective logs.
5. The client does not conclude "not created" solely from the timeout.

Checking `HTTP status == 504` alone is not enough to prove business safety.

## 33. Common Misconceptions

| Misconception | Why it is wrong | How to correct |
| --- | --- | --- |
| "Setting every timeout to 5 seconds is enough" | Each layer starts counting differently, and response transit takes time | Shared deadline and reserve |
| "Handler takes 200 ms so client can't wait 2 seconds" | Pool, queue, and network are omitted | E2E tracing |
| "2-second read timeout downloads full body in 2 seconds" | May only be idle time between reads | Separate total deadline |
| "TCP connect timeout covers all DNS/TLS" | Semantics vary by HTTP client | Measure and configure each phase |
| "SLO p99 is the maximum time" | Tail requests still exist beyond p99 | Use percentiles correctly |
| "Gateway 504 proves nothing was written" | DB may have committed | Reconciliation |
| "Client timeout is HTTP 504" | No HTTP response may have arrived | Separate transport error |
| "Closing the socket rolls back" | Side effects may still run | Cancellation + transaction semantics |
| "Each retry gets another 5 seconds" | Total latency balloons | Retries stay within total deadline |
| "Backoff doesn't cost budget" | Time is still elapsing | Subtract backoff from remaining |
| "Retry every POST on 5xx" | Can duplicate side effects | Idempotency and retry safety |
| "Fan-out latency is sum of all spans" | RPCs can run in parallel | Calculate critical path |
| "Increasing pool size fixes slowness" | Bottleneck shifts to DB or upstream | Capacity and queue metrics |
| "Counting 5xx shows if users time out" | Clients can disconnect beforehand | Client-side telemetry |
| "202 means the job is done" | Only acceptance for processing | Job status and completion deadline |
| "Client timeout headers are always trustworthy" | Callers can declare huge durations | Server caps and trust boundaries |
| "Same deadline for all routes is optimal" | Workloads and side effects differ | Per-operation budgets |
| "Raising timeouts fixes overload" | Queues and resource usage grow | Fail fast and load shedding |
| "Clocks across hosts are always identical" | Clock skew exists | Local monotonic + propagation |
| "Results missing one source are still complete" | Integrators can make wrong decisions | Partial contract or explicit error |
| "Cancelling the accepted request cancels the background job" | Jobs have independent lifecycles | Explicit cancel-job contract |
| "Allowed to retry whenever Retry-After is present" | Operation may write, and budget may be gone | Check idempotency + deadlines |

## 34. Pre-Deployment Checklist for Deadlines and Timeouts

- [ ] Defined **start and end points** of end-to-end elapsed time.
- [ ] Have latency SLOs, failure rates, and measurement methodology per operation group.
- [ ] Distinguish cold/warm connections, DNS, TCP, TLS, and pool acquisition.
- [ ] Understand read/write/idle timeouts for the exact HTTP client in use.
- [ ] Measure upload, queue, backend, DB lock/commit, downstream, and download.
- [ ] Have an end-to-end deadline; no unbounded resets at every hop.
- [ ] Per-step timeout <= remaining budget minus reserve.
- [ ] Deadline propagation has clear units and clock/trust rules.
- [ ] Use monotonic clock for elapsed time within a process.
- [ ] Handle clock skew when propagating absolute cross-machine deadlines.
- [ ] Client-requested rate limits, concurrency, and deadlines cannot override server policy.
- [ ] Cap total attempts, per-attempt timeout, backoff, and jitter.
- [ ] Retry only appropriate errors/operations safe with respect to side effects.
- [ ] Prevent client, gateway, and backend from all retrying and causing a load storm.
- [ ] Have idempotency and reconciliation for writes on timeout/reset.
- [ ] Never infer transaction rollback from `504` or client timeouts.
- [ ] Cancellation has clear cleanup and transaction behavior without promising beyond execution capability.
- [ ] Admission control/queues/backpressure prevent unbounded waiting.
- [ ] Have a fail-fast policy when remaining budget cannot do useful work.
- [ ] Long tasks have separate HTTP acceptance and job completion deadlines.
- [ ] API statuses distinguish `408`, `429`, `503`, `504`, and no-HTTP-response errors.
- [ ] Client handles HTML/bodyless errors from WAF/CDN/gateway.
- [ ] Partial responses/stale cache define completeness semantics if used.
- [ ] Monitoring tracks client-side timeouts, gateway 504s, retry counts, and late commits.
- [ ] Contract tests run through the gateway and intentionally trigger "commit before timeout."
- [ ] Timeout changes at proxy/gateway/service are tested together.

## 35. Scenario Practice

**Scenario A — Three layers using the same timeout.** Client, gateway, and backend all set 5 seconds. Backend finishes in 4.9 seconds from when the handler started, yet the client receives no result. Explain why.

**Hint:** The client may have spent time on connection, gateway, queueing, and network. Each layer starts counting from a different moment; remaining deadline and reserve are needed.

**Scenario B — Hidden pool wait.** Service logs a 120 ms handler, while the client sees 2 seconds. Connection pool wait was 1.5 seconds. What metrics should be added?

**Hint:** Pool acquisition wait, queue pending, connect, and total elapsed from the client.

**Scenario C — Streaming.** Read timeout is 3 seconds; server sends a chunk every 2 seconds for one minute. Will the client definitely disconnect at second 3?

**Hint:** No, if read timeout is idle time between reads. To limit the whole stream, a total deadline or dedicated stream policy is needed.

**Scenario D — Insufficient time for retry.** 400 ms remains before deadline, backoff is 350 ms, attempt minimally needs 200 ms. Should it retry?

**Hint:** No; backoff + attempt already exceed remaining, not counting reserve.

**Scenario E — `504` after commit.** Backend already created the order, gateway returned `504`, client sends a new POST with a new key. What is the risk?

**Hint:** Duplicate creation. Reconcile or retry with the same key and payload per contract.

**Scenario F — DNS timeout.** Client never established TCP because resolver failed. Should the SDK record response status `504`?

**Hint:** There was no HTTP response. This is a transport/DNS error, not a server-sent status.

**Scenario G — Fan-out.** Pricing 200 ms, Inventory 400 ms, Shipping 900 ms run in parallel. Is the minimum downstream wait 1,500 ms?

**Hint:** No. If independent and parallel, critical path is at least ~900 ms plus overhead.

**Scenario H — 2-minute job.** UI only has a 5-second budget; should we raise gateway timeout to 3 minutes?

**Hint:** Consider an asynchronous job returning `202`, with a status URI and its own completion deadline.

**Scenario I — Client requests a huge timeout.** Self-declared header `X-Timeout-Ms: 600000` is sent to an API capped at 5000 ms. How to handle?

**Hint:** Server clamps/validates the header; never grant resources beyond policy.

**Scenario J — Client closes socket.** Payment Provider is processing when client aborts the request. Is it certain payment has not succeeded?

**Hint:** No. Cancellation may not stop already-started side effects; reconciliation is required.

**Scenario K — `503` and `504`.** Backend actively rejects due to overload, while gateway expires waiting for upstream. How do the codes differ?

**Hint:** `503` can fit when a service is temporarily unavailable; `504` when the gateway did not receive an upstream response in time.

**Scenario L — SLO.** SLO is 99% of requests under 800 ms. Does this mean cutting off every request at 800 ms?

**Hint:** No. An SLO is a statistical target; a deadline is an explicitly designed execution limit.

**Scenario M — Queue exhausted the budget.** Client gave 5 seconds, request reaches handler after 4.8 seconds; operation needs 1 second. What should happen?

**Hint:** Reject early or transition to a published workflow when appropriate; do not hold the request to do work that is no longer useful.

**Scenario N — Clock skew.** Hosts A and B differ by 700 ms UTC yet pass an absolute deadline without a safety margin. What is the risk?

**Hint:** Receiver miscalculates remaining budget. Need a clock model, time sync, or an appropriate relative-budget protocol.

**Scenario O — Partial response.** Warehouse B times out; aggregator API returns 200 with only Warehouse A's data without mentioning the missing source. What is wrong?

**Hint:** If the contract promises complete results, the client is misled. Either return a clear error or published partial metadata.

**Scenario P — Retry storm.** Client, gateway, and backend all retry three times. Why can increasing retries prolong an outage?

**Hint:** Multiplicative attempts overload the dependency further; a single policy owner or coordinated total retry budget is needed.

**Scenario Q — Timeout before vs. after commit.** Request A times out waiting for the connection pool; Request B times out after DB commit. Can the same retry rule apply?

**Hint:** Not automatically. A may not have sent a request yet, whereas B already has side effects. You need the failure point and idempotency, not just exception name matching.

## Key Takeaways

**A time budget is an end-to-end design across the entire call**, from DNS, connection, request upload, gateway, queue, backend, database, and downstream services until the client receives the full response. Per-layer timeouts **do not automatically form a total deadline**. SLOs and latency percentiles guide target selection, while remaining budget and reserves coordinate execution time.

Set a shared deadline, propagate trusted context, constrain retries within the same budget, and apply fail-fast/backpressure when capacity is exhausted. **A timeout does not prove rollback**, especially for write operations: idempotency, clear states, and reconciliation paths after `504` or network errors are essential. For long tasks, separate **HTTP acceptance** from **job completion**. A measurable, testable, and explainable contract enables integrated systems to handle failures honestly, avoid load amplification, and preserve business correctness.
