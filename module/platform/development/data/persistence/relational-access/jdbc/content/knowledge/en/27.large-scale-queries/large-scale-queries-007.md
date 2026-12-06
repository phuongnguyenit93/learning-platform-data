# Handling Slow Consumers and Backpressure in Large-Scale JDBC Queries

## Learning Objectives

In **JDBC**, a Java program can read millions of records from a relational database via `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. The challenge is not just fetching rows quickly from the DBMS: the data must also be processed by a **consumer**, such as encoding into CSV, writing files, streaming over HTTP, publishing to a message broker, or transforming and forwarding to another service. If the database or driver delivers rows faster than the consumer can handle them, the system can accumulate rows in memory, prolong connection hold times, and increase latency for other requests.

**Backpressure** is a mechanism causing the data **producer** to **slow down, wait, or limit in-flight items** when the consumer falls behind. With JDBC, backpressure must be designed across multiple layers: the `ResultSet.next()` loop, driver buffers, in-JVM queues, connections borrowed from the pool, and the destination system's ingestion capacity.

This lesson in the **Large-scale Queries** chapter shows how to handle slow consumers using standard JDBC APIs, manage connections and transactions, bound memory, and build pipelines with explicit backpressure.

After this lesson, you will be able to:

- Distinguish **JDBC streaming**, **fetch size**, **query pagination**, **bounded queues**, and **backpressure**.
- Explain why `setFetchSize(...)` does not guarantee the driver keeps only that many rows in memory.
- Design **demand-driven synchronous** reading flows and **producer–consumer flows with bounded queues**.
- Avoid holding JDBC connections or transactions while consumers stall on network, disk, or CPU work.
- Choose batch/page sizes, queue capacity, and concurrency limits based on RAM, pool, and DBMS budgets.
- Handle timeouts, cancellation, mid-stream failures, checkpoints, and retries without confusing "read" with "durably processed."

## 1. Where do slow consumers appear?

Imagine a job exporting 10 million events into compressed files. The database can read 30,000 rows/second, while compression and object-storage uploads sustain only 8,000 rows/second. If the producer keeps reading and appending into a `List` or an unbounded queue, unprocessed data grows continuously.

Examples of slow consumers:

| Consumer | Cause of slowness | Observable impact |
| --- | --- | --- |
| HTTP client downloading a file | Low bandwidth, client pauses reading, TCP backpressure | JDBC connection stays held while writing response directly |
| File or object storage writes | Disk I/O, network upload, or destination retries | Queue grows or connection hold duration lengthens |
| JSON/CSV formatting / compression | CPU cost and heavy Java object allocation | Higher heap usage, GC, and latency |
| Publishing to a message broker | Broker throttling, partition limits, or slow acknowledgments | Producer accumulates unacknowledged work |
| Calling another API per row | Network latency and external service rate limits | Each row waits long; connections stay held far longer than needed |
| Paginated UI/application | User does not request the next page immediately | Cursors and transactions must not stay open indefinitely |

Using a `ResultSet` alone does not solve all of these cases. **Choose clear data-ownership boundaries**: the application can keep a database cursor open and read incrementally, or read one page into detached DTOs, return the connection, and only then hand the page to the consumer.

```mermaid
flowchart LR
    DB["DBMS"] --> JDBC["JDBC Driver / ResultSet"]
    JDBC --> Producer["Producer reading rows"]
    Producer --> Queue["Application queue"]
    Queue --> Sink["Consumer: file / network / broker"]
    Sink -. "Slow or overloaded" .-> Queue
    Queue -. "Full: blocks or throttles producer" .-> Producer
