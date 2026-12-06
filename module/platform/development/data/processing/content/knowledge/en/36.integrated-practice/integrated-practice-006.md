# Building a Batch Pipeline with Checkpoints and Error Quarantine

A batch processing pipeline typically reads thousands to millions of records, normalizes, filters, transforms, joins reference data, and writes outputs. With a naive approach, a failure partway through forces rerunning the entire file; worse, if outputs were written before progress was saved, rerunning can create duplicates. Conversely, saving progress before writes succeed risks losing data.

This exercise belongs to the **Integrated Practice** chapter of the **DATA_PROCESSING** module. We will design a batch Java pipeline using **Collections/Stream API** where appropriate, featuring a **durable checkpoint** to resume after failures and a **quarantine** to isolate invalid records. The exercise also connects to memory limits, retries, backpressure, data quality, and reconciliation—principles foundational to streaming and distributed processing.

## 1. Expected Practice Outcomes

Upon completion, learners should be able to:

1. Design a small batch unit of work with bounded row count and byte size.
2. Distinguish **a single record's data error** from **an infrastructure error affecting the whole batch**.
3. Persist valid records to the sink and invalid records to quarantine.
4. Record checkpoints so only durably accepted or quarantined records are considered processed.
5. Restart from a checkpoint and prove no business effects are lost or duplicated.
6. Reconcile rows read, valid rows, error rows, written rows, and confirmed rows.

In this exercise, **the checkpoint is the last source line number processed and committed successfully**, 1-indexed; 0 means no lines committed yet. That is the convention of this example. In Kafka, committed offsets typically represent **the next position to read**; never copy this example's line-number convention blindly to another source system without adapting it.

## 2. Context: Importing Orders from an Immutable CSV File

Suppose a job reads a UTF-8 file where each line has exactly three columns in order:

```text
orderId,region,amountCents
```

The file has no header. To focus on checkpoints/quarantine, the test format uses simple comma separation and **does not support commas or newlines inside quoted fields**. Production CSV pipelines need a standard CSV parser handling quoting/escaping and field-length limits.

Sample `orders.csv`:

```csv
O-001,HN,1200
O-002,HCM,300
O-003,HN,-50
O-004,HCM,700
malformed
O-005,HN,0
```

Business rules for version `csv-v1`:

| Rule | Behavior |
|---|---|
| Exactly three columns | Missing/extra columns → `BAD_FIELD_COUNT` |
| `orderId` has uppercase letters, digits, or `-`, max 32 chars | Normalize to uppercase; invalid format → `INVALID_ORDER_ID` |
| `region` is `HN` or `HCM` | Normalize to uppercase; outside catalog → `UNKNOWN_REGION` |
| `amountCents` is a non-negative `long` integer | Non-numeric → `INVALID_AMOUNT`; negative → `NEGATIVE_AMOUNT` |
| One source line corresponds to one event | Technical key: `(source_id, line_no)` |

Target results:

| Metric | Value | Explanation |
|---|---:|---|
| Source lines | 6 | Includes both valid and invalid lines |
| Valid lines in result table | 4 | Lines 1, 2, 4, 6 |
| Quarantined lines | 2 | Line 3: `NEGATIVE_AMOUNT`; line 5: `BAD_FIELD_COUNT` |
| `HN` region total | 1.200 | Line 1 + line 6 |
| `HCM` region total | 1.000 | Line 2 + line 4 |
| Final checkpoint | 6 | All lines 1–6 durably recorded |

Assuming a max batch size of **3 lines**, the job performs two transactions: batch 1 covers lines 1–3, and batch 2 covers lines 4–6.

## 3. Architecture and Transaction Boundaries

```mermaid
flowchart TD
    A[Immutable source file + checksum] --> B[Bounded reader]
    B --> C[Batch max 3 lines]
    C --> D[Normalize / Validate]
    D -->|Valid| E[accepted_orders]
    D -->|Data error| F[quarantined_rows]
    E --> G[COMMIT together with checkpoint]
    F --> G
    G --> H[batch_progress.last_line]
    H --> I{More lines?}
    I -->|Yes| B
    I -->|Done| J[Reconcile & report]
```

