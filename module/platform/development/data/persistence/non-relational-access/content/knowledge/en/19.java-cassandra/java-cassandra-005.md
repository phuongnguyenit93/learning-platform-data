# Asynchronous Operations and Bounding In-Flight Requests

## 1. Why Can Calling Cassandra Asynchronously Still Overload the System?

A Java API must retrieve an order timeline from Cassandra. At 50 concurrent users, every request responds quickly; at 5,000 concurrent requests, p99 latency spikes and some requests time out. Developers used `CqlSession.executeAsync()`, avoiding blocking HTTP worker threads, yet the system still overloaded.

**Root cause:** *asynchrony* keeps the application from occupying a thread while waiting on I/O, yet **does not automatically bound** the number of requests being sent, queue depth, pages being fetched, or pressure on the Cassandra cluster. Calling `executeAsync` immediately for every incoming request can generate:

- Too many **in-flight** requests at client/driver and coordinator.
- Rapidly growing queues waiting for connections/stream IDs or the request throttler.
- Many completion callbacks running on driver I/O threads, delaying other responses.
- Fan-out across hundreds of partitions for a single HTTP request.
- Retries/speculative executions multiplying load precisely when the cluster is unhealthy.
- Unobserved async results, leading to lost errors, excessive memory, or duplicate updates after timeouts.

This lesson belongs to the **Java and Cassandra** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, covering how Java accesses MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), driver selection, reads/writes, indexing, consistency, transactions, scaling, and error handling. The focus here is the **Apache Cassandra Java Driver 4.x asynchronous API** and mechanisms for **bounding concurrent/pending requests**. Other stores appear only in examples of authoritative sources, caches, and read models.

**Learning objectives:** after this lesson, you can use `CompletionStage<AsyncResultSet>` for non-blocking reads/writes; chain operations via `thenApply/thenCompose`; paginate asynchronously; avoid blocking I/O threads; apply admission control, bounded concurrency, and the driver throttler; distinguish timeouts, overload, consistency errors, and unknown outcomes; measure p95/p99, queue depth, and in-flight counts; and write load and concurrency tests.

## 2. Asynchrony, Parallelism, and Backpressure Are Three Different Concepts

| Concept | Meaning | What It Does Not Guarantee |
|---|---|---|
| **Asynchronous I/O** | Caller immediately receives a stage representing a future result without blocking the same thread waiting for Cassandra | Fewer requests or infinite cluster capacity |
| **Concurrency** | Multiple requests are executing or awaiting responses simultaneously | All succeed or maintain low latency |
| **Parallelism** | Multiple tasks literally run simultaneously across CPUs/nodes/connections | Not every async callback runs in parallel |
| **Backpressure** | Downstream/resource limits cause upstream to slow down, wait boundedly, or be rejected | Does not arise automatically just from using `CompletionStage` |
| **Admission control** | Deciding upfront how much work to accept | Does not alter Cassandra's physical limits |
| **Rate limiting** | Bounding the rate of *starting* requests over a time window | Does not fix the number of requests currently waiting on I/O |
| **Concurrency limiting** | Bounding the number of requests *executing simultaneously* | Does not cap total RPS when latency is short |

For instance, at 2,000 req/s with an average Cassandra latency of 25 ms, the *average* in-flight count is roughly **50** by Little's Law (`L = λ × W`). If average latency jumps to 250 ms at the same arrival rate, uncompleted work can climb to **500**. Without bounds, the feedback loop **higher load → longer waits → more in-flight → even higher load** can collapse the system.

This is only an **estimate from assumptions**, not production tuning values to copy verbatim. Choosing thresholds requires inspecting p95/p99 distributions, retries, service instance counts, replica counts, hot partitions, throughput, and actual SLOs.

## 3. Anatomy of an Async Call from Java to Cassandra

~~~mermaid
sequenceDiagram
    participant H as HTTP handler
    participant A as Application adapter
    participant D as Cassandra Java Driver
    participant C as Cassandra coordinator
    H->>A: GET /orders/O-42/events
    A->>D: executeAsync(boundStatement)
    D-->>A: CompletionStage (no result yet)
    Note over H,A: Do not hold thread just to wait on I/O
    D->>C: CQL request
    C-->>D: Response page / error
    D-->>A: Complete stage
    A-->>H: DTO / mapped error
~~~

In Java Driver 4.x:

- `CqlSession.executeAsync(...)` returns **`CompletionStage<AsyncResultSet>`**.
- `CompletionStage` represents the eventual result, error, and composition **without requiring `get()`/`join()`**.
- `AsyncResultSet` holds only **the current page of data**. For further pages, call `fetchNextPage()` and chain the next stage.
- Callbacks attached directly to the stage may execute **on driver Netty I/O threads**; never block these threads with JDBC, blocking HTTP, `sleep`, or `session.execute()`.
- The driver manages connection pools, stream IDs, coordinator selection, retry policies, and other limits; the application must still bound the amount of work it generates.

### 3.1. Two Important Kinds of Limits

**Application-layer limit:** "Within each Java instance, allow at most 80 active Cassandra operations for the timeline API; once exhausted, return overload or place into a bounded queue." This protects application resources by use case, tenant, or operation class.

**Cassandra Java Driver limit:** the request throttler caps how many requests may execute concurrently **across the entire session**, with a bounded queue. The driver also caps stream IDs/requests per connection. These limits are **complementary**, not substitutes for each other.

## 4. Sample Workload: Order Timeline by Partition

To examine I/O limits clearly, use a query-designed Cassandra table:

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, order_id), event_ts, event_id)
) WITH CLUSTERING ORDER BY (
    event_ts DESC,
    event_id DESC
);
~~~

Primary query:

~~~sql
SELECT event_ts, event_id, event_type, source_version
FROM order_events_by_order
WHERE tenant_id = ?
  AND order_id = ?
LIMIT ?;
~~~

A query with the full **composite partition key `(tenant_id,order_id)`** fetching a bounded number of events is a far sounder foundation than scanning hundreds of partitions. Async APIs **cannot fix a CQL statement mismatched to the data model**.

In the illustrative architecture, MongoDB is the authoritative source for order state, Redis holds summary caches, Cassandra stores timelines, and Neo4j holds graph projections. If Cassandra returns empty right after a MongoDB commit, consider **projection lag** rather than assuming the Order does not exist. Consistency across independent stores is not solved merely by `executeAsync`.

## 5. CqlSession and PreparedStatement Lifecycle

### 5.1. One Session per Service Lifecycle

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Illustrative fragment for test environments.
try (CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("datacenter1")
    .withKeyspace("demo")
    .build()) {
    // Initialize adapters, prepare statements, then serve workload.
}
~~~

In real applications, **`CqlSession` is typically created once** in infrastructure and reused. Never open a new session per HTTP request: connection establishment, topology discovery, and pool management are far heavier. The driver manages I/O/connections, meaning a session does not belong to a single request thread.

For real services:

- Configure contact points/local datacenter matching topology; use TLS, authentication, and secrets securely.
- Define execution profiles, consistency, timeouts, page sizes, load balancing, and metrics for the workload.
- Never close `CqlSession` while stages are still active; shutdown should **stop accepting new work, drain allowed tasks with a deadline, then close the session**.
- Use async initialization methods if non-blocking startup is required; synchronous startup initialization is acceptable where appropriate.

### 5.2. Prepare Queries Once and Reuse

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class OrderEventQueries {
    final PreparedStatement byOrder;

    OrderEventQueries(CqlSession session) {
        this.byOrder = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }
}
~~~

`PreparedStatement` can be reused repeatedly to create `BoundStatement` instances. Never build CQL by concatenating user-supplied tenant, orderId, or pageSize: use bind parameters and validation. Calling prepare inside **every request** also adds overhead and can contribute to throttling/queueing.

In Driver 4.x, statements are immutable: setters like `setPageSize` or `setConsistencyLevel` return **a new statement**; always capture the return value.

## 6. Async Reads with executeAsync and thenApply

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

record OrderEvent(
    Instant at, UUID eventId, String type, long sourceVersion
) {}

