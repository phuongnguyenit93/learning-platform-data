# Reconciling Data Across Multi-Part Extractions in JDBC

In the **Large-scale Queries** chapter, extracting a table with millions of records should generally not be done by opening a `ResultSet` once and keeping everything in a `List`. Applications typically split the data into multiple **parts (partitions/chunks/pages)**, write them to files or push them to another system, and then reassemble them.

The hard question is: **how do you know no rows were lost, no rows were duplicated, no content was corrupted, and all parts reflect the same data state?** Merely seeing every `executeQuery()` call succeed or verifying every output file exists does not prove the final dataset is accurate.

With **JDBC**, we use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and transactions to run parameterized SQL, stream rows, establish consistency boundaries, and record reconciliation evidence. This lesson focuses on the **end-to-end reconciliation workflow**: designing partitions, capturing data boundaries, verifying row counts and checksums, managing manifests, recovering after failures, and validating at the destination.

## 1. What must "reconciliation" prove?

A data export run typically needs to satisfy several independent properties:

| Property | Question to answer | Typical verification method |
| --- | --- | --- |
| **Completeness** | Were any rows in the requested scope missed? | Count source rows in the same snapshot and compare total exported rows |
| **Uniqueness** | Was any row exported twice? | Stable identifier keys, non-overlapping partition boundaries, duplicate-key checks |
| **Consistency** | Do all parts reflect the same DB state? | Consistent snapshot/transaction or frozen/versioned data mechanism |
| **Content integrity** | Were file bytes altered, truncated, or mis-encoded? | Checksums computed over actual file bytes compared against the manifest |
| **Recoverability** | If the process dies on part 8, can it resume safely? | Temp files, durable checkpoints, run/part IDs, pre-retry verification |
| **Auditability** | Can we trace what data came from where and under which rules? | Manifest storing query/version, parameters, watermarks, ranges, counts, hashes |
| **Business correctness** | Do exported values satisfy rules, schema, and timezones? | Sum amounts, status totals, constraints, or identifier reconciliation |

**No single check replaces all the others.** For example, total exported row count can match source row count while **missing one row and duplicating another**. A valid file hash proves file bytes match the manifest, yet if the manifest was generated from incomplete data, the hash still passes.

### Example of a missing-plus-duplicate match in row count

~~~text
Source: [10, 20, 30, 40, 50]
Target: [10, 20, 20, 40, 50]

Source COUNT = 5
Target COUNT = 5  ← equal
Yet id=30 is missing, and id=20 is duplicated.
~~~

Therefore, combine **COUNT + unique keys + non-overlapping part boundaries + content checks**.

## 2. Choosing keys and partition boundaries

Assume a source table (for example, PostgreSQL or MySQL):

~~~sql
CREATE TABLE source_orders (
    id BIGINT PRIMARY KEY CHECK (id > 0),
    status VARCHAR(30) NOT NULL,
    total_cents BIGINT NOT NULL
);
~~~

`id` is a **unique, immutable, ordered** primary key. That makes it a strong candidate for keyset pagination.

### Two common partitioning approaches

**A. Partitioning by fixed key ranges**

~~~text
Part 1:  1 <= id < 1001
Part 2:  1001 <= id < 2001
Part 3:  2001 <= id < 3001
...
~~~

SQL:

~~~sql
SELECT id, status, total_cents
FROM source_orders
WHERE id >= ? AND id < ?
ORDER BY id;
~~~

**Half-open** intervals `[low, high)` define unambiguous boundaries; a value equal to `high` belongs to the next part. Requirement: cover the entire target key domain without overlaps or gaps.

**B. Keyset pagination from the last exported key**

~~~sql
SELECT id, status, total_cents
FROM source_orders
WHERE id > ? AND id <= ?
ORDER BY id
LIMIT ?;
~~~

In this example, `LIMIT ?` is familiar **PostgreSQL/MySQL** syntax, not portable across every DBMS. Other systems use `FETCH FIRST ... ROWS ONLY` or equivalent. Always parameterize values and verify driver/DBMS syntax.

The parameters are:

1. `lastId` — last ID exported in the prior part; initially 0 when keys are strictly positive.
2. `upperId` — upper bound of the export run, chosen at start of process.
3. `pageSize` — maximum rows per part.

After each part, advance `lastId` only to the **highest ID actually exported successfully**. Never increment by `lastId + pageSize` because IDs can have gaps.

### Why is `OFFSET` prone to skew when the source mutates?

Example:

~~~sql
SELECT id, status
FROM source_orders
ORDER BY id
LIMIT 100 OFFSET 200;
~~~

If new records are inserted or old ones deleted between page reads, **row positions shift**. That can cause duplicates or omissions across parts. At large offsets, the DBMS may also have to skip many rows, raising cost.