Key principle: **writing valid records, writing error records, and updating the checkpoint must have an explicit commit relationship**. In this exercise, all three live in **one ACID-transactional database**. Each batch executes in a single transaction: either all data changes and the checkpoint commit together, or all roll back together.

An alternative setup storing outputs in a database while keeping checkpoints in an external file or broker **does not naturally share a single transaction**. That requires idempotency keys, dedup tables, transactional outboxes, or equivalent protocols; never claim "exactly once" merely by placing write calls before acknowledgment calls.

### Stable Source Identity

Each import uses a `source_id` identifying **an immutable data version**, such as `orders-2026-11-29-v1`. The program also stores:

- `source_hash`: SHA-256 of the source file staged in an immutable area.
- `parser_version`: version of normalization/validation rules, e.g., `csv-v1`.
- `last_line`: last committed line number, initially 0.

On resume, the program must compare the hash and parser version against the checkpoint metadata. If the source file was replaced or parser rules changed, stop and choose a rerun/migration strategy; **never resume from the same line number on a different source**.

Computing a checksum **before starting** does not prevent concurrent file modification afterward. This exercise assumes the file sits in a read-only staging area or object storage with a pinned version ID; never let another process mutate the file while the job runs.

## 4. Storage Design for Results, Quarantine, and Checkpoints

This example uses PostgreSQL. Minimum three tables:

```sql
CREATE TABLE batch_progress (
    source_id      text PRIMARY KEY,
    source_hash    text NOT NULL,
    parser_version text NOT NULL,
    last_line      bigint NOT NULL DEFAULT 0 CHECK (last_line >= 0),
    updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE accepted_orders (
    source_id    text NOT NULL,
    line_no      bigint NOT NULL CHECK (line_no > 0),
    order_id     text NOT NULL,
    region       text NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0),
    PRIMARY KEY (source_id, line_no)
);

CREATE TABLE quarantined_rows (
    source_id   text NOT NULL,
    line_no     bigint NOT NULL CHECK (line_no > 0),
    reason_code text NOT NULL,
    raw_line    text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_id, line_no)
);
```

Key `(source_id, line_no)` prevents writing the same source line twice. In this problem, each source line is a separate event even if `orderId` repeats. If the business requires each `orderId` to appear at most once across **the entire source**, add business-key duplicate checks and explicit handling rules; never arbitrarily keep one line and drop others.

**Quarantine is still real data.** `raw_line` may contain personal or financial data. This table needs strict read permissions, encryption at rest and in transit, bounded retention, access auditing, and a controlled fix-and-reingest workflow. Never print `raw_line` to logs or emit it to metrics/traces. If storing raw lines is prohibited, store a reference to the protected source object plus the error reason, ensuring reprocessing remains possible.

### Why Data Errors Go to Quarantine While System Errors Roll Back

| Scenario | Classification | Behavior |
|---|---|---|
| Missing columns, invalid region, negative number | Deterministic data error | Write one row to quarantine in the same transaction as the checkpoint |
| Lost database connection, transaction timeout | Transient infrastructure error | Roll back, keep old checkpoint, retry with backoff |
| File read I/O error or file modified | Source/job failure | Abort job, do not confirm uncommitted work |
| Invariant/checkpoint mismatch | Coordination or duplicate-run error | Stop current worker, reload accurate state |
| Logic bug, unexpected `NullPointerException` | Program bug | Fail and roll back; never dump blindly into quarantine |

Catching every `Exception` and classifying it as a "bad row" can silently discard data when the database or code breaks. **Only validation errors with known codes** should route to quarantine automatically.

## 5. Bounded Batch Algorithm

Execution steps for each run:

1. Read source metadata and verify source immutability and checksum.
2. Initialize `batch_progress` if absent, or read the checkpoint from a prior run.
3. Open the source file and scan lines sequentially; skip lines where `line_no <= last_line`.
4. Buffer unprocessed lines into `List<RawRow>` up to `BATCH_SIZE`.
5. For each batch, open a transaction, **lock the checkpoint row**, and verify it still matches the marker the worker read.
6. Parse/validate each line. Insert into `accepted_orders` or `quarantined_rows`. Perform no writes outside the transaction.
7. Update `last_line` to the last line of the batch and `COMMIT`; release the batch and continue only after commit succeeds.
8. At EOF, flush the final batch, then reconcile line counts and business totals.