final class AsyncOrderEventReader {
    private final CqlSession session;
    private final PreparedStatement select;

    AsyncOrderEventReader(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }

    CompletionStage<List<OrderEvent>> latest(
        String tenantId, String orderId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement statement = select.bind(
            tenantId, orderId, limit
        ).setPageSize(100).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        );

        return session.executeAsync(statement).thenApply(page -> {
            List<OrderEvent> events = new ArrayList<>();
            for (Row row : page.currentPage()) {
                events.add(new OrderEvent(
                    row.getInstant("event_ts"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getLong("source_version")
                ));
            }
            return List.copyOf(events);
        });
    }
}
~~~

**Because `LIMIT ≤ 100` and page-size hint is 100**, this example is designed so small results typically arrive in one page; however, page size is a **hint**, not an absolute guarantee, so an API needing all rows must inspect `hasMorePages()` or explicitly contract to return one page only.

**`LOCAL_QUORUM` here is only an illustrative config**, not a recommendation for every deployment. Choose consistency based on replication factor, datacenter, and read requirements; never copy numbers or CL without understanding the environment.

### 6.1. Do Not Leak AsyncResultSet All the Way to Controllers Unnecessarily

Adapters should return DTOs/domain views (`OrderEvent`) or typed results. `Row`, `AsyncResultSet`, and `BoundStatement` belong to persistence and should not leak into business logic. This centralizes null/schema error handling and shields controllers from Cassandra Driver coupling.

### 6.2. Missing Version Must Not Silently Become 0

`row.getLong("source_version")` assumes the column exists, matches the type, and is non-null. Migrated records might lack values. When version carries business meaning (ordering events), the mapper must check `row.isNull("source_version")` first and raise an explicit storage/compatibility error rather than treating version 0 as valid.

## 7. Composing Operations with CompletionStage

### 7.1. thenApply: Transforming Data After One I/O

~~~java
CompletionStage<Integer> eventCount =
    reader.latest("T-01", "O-1024", 20)
        .thenApply(List::size);
~~~

`thenApply` runs a function after the prior stage finishes. It **does not issue a new Cassandra request** in this example. For small, fast mappings, this is concise and clean.

### 7.2. thenCompose: Second I/O Step Depending on the First

~~~java
CompletionStage<String> result =
    reader.latest("T-01", "O-1024", 1)
        .thenCompose(events -> {
            if (events.isEmpty()) {
                return java.util.concurrent.CompletableFuture
                    .completedFuture("EMPTY");
            }
            return auditLookup.fetchStatusAsync(
                events.get(0).eventId()
            );
        });
~~~

`auditLookup` is an **illustrative dependency** with an async API `fetchStatusAsync(UUID)` to be defined; the snippet only demonstrates the pattern. `thenCompose` flattens `CompletionStage<CompletionStage<T>>` when the next step **depends on the prior result**.

Never call synchronous `session.execute(...)` inside a callback and assume the pipeline stays non-blocking.

### 7.3. thenCombine: Two Independent I/O Calls

~~~java
CompletionStage<List<OrderEvent>> a =
    reader.latest("T-01", "O-1024", 10);
CompletionStage<List<OrderEvent>> b =
    reader.latest("T-01", "O-1025", 10);

CompletionStage<Integer> combined =
    a.thenCombine(b, (left, right) -> left.size() + right.size());
~~~

Both requests are **started beforehand** and then combined. Applying this pattern across a list of thousands of partitions without bounds fires thousands of in-flight requests simultaneously — precisely the failure mode this lesson warns against.

### 7.4. whenComplete/handle/exceptionally Are Not Interchangeable

| Method | Purpose | Caution |
|---|---|---|
| `thenApply` | Transform result on success | Exceptions propagate to the returned stage |
| `thenCompose` | Chain dependent async step | Preserves failure chain |
| `thenCombine` | Combine two independent stages | Both may already have dispatched requests before combining |
| `whenComplete` | Observe success/failure and clean up | Does not automatically recover from errors |
| `handle` | Map both result and error into another value | Avoid turning timeouts into empty results |
| `exceptionally` | Recover from classified errors | Do not catch-all to report fake success |

Callbacks used for logging or metrics can also throw exceptions. **Retain and observe the stage returned** by `whenComplete`/`thenApply` if the callback can fail; avoid fire-and-forget that drops failures.

## 8. Driver I/O Threads: Never Call Blocking APIs in Callbacks

Driver 4.x uses Netty I/O threads to receive responses and complete stages. Per driver documentation, **callbacks typically run on the thread completing the stage**, which can be a driver I/O thread. Therefore:

~~~java
// ANTI-PATTERN — never use in production.
session.executeAsync(bound).thenApply(page -> {
    // The driver may detect and reject this sync call
    // because it risks deadlocking the I/O thread.
    return session.execute(otherStatement);
});
~~~

Other things never to run directly inside an I/O callback:

- `Thread.sleep` or waiting on `CountDownLatch.await()`.
- `CompletableFuture.join()/get()` on another stage.
- Blocking JDBC, blocking HTTP clients, or heavy filesystem I/O.
- Massive JSON serialization, image processing, heavy cryptography, or large batch compression.
- Long CPU loops, contended mutex synchronization, or excessive synchronous logging.

If every driver response handler takes tens of milliseconds of CPU, other responses must **queue up behind the I/O thread** even when Cassandra replied fast. Async I/O does not fix that bottleneck.

### 8.1. Offload Heavy CPU Work to a Separate Executor

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

// computeExecutor is a shared bounded Executor with a clear lifecycle.
CompletionStage<EnrichedEvents> result =
    session.executeAsync(bound).thenApplyAsync(
        page -> expensiveMapping(page),
        computeExecutor
    );
~~~

`EnrichedEvents` and `expensiveMapping` are **illustrative types/functions**. The idea is that `thenApplyAsync(..., computeExecutor)` shifts heavy CPU work onto a **bounded application executor**. Never create `new Thread` or an unbounded `newCachedThreadPool` per request. If the executor queue grows rapidly, that is another overload signal requiring backpressure.

Do not blindly use `thenApplyAsync` for trivial mappings of a few primitives because context switching has overhead too. Decide based on measurements, CPU weight, and callback limits.

## 9. Asynchronous Pagination with AsyncResultSet

A key difference between sync and async APIs: synchronous `ResultSet` iterators can automatically fetch subsequent pages during iteration; **`AsyncResultSet.currentPage()` returns only the current page's rows**, and **`fetchNextPage()`** returns a `CompletionStage<AsyncResultSet>` for the next page.

~~~mermaid
flowchart TD
    A["executeAsync(bound)"] --> P["AsyncResultSet: currentPage"]
    P --> M["Map rows in current page"]
    M --> Q{"hasMorePages and budget left?"}
    Q -- "No" --> R["Return result / cursor"]
    Q -- "Yes" --> N["fetchNextPage()"]
    N --> P
~~~

### 9.1. A Pipeline Fetching at Most N Pages

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class LimitedAsyncPaging {
    private final CqlSession session;

    LimitedAsyncPaging(CqlSession session) {
        this.session = session;
    }

    CompletionStage<List<String>> readEventTypes(
        BoundStatement query, int maxPages
    ) {
        if (maxPages < 1 || maxPages > 10) {
            throw new IllegalArgumentException("maxPages must be 1..10");
        }
        return session.executeAsync(query)
            .thenCompose(first -> collect(
                first, 1, maxPages, new ArrayList<>()
            ));
    }

    private CompletionStage<List<String>> collect(
        AsyncResultSet page,
        int pagesRead,
        int maxPages,
        List<String> accumulator
    ) {
        for (Row row : page.currentPage()) {
            accumulator.add(row.getString("event_type"));
        }

        if (pagesRead >= maxPages || !page.hasMorePages()) {
            return CompletableFuture.completedFuture(
                List.copyOf(accumulator)
            );
        }

        return page.fetchNextPage().thenCompose(
            next -> collect(
                next, pagesRead + 1, maxPages, accumulator
            )
        );
    }
}
~~~

