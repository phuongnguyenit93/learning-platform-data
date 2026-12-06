# Reading, Transforming, and Writing in Chunks

> **Chapter:** Batch Processing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joins, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a batch job should **read – transform – write in chunks** instead of holding the entire source dataset in memory.
2. Distinguish **business batch**, **in-memory chunk**, **time-based micro-batch**, and **transaction/commit batch**; understand why their boundaries do not automatically coincide.
3. Design a streaming-style pipeline: sequential reading, validation/normalization, filtering/mapping on a bounded chunk, incremental writing, and releasing references.
4. Write a **Java 17** program with `BufferedReader`, `BufferedWriter`, `record`, `Stream API`, and `Math.addExact` to process large files without calling `readAllLines` on the whole source.
5. Control **chunk size**, record size, concurrent chunk count, buffers, heap/RSS, and throughput.
6. Distinguish **writing one chunk** from **publishing the complete output**; handle staging, mid-run errors, replay, and idempotency.
7. Identify limitations of chunked processing for **group-by, sort, distinct, join, dedup, window, and incremental updates**.
8. Reconcile row counts, filtered counts, monetary totals, source/target versions, and outputs when changing chunk size or execution order.

## 2. Problem: Processing a File Larger Than the Heap

A DATA_PROCESSING system receives a CSV file containing payment events. The job must:

- Keep only valid `CAPTURED` events in **VND**.
- Normalize offset-aware `occurredAt` timestamps to **UTC minutes**.
- Write retained events into a new CSV file.
- Report records read, records filtered, records written, and total captured amount.
- Never load the whole file into the heap and never publish partial output on error.

Suppose the production file is **40 GiB**, while the Java heap is only **512 MiB**. An unsuitable approach:

~~~java
// Anti-pattern: holds every source line in RAM.
List<String> lines = Files.readAllLines(inputPath);

// Retains all parsed objects as well.
List<Payment> payments = lines.stream()
    .skip(1)
    .map(MyCsvParser::parse)
    .toList();
~~~

In this snippet, `MyCsvParser` is a hypothetical application component. The problem is not the specific parser, but that `readAllLines` and `toList` keep all lines and objects in RAM. Actual memory also includes strings, object headers, arrays, references, and buffers; file size on disk is **not** the heap required.

Alternative approach:

~~~text
Open reader for source
Open writer for staging file
Loop:
    read up to C valid lines into a chunk
    validate, filter, transform within chunk
    write each result in chunk to writer
    clear references to chunk data
When finished:
    close writer/reader
    verify counts and status
    publish staging file as complete output
~~~

If `C` is the maximum records per chunk and each record's length is bounded, live input data scales with `C`, **not with total rows N**. However, if a global `HashMap`, queue, or list still retains results from all chunks, memory can still grow with N.

### 2.1. Running Dataset

Input `payments.csv` has seven records (two `FAILED` events):

~~~csv
eventId,accountId,eventType,occurredAt,amountVnd,currency
EVT-01,A,CAPTURED,2026-11-29T10:00:05Z,100000,VND
EVT-02,A,FAILED,2026-11-29T10:00:22Z,30000,VND
EVT-03,B,CAPTURED,2026-11-29T10:00:40Z,70000,VND
EVT-04,A,CAPTURED,2026-11-29T10:01:02Z,50000,VND
EVT-05,B,CAPTURED,2026-11-29T10:01:20Z,40000,VND
EVT-06,A,FAILED,2026-11-29T10:01:30Z,0,VND
EVT-07,A,CAPTURED,2026-11-29T10:02:10Z,20000,VND
~~~

Desired output:

~~~csv
eventId,accountId,minuteStartUtc,amountVnd
EVT-01,A,2026-11-29T10:00:00Z,100000
EVT-03,B,2026-11-29T10:00:00Z,70000
EVT-04,A,2026-11-29T10:01:00Z,50000
EVT-05,B,2026-11-29T10:01:00Z,40000
EVT-07,A,2026-11-29T10:02:00Z,20000
~~~

Reconciliation numbers must hold:

| Metric | Result |
| --- | ---: |
| Data rows read, excluding header | 7 |
| Valid `FAILED` rows filtered out | 2 |
| `CAPTURED` rows written | 5 |
| Total `amountVnd` of written rows | **280000 VND** |
| Chunk count with `chunkSize = 3` | **3**: [3, 3, 1] |

**Business limitation:** the example treats `CAPTURED` as a source-confirmed capture event. It does not handle refunds, chargebacks, CDC updates/deletes, multiple currencies, duplicate `eventId`s, or accounting reports; those require dedicated contracts and processing steps.

## 3. Distinguishing Four Types of "Batches"

### 3.1. Business Batch

A business batch is the **dataset within a frozen scope**: for instance, all confirmed transactions on Nov 29 per a source snapshot. It has an identity (run ID, source snapshot, date/window, version) and completion criteria.

A batch can contain billions of rows, so it is **not** a `List` on the heap.

### 3.2. In-Memory Chunk

A chunk is a **bounded technical unit of processing**, e.g., up to 3,000 records. Chunk size is chosen to manage allocations, read/write overhead, and throughput.

One business batch may consist of thousands of chunks. The boundary between chunk 1 and chunk 2 usually carries **no business meaning**.

### 3.3. Micro-Batch

A micro-batch is a batch of data collected/processed **at a time cadence or from a continuous source**, e.g., polling new events every 5 seconds and updating state. A micro-batch may itself be split into multiple in-RAM chunks.

If the same aggregation key appears in two micro-batches, you must maintain or merge **cross-batch state**. Do not treat a single micro-batch's output as the final period total without a merge mechanism.