```mermaid
sequenceDiagram
    participant R as Reader
    participant W as Worker
    participant DB as Database
    R->>W: Batch lines 1..3
    W->>DB: BEGIN + SELECT progress FOR UPDATE
    W->>DB: INSERT accepted lines 1,2
    W->>DB: INSERT quarantine line 3
    W->>DB: UPDATE checkpoint = 3
    W->>DB: COMMIT
    DB-->>W: Durable success
    Note over W: Only now advance to next batch
    R->>W: Batch lines 4..6
    W->>DB: BEGIN + write + checkpoint=6 + COMMIT
```

If the worker dies **before COMMIT**, the database rolls back both target tables and the batch's checkpoint. If it dies **after COMMIT but before receiving the response**, the database state may already be persisted; on restart, the worker **reads the checkpoint back from the database** to decide whether to replay, never trusting a `boolean` from the old process.

## 6. Java 17: Reader, Validation, and Batching

The code below is the processing core using JDK 17 and a `BatchStore` adapter implementing transactions in the next section. Test inputs are bounded: max 8 MiB/file, 1,024 UTF-16 code units per line, and 3 lines/batch. Tune limits after measuring real workloads.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class BatchImport {
    private static final long MAX_FILE_BYTES = 8L * 1024 * 1024;
    private static final int MAX_LINE_CHARS = 1024;
    private static final int BATCH_SIZE = 3;

    public record Job(
            String sourceId,
            String sourceHash,
            String parserVersion) {}

    public record RawRow(long lineNo, String raw) {}

    public record Order(
            String orderId,
            String region,
            long amountCents) {}

    public static final class BadRow extends Exception {
        private final String reasonCode;
        BadRow(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }
        public String reasonCode() { return reasonCode; }
    }

    public interface BatchStore {
        long loadOrCreateCheckpoint(Job job) throws SQLException;
        void commitChunk(
                Job job,
                long expectedPreviousLine,
                List<RawRow> rows) throws SQLException;
    }

    public static Order parse(String raw) throws BadRow {
        String[] columns = raw.split(",", -1);
        if (columns.length != 3) {
            throw new BadRow("BAD_FIELD_COUNT");
        }
        String id = columns[0].trim().toUpperCase(Locale.ROOT);
        String region = columns[1].trim().toUpperCase(Locale.ROOT);

        if (!id.matches("[A-Z0-9-]{1,32}")) {
            throw new BadRow("INVALID_ORDER_ID");
        }
        if (!region.equals("HN") && !region.equals("HCM")) {
            throw new BadRow("UNKNOWN_REGION");
        }

        final long amount;
        try {
            amount = Long.parseLong(columns[2].trim());
        } catch (NumberFormatException ex) {
            throw new BadRow("INVALID_AMOUNT");
        }
        if (amount < 0) {
            throw new BadRow("NEGATIVE_AMOUNT");
        }
        return new Order(id, region, amount);
    }

    // One physical line terminated by LF; accepts CRLF.
    // This CSV example does not support newlines inside quoted fields.
    private static String readLimitedLine(
            BufferedReader reader, int maxChars) throws IOException {
        StringBuilder text = new StringBuilder(128);
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                return normalizedLine(text, maxChars);
            }
            if (text.length() >= maxChars + 1) {
                throw new IOException("LINE_TOO_LONG");
            }
            text.append((char) ch);
        }
        return text.length() == 0 ? null : normalizedLine(text, maxChars);
    }

    private static String normalizedLine(
            StringBuilder text, int maxChars) throws IOException {
        int n = text.length();
        if (n > 0 && text.charAt(n - 1) == '\r') {
            text.setLength(n - 1);
        }
        if (text.length() > maxChars) {
            throw new IOException("LINE_TOO_LONG");
        }
        return text.toString();
    }

    // Confirm the exact snapshot registered in the checkpoint;
    // do not hold the entire file contents in heap.
    private static String sourceSha256(Path input) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
        try (var stream = Files.newInputStream(input)) {
            byte[] buffer = new byte[8192];
            long totalBytes = 0;
            int n;
            while ((n = stream.read(buffer)) != -1) {
                if (n > MAX_FILE_BYTES - totalBytes) {
                    throw new IOException("SOURCE_FILE_TOO_LARGE");
                }
                totalBytes += n;
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void run(
            Path input, Job job, BatchStore store)
            throws IOException, SQLException {
        Objects.requireNonNull(input);
        Objects.requireNonNull(job);
        Objects.requireNonNull(store);

        // File must be an immutable snapshot pre-registered with its hash.
        if (Files.size(input) > MAX_FILE_BYTES) {
            throw new IOException("SOURCE_FILE_TOO_LARGE");
        }
        if (!sourceSha256(input).equalsIgnoreCase(job.sourceHash())) {
            throw new IOException("SOURCE_HASH_MISMATCH");
        }

        long checkpoint = store.loadOrCreateCheckpoint(job);
        long initialCheckpoint = checkpoint;
        long lineNo = 0;
        List<RawRow> chunk = new ArrayList<>(BATCH_SIZE);

        try (BufferedReader reader =
                     Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = readLimitedLine(reader, MAX_LINE_CHARS)) != null) {
                lineNo++;
                if (lineNo <= checkpoint) continue;

                chunk.add(new RawRow(lineNo, line));
                if (chunk.size() == BATCH_SIZE) {
                    store.commitChunk(job, checkpoint, List.copyOf(chunk));
                    checkpoint = lineNo; // Only after commit returns successfully.
                    chunk.clear();
                }
            }
        }

        if (lineNo < initialCheckpoint) {
            throw new IOException("CHECKPOINT_BEYOND_END_OF_FILE");
        }
        if (!chunk.isEmpty()) {
            store.commitChunk(job, checkpoint, List.copyOf(chunk));
        }
    }
}
```

**Reader limitations:** the example computes SHA-256 in a full sequential pass before reopening the file for processing. This catches hash mismatches against the registered snapshot, yet still requires an **immutable source snapshot** to avoid modifications between the two reads. For compressed inputs, add decompressed byte limits and parser bounds. `readLimitedLine` bounds length in Java UTF-16 char units; real CSV needs a parser supporting quotes and size limits inside the parser itself.

Here the reader opens the file from the start and skips checkpointed lines. That is simple, though late resumes still spend `O(last_line)` scanning skipped rows. For huge files, store **byte offsets at record boundaries** or immutable chunk manifests; verify the offset belongs to the same source version and never splits a UTF-8 character or multiline CSV record.

`List.copyOf(chunk)` creates an unmodifiable list passed to the store; each batch has a small, bounded element count. This defensive copy preserves ownership during commit. If the store always executes synchronously without retaining references, another strategy may be used after benchmarking, provided the list is never cleared before the transaction finishes.

## 7. JDBC and PostgreSQL: Committing Data, Quarantine, and Checkpoint Together

The adapter below demonstrates the core principle: **one transaction per batch**. For clarity, SQL sits inline in the code; real applications should separate connection configuration, migrations, retries, and metrics.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;

public final class JdbcBatchStore implements BatchImport.BatchStore {
    private final DataSource dataSource;

    public JdbcBatchStore(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    @Override
    public long loadOrCreateCheckpoint(BatchImport.Job job)
            throws SQLException {
        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                try (PreparedStatement init = db.prepareStatement(
                        "INSERT INTO batch_progress " +
                        "(source_id, source_hash, parser_version, last_line) " +
                        "VALUES (?, ?, ?, 0) " +
                        "ON CONFLICT (source_id) DO NOTHING")) {
                    init.setString(1, job.sourceId());
                    init.setString(2, job.sourceHash());
                    init.setString(3, job.parserVersion());
                    init.executeUpdate();
                }
                long checkpoint = readCheckpoint(db, job, false);
                db.commit();
                return checkpoint;
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }

    private static long readCheckpoint(
            Connection db, BatchImport.Job job, boolean lock)
            throws SQLException {
        String sql = "SELECT source_hash, parser_version, last_line " +
                "FROM batch_progress WHERE source_id = ?" +
                (lock ? " FOR UPDATE" : "");

        try (PreparedStatement stmt = db.prepareStatement(sql)) {
            stmt.setString(1, job.sourceId());
            try (ResultSet rs = stmt.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("Missing checkpoint");
                }
                if (!job.sourceHash().equals(rs.getString("source_hash"))
                        || !job.parserVersion().equals(
                                rs.getString("parser_version"))) {
                    throw new IllegalStateException(
                            "Source or parser version changed");
                }
                return rs.getLong("last_line");
            }
        }
    }

    @Override
    public void commitChunk(
            BatchImport.Job job, long expectedPreviousLine,
            List<BatchImport.RawRow> rows) throws SQLException {
        if (rows.isEmpty()) return;

        long nextLine = expectedPreviousLine;
        for (var row : rows) {
            if (row.lineNo() != ++nextLine) {
                throw new IllegalArgumentException("Non-contiguous chunk");
            }
        }

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                // Prevent two workers from advancing the same source concurrently.
                long stored = readCheckpoint(db, job, true);
                if (stored != expectedPreviousLine) {
                    throw new IllegalStateException("Stale checkpoint");
                }

                try (PreparedStatement accepted = db.prepareStatement(
                        "INSERT INTO accepted_orders " +
                        "(source_id, line_no, order_id, region, amount_cents) " +
                        "VALUES (?, ?, ?, ?, ?) " +
                        "ON CONFLICT (source_id, line_no) DO NOTHING");
                     PreparedStatement quarantined = db.prepareStatement(
                        "INSERT INTO quarantined_rows " +
                        "(source_id, line_no, reason_code, raw_line) " +
                        "VALUES (?, ?, ?, ?) " +
                        "ON CONFLICT (source_id, line_no) DO NOTHING")) {

                    for (var row : rows) {
                        try {
                            BatchImport.Order order =
                                    BatchImport.parse(row.raw());
                            accepted.setString(1, job.sourceId());
                            accepted.setLong(2, row.lineNo());
                            accepted.setString(3, order.orderId());
                            accepted.setString(4, order.region());
                            accepted.setLong(5, order.amountCents());
                            accepted.executeUpdate();
                        } catch (BatchImport.BadRow validation) {
                            quarantined.setString(1, job.sourceId());
                            quarantined.setLong(2, row.lineNo());
                            quarantined.setString(3, validation.reasonCode());
                            quarantined.setString(4, row.raw());
                            quarantined.executeUpdate();
                        }
                    }
                }

                try (PreparedStatement progress = db.prepareStatement(
                        "UPDATE batch_progress SET last_line = ?, " +
                        "updated_at = now() " +
                        "WHERE source_id = ? AND last_line = ?")) {
                    progress.setLong(1, nextLine);
                    progress.setString(2, job.sourceId());
                    progress.setLong(3, expectedPreviousLine);
                    if (progress.executeUpdate() != 1) {
                        throw new IllegalStateException("Progress conflict");
                    }
                }
                db.commit();
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }
}
```