This example only demonstrates **chaining page stages without blocking threads**. It does not yet cap total rows/bytes per page or emit a continuation token after the last page read. For user-facing APIs, bound **page size, max pages, max rows, payload bytes, and deadline** together per query shape.

Note that the `List` accumulator is mutated strictly sequentially along the stage chain of one invocation and never shared across concurrent requests. If each callback handles large pages or heavy processing, offload work to a bounded executor or use backpressure-aware streaming.

### 9.2. Why Does Every fetchNextPage Also Consume Concurrency?

Calling `fetchNextPage()` creates a new request to pull more data from Cassandra. If the application concurrently reads 2,000 result sets and each fetches subsequent pages, **many page fetches can be in-flight** beyond the initial queries. The driver throttler counts page fetches too; a semaphore wrapping **only the initial `executeAsync`** fails to bound follow-up page fetches.

Two strategies:

1. **Driver request throttler** to control session-wide requests, including page fetches per driver semantics.
2. **Application-level budget** for the entire logical operation (holding one permit until the API finishes all required pages), combined with page-size/page-count bounds.

If choosing to hold a permit for the whole logical query, do not release it after the first page as if the API were done; completion must align with the full workflow the permit protects.

### 9.3. Paging State Is an Opaque Cursor

`AsyncResultSet` and driver execution info support extracting paging state per contract. For client APIs with a "Next" button:

- Store/represent **paging state opaquely** without modifying bytes.
- Bind the token to CQL, parameters, tenant, user authorization, page size, and schema/query version.
- Bound token lifetime; handle invalid tokens or schema changes.
- Never allow tenant A's cursor to query tenant B's data.
- Paging does not provide an **immutable snapshot** when data is written/deleted while the client browses pages.

Never reuse a paging token from `WHERE tenant_id=? AND order_id=?` for another query shape. Cassandra does not support cheap `OFFSET 100000` pagination over distributed data; bounding fan-out is an architectural decision.

## 10. Why Must Applications Bound In-Flight Requests?

Suppose a Cassandra cluster handles 200 parallel requests cleanly from one service instance. If the application fires 20,000 stages at once, they do not vanish just because HTTP threads were freed:

- Each request holds metadata, callbacks, bound values, and future state in the JVM.
- The driver must queue and hunt for stream IDs and available connections.
- Cassandra coordinators/replicas must execute massive concurrent reads/writes.
- As latency rises, requests linger longer, inflating heap and timeouts.
- Queue timeouts can expire before Cassandra ever receives the command.

**Bounding in-flight requests protects both client and Cassandra**, rather than being a trick to hide latency. When exceeded, apply **backpressure or fail fast** instead of building unbounded queues.

### 10.1. Separating Limits by Layer

| Layer | Limits to Enforce | When Exceeded |
|---|---|---|
| HTTP/API | Concurrent requests, body/page limits, tenant quotas | 429/503 or bounded delay |
| Application use case | Concurrent logical Cassandra workflows | Reject/fail fast or bounded queue |
| Driver session throttler | Concurrent driver requests, queue size | Queueing or throttling exception |
| Driver connection pool | Connections and stream IDs/requests per connection | Busy connection / node error |
| Cassandra cluster | CPU, memory, disk, compaction, coordinator capacity | Overload/timeouts/tail latency |
| Projection consumer | In-flight events, max retries, pending backlog | Lag/waiting/rebalance/DLQ |

Layered limits are normal, provided the numbers are **coordinated**. If the application admits 10,000 requests while the driver throttler has a 10,000-entry queue, failures turn into huge latency spikes before HTTP deadlines expire.

## 11. Initial Sizing with Little's Law and Real Load

Useful formula:

\[
L = \lambda W
\]

Where:

- `L`: average amount of work inside the measured system.
- `λ`: steady-state arrival/completion rate (operations/s).
- `W`: average time in system (s), **including wait time** if the measurement boundary includes queues.

**Hypothetical** examples:

| Throughput | Observed Mean Latency | Estimated Avg In-Flight |
|---|---:|---:|
| 1,000 ops/s | 10 ms | 10 |
| 1,000 ops/s | 50 ms | 50 |
| 1,000 ops/s | 200 ms | 200 |
| 2,000 ops/s | 200 ms | 400 |

**Do not treat `L` as a fixed max concurrency immediately.** Bursts, p99 tails, page counts, retries, speculative executions, tenant skew, and hot partitions can drive actual in-flight counts far higher than the mean.

### 11.1. Steps to Pick Initial Thresholds

1. Define SLOs for **end-to-end** latency, not just server execution time of one CQL call.
2. Measure sustained throughput, mean/p95/p99, and current in-flight counts.
3. Run step-up load tests with representative tenant/partition/key distributions.
4. Locate the knee where raising concurrency **stops increasing useful throughput** while p99/timeouts climb.
5. Set max concurrent requests below that saturation zone with headroom, scaled by instance count.
6. Choose a **small bounded queue size** aligned with deadlines; oversized queues cause calls to time out before reaching Cassandra.
7. Re-measure after changing queries, page size, driver pooling, or cluster topology.

**Example:** if 10 Java instances each permit 300 driver requests, the deployment can emit thousands of concurrent requests — before counting other clients sharing the cluster. Never tune one instance in isolation while ignoring multi-service totals.

## 12. Semaphore tryAcquire: Bounding Right at the Application Layer

A simple, clear choice is to **fail fast** when permits run out. Never call `Semaphore.acquire()` on an event loop/driver callback, as it **blocks the thread**.

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

final class AsyncAdmissionGate {
    private final Semaphore permits;

    AsyncAdmissionGate(int maxConcurrent) {
        if (maxConcurrent < 1) {
            throw new IllegalArgumentException("maxConcurrent must be > 0");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    <T> CompletionStage<T> admit(
        Supplier<? extends CompletionStage<T>> operation
    ) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Cassandra busy")
            );
        }

        try {
            CompletionStage<T> stage =
                Objects.requireNonNull(operation.get());
            return stage.whenComplete(
                (result, failure) -> permits.release()
            );
        } catch (Throwable failure) {
            permits.release();
            return CompletableFuture.failedFuture(failure);
        }
    }

    int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

### 12.1. Using the Gate

~~~java
AsyncAdmissionGate gate = new AsyncAdmissionGate(80);

CompletionStage<List<OrderEvent>> result = gate.admit(
    () -> reader.latest("T-01", "O-1024", 20)
);
~~~

**Key points:**

- `tryAcquire()` does not block; when permits are exhausted, the stage immediately fails with **`RejectedExecutionException`**.
- The permit is held from operation start until **that operation's stage completes**, whether via success or exception.
- If the supplier throws synchronously before returning a stage, `catch` releases the permit.
- This example protects only **one Java instance** and operations routed through the gate; direct driver calls elsewhere can still bypass it.
- One permit covers **one logical workflow**. If the supplier fetches up to 10 pages before completing the final stage, the permit covers the whole workflow; if it returns only the first page, later work falls outside its protection.
- `CompletionStage` is not a full I/O cancellation mechanism. **Cancelling a client-facing stage does not guarantee an already-sent server request stops immediately**; test and monitor real lifecycles to avoid leaking work after HTTP disconnects.

This code shows a simple model assuming the operation stage eventually completes. Production needs shutdown/drain lifecycle, permit/in-flight metrics, and fairness/cancellation/latency safeguards.

### 12.2. Why Can Fail-Fast Beat Unbounded Queues?

An API targeting 200 ms p99 with a 500 ms average driver queue will time out even if each command runs fast once dispatched. When queues grow, **failing fast** can be better than making users wait only to expire. Depending on contract:

- **429 Too Many Requests** for client/tenant quotas/limits.
- **503 Service Unavailable** for backend overload with sensible retry guidance.
- **202 Accepted** when a command is **durably persisted to a queue** for later processing; never return 202 merely for holding an in-memory `CompletableFuture`.

Avoid infinite client retries after 429/503; enforce backoff, jitter, deadlines, and retry-storm quotas.

### 12.3. Counting Concurrency with a Semaphore Differs from ThreadPool Size

