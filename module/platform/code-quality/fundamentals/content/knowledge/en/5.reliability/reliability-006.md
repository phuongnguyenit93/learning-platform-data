# Bounding Timeouts, Retries, and Workload

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a single slow call can exhaust connections, threads, and memory, triggering cascading failures.
2. Distinguish **per-operation timeout**, **overall request deadline**, **retry**, and **concurrency limits**.
3. Choose retry conditions, attempt caps, exponential backoff, and jitter suited to the safety of the operation.
4. Design bounded queues, early rejection, and backpressure so the system does not accept work beyond its capacity.
5. Apply and test these mechanisms in Java applications while recognizing trade-offs in latency, correctness, and user experience.

In the **CODE_QUALITY_FUNDAMENTALS** module, reliability is one of the properties that determine whether source code is trustworthy, understandable, and easy to change. A program with correct business logic can still be unreliable if external dependencies hang too long, retries run without bounds, or work piles up in unbounded queues.

**Core idea:** Every request needs finite budgets for **time**, **attempt count**, and **consumed resources**. These three limits must be designed together, because no single mechanism alone suffices to protect the system.

## 1. Outages Start with One Slow Operation

Consider an ordering service handling requests as follows:

~~~mermaid
flowchart LR
    C[Customer sends request] --> O[Order Service]
    O --> P[Payment Service]
    O --> I[Inventory Service]
    O --> D[Database]
~~~

Under normal conditions, checking stock takes about 100 ms. One day, the inventory service slows down so calls take 10 seconds. If **Order Service** waits with no time limit:

1. Each request holds a worker thread or a slot in the connection pool.
2. New requests keep arriving, growing the count of waiting tasks.
3. Queues fill up; latency climbs even for requests with no business errors.
4. If the application automatically retries every request, calls to the inventory service multiply and can slow the overloaded service further.
5. Once resources are exhausted, a fault in one dependency spreads to the rest of the system.

