# Batching Data and Choosing an Appropriate Batch Size

## 1. Why Batch Data?

In the **DATA_PROCESSING** module, pipelines commonly read data from collections, files, queries, or event sources, then normalize, filter, transform, group, join, and aggregate using Java Collections, the Stream API, or batch, streaming, and distributed frameworks. Loading all data into memory before processing a massive file or unbounded stream can inflate the JVM heap, trigger heavy garbage collection, and eventually exhaust resources. Conversely, sending records one by one to a database or remote service forces each record to pay unnecessary per-call, round-trip, transaction, or network overhead.

**Batching / chunking** groups a bounded number of items into one unit of work. For example, with 10,003 records and a limit of 1,000 records per batch, you get **10 full batches of 1,000 records and one trailing batch of 3 records**. Even though the final batch is small, it must still be processed or routed to an explicit error state—never dropped.

A batch can represent:

- **Read batch:** rows fetched per JDBC round-trip, lines buffered from a file, or messages polled from a broker.
- **Transform batch:** the input unit for parsing, normalization, filtering, or enrichment.
- **Aggregation batch:** a set of changes combined into partial aggregates or state updates.
- **Write batch:** rows in one JDBC batch execution, records in one API request, or one output file.
- **Commit/checkpoint batch:** the boundary confirmed durably so resume/retry is safe.
- **Time-based micro-batch:** data accumulated over a short interval before executing a processing cycle.

These batches **do not have to share the same size or boundaries**. For instance, JDBC may fetch 500 rows at a time, transform in batches of 2,000 records, and write to a sink in batches of 250. Separate each layer so you do not misinterpret a single `batchSize` parameter.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish batching by **record count, byte size, wait time**, and processing-window micro-batches.
2. Estimate memory budgets with multiple concurrent batches and parallel tasks.
3. Choose batch sizes balancing **throughput, latency, retry cost, sink limits**, and data correctness.
4. Write Java 17 code reading an `Iterable` in bounded batches without retaining the entire source in RAM.
5. Use Collections, the Stream API, JDBC, and event-processing patterns without creating unbounded buffers.
6. Write outputs and checkpoints safely when batches may be reprocessed, partially fail, or contain duplicates.
7. Design measurements/benchmarks to tune `batchSize` on real data instead of guessing.

## 2. An Example: From Record-by-Record to Batched Processing

Suppose 10,003 transactions must be written to a sink. Each sink call incurs fixed setup/round-trip overhead in addition to per-record processing cost.

| Strategy | Records per Batch | Sink Calls | Notes |
| --- | ---: | ---: | --- |
| Per-record | 1 | 10,003 | High per-call overhead |
| Small batch | 100 | 101 | Fewer calls, trailing batch of 3 |
| Medium batch | 1,000 | 11 | Fewer calls, needs more RAM and longer wait |
| Very large batch | 10,000 | 2 | Risk of high RAM, long transactions, costly retries |
| Entire dataset | 10,003 | 1 | Unsafe for large or unbounded sources |

In the table above, call count is calculated as:

\[
N_{\text{batches}} = \left\lceil \frac{N_{\text{records}}}{B} \right\rceil,
\]

where `B > 0` is max records per batch. This formula applies strictly to **count-based batching**, not when batches are also constrained by bytes, wait time, or grouping keys.

You cannot conclude a 10,000-row batch beats 1,000 merely because it makes fewer calls. A huge call can exceed payload limits, hold database locks too long, trigger heap spikes, delay early records in the batch, or force a retry to reprocess nearly 10,000 records on error.

### 2.1. Three Competing Objectives

- **Throughput:** records successfully processed per second.
- **Latency:** time from record arrival until durable processing/commit.
- **Resource & recovery cost:** RAM, CPU, I/O, transactions, retry blast radius, and failure scope.

Increasing batch size generally **amortizes fixed per-batch overhead**, yet does not guarantee lower latency; especially on sparse streams, early records wait longer to fill the batch. Identify workload priorities: historical backfills may prioritize throughput, while event-driven price updates may prioritize latency.

## 3. Ways to Define Batch Boundaries

### 3.1. Count-Based Batching

A batch accepts up to `maxRecords` elements. This is simplest when records are uniform in size and processing cost.

~~~text
B = 4
Input:  a b c d e f g h i j
Batches:
  #1:  a b c d
  #2:  e f g h
  #3:  i j
~~~

Weakness: 100 tiny JSON records might be a few KB, while 100 records with large arrays or text fields can be many MB. Bounding count alone **does not guarantee byte limits**.

### 3.2. Byte-Based Batching

Accumulate only until estimated or serialized bytes reach `maxBytes`. Useful when APIs, brokers, or networks impose request size caps.

Distinguish carefully among:

- **Serialized wire payload** size.
- **Java heap object** size, including headers, references, Strings, maps, and structural overhead.
- **Compressed size**, which rarely converts from uncompressed size via a fixed constant.
- **Actual request size**, including headers, metadata, framing, and batch envelopes.

If a sink contract caps **serialized request size**, checking rough RAM byte estimates is not enough; leave envelope headroom or measure serialized request size directly before sending. Oversized records that exceed a single-batch limit must have an explicit **oversized record** path; never emit an over-limit batch just to push it through.

### 3.3. Time-Based Batching

Flush the batch once `maxWait` elapses from a contractual start point (e.g., when the first item enters the buffer), even if `maxRecords` is not reached. This bounds buffer dwell time.

~~~text
Flush if:
  record count >= maxRecords
  OR bytes >= maxBytes
  OR wait time >= maxWait
~~~

Streaming systems usually **combine all three**. Clearly specify timer triggers, timer precision, empty-batch suppression, and records arriving right at the deadline.

### 3.4. Key or Business Transaction Boundaries

