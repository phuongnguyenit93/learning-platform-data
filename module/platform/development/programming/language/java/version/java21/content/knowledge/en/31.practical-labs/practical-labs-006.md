# Adding Timeout, Cancellation, Semaphore, and Per-Request Context

In this lab, you build a request handler that aggregates data from multiple partner services. Each request has a shared deadline; calls execute concurrently on virtual threads; a shared `Semaphore` bounds active downstream calls; context such as trace ID and tenant reference is passed explicitly to each task; and remaining tasks are cancelled when the deadline expires or the external request is interrupted.

The lab combines finalized APIs in Java 21: `ExecutorService`, `Executors.newVirtualThreadPerTaskExecutor()`, `Future`, `ExecutorCompletionService`, `Semaphore`, `ThreadLocal`, `Duration`, and `System.nanoTime()`. No preview features need to be enabled.

## 1. Problem Statement and Requirements

Suppose endpoint `GET /dashboard` needs data from three services: catalog, pricing, and inventory. The services have different latencies; if one service is slow, the endpoint must still return partial results within its allowed time budget.

Lab requirements:

| Requirement | Rule |
|---|---|
| Request deadline | Budget for awaiting results is 700 ms in the example |
| Concurrent I/O | Each partner call runs on a virtual thread |
| Downstream load limit | At most 2 concurrent partner calls per JVM instance |
| Results | Collect results in completion order, not submission order |
| Timeout | Each step uses the remaining time of the same deadline |
| Cancellation | Cancel incomplete tasks when the deadline expires or the handler is interrupted |
| Context | Propagate trace ID and tenant reference; never store passwords/tokens in shared context |
| Cleanup | Always release the semaphore permit and restore/remove ThreadLocal in `finally` |

`Semaphore` must be shared across requests within the same JVM. Creating a new semaphore inside each request applies the concurrency limit per request only and fails to protect downstream services from total process load. `Semaphore` is not a distributed limiter: running 5 JVM instances with 2 permits each allows up to 10 concurrent calls total. If a quota must apply cluster-wide, use a gateway or an appropriate distributed rate/concurrency limiting mechanism.

## 2. Designing the Processing Flow

```text
Request arrives
    |
    v
Create deadline via System.nanoTime()
    |
Set RequestContext on request-handling thread
    |
Submit tasks to shared virtual-thread executor
    |
Each task captures context and runs independently
    |
Attempt to acquire Semaphore permit with remaining time
    |
Call partner service with remaining timeout
    |
CompletionService receives fastest-completing task first
    |
    +---- Enough results ------------------> Return aggregated response
    |
    +---- Deadline exceeded ---------------> cancel(true) remaining tasks
    |
    +---- Request interrupted -------------> cancel(true), propagate interrupt
    |
Each task finally: release permit + restore context
```

The deadline is calculated using `System.nanoTime()` because it is a monotonic clock suitable for measuring elapsed durations. Do not use `LocalDateTime.now()` or `System.currentTimeMillis()` to subtract timeout durations, because the system wall clock can jump or be adjusted.

## 3. Creating Minimal Request Context

Context contains only the information needed for correlation and routing. Do not store bearer tokens, passwords, cookies, or secrets in shared `ThreadLocal`. `tenantRef` is routing metadata in this example, not proof that the caller is authorized to access the tenant; check authorization at service/data boundaries.

```java
record RequestContext(String traceId, String tenantRef) {
    RequestContext {
        Objects.requireNonNull(traceId);
        Objects.requireNonNull(tenantRef);
        if (!traceId.matches("[A-Za-z0-9._-]{1,128}") || tenantRef.isBlank()) {
            throw new IllegalArgumentException("Invalid request context");
        }
    }
}
```

Declare the current context holder:

```java
private static final ThreadLocal<RequestContext> CURRENT_CONTEXT =
        new ThreadLocal<>();
```

ThreadLocal does not automatically propagate context from the request thread to tasks submitted to an executor. Therefore, capture a snapshot at submission time and install it within the task's scope. Once the task finishes, restore the previous context or call `remove()`.

