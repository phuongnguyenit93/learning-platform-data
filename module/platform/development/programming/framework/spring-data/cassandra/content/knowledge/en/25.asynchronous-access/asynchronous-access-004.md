# Composing Tasks with thenCompose and thenCombine

## 1. When an API Requires Multiple Cassandra Queries

In **Spring Data Cassandra**, Java applications commonly access Apache Cassandra via repositories, `CassandraTemplate`, CQL statements via `CqlTemplate`, or directly through the **Java Driver**. Alongside synchronous APIs, Java Driver 4.x provides `CqlSession.executeAsync(...)`, returning a `CompletionStage<AsyncResultSet>` so the application can continue processing **once Cassandra produces a result** without blocking the current thread waiting for I/O.

This is useful for endpoints that coordinate multiple data sources:

- Receive `externalRef` from the API, look up `orderId`, and then fetch order details: **the second query depends on the first query's result**.
- Given an `orderId`, concurrently read order details and view counts from two tables: **two independent queries** that can run in parallel.
- Load one page of events, then fetch the next page only if needed: **the next step depends on the previous page's state**.
- Read multiple read models and combine them into an HTTP response DTO while still respecting **partition keys, consistency, and data freshness**.

Three Java methods are frequently confused:

| Method | Input Function | Result Type | When to Use? |
| --- | --- | --- | --- |
| `thenApply(fn)` | `T -> U` | `CompletionStage<U>` | Transform an available **value** without starting a dependent async task |
| `thenCompose(fn)` | `T -> CompletionStage<U>` | `CompletionStage<U>` | **Sequential chaining**: the second task can only be constructed after knowing the first result |
| `thenCombine(other, fn)` | `(T, U) -> V` | `CompletionStage<V>` | **Combine two independent tasks** already started, once both have results |

```mermaid
flowchart TD
    A["Request"] --> B{"Relationship between two queries?"}
    B -->|"Query B needs A's result"| C["thenCompose"]
    B -->|"Keys for both A and B already known"| D["thenCombine"]
    B -->|"Only mapping A's result"| E["thenApply"]
    C --> F["A completes → start B → map"]
    D --> G["A and B run independently → combine results"]
    E --> H["A completes → transform to DTO"]
```

**Goal:** use `thenCompose` and `thenCombine` properly with Cassandra's asynchronous API, avoid `CompletionStage<CompletionStage<T>>`, never block driver I/O threads, bound in-flight requests, distinguish not-found results from errors, and test dependent/multi-table coordination flows.

## 2. Setup: Query-Driven Design of Three Tables

Suppose the application needs to look up orders by ID, resolve an ID from an external reference, and read view count statistics:

```sql
-- Use SimpleStrategy/RF=1 only for a single-node local learning environment.
CREATE KEYSPACE IF NOT EXISTS shop_async
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

-- Lookup details by primary key.
CREATE TABLE IF NOT EXISTS shop_async.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp
);

-- Lookup ID from external reference.
CREATE TABLE IF NOT EXISTS shop_async.order_id_by_external_ref (
    external_ref text PRIMARY KEY,
    order_id uuid
);

-- View count is a counter: separate table, do not mix regular columns outside PK.
CREATE TABLE IF NOT EXISTS shop_async.order_views_by_id (
    order_id uuid PRIMARY KEY,
    view_count counter
);
```

Seed data:

```sql
INSERT INTO shop_async.orders_by_id
    (order_id, customer_id, status, total_amount, created_at)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'PAID',
    199000.00,
    '2026-11-25T08:00:00Z'
);

INSERT INTO shop_async.order_id_by_external_ref
    (external_ref, order_id)
VALUES (
    'PAY-2026-001',
    11111111-1111-4111-8111-111111111111
);

UPDATE shop_async.order_views_by_id
SET view_count = view_count + 5
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

All three tables have **explicit primary-key read paths**:

```sql
SELECT order_id
FROM shop_async.order_id_by_external_ref
WHERE external_ref = ?;

SELECT order_id, customer_id, status, total_amount
FROM shop_async.orders_by_id
WHERE order_id = ?;

SELECT view_count
FROM shop_async.order_views_by_id
WHERE order_id = ?;
```

**Asynchronous execution does not make a bad CQL query efficient.** If you change a query to `SELECT ... WHERE status='PAID'` on a table whose only partition key is `order_id`, the statement still needs a supported access path (a query-specific table or suitable index)—neither `thenCompose` nor `thenCombine` can fix that.

These tables are **independent read models**; a request combining data from multiple tables does not automatically receive a system-wide ACID snapshot. For instance, `total_amount` may be fresher than statistics, or a lookup table may be written while the main table lags behind due to a write failure.

## 3. From `CqlSession.executeAsync` to `CompletionStage`

In Java Driver 4.x:

```java
CompletionStage<AsyncResultSet> stage = session.executeAsync(boundStatement);
```

This call **returns before all I/O finishes**. A callback can read `AsyncResultSet.one()` or iterate `currentPage()` once the stage completes. If more pages exist, `fetchNextPage()` returns **another `CompletionStage<AsyncResultSet>`**.

Core types:

```text
CqlSession
  executeAsync(Statement)
      ↓
CompletionStage<AsyncResultSet>
      ↓ thenApply(...)
CompletionStage<Optional<Order>>
      ↓ thenCompose(...) or thenCombine(...)
