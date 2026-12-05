# CompletionStage and AsyncResultSet at the Java Driver Layer in Spring Data Cassandra

In **Spring Data Cassandra**, the repository layer and `CassandraTemplate` help applications map entities, build queries, and process Cassandra data. When you need direct control over an **asynchronous access** flow, **Apache Cassandra Java Driver 4.x** provides a core model: call `CqlSession.executeAsync(...)` to obtain a **`CompletionStage<AsyncResultSet>`**, then attach callbacks to read results, advance pages, and handle errors without blocking an I/O-waiting thread.

Two Java types are easily misunderstood:

- **`CompletionStage<T>`** describes a computation **whose result arrives later**, letting you chain processing steps and propagate errors. It is not the query result itself, not a new `Thread` per request, and does not mean the entire pipeline has finished when the method returns.
- **`AsyncResultSet`** is the result **of a single page response** in the asynchronous query API. It provides `currentPage()`, `hasMorePages()`, `fetchNextPage()`, `one()`, `wasApplied()`, and execution metadata. Having an `AsyncResultSet` **does not mean all rows have been loaded**.

This lesson belongs to the **Asynchronous Access** chapter of the `SPRING_DATA_CASSANDRA` module: working with Apache Cassandra via entity mapping, repositories, CassandraTemplate, and CQL; query-driven table design, partition keys, consistency, paging, and performance in a distributed database. The goal is to build an asynchronous DAO with clear contracts, resource bounds, proper timeout/retry handling, and genuinely non-blocking pagination.

> **Guiding Principle:** `executeAsync` and `fetchNextPage` are asynchronous operations. **Never call `get()`, `join()`, or `session.execute()` directly inside a callback running on a driver I/O thread.** Only perform lightweight data processing in callbacks; offload heavy CPU/blocking work to a dedicated executor. For long result sets, always control **page size, page count, and accumulated data volume**.

## 1. Distinguishing Synchronous, Asynchronous, and Reactive

The same CQL statement can be accessed through different API styles:

| Model | Representative API | Result Type | How Waiting/Continuation Works |
|---|---|---|---|
| Synchronous (sync) | `session.execute(statement)` | `ResultSet` | Caller waits for execution; iteration can automatically fetch subsequent pages |
| Asynchronous (async) | `session.executeAsync(statement)` | `CompletionStage<AsyncResultSet>` | Chain callbacks; subsequent pages require explicitly calling `fetchNextPage()` |
| Reactive | `ReactiveCassandraOperations` or Driver reactive API | `Mono`/`Flux` or reactive result | Publisher, subscription, backpressure per reactive mechanics |
| Spring repository mapped | `CassandraRepository` | Entity/`List`/`Slice` depending on method | Not automatically driver async just because of a method name |
| Spring template mapped | `CassandraTemplate` | Entity/collection or mapped result | Mapping and conversion handled by Spring |

**Async and reactive are not synonymous.** A `CompletionStage` represents **a single completion**; a `Flux` can emit **multiple items** on demand. Converting a stage into a publisher without understanding page counts and errors can cause an application to process only the first page or buffer the entire result set.

Java Driver 4.x separates `ResultSet` (sync) from `AsyncResultSet` (async), preventing accidental synchronous fetches when developers think they are iterating asynchronously. With Spring Boot, typically inject **a framework-managed `CqlSession`** for reuse; never open a new session per HTTP request.

## 2. Execution Flow from Spring Service to Replicas

An asynchronous request can be viewed in the following diagram:

```mermaid
sequenceDiagram
    participant S as Spring Service
    participant D as CqlSession / Java Driver
    participant C as Cassandra Coordinator
    participant R as Replica(s)
    S->>D: executeAsync(boundStatement)
    D-->>S: CompletionStage<AsyncResultSet> (incomplete)
    D->>C: Send CQL request
    C->>R: Read/write by partition key and CL
    R-->>C: Response
    C-->>D: First page or acknowledgment
    D-->>S: Stage completes, callback handles AsyncResultSet
    opt More pages
        S->>D: fetchNextPage()
        D-->>S: CompletionStage<AsyncResultSet>
        D->>C: Request next page
        C-->>D: New page
        D-->>S: New page stage completes
    end
```

Key characteristics:

1. `executeAsync` returns a stage **without waiting for every row of the query**.
2. Successful completion means the current request/page received a response per driver semantics and consistency level.
3. A SELECT statement may still have unfetched pages; only after exhausting `hasMorePages()` can reading all pages be considered done.
4. For non-conditional INSERT/UPDATE/DELETE, there are normally no business rows to iterate; completion indicates **acknowledgment**, not “all replicas have converged”.
5. If a request/page fails, the stage completes exceptionally; success callbacks do not run.
6. Cluster components can be slow or fail; the application needs deadlines, retry policies, and per-stage observability.

**Do not equate asynchronous with unbounded parallelism.** The driver can accept many requests, yet the application must throttle in-flight counts, queues, and ingestion rates so coordinators and replicas are not overloaded.

## 3. Preparing a Table for Paged Queries

