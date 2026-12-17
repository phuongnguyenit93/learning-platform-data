# Pagination, batching, and streaming to reduce working set

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to handle bottlenecks or leaks. This lesson focuses on processing large datasets via **pagination, batching, and streaming** to bound the working set, reduce heap pressure, and prevent a single task from holding the entire dataset in memory.

A task may need to process millions of records without needing to hold millions of objects simultaneously. Reading full results into a `List`, parsing an entire file into an object graph, or creating an unbounded queue causes memory requirements to grow with total data size. Splitting data into small parts and releasing references after each part keeps memory usage nearly constant relative to page/batch size, buffer count, and concurrent task count.

## 1. What is the working set?

The **working set** is the set of data and state that a task must hold in memory at one time to continue processing. In the JVM, the working set may include:

- Objects currently being processed, related object graphs, and input data.
- Intermediate results after deserialization, transformation, validation, or joins.
- Read/write buffers, byte arrays, strings, and collection structures.
- Items waiting in queues or being processed concurrently.
- Caches, lookup maps, accumulating batches, and transaction state.
- Objects retained by frameworks/ORMs in persistence contexts or sessions.

The working set is not synonymous with total data at the source. A 20 GB file can be processed using a few fixed-size buffers if read sequentially. Conversely, a query returning 200,000 rows can consume multiple GB of heap if each row produces multiple objects, strings, and child collections.

### Total data, live data, and allocation rate

Distinguish three concepts:

- **Total data to process:** all records or bytes residing in a database, file, message broker, or other source.
- **Live set:** objects still referenced and not yet eligible for collection at observation time.
- **Allocation rate:** speed at which the application creates new objects, typically expressed in MB/s or bytes/s.

Reducing the working set primarily lowers the number of objects that must stay alive simultaneously. It can also reduce allocation if unnecessary copies and intermediate objects are avoided, though not always. A pipeline creating many short-lived objects can have a small live set yet a high allocation rate, leading to frequent GC activity. Conversely, a cache retaining objects long-term can produce a large live set despite a low allocation rate.

### Simple memory model

The working set of a pipeline can be estimated as:

\[
M_{working} \approx M_{base} + B \times S_{item} \times K + M_{buffers} + M_{inflight}
\]

Where:

- `M_base` is the baseline memory of the application and libraries.
- `B` is the number of items retained in a page or batch.
- `S_item` is the average object graph size of one item.
- `K` is a factor reflecting copies/intermediate states held simultaneously.
- `M_buffers` is memory for read/write buffers and shared buffers.
- `M_inflight` is memory for work executing in parallel or queued.

This is a capacity planning model, not an exact heap measurement. Object headers, alignment, references, collection capacities, String representations, native/direct memory, and framework structures can make actual size differ substantially from payload size.

## 2. Three processing approaches and when to use them

Pagination, batching, and streaming all bound retained data, while solving slightly different problems:

| Approach | How it works | Best suited when | Points to control |
|---|---|---|---|
| **Pagination** | Splits dataset into fixed-size groups, retrieving one group at a time | List APIs, table scans, data accessible by key/order | Page query cost, ordering stability, data mutations between pages |
| **Batch processing** | Groups items into processing/commit units before advancing to the next batch | Database writes, grouped API calls, checkpointed business processing | Batch size, transaction duration, retries, and idempotency |
| **Streaming** | Reads, transforms, and passes items or chunks as data arrives | Large files, events, response bodies, continuous data pipelines | Buffers, backpressure, producer/consumer rates, and stream lifecycle |

These approaches can be combined. For example, reading a database in pages of 500 records, processing each page in batches of 100 records, and sending each record into a bounded-queue streaming pipeline. What matters is that total items alive across all layers remain bounded.

## 3. Pagination: reading data page by page

Pagination splits a result set into multiple bounded parts. Each query returns only one page, sparing the application from materializing the full result set.

### Offset pagination

Offset pagination typically uses `LIMIT` and `OFFSET`:

```sql
SELECT id, created_at, status
FROM orders
ORDER BY created_at, id
LIMIT 500 OFFSET 1000;
```

The query fetches 500 rows after the first 1,000 rows. This is easy to understand and suits UIs requiring arbitrary page jumps on moderate datasets.

However, large offsets can be costly: the database may have to locate/read and discard many rows before returning the requested page. When data changes between queries, newly inserted or deleted rows ahead of the offset can cause later pages to duplicate or skip records. `ORDER BY` must establish a deterministic order; if sort columns are non-unique, results across queries can become unstable.

