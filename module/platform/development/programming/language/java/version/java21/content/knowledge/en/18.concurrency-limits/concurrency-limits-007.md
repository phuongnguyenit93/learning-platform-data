# Cross-Step Timeout Budgets for a Single Request

A request typically goes through multiple steps: authentication, reading data, calling another service, writing to a database, and building the response. If each step sets the same maximum timeout independently, total processing time can far exceed how long the client or gateway is willing to wait. The right approach is to give the request a single **timeout budget**, represented as a deadline, and propagate that deadline across steps.

In Java 21, this can be implemented using `System.nanoTime()`, `Duration`, I/O library timeout APIs, and result-waiting APIs like `Future.get(timeout, unit)`. Virtual threads help organize each request into readable synchronous control flow, but they do not automatically create end-to-end timeouts or cancel all operations when a deadline expires.

## 1. Why is a shared timeout budget needed?

Suppose a request has a 2-second budget and performs three steps sequentially:

| Step | Individual timeout |
|---|---:|
| Read user profile | 2 seconds |
| Call order service | 2 seconds |
| Write result | 2 seconds |

If each step is allowed to consume its full individual timeout, total time can reach 6 seconds, excluding internal processing. The client or API gateway may have already timed out after 2 seconds while the backend keeps working.

A shared timeout budget solves this by calculating remaining time after each step. If the request starts with 2 seconds and the first step consumes 600 ms, the next step only has at most roughly 1.4 seconds left. Subsequent steps continue using the remaining budget.

Distinguish among:

- **Step timeout:** maximum time a specific operation is allowed to wait.
- **Request deadline:** final point in time by which the entire request must finish.
- **Remaining budget:** duration left from now until the deadline.

Each step's timeout should be the lesser of the step's own limit and the request's remaining budget.

## 2. Using System.nanoTime to measure elapsed time

To manage deadlines within a single JVM, use `System.nanoTime()` instead of `System.currentTimeMillis()` or `Instant.now()`.

`System.nanoTime()` provides a monotonic clock suitable for measuring elapsed intervals. Its return value is not wall-clock time and has no meaning for converting to calendar date/time. What matters is the difference between two readings.

Conversely, wall clocks like `System.currentTimeMillis()` can shift due to system time synchronization or clock adjustments. Using it to measure timeouts can cause remaining time to be miscalculated if the clock changes.

Example:

```java
long startedAt = System.nanoTime();

// Perform some work.

long elapsedNanos = System.nanoTime() - startedAt;
```

Subtracting readings matches `nanoTime()`'s contract, even across internal counter wrap-around, provided the measured interval fits within the valid signed difference range. For request timeouts, real intervals are far smaller than that limit.

## 3. Representing a shared deadline

You can create a small class holding a deadline in nanoseconds. This class provides remaining time and caps step timeouts.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeoutException;

public final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static Deadline after(Duration budget) {
        Objects.requireNonNull(budget, "budget");

        long nanos = budget.toNanos();
        if (nanos <= 0) {
            throw new IllegalArgumentException(
                    "Budget must be greater than 0");
        }

        return new Deadline(System.nanoTime() + nanos);
    }

    public Duration remaining() throws TimeoutException {
        long nanos = deadlineNanos - System.nanoTime();

        if (nanos <= 0) {
            throw new TimeoutException("Request deadline expired");
        }

        return Duration.ofNanos(nanos);
    }

    public Duration cap(Duration stepLimit)
            throws TimeoutException {
        Objects.requireNonNull(stepLimit, "stepLimit");

        if (stepLimit.isZero() || stepLimit.isNegative()) {
            throw new IllegalArgumentException(
                    "Step limit must be greater than 0");
        }

        Duration left = remaining();
        return left.compareTo(stepLimit) < 0
                ? left
                : stepLimit;
    }
}
```

Usage:

```java
Deadline deadline = Deadline.after(Duration.ofSeconds(2));

Duration profileTimeout =
        deadline.cap(Duration.ofMillis(700));

Duration orderTimeout =
        deadline.cap(Duration.ofSeconds(1));
