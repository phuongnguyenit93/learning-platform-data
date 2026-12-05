# Input-Output File Reconciliation in Spring Batch

## Lesson Objectives

A Spring Batch job reads a 40-million-record file, splits it into 16 partitions, executes across multiple threads or worker JVMs, and writes output files. `JobRepository` reports `COMPLETED`, and total `readCount` and `writeCount` look reasonable. Yet did **every valid input record appear accurately in the output**, with nothing missing, duplicated, misvalued, or written to the wrong partition? And is downstream reading **the exact verified output version**?

**Input-output file reconciliation** is the process of proving data traversed the pipeline faithfully under its transformation contract—from immutable input files, through reader–processor–writer and partitioning/merging, to the file set published to downstream. Reconciliation is **not merely** comparing line counts or checking that `StepExecution` status is `COMPLETED`.

This lesson belongs to the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed patterns, alongside measuring bottlenecks, ensuring thread safety, handling retry/restart, and resource-aware operations. In file scaling, you must raise throughput while **proving outputs are accurate, complete, and recoverable**.

After this lesson, you will know how to:

- Distinguish **file/byte**, **logical record**, and **business semantic** reconciliation.
- Lock source snapshots/versions, schemas, encodings, business keys, and transformation contracts.
- Compute streaming SHA-256 checksums and canonical record digests.
- Build per-partition manifests, aggregate job-wide, and detect missing/duplicate records.
- Classify accepted, filtered, rejected, and deduplicated records as well as one-to-many / many-to-one mappings.
- Use multisets, SQL `EXCEPT ALL`, or external sorting to diff large datasets.
- Understand the limits of Spring Batch counters and file writers across rollbacks and restarts.
- Stage outputs, reconcile, and publish under an explicit commit protocol.
- Test crashes, partial files, remote workers, merges, input mutations, and object storage.
- Monitor data-quality SLAs, missing/duplicate errors, and useful throughput.

## 1. Why Is `COMPLETED` Not Proof of Reconciliation?

A job can finish all `StepExecution`s while producing wrong outputs because:

- Inputs mutated after one partition already read them.
- The `Partitioner` created overlapping/gapped ranges or sliced across record boundaries.
- The reader miscounted headers/trailers, quoted multiline CSV records, or UTF-8 BOMs.
- The processor legitimately filtered records, yet operators thought records were lost.
- The writer rolled back a chunk after some bytes already flushed to the file.
- A worker retry/restart appended a line a second time.
- Two JVMs wrote to the same output file, interleaving bytes.
- A merge dropped one partition file or included two attempts of the same partition.
- File copy/upload truncated or downstream read the file before it closed.
- Two offsetting record errors made total row counts or monetary sums appear to tie.

Example:

~~~text
Input expected IDs : [A, B, C, D]
Output actual IDs  : [A, B, B, D]

Expected count = 4
Actual count   = 4
Missing        = C
Duplicate      = B
~~~

`readCount=4` and `writeCount=4` miss this bug completely. You must verify the **identity and content of every occurrence**, not merely dataset cardinality.

## 2. Three Layers of Reconciliation

| Layer | Question | Primary checks |
| --- | --- | --- |
| **File/byte** | Does the file have all bytes and the right version without corruption or miscopy? | Size, SHA-256, file inventory, object version, compression integrity |
| **Record/logical** | Are all expected records present with no duplicates or altered values? | Counts, business-key multiset, canonical hashes, missing/extra/mismatch |
| **Business semantics** | Were processing rules applied accurately? | Monetary sums by currency, versions, statuses, reject/filter groups, aggregate totals |

These layers **complement rather than replace** one another:

- Different raw hashes are normal when outputs are reordered or re-encoded.
- Identical raw SHA-256 hashes prove bytes match the hashed artifact almost certainly, not that inputs were business-valid.
- Matching total record counts or dollar totals can still hide missing records offset by duplicates.
- Matching record diffs do not prevent downstream read errors if compression, trailers, or copies truncated.
- Byte-accurate files still cause publication bugs if a URI points to the wrong version.

No single `checksum` validates every type of data transformation.

## 3. Defining Correctness Before Running

A **data contract** should specify:

| Element | Example | Purpose |
| --- | --- | --- |
| `logicalRunId` | `orders-2026-11-25-v1` | Identifies the processing run |
| `sourceVersion` | Object version ID/generation | Prevents mixing multiple source snapshots |
| `schemaVersion` | `orders.csv.v3` | Pins parser and fields |
| `encoding` | UTF-8 | Defines byte decoding |
| `csvDialect` | comma, quoted multiline, double-quote escape | Defines logical record boundaries |
| `businessKey` | `order_id + source_version` | Drives missing/duplicate comparisons |
| `transformVersion` | `normalize-orders-v5` | Makes expected outputs reproducible |
| `filterPolicy` | Exclude cancelled records | Explains count differences |
| `rejectionPolicy` | Route invalid rows to reject inventory | Prevents silent data loss |
| `ordering` | Key-ordered or global order not required? | Governs sorting/merging |
| `outputSchema` | `normalized-orders.v2` | Defines output parsing and diffing |
| `publication` | Only after job-wide validation passes | Prevents exposing partial outputs |

If one input emits multiple outputs or multiple inputs aggregate into one output, publish the mapping beforehand. Never mechanically enforce `N_in = N_out` across every pipeline.

### Classify Duplicates Explicitly

Two records with the same `order_id` might be two valid versions, two distinct transactions, or one redelivered event. Your deduplication key determines reconciliation outcomes—never pick one just because a column "looks unique."

## 4. Locking Down an Immutable Input Snapshot

A hazard during parallel reads:

~~~text
09:00 partition-A reads input version V1
09:05 upstream overwrites file at same path to V2
09:08 partition-B reads input version V2
09:15 merge produces output mixing V1 + V2
~~~

For reproducible results, every worker must read **the exact same source snapshot**. How:

- Use immutable source paths after upload/close completes.
- Object storage: record version ID/generation when versioning is enabled and read by that exact identity.
- Multi-file directories: freeze the **list of individual files + versions/sizes/checksums** before partitioning.
- Local/shared filesystems: producers write to a temp path, finish, then hand off an immutable final path.
- Readers/partitioners read strictly from the input manifest—never resolving `latest` on each restart.
- Verify SHA-256 or a trusted source checksum before running.

**Path, last-modified time, and ETag are not automatically content checksums.** Some object store ETags differ from MD5/SHA-256, especially under multipart uploads or encryption; verify provider semantics.

## 5. What Is a Manifest?

A **manifest** is a data declaration capturing identity, format, file list, versions, and validation outcomes. It should include a schema version, run identity, and lifecycle timestamps.

Illustrative input manifest:

~~~json
{
  "manifestSchemaVersion": 1,
  "logicalRunId": "orders-2026-11-25-v1",
  "source": {
    "uri": "input/orders-2026-11-25.csv.gz",
    "generation": "source-generation-12345",
    "sizeBytes": 8234501234,
    "rawSha256": "<must-be-a-real-64-char-hex-digest>",
    "format": "CSV",
    "compression": "GZIP",
    "encoding": "UTF-8",
    "schemaVersion": "orders.v3"
  },
  "transformVersion": "normalize-orders-v5",
  "outputContract": "accepted-one-to-one-plus-reject-inventory"
}
~~~

The `rawSha256` value above is a **placeholder**, not a real digest. In production, compute SHA-256 once the source is finalized and ensure readers verify it.

A manifest has no reconciliation value if counts and hashes are blindly copied from "writer self-reports" without independently checking bytes and records **actually stored on disk/storage**.

## 6. CSV: Physical Lines Differ from Logical Records

CSVs can contain quoted multiline fields:

~~~csv
order_id,description,amount
1001,"Shipment
with two-line note",150000
1002,"Next shipment",200000
~~~

There are four physical lines yet only two **logical data records** plus one header. A worker splitting at every newline produces broken records.

Define clearly:

- How headers, trailers, blank lines, and comments are handled.
- UTF-8 BOMs, LF/CRLF line endings, and UTF-8 code points at block boundaries.
- Delimiters, quotes, escapes, and quoted embedded newlines.
- How `NULL` differs from empty strings.
- Timestamp timezones and decimal scale/rounding.
- Record length limits and invalid fields.
- Compression formats, concatenated gzip members, and charset validation.
- Whether files include footers with record counts or control totals.

**Never parse CSV with `String.split(",")`.** Use a dialect-aware library, especially when splitting inputs by byte ranges; partition boundaries must land on **safe logical records** or rely on a pre-processing offset index.

## 7. Checks and Their Limitations

| Check | Value | What it does NOT prove |
| --- | --- | --- |
| File size | Byte count | Unchanged contents |
| Raw SHA-256 | Near-certain byte identity | Correct business logic |
| CRC32/CRC32C | Detects accidental corruption | Protection against intentional tampering |
| Record count | Parser record count | Missing records offset by duplicates |
| Sum amount | Business control total | Every individual amount/key is right |
| Min/max key | Boundary values | No gaps inside range |
| Count distinct | Distinct key count | Each record's payload is accurate |
| Canonical sorted digest | Logical record set after normalization | Identical raw file bytes |
| Multiset/key diff | Missing/extra/mismatched records | That the transform logic itself is bug-free |
| Aggregate invariants | Sums by group/date/currency | Complete record-level fidelity |