### Keyset pagination (seek pagination)

Keyset pagination uses key values from the last record of the previous page as the anchor for the next page:

```sql
SELECT id, created_at, status
FROM orders
WHERE (created_at, id) > (?, ?)
ORDER BY created_at, id
LIMIT 500;
```

The application passes `created_at` and `id` of the previous page's final row into the next query. The pair `(created_at, id)` produces a stable order if `id` is unique, sort columns are non-`NULL` (or have explicit `NULL` handling), and data types have consistent comparison semantics in the database. For databases not supporting tuple comparisons, an equivalent condition can be written:

```sql
WHERE created_at > ?
   OR (created_at = ? AND id > ?)
```

Keyset is typically more efficient than offset when traversing deep into large datasets, especially with an index matching filter/sort order. It fits sequential scans and continuation-cursor APIs.

Keyset does not automatically provide an immutable snapshot. If sort columns can mutate during a scan, records may shift position and be skipped or duplicated. For tasks needing consistency, use immutable keys, suitable snapshots/transactions, or establish a data cutoff (e.g., `created_at <= :cutoff`) and a policy for records arriving afterward.

### Cursor pagination

An API can return an opaque cursor instead of a page number. The cursor typically encodes the last page's key, filters, sort direction, or a snapshot token. The client sends the cursor to retrieve the next page. Cursors should be validated and signed or encrypted if they contain sensitive details; never trust client-modified cursor data.

Cursor pagination decouples clients from offsets and lets them resume from prior positions. However, cursors are tied to the filter/sort criteria used; changing filters mid-stream can invalidate the cursor.

### Choosing page size

Oversized pages increase heap, query time, payload size, and latency; undersized pages increase round trips, query overhead, and coordination costs. Base page size on:

- Object graph size after materialization, not just database byte size.
- Processing time per row and dependency costs.
- Memory allocated for concurrent requests and other buffers.
- API and database payload/timeout limits.
- Retry ability, checkpointing, and completion time per page.

For example, if one materialized item averages 4 KiB and a page holds 500 items, page data can take around 2 MiB before collection overhead, copies, and intermediate results. If 20 concurrent requests hold such pages, page items alone may require around 40 MiB. Measure `S_item` empirically with a heap profiler or allocation profiling.

## 4. Paging inside Java applications

A pagination loop should retain only the current page, process it, and drop references before fetching the next page.

Example with keyset pagination:

```java
import java.sql.SQLException;
import java.time.Instant;
import java.util.List;
import javax.sql.DataSource;

record Cursor(Instant createdAt, long id) {}

public void exportOrders(DataSource dataSource) throws SQLException {
    Cursor cursor = null; // null means the first page
    int pageSize = 500;

    while (true) {
        Cursor next = processPage(dataSource, cursor, pageSize);
        if (next == null) {
            break;
        }
        cursor = next;
    }
}

private Cursor processPage(DataSource dataSource,
                           Cursor cursor,
                           int pageSize) throws SQLException {
    List<OrderRow> page = fetchNextPage(dataSource, cursor, pageSize);
    if (page.isEmpty()) {
        return null;
    }

    for (OrderRow row : page) {
        writeOrder(row);
    }

    OrderRow last = page.get(page.size() - 1);
    return new Cursor(last.createdAt(), last.id());
}
```

This snippet illustrates the idea, assuming `fetchNextPage` handles a `null` cursor by querying the first page, subsequent pages use the previous page's last key, and `writeOrder` does not retain all data. Extracting page processing into its own method lets the `page` reference go out of scope when the method returns. GC does not necessarily run at that instant; what matters is ensuring no unnecessary live references remain to the old page.

Do not increase page size solely to cut query count without measuring the working set. If a page contains objects with bidirectional relationships or an ORM keeps them in the persistence context, data can stay retained even after the `page` variable loses references.

### Fetch only needed columns

Avoid `SELECT *` when a task only needs a few fields. Selecting only required columns cuts database network transfer, reduces materialized objects, and saves temporary memory. Where possible, push filtering, aggregation, or joins to the database to shrink data sent to the application, balancing against database CPU and load.

### Avoid N+1 queries during pagination

If every row on a page triggers an additional query, total round trips can explode. Consider joins, batch fetching, or querying by the page's ID set. However, overly wide joins can multiply row counts and inflate object graphs; inspect execution plans and result sizes.