CompletionStage<DTO>
```

`CompletionStage<T>` represents **the eventual result** of a task. `CompletableFuture<T>` is a common implementation adding factory/completion/cancellation methods and utilities like `allOf`. When designing persistence adapters, prefer declaring return types as **`CompletionStage<T>`** if callers only need to compose; use `CompletableFuture<T>` when interfacing with APIs requiring the concrete class.

### 3.1. Prepare Statements Once

Do not re-prepare on every request:

```java
// Do not place this inside every HTTP request:
PreparedStatement ps = session.prepare(
    "SELECT status FROM shop_async.orders_by_id WHERE order_id = ?"
);
```

Instead, create prepared statements when the adapter initializes or use a controlled cache, then `bind` values per request. `CqlSession` is a shared Spring-managed resource; never create/close a session per call.

**Note:** `session.prepare(...)` is a **synchronous** operation during bean initialization. The examples below accept that during bootstrap, which does not imply the entire application lifecycle is purely non-blocking. If bootstrap must be async, the Java Driver also offers `prepareAsync(...)`, though startup/readiness coordination is required.

## 4. Complete Asynchronous Adapter with Spring and the Java Driver

The following example uses Java 17+, Spring Boot, and Java Driver 4.x. `CqlSession` is configured by Spring for the `shop_async` keyspace or uses fully qualified table names as in the CQL.

### 4.1. Read-Layer Records

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderDetail(
    UUID orderId,
    UUID customerId,
    String status,
    BigDecimal totalAmount
) {}

public record OrderViewCount(long count) {}

public record OrderOverview(
    OrderDetail order,
    long viewCount
) {}
```

These records are for **returning read data**, not entities to be passed to repository `save`. For tables with nullable fields, design record nullability to match API contracts.

### 4.2. Implementing `AsyncOrderReader`

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public class AsyncOrderReader {

    private final CqlSession session;
    private final PreparedStatement findIdByRefStatement;
    private final PreparedStatement findOrderStatement;
    private final PreparedStatement findViewsStatement;

    public AsyncOrderReader(CqlSession session) {
        this.session = session;

        findIdByRefStatement = session.prepare("""
            SELECT order_id
            FROM shop_async.order_id_by_external_ref
            WHERE external_ref = ?
            """);

        findOrderStatement = session.prepare("""
            SELECT order_id, customer_id, status, total_amount
            FROM shop_async.orders_by_id
            WHERE order_id = ?
            """);

        findViewsStatement = session.prepare("""
            SELECT view_count
            FROM shop_async.order_views_by_id
            WHERE order_id = ?
            """);
    }

    public CompletionStage<Optional<UUID>> findOrderIdByExternalRef(
            String ref) {

        BoundStatement bound = findIdByRefStatement.bind(ref)
            .setIdempotent(true);

        return session.executeAsync(bound).thenApply(result -> {
            Row row = result.one();
            return row == null
                ? Optional.empty()
                : Optional.of(row.getUuid("order_id"));
        });
    }

    public CompletionStage<Optional<OrderDetail>> findOrderById(UUID id) {
        BoundStatement bound = findOrderStatement.bind(id)
            .setIdempotent(true);

        return session.executeAsync(bound).thenApply(result -> {
            Row row = result.one();
            if (row == null) {
                return Optional.empty();
            }
            return Optional.of(new OrderDetail(
                row.getUuid("order_id"),
                row.getUuid("customer_id"),
                row.getString("status"),
                row.getBigDecimal("total_amount")
            ));
        });
    }

    public CompletionStage<Optional<OrderViewCount>> findViewsById(UUID id) {
        BoundStatement bound = findViewsStatement.bind(id)
            .setIdempotent(true);

        return session.executeAsync(bound).thenApply(result -> {
            Row row = result.one();
            if (row == null) {
                return Optional.empty();
            }

            // An unwritten counter may not yet have a live cell;
            // the application's view-count policy treats missing as 0.
            long count = row.isNull("view_count")
                ? 0L
                : row.getLong("view_count");

            return Optional.of(new OrderViewCount(count));
        });
    }
}
```

**Important characteristics:**

1. `executeAsync` is called on the **same shared `CqlSession`**.
2. Each query has a **fixed prepared CQL shape**, and each request binds its own values.
3. `thenApply` only maps a `Row` to an object without issuing another database call.
4. `Row == null` means no row matched that query; this differs from a selected column cell returning `null`.
5. Counters with no live value are displayed as `0` **by this example's application rule**, not by assuming Cassandra stored a 0 cell.
6. Every query targets the **partition key**, never relying on `ALLOW FILTERING`.

If the class relies on a default keyspace instead of fully qualified names, verify that `spring.cassandra.keyspace-name` and `spring.cassandra.local-datacenter` match the real environment. For multi-replica production clusters, configure consistency, timeouts, and execution profiles for the workload.

## 5. `thenApply`: Transform a Value, Do Not Start a Dependent Query

Look again:

```java
return session.executeAsync(bound).thenApply(result -> {
    Row row = result.one();
    return row == null ? Optional.empty()
                       : Optional.of(row.getString("status"));
});
```

The function passed to `thenApply` takes an `AsyncResultSet` and **returns a value** `Optional<String>`.

If you only need a display status:

```java
CompletionStage<String> label = reader.findOrderById(orderId)
    .thenApply(maybeOrder -> maybeOrder
        .map(OrderDetail::status)
        .orElse("Order not found"));
```

`thenApply` suits fast transformations: mapping rows, inspecting `Optional`, constructing small DTOs, formatting a label. It **does not necessarily execute the callback on a new thread pool**. Callbacks without the `Async` suffix may run on the thread that completed the stage, including driver callback threads.

### Anti-Pattern: `thenApply` Returning Another Future

```java
// Compiles cleanly, but creates an awkward nested stage.
CompletionStage<CompletionStage<Optional<OrderDetail>>> nested =
    reader.findOrderIdByExternalRef(ref).thenApply(maybeId ->
        maybeId
            .map(reader::findOrderById)
            .orElseGet(() ->
                java.util.concurrent.CompletableFuture.completedFuture(
                    Optional.empty()
                )
            )
    );