Suppose a steady-state system completes 100 requests/second on average and each request takes 0.2 seconds. By the approximation **L = λ × W** (Little's Law in steady state), average in-flight requests are roughly **20**. If processing time jumps to 2 seconds while maintaining the same throughput, concurrent requests can rise to roughly **200**. When arrival rate exceeds processing capacity, the steady-state assumption breaks down and queues can grow unboundedly.

The takeaway here is not "always cap at 20 or 200 requests," since real capacity must be measured. What matters is that **rising latency causes waiting work to accumulate**. Software must know when to stop waiting, stop retrying, and reject work once limits are reached.

## 2. Timeout: Limiting Wait Time for a Single Operation

A **timeout** is the maximum duration a component is willing to wait for a given operation before treating it as failing to complete on time.

A network call can involve multiple phases:

| Limit type | What does it protect? | What to watch out for |
| --- | --- | --- |
| **Connection timeout** | Time to establish a connection to the target host | Does not necessarily cover total request processing time |
| **Read/response timeout** | Time waiting for data or response, per library semantics | Some libraries bound each socket read, others bound the whole request; check the API contract |
| **Request/attempt timeout** | Time allocated to a single dependency call attempt | May span multiple phases, yet usually excludes work before/after the call |
| **Queue wait timeout** | Time work is allowed to wait in a queue | If excluded from total budget, requests can expire before processing even starts |
| **Overall deadline** | Final cutoff timestamp for the entire business request | Must subtract time already spent processing, waiting on retries, and calling dependencies |

Names are not strictly identical across HTTP clients, JDBC drivers, or message brokers. When configuring them, verify **when the timer starts and stops**, which exception fires on expiration, and whether the remote operation actually stops.

### Timeout does not mean the remote operation was canceled

When a client times out, the client knows **it has not received a result in time**. That does not prove the server never ran the task. For example, a client sends a payment request, the server commits the transaction, and the connection drops before returning the response. If the client retries as a brand-new payment, the customer risks being charged twice.

Therefore:
- For **read operations that do not mutate state**, retrying is usually safer, though you must still respect the service's actual contract.
- For **write operations or those with side effects**, account for **idempotency**: repeating the same request creates no extra unwanted effects. Use an idempotency key recognized and stored by the service, or a transaction-status check.
- Canceling a request on the client side does not automatically undo work already performed on the server.

### How to set timeouts

No single number fits every system. Combine actual latency profiles, load variance, user expectations, network conditions, and overall budgets.

Illustrative example: an API must respond within at most **3 seconds**. If internal processing needs around 300 ms and the inventory call needs one or two attempts, per-attempt timeout must stay well below 3 seconds. It makes no sense to give the inventory call a 5-second timeout and still allow multiple retries without checking total elapsed time.

Timeouts that are too **short** raise false failures and unnecessary retries. Timeouts that are too **long** tie up resources too long. Base initial values on measured dependency latency distributions, then tune using timeout rates and realistic load tests.

## 3. Deadline: Shared End-to-End Time Budget

A **deadline** is the final point in time by which a request is permitted to continue. If the entire operation must finish before a cutoff, each component may use only the **remaining time**, never minting a fresh full timeout on its own.

Suppose a request has a 2,000 ms budget:

~~~text
Request start                                        Deadline
|---------------------------------------------------------|
0 ms                                                   2000 ms

Auth         Call A       Retry wait   Call A #2      Process result
|--100 ms--|---600 ms---|---200 ms---|----700 ms----|---?---|
                                                     400 ms left
~~~

In this example, after 1,600 ms only **400 ms** remain for final processing and any other steps. You cannot start another dependency call with a fresh 2,000 ms timeout and still honor the original deadline.

You can model the simple budget as:

~~~text
Remaining time = deadline - current time
Attempt timeout = min(max timeout per attempt, remaining time)
~~~

When measuring elapsed intervals within the same Java process, use the monotonic clock **System.nanoTime()** so system wall-clock adjustments cannot skew elapsed-time math. When propagating deadlines across processes, choose an explicit contract (such as an absolute timestamp or remaining milliseconds) and account for network latency, clock skew, and budget reserved for response handling.

**Deadlines must include queue wait time and backoff.** If a request already expired before a worker pulled it off the queue, continuing work wastes resources on a result the caller no longer wants.

## 4. Retry: Recovering from Transient Faults Without Worsening Outages

**Retry** means re-executing an operation after a previous attempt failed or did not respond in time. It helps when faults are **transient**, such as brief connection blips or momentary dependency overload.

Retries also consume resources and can amplify incidents. If 100 requests fail simultaneously and each retries up to three times, total calls jump to **300** in the worst case. If three service layers each independently retry three times, one user request can trigger **3 × 3 × 3 = 27** calls to the bottom layer, depending on topology and failure points.

### Retry only when both necessary and safe

| Situation | Typically appropriate handling | Reason |
| --- | --- | --- |
| Transient connection drop, connect timeout | Bounded retry may be appropriate | Issue may clear quickly; must consider whether the operation has side effects |
| HTTP 429 Too Many Requests | Retry only within budget, honoring server wait hints | Client may be sending too fast |
| HTTP 503 Service Unavailable | Bounded retry, prioritizing **Retry-After** if present | Service may be overloaded or under maintenance |
| HTTP 502/504 at gateway | May retry safe operations within remaining budget | Failure may stem from a transient downstream issue |
| HTTP 400 due to invalid data | Usually do not retry identical payload | Resending does not fix bad input |
| HTTP 401/403 | Do not retry blindly | Fix authentication/authorization rather than repeating requests |
| HTTP 404 | Typically do not retry unless contract expects eventual appearance | May be a valid business state |
| Certificate validation or config error | Fix configuration or infrastructure | Retrying repeats an error unlikely to self-heal |
| Timeout creating transaction or payment | Retry only with deduplication and status verification | Server may have already executed the task |

This list is guidance; final decisions must rest on **the API contract and specific error type**. Notably, an HTTP POST request is not naturally safe to retry. Some POST endpoints are made idempotent via idempotency keys, which must be guaranteed by the receiver.

### Limiting attempt counts

A retry policy must clearly answer:
1. **Which conditions are retryable?** Only recoverable transient errors; never retry every exception.
2. **How many maximum attempts?** Distinguish **attempts** (including the initial try) from **retries** (attempts after failure).
3. **How long to wait between attempts?** Must `Retry-After` from the server be honored?
4. **When to stop?** Max attempts reached, deadline expired, request canceled, or circuit breaker opened.
5. **Who owns retries?** Avoid nested layers retrying independently without sharing a budget.

Setting **maxAttempts = 3** alone does not bound total duration. If each wait is long and backoffs are large, total elapsed time can still exceed expectations.

### Exponential backoff and jitter

If clients retry immediately, many clients can synchronize and trigger a fresh wave of load. **Exponential backoff** increases wait times between attempts, with an upper cap so delays do not grow unboundedly.

A common formula:

~~~text
wait_cap_n = min(max_cap, base_wait × 2^(n - 1))
actual_wait_n = random(0, wait_cap_n)    // full jitter
~~~

With a 100 ms base wait and 800 ms cap, the first three caps are 100, 200, and 400 ms. Full jitter picks uniformly at random from 0 up to the cap, preventing clients from waking up simultaneously. This is **one policy option**, not an overload guarantee; consider load distribution and business traits.

Some 429 or 503 responses include **Retry-After** (seconds or an HTTP date). When present, clients should obey valid hints within the deadline. If the server asks to wait 5 seconds yet the user only has 300 ms left in the budget, the sensible answer is to **stop early** instead of blowing the deadline or calling before the server requested.

## 5. Java Example: GET with Timeout, Deadline, and Bounded Retry

The example below illustrates a **GET query guaranteed by the provider to have no side effects**. Assumed policy:

- Overall call deadline: 3 seconds.
- Connect timeout: 250 ms.
- Per-attempt timeout: up to 700 ms or remaining budget.
- Max 3 attempts (i.e., at most 2 retries).
- Retry only on connect timeout, connection refused, or HTTP 408/429/502/503/504.
- For **numeric-seconds** `Retry-After`, never retry earlier than the server's hint; this simplified demo does not parse **HTTP-date** format.
- Exponential backoff with full jitter between attempts, stopping if insufficient deadline remains.

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedGetClient {
    private static final int MAX_ATTEMPTS = 3;
    private static final Duration TOTAL_BUDGET = Duration.ofSeconds(3);
    private static final Duration PER_ATTEMPT = Duration.ofMillis(700);

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(250))
            .build();

    public String get(URI uri) throws IOException, InterruptedException {
        long deadline = System.nanoTime() + TOTAL_BUDGET.toNanos();
        IOException lastFailure = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remainingNanos = deadline - System.nanoTime();
            if (remainingNanos <= 0) {
                break;
            }

            Duration requestTimeout = Duration.ofNanos(
                    Math.min(PER_ATTEMPT.toNanos(), remainingNanos));
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(requestTimeout)
                    .GET()
                    .build();

            HttpResponse<String> response = null;
            long serverWaitMillis = 0L;
            try {
                response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
            } catch (HttpTimeoutException | ConnectException transientError) {
                lastFailure = transientError;
            }
            // InterruptedException propagates to caller for cancellation handling.

            if (response != null) {
                int status = response.statusCode();
                if (status >= 200 && status < 300) {
                    return response.body();
                }
                if (!isRetryable(status)) {
                    throw new IOException("HTTP non-retryable: " + status);
                }

                lastFailure = new IOException("HTTP retryable: " + status);
                if (status == 429 || status == 503) {
                    // Demo supports numeric-seconds Retry-After.
                    // Production code should support HTTP-date and explicit policies too.
                    String hint = response.headers()
                            .firstValue("Retry-After")
                            .orElse(null);
                    if (hint != null) {
                        try {
                            long seconds = Long.parseLong(hint.trim());
                            if (seconds >= 0) {
                                serverWaitMillis =
                                        TimeUnit.SECONDS.toMillis(seconds);
                            }
                        } catch (NumberFormatException ignored) {
                            // HTTP-date format not handled in this demo.
                        }
                    }
                }
            }

            if (attempt == MAX_ATTEMPTS) {
                break;
            }

            long backoffCap = Math.min(800L, 100L << (attempt - 1));
            long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(backoffCap + 1);
            long delayMillis = Math.max(jitterMillis, serverWaitMillis);
            long remainingMillis = TimeUnit.NANOSECONDS.toMillis(
                    Math.max(0L, deadline - System.nanoTime()));

            if (remainingMillis <= delayMillis) {
                break; // Not enough time left for a meaningful retry.
            }
            Thread.sleep(delayMillis);
        }
        throw new IOException(
                "GET failed within attempt/deadline limits", lastFailure);
    }

    private static boolean isRetryable(int status) {
        return status == 408 || status == 429
                || status == 502 || status == 503 || status == 504;
    }
}
~~~

