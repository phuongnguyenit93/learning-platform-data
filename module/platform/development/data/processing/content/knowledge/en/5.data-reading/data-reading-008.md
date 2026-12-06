# Managing Resources Throughout the Read Lifecycle

When reading data, a program does more than retrieve records from files, databases, or networks. It also **owns or borrows resources** to sustain reading: file descriptors, streams, sockets, database connections, cursors, character decoders, buffers, and sometimes transactions and event-consumer state. These resources have distinct lifecycles and limits. If closed too early, the pipeline fails on subsequent reads; if held too long, the program can exhaust file handles, connections, or memory—especially under concurrency.

This lesson belongs to the **Data Reading** chapter of **DATA_PROCESSING**. Its goal is managing resources from opening a source through reading, normalization, filtering, transformation, grouping, joining, and aggregation until closing or cancellation. These principles apply to Java Collections, the Stream API, batch, streaming, and distributed processing, including during failures, timeouts, and load throttling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **who owns a resource**, when it opens, how long it must live, and who is responsible for closing it.
2. Distinguish lifecycles of **I/O resources**, **data buffers**, and **processing state**; avoid confusing freeing memory with closing connections.
3. Use `try-with-resources` for files, `BufferedReader`, resource-backed streams, and JDBC `Connection`/`Statement`/`ResultSet`.
4. Prevent leaks upon normal completion, early termination, error handling, task cancellation, or retries.
5. Design bounded-memory batch and continuous reading with backpressure and observability metrics.

## 2. What Are Reading Resources?

Different Java objects appearing in the same pipeline carry different management requirements:

| Object | Resource to manage | How lifecycle ends |
|---|---|---|
| `InputStream`, `FileInputStream`, `BufferedReader` | File handle, buffer, decoder | `close()`, preferably via `try-with-resources` |
| `Files.lines(path)` | Open file behind `Stream<String>` | Close `Stream` after terminal operation |
| `Files.walk(path)`, `DirectoryStream` | Directory/file traversal handles | Close after traversal, including early exits |
| JDBC `Connection`, `PreparedStatement`, `ResultSet` | Connection, statement/cursor, driver/DB resources | Close in dependency order; return connection to pool |
| HTTP response body as `InputStream` | Socket/connection, unread body | Close body or cancel request per API |
| Kafka consumer or streaming client | Network connections, subscriptions, buffers, consumer state | Close per library shutdown flow; handle offsets/commits separately |
| Pure in-memory `List`, `HashMap`, `String` | Java heap, no direct I/O handle | Drop references for GC; bound size by design |

**Not every `Stream<T>` holds off-heap OS resources.** Streams from `List.stream()` generally need no closing; streams returned by `Files.lines()` or `Files.walk()` **must be closed**, because their source opens files or directories. Look at **how the stream was created**, never assume from the generic `Stream<T>` type.

An `InputStreamReader` or `BufferedReader` wrapping an `InputStream` belongs to the same resource chain. Closing the outer wrapper typically closes the inner stream too. Therefore, verify ownership of the underlying input before wrapping and closing it.

### Typical lifecycle

```mermaid
flowchart TD
    A[Start unit of work] --> B[Open or borrow source]
    B --> C[Initialize decoder and buffers]
    C --> D{More records?}
    D -->|Yes| E[Read and validate record]
    E --> F[Pass into bounded-buffer processing]
    F --> D
    D -->|Done| G[Close / return source]
    E -->|Error or cancel| H[Release source in finally]
    F -->|Error or cancel| H
    H --> I[Record outcome and decide retry]
    G --> J[Complete unit of work]
```

Core rule: **a resource must stay open throughout all read operations depending on it, and must be released on every exit path**. That covers normal completion, exceptions, partial reads, timeouts, and cancellation.

## 3. Resource Ownership and Scope

Answer four questions for every source:

1. **Who opens it?** This method, the caller, a framework, or a pool?
2. **Who uses it?** Used wholly within one method, or is a lazy result consumed elsewhere?
3. **Who closes it?** The opener, a recipient via ownership transfer, or a framework lifecycle callback?
4. **When is it closed?** After the last read, at window/batch end, on cancel, or on error?

Two API styles should be explicitly defined:

- **Method-owned resource:** the method opens the source, reads everything needed, and closes it within the same scope.
- **Caller-borrowed resource:** the caller creates and manages the lifecycle. The method uses the source within allowed bounds and does not close it unless the API contract explicitly transfers ownership.

Example of a method that **opens a file itself** and therefore must close it:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderOwnership {
    public static long countNonEmptyLines(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            long count = 0L;
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.isBlank()) {
                    count++;
                }
            }
            return count;
        } // reader.close() runs even if readLine() throws IOException.
    }
}
```

If an API accepts an existing `InputStream`, the contract must state whether the method may close it. For instance, `parse(InputStream borrowed)` may **not** close the source if the caller keeps using it; read via a non-closing decoder or accept a caller-managed `Reader`. Never wrap and close a stream still owned by the caller.

### Closing time must match actual reading, not result creation

A common mistake is returning a lazy stream from a method:

```java
// Bug: returns a Stream backed by a file already closed before traversal.
static java.util.stream.Stream<String> broken(Path path)
        throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank());
    }
}
```

Reading happens only when the caller invokes `count()` or `forEach()`, by which time the stream is already closed. Instead, **consume within the open scope** or design an `AutoCloseable` result object with an explicit closing contract.

```java
// Correct: source remains open throughout the terminal operation.
static long countFiltered(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

Intermediate operations like `map`, `filter`, and `limit` only build a lazy pipeline; they do not close files. Even `limit(10).toList()` does not replace `close()`.

## 4. `try-with-resources`: Foundation of Safe Lifecycles

`try-with-resources` applies to objects implementing `AutoCloseable` (including `Closeable`). Java automatically invokes `close()` when exiting the block, even upon `return` or exceptions. Multiple declared resources close in **reverse declaration order**.

```java
try (InputStream input = Files.newInputStream(path);
     java.io.InputStreamReader decoder =
             new java.io.InputStreamReader(input, StandardCharsets.UTF_8);
     BufferedReader reader = new BufferedReader(decoder)) {
    // reader -> decoder -> input are all live inside this block.
    System.out.println(reader.readLine());
} // Closes reader, then decoder, then input; repeated close() may occur.
```

In practice, declaring and closing only the outermost wrapper suffices if it **owns** the inner source; listing all layers above primarily illustrates order. Whether multiple `close()` calls are idempotent must be verified against each API contract; never assume every `AutoCloseable` tolerates repeated closing.

**Errors during reading and closing can occur together.** In `try-with-resources`, the primary processing exception remains the main exception, while exceptions thrown by `close()` are attached to `getSuppressed()`. Inspect both when diagnosing failures, not only the top stack trace.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    // Read logic that may throw IOException.
} catch (IOException ex) {
    System.err.println("Read or close error: " + ex.getMessage());
    for (Throwable suppressed : ex.getSuppressed()) {
        System.err.println("Cleanup error: " + suppressed);
    }
    throw ex;
}
```

Avoid closing only on the happy path:

```java
// Bug: if parse() throws, reader is never closed.
BufferedReader reader = Files.newBufferedReader(path);
parse(reader);
reader.close();
```

With `try-with-resources`, cleanup stays separated from retry logic. Never swallow close exceptions if a close failure violates operational invariants, especially for resources holding transactions or unflushed state.

## 5. Complete Example: Line-by-Line Reading and Aggregation in Java

Suppose a UTF-8 file has one event per line, two **tab**-separated columns:

```text
A    1200
B    800
A    500
```

In the real file, customer ID and amount are separated by a single tab `\\t`; spaces above are for readability. `amountCents` is an integer in the smallest currency unit to avoid floating-point rounding.

The Java 17+ snippet below reads **line by line**, validates, normalizes, and sums by customer. The file always closes, even on malformed data or overflow.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class FileAggregation {
    public static Map<String, Long> aggregateByCustomer(Path path)
            throws IOException {
        Map<String, Long> totals = new HashMap<>();

        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            long lineNumber = 0L;

            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue;
                }

                String[] fields = line.split("\\t", -1);
                if (fields.length != 2 || fields[0].isBlank()) {
                    throw new IOException(
                            "Invalid format at line " + lineNumber);
                }

                String customer = fields[0].strip()
                        .toUpperCase(Locale.ROOT);
                try {
                    long amountCents = Long.parseLong(fields[1].strip());
                    totals.merge(customer, amountCents, Math::addExact);
                } catch (NumberFormatException | ArithmeticException ex) {
                    throw new IOException(
                            "Invalid amount at line " + lineNumber,
                            ex);
                }
            }
        }

        return totals;
    }
}
```

