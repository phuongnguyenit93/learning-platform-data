# Reading from a Collection, File, Query, or Event Source

## 1. Purpose and Role of the Data Reading Step

In a **DATA_PROCESSING** pipeline, the data reading step is where external data enters the processing system. The same normalization, filtering, transformation, grouping, join, and aggregation logic can receive input from multiple types of sources:

- **In-memory collections**: lists, sets, maps, or objects already loaded by the application.
- **Files**: CSV, TSV, JSON Lines, Parquet, or files stored on disk or in object storage.
- **Data queries**: relational databases via JDBC, data warehouses, or a query API.
- **Event sources**: message brokers, event logs, change data capture (CDC), or continuous data streams.

The job of the reading step is not merely to fetch data. The reader must also determine **what to read, from what point in time, with which schema version, in what order, whether re-reading is safe**, and how to handle malformed data or temporary source failures.

After this lesson, the learner will be able to:

1. Choose the appropriate reading approach among Java Collections/Stream API, files, queries, and event streams.
2. Distinguish between **bounded** and **unbounded** sources; understand the difference between a read operation and stream processing.
3. Write Java code that reads data with resource control, format validation, and conversion to a canonical model.
4. Design batch reading, incremental reading, and event-driven reading with rules for offsets, checkpoints, retries, and idempotency.
5. Verify record counts and correctness before passing data into transform, group, join, or aggregate steps.

## 2. Defining the Read Contract Before Choosing an API

Suppose a system ingests transactions to compute total amounts per customer. Regardless of the source, the reading layer needs to produce a consistent internal model:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime) {}
~~~

**Example contract**: each event has a unique `eventId`; `amount` is a non-negative decimal value in the major currency unit; `currency` is a currency code; `eventTime` is the event timestamp in UTC. If an external contract uses cents, milliseconds, or different field names, the reading layer must convert them deliberately.

| Contract aspect | Required questions |
| --- | --- |
| Scope | All data, a time range, a partition, or only new changes? |
| Data types and schema | Which fields are required; how are units, nulls, enums, versions, and defaults interpreted? |
| Consistency | Is a point-in-time snapshot required, or are records allowed to change while reading? |
| Ordering | Is sorting by key/time required, or is an unordered set of records sufficient? |
| Duplicates and gaps | Under what conditions might the source return duplicate records or omit records? |
| Resource limits | Can the data fit entirely in RAM; does the reader need pagination or load throttling? |
| Traceability | Can filename, line number, query key, topic/partition/offset, or read timestamp be recorded? |
| Error handling | Where are format errors, transient errors, and source disconnections retried, quarantined, or halted? |

Reading a record successfully does **not** guarantee it will be processed exactly once. To achieve correctness, one must consider the output write method, deduplication, and replayability.

### 2.1. Bounded, unbounded, and batch, streaming

- **Bounded sources** have a clear ending boundary, such as a `List` or a complete file.
- **Unbounded sources** can continue receiving data indefinitely, such as an event topic.
- **Batch** processes a dataset in runs with a defined completion point. Batch can also read from an unbounded source by fixing an offset or time range.
- **Streaming** processes data incrementally as it arrives. Simply using `java.util.stream.Stream` does not mean continuous streaming: the Java Stream API typically traverses a finite source and does not inherently provide checkpoints, watermarks, or event delivery guarantees.

~~~mermaid
flowchart LR
    A["Collection"] --> E["Read and decode"]
    B["File"] --> E
    C["Query"] --> E
    D["Event source"] --> E
    E --> F["Validate and normalize"]
    F --> G["Filter / transform / join"]
    G --> H["Group / aggregate / write output"]
    E --> I["Format errors, source errors"]
    F --> I
    I --> J["Retry / quarantine / DLQ"]
~~~

The boundary between **reading and normalization** is especially useful: a data version adapter can be reused across historical files, databases, and event streams.

## 3. Reading Data from Java Collections