Consider a service viewing orders by customer and month. The table is designed around the query, with the full partition key supplied on every read:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id DESC
);
```

Explanation:

- `(customer_id, bucket_month)` is a **composite partition key**; both values identify a partition.
- `placed_at` and `order_id` are **clustering columns** allowing newest orders to be read first within the partition.
- `state` and `total_minor` are regular columns; they do not automatically become efficient table-wide filter/sort conditions.
- Queries with `WHERE customer_id = ? AND bucket_month = ?` avoid scanning across all customers/months.

```sql
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?;
```

Reading an entire partition can return hundreds or thousands of rows. Thus **paging** is crucial. However, if a partition holds millions of rows, heavy tombstones, or hot-partition traffic, async + small page sizes alone will not suffice: revisit bucketing, sharding, and retention.

Examples in this lesson use Java Driver 4.x with `com.datastax.oss.driver.api.core.*` packages. The code applies to projects with the matching dependency; Driver 4.x package names retain this prefix.

## 4. Calling executeAsync for the First Time

CQL statements with bind parameters should be prepared and reused:

```java
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderAsyncReader {
    private final CqlSession session;
    private final PreparedStatement query;

    public OrderAsyncReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT order_id, placed_at, state, total_minor " +
            "FROM orders_by_customer_month " +
            "WHERE customer_id = ? AND bucket_month = ?"
        );
    }

    public CompletionStage<AsyncResultSet> firstPage(
            UUID customerId, LocalDate month) {

        if (customerId == null || month == null) {
            throw new IllegalArgumentException("Missing partition key");
        }

        BoundStatement statement = query.bind(customerId, month)
            .setPageSize(50);

        return session.executeAsync(statement);
    }
}
```

Here:

1. `PreparedStatement` is created once during DAO initialization, not re-prepared on every request.
2. `query.bind(customerId, month)` builds a bound statement with the **full partition key**.
3. `setPageSize(50)` returns a new statement; Driver 4.x uses immutable statement objects.
4. `executeAsync(statement)` immediately returns a stage that will complete with the first-page `AsyncResultSet` or an error.

**Spring lifecycle note:** a constructor calling `session.prepare(...)` performs a **synchronous** operation, acceptable during bean initialization on a thread permitted to block; never invoke this constructor from a driver I/O callback. For fully async startup, prepare statements via async APIs and manage lifecycle separately.

## 5. CompletionStage<T>: Role and Essential Methods

`CompletionStage<T>` is an interface in `java.util.concurrent`. It describes a chain of computations to run once an upstream stage completes.

| Method | Purpose | Result |
|---|---|---|
| `thenApply(fn)` | Transform a `T` value into `U` via a synchronous, typically lightweight function | `CompletionStage<U>` |
| `thenCompose(fn)` | Chain another computation **that returns a stage**, avoiding nested stages | `CompletionStage<U>` |
| `thenAccept(fn)` | Consume the success value without returning data | `CompletionStage<Void>` |
| `thenRun(fn)` | Perform an action after success without receiving the result | `CompletionStage<Void>` |
| `whenComplete((value, err))` | Observe both success and failure, suited for logging/metrics | Stage carrying original result/error |
| `handle((value, err))` | Transform either state into a new result | `CompletionStage<U>` |
| `exceptionally(fn)` | Recover from an error with a fallback value | `CompletionStage<T>` |
| `thenApplyAsync(fn, executor)` | Run downstream work on a chosen executor | `CompletionStage<U>` |
| `toCompletableFuture()` | Bridge to `CompletableFuture` API; use caution with blocking/cancel | `CompletableFuture<T>` |

Diagram:

```mermaid
flowchart LR
    A["executeAsync"] --> B{"Stage completed?"}
    B -->|Success| C["thenApply: map Row"]
    C --> D["thenCompose: query/fetch next page"]
    D --> E["Business result"]
    B -->|Error| F["whenComplete / handle / exceptionally"]
    F --> G["Log, retry, or report error"]
```

Common pitfall: `thenApply` takes a function returning a **value**, whereas `thenCompose` takes a function returning a **CompletionStage**. Using `thenApply(rs -> rs.fetchNextPage())` yields `CompletionStage<CompletionStage<AsyncResultSet>>`, rarely what you want.

```java
CompletionStage<AsyncResultSet> first = session.executeAsync(statement);

// Correct: flatten directly to the next-page stage.
CompletionStage<AsyncResultSet> second =
    first.thenCompose(page -> {
        if (!page.hasMorePages()) {
            return java.util.concurrent.CompletableFuture.completedFuture(page);
        }
        return page.fetchNextPage();
    });
```

This example only **fetches the second page** if available; it has **not yet** processed or retained the first page's rows. A complete pagination pipeline must consume the first page before fetching the next.

## 6. AsyncResultSet Holds Only the Current Page

Key APIs:

| Member | Meaning | Pitfall |
|---|---|---|
| `currentPage()` | Returns an iterable of `Row`s **for the current page** | Does not auto-fetch subsequent pages |
| `one()` | Retrieves the next row in the current page, or `null` when exhausted | Consumes the row; do not mix with re-iterating the same page |
| `remaining()` | Number of remaining rows in the current page | Not the total row count across all pages |
| `hasMorePages()` | Indicates whether a subsequent page exists | Must be checked before `fetchNextPage()` |
| `fetchNextPage()` | Sends a request for the next page, returning a new stage | Do not loop unconditionally; errors can occur on any page |
| `getExecutionInfo()` | Metadata for the corresponding execution/page | Do not assume all pages share the same coordinator/latency |
| `getColumnDefinitions()` | Column name and type metadata | Not equivalent to Spring entity mapping |
| `wasApplied()` | Application result of a conditional mutation (LWT) | For regular mutations, not proof of uniqueness or an unstated condition |

A common broken read:

```java
CompletionStage<Integer> wrongCount =
    session.executeAsync(statement)
        .thenApply(rs -> {
            int count = 0;
            for (var row : rs.currentPage()) {
                count++;
            }
            return count; // Counts only the first page, not the entire query!
        });
```

Another mistake is assuming `AsyncResultSet` behaves like synchronous `ResultSet` where a `for` loop transparently spans all rows. Not true: `currentPage()` strictly corresponds to the current response.

**Do not call `one()` and then iterate `currentPage()` expecting to see the consumed row again.** The result/page iterable is stateful, and access should be managed within a sequential flow per page. Splitting mapping steps across concurrent callbacks on the same page invites hard-to-control bugs.

## 7. Single-Row Queries: thenApply and Optional

When conditions identify a single unique row, `one()` is convenient:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    total_minor bigint
);
```

DAO:

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.Row;

public record OrderSnapshot(
    UUID orderId,
    UUID customerId,
    String state,
    long totalMinor
) {}

public CompletionStage<Optional<OrderSnapshot>> findById(UUID orderId) {
    if (orderId == null) {
        throw new IllegalArgumentException("orderId is required");
    }

    return session.executeAsync(findByIdPrepared.bind(orderId))
        .thenApply(rs -> {
            Row row = rs.one();
            if (row == null) {
                return Optional.<OrderSnapshot>empty();
            }
            return Optional.of(new OrderSnapshot(
                row.getUuid("order_id"),
                row.getUuid("customer_id"),
                row.getString("state"),
                row.getLong("total_minor")
            ));
        });
}
```

This snippet assumes `session` and `findByIdPrepared` are injected/prepared in the DAO, with the record placed in an appropriate Java file. If `total_minor` is nullable, check `row.isNull("total_minor")` before calling `getLong` or use nullable `Long` per business contract.

**Why not fetch additional pages?** A query by a **single primary key** has at most one logical row. For queries over a partition with many clustering rows, never blindly call `one()` and ignore `hasMorePages()` if the API requires all data.

For methods returning `CompletionStage<Optional<T>>`, callers can chain transformations:

```java
CompletionStage<String> label =
    dao.findById(orderId).thenApply(optional ->
        optional.map(OrderSnapshot::state).orElse("NOT_FOUND"));