```

When the queue has bounded capacity, filling it signals the producer to **stop pulling more data** or stop dispatching new work. When the queue is unbounded, speed mismatches turn into RAM pressure instead of controlled backpressure.

## 2. Distinguishing different kinds of limits

| Mechanism | What it limits | What it does NOT guarantee |
| --- | --- | --- |
| `Statement.setFetchSize(n)` | **Hints** to the driver how many rows to fetch per trip from the DBMS | Not a cap on total results, heap, or rows to process |
| `Statement.setMaxRows(n)` | Caps maximum rows in a `ResultSet` per the API contract | Does not ensure optimal pagination or driver streaming |
| `LIMIT/FETCH FIRST` or equivalent | Rows SQL returns for a single-page query | Does not imply a consistent snapshot across pages |
| `ArrayBlockingQueue<>(q)` | Items/pages waiting in the **application queue** | Does not bound internal driver buffers or pooled connections |
| Semaphore / admission control | Number of concurrent query jobs allowed | Does not speed up the database or replace a connection pool |
| Connection pool maximum | Concurrent connections the pool can lease | Does not limit virtual threads/requests queued waiting for connections |
| Timeouts / deadlines | Allowed duration for a processing step | Does not guarantee SQL was aborted or the transaction rolled back |
| Byte-based page size | Data budget kept by the application for one page | Does not replace row limits, especially with skewed row sizes |

**Fetch size is not end-to-end backpressure.** A driver may fetch rows in chunks while the application pushes them into an unbounded queue. Conversely, a tiny queue cannot prevent a driver from loading an entire `ResultSet` before the producer reads the first row.

### 2.1. Reading setFetchSize accurately

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT event_id, event_type FROM audit_events ORDER BY event_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(256); // Hint for the driver, not a hard memory cap.

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("event_id");
            String type = rs.getString("event_type");
            // Process row by row or pass to a bounded consumer.
        }
    }
}
```

This is an illustrative snippet assuming an existing `Connection connection`. `TYPE_FORWARD_ONLY` suits sequential reading. The driver/DBMS may:

- Actually use a cursor and fetch batches of rows.
- Buffer more rows than `fetchSize`.
- Ignore the hint or require driver-specific settings to enable cursor/streaming mode.

For example, in some PostgreSQL JDBC configurations, cursor-based fetching requires a suitable transaction (typically not default auto-commit). MySQL drivers and other DBMSs have their own streaming/cursor requirements. **Do not apply one generic setting across all drivers**; consult documentation for your exact driver version and inspect heap, network, and runtime behavior.

## 3. Direct backpressure: calling ResultSet.next() only when the consumer is ready

In synchronous JDBC, a simple way to establish **application-layer** backpressure is:

1. Call `rs.next()` to obtain one row.
2. Convert the required columns into a DTO.
3. Call the consumer **synchronously** to finish processing that row.
4. Only after the consumer returns, call `rs.next()` again.

```mermaid
sequenceDiagram
    participant JDBC as JDBC / ResultSet
    participant Java as Java Producer
    participant Sink as Consumer
    Java->>JDBC: rs.next()
    JDBC-->>Java: Row 1
    Java->>Sink: accept(row 1)
    Note over Sink: Slow consumer
    Sink-->>Java: Processed
    Java->>JDBC: rs.next()
    JDBC-->>Java: Row 2
```

This avoids **accumulating rows in an application queue**: the producer does not fetch the next row while the consumer is busy. However, it still has two notable limitations:

- **The connection and cursor stay open while the consumer is slow.** Over slow HTTP or object storage, connection checkout duration can equal the entire transfer duration.
- **The driver may have prefetched** or pre-buffered many rows. Backpressure at the Java loop does not automatically control driver/server buffers.

### 3.1. Java example: sequential reading and CSV writing

Consider table `audit_events(event_id BIGINT, event_type VARCHAR(...), summary VARCHAR(...))`. The method below writes each row to a caller-provided `Writer` without building a `List` of all results.

```java
import java.io.IOException;
import java.io.Writer;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class StreamingCsvExporter {
    private final DataSource dataSource;

    public StreamingCsvExporter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long export(Writer output) throws SQLException, IOException {
        String sql = """
            SELECT event_id, event_type, summary
              FROM audit_events
             ORDER BY event_id
            """;

        try (Connection connection = dataSource.getConnection()) {
            // Some drivers require a transaction to maintain a server-side cursor.
            connection.setAutoCommit(false);
            long written = 0;

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    ps.setFetchSize(256);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong("event_id");
                            String type = rs.getString("event_type");
                            String summary = rs.getString("summary");

                            // CSV helper must properly escape quotes/newlines.
                            output.write(id + ","
                                + csv(type) + ","
                                + csv(summary) + "\n");
                            written++;
                        }
                    }
                }
            } catch (SQLException | IOException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Read-only transaction in this example; end it after closing cursor.
            connection.rollback();
            return written;
        }
    }

    private static String csv(String value) {
        if (value == null) {
            return ""; // Example policy for SQL NULL.
        }
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
```

This code uses Java 15+ for text blocks; ordinary strings work on older Java versions. Call it with a `Writer` using an explicit charset (such as UTF-8) and output size limits. The method **does not close `output`** because the caller owns `Writer`.

**Advantages:** avoids building an enormous row list in Java, pacing `rs.next()` to the write rate. **Drawback:** if the output is slow, a connection and read transaction may stay open for the entire write duration. This option fits fast/steady sinks or concurrency-capped tasks, and cases where snapshot consistency of a single long query matters.