### 3.4. Transaction/Commit Batch

A transaction batch is a group of changes **committed atomically** (if the target supports it) or managed via an **idempotency/commit protocol**.

This is **not automatically** the chunk sitting in RAM. For the file in Section 2, we can write three chunks to a staging file, yet **publish the whole file only after all chunks complete**. That does not mean each chunk is an independently committed final output.

| Unit | Scope | Purpose | Automatically Atomic? |
| --- | --- | --- | --- |
| Business batch | Whole run/snapshot/period | Define data to be processed | No |
| Chunk | Up to C records in RAM | Bound memory, optimize throughput | No |
| Micro-batch | Events per wave/cadence | Continuous stateful processing | No |
| Transaction batch | Target changes committed together | Consistency, retries | Depends on sink/transaction |

## 4. Data Contract Before Chunking

A chunked pipeline still requires defining **data grain**, types, and input constraints.

### 4.1. Input Schema

| Field | Parsed Type | Example Requirement |
| --- | --- | --- |
| `eventId` | `String` | Non-blank, alphanumeric/hyphen/underscore only |
| `accountId` | `String` | Non-blank, same ID convention |
| `eventType` | Enum | Only `CAPTURED` or `FAILED` |
| `occurredAt` | `Instant` | Valid ISO-8601 string with offset |
| `amountVnd` | `long` | Non-negative; `CAPTURED` must be positive |
| `currency` | String | Exactly `VND` within example scope |

Time normalization rule:

\[
minuteStartUtc = \operatorname{truncateToMinute}
(\operatorname{toInstant}(occurredAt)).
\]

Both `2026-11-29T10:00:05Z` and `2026-11-29T17:00:05+07:00` must yield the same UTC minute. Never use the machine's default timezone or read time to infer event time.

### 4.2. Validate Before or After Filtering?

Two policies exist:

- **Validate whole record then filter:** every source row, including `FAILED`, must pass schema, timestamp, currency, and amount parsing per contract.
- **Early filter on select fields:** may skip parsing unused columns for `FAILED`, but must explicitly specify required fields and how corrupted data is detected.

This lesson chooses **validate first, filter later**. If a `FAILED` row has an invalid timestamp, the job raises an error instead of silently skipping it. This is an **illustrative policy**, not mandatory for every pipeline.

### 4.3. Choosing Error Handling

| Case | Illustrative Policy | Production Options to Consider |
| --- | --- | --- |
| Header differs from schema | Fail run | Support approved schema versions/mappings |
| Row has 7 columns instead of 6 | Fail run | RFC-compliant CSV parser + quarantine |
| Bad timestamp | Fail run | Quarantine with line number and reason |
| Non-VND currency | Fail run | Route to pipeline for other currencies |
| Valid `FAILED` | Filter, increment counter | Branch to monitoring if needed |
| Amount overflows `long` | Fail run | Use higher-precision numeric type |
| Sink out of disk space | Fail, do not publish staging | Bounded retries/re-orchestration |
| Replay of same event | Not auto-deduped in demo | Upstream dedup or durable state store |

**Do not use chunk size to "hide" bad records:** smaller chunks only catch errors earlier or reduce rework, they do not make invalid data valid.

## 5. Pipeline Design Across Clear Boundaries

~~~mermaid
flowchart LR
    S["Source snapshot / CSV"] --> R["BufferedReader"]
    R --> C["Chunk of up to C lines"]
    C --> V["Validate + parse"]
    V --> F["Filter CAPTURED"]
    F --> M["Normalize + map"]
    M --> W["BufferedWriter to staging"]
    W --> Q["Verify read/filter/write/sum"]
    Q --> P["Publish complete version"]
    V -. "Error -> no publish" .-> E["Fail/quarantine per contract"]
~~~

### 5.1. Source

The source must be **complete and consistently readable**: immutable file, object storage snapshot, transaction snapshot, or manifested file list. If the source receives appends/edits mid-scan, results can shift within a single run.

Pin **source snapshot/URI, size, checksum/ETag, or commit version** as supported by infrastructure. Do not overwrite the source mid-run if reproducibility is a goal.

### 5.2. Reader

`BufferedReader` reduces I/O syscalls compared to unbuffered byte reads. Each iteration holds **at most chunkSize records**. If records can be arbitrarily long, bound **line/byte length**, because `readLine()` can allocate an unusually huge string.

### 5.3. Transformer

Steps depending only on the current record—parse, validate, normalize, filter, projection—can run **per line or per chunk** without keeping whole-dataset business state.

`Stream API` can process a `List` **holding a single chunk**, unlike calling `toList` on the entire file. With `chunkSize=C`, the temporary output list holds at most `C` records (before any fan-out).

### 5.4. Writer

`BufferedWriter` writes transformed lines incrementally. A successful `write` call **does not mean data is durably published**; buffers, OS filesystem caches, and commit protocols are separate layers.

The sample program writes to a **temporary file in the output directory**, closes reader/writer, then uses an atomic rename/move **if supported by the filesystem**. Never silently fall back to partial copy and publish.

### 5.5. Reconciliation Before Publish

Under the validate-all-then-filter policy:

\[
rowsRead = rowsFiltered + rowsWritten.
\]

In the sample dataset: \(7 = 2+5\). For written rows:

\[
sumWritten = 100000+70000+50000+40000+20000
=280000\ \text{VND}.
\]

The sum includes only **retained CAPTURED events**, not the two FAILED rows. If a `flatMap` expands one input into multiple outputs, the row equation must account for actual output count and fan-out rules.

