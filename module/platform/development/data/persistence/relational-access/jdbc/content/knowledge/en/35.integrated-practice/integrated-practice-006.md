# Batch Data Import with a Clear Rollback Policy

> **Chapter:** Integrated Practice  
> **Scope:** Plain JDBC in Java 17+, using drivers, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, CRUD, transactions, batching, error handling, and performance measurement. Integration tests are illustrated with PostgreSQL and Testcontainers; specific driver/DBMS behaviors must be verified on the target environment.

A warehouse system receives a file containing 5,000 product rows. Each row specifies a SKU, stock quantity, and unit price. Rather than firing 5,000 individual `INSERT` round trips to the database, we use `PreparedStatement.addBatch()` and `executeBatch()` to cut communication overhead. Yet if row 3,017 violates a unique key after the first three batches succeeded, which data remains in the database?

The answer **must never be left up to the driver**. Batching merely groups statements for execution; **your transaction and rollback policy decides what data is allowed to persist**.

This lab builds an inventory importer featuring:

- One `DataSource` supplying connections and one parameterized `PreparedStatement`.
- Importing rows in bounded batches (*chunks*).
- **One single transaction for the entire import** following an *all-or-nothing* policy: all rows and import status commit together, or roll back together.
- Handling `BatchUpdateException`, `getUpdateCounts()`, `SUCCESS_NO_INFO`, and cleanup errors without misinterpreting what committed.
- An import identifier (`import_id`) and content digest (`payload_hash`) to reconcile ambiguous `commit()` outcomes.
- Integration tests against a real database proving **zero leftover rows when a middle batch fails**.
- An alternative **commit-per-chunk** design when business rules allow partial success with checkpoints.

After this lesson, you must **write down your business guarantee before tuning throughput**: all-or-nothing versus partial success, retry rules, and how to verify final state from a fresh connection.

## 1. Distinguishing batching, transactions, and import policies

These three concepts are often conflated:

| Concept | Meaning | What it does not guarantee by itself |
|---|---|---|
| **JDBC batch** | Groups multiple parameter sets into one `executeBatch()` call | Does not automatically create a transaction for the entire file |
| **Chunk** | A small group of rows, e.g., 200 rows, added to a batch | Does not necessarily correspond to one commit |
| **Transaction** | A unit of changes confirmed by `commit()` or undone by `rollback()` | Does not provide distributed transactions over files, email, or external APIs just because JDBC committed |
| **All-or-nothing import** | All data in an import commits or rolls back together | Finished batch execution does not mean data has committed |
| **Partial-success import** | Allows valid chunks/rows to commit even if others fail | Cannot share the same whole-file rollback semantics as all-or-nothing |
| **Idempotency** | Repeating the same request creates no unwanted duplicate data | Not guaranteed by `addBatch()` alone |

**Rule of the main lab:** even across 25 chunks, all 25 chunks belong to **one JDBC transaction** with a **single commit point** after every row and import metadata record finishes.

```mermaid
flowchart TD
    A["Receive import request and authorized tenant"] --> B["Parse + validate + determine import_id"]
    B --> C["Borrow one Connection, setAutoCommit(false)"]
    C --> D["Insert import_runs record: STARTED"]
    D --> E["addBatch() for up to N rows"]
    E --> F["executeBatch() and inspect update counts"]
    F --> G{"More rows?"}
    G -->|Yes| E
    G -->|No| H["Mark import_runs: COMPLETED"]
    H --> I["commit() once"]
    I --> J["Close resources, return connection to pool"]
    D -.->|Error| K["rollback() entire transaction"]
    F -.->|Error| K
    H -.->|Error| K
    K --> J
```

In the diagram, `STARTED` is written **inside the same transaction** as the rows. If the import fails and rolls back cleanly, the `STARTED` row is rolled back as well—deliberately preventing a half-baked import from appearing as persisted data.

### 1.1. Scenarios to define explicitly

| Scenario | All-or-nothing | Commit per chunk |
|---|---|---|
| Row 301 violates unique key | Roll back all 300 prior rows and transaction metadata | Previously committed chunks remain |
| Batch 1 succeeds, batch 2 fails | Roll back both batches | Batch 1 may already be committed |
| Connection drops before commit | Attempt rollback; do not assert certainty if connection broke | Reconcile committed chunks using checkpoints |
| Reply lost right at `commit()` | **Client cannot determine outcome** | Current chunk's commit outcome is uncertain |
| Retry with same `import_id` | Check status/hash before restarting | Use idempotency and per-chunk checkpoints |
| User progress reporting | May report “processed in transaction,” **never “permanently saved”** before commit | Count only confirmed committed chunks as “saved” |

If millions of rows cannot fit in one transaction due to locks, WAL/redo growth, connection hold limits, or transaction size, choose a **different business policy** and document it explicitly. Never insert `commit()` after every `executeBatch()` while still claiming all-or-nothing.

## 2. Inventory import problem and business invariants

Suppose a tenant imports a new inventory catalog. Each row has:

| Input field | Example | Rules |
|---|---|---|
| `sku` | `SKU-1001` | Required, non-blank, max 80 chars |
| `quantity` | `12` | Non-negative integer |
| `unitPrice` | `149000.00` | Non-negative `BigDecimal`, max 2 decimal places |
| `tenantId` | `tenant-A` | Determined by authorization layer; **never trust arbitrary headers** |
| `importId` | `request-2026-001` | Stable identifier for one import request |
| `payloadHash` | SHA-256 of normalized content | Detects reused import ID with different content |

This lab implements a **create-only import**: an already-existing `sku` in the same tenant is a conflict. Never silently overwrite prices or stock of existing items. If you want UPSERT behavior, define overwrite rules, locking, change history, and dialect-specific SQL explicitly.

Invariants:

1. A `(tenant_id, sku)` pair appears **at most once** in the inventory table.
2. `quantity >= 0` and `unit_price >= 0` must be enforced by database constraints.
3. Each inventory item references an `import_run` in the **same tenant**.
4. `import_runs.status = 'COMPLETED'` commits only after all valid rows are written.
5. A failed import leaves no committed inventory rows or `STARTED` status records.
6. Every connection, statement, and result set is closed, even when SQL or rollback fails.

### 2.1. PostgreSQL schema used in this lab

```sql
CREATE TABLE import_runs (
    tenant_id       VARCHAR(36) NOT NULL,
    import_id       VARCHAR(80) NOT NULL,
    payload_hash    CHAR(64) NOT NULL,
    status          VARCHAR(16) NOT NULL
                    CHECK (status IN ('STARTED', 'COMPLETED')),
    imported_count  INTEGER NOT NULL
                    CHECK (imported_count >= 0),
    PRIMARY KEY (tenant_id, import_id)
);

CREATE TABLE inventory_items (
    tenant_id       VARCHAR(36) NOT NULL,
    sku             VARCHAR(80) NOT NULL,
    quantity        INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price      NUMERIC(12, 2) NOT NULL
                    CHECK (unit_price >= 0),
    import_id       VARCHAR(80) NOT NULL,
    PRIMARY KEY (tenant_id, sku),
    FOREIGN KEY (tenant_id, import_id)
        REFERENCES import_runs (tenant_id, import_id)
);

CREATE INDEX idx_inventory_by_import
    ON inventory_items (tenant_id, import_id);
```

This DDL is a PostgreSQL example; `NUMERIC`/`CHECK`/string types can be adapted for other databases. **Never assume every storage engine is transactional**: for rollback to mean anything, every participating table must use a transactional engine—in MySQL, for instance, **InnoDB**.

The composite foreign key `(tenant_id, import_id)` prevents a product in tenant A from referencing an import run in tenant B. The primary key `(tenant_id, import_id)` blocks two concurrent import requests carrying the same ID.