Some sinks require batches containing records from the same partition/customer or transaction. Batch limits then also depend on **grouping keys** or **transaction boundaries**. Never create an unbounded buffer for a hot key just to "keep every record for one customer in one batch."

If an operator must see an entire group, use external aggregation, state stores, partial aggregates, or mergeable grouping rather than an unbounded batch.

### 3.5. Batching Is Different from Event-Time Windows

A **batch** is an execution/write unit, whereas a **window** is a semantic time-based dataset slice.

For example, an event-time window `[10:00,10:05)` may receive millions of events spanning many execution batches. Conversely, a 1-second micro-batch may hold events belonging to multiple event-time windows due to late arrivals.

Never infer a record's business date or window from when its batch flushes. Window assignment must follow `eventTime`, timezone, watermarks, and published late-event rules.

## 4. Estimating Memory Budgets

Before picking a batch size, determine how many buffers can exist **simultaneously**.

Let:

- `M_budget`: total memory budget allocated **to the stage under consideration**, smaller than overall process/JVM memory; fixed baseline and temporary needs must be subtracted before sizing batch buffers.
- `M_fixed`: baseline process overhead, state stores, caches, connections, indexes, GC headroom, and other data.
- `P`: number of batches currently executing in parallel.
- `Q`: maximum number of queued batches waiting.
- `s`: reserved RAM bytes per record, including objects and buffer structures.
- `B`: maximum records per batch.

A rough design approximation:

\[
M_{\text{peak}}
\approx M_{\text{fixed}} + (P+Q)\times B \times s
+ M_{\text{temporary}}.
\]

With `M_available = M_budget - M_fixed - M_temporary`, a conservative constraint is:

\[
B \le \left\lfloor
\frac{M_{\text{available}}}{(P+Q)\times s}
\right\rfloor.
\]

This formula **is not an exact Java heap predictor**: object graphs involve sharing, GC generations, serialization, thread stacks, and other state. It acts as a sanity check to detect designs that exceed budgets upfront.

### 4.1. Calculation Example

Suppose at most **256 MiB** is available for buffers after fixed costs, temporaries, and headroom. There are `P=4` active batches and `Q=4` queued batches, budgeting **8 KiB** RAM per record:

\[
B_{\max} \le \frac{256\times 1024\ \text{KiB}}{8\times 8\ \text{KiB}}
=4096\ \text{records}.
\]

This is an **approximate upper bound** under those assumptions, not a recommended default size. Start benchmarking around 256, 512, 1,024, and 2,048 while watching heap, GC, p95 latency, and retries before increasing further.

If record sizes have a long tail, never use only the **mean**. Inspect p95/p99 distributions, cap individual record sizes, test worst-case payloads, or combine **maxRecords + maxBytes** so one giant payload cannot blow the budget.

### 4.2. Bounding Queued Batches

A common bug:

~~~java
for (List<Row> batch : batches) {
    executor.submit(() -> send(batch));
}
~~~

If `executor` accepts tasks into an unbounded queue, a reader faster than the sink causes queued batches to pile up. Even when **each batch is small**, total memory grows without bound.

Cap **concurrency and queue capacity**, e.g., a bounded-queue `ThreadPoolExecutor` with a rejection policy, or a `Semaphore` capping in-flight tasks. Upon reaching capacity, slow or pause upstream via **backpressure** instead of buffering endlessly.

### 4.3. Off-Heap Budgets

Certain JDBC drivers, network clients, compression libraries, or streaming engines also consume native/direct memory, socket buffers, file caches, and external process memory. Setting `-Xmx` for the Java heap is insufficient to bound total process RSS. Monitor **heap, GC, direct/native memory, RSS, and state store usage** for your actual architecture.

## 5. Time Cost: Why Optimal Batch Size Is Not Maximum Size

A simple model:

\[
T(B) \approx T_0 + B\times t_r,
\]

where:

- `T_0`: fixed overhead per batch, e.g., network round-trip or transaction setup.
- `t_r`: average processing time per record.
- `B`: records in the batch.

Single-worker sequential throughput without other bottlenecks is:

\[
Throughput(B) \approx
\frac{B}{T_0 + B\times t_r}.
\]

Increasing B shrinks per-record fixed overhead `T_0/B`. Yet the model ignores database locks, tail latency, contention, compression, CPU spikes, memory pressure, errors, and throttling. In practice, throughput often **peaks and then drops** when B becomes too large.

### 5.1. Latency Includes Batch Fill Time

If events arrive steadily at `r` records/sec, fill time for a batch is roughly:

\[
T_{\text{fill}}\approx \frac{B}{r},
\]

as a rough estimate. Earlier records wait for later records; thus end-to-end latency includes:

\[
Latency \approx WaitInBuffer + ProcessingTime + SinkAckTime.
\]

On sparse streams, a 1,000-record batch can take a long time to fill. `maxWait` flushes partial batches, yet timers do not eliminate processing time or downstream queue backlogs. Measure p95/p99 per **record**, not just per batch.

### 5.2. Retries Change the Optimization Trade-Off

If a sink fails near the end of a 10,000-record batch and the API only allows retrying **the whole batch**, reprocessing costs far more than with 500-record batches. If the sink reports per-item status, you can retry only the failed subset—provided you know **which items committed** so none duplicate.

Large batches widen the *failure blast radius* when commit boundaries align with batches. Balance throughput against **retry cost, rollback cost, lock duration, and recovery time objective (RTO)**.

### 5.3. SLA Constraints

Suppose an SLA requires most records to be confirmed within 200 ms. If merely waiting to fill a batch can take 500 ms, that batch size violates the goal despite high average throughput. Use smaller batches, shorter flush timers, or fewer queued batches rather than blindly adding concurrency.

## 6. Java 17: Count-Based Batching Without Retaining the Whole Source