A Collection is the simplest source when objects are already in RAM. A `List` preserves element order; a `Set` represents a duplicate-free collection under `equals/hashCode` rules; a `Map` provides access by key and does not automatically guarantee the same iteration order across implementations.

### 3.1. Traversing and processing with the Stream API

Example using Java 17 or later:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class CollectionReadExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("p-1", "c-1", new BigDecimal("12.50"), "USD",
                    Instant.parse("2026-11-29T01:00:00Z")),
            new Payment("p-2", "c-2", new BigDecimal("5.00"), "USD",
                    Instant.parse("2026-11-29T01:01:00Z")),
            new Payment("p-3", "c-1", new BigDecimal("7.25"), "USD",
                    Instant.parse("2026-11-29T01:02:00Z"))
        );

        Map<String, BigDecimal> totalByCustomer = payments.stream()
            .filter(p -> p.amount().signum() >= 0)
            .collect(Collectors.groupingBy(
                Payment::customerId,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));

        System.out.println(totalByCustomer);
        // {c-1=19.75, c-2=5.00} (key order is not guaranteed)
    }
}
~~~

The processing flow consists of **source → filter → group → aggregate**. `stream()` only creates a traversal; operations such as `filter` and `map` are intermediate and are executed only when a terminal operation such as `collect` is invoked. Once consumed, a `Stream` cannot be reused.

In the example above, the filter excludes negative values to illustrate the operation; in a production pipeline, **invalid values should be counted and quarantined according to policy**, not silently dropped. If multiple currencies exist, grouping must be done by both **customerId** and **currency** to avoid adding USD and EUR together.

### 3.2. When is this reading approach appropriate?

Collections are suitable for preloaded data, small reference catalogs, mock data, unit tests, medium-sized batches, or intermediate steps after a bounded query. They do not solve the problem of reading tens of millions of records from an external source.

Points to control:

- **Memory**: the entire Collection is usually already in RAM. `stream()` does not reduce the memory footprint of elements already stored.
- **Mutability**: if another thread modifies an `ArrayList` during traversal, results may become inconsistent or raise `ConcurrentModificationException`. A snapshot, synchronization, or an appropriate data structure is required.
- **Ordering**: `HashMap` and `HashSet` do not guarantee stable iteration order. If needed, sort explicitly or use an order-preserving structure.
- **Parallelism**: `parallelStream()` is not faster by default; avoid side effects on shared variables and consider thread pools, ordering, and workload size.
- **Repeated reads**: a Collection can be traversed multiple times, but results will change if the Collection is mutated between passes.

A snapshot can be created with `List.copyOf(collection)` when there are no null elements, though this is only a **shallow copy**: child objects may still change if they have mutable state.

## 4. Reading Data from Files

Files are a common batch source: CSV/TSV exports, JSON Lines logs, historical data, or ingested files from external systems. Before reading, one must know **the path, character encoding, format, delimiter, schema, header rules, and whether the file has finished being written**.

### 4.1. Choosing a file reading API in Java

| API | Suitable for | Watch out for |
| --- | --- | --- |
| `Files.readAllLines(path, UTF_8)` | Small files, quick prototypes | Loads all lines into memory |
| `Files.newBufferedReader(...)` | Sequential reading, attaching line numbers and handling per-line errors | Must close the reader with try-with-resources |
| `Files.lines(path, UTF_8)` | Lazy pipeline via Stream API | Stream holds I/O resources and must be closed; I/O errors during traversal may appear as `UncheckedIOException` |
| `Files.newInputStream(...)` | Binary data, decompression, or custom parser libraries | Managing buffers, decoders, and closing the stream |
| Format libraries (CSV, Parquet, Avro, JSON) | Formats with escaping rules, schemas, or binary layouts | Choose a format-compliant parser and check schema compatibility |

Do not use `String.split(",")` as a general-purpose CSV parser: data such as `"Hà Nội, Việt Nam"` or fields containing newlines inside quotes require a parser that understands quoting rules. The next example uses a **simple TSV** whose contract guarantees **no tabs or newlines inside fields**.