## 6. Java 17: Reading, Transforming, and Writing in Chunks

### 6.1. Decisions in the Example

The following program states its limitations **explicitly**:

1. Runs in a **single JVM**, processing **one source file**, single-threaded.
2. `chunkSize` from 1 to 10,000; demo uses **3**.
3. To keep read memory bounded, **each line is capped at 4,096 UTF-16 chars**, checked *before* constructing the full line string. This is a **character** limit, not an exact byte quota.
4. Simple CSV with exactly **6 columns**, no embedded commas or quotes inside values. Production data with quoted fields, embedded newlines, or complex encodings must use a streaming CSV parser with byte/record limits and proper schema.
5. `InputPayment` represents an identified event; **no cross-chunk dedup**. The source must be pre-deduped or a proper stateful step added.
6. Output consists of **filtered/mapped rows**, **not group-by results**. Therefore chunk boundaries do not drop contributions to a business group.
7. Tracks and prints counters `rowsRead`, `rowsFiltered`, `rowsWritten`, `chunks`, and `totalVnd`; totals check for integer overflow.
8. The output file is published **only after the entire run**, not per chunk. Fails if atomic rename is unsupported.

### 6.2. Complete Program

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public class ChunkedBatchPipeline {

    private static final int MAX_LINE_CHARS = 4096;
    private static final int MAX_CHUNK_SIZE = 10_000;

    private static final String HEADER =
        "eventId,accountId,eventType,occurredAt,amountVnd,currency";

    private static final Pattern ID =
        Pattern.compile("[A-Za-z0-9_-]+");

    enum EventType { CAPTURED, FAILED }

    record InputPayment(
        String eventId,
        String accountId,
        EventType type,
        Instant occurredAt,
        long amountVnd
    ) {}

    record OutputPayment(
        String eventId,
        String accountId,
        Instant minuteStartUtc,
        long amountVnd
    ) {
        String asCsv() {
            return eventId + "," + accountId + ","
                + minuteStartUtc + "," + amountVnd;
        }
    }

    static final class Metrics {
        long rowsRead;
        long rowsFiltered;
        long rowsWritten;
        long chunks;
        long totalVnd;
    }

    // Never hold strings exceeding MAX_LINE_CHARS characters at once.
    // Supports LF and CRLF, does not support embedded newlines in fields.
    static String readBoundedLine(
        BufferedReader reader
    ) throws IOException {
        StringBuilder text = new StringBuilder();

        while (true) {
            int next = reader.read();

            if (next == -1) {
                if (text.length() == 0) {
                    return null;
                }
                if (text.charAt(text.length() - 1) == '\r') {
                    text.setLength(text.length() - 1);
                }
                return text.toString();
            }

            if (next == '\n') {
                if (text.length() > 0
                        && text.charAt(text.length() - 1) == '\r') {
                    text.setLength(text.length() - 1);
                }
                return text.toString();
            }

            text.append((char) next);
            if (text.length() > MAX_LINE_CHARS) {
                throw new IOException(
                    "Input line exceeds character limit"
                );
            }
        }
    }

    static InputPayment parse(
        String line, long lineNumber
    ) {
        String[] f = line.split(",", -1);

        if (f.length != 6
                || !ID.matcher(f[0]).matches()
                || !ID.matcher(f[1]).matches()) {
            throw new IllegalArgumentException(
                "Invalid columns/IDs at line " + lineNumber
            );
        }

        try {
            EventType type = EventType.valueOf(f[2]);
            Instant time = OffsetDateTime.parse(f[3])
                .toInstant();
            long amount = Long.parseLong(f[4]);

            if (!"VND".equals(f[5])
                    || amount < 0
                    || (type == EventType.CAPTURED
                        && amount == 0)) {
                throw new IllegalArgumentException(
                    "Invalid payment fields"
                );
            }

            return new InputPayment(
                f[0], f[1], type, time, amount
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Invalid row at line " + lineNumber, ex
            );
        }
    }

    static OutputPayment transform(InputPayment row) {
        return new OutputPayment(
            row.eventId(),
            row.accountId(),
            row.occurredAt().truncatedTo(ChronoUnit.MINUTES),
            row.amountVnd()
        );
    }

    static void writeChunk(
        List<InputPayment> chunk,
        BufferedWriter writer,
        Metrics metrics
    ) throws IOException {
        // Stream input is only one chunk, NOT the whole file.
        List<OutputPayment> output = chunk.stream()
            .filter(row -> row.type() == EventType.CAPTURED)
            .map(ChunkedBatchPipeline::transform)
            .toList();

        for (OutputPayment row : output) {
            writer.write(row.asCsv());
            writer.newLine();

            metrics.rowsWritten =
                Math.addExact(metrics.rowsWritten, 1L);
            metrics.totalVnd =
                Math.addExact(metrics.totalVnd, row.amountVnd());
        }

        metrics.rowsFiltered = Math.addExact(
            metrics.rowsFiltered,
            chunk.size() - output.size()
        );

        metrics.chunks = Math.addExact(metrics.chunks, 1L);
    }

    static void process(
        Path input,
        Path staging,
        int chunkSize,
        Metrics metrics
    ) throws IOException {
        try (
            BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8
            );
            BufferedWriter writer = Files.newBufferedWriter(
                staging, StandardCharsets.UTF_8
            )
        ) {
            String header = readBoundedLine(reader);
            if (!HEADER.equals(header)) {
                throw new IllegalArgumentException(
                    "Unsupported input header"
                );
            }

            writer.write(
                "eventId,accountId,minuteStartUtc,amountVnd"
            );
            writer.newLine();

            List<InputPayment> chunk = new ArrayList<>(
                Math.min(chunkSize, 1024)
            );

            long lineNumber = 1L;
            String line;
            while ((line = readBoundedLine(reader)) != null) {
                lineNumber = Math.addExact(lineNumber, 1L);

                // Validate every line, including FAILED.
                InputPayment row = parse(line, lineNumber);
                chunk.add(row);
                metrics.rowsRead = Math.addExact(
                    metrics.rowsRead, 1L
                );

                if (chunk.size() == chunkSize) {
                    writeChunk(chunk, writer, metrics);
                    chunk.clear();
                }
            }

            // Flush final chunk with fewer than chunkSize rows.
            if (!chunk.isEmpty()) {
                writeChunk(chunk, writer, metrics);
                chunk.clear();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: java ChunkedBatchPipeline"
                + " <input.csv> <output.csv> <chunkSize>"
            );
        }

        Path input = Path.of(args[0])
            .toAbsolutePath().normalize();
        Path output = Path.of(args[1])
            .toAbsolutePath().normalize();

        int chunkSize = Integer.parseInt(args[2]);
        if (chunkSize < 1 || chunkSize > MAX_CHUNK_SIZE) {
            throw new IllegalArgumentException(
                "chunkSize must be in [1, 10000]"
            );
        }

        if (!Files.isRegularFile(input)
                || input.equals(output)
                || (Files.exists(output)
                    && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input must be distinct from output"
            );
        }

        Path outputDirectory = output.getParent();
        if (!Files.isDirectory(outputDirectory)) {
            throw new IllegalArgumentException(
                "Output directory does not exist"
            );
        }

        Path staging = Files.createTempFile(
            outputDirectory, "batch-", ".part"
        );

        Metrics metrics = new Metrics();
        try {
            process(input, staging, chunkSize, metrics);

            if (metrics.rowsRead !=
                Math.addExact(
                    metrics.rowsFiltered, metrics.rowsWritten
                )) {
                throw new IllegalStateException(
                    "Read/filter/write reconciliation failed"
                );
            }

            // Fail if filesystem does not support atomic move.
            Files.move(
                staging, output,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            throw new IOException(
                "Atomic output publish unavailable", ex
            );
        } finally {
            Files.deleteIfExists(staging);
        }

        System.out.println(
            "rowsRead=" + metrics.rowsRead
            + ", rowsFiltered=" + metrics.rowsFiltered
            + ", rowsWritten=" + metrics.rowsWritten
        );
        System.out.println(
            "chunks=" + metrics.chunks
            + ", totalVnd=" + metrics.totalVnd
        );
    }
}
~~~

