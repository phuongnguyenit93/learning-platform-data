# Allocating Time Budgets Across Downstream Call Chains

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to troubleshoot bottlenecks or leaks. An application request typically traverses multiple steps: waiting in a queue, acquiring a connection, calling one or more downstream services, retrying on errors, parsing results, and constructing a response. Each step consumes time and may hold threads, connections, buffers, or task state.

Setting independent timeouts for individual calls without an overall deadline easily stretches a request well beyond its SLO. For example, suppose three downstream calls each have a 2-second timeout; if executed sequentially, the caller might wait nearly 6 seconds, excluding queue waits, retries, and response processing. Proper design starts with **a single end-to-end time budget**, propagates the remaining budget down to each step, and stops work when insufficient useful time remains.

## 1. Timeouts, deadlines, and retry budgets

These three concepts are related but distinct:

| Concept | Meaning | Scope |
|---|---|---|
| Timeout | Maximum duration for a single operation or phase | Pool acquire, connect, query, read, write, or a single HTTP exchange |
| Deadline | Latest point in time by which the entire logical operation must complete | From request receipt until returning a result or stopping |
| Retry budget | Number of attempts or amount of time/resources permitted for retries | A single operation, a dependency, or an entire service |

For example, suppose a request has a 1,500 ms deadline. An HTTP call has an individual timeout of 800 ms, but if prior queue waiting already took 900 ms, only 600 ms remain for the HTTP call and response processing. You must not start the HTTP call with an 800 ms timeout and let the request exceed its deadline.

A timeout is a local bound. A deadline is a shared bound carried across steps. A retry budget prevents retries from consuming the entire deadline via excessive attempts.

## 2. End-to-end time model

A request may consume time sequentially:

```text
Ingress
  -> admission / queue wait
  -> acquire local resource or connection
  -> downstream A
  -> downstream B
  -> retry backoff / retry attempts
  -> map and serialize response
  -> return to caller
```

Total elapsed time must include both waiting and local processing. A fast downstream call can still make a request miss its deadline if it had to wait on an executor, semaphore, or connection pool before sending.

Frequently overlooked components:

- Queue wait and admission-control wait.
- Connection-pool acquisition or waiting for a concurrency permit.
- DNS resolution, TCP connect, TLS handshake, and proxy negotiation.
- Request write, server processing, response headers, and body read.
- Retry backoff and prior attempts.
- Mapping, decompression, validation, logging, and response serialization.
- Cleanup, cancellation propagation, and returning resources to pools.

## 3. Start from the caller's SLO

Time budgets must derive from the endpoint's or caller's commitment. If an API must respond within 2 seconds at p99, you cannot allocate the full 2 seconds to downstream calls and add local processing on top.

Example 2,000 ms total budget:

| Stage | Illustrative budget |
|---|---:|
| Ingress, auth, and admission | 100 ms |
| Queue and pool acquisition | 150 ms |
| Downstream A | 500 ms |
| Downstream B | 450 ms |
| Retry/backoff reserve | 250 ms |
| Mapping and response serialization | 200 ms |
| Safety margin / cleanup | 350 ms |
| **Total** | **2,000 ms** |

This is an initial allocation for discussion, not a default timeout set. Use actual latency distributions, dependency SLOs, fan-out topology, and the time still needed by the caller.

### Reserve time for the caller

Do not spend the entire deadline on the final downstream call. Reserve a portion for response parsing, mapping, local commit or rollback, metrics emission, cleanup, and writing the response. If a downstream call returns right at the deadline and the application has no time left to serialize, the request still fails from the caller's perspective.

## 4. Allocating budgets for sequential chains

For sequential calls, hop durations add up:

```text
Request deadline: 1,500 ms

Local queue/acquire:   150 ms
Downstream A:          400 ms
Downstream B:          350 ms
Downstream C:          300 ms
Response processing:   150 ms
Safety reserve:        150 ms
                       -------
Total:                1,500 ms
```

When starting hop B, you do not automatically have 1,350 ms just because B's configured timeout is 350 ms; you must compute the remaining deadline after what A actually consumed. If A used 520 ms instead of 400 ms, the budget for B and C automatically shrinks.