For the three sample events, the returned map contains `A = 1700` and `B = 800`. Each line exists only transiently, avoiding retaining all records on the heap. However, **the result map still occupies roughly `O(D)` memory**, where `D` is the number of distinct customers; never claim line-by-line reading gives constant total memory for the entire aggregation.

The example chooses **fail-fast** on malformed lines. In real systems, choose an explicit policy: fail the batch, route bad records to dead-letter/quarantine, or skip per rules; every choice affects reconciliation totals. For huge batches, flush batches or aggregate per partition, ensuring outputs are durably persisted before discarding in-memory state.

### Why does the example use `BufferedReader`?

- Explicitly controls file open and close timing; simplifies line tracking, stopping conditions, and error handling.
- Reads sequentially without `Files.readAllLines()` holding everything on the heap.
- Pins `UTF-8` decoding explicitly instead of depending on host defaults.
- Supports controlled throttling when downstream slows or record limits are hit.

The sample format uses unescaped tabs. If the source is quoted CSV with embedded commas or multi-line records, use a compliant CSV parser; `String.split(",")` cannot safely handle those cases.

## 6. Lifespan of the Java Stream API

The Java Stream API evaluates lazily: calling `filter` and `map` does not read records immediately. Consumption occurs only when a terminal operation like `forEach`, `collect`, or `count` executes.

| Pattern | Problem | How to manage |
|---|---|---|
| `Files.lines(...).filter(...)` then abandoned | File remains open | Wrap entire consumption in `try-with-resources` |
| `Files.lines(...).limit(10).toList()` | Early termination still needs stream close | Close stream at end of `try` block |
| Returning `Stream<String>` from `try` | Caller receives closed stream | Consume before returning or define ownership-transfer API |
| `List<String>.stream()` | Reads only an in-memory collection | No closing required since no off-heap I/O source exists |
| `Files.walk(root)` | Holds handles while walking directory tree | Close stream even on early termination |

Example counting valid lines without retaining individual rows:

```java
static long countValidEvents(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

When I/O fails **during a terminal operation** on `Files.lines()`, Java may throw `UncheckedIOException` wrapping the checked I/O error. Understand the API's exception behavior so failures are not overlooked merely because opening the stream succeeded.

Avoid `parallelStream()` as a default for file reading: splitting sources, ordering, overhead, and consumer thread safety can degrade performance or correctness. Nor does using the Java Stream API turn a program into a long-running streaming system with checkpoints and offset management.

## 7. Reading from JDBC: Scoping Cursors and Connections Properly

For database queries, a `ResultSet` is normally readable only while its parent statement and connection remain open. Returning a `ResultSet` after closing its connection leaves the caller without a live source.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class JdbcEventReader {
    public static long sumAmounts(DataSource dataSource)
            throws SQLException {
        String sql = "SELECT amount_cents FROM events";
        long total = 0L;

        try (Connection conn = dataSource.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setQueryTimeout(30); // seconds; enforcement depends on driver.
            stmt.setFetchSize(500);   // hint to driver; does not guarantee streaming.

            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    total = Math.addExact(
                            total, rs.getLong("amount_cents"));
                }
            }
        }
        return total;
    }
}
```