The example below consumes `Iterable<T>` and `Iterator<T>`, avoiding creating a giant `List` from a file or query result. Each batch goes synchronously to a `BatchSink`. If the sink throws, the method halts and **does not advance source progress**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class FixedSizeBatchExample {

    @FunctionalInterface
    interface BatchSink<T> {
        void accept(long batchNumber, List<T> rows)
                throws Exception;
    }

    static <T> void processBatches(
            Iterable<T> source,
            int maxRecords,
            BatchSink<T> sink) throws Exception {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        if (maxRecords <= 0) {
            throw new IllegalArgumentException(
                "maxRecords must be positive");
        }

        List<T> buffer = new ArrayList<>(maxRecords);
        long batchNumber = 0L;

        for (T row : source) {
            // Illustrative policy: null records are disallowed.
            Objects.requireNonNull(row, "source row");
            buffer.add(row);

            if (buffer.size() == maxRecords) {
                batchNumber = Math.addExact(batchNumber, 1L);
                // Immutable snapshot; sink never receives the mutable buffer.
                sink.accept(batchNumber, List.copyOf(buffer));
                // Clear buffer only after sink returns successfully.
                buffer.clear();
            }
        }

        if (!buffer.isEmpty()) {
            batchNumber = Math.addExact(batchNumber, 1L);
            sink.accept(batchNumber, List.copyOf(buffer));
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> source = List.of(
            "e-1", "e-2", "e-3", "e-4", "e-5",
            "e-6", "e-7", "e-8", "e-9", "e-10"
        );

        processBatches(source, 4, (number, batch) ->
            System.out.println(number + ": " + batch));

        // 1: [e-1, e-2, e-3, e-4]
        // 2: [e-5, e-6, e-7, e-8]
        // 3: [e-9, e-10]
    }
}
~~~

### 6.1. Sound Properties of the Example

- **Does not retain the whole source in algorithm buffers:** buffer holds at most `maxRecords`; even though `main` constructs a small `List`, `processBatches` accepts any sequential `Iterable`.
- **Never drops the tail:** after the loop, any remaining items are flushed.
- **Emits no empty batches:** on empty input, sink is never called.
- **Validates bounds:** `maxRecords <= 0` fails immediately.
- **Does not expose mutable buffers to the sink:** `List.copyOf(buffer)` creates a read-only snapshot, assuming element contents themselves are not mutated afterward.
- **Preserves source iteration order:** if the `Iterable` has deterministic order, batches preserve it; never infer business order if the source is unordered.
- **Stops on sink failure:** no `catch` block silently swallows a failed batch.

### 6.2. Production Additions Needed

The example bounds **count only**, not bytes or wait time. It also provides no transactions or offsets/checkpoints.

A sequential `batchNumber` within **one scan** is not a stable idempotency key if inputs are re-read in a different order or new records are inserted. For partitioned sources, use `sourceSnapshotId`, `partitionId`, `startOffset/endOffset`, or authoritative `eventId` values to define batch scope and prevent duplicate writes.

A `BatchSink` may write part of a batch before throwing; thus "sink threw an exception" does not prove zero rows committed. Use **transactions**, idempotent item keys, or reconciliation protocols to identify committed items before retrying.

### 6.3. Why Not Use subList and Assume Memory Savings?

~~~java
List<Row> batch = allRows.subList(from, to);
~~~

`subList` is normally a **view over the original list**, not an independent copy. If `allRows` holds millions of records, keeping `subList` views prevents garbage-collecting the backing list; mutating the backing list can also break views or alter elements unexpectedly.

If you already hold a `List` to slice in place, `subList` can work for short-lived processing without mutating the backing list. To obtain independent batches, use `List.copyOf(allRows.subList(from,to))` and release the source list once done. For huge inputs, **stream incrementally from the start** as in the previous example.

## 7. Java 17: Bounding Both Record Count and Bytes

When record sizes vary widely, enforce **at least two thresholds**: max records and max bytes. Records exceeding `maxBytes` alone must be rejected or routed separately; never emit an over-limit batch.

The example below measures **UTF-8 payload bytes of one field** for illustration. Production systems must compute/measure **total serialized request bytes plus envelope overhead** per the sink contract.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.ToLongFunction;

public class SizeBoundedBatchExample {

    @FunctionalInterface
    interface Sink<T> {
        void write(List<T> batch) throws Exception;
    }

    static <T> void sendBounded(
            Iterable<T> rows,
            int maxRecords,
            long maxBytes,
            ToLongFunction<T> sizeInBytes,
            Sink<T> sink) throws Exception {

        Objects.requireNonNull(rows, "rows");
        Objects.requireNonNull(sizeInBytes, "sizeInBytes");
        Objects.requireNonNull(sink, "sink");
        if (maxRecords <= 0 || maxBytes <= 0) {
            throw new IllegalArgumentException("Invalid limits");
        }

        List<T> batch = new ArrayList<>(maxRecords);
        long bytes = 0L;

        for (T row : rows) {
            Objects.requireNonNull(row, "row");
            long rowBytes = sizeInBytes.applyAsLong(row);
            if (rowBytes < 0 || rowBytes > maxBytes) {
                throw new IllegalArgumentException(
                    "OVERSIZED_OR_INVALID_RECORD");
            }

            boolean countFull = batch.size() == maxRecords;
            boolean byteFull = rowBytes > maxBytes - bytes;
            if (!batch.isEmpty() && (countFull || byteFull)) {
                sink.write(List.copyOf(batch));
                batch.clear();
                bytes = 0L;
            }

            batch.add(row);
            bytes = Math.addExact(bytes, rowBytes);
        }

        if (!batch.isEmpty()) {
            sink.write(List.copyOf(batch));
        }
    }

    record Payload(String id, String body) {}

    public static void main(String[] args) throws Exception {
        List<Payload> events = List.of(
            new Payload("e-1", "abc"),
            new Payload("e-2", "12345"),
            new Payload("e-3", "x"),
            new Payload("e-4", "yz")
        );

        sendBounded(
            events,
            3,   // maxRecords
            6L,  // maxBytes, counting body bytes only in this demo
            p -> p.body().getBytes(StandardCharsets.UTF_8).length,
            batch -> System.out.println(
                batch.stream().map(Payload::id).toList()
            )
        );

        // [e-1]
        // [e-2, e-3]
        // [e-4]
    }
}
~~~

### 7.1. Why Check `rowBytes > maxBytes - bytes`?

Since `bytes` stays between 0 and `maxBytes`, subtracting avoids overflowing `long` during `bytes + rowBytes` in the guard check. Once room is confirmed, `Math.addExact` acts as a secondary check for arithmetic consistency.

If records have `rowBytes == 0`, the count cap still prevents accumulating infinite empty-payload records. Remember this only estimates payload size: **0 payload bytes does not mean 0 RAM bytes** because objects and metadata still carry overhead.

### 7.2. Why Not Silently Push Oversized Records Through?

If a 12 MiB record hits a sink capped at 8 MiB per request, enlarging buffers or adding concurrency will not fix the failure. Explicit options:

- **Reject/quarantine:** log source, reason code `RECORD_TOO_LARGE`, size, and schema version.
- **Externalize:** write large payloads to object storage and pass references if the sink contract allows.
- **Split record:** only if the format and business contract genuinely support splitting and reassembling accurately.
- **Raise sink limits:** requires evaluating official limits, infrastructure, and authorization.

Never arbitrarily truncate UTF-8 strings mid-byte or drop fields just to squeeze a valid event into a batch.

## 8. Batching and the Java Stream API

Java `Stream` provides `map`, `filter`, `flatMap`, `collect`, `reduce`, `groupingBy`, and more. However, **the Stream API does not automatically provide resource-bounded batching**, especially with collectors that retain everything.

### 8.1. Collectors Can Retain All Records

~~~java
List<Payment> all = payments.stream()
    .filter(this::isValid)
    .toList();
~~~

If `payments` is huge, `toList()` holds every result in RAM. Likewise:

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        Collectors.groupingBy(Payment::customerId)
    );