```

Never call `join()` just to unwrap a value from a stage and turn the method back into synchronous code.

## 8. Reading All Pages via currentPage() and fetchNextPage()

A clean way to **demonstrate the full paging lifecycle** is building a method returning `CompletionStage<List<OrderSummary>>`, processing each page in turn before fetching the next.

DTO:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
    UUID orderId,
    Instant placedAt,
    String state,
    long totalMinor
) {}
```

Row conversion helper:

```java
private OrderSummary toSummary(Row row) {
    return new OrderSummary(
        row.getUuid("order_id"),
        row.getInstant("placed_at"),
        row.getString("state"),
        row.getLong("total_minor")
    );
}
```

Fetching pages sequentially:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

private CompletionStage<List<OrderSummary>> collectPages(
        AsyncResultSet page,
        List<OrderSummary> collected,
        int maxRows) {

    for (Row row : page.currentPage()) {
        if (collected.size() >= maxRows) {
            return CompletableFuture.completedFuture(
                List.copyOf(collected));
        }
        collected.add(toSummary(row));
    }

    if (page.hasMorePages()) {
        return page.fetchNextPage()
            .thenCompose(next -> collectPages(next, collected, maxRows));
    }

    return CompletableFuture.completedFuture(
        List.copyOf(collected));
}

public CompletionStage<List<OrderSummary>> recentOrders(
        UUID customerId, LocalDate month) {

    if (customerId == null || month == null) {
        throw new IllegalArgumentException("Partition key required");
    }

    int maxRows = 200;

    return session.executeAsync(
        findByCustomerMonth.bind(customerId, month).setPageSize(50)
    ).thenCompose(first ->
        collectPages(first, new ArrayList<>(), maxRows));
}
```

The fields `session` and `findByCustomerMonth` must be defined on the DAO as in section 4. The code demonstrates a **sequential consumer** across pages. There is no concurrent access to the `collected` list: the method advances only after the next-page stage completes.

### Limits of the List-Accumulation Approach

Although `maxRows = 200` caps the final element count, a page request may deliver more rows than remain under `maxRows`. That is why `pageSize` should be tuned alongside the cap. For APIs returning a single UI page, you typically **should not fetch all 200 rows and slice in the UI**; instead, build a **single-page + continuation token** API.

Specifically, never use an unbounded `ArrayList` to collect millions of rows. For exports or streaming, process **each page and release it** or forward it into a backpressure-aware pipeline.

## 9. Paging Without Offset: Page Size Differs from LIMIT

In Cassandra:

| Mechanism | Effect |
|---|---|
| Driver `setPageSize(50)` | Target size **per network page**; the server may return fewer or more |
| CQL `LIMIT 50` | Caps the **total row count** of the query |
| `AsyncResultSet.hasMorePages()` | Indicates whether more pages exist in the current result |
| `fetchNextPage()` | Fetches the next page using driver-managed paging state |
| Paging state | Query continuation, **forward-only**; not a fixed page number |
| `OFFSET` | Cassandra lacks efficient relational-style offset paging; emulation carries high cost |

A query with `LIMIT 20` and `setPageSize(5)` may take multiple round-trips to return up to 20 rows. Conversely, `setPageSize(20)` **does not limit total query output to 20 rows**.

Page size cannot fix missing partition keys, hot partitions, tombstone-heavy scans, or broad `ALLOW FILTERING`. Access-pattern-driven table design and capping total read volume remain paramount.

### Paging State and Context Integrity

For stateless paginated APIs, the server can extract a continuation token from metadata:

```java
// After receiving an AsyncResultSet:
var next = resultSet.getExecutionInfo().getSafePagingState();
```

`next` is a `PagingState` that may be `null` when no pages remain. When resuming, attach the token to **the exact same query, bind values, and authorization context**; the driver offers safe paging-state verification, yet the application must still enforce tenant/user authorization.

**Never trust client-tampered paging tokens.** Encrypt/sign/tokenize them appropriately, enforce expiration, and bind them to query, tenant, and role. Do not treat the token as an arbitrary numeric page index; never reuse it across a different CQL statement just because it targets the same table.

## 10. Processing One Page and Returning It to an HTTP Client

In a “next page” list API, you can return **one page of data** plus a continuation token rather than collecting everything.

A conceptual DTO:

```java
public record PageResponse<T>(
    java.util.List<T> items,
    boolean hasMore,
    String nextToken
) {}
```

Processing flow:

```text
HTTP GET /customers/{id}/orders?month=...&pageToken=...
    |
    v
Validate tenant/customer/month + token
    |
    v
Prepared SELECT with full partition key in WHERE
    |
    v
Driver executeAsync(statement + paging state)
    |
    v
Map currentPage → DTO list
    |
    v
hasMorePages ? serialize/sign continuation : null
    |
    v
Return PageResponse immediately; do not fetch next page until requested
```

Never expose raw `PagingState` or tokens containing sensitive details without a protection policy. Exact serialization/deserialization depends on the driver and application protocol design; test end-to-end against the same real Driver/Cassandra versions.

In distributed systems, paging is **not a transactional snapshot**. If rows are inserted, deleted, or expire via TTL between page requests, clients may observe unexpected ordering or gaps. If reports require consistent snapshots, design explicit snapshotting/versioning or an analytical store.

## 11. thenApply, thenCompose, and Nested-Stage Bugs

Consider an example with two dependent queries:

1. Read an `order_id` from the orders table.
2. Then query the payment details table using that ID.

Wrong:

```java
CompletionStage<CompletionStage<AsyncResultSet>> nested =
    session.executeAsync(findOrder.bind(orderId))
        .thenApply(rs -> {
            Row order = rs.one();
            return session.executeAsync(
                findPayments.bind(order.getUuid("order_id")));
        });