This code expects an externally configured `DataSource` and the three SQL tables created above. An application runner creates `Job(sourceId, sourceHash, "csv-v1")` and `JdbcBatchStore(dataSource)`, then calls `BatchImport.run(path, job, store)`.

To determine `sourceHash`, compute SHA-256 with `MessageDigest` when staging the file into immutable storage and store it with the job metadata. On restart, recompute/compare the snapshot hash or verify the immutable object-storage version ID **before** resuming. Never generate a new `source_id` on each retry of the same source.

**Key details:**

- `SELECT ... FOR UPDATE` locks the progress row inside the transaction. If two workers run the same `source_id`, the second checks the latest checkpoint after acquiring the lock and aborts if stale.
- `ON CONFLICT DO NOTHING` is a defensive guard on technical keys; primary correctness rests on **immutable source + single transaction + locked checkpoint**. If you must detect inconsistent data on key collisions, inspect contents and throw instead of ignoring.
- Failed `COMMIT` or connection drops right at commit leave an **indeterminate outcome from the client's view**. Never assume the transaction rolled back; on restart, read the durable checkpoint and inspect state.
- A run failing with `SQLException` **must never put those rows into quarantine**. The whole batch rolls back, preserving retryability.
- Validation error codes must be stable and controlled. Never dump stack traces, full exceptions, or sensitive data into logs; store `raw_line` only in access-controlled quarantine.
- This illustrative JDBC code omits query timeouts, connection pooling, metrics, cancellation, lock management, and backoff retries—all required in production.

