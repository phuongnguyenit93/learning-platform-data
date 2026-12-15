# Testing Connection Limits, Semaphores, and Overload Behavior

When a service handles many concurrent requests, three separate limits must be tested: how many connections the pool can lease, how many tasks may enter a processing region simultaneously, and how the system responds when capacity is exhausted. These three limits are related, yet none can substitute for another.

A semaphore may cap the number of tasks accessing a database, but it does not prove the connection pool never leases more connections than configured. Likewise, a bounded connection pool does not guarantee fast responses when thousands of requests queue up waiting for a connection. Tests must verify each limit and overload behavior at the exact layer that owns it.

## 1. Distinguishing Connection Limits, Concurrency Limits, and Admission Control

| Mechanism | What does it limit? | Example |
|---|---|---|
| Connection pool | Number of physical/logical connections leased simultaneously | HikariCP caps concurrently borrowed JDBC connections |
| Semaphore | Number of tasks allowed into a processing region or resource simultaneously | At most 20 tasks calling a downstream service |
| Admission control | Amount of work accepted or admitted into the system | Rejecting new requests when slots run out, queues are full, or deadlines are insufficient |
| Rate limiter | Number of requests permitted within a time window | Limiting 100 requests per second per client |

Connection limits and concurrency limits are not necessarily equal. One request may open multiple connections; multiple requests may share a single connection via multiplexing; or a request may hold no connection for most of its lifecycle.

In particular, HTTP/2 can multiplex many streams over a single TCP connection. Therefore, the number of active requests does not equal the number of open sockets. When testing HTTP clients, distinguish application-level concurrent request limits from actual connection limits.

JDK 21 `HttpClient` provides no standard public API to configure a maximum connection pool size directly. If you need to cap concurrent outbound requests, enforce that at the application layer with a semaphore or admission control; do not treat it as proof of TCP socket counts.

## 2. Identifying Invariants to Test

Before writing tests, write down what the system must always keep true:

- Borrowed connections never exceed the pool's `maximumPoolSize`.
- Tasks inside the guarded region never exceed the semaphore's permit count.
- When capacity is exhausted, new requests are rejected or wait only for a bounded duration.
- Every permit and connection is returned on success, failure, timeout, or cancellation.
- The system does not maintain an unbounded queue that drives uncontrolled latency and memory growth.
- Overload responses use status codes and headers consistent with API policy.

These invariants should be verified through observable metrics: active connections, active tasks, peak concurrency, rejected requests, wait times, and HTTP results.

## 3. Using Semaphore to Cap Concurrent Tasks

A `Semaphore` manages a fixed count of permits. A task must acquire a permit before entering the guarded region; upon leaving that region, the permit must be released in `finally`.

~~~java
import java.util.concurrent.Semaphore;

final class DownstreamGate {
    private final Semaphore permits = new Semaphore(20);

    Result callDownstream() throws Exception {
        permits.acquire();
        try {
            return invokeRemoteService();
        } finally {
            permits.release();
        }
    }

    private Result invokeRemoteService() {
        // Invoke downstream service.
        return new Result();
    }

    static final class Result {}
}
~~~

This code allows at most 20 tasks simultaneously in the downstream call region. The 21st task and beyond wait for a permit. With virtual threads, waiting on a semaphore parks the virtual thread and yields its carrier; however, waiting virtual threads still consume memory and do not replace ingress backpressure.

To reject immediately when saturated, use `tryAcquire()`:

~~~java
if (!permits.tryAcquire()) {
    return overloadedResponse();
}
try {
    return invokeRemoteService();
} finally {
    permits.release();
}
~~~

To wait for a bounded duration, use `tryAcquire(timeout, unit)`. Choose the timeout based on the request's remaining deadline; do not add waiting time exceeding what the caller can tolerate.

Never call `release()` across multiple branches or before the underlying resource is actually returned. If `acquire` succeeds and an error path skips `release`, permits leak and the service will eventually reject all requests. Calling `release` more times than `acquire` breaks the intended limit.

A `Semaphore` can be created in fair mode to favor longer-waiting threads, though fairness can reduce throughput and does not guarantee end-to-end application ordering. Enable fairness only when queue ordering is an explicit requirement to measure and test.

## 4. Testing That a Semaphore Never Exceeds Its Limit