**Scope of the example:** The code uses standard Java 17 APIs with no external HTTP library. It focuses on coordinating the three limits, **not on providing a production-ready HTTP client**. Production systems must also address library-specific `IOException` classification, proxy/TLS errors, date-based `Retry-After`, connection pooling, telemetry, request cancellation, and externalized configuration, tested against stub servers. Configure thresholds per dependency, and note that **Thread.sleep** blocks a thread while waiting, making it unsuitable under very high concurrency—use async execution and schedulers when scaling up.

The code avoids retrying every **IOException**: certificate or configuration errors are unlikely to be transient. If the request is interrupted (**InterruptedException**), the method propagates the exception instead of swallowing it and continuing; callers handle cancellation properly.

### Why check both attempt count and deadline?

Suppose attempt 1 takes 700 ms and waits 100 ms; attempt 2 takes 700 ms and waits 200 ms. Even with one attempt left, the program must check **remaining budget** before starting. When budget is nearly gone, queuing another attempt only for it to expire immediately accomplishes nothing.

In longer workflows spanning multiple services, this client call must also operate within the **overall deadline of the root request**. A 3-second local client budget is inappropriate if the caller only has 500 ms remaining; pass the remaining budget into the client instead.

## 6. Bounding Workload: Preventing Overload When Too Many Requests Arrive

