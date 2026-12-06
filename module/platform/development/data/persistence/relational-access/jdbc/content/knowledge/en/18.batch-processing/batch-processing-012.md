# Distinguishing JDBC Batching From DBMS-Specific Bulk Loading Mechanisms

Java applications often need to write hundreds to millions of records to a relational database. In **JDBC**, `PreparedStatement.addBatch()` combined with `executeBatch()` is the standard way to group multiple SQL statements and reduce database communication overhead. However, many database management systems also provide dedicated **bulk loading** mechanisms, such as PostgreSQL `COPY`, MySQL `LOAD DATA`, SQL Server `BULK INSERT`, or Oracle SQL*Loader. Both approaches process large volumes of data, yet **their execution paths, portability, input formats, error reporting, and optimization tools can differ substantially**.

This lesson belongs to the **Batch Processing** chapter of the JDBC module. Its goal is to choose the right tool for CRUD operations, data ingestion, system synchronization, error handling, and performance tuning—while also knowing how to implement a maintainable Java solution using `DataSource`, parameterized SQL, `PreparedStatement`, transactions, and result verification.

## 1. Two Concepts to Keep Separate

### JDBC Batch: Multiple SQL Executions Through the Standard API

With `PreparedStatement`, you prepare **one SQL template** with `?` placeholders, bind multiple parameter sets, call `addBatch()` for each set, and submit the batch with `executeBatch()`:

```java
String sql = "INSERT INTO catalog_items (id, name, unit_price) "
           + "VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);
    ps.setString(2, "Study Desk");
    ps.setBigDecimal(3, new java.math.BigDecimal("450.00"));
    ps.addBatch();

    ps.setLong(1, 102L);
    ps.setString(2, "Office Chair");
    ps.setBigDecimal(3, new java.math.BigDecimal("720.00"));
    ps.addBatch();

    int[] counts = ps.executeBatch();
    // The counts array matches the order of the two addBatch() calls.
}
```

This is still **SQL execution via JDBC**. `executeBatch()` groups multiple operations at the API level, but **does not promise** that the DBMS sees a single `INSERT` statement, a single network transmission, or a special loading algorithm. Drivers may send statements in packets, pipeline them, or **rewrite multiple INSERTs into a multi-row VALUES INSERT** if supported and configured; exact mechanics are not guaranteed to be identical across drivers.

JDBC batching works for many `INSERT`, `UPDATE`, and `DELETE` tasks as long as the statement type and driver support batching. Do not use it to group queries returning a `ResultSet` as a way to read multiple independent result sets; `executeBatch()` is designed for update statements or supported DDL, and may throw `BatchUpdateException` if a statement is invalid for batching.

### Bulk Loading: Dedicated DBMS Ingestion Path

A bulk loader typically feeds the DBMS data **via a stream or file** over a specialized protocol/syntax designed to insert massive row volumes, rather than having the Java application bind parameter sets on a `PreparedStatement`.

Conceptual view:

```text
JDBC batch:
  Java objects → setXxx(?) → addBatch → executeBatch
  → JDBC driver → SQL engine → target table

DBMS bulk loading:
  CSV / stream / data file → dedicated loader or protocol
  → DBMS bulk reader and writer → target / staging table
```

Bulk loaders can optimize data transfer and parsing, and in certain modes can optimize table writes. **Not every bulk loader outperforms every JDBC batch in every scenario**: indexes, triggers, constraints, data size, transactions, logging settings, and the database itself determine actual performance.

## 2. Comparison Table Along Common Decision Criteria