Keyset over a unique key is typically more stable and efficient, **yet does not solve all consistency issues by itself**. If older rows are updated/deleted or new IDs are inserted inside already-scanned ranges, you still need snapshots or a matching data strategy.

### What if ordering is time-based?

`ORDER BY created_at` can have multiple rows with the same timestamp. A cursor storing only timestamp is insufficient:

~~~sql
-- Stable order when created_at may contain ties:
SELECT id, created_at, status
FROM source_orders
WHERE created_at > ?
   OR (created_at = ? AND id > ?)
ORDER BY created_at, id
LIMIT ?;
~~~

Store the **cursor pair `(created_at, id)`** and include the unique tie-breaker key. If `created_at` can be updated, records can change positions across parts; preventing misses/duplicates requires snapshots or versioning strategies.

## 3. What a `MAX(id)` watermark solves and does not solve

One way to cap an export run is reading the maximum ID at the start:

~~~sql
SELECT COALESCE(MAX(id), 0) AS upper_id
FROM source_orders;
~~~

Then always query `id <= upper_id`. This keeps **most new records with growing IDs above the ceiling** out of the active run.

However, an ID watermark **is not a snapshot**:

- Another transaction may `UPDATE` row `id=100` after part 1 finishes; later parts may read the new state of other rows.
- An unexported row `id=200` may be `DELETE`d before the export reaches it.
- New records may be inserted with IDs **less than or equal to `upper_id`**, e.g., backfills or pre-allocated IDs that commit late.
- A transaction uncommitted when `MAX(id)` ran may commit afterward, introducing changes the ID cap does not exclude.
- If keys are reused or mutated, cursor logic can skip or duplicate data.

**Conclusion:** `MAX(id)` is a key-value *fence*, **not proof that all parts saw the exact same source state**.

## 4. Holding a consistent snapshot across multiple parts

In many MVCC DBMSs, setting the right transaction isolation lets multiple `SELECT` queries on **the same `Connection`, inside the same transaction** observe one consistent snapshot.

Conceptual example with **PostgreSQL**:

~~~java
try (Connection conn = dataSource.getConnection()) {
    // Configure before the transaction's first SQL statement.
    conn.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ
    );
    conn.setReadOnly(true);
    conn.setAutoCommit(false);

    try {
        long upperId = readUpperId(conn);
        long expectedCount = countRowsWithinFence(conn, upperId);

        exportPagesOnSameConnection(conn, upperId);

        // Read-only: rollback to end the transaction/snapshot.
        conn.rollback();
    } catch (SQLException | RuntimeException failure) {
        try {
            conn.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This is a **transaction-control sketch**. Production code must restore `autoCommit`/`readOnly`/isolation before returning the connection to the pool once the transaction ends safely, and handle file read/write errors.

In PostgreSQL, `REPEATABLE READ` uses a consistent snapshot across reads inside one transaction per PostgreSQL's MVCC semantics. `Connection.setReadOnly(true)` signals read-only intent; never treat it as a substitute for SQL permissions.

**Do not generalize this rule across all DBMSs:** JDBC defines isolation constants, yet snapshot behavior and holding it across statements/transactions differ by DBMS, storage engine, and driver. When consistency is mandatory, verify exact behavior on the source system.

### Trade-offs of long snapshot transactions

A transaction reading millions of rows for minutes or hours can:

- Retain old row versions or impede MVCC/vacuum cleanup depending on the DBMS.
- Consume connection, cursor, server memory, and admin resources.
- Hit timeouts, network glitches, server restarts, or transaction limits.
- Scale poorly in parallel because **independent connections do not automatically share one snapshot**.

If multiple workers/connections must export in parallel from the exact same snapshot, use a **DBMS-supported mechanism** to share/export snapshots, or read from a frozen/versioned dataset. Standard JDBC **has no portable API** to "pin the same snapshot across multiple connections."

### When holding a long transaction is not viable

Consider:

1. **Snapshot/staging tables:** materialize the target key list and data version for the export run, then partition from that frozen set.
2. **Business version/snapshot IDs:** query against a pre-designed immutable dataset version.
3. **Consistent bulk export/backup** using DBMS tools, then split into parts at the storage layer.
4. **Initial snapshot + CDC** (change data capture) to capture ongoing changes and align to a log offset.

A single `updated_at <= watermark` column is usually **insufficient** to capture deletes, late-committed updates, or clock skew. If an export must reflect an exact point-in-time state, document explicitly how those cases are handled.

## 5. Designing a reconciliation manifest for each export run

A **manifest** is a durable description of an extraction run. Every exported part should record enough information for independent verification and recovery.

Illustrative example:

~~~json
{
  "run_id": "orders-2026-11-17-001",
  "source": "source_orders",
  "query_version": "v3",
  "schema_version": "2026-11",
  "isolation": "PostgreSQL REPEATABLE READ, one connection",
  "upper_id": 80250,
  "source_row_count": 78542,
  "parts": [
    {
      "part": 1,
      "file": "part-00001.csv",
      "first_id": 1,
      "last_id": 500,
      "rows": 500,
      "bytes": 18320,
      "sha256": "..."
    },
    {
      "part": 2,
      "file": "part-00002.csv",
      "first_id": 501,
      "last_id": 1002,
      "rows": 500,
      "bytes": 18604,
      "sha256": "..."
    }
  ],
  "status": "IN_PROGRESS"
}
~~~

Values and filenames above are **illustrative only**; `parts` is incomplete, so `status` is `IN_PROGRESS` and must not be treated as a finalized manifest. The final manifest must record all parts and verification results before publishing `COMPLETE`.

### Fields worth storing

| Group | Key fields | Reason |
| --- | --- | --- |
| Identity | `run_id`, `part_id`, query/schema version | Distinguishes runs and data formats |
| Source scope | Table, filter params, tenant, watermark, isolation/snapshot | Records exactly what was extracted |
| Partitioning | `first_id`, `last_id`, `low/high`, or start/end cursors | Detects overlaps/gaps and enables resuming |
| Counts | Per-part `rows`, total, `source_row_count` | Completeness reconciliation |
| Content | `sha256` and byte size of each file | Detects corrupt, truncated, or altered files |
| Operations | `STARTED`/`STAGED`/`VERIFIED`/`COMPLETE`, timestamps, errors | Recovery after process crashes |
| Formatting | UTF-8 charset, CSV quoting, timezone, decimal format, null policy | Ensures accurate parsing and comparison |

Never store database passwords, tokens, or sensitive secrets inside manifests. If a manifest contains business IDs or private paths, apply access controls and encryption proportional to sensitivity.

### Two distinct types of checksums

- **File checksum:** SHA-256 computed over the **actual bytes written** to CSV/Parquet/...; detects file tampering, corruption, or truncated transfers.
- **Logical row checksum:** normalizes each field per schema, orders rows by key, and hashes with a fixed canonical rule; compares source and target even when file formats differ.

Do not confuse them. Two CSV files containing identical data with different escaping, line endings, or row order have different SHA-256 hashes. Conversely, a valid file checksum **does not prove all source rows were included**.

### Canonical logical hashing must be defined upfront

If you need a logical hash from JDBC into another target system, specify exact rules:

- Sort by unique key; identical row sets in different orders yield different hashes.
- Distinguish `NULL` from empty string, zero, and the literal string `"null"`.
- For each field, encode **type tag + null marker + byte length + payload bytes**, avoiding ambiguous concatenation (like `"ab"+"c"` vs. `"a"+"bc"`).
- Pin charset such as UTF-8, plus Unicode normalization if business rules require it.
- For `BigDecimal`, standardize precision/scale and representation so `1.0` does not differ from `"1.00"` when numerically equal.
- For timestamps, standardize timezone, fractional-second precision, and `TIMESTAMP` vs. `TIMESTAMP WITH TIME ZONE` semantics.
- For binary/LOB columns, stream and hash **raw bytes**; never blindly convert to `String`.
- Version the hash algorithm so future runs remain comparable.

## 6. Reconciling row counts and part boundaries

Suppose each part has row count `n_i` and cursor range over key `id`. Basic checks:

\[
N_{\text{export}} = \sum_{i=1}^{k} n_i
\]

The goal is:

\[
N_{\text{export}} = N_{\text{source snapshot}}
\]

In addition, verify:

1. Each part contains rows in **strictly increasing ID order**, with zero duplicate IDs inside the part.
2. `last_id(part_i) < first_id(part_{i+1})` when using ascending keyset order with unique IDs.
3. No **returned page** was skipped by a broken checkpoint; the next part's cursor starts strictly from the durably persisted last ID.
4. Every row matches the source predicate, e.g., `id <= upper_id` and tenant/status filters.
5. If the source has non-contiguous IDs, **never treat ID gaps as missing rows**. True missing-row checks must compare against the source keyset/snapshot.
6. When exporting ranges in parallel, prove ranges are **disjoint and cover the entire filtered domain**, including boundaries.

### Reconciling source row count **within the same snapshot**

~~~sql
SELECT COUNT(*)
FROM source_orders
WHERE id <= ?;
~~~

Using the same `upper_id`, this query must run in **the same snapshot** as the page queries to serve as consistent evidence. Running `COUNT(*)` in a new transaction after all parts finish can observe mutated data and no longer compare the same dataset.

`COUNT(*)` on huge tables can be costly. To save cost, you can verify via key checks/manifests, verified source stats, or per-partition counts, while explicitly documenting the weaker guarantee if an exact count is skipped.

### Checking business value totals

Beyond row counts, on `source_orders` you can record:

~~~sql
SELECT COUNT(*) AS row_count,
       COALESCE(SUM(total_cents), 0) AS total_cents_sum
FROM source_orders
WHERE id <= ?;
~~~

Reconciling `total_cents` catches value discrepancies that counts miss. Still, **COUNT + SUM does not prove two datasets are identical**, because errors can cancel out. When high assurance is required, add per-row/partition logical hashes and key verification.

When summing in Java, choose overflow-safe types (such as `BigInteger`/`BigDecimal` or `Math.addExact`) suited to the value domain rather than blindly accumulating into `long` for massive datasets.

## 7. Java/JDBC pattern: exporting multiple parts from one snapshot

The example below uses **Java 17+**, `DataSource`, `PreparedStatement`, and `ResultSet`. It:

- Borrows one connection from the pool.
- Configures `TRANSACTION_REPEATABLE_READ`, read-only mode, and manual transactions.
- Reads `MAX(id)` and source row count `COUNT(*)` **within the same snapshot**.
- Fetches pages via keyset `id > lastId AND id <= upperId ORDER BY id LIMIT ?`.
- Writes temporary UTF-8 CSV files while computing SHA-256 over **output file bytes**.
- Atomically moves temporary files into part files once written successfully.
- Reconciles total row count, ends the read transaction, and returns part metadata for manifest persistence.

**Scope:** SQL `LIMIT ?` here targets **PostgreSQL** (and may apply to MySQL drivers if verified). Snapshot guarantees rely on PostgreSQL's `REPEATABLE READ` implementation, **not merely the JDBC isolation constant name**.

### Illustrative implementation

~~~java
import javax.sql.DataSource;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

public final class OrderPartitionExporter {
    public record Part(
        String filename, long firstId, long lastId,
        long rows, long bytes, String sha256
    ) {}

    public record Summary(
        long upperId, long sourceRowCount,
        long exportedRows, List<Part> parts
    ) {}

    private final DataSource source;

    public OrderPartitionExporter(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public Summary exportToRunDirectory(Path directory, int pageSize)
            throws Exception {
        if (pageSize < 1 || pageSize > 10_000) {
            throw new IllegalArgumentException(
                "pageSize must be between 1..10000"
            );
        }
        // Requires a dedicated run directory with no stale part files.
        // Only one process writes to this directory.
        Files.createDirectories(directory);

        try (Connection conn = source.getConnection()) {
            boolean oldAutoCommit = conn.getAutoCommit();
            boolean oldReadOnly = conn.isReadOnly();
            int oldIsolation = conn.getTransactionIsolation();

            // Configure before the first SQL statement.
            conn.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ
            );
            conn.setReadOnly(true);
            conn.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable failure = null;

            try {
                long upperId = queryLong(
                    conn, "SELECT COALESCE(MAX(id), 0) FROM source_orders"
                );
                long expected = countWithinFence(conn, upperId);

                List<Part> parts = new ArrayList<>();
                long lastId = 0L;
                long total = 0L;
                int partIndex = 1;

                while (true) {
                    Path temp = Files.createTempFile(
                        directory, "part-", ".tmp");
                    MessageDigest sha256 =
                        MessageDigest.getInstance("SHA-256");

                    long rows = 0L;
                    long firstId = -1L;
                    long newLastId = lastId;

                    try {
                        String sql = """
                            SELECT id, status, total_cents
                            FROM source_orders
                            WHERE id > ? AND id <= ?
                            ORDER BY id
                            LIMIT ?
                            """;

                        try (OutputStream raw = Files.newOutputStream(temp);
                             DigestOutputStream hashed =
                                 new DigestOutputStream(raw, sha256);
                             BufferedWriter out = new BufferedWriter(
                                 new OutputStreamWriter(
                                     hashed, StandardCharsets.UTF_8));
                             PreparedStatement ps =
                                 conn.prepareStatement(sql)) {

                            ps.setLong(1, lastId);
                            ps.setLong(2, upperId);
                            ps.setInt(3, pageSize);
                            ps.setFetchSize(pageSize);

                            try (ResultSet rs = ps.executeQuery()) {
                                while (rs.next()) {
                                    long id = rs.getLong("id");
                                    String status = rs.getString("status");
                                    long cents = rs.getLong("total_cents");

                                    if (id <= newLastId || id > upperId) {
                                        throw new SQLException(
                                            "Non-increasing ID or past fence"
                                        );
                                    }
                                    if (rows == 0) {
                                        firstId = id;
                                    }

                                    // CSV: quote text values;
                                    // double embedded quotes.
                                    out.write(Long.toString(id));
                                    out.write(',');
                                    out.write(quoteCsv(status));
                                    out.write(',');
                                    out.write(Long.toString(cents));
                                    out.write('\n');

                                    newLastId = id;
                                    rows++;
                                }
                            }
                        }

                        if (rows == 0) {
                            Files.deleteIfExists(temp);
                            break;
                        }

                        String digest =
                            HexFormat.of().formatHex(sha256.digest());
                        String filename =
                            String.format("part-%05d.csv", partIndex);
                        Path finalPart = directory.resolve(filename);

                        // Requires filesystem ATOMIC_MOVE support.
                        // Dedicated run directory avoids overwriting old files.
                        Files.move(temp, finalPart,
                            StandardCopyOption.ATOMIC_MOVE);

                        parts.add(new Part(
                            filename, firstId, newLastId, rows,
                            Files.size(finalPart), digest));

                        total = Math.addExact(total, rows);
                        lastId = newLastId;
                        partIndex++;

                        if (rows < pageSize) {
                            break;
                        }
                    } catch (Exception problem) {
                        try {
                            Files.deleteIfExists(temp);
                        } catch (IOException cleanup) {
                            problem.addSuppressed(cleanup);
                        }
                        throw problem;
                    }
                }

                if (total != expected) {
                    throw new IOException(
                        "Row count mismatch: source=" + expected
                        + ", export=" + total
                    );
                }

                // Read-only: rollback to close the snapshot.
                conn.rollback();
                transactionEnded = true;

                // Do not publish COMPLETE here: caller must
                // persist/verify manifest and checksums on disk.
                return new Summary(
                    upperId, expected, total, List.copyOf(parts));

            } catch (Exception problem) {
                failure = problem;
                try {
                    conn.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackProblem) {
                    problem.addSuppressed(rollbackProblem);
                }
                throw problem;

            } finally {
                if (transactionEnded) {
                    // Restore autoCommit only after transaction ended.
                    try {
                        conn.setAutoCommit(oldAutoCommit);
                        conn.setReadOnly(oldReadOnly);
                        conn.setTransactionIsolation(oldIsolation);
                    } catch (SQLException restoreProblem) {
                        if (failure != null) {
                            failure.addSuppressed(restoreProblem);
                        } else {
                            throw restoreProblem;
                        }
                    }
                }
            }
        }
    }

    private static long queryLong(Connection conn, String sql)
            throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Query returned no rows");
            }
            return rs.getLong(1);
        }
    }

    private static long countWithinFence(
            Connection conn, long upperId
    ) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement(
                "SELECT COUNT(*) FROM source_orders WHERE id <= ?")) {
            ps.setLong(1, upperId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("COUNT returned no rows");
                }
                return rs.getLong(1);
            }
        }
    }

    private static String quoteCsv(String value) {
        if (value == null) {
            throw new IllegalArgumentException(
                "table status must be NOT NULL");
        }
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

### Code walkthrough

1. `DataSource` supplies the connection; `MAX(id)`, `COUNT(*)`, and all pages use **the same connection inside one transaction**.
2. `ORDER BY id` plus `id > lastId` guarantees no earlier row is fetched twice in key order; `id` must be a unique, immutable primary key.
3. `pageSize` caps rows per part. `setFetchSize(pageSize)` is only a **driver hint**, not a guarantee about memory or server reads.
4. Files are written through `DigestOutputStream`; SHA-256 is computed over **UTF-8/CSV encoded bytes**, not a logical hash of SQL tuples.
5. The writer closes and flushes before calling `sha256.digest()`, so the hash covers all bytes written to the output stream.
6. On write failure, the code tries to delete the temp file and rethrows; already-completed part files may remain for diagnostics, **not yet marked as a complete export**.
7. If the filesystem **does not support `ATOMIC_MOVE`**, the move fails; the code does not silently fall back to non-atomic move because consistency requires explicit policy.
8. `rollback()` closes the **read-only transaction**, not to undo written files. File I/O outside the DBMS **does not participate in the JDBC transaction**.
9. `Summary` only holds in-memory metadata; persist the manifest durably and re-verify files on disk before marking `COMPLETE`.
10. If rollback or state restoration fails, do not treat the connection as healthy; returning it to the pool requires a broken-connection eviction policy.

### Assumptions and limitations to state explicitly

- `source_orders.id` is **always positive**, immutable, and the primary key. Thus `lastId = 0` is a valid starting point. If keys can be negative or UUIDs, adjust cursor rules.
- The code does not guard against concurrent processes writing to the **same run directory**. Production systems need unique run directories/namespaces and write locking.
- `Files.move(..., ATOMIC_MOVE)` requires filesystem support within the same mount. An atomic rename **does not imply fsync durability to disk**; high-durability workflows require explicit sync and publication steps.
- The code does not yet persist the final manifest or implement crash recovery; those steps are required before exposing data downstream.
- CSV fields may require **formula-injection sanitization** if opened in spreadsheet applications. Standard CSV quoting protects delimiter syntax only, not spreadsheet formula injection. Apply policies tailored to consumers.
- If the product requires guaranteeing UTF-8 text preserves Unicode semantics, enforce strict encoding/normalization and round-trip checks; SHA-256 on the file only proves current file bytes match the generated digest.
- `getLong()` matches the `BIGINT NOT NULL` schema. If columns are nullable, check `wasNull()` or use `getObject()` so SQL NULL is not confused with 0.

## 8. How to safely publish files and checkpoints

An export run usually involves at least two kinds of state: **file contents** and **checkpoints/manifests**. Neither shares a transaction with the source database.

### Lifecycle of a part

~~~mermaid
flowchart TD
    A["Choose run_id and snapshot"] --> B["Create temp part file"]
    B --> C["Read JDBC and write bytes + checksum"]
    C --> D{"Read and write succeeded?"}
    D -- "No" --> E["Keep FAILED status; clean up temp file"]
    D -- "Yes" --> F["Close and flush file"]
    F --> G["Publish part safely"]
    G --> H["Persist part metadata + durable checkpoint"]
    H --> I{"More parts?"}
    I -- "Yes" --> B
    I -- "No" --> J["Reconcile count/range/hash"]
    J --> K{"All PASS?"}
    K -- "No" --> E
    K -- "Yes" --> L["Publish COMPLETE manifest"]
~~~

If the process crashes:

| Crash point | State | Recovery path |
| --- | --- | --- |
| While writing `.tmp` | File may hold only partial bytes | Never use temp file; delete and rewrite |
| After closing file, before rename | Content written but unpublished | Verify and publish/rewrite per run ID |
| After rename, before updating manifest | Complete file may exist unrecorded | Reconcile filename/size/hash and decide whether to record or regenerate |
| After checkpoint, before next part | Prior part has durable state | Resume from the confirmed cursor/boundary |
| After all parts, before `COMPLETE` manifest | All files may exist yet remain unpublished | Verify everything, then mark complete |
| After `COMPLETE` manifest | Downstream may start reading | Never mutate published parts; start a new run if corrections are needed |

Never treat "storing `lastId` in RAM" as a checkpoint. Checkpoints must be **durable** and record exactly which files were verified. When persisting checkpoints in a database, update part state and idempotent conditions inside appropriate transactions.

### Never blindly resume into a lost snapshot

If the original export relied on a single snapshot transaction and the process crashed, **that snapshot usually cannot be recovered using `upperId` and `lastId` alone**. Resuming on a new connection/transaction can observe mutated data, breaking cross-part consistency.

Three options depending on guarantees needed:

1. **Rerun the entire export** from a fresh snapshot; simple and safe when cost is acceptable.
2. **Export from frozen/versioned data**, so every resume references the exact same immutable source.
3. **Use a dedicated DBMS/platform snapshot or CDC mechanism** with resumable checkpoints designed for recovery.

Using `id <= upperId` bounds the key domain, yet **cannot preserve record values or protect against deletes** once the original transaction is gone.

## 9. Reconciling when loading into the destination system

Creating export files is not the finish line when loading into another database or data warehouse. Verify that **files are received, parsed accurately, and loaded completely into the target**.

A standard workflow:

1. Verify every part's filename, byte size, and SHA-256 against the manifest.
2. Parse formats using the **exact schema version**: charset, CSV delimiter, quoting, NULLs, decimals, timezones, and column order.
3. Verify parsed row count per part; be careful because CSV text fields may contain embedded newlines inside quotes. **Never count raw newlines (`wc -l`) instead of valid CSV records.**
4. Verify no duplicate identifier keys across parts; enforce `UNIQUE` at the destination where appropriate.
5. Count loaded rows per run and compare against the manifest; for upserts, **affected row count** does not necessarily equal newly inserted rows.
6. Reconcile sums or logical hashes by key groups/partitions to detect value skew.
7. Expose the target table to consumers only once all required checks PASS; load into a staging table and swap/publish atomically where the DBMS supports it.

### Example of verification layers

~~~text
Source inside snapshot:
  source_count  = 2,400,000
  source_sum    = 18,350,000,000 cents

Final manifest:
  part_count    = 120
  sum(part.rows)= 2,400,000
  part hashes   = per-file SHA-256

Target system:
  files_verified= 120/120
  parsed_rows   = 2,400,000
  distinct_ids  = 2,400,000
  loaded_rows   = 2,400,000
  target_sum    = 18,350,000,000 cents
~~~

These are illustrative numbers. If transformations occur (filtering, rounding, normalization), document **transform rules** explicitly and verify intentionally rather than expecting identical sums everywhere.

Even when all counts and sums match, high-assurance auditing may still require per-row/key logical hashes, sample checks, and storage-level integrity verification.

## 10. Parallel extraction: higher throughput, harder reconciliation

Multiple workers can process disjoint key ranges:

~~~text
Worker A: [1, 1_000_001)
Worker B: [1_000_001, 2_000_001)
Worker C: [2_000_001, 3_000_001)
~~~

With SQL:

~~~sql
SELECT id, status, total_cents
FROM source_orders
WHERE id >= ? AND id < ?
ORDER BY id;
~~~

Parallel partitioning can cut export time, provided you verify:

- Zero overlapping or skipped ranges; `[low, high)` boundaries are exact.
- Each worker exports every row in its range and records counts/hashes.
- **Whether workers share the same snapshot.** Normal separate connections run separate transactions and can see the source at different instants.
- Connection pool and DBMS handle concurrent queries; excessive parallelism raises locking, I/O contention, and timeouts.
- Checkpoints/manifests prevent two workers from claiming and overwriting the same part.
- When a worker retries, can it reuse the **exact snapshot/immutable data**, or must the entire run restart?

When all parts must be consistent at one point in time, do not simply split ranges across independent `REPEATABLE_READ` connections. Use a shared DBMS snapshot mechanism or a versioned/frozen source.

## 11. Large-scale queries: JDBC fetch, timeouts, and resources

### `setFetchSize()` is a hint

~~~java
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT id, status, total_cents "
        + "FROM source_orders WHERE id > ? AND id <= ? "
        + "ORDER BY id LIMIT ?")) {

    ps.setFetchSize(1_000);
    // Bind parameters, executeQuery, and read rs.next().
}
~~~