A single thread can dispatch many async requests without blocking. A 20-thread pool **does not cap** Cassandra concurrency at 20 if each task fires 500 stages. Semaphores/throttlers **count unfinished work**, not Java threads.

## 13. Built-In Request Throttler in Java Driver 4.x

Apache Cassandra Java Driver 4.x supports session-level **request throttling**. The default is typically **`PassThroughRequestThrottler`** (no request throttling), with options for **`ConcurrencyLimitingRequestThrottler`** or a rate-based throttler.

Example `application.conf` / HOCON config for **driver 4.18.x**:

~~~hocon
datastax-java-driver {
  basic.request {
    timeout = 2 seconds
    page-size = 100
  }

  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 300
    max-queue-size = 100
  }
}
~~~

**300 and 100 are hypothetical teaching numbers, not production defaults/recommendations.** Pick values via measurement as in Section 11. Beyond 300 active requests, incoming requests can be **queued**; if the queue is also full, the driver fails them with **`RequestThrottlingException`**. Queues must never grow unboundedly.

### 13.1. Timeout Includes Time Spent Waiting in the Throttler

Time waiting in the throttling queue **counts toward the driver's request timeout**. A request can expire before ever being sent to Cassandra. Hence low server query latency alone cannot explain high API p99.

~~~text
Client starts executeAsync()
  -> wait throttler queue
  -> obtain stream ID / send CQL
  -> wait coordinator/replicas
  -> decode response
  -> complete stage
~~~

When timeouts occur, distinguish via telemetry where available: **queued timeout**, post-send timeout, coordinator error, or mapping callback failure. For writes, losing the response after dispatch leaves an **unknown outcome**; never blindly retry side effects.

### 13.2. Which Operations Does the Throttler Count?

The request throttler counts not only the initial `session.executeAsync` but also:

- Driver-issued prepare / re-prepare statements.
- Next-page fetches.
- Query trace requests.

Thus, a session-wide limit catches classes of requests that an adapter-level semaphore can miss. However, the driver throttler **has no awareness of tenant permissions or business priority**; the application should enforce use-case quotas before hitting the driver.

### 13.3. Rate Limiter vs. Concurrency Limiter

The driver also offers `RateLimitingRequestThrottler`, capping requests **started per second** with a bounded queue.

~~~hocon
datastax-java-driver {
  advanced.throttler {
    class = RateLimitingRequestThrottler
    max-requests-per-second = 1500
    max-queue-size = 200
    drain-interval = 1 millisecond
  }
}
~~~

Do not enable two implementations in the same `class` property expecting them to chain. Pick the suitable driver mechanism or pair a driver concurrency limit with **application/gateway rate/quota limits**. When latency spikes at constant RPS, concurrency climbs rapidly — so capping RPS alone **does not guarantee bounded in-flight counts**.

## 14. Connection Pools, Stream IDs, and BusyConnectionException

Cassandra's native protocol multiplexes multiple in-flight requests per connection via **stream IDs**. Available stream IDs are finite, governed by protocol version, connections/node, pool config, and max requests per connection.

Driver options include:

- `advanced.connection.pool.local.size` and related pool settings.
- `advanced.connection.max-requests-per-connection`.
- Coordinator selection/token-aware routing, connected node count, and replica placement.
- Retries/speculative executions creating extra attempts beyond logical API operations.

**If the driver exhausts stream IDs before the throttler triggers**, requests fail with `BusyConnectionException` (often wrapped inside `AllNodesFailedException` with per-node details), even when you thought concurrency limits were set.

### 14.1. Pool Failure Triage Tree

~~~mermaid
flowchart TD
    A["Async request failed"] --> B{"RequestThrottlingException?"}
    B -- "Yes" --> C["Session over limit or queue full"]
    B -- "No" --> D{"AllNodesFailed / BusyConnection?"}
    D -- "Yes" --> E["Check pool.available-streams, retries, node health"]
    D -- "No" --> F{"Timeout / unavailable / codec / app callback?"}
    F -- "Yes" --> G["Classify by root cause and outcome"]
    C --> H["Bound admission, tune with measurements"]
    E --> H
    G --> H
~~~

**Do not immediately crank max connections or max requests up to huge values.** Expanding client in-flight capacity may simply shift the bottleneck onto Cassandra coordinators. Also evaluate cluster size, partition hotspots, CPU, compaction, and network resources.

### 14.2. Driver Metrics to Monitor

Actual names documented by the driver include **`throttling.delay`**, **`throttling.queue-size`**, **`throttling.errors`**, and **`pool.available-streams`**. Enable metrics using the API of your driver version and chosen exporter.

A deployment where queue size regularly approaches max while `pool.available-streams` remains plentiful may have an overly tight throttler or workload exceeding budget. Conversely, `available-streams` nearing 0 while the throttling queue stays empty points to misaligned pooling/limits or hidden attempts from retries/speculative execution.

## 15. Bounded Fan-Out: Querying Multiple Partitions Without Firing Everything at Once

Suppose a UI needs to merge timelines across 300 orders. Writing:

~~~java
// ANTI-PATTERN: list can hold thousands of order IDs.
List<CompletionStage<List<OrderEvent>>> stages =
    orderIds.stream()
        .map(id -> reader.latest(tenantId, id, 20))
        .toList();
~~~

Each `map` **launches a query**. Even if you call `allOf` afterward, awaiting **does not bound** how many requests were already sent. This is unbounded fan-out.

### 15.1. Running in Bounded Batches, Chaining Waves

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class BoundedTimelineFanout {
    private final AsyncOrderEventReader reader;

    BoundedTimelineFanout(AsyncOrderEventReader reader) {
        this.reader = reader;
    }

    CompletionStage<Void> processInWaves(
        String tenantId,
        List<String> orderIds,
        int from
    ) {
        if (from >= orderIds.size()) {
            return CompletableFuture.completedFuture(null);
        }

        int until = Math.min(from + 8, orderIds.size());
        CompletableFuture<?>[] wave = new CompletableFuture<?>[
            until - from
        ];

        for (int i = from; i < until; i++) {
            wave[i - from] = reader
                .latest(tenantId, orderIds.get(i), 20)
                .toCompletableFuture();
        }

        return CompletableFuture.allOf(wave)
            .thenCompose(ignored -> processInWaves(
                tenantId, orderIds, until
            ));
    }
}
~~~

**Limit:** at most **8 logical queries** are launched per wave from this call; the next wave begins only after the current wave finishes. This illustrates bounded fan-out, **not an optimal algorithm for every workload**:

- If one query in a wave fails, `allOf` completes exceptionally; other already-dispatched queries in the wave **may keep running**.
- A wave waits for its slowest item; a **windowed scheduler** can yield higher throughput at the cost of added complexity and testing.
- Concurrency can still grow if each logical query fetches multiple pages.
- Insufficient if **100 HTTP requests invoke this method concurrently**; a **session/use-case admission gate** is still required to cap the aggregate.
- The sample omits merging results; real systems must define ordering, partial failure semantics, deadlines, and memory bounds.

### 15.2. One Partition Beats 100 Partitions

If a frequent query needs "20 latest events across all orders of customer C-71", do not default to sending 100 per-order requests and merging. Creating a **Cassandra read table keyed by `(tenant_id,customer_id,bucket)`** clustered by time may fit better. Bounded fan-out is a safeguard when multi-partition reads are unavoidable, **not a substitute for query-driven data modeling**.

## 16. CQL Batches Are Not an Arbitrary Request-Reduction Tool

In Cassandra, `BEGIN BATCH ... APPLY BATCH` has different semantics and costs from "grouping requests to go faster". A **multi-partition logged batch** adds coordinator overhead and does not automatically make bulk imports achieve maximum throughput. Nor are unlogged batches cross-partition safe or free.

**Distinguish:**

- **Bounded parallel prepared writes:** multiple independent requests with concurrency limits can achieve strong throughput when partitions distribute evenly.
- **CQL batch:** suitable for specific business/partition patterns with clear rules, never chosen solely to "reduce round trips".
- **Client-side chunking:** grouping tasks into bounded waves where each statement remains an independent command.
- **Atomic conditional update (LWT):** guards explicit conditions with coordination cost; not automatically equivalent to a batch.