```

Wrong return type and missing null handling: `thenApply` nests a stage inside a stage. Correct:

```java
CompletionStage<AsyncResultSet> payments =
    session.executeAsync(findOrder.bind(orderId))
        .thenCompose(rs -> {
            Row order = rs.one();
            if (order == null) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Order not found"));
            }
            return session.executeAsync(
                findPayments.bind(order.getUuid("order_id")));
        });
```

This uses `CompletableFuture.failedFuture` (Java 9+). On Java 8, construct a `CompletableFuture` and call `completeExceptionally`.

**Important:** the second query must still have a valid access path by the payments table's primary key. `thenCompose` does not make a CQL query missing a partition key valid. Ideally, the dependent query executes only after inputs are validated and authorization is verified.

## 12. whenComplete, handle, and exceptionally: Never Swallow Errors

A common bug:

```java
// Wrong when the returned stage is ignored and failures are unhandled elsewhere.
session.executeAsync(statement).thenAccept(rs -> {
    System.out.println("Rows in first page: " + rs.remaining());
});
```

If the request fails, the `thenAccept` callback **does not run**, and if the derived stage is discarded, errors may never be logged or observed as expected.

### whenComplete: Observing While Preserving State

```java
CompletionStage<AsyncResultSet> observed =
    session.executeAsync(statement)
        .whenComplete((rs, error) -> {
            if (error != null) {
                metrics.recordFailure(error);
            } else {
                metrics.recordSuccess();
            }
        });

return observed;
```

`metrics` is an illustrative dependency; the callback should be **very lightweight**. Never allow `recordFailure` to throw unexpectedly, as it can affect the observed stage.

### handle: Turning Success/Error into an Outcome

```java
public record QueryOutcome<T>(
    T value, Throwable failure
) {
    public boolean succeeded() {
        return failure == null;
    }
}

CompletionStage<QueryOutcome<AsyncResultSet>> outcome =
    session.executeAsync(statement)
        .handle((rs, error) ->
            new QueryOutcome<>(rs, error));
```

Callers must then **inspect `failure`**; never treat every `QueryOutcome` as a success simply because the stage completed normally.

### exceptionally: Fallbacks Must Match the Contract

```java
CompletionStage<Optional<OrderSnapshot>> maybe =
    findById(orderId).exceptionally(error -> {
        logQueryFailure(error);
        return Optional.empty(); // Only valid if the API intentionally treats errors as missing data!
    });
```

This example is **inappropriate** for APIs where query failures must return 5xx/retry rather than 404. Distinguishing `not found` from `query failed` is critical for business correctness. In most cases, **propagate the error to the caller** after logging/metrics instead of replacing it with an empty result.

**Subtlety:** callbacks in `whenComplete` or `handle` can themselves throw exceptions. Retain and observe the **resulting stage**, not just the upstream stage, whenever callbacks execute logic that can fail.

## 13. Never Block on Driver I/O Threads

Java Driver 4.x frequently executes simple callbacks on the thread that completed the stage, often a **Netty I/O thread**. Doing the following inside a callback can destroy throughput or cause deadlocks:

```java
// Wrong: calling a synchronous API inside a Driver async callback.
session.executeAsync(firstStatement)
    .thenApply(rs -> {
        return session.execute(secondStatement); // Do not do this.
    });
```

Similarly:

```java
// Wrong: blocking on a stage inside a callback.
session.executeAsync(firstStatement)
    .thenApply(rs ->
        session.executeAsync(secondStatement)
            .toCompletableFuture()
            .join());
```

The driver can detect certain synchronous calls made from driver threads and throw exceptions to prevent deadlocks. Calling `join()` or `get()` inside a callback also prevents that thread from servicing other I/O completions.

### Correct: Compose Async Steps with thenCompose

```java
CompletionStage<AsyncResultSet> combined =
    session.executeAsync(firstStatement)
        .thenCompose(rs -> session.executeAsync(secondStatement));
```

Do not spawn a new thread per query and do not use `CompletableFuture.supplyAsync(() -> session.execute(...))` as a standard strategy to “fake async”. Use the **Driver's async API**.

## 14. Offloading Heavy Work to a Dedicated Executor

Mapping a few fields from a row is usually light enough to run directly in the callback. However, parsing large JSON, encoding images, multi-megabyte computations, blocking HTTP calls, or file writes must be moved off driver I/O threads.

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public CompletionStage<Report> buildReport(
        BoundStatement statement,
        Executor workerExecutor) {

    return session.executeAsync(statement)
        .thenApplyAsync(rs -> {
            // Heavy CPU work on a dedicated executor.
            return expensiveReportFromPage(rs.currentPage());
        }, workerExecutor);
}
```

`workerExecutor` is a Spring-configured, lifecycle-managed executor; `Report` and `expensiveReportFromPage` are illustrative domain types.

Notes:

- Having an executor with **bounded threads and queues** matters more than merely calling `thenApplyAsync`.
- If multiple pages exist, `expensiveReportFromPage` above only processes the current page. Explicit `fetchNextPage` logic is needed for full results.
- Do not automatically use `ForkJoinPool.commonPool` for long-lived blocking tasks.
- Offloading **avoids tying up driver I/O threads**, but does not eliminate the underlying data/resource cost.
- For large page counts, process pages sequentially or in a backpressure-aware pipeline rather than dumping every page into an unbounded executor.

## 15. Non-Blocking Chained Async Paging

A pattern that processes **each page on a worker executor** before fetching the next page can return `CompletionStage<Void>` once the entire pipeline finishes:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

private CompletionStage<Void> processPages(
        AsyncResultSet page,
        Executor cpuExecutor,
        java.util.function.Consumer<OrderSummary> sink) {

    return CompletableFuture.runAsync(() -> {
        for (Row row : page.currentPage()) {
            sink.accept(toSummary(row));
        }
    }, cpuExecutor).thenCompose(ignored -> {
        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(null);
        }
        return page.fetchNextPage()
            .thenCompose(next ->
                processPages(next, cpuExecutor, sink));
    });
}