```

The type `CompletionStage<CompletionStage<T>>` means **when the outer task finishes, the final result is still not ready**; callers still have to unwrap the inner task. Whenever a callback produces a new Future/stage that the final result depends on, use `thenCompose`.

## 6. `thenCompose`: Chaining Two Queries When the Second Needs the First's Result

Use case: the user only knows `externalRef`. We must:

1. Query `order_id_by_external_ref` by `external_ref`.
2. Once `orderId` arrives, we have the key needed to read `orders_by_id`.
3. If the reference does not exist, do not issue the second query.

```mermaid
sequenceDiagram
    participant API as Application service
    participant IDX as order_id_by_external_ref
    participant ORDER as orders_by_id
    API->>IDX: SELECT order_id WHERE external_ref=?
    IDX-->>API: orderId
    API->>ORDER: SELECT ... WHERE order_id=?
    ORDER-->>API: OrderDetail
    Note over API: thenCompose chains the two CompletionStages
```

### 6.1. Code Using `thenCompose`

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public CompletionStage<Optional<OrderDetail>> findByExternalRef(String ref) {
    return reader.findOrderIdByExternalRef(ref)
        .thenCompose(maybeId -> maybeId
            .map(reader::findOrderById)
            .orElseGet(() ->
                CompletableFuture.completedFuture(Optional.empty())
            )
        );
}
```

In this code:

- The first stage has type `CompletionStage<Optional<UUID>>`.
- The function passed to `thenCompose` has type **`Optional<UUID> -> CompletionStage<Optional<OrderDetail>>`**.
- When the reference does not exist, `completedFuture(Optional.empty())` returns an **already-completed** stage without hitting Cassandra again.
- When it does exist, `reader.findOrderById(...)` launches the second async task.
- The entire method has type **`CompletionStage<Optional<OrderDetail>>`**, with no nested stages.

**Sequentiality is a data dependency, not a Future limitation:** you cannot start the second query earlier without knowing `orderId`. Never try to force parallel execution with `thenCombine` if the second query depends on the first's output.

### 6.2. Watch Out for Nulls and Exceptional Completion

The function given to `thenCompose` must return a **non-null** `CompletionStage`. If you write:

```java
// Wrong: the not-found branch returns null instead of a CompletionStage.
return reader.findOrderIdByExternalRef(ref)
    .thenCompose(maybeId -> maybeId.isPresent()
        ? reader.findOrderById(maybeId.get())
        : null
    );
```

then the callback throws when hitting the null branch. Use `CompletableFuture.completedFuture(Optional.empty())` or `CompletableFuture.failedFuture(...)` according to semantics:

- **No row found:** normal value `Optional.empty()`.
- **Cassandra error, insufficient replicas, timeout:** complete the stage **exceptionally**; never collapse all failures into “order not found”.

If the first query fails, the `thenCompose` callback **does not run** and the final stage reports the failure. If the second query fails, that failure also propagates to the final stage; the application handles it at the HTTP/service boundary.

### 6.3. `thenCompose` Does Not Create a Transaction

Significant time can elapse between the two queries:

```text
t0: externalRef PAY-001 -> orderId A
t1: application reads orderId A
t2: another service modifies/deletes order A
t3: application runs SELECT orders_by_id(A)
```

The second step may return `Optional.empty()`. `thenCompose` only **coordinates launch timing**; it does not lock both tables, create a consistent snapshot, or hold a transactional connection across two CQL statements.

If the lookup table is an eventually consistent read model, the application service must decide fallback/retry/reconciliation per business rules; do not expect future chaining alone to solve this.

## 7. `thenCombine`: Combining Two Truly Independent Queries

Use case: the API already received `orderId` and wants to return:

- Order details from `orders_by_id`.
- View count from `order_views_by_id`.

Both queries **already have their full primary keys upfront**, so both can be launched before waiting for either result:

```mermaid
flowchart LR
    A["orderId from request"] --> B["findOrderById(orderId)"]
    A --> C["findViewsById(orderId)"]
    B --> D["thenCombine"]
    C --> D
    D --> E["OrderOverview DTO"]
```

### 7.1. `thenCombine` Code

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