When each request updates a single row by primary key without cross-row constraints, **prepared async writes with bounded in-flight concurrency** are generally easier to control than one giant batch.

## 17. Async Writes, Stable Events, and Idempotency

In systems receiving events via an outbox, Cassandra often stores timelines. Writes can run asynchronously:

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id, event_type, source_version)
VALUES (?, ?, ?, ?, ?, ?);
~~~

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncOrderEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    AsyncOrderEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO order_events_by_order " +
            "(tenant_id,order_id,event_ts,event_id,event_type,source_version) " +
            "VALUES (?,?,?,?,?,?)"
        );
    }

    CompletionStage<Void> append(
        String tenantId, String orderId, Instant eventTime,
        UUID eventId, String eventType, long sourceVersion
    ) {
        BoundStatement bound = insert.bind(
            tenantId, orderId, eventTime, eventId,
            eventType, sourceVersion
        ).setIdempotent(true);

        return session.executeAsync(bound)
            .thenApply(ignored -> null);
    }
}
~~~

`setIdempotent(true)` is a **declaration to the driver about the statement's nature**, influencing retries/speculative execution per policy. It **does not turn an unsafe command into an idempotent one**. Only mark it true when:

- The same event always uses the **exact same full primary key** across retries: tenant, order, eventTime, eventId.
- Payload and critical values **do not change** between initial attempt and replay.
- CQL write timestamp, TTL, and conflict rules have been evaluated in real context.
- Resending causes no independent side effects like charging money, sending email, or generating new UUIDs.
- If competing writers touch the same row with different data, **a plain upsert does not preserve business semantics**.

If each retry generates a new UUID or `Instant.now()`, Cassandra sees **a different full primary key**, potentially creating two timeline rows. For event-driven projections, use the source-generated event ID/timestamp unchanged across all attempts.

### 17.1. Can You Retry Immediately After a Timeout?

A timeout can occur **before the command leaves the client**, during coordinator processing, or **after the server applied it while the ACK was lost**. Callers cannot always tell which stage failed. Classify **`UNKNOWN_OUTCOME`** where needed.

For timeline events designed idempotently over the full key, bounded retries can be acceptable, though conflicts should be reconciled and replay counts monitored. For `counter increment`, LWTs with side effects, or external payments, **never blindly retry**.

### 17.2. Async Does Not Make Consistency Free

A `CompletionStage<Void>` completing successfully for an insert only reflects the **acknowledgment level** of the configured consistency/write policy. It does not prove other projections updated or that every replica immediately returns identical data. Choose write/read CL by replication factor, datacenter, and SLO; never treat `LOCAL_QUORUM` from an example as a universal rule for every cluster.

## 18. Async LWT: Distinguishing Condition-Not-Met from Exceptions

To record an event locator only if absent:

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

With LWT, **`[applied]=false`** means the condition was not met; that is not a driver timeout/exception.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncEventReservation {
    private final CqlSession session;
    private final PreparedStatement reserve;

    AsyncEventReservation(CqlSession session) {
        this.session = session;
        this.reserve = session.prepare(
            "INSERT INTO event_locator_by_id " +
            "(tenant_id,event_id,order_id,event_ts) " +
            "VALUES (?,?,?,?) IF NOT EXISTS"
        );
    }

    CompletionStage<Boolean> reserve(
        String tenantId, UUID eventId,
        String orderId, Instant at
    ) {
        return session.executeAsync(
            reserve.bind(tenantId, eventId, orderId, at)
        ).thenApply(page -> page.wasApplied());
    }
}
~~~

**Result contract:** `true` = condition applied; `false` = row already existed or condition unmet. Connection/timeout failures propagate as a **failed stage**, never returning `false`. Table and CQL are illustrative; define the corresponding DDL and measure LWT cost under real workloads. Do not slap `IF NOT EXISTS` onto every insert "just to be safe", as LWT incurs coordination overhead.

### 18.1. LWT Timed Out After Commit

If the first attempt applied successfully yet the response was lost, a retry can return `wasApplied=false` because the row now exists — **which does not mean a different writer won**. Use `eventId`/`commandId` and payload checks to distinguish an idempotent replay from conflicting data.

## 19. Timeouts, Deadlines, and Cancellation

Do not set a timeout at just one layer. There are at least:

| Timeout Type | Scope | Key Consideration |
|---|---|---|
| HTTP request deadline | Client waiting for a response | Can expire before or after Cassandra processes the command |
| Application queue budget | Waiting for admission/tenant quota | Long queues cause timeouts before sending CQL |
| Driver request timeout | Driver execution, including throttler wait and retries per version contract | Does not prove writes never reached the server |
| Cassandra coordinator timeout | Replica responses/quorum/cluster execution | Not equivalent to client cancellation |
| Stream/consumer deadline | Processing one event and ACKing | Needs retries/backoff and idempotency |

Config example:

~~~hocon
datastax-java-driver {
  basic.request.timeout = 2 seconds
}
~~~

Per statement, Driver 4.x also allows explicit timeouts via the statement API. **Never set a 150 ms HTTP deadline alongside a 10-second driver timeout and launch 20,000 unrecoverable tasks**, as those tasks keep consuming resources long after callers gave up.

### 19.1. Cancelling a Future Does Not Mean Database Work Stopped

Some frameworks cancel subscriptions or futures when an HTTP client disconnects. However, **cancelling a `CompletableFuture`/Reactor publisher does not prove Cassandra stopped processing the request**. The request may already have been dispatched or even committed.

Permits and metrics must not report "no longer in-flight" just because the HTTP layer timed out while driver work remains active. In the earlier `AsyncAdmissionGate`, the permit is released when **the operation's original stage finishes**; if an application adds a timeout wrapper that completes early, distinguish "caller finished" from "driver request finished" to avoid releasing permits prematurely.

### 19.2. Do Not Retry Immediately Without Bounds

~~~text
Client timeout → immediate retry → timeout
                       ↘ more retries → queues grow
                                           ↘ p99 rises
                                               ↘ even more timeouts
~~~

Every retry needs:

- Genuine **idempotent semantics**.
- A **retry budget** per request and service-wide.
- Respect for remaining deadline; never retry when time is already exhausted.
- Backoff/jitter where policy permits.
- No silently downgrading consistency level "just to make it succeed" when business rules require stronger acks.
- Observability of attempts, candidate coordinators, and queue depth.

## 20. Speculative Execution: Cuts Tail Latency Yet Can Multiply Load

Cassandra Java Driver supports configurable speculative execution. The idea: when a read is slow, the driver sends an **extra attempt** to another node to trim tail latency. Every attempt still consumes stream IDs, bandwidth, and coordinator/replica work.

**Do not blindly enable speculative execution for all writes**:

- Set `isIdempotent` true if and only if the command is genuinely replay-safe.
- Measure before/after p99, throughput, retries, available streams, and attempt counts.
- When a cluster is already overloaded, speculative execution can **pour fuel on the fire**.
- On hot partitions, extra attempts still contend on the same replica set; it never cures a bad partition key.
- One logical request can generate **multiple network attempts**, so throttler/connection-pool sizing needs headroom.

**Foundation:** reduce query cost and bound concurrency first, then evaluate speculative execution as a controlled tail-latency tactic.

## 21. Classifying Errors and Propagating Failures Through CompletionStage

Async APIs yield **a future result or a future failure**. Exceptions can be thrown synchronously while constructing a statement or arrive inside a failed stage.