**Transmission-failure note:** `output.write(...)` may have already sent partial output before throwing `IOException`; `connection.rollback()` **cannot retract** bytes already sent to the client or file. For exports that must be whole, consider writing to a temporary file, completing and verifying it, and only then publishing it.

## 4. When the consumer is slow: decouple connections from consumption time

Another approach is **keyset pagination**:

1. Borrow a connection and run SQL to fetch one small page in a stable order.
2. Read the page into detached DTOs, then **close `ResultSet`, `PreparedStatement`, and `Connection`**.
3. Hand the page to the consumer. The consumer can be slow without **holding that page's connection**.
4. Only after the page is processed or placed into a bounded queue, fetch the next page.

```mermaid
flowchart TD
    A["GET page from DB"] --> B["Copy into detached DTOs"]
    B --> C["Close ResultSet / Statement / Connection"]
    C --> D["Consumer receives and processes page"]
    D --> E{"More data / within quota?"}
    E -->|"Yes"| A
    E -->|"No"| F["Finish / checkpoint"]
```

### 4.1. Why prefer keyset over deep OFFSET?

With a monotonically increasing key `event_id`, the query can be:

```sql
-- Example using LIMIT; other DBMSs may require FETCH FIRST or specific syntax.
SELECT event_id, event_type, summary
  FROM audit_events
 WHERE event_id > ?
   AND event_id <= ?
 ORDER BY event_id
 LIMIT ?;
```

Parameters in order:

- `lastSeenId`: last ID of the previous page.
- `highWatermark`: highest ID chosen at the start of the export, if excluding later high IDs.
- `pageSize`: maximum rows per page.

Using `ORDER BY event_id` with a **unique, stable, properly indexed** key avoids deep offset scan costs. When sorting by non-unique `created_at`, add a tie-breaker key such as `(created_at, id)` and consistent keyset predicates. Never inject user-supplied column names or `ORDER BY` clauses into SQL without an allowlist.

**A high-water mark is not an absolute snapshot.** Suppose `MAX(event_id)` is read at job start: another transaction may still commit a row later with an ID below the high-water mark; later pages could observe that new data. Rows may also be updated or deleted between pages. If a report requires an absolute point-in-time snapshot, use a snapshot/isolation/export strategy suited to the DBMS or an immutable data model; keyset alone only walks a bounded dataset.

### 4.2. Java example: closing the connection before invoking the consumer

In this example, `audit_events` has a **positive**, unique, immutable, indexed `event_id` key. `summary` is assumed moderately sized; for huge LOBs, use streaming and separate byte budgets.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class KeysetPageReader {
    public record AuditRow(long id, String type, String summary) {}

    @FunctionalInterface
    public interface PageConsumer {
        void accept(List<AuditRow> page) throws Exception;
    }

    private final DataSource dataSource;

    public KeysetPageReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void exportPages(int pageSize, PageConsumer consumer)
            throws Exception {
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        Objects.requireNonNull(consumer, "consumer");

        long upperId = maxEventId();
        long lastSeenId = 0L;

        while (lastSeenId < upperId) {
            List<AuditRow> page = fetchPage(
                lastSeenId, upperId, pageSize
            );

            if (page.isEmpty()) {
                break;
            }

            // fetchPage() has already closed Connection before returning.
            consumer.accept(page);

            // Advance cursor ONLY after consumer returns successfully.
            lastSeenId = page.get(page.size() - 1).id();
        }
    }

    private long maxEventId() throws SQLException {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                 "SELECT MAX(event_id) FROM audit_events");
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return 0L;
            }
            long value = rs.getLong(1);
            return rs.wasNull() ? 0L : value;
        }
    }

    public List<AuditRow> fetchPage(
            long afterId, long upperId, int pageSize)
            throws SQLException {

        String sql = """
            SELECT event_id, event_type, summary
              FROM audit_events
             WHERE event_id > ? AND event_id <= ?
             ORDER BY event_id
             LIMIT ?
            """;

        List<AuditRow> values = new ArrayList<>(pageSize);

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {

            ps.setLong(1, afterId);
            ps.setLong(2, upperId);
            ps.setInt(3, pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    values.add(new AuditRow(
                        rs.getLong("event_id"),
                        rs.getString("event_type"),
                        rs.getString("summary")
                    ));
                }
            }
        }
        // ResultSet, Statement, and Connection are closed.
        return values;
    }
}
```

**Key takeaway:** `consumer.accept(page)` is called **after** `fetchPage()` has returned the connection to the pool. If the consumer takes 3 seconds writing to object storage, no connection is held during those 3 seconds.

The example provides **direct page-level backpressure**: the next page is not queried until the current page finishes processing. `PageConsumer` can write files, compress data, or send to another service, provided **"successful return" is clearly defined**. If the consumer merely pushes work into an unbounded queue and returns immediately, backpressure vanishes downstream.

### 4.3. Enforcing a byte-based limit on page size

`pageSize=500` is not enough to keep memory steady if `summary` varies from 100 bytes to megabytes. A 500-row page of wide rows can still consume huge RAM.

Combine:

- A row-count limit per page.
- An actual or **estimated** byte threshold per page/queue.
- Column length limits or dedicated handling for BLOB/CLOB columns.
- Limits on in-flight tasks holding pages and concurrent consumers.

In the example, `new ArrayList<>(pageSize)` only sets initial capacity; it **does not enforce a byte threshold**. If elements can be huge, read smaller pages, move payloads onto LOB streaming paths, or spool data to files before closing the connection.

## 5. Bounded queue between producer and consumer

Sometimes the producer needs to prepare the next page while the consumer processes the current page—for example, reading from the DBMS while compressing concurrently. You can place a **bounded** `BlockingQueue` between the two sides.

```text
Reader [fetch page]  --put(page)-->  BoundedQueue(capacity=3)
                                        |
                                        v
                               Consumer [take -> process]
