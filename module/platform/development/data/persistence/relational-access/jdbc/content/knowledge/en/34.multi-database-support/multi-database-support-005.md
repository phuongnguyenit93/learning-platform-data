# Comparing Pagination, Upsert, and Pessimistic Locking Across DBMSs in JDBC

## Learning Objectives

JDBC enables Java applications to access relational databases via drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. Parameterized reads/writes, transaction management, and resource cleanup can all use standard APIs. However, **JDBC does not standardize every SQL dialect construct across DBMSs**. When an application must support PostgreSQL, MySQL, SQL Server, and Oracle, three areas commonly reveal sharp differences:

1. **Pagination:** fetching a subset of results in a stable order using `LIMIT/OFFSET`, `OFFSET/FETCH`, or key-based pagination (*keyset pagination*).
2. **Upsert:** inserting when a key does not exist and updating when it does; corresponding SQL may be `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, or `MERGE`.
3. **Pessimistic locking:** locking rows to coordinate concurrent transactions; `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, and table hints are not uniform.

This lesson in the **Multi-Database Support** chapter helps you define a **consistent behavioral contract at the Java layer** while isolating syntax, lock granularity, and capability differences inside a tested SQL adapter layer. What matters is not merely that SQL executes without syntax errors, but that it behaves **correctly under concurrent transactions, safely on retry, and without losing data**.

After completing this lesson, you will be able to:

- Distinguish `OFFSET` pagination from keyset pagination, especially when data changes between pages.
- Write parameterized pagination SQL for all four DBMSs without assuming identical syntax.
- Compare semantics, update counts, and lock conflicts across upsert forms.
- Use pessimistic locking within proper transaction boundaries without holding locks across slow network calls.
- Choose `NOWAIT`, `SKIP LOCKED`, or equivalent mechanisms based on DBMS version and business intent.
- Build a `SqlDialect`/strategy layer in Java that keeps `PreparedStatement` for **values** and allowlists for identifiers/syntax.
- Design an integration test matrix to detect discrepancies across drivers, DBMSs, isolation levels, and pool settings.

## 1. Separating standard JDBC from dialect-specific SQL

`PreparedStatement.setLong(1, ...)` and `Connection.setAutoCommit(false)` are standard JDBC APIs. Conversely, JDBC provides no universal methods such as `statement.upsert(...)` or `resultSet.lockSkipLocked(...)` that automatically translate into valid SQL for every engine.

| Need | Shared JDBC API | What Must Be Checked per DBMS/Driver |
| --- | --- | --- |
| Obtain connection and run SQL | `DataSource.getConnection()`, `prepareStatement()` | JDBC URL, driver, schema name, dialect |
| Bind values into predicates | `setLong()`, `setString()`, `setObject()` | SQL type compatibility and parameter markers |
| Read results | `executeQuery()`, `ResultSet.next()` | Data types, collation, and `NULL` sort order |
| Write data | `executeUpdate()` | UPSERT/MERGE syntax, affected row counts |
| Transactions | `setAutoCommit(false)`, `commit()`, `rollback()` | Isolation and lock/deadlock semantics |
| Pessimistic locking | Execute an appropriate `SELECT`/`UPDATE` | `FOR UPDATE` or SQL Server hints, timeouts |
| Generated keys | `RETURN_GENERATED_KEYS`, `getGeneratedKeys()` | Key types and driver key-return capabilities |

**Design rule:** the application layer expresses intents such as "fetch next page," "store a record by natural key," or "claim a job for processing." The persistence layer selects concrete SQL, interprets update counts, and handles exceptions according to **a contract verified** on the target DBMS.

```mermaid
flowchart TD
    A["Java Service: business behavior"] --> B["Repository: stable API"]
    B --> C{"SQL Dialect"}
    C --> D["PostgreSQL"]
    C --> E["MySQL"]
    C --> F["SQL Server"]
    C --> G["Oracle"]
    D --> H["PreparedStatement / ResultSet"]
    E --> H
    F --> H
    G --> H
    H --> I["DBMS + transaction + constraints"]
    I --> J["Versioned integration tests"]
```

## 2. Overview matrix: PostgreSQL, MySQL, SQL Server, and Oracle

The table below refers to **common versions supporting these features**; it does not replace verifying your exact server version:

| Need | PostgreSQL | MySQL | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| Offset pagination | `LIMIT ? OFFSET ?` | `LIMIT ? OFFSET ?` | `ORDER BY ... OFFSET ? ROWS FETCH NEXT ? ROWS ONLY` (2012+) | `ORDER BY ... OFFSET ? ROWS FETCH NEXT ? ROWS ONLY` (12c+) |
| Keyset next page | `WHERE id > ? ... LIMIT ?` | `WHERE id > ? ... LIMIT ?` | `WHERE id > ? ORDER BY ... OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY` | `WHERE id > ? ORDER BY ... OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY` |
| Insert or update | `INSERT ... ON CONFLICT ... DO UPDATE` | `INSERT ... ON DUPLICATE KEY UPDATE` | `MERGE` or locked `UPDATE/INSERT` workflow | `MERGE INTO ... USING ...` |
| Lock rows for update | `SELECT ... FOR UPDATE` | `SELECT ... FOR UPDATE` (e.g., InnoDB) | `SELECT ... WITH (UPDLOCK, ...)` | `SELECT ... FOR UPDATE` |
| Do not wait on lock | `FOR UPDATE NOWAIT` | `FOR UPDATE NOWAIT` (MySQL 8.0+/InnoDB) | `SET LOCK_TIMEOUT` / contextual lock hints | `FOR UPDATE NOWAIT` |
| Skip locked rows | `FOR UPDATE SKIP LOCKED` | `FOR UPDATE SKIP LOCKED` (MySQL 8.0+/InnoDB) | `READPAST` hint with specific restrictions | `FOR UPDATE SKIP LOCKED` |

**Never treat cells in the same row as identical:** Oracle `MERGE` is not PostgreSQL `ON CONFLICT`; SQL Server `READPAST` is not guaranteed strictly equivalent to `SKIP LOCKED`; MySQL `ON DUPLICATE KEY UPDATE` can trigger on **any relevant UNIQUE constraint**, lacking PostgreSQL's explicit conflict target.

Always record the exact DBMS **edition/version**, JDBC driver **version**, schema, and transaction isolation when claiming support. SQL that runs on a development version can fail or change semantics in an older deployment environment.