**Never use XOR of record hashes as full proof**: two identical occurrences cancel out. Summing checksums or monetary totals can also suffer collisions or offsetting errors. When content proof is needed, compare **canonicalized multisets** or per-business-key versions.

## 8. Java: Streaming SHA-256 for Large Files

Java 17 example without loading the whole file onto the heap:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class FileHashing {

    private FileHashing() {}

    public static String sha256(Path path) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", ex);
        }

        try (InputStream in = Files.newInputStream(path)) {
            byte[] block = new byte[1024 * 1024];
            int size;

            while ((size = in.read(block)) != -1) {
                if (size > 0) {
                    digest.update(block, 0, size);
                }
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

This hashes **physical bytes**. The SHA-256 of a `.gz` file reflects compressed bytes, not uncompressed logical CSV contents. Never hash a file while a writer is appending to it, or read a `Path` that can be overwritten mid-read.

If you measure `Files.size(path)` and SHA-256 in **two separate reads** and the source mutates in between, the manifest becomes inconsistent; freeze the snapshot or compute byte count and digest in a single pass. Hashing also cannot catch bugs in the business transformation itself.

## 9. Canonicalization: Comparing Logic Rather Than Layout

The exact same logical record can have different byte encodings:

~~~text
File A: 1001,100.00 + LF
File B: 1001,100.0  + CRLF
~~~

If business rules treat both as the same amount, raw hashes differ while canonical records match. Canonicalization requires:

1. Parsing with the exact schema/dialect.
2. Mapping `NULL`/empty/whitespace per policy.
3. Normalizing decimals: integer minor units or fixed scale.
4. Normalizing timestamp precision and timezone.
5. Unicode normalization if required by the contract.
6. Locking field order, field types, and schema version.
7. Using **length-prefixed encoding** or an unambiguous canonical serializer.
8. If output order is unspecified, sorting canonical records or comparing by key/multiset.

Never concatenate fields blindly with `|`: `["A|B", "C"]` and `["A", "B|C"]` produce the exact same string `A|B|C`.

## 10. Java: Hashing Canonical Records with Field Framing

The Java 17 snippet below takes **already-normalized fields** and UTF-8 encodes them with length prefixes before SHA-256:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class CanonicalRecordHash {

    private CanonicalRecordHash() {}

    public static String sha256(
            String businessKey,
            String sourceVersion,
            String amountMinorUnits,
            String status) {

        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }

        field(digest, businessKey);
        field(digest, sourceVersion);
        field(digest, amountMinorUnits);
        field(digest, status);

        return HexFormat.of().formatHex(digest.digest());
    }

    private static void field(
            MessageDigest digest, String value) {

        if (value == null) {
            digest.update(ByteBuffer.allocate(4)
                    .putInt(-1).array());
            return;
        }

        byte[] bytes = value.getBytes(
                StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(4)
                .putInt(bytes.length).array());
        digest.update(bytes);
    }
}
~~~

This function does not parse CSV, decimals, timezones, or Unicode on its own. Canonicalizer version and field ordering must stay fixed; never use hashes as persistent business IDs across upgrades if canonicalization rules might change without a migration plan.

To hash an **entire multiset** order-independently, sort canonical representations and hash with per-record framing, or compare via external-sort merge diff. Hashing individual rows **does not automatically certify a record set has no duplicates**.

## 11. Count Accounting for One-to-One Pipelines

Assume every input data record is classified into **exactly one bucket**:

- `ACCEPTED`: valid; produces one output record.
- `FILTERED`: excluded by business rule.
- `REJECTED`: failed parse/validation; logged to reject inventory.

With no deduplication or fan-out:

\[
N_\text{input} =
N_\text{accepted} + N_\text{filtered} + N_\text{rejected}
\]

And:

\[
N_\text{outputExpected}=N_\text{accepted}
\]

Necessary condition:

\[
N_\text{outputActual}=N_\text{outputExpected}
\]

**Summing counts is only a necessary condition**. You also need:

\[
\operatorname{Multiset}(\text{expected normalized accepted})
=\operatorname{Multiset}(\text{actual output})
\]

Example:

~~~text
Input logical records:      1,000,000
Accepted:                    970,000
Filtered by contract:         20,000
Rejected:                     10,000
Expected output records:     970,000
Actual output records:       970,000
Reject inventory:             10,000
~~~

Matching counts do not rule out record C missing while B is duplicated. Run a key/value diff.

## 12. Accounting When Deduplicating Events

When the contract suppresses duplicate events:

\[
N_\text{input}
= N_\text{uniqueAccepted}
+N_\text{duplicatesSuppressed}
+N_\text{filtered}
+N_\text{rejected}
\]

And under a one-output-per-unique-event model:

\[
N_\text{outputExpected}=N_\text{uniqueAccepted}
\]

Example:

~~~text
Input                   1,000,000
Unique accepted           960,000
Duplicate suppressed       10,000
Filtered                   20,000
Rejected                   10,000
Output expected           960,000
~~~

**Buckets must be both mutually exclusive and collectively exhaustive.** If a duplicate record is also malformed, the contract must specify classification precedence—never count one occurrence in two buckets.

The business key might be `event_id` or `(source_system, entity_id, source_version)`. If two identical-content occurrences are still two valid separate transactions, preserve both with a distinct occurrence index/ID.

## 13. One-to-Many, Many-to-One, and Aggregations

| Transform | Expected count | Detailed check |
| --- | --- | --- |
| One-to-one | Equals accepted | Key/version/value |
| Filter | Equals accepted post-filter | Filter reason |
| Dedup | Equals unique accepted | Duplicate inventory |
| One-to-many | Sum of expected child counts | Children per parent key |
| Many-to-one | Number of output groups/buckets | Membership + totals |
| Group-by date/currency | Number of business buckets | Sum/count per bucket |
| Split file preserving records | Sum of partition outputs equals source | Coverage/gaps/overlaps |
| Merge multiple files | Global multiset per contract | No missing/duplicate partition files |

One input can yield three output lines; in that case `N_in != N_out` is expected. Reconcile across the source-key mapping rather than checking raw count equality.

In aggregations, identical grand totals can mask offsetting errors (`+100` and `-100`). Reconcile per currency, date, group key, and business rules—not one grand total alone.

## 14. Control Totals Complementing Key-Level Diffs

Useful control totals include:

- Counts by `recordType` / `status` / `filterReason`.
- `sum(amountMinorUnits)` by currency and business date.
- `countDistinct(event_id)` per source partition.
- `min/max(event_time)` and source versions.
- Sum of quantities by product/shard.
- Debits vs. credits per accounting invariants.
- Rejected bytes/rows by reason and partition.

**Never use `double` for money** and test exact equality; use integer minor units, fixed-scale/rounded `BigDecimal`, or SQL `DECIMAL`/`NUMERIC`.

Example:

~~~text
USD / 2026-11-25:
  accepted source count = 100000
  output count          = 100000
  source amount cents   = 89220001567
  output amount cents   = 89220001567
  key/version diff      = 0
~~~

Counts + sums + key diffs provide defense in depth, yet still verify **all required fields** and versions/schemas.

## 15. Why Use a Multiset Instead of a Set?

~~~text
Expected = [A, B, B, C]
Actual   = [A, B, C, C]

Set(Expected) = {A, B, C}
Set(Actual)   = {A, B, C}
→ Set comparison misses missing B and extra C.

Multiset(Expected) ≠ Multiset(Actual)
→ Accurately detects each record's multiplicity.
~~~

One mismatched record appears as **one missing + one extra** when diffing full canonical rows. To report mismatches grouped by business key, compare `(key, version)` first and then diff individual fields.

Before `JOIN`ing, know whether keys are unique. Joining two tables containing multiple occurrences of a key causes **row multiplication** and false reports.

## 16. PostgreSQL: Multiset Diff with `EXCEPT ALL`

Load expected canonical records and actual output records into two staging tables scoped to one logical run:

~~~sql
CREATE TABLE reconcile_expected (
    run_id TEXT NOT NULL,
    business_key TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount_minor_units BIGINT NOT NULL,
    normalized_status TEXT NOT NULL
);

CREATE TABLE reconcile_actual (
    run_id TEXT NOT NULL,
    business_key TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount_minor_units BIGINT NOT NULL,
    normalized_status TEXT NOT NULL
);
~~~

Missing occurrences:

~~~sql
WITH missing_rows AS (
    SELECT business_key, source_version,
           amount_minor_units, normalized_status
    FROM reconcile_expected WHERE run_id = :runId

    EXCEPT ALL

    SELECT business_key, source_version,
           amount_minor_units, normalized_status
    FROM reconcile_actual WHERE run_id = :runId
)
SELECT COUNT(*) AS missing_occurrences FROM missing_rows;
~~~

Extra occurrences:

~~~sql
WITH extra_rows AS (
    SELECT business_key, source_version,
           amount_minor_units, normalized_status
    FROM reconcile_actual WHERE run_id = :runId

    EXCEPT ALL

    SELECT business_key, source_version,
           amount_minor_units, normalized_status
    FROM reconcile_expected WHERE run_id = :runId
)
SELECT COUNT(*) AS extra_occurrences FROM extra_rows;
~~~

`EXCEPT ALL` **preserves multiplicities**, whereas `EXCEPT` deduplicates. Both sides must share the exact same canonical schema/transform version and come from consistent snapshots.

**Cost:** on hundreds of millions of rows, staging and `EXCEPT ALL` create heavy I/O, temp-disk spills, and index/lock load. Benchmark query plans and DB resource budgets; an external-sort diff fits better when the DB is the bottleneck.

## 17. Streaming Merge Diff After External Sort

When data exceeds RAM, never load all keys into a worker `HashMap`. Comparison pipeline:

1. Parse both file sets into canonical records per contract.
2. External-sort each side by a **total ordering key**.
3. Stream through both sorted inputs, comparing each record and **its multiplicity**.
4. Emit inventories: missing, extra, and changed.
5. Write a reconciliation report with counts, sample mismatches, hashes, and locations.

~~~mermaid
flowchart LR
    E[["Expected canonical records"]] --> ES["External sort"]
    A[["Actual output records"]] --> AS["External sort"]
    ES --> M["Streaming merge diff"]
    AS --> M
    M --> MISS["Missing"]
    M --> EXTRA["Extra"]
    M --> DIFF["Value mismatches"]
    M --> R["Reconciliation report"]
~~~

Once sorted, the merge step is **O(N+M)**; external sorting is typically **O(N log N)** with multi-pass I/O. Include `businessKey`, `sourceVersion`, `eventId`, and occurrence index in the comparator if the contract preserves duplicates.

**Never use timestamp alone as a key** when multiple events share timestamps or differ in timezone/precision.

## 18. Reconciling Partition Boundaries Before Comparing Outputs

Suppose the manager assigns ID ranges:

~~~text
partition-0000 = [1, 250001)
partition-0001 = [250001, 500001)
partition-0002 = [500001, 750001)
partition-0003 = [750001, 1000001)
~~~

A sound `Partitioner` guarantees non-overlapping, gap-free, deterministic ranges over the same input snapshot. For every partition, persist:

- `partitionName` and stable logical range/record boundaries.
- `sourceId`, `sourceVersion`, and `inputManifestId`.
- `fromInclusive/toExclusive` or a verified record-range index.
- `stagedOutputPath` assigned by the controller—never guessed by workers from thread names.
- `attemptId`/`stepExecutionId` separate from the logical partition name.
- Enough metadata to relocate the exact input on retry/restart.

**Never infer record counts from ID range widths**: a 250,000-ID span does not mean 250,000 records exist if IDs have gaps or multiple versions. Unless the domain contract guarantees 1 ID = 1 record, count **actual logical records**.

### Byte-Offset Partitioning

When splitting text files into byte ranges:

- Never split mid-UTF-8 multi-byte character.
- Never split mid-CSV quoted multiline record.
- Never count one record twice across adjacent partitions.
- Never drop the first/last record when seeking to a boundary.
- Never blindly byte-split gzip streams lacking a safe split index.
- Every worker must reference **the exact same byte snapshot**, never a path still receiving appends.

If clean record boundaries cannot be proven, pre-process into valid shard files and process them in parallel instead of slicing raw bytes.

## 19. Manifest per Worker Partition

Workers write to staging files; a validator step then reads back **the actual file** and produces a partition manifest:

~~~json
{
  "manifestSchemaVersion": 1,
  "logicalRunId": "orders-2026-11-25-v1",
  "partitionName": "partition-0002",
  "attemptId": "attempt-03",
  "source": {
    "generation": "source-generation-12345",
    "fromInclusive": 500001,
    "toExclusive": 750001
  },
  "output": {
    "stagedUri": "staging/orders-v1/partition-0002/attempt-03/data.jsonl",
    "sizeBytes": 18402391,
    "rawSha256": "<real-sha256-required>",
    "verifiedLogicalRecords": 249000,
    "schemaVersion": "normalized-orders.v2"
  },
  "accounting": {
    "sourceLogicalRecords": 250000,
    "accepted": 249000,
    "filtered": 900,
    "rejected": 100,
    "duplicatesSuppressed": 0
  },
  "validationState": "VALIDATED"
}
~~~

This is **sample data**; replace the placeholder checksum with a real digest. The illustrative counts assume the source **genuinely contains** 250,000 records in that range—never compute it from `toExclusive - fromInclusive`.

Rules:

1. `partitionName` is a logical identity; it never changes when restarting the same logical work.
2. `attemptId` changes whenever a new output write attempt starts.
3. `rawSha256` and counts are marked `VALIDATED` only after the writer closes and the validator reads back the file.
4. Source version, transform version, and output schema must match the overall job manifest.
5. Output files must remain immutable after validation; pin storage versions/generations.
6. If records were rejected, the reject inventory also needs checksums and access controls.

**Never let a worker self-report `VALIDATED` right after `write()` returns.** Buffers may not be flushed/closed yet, or the file could still be partial or truncated afterward.

## 20. Aggregating Manifests Job-Wide

The finalizer reconciles **expected partitions** from the input manifest against `VALIDATED` partition manifests:

~~~mermaid
flowchart TB
    I["Immutable input manifest"] --> P["Partitioner"]
    P --> A["Worker A → staged A + manifest A"]
    P --> B["Worker B → staged B + manifest B"]
    P --> C["Worker C → staged C + manifest C"]
    A --> G["Global reconciliation gate"]
    B --> G
    C --> G
    I --> G
    G -->|PASS| PUB["Publish manifest / commit marker"]
    G -->|FAIL| QUAR["Quarantine + discrepancy report"]
~~~

The global gate must verify:

- Expected partition names **exactly match** the selected output set.
- **Exactly one validated output attempt** per partition—never merge two attempts.
- Consistent `logicalRunId`, source version, schema, and transform version.
- Input ranges cover the full source inventory with zero overlaps.
- Every staged file exists, matches size/hash, and parses under the output schema.
- Aggregate counts satisfy accounting equations.
- Zero duplicate business keys **across partitions** when the contract requires uniqueness.
- Zero missing, extra, or mismatched canonical records.
- Business control totals tie by currency/date/shard.
- Rejects/skips fall within approved policy limits.
- No consumer receives final outputs until all checks `PASS`.

### Why Is Per-Partition `PASS` Still Not Enough?

Two partitions can each reconcile cleanly against their assigned input slices while **those slices overlapped or left gaps** due to a `Partitioner` bug. Only cross-partition diffs and global input coverage catch those bugs.

## 21. What Can Spring Batch Counters Help With?

In chunk-oriented steps, Spring Batch exposes `StepExecution` counters:

- `getReadCount()`, `getWriteCount()`.
- `getFilterCount()`.
- `getReadSkipCount()`, `getProcessSkipCount()`, `getWriteSkipCount()`.
- `getCommitCount()`, `getRollbackCount()`.

They help observe progress and explain outcomes, **yet never replace reading back physical files**.

| Counter | Interpretation limit |
| --- | --- |
| `readCount` | Not physical line count, nor always original logical CSV record count |
| `writeCount` | Need not equal output line count if writer merges or splits records |
| `filterCount` | Reflects items filtered by processor; excludes external business discards |
| skip counts | Depend on read/process/write skip policies; do not automatically match reject inventory |
| `commitCount` | Counts step-lifecycle commits; does not prove output bytes were published |
| `rollbackCount` | Does not equal item replay counts under all retry configurations |
| `BatchStatus.COMPLETED` | Does not verify checksums or canonical output accuracy |

### Never Sum Counters Blindly Across Attempts

If partition A reads 500,000 items on its first run before failing, then restarts and reads 200,000 more items to finish, summing `readCount` across executions exceeds unique source records. Global reconciliation must inspect **the selected logical output attempt** and source snapshot—never sum attempts as data totals.

## 22. Java: `StepExecutionListener` Logging Properly Scoped Counters

Java 17 / Spring Batch 5.x example; the listener holds no mutable partition state in singleton fields:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public final class PartitionAccountingListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(
                    PartitionAccountingListener.class);

    @Override
    public void beforeStep(StepExecution step) {
        log.info(
            "event=partition_started stepExecutionId={} " +
            "partitionName={} sourceVersion={}",
            step.getId(),
            step.getExecutionContext()
                    .getString("partitionName", "missing"),
            step.getExecutionContext()
                    .getString("sourceVersion", "missing"));
    }

    @Override
    public ExitStatus afterStep(StepExecution step) {
        log.info(
            "event=partition_batch_counters " +
            "stepExecutionId={} partitionName={} status={} " +
            "read={} write={} filter={} readSkip={} " +
            "processSkip={} writeSkip={} commit={} rollback={}",
            step.getId(),
            step.getExecutionContext()
                    .getString("partitionName", "missing"),
            step.getStatus(),
            step.getReadCount(),
            step.getWriteCount(),
            step.getFilterCount(),
            step.getReadSkipCount(),
            step.getProcessSkipCount(),
            step.getWriteSkipCount(),
            step.getCommitCount(),
            step.getRollbackCount());

        return null; // Keep the ExitStatus determined by the framework.
    }
}
~~~