public CompletionStage<Optional<OrderOverview>> overview(UUID orderId) {
    CompletionStage<Optional<OrderDetail>> orderStage =
        reader.findOrderById(orderId);

    CompletionStage<Optional<OrderViewCount>> viewsStage =
        reader.findViewsById(orderId);

    return orderStage.thenCombine(viewsStage,
        (maybeOrder, maybeViews) -> maybeOrder.map(order -> {
            long views = maybeViews
                .map(OrderViewCount::count)
                .orElse(0L); // Missing counter row -> display 0.

            return new OrderOverview(order, views);
        })
    );
}
```

**Both queries have already started** on the two `reader...` lines above. `thenCombine` is not what creates network concurrency; it **waits for both stages to produce normal results** and merges them with a function.

Details:

- If the order does not exist, the final result is `Optional.empty()` even if view counts exist.
- If the counter row is missing, this example applies the rule **display 0**.
- If either query errors, do not treat it like `Optional.empty()`; the combined stage completes exceptionally.
- **Data timestamps may differ** between the two tables; `OrderOverview` is not an ACID snapshot.
- When no order exists, the metrics query was still sent and may be wasted work. That is the **trade-off of independent execution**; if many IDs do not exist, consider `thenCompose` to read metrics only after confirming the order exists.

### 7.2. `thenCombine` Does Not Depend on Completion Order

The two queries may complete in either order:

```text
Order query:   ────────────────●
View query:    ───────●
Combine:                       ───●
```

The lambda `(maybeOrder, maybeViews) -> ...` always receives its first argument from `orderStage` and its second from `viewsStage`, **regardless of which stage returns first**. The callback runs only once both inputs are ready.

### 7.3. Common Mistake: Creating the Second Stage Inside a Callback

```java
// This is a DEPENDENT query sequence, not two parallel tasks.
return reader.findOrderById(id).thenCompose(maybeOrder ->
    reader.findViewsById(id).thenApply(maybeViews -> {
        // ...
        return maybeOrder;
    })
);
```

This delays the metrics read **until after** the order read finishes, even though `id` was known upfront. When data is independent and both are needed, `thenCombine` can reduce **critical-path latency**. Conversely, if you want to avoid querying metrics for non-existent orders, sequential execution may be better.

## 8. Comparing Timing Diagrams and Cost

Assume `A` takes 20 ms and `B` takes 40 ms, ignoring overhead and contention:

```text
thenCompose (B needs A's result):
  A:  [------ 20 ms ------]
  B:                     [----------- 40 ms -----------]
  total critical path ≈ 60 ms

thenCombine (A and B are independent):
  A:  [------ 20 ms ------]
  B:  [----------- 40 ms -----------]
  total critical path ≈ 40 ms
```

These numbers are theoretical illustrations, **not a Cassandra benchmark**. In real runs, RPC overhead, scheduling, in-flight connections, coordinators, replicas, consistency levels, partition hotspots, and server load all vary.

| Criterion | `thenCompose` | `thenCombine` |
| --- | --- | --- |
| Does Query B need A's data? | **Potentially yes** | **Should not** |
| When does B start? | After A completes and its callback runs | When code creates `stageB`, usually upfront |
| Critical-path latency | Roughly A + B if sequential | Roughly `max(A, B)` if truly parallel |
| Concurrent load on cluster | Potentially lower | Potentially higher |
| Can B be skipped if A has no data? | Easily | B has already started; does not auto-cancel |
| Cross-table snapshot guaranteed? | **No** | **No** |
| Result ordering guaranteed? | B always starts after A | Combined by stage position, not arrival time |

**Lower latency does not mean lower total load.** `thenCombine` can generate two in-flight requests per HTTP request. If a service handles 10,000 req/s, increasing fan-out without limits can saturate the cluster and **worsen p99** despite lower latency in a single-user test.

## 9. Multi-Step Pipelines: `thenCompose` and `thenCombine` Together

A more complex use case: the input is `externalRef`; after resolving `orderId`, fetch order details and metrics in parallel.

```mermaid
flowchart TD
    A["externalRef"] --> B["findOrderIdByExternalRef"]
    B --> C{"orderId found?"}
    C -->|"No"| D["Optional.empty"]
    C -->|"Yes"| E["findOrderById(orderId)"]
    C -->|"Yes"| F["findViewsById(orderId)"]
    E --> G["thenCombine"]
    F --> G
    G --> H["OrderOverview"]
```

Code:

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public CompletionStage<Optional<OrderOverview>> overviewByRef(String ref) {
    return reader.findOrderIdByExternalRef(ref)
        .thenCompose(maybeId -> maybeId
            .map(this::overview)
            .orElseGet(() ->
                CompletableFuture.completedFuture(Optional.empty())
            )
        );
}
```

`this::overview` is the method from section 7, which launches two independent reads and calls `thenCombine`. Thus:

1. `thenCompose` chains **ID lookup → read data by ID**.
2. Once the ID is known, `thenCombine` coordinates **two independent reads**.
3. The output remains a flat `CompletionStage<Optional<OrderOverview>>`.

This is a common composition pattern whenever an API has a **dependency graph** containing both sequential and parallel branches. Design the flow by mapping **which keys are available at which step** before picking CompletableFuture operators.

## 10. Handling Exceptions Without Turning Errors into “Not Found”

Stages have two primary completion states:

- **Normal completion:** contains `Optional<OrderDetail>`, present or empty.
- **Exceptional completion:** e.g., Cassandra timeout, `Unavailable`, mapping/driver error, or a Java callback throwing an exception.

If `thenCompose` receives a failed stage, the callback creating the next query does not run. If one branch of `thenCombine` fails, the combined stage cannot produce a normal DTO from two values either; the other branch **is not automatically cancelled** and may continue running.

### 10.1. `whenComplete` to Observe, Not Silently Recover

```java
CompletionStage<Optional<OrderOverview>> stage = overview(orderId);

return stage.whenComplete((value, error) -> {
    if (error != null) {
        // Record compact metrics/logs; non-blocking; never expose sensitive data.
        metrics.recordFailure("order-overview");
    } else {
        metrics.recordSuccess("order-overview");
    }
});
```

Here `metrics` is an observability dependency injected into the service. `whenComplete` fits **brief, safe** observation side effects. If the callback throws a new exception, it can cause the dependent stage to finish differently than expected; avoid complex logic or blocking I/O here.

### 10.2. `handle`/`exceptionally` Require Clear Policies

Suppose a dashboard tolerates **unavailable view counts**, but never missing order data. You can handle the metrics branch separately:

```java
public record ViewDisplay(boolean available, Long count) {
    static ViewDisplay unavailable() {
        return new ViewDisplay(false, null);
    }
}

CompletionStage<ViewDisplay> viewsForDashboard =
    reader.findViewsById(orderId)
        .handle((maybeViews, error) -> {
            if (error != null) {
                // Increment degraded-read metric; never treat error as count=0.
                return ViewDisplay.unavailable();
            }
            long count = maybeViews
                .map(OrderViewCount::count)
                .orElse(0L);
            return new ViewDisplay(true, count);
        });
```

Now the UI can display “view count temporarily unavailable” instead of a **false 0**. However:

- Apply such fallbacks only to **non-essential** fields per product contract.
- For payments, order status, access control, or inventory, never mask Cassandra errors with arbitrary defaults.
- Emit alert metrics and build recovery mechanisms; degraded responses do not replace cluster operations.
- `handle` executes on both success and failure, so classification logic must be exact.

### 10.3. Never Call `.join()` or `.get()` Inside Callbacks

Anti-pattern:

```java
return reader.findOrderById(id).thenApply(maybeOrder -> {
    // Never block the stage-completion thread waiting on another request.
    var views = reader.findViewsById(id)
        .toCompletableFuture()
        .join();
    return maybeOrder;
});
```

This callback may run on the driver thread completing the request. `.join()` blocks that thread until the metrics request finishes, causing bottlenecks or deadlocks under certain callback/executor configurations. Use **`thenCompose` or `thenCombine`** to express dependencies instead of locking threads.

## 11. Callback Execution Threads: Never Block Driver I/O

Methods `thenApply`, `thenCompose`, and `thenCombine` **lack the `Async` suffix**. Callback functions may execute on the thread that completed the stage or the thread completing the future directly; never assume they automatically spawn a Spring worker thread.

Accordingly:

- **Suitable for lightweight callbacks:** reading a `Row`, creating a small DTO, checking `Optional`, simple arithmetic.
- **Unsuitable:** synchronous HTTP calls, `Thread.sleep`, reading large files, serializing huge payloads, heavy CPU work, calling `future.join()` waiting on Cassandra.
- For genuinely heavy CPU tasks, use `thenApplyAsync(..., executor)` or `thenCombineAsync(..., executor)` with an **application-managed executor having bounded queues**.

Example offloading heavy computation to a dedicated executor:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public CompletionStage<Report> analyzeAsync(
        CompletionStage<RawData> dataStage,
        Executor analysisExecutor) {

    return dataStage.thenApplyAsync(
        data -> expensiveCpuTransformation(data),
        analysisExecutor
    );
}
```

`RawData`, `Report`, and `expensiveCpuTransformation` are illustrative types/functions; this **avoids blocking I/O** on driver callback threads. Do not default to `ForkJoinPool.commonPool()` for all heavy tasks without capacity planning: the system must regulate concurrency across both Cassandra and worker executors.

A small executor with a bounded queue is usually easier to monitor than spawning a new thread per request. On application shutdown, shut down the executor with the Spring lifecycle and never close the session before required requests complete.

## 12. Bounding Fan-Out and Concurrent Requests

`thenCombine` is handy when combining **two or a few** independent results. However, if an API tries to read 10,000 partitions simultaneously via `allOf`, you can flood connection pools, replicas, and coordinators.

### 12.1. Combining a Small, Bounded List

For an ID list **already checked against an upper bound**, you can launch independent reads:

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public CompletionStage<List<OrderDetail>> readSmallBatch(
        List<UUID> ids, AsyncOrderReader reader) {

    if (ids.size() > 20) {
        throw new IllegalArgumentException("At most 20 orderIds");
    }

    List<CompletableFuture<Optional<OrderDetail>>> futures = ids.stream()
        .map(reader::findOrderById)
        .map(CompletionStage::toCompletableFuture)
        .toList();

    CompletableFuture<?>[] all = futures.toArray(
        CompletableFuture[]::new
    );

    return CompletableFuture.allOf(all).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join) // All have completed normally.
            .flatMap(Optional::stream)
            .toList()
    );
}
```

`join()` **appears only after** `allOf` completes normally, so all futures already hold results and no longer wait on I/O. This is a controlled exception; it is **not** an endorsement of arbitrary `join()` inside callbacks. If one query fails, `allOf` completes exceptionally and the `thenApply` callback does not run.

The limit of 20 is illustrative. Production limits must reflect latency budgets, cluster capacity, tenants, timeouts, and concurrent HTTP requests; **a fan-out of 20 per request multiplied by 1,000 in-flight requests** already generates substantial load.

### 12.2. Large Fan-Out Needs a Concurrency Cap

If you need to scan hundreds of buckets/partitions:

1. Split work into bounded-size groups.
2. Use a semaphore/queue/bulkhead or scheduler with explicit capacity.
3. Keep only a bounded number of Cassandra requests in flight.
4. Collect results per group/cursor with backpressure mechanisms.
5. Stop or error out after a deadline rather than letting backlogs grow unboundedly.
6. For heavy analytics/export jobs, consider a dedicated processing pipeline instead of synchronous fan-out from an HTTP request.

`CompletableFuture.allOf` only **coordinates already-created futures**. It imposes no concurrency cap, imposes no partition limit, and does not guarantee Cassandra holds a consistent snapshot at read time.

## 13. Async Pagination: `fetchNextPage` Pairs with `thenCompose`

`AsyncResultSet` in the Java Driver accesses the current page via `currentPage()`. If more pages remain, `fetchNextPage()` returns `CompletionStage<AsyncResultSet>`. This is a classic **sequential dependency**: only after processing the current page and determining more rows are needed do we fetch the next page.

Example schema:

```sql
CREATE TABLE IF NOT EXISTS shop_async.order_events_by_id (
    order_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((order_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

CQL scoped to a single partition:

```sql
SELECT occurred_at, event_id, event_type
FROM shop_async.order_events_by_id
WHERE order_id = ?
LIMIT ?;
```

### 13.1. Example Loading Up to 100 Events Without Blocking Threads

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public record OrderEvent(
    UUID eventId, Instant occurredAt, String eventType
) {}

private CompletionStage<List<OrderEvent>> collectPages(
        AsyncResultSet page,
        List<OrderEvent> collected,
        int maxRows) {

    for (Row row : page.currentPage()) {
        if (collected.size() >= maxRows) {
            break;
        }
        collected.add(new OrderEvent(
            row.getUuid("event_id"),
            row.getInstant("occurred_at"),
            row.getString("event_type")
        ));
    }

    if (collected.size() >= maxRows || !page.hasMorePages()) {
        return CompletableFuture.completedFuture(
            List.copyOf(collected)
        );
    }

    return page.fetchNextPage().thenCompose(
        nextPage -> collectPages(nextPage, collected, maxRows)
    );
}
```

In the adapter, call:

```java
int maxRows = 100;
var bound = eventsStatement.bind(orderId, maxRows)
    .setPageSize(20)
    .setIdempotent(true);

return session.executeAsync(bound)
    .thenCompose(firstPage ->
        collectPages(firstPage, new ArrayList<>(), maxRows)
    );
```

`eventsStatement` is a `PreparedStatement` prepared once from the query above; `session` and `orderId` exist on the adapter. `collectPages` executes in a **sequential chain** so `collected` is never modified by multiple concurrent callbacks. If implementing concurrent page processing differently, redesign shared memory access.

**Distinctions to keep clear:**

- `LIMIT 100` caps the total CQL rows returned by the query.
- `setPageSize(20)` sets the target page size; **it does not mean the API returns only 20 rows**.
- `hasMorePages()`/`fetchNextPage()` represent the driver's paging state.
- Paging state is not an arbitrary offset; API tokens must be tied to the query, bind parameters, tenant/partition, and query version.

If an endpoint should return only **one page** per HTTP request, do not call `collectPages` until exhaustion; return the current page with a controlled opaque cursor. Loading multiple pages in a single request increases latency and memory even though every operation is async.

## 14. HTTP Boundary: Never Block Servlet Threads Waiting for Cassandra

In a Spring MVC application, a controller can return a `CompletableFuture` so the framework completes the response when ready, rather than calling `join()` on the request thread:

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderOverviewController {

    private final OrderReadService service;

    public OrderOverviewController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/orders/{id}/overview")
    public CompletableFuture<ResponseEntity<OrderOverview>> getOverview(
            @PathVariable UUID id) {

        return service.overview(id)
            .thenApply(maybeOverview ->
                maybeOverview
                    .map(ResponseEntity::ok)
                    .orElseGet(() -> ResponseEntity.notFound().build())
            )
            .toCompletableFuture();
    }
}
```

Here `OrderReadService` provides `CompletionStage<Optional<OrderOverview>> overview(UUID)` as in section 7. A production controller needs `@ExceptionHandler`/`ControllerAdvice` to map **Cassandra errors** to proper HTTP responses, tenant authorization, and rate limiting; the snippet focuses solely on **non-blocking composition in the controller**.

**Do not write:**

```java
// Blocks the HTTP worker thread while Cassandra has not yet responded.
OrderOverview value = service.overview(id)
    .toCompletableFuture()
    .join()
    .orElseThrow();
```

In particular, with Spring WebFlux, consider **`ReactiveCassandraTemplate`/`ReactiveCassandraRepository`** and `Mono`/`Flux` when you need backpressure and reactive pipeline lifecycle/cancellation. Reactor's `flatMap`/`zip` serve analogous composition roles, yet they **are not** `thenCompose`/`thenCombine` and do not share the same threading model. Never mix reactive pipelines with blocking `join()` just to obtain a synchronous Java return type.

## 15. Timeouts, Deadlines, Cancellation, and Retries

### 15.1. Multiple Timeout Levels Exist

| Level | Example | Meaning |
| --- | --- | --- |
| Cassandra/Driver request timeout | Execution profile or statement option | Per-request wait budget at driver/server per config |
| Application deadline | Entire lookup + detail + metrics flow | Total budget for the use case |
| HTTP/gateway timeout | Client or reverse proxy stops waiting | Does not mean the Cassandra request was cancelled/rolled back |
| Retry budget | Cap on additional retry attempts | Prevents amplification when cluster slows |

Two queries chained with `thenCompose` both consume wall-clock time within one request; if each query has a 2-second timeout while the HTTP deadline is 2 seconds, you cannot assume the full pipeline always completes within 2 seconds.

### 15.2. `.orTimeout()` Is Not a Rollback Operation

For an application-managed `CompletableFuture`, Java provides `orTimeout(...)` and `completeOnTimeout(...)` as needed. However, a future timeout is **client-side observation behavior**; it does not prove the underlying Cassandra mutation stopped or was never applied.

For **write commands**, especially counter increments, conditional LWTs, list appends, or other side effects, retrying after a timeout can cause duplicate writes or **unknown outcomes**. When composing multiple queries:

- For idempotent reads only, bounded retries can be configured at an appropriate layer per SLO.
- For **writes**, classify each operation, use a stable request ID/ledger, and reconcile when needed.
- Never treat cancelling a future as a **DELETE, rollback, or confirmed server-side cancellation**.
- If one branch of `thenCombine` fails, the other branch may already have finished or still be running.
- Never retry the **entire** write pipeline when only a later branch fails; earlier steps may easily be duplicated.

### 15.3. Bounded Retries and Backoff

Designate a single **retry owner**—driver, adapter, or service—so layers do not multiply retries unboundedly. For retryable operations, enforce an overall deadline, maximum attempt count, jitter, retry-count telemetry, and distinguish `Timeout`, `Unavailable`, rate limits, and mapping errors.

`setIdempotent(true)` is merely a hint to the driver regarding safe re-execution; it does not automatically create business idempotency. An `INSERT` generating a fresh UUID on every retry or a counter `+1` **does not become safe** simply by running asynchronously.

## 16. Controlling Consistency When Combining Multiple Read Models

Example:

```text
orders_by_id        -> order details
order_views_by_id   -> view count
```

Two queries may use different consistency levels per use case. Using `LOCAL_QUORUM` for one read and `LOCAL_ONE` for another **does not yield an atomic joint snapshot**; they solely control response conditions for each individual query.

If a service performs:

```text
1. Write status PAID to orders_by_id
2. Write projection to orders_by_customer_day
3. Read both tables concurrently to build a response
```

then `thenCombine` does not guarantee step 2 succeeded or the second read model has converged. You must manage business ordering and **idempotency/reconciliation** via workflows; Spring's `@Transactional` does not create ACID transactions across Cassandra tables.

**When is `thenCompose` needed to preserve write ordering?**

```java
return writeSourceOfTruth(orderId)
    .thenCompose(ignored -> updateReadModel(orderId))
    .thenApply(ignored -> buildResponse());
```

This diagram only expresses **ordering**; `writeSourceOfTruth`, `updateReadModel`, and `buildResponse` are illustrative functions. If updating the read model fails after the source of truth succeeds, the source is not automatically rolled back. The service must persist reconciliation state and choose the proper response.

**Never use `thenCombine` for two business-dependent writes** solely to cut latency if the second step requires commitment of the first. Even when two writes are genuinely independent, running them in parallel still implies neither atomicity nor rollback capability.

## 17. Performance Observability: Measure Multiple Dimensions Beyond Future Time

To evaluate the benefits and costs of composition, measure:

| Metric Group | Meaning |
| --- | --- |
| Lookup query latency by `externalRef` | Cost of the first `thenCompose` step |
| Query latency by `orderId` | Cost of reading the main table |
| Metrics query latency | Cost of the counter/read-model table |
| End-to-end p50/p95/p99 | Real API latency after composition |
| In-flight Cassandra requests | Load generated by `thenCombine`/fan-out |
| Timeouts, unavailable, retries | Stability and retry amplification |
| Callback executor queue/CPU | Detect blocking callbacks or mapping overload |
| Hot partitions, partitions/endpoint | Detect data-model bottlenecks |
| Read model divergence/age | Separate composition bugs from consistency lag |
| Page fetch count and bytes returned | Control pagination cost |

Never log raw `externalRef`, `orderId`, or customer values into unbounded-cardinality metric labels. Use correlation IDs, query-family labels, sampling, and controlled tracing configuration.

### Analyzing a Slow Request

1. Check if `thenCompose` chains too many dependent steps.
2. Check if `thenCombine` actually launched independent stages upfront.
3. Inspect coordinator/replica/consistency and partition keys of every query.
4. Check for `join()`, `get()`, sleep, or synchronous I/O inside callbacks.
5. Inspect executor queues, in-flight requests, and connection/pool saturation.
6. Inspect page fetches, `LIMIT`, payload sizes, and partition count read.
7. If one table lacks a fresh read model, address replication/reconciliation instead of blaming future composition.

## 18. Testing `thenCompose` and `thenCombine`

### 18.1. Unit Testing Launch Conditions

For `thenCompose`, use two manually completable `CompletableFuture`s:

```java
CompletableFuture<Optional<UUID>> idFuture =
    new CompletableFuture<>();

CompletableFuture<Optional<OrderDetail>> orderFuture =
    new CompletableFuture<>();

// In the stub, findOrderIdByExternalRef returns idFuture.
// findOrderById returns orderFuture and increments an invocation counter.

CompletionStage<Optional<OrderDetail>> result =
    service.findByExternalRef("PAY-001");

// Before idFuture completes:
// assert findOrderById has not been called yet.

idFuture.complete(Optional.of(orderId));

// Once ID is available:
// assert findOrderById was called exactly once.
// result is still incomplete if orderFuture has not completed.

orderFuture.complete(Optional.of(order));

// assert result contains the matching order.
```

This snippet is a **test outline**; `service`, `orderId`, `order`, and stubs are constructed in the test fixture. It verifies **dependency ordering** without needing a real Cassandra cluster.

Also test `idFuture.complete(Optional.empty())`: it must return `Optional.empty()` and **never invoke** `findOrderById`. Test failure on the first stage: the order lookup callback must not run, and the error must propagate to the caller.

### 18.2. Unit Testing Two Independent Branches

For `thenCombine`:

1. Stub `findOrderById` to return an incomplete `orderFuture`.
2. Stub `findViewsById` to return an incomplete `viewsFuture`.
3. Call `service.overview(id)` and assert **both methods were invoked**.
4. Complete only `viewsFuture`: the final stage does **not yet** produce a DTO.
5. Complete `orderFuture`: the final stage combines order and view count properly.
6. Reverse completion order: the result must be identical.
7. Fail one future exceptionally: the final stage must error out, never defaulting to `0` unless the contract explicitly configures a fallback.
8. Test order `Optional.empty()` with present metrics: the response must not fabricate a phantom order.

Tests can use `CompletableFuture` to control **completion order** deterministically, avoiding flaky `Thread.sleep` calls.

### 18.3. Integration Testing with Real Cassandra

A Spring Boot test with a real Cassandra test instance should:

- Create the three-table schema and seed data as in section 2.
- Verify `findByExternalRef` returns the right order and missing IDs do not trigger unnecessary secondary queries per service logic.
- Verify `overview(orderId)` combines data from both tables properly.
- Test when **only the order exists** without a counter row; verify the display-0 rule.
- Test when **only the counter row exists** without an order; never fabricate a phantom `OrderOverview`.
- Test statement errors, missing keyspaces, or disconnects, ensuring stages complete exceptionally.
- For paging, seed multiple events for the same `order_id`, verifying order and counts across pages.
- On a multi-replica cluster, test consistency/timeouts/read-model staleness rather than extrapolating from RF=1.

Unit tests do not verify `Row` mapping, CQL `WHERE` clauses, or driver paging; integration tests must use the project's **exact Spring Data Cassandra and Java Driver versions**.

## 19. Common Design Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| `thenApply` returning `CompletionStage<T>` | Creates nested futures, awkward propagation | Use `thenCompose` |
| Calling `thenCombine` when Query B needs A's result | Lacks key to issue Query B | `thenCompose` first, then combine independent reads |
| Launching B inside A's callback even when B's key is known | Unnecessarily inflates critical-path latency | Start both stages before `thenCombine` |
| Calling `.join()` inside a driver callback | Can block I/O/callback threads | Compose stages instead of waiting synchronously |
| Turning every error into `Optional.empty()` | Masks timeouts as “order not found” | Separate empty results from exceptional completion |
| Defaulting metrics errors to `0` | Presents false data as truth | Return `available=false` when degraded |
| Treating `thenCombine` as a transaction | Two tables can diverge in freshness and state | Business-level idempotency/reconciliation |
| Firing 10,000 CQL queries simultaneously | Request storm, spikes p99/timeouts | Concurrency caps, buckets/cursors |
| Assuming `.setPageSize(20)` caps the API at 20 rows | Driver can fetch more pages | Explicit `LIMIT`, cursors, and result bounds |
| Treating a future timeout as a failed write | Retries can duplicate side effects | Unknown outcome, request ID, and reconciliation |
| Creating a `CqlSession` per HTTP request | Wastes connections/threads, hard to manage | Inject a single shared session |
| Heavy CPU work in callbacks on driver threads | Delays other I/O completions | Bounded executor via `thenApplyAsync` |
| Marking methods `@Async` and calling blocking CQL | Spawns threads without real driver async | Use `executeAsync`/reactive properly |
| Using `ALLOW FILTERING` because queries use Futures | Distributed queries stay expensive | Query-driven table design by partition key |

## 20. Hands-On Exercises

**Exercise 1 — Classification.** For three use cases—“read ID → read order”, “read order and metrics by the same ID”, and “read a page then fetch the next page”—choose `thenApply`, `thenCompose`, or `thenCombine` and draw the dependency graph.

**Exercise 2 — Fixing Nested Futures.** Given code producing `CompletionStage<CompletionStage<OrderDetail>>` by calling `findOrderById` inside `thenApply`, rewrite it with `thenCompose` to return `CompletionStage<OrderDetail>`.

**Exercise 3 — External Reference Lookup.** Create tables `order_id_by_external_ref` and `orders_by_id` with proper primary keys. Write an `executeAsync` adapter and `findByExternalRef` service. Test a missing `externalRef` to confirm **no second query is issued**.

**Exercise 4 — Parallel Reads.** Given `orderId`, execute two asynchronous `SELECT` queries by ID across two tables. Use `thenCombine` to build `OrderOverview`. Test reversing the completion order of both futures.

**Exercise 5 — When to Avoid Parallelism?** If 95% of external references do not exist, evaluate the benefit of `thenCompose` compared to eagerly firing both order and metrics reads. How does wasted query load affect the cluster?

**Exercise 6 — Distinguishing Errors from Missing Data.** Have `findViewsById` return `Optional.empty()` in one case and fail with a timeout in another. Design a response so **missing counters** display 0 while **timeouts** show unavailable, without conflating the two.

**Exercise 7 — Counting Fan-Out.** An endpoint accepts 50 IDs and each HTTP request concurrently fires 50 Cassandra requests. With 200 in-flight HTTP requests, how many CQL requests can be in flight? Propose a cap and grouped processing schedule.

**Exercise 8 — Async Paging.** Table `order_events_by_id` holds 300 events. Use `currentPage()`, `hasMorePages()`, `fetchNextPage()`, and `thenCompose` to load at most 60 events with page size 20. Explain the difference between `LIMIT` and page size.

**Exercise 9 — Thread Blocking.** A `thenApply` callback makes a 2-second synchronous REST call. Why is this dangerous for driver I/O threads? Rewrite it with a dedicated async adapter or `thenApplyAsync` with a bounded executor when appropriate.

**Exercise 10 — Partial Failure.** After an LWT successfully updates the source of truth, a service uses `thenCompose` to update a read model, and the second request times out. Can the overall outcome be considered a transactional rollback? Design appropriate reconciliation and responses.

**Exercise 11 — Deadlines.** Two dependent queries A and B each have a 2-second timeout, while the HTTP deadline is 2.5 seconds. Why is the full pipeline not guaranteed to finish in 2.5 seconds? Outline how to design an overall deadline.

**Exercise 12 — Benchmarking.** Benchmark sequential vs. parallel queries using the same dataset, RF, consistency, and concurrency. Collect p50/p95/p99, in-flight CQL counts, errors, bytes/page fetches, hot partitions, and executor queue depths.

### Self-Check Questions

1. What functions do `thenApply`, `thenCompose`, and `thenCombine` accept and what types do they return?
2. Why does `thenApply` sometimes produce `CompletionStage<CompletionStage<T>>`?
3. When should you avoid running two queries in parallel?
4. Does `thenCombine` automatically launch the second CQL query?
5. If one branch of `thenCombine` fails, is the other branch automatically cancelled?
6. Why shouldn't a `thenApply` callback call `.join()` to wait on Cassandra?
7. How do `Row == null`, a null cell, and exceptional completion differ?
8. Why shouldn't `Optional.empty()` substitute for a timeout outcome?
9. Why is an `OrderOverview` built from two tables not an ACID snapshot?
10. What type does `AsyncResultSet.fetchNextPage()` return and why use `thenCompose`?
11. How do `setPageSize(20)` and `LIMIT 20` differ?
12. Does `CompletableFuture.allOf` automatically bound concurrent requests?
13. What must you do if a mapping callback performs heavy CPU work?
14. Does a Future timeout/cancel prove a Cassandra mutation rolled back?
15. Are two parallel queries always faster for every workload?
16. Why are integration tests against real Cassandra needed alongside Future unit tests?

## Conclusion

In **Spring Data Cassandra**, `thenCompose` and `thenCombine` help applications coordinate **`CompletionStage`s from the Java Driver's `CqlSession.executeAsync`** without blocking threads waiting on each query. **`thenCompose`** is for true dependencies—looking up `orderId` first before reading the order—and avoids nested futures. **`thenCombine`** is for branches whose full primary keys are known upfront, allowing concurrent reads combined into a DTO once both complete; it trades **more in-flight requests** for **lower critical-path latency**. Reserve `thenApply` for lightweight value mapping. These APIs **do not alter Cassandra semantics**: queries must still respect partition keys, multi-table reads are not transactional snapshots, write timeouts can leave unknown outcomes, and paging must be bounded. Handle exceptional completions separately from `Optional.empty()`, avoid blocking driver callbacks, apply appropriate executors/bulkheads, bound fan-out, and test completion order, failures, concurrency, and p95/p99 latency before deploying.