## 4. Using a Shared Deadline for the Entire Request

Do not grant each service an independent timeout equal to the full request timeout. If three services are each awaited for up to 700 ms sequentially or across steps, total elapsed time can far exceed the 700 ms budget.

```java
private static long deadlineAfter(Duration timeout) {
    if (timeout.isZero() || timeout.isNegative()) {
        throw new IllegalArgumentException("timeout must be positive");
    }

    return System.nanoTime() + timeout.toNanos();
}

private static long remainingNanos(long deadlineNanos) {
    long remaining = deadlineNanos - System.nanoTime();
    return Math.max(remaining, 0L);
}
```

Create the deadline once when the request starts. Before waiting on the semaphore, waiting on a Future, or making an I/O call, recompute remaining time. Thus, queue wait time and execution time draw from the same shared budget.

With a 700 ms request timeout:

| Stage | Time Elapsed | Remaining Budget |
|---|---:|---:|
| Request start | 0 ms | 700 ms |
| Waiting for permit | 100 ms | 600 ms |
| Downstream call | 250 ms | 350 ms |
| Total time near deadline | 650 ms | 50 ms |

The numbers in the table only illustrate how deadline subtraction works. In code, use nanoseconds to avoid per-step rounding to milliseconds.

The deadline bounds wait operations in application logic; it is not a hard real-time guarantee that the method always returns at exactly millisecond 700. Scheduler behavior, interrupt handling, and cleanup can shift actual return time slightly later. Always measure observed latency and set appropriate budgets for callers.

## 5. Limiting Concurrency with a Shared Semaphore

Declare the semaphore at application or downstream-client scope, not per request:

```java
private static final Semaphore PARTNER_LIMIT = new Semaphore(2, true);
```

The two arguments mean:

- `2`: at most two tasks can hold permits concurrently to call partner services.
- `true`: enables fairness when granting permits to waiting tasks; fairness may reduce throughput in some workloads but prevents newer tasks from starving older waiting tasks.

A semaphore limits in-flight concurrent calls, not requests per second. If a downstream applies a rate quota, add a rate limiter, token bucket, or dedicated quota mechanism.

Tasks acquire permits using `tryAcquire(remaining, NANOSECONDS)`. This operation respects timeouts and responds to interrupts. Never use unbounded `acquire()` inside a request with a deadline.

```java
long remaining = remainingNanos(deadlineNanos);
if (remaining == 0
        || !PARTNER_LIMIT.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("No downstream permit before deadline");
}

try {
    // Call partner service.
} finally {
    PARTNER_LIMIT.release();
}
```

Release only after a successful acquire. Place `release()` inside `finally` so the permit is returned whether I/O succeeds, throws an exception, times out, or the task is interrupted.

## 6. Capturing and Restoring Context per Task

The following wrapper captures context at submission time:

```java
private static <T> Callable<T> withContext(Callable<T> task) {
    RequestContext captured = CURRENT_CONTEXT.get();

    return () -> {
        RequestContext previous = CURRENT_CONTEXT.get();

        if (captured == null) {
            CURRENT_CONTEXT.remove();
        } else {
            CURRENT_CONTEXT.set(captured);
        }

        try {
            return task.call();
        } finally {
            if (previous == null) {
                CURRENT_CONTEXT.remove();
            } else {
                CURRENT_CONTEXT.set(previous);
            }
        }
    };
}
```

The wrapper also handles the case where the captured context is `null`: it clears any leftover context on the worker while the task runs. Once the task finishes, the worker's previous context is restored.

A virtual-thread-per-task executor creates a dedicated thread per task, yet explicit context propagation keeps the contract clear and makes the code reusable if the executor changes. Do not use `InheritableThreadLocal` to implicitly pass arbitrary request state.

## 7. Defining the Client and Result Types

So the lab runs without external network services, define a timeout-aware client interface and a latency-simulating implementation:

```java
@FunctionalInterface
interface PartnerClient {
    String fetch(
            String partner,
            RequestContext context,
            Duration timeout
    ) throws Exception;
}

record PartnerResult(String partner, String value, Duration elapsed) { }

record AggregateResponse(
        List<PartnerResult> successes,
        Map<String, String> failures,
        boolean deadlineExceeded
) {
    AggregateResponse {
        successes = List.copyOf(successes);
        failures = Collections.unmodifiableMap(new LinkedHashMap<>(failures));
    }
}
```

The simulated implementation honors timeouts and uses interruptible `sleep` to emulate waiting I/O:

```java
static final class SimulatedPartnerClient implements PartnerClient {
    private final Map<String, Duration> latency;
    private final AtomicInteger activeCalls = new AtomicInteger();
    private final AtomicInteger maxConcurrentCalls = new AtomicInteger();

    SimulatedPartnerClient(Map<String, Duration> latency) {
        this.latency = Map.copyOf(latency);
    }

    @Override
    public String fetch(
            String partner,
            RequestContext context,
            Duration timeout
    ) throws InterruptedException, TimeoutException {

        long plannedNanos = latency.getOrDefault(
                partner, Duration.ofMillis(100)).toNanos();
        long timeoutNanos = timeout.toNanos();

        if (timeoutNanos <= 0) {
            throw new TimeoutException("No time remaining");
        }

        int active = activeCalls.incrementAndGet();
        maxConcurrentCalls.accumulateAndGet(active, Math::max);

        try {
            TimeUnit.NANOSECONDS.sleep(Math.min(plannedNanos, timeoutNanos));

            if (plannedNanos > timeoutNanos) {
                throw new TimeoutException("Partner timed out: " + partner);
            }

            return "data-from-" + partner + "-for-" + context.tenantRef();
        } finally {
            activeCalls.decrementAndGet();
        }
    }

    int maxConcurrentCalls() {
        return maxConcurrentCalls.get();
    }
}
```

`SimulatedPartnerClient` is strictly for practice. It does not simulate a full network stack, connection pool, retries, or real HTTP client timeouts. The key property is that `sleep` responds to interrupts and `finally` decrements the active-call counter on all exit paths.

## 8. Calling a Partner with Deadline and Permit

Each task retrieves the context installed by the wrapper, waits for a permit within the remaining budget, and then calls the client with a timeout recalculated after acquiring the permit:

```java
private static PartnerResult callPartner(
        String partner,
        PartnerClient client,
        Semaphore partnerLimit,
        long deadlineNanos
) throws Exception {

    long started = System.nanoTime();
    long remaining = remainingNanos(deadlineNanos);

    if (remaining == 0
            || !partnerLimit.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
        throw new TimeoutException("Timed out waiting for partner permit");
    }

    try {
        RequestContext context = CURRENT_CONTEXT.get();
        if (context == null) {
            throw new IllegalStateException("Request context is missing");
        }

        remaining = remainingNanos(deadlineNanos);
        if (remaining == 0) {
            throw new TimeoutException("Request deadline exceeded");
        }

        String value = client.fetch(
                partner,
                context,
                Duration.ofNanos(remaining)
        );

        return new PartnerResult(
                partner,
                value,
                Duration.ofNanos(System.nanoTime() - started)
        );
    } finally {
        partnerLimit.release();
    }
}
```

Elapsed time starts before waiting on the semaphore, so it captures both permit wait time and downstream call time. If you want to measure I/O duration alone, record another timestamp right after acquiring the permit.

## 9. Fan-Out and Fan-In by Completion Order

`ExecutorCompletionService` places completed Futures onto a completion queue. The handler can collect whichever task finishes first instead of blocking behind a slow task at the front of the submission list.

