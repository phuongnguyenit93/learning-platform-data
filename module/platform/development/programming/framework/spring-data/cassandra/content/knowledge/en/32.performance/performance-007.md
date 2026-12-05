# Limiting Concurrency via Request Throttling in Spring Data Cassandra

An application using **Spring Data Cassandra** can issue many CQL queries simultaneously via repositories, `CassandraTemplate`, `ReactiveCassandraTemplate`, or the Java Driver. When traffic spikes suddenly, the number of requests awaiting responses (*in-flight requests*) can exceed what the client, coordinators, and Cassandra replicas can process. At that point, adding threads, raising timeouts, or retrying aggressively usually makes queues longer, latency higher, and failures wider.

**Concurrency limiting** is a mechanism that caps how many requests may execute at once; requests arriving when capacity is full are either placed in a **bounded queue** or **rejected early**. It is a form of *request throttling* and *bulkhead*: one traffic spike must not consume unbounded application or database resources.

This lesson explains how to enforce limits in the Java Driver, Spring Data, and Reactor, how to coordinate them with timeouts, retries, paging, and consistency levels, and how to measure whether the limit actually stabilizes the system.

## 1. Why Does Cassandra Still Need Request Throttling?

Cassandra distributes data by **partition key**. The driver sends a CQL statement to a **coordinator**, which coordinates with the replicas owning that partition and responds according to the **consistency level** (CL). Requests can incur network hops, disk reads, tombstone processing, and compaction work; queries hitting a hot partition can even overload one group of replicas while other cluster nodes sit idle.

~~~mermaid
flowchart LR
    A["API / Job / Consumer"] --> B["Spring Data Cassandra Service"]
    B --> L["In-flight request limiter"]
    L --> D["Java Driver / CqlSession"]
    D --> C["Coordinator"]
    C --> R1["Replica A"]
    C --> R2["Replica B"]
    C --> R3["Replica C"]
    B -. "Early rejection when full" .-> E["503 / error signal / controlled retry"]
~~~

Because each request waiting on Cassandra holds memory, callbacks, connections, or processing resources in the application, too many concurrent requests strain both client and cluster. Even in reactive code, fewer blocked threads **do not mean** outbound requests are infinite or free.

### Distinguishing Commonly Confused Mechanisms

| Mechanism | What Does It Limit? | Example |
| --- | --- | --- |
| **Concurrency limiter / bulkhead** | Operations executing simultaneously | At most 64 in-flight Cassandra requests per application instance. |
| **Rate limiter** | Requests accepted per unit of time | At most 500 requests/second from a client group. |
| **Bounded queue** | Requests allowed to wait for an execution slot | With 64 requests running, at most 128 more waiting. |
| **Backpressure** | Downstream signaling how many items it can receive | A Reactor subscriber uses `request(n)` to pace items from upstream. |
| **Timeout / deadline** | Maximum time a request may wait or execute | Once a 2-second budget expires, the request fails cleanly. |
| **Retry policy** | Count and conditions for retrying after failure | Retry only safe operations, finitely, with backoff. |

These mechanisms complement each other but **do not replace one another**. A rate limit of 500 requests/second can still send in-flight counts soaring if each request suddenly slows from 40 ms to 800 ms. Conversely, a cap of 64 in-flight requests does not guarantee 500 requests/second: throughput depends on actual latency and processing capacity.

### Reasoning from Little's Law

In a relatively steady state, Little's Law tells us:

\[
L = \lambda W
\]

Where `L` is the average number of requests in the system, `λ` is average throughput (requests/second), and `W` is average residence time per request (seconds).

For example, a workload with **500 requests/second** and an average latency of **80 ms = 0.08 seconds** yields:

\[
L = 500 \times 0.08 = 40\ \text{requests}
\]

This provides an initial estimate, **not an automatic formula for picking the final limit**. Bursts, `p95/p99`, partition key skew, retries, CL settings, and application instance counts all affect the right threshold. If average latency rises to 400 ms while arrivals stay at 500 requests/second, the same formula implies 200 concurrent requests; a sensible cap prevents hundreds of requests from piling onto the database and forces early overload signals.

