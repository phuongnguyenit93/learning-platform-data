# Managing Resources When Streaming Data

When a query returns hundreds of thousands or millions of rows, an application may want to **read and process one row or one batch of rows at a time** instead of loading the entire result into memory. This approach is commonly called *streaming query results*. However, simply looping with `ResultSet.next()` or using Java's `Stream<T>` type **is not enough to prove data is being fetched incrementally from the database**: the driver, DBMS, fetch configuration, and transaction boundaries determine how data is actually transferred and buffered in memory.

More importantly, an unconsumed result stream usually depends on **an open database connection, statement, cursor, transaction, and server-side resources**. If the stream is returned outside the resource-ownership scope, left unclosed on exceptions, or kept open during slow network calls, the system can exhaust the connection pool, hold snapshots/locks too long, and stall other requests.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within the scope of learning durable data persistence, schemas, queries, indexes, transactions, isolation, and concurrency control, this is an essential skill when designing **Java persistence boundaries**: controlling resource lifetimes, handling I/O errors, reducing memory consumption, and keeping the system stable. Examples focus on JDBC and PostgreSQL; fetch/cursor behavior must be verified against your actual driver, DBMS, and framework.

## 1. Where Do Full Loading and Streaming Differ?

Suppose an application exports a report from the `orders` table:

```sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    status       TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_orders_status_id ON orders (status, id);
```

If a `List<Order>` holds every result, memory usage grows with **total row count**; a large report easily triggers heavy object allocations or `OutOfMemoryError`:

```java
List<Order> allOrders = repository.findAll();
for (Order order : allOrders) {
    process(order);
}
```

With streaming processing, the application consumes results as they are fetched:

```text
Database ──> driver / fetch batch ──> ResultSet.next() ──> process one row
     ^                 |                                      |
     |            bounded buffer                       result written/sent out
     +──── connection, transaction, and cursor stay alive during read ─────+
```

The **potential benefit** is bounding memory used for rows on the Java side and avoiding waiting for all data before starting processing. The **trade-off** is that the connection and related resources may be held for the entire duration of result consumption. If each row takes long to process, the stream can prolong the transaction and reduce connections left in the pool.

Distinguish three concepts:

| Concept | Meaning | What cannot be inferred |
|---|---|---|
| **Iterating results** | Calling `ResultSet.next()` row by row | That the driver definitely does not already buffer the full result |
| **Batched fetch / cursor** | Driver pulls results incrementally per config and DBMS capabilities | That the server uses constant memory or the query avoids sorting/hashing |
| **Java `Stream<T>`** | Lazy/stream-style element consumption API | That JDBC resources auto-close or data is actually fetched incrementally |

Do not confuse **API-level streaming** with **end-to-end streaming** from DB to consumer. An ORM may return `Stream<T>` while having already materialized the data; a JDBC driver may expose a sequential `ResultSet` while having loaded many rows into client memory. Verify behavior in a real environment.

## 2. Who Owns `Connection`, `Statement`, `ResultSet`, and the Stream?

In JDBC, a query typically creates a dependency chain:

```mermaid
flowchart TD
    A[DataSource / connection pool] --> B[Borrowed Connection]
    B --> C[Transaction if present]
    B --> D[PreparedStatement]
    D --> E[ResultSet / cursor]
    E --> F[Read each row or LOB stream]
    F --> G[Consumer processes]
    G --> H[Close ResultSet]
    H --> I[Close Statement]
    I --> J[Commit/Rollback as appropriate]
    J --> K[Close Connection / return to pool]
```

Every resource must have a **clear owner** and a bounded usage scope. A practical model:

| Resource | What is it used for? | Appropriate lifetime | Risk if left open |
|---|---|---|---|
| `Connection` | DB session, participates in transaction | Within a well-defined unit of DB work | Pool exhaustion, dangling transactions, unable to serve new requests |
| `PreparedStatement` | Executes query and holds fetch/timeout settings | From preparation until result reading finishes | Holds driver or server-side resources/handles |
| `ResultSet` | Traverses returned rows, may represent a cursor | Only within result-consumption scope | Unreleased cursor/statement/connection |
| LOB `InputStream`/`Reader` | Reads large binary or text column data | While the row and `ResultSet` remain valid | Truncated reads, resource growth, using invalidated stream |
| ORM `Stream<T>` | Streams entities/DTOs | Consumed and closed within active transaction | Relies on expired persistence context/cursor |