```

`remaining()` returns the remaining budget. `cap(stepLimit)` picks the smaller bound between the step's own timeout and the request's remaining time.

This example class assumes the budget is a practical, positive duration small enough to convert to nanoseconds via `Duration.toNanos()`. For timeout configurations supplied by users or external systems, validate input bounds and handle `ArithmeticException` if a duration is too large to represent as long nanoseconds.

## 4. Propagating the deadline through sequential steps

Do not pass the initial timeout repeatedly to each method. Pass the same deadline or remaining budget so every step knows how much time the request has left.

Example processing flow:

```java
Response handleRequest(String userId) throws Exception {
    Deadline deadline = Deadline.after(Duration.ofSeconds(2));

    User user = userService.load(
            userId,
            deadline.cap(Duration.ofMillis(600))
    );

    Order order = orderService.loadLatest(
            user.id(),
            deadline.cap(Duration.ofMillis(900))
    );

    deadline.remaining(); // Check that the request still has time left.

    return Response.from(user, order);
}
```

Each service receives an individual timeout capped by the request budget. If loading the user took 500 ms, loading the order will not get the full 900 ms if less than that remains before the deadline.

In larger designs, pass the deadline object through internal layers instead of passing an initial timeout value. That way every step computes remaining budget at execution time without accidentally restarting the clock.

Do not create a new deadline inside each service for the same request. Doing so resets the budget and breaks the overall time limit.

## 5. Applying deadlines to HTTP Client

Java 21 provides `java.net.http.HttpClient`. You can set a timeout for a request using `HttpRequest.Builder.timeout(Duration)`. When sending a request, fetch the remaining budget right before constructing the request.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeoutException;

class RemoteProfileClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .build();

    String fetch(URI uri, Deadline deadline)
            throws Exception {
        Duration timeout =
                deadline.cap(Duration.ofMillis(800));

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(timeout)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        return response.body();
    }
}
```

In this example:

- `connectTimeout` limits connection-establishment time per HttpClient configuration.
- `HttpRequest.timeout` sets the limit for the specific request.
- `deadline.cap(...)` ensures the request timeout does not exceed either the remaining budget or the step's own cap.

Connect timeout and request timeout have different scopes. Do not treat `connectTimeout` as the total timeout for the entire request. When an end-to-end deadline is needed, set each request's timeout from the remaining budget while also configuring a connect timeout matching client policy.

When a timeout occurs, the API may throw `HttpTimeoutException`, which is a subtype of `IOException`. Applications should distinguish timeout errors from connection or response-handling errors to decide whether to retry or return an error to the caller.

## 6. Applying deadlines when waiting on Future

A task can run via `ExecutorService` and return a `Future`. `Future.get(timeout, unit)` bounds how long to wait for the result. Pass the remaining budget rather than the initial timeout.

```java
import java.util.concurrent.*;

String loadWithDeadline(
        ExecutorService executor,
        Deadline deadline) throws Exception {

    Future<String> future = executor.submit(
            () -> callRemoteService()
    );

    try {
        long remaining = deadline.remaining().toNanos();
        return future.get(remaining, TimeUnit.NANOSECONDS);
    } catch (TimeoutException ex) {
        future.cancel(true);
        throw ex;
    }
}
```

When the deadline expires, `get` throws `TimeoutException`; calling `cancel(true)` requests that the running task stop by sending an interrupt. This is a cancellation request, not a guarantee that the work stopped immediately.

The task must cooperate with interruption. If code ignores interrupts or calls a library that does not support cancellation properly, work may continue running after the caller timed out. For HTTP, databases, or drivers, understand the specific timeout/cancel behavior of the library in use.

Virtual threads do not change this principle. They make blocking waits cheaper, but timeouts and cancellation still must be propagated to the actual I/O APIs.

## 7. Budgets when calling multiple services in parallel

When a request calls multiple services in parallel, all branches must still share the same deadline. Never allocate the full initial timeout again to each branch.

For example, a request has 1.5 seconds to call both a profile service and a permissions service in parallel. Since both start nearly simultaneously, total wait time is roughly determined by the slower branch, not the sum of both branches. Still, both must stop or return within the same deadline.