## 2. Where Should Limits Be Placed in Spring Data Cassandra?

There are three practical layers, each with a different scope:

1. **API / job boundary:** caps accepted work before touching the database. Useful for protecting HTTP deadlines, memory, queue consumption rates, and fairness across callers.
2. **Service / repository:** places a shared bulkhead over a group of heavy queries, or caps `flatMap` when iterating through a list. Useful for targeted workloads, such as batched partition-key updates.
3. **Java Driver:** throttles CQL requests on a shared driver session (`CqlSession`), protecting the client tier even when multiple services share the driver.

Layering limits makes sense when each layer protects a distinct resource, but measure combined behavior: a request might wait at the API layer and then wait again in the driver throttler, burning its timeout budget **before** the query even runs.

| Limit Location | Typical Scope | Caveat |
| --- | --- | --- |
| Method using `flatMap(..., concurrency)` | A single subscription of one stream | Multiple subscribers or HTTP requests still create parallel streams. |
| Singleton service bulkhead | One application instance, if all protected queries go through it | Multiple pods/instances multiply total capacity; bypassed if other paths exist. |
| Java Driver request throttler | Requests flowing through the configured `CqlSession` | Must understand how the driver counts/queues/rejects; not a cluster-wide limit. |
| API gateway / consumer concurrency | An entrypoint group or consumer partition | Other database clients still need separate control. |

In an application with 10 pods each allowing 64 in-flight Cassandra requests, cluster-bound concurrency can reach ~**640** before counting other client systems. Never conclude the cluster can handle only 64 requests just because each instance is capped at 64.

## 3. Java Driver 4.x Request Throttling

Java Driver 4.x provides a session-level **request throttler**. One option is `ConcurrencyLimitingRequestThrottler`, which bounds active concurrent requests and queued waiting requests.

**Illustrative** HOCON configuration for driver 4.x:

~~~hocon
datastax-java-driver {
  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 64
    max-queue-size = 128
  }
  basic.request.timeout = 3 seconds
}
~~~

The numbers **64 and 128 are experimental examples only**—not default recommendations for every system. Real configuration must match your Java Driver/Spring Boot version, how `application.conf` is loaded, and your cluster's capacity.

Intended behavior:

- While active requests are below `max-concurrent-requests`, the driver dispatches requests immediately.
- Once in-flight capacity is full, new requests wait as long as the queue has not reached `max-queue-size`.
- Once the queue is also full, new requests fail immediately with client-side throttling, typically `RequestThrottlingException`.
- Queued requests continue consuming the caller's **time budget**. Large queues cause many requests to time out before getting a turn to run.

Driver `RequestThrottlingException` is **not** `OverloadedException` returned by a Cassandra coordinator. Both relate to overload, yet one signals a client-side limit while the other comes from the server. Distinguishing them tells you whether to tune application admission or investigate Cassandra resources.

### Choosing Queue Length

A queue creates no extra processing capacity; it only absorbs brief bursts. If arrival rate exceeds completion rate over a sustained period, the queue eventually fills up and latency climbs.

Suppose concurrency is capped at 64 requests averaging 80 ms each; a **very rough capacity estimate** is:

\[
\frac{64}{0.08} = 800\ \text{requests/second}
\]

This holds only if 80 ms latency stays constant and no other bottleneck appears. Under high load, latency usually rises and real throughput can be much lower; actual benchmarks matter more than division.

If 128 requests sit queued, tail wait time becomes significant, especially when requests ahead run abnormally slow. A request with a 500 ms deadline gains little from a deep queue. Therefore:

1. Set the **concurrency limit** where `p95/p99` and error rates remain acceptable.
2. Allow only a **bounded queue** sized to absorb brief bursts within SLO.
3. Fail fast once completing before the deadline is unlikely; never let queues grow unboundedly.
4. Monitor queue wait time, timeouts, and rejection rates after every adjustment.