~~~

Default `groupingBy` builds a list per group, scaling memory with **N records**. When only per-customer sums/counts are needed, downstream `reducing`, `counting`, or `toMap(..., merge)` reduces state to **K keys**, though huge K still needs handling.

### 8.2. Streams Do Not Replace Cursors and Checkpoints

A `Stream` is generally consumed once; it has no built-in crash resume, broker offsets, or sink transactions. You can use Stream operations **inside each batch**:

~~~java
for (List<Payment> batch : batches) {
    List<Payment> normalized = batch.stream()
        .map(this::normalize)
        .filter(this::valid)
        .toList();

    writeBatch(normalized);
}
~~~

This snippet illustrates the pattern (assuming `batches`, `Payment`, `normalize`, `valid`, and `writeBatch` are defined). If a group's records span multiple batches, per-batch aggregation emits **partial aggregates** that must be merged downstream; never treat each batch as a complete group.

### 8.3. Parallel Streams and State Safety

`parallelStream()` alters execution schedules and side-effect ordering. Avoid `parallelStream().forEach(batch -> writeBatch(batch))` when the sink requires ordering, idempotency, or source checkpoints without a dedicated protocol. If parallelism is needed, define clearly:

- Which work is independent by key/partition.
- Bounded concurrency and bounded queues.
- How per-key ordering is preserved **within each key**.
- How partial results merge and errors are handled.
- How progress commits only after related tasks truly finish.

`ConcurrentHashMap` prevents certain races **within a single JVM**, yet does not deliver end-to-end exactly-once across nodes and sinks.

## 9. Choosing Batch Sizes for JDBC and Databases

Databases gain clear benefits from batching via fewer round-trips and prepared statement reuse. Separate **fetch size** when reading from **write batch size** when writing.

### 9.1. JDBC Reading

`Statement.setFetchSize(n)` is a **hint** to the JDBC driver for how many rows to fetch per trip. Actual behavior depends on the driver, cursor mode, autocommit, database, and connection settings.

~~~java
try (PreparedStatement st = connection.prepareStatement(
        "SELECT id, amount FROM payments WHERE id > ? ORDER BY id")) {
    st.setLong(1, lastSeenId);
    st.setFetchSize(500);

    try (ResultSet rs = st.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            BigDecimal amount = rs.getBigDecimal("amount");
            // Stream-process or enqueue into a bounded batch.
        }
    }
}
~~~

This illustrative snippet assumes `connection`, `lastSeenId`, and JDBC imports exist. `setFetchSize(500)` **does not guarantee** the driver holds only 500 rows in RAM. Verify real driver behavior and monitor heap on large queries.

`ORDER BY id` yields deterministic ordering if `id` is a stable unique key. Against mutating tables, use snapshots or bounded keyset pagination to avoid skipping or duplicating rows. Tracking only `lastSeenId` misses INSERT/UPDATE/DELETE on older IDs and cannot replace CDC.

### 9.2. JDBC Batch Writing

A basic write pattern using caller-managed transactions:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

record PaymentRow(String eventId, BigDecimal amount) {}

static void insertBatch(Connection connection,
                        List<PaymentRow> rows)
        throws SQLException {

    String sql = """
        INSERT INTO payments(event_id, amount)
        VALUES (?, ?)
        """;

    try (PreparedStatement ps =
             connection.prepareStatement(sql)) {
        for (PaymentRow row : rows) {
            ps.setString(1, row.eventId());
            ps.setBigDecimal(2, row.amount());
            ps.addBatch();
        }
        ps.executeBatch();
    }
}
~~~