### 6.3. Running the Program

Save the code as `ChunkedBatchPipeline.java`, save the Section 2.1 dataset as `payments.csv`, then run:

~~~text
javac ChunkedBatchPipeline.java
java ChunkedBatchPipeline payments.csv processed.csv 3
~~~

Expected console output:

~~~text
rowsRead=7, rowsFiltered=2, rowsWritten=5
chunks=3, totalVnd=280000
~~~

`processed.csv` contains the **5 CAPTURED rows** matching Section 2.1. Chunk 1 has 3 rows and retains EVT-01, EVT-03; chunk 2 has 3 rows and retains EVT-04, EVT-05; chunk 3 has EVT-07. No chunk is **treated as a time window** or **an independent commit**.

### 6.4. Why Does the Example Not Hold All Input?

- `readBoundedLine` bounds line character count before constructing the whole record, reducing the risk of a single huge line causing unbounded allocation. This limit **does not replace** byte quotas or a full production CSV parser.
- `chunk` holds at most `chunkSize` `InputPayment` objects.
- `output` inside `writeChunk` holds at most `chunkSize` `OutputPayment` objects; both lists coexist during writing.
- After writing completes, `chunk.clear()` drops references to processed records; the JVM may retain **internal array capacity** for reuse, which is not a memory leak.
- `BufferedWriter` streams results to staging instead of accumulating a `List` of the whole output.
- Metric counters are fixed size. There is no `Map` holding all accounts or `Set` holding all IDs.
- If parsing, summing, writing, or publishing fails, staging is never promoted to the final output name.

With `C=chunkSize` and bounded record sizes, chunk working memory is **\(O(C)\) records**, not \(O(N)\) for N source rows. In practice there are also reader/writer buffers, temporary objects, JVM runtime, and output state; do not infer a fixed byte number from \(O(C)\) notation alone.

### 6.5. Publication Guarantee Limitations

`ATOMIC_MOVE` is only available on certain filesystems and target configurations. The lesson explicitly **does not fall back** to copy-and-delete because that could expose partially written files. In production environments, note:

- Atomic rename does not replace **fsync/durability** against machine or filesystem crashes.
- It does not guarantee **atomic transactions across multiple output files** or updating a database alongside a file.
- If multiple runs write to the **same output path**, locks, versioned paths, or manifest publication mechanisms are required.
- On some platforms, atomic replace over an existing target has specific behaviors; prefer **versioned output names and a published pointer/manifest** when strictness is required.
- Staging files must have access permissions and retention suited to sensitive data; on error, keep error logs without exposing unverified data.

## 7. Choosing Chunk Size by Measurement

### 7.1. Chunks Too Small

When `chunkSize=1`:

- Chunk creation/flush count rises.
- Per-chunk operational overhead is higher.
- Fewer opportunities to amortize map/filter/write costs, especially for database/network sinks.
- However, in-chunk record memory is low and per-chunk error detection latency is short.