```

If the queue holds up to 3 pages:

- The producer can read ahead at most 3 queued pages, plus any page currently held by producer/consumer.
- When the queue is full, `put(...)` **blocks the producer** until the consumer removes a page.
- If the producer fetches each page via a short-lived connection as in section 4, it **closes the connection before waiting in `put(...)`**, avoiding holding DB resources while the queue is full.
- If reading a long cursor and blocking on `put(...)` mid-`ResultSet`, the connection and transaction **stay held** while the consumer lags.

### 5.1. Java 21 example: virtual-thread producer and bounded queue

The example below reuses `KeysetPageReader.fetchPage(...)` and `maxEventId()` with compatible visibility inside the same class (such as `private` when both methods live in the same class). To avoid access-modifier assumptions, the snippet below shows a **coordinator method inside the `KeysetPageReader` class**, calling `maxEventId()` and `fetchPage()` defined previously.

```java
// Additional imports inside KeysetPageReader:
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

// Method placed INSIDE class KeysetPageReader defined in section 4.
public void exportWithBoundedQueue(
        int pageSize, int queueCapacity, PageConsumer consumer)
        throws Exception {

    if (pageSize <= 0 || queueCapacity <= 0) {
        throw new IllegalArgumentException("Limits must be positive");
    }
    Objects.requireNonNull(consumer, "consumer");

    BlockingQueue<List<AuditRow>> queue =
        new ArrayBlockingQueue<>(queueCapacity);
    AtomicBoolean producerDone = new AtomicBoolean(false);
    AtomicReference<Throwable> producerFailure = new AtomicReference<>();

    // Virtual thread only coordinates I/O; it does not increase DB connections.
    Thread producer = Thread.ofVirtual().start(() -> {
        try {
            long upperId = maxEventId();
            long lastSeenId = 0L;

            while (lastSeenId < upperId
                    && !Thread.currentThread().isInterrupted()) {
                List<AuditRow> page = fetchPage(
                    lastSeenId, upperId, pageSize
                );
                if (page.isEmpty()) {
                    break;
                }

                // fetchPage() has returned Connection to pool.
                // put() blocks when queue is full: backpressure.
                queue.put(page);
                lastSeenId = page.get(page.size() - 1).id();
            }
        } catch (Throwable failure) {
            // Propagate non-SQLException errors back to caller too.
            producerFailure.set(failure);
        } finally {
            producerDone.set(true);
        }
    });

    try {
        // Exit once producer finishes and queued pages are drained.
        while (!producerDone.get() || !queue.isEmpty()) {
            List<AuditRow> page = queue.poll(
                200, TimeUnit.MILLISECONDS
            );
            if (page != null) {
                consumer.accept(page);
            }
        }

        Throwable failure = producerFailure.get();
        if (failure instanceof Exception error) {
            throw error;
        }
        if (failure instanceof Error error) {
            throw error;
        }
    } finally {
        // On consumer failure/cancellation: signal producer to stop.
        // JDBC driver may not abort immediately on interrupt.
        producer.interrupt();
        producer.join();
    }
}
```

This snippet uses **Java 21** for `Thread.ofVirtual()` and Java 17+ for `record`. It is an educational bounded-queue pattern; real applications need end-to-end deadlines/cancellation policies, error monitoring, proper `InterruptedException` state handling, and driver-compatible statement cancellation. Never catch `Throwable` just to **ignore fatal errors**; here it is rethrown on the calling thread after the queue drains, and `Error` instances are not swallowed.

**Advantage of this design:** the producer borrows a connection only inside `fetchPage()`, closing it before calling `queue.put(page)`. When the consumer slows down, a full queue halts further reads **without holding a connection**.

**Important limitation:** pages processed before the producer fails may already have been emitted externally. This pipeline supports **partial completion**, not an all-or-nothing atomic export transaction. `producer.join()` can block if a JDBC call ignores interrupts; add timeouts/driver cancellation in production.

### 5.2. Calculating the queue memory budget

Let:

- `Q` = maximum pages in the queue.
- `P` = maximum rows per page.
- `R` = estimated average size of one DTO row.

Payload memory **for the queue alone** is roughly:

\[
M_{\text{queue}} \approx Q \times P \times R
\]

For example, with 3 pages × 200 rows/page × 2 KiB/row, DTO payload estimates around **1.17 MiB** before Java object overhead, `String`/`List` structures, in-flight producer/consumer pages, and driver buffers.

This is an **estimate**, not a hard memory cap. When row widths vary wildly, calculate with high-percentile sizes and enforce an actual byte limit. A system running 10 pipelines concurrently must budget across all queues, pools, threads, network buffers, and output buffers combined.

## 6. Rate model: what happens when the producer outpaces the consumer?

Let:

- `λ_p`: producer generation rate (rows/second).
- `λ_c`: consumer actual completion rate (rows/second).
- `B`: rows queued in application buffers.

Without queue bounds and with sustained average rate `λ_p > λ_c`, the backlog grows roughly at:

\[
\frac{dB}{dt} \approx \lambda_p - \lambda_c
\]

For instance, if the producer supplies 15,000 rows/second while the consumer handles 5,000 rows/second, backlog increases by roughly 10,000 rows per second when unthrottled, until resources exhaust or the system sheds load.

With a bounded queue, queued backlog cannot grow indefinitely. Instead, the producer **waits**, slowing its average rate to match the consumer and system limits. That protects RAM, though it extends total job runtime. To finish faster, speed up the consumer or scale capacity carefully rather than simply enlarging the queue.

### Strategies when consumers are persistently slow

| Strategy | When to use | Trade-offs |
| --- | --- | --- |
| Block producer / stop fetching next page | Data loss is unacceptable | Job takes longer; producer waits |
| Reduce page size and queue capacity | Variable row sizes or LOB columns | More round trips / management overhead |
| Scale consumer workers within bounds | Independent processing, order does not matter or can be restored | Higher CPU/I/O load on sink; may reorder rows |
| Spool to temporary file / staging store | Sink is slow yet DB connections must return promptly | Uses disk; requires cleanup, quotas, and recovery |
| Limit admission / concurrent jobs | Pool, DBMS, or sink is saturated | Increases queue wait or rejects new jobs |
| Abort overdue exports | Caller canceled or SLA no longer valid | Requires cleanup, partial-state tracking, and retries |
| Controlled sampling/dropping | Only when data loss is explicitly permitted (e.g., sampled telemetry) | Unsuitable for audits, finance, or complete exports |

**Never drop records when completeness is required.** For business events or accurate reports, slow consumers must be addressed via backpressure, scaling the sink, or durable intermediate storage — never by discarding rows.

## 7. Connection pools and transactions with slow consumers

Suppose a pool has 10 connections and 20 concurrent HTTP export requests arrive. If each request holds a streaming `ResultSet` for 30 seconds waiting on client downloads, at most about 10 requests can borrow connections while others wait or time out.

### 7.1. Comparing architectural options

| Design | Connection hold time | Data consistency | Memory |
| --- | --- | --- | --- |
| Long cursor + direct consumer | Potentially equal to entire transfer duration | Can preserve a snapshot/cursor per DBMS semantics | Potentially small in app; depends on driver |
| Keyset pages + per-page processing | Only during each page read | May change between pages | Bounded per page |
| Keyset pages + bounded queue | Short per page; producer can prefetch | May change between pages | Bounded by page × queue plus overhead |
| Spool to temp file then serve client | Connection released right after spooling | Snapshot per chosen read/spool strategy | Uses disk rather than keeping everything in RAM |
| DBMS-native snapshot export | Depends on DBMS capability | Can offer strong uniformity | DBMS/snapshot and storage cost |

No option is universally optimal. If **consistent snapshots** are essential, a long read transaction may be justified once cursor, connection, and DBMS row-version costs are budgeted. If pool availability and slow consumers dominate, short pages or spooling are usually easier to control.

### 7.2. Avoid holding transactions just to wait on sinks

Under manual transactions, `Connection.setAutoCommit(false)` and a server-side cursor `ResultSet` can keep a transaction active until the query is drained and `commit()/rollback()` runs. Even read-only, long transactions consume DBMS resources or impede version cleanup depending on the DBMS.

Never flip `setAutoCommit(true)` mid-cursor to "release" the transaction, because toggling auto-commit may end the transaction and invalidate cursors/locators. Finish reading and close `ResultSet`/statement, then end the transaction per contract.

### 7.3. Cap concurrent exports

Bounding a queue **per job** is insufficient if hundreds of jobs run concurrently. Add admission control / a semaphore across jobs:

```java
java.util.concurrent.Semaphore exportSlots =
    new java.util.concurrent.Semaphore(4);