**This is not a complete auto-committing/retrying protocol.** If the caller needs batch atomicity in a database, set `autoCommit=false`, commit on success, rollback on failure, and inspect transaction state. `executeBatch()` can report **partial update counts** upon failure depending on the driver; check JDBC docs and real transaction boundaries rather than assuming failure means "zero rows written."

Illustrative transaction wrapper:

~~~java
boolean previous = connection.getAutoCommit();
try {
    connection.setAutoCommit(false);
    insertBatch(connection, batch);
    // Optionally write checkpoint/outbox in the same DB transaction.
    connection.commit();
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
} finally {
    connection.setAutoCommit(previous);
}
~~~

This assumes the caller **owns the transaction and connection**, with no outer managed transaction or pool interference. Production code must also handle exceptions during `rollback()`/`setAutoCommit()`, transaction timeouts, deadlocks, and safe connection state cleanup. Avoid holding transactions open across unrelated network calls.

### 9.3. Impact of JDBC Batch Size

Too small: excessive round-trips and transaction overhead.

Too large: bloated transaction logs, prolonged locks, heavy rollback cost, timeouts, and memory spikes. Databases may also cap parameter counts, statement/request sizes, or write rates.

A reasonable benchmark sweep might test **100, 250, 500, 1,000, 2,000** rows/batch, though **these are only sample test points, not universal defaults**. Measure on your exact database/driver, schema, indexes, concurrency, and production record-size distribution.

## 10. Choosing Batch Sizes for APIs, Brokers, and Other Sinks

### 10.1. HTTP/gRPC and Multi-Item APIs

When targets expose bulk endpoints, batching cuts request overhead. Check:

- `maxItemsPerRequest`, `maxRequestBytes`, timeouts, rate limits.
- Response semantics: all-or-nothing vs per-item status.
- Distinguishing retryable `429/503` errors from `400` validation errors needing quarantine.
- Partial success handling and idempotency keys.
- Processing order: whether the API guarantees ordering within a batch.

Raising batch size to cut request count while triggering over-limit errors is **counterproductive**. Enforce byte, count, wait, and concurrency caps, tuning dynamically to backpressure signals.

### 10.2. Message Brokers and Micro-Batching

A consumer can poll many messages and process them as a batch. Yet one message batch can span **multiple partitions** with independent progress. Track `topic/partition/offset` metadata per record—never use a single global batch sequence number to commit progress across partitions.

For example, if partition 0 processed offsets 101–120 while partition 1 processed 51–55, progress must reflect the **contiguous completed ranges per partition**. Committing offset 120 for partition 1 is wrong even if both groups arrived in the same micro-batch.

Micro-batches can trigger by count, bytes, or timers, while **event-time windows** remain governed independently by business timestamps and watermarks.

### 10.3. Object Storage and File Outputs

Writing one file per record creates a tiny-files problem; writing one giant file stretches completion time and complicates retries. Target byte-sized files, partition by date/currency, and use manifests.

Finishing writing an output file does not make it publishable: verify checksums, row counts, schemas, partitions, and required file sets. Write temporary files and publish manifests or snapshot versions only once the entire batch/job passes validation.

## 11. Commits, Checkpoints, Retries, and Batch Idempotency

**A batch is an operational convenience, not automatically an atomic transaction.** For safe reruns, separate:

1. **Read:** source delivers records into buffers.
2. **Computed:** parsing/transforms/aggregates finished in RAM.
3. **Written:** sink received data; not necessarily durably committed.
4. **Committed:** output meets contractual durability.
5. **Checkpointed:** source progress persisted so resume starts at the exact boundary.

Advancing checkpoints immediately after `readBatch()` before `writeBatch()` finishes risks losing entire batches on crash. Committing the sink before checkpointing risks replaying the batch on restart; thus the sink or processor must support idempotency.

### 11.1. Crash Timeline

~~~text
t0  Read source positions 100..199
t1  Normalize, validate, dedup
t2  Write 100 records to sink
t3  Sink returns success and commits durably
t4  Crash before checkpointing source=199
t5  Restart: re-read 100..199
~~~

At t5, results **must not duplicate**. Use unique `eventId`, policy-driven `INSERT ... ON CONFLICT`, versioned upserts, or transactional outbox/checkpoints. When items in a batch can succeed/fail independently, track **per-item status** or metadata sufficient to retry only incomplete items.

### 11.2. Idempotency Keys

A batch key like:

~~~text
(batchJobId, snapshotId, partitionId, startOffset, endOffset, policyVersion)
~~~

identifies a batch **only if boundaries and input order stay fixed**. Changing batch size from 1,000 to 500 changes batch IDs for the exact same events. Therefore, for once-only business effects (recording transactions, payments), **per-event or per-entity idempotency keys** are usually a far stronger safeguard than batch IDs alone.

Distinguish:

- **Message occurrence:** the specific source position of a delivery.
- **Logical event identity:** a business event that may reappear at another offset when republished.
- **Batch execution identity:** a grouping of occurrences bundled for sink delivery.

Confusing these three identifiers causes duplicate writes on replay after batch resizing.

### 11.3. Partial Success

If a 100-record batch yields 95 successes and 5 failures:

- If the API gives reliable per-item statuses and successes committed durably, retry the 5 failed items or retry the whole batch safely via item-level idempotency.
- If status is unknown due to a timeout, **reconcile** by idempotency key before resending.
- For non-retryable data errors, route items to quarantine with policy reason codes.
- Never treat 95 successes as a completed batch if the contract requires all 100 records to be persisted or explicitly dispositioned.

Alternatively, wrap the batch in an atomic transaction when the sink supports it and atomicity is required; never trade consistency for throughput without contractual approval.