## 3. OFFSET pagination: simple to use, limited at scale

Goal: fetch page 3 with 20 rows per page, ordered by ascending `id`:

\[
\text{offset} = (\text{pageNumber}-1)\times\text{pageSize}
\]

For page 3, offset = 40.

### 3.1. PostgreSQL and MySQL

```sql
SELECT id, sku, quantity
  FROM inventory
 ORDER BY id
 LIMIT ? OFFSET ?;
```

The first parameter is `pageSize`, the second is `offset`. Never compute or inject offset by concatenating user input into SQL.

### 3.2. SQL Server (2012+) and Oracle (12c+)

```sql
SELECT id, sku, quantity
  FROM inventory
 ORDER BY id
 OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
```

The first parameter is `offset`, the second is `pageSize`. `ORDER BY` is required to define deterministic ordering; SQL Server mandates `ORDER BY` when using `OFFSET/FETCH` here.

**Watch the parameter binding order:** PostgreSQL/MySQL typically use `LIMIT pageSize OFFSET offset`, whereas `OFFSET/FETCH` uses `OFFSET offset ... FETCH NEXT pageSize`. An adapter that reuses an SQL template or binds parameters in the wrong order will return the wrong page **without necessarily throwing an error**.

### 3.3. Deep offsets and shifting data between pages

OFFSET is intuitive but carries two risks:

- With deep offsets, many execution plans still scan or discard preceding rows before returning the target page. Cost depends on indexes and query plans, not only on the returned row count.
- If rows are inserted or deleted between queries, offset boundaries shift, causing **duplicates or skipped rows**.

Suppose when loading page 1:

```text
ORDER BY id: [10, 20, 30, 40, 50, 60]
Page 1, size=3: [10, 20, 30]
```

Before loading page 2, another transaction inserts `id=15`:

```text
ORDER BY id: [10, 15, 20, 30, 40, 50, 60]
Page 2, OFFSET 3: [30, 40, 50]
```

Row 30 appears twice. Deleting rows before the boundary can similarly skip rows.

**Adding `ORDER BY` is necessary, yet insufficient to maintain a stable snapshot across requests.** If a report must reflect one consistent point in time, you need DBMS-appropriate transaction isolation/snapshots or a dedicated export snapshot—accounting for connection and resource retention costs.

## 4. Keyset pagination: continuing after the last key

Instead of "skip 40 rows," keyset pagination asks: **"fetch rows whose key is greater than the last row I processed."**

Assume `inventory.id` is a `BIGINT PRIMARY KEY` that increases monotonically and is never modified:

### 4.1. PostgreSQL and MySQL

```sql
SELECT id, sku, quantity
  FROM inventory
 WHERE id > ?
 ORDER BY id
 LIMIT ?;
```

### 4.2. SQL Server and Oracle

```sql
SELECT id, sku, quantity
  FROM inventory
 WHERE id > ?
 ORDER BY id
 OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY;
```

On supported versions, the second form avoids large offsets while still parameterizing `pageSize`. SQL Server also offers `TOP (?)`, yet `FETCH NEXT ?` keeps the same parameter order as Oracle's query.

| Parameter | Description |
| --- | --- |
| `afterId` | Last key of the successfully processed page |
| `pageSize` | Maximum number of rows to fetch |
| `ORDER BY id` | Ensures traversal ordering has a unique tie-breaker |

If the consumer is slow, a safe loop can **map each page to DTOs, close the JDBC connection, process the page, and only then request the next page**.

### 4.3. Conditions for valid keyset pagination

Keyset works well when:

- Traversal order aligns with an appropriate index.
- The sort key is **unique and immutable**, never updated arbitrarily.
- Every query applies the same filter and sort order.
- The cursor preserves all sort-key components when sorting by multiple columns.
- The application understands that separate transactions can still observe changes between pages.

If sorting by `created_at` where multiple rows share the same timestamp, storing only `lastCreatedAt` as a cursor can skip rows. Use a composite key such as `(created_at, id)`:

```sql
SELECT id, created_at, sku
  FROM inventory
 WHERE created_at > ?
    OR (created_at = ? AND id > ?)
 ORDER BY created_at, id;
```

This is the **core predicate**; append the dialect's row-limiting clause. Validate column names and sort directions via allowlists—never concatenate SQL identifiers from requests. If the sort column allows `NULL`, define explicit `NULL` ordering rules because DBMSs place `NULL` first or last differently.

### 4.4. A high watermark is not an absolute snapshot

For large exports, you might read `MAX(id)` at the start and filter `id <= maxId`. This prevents picking up higher IDs created during the export, yet **it does not guarantee a point-in-time snapshot**: rows with lower IDs may still commit late, and existing rows may be updated or deleted between pages. Stronger consistency requires snapshot isolation, immutable data, or a dedicated export strategy.

## 5. Java example: one pagination API, multiple dialects

Define the Java contract: `pageAfter(afterId, pageSize)` returns a **list of DTOs detached from the connection**. For simplicity, `inventory(id, sku, quantity)` has a unique `id`, non-NULL integer `quantity`, and non-NULL string `sku`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import javax.sql.DataSource;

public final class PortableInventoryReader {
    public record InventoryRow(long id, String sku, long quantity) {}

    private final DataSource dataSource;

    public PortableInventoryReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    enum Dialect {
        POSTGRESQL, MYSQL, SQL_SERVER, ORACLE;

        static Dialect detect(Connection connection) throws SQLException {
            String name = connection.getMetaData()
                .getDatabaseProductName()
                .toLowerCase(Locale.ROOT);

            if (name.contains("postgresql")) return POSTGRESQL;
            if (name.contains("mysql")) return MYSQL;
            if (name.contains("microsoft sql server")) return SQL_SERVER;
            if (name.contains("oracle")) return ORACLE;

            throw new SQLException("Unsupported DBMS: " + name);
        }

        String nextPageSql() {
            return switch (this) {
                case POSTGRESQL, MYSQL -> """
                    SELECT id, sku, quantity
                      FROM inventory
                     WHERE id > ?
                     ORDER BY id
                     LIMIT ?
                    """;
                case SQL_SERVER, ORACLE -> """
                    SELECT id, sku, quantity
                      FROM inventory
                     WHERE id > ?
                     ORDER BY id
                     OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
                    """;
            };
        }
    }

