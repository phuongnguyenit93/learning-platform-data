# Chunked Reading of Large Files in Spring Batch: Streaming, Checkpoints, and Safe Scaling

## 1. Problem Statement and Learning Objectives

In the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we want to process large data files **without loading the entire contents into RAM**, while preserving **retry/restart** capability, record-level error handling, and throughput scaling within real resource limits. This forms the foundation before moving from a single sequential reader to multiple workers processing independent files/shards.

Suppose the system receives an 80 GB settlement CSV file with tens of millions of records. Requirements:

- Read each logical record sequentially without storing the whole file in a `List`.
- Process in bounded chunks, write results transactionally, and commit periodically.
- On mid-file failure, restart **the same `JobInstance`** from a valid checkpoint rather than reprocessing blindly from the start.
- Never drop, duplicate, or reorder business records due to splitting files across bad byte/line boundaries.
- Observe throughput, memory, file I/O, parse errors, retries, rollbacks, and resume time.
- When a single reader is not fast enough, split the workload into file shards backed by a fixed manifest and use partitioning—never rush into splitting a compressed file at arbitrary byte offsets.

After this lesson, you should be able to explain and apply `FlatFileItemReader`, `ItemStream`, `chunk(size, transactionManager)`, `@StepScope`, `ExecutionContext`, `MultiResourceItemReader`, and file sharding across worker `StepExecution`s.

> **Reference version:** Java 17+, Spring Batch **5.2.x**, Spring Framework 6, and PostgreSQL. Examples are reference configurations and tests—not a standalone runnable project, as they require an application context, imports, database infrastructure, schema, and test data. For Spring Batch 6 or other object storage SDKs, verify the exact API and lifecycle of your target version.

## 2. "Chunked Reading" Has Three Distinct Meanings to Separate

| Term | Scope | Example | Guarantees restart? |
| --- | --- | --- | --- |
| **Streaming read** | How the source is read | Reader returns **one item** from `InputStream`/file per `read()` call | Only with a compliant reader/`ItemStream` and suitable input |
| **Spring Batch chunk processing** | Commit unit | Accumulates up to ~500 items for processor/writer, then commits | Yes, when checkpoints and transactions align |
| **File sharding / partitioning** | Parallelism unit | 80 GB prepared as 32 independent files | Requires manifest, stable partition names, and per-worker checkpoints |

Diagram:

```mermaid
flowchart LR
    F[("Large CSV file")] --> R["FlatFileItemReader<br/>read() one item at a time"]
    R --> P["ItemProcessor<br/>process each item"]
    P --> C["Bounded chunk buffer<br/>e.g. 500 input items"]
    C --> W["ItemWriter<br/>write entire chunk"]
    W --> D[("Business DB")]
    D --> T["Commit transaction<br/>save checkpoint"]
```

**Common misconception:** `chunk(500)` **does not** tell the OS to read 500 lines in one I/O call, **does not** spawn 500 threads, and **does not** mean the file is cut into fixed 500-byte/record blocks. It configures the **commit interval** and how the framework groups input items in a chunk-oriented step.

In a sequential chunk step, `read()` and `process()` execute within the chunk lifecycle; `ItemReader.read()` typically returns one item, or `null` at EOF. The writer receives `Chunk<? extends T>` after the processor completes/removes any filtered items.

### Logical Trace with Chunk Size 3

```text
Input: A B C D E F G

Chunk 1:
  read A -> process A
  read B -> process B
  read C -> process C
  writer.write([A', B', C'])
  COMMIT + update StepExecutionContext

Chunk 2:
  read D -> process D
  read E -> process E
  read F -> process F
  writer.write([D', E', F'])
  COMMIT + update StepExecutionContext

Chunk 3:
  read G -> process G
  read() -> null (EOF)
  writer.write([G'])
  COMMIT / step completion
```

This is the happy-path model without filtering, skipping, or retrying. If the processor returns `null`, the item is **filtered**, so chunk output may hold fewer items than input. If a transaction rolls back, the same items may be re-read/reprocessed per reader semantics and fault-tolerance policy.

## 3. Why `Files.readAllLines` Easily Exhausts Memory

Never write:

```java
// Anti-pattern: the entire file is held in memory.
List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);

for (String line : lines) {
    process(line);
}
```

For files tens of GB in size, `String` objects, `List` overhead, parser structures, and GC overhead can far exceed the raw on-disk file size. Even before running the processor, the JVM risks `OutOfMemoryError`.

