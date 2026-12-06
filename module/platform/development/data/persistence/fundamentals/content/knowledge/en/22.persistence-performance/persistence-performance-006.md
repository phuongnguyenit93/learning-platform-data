# Technology-Aware Batching and Bulk Processing

In a Java application, a business workflow may need to insert thousands of order line items, update statuses across a set of records, or import a large dataset from an external system. The simplest approach is running one SQL statement per item. However, if each call travels through the driver, network, SQL engine, and a round-trip result exchange, thousands of tiny operations can become dominated by per-call overhead rather than the actual work of modifying data.

**Batching** and **batch processing** organize multiple operations into sensible groups to cut overhead, boost throughput, and bound resource usage. Yet "batching" spans distinct levels: grouping statements into a JDBC batch, writing one set-based SQL statement, sending multiple rows in one `INSERT ... VALUES`, using dedicated loaders such as PostgreSQL `COPY`, or splitting a huge job into smaller committed transactions. These choices **do not share the same atomicity, memory, network, locking, or error-handling properties**.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand techniques applicable to Java persistence, select them based on **the actual capabilities of the JDBC driver, ORM, and DBMS**, and preserve data integrity, transaction boundaries, concurrency control, and failure recovery.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **JDBC batching**, **multi-row SQL**, **set-based SQL**, **bulk loading**, and **batch jobs**.
2. Explain how batching cuts network round-trip, parse, statement-creation, and driver overhead without eliminating SQL execution or durable write costs.
3. Write `PreparedStatement.addBatch()`/`executeBatch()` and interpret `updateCounts` accurately.
4. Use transactions, rollbacks, and `BatchUpdateException` to handle partial failures without falsely reporting success.
5. Recognize when Spring JDBC, JPA/Hibernate, or SQL-centric tools can or cannot genuinely batch.
6. Choose batch sizes suited to parameter limits, payload size, memory, locks, transaction logs, and latency.
7. Separate **command batch size** from **transaction commit size** and **background job chunk size**.
8. Optimize N+1 reads, bulk imports, set-based updates, and controlled retries/idempotency.
9. Validate with actual SQL counts, throughput, p95/p99, rollbacks, and DB pressure rather than relying on config flags alone.

## 2. Concepts to Distinguish

| Concept | Mechanism | Unit optimized | What it does **not** automatically guarantee |
|---|---|---|---|
| **JDBC batch** | `addBatch()` then `executeBatch()` on `Statement`/`PreparedStatement` | Groups multiple executions at the JDBC interface; driver may optimize transmission | A single SQL statement, a single transaction, or all-or-nothing success |
| **Multi-row INSERT** | `INSERT ... VALUES (...), (...), (...)` | One SQL statement carrying multiple rows | Idempotency or staying within parameter limits |
| **Set-based SQL** | `UPDATE ... WHERE`, `UPDATE ... FROM`, `INSERT ... SELECT`, `DELETE ... WHERE` | One operation over a row set inside the DBMS | Affecting only intended rows or avoiding long locks |
| **Bulk load** | PostgreSQL `COPY` or DBMS bulk API | Streams massive volumes through a dedicated ingestion path | Easy per-row conflict handling or cross-DB portability |
| **ORM batching** | ORM groups SQL emitted during flush | Cuts round trips when persisting entities | That `saveAll` always batches SQL or works with every ID strategy |
| **Batch job** | Read/transform/write in checkpointed chunks | Bounds memory, runtime, restartability, and transaction scope | Entire job executing as one atomic transaction |
| **Batch fetch/read** | Querying a set of IDs or using fetch plans | Eliminates N+1 SELECT round trips | Avoiding over-fetching or exceeding SQL limits |

This lesson addresses both senses of "batch": **combining commands in one execution trip** and **dividing large jobs into manageable units**. Both are sometimes combined, yet must never be conflated into one concept.

### 2.1. Layers Where Batching Can Occur

~~~mermaid
flowchart TD
    A["Java list of operations"] --> B{"Choose strategy"}
    B --> C["Single set-based / multi-row SQL"]
    B --> D["JDBC PreparedStatement batch"]
    B --> E["ORM flush with batching"]
    B --> F["Bulk loader / COPY"]
    C --> G["DBMS: execution, locks, WAL"]
    D --> H["JDBC driver: protocol / rewrite"]
    E --> H
    H --> G
    F --> G
    G --> I["COMMIT / ROLLBACK per transaction"]
~~~

With JDBC batching, the application still submits multiple parameter sets or statements. **The driver decides** whether to transmit them using an optimized wire protocol or SQL rewrite. A 100-row JDBC batch does not automatically become **one multi-row INSERT SQL statement** on the server.

### 2.2. Why Can Batching Be Faster?

Suppose 2,000 tiny operations each incur roughly 4 ms of network round-trip latency. **For the assumed network round-trip portion alone**:

~~~text
Unbatched: 2,000 × 4 ms = 8,000 ms.

If technology genuinely reduces round trips to 40:
  40 × 4 ms = 160 ms.
~~~

This illustrates **only the network portion**, not a benchmark or a promise of "50x speedup." Actual total time still includes parsing, planning, WAL/redo writes, unique/FK checks, index maintenance, I/O, replication, locking, and result handling. A driver might also fail to cut round trips as much as assumed.

Always verify **at which layer** optimization actually happens—for your exact driver and database version—rather than seeing `batch` in code and assuming the system sped up.

## 3. Choose the SQL Operation Before Picking a Library

Your first question should be: **can this problem be expressed as a set-based operation inside the DB?**

### 3.1. N Separate UPDATEs vs. One Set-Based UPDATE

Suppose we need to close all expired sessions.

Java loop approach:

~~~java
for (Long sessionId : expiredIds) {
    // Each repository.markExpired(sessionId) call may emit a separate UPDATE.
    repository.markExpired(sessionId);
}
~~~

If the business rule is genuinely "close all open sessions past expiration," SQL expresses this cleanly:

~~~sql
UPDATE user_sessions
SET state = 'EXPIRED'
WHERE state = 'ACTIVE'
  AND expires_at < CURRENT_TIMESTAMP;
~~~

This is a **single set-based command**. It avoids pulling IDs into Java just to send individual UPDATEs right back. Still, affected scope must match business semantics: if a job was given a **specific set of IDs**, never replace it with a global predicate update when only that subset should change.

When restricting to an explicit set:

~~~sql
UPDATE user_sessions
SET state = 'EXPIRED'
WHERE state = 'ACTIVE'
  AND id IN (101, 102, 103);
~~~

In application code, bind parameters safely instead of concatenating uncontrolled ID strings. For huge dynamic lists, use DBMS array parameters or load IDs into a temporary/staging table rather than generating SQL with millions of literals.

### 3.2. Single Multi-Row INSERT

PostgreSQL example:

~~~sql
INSERT INTO order_items (
    order_id, line_no, sku, quantity, unit_price
) VALUES
    (42, 1, 'BOOK-01', 2, 125000.00),
    (42, 2, 'PEN-04',  3,   5000.00),
    (42, 3, 'BAG-02',  1, 150000.00);
~~~