This example uses `long` and `Math.addExact` to detect overflow. `ArithmeticException` may be thrown while resources still release cleanly via `try-with-resources`.

**Key JDBC considerations:**

1. Close `ResultSet` first, then `Statement`, finally `Connection`. Nested `try-with-resources` expresses this dependency order clearly.
2. With a **connection pool**, `conn.close()` typically returns the connection to the pool rather than closing the physical socket; forgetting `close()` exhausts the pool.
3. `setFetchSize(500)` is a **hint**, not a guarantee of a server-side cursor or low RAM usage. Driver, `ResultSet` type, auto-commit, and database settings govern actual fetching. Verify with your deployed driver.
4. `setQueryTimeout()` is driver-dependent and usually excludes downstream processing time. Coordinate query timeouts, socket timeouts, transaction durations, and job lifecycles.
5. Long reads can pin transactions, snapshots, locks, or connections too long. Distinguish **reading further from a cursor** from **closing a transaction**, and consider keyset pagination or batched extraction where suitable.
6. With `ResultSet.getLong()`, SQL `NULL` returns `0`; check `rs.wasNull()` or use nullable types when business rules must distinguish null from zero.

Never hand a live `ResultSet` across threads or store it in a collection to read after closing the statement. Map each row into an independent DTO/record before crossing lifecycle boundaries.

### Pagination vs. streaming cursors

| Strategy | Benefit | Limits to control |
|---|---|---|
| Driver cursor/paged fetch | Sequential read via a single query | Connection/cursor stays open long; driver-dependent |
| `OFFSET ... LIMIT` pagination | Simple to understand and limits per-call size | Large offsets get slow; concurrent edits cause gaps/duplicates without stable snapshot |
| Keyset pagination `WHERE id > lastId ORDER BY id LIMIT n` | Usually scales well with indexed sort keys | Requires stable sort keys and clear update semantics |
| Key/time-range chunking | Easy to parallelize and retry per small unit | Needs non-overlapping, gap-free bounds, snapshots, or watermarks |

Choice depends on consistency model, connection setup cost, batch sizes, and no-gap/no-duplicate requirements.

## 8. Continuous Data Streams: Long-Lived Yet Bounded Resources

In streaming, source lifecycles do not end after a short file read. Consumers, sockets, or subscriptions can stay open for hours, while individual **records**, **batches**, **windows**, and **checkpoints** have shorter lifetimes.

```text
Consumer opens
  ├─ poll batch 1 -> decode -> validate -> transform -> write -> commit
  ├─ poll batch 2 -> decode -> validate -> transform -> write -> commit
  ├─ ...
  └─ cancel / shutdown -> stop fetching -> drain or cancel cleanly
                            -> persist state/offsets per contract
                            -> close consumer
```

Core principles:

- **No unbounded accumulation:** cap waiting records/bytes, in-flight requests, and concurrent connections.
- **Backpressure:** when downstream congests, pause or throttle reads if the API permits. Unbounded queues merely shift pressure from the source onto the heap.
- **Scope resources tightly:** connections or cursors may live per batch; window state spans batches; consumer network connections live for the job lifecycle.
- **Cancel cleanly:** propagate stop signals, terminate or cancel blocking I/O via API hooks, manage interrupts, and close resources in `finally` or framework shutdown callbacks.
- **Checkpoints/offsets:** closing a consumer does not mean data finished processing. Commit offsets/checkpoints only once corresponding state and outputs reach required durability.

When a record fails, **retry, skip, dead-letter, or halt** policies must align with offset commits. Committing before output persistence risks data loss on crash; writing then retrying uncommitted records causes duplicates unless sinks are idempotent.

### Lifecycle scale in distributed systems

Across many workers, one job can open hundreds of file readers or DB connections simultaneously. Even if each reader closes promptly, total handle counts still overwhelm filesystems, servers, or connection pools if **parallelism** exceeds capacity. Cap concurrency with semaphores/pools and avoid opening sources before a worker is cleared to read.