if (!exportSlots.tryAcquire()) {
    throw new IllegalStateException("Too many active exports");
}

try {
    // Call exportPages(...) or exportWithBoundedQueue(...).
} finally {
    exportSlots.release();
}
```

This illustrates single-instance coordination. The limit of 4 is illustrative; size it to your pool budget, DBMS resources, sink capacity, and replica count. In multi-instance deployments, a local semaphore does not enforce a cluster-wide limit.

## 8. Timeouts, cancellation, and incomplete results

A request may expire while:

1. Waiting for an admission slot or connection pool lease.
2. Waiting in `executeQuery()`.
3. Reading `ResultSet.next()`.
4. Waiting in `queue.put(...)` or `queue.take()/poll()`.
5. Waiting for the consumer to write to file/network.
6. Closing resources, ending transactions, or reporting status.

Timeouts differ in scope:

| Mechanism | Scope | What must NOT be assumed |
| --- | --- | --- |
| Pool acquisition timeout | Time waiting for a connection lease | Whether SQL ran if past that stage |
| `Statement.setQueryTimeout(...)` | Statement execution limit the driver attempts to enforce | That the entire pipeline/output stops on time |
| Driver socket/network timeout | Database network I/O | That HTTP/file consumers finished |
| Queue/semaphore timeout | Waiting for in-JVM resources | That server-side SQL was canceled |
| Interrupt/cancel virtual thread | Requests task termination | That the driver/DBMS immediately halted SQL |
| End-to-end job deadline | Business time limit | That partial output is automatically retracted |

If the consumer fails, signal the producer to stop and release `ResultSet`, `PreparedStatement`, and `Connection`. When a driver responds sluggishly to interrupts, use `Statement.cancel()`, network timeouts, or pool/driver abort mechanisms to bound stop latency. **Never promise instant cancellation.**

### 8.1. Sent output cannot be rolled back via JDBC

When an export has sent 70% of a file to a client and then fails, `rollback()` on the read transaction cannot retract bytes already transmitted. Safer operational practices:

- Write output to a **temporary file** and publish only once complete.
- Track job states (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`) and expose download paths only upon completion.
- For direct HTTP streaming, signal failure appropriately and ensure clients do not mistake a truncated stream for complete data.
- When content integrity matters, supply expected size or checksums where the protocol permits.

