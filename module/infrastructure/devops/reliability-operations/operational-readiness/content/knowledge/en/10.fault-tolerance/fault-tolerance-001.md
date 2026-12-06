# Setting Call-Chain Timeouts and Processing Time Limits

A request traversing multiple services can be held open for a very long time if each component waits on its dependencies using an independent timeout without considering the remaining time of the entire transaction. The API gateway might wait 10 seconds, service A waits on service B for another 10 seconds, and service B continues waiting on the database for 10 seconds. By then, the user has already given up, yet the downstream layers are still consuming threads, connections, and CPU to process work that no longer has value.

Timeouts must be designed around an **end-to-end deadline (time budget)**. Each step may only use its allocated share of time; when the budget runs out, the system stops waiting, cancels cancellable work, and returns an appropriate result. This approach bounds processing time, reduces hanging requests, prevents retry storms, and protects dependencies when the system degrades.

## 1. Distinguishing Timeout, Deadline, and Cancellation

These three concepts are often used together, but they have distinct meanings:

- **Timeout** is the time limit for a single operation or a single wait. For example: waiting at most 100 ms to acquire a connection, establishing TCP in at most 300 ms, or waiting at most 800 ms for an HTTP response.
- **Deadline** is the latest point in time by which the entire unit of work is still permitted to complete. The deadline includes processing time at the current service as well as time allocated for dependencies.
- **Cancellation** is a signal requesting work to stop when the caller no longer needs the result, the deadline has expired, or the operation is aborted by policy.

A timeout is usually a subset of a deadline. If a request starts at 10:00:00 with a 2-second deadline, every step must finish before 10:00:02. When the request has already consumed 1.4 seconds, a downstream call has at most 600 ms remaining, minus the time needed to reserve for processing the result and returning the response.

Expiring a timeout does not mean the server automatically stops processing. A library may simply stop waiting for the response while the request keeps running on the server, the query keeps executing, or the message has already been sent. Therefore, you must verify the cancellation mechanism and the ability to propagate stop signals to lower layers.

## 2. Why End-to-End Time Limits Are Required

A timeout that is too long keeps resources occupied while a dependency is already slow or unresponsive. A timeout that is too short causes false failures when the system only experiences transient fluctuations. Without a shared deadline, each layer waits according to its own configuration, and the total duration far exceeds what users can tolerate.

Common problems when an end-to-end deadline is missing:

- **Holding resources too long:** threads, workers, connection pools, memory, and request contexts are occupied by work that cannot finish in time.
- **Cascading failure:** one slow dependency makes callers wait; concurrent request counts rise; pools exhaust; other requests also slow down and continue timing out.
- **Retry storm:** multiple layers retry independently after timeouts, adding load onto a dependency that is already failing.
- **Ambiguous outcomes:** the caller times out, but a write operation may already have completed, causing the client to resend and create duplicate transactions.
- **Inconsistent experience:** the gateway returns a timeout, yet downstream workers continue processing, sending notifications, or writing data after the user has already received an error.
- **Difficult investigation:** logs only record "request timeout" without indicating the time spent at each step or where the deadline was consumed.

A deadline keeps all layers aligned under a shared limit. It also provides the basis for setting timeouts on dependencies, queries, queues, and background tasks according to the remaining time.

## 3. Determining the Time Budget from User Needs

Do not pick a timeout merely because a library provides a default value. Start from the duration acceptable to the user or calling system.

### Defining the End-to-End Limit

For each critical journey, define:

- The target response time and the maximum limit acceptable to the caller.
- The latency SLI to track, such as the percentage of requests completing under 500 ms or p95 under 400 ms.
- Time allocated to the gateway, authentication, business logic, dependencies, serialization, and returning the response.
- Reserve time for jitter, scheduling, network variance, and cleanup operations.
- Behavior when work cannot complete within budget: returning an error, falling back, accepting an asynchronous task, or reporting an in-progress status.

