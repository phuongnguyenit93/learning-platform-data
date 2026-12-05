# Identifying Legacy Driver or Asynchronous API Examples

While learning **SPRING_DATA_CASSANDRA**, you may encounter two code snippets querying Apache Cassandra that use completely different APIs. Legacy examples use `com.datastax.driver.core.Session`, `ResultSetFuture`, and Guava callbacks; modern examples use `CqlSession`, `CompletionStage`, or Spring Data's `ReactiveCassandraRepository`. Copying an example from a different generation into a modern project can trigger immediate import/compile failures—or worse, compile and run while blocking threads, fetching unbounded pages, or mishandling timeouts.

This lesson belongs to the **Evolution and Migration** chapter. Its goal is to **spot signatures of legacy Java Driver and asynchronous APIs**, distinguish *driver* changes from *Spring Data Cassandra* changes, and know how to cross-check and migrate examples. Everything is framed within distributed data access: entity mapping, repositories, `CassandraTemplate`, CQL, partition keys, consistency, paging, and performance.

> **Version note:** "Cassandra 3.x/4.x" (server version) and "Java Driver 3.x/4.x" (client library) are **two distinct axes**. In this lesson, `4.x` primarily refers to the **Java Driver generation**; driver selection must match your Spring Data version, actual dependencies, and project compatibility matrix. APIs/packages may differ in newer distributions or driver generations.

## 1. Why Identify the API Generation Before Reading an Example?

Suppose a service needs to fetch a customer's order history over a time window. The backing table might look like:

```sql
CREATE TABLE shop.orders_by_customer (
    customer_id uuid,
    placed_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
```

With this design, `customer_id` is the partition key; `placed_at` and `order_id` are clustering columns. A proper query targets the partition and bounds the range where needed:

```sql
SELECT order_id, placed_at, status
FROM shop.orders_by_customer
WHERE customer_id = ?
  AND placed_at >= ?
  AND placed_at < ?;
```

The `?` placeholders are bind markers for prepared/bound statements, not literals to run verbatim in `cqlsh`.

**The CQL can be identical while the Java API is completely different.** Result retrieval syntax, setting page sizes, future types, consistency configuration, and session lifecycle all depend on the library in use. Therefore, the first step when encountering a snippet on a blog or forum is identifying its generation and abstraction layer.

## 2. Quick Identification Table: Driver 3.x vs. Driver 4.x Signatures

| Clue in Example | Java Driver 3.x Generation | Java Driver 4.x Generation (`com.datastax.oss.driver` line) |
| --- | --- | --- |
| Primary package | `com.datastax.driver.core.*` | `com.datastax.oss.driver.api.*` |
| Entry point | `Cluster`, `Session` | `CqlSession` |
| Opening connection | `Cluster.builder().addContactPoint(...).build()` then `cluster.connect()` | `CqlSession.builder().build()` with appropriate driver config |
| Synchronous read | `Session.execute(...)` returning `ResultSet` | `CqlSession.execute(...)` returning `ResultSet` from the new package |
| Asynchronous read | `Session.executeAsync(...)` returning `ResultSetFuture` | `CqlSession.executeAsync(...)` returning `CompletionStage<AsyncResultSet>` |
| Attaching callbacks | `ListenableFuture` / `FutureCallback` / Guava | `thenApply`, `thenCompose`, `whenComplete` on `CompletionStage` |
| Async results / paging | `ResultSetFuture`, `ResultSet`; `fetchMoreResults()` API | `AsyncResultSet.currentPage()`, `hasMorePages()`, `fetchNextPage()` |
| Statements, consistency | `Statement` and `ConsistencyLevel` in `driver.core` | `Statement` and `DefaultConsistencyLevel` in new API packages |
| Driver object mapper | `MappingManager` / `com.datastax.driver.mapping.Mapper` | Mapper API/code generation under `com.datastax.oss.driver.api.mapper.*` when using the mapper extension |
| Common Maven/Gradle dependency | `com.datastax.cassandra:cassandra-driver-core` | `com.datastax.oss:java-driver-core` |

This table is solely for **recognizing signatures**, not advice to force the newest version. When a project uses a platform-managed driver, a fork, or a differently namespaced release, trust your project's **dependency tree and actual imports**. A bare `Session` or `ResultSet` name alone is ambiguous because multiple libraries share those class names.

### 2.1. Code Pattern Unmistakably Legacy Style