public CompletionStage<Void> streamPartition(
        UUID customerId, LocalDate month,
        Executor cpuExecutor,
        java.util.function.Consumer<OrderSummary> sink) {

    BoundStatement statement =
        findByCustomerMonth.bind(customerId, month).setPageSize(100);

    return session.executeAsync(statement)
        .thenCompose(first ->
            processPages(first, cpuExecutor, sink));
}
```

**Important condition:** `sink.accept(...)` can perform I/O or blocking work on `cpuExecutor`, rather than on driver threads. However, the sink must handle failures, consistency, and durability properly. The example processes **one page at a time in order**, so it does not dispatch unbounded new pages before the prior page completes.

Do not call this “low-memory infinite streaming” if `sink` itself accumulates every item into an unbounded `List`. If downstream storage is slow, control queuing, rates, and retries; depending on the system, use Reactor, a publisher, or a pipeline backed by durable storage.

## 16. How Many Requests Can Be In Flight Simultaneously?

`executeAsync` does not enforce a **business-level concurrency cap** on its own. A loop firing one million async requests can overwhelm the client, connection pools, queues, and coordinators.

Anti-pattern:

```java
for (Event event : events) {
    session.executeAsync(insertPrepared.bind(
        event.accountId(), event.day(),
        event.occurredAt(), event.eventId(),
        event.payload()
    )); // No stage tracking, no max in-flight limit.
}
```

Potential consequences:

- Per-event failures are not collected; finishing the loop does not mean writes completed.
- Pending queues/in-flight counts grow; the driver may start throttling or rejecting requests.
- A hot partition gets hammered by concurrent writes.
- Retries after timeouts become hard to reconcile and can duplicate events.
- The JVM retains large volumes of incomplete payloads and stages.

**Solution:** enforce an in-flight cap, upstream backpressure, and track **every completion**. With Kafka/stream sources, acknowledge offsets/events only after meeting the required write contract.

## 17. Bounded Async Example with Semaphore and Completion Tracking

An example **producer thread** enforcing `maxInFlight` and awaiting completion of all submitted stages:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Phaser;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;

public record WriteSummary(int acknowledged, int failed) {}

public WriteSummary ingest(
        Iterable<Event> source,
        int maxInFlight) throws InterruptedException {

    if (maxInFlight < 1) {
        throw new IllegalArgumentException("maxInFlight must be positive");
    }

    Semaphore permits = new Semaphore(maxInFlight);
    Phaser pending = new Phaser(1);
    AtomicInteger acknowledged = new AtomicInteger();
    AtomicInteger failed = new AtomicInteger();

    try {
        for (Event event : source) {
            permits.acquire(); // Call only on a thread permitted to block.
            pending.register();

            try {
                CompletionStage<AsyncResultSet> stage =
                    session.executeAsync(
                        bindInsertWithStableEventId(event));

                stage.whenComplete((rs, error) -> {
                    try {
                        if (error == null) {
                            acknowledged.incrementAndGet();
                        } else {
                            failed.incrementAndGet();
                            recordFailure(event.eventId(), error);
                        }
                    } finally {
                        permits.release();
                        pending.arriveAndDeregister();
                    }
                });
            } catch (RuntimeException ex) {
                failed.incrementAndGet();
                recordFailure(event.eventId(), ex);
                permits.release();
                pending.arriveAndDeregister();
            }
        }
    } finally {
        pending.arriveAndAwaitAdvance();
    }

    return new WriteSummary(
        acknowledged.get(), failed.get());
}
```

`Event`, `bindInsertWithStableEventId`, and `recordFailure` are application components to implement. `recordFailure` must be **fast and non-throwing** inside the callback; in production, log failures to a queue or durable outcome store via a separate workflow. If it can throw, catch errors in the handler to avoid leaking permits or losing reporting.

Design points:

1. `Semaphore` bounds in-flight requests by **pending completions**, not total upstream items.
2. `Phaser` lets the producer wait for all registered requests to finish before returning the summary.
3. `whenComplete` must **always release the permit and deregister**, whether the request succeeds or fails.
4. `permits.acquire()` and `pending.arriveAndAwaitAdvance()` are **blocking**: call them only on a dedicated coordinator thread, **never** inside a Driver callback or reactive event loop.
5. If interrupted, callers must manage unsubmitted events and shutdown; this skeleton does not replace a message broker or durable queue.
6. A small in-flight count does not guarantee small upstream buffers: sources and retry queues must also be bounded.

**Note:** this orchestration pattern is for **many independent queries**, not a CQL BATCH. When you need multi-row atomicity in one partition or eventual completion across partitions, choose the right technique instead of merely swapping batches for async loops.

## 18. Write ACKs, LWT, and wasApplied()

For a regular mutation:

```java
CompletionStage<AsyncResultSet> saved =
    session.executeAsync(insertBound);
```

When `saved` succeeds, the Driver received acknowledgment at the statement's consistency level. That **does not mean**:

- All replicas have converged.
- All related projection tables have been updated.
- No concurrent write with a higher timestamp occurred.
- A business uniqueness constraint was automatically enforced.

For **LWT/conditional mutations**, `AsyncResultSet.wasApplied()` tells whether the condition applied:

```sql
INSERT INTO orders_by_id (
    order_id, customer_id, state, total_minor
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

```java
CompletionStage<Boolean> created =
    session.executeAsync(
        conditionalInsert.bind(
            orderId, customerId, "NEW", amountMinor)
    ).thenApply(AsyncResultSet::wasApplied);
```

`true` means the conditional statement was applied; `false` means the condition was not satisfied (and current state may appear in the result). For **non-conditional** statements, `wasApplied()` normally returns `true`; **never use it to assert uniqueness or a conditional check that was never requested**.

LWT adds extra latency and requires proper serial consistency (`SERIAL`/`LOCAL_SERIAL`); it is not a default async write. Using `executeAsync` neither weakens nor strengthens LWT guarantees—it only changes how the client awaits the result.

## 19. Errors in Async Access: Timeout Does Not Mean Unwritten

Cassandra is distributed; when a client receives `WriteTimeoutException` or a network error, some replicas may already have received the mutation. Therefore:

| Stage Outcome | What Can Be Concluded? | What Must Not Be Concluded? |
|---|---|---|
| SELECT succeeds | Current page received at CL | All remaining pages have been fetched |
| Regular INSERT succeeds | Sufficient ACKs received at CL | All replicas and projections have converged |
| LWT succeeds, `wasApplied()=false` | Condition did not apply | Database/server failed merely because result is false |
| Completes with timeout error | Request not fully confirmed | Mutation definitely did not apply anywhere |
| Error fetching page N | Page N failed | Pages 1..N-1 were never read |
| Mapping callback throws | Processing stage may fail | CQL necessarily failed |
| Stage cancelled on client | Caller stops waiting for result | Server definitely aborted the mutation |

**Conditional retries:**

- For idempotent `INSERT`s with a stable primary key and fixed payload, retries can be designed more safely.
- For `counter = counter + 1`, retrying after a timeout can double-increment.
- For competing state updates, timestamps and LWT play distinct roles.
- With TTLs, a retried mutation can shift expiration times depending on query and timestamp/TTL policies.
- With external side effects (sending emails, charging payments), never retry the whole pipeline without an idempotency key or deduplication mechanism.

**Never use `exceptionally(err -> completedEmptyList())` to disguise timeouts as “no data”** if the API contract distinguishes errors from empty results.

## 20. CompletionException, Exception Chains, and Error Classification

Errors propagated through `CompletionStage` may be wrapped in `CompletionException`. When bridging to `CompletableFuture.join()` in a test or blocking-permitted boundary, callers also commonly receive `CompletionException`. Inspect the **root cause** systematically:

```java
import java.util.concurrent.CompletionException;