### 4.2. Example: reading TSV line by line and processing each record

Suppose `payments.tsv` has UTF-8 content:

~~~text
event_id	customer_id	amount	currency	event_time
p-1	c-1	12.50	USD	2026-11-29T01:00:00Z
p-2	c-2	5.00	USD	2026-11-29T01:01:00Z
p-3	c-1	7.25	USD	2026-11-29T01:02:00Z
~~~

Instead of collecting everything into a `List`, the following method reads and passes each line to a callback. Each line must have exactly five fields; missing or malformed fields fail the batch and report the line number for investigation.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;

public class TsvReaderExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    static Payment parseRow(String line, long lineNumber) {
        String[] fields = line.split("\t", -1); // Keep trailing empty fields
        if (fields.length != 5 ||
            fields[0].isBlank() || fields[1].isBlank() ||
            fields[3].isBlank()) {
            throw new IllegalArgumentException(
                "Invalid fields at line " + lineNumber);
        }

        try {
            BigDecimal amount = new BigDecimal(fields[2]);
            if (amount.signum() < 0 || amount.scale() > 2) {
                throw new IllegalArgumentException(
                    "Invalid amount at line " + lineNumber);
            }
            return new Payment(
                fields[0], fields[1], amount, fields[3],
                Instant.parse(fields[4])
            );
        } catch (NumberFormatException | DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "Invalid value at line " + lineNumber, ex);
        }
    }

    static void readTsv(Path path, Consumer<Payment> onPayment)
            throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String header = reader.readLine();
            if (!"event_id\tcustomer_id\tamount\tcurrency\tevent_time"
                    .equals(header)) {
                throw new IllegalArgumentException("Unexpected TSV header");
            }

            String line;
            long lineNumber = 1;
            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue; // Example policy: allow blank lines
                }
                onPayment.accept(parseRow(line, lineNumber));
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Map<String, BigDecimal> totals = new HashMap<>();
        readTsv(Path.of("payments.tsv"), payment ->
            totals.merge(payment.currency(), payment.amount(),
                    BigDecimal::add)
        );
        System.out.println(totals); // {USD=24.75}
    }
}
~~~

This is a **fail-fast** example, appropriate when data must be strictly clean: an error appearing after several lines may leave the in-memory aggregator partially updated without completing. For pipelines writing to a database or external system, **transactions, staging, or an idempotent sink** are needed so retries do not cause partial writes or duplicate results.

For large volumes, a **per-row quarantine** policy can be applied: record `fileId`, `lineNumber`, the error reason, and a masked record without sensitive data, while incrementing an error counter. Proceed only if the error rate remains within the permitted business threshold. Never automatically drop bad rows without reconciliation metrics.

### 4.3. File completeness and incremental reading

An issue independent of the parser is **when a file is ready**. Reading a file while another system is still writing to it can expose a truncated file, making it impossible to distinguish an error from the end of data. Common approaches include:

1. The writer writes to a temporary name, finishes writing and closes the file, then renames it to the ready filename per storage conventions.
2. Using a manifest or `_SUCCESS` marker to list the exact files belonging to a batch.
3. Recording checksums, file sizes, and expected record counts for verification before processing.
4. Attaching a `fileId`, ingest timestamp, and processing status to prevent accidentally reprocessing the same file.

In object storage or distributed systems, rename semantics may differ from local filesystems; rely on the manifest or commit protocol supported by the platform.

When reading multiple files, the order returned by `Files.list()` carries no inherent business meaning. Use a manifest, partition names, or sort according to a documented rule. Define how to handle duplicate filenames, late-arriving files, and reloaded files.

## 5. Reading Data from Queries

Database queries are suitable when filtering by conditions, retrieving a structured dataset, joining with source tables, or taking a snapshot for batch processing. In Java, **JDBC** enables reading via `Connection`, `PreparedStatement`, and `ResultSet`.

### 5.1. Example: row-by-row JDBC traversal