For `groupBy`, `join`, and windowed aggregations, decouple I/O resources from **business state**. Closing an input file does not mean checkpoints are saved or open window state can be discarded.

## 9. Error Handling, Retries, and Closing on Every Branch

Failures can strike at any stage while reading:

| Stage | Example failure | Designed response |
|---|---|---|
| Open source | Permission denied, file missing, pool exhausted | Log source and cause; retry if transient |
| Read | Socket timeout, truncated file, cursor error | Halt/preserve progress; close and reopen from checkpoint |
| Decode | Invalid charset bytes, malformed record | Fail-fast or route bad record per policy |
| Process | Overflow, missing field, business rule violation | Never commit progress for improperly processed data |
| Write output | Sink error or downstream overload | Backpressure, retries, and duplicate prevention |
| Close source | `close()` error, failed request cancellation | Log close error; verify no leaked handles remain |

### Each retry must own a fresh resource lifecycle

```text
Attempt 1: open -> partial read -> error -> close -> determine retry point
Attempt 2: open -> re-read from offset/checkpoint -> process -> close
```

Never reuse a closed `InputStream` or errored `ResultSet` without an explicit recovery contract. For files, byte offsets must account for multi-byte charsets, newlines, compression, and record starts; checkpointing at record or batch boundaries is usually safer. For databases, consider snapshots and stable ordering; re-running a query may see altered data.

Retries can produce **at-least-once** delivery, requiring downstream idempotency/deduplication where business rules demand it. Multi-source/sink transactions need matching commit protocols; `try-with-resources` only ensures best-effort resource closing, not business commit/rollback atomicity.

### Handling interrupts and cancellation

For I/O threads, never assume `Thread.interrupt()` immediately unblocks every blocking call: behavior depends on streams, sockets, drivers, and frameworks. When catching `InterruptedException`, usually restore the interrupt flag via `Thread.currentThread().interrupt()` after cleanup unless the API specifies otherwise. Prefer APIs supporting explicit timeouts, cancellation, or active closing, and test shutdown against real sources.

## 10. Memory, Buffers, and Resource Limits

Closing files does not automatically cure heap leaks. A pipeline must bound **two classes of resources**:

**OS and connection resources:** open file descriptors, pooled connections, sockets, cursors, threads, and acquisition wait times.

**Heap data and state resources:** queued records, batch bytes, aggregation maps, keyed/windowed state, and intermediate join results.

Suppose a batch holds up to 1,000 events capped at 8 KiB each after decoding; batch data alone reaches roughly **8 MiB**, excluding Java object, string, or index overhead. Bounding only **record count** is unsafe if record sizes vary wildly. Bound both **item count and byte size**, or enforce per-source quotas.

Practical choices:

1. Read line by line or record by record instead of `readAllBytes()`/`readAllLines()` for large sources.
2. Retain only data needed for the current transform or group; release batch references right after successful writes.
3. Under very high cardinality, `groupBy` maps still grow with distinct keys; partition, spill to disk, or use off-heap state stores where needed.
4. Cap concurrent I/O tasks to match connection pool, file descriptor, and server capacities.
5. Set sensible timeouts for network/DB calls and downstream waits; measure how long sources stay open per job.

## 11. Operational Observability and Verification

A pipeline can pass on sample inputs yet leak resources under rare errors. Measure at least:

| Observation area | Useful metrics | Warning signs |
|---|---|---|
| Files/sockets | Open file descriptors/handles, network connections, open/close errors | Steadily rising counts across batches |
| Connection pool | Active, idle, waiting, acquisition latency, timeouts | Pool exhaustion even while throughput drops |
| Data reading | Records/s, bytes/s, read latency, decode errors | Slow source reads, stalled read batches |
| Backpressure | Queue depth, wait times, consumer lag | Downstream unable to keep pace |
| JVM | Heap, GC pauses, allocation rate, buffer sizes | Memory rising from retaining records/batches too long |
| Streaming state | Key/window counts, state size, checkpoint duration | State not evicted after windows close |