A latency SLO and a timeout are not the same thing. An SLO describes a quality target over a measurement window; a deadline bounds a specific request. Timeouts can be chosen based on latency distributions and SLOs, but a single timeout should not be used as a substitute for an SLI.

### Choosing Timeouts Based on Latency Distribution

Use real data from production or a representative environment to examine p50, p95, p99, tail latency, and variance under load. A timeout set too close to p99 can cause frequent false timeouts when traffic rises or network jitter occurs. Conversely, a timeout much higher than what users accept holds resources too long.

Analyze by endpoint, dependency, region, and transaction type. A cache-read API may require a short timeout; a report-generation operation can be moved to an asynchronous job with its own deadline. Do not copy another service's timeout if the workload and requirements differ.

### Distinguishing User Deadlines and Internal Deadlines

A single request may have multiple limits:

- **Client deadline:** how long the caller waits for a result.
- **Gateway deadline:** the limit for how long the gateway holds the request before returning a response.
- **Service deadline:** the budget a service receives to process and call dependencies.
- **Dependency timeout:** the limit for a specific call or operation.
- **Operation deadline:** a dedicated limit for longer work, such as report generation or batch processing.

These limits must nest logically. An inner layer should not be allowed to wait longer than the entire remaining time of its calling layer. You must also leave time for outer layers to handle errors, emit telemetry, and send the response.

## 4. Allocating the Deadline Across the Call Chain

For sequential steps, total time is roughly the sum of each step's duration plus local processing time. For parallel calls, wait time usually depends on the slowest branch plus the time to merge results.

Simple model for a sequential chain:

\[
T_{total} = T_{local} + \sum_{i=1}^{n} T_{dependency_i} + T_{response}
\]

Model for independent parallel branches:

\[
T_{total} \approx T_{local} + \max(T_1, T_2, \ldots, T_n) + T_{join} + T_{response}
\]

These formulas serve as an initial budgeting method. Actual duration is also affected by queueing, retries, connection setup, serialization, the scheduler, and shared dependencies.

### Example Budget Allocation for an Order API

Suppose the Order API must return a response within at most 2,000 ms. The team allocates an illustrative budget as follows:

| Step | Budget | Notes |
|---|---:|---|
| Gateway, authentication, and input handling | 200 ms | Includes token verification and validation |
| Inventory Service | 500 ms | Synchronous call to check/reserve stock |
| Pricing Service | 350 ms | Dedicated allowance; if run in parallel with Inventory, count the slowest branch instead of adding both |
| Database transaction | 450 ms | Includes connection acquisition and transaction execution |
| Result processing, event emission, and serialization | 250 ms | Publishing requires well-defined semantics |
| Buffer and response delivery | 250 ms | Reserved for variance, cleanup, and response |
| **Total** | **2,000 ms** | Illustrative budget; must be verified with traces and real load |

The table uses sequential addition to illustrate allocating a total budget. If Inventory and Pricing actually run in parallel, you must compute the critical path using the slowest branch plus join time and reallocate the remaining budget; do not add two parallel allowances as if they ran serially.

If Inventory already consumed 420 ms out of a 500 ms budget, the service must not start a fresh 500 ms retry. It has at most about 80 ms left for another attempt, which may not be enough time to complete a meaningful call. When insufficient budget remains, stop waiting and apply the designed error/fallback behavior.

If Pricing and Inventory run in parallel, total time is not the full sum of 500 ms and 350 ms; you must measure the slowest branch, join time, and how failure of one branch is handled. However, running in parallel increases concurrency and can increase load on dependencies.

### Leaving Headroom for Outer Layers

Limits should decrease as calls move deeper into the chain. For example, the client waits at most 2,500 ms, the gateway holds for at most 2,300 ms, the service has a 2,000 ms deadline, and dependencies receive smaller budgets per step. This margin lets outer layers receive errors, log, close the response, and release resources before the caller expires.

There is no fixed ratio suitable for every system. Base margins on measured overhead and each layer's requirements. Setting the gateway timeout longer than the service deadline makes sense when the gateway needs margin to return the response; conversely, if the gateway cuts off the request before the service has a chance to handle the timeout and return a structured error, telemetry can become hard to distinguish.