**Why insert `import_runs` before batching items?** The inventory table has a foreign key referencing `import_runs`; the program inserts the `STARTED` run inside the transaction first, inserts items next, and updates status to `COMPLETED`. Everything commits together.

### 2.2. State contract

```text
Before transaction: no import_id
    |
    v
INSERT import_runs(status = STARTED)
    |
    v
INSERT inventory_items in batches
    |
    v
UPDATE import_runs(status = COMPLETED, imported_count = N)
    |
    v
COMMIT => both run record and N items become visible together

On error before COMMIT:
ROLLBACK => neither STARTED run nor new items remain
```

Other parts of the app must not run ordinary `SELECT`s to observe `STARTED` mid-transaction as public progress; uncommitted visibility depends on isolation and DBMS. If real-time progress display is needed, record it through a **channel outside the committed business data** or a separate tracking mechanism, clearly labeling `PROCESSING` as work-in-progress rather than saved data.

## 3. Designing the batch import before coding

Suppose the input has 1,050 rows and `batchSize = 200`:

```text
Chunk 1: 200 rows -> executeBatch()
Chunk 2: 200 rows -> executeBatch()
Chunk 3: 200 rows -> executeBatch()
Chunk 4: 200 rows -> executeBatch()
Chunk 5: 200 rows -> executeBatch()
Chunk 6:  50 rows -> executeBatch()
                                  |
                                  v
                         update import_runs
                                  |
                                  v
                           commit() once
```

**Batch size is not transaction size.** All six `executeBatch()` calls share one connection with `autoCommit=false`, so changes stay uncommitted in the transaction until the final step.

Too small a batch causes extra round trips; too large a batch increases driver buffering, SQL rewrite size, network packets, lock contention, and diagnostic difficulty. Values like `100`, `200`, or `500` are **starting points for measurement**, not universal defaults across DBMSs.

Code must also flush the **partial final batch** smaller than `batchSize`, even if only one row remains.

### Rules for bad input

Prefer validating cheap, obvious errors **before the transaction**—blank SKUs, negative quantities, null or negative prices. Yet Java validation **never replaces database constraints**. Two requests can both check and see an unused SKU and then both insert; only a DBMS UNIQUE constraint resolves that race.

In an all-or-nothing import, one bad row means **zero rows are imported**. If the requirement is “skip invalid rows,” that is a **different policy** needing per-row status tables and per-chunk transactions.

## 4. Notes on `autoCommit` and transaction boundaries

Per JDBC, a fresh connection normally starts with `autoCommit=true`. Under that mode, statements or batches may commit automatically per driver/database rules; **never assume a single `executeBatch()` call is an all-or-nothing transaction**.

Take explicit control:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // insertImportRun(connection, ...);
        // executeBatch() multiple times;
        // markCompleted(connection, ...);
        connection.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This is a **skeleton** illustrating the idea. The full version below checks initial connection state before disabling auto-commit, safely restores it, and handles `Error` and cleanup exceptions.

Three rules to memorize:

- **One transaction spans changes on one `Connection`.** If a helper calls `dataSource.getConnection()` mid-use-case, it may open a different transaction.
- **`executeBatch()` does not commit the transaction** when auto-commit is disabled; `commit()` confirms everything.
- **Never call `setAutoCommit(true)` to “clean up” after a failed rollback**: toggling from false to true while a transaction is still open can commit unfinished changes. Only reset once the transaction is confirmed ended.

When using Spring `@Transactional` or JTA, the transaction manager owns the boundary. This lab demonstrates **self-managed local JDBC transactions**, not connections already owned by a framework transaction.

## 5. Complete Java 17 code: `InventoryBatchImporter`

This class has no Spring or Testcontainers dependencies. It uses `DataSource` and standard JDBC APIs, keeping dialect/schema details isolated in SQL. It assumes the `DataSource` yields connections with `autoCommit=true` and the tables from Section 2 exist.

Place at `src/main/java/edu/jdbc/batch/InventoryBatchImporter.java`:

```java
package edu.jdbc.batch;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import javax.sql.DataSource;

public final class InventoryBatchImporter {
    public record Row(
        String sku,
        int quantity,
        BigDecimal unitPrice
    ) {}

    public record ImportResult(
        String tenantId,
        String importId,
        int importedCount,
        String payloadHash
    ) {}

    private final DataSource dataSource;
    private final int batchSize;

    public InventoryBatchImporter(
            DataSource dataSource,
            int batchSize
    ) {
        this.dataSource = Objects.requireNonNull(dataSource);

        if (batchSize < 1 || batchSize > 1_000) {
            throw new IllegalArgumentException(
                "batchSize must be between 1 and 1000"
            );
        }
        this.batchSize = batchSize;
    }

    public ImportResult importAll(
            String authorizedTenantId,
            String importId,
            List<Row> incomingRows
    ) throws SQLException {

        validateIdentity(authorizedTenantId, importId);
        Objects.requireNonNull(incomingRows, "incomingRows");

        // Bounds in-RAM input for this example. Larger files need
        // a streaming/chunked parser as discussed in extensions.
        if (incomingRows.size() > 20_000) {
            throw new IllegalArgumentException(
                "This example accepts at most 20000 rows"
            );
        }

        List<Row> rows = List.copyOf(incomingRows);
        validateRows(rows);

        // Hash covers canonical order and content of each row.
        // Used to reconcile matching import_id, not as authz.
        String payloadHash = hashRows(rows);

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit =
                connection.getAutoCommit();

            if (!originalAutoCommit) {
                throw new SQLException(
                    "Expected an idle auto-commit connection"
                );
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                insertImportRun(
                    connection,
                    authorizedTenantId,
                    importId,
                    payloadHash
                );

                insertBatches(
                    connection,
                    authorizedTenantId,
                    importId,
                    rows
                );

                markCompleted(
                    connection,
                    authorizedTenantId,
                    importId,
                    rows.size()
                );

                // Commit only after every batch and status update
                // have executed successfully.
                connection.commit();
                transactionEnded = true;

                return new ImportResult(
                    authorizedTenantId,
                    importId,
                    rows.size(),
                    payloadHash
                );

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                // Never let rollback failure mask the primary cause.
                throw failure;

            } finally {
                // If rollback failed, the transaction may still be open.
                // Never enable auto-commit in that state.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void validateIdentity(
            String tenantId,
            String importId
    ) {
        if (tenantId == null || tenantId.isBlank()
                || tenantId.length() > 36) {
            throw new IllegalArgumentException(
                "Invalid authorized tenant ID"
            );
        }

        if (importId == null || importId.isBlank()
                || importId.length() > 80) {
            throw new IllegalArgumentException(
                "Invalid import ID"
            );
        }
    }

    private static void validateRows(List<Row> rows) {
        Set<String> seenSkus = new HashSet<>();

        for (Row row : rows) {
            Objects.requireNonNull(row, "row");

            if (row.sku() == null || row.sku().isBlank()
                    || row.sku().length() > 80) {
                throw new IllegalArgumentException("Invalid SKU");
            }

            if (row.quantity() < 0) {
                throw new IllegalArgumentException(
                    "Negative quantity for " + row.sku()
                );
            }

            if (row.unitPrice() == null
                    || row.unitPrice().signum() < 0
                    || row.unitPrice().scale() > 2
                    || row.unitPrice().precision() > 12) {
                throw new IllegalArgumentException(
                    "Invalid price for " + row.sku()
                );
            }

            if (!seenSkus.add(row.sku())) {
                throw new IllegalArgumentException(
                    "Duplicate SKU in input: " + row.sku()
                );
            }
        }
    }

    private static String hashRows(List<Row> rows) {
        final MessageDigest digest;

        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossible
            );
        }

        // Domain separation and row count prevent collisions
        // across canonical format versions.
        updateString(digest, "inventory-v1");
        digest.update(ByteBuffer.allocate(Integer.BYTES)
            .putInt(rows.size()).array());

        for (Row row : rows) {
            updateString(digest, row.sku());
            digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(row.quantity()).array());

            String canonicalPrice = row.unitPrice()
                .setScale(2, RoundingMode.UNNECESSARY)
                .toPlainString();
            updateString(digest, canonicalPrice);
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    private static void updateString(
            MessageDigest digest,
            String value
    ) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);

        // Length prefix distinguishes pairs of values whose
        // concatenations look identical.
        digest.update(ByteBuffer.allocate(Integer.BYTES)
            .putInt(bytes.length).array());
        digest.update(bytes);
    }

    private static void insertImportRun(
            Connection connection,
            String tenantId,
            String importId,
            String payloadHash
    ) throws SQLException {

        String sql = """
            INSERT INTO import_runs (
                tenant_id, import_id, payload_hash,
                status, imported_count
            ) VALUES (?, ?, ?, 'STARTED', 0)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, importId);
            statement.setString(3, payloadHash);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                    "Could not create import run"
                );
            }
        }
    }

    private void insertBatches(
            Connection connection,
            String tenantId,
            String importId,
            List<Row> rows
    ) throws SQLException {

        String sql = """
            INSERT INTO inventory_items (
                tenant_id, sku, quantity, unit_price, import_id
            ) VALUES (?, ?, ?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            int pending = 0;

            for (Row row : rows) {
                statement.setString(1, tenantId);
                statement.setString(2, row.sku());
                statement.setInt(3, row.quantity());
                statement.setBigDecimal(4, row.unitPrice());
                statement.setString(5, importId);

                statement.addBatch();
                pending++;

                if (pending == batchSize) {
                    flushBatch(statement, pending);
                    pending = 0;
                }
            }

            if (pending > 0) {
                flushBatch(statement, pending);
            }
        }
    }

    private static void flushBatch(
            PreparedStatement statement,
            int expectedItems
    ) throws SQLException {

        final int[] counts;

        try {
            counts = statement.executeBatch();
        } catch (BatchUpdateException failure) {
            // Do NOT assume earlier commands committed.
            // Caller must roll back the ENTIRE transaction.
            throw failure;
        }

        if (counts.length != expectedItems) {
            throw new SQLException(
                "Unexpected batch count length: "
                + counts.length + " / " + expectedItems
            );
        }

        for (int i = 0; i < counts.length; i++) {
            int affected = counts[i];

            // SUCCESS_NO_INFO: driver confirms success without
            // reporting an exact affected row count.
            if (affected == Statement.SUCCESS_NO_INFO) {
                continue;
            }

            // For single-row INSERTs per parameter set, require
            // one affected row when specific counts are returned.
            if (affected != 1) {
                throw new SQLException(
                    "Unexpected update count at batch index "
                    + i + ": " + affected
                );
            }
        }

        // executeBatch usually clears the batch list;
        // clearBatch() keeps chunk boundaries explicit.
        statement.clearBatch();
    }

    private static void markCompleted(
            Connection connection,
            String tenantId,
            String importId,
            int rowCount
    ) throws SQLException {

        String sql = """
            UPDATE import_runs
            SET status = 'COMPLETED',
                imported_count = ?
            WHERE tenant_id = ?
              AND import_id = ?
              AND status = 'STARTED'
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setInt(1, rowCount);
            statement.setString(2, tenantId);
            statement.setString(3, importId);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                    "Import run did not transition to COMPLETED"
                );
            }
        }
    }
}
```