```java
private static AggregateResponse fanOut(
        ExecutorService executor,
        Semaphore partnerLimit,
        PartnerClient client,
        List<String> partners,
        long deadlineNanos
) throws InterruptedException {

    CompletionService<PartnerResult> completion =
            new ExecutorCompletionService<>(executor);

    Map<Future<PartnerResult>, String> pending = new IdentityHashMap<>();
    List<PartnerResult> successes = new ArrayList<>();
    Map<String, String> failures = new LinkedHashMap<>();

    int completed = 0;
    boolean deadlineExceeded = false;

    try {
        for (String partner : partners) {
            Callable<PartnerResult> task = withContext(() ->
                    callPartner(partner, client, partnerLimit, deadlineNanos));

            Future<PartnerResult> future = completion.submit(task);
            pending.put(future, partner);
        }

        while (completed < partners.size()) {
            long remaining = remainingNanos(deadlineNanos);
            if (remaining == 0) {
                deadlineExceeded = true;
                break;
            }

            Future<PartnerResult> future = completion.poll(
                    remaining, TimeUnit.NANOSECONDS);

            if (future == null) {
                deadlineExceeded = true;
                break;
            }

            completed++;
            String partner = pending.remove(future);

            try {
                successes.add(future.get());
            } catch (ExecutionException failure) {
                Throwable cause = failure.getCause();
                String type = cause == null
                        ? "ExecutionException"
                        : cause.getClass().getSimpleName();
                failures.put(partner, type);
            } catch (CancellationException cancelled) {
                failures.put(partner, "Cancelled");
            }
        }
    } catch (InterruptedException interrupted) {
        pending.keySet().forEach(future -> future.cancel(true));
        throw interrupted;
    } catch (RuntimeException | Error failure) {
        pending.keySet().forEach(future -> future.cancel(true));
        throw failure;
    }

    if (deadlineExceeded) {
        pending.forEach((future, partner) -> {
            future.cancel(true);
            failures.put(partner, "Request deadline exceeded");
        });
    }

    return new AggregateResponse(successes, failures, deadlineExceeded);
}
```

Key points to note:

- `poll(remaining, NANOSECONDS)` waits at most for the remaining deadline.
- `future.get()` is called only after the Future appears on the completion queue, so it does not block on an incomplete task.
- `ExecutionException` indicates task failure; record the exception type rather than exposing raw messages that might contain sensitive data in the response.
- When the deadline expires, `cancel(true)` sends an interrupt to incomplete tasks.
- When the coordinating thread is interrupted, cancel remaining tasks and propagate `InterruptedException` to the caller.

In production systems, bound the number of input partners and validate the list before submitting. A semaphore bounds tasks holding permits to call downstream services, but it does not by itself limit the number of Futures created or the waiting backlog size.

## 10. Setting Request Context and Restoring After Processing

The handler installs context on the request-handling thread, invokes fan-out, and restores the previous value in `finally`:

```java
private static AggregateResponse handleRequest(
        ExecutorService executor,
        Semaphore partnerLimit,
        PartnerClient client,
        RequestContext context,
        List<String> partners,
        Duration timeout
) throws InterruptedException {

    long deadlineNanos = deadlineAfter(timeout);
    RequestContext previous = CURRENT_CONTEXT.get();
    CURRENT_CONTEXT.set(context);

    try {
        return fanOut(
                executor,
                partnerLimit,
                client,
                partners,
                deadlineNanos
        );
    } finally {
        if (previous == null) {
            CURRENT_CONTEXT.remove();
        } else {
            CURRENT_CONTEXT.set(previous);
        }
    }
}
```

Never clear a worker's ThreadLocal from the coordinating thread. `ThreadLocal.remove()` affects only the calling thread. Each task must restore or remove its own context inside the task wrapper.

## 11. Assembling a Runnable Program

Place the imports and definitions from previous sections inside `RequestOrchestratorLab.java`, together with the class containing `main`:

```java
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestOrchestratorLab {
    private static final ThreadLocal<RequestContext> CURRENT_CONTEXT =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        SimulatedPartnerClient client = new SimulatedPartnerClient(Map.of(
                "catalog", Duration.ofMillis(100),
                "pricing", Duration.ofMillis(250),
                "inventory", Duration.ofSeconds(3)
        ));

        Semaphore partnerLimit = new Semaphore(2, true);
        List<String> partners = List.of("catalog", "pricing", "inventory");

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            // Two requests run concurrently while sharing the same semaphore.
            Future<AggregateResponse> requestA = executor.submit(() -> handleRequestAndCheckContext(
                    executor,
                    partnerLimit,
                    client,
                    new RequestContext("trace-7f31", "tenant-a"),
                    partners,
                    Duration.ofMillis(700)
            ));

            Future<AggregateResponse> requestB = executor.submit(() -> handleRequestAndCheckContext(
                    executor,
                    partnerLimit,
                    client,
                    new RequestContext("trace-9c42", "tenant-b"),
                    partners,
                    Duration.ofMillis(700)
            ));

            AggregateResponse responseA = requestA.get(3, TimeUnit.SECONDS);
            AggregateResponse responseB = requestB.get(3, TimeUnit.SECONDS);

            verifyTenant(responseA, "tenant-a");
            verifyTenant(responseB, "tenant-b");

            System.out.println("Request A successes: " + responseA.successes().size());
            System.out.println("Request A failures: " + responseA.failures());
            System.out.println("Request B successes: " + responseB.successes().size());
            System.out.println("Request B failures: " + responseB.failures());
            System.out.println("Max concurrent downstream calls: "
                    + client.maxConcurrentCalls());

            // Simulate an external request being cancelled while child tasks are still running.
            Future<AggregateResponse> request = executor.submit(() -> handleRequest(
                    executor,
                    partnerLimit,
                    client,
                    new RequestContext("trace-cancel", "tenant-demo"),
                    partners,
                    Duration.ofSeconds(10)
            ));

            TimeUnit.MILLISECONDS.sleep(150);
            System.out.println("Cancellation requested: " + request.cancel(true));
        }

        // Executor is closed and awaited; every permit must be released.
        if (partnerLimit.availablePermits() != 2) {
            throw new IllegalStateException("A downstream permit was not released");
        }

        if (client.maxConcurrentCalls() > 2) {
            throw new IllegalStateException("Semaphore concurrency limit was exceeded");
        }

    }

    private static AggregateResponse handleRequestAndCheckContext(
            ExecutorService executor,
            Semaphore partnerLimit,
            PartnerClient client,
            RequestContext context,
            List<String> partners,
            Duration timeout
    ) throws InterruptedException {
        AggregateResponse response = handleRequest(
                executor, partnerLimit, client, context, partners, timeout);

        if (CURRENT_CONTEXT.get() != null) {
            throw new IllegalStateException("Request context leaked on handler thread");
        }
        return response;
    }

    private static void verifyTenant(AggregateResponse response, String expectedTenant) {
        for (PartnerResult result : response.successes()) {
            if (!result.value().endsWith("-for-" + expectedTenant)) {
                throw new IllegalStateException("Context crossed request boundary");
            }
        }
    }

    // Place the records, interfaces, and methods from earlier sections here:
    // RequestContext, PartnerResult, AggregateResponse, PartnerClient,
    // SimulatedPartnerClient, deadlineAfter, remainingNanos, withContext,
    // callPartner, fanOut, handleRequest, and handleRequestAndCheckContext.
}
```

To run, place the `record`, interface, and method definitions from the earlier sections inside `RequestOrchestratorLab` as nested types and methods, then compile with JDK 21:

```bash
javac --release 21 RequestOrchestratorLab.java
java RequestOrchestratorLab
```

The imports for the `HttpClient` section below should be moved to the top of the file if you replace the stub implementation with real HTTP.

Exact output varies with thread scheduling and environment. Partners with low latency typically finish first; `inventory` with high latency may time out or be cancelled when the deadline expires. Concurrent downstream calls in the JVM never exceed 2. After the executor closes, available permits return to 2 and context on every handler thread is restored.

## 12. Replacing the Stub Client with HttpClient

When moving to real HTTP, use a shared `HttpClient` and set each request's timeout to the remaining time:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

static String fetchHttp(
        HttpClient client,
        URI uri,
        RequestContext context,
        Duration remaining
) throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(remaining)
            .header("X-Correlation-Id", context.traceId())
            .GET()
            .build();

    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
    );

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new IOException("Downstream returned HTTP " + response.statusCode());
    }

    return response.body();
}
```

Initialize the shared client:

```java
HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(250))
        .build();