```java
import com.datastax.driver.core.Cluster;
import com.datastax.driver.core.Session;
import com.datastax.driver.core.ResultSetFuture;

Cluster cluster = Cluster.builder()
        .addContactPoint("127.0.0.1")
        .build();

Session session = cluster.connect("shop");

ResultSetFuture future = session.executeAsync(
        "SELECT order_id FROM orders_by_customer WHERE customer_id = "
                + "00000000-0000-0000-0000-000000000001");
```

The telltale clues are **`com.datastax.driver.core` + `Cluster` + `ResultSetFuture`**. This snippet only illustrates API recognition: in real apps, never open a cluster/session per request, never concatenate input values into CQL, and manage resources, secrets, and TLS explicitly.

### 2.2. Code Pattern Driver 4.x Style

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.concurrent.CompletionStage;

// Assumes CqlSession was created and lifecycle-managed by the application earlier.
CompletionStage<AsyncResultSet> stage = session.executeAsync(
        SimpleStatement.newInstance(
                "SELECT order_id FROM shop.orders_by_customer "
              + "WHERE customer_id = ?",
                customerId));
```

In this generation, `executeAsync` **completes once the first result page arrives**; it does not mean every row across all pages is already in memory. `AsyncResultSet` and `CompletionStage` are two key indicators.

## 3. Spotting Legacy Async APIs: A Future Does Not Mean Non-Blocking

Driver 3.x snippets commonly use `ResultSetFuture`, extending Guava's future mechanism:

```java
import com.datastax.driver.core.ResultSet;
import com.datastax.driver.core.ResultSetFuture;
import com.google.common.util.concurrent.FutureCallback;
import com.google.common.util.concurrent.Futures;
import java.util.concurrent.Executor;

ResultSetFuture future = oldSession.executeAsync(oldStatement);

Futures.addCallback(future, new FutureCallback<ResultSet>() {
    @Override
    public void onSuccess(ResultSet rows) {
        // Process results once the future completes.
    }

    @Override
    public void onFailure(Throwable error) {
        // Handle error.
    }
}, callbackExecutor);
```

This example is **Driver 3.x + Guava** style; `oldSession`, `oldStatement`, and `callbackExecutor` are assumed already configured. Guava callback APIs also vary in signature across Guava versions; never mix code across Guava generations blindly.

A variant that looks async yet blocks:

```java
ResultSetFuture future = oldSession.executeAsync(oldStatement);

// get() blocks until completion; calling it on an HTTP thread blocks that thread.
ResultSet result = future.get();
```

`executeAsync()` does not automatically make the entire processing flow non-blocking. Calling `get()`, `getUninterruptibly()`, or potentially blocking page reads still ties up threads waiting on Cassandra. With legacy drivers, also avoid running heavy work inside callbacks on sensitive driver I/O threads; offload CPU/memory-intensive work to a bounded, monitored executor.

### 3.1. Shifting to CompletionStage Thinking

In Driver 4.x, an execution returns `CompletionStage<AsyncResultSet>` and composes processing steps:

```java
CompletionStage<Integer> numberOfRowsOnFirstPage =
    session.executeAsync(statement)
        .thenApply(page -> {
            int count = 0;
            for (Row ignored : page.currentPage()) {
                count++;
            }
            return count;
        });
```

`session` and `statement` are prepared beforehand; `Row` is `com.datastax.oss.driver.api.core.cql.Row`. This snippet **counts only rows on the first page**, not total rows across the entire query.

- `thenApply`: transforms the available result of a stage.
- `thenCompose`: chains another asynchronous operation, such as `fetchNextPage()`.
- `whenComplete`: observes outcome/errors; avoid blocking or heavy work on the stage completion thread.
- `toCompletableFuture().join()` or `get()`: turns the operation back into synchronous waiting; should not appear in handlers intended to be non-blocking.

Never convert every `ListenableFuture` to `CompletableFuture` via mechanical search-and-replace while ignoring completion flow, cancellation, timeout management, and paging semantics.

## 4. The Biggest Difference Lies in Paging Handling

Cassandra can return results across multiple pages. **Driver 3.x** and **Driver 4.x** advance through pages differently, and their APIs cannot be swapped merely by changing imports.

### 4.1. Driver 3.x: ResultSet Can Fetch Subsequent Pages During Iteration

In many legacy examples:

```java
ResultSetFuture resultFuture = oldSession.executeAsync(oldStatement);
ResultSet rs = resultFuture.getUninterruptibly();