### 5.1. Which standard APIs does the code use?

| Component | Responsibility |
|---|---|
| `DataSource.getConnection()` | Borrows one connection for the entire import |
| `Connection.setAutoCommit(false)` | Disables auto-commit before any import writes |
| `PreparedStatement.setString/setInt/setBigDecimal()` | Binds values positionally, preventing string-concatenation injection |
| `PreparedStatement.addBatch()` | Queues a parameter set into the current batch |
| `PreparedStatement.executeBatch()` | Instructs the driver to execute the queued commands |
| `Statement.SUCCESS_NO_INFO` | Batch item succeeded, but exact row count is unreported by the driver |
| `Connection.commit()` | Confirms the entire import once every step passes |
| `Connection.rollback()` | Attempts to undo all transaction changes when any step fails |
| `Throwable.addSuppressed()` | Preserves secondary rollback/reset failures alongside the primary error |
| `try-with-resources` | Closes statements and connection on every path |

All SQL executes on the **same connection**. No hidden `dataSource.getConnection()` calls exist inside `insertImportRun()`, `insertBatches()`, or `markCompleted()`.

### 5.2. Why validate and hash before opening a connection?

The system should not hold a precious pooled connection just to parse numbers, check empty strings, or hash 20,000 rows in Java. Pure Java work happens upfront, shortening connection hold time. Even so, **no pre-validation removes UNIQUE/FK races in the DBMS**; constraint failures must still trigger rollback.

The example caps input at 20,000 rows rather than buffering an unbounded file into a `List`. For multi-million-row imports, use a streaming parser and bounded batches; doing so **does not force** committing per chunk if the database supports a long transaction. Weigh parser RAM, transaction duration, locks, and database resources.

### 5.3. Why compute `payload_hash`?

Two calls sharing the same `import_id` could be:

- A retry of the **exact same data** after the client lost the response.
- A user accidentally reusing an import ID for **different data**.
- Concurrent duplicate requests.

Storing `payload_hash` in `import_runs` distinguishes “same request” from “reused ID with different content” **after verifying tenant authorization**. The hash here covers row order, SKU, quantity, and price normalized to two decimals; if canonicalization rules change, version the prefix, otherwise two producers could hash equivalent data differently.

**A hash is not a security signature.** It does not prove sender authorization; authorization checks remain mandatory. When parsing CSV/JSON, define canonicalization on **parsed business values**, not raw file bytes that can vary in line endings or encoding for identical content.

## 6. One `executeBatch()` can partially succeed: reading `BatchUpdateException` properly

If a driver encounters an error executing a batch, JDBC may throw `BatchUpdateException`. It exposes **which statements the driver processed before/after the error**, though that information never implies the transaction committed.

```java
try {
    int[] counts = statement.executeBatch();

} catch (BatchUpdateException ex) {
    int[] counts = ex.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];

        if (count == Statement.SUCCESS_NO_INFO) {
            // Driver reports success, specific row count unknown.
        } else if (count == Statement.EXECUTE_FAILED) {
            // Driver reports this item failed in some execution modes.
        } else if (count >= 0) {
            // Driver reports affected row count.
        }
    }

    // Important: throw so transaction owner rolls back;
    // do NOT commit "successful" items from counts.
    throw ex;
}
```

`statement` is a caller-managed `PreparedStatement`, and the snippet assumes imports of `java.sql.BatchUpdateException` and `java.sql.Statement`.

### 6.1. `getUpdateCounts()` can be short or full-length

Under JDBC, when a batch fails:

- A driver may **stop** at the failing statement; `counts` contains results only for statements executed so far.
- A driver may **continue** executing remaining statements; `counts` contains entries for all items, marking failed items with `EXECUTE_FAILED`.
- A driver may report `SUCCESS_NO_INFO` instead of exact row counts.
- Underlying causes may sit in `SQLException.getNextException()`, with DBMS/driver-specific `getErrorCode()/getSQLState()`.

**Never equate `counts.length` with committed rows.** Even items reported as successful remain *uncommitted* when the import runs under `autoCommit=false`. Always check transaction state and final commit/rollback.