### 11.4. Retries with Backoff

Retries should cap attempt counts, use `exponential backoff` with jitter where appropriate, distinguish transient vs permanent errors, and avoid unbounded concurrency growth. Blindly retrying huge batches can trigger **thundering herds** or overwhelm an already struggling service. Shrinking batch size on request-size or overload errors is valid only when splitting batches **does not break transactions or ordering**.

## 12. Batch vs Streaming: How Batching Decisions Differ

| Topic | Bounded Batch | Continuous Streaming |
| --- | --- | --- |
| Endpoint | Final snapshot/manifest | Typically no natural end |
| Motivation | Bound RAM, shard work, write efficiently | Balance throughput/latency and backpressure |
| Input boundaries | File ranges, query partitions, snapshots | Partition offsets, polls, event streams |
| Final flush | Must process trailing remainder | Timer/stop condition or controlled shutdown |
| State | Can store per-batch partials/aggregates | Needs keyed state/windows/timers/checkpoints |
| Retries | Rerun batch/file partition | Replay per offset/partition |
| Latency | Usually prioritizes throughput/RTO | Often faces tight p95/p99 SLAs |
| Reconciliation | End-to-end row counts and manifests | Checkpoints, lag, watermarks, dedup, periodic metrics |

### 12.1. Stateful Steps Cannot Be Arbitrarily Chunked

**Deduplication:** if the same `eventId` appears in two batches, intra-batch dedup misses cross-batch duplicates. Use state or durable unique keys covering the dedup horizon.

**Grouping:** if a customer appears across multiple batches, each batch produces a partial summary; merge partials by key while guarding against retries.

**Joins:** if left and right records fall in different batches, intra-batch joining misses matches; use state, indexes, windows/TTL, or database joins.

**Sorting/top-K:** sorting each batch and concatenating outputs does not yield global order. Use merge sort or proper external/top-K algorithms.

**Event-time windows:** window boundaries depend on event timestamps, not batch boundaries; late arrivals can update earlier windows.

### 12.2. Partial Aggregates for Small Batches

For `SUM` and `COUNT`, each batch can emit:

~~~text
partial[batchId, groupKey] = {sum, count}
~~~

and merge by `groupKey`. Yet replaying the same `batchId` and re-merging its partial doubles totals. Ensure each committed partial applies **once**, or recompute/overwrite by manifest version.

For `AVG`, carry `sum + count` and divide at the end; never average per-batch averages when batch sizes differ. For `MIN/MAX`, keep comparators and tie-breakers; for `DISTINCT COUNT` or median, use richer state/algorithms.

## 13. When Is Byte-Based Batching Better Than Count-Based?

For some workloads, record count poorly reflects actual resource consumption:

| Workload | Size Distribution | Recommended Strategy |
| --- | --- | --- |
| Small, uniform schema transactions | Stable | Count + maxWait; add byte cap if sink requires |
| JSON logs with variable payloads | Long tail | Count + serialized bytes + maxWait |
| Images/attachments or large binaries | Multi-order variance | Record-level size cap, object storage, keep out of big batches |
| Wide JDBC rows with text/arrays | Heap/network hard to gauge via row count | Measure row sizes, fetch size, batch buffer bytes |
| File output to object store | Avoid tiny files | Target bytes/file and commit manifest |
| Latency-sensitive streaming | Bursty arrival | Small count or short time flush, bounded queues |
| Multi-partition distributed | Per-partition rates differ | Per-partition progress and separate in-flight limits |

When combining count, bytes, and time triggers, track **flush reasons** for observability. For instance, a `batch_flush_reason=COUNT|BYTES|TIME|SHUTDOWN` metric reveals misconfiguration: if 95% of batches flush by timer at tiny sizes, raising `maxRecords` will not reduce call count.

## 14. Tuning Batch Size from Load Measurements

No single number fits every pipeline. Benchmark with controlled variables over truly representative datasets.

### 14.1. Experiment Plan

1. **Lock down workload:** payload sizes, key counts, skew, error rates, concurrency, source rate, and production-like sink behavior.
2. **Pick baseline:** e.g., 250-record batch, 100 ms maxWait, concurrency 4, byte cap per sink limit.
3. **Vary one variable at a time:** 100 → 250 → 500 → 1,000 → 2,000 records; hold other parameters constant.
4. **Warm up:** eliminate bias from JVM JIT, connection setup, caches, and driver initialization.
5. **Run multiple trials:** use medians and distributions rather than one outlier run.
6. **Verify business results:** row counts, duplicates, missing records, post-aggregate sums/counts, retry counts.
7. **Inject failures:** timeouts, partial successes, one slow sink, crash after write before checkpoint, oversized records.
8. **Select config meeting all SLOs**, not merely peak throughput.
9. **Roll out carefully:** canary/ramp-up, watch metrics, keep rollback ready.

The values 100–2,000 are **illustrative test points, not universal presets**. APIs capping tens of items or databases optimized for thousands require different sweep ranges.

### 14.2. Metric Suite

| Category | Metric | Question Answered |
| --- | --- | --- |
| Throughput | `records_committed_per_sec`, `bytes_committed_per_sec` | How much durable work actually completes? |
| Sizing | `batch_records_p50/p95/p99`, `batch_bytes_p95/p99` | Are batches actually hitting configured limits? |
| Latency | `record_end_to_end_p95/p99`, `batch_processing_p95` | How long do records wait? |
| Resources | `heap_used`, `rss`, `gc_pause`, `direct_memory` | Do buffers stay within budget? |
| Concurrency | `inflight_batches`, `queue_depth`, `blocked_upstream_time` | Is backpressure working or are queues unbounded? |
| Sink | `sink_round_trips`, `sink_timeout_count`, `partial_failures` | Are huge batches overloading the sink? |
| Retries | `retry_batches`, `retry_records`, `duplicate_attempts` | Does batch size inflate recovery overhead? |
| Correctness | `input_count`, `committed_count`, `quarantined_count`, `sum_by_currency` | Any lost or duplicated data? |
| Progress | `checkpoint_age`, `source_lag`, `last_durable_offset` | Can it resume cleanly after crashes? |
| Config | `batch_policy_version`, `maxRecords`, `maxBytes`, `maxWait` | Which config produced each run? |