For pipelines **writing** to another sink, define separate transaction/idempotency semantics. Never treat `consumer.accept(page)` returning as proof data is durable if the consumer only enqueued unacknowledged work.

## 9. Checkpoints and retries across multi-page queries

When exporting millions of records takes a long time, restarting from scratch can be expensive or duplicate output. With keyset pagination, `lastSeenId` serves as a **progress cursor**, yet checkpoints must be persisted only after the previous page is confirmed by the sink per contract.

```text
Step 1: read page with ids 101 to 200
Step 2: consumer processes page and writes to destination
Step 3: destination acknowledges at defined durability level
Step 4: persist checkpoint lastCommittedId = 200
Step 5: continue reading WHERE event_id > 200
```

If a checkpoint is persisted **before** the consumer finishes, a crash can skip unwritten pages. If the consumer finishes writing and crashes **before** persisting the checkpoint, that page may be reprocessed on restart.

To reduce discrepancies:

- Use immutable IDs and deterministic ordering.
- Save checkpoints alongside export metadata, filters, and the chosen high-water mark.
- Make sinks idempotent or capable of detecting already-written pages; if exactly-once semantics are needed, implement a coordinated protocol rather than relying on `lastSeenId` alone.
- Never keep a `ResultSet`/connection across restarts to resume.
- Account for snapshots and updates/deletes occurring while the job runs.