A basic Java streaming example:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {

    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
```

The second approach bounds RAM usage at any instant, **yet still lacks** core Spring Batch capabilities: `JobExecution` tracking, per-commit checkpoints, skip/retry policies, listeners, metrics, transaction coordination, and restartability via `JobRepository`.

Therefore, in Spring Batch applications, prefer **`FlatFileItemReader`** or an `ItemStream`-compliant reader rather than hand-rolling loops outside a step.

### Memory Is Not Strictly O(1)

An approximate working-set estimate for a sequential chunk-oriented step:

```text
RAM working set ≈
    reader internal buffers
  + chunk input items
  + chunk processed items
  + writer/JDBC batch buffers
  + framework + application objects
```

If a parsed item averages `s` bytes and the chunk size is `B`, chunk memory scales roughly as `O(B × s)` (plus copies/overhead). It is **independent of total file line count**, yet can spike if `B` is huge or a single record is enormous.

Determine record length limits, payload sizes, nested structures, and writer memory through profiling. Streaming an 80 GB file **is not automatically safe** if one line carries a 500 MB string.

## 4. Sample CSV File and Data Contract

For example, each shard or single file starts with a header:

```csv
payment_id,amount,currency
1001,125.50,VND
1002,42.00,VND
1003,300.25,VND
```

Contract:

- `payment_id` is a business key **unique within a run**. If the domain intentionally permits duplicate IDs, change the idempotency key to `(runKey, sourceFileId, recordId)` or an appropriate business key.
- `amount` is a decimal parsed as `BigDecimal`; never use `double` for money.
- `currency` is validated against a business catalog, not merely checked for three characters.
- Encoding is UTF-8, delimiter is comma, and newlines are handled properly by the parser.
- Header, column order, and schema version are **locked in the input manifest**.
- The file remains **immutable** across all runs/restarts of the same `JobInstance`.

### File Formats Can Be More Complex Than Simple CSV

Explicitly specify:

| Characteristic | Risk if ignored |
| --- | --- |
| UTF-8 BOM | First header column absorbs BOM character, breaking column name matching |
| CRLF/LF | Line counts and parsing diverge from raw byte offsets |
| Quoted comma | `"A,B"` is one column, not two |
| Quoted newline | One **logical record** spans multiple physical lines |
| Escaped quotes | Tokenizer must handle `""` inside quoted fields |
| Empty/null representation | Empty string differs from null/0 in many domains |
| Invalid encoding | Decoder may throw or silently substitute replacement chars per policy |
| Truncated file | Restart may hit EOF earlier than expected |
| Duplicate header | Reader may parse a mid-file header as data |
| Schema version | Newer parser version may read differently from older version |
| Compression | `.gz` usually cannot random-seek efficiently |

**Never split a CSV file into shards at arbitrary byte offsets**: an offset can land inside a multi-byte UTF-8 character or inside a quoted field containing a newline.

## 5. Configuring `FlatFileItemReader` for Streaming

A typical reader in Spring Batch 5.2:

```java
public record PaymentCsvRow(
        long paymentId,
        BigDecimal amount,
        String currency) {}
```

```java
@Bean("paymentCsvReader")
@StepScope
FlatFileItemReader<PaymentCsvRow> paymentCsvReader(
        ResourceLoader resourceLoader,
        @Value("#{jobParameters['inputUri']}") String inputUri) {

    Resource resource = resourceLoader.getResource(inputUri);

    return new FlatFileItemReaderBuilder<PaymentCsvRow>()
            .name("paymentCsvReader")
            .resource(resource)
            .encoding(StandardCharsets.UTF_8.name())
            .strict(true)
            .linesToSkip(1)
            .delimited()
            .delimiter(",")
            .names("payment_id", "amount", "currency")
            .fieldSetMapper(fields -> new PaymentCsvRow(
                    fields.readLong("payment_id"),
                    fields.readBigDecimal("amount"),
                    fields.readString("currency")))
            .saveState(true)
            .build();
}
```

**Key decisions:**

- `@StepScope` enables parameter binding **when the step executes**. It does **not** automatically make the reader thread-safe across multiple chunk threads inside **the same `StepExecution`**.
- `ResourceLoader.getResource(inputUri)` supports schemes configured in the application (such as `file:`, `classpath:`); it **does not support all object-store URIs** like `s3:` or `gs:` by default.
- `strict(true)` fails when the resource is missing rather than treating it as empty; still check for empty/truncated files when business rules require it.
- `linesToSkip(1)` skips the header; it **does not validate that the header matches the schema**. Use a dedicated header callback/validator in production.
- `.delimited()` configures a tokenizer for delimited formats. Set delimiter, quoting, field-set mapping, and record separator according to the real source format.
- `name("paymentCsvReader")` sets the `ExecutionContext` key namespace; keep it stable across restarts.
- `saveState(true)` enables state persistence. If disabled, the step cannot rely on this reader's state to resume at the exact position.
- `read()` returns one `PaymentCsvRow` at a time and moves on—never building a `List` of the whole file.

### Do Not Accept Arbitrary Paths from Requests

If `inputUri` comes from a client, enforce a **source allowlist and path normalization**. Never allow requests to freely read `file:/etc/...`, absolute paths outside the data repository, or arbitrary object URIs. Select inputs from a **registered manifest** for a work order; enforce credentials/ACLs and checksums at the storage layer.

### On CSVs with Embedded Newlines Inside Quotes

If the CSV format allows records spanning multiple physical lines, use a suitable `RecordSeparatorPolicy` or dedicated parser **tested for restart/checkpointing**. Never assume every `BufferedReader.readLine()` call is one record; `linesToSkip(1)` and line-number errors must also distinguish logical versus physical lines.

When the format is overly complex, prefer normalizing inputs into **standard-format shards** with validation and a manifest before the main processing step.

## 6. Stateless Processor and Transactional Writer

Suppose the job only normalizes currency values and writes to PostgreSQL. The code relies on no shared mutable state across items:

```java
public record NormalizedPayment(
        String runKey,
        long paymentId,
        BigDecimal amount,
        String currency) {}
```

```java
@Bean("paymentProcessor")
@StepScope
ItemProcessor<PaymentCsvRow, NormalizedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return row -> {
        if (row.amount() == null || row.amount().signum() < 0) {
            throw new InvalidPaymentException("Negative/invalid amount");
        }

        String currency = row.currency().trim()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("VND", "USD", "EUR").contains(currency)) {
            throw new InvalidPaymentException("Unsupported currency");
        }

        return new NormalizedPayment(
                runKey, row.paymentId(),
                row.amount().setScale(2, RoundingMode.HALF_EVEN),
                currency);
    };
}
```

`InvalidPaymentException` is an application-defined exception; this snippet does not configure skipping for it, so throwing it fails the job by default. Real systems can route to quarantine if business contracts allow, yet **must never arbitrarily skip mandatory payments**.

### Target Table and Unique Key

```sql
CREATE TABLE normalized_payment (
    run_key    varchar(160) NOT NULL,
    payment_id bigint NOT NULL,
    amount     numeric(20,2) NOT NULL,
    currency   varchar(3) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

`runKey` is the immutable logical key of the work order/`JobInstance`—**never** derived from `JobExecutionId` (which changes on every restart).

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<NormalizedPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_payment
                    (run_key, payment_id, amount, currency)
                VALUES (:runKey, :paymentId, :amount, :currency)
                ON CONFLICT (run_key, payment_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId())
                            .addValue("amount", item.amount())
                            .addValue("currency", item.currency()))
            .assertUpdates(false)
            .build();
}
```

`ON CONFLICT DO NOTHING` ensures replaying a record does not insert a second row; `assertUpdates(false)` allows SQL statements affecting 0 rows when the key already exists. However, this is **first-write-wins**, risking silently masking differing payloads for the same key. In production, compare `payload hash/version` or fail on mismatched replays to avoid keeping stale wrong data.

**Condition:** the PostgreSQL writer should share the same transaction manager as the datasource and checkpoints whenever possible. When the business DB uses a separate transaction from the repository, or with API/file outputs, **never assume a single atomic transaction spans all resources**.

## 7. Defining the Chunk Step and Job

```java
@Bean("importPaymentsStep")
Step importPaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentCsvReader")
        ItemStreamReader<PaymentCsvRow> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<PaymentCsvRow, NormalizedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<NormalizedPayment> writer) {

    return new StepBuilder("importPayments", jobRepository)
            .<PaymentCsvRow, NormalizedPayment>
                    chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("importPaymentsJob")
Job importPaymentsJob(
        JobRepository jobRepository,
        @Qualifier("importPaymentsStep") Step importStep) {

    return new JobBuilder("importPaymentsJob", jobRepository)
            .start(importStep)
            .build();
}
```

A large file can be processed **inside a single `StepExecution`** without partitioning. That should be your first baseline because checkpointing and data flow are simpler.

### Why Start with Chunk Size 500?

`500` is purely a starting experimental value. Benchmark against record size, DB transaction duration, API quotas, and retry cost. If one row carries a 1 MB payload, 500 items consume substantial RAM; if each row is a few dozen bytes, chunk 500 may still underutilize JDBC batching.

| Chunk size | Strengths | Trade-offs |
| --- | --- | --- |
| Very small, e.g. 10 | Few items rolled back; frequent commits | High DB transaction/`JobRepository` overhead |
| Medium, e.g. 100–1,000 | Common benchmarking starting point | Depends on real workload |
| Very large, e.g. 50,000 | Fewer commits if sink has capacity | Higher RAM/lock duration, bigger rollbacks, higher retry latency |

**Never** derive chunk size from total file size (80 GB). Choose it based on **item footprint, per-item latency, transaction cost, and source/sink limits**, not total bytes.

## 8. Checkpoint Lifecycle of `ItemStream`

An `ItemStreamReader` lifecycle:

```text
open(ExecutionContext)
  -> read()
  -> read()
  -> ...
  -> update(ExecutionContext) at checkpoint boundary
  -> commit / persist state per transaction lifecycle
  -> ...
close()
```

`FlatFileItemReader` tracks read position/item count in the `StepExecution`'s `ExecutionContext`. When a `JobInstance` ends `FAILED` and is validly restarted, the framework creates a **new `JobExecution`** and restores reader state from the previous run.

### Example: Failure After Committing Multiple Chunks

File holds record IDs 1–10 with `chunk(3)`. First run:

| Stage | Items returned by reader | Committed business output | Durable checkpoint |
| --- | --- | --- | --- |
| Start | None yet | Empty | Start of file |
| Chunk 1 commit | 1, 2, 3 | 1–3 | After 3 |
| Chunk 2 commit | 4, 5, 6 | 1–6 | After 6 |
| Chunk 3 fails before commit | 7, 8, 9 | Still 1–6 | Still after 6 |
| Restart | Reader restores state | Preserves 1–6 | Continues uncommitted work |
| Complete | 7–10 | Full 1–10 | End of file |

This table assumes the DB writer and checkpoints coordinate properly within transactions. If a worker commits external side effects while metadata fails to commit in the same transaction, **the same records may be reprocessed**. Hence an idempotent writer remains essential.

### The File Must Remain Unchanged Across Restarts

If the file is modified after a failure:

- Inserting a line before the checkpoint: the saved index points to the wrong item.
- Deleting a line: a record can be silently skipped.
- Changing encoding/newlines or parser version: item indices may no longer align.
- Pointing the URI to a different file with the same name: the old checkpoint becomes invalid.

**Never treat a file's timestamp as proof that its bytes did not change**. Use a manifest recording size, reliable checksum, storage version ID/immutable object key, and schema/parser version.

### Restarts May Need to Scan Past the Beginning of the File

`FlatFileItemReader` tracks logical item count; when reopening a sequential file, restoring position can require **reading/skipping through records prior to the checkpoint** rather than seeking instantly to a byte offset. For huge files, **resume time** can be significant even when few items remain.

Measure `time_to_first_resumed_item`. If restarting at 90% of an 80 GB file is too slow, consider upstream sharding, carefully designed byte-offset checkpointing, or an indexed/block-seekable format—never edit `ExecutionContext` internals via raw SQL to jump ahead.

## 9. `JobInstance` Identity and Immutable File Manifests

A job processing one logical file should use stable identifying parameters, such as:

```java
JobParameters params = new JobParametersBuilder()
        .addString("runKey", "payments-2026-11-25-v1", true)
        .addString("manifestId", "manifest-20261125-v1", true)
        .addString("inputUri",
                "file:/data/immutable/payments-20261125-v1.csv", true)
        .addString("traceId", "scheduler-request-123", false)
        .toJobParameters();
```

`inputUri` here is fixed as a managed resource; in production, you can pass only the **validated manifest ID** as an identifying key and resolve the URI from a registry. Never add `System.currentTimeMillis()` or random UUIDs as identifying parameters when you intend restarts.

### What Should a Manifest Contain?

| Field | Purpose |
| --- | --- |
| `manifestId` / `runKey` | Identity of the locked work order |
| `resourceUri` | Where the file is actually stored |
| `storageVersionId` | Guards against object replacement |
| `sizeBytes` | Detects truncation and aids capacity planning |
| `checksumAlgorithm` / `checksum` | Verifies content integrity |
| `encoding` | Ensures accurate decoding |
| `formatVersion` / `headerSchema` | Prevents silent parser semantic drift |
| `expectedRecordCount` | Validates post-job coverage |
| `createdAt` | Audit/provenance, not a per-attempt ID |
| `shardNo` and `totalShards` if split | Builds a stable partition plan |

You do not need to recompute a full-file checksum **inside every `read()`**; that would turn reading into a bottleneck. Compute/verify during staging, preflight, or per immutable storage trust policies; if full-byte verification is mandatory, budget for the extra I/O pass.

## 10. Handling Read Errors: Parse, Skip, and Retry Differ

Large files often contain a few bad lines, yet recovery policy depends on business requirements.

### Error Categories

| Error | Example | Appropriate response |
| --- | --- | --- |
| **Malformed record** | Missing column, bad quotes/number | Fail or bounded skip/quarantine |
| **Domain-invalid item** | Negative amount, unsupported currency | Validate, quarantine/skip when permitted |
| **Transient storage I/O** | Brief network share drop | Bounded retry if reader state is safe; may need step restart |
| **File truncated/replaced** | Early EOF or checksum mismatch | **Fail**; never treat as completed input |
| **DB deadlock** | Writer commit failure | Bounded transaction/chunk retry |
| **OutOfMemoryError** | Oversized line/chunk | Redesign memory/backpressure; never skip JVM errors |
| **Poison record** | Record fails deterministically on every retry | Infinite retry is wrong; quarantine or fail with audit |
| **Parser version incompatible** | CSV quoting/encoding logic changed | Versioned migration/reprocess; never force old checkpoint |

### Skip Only Approved Errors

Example allowing a worker to skip up to 10 malformed lines in one `StepExecution`:

```java
new StepBuilder("importPayments", jobRepository)
        .<PaymentCsvRow, NormalizedPayment>
                chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .skip(FlatFileParseException.class)
        .skipLimit(10)
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
```

**This snippet illustrates policy configuration**, not a drop-in replacement for the step declared above without reconciling bean wiring. Exceptions from tokenizers or field mappers may be wrapped differently; test to confirm the exact exception class to skip.

- `skipLimit` is not retry limit.
- `skip` does not automatically persist a durable quarantine record.
- `FlatFileParseException` may embed raw offending line text; never log it verbatim if it contains personal data.
- For mandatory payment files where missing records are forbidden, **never** skip errors just to make the job `COMPLETED` while bypassing reconciliation.
- `retry` on transient DB errors does not guarantee external non-DB side effects are safe to repeat.

### Error Logging Can Violate Data Policies

```java
// Do not log every raw CSV line verbatim to centralized log files.
log.warn("Invalid line: {}", rawLine);
```

Prefer logging **run key, file ID, line/record index, error category, and a hashed/tokenized identifier**, storing any raw payload in a secured quarantine store if investigation requires it, with strict retention and access controls.

## 11. Backpressure: Streaming Is Not an Unbounded Queue

In a **sequential** chunk step, the reader normally **reads only when the pipeline requests the next item**. If the writer/DB commits slowly, the reader naturally slows down. This inherently bounds how many items sit in memory.

```mermaid
sequenceDiagram
    participant R as FlatFileItemReader
    participant P as ItemProcessor
    participant W as JDBC ItemWriter
    participant DB as Database
    R-->>P: item 1
    P-->>W: accumulated output
    R-->>P: item 2
    P-->>W: accumulated output
    Note over R,W: Chunk reaches finite limit
    W->>DB: batch write
    DB-->>W: commit
    Note over R,W: Only then start next chunk
```

If you add an explicit prefetch queue, specify:

1. Queue capacity measured in **both items and bytes**, not just message count.
2. Who owns items that were dequeued but not yet committed?
3. On a JVM crash, can you replay from file/checkpoint without loss or duplication?
4. Is there still a clean transaction boundary tying reader position to writer commit?
5. When the queue fills, does the producer block, reject, or drop? For financial data, **silent dropping is unacceptable**.

Never attach an `ArrayBlockingQueue` to a reader and save offsets **at enqueue time**, because enqueued does not mean committed at the business sink. That is a common source of checkpoint drift.

## 12. When a Single File Becomes the Bottleneck

Before sharding, measure the **real bottleneck**:

| Symptom | Hypothesis | How to verify |
| --- | --- | --- |
| High `read()` p95 | Slow storage I/O or heavy parsing | Disk/network latency, parse CPU, record size |
| High `process()` p95 | Heavy CPU or external API calls | CPU profile, quotas, thread blocking |
| Slow writer/commit | DB pool, indexes, or locks | JDBC batch latency, transaction duration, lock waits |
| Slow `readCount` rise despite low reader latency | Downstream blocking | Process/write/commit timings |
| Heavy GC, rising heap | Oversized chunks, items, or buffers | Heap histogram, GC logs, live object sizes |
| Restart takes minutes before producing output | Reader scanning past start of file | Time-to-first-item after restart |
| One CPU core saturated while others sit idle | Sequential pipeline | CPU samples, wall-clock stage fractions |
| Most shards idle while one shard drags | Data skew / uneven record sizes | Per-shard record count, bytes, and latency |

### Throughput Metrics

```text
input_record_rate      = delta(successful_read_items) / delta_seconds
processed_attempt_rate = delta(process_calls) / delta_seconds
business_commit_rate   = delta(committed_business_keys) / delta_seconds
file_byte_rate         = delta(bytes_read) / delta_seconds

Units must be stated explicitly: records/s, attempts/s, bytes/s.
```

Never take cumulative `StepExecution.readCount` and divide by an arbitrary 10-second window. Use deltas over **the exact same measurement window**. `readCount` also differs from physical line counts when files have headers, multiline CSVs, skips, or retries.

## 13. Multi-Threaded Steps Are Not Safe for Sharing One File Reader

With a `TaskExecutor` on a chunk step, multiple chunks can execute concurrently while **reader state is shared inside one `StepExecution`** unless readers are isolated. `FlatFileItemReader` holds mutable cursors and `ExecutionContext` state, and is not thread-safe by default.

**Common pitfall:** `@StepScope` scopes beans per **`StepExecution`**, not "one reader per thread."

You can synchronize `read()` calls via wrappers like `SynchronizedItemStreamReader` in some cases, yet that **does not guarantee safe restarts** when multiple chunks finish and commit **out of read order**. Linear offset state can advance past items whose transactions have not committed.

Thus, to scale large files, it is generally safer to:

1. Keep a single sequential step for one file if throughput already meets SLAs.
2. Pre-split the source **into multiple independent files** during staging with a manifest.
3. Use local/remote partitioning: **each worker `StepExecution` owns its own reader** on one file.
4. Guard outputs with business idempotency and test restarting after a `FAILED` partition.

Do not confuse a manager running 4 partition threads with a worker running 4 chunk threads: those are two distinct concurrency layers that must be audited separately.

## 14. Splitting Files into Shards: Boundaries Must Follow Logical Records

An 80 GB file cannot simply be sliced at eight even 10 GB offsets to yield eight valid CSVs. Cutting mid-quoted field, mid-UTF-8 character, or right after an escape character corrupts parsing in adjacent shards.

### Two Options

**Option A — Controlled Upstream Splitting:**

```mermaid
flowchart LR
    F[("Original CSV 80 GB")] --> V["Preflight + streaming CSV parser"]
    V --> S["Split by logical records<br/>header + standard format"]
    S --> F1[("shard-000.csv")]
    S --> F2[("shard-001.csv")]
    S --> F3[("shard-002.csv")]
    F1 --> M[("Immutable manifest")]
    F2 --> M
    F3 --> M
    M --> P["Spring Batch PartitionStep"]
```

The staging step must:

- Parse by logical records—never slice raw bytes blindly.
- Preserve the pinned header, charset, and parser version.
- Guarantee **every input record appears exactly once** across the shards.
- Write shards to temp names, flush/sync per storage requirements, verify checksums, and **atomically publish the manifest** upon completion.
- If staging crashes, never publish a manifest pointing to incomplete shards; retry staging cleanly by run key.
- Freeze the shard list, ordering, and checksums for the same `JobInstance`.

**Option B — Dedicated Byte-Range Reader:**

Useful for massive files on storage supporting seek/range reads, provided you handle logical record boundaries, UTF-8 decoder state, multiline CSVs, `endOffset` semantics, and checkpointing by **committed byte offset**. This is a **dedicated reader engineering problem**, not simply passing `startByte/endByte` to `FlatFileItemReader`.

For monolithic gzip files, offsets in compressed bytes do not map cleanly to uncompressed record boundaries; **never** use arbitrary HTTP byte ranges to split a gzip stream. Prefer generating multiple `.gz` shards upstream or using a splittable indexed format.

## 15. Manifests and Naming for Multiple Files

A frozen manifest might look like:

```json
{
  "manifestId": "manifest-20261125-v1",
  "runKey": "payments-2026-11-25-v1",
  "formatVersion": "payment-csv-v2",
  "encoding": "UTF-8",
  "totalShards": 3,
  "expectedRecords": 60000000,
  "shards": [
    {"shardNo":0,"uri":"file:/data/shards/part-000.csv","records":20000000},
    {"shardNo":1,"uri":"file:/data/shards/part-001.csv","records":20000000},
    {"shardNo":2,"uri":"file:/data/shards/part-002.csv","records":20000000}
  ]
}
```

This JSON is illustrative data only, not a Spring Batch schema. In production, add `sizeBytes`, checksums, storage object versions, header/schema hashes, publication timestamp, and validation state. Look up `manifestId` from a versioned database row/object registry rather than trusting raw client JSON.

### Naming Rules

- `part-000` must continue pointing to **the exact same shard bytes** on job restart.
- Never use `UUID.randomUUID()` or `JobExecutionId` to name partitions.
- Never rely on `HashMap` iteration order or unsorted glob results as a stable order.
- Never reshuffle what shard 0 contains when changing worker counts.
- Once a manifest is published, **never append to or overwrite** its active shards.

Benefit: Spring Batch can rely on **worker `StepExecution` names** and persisted contexts to distinguish `COMPLETED` shards from `FAILED` shards.

## 16. Building a Partition Plan from a Verified Manifest

Use an application table storing shard files; this is **not** a default `JobRepository` table:

```sql
CREATE TABLE payment_file_shard (
    manifest_id  varchar(100) NOT NULL,
    run_key      varchar(160) NOT NULL,
    shard_no     integer NOT NULL,
    resource_uri varchar(600) NOT NULL,
    checksum_sha256 varchar(64) NOT NULL,
    record_count bigint NOT NULL,
    PRIMARY KEY (manifest_id, shard_no),
    UNIQUE (manifest_id, resource_uri)
);
```

A manifest must stay immutable once handed to a job. Unique keys prevent duplicate `shard_no` or URIs within a manifest, yet **do not prove on their own** that shard bytes were not altered or that an input record never appeared twice.

### Preconditions Before Creating a `JobExecution`

- The manifest exists and contains all published shards.
- Each resource URI carries a matching version/checksum.
- No two shards accidentally duplicate the same content.
- Sum of shard `record_count` matches `expectedRecords` when required by contract.
- Every shard's header/schema is valid.
- No business key spans two shards if the pipeline requires uniqueness—or writers/aggregators explicitly handle duplicates per policy.
- If a shard is empty, confirm whether zero-row worker completion is permitted.

## 17. Java `Partitioner`: One `StepExecution` per Shard File

Example using `JdbcTemplate` and a frozen `payment_file_shard` table.

```java
public record ShardInfo(int number, String resourceUri) {}

public final class FileShardPartitioner implements Partitioner {

    private final JdbcTemplate jdbc;
    private final String manifestId;

    public FileShardPartitioner(
            JdbcTemplate jdbc, String manifestId) {
        this.jdbc = jdbc;
        this.manifestId = manifestId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<ShardInfo> shards = jdbc.query("""
                SELECT shard_no, resource_uri
                FROM payment_file_shard
                WHERE manifest_id = ?
                ORDER BY shard_no
                """,
                (rs, rowNum) -> new ShardInfo(
                        rs.getInt("shard_no"),
                        rs.getString("resource_uri")),
                manifestId);

        if (shards.isEmpty()) {
            throw new IllegalStateException(
                    "No immutable shards in manifest=" + manifestId);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (ShardInfo shard : shards) {
            String name = String.format(
                    Locale.ROOT, "shard-%05d", shard.number());

            ExecutionContext context = new ExecutionContext();
            context.putString("resourceUri", shard.resourceUri());

            if (result.put(name, context) != null) {
                throw new IllegalStateException(
                        "Duplicate partition name=" + name);
            }
        }

        return result;
    }
}
```

`partition(int gridSize)` intentionally does not repartition the manifest to match `gridSize`. **Worker `StepExecution` count can exceed concurrent thread count**; never use `gridSize` to alter shard identity during a restart.

### Late-Binding the Manifest on the Manager

```java
@Bean("fileShardPartitioner")
@StepScope
Partitioner fileShardPartitioner(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['manifestId']}") String manifestId) {

    return new FileShardPartitioner(jdbc, manifestId);
}
```

This is a manager-scoped partitioner creating per-file contexts; actual readers live inside **worker `StepExecution`s**. `@StepScope` does not allow calling this bean arbitrarily from threads lacking a `StepContext`; let the framework resolve it within the managed step lifecycle.

## 18. Worker Reader Bound to `StepExecutionContext`

Each shard file follows the original CSV schema:

```java
@Bean("shardCsvReader")
@StepScope
FlatFileItemReader<PaymentCsvRow> shardCsvReader(
        ResourceLoader resourceLoader,
        @Value("#{stepExecutionContext['resourceUri']}")
        String resourceUri) {

    return new FlatFileItemReaderBuilder<PaymentCsvRow>()
            .name("shardCsvReader")
            .resource(resourceLoader.getResource(resourceUri))
            .encoding(StandardCharsets.UTF_8.name())
            .strict(true)
            .linesToSkip(1)
            .delimited()
            .delimiter(",")
            .names("payment_id", "amount", "currency")
            .fieldSetMapper(fields -> new PaymentCsvRow(
                    fields.readLong("payment_id"),
                    fields.readBigDecimal("amount"),
                    fields.readString("currency")))
            .saveState(true)
            .build();
}
```

**Important:** each worker receives its own `StepExecutionContext`, so `@StepScope` creates a dedicated reader per worker step. Sharing the same `name("shardCsvReader")` **does not cause checkpoint collisions** because each worker's context is isolated.

In local partitioning, four workers can read four files on the same filesystem. In remote partitioning, **every worker host must have access to the matching URI**, or use a downloader/cache that checks checksums/versions. `file:/data/shards/...` on the manager **does not exist by default** on other remote hosts.

## 19. Worker Step and Manager `PartitionStep`

```java
@Bean("fileWorker")
Step fileWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("shardCsvReader")
        ItemStreamReader<PaymentCsvRow> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<PaymentCsvRow, NormalizedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<NormalizedPayment> writer) {

    return new StepBuilder("fileWorker", repository)
            .<PaymentCsvRow, NormalizedPayment>
                    chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("filePartitionExecutor")
ThreadPoolTaskExecutor filePartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("file-worker-");
    executor.initialize();
    return executor;
}