## 5. Propagating Deadlines Across Services

When service A calls B, and B calls C, B needs to know how much time the request has left. There are two common representations:

- **Absolute deadline:** the expiration timestamp is passed between processes. This requires clocks across machines to be sufficiently synchronized and must account for clock skew.
- **Remaining timeout/budget:** the remaining duration is passed or calculated at each step. Elapsed time must be subtracted, and the full timeout must never be reset at each hop.

Some RPC frameworks support deadline propagation natively. With HTTP, a system may use an internal header by convention, provided units, format, maximum bounds, and invalid-value handling are standardized. Do not blindly trust deadlines sent by external clients; the gateway should validate or enforce the service's maximum limit.

### Deadline Propagation Rules

1. Establish the deadline at the first trust boundary based on the API policy.
2. When calling a dependency, compute the remaining time minus a reserve for local processing and response delivery.
3. Never reset to the full timeout at each hop.
4. If the remaining time is zero or negative, do not start new work.
5. Propagate cancellation when the caller expires or no longer cares about the result.
6. Record the original deadline and remaining time for investigation, without logging sensitive data.

For timestamp-based deadlines, use an appropriate clock for measuring elapsed time within each process and account for clock skew across the network. A monotonic clock is suitable for measuring duration inside one process; do not serialize raw monotonic clock values to another machine. If using absolute timestamps, ensure NTP/clock synchronization and a safety margin for skew.

### Capping Client-Supplied Deadlines

Clients can send overly large timeouts or omit a timeout altogether. The server must enforce a maximum request duration based on API type and caller privileges. Do not let a client hold resources indefinitely simply by requesting a very long deadline.

For public APIs, arbitrary deadline headers from clients may be ignored altogether, with the gateway enforcing policy. For internal systems, services should share conventions and prevent downstream services from extending a deadline beyond the original limit.

## 6. Configuring Timeouts by Connection Phase

A single parameter named `requestTimeout` may not bound every phase. Clearly identify which timeouts are configured in the HTTP client, RPC client, database driver, message broker, and proxy.

| Timeout Type | What It Limits | Risk If Missing |
|---|---|---|
| DNS timeout | Name resolution time | Requests wait on resolver too long or retry DNS uncontrollably |
| Connection pool acquisition timeout | Time spent waiting for an idle connection | Requests queue indefinitely when the pool is exhausted |
| TCP connect timeout | Connection establishment time | Socket connect hangs for a long time when endpoint is unreachable |
| TLS handshake timeout | TLS negotiation and certificate verification time | Slow handshakes hold sockets and workers |
| Write timeout | Request/body write duration | Client hangs when peer stops reading or network is congested |
| Read/response timeout | Wait time for response data | Caller waits forever when server sends no data |
| Total call timeout | Total duration of a single call | Individual phases add up and exceed the deadline |
| Idle timeout | Time a connection stays inactive | Idle connections linger too long or are closed unexpectedly |
| Statement/query timeout | Database statement execution time | Long-running queries hold locks and connections |
| Transaction timeout | Total duration of a transaction | Transactions stay open too long and hold locks/resources |

Timeouts across the client, load balancer, ingress, service mesh, and server must be aligned. For example, a proxy with a 60-second idle timeout when the application expects a 10-minute stream can close the connection mid-stream. Conversely, a 30-second client read timeout while the server can process for 2 minutes causes the client to give up while the server keeps working.

### Connection Timeout and Response Timeout Do Not Replace Each Other

A successful connection does not guarantee the request will finish. A client with a short connect timeout but an infinite read timeout can still hold a request forever. Likewise, a response timeout does not necessarily bound connection pool wait time or DNS resolution.

Configure each phase as needed, but always enforce a total call timeout or overall deadline so cumulative duration stays within budget.

## 7. Timeouts for Databases and Transactions

Databases typically have multiple waiting layers: acquiring a connection from the pool, opening a connection, executing a statement, waiting for locks, committing, and returning results. Appropriate limits must be set at each layer.