**Atomicity scope limit:** here all three tables reside in one database. If outputs also send emails, HTTP requests, broker messages, or external files, those side effects **are outside the JDBC transaction**. Use an outbox or idempotency-key-enabled APIs where needed, and test failure windows between systems.

## 8. Tracking Progress and Reconciling with SQL

After processing the sample file, run these queries to inspect state:

```sql
-- Checkpoint for an immutable source.
SELECT source_id, source_hash, parser_version, last_line
FROM batch_progress
WHERE source_id = :source_id;

-- Valid records by region.
SELECT region, COUNT(*) AS row_count,
       SUM(amount_cents) AS total_amount_cents
FROM accepted_orders
WHERE source_id = :source_id
GROUP BY region
ORDER BY region;

-- Quarantined records, retrieving only safe metadata.
SELECT line_no, reason_code
FROM quarantined_rows
WHERE source_id = :source_id
ORDER BY line_no;

-- Row counts recorded across both branches.
SELECT
    (SELECT COUNT(*) FROM accepted_orders
     WHERE source_id = :source_id) AS valid_rows,
    (SELECT COUNT(*) FROM quarantined_rows
     WHERE source_id = :source_id) AS quarantined_rows;
```

`:source_id` placeholders are illustrative; in JDBC `PreparedStatement`, use `?` and bind parameters. Never concatenate source identifiers into SQL strings.