### Boundaries of This Example

- The logger emits **Batch counters**, not a reconciliation `PASS` verdict.
- `afterStep` may not execute if the JVM dies abruptly.
- `StepExecution` counters reflect framework semantics, not a per-business-key ledger.
- With multi-threaded chunks, audit listener/reader/writer thread safety and ordering.
- For remote workers, include `jobExecutionId`, worker instance, and source snapshot in structured logs.
- Once steps finish, a dedicated validator **reads staged outputs and source inventories** to render the final verdict.

## 23. File Outputs Are Not Transactional Like Databases

A JDBC writer can roll back business `UPDATE`s inside a DB transaction. For files, bytes written to a filesystem or object storage usually **do not atomically roll back alongside Spring Batch transactions**.

~~~text
Chunk 1: writes 1,000 lines → commits checkpoint
Chunk 2: writes another 1,000 lines
Chunk 2: processor/writer fails → rolls back chunk transaction
File: may already contain partial bytes of chunk 2
JobRepository: checkpoint may still sit at chunk 1
~~~

Exact behavior depends on `FlatFileItemWriter`, buffering, `ItemStream` state, transaction-aware output settings, and framework version. **Never assume every file writer flushes immediately, yet never equate a JVM rollback with a filesystem rollback.**

### What Must Be Verified