`Statement.setFetchSize(int)` hints how many rows the driver should retrieve per batch. It **does not** cap total returned rows, guarantee low-RAM streaming, or replace SQL pagination. For example, pgJDBC requires specific configuration and transaction state for cursor-based fetching; other drivers may buffer the entire result.

### Part size is not just row count

A 1,000-row part is tiny with three numeric columns, yet massive if each row holds multi-megabyte BLOBs/CLOBs. You should:

- Avoid `SELECT *`; project only needed columns.
- Stream LOBs via `getBinaryStream()`/`getCharacterStream()` when appropriate and supported by the driver.
- Cap both row count **and** bytes/file size/total resource budgets.
- Apply backpressure instead of loading many parts into a `List` or unbounded queue.
- Limit concurrent connections and parallel parts.
- Close `ResultSet`, `PreparedStatement`, and `Connection` with `try-with-resources`.

### Timeouts and cancellation

`setQueryTimeout(seconds)` requests a statement execution time limit; `Statement.cancel()` can request canceling an active query. However, cancellation and timeouts **do not guarantee rollback or prove SQL never executed**. On failure, halt publishing the failed part, clean up resources, and check whether the transaction remains usable.

When parts are **read-only**, retrying a query after failure is simpler than retrying writes, yet remains consistency-safe only if the source/snapshot stays valid. When commit outcomes are indeterminate during **checkpoint/target writes**, rely on idempotency and reconciliation before retrying.