for (Row row : rs) {
    process(row);
}
```

This snippet can mislead readers into thinking "async + for-each" is non-blocking. In fact, `getUninterruptibly()` already blocked for the first page; iterating `ResultSet` across unfetched rows triggers synchronous network page fetches and blocks on I/O. In latency-bounded APIs, **iterating every row** can also burn unexpected CPU, memory, and request counts. Driver 3.x offers APIs like `getAvailableWithoutFetching()` and `fetchMoreResults()`, which still require careful version- and timing-aware usage.

### 4.2. Driver 4.x: Current Page and Next Page Are Explicit

```java
CompletionStage<AsyncResultSet> firstPage = session.executeAsync(statement);

CompletionStage<AsyncResultSet> secondPageIfAny =
    firstPage.thenCompose(page -> {
        for (Row row : page.currentPage()) {
            process(row);
        }
        return page.hasMorePages()
                ? page.fetchNextPage()
                : CompletableFuture.completedFuture(page);
    });
```

This example **only illustrates fetching at most one extra page**; the no-more-pages branch returns the existing page without re-processing its rows. `CompletableFuture` here is from `java.util.concurrent`. Real implementations need a per-page handler bounding page counts, data volume, concurrency, and termination conditions. Never recursively collect all pages into a single `List` when an endpoint needs only one page.

Special precautions when migrating:

1. `currentPage()` returns rows on the **current page**, not all remaining rows of the query.
2. `hasMorePages()` and `fetchNextPage()` control fetching the next network page; they do not replace cursor-based HTTP API pagination.
3. Page size and row limit are distinct: `page size/fetch size` controls chunking, whereas `LIMIT` caps logical results.
4. Paging states must be used with the **exact same query and matching bind values**; never pass tenant A's state to read tenant B.
5. When an API aggregates lists across multiple partitions/buckets/shards, Cassandra does not merge them into a global order; page consistency and sorting belong to the service.
6. Raising page size does not fix oversized partitions or hot partition keys; measure read latency, partition count, and replica load.

## 5. Spring Data Cassandra Is a Different API Layer from Direct Driver Calls

A common mistaken question: "Our project uses Spring Data Cassandra—should we replace `ResultSetFuture` with `ReactiveCassandraRepository`?" First distinguish **the access models**.

| Usage Model | Example | Characteristics |
| --- | --- | --- |
| Direct driver, imperative | `CqlSession.execute(...)` | Explicit CQL/statement control; calls can block. |
| Direct driver, async | `CqlSession.executeAsync(...)` | Returns `CompletionStage<AsyncResultSet>`; caller manages results and pages explicitly. |
| Spring Data imperative | `CassandraRepository`, `CassandraTemplate` | Entity mapping, converters, query abstraction, methods typically return objects/collections; verify blocking characteristics. |
| Spring Data reactive | `ReactiveCassandraRepository`, `ReactiveCassandraTemplate` | Reactor `Mono`/`Flux` APIs; subscription and backpressure control, yet requires matching driver/module and avoiding blocking inside pipelines. |

APIs containing **Async** from older Spring Data Cassandra articles may belong to earlier generations that changed or are no longer recommended in current lines. Seeing `AsyncCassandraTemplate`, `AsyncCassandraOperations`, or `ListenableFuture` in a guide is a signal to **check the exact documentation of your running Spring Data release train**, never assuming the class still exists in newer dependencies.

Do not confuse Spring's `@Async` with an async driver: an `@Async` method can run **blocking** code on a thread pool and return `CompletableFuture`. That avoids blocking the caller thread yet **still ties up a worker thread waiting on I/O**. Likewise, reactive stacks lose their benefit if you call `block()` on an event loop.

### 5.1. Entity-Mapped Repositories Do Not Change CQL Rules

Imperative Spring Data repository example, assuming `OrderByCustomer` and key `OrderKey` are mapped properly:

```java
public interface OrderRepository
        extends CassandraRepository<OrderByCustomer, OrderKey> {

    @Query("SELECT * FROM orders_by_customer "
         + "WHERE customer_id = ?0 "
         + "AND placed_at >= ?1 AND placed_at < ?2")
    List<OrderByCustomer> findInRange(
            UUID customerId, Instant fromInclusive, Instant toExclusive);
}
```

`@Query` syntax and parameter binding belong to Spring Data Cassandra; the query must still respect partition key `customer_id` and clustering column `placed_at`. Issuing a mis-keyed query via a repository or reactive interface will not make Cassandra accept it.

In reactive Spring Data, the return type can be:

```java
public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderByCustomer, OrderKey> {

    @Query("SELECT * FROM orders_by_customer "
         + "WHERE customer_id = ?0 "
         + "AND placed_at >= ?1 AND placed_at < ?2")
    Flux<OrderByCustomer> findInRange(
            UUID customerId, Instant fromInclusive, Instant toExclusive);
}
```

`Flux` is `reactor.core.publisher.Flux`. With a compatible Spring Data line, Spring handles mapping `Row` to entities; however, **seeing `Flux` does not imply the query is page-bounded, never blocks downstream, or uses optimal partitioning**. Inspect subscription behavior, consumers, backpressure, timeouts, and data volume.

### 5.2. Is CassandraTemplate an Async API?

`CassandraTemplate` is an imperative API in Spring Data Cassandra. Calling:

```java
List<OrderByCustomer> rows =
    cassandraTemplate.select(query, OrderByCustomer.class);