@Bean("fileManager")
Step fileManager(
        JobRepository repository,
        @Qualifier("fileWorker") Step worker,
        @Qualifier("fileShardPartitioner") Partitioner partitioner,
        @Qualifier("filePartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("fileManager", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}

@Bean("shardedImportJob")
Job shardedImportJob(
        JobRepository repository,
        @Qualifier("fileManager") Step manager) {

    return new JobBuilder("shardedImportJob", repository)
            .start(manager)
            .build();
}
```

This is **local partitioning** using `TaskExecutorPartitionHandler` wired via Spring Batch's partition DSL—not remote chunking. Infrastructure and worker beans are assumed registered as shown earlier.

### Conditions for True Scaling

- Storage provides enough I/O bandwidth for concurrent readers.
- DB sink has sufficient connection pool and lock capacity.
- File descriptors and heap/direct memory are not saturated.
- Chunks/transactions and worker `StepExecution`s do not overload metadata writes.
- Shard sizes are reasonably balanced—never let one shard hold 80% of the workload.
- Start with 2–4 workers and scale based on measurements rather than assuming `maxPoolSize=32` is better.

**Do not** add a `taskExecutor` to the worker chunk step alongside the partition manager unless reader/`StepExecution` checkpointing has been fully audited. Having one reader per partition already unlocks parallelism across file shards.

## 20. `MultiResourceItemReader`: Sequential Multi-File Reading or Partitioning?

When you have multiple files without needing parallel execution, Spring Batch provides `MultiResourceItemReader` to read a list of `Resource`s sequentially through a delegate reader. Useful when:

- Single-worker throughput already meets SLAs.
- One `StepExecution` must enforce strict file order.
- You want checkpoints tracking both current resource and delegate reader position.

Illustrative configuration:

```java
@Bean("multiFileReader")
@StepScope
MultiResourceItemReader<PaymentCsvRow> multiFileReader(
        @Qualifier("csvDelegateReader")
        FlatFileItemReader<PaymentCsvRow> delegate,
        @Qualifier("orderedInputResources")
        Resource[] resources) {

    MultiResourceItemReader<PaymentCsvRow> reader =
            new MultiResourceItemReader<>();

    reader.setName("multiFileReader");
    reader.setResources(resources);
    reader.setDelegate(delegate);
    reader.setComparator(Comparator.comparing(
            Resource::getDescription));
    reader.setSaveState(true);

    return reader;
}
```

`csvDelegateReader` and `orderedInputResources` are beans/configurations **the application must provide**; the delegate must implement `ResourceAwareItemReaderItemStream` with a valid name, tokenizer, and checkpointing. Do not treat this snippet as self-contained without wiring.

**Critical warning:** comparing by `Resource.getDescription()` only illustrates **deterministic ordering**, not a strong immutability contract. In production, sort by **manifest `shardNo`** or a fixed ordering prefix in the URI and unit-test the comparator. If resource ordering changes between restarts, the persisted resource index can point to the wrong file.

### Comparing Approaches

| Approach | Execution model | Pros | Limitations |
| --- | --- | --- | --- |
| `MultiResourceItemReader` | Multiple files **sequentially** in one step | Simple; single pipeline and checkpoint flow | Cannot scale throughput with multiple workers |
| `MultiResourcePartitioner` or custom `Partitioner` | One or more files per worker `StepExecution` | Parallel; isolated checkpoints; isolates `FAILED` shards | Requires stable partition names/manifest and resource access |
| Custom byte-range splitting on one file | Multiple readers seeking into one file | Avoids storing file copies if storage supports it | Hard to get right with quoted CSV, compression, charsets, restarts |

`MultiResourcePartitioner` is available out of the box when **each resource is one partition**; a custom partitioner as in section 17 is easier to extend for manifests, storage versions, auditing, and immutable restart plans.

## 21. Compressed Files and Object Storage: Different Optimizations

### 21.1. Monolithic Gzip Files

A large `.gz` file must usually be decompressed sequentially; streaming it **saves disk/network space**, yet restarting/seeking mid-file can be costly. Chunk size 500 **does not make gzip splittable**.

Approaches:

- Split into multiple shards **before compressing**, producing independent `part-000.csv.gz` files.
- Use a multi-block format with index/seek support if your infrastructure supports it.
- Plan staging/checksums and measure decompression CPU cost.
- On restart, workers may need to re-decompress from the start of a shard to reach the checkpoint; smaller shards shorten resume time.

### 21.2. Object Storage and HTTP Ranges

On object storage, account for:

- Whether the `Resource` API supports clean streaming and reopening.
- Storage object versions/immutability, not just URIs.
- Network bandwidth, GET request costs, throttling, retries, and timeouts.
- Re-downloading bytes on restart.
- Multipart/range semantics relative to logical CSV record boundaries.
- Worker local caches and checksum verification.
- Never placing access keys in `JobParameters`, logs, or YAML.

Standard Spring `ResourceLoader` **does not natively support every cloud storage scheme**. For `s3:`/`gs:`/`azure:`, use an appropriate `Resource` implementation/SDK adapter and test reopen behavior before relying on `FlatFileItemReader`.

### 21.3. CSV, JSONL, Parquet, and Splittability

Simple line-oriented CSVs or JSON Lines can be split along record boundaries if parser/encoding rules hold; quoted multiline CSVs make this much harder. Parquet/Avro containers have blocks/row groups supporting parallel reads, though they require compatible reader libraries integrated with Spring Batch.

Not every workload belongs on `FlatFileItemReader`; prefer **choosing a suitable data format and reader** rather than forcing a single monolithic compressed CSV onto multiple threads.

## 22. Throughput, Memory, and Resources When Scaling Files

### Calculation Example

Suppose a file holds 12 million records and the job finishes in 40 minutes:

```text
T = 40 × 60 = 2,400 seconds
Business throughput = 12,000,000 / 2,400
                    = 5,000 records/sec
```

If the file is 24 GB (decimal), average end-to-end input-equivalent rate is `24,000 MB / 2,400 s = 10 MB/s`. This is **input-equivalent throughput**, not raw disk I/O: caching, compression, multiple passes, and actual bytes read may differ.

When 4 shard workers run concurrently and finish in 13 minutes, illustrative speedup:

```text
Speedup = 40 / 13 ≈ 3.08x
Parallel efficiency (4 workers) ≈ 3.08 / 4 ≈ 77%
```

These numbers are for practicing calculations only—**not a Spring Batch 5.2 benchmark**.

### What Should You Measure?

| Group | Metrics |
| --- | --- |
| Batch | `readCount`, `writeCount`, `filterCount`, skip counts, commits/rollbacks, elapsed time |
| File | bytes read, records/s, reopen time, decode errors, time-to-first-item after restart |
| JVM | heap used, live records, allocation rate, GC pauses, direct buffers |
| Storage | read latency, throughput, file descriptors, network GET requests/bytes |
| Processor | p50/p95/p99 process time, CPU %, external API wait/quotas |
| Writer | batch insert time, transaction latency, DB pool active/pending, lock waits |
| Partition | per-shard duration, bytes/records, slowest partition, work skew |
| Recovery | checkpoint age, restart duration, replay attempts, duplicate business conflicts |
| Correctness | expected keys, committed unique keys, missing/extra keys, payload mismatches |

**Never** infer from `readCount` that physical lines matched 1:1: headers, multiline records, skips/retries, and filters alter semantics. Never count `ItemWriter.write` calls as newly inserted rows when the writer uses `UPSERT` or experiences transaction rollbacks.

## 23. Controlled Benchmarking Plan

### Baseline — Single File, Single Worker

- Immutable input, e.g. 5 million CSV records.
- Chunk sizes: 100, 500, 1,000.
- Same processor and JDBC writer.
- Measure wall-clock time, peak heap/GC, read/process/write p95, and committed business rows.

### Step 2 — Multiple Sequential Files

- Split input into 8 shards cleanly along record boundaries.
- Use `MultiResourceItemReader` in manifest order.
- Compare file open/close overhead, checkpointing, and resume time when failing inside the final shard.

### Step 3 — Local Partitioning

- Run 2 then 4 workers, one file/shard per worker.
- Size DB connections for transactions + `JobRepository` within overall capacity budgets.
- Measure per-shard skew: equal byte counts do not guarantee equal CPU parsing cost.
- Test restarting after one worker finishes `FAILED`.

### Step 4 — Remote Partitioning Only When Truly Needed

- Move to remote only if one JVM/host/IO subsystem lacks capacity and distributed resources resolve the bottleneck.
- Provide shard URIs accessible to every worker, or download to checksum-verified local staging.
- Add broker/manager/worker lifecycles, in-flight ownership, retries, and metrics.
- Test killing workers mid-shard—not just the happy path.

### Hypothetical Results Table

| Configuration | Workers | Chunk | Duration | Peak heap/worker | Preliminary finding |
| --- | ---: | ---: | ---: | ---: | --- |
| Single file, sequential | 1 | 100 | 52 min | 240 MB | Baseline |
| Single file, sequential | 1 | 500 | 40 min | 280 MB | Reduced commit overhead |
| Single file, sequential | 1 | 5,000 | 43 min | 650 MB | Chunk too large; costly rollbacks |
| 8 shards, sequential read | 1 | 500 | 41 min | 285 MB | Good per-resource restartability |
| 8 shards, partitioning | 4 | 500 | 13 min | 300 MB | Higher throughput |
| 8 shards, partitioning | 8 | 500 | 14 min | 310 MB | DB pool/storage saturated |

These figures are **illustrative only**, never default tuning targets. If higher concurrency triggers transaction failures or corrupts business output, reject that configuration even if it runs faster.

## 24. Testing Reader and Checkpointing on a Small File

A unit test for `FlatFileItemReader` can use `ByteArrayResource` and `ExecutionContext` to verify sequential reads and reopening from a saved checkpoint.

### Reader Factory for Tests

```java
private FlatFileItemReader<PaymentCsvRow> newReader(
        Resource resource, String name) {

    return new FlatFileItemReaderBuilder<PaymentCsvRow>()
            .name(name)
            .resource(resource)
            .encoding(StandardCharsets.UTF_8.name())
            .strict(true)
            .linesToSkip(1)
            .delimited()
            .delimiter(",")
            .names("payment_id", "amount", "currency")
            .fieldSetMapper(fields -> new PaymentCsvRow(
                    fields.readLong("payment_id"),
                    fields.readBigDecimal("amount"),
                    fields.readString("currency")))
            .saveState(true)
            .build();
}
```

### Testing Resume from Persisted State

```java
@Test
void readerResumesAfterSavedCheckpoint() throws Exception {
    Resource csv = new ByteArrayResource("""
            payment_id,amount,currency
            1001,12.50,VND
            1002,20.00,VND
            1003,30.00,VND
            """.getBytes(StandardCharsets.UTF_8));

    ExecutionContext persisted = new ExecutionContext();

    FlatFileItemReader<PaymentCsvRow> first =
            newReader(csv, "checkpointableReader");

    first.open(persisted);
    assertEquals(1001L, first.read().paymentId());

    // Illustrate checkpoint after the first item was processed successfully.
    first.update(persisted);
    first.close();

    FlatFileItemReader<PaymentCsvRow> resumed =
            newReader(csv, "checkpointableReader");

    resumed.open(persisted);
    assertEquals(1002L, resumed.read().paymentId());
    assertEquals(1003L, resumed.read().paymentId());
    assertNull(resumed.read());
    resumed.close();
}
```

This test reuses **the exact same `ExecutionContext` object** to simulate persisted state. It is **not** an integration test of `JobRepository`, rollbacks, or database transactions; Spring Batch governs when context persistence occurs inside a real step.

### Additional Test Cases Needed

| Test | What to prove |
| --- | --- |
| 0-record file with header | Reader returns EOF; business policy decides whether valid |
| Missing file with `strict(true)` | Step fails; never treated as zero-record success |
| Wrong column count or unparseable amount | `FlatFileParseException`/mapping failure follows policy |
| UTF-8 BOM/CRLF | Header/parser handles cleanly |
| Quoted comma / multiline record | One logical record is never split wrongly |
| File modified after checkpoint | Preflight/version/checksum catches it |
| Restart after committed chunk | Reader resumes accurately; zero missing/duplicate output |
| Restart near end of huge file | Measures resume latency / skip cost |
| Transient DB writer failure | Retry does not duplicate business side effects |
| Skipping bad records | Persists quarantine/audit; input total reconciles |
| Create shards then crash before manifest publish | Manifest never references incomplete shards |
| 4 shards, one worker `FAILED` | Restart does not needlessly re-run `COMPLETED` shards |
| Shard name/order mutated between restarts | Blocked by immutable manifest/validation |

## 25. Integration Test: `FAILED` → Restart → `COMPLETED`

To verify real restarts, use `@SpringBatchTest`, a test datasource durable across **two launches**, immutable inputs, and a fault-injecting writer.

### Injecting a One-Time Failure Before Writing the Second Chunk

```java
public final class FailOnceWriter
        implements ItemWriter<NormalizedPayment> {

    private final ItemWriter<NormalizedPayment> delegate;
    private final AtomicBoolean failOnce;

    public FailOnceWriter(
            ItemWriter<NormalizedPayment> delegate,
            AtomicBoolean failOnce) {
        this.delegate = delegate;
        this.failOnce = failOnce;
    }

    @Override
    public void write(Chunk<? extends NormalizedPayment> chunk)
            throws Exception {

        boolean contains1004 = chunk.getItems().stream()
                .anyMatch(item -> item.paymentId() == 1004L);

        if (contains1004 && failOnce.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected failure before chunk commit");
        }

        delegate.write(chunk);
    }
}
```

With `chunk(3)` and input IDs 1001–1007, the first run commits 1001–1003 and `FAILED` on the chunk containing 1004. Restarting the same `JobInstance` processes 1004–1007, while an idempotent writer handles any replay cleanly.

**Never use `chunk(500)` with only seven test items and expect a prior chunk to have committed before the failure**. The test profile must set `chunk(3)` or seed enough rows. `FailOnceWriter` must also be **wired** into the worker step under the test profile—a standalone class won't trigger failures.

### Integration Assertion Skeleton

```java
@Test
void failedCsvStepRestartsSameJobInstance() throws Exception {
    JobParameters params = new JobParametersBuilder()
            .addString("runKey", "payments-test-v1", true)
            .addString("manifestId", "manifest-test-v1", true)
            .addString("inputUri", "file:/test/immutable.csv", true)
            .toJobParameters();

    JobExecution first = jobLauncherTestUtils.launchJob(params);
    assertEquals(BatchStatus.FAILED, first.getStatus());

    JobExecution second = jobLauncherTestUtils.launchJob(params);
    assertEquals(BatchStatus.COMPLETED, second.getStatus());

    assertNotEquals(first.getId(), second.getId());
    assertEquals(
            first.getJobInstance().getInstanceId(),
            second.getJobInstance().getInstanceId());

    Long committed = jdbcTemplate.queryForObject("""
            SELECT COUNT(*) FROM normalized_payment
            WHERE run_key = ?
            """, Long.class, "payments-test-v1");

    assertEquals(7L, committed);
}
```

This is a **skeleton** requiring `@SpringBatchTest`, `@SpringBootTest`, a configured `JobLauncherTestUtils`, an existing immutable CSV fixture, DB tables, a transaction manager, and the injected fail-once writer. These code/test snippets **have not been executed**; do not treat them as copy-paste production-ready tests.

**Never wipe the repository between the `FAILED` run and the restart**. Clearing metadata before the second launch creates a brand-new `JobInstance` and no longer tests checkpoint recovery.

## 26. Data Reconciliation After Reading the File

Suppose the manifest records `expectedRecordCount` and records have unique business keys. Once the job reaches `COMPLETED`, verify:

- Every valid `payment_id` was written.
- Zero payment IDs outside the manifest/snapshot exist.
- Amounts and currencies match the transformation version.
- Skipped/quarantined records are properly classified and audited.
- No shard remains `FAILED` or in-flight, especially with remote workers.

Basic SQL:

```sql
SELECT run_key,
       COUNT(*) AS committed_rows
FROM normalized_payment
WHERE run_key = :runKey
GROUP BY run_key;
```

**`COUNT(*) = expectedRecordCount` is insufficient to prove correctness** if keys can collide, sources filter, missing rows are masked by extra rows, or payloads were overwritten wrongly. Stage normalized source records into a source-of-truth/staging table with checksums and run key-based `LEFT JOIN`/set comparisons.

For example, given `payment_staging` keyed by `(manifest_id, payment_id)`:

```sql
SELECT s.payment_id
FROM payment_staging s
LEFT JOIN normalized_payment n
  ON n.payment_id = s.payment_id
 AND n.run_key = :runKey
WHERE s.manifest_id = :manifestId
  AND n.payment_id IS NULL
ORDER BY s.payment_id;
```

This query must return 0 rows when every valid record requires an output row. `payment_staging` is an **illustrative application table**, not Spring Batch metadata. If business rules permit duplicates or 1-to-many outputs per item, adapt join keys and reconciliation queries to match your contract.

### Do Not Sum `writeCount` Across `JobExecution`s as Unique Item Count

A `JobInstance` may fail and restart, replaying some chunks/items. `StepExecution.writeCount` reflects items passed to the writer per step attempt—**not necessarily newly inserted rows** when the writer uses `ON CONFLICT DO NOTHING`. Reconcile against committed unique business keys instead.

## 27. Runbook When a Large File Fails Mid-Run

1. **Scope identity:** job name, identifying parameters, `runKey`, manifest ID, file/storage version, format/encoding.
2. **Inspect source:** did size/checksum/version change, or was the file truncated, deleted, or partially published?
3. **Inspect `JobRepository`:** `JobExecution`/`StepExecution` status, `readCount`, `writeCount`, skip/rollback/commit counts, and checkpoints.
4. **Classify failure:** parse/encoding, bad record, transient DB, storage I/O, timeout, OOM, worker thread safety, or resource exhaustion.
5. **Inspect downstream:** committed business rows, API/outbox side effects, duplicates, missing/extra keys.
6. **Check in-flight work:** in partitioning/remote setups, find lingering workers/transactions; never assume a manager timeout means workers stopped.
7. **Prevent duplicate runs:** never tack on identifying `run.id`/timestamps to spawn a fresh instance that re-reads the whole file.
8. **Fix the right layer:** adjust DB pool, chunk size, file format, permissions, parser, or bad inputs per business policy.
9. **Preserve manifest and checkpoints:** never edit `ExecutionContext` via SQL; if files/rules genuinely changed, launch an intentional new reprocess version.
10. **Restart the same `JobInstance`** once metadata and worker lifecycles are clean; monitor reader reopen/skip latency.
11. **Reconcile upon completion:** manifest coverage, data quality, bad records/quarantine, checksums/amounts, duplicates, and downstream publication.
12. **Record audit:** root cause, committed record count, resume time, shard failures, config changes, and proof of zero data loss.

### Lingering `STARTED` Metadata After Process Crash

If a JVM is killed, `JobRepository` may still show `STARTED` even though the process is gone. Never arbitrarily `UPDATE BATCH_JOB_EXECUTION.STATUS` via raw SQL. Verify the worker truly stopped, resolve broker/in-flight work, and follow a tested recovery runbook.

## 28. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Files.readAllLines` on an 80 GB file | Heap/GC/OOM crash | Streaming `FlatFileItemReader` |
| "`chunk(500)` = read 500 bytes/I/O call" | Misunderstands commit interval | Distinguish item/chunk/byte |
| Oversized chunks to "go faster" | OOM, long locks, expensive rollbacks | Benchmark by item footprint and transaction cost |
| `saveState(false)` while expecting resume | Reader restarts from scratch | Checkpoints or process-indicator alternative |
| Modifying file after job `FAILED` | Offsets/item counts point wrongly | Immutable manifest + version/checksum |
| Treating `@StepScope` as per-thread readers | Cursor races in multi-threaded step | Partition one reader per worker `StepExecution` |
| Slicing UTF-8 CSV at raw offsets | Characters/records split across shards | Split by logical records or splittable formats |
| Splitting monolithic gzip by random ranges | Cannot decompress/seek cleanly | Pre-split into multiple compressed shards |
| Unstable shard ordering | `MultiResource` restart picks wrong resource | Frozen ordered manifest |
| Naming partitions with `JobExecutionId` | Loses worker identity on restart | Deterministic naming by `shardNo` |
| Multiple workers appending to one shared file | Interleaved/duplicated output | Per-partition outputs + atomic merge/publish |
| Skipping `FlatFileParseException` without audit | Silent business data loss | Policy-driven skip + quarantine |
| Updating checkpoint offset on enqueue | Can skip uncommitted items | Persist only with successful transactions |
| Using `JobExecutionId` as dedup key | ID changes on restart | Stable `runKey`/business ID |
| Trusting `COUNT(*)` alone | Missing/extra keys cancel out or payloads wrong | Coverage + checksum/value comparison |
| Adding concurrent readers on saturated volume | Throughput drops; I/O contention rises | Measure bandwidth, throttle concurrency, balance shards |
| Passing unsupported object URI to `ResourceLoader` | Reader fails to open | Appropriate `Resource`/SDK adapter |
| Accepting arbitrary `inputUri` from HTTP requests | Unauthorized file/data reads | Allowlist + work-order manifest validation |
| Skipping validation on truncated files | Job marks `COMPLETED` with missing output | Manifest/checksum/record-count checks |
| Benchmarking only happy path without restarts | Fast runs that corrupt data on resume | Fault injection & reconciliation |

## 29. Production Checklist

- [ ] Files are read via streaming, never held whole in `List`/heap.
- [ ] Clearly separated **streaming reads**, **chunk commits**, and **file sharding/partitioning**.
- [ ] Chunk size tuned against measured memory, transaction, write, and rollback costs.
- [ ] `FlatFileItemReader` configures appropriate `name`, `saveState`, and `strict`.
- [ ] Charset, newlines, delimiter, quoting, escaping, header, and schema version have contracts and tests.
- [ ] Input resources/manifest remain **immutable** across all `JobExecution` restarts of a `JobInstance`.
- [ ] Reader is never shared unsafely across chunk threads.
- [ ] Source URIs are allowlisted and resolved via registry/manifest—never arbitrary raw paths.
- [ ] `ItemProcessor` holds no shared mutable state or is audited for thread safety.
- [ ] Writer is transactional/idempotent on stable business keys and detects replay payload mismatches.
- [ ] Parse/data errors follow valid skip/retry/quarantine policies without silent drops.
- [ ] Tracked `readCount`, `writeCount`, skips, commits/rollbacks, and committed business keys.
- [ ] Tested `FAILED` → restart on same `JobInstance` yielding complete, duplicate-free output.
- [ ] Measured `time_to_first_resumed_item` on large files, especially near EOF.
- [ ] When splitting files, shard boundaries align to **logical records**, never arbitrary raw bytes.
- [ ] Shards are published atomically alongside an **ordered manifest** and checksums.
- [ ] Worker partition names bind deterministically to `shardNo`; mappings never shift on restart.
- [ ] `MultiResourceItemReader` uses deterministic resource ordering and an `ItemStream`-capable delegate.
- [ ] Remote workers can genuinely access immutable shard URIs and verify storage versions.
- [ ] For gzip, evaluated seek/restart costs and pre-splitting strategy if needed.
- [ ] Capacity budgets defined for filesystem/object store throughput, DB pools, CPU/GC, and executors.
- [ ] Never raise concurrency blindly when the bottleneck is the writer/DB or storage bandwidth.
- [ ] Business reconciliation verifies record coverage and payload correctness before publishing.
- [ ] Runbook covers lingering `STARTED` metadata in `JobRepository`, mutated files, and in-flight old workers.

## 30. Self-Check Questions

**1. Does `chunk(1000)` mean Spring Batch loads 1,000 CSV lines into RAM at once before calling the processor?** Not as a single I/O block. `ItemReader.read()` returns one item at a time; the framework groups inputs by commit interval and passes chunks to the writer. Exact per-item processing order depends on the chunk provider/processor pipeline.

**2. Does using `FlatFileItemReader` guarantee zero OOM errors?** No. Oversized chunks, huge single records, parser/writer buffers, downstream caches, or leaks can still exhaust memory.

**3. Why is `saveState(true)` insufficient for safe restarts if the file is modified?** Because checkpoints reference logical positions against the old content; when inputs change, the same position points to a different record.

**4. Why shouldn't you slice a CSV at evenly spaced byte offsets?** You can split mid-UTF-8 character, mid-quoted field, or mid-multiline logical record.

**5. Why doesn't `@StepScope` automatically make multi-threaded reads of a single file safe?** Scope is per `StepExecution`; multiple chunk threads inside one `StepExecution` still share the reader's state and commit out of order.

**6. Does `MultiResourceItemReader` process multiple files in parallel?** No, it reads resources sequentially inside one reader; parallelism requires partitioning or another concurrency pattern.

**7. Why are multiple `.gz` shards easier to restart than one monolithic `.gz` file?** Each worker only reopens/decompresses a smaller shard; a monolithic gzip stream does not support efficient random seeking.

**8. If the reader already read item 1004 and the writer rolls back, is that item considered complete?** No. Only durable transaction-aligned state and committed outputs determine progress.

**9. Increasing workers from 4 to 16 lowered throughput—what should you check?** Storage bandwidth, DB pool/locks, heap/GC, executor queues, file descriptor limits, and shard skew.

**10. Job `COMPLETED` with `writeCount=10,000`—is that proof all 10,000 CSV records are right?** No. Reconcile expected keys/manifest against business outputs, filtered/skipped records, and payload/version integrity.

## References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): read/process/write model and commit intervals.
- [Spring Batch 5.2 — Flat File Item Readers](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-reader.html): `FlatFileItemReader`, line mappers, tokenizers, and file records.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close`, checkpoints, and restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and worker execution.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): step status, reader checkpoints, and restart policies.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and Job/Step integration tests.
- [Spring Batch 5.2 API — FlatFileItemReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/FlatFileItemReader.html): streaming line reading and `ItemStream` implementation.
- [Spring Batch 5.2 API — FlatFileItemReaderBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.html): fluent builder and line tokenizer configuration.
- [Spring Batch 5.2 API — MultiResourceItemReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/MultiResourceItemReader.html): reading multiple resources and persisting state.
- [Spring Batch 5.2 API — MultiResourcePartitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html): splitting resources into partition contexts.
- [Spring Framework — Resource Abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html): `Resource`, `ResourceLoader`, and supported schemes.

**Key takeaway:** **chunked reading of large files does not mean loading the entire file into memory, and chunk size is not an I/O read byte size.** Spring Batch uses a streaming reader returning one item at a time, a chunk-oriented step grouping items for transactional commits, and `ItemStream` for checkpoints. To scale beyond a single file reader, split data along **logical records** into immutable shards, freeze a manifest, give **each worker `StepExecution` its own reader**, and keep mappings stable across restarts. Every optimization must be verified via **throughput, memory, transaction metrics, and business output reconciliation**—never by thread count or `readCount` alone.