Tests should synchronize with latches to hold a group of tasks inside the guarded region rather than relying on `Thread.sleep()` and hoping threads overlap. Java 21 allows using virtual-thread-per-task executors in tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class SemaphoreLimitTest {
    @Test
    void neverRunsMoreTasksThanThereArePermits() throws Exception {
        int limit = 3;
        int taskCount = 12;
        Semaphore permits = new Semaphore(limit);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        CountDownLatch entered = new CountDownLatch(limit);
        CountDownLatch releaseWorkers = new CountDownLatch(1);

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = IntStream.range(0, taskCount)
                    .mapToObj(ignored -> executor.submit(() -> {
                        permits.acquire();
                        try {
                            int now = active.incrementAndGet();
                            peak.accumulateAndGet(now, Math::max);
                            entered.countDown();
                            if (!releaseWorkers.await(10, TimeUnit.SECONDS)) {
                                throw new IllegalStateException("Test timed out");
                            }
                        } finally {
                            active.decrementAndGet();
                            permits.release();
                        }
                        return null;
                    }))
                    .toList();

            try {
                assertTrue(entered.await(5, TimeUnit.SECONDS));
                assertEquals(limit, active.get());
            } finally {
                releaseWorkers.countDown();
            }

            for (Future<?> future : futures) {
                future.get(10, TimeUnit.SECONDS);
            }
        }

        assertTrue(peak.get() <= limit);
        assertEquals(0, active.get());
    }
}
~~~

Three elements make this test deterministic:

1. `entered` reaches 0 only when three tasks have acquired permits and entered the guarded region.
2. `releaseWorkers` holds those tasks inside so the test can observe `active` before letting them exit.
3. `finally` always opens the latch, even if an assertion fails, so virtual threads are not left waiting while the executor closes.

`peak` tracks maximum observed concurrency. The test confirms `peak` never exceeds `limit` and zero tasks remain active after all futures finish.

## 5. Testing Overload When No Permits Remain

If the policy is immediate rejection, the test must verify the request is rejected and downstream work is never invoked. Example small handler:

~~~java
import java.util.concurrent.Semaphore;

@FunctionalInterface
interface Work {
    void run() throws Exception;
}

record HttpResult(int status, String retryAfter) {}

final class LimitedHandler {
    private final Semaphore permits;
    private final Work work;

    LimitedHandler(Semaphore permits, Work work) {
        this.permits = permits;
        this.work = work;
    }

    HttpResult handle() throws Exception {
        if (!permits.tryAcquire()) {
            return new HttpResult(503, "1");
        }

        try {
            work.run();
            return new HttpResult(200, null);
        } finally {
            permits.release();
        }
    }
}
~~~

The test acquires the single permit beforehand to induce saturation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class OverloadResponseTest {
    @Test
    void rejectsImmediatelyWhenCapacityIsExhausted() throws Exception {
        Semaphore permits = new Semaphore(1);
        AtomicBoolean workCalled = new AtomicBoolean();
        LimitedHandler handler =
                new LimitedHandler(permits, () -> workCalled.set(true));

        assertEquals(1, permits.availablePermits());
        permits.acquire();
        try {
            HttpResult result = handler.handle();

            assertEquals(503, result.status());
            assertEquals("1", result.retryAfter());
            assertFalse(workCalled.get());
        } finally {
            permits.release();
        }
    }
}
~~~

In a real HTTP server, the handler must map `HttpResult` to the actual status code and headers. `503 Service Unavailable` fits when the service itself temporarily lacks capacity; `Retry-After` can guide callers on when to retry. If enforcing a per-client quota or rate limit, `429 Too Many Requests` is usually more appropriate.

Never return `200 OK` and silently drop requests under overload. When rejecting, return a meaningful error, record metrics, and ensure clients retry using backoff with jitter. Immediate retries from all clients can worsen overload.

## 6. Testing Permit Release on Error Paths

Overload tests should accompany tests confirming permits do not leak when work throws exceptions:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.concurrent.Semaphore;
import org.junit.jupiter.api.Test;

class SemaphoreReleaseTest {
    @Test
    void releasesPermitWhenWorkThrows() {
        Semaphore permits = new Semaphore(1);
        LimitedHandler handler = new LimitedHandler(
                permits,
                () -> {
                    throw new IOException("downstream failed");
                }
        );

        assertThrows(IOException.class, handler::handle);
        assertTrue(permits.tryAcquire());
        permits.release();
    }
}
~~~