    public List<InventoryRow> pageAfter(long afterId, int pageSize)
            throws SQLException {
        if (afterId < 0 || pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException(
                "afterId must be non-negative, pageSize in [1,500]"
            );
        }

        List<InventoryRow> rows = new ArrayList<>(pageSize);

        try (Connection connection = dataSource.getConnection()) {
            Dialect dialect = Dialect.detect(connection);

            try (PreparedStatement ps =
                     connection.prepareStatement(dialect.nextPageSql())) {
                ps.setLong(1, afterId);
                ps.setInt(2, pageSize);

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        rows.add(new InventoryRow(
                            rs.getLong("id"),
                            rs.getString("sku"),
                            rs.getLong("quantity")
                        ));
                    }
                }
            }
        }
        return List.copyOf(rows);
    }
}
```

This uses **Java 17+** (`record`, text blocks, and switch expressions) and illustrates a **known set of dialects**. In real deployments, beyond product name, check **major/minor versions**, syntax support, how the driver reports metadata, schema/table names, and run integration tests against the target system.

### Why is `detect()` only a first step?

`DatabaseMetaData.getDatabaseProductName()` helps identify the DBMS, yet it cannot confirm every feature works. Older versions of the same DBMS may not support `OFFSET/FETCH`; proxies or wire-compatible drivers may report different names. In production, configure the dialect explicitly from verified configuration and **fail fast** if the connection mismatches.

Never fall back arbitrarily to PostgreSQL or MySQL when a DBMS name is unrecognized. Even less should you pick SQL by concatenating user-supplied table names or `ORDER BY` fragments.

### Iterating over multiple pages

```java
PortableInventoryReader reader =
    new PortableInventoryReader(dataSource);

long afterId = 0;
while (true) {
    List<PortableInventoryReader.InventoryRow> page =
        reader.pageAfter(afterId, 200);

    if (page.isEmpty()) {
        break;
    }

    processPage(page); // Application-defined, may be slow.
    afterId = page.get(page.size() - 1).id();
}
```

`processPage` is an application-defined business method. Because `pageAfter()` closes the connection before returning the `List`, a slow consumer **does not hold a connection while processing the page**. If the consumer merely pushes pages into an unbounded queue and returns, end-to-end backpressure is lost. For crash recovery checkpoints, persist `afterId` only after the downstream system confirms completion per contract.

## 6. Upsert: similar intent, different semantics

**Upsert** typically describes: for a business key `sku`, INSERT if no row exists, otherwise UPDATE. To behave correctly when two requests execute concurrently, the schema must have an appropriate **unique constraint**, such as `UNIQUE(sku)`.

Assume:

```text
inventory
  id         BIGINT PRIMARY KEY, auto-generated
  sku        VARCHAR(...) NOT NULL UNIQUE
  quantity   BIGINT NOT NULL
```

Critical questions:

- Does the upsert **set** `quantity` to a new value, or **add** to the existing `quantity`?
- If `sku` already exists, should it overwrite or report a conflict?
- When two requests send the same command, does a retry apply the effect twice?
- If `sku` violates UNIQUE while another constraint also collides, which action does the DBMS take?
- With triggers or cascades, what do update counts mean?
- If the row's ID is needed, do all DBMSs/drivers return generated keys on both the INSERT and UPDATE paths?

**Never call every upsert idempotent.** For instance, `"SET quantity = ?"` with the same value is usually repeatable in final state; `"SET quantity = quantity + ?"` is **not idempotent** on retry unless the system deduplicates by request ID.

### 6.1. PostgreSQL: ON CONFLICT

```sql
INSERT INTO inventory (sku, quantity)
VALUES (?, ?)
ON CONFLICT (sku)
DO UPDATE SET quantity = EXCLUDED.quantity;
```

`EXCLUDED.quantity` refers to the `quantity` value proposed for insertion. `ON CONFLICT (sku)` requires a matching **unique index/constraint** that PostgreSQL can use as a conflict arbiter. You can use `DO NOTHING` for "insert if absent," or add an update `WHERE` condition per contract.

With `RETURNING`, PostgreSQL can return rows after INSERT/UPDATE:

```sql
INSERT INTO inventory (sku, quantity)
VALUES (?, ?)
ON CONFLICT (sku)
DO UPDATE SET quantity = EXCLUDED.quantity
RETURNING id, sku, quantity;
```

When using `RETURNING`, call `executeQuery()` / read `ResultSet` according to the driver and SQL. **Never assume** `executeUpdate()` suits every statement returning rows.

### 6.2. MySQL: ON DUPLICATE KEY UPDATE

On MySQL versions supporting **row aliases after VALUES**, such as MySQL 8.0.19+:

```sql
INSERT INTO inventory (sku, quantity)
VALUES (?, ?) AS incoming
ON DUPLICATE KEY UPDATE quantity = incoming.quantity;
```

Adjust the alias according to DBMS identifier rules if needed. Using `VALUES(quantity)` in the update clause was once common but is deprecated in newer MySQL releases; use the syntax matching your deployed version.

**Difference from PostgreSQL:** `ON DUPLICATE KEY UPDATE` can fire upon violating the **PRIMARY KEY or any relevant UNIQUE index**; there is no explicit `(sku)` conflict target like PostgreSQL. On tables with multiple unique constraints, check which conflict triggers the update and whether upserting remains valid business behavior.

MySQL update counts also need special care:

| Common Case | Affected Rows MySQL May Report |
| --- | --- |
| INSERT succeeded | 1 |
| Duplicate key and UPDATE changed values | 2 |
| Duplicate key and UPDATE left values unchanged | 0 under default settings in many cases |
| Client enables `CLIENT_FOUND_ROWS` mode | Unchanged case may report 1 |

This describes typical semantics; driver configuration, statement type, and version can influence counts. **Never impose a shared contract requiring "a valid upsert must return 1" across both PostgreSQL and MySQL.** For business outcomes, query back the record or use DBMS-supported output mechanisms.

### 6.3. SQL Server: MERGE or controlled UPDATE/INSERT

SQL Server provides `MERGE`:

```sql
MERGE dbo.inventory WITH (HOLDLOCK) AS target
USING (VALUES (?, ?)) AS source(sku, quantity)
ON target.sku = source.sku
WHEN MATCHED THEN
    UPDATE SET quantity = source.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (source.sku, source.quantity);