With the sample file, final state is:

```text
batch_progress.last_line = 6

accepted_orders  = 4
quarantined_rows = 2

quarantine:
  line 3 -> NEGATIVE_AMOUNT
  line 5 -> BAD_FIELD_COUNT

aggregate:
  HN  -> 1200
  HCM -> 1000
```

Row-count invariant after completing the source:

\[
\text{validRows} + \text{quarantinedRows}
= \text{lastLine} = 6
\]

For an empty file, all counts are 0. This invariant holds here because **each line is classified exactly once** and no line is intentionally excluded from both branches. In pipelines with a `filter` step that excludes rule-valid rows, add `filteredRows` or another processed status to reconcile:

\[
\text{inputRows} =
\text{acceptedRows} + \text{quarantinedRows} + \text{filteredRows}
\]

In real deployments, verify **row-identity completeness** as well, not just total counts. Two tables might accidentally both contain `(source_id, line_no)` while missing another line, yielding the same sum. Use a single status table enforcing one status per row, or run queries detecting duplicate/missing IDs, backed by constraints and tests.

## 9. Testing Failures Between Output Writes and Checkpointing

To prove checkpoints work, **inject faults** at transaction boundaries and restart with a fresh worker. Reading logs saying "Wrote 3 records" is insufficient.

### Mandatory Fault Matrix

| Fault point | Durable state after failure | Expected behavior on restart |
|---|---|---|
| Before opening first transaction | No outputs, checkpoint 0 | Read again from line 1 |
| After inserting lines 1–3, **before COMMIT** | Transaction rolls back; checkpoint still 0 | Reprocess 1–3, leaving no orphan records |
| **After COMMIT of batch 1**, before worker receives ACK | Lines 1–3 and checkpoint 3 durable | Read checkpoint 3 and start from line 4 |
| Mid-write of batch 2, before COMMIT | Batch 1 committed, batch 2 rolled back; checkpoint 3 | Rerun lines 4–6 |
| After COMMIT of batch 2 | All results and checkpoint 6 durable | Rerun becomes a no-op |
| Connection error receiving COMMIT response | Client unsure whether commit succeeded | Query latest checkpoint state, then decide replay |
| Two workers concurrently processing same source | Only one worker advances checkpoint | Second hits stale checkpoint and stops/reloads |
| Parser rejects invalid line | Quarantine committed with checkpoint | Bad row neither stalls job nor loses evidence |

For batch 1, a valid transaction **must never** expose a committed state having `accepted_orders` without `quarantined_rows` or without the updated checkpoint. Integration tests should query from a **separate connection** after process termination to verify true durability.

### Placing Fault Points Precisely

Do not inject failures using `Thread.sleep()` hoping the process stops at the right instant. Add **test-only fault hooks** at exact points:

```text
BEFORE_TRANSACTION
AFTER_FIRST_INSERT
AFTER_ALL_INSERTS_BEFORE_CHECKPOINT
AFTER_CHECKPOINT_UPDATE_BEFORE_COMMIT
AFTER_DATABASE_COMMIT_BEFORE_RETURN
```