Do not assign a fixed timeout to every hop and add them together. Each hop receives `min(configuredHopCap, remainingDeadline - reserveForLaterWork)`.

## 5. Allocating budgets for parallel fan-out

When calling multiple downstream services in parallel, wait time is close to the slowest hop rather than the sum of all hops, but resource costs and failure surface grow with the number of branches.

```text
                 +--> Service A (300 ms) --+
Incoming request +--> Service B (450 ms) --+--> join / aggregate
                 +--> Service C (700 ms) --+
```

If all three start nearly simultaneously, the join can finish after roughly 700 ms plus overhead. However:

- Each branch needs a timeout that does not exceed the shared deadline.
- A slow branch can hold buffers, futures, or connections until cancelled or completed.
- Wide fan-out can trigger connection bursts and concurrent load across multiple dependencies.
- You must define partial-result semantics: fail fast or wait for all branches.
- When one branch fails, other branches do not necessarily need to be cancelled if their results remain useful.

Do not mechanically divide the deadline into three equal parts. Allocate budgets according to each dependency's latency, criticality, and parallelism, while preserving the global deadline for the overall operation.

## 6. Deadlines must cross process boundaries

If service A receives a request with 1,200 ms remaining and calls service B, B needs to know the remaining budget. If A simply uses B's default 1,000 ms timeout, transit time and time already spent by A can push total latency past the caller's deadline.

There are two common representations:

- **Relative timeout:** send the remaining duration, such as 700 ms. Easy to use across hosts because it avoids comparing absolute clocks; transit time may not yet be subtracted, so include a safety margin or update per hop.
- **Absolute wall-clock deadline:** send the expiration timestamp based on epoch time. Hosts must have synchronized clocks and handle clock skew; downstream services must clamp accepted values to a maximum bound.

Never transmit `System.nanoTime()` over the network. Monotonic values are only meaningful within the same process/JVM and cannot be compared across different machines.

### Protocols and contracts

gRPC provides deadlines/cancellation natively in its RPC API and propagates deadlines across outgoing RPCs when the application uses the appropriate context. With plain HTTP, there is no universal deadline header understood identically by every server and client; systems can define an internal header or custom metadata. The contract must specify units, how transit margins are deducted, maximum allowed values, and behavior when headers are missing or malformed.

Never trust a deadline sent by an external client without validation. The server should apply a default deadline if missing, clamp it to the maximum service budget, and prevent callers from requesting unbounded resource retention.

## 7. Use a monotonic clock for internal deadlines

`System.currentTimeMillis()` is a wall clock and can jump due to NTP or system adjustments. Measuring elapsed time and deadlines within the same JVM should use `System.nanoTime()`, which is suited for monotonic time measurement.

Simple deadline class example:

```java
import java.time.Duration;

final class RequestDeadline {
    private final long endNanos;

    private RequestDeadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos;
        try {
            nanos = budget.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("budget is too large", tooLarge);
        }
        if (nanos <= 0 || nanos > Duration.ofDays(1).toNanos()) {
            throw new IllegalArgumentException("budget out of supported range");
        }
        return new RequestDeadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        long remaining = endNanos - System.nanoTime();
        return Math.max(0L, remaining);
    }

    Duration remaining() {
        return Duration.ofNanos(remainingNanos());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
```

This example caps the maximum budget at one day so `nanoTime` addition always stays within the safe comparison range for elapsed intervals. In real applications, the cap is usually much smaller based on the SLO. Never serialize `endNanos`; when crossing process boundaries, pass remaining duration or a wall-clock deadline according to contract.

## 8. Compute timeouts per hop

Each hop should derive its effective timeout from the remaining deadline and its configured cap:

```java
long hopTimeoutNanos(RequestDeadline deadline, Duration hopCap,
                     Duration responseReserve) {
    long remaining = deadline.remainingNanos();
    long reserve = responseReserve.toNanos();
    long usable = remaining - reserve;
    if (usable <= 0) {
        throw new DeadlineExceededException();
    }
    return Math.min(usable, hopCap.toNanos());
}
```

`responseReserve` preserves time for subsequent steps. Validate that `hopCap` is positive and reserve is non-negative during configuration setup; production code should also handle `Duration.toNanos()` overflow. Do not start a call if the remaining budget is lower than the minimum useful duration for the hop.