`processing_attempts` grows on retries; never treat it as `unique_committed_records`. With multiple currencies, reconcile totals per currency rather than summing across units.

### 14.3. Bigger Batches Yet Slower System: Reading the Metrics

Suppose raising batch size from 500 to 5,000 shows:

- Round-trips drop 10×.
- Peak heap jumps sharply and p99 GC pauses lengthen.
- Sink transaction locks stretch and conflicts increase.
- Retrying a single 5,000-record batch takes far longer.
- End-to-end p99 latency climbs while average throughput flattens.

This signals **batch size is too large** for the workload. Remedies include shrinking batch size, capping concurrency, enforcing byte caps, optimizing the sink, or partitioning—rather than pushing batch size higher.

### 14.4. Adaptive Batching

Some systems adjust limits dynamically:

- Shrink `maxRecords` when the sink returns `429`, times out, or latency spikes.
- Grow within bounds when the sink is healthy, queues back up, and memory headroom exists.
- Keep `maxBytes` strictly under request limits.
- Keep `maxWait` within latency SLOs.
- Apply min/max bounds, stabilization windows, and hysteresis to prevent oscillation.

Resizing batches at runtime shifts **batch boundaries**; therefore idempotency must never rely on transient batch numbers. If partials or checkpoints use batch IDs, redefine logical keys or enforce event-level deduplication/manifests.

## 15. Common Design Mistakes

**Reading the whole source before chunking.** Calling `readAllLines()` or `toList()` on huge data and then `partition()` does not lower peak input RAM.

**Dropping the final undersized batch.** Flushing only when `size == maxRecords` drops the trailing remainder at loop end. Always flush on source end/shutdown per contract.

**Bounding record count only.** One giant payload still breaches memory or HTTP request limits; enforce byte caps and record-level size limits.

**Using unbounded queues.** Even tiny batch buffers cause OOM when tens of thousands of batches pile up in a queue.

**Using loop-index batch IDs for deduplication.** Changing batch sizes or input order shifts batch IDs and breaks event-level side-effect protection.

**Committing offsets after reading rather than after durable writes.** Crashes lose data.

**Retrying whole batches without idempotency.** Re-sending already succeeded items creates duplicate transactions or inflated sums.

**Confusing JDBC fetch size with write batch size.** They control opposite ends with distinct mechanics; fetch size also depends heavily on driver behavior.

**Treating micro-batch processing time as event-time windows.** Late events land in wrong time buckets.

**Splitting one group across batches without merging partials.** Group reports lose data or double-count.

**Scaling concurrency without summing buffer totals.** `P × B × s` plus queued batches can blow heap even when one batch fits easily.

**Holding transactions open too long.** Huge batches bloat lock durations, transaction logs, and rollback times.

**Equating high throughput with a healthy design.** Always inspect p99 latency, error rates, queue depth, memory, and truly committed counts.

## 16. Batching Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Empty input | No empty batches emitted |
| T02 | 1 record, `maxRecords=4` | One batch of 1 record |
| T03 | 4 records, `maxRecords=4` | One batch of 4 records |
| T04 | 10 records, `maxRecords=4` | Batches of 4, 4, 2; no lost tail |
| T05 | 10,003 records, `maxRecords=1,000` | 11 batches; 10 full, one of 3 |
| T06 | `maxRecords=0` or negative | Configuration rejected |
| T07 | Record exceeding `maxBytes` | Rejected/quarantined with reason; no over-limit request |
| T08 | Record right at `maxBytes` | Sent in its own batch if contractual overhead fits |
| T09 | Many 0-byte records | Count cap prevents unbounded batch |
| T10 | Size estimator returns negative | Rejected |
| T11 | Null record when disallowed | Explicitly rejected/routed to error, never dropped silently |
| T12 | Sink throws on batch 2 | Halts/fails, checkpoint does not pass uncommitted data |
| T13 | Sink writes 95/100 then times out | Idempotent retry/reconcile avoids duplicating the 95 items |
| T14 | Crash after sink commit, before checkpoint | Replay does not double results |
| T15 | Batch size changed across restart | Event-level idempotency remains intact |
| T16 | Multiple partitions mixed in micro-batch | Offsets committed per partition over contiguous completed ranges |
| T17 | Sparse stream, small maxWait | Partial batch flushes within latency SLO |
| T18 | Fast source, slow sink | Bounded queue triggers backpressure; memory stays bounded |
| T19 | 100 JSON records with a few huge payloads | Byte cap flushes before count cap |
| T20 | 8 workers with 4,000-record batches | Combined buffers and GC/RSS stay within budget |
| T21 | Duplicate ID across two batches | Not double-counted when dedup scope is full source |
| T22 | Same group key across multiple batches | Partial aggregates merge accurately |
| T23 | Late event across micro-batches | Assigned to correct event-time window |
| T24 | Partial JDBC batch failure | Transactional rollback or per-row status handling |
| T25 | Source snapshot/file changes on retry | Boundary mismatch caught; avoids reusing stale batch IDs |
| T26 | Oversized batch degrades p99 | Benchmark catches SLO breach and rejects config |
| T27 | Shutdown with buffered records | Safe flush or checkpoint/rerun per contract |
| T28 | Group skew / hot key | Never buffers one group endlessly; uses bounded state/partition/partials |