`chunkSize=1` can still fit very simple transforms or huge records; it is not inherently bad.

### 7.2. Chunks Too Large

When a chunk holds hundreds of thousands of records:

- Input list and output list live concurrently in heap.
- Long records and object metadata push up peak heap.
- If writers/codecs also maintain batch buffers, **multiple copies of data** may exist.
- GC pauses and wait time before flushing a chunk can climb.
- On failure, the amount of rework per commit unit can be large, depending on transaction boundaries.

Never size chunks by row count alone. A million short lines and a million nested JSON objects have **vastly different memory footprints**.

### 7.3. Estimation Model

Let:

- \(C\): maximum records per chunk;
- \(s_\text{in}\): average memory per input object and its strings;
- \(s_\text{out}\): average memory per output object;
- \(p\): fraction of records retained;
- \(Q\): number of chunks/records buffered in queues;
- \(B\): total buffers across reader, writer, codec, and runtime.

A conceptual estimate:

\[
M_\text{working} \approx
C\,s_\text{in}+pC\,s_\text{out}
+M_\text{queue}(Q)+B+M_\text{other state}.
\]

This is not an exact byte measurement. For parsers/transforms with fan-out, output can **exceed C**; set an upper bound on items produced per input or switch to streaming writes.

### 7.4. Benchmarking Procedure

Test configurations such as `C=100`, `C=1000`, `C=5000` on representative data:

| Measurement | What to Record |
| --- | --- |
| Throughput | Records/s, bytes/s |
| Latency | Chunk processing time, p95/p99 if applicable |
| Memory | Peak heap, RSS, direct/off-heap |
| GC | Collection count, total pause, allocation rate |
| I/O | Read/write throughput, fsync, file descriptors |
| Sink | Batch/API latency, retries, throttling |
| Accuracy | Input/filter/output counts and sums |
| Recovery | Rerun duration on failure near the end |

Keep the **same snapshot, rule version, and resources** across comparisons. Pick a setting with **headroom** for data variance, checkpoints, and infrastructure faults rather than chasing peak throughput in one tiny test.

## 8. Writing in Chunks to Databases or APIs

### 8.1. Batch Insert/Upsert

When the sink is a database, build **a group of up to C operations** and use JDBC batching:

~~~java
// Illustrated within a scope that already has connection and chunk.
try (var statement = connection.prepareStatement(
        "INSERT INTO normalized_payments"
        + " (event_id, account_id, minute_start_utc, amount_vnd)"
        + " VALUES (?, ?, ?, ?)"
    )) {
    for (OutputPayment p : chunk) {
        statement.setString(1, p.eventId());
        statement.setString(2, p.accountId());
        statement.setObject(3, p.minuteStartUtc());
        statement.setLong(4, p.amountVnd());
        statement.addBatch();
    }
    statement.executeBatch();
}
~~~

This snippet is an **isolated example**, assuming an existing `connection` and `OutputPayment`; check JDBC driver support for temporal types, auto-commit, transactions, and batch limits. `executeBatch` **does not automatically guarantee** the whole batch commits atomically across all drivers/configurations.

### 8.2. Retries Must Not Duplicate Records

Suppose the DB successfully commits chunk 1, and the application loses connection before receiving the response. Retrying the same chunk with `INSERT` without a unique key can write records twice.

Designs typically require:

- **Stable business/output key**, e.g., `eventId` if it truly identifies an event uniquely within scope.
- **Unique constraint**, idempotent upsert, or a transaction/batch ledger mechanism.
- **Batch ID/source position** to determine which scope was applied.
- Distinguishing **same-payload retries** from **valid UPDATE revisions**.
- Handling ambiguous batch outcomes after timeouts—never assume a timeout guarantees failure or guarantees success.

For a multi-operation chunk, if the sink allows **partial success**, retries must handle individual records or use transactions/proper idempotency instead of assuming all-or-nothing.

### 8.3. Do Not Equate a Chunk with a Transaction

You may choose to `commit` every chunk if the sink supports transactions and the contract permits, yet in that case:

- Chunk 1 commits while chunk 2 fails: output can be **partial**.
- Consumers must recognize the result as **IN_PROGRESS** rather than a complete report.
- You can write into a **staging table keyed by runId**, verify all chunks, and then **publish a marker/version**.
- Across multiple sinks, use a consistent publication protocol; a DB transaction does not protect files/object storage or external APIs outside that protocol.

## 9. State and Transformations Crossing Chunk Boundaries

### 9.1. Group-By: Groups Can Span Multiple Chunks

Suppose source order is:

~~~text
Chunk 1: A@10:00 100000; B@10:00 70000
Chunk 2: A@10:00 50000; A@10:01 30000
~~~

Running `groupingBy` separately per chunk and **publishing immediately as final totals** yields two total rows for `A@10:00`.

Correct options:

1. **Maintain cross-chunk state:** `Map<GroupKey,Accumulator>`, flushing once complete; memory grows with distinct keys.
2. **Pre-sorted input by key:** track one current group, flush on key change; business memory is nearly `O(1)` besides buffers.
3. **External sort/partition + merge:** handle unsorted inputs larger than RAM.
4. **Partial aggregate → merge:** write per-chunk partial totals followed by a second aggregation pass over the same keys.

**Never implicitly assume a chunk boundary is a group or time-window boundary.**

### 9.2. Cross-Chunk Deduplication

If `EVT-01` appears in chunk 1 and chunk 3, deduplicating with a `HashSet` **recreated per chunk** misses cross-chunk duplicates.

Define grain/ID, time horizon, and mechanism:

- Dedup at the **frozen source snapshot** before this step.
- Exact full-dataset dedup via **external sort by ID, partitioning, or state store**.
- Cross-chunk dedup using a run-wide set when cardinality is small enough.
- Sink-side idempotency when suitable for the data; do not treat the sink as a contractless "data cleaner."

Bloom filters have false positives; do not use them to drop payment events requiring exactness unless explicitly approved by the business.

### 9.3. Sorting and Top-K

`sorted` on a single chunk yields **in-chunk order only**, not globally sorted output. To sort the whole set, generate **sorted runs** and merge by key.

Exact Top-K under a total order can maintain a **min-heap of size K** across chunks. If required to **include all ties at rank K**, result row count can exceed K; you need a policy to retain/reread candidates and a replayable source.

### 9.4. Joins and Reference Data

Enrichment against small dimensions can use a **version-pinned** reference `Map` while streaming fact chunks. However:

- Memory budget must include the dimension map size.
- Dimension keys must be unique within scope/version to avoid multiplying facts.
- If dimensions change while the job runs, chunks could see different versions; use a **pinned snapshot** or temporal join per contract.
- If both sides are large, use partitioned hash/sort-merge joins or controlled lookups; never load both datasets into `List`s.

### 9.5. Incremental UPDATE/DELETE

If the input is a **CDC change log**, an `UPDATE` may carry before/after images, while a `DELETE` must retract the prior contribution. You cannot merely run `sum += newAmount` on each chunk's summary.

For instance, P2 updates from 50000 to 80000:

\[
newSum = oldSum-50000+80000.
\]

To fix groups when account or event time changes, retract from the **old key** and add to the **new key**. You need state/ledgers by business key and version, regardless of chunk size.

## 10. Parallelism, Ordering, and Backpressure

### 10.1. Multi-Stage Pipelines

An advanced deployment may use three worker pools:

~~~text
Reader -> bounded queue -> Transform workers
       -> bounded queue -> Writer
~~~

**Bounded** queues are required so producers do not push unbounded records into RAM when writers slow down. With P chunks processing concurrently, total in-flight data scales roughly as `P × chunkSize`, excluding each worker's local inputs/outputs.

### 10.2. Output Ordering

The program in Section 6 is **sequential**, preserving source order of CAPTURED lines. With parallel transforms:

- Chunk 2 may finish faster than chunk 1.
- The writer may receive completed chunks out of order.
- If consumers require source order, tag `chunkSequence` or `sourceOffset` and use a **bounded** resequencing buffer.
- If ordering is not required, write partitioned outputs while preserving idempotency and reconciliation.

Do not assume `parallelStream` is always faster: it can multiply buffers/GC simultaneously, and side effects on shared maps or writers introduce races.

### 10.3. Producer Faster Than Consumer

Suppose the source produces 15,000 rows/sec while the sink writes 10,000 rows/sec. Backlog grows at:

\[
15000-10000=5000\ \text{rows/second}.
\]

After 60 seconds, pending volume grows by 300,000 rows without throttling. Splitting into smaller chunks **does not make backlog disappear**.

Solutions:

- Bounded queues and reader pause/pull mechanisms.
- Limit in-flight chunks, batch/API calls, and connection counts.
- Durable brokers/spooling when the source cannot pause.
- Monitor queue depth, input/output throughput, lag, heap/RSS, GC, and sink latency.
- When hitting limits, never silently drop valid business records to save RAM.

A queue bounded by **item count** does not bound bytes if record sizes vary; bound **record size** and buffer by bytes when strict limits apply.

## 11. Resilience and Safe Publication

### 11.1. Three Distinct Failure Categories

| Error | Examples | Impact and Handling |
| --- | --- | --- |
| **Data** | Wrong header, invalid timestamp | Fail/quarantine per contract, do not publish partial output |
| **Resource** | OOM, disk full, too many open files | Lower concurrency/chunk size, spill, controlled retry |
| **Infrastructure** | DB timeout, worker crash | Restore/replay per checkpoint and idempotent sink |
| **Semantic** | Per-chunk grouping without merge | Fix state design, do not just retry |
| **Reference** | Dimension snapshot changed mid-run | Pin version or temporal join |
| **Publication** | Rename/manifest failed | Keep old output, do not report completion |

### 11.2. Rerunning from Scratch

For finite batches and immutable sources, a simple strategy is:

1. Each run uses a **snapshot ID/manifest** and an output version.
2. Write to staging.
3. On error, discard staging and **rerun the entire snapshot**.
4. Publish only after reconciliation and completion.
5. Consumers see only outputs with **PUBLISHED status**.

The upside is no per-chunk checkpoint complexity. The downside is heavy rework if a failure happens near the end of a huge file.

### 11.3. Resuming by Chunk/Offset

To resume mid-way, persist synchronously:

- Immutable source identity: file checksum/version, snapshot ID.
- **Byte offset or record position** verifiable after decoding; for UTF-8/compressed streams, never carelessly treat `lineNumber` as a byte offset.
- Processed chunk order/ID and transform/rule version.
- Cross-chunk business state if any, e.g., per-group totals.
- Written output range, truncate/rollback mechanism, or idempotently keyed output.
- Commit/checkpoint marks **chunks safely written**, not merely read from the source.

A checkpoint recording "finished reading chunk 3" before the writer commits chunk 3 can lose data. Conversely, a writer committing before the checkpoint advances can **double-write** on replay.

### 11.4. Multi-Shard Output Files

For huge datasets, write **one output file per partition/chunk** with an immutable name (including runId + partition/chunk ID), then publish a **final manifest**:

~~~text
staging/run-123/part-0001.csv
staging/run-123/part-0002.csv
staging/run-123/part-0003.csv
staging/run-123/manifest.json

After verification:
  published/run-123/manifest.json
  points to the exact three frozen parts
~~~

Ensure the manifest references exact content (checksum, row count), never publish with missing parts, and prevent consumers from treating existing staging files as final results. State/manifest transitions depend on the filesystem, object store, or database, and do not automatically equate to single-file atomic rename.

## 12. Observing and Tuning Chunked Batch Pipelines

### 12.1. Metrics to Track

| Group | Metrics |
| --- | --- |
| Source | Input files, bytes, `sourceSnapshotId`, `rowsRead` |
| Filter/transform | `rowsValidated`, `rowsFiltered`, `rowsWritten`, error counts |
| Correctness | Input/output counts, sums, duplicate keys, unmatched, checksums |
| Chunk | `chunkSize`, `chunks`, time/chunk, p95, max record length |
| Memory | Live/peak heap, RSS, allocation rate, GC pause |
| I/O | Read/write MiB/s, disk free, retry count |
| Sink | Batch latency, success/partial failure, upsert conflicts |
| Concurrency | In-flight chunks, queue depth, worker lag |
| Publication | Staging/final path, run ID, rule version, publish status |

If data contains personal/financial info, logs should record **protected IDs, error codes, line numbers, and version info**, never dumping raw sensitive payloads by default.

### 12.2. Diagnosing Bottlenecks

- **High CPU, idle I/O:** parser, transform, or encoder is likely the bottleneck; profile before adding threads.
- **Fast reads, slow writes:** sink is the bottleneck; larger chunks can lower overhead but will not fix quotas/IOPS.
- **Heavy GC, high RSS:** chunks/queues too big, too many workers, or state retaining too many objects.
- **Uneven speed:** hot keys, compressed files, lock contention, disk throttling, checkpoints, or network.
- **Long publish time:** may include checksums, validation, fsync, or many part files.
- **`rowsRead` right but sums wrong:** check filters, currency, duplicate IDs, schema, overflow, and join fan-out; do not blame buffers.

Changing chunk size is only one lever. Sometimes you must **fix the algorithm** (streaming group scan, external sort), **fix the contract**, or **fix the sink** instead of adding RAM.

## 13. Testing and Reconciliation

### 13.1. Core Invariants

**Invariant 1 — No loss or duplication from chunking.** With the same source, rule version, and processing order as the example, changing `chunkSize` from 1 to 3 or 100 must yield the **exact same output rows**.

**Invariant 2 — Row conservation across filter.** When all rows parse and each input yields at most one output:

\[
rowsRead = rowsFiltered + rowsWritten.
\]

**Invariant 3 — Scoped monetary total.** Output `amountVnd` sum equals the sum of **retained CAPTURED records**, not the sum of all source rows.

**Invariant 4 — Consistent time normalization.** Two timestamps with different offsets representing the same instant map to the same UTC minute; chunk boundaries do not affect time rules.

**Invariant 5 — No partial file publication.** Failures during parse, write, or before publish must never expose half-written output under the published name.

**Invariant 6 — Chunk-bounded memory.** With 1:1 output and bounded record size, peak memory of input/output chunks does not scale linearly with total N. Any global map/state/queue growing with N must be accounted for separately.

**Invariant 7 — Clear replay semantics.** When the sink uses transactions/idempotency, replaying the same run/chunk must not produce duplicate business results; the file demo uses whole-run staging + atomic publish.

### 13.2. Test Matrix

| Case | Expected Behavior | Bug Caught |
| --- | --- | --- |
| 7-record dataset, chunk=3 | 3 chunks, keep 5, filter 2, sum 280000 | Wrong counts/totals |
| Same input, chunk=1 | 7 chunks, business output unchanged | Result depends on chunk boundaries |
| Same input, chunk=100 | 1 chunk, business output unchanged | Forgot to flush final chunk |
| Header-only input | Header-only output, chunks=0 | Mishandling empty batch/chunk |
| Exactly 6 records, chunk=3 | Two chunks, no trailing empty chunk | Bad EOF condition |
| 4 records, chunk=3 | Second chunk with 1 record still written | Forgot remainder flush |
| `+07:00` and `Z` same instant | Same UTC minute | Using local machine timezone |
| Valid `FAILED` row | Filtered and counted, amount not added | Adding FAILED into revenue |
| `FAILED` row with bad timestamp | Fails per validate-before-filter policy | Skipping data errors |
| ID with comma/quote | Demo parser rejects | Misaligned column splitting |
| Line >4096 chars | Reader fails before buffering whole line | Unbounded `readLine` |
| Chunk size 0 or >10000 | Rejected | Bad buffer allocation/RAM spike |
| Negative amount or CAPTURED=0 | Rejected per contract | Negative/0 amounts polluting KPIs |
| Sum exceeds `Long.MAX_VALUE` | Overflow detected, not published | Silent integer wraparound |
| Output path equals input path | Rejected, source not overwritten | Destroying input data |
| Parse error in final chunk | Previous final output untouched | Publishing broken staging |
| Filesystem lacks atomic move | Fails cleanly, no silent fallback | Consumer seeing partial file |
| Duplicate ID across two chunks | Needs upstream dedup/state store | Thinking chunk filter deduplicates |
| Same group across two chunks | Needs state/merge when aggregating | Two final totals for one key |
| Writer/API timeout after batch | Proper idempotent/transactional retry | Double-writing or losing data |
| Increased parallelism | Correctness unchanged, peak memory measured | Races and multiplied buffers |
| Dataset larger than heap | Does not load whole input, RSS within budget | Full-dataset `readAllLines`/`toList` |