## 12. Failure scenarios and responses

| Incident | Common mistake | Proper handling |
| --- | --- | --- |
| Source inserts rows during export | Treating `MAX(id)` as a snapshot | Use a snapshot or immutable source |
| Source updates/deletes older rows | Comparing only final counts and assuming consistency | Use a shared snapshot, logical hashes/CDC as needed |
| Sparse, non-contiguous IDs | Advancing cursor by `pageSize` | Advance by last ID **actually read** |
| `ORDER BY created_at` with tied timestamps | Storing only timestamp in cursor | Use total-order composite cursor `(created_at, id)` |
| Using `LIMIT/OFFSET` on a mutating source | Pages drift out of alignment | Keyset + snapshot when required |
| File half-written | Writing directly to final filename | Write temp file, verify, then publish |
| File complete but manifest missing | Blindly deleting or overwriting | Reconcile orphan files against run/checkpoints |
| Snapshot dies mid-export | Resuming from `lastId` on a new connection | Rerun or use resumable snapshot/frozen data |
| Row counts match yet IDs repeat | Checking COUNT only | Verify unique keys and boundaries |
| File hash passes yet data is missing | Hash computed over already-incomplete data | Reconcile against source inside the same snapshot |
| CSV text contains embedded newlines | Counting rows with `wc -l` | Parse per strict CSV quoting rules |
| Unicode names/text normalized differently | Inconsistent logical hashes | Standardize versioned charset/Unicode normalization |
| Parallel workers use separate transactions | Assuming independent `REPEATABLE_READ` shares one snapshot | Coordinate shared snapshot per DBMS |
| Load retry creates duplicate rows | Missing run/part/row keys | Enforce `UNIQUE` keys, idempotent upsert |
| Large LOBs cause heap OOM | Counting rows without counting bytes | Stream, bound byte sizes and concurrency |