| Criterion | JDBC batch (`addBatch/executeBatch`) | DBMS-specific bulk loader |
| --- | --- | --- |
| **API** | Standard JDBC API, programmed in Java with `Connection` and `Statement`/`PreparedStatement`. | SQL command, driver-specific protocol, CLI utility, or vendor-specific API. |
| **Data source** | Java objects and prepared SQL parameters. | Usually CSV/text/binary files or a data stream. |
| **Portability** | Relatively high, though performance and batch details depend on the driver. | Lower: syntax, permissions, formats, and controls differ by DBMS. |
| **Operation types** | Fits parameterized `INSERT`, `UPDATE`, and `DELETE`. | Usually focused on **loading/inserting many rows**; needs staging/merge for complex updates. |
| **Data types** | `setLong`, `setBigDecimal`, `setTimestamp`, `setObject`, etc., delegating mapping to the driver. | Must define decoding rules, column delimiters, quoting, `NULL`, numbers, and timestamps. |
| **Per-record control** | Application knows `addBatch` order; `executeBatch` returns count arrays when supported. | Failing-row detail depends on the tool; may write logs/reject files or abort the entire load. |
| **Transactions** | Controlled via `setAutoCommit(false)`, `commit`, `rollback`. | Depends on DBMS and invocation: some run inside transactions, others have separate commit modes or limited rollback. |
| **Performance** | Reduces overhead compared to one SQL round trip per row; tunable further via driver options. | Can offer major gains for huge volumes from matching sources; benchmark with exact settings. |
| **Generated keys** | Has `getGeneratedKeys()`, though batch support and ordering vary by driver. | Usually requires separate key reconciliation if source data lacks business keys. |
| **Deployment/Operations** | Requires no special file-loading privileges or external tools. | May require DBMS privileges, server/client file access, security settings, and dedicated libraries/tools. |

Importantly, **JDBC batching and bulk loaders are not mutually exclusive**. A system can use batching for routine writes of a few hundred rows while using a bulk loader into a staging table for periodic imports of millions of records, followed by SQL validation and merging.

## 3. Examples of Common Bulk Mechanisms

| DBMS | Representative mechanism | Key considerations |
| --- | --- | --- |
| **PostgreSQL** | `COPY FROM`, `COPY FROM STDIN`; PostgreSQL driver provides a dedicated Copy API. | `COPY FROM STDIN` receives client data over a specialized protocol; distinct from `COPY FROM 'file'` which reads files on the DB server. |
| **MySQL** | `LOAD DATA INFILE`, `LOAD DATA LOCAL INFILE`. | `LOCAL` reads client-side files and carries specific security settings/requirements; do not enable casually. |
| **Microsoft SQL Server** | `BULK INSERT`, `bcp` utility, driver bulk-copy APIs. | `BULK INSERT` generally works with files accessible to the SQL Server host; bulk-copy APIs stream data from the client. |
| **Oracle Database** | **SQL*Loader** utility, external tables, direct-path load depending on tool/mode. | Typically requires control files, table setup, privileges, error logs, and dedicated load modes. |

These are **technology identification examples**, not an exhaustive list or a claim that they share identical traits. Even within one DBMS, different bulk modes vary in locking, triggers, constraints, transaction logging, privileges, and data validation.

### SQL Example Using PostgreSQL Syntax

```sql
COPY staging_items (import_id, item_id, name, unit_price)
FROM STDIN
WITH (FORMAT csv, HEADER true);
```

This statement indicates a CSV stream sent from the **client** to PostgreSQL using the `COPY` protocol; the SQL snippet alone **does not** mean you simply call `PreparedStatement.executeBatch()` or `executeUpdate()` passing CSV lines to `?` parameters. From a Java app using the PostgreSQL JDBC Driver, you can use the driver's `CopyManager`/`PGConnection.getCopyAPI()` after adding the PostgreSQL dependency. This is a **PostgreSQL-specific API**; there is no standard `copyIn` method on every `java.sql.Connection`.

When the source is a **server-side file**, PostgreSQL provides `COPY ... FROM '/path-on-server'`. That requires server-side file access and DBMS privileges; a file path on the machine running the Java application does not automatically map to a path on the DB server.

### Illustrative Examples With MySQL and SQL Server

```sql
-- MySQL: illustrative syntax; driver/server must allow LOCAL.
LOAD DATA LOCAL INFILE '/path/on-client/items.csv'
INTO TABLE staging_items
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(import_id, item_id, name, unit_price);
```

```sql
-- SQL Server: illustrates server-side file reading.
BULK INSERT dbo.staging_items
FROM 'C:\data\items.csv'
WITH (FORMAT = 'CSV', FIRSTROW = 2);
```

These illustrative commands **cannot be swapped interchangeably**. Character encoding, line endings, quoting, file permissions, directories, and parsing options must be tailored to the specific DBMS. Never take file paths or bulk control SQL from untrusted input and concatenate strings directly.