```

The trailing semicolon on `MERGE` is required in T-SQL. `HOLDLOCK` on the target requests serializable-style locking semantics in the appropriate context; **it does not automatically prove all concurrency edge cases are handled**.

**Production note:** SQL Server `MERGE` has well-known subtleties and concurrency/execution edge cases. For critical write workloads, consider an `UPDATE`-then-`INSERT` workflow inside a transaction backed by a unique constraint, proper locking/isolation, and explicit lock-collision/retry handling rather than picking `MERGE` simply because the SQL is shorter.

An illustrative T-SQL *sketch* of the `UPDATE`/`INSERT` approach:

```sql
BEGIN TRANSACTION;

UPDATE dbo.inventory WITH (UPDLOCK, HOLDLOCK)
   SET quantity = @quantity
 WHERE sku = @sku;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.inventory (sku, quantity)
    VALUES (@sku, @quantity);
END;

COMMIT TRANSACTION;
```

`@quantity` and `@sku` here are **T-SQL variables in a script or stored procedure**, not JDBC `?` placeholders; in Java, use `PreparedStatement` for values and manage the transaction appropriately. Protecting the key range when no row exists yet depends on isolation, lock hints, and a **unique index**; test under real concurrency and handle unique constraint errors.

### 6.4. Oracle: MERGE INTO ... USING

```sql
MERGE INTO inventory target
USING (SELECT ? AS sku, ? AS quantity FROM dual) incoming
   ON (target.sku = incoming.sku)
WHEN MATCHED THEN
    UPDATE SET target.quantity = incoming.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (incoming.sku, incoming.quantity);
```

This is standard Oracle `MERGE` syntax taking a single input row from `dual`. Oracle imposes specific restrictions on columns referenced in the `ON` condition, update expressions, triggers, and update count reporting.

**Oracle `MERGE` does not guarantee freedom from races** when two transactions try to insert the same new `sku` concurrently. One transaction can still hit a duplicate-key error under concurrency; rely on unique constraints, conditional retry policies, and testing. Never expect Oracle `MERGE` to return rows like PostgreSQL `ON CONFLICT ... RETURNING`.

## 7. Java adapter for upsert: consistent API, no forced update-count assumptions

A clean business API might be `setQuantity(sku, quantity)`. All dialects take **the same two parameters in the same order**, while choosing their own SQL.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Locale;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryUpsertRepository {
    private final DataSource dataSource;

    public InventoryUpsertRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    private enum Dialect {
        POSTGRESQL, MYSQL, SQL_SERVER, ORACLE;

        static Dialect of(Connection c) throws SQLException {
            String product = c.getMetaData().getDatabaseProductName()
                .toLowerCase(Locale.ROOT);
            if (product.contains("postgresql")) return POSTGRESQL;
            if (product.contains("mysql")) return MYSQL;
            if (product.contains("microsoft sql server")) return SQL_SERVER;
            if (product.contains("oracle")) return ORACLE;
            throw new SQLException("Unsupported DBMS: " + product);
        }

        String upsertSql() {
            return switch (this) {
                case POSTGRESQL -> """
                    INSERT INTO inventory (sku, quantity)
                    VALUES (?, ?)
                    ON CONFLICT (sku)
                    DO UPDATE SET quantity = EXCLUDED.quantity
                    """;
                case MYSQL -> """
                    INSERT INTO inventory (sku, quantity)
                    VALUES (?, ?) AS incoming
                    ON DUPLICATE KEY UPDATE
                        quantity = incoming.quantity
                    """;
                case SQL_SERVER -> """
                    MERGE dbo.inventory WITH (HOLDLOCK) AS target
                    USING (VALUES (?, ?)) AS source(sku, quantity)
                    ON target.sku = source.sku
                    WHEN MATCHED THEN
                        UPDATE SET quantity = source.quantity
                    WHEN NOT MATCHED THEN
                        INSERT (sku, quantity)
                        VALUES (source.sku, source.quantity);
                    """;
                case ORACLE -> """
                    MERGE INTO inventory target
                    USING (
                        SELECT ? AS sku, ? AS quantity FROM dual
                    ) incoming
                    ON (target.sku = incoming.sku)
                    WHEN MATCHED THEN
                        UPDATE SET target.quantity = incoming.quantity
                    WHEN NOT MATCHED THEN
                        INSERT (sku, quantity)
                        VALUES (incoming.sku, incoming.quantity)
                    """;
            };
        }
    }

    public void setQuantity(String sku, long quantity)
            throws SQLException {
        if (sku == null || sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException(
                "sku must be non-blank, quantity non-negative"
            );
        }

        try (Connection c = dataSource.getConnection()) {
            Dialect dialect = Dialect.of(c);

            try (PreparedStatement ps =
                     c.prepareStatement(dialect.upsertSql())) {
                ps.setString(1, sku);
                ps.setLong(2, quantity);

                // Do not enforce a single affectedRows == 1 check
                // across all dialects and upsert branches.
                ps.executeUpdate();
            }
        }
    }
}
```

Requirements for this example:

- Tables/schemas exist properly on **each DBMS**, with `sku` unique.
- SQL Server uses `dbo` here; if a real database uses another schema, configure the adapter with **allowlisted identifiers**, never raw user input.
- Older MySQL versions lacking row-alias syntax must use a separate tested compatibility strategy.
- `MERGE` on SQL Server/Oracle is not proven concurrency-safe simply because one statement passes on the happy path.
- This example borrows a connection in default pool auto-commit mode. When part of a multi-DML business operation, **the service must own one transaction**, pass the shared connection, and prevent the repository from committing or closing the caller's connection.
- `executeUpdate()` only reports driver feedback; add validation, `SELECT`, or `RETURNING`/`OUTPUT` per contract if you need to know whether a row was inserted or updated.

Naming the method **`setQuantity()`** instead of `addQuantity()` is intentional: reapplying the same `(sku, quantity)` generally yields the same **final value**, whereas incremental addition requires a request ID/idempotency key to prevent double-counting on retries.

## 8. Upserts under concurrent transactions

Consider two simultaneous requests attempting to save `sku='A-001'` before it exists in the database:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: Check / prepare to create A-001
    B->>DB: Check / prepare to create A-001
    A->>DB: INSERT A-001
    B->>DB: INSERT A-001
    DB-->>A: Succeeds or waits for lock
    DB-->>B: May wait, UPDATE, or throw duplicate key
    Note over A,B: Outcome depends on SQL, unique constraint, isolation