## 5. Batch processing

Batching groups multiple items into a single processing unit. Batching is especially useful when per-item operations have high overhead, such as writing row by row to a database or calling an API per record.

### Batch size affects memory and throughput

Large batches can reduce round trips and boost processing efficiency, at the cost of retaining more objects and transaction state. Small batches shrink the working set and retry time, while potentially raising overhead.

An estimation model:

\[
M_{batch} \approx B \times (S_{input} + S_{intermediate} + S_{result})
\]

With a batch of 200 items, where each item has 2 KiB input, 3 KiB intermediate objects, and 1 KiB result, a rough estimate is:

\[
200 \times (2 + 3 + 1)\ \text{KiB} = 1,200\ \text{KiB} \approx 1.17\ \text{MiB}
\]

If 10 batches run in parallel and each holds full state, this can climb to nearly 11.7 MiB, excluding threads, queues, connections, object overhead, and buffers. Concurrency is therefore part of the memory budget alongside batch size.

### Writing to a database in batches

JDBC batch insert example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void insertOrders(DataSource dataSource,
                         Iterable<OrderRow> orders,
                         int batchSize) throws SQLException {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }
    String sql = "INSERT INTO order_archive(id, status) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            int pending = 0;

            try {
                for (OrderRow order : orders) {
                    statement.setLong(1, order.id());
                    statement.setString(2, order.status());
                    statement.addBatch();
                    pending++;

                    if (pending == batchSize) {
                        statement.executeBatch();
                        connection.commit();
                        statement.clearBatch();
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    statement.executeBatch();
                    connection.commit();
                    statement.clearBatch();
                }
            } catch (SQLException | RuntimeException e) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }
}
```

This snippet illustrates per-batch commits; `orders` must be sequentially iterable without materializing the entire dataset upfront. `executeBatch` behavior, update count results, optimal batch size, and driver support depend on the database/JDBC driver. If the third batch fails, the first two batches have already committed and cannot be rolled back by the current transaction; the job needs checkpointing or safe rerun capability.

In production, clarify:

- Whether each batch is an independent transaction or the entire job is one transaction.
- Whether operations are idempotent on retry; whether unique keys or upserts prevent duplicate writes.
- Whether checkpoints are saved after commit or before commit.
- How a failed record is handled: abort batch, retry, dead-letter, or log for separate handling.
- Whether long transactions hold locks, snapshots, or connections too long.

### Batching in ORMs

ORMs can retain loaded entities in the persistence context/session. Even after the application finishes a batch, entities may remain referenced by the session and steadily grow the heap. With Hibernate/JPA, depending on usage, you may need `flush()` to push changes to the database and `clear()` to evict entities from the persistence context after each batch. Understand impacts on dirty checking, cascades, lazy loading, and transactions before applying.

Conceptual example:

```java
int batchSize = 100;
int count = 0;

for (SourceRow row : source) {
    Entity entity = map(row);
    entityManager.persist(entity);
    count++;

    if (count % batchSize == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}

entityManager.flush();
entityManager.clear();
```

This is a conceptual pattern; transaction boundaries and ORM JDBC batching must be configured separately. `clear()` detaches managed entities from the persistence context; it does not replace committing and does not guarantee releasing objects if the application retains references elsewhere.

## 6. Streaming: processing data as it flows through

Streaming processes data item by item or chunk by chunk as the source supplies it, instead of waiting to load everything. A pipeline typically comprises:

\[
Source \rightarrow Read \rightarrow Transform \rightarrow Buffer \rightarrow Sink
\]

For example, reading a file line by line, parsing into records, validating, and writing to a database. If each stage finishes and hands data off, memory usage can stay nearly independent of total file size.

### Streaming a file line by line

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.function.Consumer;

public void importFile(Path path, Consumer<ImportRecord> sink) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        String line;
        while ((line = reader.readLine()) != null) {
            ImportRecord record = parse(line);
            validate(record);
            sink.accept(record);
        }
    }
}
```

`BufferedReader` retains only its read buffer, the current line, and objects needed by `parse`, `validate`, and `sink`. In this example, `Consumer` acts as the handoff to the sink; the sink must write/push data in a bounded manner without accumulating all records into a collection. Streaming truly bounds memory only when every downstream stage is also bounded.

With very long input lines, `readLine()` still creates a String for the entire line. If the format allows huge records, bound record size or use a token/chunk-based parser rather than reading an entire line into a String.

### Streaming JDBC results

JDBC `fetchSize` can ask the driver to retrieve rows in chunks instead of buffering the entire result set. Actual implementation depends on the driver and connection settings; `setFetchSize()` is a hint, not a guarantee that every driver uses a server-side cursor.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public void streamOrders(DataSource dataSource) throws SQLException {
    String sql = "SELECT id, status FROM orders ORDER BY id";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             sql, ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY)) {
        statement.setFetchSize(500);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                processRow(resultSet);
            }
        }
    }
}
```

`processRow` must process or hand off data in a bounded fashion rather than collecting all rows into a collection. Some drivers only use a cursor inside an open transaction (e.g., requiring auto-commit off); others require dedicated flags for cursor/fetch behavior to take effect. Check driver documentation and monitor heap during load tests. Cursors can keep transactions or snapshots open long, impacting vacuum, locks, or database resources; balance streaming against transaction hold times.

### Streaming bytes/chunks

For binary files or response bodies, read into a fixed buffer:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public void copy(InputStream input, OutputStream output) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    int read;

    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
```