Everything executes inside **one INSERT statement**; the DBMS checks constraints and reports errors at the statement level. However:

- Prepared-statement parameter counts, SQL length, and message packet sizes have driver/DBMS limits.
- A gigantic SQL statement burns memory, parse/plan time, and resources for longer.
- Violating one constraint typically fails the entire INSERT; never assume invalid rows are skipped automatically.
- Index and WAL write volume still scales with the actual data written.
- Never assume multi-row INSERT beats `COPY` or JDBC batching across every workload.

### 3.3. `INSERT ... SELECT` and `UPDATE ... FROM`

When source data already resides in the database, set-based transforms avoid network round trips to Java:

~~~sql
INSERT INTO shipment_candidates (order_id, created_at)
SELECT id, CURRENT_TIMESTAMP
FROM orders
WHERE status = 'PAID'
  AND shipping_required = TRUE
ON CONFLICT (order_id) DO NOTHING;
~~~

This requires a matching unique/primary key on `order_id`. `ON CONFLICT DO NOTHING` makes re-running safe **for same-key inserts**, yet you must still validate business content: an existing row does not prove its data is correct.

When reconciling from a staging table:

~~~sql
UPDATE products AS p
SET price = s.new_price
FROM product_price_staging AS s
WHERE p.id = s.product_id
  AND s.validated = TRUE;
~~~

Design staging so at most one valid candidate row matches each `product_id`. If multiple source rows match one target row, the chosen value can be non-deterministic or wrong for business rules. Enforce uniqueness, select by version/timestamp, and test on your DBMS.

### 3.4. Even One Set-Based SQL Statement Can Be the Wrong Choice

Never run a single `UPDATE` touching millions of rows during peak traffic just because it is "one SQL query." It can:

- Lock huge numbers of rows for a long time.
- Generate massive WAL/redo and replication lag.
- Inflate rollback time on failure.
- Cause table bloat and MVCC pressure.
- Block other business transactions.

When a set-based operation has too wide a blast radius, **chunking into separate committed batches** can be safer if business semantics tolerate incremental updates.

## 4. JDBC Batching: API Contract and Practical Limits

The JDBC API provides:

~~~java
PreparedStatement ps = connection.prepareStatement(
    "INSERT INTO audit_events(event_id, event_type) VALUES (?, ?)");

ps.setLong(1, 1001L);
ps.setString(2, "CREATED");
ps.addBatch();

ps.setLong(1, 1002L);
ps.setString(2, "APPROVED");
ps.addBatch();

int[] counts = ps.executeBatch();
~~~

This snippet illustrates the API only. Real code must close `PreparedStatement`/`Connection`, manage transactions, handle exceptions, and inspect `counts`. On `PreparedStatement`, each `addBatch()` queues one parameter set, and `executeBatch()` submits the queued group to the driver. After execution, understand batch state lifecycle so old batches are never re-submitted accidentally.

### 4.1. Checking JDBC Driver Support

You can query metadata:

~~~java
boolean supported =
    connection.getMetaData().supportsBatchUpdates();
~~~

A `true` result only means the driver claims batch update support. It does **not** mean:

- The driver always rewrites inserts into a single multi-row `INSERT`.
- Latency drops strictly linearly with batch size.
- The DBMS executes the batch atomically without an explicit transaction.
- Enabling batching makes every ORM automatically use it.

Actual optimization depends on driver/version, wire protocol, SQL form, `getGeneratedKeys` usage, transactions, prepared statements, and settings.

### 4.2. `Statement.addBatch(sql)` vs. `PreparedStatement.addBatch()`

`Statement` can hold arbitrary distinct SQL strings. `PreparedStatement` fixes one SQL template with multiple parameter sets:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET name = ? WHERE id = ?")) {
    for (ProductRename rename : renames) {
        ps.setString(1, rename.newName());
        ps.setLong(2, rename.productId());
        ps.addBatch();
    }
    int[] counts = ps.executeBatch();
}
~~~

With user-supplied data, prefer `PreparedStatement` parameter binding over concatenating SQL strings. Prepared statements also clarify SQL structure, though they do not eliminate all parse/plan costs or guarantee identical plan reuse across every backend.

### 4.3. What Does `executeBatch()` Return?

Per JDBC, `executeBatch()` returns an `int[]` corresponding to batched commands. Typical entries are:

- A non-negative integer: affected row count, per driver capability.
- `Statement.SUCCESS_NO_INFO` (`-2`): command succeeded, exact row count unavailable.
- `Statement.EXECUTE_FAILED` (`-3`): command failed when reported inline by the driver.

On error, JDBC may throw `BatchUpdateException`. `getUpdateCounts()` can contain counts for commands processed prior to the failure, or include failure markers for subsequent items depending on whether the driver halts or continues. **Never assume the array length always matches batch size or rely on one driver's exact behavior across all drivers.**

`BatchUpdateException` is a `SQLException`: preserve SQLSTATE, vendor code, `getCause()`, and the `getNextException()` chain when logging or translating errors. Never wrap it into `RuntimeException("Batch failed")` and discard root diagnostics.

### 4.4. Reported Update Counts Do Not Prove Transaction Commit

A batch can execute cleanly inside a transaction, only for a later business step to fail and roll back the entire transaction—or a network drop during `COMMIT` can leave the outcome uncertain. Distinguish:

~~~text
addBatch()      -> queue parameter set in driver
executeBatch()  -> driver transmits and receives execution results
commit()        -> ask DBMS to finalize the transaction
close()         -> return/release connection resources
~~~

Never record "N rows durably saved" merely because `executeBatch()` returned positive counts inside an uncommitted transaction.

## 5. Full Java JDBC Example: Batched Inserts