**`Connection.close()` on a pooled connection** usually returns the logical connection to the pool rather than closing the physical socket. Do not skip `close()` because of that: if not returned, the pool still considers it borrowed. Use the same connection for statements belonging to the same transaction, and avoid passing connections/`ResultSet` across multiple threads since JDBC has no universal contract guaranteeing thread safety for concurrent use.

Closing a `Statement` typically closes its active `ResultSet`; closing a `Connection` may also invalidate child resources. However, **closing explicitly by order and ownership** keeps code clear, improves exception handling, and avoids relying on delayed driver cleanup. `try-with-resources` is the default tool to use.

## 3. Safe JDBC Pattern: Create, Consume, Close in the Same Scope

The example below processes orders by status, reading in ascending `id` order. The processing target is a **fast, bounded-memory** callback, such as writing to a local aggregator or output buffer; never use this callback to make slow per-row HTTP calls while the transaction remains open.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.function.Consumer;
import javax.sql.DataSource;

record OrderRow(long id, long customerId, BigDecimal totalAmount) {}

public final class OrderReader {
    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long forEachOrder(String status, Consumer<OrderRow> consumer)
            throws SQLException {
        String sql = """
                SELECT id, customer_id, total_amount
                FROM orders
                WHERE status = ?
                ORDER BY id
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);    // Before starting work.
            connection.setAutoCommit(false); // PostgreSQL requires this for cursor fetch.
            long count = 0;

            try {
                try (PreparedStatement statement = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    statement.setString(1, status);
                    statement.setFetchSize(256);
                    statement.setQueryTimeout(60); // Limit per driver contract.

                    try (ResultSet rows = statement.executeQuery()) {
                        while (rows.next()) {
                            OrderRow row = new OrderRow(
                                    rows.getLong("id"),
                                    rows.getLong("customer_id"),
                                    rows.getBigDecimal("total_amount"));
                            consumer.accept(row);
                            count++;
                        }
                    }
                }

                connection.commit();
                return count;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

In this example, `PreparedStatement` and `ResultSet` are closed even if mapping or `consumer.accept(...)` throws an exception; `Connection` is also closed/returned upon exiting `try`. `setFetchSize(256)` sets a **row-batch fetch hint**, not a hard cap on all buffers or query memory. `setQueryTimeout(60)` depends on driver implementation and does not replace a deadline for the **entire** processing workflow.

`setReadOnly(true)` is a connection hint/property; enforcement depends on driver and DBMS. Because this method only reads data, `commit()` ends the transaction/cursor. Real applications may use `rollback()` to end a read-only transaction when suitable for the driver/pool contract, but must always terminate the transaction before returning the connection.

The code deliberately **does not return `ResultSet` or `Stream<OrderRow>`**. Instead, the method controls the entire reading lifecycle and passes each mapped value to the consumer. This is an easily verifiable pattern: whoever opens the connection is also responsible for closing it.

### Why Must the Callback Limit Side Effects?

If `consumer.accept(row)` sends emails, calls a REST API, or writes to another system, an error on the 100th row cannot automatically undo the previous 99 side effects. Calling `rollback()` on the connection only affects the DB transaction, **not external services**. For workflows with side effects, design checkpoints, idempotency, an outbox/queue, or batch processing with dedicated recovery; never rely on a read-only transaction to protect the whole pipeline.

If an exception occurs during `commit()` with potential connection loss, the application cannot always infer commit status from the exception. For read-only examples, the main concern is closing resources and knowing the consumer's progress; for write queries, add reconciliation when commit outcome is uncertain.

## 4. `fetchSize`: Resource Optimization, Not Magic

In JDBC, `Statement.setFetchSize(int)` is a **hint** for how many rows the driver should retrieve per fetch round trip. Under the general JDBC contract, drivers may treat this hint differently; there is no guarantee every DB will open a server cursor or every application will hold strictly `fetchSize` rows in memory.

### PostgreSQL JDBC: Conditions to Note

With standard PostgreSQL JDBC, for the driver to use **cursor-based fetching** on a forward-only `ResultSet`, check conditions such as:

1. `Connection` has `autoCommit = false` before executing the query; PostgreSQL closes transaction cursors when a transaction ends.
2. `Statement`/`ResultSet` is **forward-only** and does not require arbitrary scrolling; use `TYPE_FORWARD_ONLY` as in the sample.
3. Fetch size is positive, e.g., `128`, `256`, or `1000`; pgJDBC's default of `0` usually means fetching the entire result at once.
4. No mode/condition is active that forces the driver to materialize results otherwise; check driver configuration and real measurements.

```java
connection.setAutoCommit(false);

try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, customer_id FROM orders ORDER BY id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {
    statement.setFetchSize(500);
    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Read and process; do not retain all rows in a List.
        }
    }
}
// End transaction before returning connection to pool.
```

The snippet above assumes the connection finishes its transaction and closes in an enclosing scope. Do not copy it as standalone code and forget the `commit/rollback` step.

With `autoCommit = true`, PostgreSQL cannot keep the cursor open across fetch batches under this model; the driver may pull more or all rows than expected. This is a frequent bug when testing locally with a few hundred rows and deploying to production with millions.

### When Switching DBMS or Drivers

| Engine | What to verify for streaming reads |
|---|---|
| **PostgreSQL/pgJDBC** | Autocommit, `ResultSet` type, `fetchSize`, cursor lifetime, and snapshot-holding transaction |
| **MySQL Connector/J** | Driver cursor fetch settings, server-side prepared statements, and positive fetch size in that mode; some older streaming modes have separate restrictions |
| **SQL Server JDBC** | Adaptive buffering, `ResultSet` type, LOB retrieval, and impact of fetch settings |
| **Oracle JDBC** | Row prefetch/fetch size, driver memory, LOB streaming, and keeping cursors open |
| **ORM/JPA** | Whether `Stream<T>` truly uses a cursor, entity materialization level, and persistence context |

For example, MySQL typically requires `useCursorFetch=true` alongside Connector/J server-side prepared statement conditions; older streaming modes relying on special fetch-size values have strict consumption/closing rules. Never copy a `fetchSize` value or URL option between drivers and assume identical behavior.

### Choosing Fetch Size by Measurement

**Too small a batch** increases DB–client round trips and latency. **Too large a batch** increases driver memory and per-batch processing time. The right value depends on row width, network latency, data transformation cost, and query cost. Measure peak heap, borrowed connections, round trips (if instrumented), throughput, and transaction duration rather than picking one universal number for all workloads.

Furthermore, even when Java receives rows in batches, the server may still have to **sort, hash, aggregate, or materialize** large data sets to execute the SQL. Unindexed `ORDER BY`, large joins, or complex aggregate queries can consume DB memory/temp files. Fetch size does not replace checking execution plans and indexes.

## 5. Streams and Transactions: Why Consume Before Ending?

A cursor may depend on an active transaction and snapshot. With PostgreSQL at `READ COMMITTED`, cursors/fetches are also governed by statement-level result set rules. If the transaction or connection closes before reading completes, subsequent fetches may fail because the cursor is closed or the `ResultSet` is invalid.

Wrong example:

```java
public Stream<OrderRow> findOrders() throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT id, customer_id, total_amount FROM orders")) {
        ResultSet rows = statement.executeQuery();
        return convertLazily(rows); // WRONG: statement/connection about to close.
    }
}
```

As soon as the method returns, `try-with-resources` closes the statement and connection. A truly lazy stream will read from an **invalidated `ResultSet`**. If `convertLazily` already drained everything into a `List` before returning, no resource error may surface, yet **streaming is defeated**.

If an API must return `Stream<T>`, design a **resource-owning stream/iterator** and require callers to close it with `try-with-resources`. Calling `Stream.onClose(...)` only registers a close callback; Java Streams **do not automatically call `close()` after a terminal operation** such as `forEach`/`collect`. Explicitly document who closes the stream, even on partial consumption or exceptions. With JDBC, `SQLException`s inside iterators also require a clear error wrapping/propagation policy.

**Preferred patterns** are callbacks or methods taking a consumer and consuming immediately inside the connection ownership scope as in Section 3, or batch processing with separate transactions. Those patterns reduce the risk of callers forgetting to close and make connection hold time easier to bound.

## 6. Reading `BLOB`, `CLOB`, and Large Content Streams

Beyond many rows, a **large column value** can also be read via `InputStream`/`Reader` instead of loading into a large `byte[]` or string. Example:

```java
String sql = "SELECT payload FROM attachments WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, attachmentId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            try (InputStream input = result.getBinaryStream("payload")) {
                if (input != null) {
                    input.transferTo(outputStream);
                }
            }
        }
    }
}
```

`outputStream` is managed by the caller; the example does not close it. Real applications need `java.io.InputStream` imported, `IOException` handling during transfer, size limits, and authorization checks before reading. If `payload` is `NULL`, `getBinaryStream` can return `null`, which is checked.

**LOB stream lifecycles depend on the JDBC driver**: they generally must be read before advancing `ResultSet` to another row or closing `ResultSet`/`Statement`/`Connection`. Some drivers may materialize LOBs in memory or use server-side locators/streams; do not assume `getBinaryStream` always saves memory end-to-end. For very large files, consider storing metadata in the DB and binary objects in dedicated object storage with appropriate consistency and access controls.

Never pass a `ResultSet`-backed `InputStream` outside a transaction for a controller/HTTP framework to read later. If a client downloads slowly, the connection may stay open for the entire transfer. A common solution is reading and staging into a managed temporary store or offloading exports to a background job, then serving the file separately with expiration and cleanup controls. Pick based on data size, security, and freshness requirements.

## 7. Spring Data JPA: Transaction-Bound `Stream<T>`

Spring Data JPA can expose repository methods returning `Stream<T>` to consume query results incrementally, depending on the JPA provider and database. Illustrative example:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @Query("select o from Order o where o.status = :status order by o.id")
    Stream<Order> streamByStatus(@Param("status") OrderStatus status);
}

@Service
public class OrderExportService {
    private final OrderRepository repository;

    public OrderExportService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void exportOrders(OrderStatus status, Consumer<ExportRow> rowConsumer) {
        try (Stream<Order> orders = repository.streamByStatus(status)) {
            orders.map(order -> new ExportRow(
                            order.getId(), order.getTotalAmount()))
                    .forEach(rowConsumer);
        }
    }
}

record ExportRow(Long id, BigDecimal totalAmount) {}
```

The example illustrates **resource scope**; `Order`, `OrderStatus`, and entity fields must be properly defined in your project. Import `BigDecimal`, `Consumer`, `Stream`, and the Spring Data JPA annotations/types. `rowConsumer` must consume data within the current call and never retain entities/lazy proxies to access after the transaction closes. The sample uses `forEach` to perform the desired action; avoid `peek()` for critical side effects because pipeline optimizations can skip calling `peek()` in some cases.

**Core point:** `@Transactional` must genuinely be active at the service layer calling the repository; the stream must be **consumed and closed before the transaction ends**. With standard Spring proxies, invoking a `@Transactional` method via `this.method()` (self-invocation) can bypass the interceptor. Returning the `Stream` to a controller after the transaction ends can invalidate the statement and cursor. ORM lazy-loading mechanisms can also hit `LazyInitializationException` if unloaded associations are accessed after the persistence context closes.

### Persistence Context Also Consumes Memory

JPA/Hibernate maintains a **first-level persistence context** tracking loaded entities. Even when the driver fetches in batches, a persistence context retaining many managed entities can grow memory proportionally to rows traversed. `@Transactional(readOnly = true)` and read hints apply per provider/configuration; **there is no universal guarantee that every entity is evicted from cache after processing**.

For very large data sets, consider:

- **Projections/DTOs** selecting only needed columns, avoiding entities and lazy associations.
- **Controlled batching/scrolling/cursors** with provider persistence-context clearing policies; only call `clear()` once you understand entity detachment and lazy dependencies.
- **Keyset pagination** across multiple short transactions if avoiding long-lived persistence contexts/snapshots.
- **Direct JDBC** for read-only exports when fine-grained control over `ResultSet`/fetch size without ORM overhead is desired.

An application may use Hibernate `StatelessSession` or provider-specific scroll mechanisms, but these are specialized APIs requiring verification of lifecycle, mapping, and transaction correctness for your library version.

## 8. Streaming to HTTP: The Slowest Link Dictates Connection Lifetime

When a controller reads from the DB and writes each row directly to an HTTP response, the pipeline can become:

```text
DB cursor -> JDBC -> CSV serialization -> HTTP socket -> client
     |                                            |
     +----------- connection remains held --------+
```

If a client receives data very slowly, a proxy throttles bandwidth, or the client disconnects mid-stream, the transaction may keep holding the connection until the pipeline detects the error and cleans up. This is especially dangerous during sudden spikes in clients downloading large exports.

Common strategies:

1. **Batch export to a managed temporary file** with clear quotas, timeouts, and cleanup; close the DB connection before serving the file to the HTTP client.
2. **Create an asynchronous export job** for large reports, persisting job status and letting the client download the result upon completion; design idempotency and retention limits.
3. **Bounded direct streaming** only with limits on concurrent requests, max duration, max size, and cancellation handling; guarantee resource cleanup on all error paths.
4. **Keyset chunking/batching** so each DB transaction is short while streaming out chunks, explicitly accepting and documenting multi-transaction consistency semantics.

Notably, once an HTTP response has started sending data, the application may **no longer be able to change the status code** to a standard error if a later DB read fails. Export APIs need an explicit contract for truncated streams, checksums/trailers, or documentation on how clients detect incomplete files. Never assume a transaction rollback can retract bytes already sent over the network.

## 9. Keyset Pagination as an Alternative to Long-Lived Cursors

For large jobs running minutes or hours, holding a continuous connection/cursor/transaction may be unsuitable. An alternative is **keyset pagination**: reading batches by processed key and closing resources after each batch.

```sql
SELECT id, customer_id, total_amount
FROM orders
WHERE status = :status
  AND id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
```

In each iteration, the application processes the batch, saves the last `last_seen_id` to a reliable checkpoint if needed, and then reads the next batch. An index on `(status, id)` lets the DB fetch the target slice efficiently. This bounds connection hold time and simplifies per-batch retries, though it brings trade-offs:

- **Snapshots differ across batches:** reading under `READ COMMITTED` in separate transactions means rows can be inserted, deleted, or change `status` between batches.
- **Key ordering must be stable and sufficiently unique:** use a unique key or a composite like `(created_at, id)` with matching keyset predicates; never use large `OFFSET` expecting keyset-like cost and stability.
- **Checkpoints must reflect completed effects:** updating a checkpoint before finishing batch work risks skipping items on rerun; failing after processing but before saving the checkpoint risks duplicate work and requires idempotency.
- **Consistent snapshot requirement:** if a report must strictly reflect **a single point-in-time snapshot**, multiple short transactions do not provide that guarantee automatically. Design snapshot exports/synchronization or accept a controlled long transaction.

For pure read-only exports with small duration, pool impact, and snapshot scope, a single cursor read can be reasonable. Conversely, long batch pipelines interacting with external systems are usually easier to operate with short transaction boundaries, ordered keys, and recovery designed from the start.

## 10. Backpressure, Cancellation, and Timeouts

**Backpressure** is the ability of a consumer to signal it can only accept data at a finite rate so the producer does not keep pushing data and exhausting memory. In synchronous JDBC, the `ResultSet.next()` loop naturally paces pulls via the current thread's consumer, yet the driver **may have pre-fetched a batch or the entire result**. Do not call that end-to-end backpressure without measuring actual buffering and data flow.

Production hazards to handle:

| Situation | Consequence | Response |
|---|---|---|
| Consumer processes each row too slowly | Connection/transaction held long, pool exhausted | Set time limits, decouple external side effects, process in batches |
| Query/fetch blocks on network or DB | Thread waits and resources stay unreleased | Overall deadline, query timeout, driver connection/network timeouts |
| Client cancels export mid-stream | Code no longer needs results yet cursor stays open | Propagate cancel to consumption loop, close stream/ResultSet/Statement/Connection |
| Breaking out of loop after a few rows | `ResultSet` has unread rows; cursor stays open | `try-with-resources` ensures closing even on `break`/return/exception |
| Consumer throws exception | Partial output may already have left the DB | Clean up resources and record progress; idempotency/recovery if needed |
| Insufficient connections | New requests wait on pool, increasing latency | Cap concurrent streams, set pool timeout, measure connection hold time |

`Statement.setQueryTimeout(...)` generally applies to SQL execution per driver behavior; it does not necessarily cover all Java result-processing time. `Connection.setNetworkTimeout(...)` has its own I/O wait contract and depends on the driver; do not treat one timeout as a blanket guard for all stages. To cancel a running statement, JDBC offers `Statement.cancel()`, though effectiveness and thread safety follow driver contracts. In every case, **closing resources in `finally` or `try-with-resources`** is mandatory.

### Does R2DBC/Reactive Solve Resource Lifecycle Automatically?

R2DBC provides an asynchronous `Publisher`/Reactive Streams API with a demand/backpressure model distinct from JDBC. Yet publishers are still tied to **connections, transactions, and lifecycles**; if a pipeline cancels or errors, the framework/driver must be configured to release the connection. `Mono.usingWhen`/`Flux.usingWhen` or appropriate transaction operators can manage resource lifecycles. This is a distinct architectural choice—**not just swapping JDBC `Stream<T>` for `Flux<T>`**.

Understand reactive cancellation, commit/rollback on cancellation, transaction boundaries, and timeout behavior per framework version. Regardless of API, the final criterion remains: **resources are released on success, error, and cancel**.

## 11. Connection Pools and the Cost of Long Read Transactions

A pool has finite connections. If multiple requests read millions of rows simultaneously and each holds a connection for a long time, idle connections drop rapidly; simple operations may wait even when the DB still has serving capacity. Raising `maximumPoolSize` does not always fix the root cause: the DB also has connection, memory, and coordination limits.

Beyond the pool, **long-running read transactions** impact the DB:

- **PostgreSQL/MVCC:** a transaction holding an old snapshot for long can impede cleanup of obsolete row versions, increasing bloat and vacuum overhead in some scenarios. Long-open cursor transactions should be monitored closely.
- **Isolation level and locks:** depending on DBMS and SQL, read transactions can hold locks or snapshot resources affecting writers, DDL, or data cleanup.
- **Server-side cursors/statements:** many open cursors consume resources even when each fetch batch is small.
- **Network and CPU:** sequentially reading huge data sets consumes bandwidth and CPU; capping fetch size does not reduce total bytes transferred.

Sound design establishes a **resource budget** for export jobs: max concurrent exports, runtime caps, row/byte limits, timeout policies, metrics, and error handling. For very large reports, separating export workers from the interactive request pool prevents long tasks from starving core business traffic.

## 12. Diagnosing Leaks and Operational Monitoring

Not every long-lived connection usage is a leak. Distinguish **forgotten unclosed resources** from **legitimate long-held resources**. Both can exhaust a pool, yet require different fixes.

Useful metrics:

| Metric | How to use |
|---|---|
| Pool active/idle/pending connections | Detect pool exhaustion and requests waiting to borrow |
| Connection acquisition time | Measure wait latency before getting a connection to run queries |
| Connection usage/hold time | Detect streams or transactions holding connections too long |
| Open cursor/statement counts | Detect unreleased DB/driver-side resources |
| Query duration and total export time | Separate DB cost from serialization/consumer cost |
| Rows/bytes processed and throughput | Determine whether stream reads steadily or is blocked by consumer |
| Heap/GC, buffer allocation | Assess whether driver/ORM materializes too much data |
| Cancels, timeouts, mid-stream errors | Verify resource cleanup and retry/recovery paths |

Pools like HikariCP can emit metrics and flag connections held past a threshold (*leak detection threshold*), though a warning alone does not prove a leak: a legitimate long export can also be flagged. Correlate metrics with traces, task names, and borrow/return timestamps to find the true cause.

In PostgreSQL, inspect `pg_stat_activity` to identify active, waiting, or `idle in transaction` sessions; visibility depends on roles:

```sql
SELECT pid, state, wait_event_type, wait_event,
       xact_start, query_start
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

Never dump raw SQL containing sensitive parameters or personal data into logs/metrics. When investigating, attach safe `request_id` or `operation_id` identifiers, and never store passwords or access tokens in high-cardinality metric labels.

## 13. Intentional Testing: Proving Resources Are Returned

A test verifying only that 10 rows were read is insufficient. Test the **different termination paths** of the stream lifecycle:

| Scenario | How to trigger | What to verify |
|---|---|---|
| Normal full read | Consume entire result | `ResultSet` and statement closed; transaction ended, connection returned to pool |
| Consumer throws exception | Throw on Nth row | Resources still closed, primary exception not masked by cleanup error |
| Early termination | Consumer requests stop or hits row limit | Cursor closes immediately without waiting for GC |
| Driver fails fetching next batch | Drop connection or appropriate fault injection | Exception reported cleanly, broken connection not improperly reused |
| Client cancels HTTP export | Disconnect client mid-transfer | Read loop stops per framework contract and transaction/connection cleaned up |
| Multiple concurrent streams | Launch more exports than test pool size | Clear backpressure/timeouts, no infinite hang |
| Very large query | Sufficiently large fixture, measure heap and GC | Full result not retained in a collection or persistence context |

With PostgreSQL and pgJDBC, run against representative data, compare `fetchSize = 0` versus positive values with autocommit disabled, and measure heap to verify configuration takes effect. A benchmark with tiny single-column rows does not reflect network or memory cost of real reports; use realistic row counts and column sizes.

When full result consistency is required, also test **another transaction modifying or inserting rows while the stream runs**. Observed behavior depends on DBMS, isolation, cursor, and query. Business requirements must clarify whether the report needs a fixed snapshot or tolerates batches read at different times.

## 14. Synthesis Case: Exporting One Million Orders to CSV

A Java API must export one million `orders` rows to CSV. The initial version called `findAll()` and built a huge string from the `List`, spiking heap usage. Switching to Spring Data `Stream<Order>`, the controller returned the stream outside `@Transactional`; once the request began sending, the cursor was already closed, throwing errors. Moving the whole job into a new transaction meant slow clients held connections for minutes, exhausting the pool.

Practical redesign:

1. **Define the report contract:** single start-time snapshot or tolerance for changes across batches; row limits, sensitive data handling, and export file expiration.
2. **Use lightweight projections/DTOs**, selecting only needed CSV columns; use JDBC cursor/batch fetching or keyset pagination depending on snapshot needs.
3. **Consume and close DB resources inside a clearly scoped worker**, handling errors and cancellations; stream output into a managed export file with quotas and cleanup paths.
4. **Serve the file after returning the DB connection to the pool**; never let client download speed dictate a DB cursor's lifetime.
5. **Monitor pool usage, heap, export speed, and cancellation errors**; simulate client disconnects and mid-stream failures to confirm cleanup/recovery.

If direct DB → HTTP streaming is strictly mandated for latency, still bound concurrent exports, ensure the transaction lifecycle spans the entire read, handle truncated-stream responses properly, and close resources even when clients cancel. Pipelines modifying business state additionally need idempotency/checkpoints, not merely read optimizations.

## 15. Principles to Apply in the Persistence Layer

- **Whoever opens must ensure closing:** `Connection`, `PreparedStatement`, `ResultSet`, `Stream<T>`, and LOB streams need explicit ownership boundaries.
- **Streaming does not imply low memory if driver/ORM still buffers data:** verify `fetchSize`, cursors, and persistence context against a real DBMS.
- **Consume results before ending the transaction** if the stream depends on a cursor; never return lazy objects outside closed-connection scopes.
- **Do not let slow network tasks or non-DB work prolong transactions** when batching, queues, or intermediate export files can be used.
- **Design error, cancellation, and timeout paths alongside success paths:** clean up resources even after reading just a few rows or when the consumer throws.
- **Monitor connection hold time, not only SQL duration:** overall performance depends on query, fetch, mapping, consumer, and client speed.
- **Choose a long cursor vs. short batches by consistency and recovery needs:** no single approach fits every workload.

Streaming query results enables Java to handle large result sets memory-efficiently **when the driver genuinely fetches incrementally and the application does not retain everything**. For a reliable solution, manage the complete lifecycle of connections, transactions, cursors, and consumers. A functionally working stream that forgets to close, holds snapshots too long, or exhausts the connection pool remains a serious persistence design flaw.