### 6.2. Interpreting update count values

| Value | JDBC meaning | How all-or-nothing treats it |
|---|---|---|
| `0` | Statement affected zero rows | For single-row `INSERT`s, treat as contract breach and roll back |
| `1` | Statement affected one row | Matches a successful single-row `INSERT` |
| `2` or other count | Driver-reported affected rows | Reject for single-row insert contract when driver returns specific count != 1 |
| `Statement.SUCCESS_NO_INFO`, typically `-2` | Succeeded, exact count unknown | Acceptable when only driver success is needed; verify final postconditions |
| `Statement.EXECUTE_FAILED`, typically `-3` | Batch item failed | Roll back entire transaction |
| `BatchUpdateException` | Batch failure | Never commit partially executed items |

`SUCCESS_NO_INFO` cannot prove the affected row count was literally 1. Here, expected counts come from input size, while **UNIQUE/FK constraints** plus post-commit verification confirm invariants. If business logic strictly requires proving **each item** modified one row, drivers returning only `SUCCESS_NO_INFO` do not suffice; re-read rows or choose a different SQL approach.

### 6.3. Contextual error logging without leaking data

Helper to inspect the SQL exception chain:

```java
import java.sql.SQLException;

static void reportSqlError(SQLException failure) {
    for (SQLException current = failure;
         current != null;
         current = current.getNextException()) {

        System.err.printf(
            "SQL failure: state=%s vendorCode=%d%n",
            current.getSQLState(),
            current.getErrorCode()
        );
    }

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println(
            "Cleanup failure: "
            + suppressed.getClass().getSimpleName()
        );
    }
}
```

In production, use a structured logger with `importId`, authorized tenant, chunk index, and correlation ID; **never log full monetary payloads, sensitive documents, raw CSV lines, or passwords**. If `getNextException()` can contain an unusually long chain from a driver, cap the number of logged entries.

**Never classify errors by matching `getMessage()` strings.** PostgreSQL unique violations typically use SQLState `23505`; MySQL/MariaDB may return `23000` with vendor code `1062`. Across DBMSs, test error classification on real drivers rather than treating every SQL failure as “duplicate data.”

## 7. Do not let rollback or close errors mask the root cause

When a batch violates a constraint, a chain of failures can unfold:

```text
Primary:
  BatchUpdateException (constraint violation)
    |
    v
Cleanup:
  rollback() fails due to network disconnect
    |
    v
Further cleanup:
  Connection.close() also fails
```

Wrong code:

```java
catch (SQLException original) {
    connection.rollback(); // If rollback throws, original is lost.
    throw original;
}
```

Better code:

```java
catch (SQLException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
    throw original;
}
```

`try-with-resources` likewise attaches `close()` failures to the primary exception's `getSuppressed()` when the `try` block has already thrown. In `InventoryBatchImporter`, `primaryFailure` captures any reset failure if the transaction ended yet resetting connection state failed.

**Key point:** never blindly call `setAutoCommit(true)` after `rollback()` fails. JDBC can commit pending changes when switching auto-commit from false to true on an open transaction. The sample only resets when `transactionEnded` is set after a successful JDBC `commit()` or `rollback()`.

If `connection.close()` fails after `commit()` succeeded, the caller still receives an exception even though **data was persisted**. Retries must therefore rely on **reconciling `import_id` and `payload_hash`**, not merely on whether the method threw an exception.

## 8. Bounded rollback on broken connections and ambiguous commits

Business policy must distinguish two cases:

**Case A — failure before commit, rollback confirmed:** when all work sits inside a rollback-capable transaction, a successful `rollback()` ensures none of that import's changes remain committed. This is the normal all-or-nothing path.

**Case B — connection or commit failure, incomplete response:** a `SQLException` alone cannot prove whether the server received `COMMIT`. A best-effort rollback after a commit error **does not prove** the commit failed.

```mermaid
sequenceDiagram
    participant Java
    participant DB as Database
    Java->>DB: INSERT import_run + multiple INSERT inventory_items
    DB-->>Java: executeBatch OK (not committed yet)
    Java->>DB: COMMIT
    Note over DB: DB may have committed
    DB--xJava: Commit reply lost over network
    Note over Java: SQLException, state unknown
    Java->>DB: Do not blindly retry with new import_id
    Note over Java: Open fresh connection and reconcile import_id/hash
```

### 8.1. Reconciling over a fresh connection

A verification method querying committed state using a fresh connection from `DataSource`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record ImportSnapshot(
    String status, String payloadHash, int importedCount
) {}