**A keyset cursor tracks traversal progress, not an exactly-once guarantee.** Reading each row once at the SQL level does not guarantee the sink wrote every record once across failures.

## 10. Parameterization and SQL optimization for large read streams

Application-level backpressure only throttles flow after the DBMS prepares results. If queries are slow due to massive scans/sorts, wide projections, or missing indexes, a small queue will not fix the root cause.

Helpful practices:

- Select only **needed columns**; avoid `SELECT *` in large exports when full payloads are unnecessary.
- Use selective `WHERE` ranges and `ORDER BY` on indexed keys.
- With keyset, align next-page predicates with sort keys; add proper tie-breaker conditions for multi-column sorts.
- Use `PreparedStatement` for dynamic values; never concatenate user input into SQL.
- Never let slow consumers motivate raising fetch size indefinitely.
- Stream large LOBs with explicit connection lifecycles rather than materializing everything inside pages/queues.
- Keep transactions short when long snapshots are unnecessary; measure isolation and server-side cursor overhead.
- Never read all records into a `List` before calling the consumer; use bounded pages/buffers.

### Keyset with composite keys

When sorting by timestamps that may collide, stable traversal may require:

```sql
SELECT event_id, created_at, event_type
  FROM audit_events
 WHERE created_at > ?
    OR (created_at = ? AND event_id > ?)
 ORDER BY created_at, event_id
 LIMIT ?;
```

This illustrates `LIMIT` syntax; preserve other filters, matching indexes, and `NULL` or timestamp/timezone rules. Avoid sorting solely by non-unique `created_at` while storing only timestamp as the cursor, as tied rows may be skipped.

## 11. Measuring backpressure in production

A pipeline with healthy backpressure **slows the producer automatically** when the consumer lags, keeps memory bounded, and leaves the connection pool able to serve other workloads.

| Metric | What it reveals | Diagnostic question |
| --- | --- | --- |
| Queue depth and time queue stays full | Consumer falling behind | What percentage of time is the producer blocked? |
| Producer rate (rows/s) | Data retrieval speed | Do we actually need to read any faster? |
| **Confirmed** consumer rate (rows/s) | Sink bottleneck | Is data durably written or merely enqueued? |
| `queue.put/take` wait time | Backpressure at producer/consumer boundary | Is the queue constantly full or starved? |
| Page size in rows and bytes | Memory and payload distribution | Are there abnormally large rows? |
| Heap / GC pauses | Over-buffering, retained references | Does memory scale with job/queue count? |
| Active/idle/waiting connections | Pool connections held too long | Are many cursors stalling on consumers? |
| Connection hold time p95/p99 | Correlation with slow HTTP/sink | Are connections closed before output waits? |
| Query latency, lock waits, DB CPU | DBMS bottleneck | Do SQL/indexes need tuning or export throttling? |
| Job duration, cancellations, retries | Operational reliability | Are jobs timing out, canceling, or retrying? |
| Checkpoint lag | Acknowledged progress | Are reads running far ahead of durable completion? |

### 11.1. Metric analysis example

The numbers below are **synthetic illustrative data**, not a real JDBC benchmark:

| Configuration | Pool active p95 | Queue depth p95 | Additional heap | Completion rate |
| --- | ---: | ---: | ---: | ---: |
| Long cursor, writing straight to HTTP | 10/10 | No queue | 25 MiB | 5,000 rows/s |
| Long cursor + 1,000-page queue | 10/10 | 995 pages | 1.8 GiB | 5,100 rows/s |
| Keyset page 200, 3-page queue | 2/10 | 3 pages | 40 MiB | 5,000 rows/s |
| Keyset page 200 + optimized sink | 3/10 | 1 page | 45 MiB | 11,000 rows/s |