The 64 KiB buffer is reused on each read. This avoids creating a byte array the size of the entire file. Clarify who owns and closes `input`/`output`; the method above merely uses the passed streams and does not close them. The caller or lifecycle owner must manage their lifecycles.

### Streaming JSON/XML and event parsers

APIs such as `readAllBytes()`, `readTree()`, or deserializing an entire JSON document into an object graph can retain the entire payload on the heap. For large data, consider token/event parsers (such as the Jackson streaming API) to handle each object or field and drop references before reading further.

Streaming parsers also have caveats: a massive token/string can still demand a large buffer; parsers may hold parent object context; application code might still accidentally collect everything into a list. Bound field/record sizes and inspect how the parser manages buffers.

## 7. Backpressure and bounded queues

In streaming pipelines, producer speed can exceed consumer speed. If the producer keeps creating objects and pushing them into an unbounded queue, the queue ends up holding the entire working set and the heap climbs continuously.

**Backpressure** slows down producers or rejects extra data when consumers cannot keep up. Common techniques include:

- Bounding queues by item count or total bytes.
- Making producers wait for a bounded duration when the queue is full.
- Having consumers signal upstream to slow down or pause reading.
- Limiting concurrently executing tasks.
- Early rejection, intentional dropping, or spilling to a durable queue when business semantics allow.

Bounded queue example in Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<ImportRecord> queue = new ArrayBlockingQueue<>(500);

// Runs on producer thread.
void produce(BlockingQueue<ImportRecord> queue) throws InterruptedException {
    while (hasNextRecord()) {
        ImportRecord record = readNextRecord();
        queue.put(record);
    }
}