| Result / Signal | Interpretation | Handling |
|---|---|---|
| `AsyncResultSet` with 0 rows | Valid query, zero matching rows per read policy | May be EMPTY/NOT_FOUND; consider projection lag |
| `RequestThrottlingException` | Driver over threshold / queue full | OVERLOADED, bounded retry or return 429/503 |
| `AllNodesFailedException`, inner `BusyConnectionException` | Lacking eligible nodes/stream capacity | Check pool, node health, config |
| `QueryTimeoutException` or equivalent timeout | No result within deadline | For writes, may be `UNKNOWN_OUTCOME` |
| `UnavailableException` or consistency error | Replica/CL requirements unmet | `STORE_UNAVAILABLE`/consistency failure |
| `CodecException`/decode failure | CQL type or codec mismatch | `INVALID_STORED_DATA`/`INTEGRATION_ERROR` |
| LWT `wasApplied() == false` | CQL condition not applied | `CONDITION_NOT_MET`, not an exception |
| `CompletionException` | Wrapper from stage composition/`join` | Unwrap root cause before classifying |
| `RejectedExecutionException` from app gate | No permits left at use case | OVERLOADED before reaching driver |

**Exact exception classes may vary by driver version/path.** Never write a blanket `catch(Exception) -> null`; map to typed domain outcomes with redacted logs and correlation IDs.

### 21.1. Controlled Classification of CompletionException

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException ||
            current instanceof ExecutionException) &&
           current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

This is a **utility method to place inside a class**. Never expose raw error messages to HTTP clients because driver exceptions may reveal IPs/hosts, queries, bindings, or sensitive data. Return typed error codes to clients and retain diagnostic details in controlled logs.

### 21.2. Async Failures Must Not "Vanish"

~~~java
// ANTI-PATTERN: stage discarded and errors unhandled.
session.executeAsync(bound).thenAccept(page -> {
    publishToMonitoring(page);
});
~~~

`publishToMonitoring` is illustrative; if the prior stage fails, the callback never runs, and if the callback itself throws, **the returned stage** completes exceptionally with nobody watching.

Return the stage to the caller or attach a final observer:

~~~java
return session.executeAsync(bound)
    .thenApply(page -> mapSmallPage(page))
    .whenComplete((value, error) -> {
        if (error != null) {
            recordFailure(rootCause(error));
        }
    });
~~~

`mapSmallPage` and `recordFailure` are adapter methods requiring real implementations. Observation handlers should be fast and never block I/O threads. When fire-and-forget tasks are accepted, maintain **ownership and a registry/counter/shutdown drain** rather than abandoning errors.

## 22. Integrating with Reactor/WebFlux with Caller-Side Backpressure

With Reactor, convert `CompletionStage` to `Mono` **lazily**:

~~~java
import reactor.core.publisher.Mono;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

Mono<AsyncResultSet> pageMono = Mono.defer(
    () -> Mono.fromCompletionStage(
        session.executeAsync(bound)
    )
);
~~~

`Mono.defer` defers `executeAsync` until subscription time. Creating the stage **before** `Mono` on every request and wrapping it in `Mono.just(stage)` fires Cassandra I/O even before any subscriber attaches.

### 22.1. flatMap(..., concurrency) to Bound Fan-Out

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = Flux.fromIterable(orderIds)
    .flatMap(
        id -> Mono.defer(() ->
            Mono.fromCompletionStage(
                reader.latest(tenantId, id, 20)
            )
        ).flatMapMany(Flux::fromIterable),
        8 // Roughly at most 8 active inner publishers concurrently
    );
~~~

`flatMap` with a concurrency argument caps active inner publishers within **this single Flux stream**, yet:

- If 100 HTTP requests run the Flux simultaneously, aggregate in-flight can still grow large.
- A single inner publisher can still trigger multiple Cassandra requests/pages.
- `flatMap` can **reorder results relative to input ID order**. If deterministic order is needed, consider `concatMap`, `flatMapSequential`, or measured sort/merge.
- When a subscriber cancels, the underlying Cassandra operation does not necessarily halt instantly.
- Never call `block()` on a WebFlux event loop.

### 22.2. Reactive Streams Differ from CompletionStage on Demand

`CompletionStage<T>` represents one future value and **has no `request(n)` protocol** to backpressure multiple items. `Flux<T>`/Reactive Streams offer demand and operators for concurrency/prefetch bounds, yet **do not turn a database driver into an effortlessly throttled infinite stream**. Calling `fetchNextPage` aggressively inside custom operators can still flood the driver.

Cassandra Java Driver offers reactive support in compatible versions. When adopting it, verify contracts for demand, paging, and execution context; never mix sync iterators into reactive flows.

## 23. Backpressure for Event Consumers and Multiple Datastores

Suppose a consumer reads a MongoDB outbox, writes Cassandra timelines, updates Redis summaries, and updates Neo4j projections. Replaying 1 million events can flood Cassandra with inserts unless the consumer throttles itself.

~~~mermaid
flowchart LR
    Q["Broker / Outbox events"] --> A["Consumer admission / bounded queue"]
    A --> C["Cassandra executeAsync, max in-flight"]
    C --> O["ACK event after confirmed effects"]
    O --> Q
    C --> R["Metrics + retry/unknown outcome"]
    R --> D["Reconciliation/DLQ per policy"]
~~~

**Required design elements:**

1. Stable event ID and full Cassandra primary key across retries.
2. Bound **in-flight writes** both per instance and across the consumer group (via partition assignment/concurrency).
3. ACK source events only after required effects are confirmed per contract; ACKing does not create an atomic cross-store transaction with Cassandra.
4. When Cassandra slows down, **pause/reduce poll/prefetch** so events stay safely in the broker/outbox rather than piling up unboundedly in RAM.
5. When events are redelivered after a consumer crash, handle them via stable keys/idempotency or reconciliation.
6. For poison events (bad schema, missing ID), route to monitored quarantine/DLQ instead of infinite retries.

**Preventing out-of-order overwrites:** if Cassandra is an event timeline, it can retain distinct events by event ID; if another table stores **latest status**, guard it with `aggregateVersion` and the authoritative source. "Last write wins" driven by consumer processing time can let a late v7 event overwrite v8.

## 24. Observing Workloads and Alerting Before Incidents

A useful dashboard combines **application, driver, and cluster metrics**, not just total async stages.

| Suggested Metric | How to Read It |
|---|---|
| `app_cassandra_admitted_inflight` | Active logical workflows holding permits |
| `app_cassandra_admission_rejected_total` | Rate of fail-fast/quota rejections |
| `cassandra_request_p50/p95/p99` | Driver request latency by query shape |
| `http_request_p95/p99` | End-to-end latency, including admission/mapping |
| `throttling.delay` | Wait time in the driver throttler |
| `throttling.queue-size` | Current driver queue length |
| `throttling.errors` | Requests rejected by the throttler |
| `pool.available-streams` | Available stream IDs in node/connection metrics |
| `retry_attempts_total` | Total attempts, split by operation/idempotency |
| `speculative_attempts_total` | Extra load warning from speculative execution |
| `paging_fetch_total` | Unexpected spikes in page fetches |
| `consumer_pending_or_lag` | Backlog growing because Cassandra is slow |
| `cassandra_timeout_total` | Timeouts broken down by read/write/CL |
| `cassandra_hot_partition_signal` | Identify partitions with abnormal latency/load |

`app_...` names are **application-defined suggested metrics**; `throttling.*` and `pool.available-streams` correspond to driver documentation names. Actual exported names depend on Micrometer/Prometheus integration.

### 24.1. Three Common Failure Signatures

**A. Long queue, plenty of pool stream IDs:** throttler/admission is tighter than query throughput or incoming load exceeds budget. Evaluate SLO/cluster capacity; never raise thresholds purely by gut feel.

**B. `pool.available-streams` near 0, throttler queue not growing:** stream IDs/connection capacity hit first, or speculative executions/retries are multiplying attempts. Check whether pooling and concurrency limits align.

**C. High API p99 yet fast driver requests:** bottleneck lies in admission wait, JSON mapping, HTTP threads, another downstream dependency, or cache misses. Do not refactor the Cassandra data model when metrics prove the bottleneck is in the application tier.

### 24.2. Cardinality and Sensitive Data

Never use `orderId`, personal `tenantId`, `eventId`, or JSON payloads as Prometheus labels due to cardinality and privacy. Metric labels should stay bounded, such as `operation`, `result`, `consistency`, and `table_role`; use access-controlled, redacted tracing/logs for individual requests.