- Does the writer use transaction-aware buffering?
- Is `saveState` enabled for restarts?
- How does the framework invoke `open/update/close` and persist state?
- On chunk rollback, what happens to buffered bytes and file offsets?
- If the process is killed before `close`, what state is the staged file in?
- On restart, does the writer truncate, resume, or append from the checkpoint?
- When switching worker JVMs, does the new worker see the exact same staged storage and file state?
- Can two workers ever open **the same path** for writing concurrently?

**A partially written file is a staging artifact**—never expose it downstream before the validator approves it.

## 24. Spring Batch 5.x: Isolated Writer per Partition

Sample configuration for JSON Lines output already serialized into valid `String` lines by the processor. Use `@StepScope` to late-bind a unique path from `ExecutionContext`:

~~~java
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
public FlatFileItemWriter<String> partitionJsonlWriter(
        @Value("#{stepExecutionContext['stagedOutputPath']}")
                String stagedOutputPath) {

    return new FlatFileItemWriterBuilder<String>()
            .name("partitionJsonlWriter")
            .resource(new FileSystemResource(stagedOutputPath))
            .lineAggregator(value -> value)
            .saveState(true)
            .shouldDeleteIfExists(false)
            .build();
}
~~~

### Proper Interpretation

- The reader/processor is responsible for producing **one valid JSON object per line**; this writer does not serialize JSON or escape content.
- `stagedOutputPath` must come from a controller-validated manifest inside the allowed staging area—never an unvalidated user path.
- Each partition `StepExecution` must write to **its own file**, never letting partitions append to a shared file.
- `saveState(true)` persists `ItemStream` state per Spring Batch's lifecycle, yet **does not guarantee** every file crash/rollback window is safe on all filesystems.
- `shouldDeleteIfExists(false)` prevents silent overwrites on misconfiguration/reruns; test restarts against `ItemStream` state and file existence.
- Never assume `@StepScope` gives every chunk thread its own writer target: scope is per `StepExecution`.
- This is an illustrative bean; `Step`, `JobRepository`, `TransactionManager`, source reader, and serialization must be wired externally.

### When Retrying with Partial Outputs

Choose explicitly between two strategies:

1. **Resume the same staged file:** rely on tested `ItemStream` checkpoint/seek/truncation semantics on your exact filesystem, paired with source snapshots and writer state.
2. **Write a fresh attempt file:** write a new staged attempt from immutable inputs, then publish **exactly one validated attempt**. This is far easier to reason about when a worker died before closing, at the cost of re-reading and re-writing.

Never mix the two strategies without an explicit protocol—and never blindly append to an existing file just because it is present.

## 25. Staging File Naming Conventions and Attempt IDs

A layout far safer than using thread names:

~~~text
staging/
  orders-2026-11-25-v1/
    partition-0000/
      attempt-01/
        data.jsonl
        data.manifest.json
    partition-0001/
      attempt-01/
        data.jsonl
        data.manifest.json
      attempt-02/
        data.jsonl
        data.manifest.json
~~~

Principles:

- `logicalRunId` stays fixed for the same dataset/business run.
- `partitionName` stays fixed for the input range.
- `attemptId` is unique within that unit of work when creating a **new attempt file**.
- An output manifest points only to **a specific file + version/generation + hash**.
- The finalizer selects only validated output attempts under an audited selection policy.
- Partial attempts are retained/quarantined for investigation during a retention window.
- Never use JVM or thread names as primary keys; workers change on restart.

### Idempotency Across Runs

If an identical `(sourceSnapshot, transformVersion, logicalRunId)` already has a published dataset, a rerun must never silently overwrite it. Return the existing validated manifest if business contracts permit, or mint a new run revision while preserving lineage/prior versions for auditing.

## 26. Local Filesystem: Controlled Staging Then Publishing

On local/shared filesystems supporting atomic renames **within the same filesystem**:

1. Write `output.tmp` in staging.
2. Flush/close the writer; ensure bytes are synced per durability policy.
3. Validator reads back the file, computing SHA-256, counts, and business diffs.
4. Write a staged manifest for the passing output.
5. Move/rename to the final path **reserved exclusively for `logicalRunId`** using a filesystem-supported atomic primitive.
6. Publish a **ready manifest/marker** once every file/partition is in place.
7. Downstream reads only once the `COMMITTED` marker/manifest appears.

Java example for an atomic move of **one file**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public final class PublishOneFile {

    public static void atomicMove(
            Path staged, Path finalPath) throws IOException {

        Files.move(
            staged, finalPath,
            StandardCopyOption.ATOMIC_MOVE);
    }
}
~~~

### Limitations You Must Not Ignore

- `ATOMIC_MOVE` may be unsupported—especially across filesystems—throwing `AtomicMoveNotSupportedException`. **Never fall back to copy and still call it atomic.**
- When the target already exists, exact behavior depends on the filesystem/provider; reserve runs/versions and prevent uncontrolled overwrites.
- Atomic rename visibility **does not guarantee fsync/power-loss durability**; verify storage/OS guarantees and flush files/directories as required.
- Moving one file is not atomic with moving **16 other files**. The dataset needs a **commit marker/final manifest** so consumers see the complete set.
- On NFS/SMB/shared storage, test renames, cache consistency, close visibility, and crash semantics on the real provider.
- Never publish a final URI while any worker still holds write permissions to it.

## 27. Object Storage: "Rename" Is Usually Not an Atomic Move

On object storage (such as S3-compatible stores), path renames are typically **copy + delete**, not filesystem-level atomic renames. Uploading multiple partition objects is likewise not a dataset-wide transaction.

A suitable publication protocol:

~~~mermaid
sequenceDiagram
    participant W as Worker/Writer
    participant S as Object storage
    participant V as Validator/Finalizer
    participant C as Downstream

    W->>S: Upload immutable staged partition objects
    V->>S: Read exact object generations
    S-->>V: Bytes + metadata
    V->>V: Hash, records, coverage, business diff
    V->>S: Write final manifest with exact object versions
    V->>S: Conditional publish COMMITTED marker
    C->>S: Discover committed marker
    C->>S: Read manifest and listed object versions
~~~

The **commit marker** is written only after all objects upload and validate cleanly. Downstream must **honor the protocol**: never list staging objects and treat them as a published dataset.

### Preventing Publish Races

If two finalizers race to commit `logicalRunId`:

- Use conditional create / compare-and-swap on the manifest pointer if the storage API supports it, or
- Use a DB ledger enforcing unique keys and transactional status transitions.
- Allow only one run revision to become `COMMITTED`; competing attempts cannot overwrite it.
- When updating the pointer, embed the exact validated object versions/generations.

Never assume all object stores share identical consistency or conditional-write semantics; test your exact provider. On some providers, reading by explicit version/generation is the only sure way to prevent another writer from overwriting a path underneath you.

## 28. Why Must the Marker Be the Final Step?

If the finalizer publishes the marker when only 15 of 16 partition files exist, consumers can read partial data and write corrupted results to downstream databases.

A marker should contain or point to:

~~~json
{
  "logicalRunId": "orders-2026-11-25-v1",
  "manifestVersion": 1,
  "status": "COMMITTED",
  "sourceManifestId": "input-manifest-sha256",
  "outputManifestUri": "manifests/orders-2026-11-25-v1.json",
  "partitionsExpected": 16,
  "partitionsValidated": 16,
  "reconciliation": {
    "missingOccurrences": 0,
    "extraOccurrences": 0,
    "mismatchedBusinessKeys": 0
  }
}
~~~

The schema above is custom-defined. **A marker alone provides insufficient protection** if downstream skips verification or if the output manifest points to overwritable objects.

Standard consumer read flow:

1. Read the `COMMITTED` marker for the logical run/version.
2. Fetch the pinned output manifest.
3. Verify file list, generations, schema, and hashes as required.
4. Read **the exact object versions** declared—never resolve arbitrary latest paths.
5. If any file is missing or its hash differs, halt/quarantine and raise an error; never read a partial fallback.
6. When reprocessing is needed, create a new logical run revision and manifest instead of mutating a committed manifest.