## 13. Case-study exercises

**Case A.** An export has two parts. Part 1 holds IDs `1..100`. Before fetching part 2, a new row is inserted with ID `50`. Does `WHERE id > 100` capture that new row? Does it guarantee completeness against the end-state?

**Answer:** No, it misses the new row `id=50`. Keyset avoids re-reading passed IDs, yet does not guarantee end-state completeness if the source permits inserting IDs below the cursor. Define business snapshot/watermark rules.

**Case B.** Both source and target counts equal 50,000, yet the target is missing `id=700` and contains two rows for `id=701`. Will total count catch this?

**Answer:** No. Check unique keys, reconcile ID sets, and verify partition boundaries.

**Case C.** You capture `MAX(id)` at export start as `upperId`, then the source updates `status` on a row with an ID below `upperId`. Does `upperId` prevent that change from appearing in later parts?

**Answer:** No. `MAX(id)` only fences the ID range; it does not freeze row values. Use snapshots or versioned/frozen data.

**Case D.** Three workers use three separate connections, each set to `TRANSACTION_REPEATABLE_READ`. Are all three guaranteed to see the exact same snapshot?

**Answer:** No. Each transaction may establish its snapshot at a different moment. Use a DBMS shared-snapshot mechanism or a frozen source.

**Case E.** A part file's SHA-256 matches the manifest, yet loading into the target yields fewer records. Which causes should you check?