Suppose we need to insert order line items. Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE order_items (
    order_id   BIGINT NOT NULL,
    line_no    INTEGER NOT NULL CHECK (line_no > 0),
    sku        TEXT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

The composite primary key `(order_id, line_no)` prevents duplicate line positions within an order. Production schemas should also enforce foreign keys to `orders` if required; omitted here to focus on batching.

### 5.1. One Transaction for All Lines of an Order

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import javax.sql.DataSource;

public final class OrderItemBatchWriter {
    private static final int BATCH_SIZE = 200;
    private final DataSource dataSource;

    public record Line(
        int lineNo, String sku, int quantity, BigDecimal unitPrice) {}

    public OrderItemBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insertAll(long orderId, List<Line> lines)
            throws SQLException {
        for (Line line : lines) {
            if (line.lineNo() <= 0
                    || line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPrice() == null
                    || line.unitPrice().signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            Throwable originalFailure = null;

            try {
                connection.setAutoCommit(false);

                try (PreparedStatement ps = connection.prepareStatement(
                        """
                        INSERT INTO order_items (
                            order_id, line_no, sku, quantity, unit_price
                        ) VALUES (?, ?, ?, ?, ?)
                        """)) {
                    int pending = 0;

                    for (Line line : lines) {
                        ps.setLong(1, orderId);
                        ps.setInt(2, line.lineNo());
                        ps.setString(3, line.sku());
                        ps.setInt(4, line.quantity());
                        ps.setBigDecimal(5, line.unitPrice());
                        ps.addBatch();
                        pending++;

                        if (pending == BATCH_SIZE) {
                            validateCounts(ps.executeBatch());
                            pending = 0;
                        }
                    }
                    if (pending > 0) {
                        validateCounts(ps.executeBatch());
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                originalFailure = failure;
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                try {
                    connection.setAutoCommit(originalAutoCommit);
                } catch (SQLException restoreFailure) {
                    if (originalFailure != null) {
                        originalFailure.addSuppressed(restoreFailure);
                    } else {
                        throw restoreFailure;
                    }
                }
            }
        }
    }

    private static void validateCounts(int[] counts)
            throws SQLException {
        for (int count : counts) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("One JDBC batch item failed");
            }
            if (count != Statement.SUCCESS_NO_INFO && count != 1) {
                throw new SQLException(
                    "Unexpected affected-row count: " + count);
            }
        }
    }
}
~~~

**Example limitations:** `lines` sits in memory and is assumed to belong to one order; `lineNo` must be unique per business rules. For massive datasets, stream or chunk inputs rather than materializing an entire job into a `List`. This snippet does not cover full money transfers, invoicing, or API-level request deduplication.

### 5.2. Why Is There Still Only One Commit?

We flushed `executeBatch()` groups of up to 200 items. Yet because `connection.setAutoCommit(false)`, all groups share **one transaction**:

~~~text
BEGIN transaction
    executeBatch(200 rows)
    executeBatch(200 rows)
    executeBatch(37 rows)
COMMIT once
~~~

If an INSERT in the final group hits a constraint violation, the application rolls back all **437 rows from this call**, not merely the last 37, assuming transactional DBMS tables and no prior commit.

This fits when an order requires **all lines or no lines**. For an independent multi-million-row import, committing per chunk may be appropriate. Changing JDBC batch size **does not automatically change transaction boundaries**.

### 5.3. Watch Out for Errors Immediately After Commit

The example restores `autoCommit` in `finally`. If `commit()` succeeded yet resetting the connection fails, the caller still sees a `SQLException` even though data committed. If the network drops mid-commit, the outcome is **ambiguous**.

Never blindly retry `insertAll` on every `SQLException`: the first attempt might already have committed. Real systems need unique operation IDs, key constraints, status lookup/reconciliation, and error-specific retry policies.

### 5.4. Batch Outcomes and `BatchUpdateException`

When `executeBatch()` throws `BatchUpdateException`, diagnostic logging can look like:

~~~java
catch (java.sql.BatchUpdateException error) {
    int[] partialCounts = error.getUpdateCounts();

    // Observe driver-reported counts without assuming commit state.
    logger.warn(
        "Batch failed; reportedItems={}, sqlState={}, vendorCode={}",
        partialCounts.length, error.getSQLState(), error.getErrorCode(),
        error
    );
    throw error; // Preserve cause, nextException, and stack trace.
}
~~~

This assumes `logger` is already configured; avoid logging duplicate stack traces across every layer. For retries, inspect SQLSTATE/vendor codes and transaction state—**never infer final commit success from `partialCounts`**.

## 6. Transactions and Partial Failures: Three Independent Scopes

Separate these clearly:

1. **Execution batch:** one `executeBatch()` group or one bulk SQL statement.
2. **Transaction:** operations sharing one `COMMIT` or `ROLLBACK`.
3. **Job/checkpoint:** work tracked as completed for restartability.

Comparing options over 1,000 rows:

| Strategy | Statement dispatch | Commits | If row 750 fails |
|---|---|---|---|
| Unbatched, single transaction | 1,000 executes | Once | Can roll back all 1,000 |
| JDBC batch 100, single transaction | 10 `executeBatch()` calls | Once | Can roll back all 1,000 |
| JDBC batch 100, commit per chunk | 10 `executeBatch()` calls | 10 times | First 700 rows may already be committed |
| Single 1,000-row multi-row INSERT | One SQL | Depends on transaction | Statement fails per DBMS semantics |
| COPY to staging, then merge | Bulk load + one or more SQL calls | Application-designed | Depends on staging/merge boundaries |

"Can roll back" assumes transactional DBMS/tables and proper rollback handling. With `autoCommit=true`, drivers/DBMSs may already have committed earlier items in the batch before throwing an error. Never promise full-batch atomicity solely because the API is named `executeBatch`.

### 6.1. PostgreSQL and Aborted Transactions

In PostgreSQL, once a SQL error occurs inside a normal transaction, the transaction enters an aborted state until rolled back (or restored to a savepoint). Continuing to submit statements after a unique violation or deadlock within the same transaction is not a viable "skip bad row and keep going" strategy.

If the goal is "ingest valid rows, quarantine invalid ones," design up front:

- Validate input prior to batching.
- Load into staging and classify bad rows.
- Commit per chunk where business rules allow.
- Use explicit constraints and conflict policies.
- Record per-chunk outcomes/checkpoints and map exceptions semantically.

**Per-row savepoints** can isolate row errors in narrow scenarios, yet add heavy overhead and are rarely suitable for high-volume bulk throughput.

### 6.2. `getGeneratedKeys` and Batched INSERTs

When the DB generates keys, Java may need them back to insert child records. `getGeneratedKeys()` supports retrieving keys on some paths, yet how drivers map generated keys back to batch items—and interact with SQL rewrites/`RETURNING` and conflicts—**varies by driver, DBMS, and SQL form**.

When reliable ID mapping is required:

- Consider generating IDs in the application (UUIDs or engineered ID generators).
- Use ORM/provider ID strategies compatible with batching (e.g., pooled sequences).
- Or use `RETURNING` and join results back by explicit business keys if supported by your DBMS/driver.

Never extrapolate from one driver test to assume every JDBC batch returns ordered generated keys reliably.

## 7. Spring JDBC: `batchUpdate` Does Not Equal a Transaction

With Spring `JdbcTemplate`, you can supply a list of parameter arrays:

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

public final class ProductPriceWriter {
    private final JdbcTemplate jdbcTemplate;

    public ProductPriceWriter(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public void updatePrices(List<Object[]> rows) {
        jdbcTemplate.batchUpdate(
            "UPDATE products SET price = ? WHERE id = ?",
            rows
        );
    }
}
~~~

Each `Object[]` holds `price` and `id`. Validate types and values before invoking. `batchUpdate` can leverage JDBC driver batching, yet **does not define the transaction boundary of a use case**.

When business rules require multi-table atomicity, place the transaction boundary on the application service:

~~~java
@Service
public class ProductImportService {
    private final ProductPriceWriter prices;
    private final AuditWriter audit;

    public ProductImportService(ProductPriceWriter prices, AuditWriter audit) {
        this.prices = prices;
        this.audit = audit;
    }

    @Transactional
    public void importChunk(List<Object[]> changes) {
        prices.updatePrices(changes);
        audit.recordPriceImport(changes.size());
    }
}
~~~

This illustrates structure: `AuditWriter` and bean/transaction-manager config must exist. To share one transaction, both writers must use the same `DataSource`/transaction manager. If `audit` fires an HTTP request to an external system, `@Transactional` cannot roll back that external side effect.

When **each chunk needs its own commit**, the orchestrator should invoke a `@Transactional` bean method through a Spring proxy per chunk. Never call a `@Transactional` method via `this` within the same bean expecting a new transaction interceptor; self-invocation bypasses Spring proxies.

## 8. ORM/JPA/Hibernate: Batching SQL Requires Understanding the Persistence Context

In Jakarta Persistence, code often looks like:

~~~java
for (OrderItemEntity item : items) {
    entityManager.persist(item);
}
~~~

Multiple `persist()` calls do not necessarily trigger immediate per-call SQL. The provider may queue entities inside the persistence context and emit SQL upon `flush`. Even then, that **does not guarantee** the driver will send emitted SQL as a JDBC batch.

### 8.1. Illustrative Batching Configuration

In Hibernate, common properties look like:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

General intent:

- `hibernate.jdbc.batch_size` sets the JDBC batch size Hibernate may use.
- `order_inserts`/`order_updates` allow sorting operations to group identical SQL templates together.
- The provider may still decline to batch in some cases depending on entity mappings, ID generation, driver, constraints, and settings.

These are illustrative Hibernate property names; exact keys in Spring Boot or specific Hibernate versions may vary. Verify effective config and emitted SQL rather than treating config properties as guaranteed speedups.

### 8.2. `IDENTITY` Strategy Can Disable Insert Batching

With `@GeneratedValue(strategy = GenerationType.IDENTITY)`, the provider often must execute INSERT immediately to retrieve DB-generated IDs. Hibernate typically **cannot apply standard JDBC insert batching** to identity-generated entities. ID choices also depend on the DBMS:

- Pooled `SEQUENCE` allocation cuts round trips for ID generation while enabling batching.
- Application-generated UUIDs avoid waiting on DB key assignment, trading off key size, index locality, and fragmentation.
- Never change primary-key strategies on production tables solely for batch speed without evaluating schemas, foreign keys, ordering, and migrations.

Calling `saveAll(...)` on a repository **is not proof** that INSERTs ran in an efficient batch. Enable SQL/metric instrumentation and check actual DB statements.

### 8.3. Flushing and Clearing per Chunk to Bound Memory

JPA `EntityManager` example:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class ImportPersistenceService {
    private final EntityManager entityManager;

    public ImportPersistenceService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void persistItems(List<OrderItemEntity> items) {
        final int flushSize = 100;
        int count = 0;

        for (OrderItemEntity item : items) {
            entityManager.persist(item);
            if (++count % flushSize == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
~~~

`flush()` pushes pending changes to the DB and `clear()` evicts managed entities from the persistence context; neither **commits** the transaction. Here, `@Transactional` wraps the whole method so the entire list remains **one transaction**.

Pay close attention to caveats:

- `clear()` **detaches every managed entity** in the context, not only newly persisted items. Never call it mid-use-case while other entities depend on dirty checking or cascading.
- Flushing can throw constraint errors prior to commit; the transaction manager still must roll back.
- Cascades, orphan removal, versioning, and lazy proxies complicate `clear()` inside object graphs.
- If the input list is huge, passing a full `List` still holds it all in heap; stream or page inputs to bound end-to-end memory.
- Flush count is not SQL round-trip count; verify actual batching separately.

### 8.4. Bulk JPQL vs. Entity Dirty Checking

JPA supports set-based updates:

~~~java
int changed = entityManager.createQuery(
    """
    update ProductEntity p
    set p.archived = true
    where p.lastSeenAt < :cutoff
      and p.archived = false
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Bulk JPQL avoids loading entities into memory one by one. However, it **bypasses normal entity lifecycle callbacks and dirty checking**, does not automatically synchronize the first-level persistence context, and does not automatically maintain `@Version` like individual entity updates. When mixing bulk JPQL with ORM entities, `flush` beforehand and `clear/refresh` afterward as needed, and handle concurrency/versioning explicitly.

When business invariants require entity callbacks, per-object validation, or change auditing, never swap in an unchecked bulk `UPDATE` merely for speed.

## 9. Frameworks and Drivers Have Different Capabilities

The same goal—"write 10,000 rows"—behaves very differently across stacks. Know **the final SQL path** from framework to DBMS.

### 9.1. MyBatis and SQL-Centric Tools

MyBatis offers a batch executor mode (`ExecutorType.BATCH`) that queues compatible mapper statements and flushes per framework contract. Distinguish:

- When a mapper call enters the executor queue.
- When the executor flushes commands to the driver.
- When the underlying transaction commits.
- Whether a batch shares one SQL template or interleaves different statements.
- How the mapper retrieves generated keys and affected counts.

Similarly, jOOQ or direct JDBC layers expose batch APIs and set-based SQL builders. **Method names** never substitute for checking the driver and observed SQL. Mixing ORM for rich domain entities with SQL-centric access for bulk jobs works well when transaction and concurrency boundaries are aligned.

### 9.2. PostgreSQL JDBC Driver and Batch Rewriting

Some PostgreSQL JDBC driver versions/configs support rewriting compatible batched INSERTs into multi-row `VALUES` statements via options such as `reWriteBatchedInserts`.

Whether this applies depends on:

- pgjdbc version/config and how statements are prepared.
- Whether the SQL form is eligible for rewriting.
- Generated keys, `RETURNING`, constraints, and result handling.
- SQL size and parameter binding limits.
- How many statements the server actually receives.

Never assume "turning on `reWriteBatchedInserts` automatically makes every batch fast." Consult documentation for your exact driver version and **measure real SQL and round trips**. Other DBMSs and drivers have completely different property names and mechanisms.

### 9.3. Transaction and Locking Behavior Depends on DBMS

PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle all support bulk execution, yet differ in:

- Mid-batch error behavior and ability to continue remaining commands.
- Auto-commit and transaction rules.
- Parameter count, SQL length, and wire packet limits.
- Generated-key retrieval.
- Upsert/merge syntax, bulk loaders, and lock granularity.
- Logging and undo/MVCC management.

Before choosing vendor-specific optimizations, pin down exact **DBMS + version + JDBC driver + framework**. Never copy PostgreSQL `ON CONFLICT` or `COPY` directly to another DBMS assuming identical behavior.

## 10. PostgreSQL `COPY` and the Staging Pattern for Massive Imports

For multi-million-row CSV imports, a dedicated DBMS bulk loader avoids per-row `INSERT` overhead. In PostgreSQL, `COPY` is a strong option to evaluate.

### 10.1. Why Not Load Dirty External Data Directly Into Business Tables?

A supplier price feed might contain:

- Unknown product IDs.
- Negative prices or wrong currencies.
- Multiple rows for the same product with different versions.
- Corrupted encoding or malformed formats.
- Duplicate rows from re-sent files.

Streaming directly into tables with heavy indexes, foreign keys, and invariants can abort the entire import on a single bad row or hold long locks.

A robust staging architecture:

~~~text
CSV / external feed
          |
          v
Parse, normalize, validate input
          |
          v
COPY / bulk loader -> staging table
          |
          v
SQL validation and quarantine of bad rows
          |
          v
Deduplicate by business key/version
          |
          v
INSERT ... SELECT or UPDATE ... FROM
          |
          v
Core table -> verify outcome, checkpoint
~~~

**Staging** isolates raw ingestion cost from updating core transactional tables. Still apply proper retention, access control, and sensitive-data handling to staging tables too.

### 10.2. Illustrative `COPY` Usage

~~~sql
CREATE TEMP TABLE price_import_staging (
    product_id     BIGINT NOT NULL,
    price          NUMERIC(14, 2) NOT NULL,
    source_version BIGINT NOT NULL
) ON COMMIT PRESERVE ROWS;
~~~

PostgreSQL command:

~~~sql
COPY price_import_staging (
    product_id, price, source_version
)
FROM STDIN
WITH (FORMAT csv, HEADER true);
~~~

`COPY ... FROM STDIN` streams data over a dedicated protocol/API; in Java, this typically uses PostgreSQL's `CopyManager` or driver-specific streaming APIs, **not** ordinary `PreparedStatement.executeUpdate()` across arbitrary JDBC drivers. CSV inputs require verified headers, encodings, and escaping.

Using `TEMP TABLE` ties table lifetime to the **DB session**. Behind a connection pool, temporary tables bind to a physical session and vanish or leak across borrowed connections. A staging job must either pin one connection/session or use a permanent staging table keyed by `import_id` with explicit cleanup—never share fixed temporary table names casually across requests.

### 10.3. Set-Based Merge with Version Guard

Assuming the core table:

~~~sql
CREATE TABLE products (
    id      BIGINT PRIMARY KEY,
    price   NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    version BIGINT NOT NULL
);
~~~

After validating staging data, you can pick the **highest version** per product and upsert:

~~~sql
WITH latest AS (
    SELECT DISTINCT ON (product_id)
        product_id,
        price,
        source_version
    FROM price_import_staging
    WHERE price >= 0
    ORDER BY product_id, source_version DESC
)
INSERT INTO products (id, price, version)
SELECT product_id, price, source_version
FROM latest
ON CONFLICT (id)
DO UPDATE SET
    price = EXCLUDED.price,
    version = EXCLUDED.version
WHERE products.version < EXCLUDED.version;
~~~

This PostgreSQL SQL **applies only strictly newer versions**, preventing stale data from overwriting newer prices. Note a critical edge case: if staging contains **multiple rows with the same `product_id` and identical `source_version` but conflicting prices**, `ORDER BY product_id, source_version DESC` does not choose deterministically. Add a deterministic tie-breaker/source priority or reject conflicting duplicates **before merging**.

Real systems must also verify pricing permissions, currency, valid bounds, feed origin, and version rules. `WHERE price >= 0` is purely illustrative and never replaces error reporting.

### 10.4. Bulk Loading Does Not Provide Exactly-Once Semantics

If a file is re-submitted, you still need batch identifiers like `import_id`, business-key constraints, and persisted commit records. Fast `COPY` does not solve:

- Re-sent files.
- Committing a batch while the client loses connection before receiving confirmation.
- Partial chunks already merged before failure.
- Concurrent feeds updating the same product out of order.
- Worker crashes between merge commit and checkpoint persistence.

Therefore, bulk ingestion requires **idempotency, checkpoints, reconciliation, and authoritative-source checks** just like every other persistence path.

## 11. Batching Reads: Avoiding N+1 and Chatty Small Queries

Batching applies to reads too. Fetching 500 orders and then querying each order's customer individually triggers N+1 SELECTs:

~~~text
1 SELECT fetches 500 orders.
500 separate SELECTs fetch each order's customer.
~~~

When only customer display names are needed, a JOIN/projection query fits cleanly:

~~~sql
SELECT o.id, o.status, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
WHERE o.created_at >= ?;
~~~

When fetching customer data for an existing ID list, query in groups:

~~~sql
SELECT id, display_name
FROM customers
WHERE id IN (?, ?, ?, ?);
~~~

The `?` markers are JDBC placeholders; when list length varies, build placeholders from **controlled** ID counts and bind each value—never concatenate raw user values. For huge sets, use staging/temporary tables, driver-supported array parameters, or alternative JOINs.

### 11.1. ORM Batch Fetching and Fetch Joins Have Trade-Offs

Hibernate supports batch fetching for lazy associations, coalescing queries across multiple entities of the same type. Still:

- Batch fetching cuts SQL count yet may load more columns/data than the API needs.
- Collection fetch joins multiply returned rows by child counts.
- Paginating over multi-collection joins breaks parent-per-page semantics.
- A slim projection fetching only needed columns often beats materializing full entity graphs.

Choose fetch plans **per use case** and inspect actual SQL and row counts rather than flipping associations to `EAGER`. N+1 signals an access-pattern fix, not a reason to raise write batch sizes.

### 11.2. Batched Reads Can Shift Data Freshness

If a job reads page by page in separate transactions, each page can observe a different snapshot depending on isolation and DBMS. If a report requires one whole-dataset snapshot, configure appropriate transaction/snapshot isolation—accepting snapshot retention overhead—or use consistent export mechanisms.

Never confuse "reading in pages" with "reading one snapshot." Paging bounds memory and data size; it does not freeze concurrent updates.

## 12. Choose Batch Size Using Measured Data

There is no magic constant like "batch size 1,000 is always optimal." Ideal size depends on:

- Network latency between app and DB.
- Column counts, data types, and bind-parameter counts.
- Row sizes or LOB/JSON payloads.
- Driver command-rewriting/coalescing capabilities.
- SQL, index, trigger, FK, and WAL/redo costs.
- JVM and DBMS memory budgets.
- Transaction/lock hold duration.
- Contention with concurrent services.
- Failure tolerance and chunk replay cost.

### 12.1. Separate Three Configuration Knobs

An import job of 100,000 rows might configure:

~~~text
JDBC batch size = 200 statements / executeBatch
Transaction chunk size = 1,000 rows / COMMIT
Reader page size = 500 rows / page

Each transaction:
  reads/processes up to 1,000 rows
  sends 5 JDBC batches x 200
  COMMITs once
  persists a durable checkpoint
~~~

These numbers are **experimental starting points**, never universal defaults. If business rules mandate all 100,000 rows commit atomically, splitting into 1,000-row transactions **alters atomicity** and is invalid.

### 12.2. SQL Size and Bind Parameter Limits

A 12-column multi-row INSERT of 2,000 rows needs **24,000 bind values**. Drivers and DBMSs impose limits on parameter counts, wire messages, and SQL length. Some PostgreSQL drivers/protocols enforce strict bind-parameter caps; never copy a magic number blindly across versions and drivers.

Oversized batches also amplify:

- SQL parsing/planning overhead and memory usage.
- Cost of transmitting large payloads over flaky networks.
- Lock hold duration and transaction log growth.
- Rework when partial errors force retries.
- Volume of records needing duplicate/reconciliation checks after ambiguous commits.

Bound batches by **both row count and total bytes**, especially with JSON, BLOBs, and large text. A 100-row batch carrying 2 MB payloads each outweighs 2,000 tiny rows.

### 12.3. Measure Properly

A minimal experiment:

1. Use production-like data: row counts, payload sizes, unique/FK skew, and indexes.
2. Keep DBMS, driver, connection pool, and transaction config identical.
3. Sweep batch sizes such as 1, 20, 100, 500 (illustrative comparison points).
4. Hold row counts, concurrency, and DB state constant across runs.
5. Measure throughput, total duration, p95/p99, rows/sec, lock waits, DB CPU/I/O/WAL, and retries.
6. Verify **actual SQL counts** and whether driver rewriting occurred.
7. Pick a stable operating region meeting SLAs rather than chasing a single noisy peak run.

A setting that flies with 1 worker can overwhelm the DB when 20 workers run together. Test peak concurrency and watch impacts on other business queries sharing the DB.

### 12.4. When Does a Larger Batch Size Slow Things Down?

Slowdowns happen when:

- The DB hits I/O or CPU ceilings and big batches create bursts.
- One transaction holds wide locks, worsening lock waits/deadlocks.
- Huge SQL strings slow parsing/planning.
- Concurrent batches contend on hot index leaf pages.
- Driver/server allocate huge buffers for parameters and results.
- Retrying big failed batches repeats massive work after tiny errors.

The performance curve often climbs, plateaus, and then degrades. **Measure at the real bottleneck**, not merely Java call frequency.

## 13. Long-Running Batch Jobs: Checkpoints, Partitioning, and Transaction Bounds

Jobs importing or exporting millions of rows require pause, resume, and fault handling. Driver batch size covers only a tiny slice of that design.

### 13.1. Keyset Paging and Chunk Commits

Example scanning IDs to process:

~~~sql
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id
LIMIT ?;
~~~

After each chunk, apply target updates, commit, and persist progress checkpoints safely. Compared to `OFFSET` over mutating tables, keyset paging is steadier for many workloads, yet still check:

- Can lower IDs appear after a checkpoint?
- Can older rows change filter eligibility while the job runs?
- Is the checkpoint saved inside, before, or after the target transaction?
- Can chunks replay safely without duplicating results?
- Is catch-up/reconciliation needed for missed rows?

A checkpoint is meaningful only when tied to **committed work** or idempotent replay. Saving a checkpoint before the target commits loses work on crashes.

### 13.2. Spring Batch and Chunk Semantics

In Spring Batch, a step coordinates `ItemReader` → `ItemProcessor` → `ItemWriter` under configured chunk policies, transaction managers, checkpoints, and retry/skip rules.

Mental model:

~~~text
read up to N items
    -> process
    -> write in batch
    -> commit chunk
    -> checkpoint state
    -> next chunk
~~~

**Chunk size** sets step processing/commit boundaries; it does not guarantee the JDBC driver batches SQL efficiently. `ItemWriter` must use a properly batched JDBC/ORM implementation if SQL batching is desired.

Before allowing skips on bad rows, determine:

- Data error vs. transient error?
- Can skipping violate business invariants?
- Were partial writes in the chunk rolled back properly?
- Will chunk retries duplicate external non-DB side effects?
- Are quarantined bad rows audited and logged for remediation?

Never configure infinite retries for constraint violations or malformed schemas. For ambiguous commit errors, reconcile using business keys prior to re-running.

### 13.3. Multiple Workers Processing a DB Queue

When the database stores a job queue table, PostgreSQL `FOR UPDATE SKIP LOCKED` lets multiple workers **claim** unlocked rows:

~~~sql
BEGIN;

WITH picked AS (
    SELECT id
    FROM import_jobs
    WHERE state = 'READY'
    ORDER BY priority DESC, id
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE import_jobs AS j
SET state = 'CLAIMED',
    claimed_at = CURRENT_TIMESTAMP
FROM picked
WHERE j.id = picked.id
RETURNING j.id, j.payload;

COMMIT;
~~~

This illustrates claiming only, not a full job runner. Once committed, jobs are marked `CLAIMED`, letting workers process outside DB transactions and acknowledge via tokens/leases afterward.

Also design:

- Lease timeouts and reclamation if a worker dies.
- Claim tokens/owners so stale workers cannot acknowledge after expiry.
- Idempotency for jobs executed twice.
- Concurrency limits and backpressure.
- Stuck-job detection, backoff retries, and manual dead-letter queues.
- Fairness: `SKIP LOCKED` does not guarantee prompt selection for every item.

Never hold row-locking transactions/connections open during slow HTTP calls or file transfers.

## 14. Batching, Locks, and Cross-Transaction Contention

Large batches cut round trips yet modify more rows per transaction and hold locks longer.

### 14.1. Deadlocks When Concurrent Batches Update Rows in Different Orders

~~~text
T1: UPDATE product 1 -> holds lock 1
T2: UPDATE product 2 -> holds lock 2
T1: UPDATE product 2 -> waits for lock 2
T2: UPDATE product 1 -> waits for lock 1

=> Wait cycle; DBMS may detect deadlock and abort one transaction.
~~~

Reduce risk by:

- Enforcing canonical update order by key (e.g., `ORDER BY product_id` in Java before emitting UPDATEs).
- Keeping transactions short and avoiding external network calls while holding connections/locks.
- Indexing predicates so SQL locks target rows directly instead of scanning widely.
- Retrying **entire aborted transactions** with bounded backoff if business rules allow.
- Limiting concurrent workers touching hot key sets.

Caveat: sorting inputs does not guarantee an engine acquires locks in that exact order inside complex set-based SQL. Inspect plans and DBMS locking behavior.

### 14.2. Indexed Tables Cost More Than Empty Tables

Every INSERT/UPDATE maintains all associated indexes and constraints. Bulk-loading into heavily indexed tables burns substantial CPU/I/O. For one-time historical loads into dedicated tables, you can sometimes:

1. Bulk-load into staging or a fresh target table.
2. Validate and deduplicate.
3. Build required indexes under controlled maintenance.
4. Cut over read paths once ready.

Never drop production unique constraints, foreign keys, or auditing just for speed if bad data could enter. "Load first, index later" suits isolated ingestion pipelines with verification gates.

### 14.3. Respect the System-Wide Connection Budget

A job running 20 workers holding connections for seconds competes directly with HTTP traffic. Across multiple application replicas, total pool sizes can hit DB limits. Batch jobs need:

- Dedicated concurrency caps.
- Pool sizing aligned with the overall DB connection budget.
- Appropriate transaction duration and statement timeouts.
- Monitoring of pool active/idle/pending alongside DB CPU/I/O/lock waits.
- Throttling or deferral during production traffic peaks.

"Batching reduces round trips" never justifies spinning up unbounded parallel workers.

## 15. Idempotency, Retries, and Uncertain Commit Outcomes

Batch processing routinely encounters **partial completion without caller confirmation**.

### 15.1. Failure Between Committed Chunks

Suppose a job runs three 1,000-row chunks:

~~~text
Chunk 1: COMMIT success
Chunk 2: COMMIT success
Chunk 3: fail, rollback

Target state:
  First 2,000 rows are committed.
  Chunk 3 did not complete.
~~~

Retrying the entire job cannot pretend "nothing happened yet." You need checkpoints and idempotent operations, such as unique keys on `(import_id, source_row_id)` or natural business keys.

### 15.2. Connection Loss Around COMMIT

If the app sends `COMMIT` and the network drops before receiving confirmation, the DB **may or may not have committed**. Calling rollback or catching a network `SQLException` does not prove the commit failed.

For sensitive data like transfers, inventory, and payments, maintain:

- Stable operation/import IDs.
- Unique constraints or ledgers recording processed commands.
- Business-level state lookup on a fresh connection.
- Rules to return identical outcomes for duplicate requests when contracts allow.
- Bounded retries that never duplicate external side effects like emails or charges.

### 15.3. `ON CONFLICT DO NOTHING` Does Not Solve Everything

Example:

~~~sql
INSERT INTO inventory_adjustments (
    adjustment_id, sku, delta
) VALUES (?, ?, ?)
ON CONFLICT (adjustment_id) DO NOTHING;
~~~

Unique `adjustment_id` stops double insertion of the same command. Yet if a retried request reuses the same ID with **different payload**, `DO NOTHING` silently masks a serious conflict. Compare payload fingerprints or stored original outcomes to reject conflicting replays.

If inserting an adjustment must also trigger an inventory UPDATE, both belong in **the same transaction** coordinated by operation ID; never make the adjustment insert idempotent while re-running stock math outside transactional control.

### 15.4. Distinguishing Retryable Errors from Data Errors

| Category | Examples | Handling |
|---|---|---|
| Retry candidate | Deadlock, serialization failure | Roll back and retry whole transaction if idempotent |
| Transient infra | Brief DB unavailability, pool timeout | Inspect DB health, retry with backoff/budget |
| Invalid input | Negative quantity, bad fields, parse failure | Quarantine record; do not retry verbatim |
| Constraint violation | Duplicate business key / FK failure | Handle semantically; do not retry blindly |
| Uncertain COMMIT | Network drop after sending COMMIT | Reconcile via operation ID before re-sending |
| Aborted by timeout | Query timeout or lock wait timeout | Find bottleneck and verify transaction status |

SQLSTATE/vendor codes and `SQLException.getNextException()` guide investigation, while retry decisions must factor in **business semantics and failure timing**.

## 16. Observability and Benchmarking: Proving Batching Truly Helps

Effective batching requires visibility across application, driver, and DB.

| Metric | What it evaluates |
|---|---|
| Rows processed / second | Actual throughput |
| Rows per JDBC batch, batches per transaction | Whether batch config actually takes effect |
| `executeBatch()` duration p50/p95/p99 | Command dispatch latency |
| Transaction commit/rollback duration | Transaction and log cost |
| SQL statement count / DB round trips | Whether executions/round trips truly dropped |
| Update counts / rejected rows | Success yield and data errors |
| Batch/transaction retry rate | Wasted rework and contention |
| Connection pool active/pending | Whether long transactions starve pools |
| DB CPU, I/O, WAL/redo, replication lag | Whether DB is overloaded |
| Row/table locks, deadlocks | Whether batches worsen contention |
| JVM heap/GC pressure | Whether batch buffers or persistence contexts bloat memory |
| Backlog / oldest chunk age | Whether jobs keep pace with incoming data |

### 16.1. Verify the Driver Actually Batches

Config flags are not proof. Verify by:

- Controlled ORM/driver logging and statistics.
- SQL count and execution duration metrics.
- DBMS statement/query logs where appropriate.
- Comparing `rows/sec` alongside round-trip counts across configs.
- Inspecting JDBC metadata and driver version behavior.
- Checking effects of ID strategies, `RETURNING`, and flush ordering.

Watch out: ORM logs may print **one SQL template for multiple bindings**, or conversely log many statements even when the driver rewrites them before sending. Know which layer your logs observe.

### 16.2. Fair Benchmarking Conditions

Meaningful benchmarks control:

1. **Same data:** row counts, payload sizes, unique/FK skew, index state.
2. **Same DB:** DBMS/version, driver, connection pool, transaction config.
3. **Same load:** worker count, p95/p99 of co-resident business queries.
4. **Same semantics:** batch size changes without silently relaxing invariants or atomicity.
5. **Same accounting:** errors, retries, and staging/checkpoint overhead included in total time.
6. **Enough runs:** warm up systems and avoid fluke single-run wins from cache or data differences.

If raising batch size from 100 to 500 cuts job runtime by 10% yet doubles checkout p99, it is likely a **harmful local optimization**.

## 17. Correctness and Failure-Injection Testing

For batch processing, "inserts N rows on the happy path" misses critical bugs. Prioritize testing:

### 17.1. JDBC-Layer Tests

- Reconcile `addBatch()`/`executeBatch()` counts against actually persisted rows.
- Verify trailing partial batches smaller than `BATCH_SIZE` execute properly.
- Verify old batches are never accidentally re-executed.
- Simulate `BatchUpdateException` and driver-specific `updateCounts` shapes.
- Test `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, and unexpected counts.
- Verify `getGeneratedKeys` if ID mapping is used.
- Ensure connections/statements close and transactions roll back on failure.

### 17.2. Transaction and Chunk Tests

| Case | Expected outcome |
|---|---|
| 437 rows in one transaction across multiple JDBC batches | All commit or all roll back together |
| Chunk 1 commits, chunk 2 fails | Chunk 1 persists; chunk 2 rolls back |
| Unique error mid-batch | No false success reported; transaction handled cleanly |
| Worker crashes post-commit, pre-checkpoint | Replay produces no duplicate records |
| Two workers claim concurrently | No out-of-contract double processing |
| Network drops at commit | Outcome reconciled before retrying |
| Failure inside `close()`/`rollback()` | Primary failure preserved with cleanup failure suppressed |
| Oversized payload exceeding limits | Batches split/throttled without OOM |
| Multiple workers hitting hot locks | Deadlocks bounded/retried cleanly |
| Hibernate entity using `IDENTITY` | Actual batching measured, never assumed |
| Staging import with duplicate conflicting versions | Conflicts caught instead of arbitrary picks |

Never mock only `PreparedStatement.executeBatch()`. Run integration tests against the real DBMS/driver to observe rollbacks, constraints, generated keys, locks, and bulk-loader syntax.

### 17.3. Two-Session Race Testing

Suppose two jobs update two products in opposite orders:

~~~text
T1: UPDATE product 1; hold transaction
T2: UPDATE product 2; hold transaction
T1: UPDATE product 2; wait
T2: UPDATE product 1; wait

Expected:
  DB detects deadlock or triggers timeout policy;
  aborted transaction rolls back completely;
  application does not mark chunk done;
  retry (if allowed) opens a fresh transaction.
~~~

This tests **error handling and lock ordering**, not just unloaded speed.

## 18. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| "Calling `saveAll` means it's batched" | ORM may emit row-by-row SQL | Check flushes, ID strategy, driver, and real SQL |
| Batch size = transaction size | Two independent scopes | Design and configure separately |
| One transaction for millions of rows | Long locks/logs, hard restarts | Commit per chunk when business allows |
| `autoCommit=true` yet expecting whole-batch rollback | Earlier commands may already commit | Manage transactions explicitly |
| Trusting `updateCounts` means durable save | Pre-commit counts prove nothing about commit | Track transaction completion |
| Retrying whole job on any exception | Replays committed chunks and side effects | Checkpoints, idempotency, reconciliation |
| Huge batches solely for fewer round trips | Hits limits/memory and lengthens locks | Bound rows/bytes/duration, benchmark |
| Java loops running row-by-row updates when set-based SQL fits | Extra round trips and overhead | Use set-based SQL when semantics match |
| Running `COPY` directly on core tables with dirty data | Constraint/mapping errors and poor isolation | Stage, validate, deduplicate, merge |
| Ignoring duplicate/stale versions | Old data overwrites new data | Unique business keys and conditional version checks |
| Flushing without clearing ORM in big jobs | Persistence context bloats | Controlled flush/clear cycles |
| Clearing ORM carelessly mid-workflow | Drops managed state and dirty tracking | Align transactions and entity lifecycles |
| Scaling workers without bounds | Overloads DB/pool despite fast batches | Cap concurrency and apply backpressure |
| Timing only the job runtime | Hides impact on other APIs | Monitor system-wide and DB p95/p99 |
| Batching SELECTs by loading full object graphs | Over-fetching and join blowups | DTO projections, set-based queries |
| Assuming batching behaves identically across DBMSs | Drivers, protocols, DDL/SQL differ | Verify actual stack capabilities |

## 19. Applied Exercises

### Exercise 1. Are Batching and Transactions the Same?

A service calls `executeBatch()` five times with 200 rows each under `autoCommit=false` and a single `commit()` at the end. If the fifth batch fails and the service rolls back, do the first four batches remain?

**Hint:** On a transactional DB supporting rollback, the first four batches share the same transaction and roll back with the fifth. "Sent to DB" is not "committed."

### Exercise 2. Is `SUCCESS_NO_INFO` an Error?

`executeBatch()` returns `[1, -2, 1]`. Should the second entry be treated as a failure?

**Hint:** No. `-2 = Statement.SUCCESS_NO_INFO` means the command succeeded without an exact affected count; `-3` is `EXECUTE_FAILED` in JDBC.

### Exercise 3. Calculating Network Overhead

Given 3,000 INSERTs at 3 ms RTT per trip ignoring other costs, how does the RTT portion change if a new design cuts trips down to 30?

**Hint:** Idealized model: `3,000 × 3 = 9,000 ms` vs. `30 × 3 = 90 ms`. This is **not** full measured latency; verify against DB and driver observations.

### Exercise 4. `saveAll` Is Still Slow

Hibernate has `hibernate.jdbc.batch_size=50`, yet SQL logs show individual INSERTs; the entity uses `GenerationType.IDENTITY`. What should be investigated?

**Hint:** Generated ID retrieval can block INSERT batching. Inspect ID strategy, provider/version, generated keys, driver, and actual SQL rather than merely increasing batch size.

### Exercise 5. `autoCommit=true` Enabled

A 500-row JDBC batch hits a constraint violation at row 301. Are the first 300 rows guaranteed to roll back?

**Hint:** No. Without explicit transaction management, earlier statements may already be committed depending on driver/DBMS. Manage transaction boundaries explicitly and handle `BatchUpdateException`.

### Exercise 6. Choosing Set-Based SQL

A service fetches all expired session IDs and runs per-ID UPDATEs from Java. How can it be improved?

**Hint:** If business rules permit updating all qualifying rows, run a single `UPDATE ... WHERE state = 'ACTIVE' AND expires_at < ...` supported by a fitting index. Chunk if scope or lock duration must be bounded.

### Exercise 7. Large Import with Dirty Rows

A 1-million-row CSV contains thousands of invalid SKUs and conflicting versions. Should it be `COPY`ed straight into the production products table?

**Hint:** Stage into a staging table, validate, deduplicate, quarantine errors, and merge set-based with version/idempotency guards. `COPY` speeds loading, not dirty-data handling.

### Exercise 8. Choosing Batch Size

At batch 100, a job hits 30,000 rows/s and checkout p99 stays healthy. At batch 2,000, the job hits 33,000 rows/s while checkout p99 spikes and replica lag climbs. Which setting is better?

**Hint:** Do not optimize job throughput in isolation. Weigh application SLAs, DB contention, I/O/log pressure, and tune concurrency and batch size accordingly.

### Exercise 9. Job Crash Post-Commit

A chunk commits cleanly, then the worker dies before saving its checkpoint in an external store. On restart, how do you prevent duplicate inserts?

**Hint:** Unique business keys/operation IDs, idempotent writes, or checking committed state. Coordinate checkpoints and writes properly; you cannot assume distributed transactions across unrelated stores.

### Exercise 10. Which Batching Fixes N+1?

An API loads 200 orders, then runs 200 `SELECT`s for customers. Should `hibernate.jdbc.batch_size` be increased?

**Hint:** No. That is a read/fetch issue needing JOIN/DTO projection, batch fetching, or a set query. JDBC **write batching** settings do not fix N+1 SELECTs.

### Exercise 11. Lock Waits and Deadlocks

Two workers update two records in opposite orders while sending large batches. Why can deadlocks happen and how should they be handled?

**Hint:** Two transactions form a lock wait cycle. Enforce canonical lock order, shorten transactions, cap concurrency; on DB deadlock abort, roll back and retry the **entire transaction** if business allows.

### Exercise 12. Speed vs. Correctness

A price import upserts by `source_version`, yet staging holds two rows for the same product and version with different prices. Is it safe to pick an arbitrary row to avoid errors?

**Hint:** No. Detect the conflict and apply business-defined source precedence/tie-breakers rather than letting SQL pick non-deterministically.

## 20. Key Takeaways

- **Batching operates at multiple levels.** JDBC batches, multi-row SQL, set-based queries, `COPY`, and batch jobs differ in protocol, transactions, and error handling.
- **Technology capabilities dictate real gains.** Drivers may or may not rewrite SQL; ORMs face constraints from `IDENTITY`, generated keys, and entity lifecycles.
- **Never confuse batches with commits.** One transaction can hold many batches; one job can span many transactions. Boundaries belong to business invariants.
- **Batch failures can be partial.** Preserve `BatchUpdateException`, read update counts accurately, roll back properly, reconcile ambiguous commits, and never retry blindly.
- **Prefer set-based SQL over Java loops** when operations and business constraints align. Use staging/`COPY` for dirty bulk imports.
- **Bigger batches are not always better.** Parameter limits, payloads, memory, locks, WAL, concurrency, and neighbor latency impose ceilings.
- **Batch jobs require restartability.** Chunks, idempotency, checkpoints, leases, and bounded retries recover from crashes without duplicating data.
- **Measure end-to-end from Java to DBMS.** Verify actual SQL/round-trip counts, throughput, p95/p99, pool saturation, lock waits, and correctness under load.

Batching and bulk processing are major performance levers in Java persistence, yet real payoff comes from **matching the right level of consolidation to the underlying technology while preserving full data contracts**. Well-engineered designs do more than run faster on sunny days—they hold transaction guarantees, prevent lost updates, recover cleanly from failures, and protect co-resident database workloads.