## 29. Restart and Checkpoints: Files Do Not Roll Back with `JobRepository`

When a worker crashes mid-chunk:

~~~text
T0  Worker reads partition-0002
T1  Writes partial staged output
T2  Metadata checkpoint sits at previous chunk
T3  JVM is killed before close/flush
T4  Manager restarts the same logical partition
~~~

Two independent truths exist:

- `JobRepository`/`ExecutionContext` reflects **the checkpoint known to the framework**.
- Storage holds **the physical bytes** of the partial staged file, which may contain uncommitted or buffered fragments.

**Never blindly append from EOF** assuming the file matches the checkpoint. Instead:

- Test `FlatFileItemWriter` restart, `saveState`, and transaction-aware buffering in reality.
- Or write a **new attempt**, replay the partition from the immutable source snapshot, and validate.
- Keep input ranges and transform versions unchanged.
- Never publish files from unsuccessful attempts.
- Clean up old attempts only **after** final publication and retention policies allow.
- When object storage lacks local-file seek/truncate, prefer immutable attempt objects and a publish selector.

A `StepExecution` can finish while a subsequent upload, copy, or manifest write fails; structure the overall job with an independent, idempotently restartable **reconciliation/publish step**.

## 30. Retrying a Partition Must Never Duplicate Output

Suppose Worker A processes partition P, writes 900,000 lines, and dies. Worker B is dispatched to re-run P and writes all 1,000,000 lines cleanly.

**Wrong:** global merge combines outputs A and B, producing 1,900,000 lines.

**Right:** the finalizer knows P is **one logical partition**; it picks **exactly one validated output attempt** (B) and excludes A.

~~~text
Partition P:
  attempt-A → PARTIAL, not selected
  attempt-B → VALIDATED, selected

Global manifest:
  partition P → attempt-B only
~~~

If A is still alive when B starts, that is a separate **worker ownership/fencing** bug; never rely merely on which worker uploads first. Use `JobRepository`/recovery policies/leases where needed to prevent two writers from both claiming authority.

### One Subtle Detail

If output depends on non-deterministic ordering, "now" timestamps, or random IDs generated during processing, attempts A and B can differ even on identical inputs. For reproducible reconciliation, pin **clocks/cutoffs/seeds/`transformVersion`**, or use comparison semantics that do not require byte-equality when business contracts allow.

## 31. Failure Matrix for File Scaling

| Failure window | File state | Metadata possibly visible | Safe action |
| --- | --- | --- | --- |
| Writer fails before chunk commit | Partial staging | Step rollback/retry | Safe tested resume or new attempt |
| Worker dies after some chunk commits | Partial staging | Checkpoint exists | Reconcile state; never publish partial |
| Worker dies before writer close | Buffered bytes may be missing | Step may stay stale `RUNNING` | Reconcile/restart from snapshot |
| Two workers write same path | Interleaved bytes | Two competing executions | Forbid concurrent writers; fenced attempt paths |
| Copy/upload interrupted | Partial or failed object/file | Worker may show `COMPLETED` | Retry upload; verify hash/generation |
| Lost manifest for one partition | Data file may exist | Worker `COMPLETED` | Rebuild manifest via independent validator |
| Manifest checksum mismatch | File violates declaration | Counters still look right | Quarantine; never publish |
| Finalizer dies before commit marker | Staged files complete | Not yet published | Idempotent publish retry |
| Marker committed, reply lost | Published dataset ready | Manager timed out | Read ledger/marker; never mint duplicate revision |
| Input path overwritten mid-run | Inconsistent source snapshot | Workers may still show `COMPLETED` | Fail run; enforce immutable versions |
| Merge includes failed attempt | Extra/duplicate output | Summed step counts diverge | Exact-one-attempt rule |
| Downstream reads before marker | Sees missing files | Job incomplete | Consumer protocol must block |
| Cleanup purges staging early | Missing bytes to validate/restart | Step metadata remains | Enforce retention/recovery policy |
| Downstream DB/outbox commit fails | Files published | Downstream state incomplete | Downstream idempotency and reconciliation |

**Core invariant:** **Never publish a dataset without `PASS` proof covering both the exact source snapshot and the exact output file set.**

## 32. Multi-Threaded Steps and Parallel Steps

In a **multi-threaded step**, multiple chunks run inside one `StepExecution`. Components like `ItemReader`, `ItemWriter`, and `ItemStream` hold mutable state; `@StepScope` scopes per `StepExecution`, **not one instance per chunk thread**.

Risks:

- Reader state contention causing missed or duplicated reads.
- Writers sharing buffers/offsets, interleaving lines.
- Chunk commit order diverging from input order.
- Checkpoints no longer uniquely representing in-flight chunks.
- One error rolling back/retrying part of the work while bytes from another chunk already wrote out.
- File manifests computed before worker threads truly finish.

### A More Controllable Alternative

For large files requiring scale, prefer **file-per-partition** where each worker `StepExecution` owns its own isolated writer, followed by final merging/manifesting. That eliminates shared mutable writers and lets each part be verified independently.

**Never claim partitioning is always faster.** Measure total overhead across sharding, parsing, I/O contention, sorting, merging, and checksumming. A file on a single disk spindle can saturate I/O long before CPU maxes out.

With **parallel steps**, two independent steps writing to the same output path still race; distinct step names do not provide filesystem transaction isolation.

## 33. Compressed Files, Archives, and Post-Decompression Validation

An `orders.csv.gz` file has two content layers:

1. **Physical compressed bytes:** identified by `sizeBytes` and raw SHA-256.
2. **Decompressed/parsed records:** identified by logical count, canonical digest, and business keys.

Two gzip files can decompress to identical records while having different compressed bytes due to compression levels, headers, or implementations. Thus differing raw SHA-256 hashes **do not automatically prove** differing business records.

### Additional Checks Needed

- Verify compression format trailers/checksums when reading to the end of the stream.
- Bound decompressed byte counts to defend against abnormal compression ratios or zip bombs.
- Validate character encodings; never silently substitute replacement characters if business accuracy requires strictness.
- Validate business headers/trailers after decompression.
- CSV parsers must handle quoted multiline records rather than counting physical newlines as records.
- Multi-file archives need an inventory of every entry, blocking duplicate/traversal paths on extraction.
- Never let readers open inputs while files are still being written or uploaded.
- When outputs are re-compressed, hash both raw output bytes and decompressed logical records if required by contract.

### Can Gzip Be Split Parallel by Byte Offset?

Standard gzip streams do not let arbitrary workers start decompressing at random byte offsets while reconstructing valid records. Options:

- Produce **multiple independent gzip shards** before launching partitions.
- Use an indexed/splittable compression format with a matching reader.
- Decompress once under control into staging shards aligned to complete records.
- Adopt a block-oriented/splittable format such as Parquet when contracts and tooling allow.

Never increase concurrency by having workers seek arbitrary byte offsets in a gzip file hoping nothing gets dropped or duplicated.

## 34. Remote Workers and Shared Output Storage

When worker JVMs run across separate machines/containers:

- `file:/tmp/output.csv` on Worker A is **not** the same filesystem as `file:/tmp/output.csv` on Worker B.
- Manager readers/mergers must never assume they can read worker-local paths.
- Shared NFS/SMB introduces its own caching, locking, and failure semantics.
- Object storage introduces its own upload, versioning, and commit-marker semantics.
- Workers must expose outputs via **durable URIs/generations** accessible to the validator.
- When results flow through middleware (such as remote chunking), define message-level deduplication and output ownership explicitly.

**Remote partitioning:** each worker `StepExecution` owns its input range and output path, writing a partition manifest for the manager to aggregate. Never use worker hostnames as unique identities because partitions can run on different JVMs on restart.

**Remote chunking:** the manager reads/splits chunks and workers receive items to process/write. Having every worker append to one shared file risks heavy interleaving/duplication. Either shard outputs by logical work/request ID with deduplication or designate one dedicated writer/merge owner—define the architecture's **atomic input/output unit** explicitly rather than treating every chunk as a partition by default.

### Broker ACK Does Not Prove Output Files Published Properly

A worker can ACK a request after writing but before the finalizer validates/publishes. Broker delivery state and file reconciliation state are **two separate boundaries**. If downstream must see only valid outputs, enforce an independent publication manifest/commit marker.

## 35. Reconciliation Cost at Very Large Data Scale

Hashing, re-parsing, sorting, and merging all consume extra I/O. Never optimize writer speed alone while ignoring **final validation time**.

An approximate model:

\[
T_\text{end-to-end}
=T_\text{ingest}
+T_\text{transform}
+T_\text{reconcile}
+T_\text{publish}
\]

This formula sums sequential stages in a simple pipeline. When stages are **pipelined/overlapped**, total wall-clock time is no longer a simple sum—measure on a real timeline.

### Optimizing in the Right Places