Timeouts and retries control outbound calls; they **do not automatically stop** an application from accepting more incoming work than it can handle.

A system typically has finite resource limits:
- Active threads and connections.
- Concurrent calls to downstream dependencies.
- Items waiting in queues.
- Memory allocated for requests and buffers.
- Database write throughput or quota-limited API rates.

When accepted work exceeds processing rate for a sustained period, **unbounded queues** mask overload briefly yet lead to high latency, heavy memory usage, or OOM.

### Distinct workload-control mechanisms

| Mechanism | What does it bound? | When to use? |
| --- | --- | --- |
| **Concurrency limit / bulkhead** | Number of tasks executing concurrently | Protect threads, connection pools, and finite-capacity dependencies |
| **Bounded queue** | Number of tasks allowed to wait | Prevent unbounded backlogs; establish explicit rejection points |
| **Rate limit** | Number of requests accepted per time window | Protect quotas and smooth incoming arrival rates |
| **Backpressure** | Signal telling producers to slow down or pause | Cooperating pipelines, streams, or producer-consumer flows |
| **Load shedding / rejection** | Rejecting excess work when waiting is untenable | Keep the service operational within capacity instead of total collapse |

Rate limits and concurrency limits are **not equivalent**. 50 requests/second is easy if each takes 10 ms, yet causes overload if each holds resources for 20 seconds. Conversely, capping concurrency at 10 does not directly bound requests/second when each task finishes extremely fast.

### Java example: ThreadPoolExecutor with a bounded queue

~~~java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedJobRunner implements AutoCloseable {
    private final ThreadPoolExecutor executor =
            new ThreadPoolExecutor(
                    4, 4,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(32),
                    new ThreadPoolExecutor.AbortPolicy());

    public boolean trySubmit(Runnable job) {
        Objects.requireNonNull(job, "job");
        try {
            executor.execute(job);
            return true;
        } catch (RejectedExecutionException rejected) {
            return false;
        }
    }

    @Override
    public void close() {
        executor.shutdown();
    }
}
~~~

With this illustrative setup, at most **4 tasks run concurrently** and **32 wait in the queue**; when both workers and queue are full, new tasks are rejected via **AbortPolicy**, which this API converts to **false**. If the executor is closed, new submissions are also rejected.

The upstream application must decide how to respond to **false**: return an understandable overload status, ask clients to slow down, or route to durable storage if business rules allow. **Never silently drop work** that was promised to be completed.

**The numbers 4 and 32 are purely illustrative**, not universal recommendations. Pool and queue sizes must derive from load, execution duration, connection limits, and latency budgets. Larger queues do not increase processing throughput; they only let more requests wait.

**Java note:** Some thread-pool factory helpers create unbounded queues by default depending on configuration. For components requiring overload protection, inspect the exact queue type, capacity, and rejection policy of the executor in use.

### Queues must also respect deadlines

A request with a 1-second budget that sits in a queue for 2 seconds has already expired before a worker picks it up. Proceeding wastes resources on work the client may no longer wait for.

Practical designs need to:
- Record **arrival time** or deadline for each job.
- Check remaining time when dequeuing and before causing side effects.
- Avoid holding slots or locks for canceled jobs.
- Define clearly how expired/rejected jobs are handled and how users learn the outcome.
- For critical background jobs, consider durable queues, acknowledgements, retries, and dead-letter queues rather than RAM-only queues.