### 16.1. Count Reconciliation

For finite inputs partitioned into mutually exclusive branches:

\[
N_{\text{input}}
= N_{\text{committed}}
+ N_{\text{rejected}}
+ N_{\text{pending}},
\]

**only when** all categories count the exact same unique occurrence definition, without counting retry attempts as new records. In a completed job, `pending=0` if the contract requires every record resolved. When a record fans out via `flatMap` or one-to-many joins, reconcile according to **the exact transformation cardinality** rather than forcing `input = output`.

For transaction amounts, enforce per-currency conservation:

\[
\sum_{\text{valid unique source}} amount
=
\sum_{\text{committed aggregate}} amount
\]

over the same snapshot, policy, currency unit, and event-time boundary. Accuracy cannot be inferred from batch counts or attempted requests; require committed outputs and formal reconciliation.

## 17. Applied Exercise: Multi-Source Transaction Ingestion

An e-commerce platform builds a pipeline:

~~~text
Historical CSV + JDBC + Kafka
    -> parse + normalize
    -> validate + dedup
    -> transform + join
    -> aggregate by (customerId, currency, businessDate)
    -> write database + audit/quarantine
~~~

Historical data holds **12 million transactions**, with payloads ranging from 500 bytes to 200 KiB. There are several massive customers, the broker can replay events, the target write API caps requests at **8 MiB/request**, and event streaming requires p95 end-to-end latency under 500 ms. Historical batching must finish quickly without exceeding configured heap budgets.

**Design tasks:**

1. Define the **three limit types**: `maxRecords`, `maxSerializedBytes`, and `maxWait`.
2. Explain why a single 12-million-record batch cannot be used and why 200 KiB payloads impact the byte cap more than the count cap.
3. Given a 256 MiB buffer budget, 4 active batches, 4 queued batches, and 8 KiB RAM/record: calculate the model upper bound and propose a conservative benchmark range.
4. Write a Java function reading record-by-record and flushing by count/bytes without dropping the tail.
5. Design handling for oversized records and invalid JSON with reason codes and source lineage.
6. Specify per-transaction idempotency keys and explain the risks of relying solely on `batchNumber`.
7. Design per-partition checkpoints for Kafka alongside manifests for file batches.
8. Distinguish JDBC fetch size from write batch size and outline how to benchmark both.
9. When an event sharing `eventId` appears in two batches, design cross-batch deduplication.
10. When a customer appears across multiple batches, design accurate partial aggregation and retry-safe merging.
11. Propose a dashboard tracking committed records/sec, heap/RSS, p95/p99 latency, GC pauses, queue depth, batch size histograms, and replays.
12. Test shrinking batch size dynamically on `429` responses and prove totals remain unchanged across replays.

**Solution hints:**

- Begin benchmarking around **a few hundred to a few thousand records** without locking that in upfront; set byte caps **below actual API limits** after reserving envelope/metadata overhead.
- Read sources via cursors/iterators or consumer polls; never `readAll` upfront.
- Use bounded buffers and bounded concurrency/queues; apply backpressure when full.
- Use transactions or idempotent upserts at the sink; persist manifests/checkpoints only after data and required audit logs are durable.
- For money, sum using `BigDecimal` with currency in the group key; track partial merges by batch/snapshot version.
- In streaming, size `maxWait` to real latency SLOs independently of event-time window closing.

### 17.1. Small Java Lab

Using `FixedSizeBatchExample`:

1. Change source to 11 elements and `maxRecords=4`; verify batch sizes `4, 4, 3`.
2. Test empty input and `maxRecords=1`.
3. Make the sink throw on batch 2; prove batch 3 is never invoked.
4. Track records acknowledged by the sink without confusing them with **durably committed** records.
5. Build an `Iterable` simulating streaming one record at a time, measure peak buffer size, and verify no full input list is built.
6. Switch to `SizeBoundedBatchExample`; log flush triggers (`COUNT`/`BYTES`) and add timer-based flushing if turning it into a live consumer.

## 18. Pre-Deployment Checklist

- [ ] Separated read batch, processing batch, write batch, commit/checkpoint, and event-time windows.
- [ ] Defined count, byte, and max-wait caps aligned with source and sink limits.
- [ ] Defined rules for empty input, final partial batch, null records, and oversized records.
- [ ] Budgeted combined memory across batch size, concurrency, queues, and p95/p99 record sizes.
- [ ] Avoided materializing the full source into a `List` before batching; used streaming cursors/iterators.
- [ ] Configured bounded queues and backpressure for slow sinks.
- [ ] Measured **committed** throughput, p95/p99 latency, heap, GC, RSS, and error rates.
- [ ] Avoided relying on unstable batch numbers as the sole idempotency safeguard.
- [ ] Published explicit atomicity/recovery contracts for batch writes and checkpoints.
- [ ] Handled partial success, backoff retries, dead-letter/quarantine, and retry horizons.
- [ ] Verified dedup, joins, grouping, and aggregation across batch boundaries.
- [ ] Tracked streaming progress per partition alongside watermarks, late events, and keyed/window state.
- [ ] Benchmarked with representative data, failure injection, skew, and varying batch sizes.
- [ ] When using adaptive batching, bounded and versioned configs so business outputs never shift silently.

**Conclusion:** Batching balances **memory, I/O calls, throughput, and latency**, yet no single `batchSize` fits all workloads. Reliable designs combine record/byte/time limits, total memory budgeting across concurrent batches, backpressure, and real-load measurement while protecting correctness through deduplication, partial aggregation, checkpoints, idempotency, and error handling. In DATA_PROCESSING, Java Collections and the Stream API handle intra-batch work, while distributed batch/streaming pipelines add durable source and sink boundaries so reruns neither lose nor duplicate data.