| Technique | Benefit | Caution |
| --- | --- | --- |
| Streaming SHA-256 | O(bytes) work, tiny RAM | Adds an extra I/O pass |
| Inline hashing while writing | Avoids re-reading for initial metrics | Insufficient as an independent validator |
| Partition-level validation | Runs in parallel across shards | Still needs global cross-partition diff |
| External sort/merge | Bounded RAM for huge datasets | Uses temp disk and multi-pass I/O |
| SQL staging + `EXCEPT ALL` | Easy mismatch queries in business schema | Consumes DB temp/sort/hash memory and pool budget |
| Raw + canonical digest | Verifies both file bytes and logical content | Must pin canonical schema |
| Record sampling | Fast early smoke test | Never treated as complete proof |
| Incremental reconciliation | Diffs only changes with trusted lineage | Must handle deletions, replays, and version drift |
| Manifest listing shards | Avoids merging into one giant file | Downstream must support reading multi-shard outputs |
| Properly bounded parallel I/O | Boosts throughput while storage has headroom | Too many readers saturate disk/network |

### Bounded Memory Does Not Mean Bounded Disk

Multi-pass external sorting consumes substantial temporary disk space. Budget space for input/output files, sort spills, retry attempts, and staging retention. If temp disk fills mid-reconciliation, **never publish partial results**.

## 36. Confidence Levels: Sampling, Control Totals, and Full Diffs

Three tiers:

**Level A — Fast screening:** file sizes, file counts, checksums, row counts, min/max, and business totals. Fast at catching common bugs, yet never proves 100% record correctness.

**Level B — Deterministic record verification:** expected vs. actual canonical records via multiset diff, record key/version checks, and aggregate invariants. Suited for financial data, ledgers, or zero-loss/zero-duplicate pipelines.

**Level C — End-to-end business reconciliation:** beyond record diffs, verifies external side effects and confirms downstream datasets consumed the exact published manifest, schema, cutoff, and version, including across retries/restarts.

### How Should Sampling Be Used?

Spot-checking a random percentage of records **alongside complete structural controls** catches schema/mapping drift early. Yet a 1% sample **does not prove** the other 99% are accurate. Never mark `reconciliation=PASS` merely because a sample found no mismatches when the contract demands full proof.

### Does a Full-Dataset Canonical Hash Prove Every Record Is Business-Correct?

A SHA-256 over **sorted, length-framed** canonical records is a strong fingerprint proving two independently built sets match, yet generating **expected** still relies on trusted logic/sources. If expected and actual share the same buggy transformation function, both hashes match while business rules fail. Pair with golden datasets, property tests, and independent business invariants.

## 37. Reconciliation Report: Evidence-Backed Verdict

A self-contained report should state:

~~~json
{
  "reportSchemaVersion": 1,
  "logicalRunId": "orders-2026-11-25-v1",
  "sourceManifestId": "input-manifest-v1",
  "transformVersion": "normalize-orders-v5",
  "state": "PASS",
  "partitionsExpected": 16,
  "partitionsSelected": 16,
  "sourceLogicalRecords": 50000000,
  "acceptedUnique": 49200000,
  "filtered": 400000,
  "duplicatesSuppressed": 300000,
  "rejected": 100000,
  "outputRecordsVerified": 49200000,
  "keyMissing": 0,
  "keyUnexpected": 0,
  "valueMismatch": 0,
  "businessTotalMismatch": 0,
  "outputManifestUri": "manifests/orders-2026-11-25-v1.json"
}
~~~

All numbers are **illustrative**, while the accounting equation ties cleanly:

\[
50{,}000{,}000
=49{,}200{,}000
+400{,}000
+300{,}000
+100{,}000
\]

### Additional Audit Metadata Needed

- UTC timestamps for source snapshot, processing, validation, and publication.
- Tool, library, parser, and canonicalizer versions.
- `JobInstance`/`JobExecution`/`StepExecution` references.
- File URIs + object versions/generations + SHA-256 digests.
- Reconciliation method: full multiset, hash, sampling, and each check's limits.
- Mismatch inventories with URIs, hashes, row counts, and access controls.
- Approvers of any granted exceptions.
- Validation code/version so reports are reproducible.
- Dataset commit marker / immutable manifest pointer upon success.

**The report itself is a protected artifact.** If a report states `PASS` and the output object is overwritten afterward, the proof is invalidated; pin versions or enforce immutable paths.

## 38. Quality Gate: `PASS`, `FAIL`, and Approved Exceptions

A transparent state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PREPARING
    PREPARING --> WRITING: Input snapshot validated
    WRITING --> VALIDATING: Worker outputs closed
    VALIDATING --> RECONCILED: All checks PASS
    VALIDATING --> QUARANTINED: Mismatch / missing file
    RECONCILED --> COMMITTED: Publish marker succeeds
    RECONCILED --> RECONCILED: Publish retry after uncertain result
    QUARANTINED --> VALIDATING: Remediate and revalidate
    COMMITTED --> [*]
~~~

This is an **application-designed** state machine, not a default Spring Batch enum.

### Are Rejects Permitted?

Depends on the domain:

- Strict financial feeds: `rejected=0` or an explicitly approved business rule.
- Analytics ETL: may allow rejects under a threshold with a **complete reject inventory**, alerts, and remediation.
- Data-cleansing batches: may expect a filter rate, while still validating filter rules.
- A missing file or checksum mismatch is almost always a **hard `FAIL`**, never ignored just because the overall reject rate is low.

**Quality thresholds must be locked before the run**, never relaxed after seeing mismatches just to force a `PASS`. Exceptions may be granted with audit trails, blast-radius analysis, sign-off, and a distinct status like `PASS_WITH_APPROVED_EXCEPTIONS` if used by the organization.

### When Publication Fails After Reconciliation Passes

You do not need to reprocess 50 million records just because writing the marker timed out. Inspect the commit marker/ledger state and retry **idempotent publication**. Decouple reconciliation outcomes from publication outcomes to avoid double outputs.

## 39. Operational Metrics and Alerts

| Suggested metric | Purpose |
| --- | --- |
| `file_input_snapshot_mismatch_total` | Source version/hash altered |
| `file_partition_expected_count` | Expected partition count |
| `file_partition_validated_count` | Validated partition outputs |
| `file_partition_failed_count` | Partitions failing validation |
| `file_reconciliation_missing_total` | Missing record occurrences |
| `file_reconciliation_extra_total` | Unexpected record occurrences |
| `file_reconciliation_value_mismatch_total` | Value mismatches |
| `file_reconciliation_rejected_total` | Rejected record count |
| `file_reconciliation_validation_seconds` | Validation duration |
| `file_output_publish_lag_seconds` | Time from close to commit marker |
| `file_output_bytes_verified_total` | Actual bytes hashed/verified |
| `file_merge_read_bytes_total` | Merge I/O volume |
| `file_staging_orphan_count` | Uncleaned partial attempts |
| `file_publication_failures_total` | Commit marker/upload/move errors |
| `batch_job_end_to_end_seconds` | End-to-end pipeline SLA |

These metric names are **schema suggestions**, not automatically emitted by Spring Batch.

### Avoid High Cardinality

`filePath`, `sourceGeneration`, `jobExecutionId`, and `partitionName` grow unboundedly if used as metric labels. Keep metrics aggregated by `job`, `stage`, `status`, and `errorCategory`; store exact paths and IDs in structured logs and reconciliation reports.

### Two Metric Pairs That Must Be Read Together

- `outputRecordsVerified` alongside `sourceLogicalRecords` under accounting rules.
- `validationDuration` alongside `jobEndToEndDuration`.

A job that processes fast yet exceeds the SLA during validation still misses its SLA. A fast job with missing or duplicate records likewise fails.

## 40. Security and Sensitive Data in Reconciliation Reports

Reconciliation can inadvertently scatter **data copies** across many places:

- Staged raw/canonical files.
- Reject files containing raw offending lines.
- Mismatch samples.
- SQL staging tables.
- Hash inventories.
- Debug logs and report attachments.
- Temporary local-disk sort files.
- Archived old attempts.

### Required Policies

- Never log raw PII rows merely to prove a record was missing.
- Use surrogate IDs or pseudonymized keys whenever sufficient.
- Apply ACLs and encryption to staging, reject, and report artifacts.
- Purge/rotate temp files per retention, especially external-sort spills.
- Pin source/output versions and verify integrity before reading.
- Manage signing keys separately if using HMACs/signatures; SHA-256 alone **does not prove a trusted source**.
- Block path traversal, archive extraction traversal, and user-supplied output paths.
- Align cleanup with business/legal retention—never auto-delete failed attempts before investigations finish.

**Hashing does not make data harmless.** Hashes of low-entropy IDs can be reversed via dictionary attacks; never treat hashed business keys as complete anonymization.

## 41. Unit-Testing Reconciliation Invariants

Unit tests should catch bugs without needing a full worker cluster:

1. Accounting equations hold across accepted, filtered, rejected, and deduplicated sets.
2. Equal counts with differing key multisets → `FAIL`.
3. Contract-valid duplicates preserve exact multiplicity.
4. Canonicalizer distinguishes `NULL`, empty strings, delimiters, and Unicode per schema.
5. LF ↔ CRLF or column-formatting changes do not break semantic comparison when permitted by contract.
6. Modifying one canonical payload field changes the digest/field diff.
7. Quoted multiline CSV records parse as single logical records.
8. Range coverage has zero gaps and zero overlaps.
9. One-to-many expected child counts tally accurately.
10. Monetary sums use exact integer minor units or fixed decimal scales.

### JUnit 5 Example: Equal Counts Still Fail

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;

class ReconcileBagTest {