### Never reset deadlines at each layer

A common anti-pattern is each service creating a fresh deadline as `now + defaultTimeout`. If A has 2 seconds, B creates a new 2-second deadline, and C creates another 2-second deadline, the request can run for 6 seconds or more. Deadlines must be inherited; a service may only clamp them tighter per policy, never extend them.

## 9. Queue waiting is part of the deadline

Tasks waiting in an executor or broker already consume the caller's time. If 100 ms remain on the deadline while expected queue wait is 500 ms, admitting the task into the queue only creates stale work.

Admission control should check:

- Is there enough remaining deadline for queue wait and minimum processing?
- Do queue utilization and oldest task age exceed thresholds?
- Can the task be deferred to a durable workflow instead of holding a request thread?
- Can the service return 429/503 early so the caller can retry later?

When a worker dequeues a task, check the deadline again. Tasks that expired in the queue should be dropped and their payloads/reservations cleaned up; do not send downstream requests that have already lost their value.

## 10. Connection pool acquisition also needs a timeout

A request can wait on a connection pool long before any network timeout begins. If the pool acquire timeout is 2 seconds while only 300 ms remain on the deadline, the request can blow past its deadline right at the resource borrowing step.

Set the effective acquire timeout to `min(poolAcquireCap, remainingDeadline - laterReserve)`. If no connection becomes available before the limit, return an appropriate overload/timeout error. Never hold threads indefinitely in pool wait queues.

When an acquire timeout occurs, no connection lease exists to release. If cancellation arrives right after a lease is granted, the caller must return the lease exactly once and ensure no background operation continues using it.

## 11. Distinguish timeouts across network phases

A network call has multiple phases, each with distinct failure modes:

| Phase | Example limit | When expired |
|---|---|---|
| DNS resolution | Resolver timeout | Unable to resolve address within allowed time |
| Pool acquire | Acquisition timeout | Unable to obtain a connection/stream slot |
| TCP connect | Connect timeout | Unable to establish a socket |
| TLS handshake | Handshake timeout or overall request timeout | Unable to complete authentication/negotiation |
| Request write | Write timeout or transport deadline | Unable to finish sending payload |
| Server processing | Server-side deadline | Server fails to process in time |
| Response read | Read/response timeout | No subsequent data received |
| Body consumption | Overall deadline/body limit | Reading body takes too long or is too large |

Not all libraries expose separate timeouts for every phase. Some only provide connect timeout and an overall request/response timeout. Read the client contract and measure phase timings; do not assume `readTimeout` also bounds DNS resolution or pool wait.

## 12. HTTP client: request timeout and overall deadline

With Java `HttpClient`, you can configure connect timeout on the client and a timeout on each `HttpRequest`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

long remaining = deadline.remainingNanos();
if (remaining <= 0) throw new DeadlineExceededException();

HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
    .timeout(Duration.ofNanos(remaining))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

This example uses the remaining deadline as the request timeout. `connectTimeout` only configures the connection limit per the client contract; it does not replace request timeout or overall deadline. `BodyHandlers.ofString()` materializes the response body onto the heap, so bound body bytes or use a streaming handler for large responses.

Never set a request timeout larger than the remaining time. With streaming responses, keep the deadline active while the consumer reads the body; receiving response headers does not mean the logical operation is finished.

## 13. JDBC: pool acquire, query timeout, and network timeout

JDBC involves distinct limits:

- Pool acquisition timeout: time spent waiting to borrow a `Connection`; typically configured by the pool implementation.
- `Statement.setQueryTimeout(seconds)`: statement timeout per driver/database contract.
- `Connection.setNetworkTimeout(executor, milliseconds)`: bound on waiting for a network response per JDBC API; the connection may be closed upon expiration.
- Transaction timeout: limit on transaction duration if supported by the framework/database.
- Overall deadline: encompasses queueing, pool acquire, query, fetch, mapping, and response.

`setQueryTimeout()` takes whole seconds, so it may lack resolution for sub-second budgets. Rounding up can exceed the deadline; if the driver only supports seconds, keep an application-level reserve and overall deadline, and consider appropriate cancellation APIs. Network timeout does not replace query timeout.