// Runs concurrently on a separate consumer thread.
void consume(BlockingQueue<ImportRecord> queue) throws InterruptedException {
    while (running) {
        ImportRecord next = queue.take();
        process(next);
    }
}
```

These two loops are two parts of a pipeline and must run concurrently on separate threads, not sequentially on one thread. Real applications also need consumer termination signals, stop mechanisms, timeouts, exception handling, and shutdown logic. `put()` can block forever if the consumer dies; consider `offer(record, timeout, unit)` and define timeout handling.

A queue bounded solely by item count can still consume too much memory if item sizes vary greatly. When payloads vary in size, bound by bytes or enforce a maximum size per item. Monitor queue depth, queue bytes, oldest item age, and wait time.

## 8. Bounded concurrency: limiting in-flight work

Even with finite queues, running too many batches in parallel can inflate the working set. If each task retains a 5 MiB batch and 40 tasks run concurrently, batches alone can hold around 200 MiB.

A rough concurrency budget:

\[
M_{parallel} \approx N_{active} \times M_{per\ task} + M_{queue}
\]

`N_active` is active task count and `M_per task` is the peak or high-percentile working set of one task. Bound both active tasks and queues. Do not submit millions of `CompletableFuture` tasks to an executor with an unbounded queue merely because each task is small.

Example executor with fixed workers and bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int workers = 4;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

`CallerRunsPolicy` makes the submitting thread execute the task when the executor is saturated, which can create natural backpressure. This policy is unsuitable everywhere—for instance, event loop threads or latency-strict request threads. `AbortPolicy` can be used to reject explicitly and handle overload cleanly. Choose rejection policies based on context without breaking caller protocols.

## 9. Checkpointing, retries, and consistency

Paged/batched processing often runs long and can be interrupted. A **checkpoint** records the last successfully processed position so the job can resume without starting over from scratch.

Checkpoints can be:

- The last processed key in keyset pagination.
- A byte offset or record position in a file.
- An acknowledged message ID or sequence number.
- The last committed page/batch in a database.

Checkpoints must be updated consistently with processing outcomes. Recording a checkpoint before committing data can cause a crash to skip uncommitted work. Committing data without recording the checkpoint can cause reruns to reprocess already committed work. Therefore, writes must be idempotent, or results and checkpoints must be committed atomically in the same transaction where possible.

For example, a job processing orders by ID:

1. Read IDs greater than `last_processed_id` in ascending order.
2. Process a batch and write results using a unique key to avoid duplicate inserts.
3. Commit results together with the checkpoint in the same transaction if data resides in the same database.
4. Advance to the next batch only after a successful commit.

If the sink is an external service, distributed transactions are not always available. Idempotency keys, outbox/inbox patterns, or deduplication mechanisms can enable safe retries.

## 10. Ways streaming benefits are accidentally lost

A pipeline may start with streaming yet still consume memory proportional to total data if any layer accumulates results:

- Using `Files.readAllLines()` or `InputStream.readAllBytes()` on large files.
- Querying a `ResultSet` and mapping all rows into a `List` before processing.
- Calling `Stream.toList()` or `collect(toList())` on very large sources.
- Pushing all elements into an unbounded queue.
- Caching full response bodies or payloads for debugging.
- Letting an ORM keep entities in the persistence context after batches finish.
- Spawning async tasks holding references to payloads until completion.
- Using an unbounded retry queue when downstream fails.
- Logging full objects/payloads or storing exception contexts carrying huge object graphs.

Inspect the entire data path from source to sink. Accumulation at a final stage still grows the heap even when the reader streams in chunks.

## 11. Measuring working set and effectiveness

Do not pick batch sizes by intuition alone. Measure heap and processing behavior under representative workloads.

### Metrics to track

| Group | Metric | Meaning |
|---|---|---|
| Heap | Used, committed, max, and post-GC live set | Shows whether data is released after each page/batch |
| Allocation | Allocation rate, object allocations by class | Detects excessive intermediate objects or payload copies |
| GC | Young/old GC count, pause time, promotion, allocation failures | Reveals if batching/streaming raises GC pressure or retains objects long |
| Pipeline | Page/batch size, active batches, queue depth/bytes, processing time | Correlates configuration with working set and throughput |
| I/O | Fetch latency, database round trips, read/write throughput | Determines whether small batches add excessive I/O overhead |
| Output | Records/sec, error rate, retries, checkpoint lag | Evaluates efficiency and resilience |
| Container | RSS/working set, direct memory, and memory limit | Detects off-heap memory and OOM kill risk |

### Observing with JVM tools

- **JFR:** inspect allocation samples, object allocations by thread/class, GC, and execution time.
- **GC logs:** inspect GC frequency, pauses, post-GC heap, and promotion trends.
- **Heap histogram/heap dump:** identify classes holding many objects and reference paths keeping objects alive.
- **Native Memory Tracking:** when enabled, helps analyze certain JVM native memory groups; does not represent all kernel/container memory.
- **Application metrics:** record batch size, queue depth, active tasks, stage durations, and retained bytes.

A useful experiment is running the same workload across multiple batch sizes—such as 100, 250, 500, and 1,000 items. Compare throughput, p95/p99 processing time, peak heap, post-GC live set, allocation rate, GC pauses, and error counts. Pick the balance between throughput and memory headroom.

### Confirming the working set actually shrinks

After a page or batch finishes, inspect post-GC heap or live object trends. If heap grows batch after batch without stabilizing, references are likely retained in caches, collections, sessions, or queues. If heap fluctuates widely while post-GC live set stays flat, allocation rate is high without necessarily indicating a leak. Combine heap dumps, allocation profiles, and GC logs to distinguish them.

## 12. Combined example: importing a large file into a database

Suppose a file contains 5 million CSV records. Each parsed record averages 1.5 KiB; loading everything into one list would require roughly:

\[
5,000,000 \times 1.5\ \text{KiB} \approx 7.15\ \text{GiB}
\]

Actual usage would be even higher due to `ArrayList`, references, Strings, byte arrays, object headers, and intermediate data. A container with a 4 GiB heap limit cannot hold the entire set.

Stream-and-batch design:

1. Read the file line by line with `BufferedReader`.
2. Parse and validate each record.
3. Add valid records into a batch of up to 250 items.
4. When the batch is full, write via JDBC batch and commit.
5. Record a checkpoint for the committed record position.
6. Clear the batch or create a new batch, then continue reading.
7. Cap concurrent batches; initially run only one batch at a time.

If each record takes 1.5 KiB and a batch has 250 items, record objects take roughly 375 KiB. Adding read buffers, JDBC driver buffers, statement parameters, transaction state, and intermediate objects still requires measurement, yet the working set is vastly smaller than holding 5 million records. Increasing concurrency to 8 batches can multiply record memory roughly 8x; therefore, do not add workers without recalculating the budget.

When the database slows down, the file-reading producer must be throttled by the finite batch/queue. If the producer keeps reading fast and buffering records in a queue, streaming benefits disappear. If a batch fails, determine whether commit occurred, roll back the current portion, and retry safely using unique keys or checkpoints.

## 13. Choosing the right strategy

| Need | Recommended strategy | Reason |
|---|---|---|
| List API needing page jumps | Offset pagination for moderate sets; keyset/cursor for large sets or infinite scroll | Balances usability and query cost |
| Scanning millions of rows by key | Keyset pagination or database cursor | Avoids large offsets and keeps each chunk bounded |
| Importing large files | Streaming reader + batched writes | Avoids materializing entire files and cuts write round trips |
| Exporting large files | Cursor/page reads + streaming writer | Writes output incrementally, avoids holding full output |
| Sending many API requests | Batch endpoints if supported, bounded concurrency and finite queues | Cuts overhead while controlling downstream load |
| Continuous event processing | Streaming consumer with backpressure and checkpoints | Regulates pace and recovers from failures |
| ORM updating many entities | Batched writes, flush/clear per suitable chunk | Bounds persistence context and dirty checking |

No single page or batch size is optimal for every system. Choose based on actual object sizes, heap/container limits, processing times, throughput, latency, transaction semantics, and retry needs.

## 14. Implementation and verification workflow

1. **Measure baseline:** record heap live set, allocation rate, GC, processing time, and throughput under the current implementation.
2. **Locate retention sources:** database results, file parsers, collections, ORM sessions, queues, caches, or async tasks.
3. **Choose work boundaries:** page size, batch size, chunk size, and concurrency; estimate peak memory.
4. **Design ordering and checkpoints:** select keyset/snapshot, transaction boundaries, idempotency, and retry behavior.
5. **Bound every buffer/queue:** inspect producer, transform, and sink layers; configure timeouts and backpressure.
6. **Re-measure under representative load:** compare throughput, latency, peak heap, post-GC live set, allocations, and errors.
7. **Test failure scenarios:** slow downstream, failed batches, process restarts, malformed records, and data changing mid-scan.
8. **Monitor post-deployment:** alert on rising queues, steadily rising post-GC heap, abnormal allocation rates, checkpoint lag, and rising retries.

When tuning, change only one variable or a clearly related group (such as page size or concurrency) so cause and effect stay clear. A change that shrinks heap while overloading the database or lengthening transactions is not a system-wide improvement.

## 15. Key takeaways

- The working set is the data and state that must stay in memory at one time; it differs from total data to process.
- Pagination bounds rows retrieved per call; keyset/cursor pagination usually outperforms offset when scanning large datasets.
- Batching groups work to cut overhead, yet oversized batches or too many concurrent batches inflate heap and transaction state.
- Streaming reads/transforms/writes incrementally; benefits vanish if any layer accumulates all data or uses an unbounded queue.
- Backpressure, finite queues, and bounded concurrency keep pending/in-flight items within budget.
- Checkpoints must stay consistent with commits; retries require idempotency or duplicate-write prevention.
- ORM persistence contexts, caches, async tasks, and logs can keep references after a batch finishes.
- Measure live set, allocation rate, GC, queues, throughput, and latency to choose page/batch sizes from empirical data.

Pagination, batching, and streaming enable applications to handle large datasets without holding everything on the heap. Combining sensible work chunk sizes, clear reference lifecycles, finite queues, and safe checkpoints allows runtimes to sustain a stable working set, lower GC pressure, and recover smoothly when load or dependencies fluctuate.