This test verifies the permit is returned even when downstream fails. Add similar cases for timeout and interruption if the code has dedicated paths for them. `finally` remains the right place to release a permit after a successful acquire.

If a semaphore represents a borrowed connection, release the permit only after the connection is closed or returned to the pool. Do not release the permit at the start of closing while the resource is not yet ready for another task.

## 7. Testing Real Connection Pool Limits

To test `maximumPoolSize`, test the actual pool used by the application. A semaphore test cannot substitute for a pool test because the two components have different lifecycles and timeout behavior.

The following example uses HikariCP with H2 in tests. Add HikariCP, H2, and JUnit Jupiter to test dependencies according to your project's dependency management:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.SQLTransientConnectionException;
import org.junit.jupiter.api.Test;

class ConnectionPoolLimitTest {
    @Test
    void doesNotLeaseMoreConnectionsThanConfigured() throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl("jdbc:h2:mem:pool-limit;DB_CLOSE_DELAY=-1");
        config.setMaximumPoolSize(2);
        config.setMinimumIdle(2);
        config.setConnectionTimeout(500);

        try (HikariDataSource dataSource = new HikariDataSource(config);
             Connection first = dataSource.getConnection();
             Connection second = dataSource.getConnection()) {

            assertEquals(
                    2,
                    dataSource.getHikariPoolMXBean().getActiveConnections()
            );

            assertThrows(
                    SQLTransientConnectionException.class,
                    () -> dataSource.getConnection()
            );

            assertEquals(
                    2,
                    dataSource.getHikariPoolMXBean().getActiveConnections()
            );
        }
    }
}
~~~

The test holds two open connections so the pool cannot grant one to a third request. The third request waits up to `connectionTimeout`; once expired, HikariCP throws `SQLTransientConnectionException`. The test then confirms active connections still do not exceed two.

The short timeout in the test keeps the test fast and is not a production recommendation. In real applications, choose `connectionTimeout` based on request deadlines, database response times, and overall wait budgets.

Testing with H2 verifies HikariCP's bounding behavior in a test environment; it does not replace integration tests against the production database engine and JDBC driver. For other pools, use their corresponding metrics APIs and exception types. Check active connections, idle connections, waiting threads, and acquisition wait time; checking max connections alone is insufficient to evaluate overload.

## 8. Distinguishing Pool Limits from HTTP Request Limits

A JDBC connection pool typically leases one connection to one borrower at a time. An HTTP client may reuse keep-alive connections or multiplex multiple streams over HTTP/2. Thus:

- JDBC `maximumPoolSize = 10` means the pool will not lend more than 10 connections simultaneously.
- `Semaphore(10)` around HTTP calls means at most 10 tasks pass through that region simultaneously.
- `Semaphore(10)` does not guarantee at most 10 TCP sockets; the HTTP client may use fewer sockets via reuse or multiplexing.
- Capping admitted requests at ingress is yet another admission control policy.

When using `java.net.http.HttpClient`, measure in-flight requests, latency, timeouts, and observed connections at the server/network tier. Do not rely on internal properties not guaranteed by the public API to control the JDK's connection pool.

## 9. Testing Bounded Waiting Instead of Unbounded Queues

`Semaphore.acquire()` waits until a permit becomes available or the thread is interrupted. If the system accepts unbounded requests and all wait on `acquire`, waiting tasks can accumulate indefinitely. Virtual threads make each waiting task cheaper than a platform thread, but they do not make memory or deadlines infinite.

To bound waiting:

~~~java
boolean acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);
if (!acquired) {
    return new HttpResult(503, "1");
}

try {
    return processRequest();
} finally {
    permits.release();
}
~~~

Tests should verify:

- A request obtains a permit when one is released within the wait window.
- A request is rejected when the wait window expires.
- Wait time does not exceed a reasonable endpoint budget, accounting for scheduling jitter.
- Interruption is propagated or handled per the caller's contract.

Do not test timeouts by demanding execution duration equal exactly 100 ms. Scheduling, CI load, and clock resolution cause measured durations to fluctuate. Verify the timeout outcome and use sensible tolerances when measuring latency.

## 10. Testing Overload at the HTTP Level

Once the admission controller is unit-tested, write endpoint integration tests confirming the actual HTTP response sent:

1. Hold all permits using a test request blocked inside the handler.
2. Send a second request to the endpoint.
3. Verify the second request receives `503 Service Unavailable` (or `429` if policy is per-client quota).
4. Check the `Retry-After` header if the endpoint exposes it.
5. Verify the downstream mock did not receive the second request.
6. Release the latch so the first request finishes and confirm the permit is returned.
7. Send a new request and confirm the endpoint recovers and returns a successful response.

Hold the first request with a `CountDownLatch` or controllable test double instead of `sleep`. That produces saturation deterministically without random timing dependencies.

With an embedded HTTP server, verify the error body, content type, status, headers, and closing of the response body. Do not call the handler method directly and merely infer that the HTTP layer maps the result properly.

## 11. Testing Under Load and Monitoring Metrics

Unit tests prove invariants at small scale; load tests uncover system-wide limits. Gradually increase concurrent clients/requests and monitor:

| Metric | What to observe |
|---|---|
| Active/idle connections | Whether the pool respects its limit and whether connections are held too long |
| Pending borrowers / waiters | How many requests are waiting for a connection or permit |
| Semaphore active permits | Whether tasks entering the bounded region stay within capacity |
| Rejected requests | Rate of 503/429 responses when saturated |
| Request latency | p50, p95, p99, and permit/connection wait times |
| Throughput | Requests completed per second |
| Downstream timeouts and errors | Whether resource errors translate into appropriate API errors |
| Heap and threads | Whether queues/waiters drive excessive memory or virtual thread growth |

A useful load test suite includes:

- Below-capacity load: requests succeed normally with no unexpected rejections.
- Near-capacity load: latency grows within acceptable limits; active connections/permits reach threshold.
- Above-capacity load: active count never exceeds threshold; excess requests wait with bounds or are rejected.
- Slow or failing downstream: permits/connections are eventually returned and the system recovers once the dependency recovers.
- Short bursts: the system absorbs bursts within queue budgets or sheds excess cleanly without building an unbounded backlog.

Do not look only at average throughput. A system with high throughput whose p99 latency climbs endlessly or whose queue fails to drain after a burst may still be overloaded.

## 12. Common Mistakes When Writing Tests

| Mistake in tests | Why it is unreliable | Fix |
|---|---|---|
| Using `Thread.sleep()` hoping enough tasks started | Timing depends on machine and test load | Use `CountDownLatch`, `CyclicBarrier`, or controllable test doubles |
| Checking `availablePermits()` only once | Does not prove peak concurrency under load | Track active/peak counts inside the guarded region |
| Skipping exception paths | Permits may leak when downstream fails | Add tests verifying permits are released in `finally` |
| Using a semaphore instead of testing the connection pool | Does not verify the real pool enforces `maximumPoolSize` | Hold real connections from the pool and test the next borrow |
| Assuming concurrent requests equal TCP sockets | HTTP/2 multiplexing and keep-alive make those counts differ | Measure each layer separately |
| Testing only the unit handler, skipping HTTP integration | Status/headers/body may map incorrectly | Send real requests to the test endpoint |
| Retrying immediately on `503` | Can trigger a retry storm | Use backoff, jitter, and retry caps |
| Measuring only throughput | Misses queuing and tail latency | Track p95/p99, wait time, rejections, and backlog |

## 13. Pre-Release Checklist

- [ ] Clearly define limits for connection pools, semaphores, and admission control.
- [ ] Test the real connection pool with borrowed connections reaching maximum.
- [ ] Use latches to prove peak concurrency never exceeds permit limits.
- [ ] Test overload when no permits remain and confirm downstream is not called.
- [ ] Test permit release on success, exception, timeout, and interruption.
- [ ] Verify connection/permit wait times fit within request deadlines.
- [ ] Verify HTTP status, body, and `Retry-After` on rejections.
- [ ] Verify endpoint recovery after load subsides and resources are returned.
- [ ] Run load tests below, near, and above capacity.
- [ ] Monitor p95/p99 latency, throughput, active connections, waiters, rejections, and timeouts.
- [ ] Ensure queues and retries are bounded to prevent cascading overload.

Testing resource limits must verify both capacity and behavior once capacity runs out. Connection pools cap leased connections; semaphores bound concurrent processing regions; admission control decides which requests enter or are rejected. When you test each layer independently with deterministic synchronization and then run integrated load tests, the system can hold its bounds, return consistent overload errors, and recover safely when dependencies slow down or fail.