## 4. Standard JDBC Example: Controlled Batch Loading

Suppose the target table is:

```sql
CREATE TABLE catalog_items (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL CHECK (unit_price >= 0)
);
```

The Java code below demonstrates processing a `List` of products via JDBC, **sending batches of 500 rows while calling `commit` once only when all data is valid and accepted by the DBMS**. Every `INSERT` uses parameters and checks update counts before confirming.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class CatalogBatchImporter {
    private static final int BATCH_SIZE = 500;
    private final DataSource dataSource;

    public CatalogBatchImporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void importAll(List<Item> items) throws SQLException {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty()) {
            return;
        }

        // Validate data independently of the DB before acquiring a Connection.
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.id <= 0 || item.name == null
                    || item.name.isBlank() || item.name.length() > 200
                    || item.price == null || item.price.signum() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }

        String sql = "INSERT INTO catalog_items (id, name, unit_price) "
                   + "VALUES (?, ?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            // Example owns the transaction, assuming the pool returns autoCommit=true.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Example requires Connection with autoCommit=true");
            }
            connection.setAutoCommit(false);
            boolean transactionFinished = false;
            Throwable primaryFailure = null;

            try {
                try (PreparedStatement ps = connection.prepareStatement(sql)) {
                    int pending = 0;
                    int firstIndex = 0;
                    for (Item item : items) {
                        ps.setLong(1, item.id);
                        ps.setString(2, item.name);
                        ps.setBigDecimal(3, item.price);
                        ps.addBatch();
                        pending++;

                        if (pending == BATCH_SIZE) {
                            verify(ps.executeBatch(), pending, firstIndex);
                            firstIndex += pending;
                            pending = 0;
                        }
                    }
                    if (pending > 0) {
                        verify(ps.executeBatch(), pending, firstIndex);
                    }
                }

                connection.commit();
                transactionFinished = true;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                    transactionFinished = true;
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                if (transactionFinished) {
                    // Toggle autoCommit only after commit/rollback succeeds.
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetError) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
                // If transaction state is unclear, close Connection;
                // the pool must reset/evict broken connections per its config.
            }
        }
    }

    private static void verify(int[] counts, int expected, int offset)
            throws SQLException {
        if (counts == null || counts.length != expected) {
            throw new SQLException("Missing batch counts at " + offset);
        }
        for (int i = 0; i < counts.length; i++) {
            int count = counts[i];
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new SQLException(
                        "Batch position " + (offset + i)
                        + " returned unexpected result: " + count);
            }
        }
    }

    public static final class Item {
        public final long id;
        public final String name;
        public final BigDecimal price;

        public Item(long id, String name, BigDecimal price) {
            this.id = id;
            this.name = name;
            this.price = price;
        }
    }
}
```

In this example:

1. `DataSource` provides the `Connection`; `PreparedStatement` reuses the `INSERT` template across parameter sets. `try-with-resources` closes the statement and returns the connection when finished.
2. The program sends `executeBatch()` every 500 rows to avoid unbounded batch accumulation in memory. **500 is only an experimental starting point**, not a universal optimum.
3. `verify` checks the count array in order. `Statement.SUCCESS_NO_INFO` (`-2`) means the driver reported execution success with an unknown row count; this example accepts it for a single-row-per-parameter-set `INSERT`. If business logic **requires proving exactly one row was inserted** via counts, reject `SUCCESS_NO_INFO` or verify with a separate check afterward.
4. If `executeBatch()` throws `BatchUpdateException` (a subclass of `SQLException`), the `catch` block rolls back and propagates the error. You can catch `BatchUpdateException` specifically in a reporting layer to read `getUpdateCounts()` and `getNextException()`.
5. If a data error occurs after three successful batches, **all three prior batches can still be rolled back** because all reside in one uncommitted transaction. Splitting batch size **does not split the transaction**.

**Limitation of this example:** the dataset is an in-memory `List`, so only the batch size is bounded—not the memory of the entire data source. When importing huge files, **stream the input** and convert rows incrementally into parameter sets, or use a bulk loader. Additionally, `DECIMAL(18, 2)` has its own precision/scale bounds; real applications must validate prices and rounding rules before writing.

If `commit()` throws an error due to connection loss, you may **not know whether the commit succeeded**. Calling `rollback()` afterward does not prove data was definitely not written. For retryable imports, maintain business/idempotency keys and check existing records.

## 5. Bulk Loading Into Staging Then Merging Data

For large imports requiring quality control, **loading straight into final business tables** can be too risky: one malformed row, duplicate ID, or invalid record can interrupt the load in ways that are hard to explain to operators.

A more controllable pipeline:

```mermaid
flowchart LR
    A[Source file or stream] --> B[DBMS-specific bulk loader]
    B --> C[Staging table keyed by import_id]
    C --> D[Validate types, duplicate keys, business rules]
    D --> E{Data meets requirements?}
    E -->|Yes| F[INSERT SELECT or MERGE/UPSERT]
    E -->|No| G[Write error table and reprocess]
    F --> H[Confirm and reconcile results]