- Pool acquisition timeout must be shorter than the remaining budget for the database operation.
- Statement/query timeout should bound long-running commands.
- Lock timeout limits how long a query waits on locks if supported by the database engine.
- Transaction timeout limits total transaction duration and must account for all statements inside it.
- Driver/socket timeout prevents the caller from waiting indefinitely when a connection or response hangs.

A client-side timeout does not guarantee the database has cancelled the query. Verify whether the driver sends a cancel request or closes the connection, whether the database stops the statement, and whether the transaction rolls back. If the client drops the connection while the query keeps running, database load can continue climbing.

Do not hold a database transaction open while waiting on an external API. Doing so holds locks and connections for an uncontrolled duration. Split the operation into stateful steps, using an outbox/saga or compensating workflow when business logic spans multiple systems.

## 8. Combining Timeouts with Safe Retries

A retry is an additional attempt after a transient failure. A retry must not grant a fresh independent deadline; all attempts together must fit inside the original deadline.

### Retry Budget

Suppose a call has a total budget of 700 ms, each attempt takes at most 250 ms, and 100 ms must be reserved to process the result. You cannot execute three 250 ms attempts plus backoff if the total exceeds 700 ms. The client must compute remaining time before each attempt and skip retrying if insufficient meaningful budget remains.

A retry policy should specify:

- Maximum attempt count and total retry duration.
- Error types eligible for retry, such as specific connection errors or transient failures.
- Backoff, jitter, and maximum delay cap.
- Minimum remaining time required for a new attempt.
- Per-service or per-dependency retry budget to limit total extra load.
- Conditions to stop retrying when the deadline is nearly exhausted or the circuit breaker is open.

### Retry Only Safe Operations

For reads, retries generally carry lower business risk, though they still add load. For writes, a timeout does not indicate whether the server executed the operation. For example, a client sends a payment request, the provider charges the account, but the response is lost. If the client resends without idempotency, the customer may be charged twice.

For operations with side effects:

- Use a stable idempotency key across all attempts.
- Persist operation state so outcomes can be queried after a timeout.
- Distinguish errors before the server received the request from unknown outcomes after the server received it.
- Maintain reconciliation or compensation processes when outcomes cannot be determined immediately.
- Never generate a new key for each retry of the same logical operation.

### Avoid Retrying at Every Layer

If the client, gateway, service mesh, and application all retry independently, requests to downstream services can multiply rapidly. Designate one layer with sufficient context to manage retries, or divide responsibilities explicitly. Record attempts per layer and total actual attempts.

## 9. Cancellation and Resource Release

When a deadline expires, the service should stop unnecessary work. Cancellation should be propagated through layers that support it:

- Cancel pending futures/tasks if the library supports it.
- Cancel downstream HTTP/RPC calls and close or reuse connections properly.
- Send query cancellation to the database driver when feasible.
- Stop scheduling additional retries or child tasks.
- Stop message consumers from processing if the work is uncommitted and semantics permit.
- Release semaphores, permits, locks, and temporary resources.
- Keep business state consistent if side effects have already occurred.

Do not blindly cancel a write operation after it has committed. Transport cancellation may only stop waiting for a response without reversing side effects. Distinguish "the caller is no longer waiting" from "the operation definitely did not happen."

### Testing Actual Cancellation

In testing, create a dependency that intentionally responds slower than the deadline. Observe whether:

- The caller returns an error on time.
- The server stops processing or keeps working after the caller times out.
- Connections, threads, and queries are released.
- Logs/metrics record the cancellation and its cause.
- Any side effects occur after the request is cancelled.

If the technology does not support true cancellation, limit concurrency, set timeouts at the resource layer, and design stateful tasks to avoid accumulating orphaned work.

## 10. Timeouts for Queues, Messages, and Long-Running Tasks

Not all work fits short request-response cycles. Generating reports, importing data, or batch processing can take minutes. Keeping an HTTP request open for a long time is not always appropriate.

### Decoupling Request Acceptance from Job Processing