```

must not be considered non-blocking simply because the underlying driver has `executeAsync`. When a reactive model is needed, use `ReactiveCassandraTemplate` or a reactive repository suited to your version and architecture; never "migrate" by wrapping `CassandraTemplate.select()` inside `Mono.just(...)`, because the blocking call already executes when constructing the `Mono`.

## 6. How to Migrate a Driver 3.x Example to Driver 4.x

Migrate by **behavior** rather than mechanically renaming classes.

### 6.1. Driver 3.x Example Using a Prepared Statement

```java
// Legacy imports: com.datastax.driver.core.*
PreparedStatement prepared = oldSession.prepare(
    "SELECT order_id, status FROM shop.orders_by_customer "
  + "WHERE customer_id = ?");

BoundStatement bound = prepared.bind(customerId);
ResultSetFuture future = oldSession.executeAsync(bound);

// Do not copy the get()/for-each pattern verbatim into async 4.x.
```

Here, `oldSession` is Driver 3.x, and `PreparedStatement`/`BoundStatement`/`ResultSetFuture` come from the legacy package. `customerId` is a `UUID`.

### 6.2. Equivalent Driver 4.x Example

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

// session: CqlSession whose lifecycle is managed by the application.
// Illustrates preparing once; in production, reuse prepared statements.
PreparedStatement prepared = session.prepare(
    "SELECT order_id, status FROM shop.orders_by_customer "
  + "WHERE customer_id = ?");

BoundStatement bound = prepared.bind(customerId);

CompletionStage<List<UUID>> orderIdsOnFirstPage =
    session.executeAsync(bound)
        .thenApply(page -> {
            List<UUID> ids = new ArrayList<>();
            for (Row row : page.currentPage()) {
                ids.add(row.getUuid("order_id"));
            }
            return ids;
        });
```

The result is **`CompletionStage<List<UUID>>` for the first page**; if the API requires multiple pages, add an explicit paging strategy. Keep `prepare` at initialization/reuse scope rather than re-preparing on every request. The variable `session` differs from legacy `Session`: its type is `CqlSession`.

When blog snippets omit imports and show only class names, inspect dependencies and your IDE before copying. `Row`, `ResultSet`, and `PreparedStatement` share names across generations yet **differ in packages, APIs, and data models**, so never rely blindly on auto-imports.

### 6.3. Deliberately Migrating Consistency, Retry, and Timeout APIs

Legacy snippets often show:

```java
// Driver 3.x: ConsistencyLevel comes from com.datastax.driver.core.
oldStatement.setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM);
```

Driver 4.x uses a different configuration system and consistency type, depending on statement API:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement withConsistency =
    bound.setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

In the 4.x API, statements are generally **immutable**: `setConsistencyLevel(...)` returns a new statement instance, so you must execute the **returned value**. Calling the setter and discarding the return value leaves the query running with the old setting. Depending on statement type, consistency may also come from driver config; check configuration precedence rules for your version.

Never assume legacy driver timeout/retry policies carry over unchanged. Verify per-statement idempotence, read/write timeouts, request timeouts, local datacenter configuration, and uncertain write outcomes on timeouts. For LWT, explicitly check `[applied]`; changing Java APIs does not alter Cassandra's distributed behavior.