Upon query timeout or cancellation, verify that the statement actually stopped and the connection is returned to the pool or evicted if its state is no longer safe. Never return a connection to the pool while a query/driver operation is still using it.

## 14. gRPC deadlines and cancellation

gRPC supports deadlines on RPCs. With Java stubs, you can derive a stub bounded by the remaining time:

```java
import java.util.concurrent.TimeUnit;

long remaining = deadline.remainingNanos();
if (remaining <= 0) throw new DeadlineExceededException();

MyServiceGrpc.MyServiceBlockingStub boundedStub =
    stub.withDeadlineAfter(remaining, TimeUnit.NANOSECONDS);
Response response = boundedStub.getData(request);
```

When the deadline expires, gRPC can cancel the RPC and return `DEADLINE_EXCEEDED`; cancellation can be propagated to the server handler. The server must still check cancellation/deadlines in code and stop interruptible work. Never assume every database query or native call aborts immediately on its own.

Do not create a longer new deadline on each outgoing RPC. Propagate the current context/deadline or compute the remaining time and clamp it according to downstream policy.

## 15. Retries must use the remaining deadline

Retries consume both backoff time and the duration of the new attempt. A sound retry policy requires:

- Retrying only transient errors and safe/idempotent operations or operations carrying an idempotency key.
- A finite `maxAttempts`, clearly specifying whether it includes the first attempt per contract.
- Exponential backoff with jitter, honoring `Retry-After` if provided by the API.
- Checking the deadline before sleeping and before starting a new attempt.
- Preserving the response reserve and cleanup budget.
- Never retrying certificate, validation, or authorization errors, or non-replayable requests.

Before each retry, calculate `remaining = deadline - now`. If `backoff + minimumUsefulAttempt + responseReserve > remaining`, stop retrying and return the current error. Never reset the timeout back to its initial value.