Do not enlarge the queue merely to lower rejection counts; you may simply be trading an instant rejection for a timeout several seconds later.

## 4. Limiting Concurrency for `CompletionStage` / `CompletableFuture`

If your app calls `CqlSession.executeAsync(...)` or SDKs returning `CompletionStage`, you can use a **non-blocking `Semaphore`** via `tryAcquire()` to build a service-level bulkhead. The code below fails fast when no permit is left, avoiding blocking threads just to wait:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

final class InFlightLimitExceededException extends RuntimeException {
    InFlightLimitExceededException() {
        super("Cassandra in-flight limit reached");
    }
}

final class AsyncInFlightLimiter {
    private final Semaphore permits;

    AsyncInFlightLimiter(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
    }

    <T> CompletionStage<T> execute(
            Supplier<? extends CompletionStage<T>> operation) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new InFlightLimitExceededException());
        }

        try {
            CompletionStage<T> running =
                Objects.requireNonNull(operation.get());
            return running.whenComplete((value, error) -> permits.release());
        } catch (RuntimeException | Error error) {
            permits.release();
            throw error;
        }
    }
}
~~~

A permit is released only when the **underlying stage completes**, whether successfully or with an error; if `operation.get()` throws before returning a stage, `catch` releases the permit. Using `tryAcquire()` avoids calling blocking `acquire()`/`join()` on request-handling threads.

Integrating with a partition-key CQL read:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncOrderReader {
    private final CqlSession session;
    private final AsyncInFlightLimiter limiter;

    AsyncOrderReader(CqlSession session, AsyncInFlightLimiter limiter) {
        this.session = session;
        this.limiter = limiter;
    }

    CompletionStage<Optional<String>> findState(UUID orderId) {
        SimpleStatement query = SimpleStatement.builder(
                "SELECT state FROM orders_by_id WHERE order_id = ?")
            .addPositionalValue(orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true)
            .build();

        return limiter.execute(() -> session.executeAsync(query))
            .thenApply(result -> Optional.ofNullable(result.one())
                .map(row -> row.getString("state")));
    }
}
~~~

Assume `orders_by_id` has `order_id uuid PRIMARY KEY` and column `state text`; the CL in this example requires a keyspace/cluster RF sufficient for `LOCAL_QUORUM`. On a single-node RF=1 test setup, adjust CL/RF appropriately.

**Scope limitation:** this limiter only governs requests routed through this instance in one JVM process. Other code calling `session.executeAsync` directly bypasses it. Pair a service limiter with the driver throttler to protect the whole session.

### Application-Layer Cancellation Does Not Stop CQL

When a client cancels an HTTP request, `CompletableFuture.cancel(...)` or subscriber cancellation does not guarantee the coordinator/replicas stop executing an already-sent mutation. If you release a permit immediately upon HTTP cancellation while the database is still working, the system may keep admitting more requests onto Cassandra. Therefore **define clearly which phase a permit covers**. Here the permit is released when the source stage completes; no promise is made that stage cancellation halts server I/O.

## 5. Limits in Reactor and Reactive Spring Data Cassandra

### 5.1. Bounding `flatMap` Within a Stream

With `ReactiveCassandraRepository` or `ReactiveCassandraTemplate`, an easy first control is the `concurrency` parameter on `Flux.flatMap`:

~~~java
import java.util.UUID;
import reactor.core.publisher.Flux;

// Assume repository.findById(UUID) returns Mono<OrderById>.
Flux<OrderById> loadOrders(Flux<UUID> orderIds,
                          OrderReactiveRepository repository) {
    int maxConcurrent = 16;
    int prefetch = 1;
    return orderIds.flatMap(
        id -> repository.findById(id),
        maxConcurrent,
        prefetch
    );
}
~~~