Hooks live inside the transaction adapter; tests can throw exceptions, close connections, or terminate the process at exact points. Throwing an exception inside the JVM triggers the `catch` rollback path, which tests logic; to test **real crashes**, spawn a child process, kill it, and inspect the database independently. Include lost-commit-ACK cases too, because then commit status cannot be inferred from the exception.

## 10. Java Test Suite for Parser and Reconciliation

JUnit 5 example verifying classification correctness. This is sample code for a test project; the exercise does not execute a live test suite in this environment.

```java
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BatchImportTest {
    @Test
    void acceptsValidRowsAndNormalizesIdentifiers() throws Exception {
        BatchImport.Order a = BatchImport.parse("o-001,hn,1200");
        assertEquals("O-001", a.orderId());
        assertEquals("HN", a.region());
        assertEquals(1200, a.amountCents());

        BatchImport.Order zero = BatchImport.parse("O-005,HN,0");
        assertEquals(0, zero.amountCents());
    }

    @Test
    void classifiesOnlyKnownDataErrorsAsBadRows() {
        BatchImport.BadRow negative = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("O-003,HN,-50"));
        assertEquals("NEGATIVE_AMOUNT", negative.reasonCode());

        BatchImport.BadRow malformed = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("malformed"));
        assertEquals("BAD_FIELD_COUNT", malformed.reasonCode());

        BatchImport.BadRow badRegion = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("O-004,UNKNOWN,5"));
        assertEquals("UNKNOWN_REGION", badRegion.reasonCode());
    }

    @Test
    void exampleCountsAndRevenueMatchExpectations() throws Exception {
        List<String> lines = List.of(
                "O-001,HN,1200",
                "O-002,HCM,300",
                "O-003,HN,-50",
                "O-004,HCM,700",
                "malformed",
                "O-005,HN,0");

        long valid = 0;
        long invalid = 0;
        long hn = 0;
        long hcm = 0;
        for (String line : lines) {
            try {
                var order = BatchImport.parse(line);
                valid++;
                if (order.region().equals("HN")) hn += order.amountCents();
                if (order.region().equals("HCM")) hcm += order.amountCents();
            } catch (BatchImport.BadRow expected) {
                invalid++;
            }
        }

        assertEquals(4, valid);
        assertEquals(2, invalid);
        assertEquals(1200, hn);
        assertEquals(1000, hcm);
        assertEquals(6, valid + invalid);
    }
}
```

**Scope of these unit tests:** they verify the parser and expected counts, **not** transactions or restartability. Full verification requires integration tests against PostgreSQL and a fault-injection harness confirming that checkpoints and both data branches share the same commit boundary.

### Recommended Integration Test Scenarios

1. Create a clean test database, apply the schema, and prepare the immutable sample file with its hash.
2. Run the pipeline with `BATCH_SIZE=3` and fault hook `AFTER_DATABASE_COMMIT_BEFORE_RETURN` on batch 1. Verify from a separate connection: checkpoint is 3, accepted has 2 rows, quarantine has 1 row.
3. Start a new worker with the **same source ID/hash/parser version** and run to EOF. Verify checkpoint 6, accepted 4, quarantine 2, and exact totals.
4. Run a third time. Verify all results, counts, and checkpoint remain **unchanged**.
5. Inject a failure at `AFTER_ALL_INSERTS_BEFORE_CHECKPOINT` in batch 2. Verify batch 2 inserts do not appear after rollback; restarting recovers cleanly.
6. Modify the source file while keeping the same source ID: the job must reject due to hash/version mismatch rather than silently skipping checkpointed lines.
7. Run two workers on the same source to cause checkpoint contention. Confirm no skewed progress and no duplicate effects.

A "test pass" condition must check state **after restart** and **after one more rerun**, not merely that the worker exited when faulted.

## 11. Safe Operations: Batch Size, Retries, and Observability

Pick initial batch sizes empirically—such as 500–2,000 records for real workloads—and measure transaction duration, peak memory, throughput, connection count, checkpoint lag, and replay cost. Size 3 here only simplifies fault placement and reconciliation.