static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while (current instanceof CompletionException
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

In production applications, you may also need to handle `ExecutionException` (when calling `get()`), driver-specific errors like `AllNodesFailedException`, `ReadTimeoutException`, `WriteTimeoutException`, and Java validation/mapping exceptions.

Do not retry every `Throwable`. Distinguish:

- **InvalidQueryException** / invalid syntax, schema, or input: identical retries rarely help.
- **Timeout/unavailable**: may warrant retries, subject to idempotency, RF/CL, and cluster health.
- **Overloaded/too many requests**: apply backoff and tune concurrency/rate.
- **Mapping/codec exceptions**: fix code/schema; do not retry in a tight loop.
- **Callback failures**: may stem from application logic, not Cassandra.

If using the Driver's built-in retry policy, understand the precedence among policy, idempotence hints, execution profiles, and business-layer retries to avoid multi-layer retry storms.

## 21. Cancellation, Deadlines, and Session Lifecycle

`CompletionStage` has no `cancel()` method in its abstract interface. You can call `toCompletableFuture()` to obtain a `CompletableFuture`, yet **cancelling a client-side future does not mean Cassandra definitely stops the dispatched operation**.

```java
CompletableFuture<AsyncResultSet> future =
    session.executeAsync(bound).toCompletableFuture();

// Do not infer from future.cancel(true) that the server rolled back.
future.cancel(true);
```

Depending on the Driver implementation, cancel affects future completion more than server-side protocol abortion. Set request timeouts/deadlines and retry budgets, and design idempotent mutations where required.

### CqlSession Must Live Long Enough

Never open and close a session for each HTTP request:

```java
// Anti-pattern: creating a new session for a single query.
try (CqlSession s = CqlSession.builder().build()) {
    return s.executeAsync(statement);
}
```

That method closes the session before the async stage even has a chance to complete; moreover, creating sessions repeatedly is very expensive. In Spring Boot, use the framework-managed singleton `CqlSession`. In one-off CLI apps, close the session **only after all stages complete**.

`CqlSession` can be closed asynchronously via `closeAsync()` when managed manually, though closing while requests are in flight requires a proper drain/shutdown strategy. In Spring apps, let the container manage lifecycle.

## 22. Spring Data Cassandra: When to Use the Driver Directly?

In an application combining repositories, `CassandraTemplate`, and the Driver, define clear boundaries:

| Requirement | API to Consider |
|---|---|
| Routine entity CRUD with mapping and converters | `CassandraRepository` / `CassandraTemplate` |
| Mapped queries with `QueryOptions`/`Pageable` per version | Appropriate Repository or Template |
| Custom CQL requiring control over `CompletionStage<AsyncResultSet>` | `CqlSession.executeAsync` |
| End-to-end reactive streams and item-level backpressure | `ReactiveCassandraOperations`, `ReactiveCassandraTemplate` |
| Multi-mutation writes in the same partition with batch semantics | `CassandraBatchOperations` or `BatchStatement` |
| Controlling driver paging state, warnings, coordinator | Driver `AsyncResultSet`/`ExecutionInfo` |
| Entity mapping with specialized async performance | Consider reactive mapping or verified custom-mapped DAO |

Do not assume `CassandraTemplate` automatically wraps calls to return `CompletionStage` just because Driver 4.x sits underneath. Many traditional Template APIs are **imperative**. Conversely, using the Driver directly means taking responsibility for binding, codecs, mapping, and null/TTL/consistency handling that Spring Data may handle at higher layers.

### Example Service Using an Async DAO

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final OrderAsyncDao dao;

    public OrderReadService(OrderAsyncDao dao) {
        this.dao = dao;
    }

    public CompletionStage<List<OrderSummary>> recent(
            UUID authenticatedCustomerId,
            LocalDate month) {
        return dao.listRecent(authenticatedCustomerId, month);
    }
}
```

`OrderAsyncDao` is an application class implementing methods over `CqlSession`; the parameter name `authenticatedCustomerId` reminds us that **partition keys/tenants must come from an authorized context**, not unverified user input. Propagating `CompletionStage` up to an HTTP controller requires checking whether your web framework supports that return type and async lifecycle; never block with `join()` just “to make it work”.

## 23. QueryOptions in Driver vs. Spring Data: Page Size/CL/Timeout

At the Driver layer, configuring a statement:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BoundStatement bound = query.bind(customerId, month)
    .setPageSize(100)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofSeconds(3));

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(bound);
```

Three independent options:

- `pageSize`: target row count **per page**; not total LIMIT.
- `consistencyLevel`: number/scope of replicas required per request/page; consider RF and DC.
- `timeout`: driver-level request wait deadline; timeouts do not prove a mutation never reached the server.

In Spring Data Cassandra, `QueryOptions` is a Spring-layer class used to pass selected options down into supported APIs. **Do not confuse Spring's `QueryOptions` with Java Driver's `BoundStatement` options**; they belong to different packages/lifecycles and not every option applies identically across versions.

### Choosing Local DC

With RF=3 in `dc1`, `LOCAL_QUORUM` requires two replicas in the local DC; however, setting `local-datacenter` on the driver does not mean every request defaults to `LOCAL_QUORUM`. Inspect your actual execution profile/statement config.