static Optional<ImportSnapshot> findImport(
        DataSource dataSource,
        String authorizedTenantId,
        String importId
) throws SQLException {

    String sql = """
        SELECT status, payload_hash, imported_count
        FROM import_runs
        WHERE tenant_id = ? AND import_id = ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, authorizedTenantId);
        ps.setString(2, importId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            return Optional.of(new ImportSnapshot(
                rs.getString("status"),
                rs.getString("payload_hash"),
                rs.getInt("imported_count")
            ));
        }
    }
}
```

Decision procedure after a commit or close failure:

1. Close or let the pool evict the suspect connection; **never run reconciliation queries on the broken handle**.
2. Open a fresh connection and query by **`tenant_id + import_id`** after authorization.
3. If `COMPLETED` is found with matching hash and count, that proves the request committed per the import contract.
4. If the same ID exists with a **different** hash, report a conflict; never merge two distinct payloads.
5. If **no record** is found, the prior attempt is not guaranteed finished in every scenario: an in-flight transaction may still be committing, or isolation/replication lag may hide it temporarily.
6. If retrying, reuse the **same import ID and payload**, bounding attempts with backoff; the unique constraint prevents two commits for the same import ID.
7. If uncertainty persists, mark for reconciliation rather than declaring a guaranteed rollback.

**Never rely solely on a lagging replica immediately after a commit error** if replication lacks read-after-write guarantees. Reconciliation may need to query the primary/leader after a controlled wait.

### 8.2. Idempotency does not mean “catch duplicate and return success”

When inserting `import_runs` hits a key collision, verify **whether an import with the same payload already exists** and check its status. Never catch every duplicate key and return success, because a caller may have reused `import_id` for a different file. Compare `payload_hash`/counts and postconditions within the same tenant.

These checks must respect database/transaction isolation; under two concurrent requests, a unique constraint can force one request to block until the other commits or rolls back. Bound wait times and handle timeouts rather than retrying endlessly.

## 9. Numerical illustration: one failed batch does not necessarily fail every statement in the driver

Suppose `batchSize = 3` and there are seven SKUs:

```text
Chunk 1: A, B, C          -> executeBatch() OK
Chunk 2: D, E, F          -> E violates UNIQUE key
Chunk 3: G                -> not sent yet
```

Different drivers may report `counts` such as:

```text
Chunk 2 driver variant 1:
  getUpdateCounts() = [1]                 (stopped at E)

Chunk 2 driver variant 2:
  getUpdateCounts() = [1, -3, 1]          (continued to F)

The shapes above are illustrative, not guaranteed output of
PostgreSQL JDBC, MySQL Connector/J, or any specific driver.
```

In both variants, the **all-or-nothing** policy wants the exact same outcome: call `rollback()` on the transaction, leaving A, B, C, D, E, F, and G **unwritten** by that import request. If an older SKU E already existed in the database, it **remains intact** after rollback; rollback must never erase committed data from earlier imports.

### Tests must inspect database state, not just verify `rollback()` was called

A mocked unit test:

```java
verify(connection).rollback();
```

merely confirms a method call (given a suitable mocking framework and mock). It **does not prove rows were actually undone**. Integration tests must open a fresh connection and verify:

- No `import_runs` row exists for the failed import ID.
- Zero `inventory_items` rows were added by the failed import.
- Pre-existing data remains untouched.
- No connection remains leaked in the pool after the method exits.

## 10. Integration testing with real PostgreSQL in a container

This section uses Testcontainers and JUnit Jupiter to run tests against real PostgreSQL—far more trustworthy than mocks for verifying transactions, unique constraints, and mid-batch failures.

**Lab prerequisites:** JDK 17+, Maven/Gradle, Testcontainers 1.x matching `org.testcontainers.containers.PostgreSQLContainer`, JUnit Jupiter, PostgreSQL JDBC driver, and an authorized Docker-compatible runtime. With Testcontainers 2.x, artifact/package names may differ, so follow your project's version.

### 10.1. Starting the container and creating the schema

Place the example at `src/test/java/edu/jdbc/batch/InventoryBatchImporterTest.java` so Maven Surefire detects it under `mvn test`. If your project names integration tests `*IT.java`, configure Maven Failsafe (`mvn verify`) or your matching test discovery rules.

```java
package edu.jdbc.batch;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class InventoryBatchImporterTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("jdbc_batch_test")
            .withUsername("it_user")
            .withPassword("it_password");

    private static DataSource dataSource;
    private static InventoryBatchImporter importer;

    @BeforeAll
    static void createSchema() throws SQLException {
        PGSimpleDataSource source = new PGSimpleDataSource();
        source.setServerNames(
            new String[] { POSTGRES.getHost() }
        );
        source.setPortNumbers(
            new int[] { POSTGRES.getMappedPort(5432) }
        );
        source.setDatabaseName(POSTGRES.getDatabaseName());
        source.setUser(POSTGRES.getUsername());
        source.setPassword(POSTGRES.getPassword());

        dataSource = source;
        importer = new InventoryBatchImporter(dataSource, 2);

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            statement.execute("""
                CREATE TABLE import_runs (
                    tenant_id VARCHAR(36) NOT NULL,
                    import_id VARCHAR(80) NOT NULL,
                    payload_hash CHAR(64) NOT NULL,
                    status VARCHAR(16) NOT NULL
                        CHECK (status IN ('STARTED', 'COMPLETED')),
                    imported_count INTEGER NOT NULL
                        CHECK (imported_count >= 0),
                    PRIMARY KEY (tenant_id, import_id)
                )
                """);

            statement.execute("""
                CREATE TABLE inventory_items (
                    tenant_id VARCHAR(36) NOT NULL,
                    sku VARCHAR(80) NOT NULL,
                    quantity INTEGER NOT NULL CHECK (quantity >= 0),
                    unit_price NUMERIC(12, 2) NOT NULL
                        CHECK (unit_price >= 0),
                    import_id VARCHAR(80) NOT NULL,
                    PRIMARY KEY (tenant_id, sku),
                    FOREIGN KEY (tenant_id, import_id)
                        REFERENCES import_runs (tenant_id, import_id)
                )
                """);
        }
    }

    @BeforeEach
    void resetFixture() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            // Delete child table before parent due to FOREIGN KEY.
            statement.execute("DELETE FROM inventory_items");
            statement.execute("DELETE FROM import_runs");
        }
    }

    @Test
    void importsMultipleChunksThenCommitsOnce()
            throws SQLException {

        List<InventoryBatchImporter.Row> rows = List.of(
            row("P-1", 10, "1.00"),
            row("P-2", 20, "2.00"),
            row("P-3", 30, "3.00"),
            row("P-4", 40, "4.00"),
            row("P-5", 50, "5.00")
        );

        InventoryBatchImporter.ImportResult result =
            importer.importAll("tenant-A", "import-success", rows);

        assertEquals(5, result.importedCount());
        assertEquals(64, result.payloadHash().length());

        try (Connection verify = dataSource.getConnection()) {
            assertEquals(
                5L,
                countForImport(
                    verify, "tenant-A", "import-success"
                )
            );
            assertEquals(
                "COMPLETED",
                statusForImport(
                    verify, "tenant-A", "import-success"
                )
            );
        }
    }

    @Test
    void duplicateInSecondChunkRollsBackEarlierChunk()
            throws SQLException {

        seedExistingSku("tenant-A", "EXISTS");

        List<InventoryBatchImporter.Row> rows = List.of(
            row("NEW-1", 10, "10.00"),
            row("NEW-2", 20, "20.00"),
            row("EXISTS", 30, "30.00"),
            row("NEW-4", 40, "40.00")
        );

        SQLException failure = assertThrows(
            SQLException.class,
            () -> importer.importAll(
                "tenant-A", "import-failed", rows
            )
        );

        // Driver may wrap error in BatchUpdateException.
        // Do not assert exact message; verify data postconditions.
        assertNotNull(failure);

        try (Connection verify = dataSource.getConnection()) {
            assertEquals(
                0L,
                countForImport(
                    verify, "tenant-A", "import-failed"
                )
            );
            assertNull(statusForImport(
                verify, "tenant-A", "import-failed"
            ));
            assertEquals(
                1L,
                countSku(verify, "tenant-A", "EXISTS")
            );
            assertEquals(
                0L,
                countSku(verify, "tenant-A", "NEW-1")
            );
        }
    }

    @Test
    void invalidInputIsRejectedBeforeAnyDatabaseWrite()
            throws SQLException {

        assertThrows(
            IllegalArgumentException.class,
            () -> importer.importAll(
                "tenant-A",
                "bad-input",
                List.of(row("SKU-NEG", -1, "9.00"))
            )
        );

        try (Connection verify = dataSource.getConnection()) {
            assertNull(statusForImport(
                verify, "tenant-A", "bad-input"
            ));
        }
    }

    @Test
    void sameImportIdCannotCreateSecondCommittedImport()
            throws SQLException {

        List<InventoryBatchImporter.Row> rows =
            List.of(row("SKU-1", 1, "10.00"));

        importer.importAll("tenant-A", "stable-id", rows);

        assertThrows(
            SQLException.class,
            () -> importer.importAll(
                "tenant-A", "stable-id", rows
            )
        );

        // Importer deliberately throws conflict; service layer can
        // reconcile hash to return an idempotent outcome.
        try (Connection verify = dataSource.getConnection()) {
            assertEquals(
                1L,
                countForImport(verify, "tenant-A", "stable-id")
            );
            assertEquals(
                "COMPLETED",
                statusForImport(verify, "tenant-A", "stable-id")
            );
        }
    }

    private static InventoryBatchImporter.Row row(
            String sku, int quantity, String price
    ) {
        return new InventoryBatchImporter.Row(
            sku, quantity, new BigDecimal(price)
        );
    }

    private static void seedExistingSku(
            String tenantId,
            String sku
    ) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            try (PreparedStatement run =
                     connection.prepareStatement("""
                         INSERT INTO import_runs (
                             tenant_id, import_id, payload_hash,
                             status, imported_count
                         ) VALUES (?, 'seed', ?, 'COMPLETED', 1)
                         """)) {
                run.setString(1, tenantId);
                run.setString(2, "0".repeat(64));
                run.executeUpdate();
            }

            try (PreparedStatement item =
                     connection.prepareStatement("""
                         INSERT INTO inventory_items (
                             tenant_id, sku, quantity,
                             unit_price, import_id
                         ) VALUES (?, ?, 7, 7.00, 'seed')
                         """)) {
                item.setString(1, tenantId);
                item.setString(2, sku);
                item.executeUpdate();
            }
        }
    }

    private static long countForImport(
            Connection connection, String tenantId, String importId
    ) throws SQLException {
        try (PreparedStatement statement =
                 connection.prepareStatement("""
                     SELECT COUNT(*)
                     FROM inventory_items
                     WHERE tenant_id = ? AND import_id = ?
                     """)) {

            statement.setString(1, tenantId);
            statement.setString(2, importId);

            try (ResultSet rs = statement.executeQuery()) {
                assertTrue(rs.next());
                return rs.getLong(1);
            }
        }
    }

    private static long countSku(
            Connection connection, String tenantId, String sku
    ) throws SQLException {
        try (PreparedStatement statement =
                 connection.prepareStatement("""
                     SELECT COUNT(*)
                     FROM inventory_items
                     WHERE tenant_id = ? AND sku = ?
                     """)) {

            statement.setString(1, tenantId);
            statement.setString(2, sku);

            try (ResultSet rs = statement.executeQuery()) {
                assertTrue(rs.next());
                return rs.getLong(1);
            }
        }
    }

    private static String statusForImport(
            Connection connection, String tenantId, String importId
    ) throws SQLException {
        try (PreparedStatement statement =
                 connection.prepareStatement("""
                     SELECT status FROM import_runs
                     WHERE tenant_id = ? AND import_id = ?
                     """)) {

            statement.setString(1, tenantId);
            statement.setString(2, importId);

            try (ResultSet rs = statement.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }
}
```

### 10.2. Why does this test prove rollback rather than just simulating it?

In `duplicateInSecondChunkRollsBackEarlierChunk()`:

1. The fixture committed SKU `EXISTS` under import `seed`.
2. The new import runs with `batchSize=2`.
3. Batch 1 inserts `NEW-1` and `NEW-2`; barring errors, the driver executed those inserts **inside an uncommitted transaction**.
4. Batch 2 contains `EXISTS` and `NEW-4`; `EXISTS` violates `PRIMARY KEY (tenant_id, sku)`.
5. `importAll()` throws `SQLException` and rolls back the **entire transaction**, not just batch 2.
6. The test opens a fresh connection to confirm `NEW-1` does not exist, no new import run exists, and the older `EXISTS` row remains.

The test verifies **postconditions on a real database**. If the code accidentally committed after batch 1, the test catches `NEW-1` still present. If rollback accidentally wiped pre-committed seed data, the test catches that too.

**PostgreSQL note:** once a SQL error occurs inside a transaction, PostgreSQL places the transaction into an aborted state requiring `ROLLBACK` before proceeding. Never write code that inspects successful counts and tries to keep executing statements on that broken transaction without rolling back per DBMS semantics.

### 10.3. Test and container isolation

`@BeforeEach` clears tables assuming tests run **sequentially on the same test database**. If JUnit is configured for parallel execution, two tests running `DELETE` concurrently will corrupt each other. For parallelism, use separate schemas/containers, disjoint dataset IDs, and proper transaction lifecycles—never sprinkle `Thread.sleep()` to hide races.

`PGSimpleDataSource` is not a connection pool. It works well for verifying raw SQL/transaction semantics. If production uses HikariCP, add pool integration tests verifying auto-commit resets, connection invalidation, and acquisition timeouts.

**Never point destructive table-wiping or fault-inducing batch tests at development/production databases.** Testcontainers must bind dynamically to the container host/port and never fall back to a real URL when Docker is unavailable.

## 11. When partial success is desired: change policy, don't “patch” rollback

Some applications importing logs, events, or partner feeds allow a few bad rows while persisting valid ones. That is a fundamentally different requirement from all-or-nothing.

Example **commit-per-chunk policy**:

```text
Chunk 1: 200 rows -> executeBatch() -> commit() -> checkpoint 200
Chunk 2: 200 rows -> executeBatch() -> commit() -> checkpoint 400
Chunk 3: error    -> rollback() ONLY chunk 3
Chunk 4: depending on policy, continue or stop

Result:
- Chunks 1–2 are committed and cannot be rolled back by chunk 3's error.
- Overall import status may be PARTIAL/FAILED.
- Retries must know which chunks committed to avoid duplicating rows.
```

**Do not simply take `InventoryBatchImporter` and sprinkle `commit()` after every `flushBatch()` without redesigning the contract**, because:

- `import_runs` may stay committed with status `STARTED`.
- Later rollbacks cannot undo already-committed chunks.
- Concurrent readers can observe half-imported data.
- Retrying will collide on UNIQUE constraints for old chunks' SKUs or overwrite data depending on SQL.
- “Import finished” no longer means the whole file was saved.

Proper partial success needs dedicated **chunk status/checkpoint tables** with one transaction per chunk.

### 11.1. Suggested checkpoint schema

```sql
CREATE TABLE import_chunks (
    tenant_id       VARCHAR(36) NOT NULL,
    import_id       VARCHAR(80) NOT NULL,
    chunk_no        INTEGER NOT NULL,
    payload_hash    CHAR(64) NOT NULL,
    status          VARCHAR(16) NOT NULL
                    CHECK (status IN ('COMPLETED', 'FAILED')),
    row_count       INTEGER NOT NULL CHECK (row_count >= 0),
    PRIMARY KEY (tenant_id, import_id, chunk_no)
);
```

Recording a `COMPLETED` checkpoint **inside the same transaction** as that chunk's rows proves the chunk committed whenever its checkpoint exists. If a chunk fails and rolls back, no completed checkpoint exists. Error details can be recorded in a **separate transaction**, explicitly keeping the failed chunk's business rows unmodified.

A partial-success workflow:

1. Parse input into chunks with **stable sequence numbers**, storing each chunk's hash.
2. For each chunk not yet confirmed `COMPLETED`, borrow a connection and start a transaction.
3. Within that transaction, write that chunk's rows and checkpoint.
4. If the batch succeeds, commit the chunk; on failure, roll back the chunk.
5. After each confirmed commit, advance progress; on ambiguous commit, reconcile via `(tenant_id, import_id, chunk_no)` and hash.
6. Stop or proceed according to policy: **fail-fast** on the first bad chunk, or **collect-errors** and move to subsequent chunks after closing the failed transaction.
7. Transition overall status to `COMPLETED` only when all chunks satisfy the contract.

**In PostgreSQL, a failed chunk cannot keep using the same aborted transaction.** If you must skip a single bad row and continue, consider savepoints or isolated SQL, verifying `supportsSavepoints()` and DBMS semantics; never assume `BatchUpdateException` lets you “keep the good rows” in an aborted transaction without proper savepoint handling.

### 11.2. When to use savepoints?

JDBC provides:

```java
Savepoint checkpoint = connection.setSavepoint();

try {
    executeOneChunk(connection);
} catch (SQLException failure) {
    connection.rollback(checkpoint);
    // After rolling back to savepoint, decide whether to continue or
    // stop based on contract and DBMS/driver support.
}
```

This is an **illustrative skeleton**, not a full program. `setSavepoint()` requires a savepoint-capable transaction; `executeOneChunk()` and resource cleanup belong to the caller. Savepoints roll back part of the **same uncommitted transaction**, yet:

- They do not **commit** earlier chunks while the outer transaction remains open.
- They provide no independent isolation between database connections.
- They cannot recover every error type if the DBMS/driver lacks savepoint support for that case.
- A `BatchUpdateException` does not always pinpoint a single failing row for safe retry.

Use savepoints when business rules accept skipping failed parts while still wanting **one final commit**; use separate per-chunk transactions when you need **partial committed progress**. These two policies differ and must be stated clearly.

## 12. Large CSV files, memory, and performance

The main code uses `List<Row>` to keep the exercise readable and allow full pre-transaction validation. For multi-million-row files, avoid loading the entire file into heap just to feed a JDBC batch.

### 12.1. Streaming parsers

A realistic pipeline can look like:

```text
File/InputStream
  -> CSV parser supporting quotes, escapes, encoding
  -> validate each Row
  -> update incremental hash/checksum per chosen standard
  -> addBatch() to PreparedStatement
  -> executeBatch() every N rows
  -> final commit() at end of import for all-or-nothing
```

Never use `String.split(",")` to parse real CSV: values containing commas, quoted newlines, or escaped quotes will break. Use a reliable CSV parser library matching your data requirements. **Cap column counts, field lengths, row counts, and total bytes** so malformed inputs cannot exhaust memory.

If the input is a single-pass stream, retrying the **same payload** after a connection failure requires a replayable source: store the file in staging with checksum/retention policies or ensure the source message can be redelivered. Never retry mid-transaction from a partially consumed stream without knowing position and content.

### 12.2. Where memory accumulates

| Area | Risk | Control |
|---|---|---|
| CSV parser | Loading entire file into a `List` or unbounded field | Streaming parser, field-size and row-count caps |
| Java validation | `HashSet` holding every SKU for duplicate detection | Consider bounded staging + UNIQUE constraint instead of holding all SKUs in RAM |
| JDBC driver | Batch parameter buffers, large SQL rewrites | Sensible batch size, flush/clear, measure allocations |
| Database | Long transactions, WAL/redo growth, index maintenance, locks | Evaluate throughput, isolation, transaction size |
| Logging | Dumping full errors/files or every row | Log summaries, restrict sensitive data |
| HTTP client | Uploading uncommitted files or holding responses | Staged uploads, deadlines, explicit job states |

Calling `executeBatch()` **does not mean zero RAM overhead**. Drivers may buffer batch data before sending, and long transactions retain more database state.

### 12.3. Choosing `batchSize` by measurement

A controlled experiment:

| Scenario | Batch size | What to measure |
|---|---:|---|
| A | 1 | Baseline equivalent to unbatched statement loop |
| B | 50 | Throughput, p95 latency, number of batch calls |
| C | 200 | Throughput, Java heap, pool occupancy |
| D | 500 | Commit duration, driver memory, lock/WAL impact |
| E | 1000 | Does it exceed packet/driver/DBMS limits? |

Keep **dataset, driver, DBMS, row count, transaction policy, and constraints identical**; never compare `autoCommit=true` on one run with all-or-nothing on another and attribute the difference to batch size.

Also observe:

- Parsing/validation time, time from first to last `executeBatch()`, and `commit()` time.
- Actual committed row counts, not just summed update counts.
- Peak heap, GC activity, and driver buffer size.
- DBMS CPU/I/O/redo-WAL, lock waits, and transaction duration.
- Active/pending pool connections and impact on concurrent requests.
- Retry rates, duplicate rates, and real-world error causes.

If huge batches trigger DBMS timeouts or prolonged locks, reducing batch size **can help**, yet if a single transaction still wraps a giant import, long-transaction problems remain. Revisit input caps or chunked-commit policies per business needs.

## 13. Failure scenarios and handling decisions

| Failure | Phase | What must all-or-nothing do? |
|---|---|---|
| Blank SKU / negative qty / invalid price | Pre-JDBC validation | Reject input; never start a transaction |
| Duplicate SKU within same file | Pre-JDBC validation | Report clear error; run no SQL |
| SKU already exists in DB | `executeBatch()` | Catch constraint error; roll back entire transaction |
| Foreign key violation | `executeBatch()` | Roll back entire transaction; check tenant/import scope |
| Connection dropped mid-batch | `executeBatch()` or reading reply | Treat handle as suspect; attempt rollback/close; do not assert commit state |
| Unexpected update count | After `executeBatch()` | Do not commit; roll back and inspect driver/SQL |
| Run status update fails | `markCompleted()` | Roll back both inventory rows and import run |
| Rollback fails | Cleanup | Attach suppressed, keep auto-commit off, alert pool/infra |
| Close fails after commit | Post-`commit()` cleanup | Reconcile by import ID; do not assume data was lost |
| Commit reply lost | `commit()` | State is **unknown**; use fresh connection and idempotency to reconcile |
| Retry with same import ID and payload | `insertImportRun()` hits duplicate | Read committed status/hash before deciding |
| Retry with same import ID, different payload | Reconciliation | Return conflict; never overwrite under the same ID |
| DBMS out of space / transaction too big | Batch/commit | Roll back if possible; alert ops, adjust load/policy |
| User cancels mid-import | In progress | Signal stop, transaction owner rolls back; `cancel()` alone does not guarantee rollback |
| External audit sent an email | Before transaction finished | JDBC rollback cannot unsend email; use outbox/saga/compensation |

### Cancellation and timeouts are not automatic rollbacks

`Statement.setQueryTimeout()` and `Statement.cancel()` ask the driver to cancel SQL, yet transaction state depends on the DBMS and driver. `Future.cancel(true)` also does not guarantee the server stopped executing the statement. In an import workflow, manage deadlines, cancellation, and cleanup in the service layer so a cancelled task does not hold a connection indefinitely.

If `commit()` or `rollback()` hangs due to network issues, use network/socket timeouts or driver/pool invalidation/abort mechanisms verified in testing. Never keep reusing a broken handle for further imports.

## 14. Avoiding security and correctness bugs in batch imports

**Parameterized batch SQL does not automatically enforce authorization.**

- `authorizedTenantId` must come from a verified principal/context—never trust arbitrary client-supplied strings.
- Every table, `INSERT`, reconciliation `SELECT`, and composite key must be scoped to the authorized tenant.
- `sku`, `quantity`, and `unitPrice` are **values** bound via `PreparedStatement`; never concatenate CSV text into SQL.
- Never take dynamic table or schema names from import files. If routing by tenant is needed, use a trusted registry/allowlist and appropriate DB roles.
- Enforce limits on file size, row count, SKU length, batch count, and concurrent import requests.
- When imported text columns are later exported to spreadsheets, guard against **CSV formula injection** at export time—a distinct threat from SQL injection.
- Protect imported data with access controls, and ensure status-lookup APIs never leak another tenant's runs or hashes.
- If changing create-only to UPSERT, define conflict targets, precedence among duplicate rows, idempotency, and authorization rules.
- When importing across related tables, order batches to satisfy FKs (parents before children). Under all-or-nothing, **all related tables share the same transaction**.

### 14.1. Why doesn't SQL rollback undo everything?

A JDBC transaction only protects changes inside the database/connection participating in that transaction. It never rolls back:

- Files written to object storage.
- Sent emails or webhooks.
- Messages published to a broker.
- Operations on a **second `DataSource`** with an independent transaction.
- Logs shipped to external systems.

If an import must produce files, database rows, and events together, consider **staging + the outbox pattern**: write outbox rows in the same transaction as data, and let a worker publish only after commit. For external actions completed before a DB rollback, implement dedicated compensation or error-recovery workflows.

## 15. Deeper testing: fault injection and business invariants

Basic tests do not cover every asynchronous failure mode. Expand your test matrix:

| Test | How to induce fault | What to verify |
|---|---|---|
| Failure before opening connection | Invalid SKU/price | Zero run or inventory rows created |
| Failure at start of batch 1 | UNIQUE conflict on row 1 | Rollback; seed data intact |
| Failure mid-batch 2 | UNIQUE conflict on row 3 with `batchSize=2` | Zero rows remain from batch 1 |
| Failure at end of final batch | Conflict on last row | Zero rows remain from any batch |
| Failure after all batches | Block `markCompleted()` via constraint/test fault | Zero rows remain after rollback |
| Rollback failure | Fake/fault proxy throwing `SQLException` on `rollback()` | Original stays primary; rollback exception in `suppressed` |
| `close()` failure | Resource test double | Proper Java suppressed-exception semantics |
| Pool exhaustion | Hold enough connections in test pool | Bounded acquisition timeout, no infinite hang |
| Disconnect before commit | Fault proxy / test DB restart | Never claim commit outcome without evidence |
| Lost commit reply | Inject fault around commit | Reconcile by import ID/hash before retry |
| Concurrent retry | Two requests with same `import_id` | Cannot create two committed import runs |
| Two tenants with same SKU | Same SKU across different tenants | No false conflict if schema permits |
| Same import ID, different hash | Retry with altered payload | Conflict returned, not silently reused |
| Partial trailing batch | N = batchSize + 1 | Trailing row still gets inserted |
| Repeated suite runs | Run tests in varied orders | Independent fixtures, no leftover state |

**Classifying errors in tests:** assert database postconditions after commit/rollback first, then add SQLState/vendor code assertions per target DBMS. Never assert exact message strings like `duplicate key value violates...`, as messages can change.

On PostgreSQL, `BatchUpdateException` may contain linked exceptions and update-count arrays that vary by driver configuration. Differing output shapes from an example **do not mean** rollback failed; what matters is that code never commits when an item fails and post-rollback database state upholds all invariants.

### 15.1. Avoiding “false passes” from reusing the same connection

When verifying commit or rollback, **re-read on a fresh connection** borrowed after the import method returns or throws. Reading on a connection still inside the transaction can observe uncommitted changes and mislead the test.

With a connection pool, a newly borrowed connection might reuse the same underlying physical session; what matters is that **the prior transaction finished and the new logical handle begins in a clean state**, not Java object identity.

### 15.2. Running tests across multiple DBMSs

Even standard `DataSource` and `PreparedStatement` code can behave differently regarding:

- `BatchUpdateException.getUpdateCounts()`.
- Batch rewriting, size limits, and generated keys.
- `DECIMAL` precision/scale and `CHECK` enforcement.
- SQLState codes on unique/FK violations.
- Transactional DDL and storage engines.
- When constraint violations surface and rollback behavior.

If a product claims support for both PostgreSQL and MySQL, run the **same contract integration tests** against both engines using target-specific migrations/schemas. Never rely on in-memory H2 to prove mid-batch failures roll back identically to production.

## 16. Design recommendations when using Spring or frameworks

The main lab uses plain JDBC to make every step explicit. If using Spring `JdbcTemplate` or `NamedParameterJdbcTemplate`:

- Spring provides `batchUpdate()` helpers and JDBC resource management.
- The service owns transactions via `@Transactional` tied to the `DataSource`'s transaction manager; repositories never `commit()`.
- `DataAccessException` may wrap `BatchUpdateException`/`SQLException`; preserve causes and SQLState for diagnostics.
- All DAOs in a use case must share **the same Spring transaction**; never call `dataSource.getConnection()` directly for a standalone connection and `commit()`.
- `@Transactional` has rollback rules (unchecked exceptions roll back by default; checked exceptions require explicit configuration); never assume every exception rolls back automatically.
- Rollback tests must invoke the service **through the Spring proxy/transaction interceptor**; instantiating `new Service(...)` directly bypasses annotations.

**The business contract remains unchanged:** all rows commit together or roll back together; frameworks only change how connections, statements, and transactions are wired.

## 17. Extended hands-on exercises

1. **Read the contract:** describe the difference between batch, chunk, and transaction. Explain why six `executeBatch()` calls can still roll back together.
2. **Create the schema:** deploy `import_runs` and `inventory_items` with composite keys, unique constraints, CHECKs, and FKs; verify a row cannot reference another tenant's import.
3. **Write basic import:** implement `InventoryBatchImporter`, import 5 rows with `batchSize=2`, and verify three flushes with one final commit.
4. **Test mid-file rollback:** seed `EXISTS` and place that SKU in batch 2. Use a fresh connection to verify batch 1's SKUs are gone after failure.
5. **Inspect update counts:** log `counts[]` in your test environment on successful insert; trigger a unique violation and inspect `BatchUpdateException.getUpdateCounts()`. Never equate counts with committed rows.
6. **Cleanup errors:** simulate `rollback()` or `close()` throwing after `executeBatch()` fails; confirm the primary exception is preserved and cleanup errors appear in `suppressed`.
7. **Unknown commit:** simulate a lost reply at commit, query `import_runs` on a fresh connection by tenant and import ID, and check hash/count before deciding on retry.
8. **Input sizes:** test 0, 1, 199, 200, 201, and 20,000 rows; observe trailing batches, input caps, duration, and memory.
9. **Batch size benchmark:** run sizes 1/50/200/500/1000 on the same dataset, recording throughput, latency, peak heap, and commit duration without changing transaction policy.
10. **Duplicate SKUs in input:** put `SKU-X` twice in the input before opening a connection and verify pre-validation rejects it. Discuss how collation affects whether `sku-x` and `SKU-X` collide in the DBMS.
11. **Build a streaming version:** use a real CSV parser instead of `split(",")`, stream batches into the statement, and stage the source file durably so retries remain possible.
12. **Partial-success policy:** design an `import_chunks` table and switch to per-chunk commits. Define `PARTIAL` state, checkpoints, and cases where committed chunks cannot be rolled back.
13. **Savepoints:** experiment with `Connection.setSavepoint()` to roll back a single chunk inside a shared transaction; contrast “skip bad chunk and commit once” with “commit per chunk.”
14. **Multi-tenant isolation:** run two imports sharing the same SKUs across two different tenants, proving neither blocks the other nor reads cross-tenant status.
15. **CI integration:** run PostgreSQL Testcontainers tests in CI with a Docker-compatible runtime; pin driver/image versions per project policy and never fall back to a real database if containers are unavailable.

### Pre-implementation checklist for batch imports

- [ ] **Failure policy is written down:** all-or-nothing, fail-fast, partial success, or collect-errors.
- [ ] `batchSize` is bounded and benchmarked, never assumed “bigger is always better.”
- [ ] All statements of an all-or-nothing import share the **same connection**.
- [ ] `setAutoCommit(false)` executes before any rollback-eligible changes.
- [ ] Only **one final `commit()`** runs for all-or-nothing—never per chunk.
- [ ] Partial final batches still call `executeBatch()`.
- [ ] `BatchUpdateException` is never swallowed and update counts are interpreted accurately.
- [ ] Unexpected update counts, constraint violations, or SQL errors roll back the whole transaction.
- [ ] Rollback/close errors preserve the primary exception via `suppressed`.
- [ ] Auto-commit is never re-enabled when rollback may not have finished.
- [ ] Import ID is stable, hash/payload contracts are explicit, and ambiguous commits are reconciled.
- [ ] UNIQUE/FK/CHECK constraints exist and are tested on a transactional DBMS/storage engine.
- [ ] Tenant is authorized before any SQL, and all keys/reconciliation queries are tenant-scoped.
- [ ] Huge files are not held completely in RAM if large imports are required.
- [ ] CSV parsing handles quotes, escapes, encoding, and size limits safely.
- [ ] Tests against a real database verify **post-rollback state**, not just mocked calls.
- [ ] External side effects (files/email/events) have their own policy rather than relying on JDBC rollback.
- [ ] Timeouts, connection pools, cancellation, and recovery are tested on the target driver.

**Completion criteria:** the learner builds a JDBC batch import pipeline with validation, schema constraints, `PreparedStatement.addBatch()`/`executeBatch()`, update count and `BatchUpdateException` handling; wraps all chunks in **one transaction** with a single final `commit()` and full `rollback()` on failure; preserves the primary exception if cleanup fails; uses import ID/hash to reconcile retries and ambiguous commits; proves behavior with real-database integration tests; and accurately distinguishes all-or-nothing from per-chunk commits with checkpoints when partial success is permitted.