Here `flatMap` keeps at most 16 active **inner publishers** for **one subscription**. This helps when a service reads a list of IDs, yet **it is not a global limit**: if 100 HTTP requests subscribe concurrently, the app can still fire huge numbers of parallel queries. `prefetch` tunes demand to each inner publisher; it is neither a connection pool cap nor a CQL page-size limit.

Note also that `flatMap` can emit items in **completion order** rather than input order. When ordering must be preserved, evaluate `flatMapSequential` or `concatMap`, measuring latency vs. throughput trade-offs. Never crank up `parallel()` to cure timeouts when the bottleneck is at the replicas.

### 5.2. Shared Bulkhead in a Reactive Service

To limit concurrency across **all subscriptions passing through a service instance**, create a limiter managed as a singleton Spring bean. `Mono.defer` ensures permits are acquired only at subscription time, not during pipeline assembly:

~~~java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Mono;

final class ReactiveInFlightLimiter {
    private final Semaphore permits;

    ReactiveInFlightLimiter(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
    }

    <T> Mono<T> execute(Supplier<Mono<T>> operation) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new InFlightLimitExceededException());
            }
            return Mono.defer(operation)
                .doFinally(signal -> permits.release());
        });
    }
}
~~~

Using it in a service:

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;

final class ReactiveOrderReader {
    private final OrderReactiveRepository repository;
    private final ReactiveInFlightLimiter limiter;

    ReactiveOrderReader(OrderReactiveRepository repository,
                        ReactiveInFlightLimiter limiter) {
        this.repository = repository;
        this.limiter = limiter;
    }

    Mono<OrderById> find(UUID orderId) {
        return limiter.execute(() -> repository.findById(orderId));
    }
}
~~~

Assume `OrderReactiveRepository` extends `ReactiveCassandraRepository<OrderById, UUID>` and `OrderById` maps to a table with partition key `order_id`. In real Spring applications, register `ReactiveInFlightLimiter` as a **shared bean** configured from properties; never instantiate a fresh limiter per HTTP request, which would give every request its own private quota and leave the system unprotected.

`doFinally` runs on completion, error, or cancellation. That prevents leaking permits in reactive pipelines, though keep its boundary in mind: when Reactor cancellation fires before driver/server execution finishes, the permit may be freed earlier than Cassandra resources actually clear. Thus **the driver throttler remains a valuable backstop** for all driver-visible requests.

### 5.3. Backpressure Does Not Bound Every CQL Query Automatically

`StepVerifier` or a subscriber calling `request(1)` asks the publisher for one item. That paces `onNext` signals, yet it does not guarantee `request(1)` makes Cassandra read strictly one row or send one network request. The driver may still fetch full pages, buffer rows, and prefetch internally.

For multi-row queries, tune `pageSize`/fetch size alongside concurrent queries:

- **Small page size:** reduces per-page memory and payload size, but increases round-trips for large results.
- **Large page size:** reduces page fetches, but raises per-page cost and memory under high concurrency.
- **High concurrency × large page size:** can cause severe memory/traffic spikes even when downstream subscribers process slowly.

Testing backpressure against a mocked `Flux` only verifies publisher contracts; proving fetch counts, memory, or latency with real Cassandra requires metrics and integration tests.

## 6. Request Throttling and Query-Driven Data Design

Request limiters regulate how fast work enters the system, yet they cannot fix an overly expensive CQL statement. In Cassandra, performance is heavily governed by **partition key design**, clustering columns, partition size, and read/write patterns.

| Symptom | Why a Limiter Alone Is Insufficient | What Must Be Fixed Simultaneously |
| --- | --- | --- |
| All requests hit one partition key | One replica group absorbs far more load than others. | Re-distribute key/partition design for the query pattern; consider bucketing where valid. |
| Queries scan too many rows/tombstones | Every single request burns CPU, I/O, and time. | Redesign tables for the access pattern; control TTLs/tombstones, paging, and query bounds. |
| Large bulk writes | One request carries many mutations touching multiple partitions. | Split workloads cleanly; avoid misusing batches as a blind throughput booster. |
| CL set higher than cluster can sustain | Waits on slow replicas or triggers `Unavailable`/timeouts. | Review RF, datacenter layout, replica health, and business consistency requirements. |
| Retry storms during timeouts | Multiplies physical requests while the cluster is already degraded. | Cap retries, add backoff with jitter, and enforce a total retry budget. |
| One heavy endpoint starves shared quota | Light queries also starve for permits. | Isolate quotas/bulkheads by query class once metrics justify it. |