| Component | Limit/mechanism | Rationale |
|---|---|---|
| Reader | Byte/file limits, chars/line, strict parser | Prevents OOM on malformed inputs |
| Batch buffer | Max rows/bytes | Avoids holding whole files in RAM |
| Database write | Transaction timeout, connection pool, tuned batch | Prevents long locks and burst load |
| Retry | Max attempts, exponential backoff + jitter | Prevents retry storms on sink outages |
| Quarantine | Access control, TTL, per-tenant quota, access audit | Protects bad data and caps storage cost |
| Checkpoint | Row locking and compare-and-set | Prevents two workers advancing one source |
| Observability | Log error codes, typed metrics, stage traces | Enables diagnosis without leaking payloads |

If a source emits sustained invalid records, quarantine can grow rapidly. Set quotas, alerts, and policies to pause/quarantine the file or job past a threshold; never ignore bad rows while silently advancing progress.

### Monitoring Signal Names and Semantics

| Signal | Definition | Alert suggestion |
|---|---|---|
| `batch_input_rows_total` | Rows worker attempted to read; may re-increment on retry | Abnormal throughput drop |
| `batch_committed_rows_total` | Committed batch rows recorded by instrumentation | Prolonged mismatch vs. DB reconciliation |
| `batch_quarantined_rows_total` | Error rows by code under defined counting policy | Error rate exceeds threshold |
| `batch_checkpoint_line` | Current durable checkpoint for a source | Stalled while input remains |
| `batch_commit_duration_seconds` | Histogram of transaction duration | Rising p95/p99 |
| `batch_retry_total` | Retries caused by transient failures | Retry burst |

Do not put `source_id`, `order_id`, or per-row `line_no` in metric labels if values are unbounded; use approved low-cardinality labels like `pipeline`, `stage`, `outcome`, and `reason_code`. Logs may contain `source_id` and line numbers under proper access controls, while avoiding logging `raw_line`.

When tracing, create spans by **batch or stage** (`read`, `validate`, `write`, `checkpoint`), not necessarily per line. On retries, keep the same `run_id` for the logical work and generate a new `attempt_id`, aiding investigation without altering dedup keys.

### Moving from This Exercise to Streaming/Distributed Processing

The file pipeline here has fixed line order. When moving to Kafka/streaming:

- Checkpoints are typically offsets **per partition**; progress advances only across contiguous durably resolved records. Parallel processing may finish out of order.
- Quarantine (or DLQ) needs a stable event identifier and durable write policy before advancing progress; DLQs themselves risk duplicates on retry.
- With joins/windows, besides offsets there are **state**, watermarks, and late-arriving data. State recovery must stay consistent with published outputs.
- Multiple workers need partition ownership, fencing, or compare-and-set checkpoints to prevent stale workers from writing late.
- When sink, DLQ, and checkpoints live in separate systems, JDBC transactions no longer cover all of them. Redesign commit conditions and end-to-end idempotency accordingly.

These differences do not alter the fundamental rule: **progress must reflect durably processed outcomes under an explicit contract**, and replays must be able to recognize already-completed effects.

## 12. Extension Exercises

After completing the baseline version, upgrade the pipeline progressively:

1. **Valid filtering step:** exclude orders with `amountCents=0` by business rule while recording a `filtered` status to reconcile all lines.
2. **Catalog join:** add a region or product reference table, define what happens when join keys are absent, and distinguish data errors from dimension service failures.
3. **Business duplicate check:** two distinct lines share `orderId` with different amounts; define selection, rejection, or quarantine policies and test them.
4. **External quarantine:** route raw error rows to a controlled external store. Design an outbox/dedup mechanism so error records are not lost on crashes between DB commit and quarantine delivery.
5. **Fast resume:** persist byte offsets or chunk manifests to avoid rescanning old lines, ensuring offsets bind to source version and parser record boundaries.
6. **Multi-file jobs:** track checkpoints per source, aggregate reports once all files complete, and define reconciliation policies when one file fails.

**Practice completion criteria:** the first run yields 4 valid rows, 2 quarantined rows, totals `HN=1200` and `HCM=1000`, checkpoint 6; across all crash points and restarts, final results match; mismatched source/parser refuses resume; infrastructure failures never become data errors; buffers and quarantine enforce resource limits; logs and metrics enable root-cause diagnosis without exposing sensitive contents.