    @Test
    void equalRowCountsDoNotMeanEqualMultisets() {
        List<String> expected =
                List.of("A", "B", "B", "C");
        List<String> actual =
                List.of("A", "B", "C", "C");

        assertEquals(expected.size(), actual.size());
        assertNotEquals(bag(expected), bag(actual));
    }

    private static Map<String, Long> bag(List<String> rows) {
        return rows.stream().collect(
            Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()));
    }
}
~~~

An in-memory `Map` is only for small datasets and unit tests. For tens of millions of rows, use SQL staging or external sorting as in sections 16–17.

## 42. Integration Tests with Spring Batch and Real Storage

An integration test needs an input snapshot, `JobRepository`, readers/writers, and validators; for remote workers, add shared storage and matching middleware.

| Scenario | Assertions |
| --- | --- |
| Small clean file | `PASS`; counts/hashes/key diffs match |
| Quoted multiline CSV | Parser never splits logical records wrongly |
| UTF-8 BOM and CRLF | Header/record counts honor contract |
| Invalid row | Reject inventory records reason; accounting balances |
| Filtered data | Excluded rows are not flagged missing |
| Duplicate input events | `acceptedUnique` and `duplicatesSuppressed` accurate |
| Partition gap | Global validation `FAIL`s |
| Partition overlap | Cross-partition duplicate detection `FAIL`s |
| Two parallel partitions | Separate output paths; zero interleaving |
| Same partition retried | Exactly one validated attempt selected |
| Chunk rollback | Partial staged bytes are never published |
| Writer crash before close | Artifact never marked `VALIDATED` |
| Interrupted storage copy | Output checksum/generation mismatch `FAIL`s |
| Merge missing one file | Partition inventory mismatch `FAIL`s |
| Manifest holds wrong version | Source snapshot mismatch `FAIL`s |
| Object commit marker timeout | Idempotent recovery; no duplicate publish revisions |
| Producer overwrites input mid-run | Fails or stays locked on immutable version |
| Separate worker JVMs | All manifest URIs accessible |
| Reconciliation fails | Zero `COMMITTED` markers emitted |

**Never assert only `StepExecution` `COMPLETED`.** Verify **actual bytes**, logical records, business key/version values, and publication state.

### Avoiding Flaky Tests

Use bounded conditional polling instead of fixed `Thread.sleep(3000)` waits for remote workers. Inject faults at explicit transaction, file-close, upload, and commit-marker hooks rather than relying on random timing.

## 43. Fault Injection: Testing Real Crash Windows

An essential production fault matrix:

~~~mermaid
sequenceDiagram
    participant S as Source snapshot
    participant W as Worker
    participant O as Staging storage
    participant V as Validator
    participant P as Publication ledger/marker
    participant C as Consumer

    S->>W: Immutable input
    W->>O: Write staged partition
    W--xO: Crash before close
    Note over W,O: Partial attempt must be discarded
    W->>O: Retry new attempt
    V->>O: Read and validate
    O-->>V: Exact bytes/version
    V->>P: Commit manifest on PASS
    P-->>C: Visible committed version
~~~

### Critical Fault Injection Points

- Before and after chunk checkpoints.
- Right before writer `close()` and right after writer `close()`.
- Mid-hash or mid-upload.
- After validation, before writing the output manifest.
- After manifest creation, before writing the commit marker.
- Commit marker succeeds, yet worker/finalizer misses the reply.
- Two finalizers racing to publish the same `logicalRunId`.
- Two workers receiving the same logical partition via timeout/ownership bugs.
- Disk full during external sorting.
- Object version altered while consumer is reading.
- Worker killed before flushing logs/metrics.
- Cleanup firing prematurely before reconciliation completes.

Assertions must confirm **zero partial datasets are published**, recovery is idempotent, and the final manifest holds exactly one output per partition.

## 44. Case Study: 50 Million Transactions, 16 Partitions

A system normalizes **50,000,000 transactions** within **60 minutes** from compressed CSVs and emits JSONL shards downstream. Inputs are pinned to an immutable generation. The job runs 16 partitions across 8 worker JVMs.

Minimum ideal source throughput:

\[
R_\text{required}
=\frac{50{,}000{,}000}{60\times60}
\approx 13{,}889\ \mathrm{records/s}
\]

This is the required rate **assuming zero overhead**; real SLAs must also cover extraction/sharding, validation, merging/publishing, retries, and tail latency.

### Input Breakdown

Assumed per business contract:

| Bucket | Count |
| --- | ---: |
| Unique accepted | 49,200,000 |
| Business filtered | 400,000 |
| Duplicate suppressed | 300,000 |
| Rejected | 100,000 |
| **Total input** | **50,000,000** |

Correct one-to-one output for unique accepted is **49,200,000 records**. Looking only at `readCount - writeCount = 800,000` cannot distinguish data loss from valid filtering; the buckets above account for every occurrence.

### Flawed Initial Design

- Input was split on newline byte offsets, slicing several multiline CSV records in half.
- Workers named output files after thread names and occasionally reused paths.
- One partition retry left a partial file, and the merge picked up the old attempt too.
- `JobRepository` marked final steps `COMPLETED`, yet outputs had missing and duplicated records.
- No commit marker existed, so consumers read outputs while merging was still running.

**Root cause:** parallel scaling was implemented before defining source snapshot, publication, and reconciliation contracts.

### Improved Design

1. Lock immutable source generation and source SHA-256.
2. Perform CSV-aware sharding into 16 valid record sources.
3. Give each partition a deterministic identity and isolated output attempt path.
4. Workers write to staging, never publishing directly.
5. Partition validator closes/reads back files and verifies SHA/count/format/record inventory.
6. Global reconciler checks the 50M accounting equation and full key/version multiset diff.
7. Reconcile totals by currency and date, not just one grand total.
8. Finalizer emits the immutable manifest and `COMMITTED` marker last.
9. Consumers read only exact object generations listed in the committed manifest.
10. On crashes/restarts, select only one validated attempt while retaining failed attempts for auditing.

### Hypothetical Benchmarks

| Configuration | Source throughput | Ideal 50M/R time | Reconciliation |
| --- | ---: | ---: | --- |
| 4 workers, serial merge | 9,000 records/s | 92.6 min | Incomplete |
| 8 workers, storage contention | 12,000 records/s | 69.4 min | Discrepancies found |
| 8 workers, safe sharding | 16,200 records/s | 51.4 min | `PASS` before validation time |
| 12 workers, same storage bottleneck | 16,400 records/s | 50.8 min | `PASS`, tiny marginal gain |
| 8 workers, optimized validation/merge | 16,200 records/s | 51.4 min processing | End-to-end `PASS` only if validation/publish fit budget |

Numbers are **hypothetical**, not real Spring Batch benchmarks. Even the last row does not guarantee 60 minutes: validation and publishing must finish within the remaining **8.6 minutes**, or be safely pipelined to cut total wall-clock time.

### Acceptance Criteria

- Source manifest pins an immutable generation.
- All 16 partition outputs valid with zero double-attempts.
- Accounting: 50M = 49.2M + 0.4M + 0.3M + 0.1M.
- Exactly 49.2M output records; key/value multiset diff = 0.
- Reject inventory holds all 100,000 rows with reasons/audit trails.
- Hashes/sizes of every output match and stay untouched after validation.
- `COMMITTED` marker appears only after `PASS`.
- Killing workers mid-chunk, mid-merge, and mid-marker recovers cleanly.
- **Total end-to-end runtime** stays under SLA with headroom for routine faults.

**Lesson:** file scaling succeeds only when **throughput, data correctness, and publication integrity** all meet targets together.

## 45. Runbook When an Output Mismatch Is Detected

When validation `FAIL`s, **never publish the dataset** and never immediately re-run the whole job at random.

**Step 1 — Preserve evidence.** Freeze the source manifest, exact input generation, staged output versions, partition manifests, `JobExecution` IDs, and mismatch report.

**Step 2 — Classify the discrepancy.** Missing file, wrong SHA, parse error, count mismatch, duplicate, missing key, changed value, business total mismatch, or wrong source version?

**Step 3 — Check partition coverage.** Compare expected vs. actual partitions, ranges, and per-partition attempt selections.

**Step 4 — Check retries.** Was a partial attempt merged, did a writer append duplicates, or did a restart read mutated inputs?

**Step 5 — Check the parser.** Inspect CSV quoting/multiline handling, BOM, encoding, gzip boundaries, and null/decimal/timestamp canonicalization.

**Step 6 — Inspect record inventories.** Pull sample missing/extra rows by `(businessKey, version)`, then run a full diff to measure scope.

**Step 7 — Check merge/publish.** Is downstream reading an old manifest/generation, or was a marker published too early?

**Step 8 — Choose remediation.** Fix the partitioner/parser/writer and re-run **only affected logical partitions** when stability is proven, or mint a new run revision if source/transform contracts changed.

**Step 9 — Independently revalidate.** Re-hash staged files, recheck counts, multiset diffs, and business totals—never reuse an "old `PASS`" after modifying artifacts.

**Step 10 — Controlled publish.** Commit the manifest/marker idempotently, notify consumers of the exact version, then clean up orphaned staging per retention rules.

Never force `PASS` on a "small, seemingly acceptable" discrepancy without an approved exception policy.