**Answer:** Check CSV parser/encoding, schema mapping, load/upsert errors, filtered/duplicate-key drops, and source count inside the snapshot. A file hash does not prove the parser/loader kept every row.

**Case F.** The process crashes right after renaming `part-00008.csv` and before saving the checkpoint. Should it immediately rewrite that file?

**Answer:** Not automatically. Check run ID, existence, byte size, and checksum of the part. If the original source snapshot is no longer accessible, consider rerunning the whole run rather than mixing with newer data.

**Case G.** In one export, `id` values are `5, 7, 11, 20`. With `pageSize=2`, what must the next cursor be after part 1?

**Answer:** `lastId=7` (the last ID actually exported), not `0+2` or `5+2` by adding pageSize. Part 2 queries `WHERE id > 7`.

**Case H.** A text column contains a newline inside double-quoted CSV. Will counting newline characters give the accurate record count?

**Answer:** No. Parse CSV according to escaping/quoting rules. Record `rows` while generating the part and re-verify with a proper parser at the destination.

**Case I.** The source has 10 million rows, and running `COUNT(*)` every run is very expensive. Can we drop reconciliation entirely and still claim "exactly once"?

**Answer:** No. You can substitute immutable partitions, manifests, key checks, logical hashes, or suitable source checks, while documenting exact evidence and guarantees; without verification evidence, never claim absolute guarantees.