### 13.3. Sample Data Reconciliation

~~~text
Input:
    7 data rows, 1 header row

Chunks when C=3:
    chunk-1: EVT-01, EVT-02, EVT-03
       kept: EVT-01, EVT-03
       filtered: EVT-02

    chunk-2: EVT-04, EVT-05, EVT-06
       kept: EVT-04, EVT-05
       filtered: EVT-06

    chunk-3: EVT-07
       kept: EVT-07
       filtered: none

Result:
    rowsRead     = 7
    rowsFiltered = 2
    rowsWritten  = 5
    chunks       = 3

Total CAPTURED amount:
    100000 + 70000 + 50000 + 40000 + 20000
    = 280000 VND

Check:
    7 = 2 + 5
~~~

### 13.4. Testing Mid-Pipeline Failures

A test worth more than happy-path data:

1. Produce a valid final output version `v1`.
2. Rerun with input `v2` containing an invalid row in the **last chunk**.
3. Verify the program fails, staging is cleaned up per policy, and output `v1` remains intact.
4. Fix `v2` data and rerun with the same new snapshot.
5. Cross-check `v2` output against an independent calculation; then test different chunk sizes.
6. Simulate a filesystem without atomic move and verify no partial-publish fallback occurs.
7. For a database sink, simulate timeout **after commit** and retry: the same ID must not appear twice.
8. Test maximum-length records, high chunk counts, and a slow writer to measure heap/RSS/queues.

For financial workloads, tests should cover **negative amounts, wrong currencies, duplicate events, revisions/updates/deletes**, and verify each policy, even if the simple demo only covers CAPTURED events.

## 14. Practice Exercises

**Exercise 1 — Choosing chunk count.** A file has 23 records, `chunkSize=10`. How many chunks?

**Answer:** Three chunks of sizes `[10,10,3]`. The final chunk must be flushed even though it has fewer than 10 rows.

**Exercise 2 — Chunks are not windows.** Events for the same account and minute appear in chunk 1 and chunk 4. Can each chunk compute final totals independently?

**Answer:** No. You must retain cross-chunk state or merge partial aggregates by key; chunks are not business boundaries.

**Exercise 3 — Counting and filtering.** Out of 12 valid rows, 8 are CAPTURED and 4 are FAILED. If each CAPTURED produces one output, which count equation must hold?

**Answer:** `rowsRead=12`, `rowsFiltered=4`, `rowsWritten=8`, and `12=4+8`.

**Exercise 4 — Memory.** Does switching from `readAllLines` to `Files.lines(...).toList()` satisfy the requirement not to retain the whole input?

**Answer:** No. `Files.lines` streams lazily, yet `toList()` still retains every line. You need sequential terminal processing or bounded chunks.

**Exercise 5 — Unusually large CSV lines.** You cap chunks at 500 lines, but each line can be up to 100 MiB. Is memory reliably bounded?

**Answer:** No. You must bound the size of **each record/field**, worker count, concurrent chunks, and buffers; chunk size only caps row count.

**Exercise 6 — Half-written files.** Why not write straight to the consumer-facing output path and wait until finished?

**Answer:** If an error occurs midway, consumers see incomplete data. Writing to staging, validating, and publishing atomically/via manifest separates finished results from work in progress.

**Exercise 7 — Database retry.** Chunk 1 committed, yet the producer received a timeout. What can a retry cause?

**Answer:** It can duplicate records if there is no unique key/upsert or batch ledger. Timeout does not prove commit failed; idempotency is mandatory.

**Exercise 8 — Grouping and paging.** You run `GROUP BY` per chunk and emit summary rows right away. Why can a group's total be wrong?

**Answer:** The same key can span multiple chunks. You must keep shared state, pre-sort and scan groups, or merge partial totals in a second phase.

**Exercise 9 — Concurrency.** Each chunk has 5,000 records, and the system allows 20 chunks in parallel. Is budgeting RAM for 5,000 records enough?

**Answer:** No. Up to 100,000 input records are in flight, plus outputs, queues, and per-worker buffers. Budget by concurrency and byte limits.

**Exercise 10 — Event time.** Do `2026-11-29T17:00:05+07:00` and `2026-11-29T10:00:05Z` fall into different UTC minute groups?

**Answer:** No. They are the exact same instant, sharing `minuteStartUtc` 10:00 UTC. Parse the offset instead of grouping on raw strings.

**Exercise 11 — Micro-batch outputs.** Two micro-batches deliver the same `eventId` due to retry. Does processing each micro-batch in chunks deduplicate them?

**Answer:** No. You need ID-based dedup across horizon/offsets or an idempotent sink, retaining state across micro-batches per the replay policy.

**Exercise 12 — Misplaced optimization.** Worker CPU and heap are idle while the DB sink frequently blocks writes. Should you increase chunks/threads indefinitely?

**Answer:** No. Measure sink limits/latency, tune batching and retries properly, and apply backpressure to cap backlog; raising concurrency inflates memory pressure and quota contention.

---

**Remember:** **Reading, transforming, and writing in chunks** is more than a loop taking C rows at a time; it is how you **bound live RAM, normalize inputs, write incrementally, and publish results safely**. Size chunks by measurement, cap record size and in-flight chunks. For group-by, distinct, joins, sorting, windows, or CDC, you must still manage **cross-chunk state** or use external sort/partition/merge. Above all, **a chunk boundary is neither a business boundary nor a commit boundary**, and a run is complete only once target data is reconciled and published per contract.