## 7. Process for Identifying Legacy Examples in a Project

When encountering an apparently incompatible snippet, follow these steps:

1. **Inspect actual dependencies:** examine the dependency tree for `cassandra-driver-core` / `java-driver-core`, Spring Data Cassandra version, Java version, and platform driver management. Never guess from the Cassandra server version.
2. **Check imports first:** `com.datastax.driver.core.*`, `ResultSetFuture`, Guava callbacks, and `Cluster` signal 3.x; `com.datastax.oss.driver.api.*`, `CqlSession`, and `AsyncResultSet` signal 4.x.
3. **Identify the abstraction:** does the code use the driver directly, Spring Data imperative, or Spring Data reactive? Projects can mix layers; avoid rewriting everything when only one query path needs fixing.
4. **Inspect return signatures:** `ResultSetFuture` differs from `CompletionStage<AsyncResultSet>` and `Flux<Entity>`. Clarify who is responsible for fetching pages, mapping rows to entities, and handling errors.
5. **Find blocking points:** look for `get()`, `getUninterruptibly()`, `join()`, `block()`, loops consuming every page, or `CassandraTemplate` calls inside an event loop.
6. **Cross-check CQL/schema:** queries must still respect partition/clustering keys and CQL types; upgrading drivers never legitimizes `ALLOW FILTERING`, invalid `ORDER BY`, or multi-partition scans.
7. **Specify paging/consistency/timeout bounds:** compare behavior under large datasets, slow nodes, unavailable replicas, and the final page.
8. **Migrate one call path at a time:** update imports, APIs, configs, and error handling within a testable flow rather than bulk-replacing an entire repository.

Quick diagnostic checklist for code snippets:

| Seen in Example | Question to Ask |
| --- | --- |
| `new Cluster.Builder()` / `cluster.connect()` | Is this Java Driver 3.x? Which driver is actually in dependencies? |
| `ResultSetFuture` / `ListenableFuture` | Who waits on the result? Could callbacks block driver threads? |
| `getUninterruptibly()` | Which thread is being blocked? Does iteration accidentally fetch extra pages? |
| `CqlSession.executeAsync()` | Are `currentPage()` and `fetchNextPage()` handled properly? |
| `AsyncCassandraTemplate` from an old post | Does that class exist in the active Spring Data release train? |
| `Flux` with `block()` | Does this break the reactive chain and stall threads? |
| `Session` without imports | Which driver's session is it—or another framework's session altogether? |
| `SimpleStatement` / `BoundStatement` | Which package do they belong to, and are they immutable? |

## 8. Common Post-Migration Bugs

| Symptom | Likely Cause | Remediation |
| --- | --- | --- |
| `Cannot resolve symbol Cluster/ResultSetFuture` | Driver upgraded while source still imports 3.x. | Switch to `CqlSession`/`CompletionStage` and adapt logic; do not re-add legacy driver just to compile. |
| `ClassCastException` / API mismatch on `Row`, `PreparedStatement` | Mixed packages or dependency conflict. | Inspect dependency tree and imports; remove duplicate driver versions via dependency management. |
| Async API is just as slow as sync | `join/get/block`, heavy callbacks, or blocking template inside reactive chain. | Trace threads and measure wait times; make end-to-end async or isolate blocking intentionally. |
| API returns incomplete data | Consumes only `currentPage()` assuming all pages arrived. | Design explicit paging, check `hasMorePages()`, and bound fetches. |
| Sudden memory spike | Collecting all pages into a giant collection. | Return page-by-page/cursors; cap page size and per-endpoint total rows. |
| Consistency behaves unexpectedly | Discarded return value from immutable setter or overridden config. | Check immutable API/config precedence and verify executed settings. |
| Exception mapping mismatches | Exception packages and translation behavior changed. | Classify by root cause and operation; update Spring Data/driver error handlers. |
| Duplicate writes after timeout | Retrying non-idempotent operations on ambiguous write outcomes. | Introduce idempotency keys, reconciliation, and business-aware retry policies. |
| Queries still time out on new driver | Oversized partitions, hot keys, excessive pages, or heavy consistency. | Profile cluster, queries, and partitions; fix data model rather than merely raising timeouts. |