**Case J.** After exporting 100 parts, you need to reload part 40 into the target without creating duplicates. What metadata is needed?

**Answer:** `run_id + part_id` identity, checksum, unique row keys, loaded-part status, and idempotent operations/transactions at the target. Only retry once you know which parts completed.

## Takeaways

- **Reconciling multi-part extractions must verify completeness, uniqueness, consistency, and content integrity**, not merely that all files exist.
- **Keyset pagination + a stable unique key** lowers positional duplicate/gap risks, yet **does not create a snapshot by itself**. `MAX(id)` is an ID fence, not protection against updates, deletes, or lower-ID inserts.
- **When a single source state is required**, keep multiple `SELECT` statements inside a snapshot with verified DBMS semantics, or extract from an immutable/versioned source; independent connections do not share snapshots by default.
- **Manifests provide reconciliation and recovery proof:** every part needs key bounds, row count, byte size, checksum, status, and version/snapshot metadata.
- **Row-count comparisons, uniqueness checks, and content hashes** complement one another. File hashes verify file bytes, whereas canonical logical hashes compare data across formats.
- **File I/O and checkpoints live outside the source JDBC transaction.** Write temp files, publish safely, save durable checkpoints, and mark a manifest `COMPLETE` only after verification passes.
- **Never resume on a new connection as though the old snapshot still exists.** On mid-export failure, rerun or recover using a verifiably consistent snapshot/dataset.