## 16. Retry example with deadline and backoff

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    long remaining = deadline.remainingNanos();
    long usable = remaining - responseReserve.toNanos();
    if (usable <= minimumAttempt.toNanos()) {
        throw new DeadlineExceededException();
    }

    Duration attemptTimeout = Duration.ofNanos(
        Math.min(usable, perAttemptCap.toNanos()));

    try {
        return callDownstream(attemptTimeout);
    } catch (TransientFailure failure) {
        if (attempt == maxAttempts) throw failure;

        Duration delay = backoffWithJitter(attempt);
        long afterDelay = deadline.remainingNanos() - delay.toNanos();
        if (afterDelay <= responseReserve.toNanos()
                + minimumAttempt.toNanos()) {
            throw failure;
        }
        sleepInterruptibly(delay);
    }
}
throw new IllegalStateException("unreachable");
```

This is pseudocode: `callDownstream()` must apply the actual timeout to the client; `sleepInterruptibly()` must honor interrupts and cancellation; backoff must be capped and guard against duration overflow. In async/reactive code, schedule retries with a timer instead of blocking an event loop or holding a platform thread asleep.

## 17. Retry budgets differ from maxAttempts

`maxAttempts` bounds how many times a single operation can be tried. A retry budget can bound total retries across a service or dependency within a time window—for example, allowing only a small ratio of retries relative to original requests.

Useful budget levels:

- Per-operation: maximum attempts for the current request.
- Per-destination: limits retry traffic to a failing dependency.
- Per-tenant: prevents one tenant from exhausting retry capacity.
- Service-wide: limits retry amplification during an outage.
- Fleet-wide: limits aggregate retries across all replicas when a dependency shares a quota.

When a retry budget is exhausted, fail fast or return a caller-retryable error per contract; never keep enqueuing retries indefinitely. A per-process token bucket multiplies by replica count, so it does not automatically provide a fleet-wide cap.

## 18. Multi-layer retries multiply deadlines and load

Suppose the caller retries 2 times, the API gateway retries 2 times, and the HTTP client retries 2 times. If each layer counts attempts independently, one logical operation can trigger far more network exchanges than expected. Each layer's backoff also compounds, and deadlines can be unintentionally reset.

Countermeasures:

- Designate one primary layer responsible for retries per dependency.
- Propagate deadline and attempt/retry metadata per an internal contract.
- Disable or reduce hidden retries in SDKs/service meshes when the application layer already retries.
- Account for redirects, retries, and transport retries performed automatically by libraries.
- Track logical request counts versus physical attempt counts.
- Do not retry errors already retried sufficiently by a lower layer.

Not every transport retransmission is an application retry. TCP packet retransmission is a transport mechanism; an HTTP/RPC retry is a new execution of an operation. Metrics must distinguish the two layers.

## 19. Cancellation: timeout does not mean work has stopped

When a caller times out, the caller may stop waiting while downstream work keeps running if cancellation is not propagated or handled. The system then discards the result while continuing to consume CPU, connections, DB slots, and memory.

Actions needed:

- Propagate cancellation tokens/contexts to outgoing calls.
- Cancel futures/RPCs when the deadline expires or the caller disconnects.
- Check cancellation between long CPU steps and batch processing loops.
- Call statement cancel if supported by the driver, and verify the query stopped.
- Never release buffers/connections while the background operation is still using them.
- Provide a grace period for cleanup and metrics for cancellation completion.

`CompletableFuture.orTimeout()` completes the future exceptionally on expiration, but does not guarantee background threads or I/O are interrupted. Invoke transport/client cancellation APIs and design cooperative cancellation in workers.

## 20. Cleanup and resource lifecycle when deadlines expire

Timeouts can occur at any stage. Each owner must know what to clean up:

| Resource | On timeout/cancel |
|---|---|
| Queue reservation | Release if the task was rejected/expired before running |
| Semaphore permit | Release when the operation actually terminates |
| HTTP response body | Close/cancel stream; never hold bodies during retries |
| JDBC ResultSet/Statement | Close/cancel per driver contract |
| Connection lease | Return to pool after the operation stops; evict if protocol state is unsafe |
| ByteBuf/direct buffer | Release per ownership; never release while a consumer still uses it |
| Temporary file | Delete if the operation did not commit or is no longer needed |
| Timer/future/task | Cancel timer and clean up callbacks/references |

Do not release a resource merely because the deadline has passed if background code is still using it. A deadline requests stopping; ownership ends only when the consumer has genuinely stopped.

## 21. Deadline-aware admission control

Before accepting a task or starting a downstream call, inspect remaining time and minimum estimates:

- Expected queue wait.
- Pool acquisition time.
- Minimum useful service time.
- Response/cleanup reserve.

If insufficient time remains, reject early. This avoids spending resources on work guaranteed to miss its deadline.

For example, if 80 ms remain on the request while downstream p95 is 250 ms, starting the call increases connection and queue load with a very low probability of success. Depending on semantics, return deadline exceeded or defer to an async workflow.

## 22. Hedged requests and speculative execution

Some systems send a second request to another replica when the first request exceeds a hedge threshold, using whichever valid result arrives first. This can cut tail latency, but generates extra load and connection usage.

Consider hedging only when:

- The operation is idempotent/read-only or deduplicated.
- There is a shared deadline and a cap on hedge count.
- A per-destination concurrency/rate budget exists.
- Losing branches are cancelled immediately once a valid result arrives.
- Hedge rate and duplicate work are monitored.

Hedging is not a free retry. If all requests are slow because the dependency is overloaded, duplicating requests worsens the incident. Hedge only when tail latency stems from replica variance and the dependency has headroom.

## 23. Client, server, and proxy timeouts must be aligned

A request may traverse a client, gateway, service A, service B, load balancer, and database. If timeouts are uncoordinated, an outer layer can close the connection before inner layers stop processing.

Principles:

- The caller's deadline is the highest bound of the logical operation.
- Each service uses a timeout less than or equal to the remaining deadline.
- Proxy/load balancer idle and request timeouts must match the service contract.
- Servers should stop processing when the client cancels if semantics permit.
- Never configure server timeouts much longer than the caller's, causing orphaned work to continue.
- Reserve time to clean up and send error responses before the outer deadline.

Do not set the same static timeout across every layer without accounting for overhead. Timeouts should nest logically by scope, while deadline propagation acts as the overarching guardrail.

## 24. Deadlines with streaming responses

Receiving response headers does not mean the response body has been consumed. For streaming, the deadline must remain enforced during body reads and downstream processing.

Set separate limits for:

- Waiting for headers.
- Idle time between chunks if supported by the client.
- Total body read duration.
- Total bytes and expanded/decoded bytes.
- Consumer processing time per chunk and for the entire operation.

Never reset an idle timeout on every chunk while forgetting the overall deadline; a server could trickle one byte periodically to keep a stream alive indefinitely. The overall deadline must still terminate the operation.

## 25. Clock skew and deadlines across multiple machines

Absolute epoch deadlines depend on machine clocks. If a downstream clock runs fast, it may consider the deadline expired early; if slow, it may overrun the deadline. NTP reduces skew but does not eliminate it completely.

With relative timeout propagation, each hop receives the remaining duration and starts a local monotonic timer. Transit time is not automatically subtracted if the sender sends only the duration at send time; subtract a safety margin or use a protocol like gRPC that manages deadline propagation. Never transmit monotonic timestamps across hosts.

At trust boundaries, clamp deadlines to the maximum service budget and do not allow an external header to extend a deadline. Record the deadline source (client, gateway, service default) without logging sensitive data.

## 26. Observability for deadlines and downstream chains

Track both the logical request and each hop:

| Metric | Meaning |
|---|---|
| End-to-end duration | Total request duration |
| Deadline remaining at hop start | Budget left when starting each dependency |
| Queue wait / pool acquire wait | Wait time prior to execution |
| Per-hop duration | Latency of each downstream call |
| Timeout count by phase | DNS/connect/TLS/read/query/pool timeouts |
| Deadline exceeded count | Requests exhausting the overall deadline |
| Retry attempts and backoff | Attempt count and wait times |
| Retry budget exhausted | Stopped due to retry budget exhaustion |
| Cancellation requested/completed | Distinguish issuing cancel from actually stopping |
| Orphaned work after caller timeout | Work continuing after the caller stopped waiting |
| Pool pending/active | Resource pressure while waiting on downstream |
| Response/body processing time | Time spent after receiving headers |

Trace each logical operation as a parent span with child spans per dependency. Record remaining deadline, attempt number, timeout phase, and cancellation reason as attributes with controlled cardinality. Never log raw payloads, tokens, or secrets.

### Recommended alerts

- Deadline exceeded increases even though per-hop latencies have not crossed configured timeouts.
- Queue/pool wait dominates end-to-end duration.
- Retry attempts spike alongside downstream 429/503/timeouts.
- Cancellation requested is high while completion is low.
- Orphaned work continues holding connections/threads after caller timeouts.
- One downstream dependency consumes most of the deadline across multiple endpoints.
- End-to-end p99 degrades due to fan-out or response processing.

## 27. Procedure for investigating deadline overruns

1. Identify the overall deadline and the deadline source.
2. Inspect traces to separate ingress, queueing, pool wait, each downstream hop, and response processing.
3. Check remaining deadline at the start of each hop; determine which hop takes too much of the budget.
4. Break down timeouts across DNS, connect, TLS, server, read, pool, and query.
5. Count retries, redirects, and hedges, and check for multi-layer retries.
6. Inspect fan-out: slowest branch, partial-result policy, and cancellation.
7. Verify whether timeouts actually stop workers, transport exchanges, and database operations.
8. Check queue/pool occupancy and resources held after timeouts.
9. Tune per-hop caps, reserves, concurrency, retry budgets, and admission control.
10. Re-run load tests at p95/p99 and under degraded downstream conditions.

Never raise the overall timeout solely to reduce timeout errors if the root cause is queue backlog or a retry storm. Increasing timeouts keeps threads, connections, and memory held longer, spreading overload.

## 28. Testing deadlines and cancellation

Tests should cover:

1. A sequential downstream call that is fast, slow, and times out.
2. Parallel fan-out with one slow branch and one failing branch.
3. Queue wait and pool acquire consuming nearly the entire deadline.
4. Remaining deadline smaller than the minimum useful attempt.
5. Backoff exceeding remaining time so retries are skipped.
6. Retry succeeding while still preserving the response reserve.
7. Multi-layer retries to verify attempt amplification.
8. Deadlines propagated across two or more processes.
9. Clock skew and deadline propagation via relative timeouts.
10. Caller disconnect and cancellation propagation.
11. Slow HTTP streaming body that sends chunks periodically.
12. JDBC query timeout/cancel and connection pool return.
13. Async future timeout while the background task continues running.
14. Shutdown/cancellation while buffers or connections are in use.
15. Missing, malformed, or over-policy deadline headers.

Measure end-to-end duration, per-hop remaining budget, resource hold time, cancellation completion, and orphaned work. Tests must verify not only that the response timed out, but that background work stopped and resources were cleaned up.

## 29. End-to-end example: API calling three downstream services

An API has a 1,800 ms deadline. It needs to fetch profile, inventory, and pricing. Profile runs sequentially first; inventory and pricing run in parallel afterward.

```text
Deadline: 1,800 ms
  ingress + queue + pool:       200 ms
  profile (sequential):         350 ms
  inventory (parallel):         500 ms
  pricing (parallel):           650 ms
  join + mapping + response:    200 ms
  safety reserve:               100 ms
                                ------
  Total budget:                1,800 ms