**Never automatically map every Cassandra error to HTTP `400`.** Mis-keyed queries or mapping errors are usually server-side bugs. Return safe messages to clients while logging request ID, operation, and error class without leaking CQL or bound values.

## 9. Testing Behavior When Switching Asynchronous APIs

Replacing Driver 3.x with 4.x or moving from imperative to reactive requires verifying more than a green build. Focus on differences that risk data loss, thread blocking, or latency shifts.

### 9.1. Recommended Verification Scenarios

| Scenario | What Must Be Proven |
| --- | --- |
| Single partition, under one page | All rows received in clustering order with right Java/CQL types. |
| Single partition, multiple pages | Zero dropped or duplicated rows; fetches next page intentionally without over-fetching. |
| Zero rows | Returns empty list / `Mono.empty()` per contract, not treated as a driver error. |
| Wrong partition key or UUID type in CQL | Error is classified properly; never swallowed by callbacks or wrappers. |
| Slow replica or timeout | Stage/reactive pipeline fails cleanly on the error path without hanging requests; retries do not duplicate writes. |
| Slow consumer | Does not buffer unbounded pages into memory; backpressure or fetch caps work. |
| Request cancellation | Verify API-specific lifecycle/cancellation; never assume cancelling a stage cancels work already dispatched to Cassandra. |
| High concurrent load | Measure request p95/p99, thread pools, connections, pending requests, and timeout rates. |
| Configured consistency/paging | Verify actual executed statements carry expected consistency, page size, and keyspace. |

### 9.2. Measuring Migration Impact Accurately

Version upgrades can alter connection pooling, retries, request execution, metrics, and tracing. Measure before and after under comparable load:

- Throughput and p50/p95/p99 latency for reads/writes on primary queries.
- CQL requests and pages per HTTP request; number of partitions hit.
- Thread utilization, CPU, heap, GC, backpressure, and queued stages.
- Read/write timeouts, unavailable errors, retry counts, and post-timeout write outcomes.
- Effects of partition size, hot keys, consistency levels, and local datacenter routing.

Never claim "non-blocking is faster" simply because a method returns `CompletionStage` or `Flux`. Scalability still depends on zero downstream blocking, bounded concurrency, bounded page fetches, and Cassandra cluster behavior.

## 10. Practice Scenario: A Snippet from an Old Blog Post

You find the following snippet and plan to drop it into a current Spring Data Cassandra service:

```java
ResultSetFuture future = session.executeAsync(statement);
ResultSet rs = future.getUninterruptibly();

for (Row row : rs) {
    response.add(row.getUUID("order_id"));
}
```

**Signature analysis:**

1. `ResultSetFuture`, `getUninterruptibly()`, `row.getUUID(...)`, and `Session` match **Java Driver 3.x** conventions.
2. The snippet calls `executeAsync()` and immediately blocks on `getUninterruptibly()`.
3. The loop can silently fetch multiple pages; `response` can grow unboundedly on large results.
4. If the service already uses Driver 4.x `CqlSession`, those types and methods cannot simply be copied and import-fixed.
5. If the application uses Spring Data repositories, check whether direct driver access is even warranted or whether a repository query/entity mapping already exists; switching abstraction layers unnecessarily adds noise.

**Action plan:** inspect the dependency tree; keep CQL aligned with the partition key; choose `CqlSession.executeAsync(...)` handling `AsyncResultSet.currentPage()`/`fetchNextPage()`, or use a repository/reactive template where appropriate; cap rows/pages; and add tests for paging, timeouts, consistency, and concurrent load. Never declare migration finished just because compiler errors disappear.

## Key Takeaways

- `com.datastax.driver.core.Cluster/Session/ResultSetFuture` paired with Guava callbacks are classic signatures of **Java Driver 3.x**.
- `com.datastax.oss.driver.api.core.CqlSession`, `CompletionStage<AsyncResultSet>`, and `currentPage()/fetchNextPage()` characterize **Driver 4.x** in its corresponding package line.
- **Spring Data Cassandra** (repositories/`CassandraTemplate`/reactive APIs) is a distinct abstraction layer; never conflate `@Async`, `CompletableFuture`, and end-to-end non-blocking execution.
- During migration, review **paging, blocking, consistency, retries, exception handling, session lifecycle, and entity mapping** beyond imports alone.
- CQL must still respect **partition keys**, real load, and distributed architecture; upgrading drivers never cures hot partitions, expensive filtering queries, or data bugs.