The table teaches one clear lesson: **enlarging the queue does not speed up the consumer**. While the sink stays at 5,000 rows/s, a huge queue mostly turns the rate mismatch into RAM pressure. Decoupling connections from consumption time and bounding the queue achieves the same throughput while protecting both the pool and memory.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `rs.next()` in a loop and appending every row to a `List` | RAM scales with total result size | Synchronous consumer, pagination, or bounded queue |
| Treating `setFetchSize(100)` as a hard cap of 100 rows in heap | Driver may buffer more rows | Test on the real driver and monitor heap |
| Using an unbounded queue between DB reader and slow sink | Backlog buildup and OOM | `ArrayBlockingQueue`/bounded flow, byte limits |
| Blocking in `queue.put()` while cursor/connection stay open | Connection pool tied up by slow sink | Close connection before enqueueing (page-based reading) |
| Very deep `OFFSET` pagination without measuring cost | DBMS scans/sorts heavily | Indexed keyset over stable keys |
| Using keyset without a tie-breaker key | Skips or duplicates rows sharing sort keys | Composite key predicates matching total order |
| Treating high-water mark as an absolute snapshot | May see updates or late commits | DBMS snapshots or immutable models when required |
| Enlarging page size or queue when the consumer is weak | Heap grows without throughput gains | Fix consumer bottleneck, throttle producer |
| Putting LOBs into queues as huge `byte[]` arrays | Pages are no longer byte-bounded | Stream/spool LOBs separately, cap byte sizes |
| Canceling a `Future` and assuming SQL stopped | Driver may still block on I/O | Cancel/timeout/close and reconcile |
| Marking a read page as completed | Premature checkpoint, data loss on crash | Checkpoint after sink acknowledgment |
| Assuming JDBC rollback retracts sent output | Destination file/HTTP may stay partial | Temp files, job states, and checksums |
| Bounding queue per job without capping concurrent jobs | Total heap/pool still overloaded | Instance/cluster-wide admission control |
| Optimizing solely for query throughput | Consumer, pool, and tail latency degrade | Measure end-to-end completion throughput and full pipeline resources |

## 13. Practice exercises

**Exercise 1 — Unbounded backlog.** A producer generates 12,000 rows/s while the consumer processes 4,000 rows/s. Without backpressure, roughly how fast does backlog grow?

*Answer:* Around 8,000 rows/second, while average rates hold and no other limit applies.

**Exercise 2 — Fetch size.** Does `ps.setFetchSize(200)` guarantee the app uses memory for only 200 rows across all drivers?

*Answer:* No. It is a fetch hint and drivers may buffer differently; DTOs, queues, and output buffers also consume memory.

**Exercise 3 — Connection hold time.** An API holds a streaming `ResultSet` open while writing to a slow HTTP response. Why can a 10-connection pool fill up even though each query takes only tens of milliseconds to fetch a batch?

*Answer:* Connections stay held during slow client writes; total connection hold duration includes far more than SQL execution time.

**Exercise 4 — Bounded queue.** A queue holds 4 pages, each with at most 250 rows, averaging 1 KiB per DTO. What is the estimated DTO payload in the queue before overhead?

*Answer:* 4 × 250 × 1 KiB = 1,000 KiB, roughly 0.98 MiB, excluding in-flight producer/consumer pages and driver buffers.

**Exercise 5 — Keyset consistency.** An export records `MAX(event_id)=10,000` and reads pages by ID. Is this guaranteed to be an exact snapshot of the database when max was taken?

*Answer:* No. Rows with lower IDs could commit late or be updated/deleted during the export, depending on isolation and data model.

**Exercise 6 — Checkpointing.** The consumer enqueued a page into an external queue without durable write confirmation yet. Should the checkpoint advance for that page?

*Answer:* No, if completion requires durable sink confirmation. Premature checkpointing can drop the page if the destination or job crashes.

**Exercise 7 — Task cancellation.** `producer.interrupt()` is called while the driver waits on the database. Is the JDBC statement guaranteed to stop and return the connection to the pool immediately?

*Answer:* No. Verify driver cancellation support, apply timeouts/cancel/cleanup, and inspect connection/transaction state.

## Conclusion

**Handling slow consumers in JDBC means controlling the entire data path, not merely tweaking `fetchSize`.** Backpressure can start by calling `ResultSet.next()` only when the consumer is ready, though that can hold connections open long. For large-scale exports, keyset pagination, **closing connections before handing pages to consumers**, and bounded queues keep memory controlled and shrink pool occupancy, at the trade-off of cross-page consistency semantics. Distinguish fetch size, page size, queue capacity, connection limits, and concurrent jobs; apply timeouts/cancellation, checkpoint only after sink confirmation, and measure completion throughput alongside heap, GC, queue depth, and connection hold time. When limits align with both DBMS and destination capacity, JDBC pipelines process large datasets reliably without letting slow consumers topple the service.