## 7. Backpressure and Load Shedding: Responding When Capacity Is Insufficient

**Backpressure** is the ability of a slower consumer to signal or impose limits so producers slow down. In producer-consumer pipelines, it prevents unbounded work buildup. When producers cannot slow down, receivers must reject, coalesce, or drop work per contract.

**Load shedding** means proactively refusing excess work beyond safe capacity, typically prioritizing critical flows. Examples:
- An API returns **429 Too Many Requests** when a client exceeds its quota.
- An overloaded service returns **503 Service Unavailable** with sensible retry guidance.
- A product page can omit secondary recommendations when the recommendation service is slow, if product requirements allow.
- A payment system must never arbitrarily return "success" using fallback data or skip mandatory checks.

Limits should reflect business priorities: critical tasks can receive dedicated capacity, while lower-priority background tasks are throttled or deferred. This ties directly to **bulkheads**: isolating resources so issues in one group cannot consume all threads/connections of another.

~~~mermaid
flowchart TD
    A[Request arrives] --> B{Deadline remaining?}
    B -- No --> C[Return expired result]
    B -- Yes --> D{Capacity available?}
    D -- No --> E[Controlled rejection or backpressure]
    D -- Yes --> F[Execute within limits]
    F --> G{Transient error and safe to retry?}
    G -- No --> H[Return clear result or error]
    G -- Yes --> I{Attempts and deadline left?}
    I -- Yes --> J[Wait backoff with jitter]
    J --> F
    I -- No --> H
~~~

This flowchart depicts decision logic; real implementations may check capacity **before every attempt**, including retries. A retry has no right to bypass quotas or full pools.

## 8. Preventing a System from Worsening Its Own Incident

### 8.1. Retry storms

When many clients fail and retry in unison, a recovering service can immediately be knocked back into overload. Coordinated safeguards include attempt caps, backoff with jitter, honoring `Retry-After`, global retry limits, or **retry budgets**. A retry budget caps the ratio or total volume of retries relative to served traffic so retries never dominate capacity.

Watch out for multi-layer retries. If the Gateway, Order Service, and underlying SDK all retry independently, a deep failure multiplies load exponentially. Assign retry responsibility to a clear layer and avoid uncoordinated nested retries.

### 8.2. Circuit breaker

A **circuit breaker** temporarily halts outbound requests to a consistently failing dependency. After a cooldown, it allows a few probe calls to check whether the dependency recovered.

- **Closed:** call normally while tracking failures.
- **Open:** fail fast on new calls to the failing dependency.
- **Half-open:** allow limited probe calls to decide whether to close or reopen.

Circuit breakers do not replace timeouts or load limits. Thresholds, cooldown durations, and tracked error types must be guided by telemetry; overly sensitive breakers reject traffic even when the dependency can still serve. Across multiple instances, ensure probes do not all fire simultaneously upon entering half-open.

### 8.3. Bulkheads and resource isolation

If every operation shares a single 100-thread pool, one slow dependency can tie up all threads and stall health checks or core flows. Splitting limits per workload or dependency isolates faults. The trade-off is that too many tiny pools reduce overall capacity utilization. Choose isolation boundaries based on risk and measured traffic.

### 8.4. Business-meaningful fallbacks

Fallbacks make sense only when substitute output still satisfies an acceptable contract. For example, a recommendation list may temporarily drop personalization and show popular items. Yet when permissions or payment outcomes cannot be verified, returning fake data or assuming success is wrong and dangerous. Always surface when service quality has degraded.

## 9. Choosing Configuration Based on Data and Risk

No universal set of timeout, retry, and queue values can be copied blindly across services. Answer these questions:

| Decision | Data and questions to examine |
| --- | --- |
| **Per-attempt timeout** | Dependency p50/p95/p99 latency under normal and peak load; false-timeout rate |
| **Overall request deadline** | User SLO, internal processing time, sequential/parallel dependency calls |
| **Max attempts** | Probability of success on retry, side-effect risk, extra failure-path load |
| **Backoff and jitter** | Dependency recovery time, `Retry-After` hints, client synchronization risk, total budget |
| **Concurrency limit** | CPU, memory, connection pool, latency, and true throughput as concurrency scales |
| **Queue capacity** | Acceptable wait time, per-task footprint, backlog tolerance, and deadline |
| **Rate limit** | Downstream quotas, client fairness, burst traffic patterns, and business priority |
| **Fallback / rejection** | Can the task be deferred or skipped? Does the user need an exact result immediately? |