A common pattern:

1. The API authenticates and validates the request within a short deadline.
2. The API creates a job with an ID and persists its state durably.
3. The API returns `202 Accepted` along with the ID or status URL.
4. A worker processes the job under its own deadline.
5. The job has explicit states, a retry policy, cancellation, and an expiration time.
6. The client polls or receives notification when the job completes.

### Message Deadlines and TTLs

Messages may require the following limits:

- **Message TTL:** how long a message is allowed to remain in the queue.
- **Processing deadline:** how long a worker is allowed to process one message.
- **Visibility/lease timeout:** how long a message is held by a consumer before it may be redelivered, depending on the broker.
- **Retry/retention window:** duration and count allowed for retries.
- **Job deadline:** the point in time after which the work no longer has business value.

These limits must work together. If the visibility timeout is shorter than legitimate processing time, the message may be delivered to another consumer while the first is still running, causing duplicate processing. If too long, the message stays stuck for a long time when a worker dies. Use heartbeats/lease extensions when the broker supports them, along with consumer idempotency.

### Background Tasks and Scheduled Jobs

Jobs need an overall deadline, per-step time limits, and expiration rules. Determine whether a job can resume, restart from the beginning, use checkpoints, or must compensate. For large batches, putting a timeout only on the process can lose progress; checkpoints and durable state are usually more helpful.

## 11. Timeouts for Streaming, Long Polling, and WebSockets

Do not apply a short total request timeout to every long-lived connection. For streaming or WebSockets, distinguish:

- Connection establishment time.
- Time waiting for the first byte or first response.
- Idle timeout when there is no data or heartbeat.
- Maximum session lifetime if required by policy.
- Deadline for each individual message or operation within the session.

A stream can legitimately run for many minutes if it keeps sending data or heartbeats. The idle timeout must exceed the expected heartbeat interval and account for intermediate proxies/load balancers. At the same time, each operation inside the stream still needs its own deadline so a hung message does not tie up a worker indefinitely.

For long polling, the client must know the maximum wait time, proxies need matching idle timeouts, and the server must release the request when the client closes the connection. For WebSockets, heartbeats help detect dead connections but do not replace business-state checks or per-operation deadlines.

## 12. Timeout Errors and Response Handling

Timeouts can originate from the client, gateway, service, dependency, database, or queue. Return consistent errors without exposing unnecessary internal details.

| Where Expiration Occurred | Example Symptom | Direction for Handling |
|---|---|---|
| Client deadline | Client stops waiting before server finishes | Record client cancellation; stop cancellable work |
| Gateway timeout | Gateway returns error before upstream finishes | Check inner-layer deadlines, upstream latency, and proxy config |
| Pool acquisition timeout | Unable to acquire connection in time | Check pool wait, concurrency, and connection hold time |
| Connect/TLS timeout | Unable to establish connection | Check DNS, routing, firewall, endpoint, and TLS handshake |
| Dependency response timeout | Dependency fails to respond in time | Check dependency SLI, retry policy, circuit breaker, and fallback |
| Query/transaction timeout | Database query or transaction runs too long | Check locks, query plan, cancellation, and transaction rollback |
| Job/message deadline | Worker fails to finish within limit | Record state, controlled retry, dead-letter, or business cancellation |

External error codes should distinguish timeouts from validation, authorization, or business errors. For HTTP, `504 Gateway Timeout` is typically appropriate when the gateway does not receive a timely response from upstream; `408 Request Timeout` describes cases where the server does not receive the complete request within the allowed time. A service may use other error codes per its API contract, provided semantics are documented so clients do not retry improperly.

## 13. Observing Timeouts and Deadlines in Production

An aggregate "request timeout count" metric is not enough to find root causes. Separate timeouts by phase and by dependency.

Collect:

- Timeout counts by service, endpoint, dependency, region, and timeout type.
- Distribution of remaining time when starting each downstream call.
- p50/p95/p99 latency, queueing time, pool acquisition time, and connect/TLS time.
- Count of cancelled requests and work still running after the caller expired.
- Retry counts, retry budget consumption, attempt latency, and circuit breaker state.
- Cancelled query counts, rolled-back transactions, and connection pool saturation.
- Queue age, message TTL expirations, visibility timeouts, and exceeded job deadlines.
- Percentage of requests finishing after the caller's deadline has expired, if measurable.

Traces should show the original deadline, remaining time before each dependency call, and spans terminated due to timeout/cancellation. Do not place sensitive IDs or secrets into trace attributes. Use appropriate sampling and cardinality so telemetry itself does not add load.

### Alerting

Alerts should focus on impact and rate of degradation:

- Rapid increase in timeout rate for a dependency.
- p99 latency approaching the deadline or threatening the SLO.
- Unusual increases in pool wait, concurrent requests, or queue age.
- Rising retry rate alongside falling success rate.
- Many requests timing out at the same hop.
- Rising job expirations or message TTL expirations.

Occasional isolated timeouts can be normal behavior. Base thresholds on baselines, SLOs, and criticality, avoiding alerts every time a single request expires.

## 14. Example: Multi-Layer Call Chain with a 2-Second Budget

A web application calls the Order API. The Order API checks Inventory and Pricing in parallel, then writes to the Order Database. The deadline from the gateway is 2 seconds.

The team designs the budget:

- 150 ms for gateway, authentication, and validation.
- Up to 650 ms for the two parallel Inventory/Pricing calls, counted by the slowest branch.
- 500 ms for database pool acquisition, queries, and commit.
- 250 ms for event publishing and result processing.
- 250 ms for serialization, essential logging, and returning the response.
- 200 ms reserve for jitter and cleanup.

The total budget is 2,000 ms. If Inventory responds in 600 ms and Pricing in 300 ms, the parallel call portion consumes 600 ms. The service continues with the remaining time, checking actual remaining budget rather than starting a brand-new timeout for the database.

During one attempt, Inventory takes 1,100 ms. The service has very little time left and must not wait for another full retry. It stops the call, returns an appropriate error before the gateway expires, and emits a trace showing Inventory consumed too much budget. If the operation already reserved stock, the API must check state or use idempotency to avoid creating duplicate reservations when the caller retries.

ORR reviews test results under normal and peak load, deadline propagation, per-phase timeouts, cancellation, retry budgets, connection pools, and side-effect behavior. Configuring a timeout only at the gateway without proving lower layers stop work is insufficient.

## 15. Timeout Design and Verification Workflow

```mermaid
flowchart TD
    A[Identify journeys and user limits] --> B[Measure latency and define SLI/SLO]
    B --> C[Map call chain and critical path]
    C --> D[Allocate end-to-end deadline]
    D --> E[Set timeouts by phase and dependency]
    E --> F[Propagate deadline and cancellation]
    F --> G[Design retry budget, idempotency, and fallback]
    G --> H[Test slow, hung, and disconnected dependencies]
    H --> I[Measure timeouts, resource cleanup, and side effects]
    I --> J{Meets criteria?}
    J -->|No| K[Adjust budget or error behavior]
    K --> H
    J -->|Yes| L[Save configuration, runbook, and ORR evidence]
```

Perform these steps on critical business flows first, then expand to other endpoints and background jobs. Whenever a timeout changes, evaluate its impact on dependencies, concurrency, retries, and caller SLOs.

## 16. Evidence Required in Operational Readiness Review

In ORR, the team must demonstrate that timeouts form a testable end-to-end policy rather than a collection of disconnected numbers.