## 25. Testing Admission Control and Async Callbacks

### 25.1. Unit Testing Permit Limits Without Real Cassandra

Test gate logic using a test-controlled `CompletableFuture`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AsyncAdmissionGateTest {
    @Test
    void rejectsWhenFullAndReleasesOnSuccess() {
        AsyncAdmissionGate gate = new AsyncAdmissionGate(1);
        CompletableFuture<String> first = new CompletableFuture<>();

        CompletionStage<String> accepted = gate.admit(
            () -> first
        );
        CompletionStage<String> rejected = gate.admit(
            () -> CompletableFuture.completedFuture("second")
        );

        CompletionException error = assertThrows(
            CompletionException.class,
            () -> rejected.toCompletableFuture().join()
        );
        assertInstanceOf(
            RejectedExecutionException.class,
            error.getCause()
        );
        assertEquals(0, gate.availablePermits());

        first.complete("first");
        assertEquals("first", accepted.toCompletableFuture().join());
        assertEquals(1, gate.availablePermits());

        String third = gate.admit(
            () -> CompletableFuture.completedFuture("third")
        ).toCompletableFuture().join();
        assertEquals("third", third);
    }

    @Test
    void releasesOnFailure() {
        AsyncAdmissionGate gate = new AsyncAdmissionGate(1);

        CompletionStage<String> failed = gate.admit(
            () -> CompletableFuture.failedFuture(
                new IllegalStateException("driver failed")
            )
        );

        assertThrows(
            CompletionException.class,
            () -> failed.toCompletableFuture().join()
        );
        assertEquals(1, gate.availablePermits());
    }
}
~~~

This is a JUnit 5 **test skeleton**, not executed during content authoring. `join()` inside a **test thread** is a verification tool, **not an endorsement of calling `join()` inside a driver I/O callback**.

Additional test cases:

- Supplier throws synchronously **before** returning a stage: permit must be released.
- Supplier returns a stage failing after a delay: do not release permit before stage completion.
- Many threads calling `admit` concurrently: active count never exceeds max.
- Caller timeout/cancel wrapper triggers early: permit is not released early while the underlying operation still runs.
- Callback executor rejects or shuts down: failure is observed and resources are not leaked indefinitely.

### 25.2. Unit Tests Do Not Verify the Driver Throttler

Mocking `CqlSession` does not prove the driver honors `advanced.throttler`, pool stream IDs, or paging behavior. Run **integration tests** against a compatible Cassandra test instance/cluster with real throttler config. Testing `RequestThrottlingException` may require holding many outstanding stages via a controlled workload; never run stress tests against production.

## 26. Integration and Load Testing Matrix

| Scenario | Measurement / Expectation |
|---|---|
| Single `executeAsync` query | Does not block calling thread; returns expected rows |
| Two dependent ops via `thenCompose` | Second starts only with result of the first |
| Two independent ops via `thenCombine` | Both run and errors propagate accurately |
| Sync `session.execute()` inside callback | Eliminated from code; test proves driver error/risk if needed |
| CPU-heavy callback | Offloaded to bounded executor; driver I/O threads stay responsive |
| Multi-page result | Reads only `currentPage` before `fetchNextPage` |
| Max pages = 3 | Does not fetch fourth page |
| HTTP client cancellation | Does not assume Cassandra write was rolled back |
| 80 permits, 1,000 concurrent callers | Only 80 logical operations admitted concurrently by gate |
| Supplier throws synchronously | Permit released |
| Stage fails/times out asynchronously | Permit released exactly when stage terminates |
| Driver max concurrency + bounded queue | Queue delay observed, rejections when full |
| Pool stream IDs exhausted | `available-streams` and per-node root cause observed |
| Repeated LWT `IF NOT EXISTS` | `wasApplied=false` distinguished from exceptions |
| Timeout after committed insert | Stable domain event ID; no duplicate events |
| Wrong `setIdempotent(true)` on side effect | Test ensures non-idempotent ops are not falsely marked |
| 200-partition fan-out | Throttler/gate caps total; merge handles errors explicitly |
| 2x normal rate | p99, timeouts, queues, and useful throughput do not collapse |
| Cassandra node down/failover | Retries/CL/deadlines follow policy without retry storms |
| MongoDB committed, Cassandra lagging | API distinguishes projection lag from source absence |
| 2 service instances hitting one hot order | Hot partition/replica load measured, not just thread counts |
| App shutdown mid-flight | Drain deadline honored; rejects new work and never fakes success |

### 26.1. Designing a Step-Up Load Test

**Goal:** find the concurrency level keeping p99 and throughput stable, not to crash Cassandra.

A sound plan:

1. **Warm-up:** prepare schema, sufficient partitions, and representative data; never test an empty single partition.
2. **Baseline:** run low load, capture p50/p95/p99, throughput, CPU, pool streams, and queues.
3. **Ramp:** step up request rate preserving production mix of GET/INSERT/LWT/paging.
4. **Compare:** vary `max-concurrent-requests`, `max-queue-size`, and admission thresholds **one variable at a time**.
5. **Controlled failure injection:** add replica latency/coordinator failover in test environments, observing retries and unknown outcomes.
6. **Recovery:** drop load back down; verify queues drain, p99 recovers, and consumer backlogs process without duplicates.
7. **Release criteria:** pick thresholds with headroom while preserving query correctness, consistency, and end-to-end SLOs.

Never compare a single ops/s metric if schemas or payloads changed between runs. For multi-tenant workloads, include both **skewed single-tenant load** and balanced load to expose contention.

### 26.2. Testing Async Data Must Verify Order and Correctness

In Cassandra, an insert with the full primary key is normally an upsert. Replaying the same event ID avoids creating a duplicate row, yet **does not guarantee identical payloads** if multiple writers race on the same key with different data. Verify:

- Event ID/timestamp/version stay invariant across retries.
- Latest state/authoritative source is not overwritten by stale events.
- Consumer replays do not corrupt counters/summaries.
- When deadlines expire, API responses **never assert "not written"** if the request could have been sent.
- Projections reconcile missing or out-of-order events.

## 27. Runbook When Async Throughput Is High Yet p99 Spikes

~~~mermaid
flowchart TD
    A["p99 climbs, throughput appears saturated"] --> B["Measure inflight / queue / errors"]
    B --> C{"High admission rejections?"}
    C -- "Yes" --> D["Check bursts, quotas, hot tenants, SLO"]
    C -- "No" --> E{"High throttling queue/delay?"}
    E -- "Yes" --> F["Check thresholds, request duration, cluster capacity"]
    E -- "No" --> G{"pool.available-streams near 0?"}
    G -- "Yes" --> H["Check pooling, retries, speculative attempts"]
    G -- "No" --> I["Check coordinators, hot partitions, tombstones, callback CPU"]
    D --> J["Throttle producers / bound fan-out"]
    F --> J
    H --> J
    I --> J
    J --> K["Benchmark and monitor p95/p99, errors, backlog"]
~~~

**Incident response order:**

1. Identify when latency spiked and separate **HTTP timeouts**, **driver request timeouts**, and **Cassandra coordinator timeouts**.
2. Measure actual in-flight counts and queues to see which layer is rejecting or queueing.
3. Check whether one query shape or hot tenant/partition is inflating service time.
4. Check whether I/O callbacks are stalled by CPU tasks, logging, or blocking APIs.
5. Check whether retries/speculative executions are inflating network attempts relative to logical requests.
6. Reduce fan-out, pause low-priority backfill jobs, and throttle producers deliberately.
7. Increase concurrency/pool limits only when **the cluster actually has spare capacity** and tests prove benefit.
8. Monitor recovery, backlog drain, and correctness of timed-out events.

**Never purge queues or drop events just to make metrics return to zero.** Durably accepted events must be processed or routed to reconciliation/DLQ per policy. If queues live only in memory and app restarts lose tasks, that is an architectural risk to fix, not an "async feature".

## 28. Practice Exercises