For example, if a screen loads order details by `order_id`, a table `orders_by_id` partitioned by `order_id` fits naturally. Never run `ALLOW FILTERING` scans and expect lower concurrency alone to solve the problem.

### Never Trade Consistency Blindly for Throughput

`LOCAL_QUORUM` with `RF = 3` in one datacenter requires two replicas to respond; `LOCAL_ONE` requires one. Changing CL alters read/write semantics and fault tolerance. Before lowering CL because of timeouts, verify whether the product accepts the weaker consistency guarantees; tune limiters **at the CL the business actually requires**.

## 7. Coordinating Limiters, Timeouts, Retries, and Overload Handling

A resilient design answers all four questions:

1. **Is capacity available?** If not, is the request rejected immediately or queued for a bounded duration?
2. **Is enough time left?** If the deadline is nearly expired, queuing is usually pointless.
3. **Is the operation safe to retry?** Keyed reads can usually retry finitely; non-idempotent writes must avoid blind retries.
4. **Who owns retries?** Driver, service, HTTP client, or message consumer? Never let multiple layers stack unbounded retries.

~~~mermaid
flowchart TD
    A["Request arrives at service"] --> B{"Deadline budget remaining?"}
    B -- "No" --> X["Return timeout/deadline error"]
    B -- "Yes" --> C{"Limiter permit available?"}
    C -- "No" --> D["Reject early / bounded queue"]
    C -- "Yes" --> E["Send CQL to driver"]
    E --> F{"Outcome"}
    F -- "Success" --> G["Return data, release permit"]
    F -- "Transient error" --> H{"Safe to retry and budget left?"}
    H -- "Yes" --> I["Backoff + jitter, then retry"]
    I --> B
    H -- "No" --> J["Return contextual error"]
    F -- "WriteTimeout" --> K["Reconcile uncertain write state"]
~~~

This diagram illustrates principles only. In concrete implementations, permits are normally released when the stage/publisher finishes; retries may either hold one permit across the whole sequence or re-acquire per attempt. Choose one clear accounting rule so active load is never undercounted.

### Classifying Errors

- **`RequestThrottlingException` / app bulkhead rejection:** client-side capacity limit reached. Return HTTP **503 Service Unavailable** for temporary infrastructure overload; HTTP **429 Too Many Requests** fits per-client rate/quota enforcement better. Internal protocols may map to distinct error codes.
- **`OverloadedException`:** Cassandra coordinator rejected the request due to overload. Avoid immediate retries; shed concurrency and inspect the cluster.
- **`ReadTimeoutException` / `UnavailableException`:** safe reads may retry finitely while deadline budget remains, alongside investigating CL, replicas, and latency.
- **`WriteTimeoutException`:** write outcome is **uncertain**; one or more replicas may already have persisted the mutation. Retry only if the operation is idempotent and paired with proper reconciliation.
- **`DriverTimeoutException`:** driver-side request deadline expired; distinguish from server timeouts and queue wait time.

**Never use retries to bypass a limiter.** If callers hit a quota error and loop-retry immediately, rejected requests flood back in and burn CPU/network. If returning `Retry-After`, base the value on admission policy or real system state—never promise an arbitrary recovery time without evidence.

### Multi-Layer Retry Amplification

If an HTTP client retries up to 3 times, the service retries up to 2 times, and the driver retries 2 more times, worst-case execution can reach **3 × 2 × 2 = 12 attempts** for a single initial action. Every attempt competes for the exact same concurrency budget. Designate one primary layer to coordinate retries, count total attempts, honor a shared deadline, and back off when the cluster is clearly overloaded.