Reconcile business counts to catch logic leaks: **records read = valid records + rejected/filtered records** under non-overlapping classification; post-filter/aggregate outputs must match pipeline invariants. Never infer data completeness solely from zero exceptions.

### Essential test scenarios

- Empty file, single-line file, massive multi-line file; Unicode characters and malformed records.
- Stop reading immediately after the first record; verify resources close.
- Read error after partial processing succeeds; verify invalid progress is not committed.
- Output write error; verify readers/connections are not held open indefinitely.
- Timeouts and job cancellation while blocked on I/O; confirm pools/handles return to baseline.
- High concurrency hitting pool caps; confirm backpressure engages instead of unbounded opens.
- Retry after closing source; verify record counts and sink idempotency.

When wrapping `BufferedReader`, response streams, or `ResultSet`s, inspect pool, driver, or OS handle metrics directly to confirm release; heap measurements alone miss handle leaks.

## 12. Common Mistakes

1. **Opening a file in a method and returning a lazy stream after closing the file.** Source lifetime ends before consumption.
2. **Closing only after the final processing call.** Mid-run exceptions skip `close()`.
3. **Assuming `limit()`, `findFirst()`, or `count()` automatically close files.** Terminal operations stop reading, yet resource-backed streams still require explicit closing per contract.
4. **Closing a caller's borrowed resource.** Breaks subsequent caller operations.
5. **Holding connections/cursors across batches unnecessarily.** Exhausts pools and inflates transaction/snapshot costs.
6. **Batch-reading yet accumulating all batches in a collection.** Still risks heap OOM even when I/O closes cleanly.
7. **Opening many sources concurrently with unbounded parallelism.** Overloads sources and downstream sinks.
8. **Retrying without checkpoint/offset alignment and idempotency.** Causes dropped or duplicated records.
9. **Swallowing `close()` errors or ignoring suppressed exceptions.** Masks leaks and cleanup bugs.
10. **Equating I/O release with business commit.** Closing a source does not guarantee outputs are durable.

## 13. Practice Exercises

**Exercise 1 — Stream scope.** Inspect this snippet:

```java
static java.util.stream.Stream<String> read(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank());
    }
}
```

Explain why the caller hits an error when invoking `forEach()`. Rewrite the API to return `List<String>` for small files, or accept a `Consumer<String>` processing line by line while the file remains open for large files.

**Exercise 2 — Connection exhaustion.** A system has a 20-connection pool. Each request opens a connection and closes it only after finishing all network calls to downstream. When downstream slows down, the pool runs dry. Propose execution boundaries to read bounded batches, release JDBC early, and only then wait on downstream; also analyze the risk of data mutating between batches.

**Exercise 3 — Safe retries.** A consumer reads 500 events, writes 300 successfully, and fails. List the risks of retrying the entire batch, committing offsets before writing, and committing after writing. Propose an idempotency or business-key checkpoint strategy.

**Exercise 4 — Distinguishing bounds.** A reader closes files cleanly yet memory climbs every batch. Explain how an unbounded `List`, high-cardinality `groupBy`, or un-evicted window state produces this behavior.

**Exercise 5 — Shutdown.** A job reading from a socket is asked to stop. Outline the order for stopping ingestion, deciding how to handle remaining buffered items, committing progress when valid, and closing the connection. Explain why `Thread.interrupt()` alone is not always sufficient.

## 14. Key Takeaway

For any read source, design the lifecycle by formula: **define ownership → open in the tightest sufficient scope → complete all dependent consumption → release on every path → acknowledge progress only once outputs/state are safe**. `try-with-resources` is the primary tool for `AutoCloseable` resources in Java, while complete resource management also demands bounded buffers, connection limits, backpressure, timeouts, retries, checkpoints, and DATA_PROCESSING-level result verification.