For requests hitting a hot partition, raising CL can increase latency, while lowering CL will not solve the cost of scanning tombstones or wide partitions. Design primary keys carefully while matching consistency to business requirements.

## 24. AsyncResultSet and Observing Reads

`AsyncResultSet.getExecutionInfo()` exposes execution metadata such as coordinator, attempt counts, warnings, and paging state depending on API version. You can extract telemetry for metrics/traces:

```java
CompletionStage<Void> observed =
    session.executeAsync(bound)
        .thenAccept(rs -> {
            var info = rs.getExecutionInfo();
            recordCoordinator(info.getCoordinator());
            recordWarnings(info.getWarnings());
        });
```

`recordCoordinator`/`recordWarnings` are illustrative helpers and must be **lightweight** and non-throwing inside the callback. Calling a synchronous trace lookup like `getQueryTrace()` inside a driver I/O thread callback can block; use async APIs when needed and enable tracing selectively.

Useful metrics:

1. In-flight request count (and actual cap).
2. Latency p50/p95/p99 by query type, table, and page.
3. End-to-end completion time of a multi-page operation.
4. Pages fetched, rows returned, and bytes processed.
5. Timeouts, unavailable errors, retry counts, and speculative executions.
6. Driver request throttling/queue depth.
7. Hot partitions, tombstone scans, compaction backlog.
8. Mid-pagination abandonment rate.
9. Application-side callback/mapping errors.
10. Ratio of timeouts leading to retries vs. dead-letter/reconciliation.

Never log raw CQL bind values, paging tokens, or customer data in production debug logs. Paging tokens may need to be treated as sensitive query-context data.

## 25. Hands-On Testing: Single Page and Multiple Pages

Run these only on a **dedicated test keyspace**; never execute heavy load tests against production.

### Step 1 — Create Keyspace and Table

```sql
CREATE KEYSPACE IF NOT EXISTS async_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS async_lab.orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id DESC
);
```

`dc1` must match your lab environment's DC name; RF=1 is only for learning the API, not for testing quorum or failover. Never change RF or restart a production cluster for lab exercises.

### Step 2 — Seed at Least 12 Rows in One Partition

Generate 12 distinct order IDs for the same `customer_id` and `bucket_month` with ascending `placed_at` timestamps. You can use prepared INSERTs via the Java Driver to avoid long CQL scripts; ensure all 12 rows belong to **the same partition**.

### Step 3 — Query with Page Size 4

```java
BoundStatement select = prepared.bind(customerId, month)
    .setPageSize(4);

CompletionStage<AsyncResultSet> first =
    session.executeAsync(select);
```

When the first stage completes, read `currentPage()` and inspect `hasMorePages()`. Chain `fetchNextPage()` through a `thenCompose` helper until exhausted. Do not assert that every page always contains **exactly** 4 rows: page size is a hint, not an absolute guarantee.

### Step 4 — Separate Single-Page Read from Full Completion

Write two assertions/measurements:

- The first stage completes and the caller reads **only the first page**.
- The full stage in `collectPages(...)` completes only after all pages are processed.

Measure latencies for each separately. Concluding “the query read the entire partition” applies only to the second stage, not the first.

### Step 5 — Test a Single-Row Query

Create another table `orders_by_id` with primary key `order_id`, and verify `rs.one()` returns a row or `null`. Never assume a select by `customer_id + bucket_month` returns at most one row.

### Step 6 — Test a Throwing Callback

Have a mapping function intentionally throw `IllegalArgumentException`:

```java
CompletionStage<Integer> mapped =
    session.executeAsync(select)
        .thenApply(rs -> {
            throw new IllegalArgumentException("Simulated mapping error");
        });

mapped.whenComplete((value, error) -> {
    // Assert error != null in the test.
});
```

This error does not prove Cassandra failed; it originates in the application callback layer. Tests must observe the **post-mapping stage**, not only the stage returned directly by `executeAsync`.

### Step 7 — Test LWT Condition

Prepare an `INSERT ... IF NOT EXISTS` statement and invoke it twice with the same ID. The first call can yield `wasApplied()` true, and the second false once the row exists. Run this in the test keyspace rather than turning it into a normal write throughput benchmark.

### Step 8 — Test In-Flight Cap

Submit many INSERTs using the `Semaphore` code from section 17. Track in-flight counts and verify they never exceed K. A valid test must **await completion** and record failures rather than merely timing the submission `for` loop.

## 26. JUnit Skeleton for an Asynchronous DAO