```

An unsafe pattern:

```java
// WRONG without concurrency coordination:
if (!existsSku(connection, sku)) {
    insertSku(connection, sku, quantity);
} else {
    updateSku(connection, sku, quantity);
}
```

`existsSku`, `insertSku`, and `updateSku` are hypothetical helpers. Both transactions can observe the row absent and both attempt to INSERT. Therefore:

1. Enforce a **unique constraint** in the DBMS to protect uniqueness.
2. Use an atomic upsert **if the DBMS supports the exact required semantics**, or use a transaction with proper locking/isolation and duplicate error handling.
3. Classify **unique violations**, serialization failures, deadlocks, and timeouts separately; never swallow every `SQLException` as "just run UPDATE."
4. Retry only appropriate failures in a **new transaction** once the DBMS marks the previous transaction failed.
5. If `commit()` fails with a network error, the state may be **ambiguous**; use a stable request ID and reconcile before repeating side-effecting writes.
6. When updates require version checks, use **optimistic locking** or `WHERE version = ?` rather than an unconditional overwriting upsert.

### 8.1. Incrementing inventory differs from setting a value

If upserting `quantity=10` to `quantity=12` means "set stock to 12," `SET quantity = new.quantity` may fit.

If the intent is "add 2," SQL should express conditional addition, yet **retries can add twice**:

```sql
UPDATE inventory
   SET quantity = quantity + ?
 WHERE sku = ?;
```

This is standard parameterized DML across DBMSs; check the affected row count. For financial, inventory, or order workflows, tie a unique request ID to an idempotency record/table in the same transaction rather than relying solely on `sku`.

## 9. Pessimistic locking: hold locks across the transaction, not across Java variables

**Pessimistic locking** is used when an application must read a record and decide how to update it without allowing another transaction to modify that record in the meantime.

General idea:

```text
BEGIN TRANSACTION
  SELECT ... lock target row(s)
  validate business rules
  UPDATE ... based on validated state
COMMIT or ROLLBACK
```

With `autoCommit=true`, a `SELECT ... FOR UPDATE` ends its transaction too early to protect a subsequent `UPDATE`. You need an explicit transaction with a **short lifetime**.

### 9.1. PostgreSQL, MySQL, and Oracle

```sql
SELECT id, quantity
  FROM inventory
 WHERE sku = ?
 FOR UPDATE;
```

This requests a **row-level lock** on returned rows according to the DBMS, engine, and current isolation level. In MySQL, pay attention to the storage engine (e.g., InnoDB), transaction mode, index/range lock scope, and isolation; do not assume all table engines behave alike.

### 9.2. SQL Server

SQL Server commonly uses table hints to request locking:

```sql
SELECT id, quantity
  FROM dbo.inventory WITH (UPDLOCK, ROWLOCK)
 WHERE sku = ?;
```

- `UPDLOCK` requests an update lock, useful when the code intends to update the row later in the same transaction.
- `ROWLOCK` hints toward row-level locking, **without strictly guaranteeing** the DBMS will not choose or escalate to coarser locks.
- When range protection akin to serializable semantics is needed, evaluate `HOLDLOCK` or appropriate isolation, query plans, and indexes.

**Never mechanically find-and-replace `FOR UPDATE` with `UPDLOCK`.** Lock scope, waiting behavior, and interactions with other statements must be verified individually.

### 9.3. Locking existing rows does not lock non-existent rows

If you run:

```sql
SELECT id FROM inventory WHERE sku = ? FOR UPDATE;
```

and the query **returns zero rows**, do not assume you have "locked the empty slot" for a new `sku`. Preventing duplicate creation requires a unique constraint and/or DBMS-specific range locking or serializable isolation. Predicate, gap, and key-range locking differ markedly across MySQL InnoDB, SQL Server, and PostgreSQL.

## 10. JDBC example: read-then-update under a pessimistic lock

This example uses an explicit transaction and **a single connection** for both the locking `SELECT` and the `UPDATE`. `quantity` is assumed non-negative, and `sku` is unique and already exists.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Locale;
import java.util.Objects;
import javax.sql.DataSource;

public final class LockedInventoryService {
    private final DataSource dataSource;

    public LockedInventoryService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    private String lockSql(Connection c) throws SQLException {
        String db = c.getMetaData().getDatabaseProductName()
            .toLowerCase(Locale.ROOT);

        if (db.contains("microsoft sql server")) {
            return """
                SELECT quantity
                  FROM dbo.inventory WITH (UPDLOCK, ROWLOCK)
                 WHERE sku = ?
                """;
        }
        if (db.contains("postgresql") || db.contains("mysql")
                || db.contains("oracle")) {
            return """
                SELECT quantity
                  FROM inventory
                 WHERE sku = ?
                 FOR UPDATE
                """;
        }
        throw new SQLException("DBMS lock not supported: " + db);
    }

    public boolean addQuantity(String sku, long delta)
            throws SQLException {
        Objects.requireNonNull(sku, "sku");
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be positive");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            boolean exists;
            long newQuantity = 0;

            try {
                try (PreparedStatement locked = c.prepareStatement(
                        lockSql(c))) {
                    locked.setString(1, sku);
                    locked.setQueryTimeout(10);

                    try (ResultSet rs = locked.executeQuery()) {
                        exists = rs.next();
                        if (exists) {
                            long current = rs.getLong("quantity");
                            newQuantity = Math.addExact(current, delta);

                            if (rs.next()) {
                                throw new SQLException(
                                    "sku is not unique"
                                );
                            }
                        }
                    }
                }

                if (exists) {
                    // Use the same Connection and transaction still holding the lock.
                    String sql =
                        "UPDATE inventory SET quantity = ? WHERE sku = ?";
                    if (c.getMetaData().getDatabaseProductName()
                            .toLowerCase(Locale.ROOT)
                            .contains("microsoft sql server")) {
                        sql = "UPDATE dbo.inventory "
                            + "SET quantity = ? WHERE sku = ?";
                    }

                    try (PreparedStatement ps =
                             c.prepareStatement(sql)) {
                        ps.setLong(1, newQuantity);
                        ps.setString(2, sku);
                        if (ps.executeUpdate() != 1) {
                            throw new SQLException(
                                "Did not update exactly one locked row"
                            );
                        }
                    }
                }
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }

            if (!exists) {
                // No row to update; end the read transaction.
                c.rollback();
                return false;
            }

            // Commit sits outside the pre-commit rollback catch:
            // if commit throws a network error, outcome may be unknown.
            c.commit();
            return true;
        }
    }
}
```