For example, if the user latency budget is **2 seconds**, do not allocate 2 seconds per attempt, permit 3 retries, and also keep a deep queue. One budget must cover all phases. With multiple independent dependencies called in parallel, compute total wait from the slowest branch plus aggregation overhead rather than naively summing every timeout.

### Metrics to observe

- **Latency:** p50/p95/p99 distributions for root requests and each dependency, including queue wait times.
- **Outcomes:** success, timeout, rejection, dependency error, and cancellation rates.
- **Retries:** attempts per request, retry success rate, retries aborted due to deadline; avoid measuring only "retry success" while ignoring added cost and latency.
- **Capacity:** active tasks, queue depth, wait times, threads/connections in use, CPU, and memory.
- **Stability:** breaker open rate, load-shedding count, error rate behavior as traffic climbs.

When logging and emitting metrics, avoid high-cardinality fields (such as unique `requestId`s) in metric labels that explode time-series counts. Use traces or controlled logs for per-request diagnosis while protecting sensitive data.

## 10. Testing Reliability Instead of Only Testing the Happy Path

Verify these limits using reproducible scenarios:

| Scenario | Expected outcome |
| --- | --- |
| Dependency returns success immediately | No retries; returns result and releases resources |
| Dependency exceeds per-attempt timeout | Attempt ends at timeout and policy decides retry vs stop |
| Dependency always returns HTTP 503 | Finite attempts; backoff applied; clear final error |
| HTTP 429 with `Retry-After` exceeding deadline | Never retries earlier than hinted; stops when budget is insufficient |
| HTTP 400 due to invalid input | Never retries the same request |
| Payment completes yet response is lost | Never creates a second charge; checks idempotency or queries status |
| Queue full and all workers busy | Rejects fast; memory does not grow unboundedly; responds per contract |
| Task expires while sitting in queue | Does not proceed with expired work when no longer valid |
| Thread interrupted or request canceled | Stops waiting and propagates cancellation; never swallows interrupt |
| Many clients fail simultaneously | Retries spread via jitter and stay within designed budgets |
| Dependency recovers after outage | Traffic ramps back under control without abnormal retry spikes |

Use **fake HTTP servers**, dependency stubs, controllable clocks, and schedulers to test timing, call counts, and results deterministically. Tests using long **Thread.sleep** calls can be slow and flaky due to OS scheduling. For load and overload testing, use representative environments to observe queues, latency, and error rates across load levels.

### Logic-level retry policy test example

To test retry rules without real network calls, isolate the rule into a simple function:

~~~java
final class RetryDecisions {
    private RetryDecisions() {}