```

`HttpRequest.timeout` bounds the HTTP request duration; `connectTimeout` bounds establishing a connection. The orchestrator-level deadline is still required because it also accounts for semaphore wait time and waiting on other tasks. Do not reset the timeout to the full request budget for each downstream call after part of the request budget has already been spent.

In production code, map partner names to URIs from trusted configuration, bound response body size, verify TLS, apply status/retry policies, and omit tokens from `RequestContext`. If credentials are needed, retrieve them from a credential provider at call time and pass them to the client only within the required scope.

## 13. Testing Critical Scenarios

| Scenario | How to Reproduce | What to Verify |
|---|---|---|
| All partners respond quickly | All latencies below deadline | All results present, `deadlineExceeded` is false |
| One partner is slow | One latency exceeds remaining budget | Fast results preserved; slow task times out/cancels |
| Semaphore permits exhausted | Multiple concurrent calls with small limit | Tasks waiting for permits wait only until deadline; no unbounded acquire |
| Request is interrupted | Cancel handler Future via `cancel(true)` | Handler cancels child tasks and propagates `InterruptedException` |
| Downstream throws exception | Stub client throws `IOException` | Failure recorded; permit still released |
| Task interrupted during I/O | Client uses interruptible wait | Task exits through `finally`; permit and context cleaned up |
| Two sequential requests | Reuse same executor and semaphore | Context from earlier request never leaks into subsequent request tasks |
| Multiple concurrent requests | Submit multiple handlers simultaneously | Total active downstream calls never exceed semaphore limit |

For cancellation tests, do not merely check that `Future.cancel(true)` returns `true`. That return value only indicates the cancellation request was accepted, not that child tasks have immediately terminated. Wait for cleanup signals or wait for the executor to terminate, then verify permits and active-call counters.

In server frameworks, a client disconnect does not always interrupt the request-handling thread automatically. You must wire the framework's cancellation callback or signal to child-task cancellation; this example simulates the case where the handler is interrupted. Do not assume every HTTP server interrupts request threads when the client socket closes.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a new semaphore per request | Total downstream load remains unbounded | Share a semaphore per service/client |
| Using unbounded `Semaphore.acquire()` | Requests can wait past their deadline | Use `tryAcquire(remaining, NANOSECONDS)` |
| Setting full timeout on every downstream call | Total request duration can exceed budget | Compute one deadline and pass remaining time |
| Using `currentTimeMillis()` for elapsed time | System clock can jump | Use `System.nanoTime()` |
| Collecting Futures in submission order | A slow task at the front blocks reading fast results | Use `ExecutorCompletionService` |
| Not calling `cancel(true)` when deadline expires | Unneeded tasks keep holding resources | Cancel pending Futures |
| Assuming cancel guarantees immediate stop | Non-interruptible I/O may keep running | Use timeout/cancellation-aware APIs and verify cleanup |
| Not releasing permits in `finally` | Semaphore gradually leaks permits | Release exactly once after successful acquire |
| Propagating entire ThreadLocal or tokens | Context can leak sensitive data | Capture an immutable allowlisted context |
| Clearing worker ThreadLocal from request thread | Fails to clear state bound to worker threads | Each task restores/removes its own context in `finally` |
| Creating many Futures without bounding input | Semaphore limits I/O while backlog still grows | Bound partner count/requests or add admission control |

## 15. Principles for Production Services

- Use one monotonic deadline for the entire request; every wait or I/O call uses the remaining time.
- Use a shared semaphore to protect downstream resources; choose permit counts based on measured quotas and capacity.
- Virtual threads fit many I/O-waiting tasks; semaphores and deadlines are what bound load.
- `CompletionService` enables completion-order fan-in and partial-result handling.
- Cancellation must reach child tasks; both tasks and I/O APIs must respond to interrupts or timeouts.
- Context should hold only necessary metadata, never credentials; pass an explicit snapshot and clean up in `finally`.
- `ExecutorService` should be managed at the application lifecycle level; never create/close a global executor per request.
- Monitor timeouts, cancellations, permit wait times, permits in use, downstream latency, and active task counts.

## Official References

- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