**Context:** A Java Order Service uses MongoDB as the order source of truth, Cassandra for timelines, Redis for status caching, and Neo4j for relationship projections. A backfill job coinciding with peak traffic spikes Cassandra p99. You are tasked with fixing **the Java Cassandra adapter and concurrency policy**, without changing the order owner.

### Exercise A — Properly Converting Sync to Async

Given legacy code:

~~~java
// Running inside an HTTP handler.
ResultSet result = session.execute(
    prepared.bind(tenantId, orderId, 20)
);
~~~

**Task:** rewrite to return `CompletionStage<List<OrderEvent>>` via `executeAsync`; map the first page; explain how to handle multi-page server responses. Explain why calling `join()` directly on an HTTP event loop forfeits async benefits.

### Exercise B — Bounding Concurrent Requests

One application instance receives 600 concurrent requests while Cassandra sustains fewer under current workload. Perform:

1. Add `AsyncAdmissionGate(maxConcurrent=80)` to the adapter.
2. Define behavior when permits are exhausted: fail fast or bounded queue?
3. Configure `ConcurrencyLimitingRequestThrottler` in the driver, choosing initial thresholds and metrics.
4. Explain why the driver queue should not be oversized relative to HTTP deadlines.
5. Explain what happens when the service scales from 1 instance to 10 instances.

### Exercise C — 500-Partition Fan-Out

An API fetches latest events for 500 order IDs using `thenCombine/allOf` after launching all 500 queries at once.

**Task:** write bounded fan-out with concurrency 8, apply a global gate, and choose limit/page size. Define semantics when one request in a wave fails: return partial results or fail the whole call?

### Exercise D — One Million Events to Write

A consumer receives 1 million `OrderPaid` events from an outbox. Each event has `eventId`, `orderId`, `eventTs`, and `sourceVersion`.

**Task:**

- Write an async prepared insert preserving the full primary key.
- Implement bounded in-flight writes and consumer backpressure.
- Contrast retrying an idempotent `INSERT` vs. retrying a counter increment.
- If MongoDB committed while Cassandra is unavailable, where do events live for replay?
- If the consumer crashes **after the Cassandra write, before broker ACK**, how is the redelivered event handled?

### Exercise E — Timeout with Unknown Outcome

An `executeAsync(insert)` times out. The event may already exist; the next attempt uses **the same event ID**.

**Task:** explain the difference between **timeout, LWT `wasApplied=false`, and overload rejection**. Design lookup/reconciliation and error payloads; never assert "not written" solely from a timeout.

### Exercise F — Reactive/WebFlux

Given 100 order IDs, use `Flux.fromIterable(ids).flatMap(...,8)` to call the async reader.

**Task:** explain demand, concurrency, output ordering, cancellation, and why a driver throttler/global gate is still required when hundreds of HTTP clients invoke this concurrently.

### Reference Solutions

- **A:** `executeAsync` returns `CompletionStage<AsyncResultSet>`; process `currentPage`, chain `fetchNextPage` with `thenCompose` when needed; never block I/O callbacks.
- **B:** fail-fast/bounded-queue admission protects the application; driver throttler caps session-wide requests including paging; align thresholds with pool stream IDs and total instance count.
- **C:** bounded waves launch at most 8 queries at a time from one API call, yet a global gate is still needed. Do not assume `allOf` limits requests already dispatched.
- **D:** keep `eventId`/`eventTs` invariant across retries with a full-key prepared statement; the outbox preserves source events, the consumer ACKs only after valid effects, and redeliveries process idempotently.
- **E:** timeout can be an unknown outcome; overload rejection may happen before sending; `wasApplied=false` is a returned CQL conditional result.
- **F:** Reactor `flatMap` concurrency caps inner subscriptions within one pipeline, not aggregate requests across concurrent HTTP subscriptions; cancellation does not prove the database did not write.

## 29. Pre-Production Checklist

1. **Query shape:** does CQL bind full partition keys, clustering ranges, and payload limits?
2. **Session:** is one shared `CqlSession` used with topology-matching connections/TLS/auth/CL?
3. **Prepared:** are queries prepared and reused, typed accurately, with no untrusted values concatenated?
4. **Async:** do all I/O paths use `executeAsync`, with zero blocking/sync queries in callbacks?
5. **Callbacks:** is heavy transformation offloaded to a bounded executor where needed?
6. **Stage ownership:** are all failures observed, with no orphaned fire-and-forget stages?
7. **Paging:** are `currentPage` and `fetchNextPage` used properly with limit/page/byte/deadline budgets?
8. **Admission:** are logical operations bounded per instance/use case via fail-fast or bounded queues?
9. **Driver throttler:** are `max-concurrent-requests` and `max-queue-size` tuned to workload and version?
10. **Pool:** do throttle limits stay below stream capacity with headroom, avoiding chronic `BusyConnection`?
11. **Multi-instance:** is total deployment concurrency factored in, not just a single JVM?
12. **Fan-out:** are partitions touched per API call and requests per wave bounded?
13. **Retry:** do policies consider idempotency, deadlines, backoff, and speculative execution?
14. **Writes:** are event IDs/times preserved across retries; are unknown outcomes never treated as definite failures?
15. **LWT:** is `wasApplied=false` distinguished from exceptions and used only where conditions truly demand it?
16. **Timeouts:** is it accounted for that throttler queue wait sits inside driver request timeout?
17. **Cancellation:** are permits never released prematurely before underlying operations finish?
18. **Reactive:** is `Mono.defer` lazy, `flatMap` concurrency bounded, and `block()` absent from event loops?
19. **Consistency:** are read/write CL, replication factor, projection lag, and read-your-writes explicitly specified?
20. **Consumers:** are pause/backpressure, ACK semantics, idempotent redelivery, poison events, and reconciliation handled?
21. **Observability:** are p95/p99, in-flight, queues, throttling errors, available streams, and retries/timeouts tracked?
22. **Tests:** do gate unit tests and real-driver integration/load tests cover paging, node failures, and concurrent writers?
23. **Security:** are secrets kept out of CQL/logs, and tenant scopes, pagination tokens, and redaction enforced?
24. **Shutdown:** does shutdown stop new work, drain with a deadline, and close the session once stages complete?

## 30. Key Takeaways

`executeAsync()` frees Java from tying up a thread waiting on Cassandra responses, **not acting as an automatic traffic valve**. A service can handle high RPS with few threads yet still crush a cluster if it dispatches more work than can complete. **Bounded concurrency, admission control, driver throttling, and page/request budgets** are what keep systems stable.

In Cassandra Java Driver 4.x, compose `CompletionStage` with `thenApply/thenCompose`, avoid blocking APIs inside driver I/O callbacks, and use `AsyncResultSet.currentPage()` and `fetchNextPage()` properly. Configure `ConcurrencyLimitingRequestThrottler` with bounded queues, align with pool stream IDs, and account for multiple service instances, retries, speculative attempts, and fan-out.

For writes, **never confuse a timeout with a guaranteed non-commit**. Keep event identities stable, declare idempotency only when true, rely on outbox/reconciliation when Cassandra projects from MongoDB, and throttle consumers to downstream capacity. Good async design is simultaneously **non-blocking, bounded in queues, lossless on error observability, and free of duplicate side effects on retry/failover**.

### Official Technical References for Version Verification

- [Apache Cassandra Java Driver 4.18 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Apache Cassandra Java Driver 4.18 — Request Throttling](https://apache.github.io/cassandra-java-driver/4.18.0/core/throttling/)
- [Apache Cassandra Java Driver 4.18 — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra Java Driver 4.18 — Connection Pooling](https://apache.github.io/cassandra-java-driver/4.18.0/core/pooling/)
- [Apache Cassandra Java Driver 4.18 — Retries](https://apache.github.io/cassandra-java-driver/4.18.0/core/retries/)
- [Apache Cassandra Java Driver 4.18 — Idempotence](https://apache.github.io/cassandra-java-driver/4.18.0/core/idempotence/)
- [Apache Cassandra Java Driver 4.18 — Configuration](https://apache.github.io/cassandra-java-driver/4.18.0/core/configuration/)