## 8. Testing Limiters and Measuring Performance

### 8.1. Unit Testing an Async Limiter

Good tests do not rely on `Thread.sleep()`. For a `CompletionStage` limiter, hold the first request pending, verify the second is rejected, then complete the first and verify the permit is reused:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AsyncInFlightLimiterTest {
    @Test
    void rejectsWhenFullAndReleasesAfterCompletion() {
        AsyncInFlightLimiter limiter = new AsyncInFlightLimiter(1);
        CompletableFuture<String> firstReply = new CompletableFuture<>();

        var first = limiter.execute(() -> firstReply);
        var rejected = limiter.execute(
            () -> CompletableFuture.completedFuture("SECOND"));

        CompletionException error = assertThrows(
            CompletionException.class,
            () -> rejected.toCompletableFuture().join());
        assertInstanceOf(InFlightLimitExceededException.class,
            error.getCause());

        firstReply.complete("FIRST");
        assertEquals("FIRST", first.toCompletableFuture().join());

        var next = limiter.execute(
            () -> CompletableFuture.completedFuture("THIRD"));
        assertEquals("THIRD", next.toCompletableFuture().join());
    }
}
~~~

Also add tests for **supplier throwing before returning a stage**, **exceptional stage completion**, **multi-threaded contention**, and **timeouts/cancellations** under your contract. Tests must prove no permits leak and active source operations never exceed quota—not merely assert exception messages.

### 8.2. `StepVerifier` for a Reactive Bulkhead

With Reactor, verify safety when an active subscription holds a permit and gets cancelled:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveInFlightLimiterTest {
    @Test
    void cancelledSubscriptionReleasesPermit() {
        ReactiveInFlightLimiter limiter = new ReactiveInFlightLimiter(1);

        Disposable active = limiter.execute(Mono::<String>never)
            .subscribe();
        try {
            StepVerifier.create(
                    limiter.execute(() -> Mono.just("SECOND")))
                .expectError(InFlightLimitExceededException.class)
                .verify(Duration.ofSeconds(2));
        } finally {
            active.dispose();
        }

        StepVerifier.create(
                limiter.execute(() -> Mono.just("THIRD")))
            .expectNext("THIRD")
            .verifyComplete();
    }
}
~~~

Here `Mono.never()` keeps the first subscription open and `dispose()` triggers `doFinally(CANCEL)`, releasing the permit. This **tests only the Reactor limiter**; it does not prove CQL cancellation on real Cassandra.

### 8.3. Metrics and Alerting

| Metric | Operational Question |
| --- | --- |
| Current **in-flight** requests and permit utilization | Are we hitting the limit frequently? |
| Queue depth and queue wait time (`p50/p95/p99`) | Is queuing eating most of the deadline? |
| Requests rejected by client limiter / driver throttler | Are we short on admission capacity or hit by heavy bursts? |
| Successful throughput per query class/table | Did raising the limit actually complete more useful work? |
| End-to-end latency and Cassandra latency (`p95/p99`) | Is time growing in queues, the driver, or the server? |
| Timeouts, `Unavailable`, `Overloaded`, retry attempts | Is the cluster degrading or are retries amplifying overload? |
| GC, CPU, heap, connection pool, pending tasks, dropped messages | Is the bottleneck in the JVM/client or on Cassandra nodes? |
| Partition size, tombstones, rows/page, hot partitions | Are queries or data distribution unhealthy? |

In the Java Driver, enable the metrics supported by your driver version; in Spring Boot, use Micrometer/Actuator for application metrics. **Never attach sensitive partition keys or per-order IDs** as metric tags: high cardinality overwhelms observability backends. Use bounded tags like operation type, keyspace, table, and error class.

### 8.4. Methodical Load Testing

A structured tuning cycle runs as follows:

1. **Fix the workload:** read/write ratio, partition key distribution, row size, page size, CL, RF, client count, and deadlines. Seed data that reflects large partitions/hotspots where applicable.
2. **Capture baseline:** successful throughput, `p50/p95/p99` latency, timeouts, and resources below saturation; never rely on average CPU alone.
3. **Controlled ramp-up:** hold the workload shape constant and raise arrival rate; locate the point where throughput stops scaling proportionally while latency, timeouts, and queues spike.
4. **Sweep concurrency caps:** e.g., 16, 32, 64, 96 under identical load generation. These values are examples only, not default settings.
5. **Choose quota with headroom:** prefer a cap that keeps SLOs intact during bursts or a slow replica, rather than chasing maximum ideal-case throughput.
6. **Verify rejection and recovery:** when full, requests reject cleanly or wait in bounded queues; once load subsides, queues, latency, and error rates must return to normal.
7. **Verify multi-instance totals:** ensure aggregate quota across pods fits cluster capacity and coexisting keyspace consumers.

Run heavy load tests or replica-failure simulations in authorized isolated environments. In production, roll out quota changes incrementally with telemetry and config rollback ready.

## 9. Practice Scenario: Order Read API Under Load Spike

**Context:** a system stores `orders_by_id(order_id uuid PRIMARY KEY, state text)` accessed via Spring Data Cassandra at `LOCAL_QUORUM`. After a promotional campaign, API traffic surges as users poll order states simultaneously.

Initial observations (synthetic illustrative numbers):

| Metric | Before Spike | During Overload |
| --- | ---: | ---: |
| Completed throughput | 350 requests/s | 360 requests/s |
| Concurrent requests (in-flight) | 30 | 250 |
| `p99` latency | 140 ms | 2,800 ms |
| Timeouts | Low | Spiking fast |

From these illustrative numbers, throughput barely budges while in-flight count and `p99` explode. That signals a need to **measure admission and bottlenecks**, rather than raising concurrency immediately.

A sound response pairs service/driver concurrency limits with bounded queuing and HTTP 503 early rejection per the API contract, while inspecting per-query latency, hot partitions, replica CPU/I/O, and retry rates. Re-run the exact workload to compare successful throughput, `p95/p99`, and error rates. If upstream HTTP clients also retry, verify they honor backoff and deadlines.

To judge **success**, do not look only at lower in-flight counts: successful throughput must meet targets, `p99` must stay inside SLO, and rejected requests must be handled gracefully by clients. If the quota is set too low, latency stays flat while rejecting legitimate traffic even though the database still has spare capacity.

## 10. Remember

- **Concurrency limiters** cap running requests; **rate limits** cap arrival rates; **bounded queues** absorb brief bursts; **backpressure** paces publisher signals. They solve different problems.
- The Java Driver provides a session **request throttler**. `ConcurrencyLimitingRequestThrottler` pairs active concurrency caps with a bounded queue; distinguish client `RequestThrottlingException` from Cassandra's `OverloadedException`.
- In Reactor, `flatMap(..., concurrency)` bounds **one subscription**; a singleton bulkhead using `Mono.defer` and `doFinally` protects across concurrent subscriptions in a service.
- Deadlines, retries, and queues must be sized **together**. Tight retry loops, deep queues, or blindly raised timeouts turn overload into cascading outages.
- **Query-driven partition keys**, sensible paging, consistency levels, and hot-partition control determine Cassandra's health. Limiters protect the system under stress—they do not substitute for sound table and query design.
- Base quotas on **load tests and SLOs**: successful throughput, `p95/p99`, queue wait time, rejection rate, timeouts, and resources on both client and replicas.

### References

- [Apache Cassandra Java Driver 4.x — Request throttling](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/throttling/).
- [Spring Data Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/).
- [Project Reactor — Reactor Core Reference](https://projectreactor.io/docs/core/release/reference/).
- [Project Reactor — Flux API, flatMap](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html).
- [Apache Cassandra — Data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/).