Suppose the `payments` table has columns:

- `event_id`, `customer_id`: string.
- `amount`: exact decimal type.
- `currency`: string.
- `event_time`: `TIMESTAMP WITH TIME ZONE` or an equivalent type supported by the JDBC driver.

Example reading the interval `[from, to)`, using bound parameters instead of raw SQL string concatenation:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.function.Consumer;

public class JdbcReaderExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    static void readPayments(Connection connection,
                             Instant from,
                             Instant to,
                             Consumer<Payment> onPayment)
            throws SQLException {
        String sql = """
            SELECT event_id, customer_id, amount, currency, event_time
            FROM payments
            WHERE event_time >= ? AND event_time < ?
            ORDER BY event_time, event_id
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setObject(1,
                OffsetDateTime.ofInstant(from, ZoneOffset.UTC));
            statement.setObject(2,
                OffsetDateTime.ofInstant(to, ZoneOffset.UTC));
            statement.setFetchSize(500); // Hint, driver-dependent
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    BigDecimal amount = rs.getBigDecimal("amount");
                    OffsetDateTime time = rs.getObject(
                        "event_time", OffsetDateTime.class);
                    Payment payment = new Payment(
                        rs.getString("event_id"),
                        rs.getString("customer_id"),
                        amount,
                        rs.getString("currency"),
                        time.toInstant()
                    );
                    onPayment.accept(payment);
                }
            }
        }
    }
}
~~~

`onPayment` is invoked one row at a time, so the example **does not build a list holding all rows**. However, the JDBC driver may still prefetch multiple rows: `setFetchSize`, cursor configuration, transactions, and actual streaming behavior **depend on the driver, database, and connection mode**. Check the documentation for the driver in use.

`OffsetDateTime` assumes a timestamp type with an offset or an equivalent mapping. If a column stores local time without a time zone, define the time zone at the read boundary; never assume every value is UTC.

### 5.2. Range limiting, pagination, and incremental reading

Scanning the entire table with `SELECT *` on every run easily overloads the source system. A simpler strategy is an **incremental watermark** on `updated_at` or `event_time`. However, remembering only the maximum timestamp can **miss** rows with identical timestamps or late-arriving rows.

A **keyset pagination** pattern with an ascending key pair looks like (example syntax, depending on the DBMS):

~~~sql
SELECT event_id, customer_id, amount, currency, event_time
FROM payments
WHERE event_time > :last_time
   OR (event_time = :last_time AND event_id > :last_id)
ORDER BY event_time, event_id
LIMIT :batch_size;
~~~

For pagination to be correct, ensure the `(event_time, event_id)` pair defines a stable, unique order within the read scope. Incremental reading across runs also requires a **data cutoff boundary** and a policy for backdated inserts or historical updates. When updates or deletes are business-significant, scanning solely by `event_time` is usually insufficient; consider `updated_at`, change logs, or **CDC**.

| Issue | Mitigation |
| --- | --- |
| Loading too many rows into memory | Iterate `ResultSet` row by row, configure fetch/cursor, and process downstream with bounds |
| Pages shifting during reading | Establish isolation level/snapshot or a fixed time boundary |
| `OFFSET` on large tables | Consider keyset pagination with a stable key |
| Modified or deleted records | Use reliable change markers or CDC if changes must be reflected |
| Duplicate data on retry | Persist checkpoints and write to an idempotent sink keyed by business key |
| Slow queries / resource locks | Select only needed columns, use indexes, batch size, timeouts, and monitor source load |
| SQL injection | Use `PreparedStatement` parameters; never concatenate untrusted input into SQL |

**A checkpoint should not be updated before its corresponding data has been successfully written.** If the checkpoint is saved first and the process fails, remaining rows may be skipped. If results are written first and checkpointing fails, the next run may re-read them; therefore, the sink must be idempotent or use an appropriate transaction mechanism.

### 5.3. Snapshots, isolation, and long-running queries

Querying at two different times can observe two different datasets because concurrent transactions update the table. When a consistent report is required, choose an appropriate transaction isolation level or source snapshot capability while balancing lock overhead and transaction duration.

Consistency within a single `ResultSet` and consistency across **multiple paginated queries** are not necessarily the same. Verify the behavior of the specific database management system, especially when reading millions of rows over an extended period.

## 6. Reading from Continuous Event Sources

Event sources deliver records as events occur: successful payments, user actions, data changes, or device signals. Practical examples include Kafka, RabbitMQ, CDC logs, and streaming platforms; each platform has its own rules for acknowledgments, retention, retries, and ordering.

An event record typically requires more metadata than just the payload:

~~~json
{
  "schemaVersion": 1,
  "eventId": "p-101",
  "customerId": "c-7",
  "amount": "12.50",
  "currency": "USD",
  "eventTime": "2026-11-29T01:00:00Z"
}
~~~

Beyond the JSON above, the ingestion system should track **topic/stream**, **partition**, **offset/sequence number**, **ingest timestamp**, **event key**, **schema ID** (if present), and tracing metadata. The source-emitted `eventTime` may differ significantly from `ingestTime` during network congestion or replays.

### 6.1. Differences between reading events and reading collections

Event reading typically has no natural end point, so calling `collect(toList())` across the stream can grow memory without bound. Instead, a consumer must process **event by event or in bounded batches**, deliver data to the sink, and acknowledge completion only according to delivery semantics.

Concerns that must be addressed include:

- **Backpressure**: when downstream is slower than upstream, limit fetch rates, in-flight record counts, or pause consumption.
- **Delivery semantics**: at-most-once may lose records; at-least-once permits duplicates; exactly-once requires understanding the guarantee boundaries of both framework and sink.
- **Ordering**: order may be preserved within a partition or a given key, not automatically globally.
- **Checkpoint/offset**: store the processed position to resume after restarts; coordinate with output writes.
- **Event time**: time windows, watermarks, and data lateness must follow an explicit contract.
- **State**: windowed joins and aggregations may require state with expiration and recovery rules.
- **Schema version**: v1 and v2 events may be interleaved; an adapter must be chosen per record.

### 6.2. Illustrating backpressure with Java Flow

`java.util.concurrent.Flow` in Java provides the `Publisher`, `Subscriber`, and `Subscription` interfaces. This is an example of a **demand-driven pull model**, not production consumer code for Kafka or RabbitMQ.

~~~java
import java.util.concurrent.Flow;
import java.util.function.Consumer;

public class FlowReadingExample {
    static class OneByOneSubscriber<T> implements Flow.Subscriber<T> {
        private final Consumer<T> process;
        private Flow.Subscription subscription;

        OneByOneSubscriber(Consumer<T> process) {
            this.process = process;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            try {
                process.accept(item); // Illustrates synchronous processing
                subscription.request(1);
            } catch (RuntimeException ex) {
                subscription.cancel();
                System.err.println("Processing failed: " + ex.getMessage());
            }
        }

        @Override
        public void onError(Throwable throwable) {
            System.err.println("Upstream failed: " + throwable.getMessage());
        }

        @Override
        public void onComplete() {
            System.out.println("Publisher completed");
        }
    }
}
~~~

`request(1)` asks for one more item after finishing the previous one; a `Publisher` adhering to the Flow contract will not emit more items than requested. However, this example does not implement durable checkpointing, broker acknowledgments, retries, or asynchronous processing; those must be designed for the actual technology and system contract.

If `process.accept(item)` merely hands work off to another thread and returns, calling `request(1)` immediately **no longer bounds the number of truly incomplete tasks**. Under asynchronous processing, bound the number of in-flight tasks and request more items only as tasks complete according to policy.

### 6.3. From offset to output result

Example of a consumer reading events in **at-least-once** mode:

1. Receive a record at partition P, offset N.
2. Identify the schema version, validate, and normalize the payload.
3. Check `eventId` to prevent duplicate processing within the business scope.
4. Transform, join, or aggregate; safely write results to the sink.
5. Only after the write succeeds, mark the corresponding offset/checkpoint complete according to the chosen mechanism.

If the process stops between steps 4 and 5, the record may be replayed. The sink uses **upserts by a stable key**, appropriate transactions, or deduplication so data is not duplicated.

When multiple partitions run in parallel, maintain the mapping between checkpoints and completed records **per partition**. Do not advance a higher offset if an earlier record is still incomplete unless the system has a safe gap-tracking mechanism.

### 6.4. Event time, processing time, and windows

Suppose an aggregation window is **5 minutes by event time**. A transaction with `eventTime = 09:02` arriving at `09:08` belongs to the `[09:00, 09:05)` window even though processing time has already passed 09:08. The framework needs **watermark** rules and must allow or drop late records according to policy; silently dropping them can cause missing amounts in reports.

Changes to timestamp formats, second/millisecond units, or time zones in the source schema can shift records into the wrong window. Therefore, timestamp normalization must occur **before** windowing and be tested with late, out-of-order, and replay scenarios.

## 7. Comparison Table for Source Selection and Reading Strategies

| Criterion | Collection | File | Query | Event |
| --- | --- | --- | --- | --- |
| Typical data | Already in RAM, usually bounded | Bounded batch, possibly sharded into files | Snapshot or incremental | Continuous, usually unbounded |
| Java API | Collections, Stream API | NIO `Files`, reader, parser | JDBC/driver | Broker client, `Flow`, or framework |
| Progress marker | Number of traversed elements | File/line/byte, manifest | Pagination key, watermark, snapshot | Topic/partition/offset, checkpoint |
| Resource risk | RAM capacity | Large files, I/O, incomplete files | Connections, fetch/cursor, DB load | Lag, buffers, state, backpressure |
| Data risk | Mutable collection, ordering | Encoding, bad lines, duplicate files | Unstable pages, concurrent mutations | Duplicates, out-of-order, late arrivals |
| Retry | Re-traverse snapshot | Re-read file/lines per policy | Re-run page/range | Re-read from offset/checkpoint |
| Best fit | Tests, small tables, intermediate steps | Import, export, backfill | Conditional batch, snapshot | Near-real-time, CDC, event-driven |

These reading approaches can be combined within a single system. For example: a batch job loads historical data from files, queries a database for reference data, and then consumes new events from a broker to update results in real time.

## 8. Designing a Shared Ingestion Boundary

To switch sources with minimal impact on business logic, components can be structured as follows:

~~~mermaid
flowchart TD
    A["Source: Collection / File / Query / Event"] --> B["Source reader"]
    B --> C["Envelope: source position + payload + schemaVersion"]
    C --> D["Parse and validate"]
    D -->|Valid| E["Canonical Payment"]
    D -->|Invalid| F["Quarantine / DLQ + metrics"]
    E --> G["Dedup / idempotency"]
    G --> H["Filter / transform / join / aggregate"]
    H --> I["Sink / output"]
    I --> J["Checkpoint or commit progress"]
~~~

An **Envelope** carries two distinct kinds of data:

- **Business payload**: `eventId`, `customerId`, `amount`, `currency`, `eventTime`.
- **Source metadata**: `sourceType`, `sourceId`, `fileName + lineNumber`, `queryCursor` or `topic + partition + offset`, schema version, and ingest time.

Not all metadata needs to be carried into the final business table, but enough should be retained to trace origins, prevent duplicate reads, and reproduce errors.

### 8.1. Normalization and validation before join/aggregation

A typical operational order is:

1. **Read** bytes/rows/events with metadata.
2. **Parse** according to format and schema version.
3. **Validate** required fields, types, value ranges, and cross-field constraints.
4. **Normalize** field names, currency units, timestamps, join keys, and the canonical `Payment` model.
5. **Dedup** by `eventId` or an appropriate business key, accounting for time scope and source.
6. **Filter, map, join, group, aggregate** per the problem requirements.
7. **Write output + update progress** with an explicit recovery mechanism.

Steps may be arranged and optimized differently depending on the platform, but the output contract must remain correct across retries and replays. Do not equate `sourceId + position` completely with `eventId`: a business event may be replayed at a different offset or appear across two different sources.

### 8.2. When to collect into a Collection vs. process immediately?

- **Read into a Collection** when data size is known and bounded, and random access or reuse is needed.
- **Read line by line / row by row** when the dataset is large, logic can process incrementally, and holding all data is unnecessary.
- **Read in small batches** when the sink supports batch inserts, I/O optimization, or transaction control.
- **Use a streaming framework** when durable state, event-time windows, distributed checkpoints, multiple partitions, and complex recovery are needed.

Streaming reads only save memory when **downstream steps are also memory-bounded**. For instance, grouping millions of distinct keys via `groupingBy` across all data still requires storing the corresponding state, even if input is read sequentially.

## 9. Read Errors, Resilience, and Load Control

Not every error should be retried. Distinguish **transient errors** that can recover automatically from **data/contract errors** that require intervention or quarantine.

| Situation | Example | Reference handling |
| --- | --- | --- |
| Transient error | JDBC timeout, broker disconnect | Retry with backoff, max attempts, and metrics |
| Invalid data | JSON missing field, invalid amount | Quarantine/DLQ, record reason and origin |
| Unsupported schema | Consumer encounters a future version | Stop or quarantine per policy; alert |
| Incomplete source | File still being written, missing file in manifest | Wait for file commit or reject batch |
| Source too fast | Queue lag grows, slow sink | Reduce requested items, bound concurrency |
| Temporary sink error | Target database rejects writes | Bounded retry, keep progress uncommitted |
| Duplicate records | Broker replay; batch rerun | Dedup or idempotent upsert |
| Late data | Event belongs to closed window | Lateness policy, update results, or quarantine |

**Quarantine** should store enough lineage to reprocess after fixing errors without logging full sensitive payloads. When errors persist, the system needs a stop threshold to avoid producing an incorrect report disguised as a "success."

**Backpressure** is the ability to force the production/reading rate of input to match actual consumption capacity. For files, this can be line-by-line synchronous looping; for JDBC, fetch size and in-flight work limits; for brokers, pause/resume mechanisms, poll batch size, and concurrency limits. Do not simply add more threads to cure every lag issue, as doing so can overload the target database even further.

## 10. Verifying the Correctness of the Reading Step

Key counters should be recorded by **source**, **schemaVersion**, **partition/file**, and **time interval** where appropriate:

- `records_read`: number of input records received.
- `records_parsed`, `records_invalid`: counts of validly parsed and rejected records.
- `records_deduplicated`: count of records identified as duplicates by business key.
- `records_processed`, `records_written`: counts of records passing transformation and written to sink.
- `source_lag`, `read_duration`, `retry_count`: latency and stability indicators.
- `join_match_rate`, `aggregate_total`: semantic anomaly signals when schemas or keys shift.

Do not assume `records_read = records_written`: a pipeline may filter, group, join, or deduplicate records. Instead, define **stage-appropriate reconciliation equations**, such as:

\[
\text{received} = \text{parsed} + \text{invalid}
\]

provided every record is classified into exactly one category at parse time, and then verify counts after deduplication and filtering according to policy.

### 10.1. Test matrix by source

| Case | What to verify |
| --- | --- |
| Empty collection | Returns valid empty result, no division by zero or null errors |
| Collection with duplicates | Explicit duplicate policy: keep or dedup by `eventId` |
| Well-formed file | First and last lines read completely; aggregate totals match |
| File with BOM, wrong encoding, bad delimiter | Clear format error reported per contract |
| Truncated / partially written file | Batch is not marked complete |
| One-million-line file | Stable memory thanks to streaming read and bounded sink |
| Query returning 0 rows / multiple pages | No gaps or duplicates caused by pagination keys |
| Rows modified during query | Results match the declared snapshot/isolation level |
| Mid-stream JDBC timeout | Resources closed; retry/checkpoint leaves no gaps |
| Broker replays same `eventId` | Sink does not double results |
| Broker delivers out-of-order | Ordering/windows handled per policy |
| Event arriving past watermark | Not silently placed into the wrong window |
| Interleaved schema v1/v2 | Adapter converts properly before join and aggregate |
| Slow sink | In-flight records bounded; lag measured |
| Restart after sink write but before checkpoint | Results remain idempotent and progress recovers |

When handling money, add reconciliation checks per **currency** and golden test datasets with known expected outputs. For example, the three USD payments in Section 4.2 must total **24.75 USD**, and customer `c-1`'s two records must total **19.75 USD**.

## 11. Practice Scenario: Merging Historical Data and Live Transactions

An e-commerce application wants to build a customer revenue table:

- **TSV files** contain 3 months of historical transactions, partitioned by day.
- **Database** holds the customer directory and current status.
- **Event topic** continuously emits new transactions with possible replays.
- **Collection** holds the set of accepted currency codes for the processing session.

Design a pipeline that handles historical backfill followed by continuous updates.

**Reference implementation approach:**

1. Use a manifest to identify completed historical files, recording `fileId` and checksums; do not rely on directory listing order.
2. Use a file reader and adapter to convert all transactions into `Payment`; route parse errors to quarantine.
3. Query customer reference data using a snapshot or defined effective-time rules; clarify whether to join against historical attributes or current status.
4. Normalize `customerId` on both sides and track the join match rate.
5. Aggregate historical totals by customer **and currency**, with non-duplicating rerun support.
6. Establish a **cutover point from history to stream** using recorded timestamps/offsets/keys consistent with the source contract. If the two sources overlap, deduplicate by `eventId`; if a gap exists, backfill completely.
7. Consume new events, handling out-of-order and late arrivals per windowing rules; commit progress only after successful sink writes.
8. Reconcile unique event counts, error counts, join rates, and daily totals before accepting results.

Note: a collection of historical files plus a live stream **does not automatically form a consistent snapshot**. To avoid missing or double-counting records at the handoff, use a reliable boundary mechanism between snapshot and event log, such as a CDC snapshot aligned with a log position or reconcilable business keys.

### Extended exercises

1. Replace the TSV example with JSON Lines; include `schemaVersion` in each record and decode v1/v2 into the same `Payment`.
2. Write tests for a line missing `event_time`, a negative amount, and an invalid timestamp; decide between fail-fast or quarantine policy.
3. Choose a JDBC pagination strategy when multiple rows share the same `event_time`. Explain why storing only `last_time` can miss data.
4. Simulate an event replayed twice and an event arriving 7 minutes late; explain the impact on a 5-minute windowed aggregation.
5. Add reconciliation metrics across read, validate, dedup, join, and write steps. Define when the batch must fail or raise an alert.

## 12. Production Readiness Checklist for Readers

- Bounded/unbounded source type, read scope, and data boundaries are defined.
- Schema, encoding, business keys, units, time zone, and null rules are published.
- Memory-bounded traversal, resource closing, and source load limits are chosen.
- Schema versioning, malformed data, and transient source errors are handled.
- Snapshot consistency or offset/checkpoint positioning is defined.
- Mechanisms prevent gaps and duplicates across retries, restarts, backfills, and batch-to-stream transitions.
- Impacts on joins, aggregations, state, windows, and watermarks are verified.
- Metrics, input/output reconciliation, failure tests, and replay procedures are in place.

**Conclusion:** Collections, files, queries, and event sources differ in access patterns, data lifetimes, resource constraints, and recovery mechanisms. A reliable DATA_PROCESSING pipeline aligns the data contract at the ingestion boundary, controls read rates and resources, and ensures reconciliation and replayability before executing transformations with Java Collections, the Stream API, or distributed streaming systems.