```java
import java.util.concurrent.*;

record CombinedData(String profile, String permissions) {}

CombinedData loadBoth(
        ExecutorService executor,
        Deadline deadline) throws Exception {

    Future<String> profile = executor.submit(
            () -> loadProfile(deadline)
    );
    Future<String> permissions = executor.submit(
            () -> loadPermissions(deadline)
    );

    try {
        String p = profile.get(
                deadline.remaining().toNanos(),
                TimeUnit.NANOSECONDS
        );

        String a = permissions.get(
                deadline.remaining().toNanos(),
                TimeUnit.NANOSECONDS
        );

        return new CombinedData(p, a);
    } catch (ExecutionException | TimeoutException ex) {
        profile.cancel(true);
        permissions.cancel(true);
        throw ex;
    } catch (InterruptedException ex) {
        profile.cancel(true);
        permissions.cancel(true);
        throw ex;
    }
}
```

In this example, each Future wait recalculates the remaining budget. If the profile branch consumed nearly all the time, the permissions branch only gets whatever budget actually remains.

For parallel processing, consider awaiting results under a shared deadline and canceling remaining branches when the request cannot complete. If you need structured lifecycle management across a group of tasks, evaluate concurrency APIs appropriate for your deployed JDK version; do not rely on Java 21 preview APIs as a default contract for stable applications.

## 8. Retries and backoff also consume budget

Retries must never restart the overall timeout. Every attempt and backoff sleep consumes the request's budget.

Example for a request with a 3-second deadline:

| Activity | Time spent | Remaining budget |
|---|---:|---:|
| Start | 0 ms | 3000 ms |
| First call | 700 ms | 2300 ms |
| Backoff | 200 ms | 2100 ms |
| Second call | 900 ms | 1200 ms |
| Next backoff | 300 ms | 900 ms |

Before each retry, check the remaining budget. If remaining time is too short for a meaningful attempt, stop and return an error instead of starting another request certain to miss the deadline.

Example:

```java
String callWithRetry(Deadline deadline) throws Exception {
    int attempts = 0;

    while (attempts < 3) {
        deadline.remaining(); // Stop immediately if request is out of budget.

        try {
            return callRemote(
                    deadline.cap(Duration.ofMillis(700))
            );
        } catch (TransientException ex) {
            attempts++;

            if (attempts >= 3) {
                throw ex;
            }

            Duration backoff = Duration.ofMillis(150);
            if (deadline.remaining().compareTo(backoff) <= 0) {
                throw new TimeoutException(
                        "Insufficient budget remaining for retry");
            }

            Thread.sleep(backoff);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This example illustrates the principle. In real code, distinguish transient retryable errors from non-retryable errors; also cap backoff by the remaining budget. If using `Thread.sleep`, handle `InterruptedException` and preserve interrupt status if you cannot propagate the exception to the caller.

## 9. Passing deadlines across service boundaries

Within the same JVM, you can pass a `System.nanoTime()`-based deadline object directly. Never send a `deadlineNanos` value to another process or machine and compare it against `System.nanoTime()` there.

Reason: `System.nanoTime()`'s origin is not shared across processes or hosts. Its absolute value is only meaningful within the current JVM for computing elapsed differences.

When calling another service over HTTP or messaging, you can propagate:

- **Remaining timeout:** the time left at send time, in an explicit unit such as milliseconds.
- **Absolute wall-clock deadline:** a UTC instant, such as a timestamp, when systems enforce clock synchronization and account for clock skew.

Remaining timeout is usually easier to apply in a request chain: each service receives remaining time and subtracts the time consumed locally. However, network transit time also consumes budget; callers should compute and send the value as close to dispatch as possible, and receiving services must not reset to a default initial timeout.

Never send raw nanosecond values from `System.nanoTime()` across the network. There is no guarantee two JVMs share an origin or absolute scale for those values.

## 10. Timeout does not mean work is canceled

When a caller runs out of wait time, that does not mean all underlying activity automatically stops. A timeout may only stop the caller from waiting; the task or I/O operation keeps running if the API lacks cancellation or code ignores interrupts.

Distinguish among:

| Action | Meaning |
|---|---|
| Set timeout | Bound how long an API waits |
| Caller timeout | Caller stops waiting for the result and receives a timeout error |
| Cancel Future | Request task cancellation; may send an interrupt |
| Stop I/O | Depends on API, driver, socket, and cancellation support |
| Deadline propagation | Inform downstream steps how much time remains |

To avoid orphaned work after a request times out:

- Propagate remaining budget down to HTTP/database layers.
- Use APIs with proper timeout/cancel support.
- Check interruption inside loops or long-running tasks.
- Cancel remaining parallel tasks when a request fails.
- Close resources with try-with-resources.
- Do not retry once the deadline has expired.

## 11. Choosing timeouts per layer

A system can have many different timeouts. Configure them in a parent-child relationship where a child operation's timeout never exceeds the request's remaining budget.

| Layer | Timeout example | Role |
|---|---|---|
| Client/API gateway | Total request wait time | Bounds end-to-end experience |
| Server request handler | Request deadline | Shared in-application budget |
| HTTP connect | Connection setup time | Bounds opening the connection |
| HTTP request | Response wait time | Bounds the service call |
| Database query | Statement/driver query timeout | Bounds the query |
| Future/task | Result wait time | Bounds caller waiting on task |
| Retry/backoff | Remaining budget share | Prevents retries past deadline |

Do not accidentally configure backend timeouts longer than the gateway timeout. If the gateway times out after 2 seconds while the backend keeps working for 10 seconds, the system continues consuming threads, connections, and resources for a request the caller already abandoned.

At the same time, do not set all timeouts identically without accounting for overhead. Reserve part of the budget for response serialization, necessary logging, cleanup, and returning the response to the caller.

## 12. Common mistakes

| Design mistake | Consequence | Fix |
|---|---|---|
| Reusing initial timeout at each step | Total request time can exceed the limit | Propagate one shared deadline |
| Using `currentTimeMillis()` for elapsed time | Clock adjustments can skew measurements | Use `System.nanoTime()` within the same JVM |
| Creating a new deadline in every internal service | Budget resets at every step | Pass the same deadline or remaining budget |
| Calling Future.get with initial timeout on every wait | Total wait time can exceed the deadline | Compute remaining time before each get |
| Retrying without counting backoff | Retries continue after request time expires | Subtract backoff duration from the budget |
| Assuming TimeoutException stops the task | Task can keep running in the background | Cancel the task and ensure code/APIs honor cancellation |
| Sending nanoTime over the network | Hosts lack a shared monotonic clock origin | Pass remaining duration or controlled UTC deadline |
| Setting connect timeout without request timeout | Connect succeeds, then response waits too long | Configure both timeouts for their proper scopes |
| Using tiny timeouts without checking API granularity | Some APIs only accept seconds or have specific semantics | Verify driver/API resolution and behavior |

## 13. Implementation workflow in Java 21

When designing a multi-step request, follow this sequence:

1. Determine the end-to-end budget based on caller timeout or SLA.
2. Create one deadline as soon as request handling begins using `System.nanoTime()`.
3. Propagate the deadline across internal steps; do not recreate the full timeout.
4. Before each I/O call or wait, read remaining budget and apply the step's own cap.
5. Account for retries, backoff, and parallel execution within the shared budget.
6. When the deadline expires, stop accepting more work, cancel remaining tasks where possible, and return an appropriate timeout error.
7. Ensure I/O APIs and drivers have explicit timeouts; do not assume caller timeouts halt all underlying work.
8. Record per-layer timeouts to identify which steps routinely exhaust the budget.

Cross-request timeout budgets align all layers in an application under a single end-to-end time limit. In Java 21, combining a monotonic deadline, `Duration`, HTTP/Future timeouts, and proper cancellation makes request behavior far more predictable. Virtual threads make thread-per-request convenient, yet deadline policies, resource limits, and task cancellation still require explicit design.

## References

- [Oracle Java SE 21 API — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime())
- [Oracle Java SE 21 API — Duration](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Duration.html)
- [Oracle Java SE 21 API — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Oracle Java SE 21 API — Future.get](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html#get(long,java.util.concurrent.TimeUnit))
- [Oracle Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