    static boolean shouldRetryStatus(
            int status, int attempt, int maxAttempts, boolean safeToReplay) {
        if (!safeToReplay || attempt >= maxAttempts) {
            return false;
        }
        return status == 408 || status == 429
                || status == 502 || status == 503 || status == 504;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class RetryDecisionsTest {
    @Test
    void retriesTransientStatusOnlyWhenBudgetAllows() {
        assertTrue(RetryDecisions.shouldRetryStatus(503, 1, 3, true));
        assertFalse(RetryDecisions.shouldRetryStatus(503, 3, 3, true));
        assertFalse(RetryDecisions.shouldRetryStatus(400, 1, 3, true));
        assertFalse(RetryDecisions.shouldRetryStatus(503, 1, 3, false));
    }
}
~~~

This function **only captures part of the policy**: status codes, attempt counts, and replay safety. Deadlines, `Retry-After`, error types, overload protection, and cancellation must still be coordinated in the execution layer. A passing unit test here alone does not prove a full HTTP client behaves safely.

## 11. Practice Scenario: Ordering When Inventory Is Slow

An application receives about 150 order requests/second. When the inventory system slows from 100 ms to 5 seconds, the team observes:

- Default timeout is 30 seconds.
- Every inventory failure is immediately retried 5 times.
- An unbounded intake queue is in place.
- The API keeps accepting requests because CPU is still low, yet threads/connections gradually run out.
- Clients occasionally resend order requests when no response arrives.

This scenario is hypothetical, yet reflects common failures when limits are not coordinated.

### Questions

1. Why can low CPU still lead to the API becoming unresponsive?
2. What can 5 immediate retries do to the inventory system?
3. If a customer resends an order request after the previous attempt saved the order but dropped the response, what mechanism is needed?
4. Which limits would you put on Order Service, worker pools, and Inventory Service calls?
5. How would you prove the new configuration outperforms merely enlarging the thread pool?

### Analysis directions

**First,** thread and connection exhaustion can occur when tasks spend most of their time blocked on I/O, even with low CPU. Incoming requests continue swelling backlogs and stretching wait times.

**Second,** continuous retries multiply traffic hitting an already slow dependency. Classify errors, pick fewer sensible attempts, add backoff with jitter, bound total budget, and honor hints from the inventory service.

**Third,** order creation requires business-level deduplication: an idempotency key on order commands, unique constraints, or status lookup by request ID, per contract. Simply trusting clients "won't resend" is unsafe.

**Fourth,** cap concurrent inventory calls, use bounded queues, enforce request deadlines, keep per-attempt timeouts below the deadline, and return clear rejections at capacity. If order intake must be durably guaranteed asynchronously, use durable persistence and status notifications rather than in-memory queues alone.

**Fifth,** compare before/after metrics: p95/p99 latency, timeout rates, controlled rejections, average retries, queue depth, thread/connection utilization, and duplicate orders created. Simply enlarging pools may delay collapse while pushing even heavier load onto the inventory service.

## 12. Common Mistakes

1. **Setting timeouts without capping retries.** Total elapsed time and load can still spiral out of control.
2. **Capping retries without a deadline.** Each attempt and sleep interval can still drag on too long.
3. **Retrying every exception.** Config bugs, invalid data, or side-effecting operations are mishandled.
4. **Retrying across multiple layers simultaneously.** Downstream call counts grow exponentially in bad conditions.
5. **Fixed waits without jitter.** Failing clients synchronize and generate call waves.
6. **Using unbounded queues.** Latency and memory climb while actual processing capacity does not.
7. **Dropping rejected work silently.** Users assume requests succeeded, risking lost business data.
8. **Excluding queue time from deadlines.** Workers execute requests that have already expired.
9. **Treating timeouts as proof the server did not process.** Triggers duplicate side effects on replayed writes.
10. **Using one hardcoded number for every dependency.** Ignores connection behavior, SLOs, and risk per flow.
11. **Measuring only averages.** Hides tail latency and early signs of resource exhaustion.
12. **Ignoring cancellation.** Continues holding resources after the client or upstream stopped waiting.

## 13. Self-Check Questions

**Question 1.** A request has a 1,000 ms deadline and has already spent 850 ms. Should it start a call with an 800 ms timeout?

*Hint:* You cannot grant another 800 ms and still meet the deadline. Use at most the remaining budget while leaving enough time to finish or return an error. If the remainder is too small to do useful work, stop.

**Question 2.** A payment API times out after sending the request. Can it retry immediately because timeouts are treated as network errors?

*Hint:* Not automatically. Verify the operation is idempotent or protected against duplicates, because the server may have committed the transaction.

**Question 3.** Why is a pool of 8 threads and a 100,000-item queue not necessarily more reliable than 8 threads and a 100-item queue?

*Hint:* Massive queues increase wait times and memory usage without raising processing speed. Account for deadlines, task footprint, and overload signaling.

**Question 4.** HTTP 429 arrives with `Retry-After: 10` seconds, while the request only has 2 seconds left. What should happen?

*Hint:* Never retry earlier than requested by the server. Since remaining deadline is insufficient, stop, return an appropriate error, and let the caller decide next steps.

**Question 5.** Why track both retry success rate and total retry volume?

*Hint:* Retries may boost individual success rates while creating heavy extra load that slows dependency recovery and raises latency for everyone.

**Question 6.** Can a limit of 50 requests/second replace a limit of 10 concurrent requests?

*Hint:* No. One bounds arrival rate, while the other bounds tasks actively holding resources; service duration dictates how much in-flight work accumulates.

## Key Takeaways

**Bounding timeouts, retries, and workload** are three mutually reinforcing safeguards. Timeouts and deadlines ensure requests stop waiting in time; selective, bounded retries with jitter raise recovery odds for transient faults without amplifying overload; concurrency limits, bounded queues, backpressure, and load shedding keep work within processing capacity. Reliable design must also respect business contracts, idempotency, cancellation, and observability. Configuration numbers should be validated via **measured latency, real load, error rates, and failure-injection tests**, rather than copying one default across every service.