```

Minimal staging structure, assuming data is already parsed into valid types:

```sql
CREATE TABLE staging_items (
    import_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL
);
```

Once the loader writes the data, run reconciliation queries:

```sql
-- Rows loaded for a single import run.
SELECT COUNT(*) FROM staging_items WHERE import_id = ?;

-- Find duplicate product IDs within the same import.
SELECT item_id, COUNT(*) AS occurrences
FROM staging_items
WHERE import_id = ?
GROUP BY item_id
HAVING COUNT(*) > 1;

-- Find values violating business conditions.
SELECT COUNT(*) FROM staging_items
WHERE import_id = ? AND unit_price < 0;
```

Finally, move validated data to the main table with an `INSERT ... SELECT`:

```sql
INSERT INTO catalog_items (id, name, unit_price)
SELECT item_id, name, unit_price
FROM staging_items
WHERE import_id = ?;
```

This `INSERT ... SELECT` applies only after **verifying validity, absence of primary key duplicates, and absence of conflicts with the target table**. When updating existing records is required, use `MERGE`/UPSERT in your **actual DBMS syntax**, with clear rules for key conflicts and concurrency control. Do not assume all DBMSs share the same `ON CONFLICT` or `ON DUPLICATE KEY UPDATE` syntax.

To support retries, tag each logical ingestion run with a unique `import_id` and use appropriate constraints/keys to prevent duplicate loads. Distinguish **staging load completed** from **main table merge completed**; the system should persist ingestion status and reconciled record counts before reporting success.

**Should staging hold raw text or typed columns?** If input files may contain malformed numbers or dates, loading straight into `DECIMAL` or `TIMESTAMP` columns can make the loader abort before you can record which rows were invalid. When granular bad-row isolation is needed, stage into text columns, validate/cast in the next step (using DBMS-specific functions/syntax), and move only valid records to the target table.

## 6. Do Transactions and Errors Share the Same Semantics?

**No.** Batching only governs how multiple commands are sent/executed; bulk loading is a data-ingestion mechanism. **Atomicity and rollback depend on transactions and tool/DBMS capabilities.**

| Situation | Key understanding |
| --- | --- |
| `executeBatch()` on `autoCommit=true` | Never assume batch commands form an atomic transaction; some drivers/DBMSs confirm earlier commands before an error. |
| `executeBatch()` inside a Java-opened transaction | If the DBMS supports transactions for the operation and the transaction is uncommitted, `rollback` can undo all work in that transaction. |
| Bulk loader running over a DB connection and transaction | Can participate in transaction atomicity, though actual syntax/mode and driver transaction participation must be verified. |
| Standalone bulk CLI utility | May manage its own connection, commit intervals, reject files, and checkpoints; a JDBC transaction on another Java connection **cannot wrap** it. |
| Load modes that commit per batch or skip bad rows | Partial success is possible; requires separate reconciliation, recovery, and retry workflows. |

### JDBC Batch Errors: Counts Are Not Commit State

When `executeBatch()` fails, JDBC may throw `BatchUpdateException`. `getUpdateCounts()` reflects commands reported by the driver in `addBatch()` order:

```java
try {
    int[] counts = statement.executeBatch();
} catch (java.sql.BatchUpdateException failure) {
    int[] counts = failure.getUpdateCounts();
    // Driver may stop at the failing command or continue after error.
    // Statement.SUCCESS_NO_INFO (-2): succeeded, row count unknown.
    // Statement.EXECUTE_FAILED (-3): command failed.
    throw failure;
}
```

With drivers that stop at the first failure, the array can be shorter than the added command count. With drivers that continue after error, the array can hold entries for the entire batch with `Statement.EXECUTE_FAILED` at failing positions. Never infer from `counts.length` whether rows committed; check transaction and connection state.

### Bulk Loader Errors: Bad-Row Detection Varies by Tool

A bulk loader may abort the whole file, accept rows prior to an error, skip bad rows up to a threshold, or write a separate reject file. These behaviors **have no universal standard equivalent to `BatchUpdateException.getUpdateCounts()`** across DBMSs. Read the loader's status, accepted/rejected row counts, logs, and inspect the target/staging tables after the run.

When **all-or-nothing** is needed, select a mechanism and transaction mode that genuinely support it, check errors inside the transaction, and `commit` once all data passes. When data is too massive for a single transaction, split into smaller imports with checkpoints and safe re-execution; that is a change in **transaction semantics**, not merely a performance tweak.

## 7. Formatting, Permissions, and Security When Using Bulk

Many bulk failures stem not from speed, but from **how source data is interpreted**:

- **CSV is not just `split(",")`:** commas inside quoted values, embedded newlines, escaped quotes, and headers require a compliant parser.
- **`NULL` differs from empty string:** DBMSs treat empty strings, literal `NULL` tokens, and missing fields differently; configure explicitly.
- **Character encoding:** pick UTF-8 or the source's true encoding; watch out for Vietnamese diacritics, BOMs, control characters, and line-ending conventions.
- **Numbers and timestamps:** decimal separators, precision, timezones, and date formats must align; never assume Java and DB locales match.
- **Schema changes:** column ordering, defaults, generated keys, `NOT NULL`, `CHECK`, and unique keys affect load behavior.
- **File permissions:** server-side loaders require file access on the DB host; client-side loaders require application/driver access and can widen the security surface.

**Do not enable client-file loading options unless the application needs them.** With MySQL `LOAD DATA LOCAL INFILE`, depending on server/driver configuration, the mechanism allows the client to transmit file contents and requires strict control over permissions, command sources, and driver versions. When using file paths or bulk-specific SQL, allow only paths and commands from controlled configuration—never concatenate untrusted input into bulk control statements.

Avoid writing sensitive data into bulk error logs, reject files, or staging copies without access control and retention policies. Bulk mechanisms can also leave behind temporary/log files; integrate them into operational cleanup procedures.

## 8. Performance: Do Not Look Only at Single-Statement Rows/Second

**Effective throughput** depends on multiple factors:

1. **Transfer cost:** latency between application and DBMS, command round trips, parameter encoding, file reading or stream sending speed.
2. **Write cost:** transaction log/WAL, indexes, triggers, constraints, locks, and DBMS I/O.
3. **Conversion cost:** CSV parsing, SQL type conversion, date/time normalization, data validation.
4. **Batch/transaction size:** overly small batches add overhead; overly large ones consume memory, hold locks long, or bloat transaction logs.
5. **Error handling:** per-record error reporting, full rollbacks, or pre-load filtering each carry different costs.
6. **Concurrency:** simultaneous ingestion workers contend on pools, tables/locks, CPU, and I/O.

Two narrow measurements can mislead:

| Measurement | What is missing |
| --- | --- |
| Measuring only `executeBatch()` call time | Ignores reading/building objects, validation, commit, and error handling. |
| Measuring only `COPY`/`LOAD DATA` speed | Ignores CSV generation, file transfer, staging checks, merging, index rebuilds, or result verification. |

When benchmarking, run on identical datasets, identical schemas/indexes/triggers, identical transaction settings, and identical durability levels. Record total time **from receiving the source until valid data is committed and reconciled**, actually accepted rows, p95/p99 latency if applicable, CPU, RAM, I/O, retry counts, and lock wait times. Reset the DB to a comparable state between runs to avoid distortion from warm caches, duplicate data, and growing tables.

JDBC drivers may provide options to **rewrite batch INSERTs** into larger SQL statements; enable/configure them only after consulting driver documentation and verifying compatibility constraints, generated keys behavior, multi-parameter SQL, and update counts. **Do not treat "JDBC batch" as inherently slow**: for small tables or thousands of conditional updates, it is often simpler and plenty fast.

## 9. Choosing the Right Solution for Each Problem

| Problem | Initial recommendation | Reason |
| --- | --- | --- |
| API routinely writes tens to thousands of rows from Java objects | `PreparedStatement` + `addBatch`/`executeBatch`. | Simple, parameterized, keeps logic in Java, and relatively portable. |
| Mass-updating statuses/prices by varying IDs | JDBC batch or DBMS set-based update SQL. | INSERT-oriented bulk importers may not fit; update conditions must be guarded. |
| Importing huge CSVs into one fixed DBMS | Try bulk loader into staging, then validate/merge. | Cuts SQL parse/transfer overhead and leverages DBMS loading speed. |
| Project must support multiple DBMSs | Start with standard JDBC batching; optionally add DBMS-specific bulk adapters. | Avoids vendor lock-in while preserving a fallback path. |
| Dirty data requiring per-row error reports | Staging + structured validation/error-recording step. | Loaders/drivers do not uniformly surface per-row errors. |
| Complex multi-table transactions and business rules | JDBC transactions with appropriate SQL or staged merge in one transaction. | Consistency requirements dictate transaction boundaries. |
| Processing huge files under tight Java memory | Stream line-by-line into batches or use bulk streaming APIs. | Avoids building the entire object list in RAM. |

Avoid arbitrary cutoffs like "above 10,000 rows always use COPY": depending on row shape, DBMS, driver, data locality, and validation cost, the break-even point shifts. Start with **correctness and operational requirements**, then benchmark to choose.

### Combining Both Mechanisms in One System

A practical architecture can separate into two paths:

```text
User action / Java service:
  validate → PreparedStatement.addBatch → executeBatch → commit