This example focuses on **lock lifecycle management**, not a full production inventory API. Verify:

- A suitable UNIQUE index exists on `sku` for efficient lookup and locking.
- The driver and DBMS support the chosen lock syntax under the target version, isolation level, and storage engine.
- No outer service owns the `Connection` while this helper commits, rolls back, or closes it.
- `Math.addExact` guards against Java `long` overflow, yet the SQL `quantity` column must also fit the range. Add non-negative constraints if required by business rules.
- `setQueryTimeout(10)` **is not equivalent** to every kind of lock-wait timeout and does not replace an end-to-end transaction deadline.
- If `sku` has no row, this method **does not upsert**. Creating new rows requires separate logic with a unique constraint; never assume "found nothing to lock" reserves an INSERT slot.
- Updates serialize against concurrent writers via DBMS locks; **retrying** an addition still risks double-adding when a commit outcome is ambiguous. Add request-ID idempotency.

### 10.1. Never hold locks across external calls

Anti-pattern:

```java
c.setAutoCommit(false);
selectForUpdate(c, sku);
remotePaymentApi(sku); // May take many seconds or time out.
updateInventory(c, sku);
c.commit();
```

These helpers are application-defined, shown only to illustrate ordering. While waiting on the network, the transaction holds both locks and a database connection. This increases pool wait queues, deadlocks, and lock timeouts.

When coordinating a database with external systems, use outbox patterns, idempotency, and compensating workflows instead of pretending an HTTP call participates in a local JDBC transaction.

## 11. NOWAIT, SKIP LOCKED, and similar mechanisms

Many applications using pessimistic locks do not want to wait indefinitely:

- **NOWAIT:** fail immediately if the lock cannot be acquired, letting the caller retry or return busy.
- **SKIP LOCKED:** skip locked rows and process other eligible rows instead.
- **Lock timeout:** wait up to a bounded limit before failing.

### 11.1. PostgreSQL, MySQL, and Oracle

These DBMSs support variants such as:

```sql
SELECT id
  FROM jobs
 WHERE status = 'READY'
 FOR UPDATE NOWAIT;
```

```sql
SELECT id
  FROM jobs
 WHERE status = 'READY'
 FOR UPDATE SKIP LOCKED;
```

In MySQL, `NOWAIT/SKIP LOCKED` support depends on compatible versions/engines, such as InnoDB in MySQL 8.0+. Oracle and PostgreSQL also support this syntax, yet compatibility with pagination, subqueries, and view types **differs**.

**A particularly important row-limiting difference:** PostgreSQL and MySQL can run queries like:

```sql
SELECT job_id
  FROM jobs
 WHERE status = 'READY'
 ORDER BY job_id
 LIMIT ?
 FOR UPDATE SKIP LOCKED;
```

This **is not portable to Oracle**: in Oracle, combining `row_limiting_clause` (`FETCH FIRST/OFFSET`) with `FOR UPDATE` in the same query block has restrictions; you cannot just replace `LIMIT` with `FETCH NEXT` and expect it to run. Design a query, PL/SQL block, or job-claiming mechanism supported by Oracle and test it on your target version.

### 11.2. SQL Server: READPAST and caveats

SQL Server can use table hints:

```sql
SELECT TOP (?) job_id
  FROM dbo.jobs WITH (UPDLOCK, READPAST, ROWLOCK)
 WHERE status = ?
 ORDER BY job_id;
```

`READPAST` skips locked rows under **specific conditions**, commonly used in queue-worker patterns. However, it is **not strictly equivalent** to `SKIP LOCKED` in every scenario: lock granularity (row/page), isolation, `READ_COMMITTED_SNAPSHOT`, and DBMS settings affect it. `ROWLOCK` is a hint, never a guarantee against page or table locks.

If you need "no waiting," SQL Server also supports session-level `SET LOCK_TIMEOUT ...`. **Be careful with connection pools:** session settings can survive across borrows if the pool/driver does not fully reset them; any timeout change requires a clear restoration policy. Do not try to configure SQL Server lock timeouts by assuming JDBC `Statement.setQueryTimeout()` carries identical semantics.

### 11.3. SKIP LOCKED fits queues, not every query

`SKIP LOCKED` intentionally returns a **partial result set** whenever rows are locked. That is helpful when multiple workers claim jobs concurrently:

```text
Transaction A locks job 101
Transaction B selects READY jobs with SKIP LOCKED
  -> B skips 101 and can pick up 102
```

Yet if used in revenue reports or audits needing all rows, it can silently omit locked data without throwing any error. **Never use `SKIP LOCKED` to "speed up" complete reporting queries.**

In a job queue, the right pattern is: **select and mark the job as claimed within the same transaction**, commit, and only then perform external work. Simply running `SELECT ... SKIP LOCKED` and committing without updating claim status lets another worker pick up the same job as soon as the lock releases.

## 12. Isolation, deadlocks, and lock duration

Pessimistic locking interacts strongly with transaction isolation:

| Factor | Impact |
| --- | --- |
| `READ COMMITTED` | Depending on the DBMS, protection for a query/transaction can vary during locking reads |
| `REPEATABLE READ` | May extend lock duration/scope and alter snapshot semantics |
| `SERIALIZABLE` | Provides stronger predicate/range protection, yet increases conflicts and serialization failures |
| Unique indexes and execution plans | Determine which exact rows or ranges are scanned and locked |
| Lock timeout / deadlock victim | One transaction may have to roll back and retry |
| Long transactions | Hold connections and locks longer, increasing p95 latency and wait queues |
| Triggers / cascades | May acquire locks on extra tables/rows outside the direct SQL statement |

Sharing the same isolation level name in JDBC **does not guarantee** DBMSs use the same physical mechanism. One DBMS may use MVCC/snapshots while another uses locking reads or different gap/key-range locks. Test lost updates, phantoms, duplicate inserts, and deadlocks on the real DBMS.

### 12.1. Reducing deadlock risk

Core guidelines:

1. Access tables and rows in a consistent order across business flows.
2. Maintain appropriate indexes so queries do not scan and lock unintended rows.
3. Keep transactions short: never wait on users, HTTP calls, or file uploads while holding locks.
4. Bound batch sizes and concurrent transactions.
5. Catch deadlock/serialization errors using verified SQLState and vendor codes.
6. Roll back the failed transaction before retrying; use backoff and a retry limit.
7. For external side effects or ambiguous commit errors, reconcile and use idempotency; never retry blindly.

**`NOWAIT` does not eliminate deadlocks on subsequent steps**, and `SKIP LOCKED` does not guarantee fairness: frequently locked jobs can be skipped repeatedly. If the domain requires avoiding job starvation, monitor job age and build requeue mechanisms.

## 13. Transaction ownership and pooled connections

In applications using connection pools, locking SQL must execute on **the same logical `Connection`** as the operations it protects.

Basic sound pattern:

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        lockAndValidate(c, sku);
        updateWithSameConnection(c, sku);
    } catch (SQLException | RuntimeException error) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
    c.commit();
}
```

`lockAndValidate` and `updateWithSameConnection` are application-defined helpers. If a repository receives a connection from a service, the repository **must not commit, roll back, or close** the caller's connection. If the repository acquires its own connection, it must close it, and the contract must clearly state transaction boundaries.

Consequences of flawed designs:

- Running the locking SELECT on connection A and the UPDATE on connection B: the two statements are not in the same local transaction.
- Returning a `ResultSet` of locked rows and closing connection A: locks may expire before processing.
- Calling `setAutoCommit(true)` inside `finally` while a transaction has not been explicitly finished: can cause unintended commits in some drivers.
- Returning a connection to the pool with an uncommitted transaction and assuming every pool rolls back identically.
- Keeping a connection open across an HTTP session or long-lived `ThreadLocal`: quickly exhausts the pool.

**Calling `Connection.close()` on a pooled connection simply returns it**, and cannot be taken as proof that the transaction committed or rolled back per business contract. Failures during `commit()` can leave an ambiguous state requiring reconciliation.

## 14. Testing the compatibility matrix on real databases

A multi-DBMS project must test **behavior**, not just "syntax runs without errors." JDBC mocks cannot simulate locking, update counts, unique indexes, isolation, or query plans of a real DBMS.

### 14.1. Before running tests

- Use a dedicated test schema/database for each DBMS; never run destructive DML on production.
- Record DBMS/version, JDBC driver/version, Java version, isolation level, and storage engine.
- Create `inventory` with unique `id`, unique `sku`, and proper types/constraints on `quantity`.
- Seed rows with known IDs, Unicode keys, non-existent keys, and `NULL` values where allowed by the schema.
- Clean up test fixtures using transactions or dedicated cleanup; note that DDL may commit implicitly depending on DBMS.
- For concurrency tests, use **two real connections** synchronized with bounded barriers/latches—never `Thread.sleep()`.
- Verify test environment permissions and TLS/credentials without logging secrets.
- Test against all supported versions, not a single embedded DB for everything.

### 14.2. Pagination matrix

| Test Case | Expectation |
| --- | --- |
| First page, size=3 | Exact first 3 rows in key order |
| Subsequent page via OFFSET | Accurate slice against an unchanging snapshot |
| Keyset `afterId` | No duplicate IDs, ascending order |
| Partial last page | Returns fewer than `pageSize` rows |
| No remaining rows | Empty list, no `SQLException` |
| Insert/delete before OFFSET boundary | Documented duplicate/skip behavior per contract |
| Duplicate timestamps in sort column | Cursor includes both timestamp and ID |
| Data containing `NULL` | `NULL` sort order and predicates match DBMS rules |
| Deep offset | Measure query plan, latency, and index usage |
| Parameter binding | Correct `LIMIT/OFFSET` vs. `OFFSET/FETCH` parameter order |

When keyset pagination spans multiple pages across separate transactions, do not assert a strict global snapshot under concurrent writers unless the test explicitly configures snapshot isolation or immutable data.

### 14.3. Upsert matrix

| Test Case | What to Verify |
| --- | --- |
| `sku` does not exist | Exactly one row inserted with expected values |
| `sku` already exists | Existing row updated; no duplicate row created |
| Two requests insert same `sku` concurrently | Unique constraint protects integrity; race handled cleanly |
| Upserted value equals current value | Do not assert identical affected-row counts across dialects |
| Table with two unique constraints | MySQL may trigger the update branch on the other unique key |
| Trigger alters values | Read back stored data instead of trusting inputs or counts |
| Failure after execute, near/during commit | Reconcile on a fresh connection; no accidental duplication |
| Retrying the same request | Upholds business idempotency |
| Multi-row batch | Check error handling and update counts |
| SQL Server/Oracle MERGE concurrency | Verify duplicate race/locking and retry policy |

### 14.4. Pessimistic locking matrix

| Test Case | What to Observe |
| --- | --- |
| A runs `SELECT ... FOR UPDATE`, B runs `UPDATE` on same row | B blocks or errors appropriately until A finishes its transaction |
| A rolls back | B proceeds according to DBMS semantics |
| `NOWAIT` on a locked row | Fails fast; SQLState/vendor code properly classified |
| `SKIP LOCKED`/`READPAST` | Locked row skipped within each dialect's limits |
| Non-existent row | `SELECT FOR UPDATE` does not automatically block duplicate INSERTs |
| Two transactions lock two rows in opposite order | Deadlock may occur; proper rollback and retry |
| Varying isolation levels | Document differences in blocking, phantoms, and range locks |
| SQL Server `READPAST` under RCSI | Test exact conditions and hints; never assume equivalence |
| Oracle row limiting + `FOR UPDATE` | Verify syntax limits; use dedicated claiming strategy |
| Long-running consumer | Measure connection/lock hold duration and pool queue wait |

**Never assert "B definitely waited for exactly 500 ms"**: schedulers, DB load, locking strategies, and network timing vary. Assert state transitions and exceptions within a **bounded timeout** and verify final persisted data.

## 15. Common mistakes when writing multi-DBMS JDBC

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `LIMIT ? OFFSET ?` on SQL Server/Oracle | Syntax error | Select dialect and use `OFFSET/FETCH` |
| Binding page size and offset in the wrong order | Returns wrong page, often silently | Test each dialect with known datasets |
| Paginating without a unique `ORDER BY` | Duplicate or skipped rows | Use a stable sort key and tie-breaker |
| Using deep OFFSET for large exports | Slow queries and shifting-offset bugs | Use keyset or snapshots as required |
| Treating keyset pagination as an absolute snapshot | New changes can still appear | Use snapshot isolation when required |
| Using `SELECT MAX(id)` to find generated keys after upsert | Race conditions and not tied to the statement | Use `getGeneratedKeys()` or tested returning/OUTPUT |
| Assuming MySQL upsert always returns `affectedRows=1` | Treats valid UPDATE branch as failure | Classify driver-specific counts |
| Assuming `ON DUPLICATE KEY` checks only `sku` | May update rows due to another unique key | Inspect all UNIQUE constraints |
| Believing `MERGE` always prevents duplicate races | Concurrency bugs or unique violations occur | Enforce unique constraints, lock/isolation, and tests |
| Running UPDATE after `FOR UPDATE` on another connection | Lock does not protect the second transaction | Use one connection for the entire unit of work |
| Using `FOR UPDATE` with `autoCommit=true` | Lock ends before the next statement | Use explicit transactions |
| Returning an open `ResultSet` to process locked rows | Cursor becomes invalid once closed | Map to DTOs within JDBC scope |
| Using `SKIP LOCKED` for reports needing complete data | Silently omits locked rows | Use snapshot or full-read strategies |
| Replacing Oracle `LIMIT` with `FETCH FIRST` plus `FOR UPDATE` | Hits syntax restrictions | Use an Oracle-compatible claim query |
| Treating `READPAST` as identical to `SKIP LOCKED` | Differs in lock scope and isolation | Test against the engine and RCSI settings |
| Holding locks during HTTP calls | Lock waits, deadlocks, pool exhaustion | Keep transactions short; use outbox/workflows |
| Catching every `SQLException` and retrying INSERT | May duplicate operations or mask connection drops | Classify SQLState and reconcile commits |
| Concatenating SQL identifiers from request input | SQL injection via table or sort names | Allowlist SQL structure, bind values |
| Running one embedded DB test for all dialects | Misses real-world discrepancies | Run integration tests per DBMS/driver |

## 16. Practice exercises

**Exercise 1 — Pagination parameter order.** Fetch page 4 with size 25 (1-based page numbering). What is the offset? In `LIMIT ? OFFSET ?` vs. `OFFSET ? ROWS FETCH NEXT ?`, what is the first parameter in each?

*Answer:* Offset = `(4-1)×25 = 75`. PostgreSQL/MySQL uses `LIMIT 25 OFFSET 75`; SQL Server/Oracle uses `OFFSET 75 ... FETCH NEXT 25`. Bind JDBC parameters in that exact order.

**Exercise 2 — Shifting OFFSET.** Page 1 contains IDs `[10,20,30]`. Another writer inserts ID 15 before you fetch page 2 with `OFFSET 3`. Which ID may appear again on page 2?

*Answer:* ID 30 can reappear because the ordered list shifted. Keyset `WHERE id>30` avoids this duplicate when the sort key is stable.

**Exercise 3 — Multiple unique keys.** A MySQL table has `UNIQUE(sku)` and `UNIQUE(barcode)`. Does `ON DUPLICATE KEY UPDATE` guarantee it only updates rows colliding on `sku`?

*Answer:* No. Violating any other UNIQUE constraint can also trigger the UPDATE branch. Check the schema and contract.

**Exercise 4 — Affected rows.** A MySQL upsert updates one row with a new quantity; the driver reports 2 affected rows. Should you conclude two rows were inserted?

*Answer:* No. MySQL commonly reports `2` for the UPDATE path of `ON DUPLICATE KEY UPDATE`. Understand driver semantics and query back data if needed.

**Exercise 5 — Pessimistic lock without a transaction.** You execute `SELECT ... FOR UPDATE` under `autoCommit=true`, close the `ResultSet`, and run `UPDATE` on a different connection. Why is this unsafe?

*Answer:* The lock may have been released as soon as the `SELECT`'s transaction ended; the `UPDATE` on another connection is unprotected.

**Exercise 6 — SKIP LOCKED.** Worker A locks job 101. Worker B runs `SKIP LOCKED` and receives job 102. Can B assume all READY jobs were scanned completely?

*Answer:* No. Job 101 was intentionally skipped because it was locked; suitable for queues, unsuitable for reports requiring complete coverage.

**Exercise 7 — SQL Server.** Why can't you replace `FOR UPDATE SKIP LOCKED` directly with `READPAST` while ignoring isolation and lock granularity?

*Answer:* `READPAST` has restrictions around row/page locks and depends on isolation/RCSI and other hints; it must be tested explicitly.

**Exercise 8 — Upsert race.** Two transactions simultaneously observe `sku='X'` missing and both try to INSERT. What DBMS enforcement is mandatory?

*Answer:* A unique constraint/index on `sku` matching the contract. Pair it with an upsert/concurrency strategy, error classification, and safe retries.

**Exercise 9 — Oracle.** Can you safely combine `FETCH FIRST 10 ROWS ONLY FOR UPDATE SKIP LOCKED` to claim 10 jobs in Oracle?

*Answer:* No. Oracle restricts combining row-limiting clauses with `FOR UPDATE` in the same query block; use a claiming strategy supported by the DBMS/version.

**Exercise 10 — Ambiguous commit.** `MERGE` or `ON CONFLICT` ran, then `commit()` threw a network exception. Can you assume nothing was written and retry an "add stock" operation under a new ID?

*Answer:* No. The transaction may have committed; retrying an addition could apply the change twice. Reconcile using a stable request ID and idempotency mechanism.

## Conclusion

**Supporting multiple DBMSs in JDBC is far more than swapping one SQL phrase for another.** Pagination must account for `ORDER BY`, row limits, deep-offset cost, and cross-page consistency; upserts must rely on UNIQUE constraints, respect the differences among `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, and `MERGE`, and handle concurrency and retries properly; and pessimistic locking must live inside a transaction on the same connection using `FOR UPDATE` or appropriate table hints with bounded lock durations. Isolate SQL differences in a dialect layer, bind parameters via `PreparedStatement`, keep connection/transaction ownership clear, and **test real behavior across each DBMS, driver, and version**. That way, Java applications can rely on standard JDBC APIs while honoring the SQL and concurrency differences of every database engine.