```

When profile takes 500 ms instead of 350 ms, the remaining allocation does not stay untouched. Inventory and pricing receive budgets based on the remaining deadline, capped by each service's configured cap. If pricing requires at least 300 ms but only 250 ms remain after the response reserve, the API should skip that branch per partial-result policy or fail fast; never send a request guaranteed not to finish.

Retries are allowed only if the operation is idempotent, retry budget remains, and `backoff + attempt + response reserve` fits inside the deadline. When the deadline expires, cancel still-running branches and release connections/buffers only after each branch has actually stopped.

## 30. Review checklist

When reviewing a timeout/deadline policy, verify:

1. Is there a single end-to-end deadline per logical operation?
2. Is the deadline propagated over outgoing RPC/HTTP according to contract?
3. Is a monotonic clock used in-process while avoiding sending `nanoTime` over the network?
4. Are externally supplied deadlines validated and clamped?
5. Are queue wait and pool acquisition accounted for within the deadline?
6. Does per-hop timeout use `min(cap, remaining - reserve)`?
7. Are sequential and parallel fan-out allocations using the right semantics?
8. Is time reserved for mapping, response writing, cleanup, and the caller?
9. Do DNS/connect/TLS/write/read/query/body timeouts match the exact API scope?
10. Do retries enforce idempotency, max attempts, backoff, jitter, and remaining-budget checks?
11. Are multi-layer retries and hidden transport retries accounted for?
12. Does cancellation propagate downstream and verify that tasks actually stop?
13. Are resources released only after consumers are no longer using them?
14. Does streaming enforce an overall deadline, idle timeout, and byte limit?
15. Do metrics/traces capture per-hop duration, remaining budget, timeout phase, and orphaned work?

## 31. Key takeaways

- Timeouts bound a single operation or phase; deadlines bound the entire logical operation; retry budgets cap the count or volume of retries.
- The total deadline must encompass ingress, queueing, pool acquisition, DNS/connect/TLS, downstream calls, retries, response processing, and cleanup.
- For sequential chains, hop times add up; for fan-out, joins wait for the slowest branch while resource costs scale with branch count.
- Never grant independent fixed timeouts that allow total time to exceed the SLO; each hop uses the remaining deadline after reserves.
- Use `System.nanoTime()` for internal elapsed time and deadlines; never send monotonic timestamps across process boundaries.
- Across process boundaries, propagate remaining timeout or an absolute deadline per contract; handle transit time, clock skew, trust, and maximum caps.
- Queue wait and pool acquisition are part of the deadline; reject early if no useful time remains.
- HTTP/JDBC/gRPC have different timeout semantics; never assume one timeout covers every phase.
- Retry only when the operation is safe, with attempt caps, backoff/jitter, and sufficient remaining budget.
- Timeouts do not automatically guarantee background work stops; propagate cancellation and verify cleanup.
- Never release connections, buffers, or permits while workers still use them; ownership ends when the operation genuinely stops.
- Monitor remaining deadline at each hop, queue/pool wait, retries, cancellation completion, and orphaned work.

Allocating time budgets across downstream chains helps requests finish within SLOs and prevents expired work from holding threads, sockets, connection pools, or buffers. When a single deadline is propagated end-to-end, each hop consumes only the remaining budget, retries carry their own budget, and cancellation is tied to real resource lifecycles, the application can handle downstream failures without amplifying load or leaving orphaned work behind.