Scheduled file import:
  stream/file → bulk load into staging → validate
  → merge via SQL in proper transaction → reconcile → complete
```

More important than tool names are the shared fundamentals: identify **which unit of work must succeed together**, establish keys/idempotency to prevent duplicate loads, measure true row counts, and terminate transactions strictly per DBMS contracts.

## 10. Practice Exercise: Choosing Between JDBC Batch and Bulk Load

An inventory system has three requirements:

1. Whenever a user clicks "Update," a service receives 200 distinct quantity adjustments. Each update must check `available >= ?` and update exactly one row.
2. Nightly, the system receives a 3-million-product CSV file from a supplier. The file may contain duplicate IDs, negative prices, and some rows with invalid data types. The system uses PostgreSQL.
3. A new service must support both PostgreSQL and SQL Server; write volume is typically around 500 records per run, yet no data may be lost on mid-run failure.

Determine:

- Which tool to use for each requirement and why?
- For requirement 1, if `executeBatch()` returns `{1, 1, 0, 1}`, may it `commit` if all 4 updates must succeed?
- For requirement 2, should you bulk-load straight into the final products table or into staging? Should staging use text columns when parse errors must be recorded?
- For requirement 3, to ensure either all 500 rows succeed or none are saved, how must `autoCommit` and `commit`/`rollback` be configured?

**Guided answers:** (1) JDBC batch with conditional update SQL; inspect counts—`0` violates the rule so roll back the entire transaction. (2) Try PostgreSQL `COPY FROM STDIN` into staging, checking duplicates/negative prices/parsing before merging into the main table; when data has type errors, text staging plus controlled conversion allows per-row error reporting. (3) Use standard JDBC batching across both DBMSs, call `setAutoCommit(false)` before the first command, `commit` only when all batches meet conditions, and `rollback` on failure; test driver behavior on `BatchUpdateException`.

**Remember:** **JDBC batching** is Java's standard way to send multiple SQL statements via `Statement`/`PreparedStatement`, whereas a **bulk loader** is a DBMS-specific ingestion path typically optimized for large volumes from files/streams. Batching does not automatically guarantee a transaction, and bulk loaders do not automatically guarantee every row is valid or rolls back identically. Choose based on data source, CRUD shape, portability, transaction needs, error handling, and **end-to-end** benchmarks before adding DBMS-specific optimizations.