| Evidence Group | Contents | Review Question |
|---|---|---|
| API contract | Time limits, timeout semantics, error codes, and client behavior | Does the caller know when a request expires and whether it may retry? |
| Call graph | Call chain, critical path, dependencies, and parallel branches | Where is time being consumed? |
| Timeout configuration | Client, gateway, service, pool, database, broker, and proxy | Does every phase have a limit; is timeout ordering sound? |
| Deadline propagation | Header/RPC context, maximum deadline, and remaining budget | Do inner layers receive the true remaining time? |
| Cancellation | Test results for cancelling downstream calls, queries, and child tasks | Does work stop and release resources on expiration? |
| Retry safety | Retry policy, backoff, jitter, budget, and idempotency | Are retry storms and duplicate side effects prevented? |
| Performance evidence | Latency percentiles, timeout rate, pool wait, and dependency load | Does the budget fit expected load and SLOs? |
| Operations | Dashboards, alerts, runbook, owner, and escalation | Can on-call identify the hop causing timeouts and respond? |

Evidence should include representative traces, versioned timeout configurations, test reports with slow dependencies, cancellation results, query/transaction timeouts, retry tests, and runbooks. Record the environment, version, load, test time, and any unverified limitations.

### Pre-Go-Live Review Questions

- Does every critical journey have an end-to-end deadline aligned with user needs?
- Are per-hop budgets based on measured latency with reserve margin?
- Do gateway, client, and service timeouts nest in the right order?
- Do DNS, pool acquisition, connect, TLS, write, read, query, and transaction have dedicated limits where needed?
- Is the deadline propagated across all internal calls without being reset?
- Does deadline expiration trigger real cancellation, or does the server keep processing?
- Are retries bounded within the original deadline, with backoff/jitter and idempotency for side effects?
- Do queues, jobs, streaming, and long polling have timeouts/TTLs suited to their semantics?
- Do dashboards and alerts separate timeouts by phase and dependency?
- Have slow, hung, and disconnected dependencies been tested and resources verified after cancellation?

## 17. Common Mistakes

- **Setting the same timeout at every layer:** ignores remaining time and per-step overhead.
- **Resetting the full timeout at every hop:** total duration grows with layer depth and exceeds the user deadline.
- **Configuring only a read timeout:** requests can still hang waiting on DNS, connection pool, or connect.
- **Assuming client timeout means the server stopped:** the server or database may keep processing after the caller gives up.
- **Retrying after every timeout:** outcomes may be unknown and side effects may already have occurred.
- **Unbounded retries:** adds extra load and prolongs incidents.
- **Setting database timeouts only in the driver:** queries may continue running on the server if cancellation is not propagated.
- **Using short HTTP timeouts for long jobs:** work gets interrupted mid-flight; use job IDs and dedicated deadlines instead.
- **Applying total timeouts to long-lived streams:** healthy connections get closed while still active; separate idle and operation timeouts.
- **Logging only "timeout":** leaves teams unable to tell which phase or dependency timed out.
- **Using absolute timestamps while ignoring clock skew:** machines with drifting clocks compute remaining budget inaccurately.

## 18. Pre-Go-Live Timeout Checklist

1. Have acceptable user time limits and latency SLIs/SLOs been defined?
2. Have the call chain, critical path, parallel branches, and dependencies been mapped?
3. Is there an end-to-end budget with per-hop timeout allocation?
4. Are DNS, pool, connect, TLS, write, read, and total call timeouts appropriate?
5. Are database statement, lock, transaction, and driver timeouts aligned?
6. Is the deadline propagated across services, with inner layers using remaining budget and enforcing a maximum?
7. Does cancellation stop child tasks and release resources wherever possible?
8. Do retries have limits, backoff, jitter, a retry budget, and proper idempotency?
9. Do queues, messages, jobs, streams, and long polling have dedicated deadline/TTL/idle timeouts?
10. Have slow, hung, and disconnected dependencies been tested under representative load?
11. Are telemetry and alerts in place to separate timeouts by phase, dependency, and cause?
12. Does the runbook cover investigation, blast-radius containment, and handling side effects after timeouts?
13. Do remaining assumptions, limitations, and residual risks have an owner and proper sign-off?

Setting call-chain timeouts ensures a service finishes work within a meaningful limit, frees resources when completion is no longer possible, and protects dependencies from prolonged load. When deadlines are allocated and propagated end-to-end and cancellation and retries are verified, ORR can confirm the service handles slow failures and timeouts consistently before going to production.