## 46. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "Job `COMPLETED` means all files are right." | Step status never re-reads output contents. |
| "`readCount = writeCount` means zero lost records." | Missing records can be masked by duplicates. |
| "Matching SHA-256 means business correctness." | Hashes verify bytes, not upstream logic. |
| "Different raw hashes mean different logical data." | Encoding, ordering, or compression changes alter raw bytes for identical records. |
| "Every physical CSV line is one record." | Quoted multiline fields break that assumption. |
| "Splitting `.gz` by byte offsets is as easy as text." | Gzip streams are not arbitrarily splittable. |
| "Differently named partition ranges cannot overlap." | You must verify boundaries and source inventory. |
| "`@StepScope` gives every chunk thread its own writer." | Scope is per `StepExecution`. |
| "Chunk rollback deletes written file bytes." | Files are not natively transactional like JDBC. |
| "Writing to the same path from two JVMs is safe." | Causes interleaving, truncation, and races. |
| "Writer reporting `DONE` means the file flushed/closed." | Must verify lifecycle and storage state. |
| "Atomic renaming of one file publishes the whole dataset." | Multi-file datasets need a commit marker/manifest. |
| "Object storage rename is atomic." | Usually copy+delete; requires a publication protocol. |
| "ETag is always raw content MD5." | False across many providers and multipart uploads. |
| "`EXCEPT` can replace `EXCEPT ALL`." | `EXCEPT` drops multiplicities, hiding duplicate bugs. |
| "XORing row hashes is strong dataset proof." | Duplicate occurrences cancel out under XOR. |
| "Merging all attempts captures all data." | Duplicates partial outputs. |
| "Adding workers always speeds up validation." | Storage/I/O/sorting/DB can saturate. |
| "1% sampling proves 100% accuracy." | Sampling only catches probabilistic errors. |
| "Zero rejects mean clean data." | Could indicate silent filter or parser drops. |
| "Consumers can scan staging directly." | Risks reading partial outputs before the commit marker. |
| "Summing `readCount` across restarts equals unique inputs." | Replays get counted multiple times. |

## 47. Production Readiness Checklist

- [ ] Source manifest exists for an **immutable file/directory snapshot**.
- [ ] Input paths, versions, and generations stay pinned across retries and restarts.
- [ ] Schema, CSV dialect, encoding, compression, and transform version are explicit.
- [ ] Parser handles quoted multiline fields, UTF-8/BOM, and trailers accurately.
- [ ] Accepted/filtered/rejected/dedup rules are mutually exclusive and exhaustive.
- [ ] One-to-one, one-to-many, and aggregation contracts are documented.
- [ ] Business key/version/occurrence identity supports multiset diffing.
- [ ] File SHA-256 and logical canonical comparison are clearly separated.
- [ ] Canonical schema fixes framing, decimal, timezone, and null semantics.
- [ ] `Partitioner` has zero gaps/overlaps and is deterministic across restarts.
- [ ] Each partition writes to its own staged file with no concurrent appends to shared paths.
- [ ] File writer restart/checkpoint behavior verified on real storage.
- [ ] Output attempt identity and policy select **exactly one validated attempt**.
- [ ] Partition manifest is generated **after closing and reading back outputs**.
- [ ] Global gate reconciles expected partition inventory against source snapshot.
- [ ] Counts, business totals, key/value multiset diffs, and reject inventories tie.
- [ ] Validation never relies solely on `StepExecution` counters.
- [ ] Merges have zero missing/duplicate files and explicit ordering rules.
- [ ] Nothing publishes if any critical file/hash/schema/record check `FAIL`s.
- [ ] Local filesystem atomic move used only where provider-supported.
- [ ] Object storage uses immutable artifacts and commit markers/manifest pointers.
- [ ] Publication is idempotent and guards against racing finalizers.
- [ ] Consumers read strictly from exact committed manifest/object generations.
- [ ] Checksum, validation, sorting, and merge costs budgeted inside the **end-to-end SLA**.
- [ ] Cluster-wide budgets defined for temp disk, storage, and connection pools.
- [ ] Retention and cleanup rules defined for partial attempts, rejects, and reports.
- [ ] Logs/metrics never leak PII or emit unbounded high-cardinality labels.
- [ ] Unit tests cover accounting, canonicalization, duplicates, and boundaries.
- [ ] Integration tests cover restarts, rollbacks, crashes, uploads, and merges.
- [ ] Fault injection tests cover before/after close, validation, and commit markers.
- [ ] Mismatch runbook and exception-approval policy documented.
- [ ] Completion recognized only when **outputs are accurate and safely published**.

## 48. Self-Check Questions

**1. Why do matching input and output row counts fail to prove correctness?**

Because one missing record can be masked by one duplicate record. You need a key/version multiset or canonical content diff.

**2. A CSV has quoted fields containing newlines. Why not split on newline bytes?**

Because a single logical record can span multiple physical lines; splitting inside a quoted field corrupts parsing and partition coverage.

**3. When should you compare raw input and output SHA-256 hashes directly?**

When **byte-for-byte equality** is required (such as exact copies). Whenever transformation, compression, or reordering occurs, use canonical record and business reconciliation.

**4. Why isn't an ETag a universal SHA-256 checksum?**

Semantics vary by provider, multipart upload structure, and encryption. Always verify the exact algorithm and byte scope guaranteed.

**5. With 970,000 accepted, 20,000 filtered, and 10,000 rejected, what is the expected input count?**

1,000,000 logical records, assuming the three buckets are disjoint and cover the entire input.

**6. Are two records with the same `order_id` but different `source_version` automatically duplicates?**

Not automatically; they may be two valid event versions. Your identity/deduplication contract decides.

**7. Why is `EXCEPT ALL` more useful than `EXCEPT` when diffing datasets with legitimate duplicates?**

`EXCEPT ALL` preserves multiplicity. Standard `EXCEPT` collapses sets, hiding missing or extra occurrences of the same record.

**8. Why should you not XOR row hashes as whole-dataset proof?**

Because two identical occurrences cancel to zero under XOR, hiding duplicate bugs.

**9. A `StepExecution` is `COMPLETED`, yet the output file truncated during upload. What must the gate do?**

Hash/size/readback checks will `FAIL`; block publication. Re-upload or rebuild the attempt and revalidate against the same source snapshot.

**10. Why keep `attemptId` separate from `partitionName`?**

`partitionName` identifies the logical unit of work; `attemptId` identifies one output-writing attempt. Restarts can produce multiple artifacts, and the finalizer selects one validated attempt.

**11. Does `@StepScope` automatically create one writer per chunk thread?**

No. Scope is per `StepExecution`; multi-threaded chunks can still access the same target bean and require explicit thread safety.

**12. When object storage lacks atomic renames, how do you stop downstream from reading partial datasets?**

Upload immutable objects, validate them, build a final manifest pointing to exact generations, and commit a final marker/pointer; consumers read only once the marker is `COMMITTED`.

**13. Why must the marker be created after job-wide validation?**

If the marker appears while a partition is still missing, consumers can read incomplete data and write bad results downstream.

**14. What happens if a merge includes both partial `attempt-A` and successful `attempt-B`?**

Outputs contain duplicates. Select only one validated attempt per logical partition.

**15. Why must you read back outputs even if the writer reported hashes and counts while writing?**

Writer self-reports do not prove the file was flushed, uploaded, copied, or persisted intact. Independent readback verifies real bytes and records on storage.

**16. If 1% sampling finds zero errors, can you declare `PASS` when the contract requires full reconciliation?**

No. Sampling does not prove the remaining 99%; run full multiset/key comparison as required by the contract.

**17. A 50M-record job has 49.2M accepted, 0.4M filtered, 0.3M duplicates, and 0.1M rejected. Did it lose 0.8M records?**

No, provided every bucket is accounted for per contract and outputs hold all 49.2M unique accepted records. Still verify reject inventory, duplicate reasons, and key-level diffs.

**18. A pipeline finishes processing in 50 minutes, then reconciliation/publishing takes 20 more minutes under a 60-minute SLA. Did it pass?**

No; end-to-end is 70 minutes, breaching the SLA. Optimize the overall pipeline while keeping validation as an unbypassable gate.

**19. A worker crashes after writing 80% of a file and `JobRepository` committed some checkpoints. Can you append from EOF?**

Not automatically. Verify writer/`ItemStream` restart semantics and file offsets—or write a fresh attempt and pick the validated output.

**20. What is the ultimate measure of successful file scaling?**

Data written accurately per source snapshot and transform contract, zero unintended gaps or duplicates, verified checksums/manifests and safe publication, clean restart/reconciliation, and meeting throughput and end-to-end SLAs.

---

**Key takeaway:** Input-output file reconciliation is not merely `readCount = writeCount` or `JobExecution COMPLETED`. Pin **the input snapshot**, account for **every record** across the accepted/filtered/rejected/dedup contract, verify **business keys/versions/multisets and control totals**, and **read back real files** to confirm sizes, hashes, and formats. When scaling across workers, give every partition isolated output attempts; the global validator picks one validated attempt per partition and **publishes the immutable manifest/commit marker only after the entire dataset passes**. Data correctness, safe restarts, and end-to-end SLAs matter just as much as throughput.