Example integration test skeleton when Spring Boot provides a test `CqlSession` and DAO:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class AsyncOrderDaoIntegrationTest {

    @Test
    void readsAllPagesWithoutBlockingDriverCallback() throws Exception {
        // Setup: seed 12 rows in the same partition.
        // DAO uses pageSize=4 and a sufficiently large collection limit.

        List<OrderSummary> rows = dao.listRecent(customerId, month)
            .toCompletableFuture()
            .get(15, TimeUnit.SECONDS);

        assertEquals(12, rows.size());
    }
}
```

`dao`, `customerId`, `month`, and the seed fixture are components to implement. Calling `get(15, TimeUnit.SECONDS)` is **acceptable only on a test thread or synchronous boundary**, never inside a callback or driver I/O thread. The 15-second timeout is a lab example, not a production default.

### Cases to Include

| Case | Expectation |
|---|---|
| Query returns 0 rows | `one()` returns `null` or empty List per contract |
| Query returns 1 row | DTO mapping handles CQL types and nulls accurately |
| 12 rows, page size 4 | All 12 rows are traversed across page stages |
| Without calling `fetchNextPage()` | Only the current page is visible |
| Error on page 2 | Full pipeline stage fails/is recorded, never silently returning partial data |
| Error in mapper | Post-`thenApply` stage fails even though query stage succeeded |
| Improper blocking in callback | Code review/guard verifies no `execute()` or `join()` inside callbacks |
| LWT `wasApplied()` false | Distinguished from CQL errors |
| Concurrent writes to same key | Do not assume completion matches submission order |
| Cancel after dispatch | Do not assume server-side mutation rollback |
| In-flight cap K | Limit not exceeded; every completion releases a slot |
| Mismatched RF/CL | Unavailable/timeouts are handled, not turned into “no row” |
| Source interruption/shutdown | Outstanding outcomes are drained or persisted for replay |

Do not use RF=1 tests to prove `LOCAL_QUORUM` behavior under replica failure or multi-DC convergence.

## 27. Common Design Mistakes

| Mistake | Why It Is Dangerous | Right Approach |
|---|---|---|
| Calling `executeAsync` and discarding the stage | Completions or failures go unobserved | Return/compose/observe the stage |
| Iterating `currentPage()` as if it were all rows | Drops subsequent pages | `hasMorePages()` + `fetchNextPage()` |
| Using `thenApply` for a stage-returning method | Nested stages, awkward for callers | `thenCompose` |
| Calling `session.execute()` inside a callback | Can block driver I/O threads/deadlock | Use `executeAsync` and compose |
| Calling `join()` inside a callback | Holds driver thread waiting for I/O | Chain stages continuously |
| Heavy CPU work in callbacks | Reduces throughput, spikes p99 | `thenApplyAsync` + bounded executor |
| Unbounded `all()` / large `List` | OOM and memory spikes | Page on demand, enforce `maxRows`, or stream |
| Using `setPageSize(20)` thinking it is `LIMIT 20` | Returns more data than expected | CQL `LIMIT` or contract-enforced `maxRows` |
| Firing 1 million futures simultaneously | Overloads queues/pending limits | In-flight cap + backpressure |
| Having an in-flight cap with an unbounded upstream queue | Still risks OOM | Bounded queue/durable source |
| Retrying counters after timeout | Can double-increment | Proper idempotency/dedup |
| Converting DB errors into `Optional.empty` | Mistakes outages for 404 | Distinguish errors from not-found |
| Assuming cancelling a future rolls back | Server may have already written | Deadlines + reconciliation |
| Closing session before stages finish | Query errors/cleanup races | Long-lived session, drain on shutdown |
| Using paging tokens without tenant checks | Data leakage / cross-tenant reads | Bind tokens to query/auth context |
| Thinking async fixes hot partitions | Only increases parallel hits to same key | Redesign partition/bucket/shard |
| Calling `wasApplied` to assert unique normal inserts | Lacks conditional semantics | `IF NOT EXISTS` when LWT is needed |
| Measuring created stages as throughput | Fails to measure real ACKs | Measure completed ops/sec, latency, errors |

## 28. Pre-Production Async DAO Checklist

1. **Query-driven design:** Does SELECT supply the full partition key and proper clustering restrictions?
2. **Right API:** Are you using `CqlSession.executeAsync` rather than wrapping sync `execute` in a thread pool?
3. **Prepared statements:** Prepared once, with bind values matching CQL types?
4. **Stage lifecycle:** Is every stage returned/awaited at boundaries or properly observed for errors?
5. **Paging:** Do you treat `currentPage` as a single page and explicitly fetch subsequent pages when needed?
6. **Total volume:** Are `maxRows`, `LIMIT`, continuation, or streaming in place to prevent unbounded memory retention?
7. **Threading:** No blocking inside callbacks, and heavy CPU work offloaded appropriately?
8. **Executor:** Bounded threads and queues, never creating pools per request?
9. **Bounded concurrency:** In-flight limit enforced, with permits released even on failure?
10. **Upstream backpressure:** Are sources/queues bounded or durable?
11. **Ordering:** Are concurrent mutations to the same cell serialized or guarded by LWT when needed?
12. **Timeouts:** Request timeouts and overall operation deadlines set; per-page errors propagated?
13. **Retries:** Idempotent operations distinguished from counters/LWT, avoiding retry storms?
14. **Cancellation:** Never relying on future cancellation as transactional rollback?
15. **Consistency/RF:** Do CL, local DC, replication, and failover satisfy requirements?
16. **Entity mapping:** When using the Driver directly, are row mappers, codecs, nulls, and timestamps tested?
17. **Security:** Positional/named bind markers for values, tenant authorization, and protected paging tokens?
18. **Observability:** Metrics for p95/p99 latency, pages, in-flight counts, throttling, failures, and warnings?
19. **Shutdown:** Lifecycle-managed session, outstanding requests drained/replayed?
20. **Integration tests:** Covering 0/1/multi-page reads, later-page errors, mapper failures, and cancellation?
21. **Data quality:** Paging not treated as a snapshot; TTLs and concurrent writes accounted for?
22. **SLOs:** Benchmarking **acknowledged** throughput and memory, not merely submission rate?

**Conclusion:** In Java Driver 4.x, `CompletionStage` is the vehicle for **composing asynchronous steps and propagating errors**, while `AsyncResultSet` is the **result of a single page** processed via `currentPage()`, `hasMorePages()`, and `fetchNextPage()`. A well-built application never blocks driver callbacks, never ignores stage errors, never fires unbounded requests, and never accumulates multi-page results unboundedly in RAM. With Spring Data Cassandra, pick Driver async when you need fine-grained control over CQL/paging/metadata, or use repositories/templates/reactive operations when higher-level mapping and backpressure fit better. **Regardless of API choice, partition keys, consistency, paging, retries, authorization, and cluster operations still determine correctness and performance.**

## References

- [Apache Cassandra Java Driver 4 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.1/core/async/): `CompletionStage`, callback threading, and error handling.
- [Apache Cassandra Java Driver 4 — Paging](https://apache.github.io/cassandra-java-driver/4.18.1/core/paging/): `AsyncResultSet`, `currentPage`, `fetchNextPage`, and paging state.
- [Apache Cassandra Java Driver 4 — AsyncResultSet API](https://apache.github.io/cassandra-java-driver/4.18.1/api/com/datastax/oss/driver/api/core/cql/AsyncResultSet.html): asynchronous query result interface.
- [Apache Cassandra Java Driver 4 — AsyncPagingIterable API](https://apache.github.io/cassandra-java-driver/4.18.1/api/com/datastax/oss/driver/api/core/AsyncPagingIterable.html): page iteration, `one`, and `remaining`.
- [Apache Cassandra Java Driver 4 — Request Throttling](https://apache.github.io/cassandra-java-driver/4.18.1/core/throttling/): request throttling and queue limits.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven table and primary key design.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): entity mapping, queries, and CRUD.
- [Spring Data Cassandra — Reactive Support](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra.html): reactive operations and streaming model.
- [Java SE — CompletionStage](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletionStage.html): `thenApply`, `thenCompose`, `handle`, `whenComplete`.
