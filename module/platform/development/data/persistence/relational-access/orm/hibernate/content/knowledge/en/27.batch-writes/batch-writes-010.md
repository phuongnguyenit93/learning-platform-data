# Batch Failures, Affected Row Counts, and Reconciliation

**Batch writing** reduces database round trips when a Java/Hibernate application must create, modify, or delete many records. However, when a statement fails, the driver reports indeterminate affected row counts, or the connection drops right at commit, the hardest problem is not re-invoking the write method. The real challenge is determining **which changes actually committed**, which items need retrying, and how to avoid creating duplicates.

This lesson belongs to the **Batch Writes** chapter and focuses on three capabilities:

1. **Understanding batch failures and JDBC update counts:** `BatchUpdateException`, `Statement.SUCCESS_NO_INFO`, `Statement.EXECUTE_FAILED`, optimistic locking, and the difference between flush and commit.
2. **Designing transaction boundaries and retries:** chunking, rollbacks, error isolation, idempotency, and handling uncertain commit outcomes.
3. **Reconciliation:** comparing input against target using business keys, payload hashes, ledgers, aggregates, and outbox states rather than merely counting SQL statements.

Overarching rule: **the affected row count reported by the driver is not synonymous with the number of business items successfully committed.**

## 1. Three mechanisms all commonly called "batch"

| Mechanism | Example | Nature | Output |
| --- | --- | --- | --- |
| Hibernate entity batching | Multiple `persist()` then `flush()` | Hibernate groups compatible SQL actions into JDBC batches | Does not return per-`persist()` counts |
| Direct JDBC batching | `addBatch()` then `executeBatch()` | Driver executes repeated runs of the same statement | `int[]` or `long[]` update counts |
| Bulk HQL/JPQL | `update Entity ... where ...` and `executeUpdate()` | A bulk command can affect many entities | An integer per ORM bulk semantics |

Hibernate example:

~~~java
for (ImportRecord item : items) {
    entityManager.persist(ImportedOrder.from(item));
}
entityManager.flush();
~~~

JDBC:

~~~java
for (ImportRecord item : items) {
    ps.setString(1, item.sourceKey());
    ps.setBigDecimal(2, item.amount());
    ps.addBatch();
}
int[] updateCounts = ps.executeBatch();
~~~

Bulk HQL:

~~~java
int affectedEntities = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :completed
    where o.status = :paid
    """)
    .setParameter("completed", OrderStatus.COMPLETED)
    .setParameter("paid", OrderStatus.PAID)
    .executeUpdate();
~~~

**Do not assume JDBC `counts[i]` corresponds to Hibernate `item[i]`.** Hibernate can reorder, group, or generate multiple SQL statements for a single entity. The number returned by bulk HQL is also not necessarily the sum of physical rows across all tables.

### 1.1. A batch is not a transaction

Batching is a way of grouping SQL dispatches; transactions govern atomicity and commit/rollback.

~~~text
Job of 10,000 records
├── Chunk 1: Transaction T1
│   ├── JDBC batch A
│   └── JDBC batch B
├── Chunk 2: Transaction T2
│   ├── JDBC batch C
│   └── JDBC batch D
└── ...
~~~

If T2 rolls back, all SQL in T2 may have executed yet fails to become durable. If T1 already committed, its data does not automatically roll back with T2.

### 1.2. A successful batch does not mean the whole job succeeded

A job may commit 18 chunks while chunk 19 fails. Define the contract explicitly:

- **All-or-nothing:** all data must commit as one atomic business unit.
- **Partial acceptance:** each chunk/item is confirmed independently; failures are reported clearly.
- **Eventual processing:** target is written, yet downstream tasks are still pending.

Never choose partial acceptance purely for throughput when business rules demand atomicity.

## 2. Points where failures can occur

~~~mermaid
flowchart TD
    A["Receive and validate input"] --> B["Normalize business key"]
    B --> C["Open transaction"]
    C --> D["Persist or update entities"]
    D --> E["Flush and JDBC executeBatch"]
    E --> F{"SQL succeeded?"}
    F -->|"No"| G["Rollback + classify error"]
    F -->|"Yes"| H["Commit"]
    H --> I{"Commit outcome clear?"}
    I -->|"Yes"| J["Confirm COMMITTED"]
    I -->|"Unclear"| K["UNKNOWN + reconciliation"]
    G --> L["New retry or permanent failure"]
    K --> L
    J --> M["Full-job reconciliation"]
~~~

Failures can happen at:

- Validation, before sending SQL.
- `flush()`: UNIQUE, FK, NOT NULL, CHECK constraints, optimistic locking.
- `executeBatch()`: driver throws `BatchUpdateException`.
- `commit()`: deferred constraints, serialization failures, or other transaction errors.
- Commit confirmation transport: server committed, yet client missed the response.
- Post-commit: process crashes before updating the ledger or emitting events.

Hence **an exception alone does not tell you which rows the database currently holds**.

## 3. JDBC update counts: normal numbers and sentinel values

JDBC `Statement.executeBatch()` returns `int[]`. `executeLargeBatch()` can return `long[]` when counts are large.

Example:

~~~java
try (PreparedStatement ps = connection.prepareStatement("""
    update inventory
       set available = available - ?
     where sku = ?
       and available >= ?
    """)) {

    for (Reservation r : requests) {
        ps.setInt(1, r.quantity());
        ps.setString(2, r.sku());
        ps.setInt(3, r.quantity());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
}
~~~

Values in the array:

| Value | JDBC Constant | Meaning |
| --- | --- | --- |
| `0` | — | Driver reports the statement affected zero rows |
| Positive number | — | Driver knows the exact affected row count |
| `-2` | `Statement.SUCCESS_NO_INFO` | Statement succeeded, yet exact row count is unknown |
| `-3` | `Statement.EXECUTE_FAILED` | Statement failed when driver continues reporting per-command statuses |

Example:

~~~text
addBatch calls:      A   B   C   D
getUpdateCounts():   1   1  -2   1
~~~

Never sum `-2` as a negative row count or treat it as an error. It means **success, no exact count**.

Another array:

~~~text
addBatch calls:      A   B   C   D
getUpdateCounts():   1   0  -3   1
~~~

`0` can be a valid UPDATE where the WHERE clause matched no rows. `-3` signals a failed statement per the driver. Still, statements reported as successful can still roll back with the transaction.

### 3.1. BatchUpdateException

When a batch fails, JDBC can throw:

~~~java
java.sql.BatchUpdateException
~~~

Diagnostic example:

~~~java
catch (BatchUpdateException ex) {
    int[] counts = ex.getUpdateCounts();
    String sqlState = ex.getSQLState();
    int vendorCode = ex.getErrorCode();
    SQLException chained = ex.getNextException();

    // Log safely; counts are NOT a commit receipt.
}
~~~

The driver may:

- **Fail-fast (stop):** the counts array holds only results prior to the failing point.
- **Continue:** the array may reflect several or all positions, marking failed statements with `EXECUTE_FAILED`.

Never assume all drivers return full-length arrays or share the same stop/continue behavior.

### 3.2. Counts are not a list of committed items

Even when counts are `[1,1,1]`:

- The transaction may subsequently roll back.
- The database may catch a deferred constraint at commit.
- The connection may drop while sending COMMIT, leaving the outcome unknown.
- One business item may touch multiple database rows.
- One SQL statement may affect multiple rows.

Thus:

~~~text
JDBC statement success ≠ transaction committed
Physical rows affected  ≠ successful business items
~~~

## 4. Plain JDBC example with clear commit boundaries

~~~java
import javax.sql.DataSource;
import java.sql.*;
import java.util.List;

public final class InventoryBatchWriter {

    private final DataSource dataSource;

    public InventoryBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int[] apply(List<Reservation> requests)
            throws SQLException {

        try (Connection c = dataSource.getConnection()) {
            boolean previousAutoCommit = c.getAutoCommit();
            SQLException failure = null;

            try {
                c.setAutoCommit(false);
                int[] counts;

                try (PreparedStatement ps =
                        c.prepareStatement("""
                            update inventory
                               set available = available - ?
                             where sku = ?
                               and available >= ?
                            """)) {

                    for (Reservation r : requests) {
                        ps.setInt(1, r.quantity());
                        ps.setString(2, r.sku());
                        ps.setInt(3, r.quantity());
                        ps.addBatch();
                    }

                    counts = ps.executeBatch();
                }

                // Example contract: reservation must update exactly one row.
                for (int count : counts) {
                    if (count == 0 ||
                        count == Statement.EXECUTE_FAILED) {
                        throw new SQLException(
                            "Reservation failed");
                    }
                }

                // SUCCESS_NO_INFO does not prove count=1.
                // If business contract demands exact count,
                // add verification or switch strategies.

                c.commit();
                return counts;

            } catch (SQLException ex) {
                failure = ex;
                if (ex instanceof BatchUpdateException batchEx) {
                    int[] partial = batchEx.getUpdateCounts();
                    // Diagnostic log only; do not infer committed items.
                }
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;

            } finally {
                try {
                    c.setAutoCommit(previousAutoCommit);
                } catch (SQLException restorationFailure) {
                    if (failure != null) {
                        failure.addSuppressed(restorationFailure);
                    } else {
                        throw restorationFailure;
                    }
                }
            }
        }
    }
}
~~~

~~~java
public record Reservation(String sku, int quantity) {}
~~~

This example is for a **plain JDBC transaction**. With Spring `@Transactional` or JTA, the transaction manager owns the connection and commit; never call `setAutoCommit()` or `commit()` on a framework-managed connection.

Key points:

- `executeBatch()` is not `commit()`.
- `count=0` is treated as a business failure in inventory reservation, yet in another use case it could be a valid no-op.
- `SUCCESS_NO_INFO` means success without exact count; the application must not assume it equals 1.
- Rollback must execute after an SQL failure.
- A commit timeout can still yield an UNKNOWN outcome requiring reconciliation.

## 5. Hibernate batching and configuration

Spring Boot example:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
~~~

`hibernate.jdbc.batch_size` controls the grouping of eligible JDBC statements. It is **not** transaction/chunk size.

`hibernate.order_inserts` and `hibernate.order_updates` can group/order actions by statement shape, increasing batching opportunities. In return, actual SQL execution order can differ from input order, and ordering calculations carry overhead.

Example:

~~~java
for (ImportRecord item : records) {
    em.persist(ImportedOrder.from(item));
}
em.flush();
~~~

Hibernate may:

- Generate multiple SQLs for an entity with secondary tables/inheritance.
- Run INSERTs into join tables for associations.
- Group compatible INSERTs/UPDATEs.
- Flush earlier than expected depending on flush mode/queries.
- Restrict insert batching when the ID strategy is `IDENTITY` because generated keys are needed early in many mappings/versions.

**Never use `counts[i]` to confirm the i-th source record** when Hibernate groups/reorders automatically.

### 5.1. Flush differs from commit

~~~java
em.flush();
~~~

can trigger SQL and expose constraint errors, yet changes can still roll back.

~~~java
em.flush();
em.clear();
~~~

is often used to prevent the persistence context from holding too many managed entities during imports, though `clear()` detaches **all** managed entities. Within the same transaction, flushed SQL is still uncommitted.

### 5.2. Chunk size differs from JDBC batch size

~~~text
hibernate.jdbc.batch_size = 50
job chunk size           = 500
~~~

One chunk of 500 items can create multiple JDBC batches. If all 500 live in transaction T, an SQL failure at the end can still cause T to roll back everything.

## 6. Error categories and initial handling policies

| Failure | Example | Typically suitable handling |
| --- | --- | --- |
| Invalid input | Missing value, bad format | Validate and reject/quarantine |
| UNIQUE violation | Duplicate business key | Compare existing payload before assuming idempotency |
| FOREIGN KEY violation | Missing parent | Resolve dependencies first |
| CHECK/NOT NULL violation | Violates schema | Usually permanent unless input changes |
| Optimistic conflict | Stale entity version | Roll back, reload, resolve conflict |
| Deadlock | Transaction chosen as victim | Retry in new transaction with backoff |
| Serialization failure | Cannot commit under isolation | Retry entire transaction |
| Lock timeout | Failed to acquire lock | Classify by DB and transaction state |
| Network loss | Connection dropped mid-run or at commit | Verify certain rollback vs UNKNOWN |
| Resource exhaustion | Pool/memory/DB overload | Throttle load and investigate |
| Deferred constraint | Commit fails despite flush succeeding | Roll back and address root cause |
| Process crash after commit | Target exists, ledger unrecorded | Reconcile by business key |

### 6.1. SQLState, vendor code, and exception chain

~~~java
SQLException ex = ...;

String sqlState = ex.getSQLState();
int errorCode = ex.getErrorCode();
SQLException next = ex.getNextException();
Throwable cause = ex.getCause();
~~~

SQLState class `23` typically relates to integrity constraints, `40` to rollback/serialization, and `08` to connection exceptions. Drivers/vendors vary, however. A retry classifier must be tested against your exact DB/driver.

Hibernate/Spring wrappers can include:

- `org.hibernate.exception.ConstraintViolationException`.
- `org.hibernate.StaleStateException`.
- `jakarta.persistence.OptimisticLockException`.
- Spring `DataIntegrityViolationException`.
- Spring `OptimisticLockingFailureException` or subtypes.
- `BatchUpdateException` / `SQLException` in the nested cause chain.

Distinguish `jakarta.validation.ConstraintViolationException` (Bean Validation) from `org.hibernate.exception.ConstraintViolationException` (database constraint).

## 7. Errors can surface later than `persist()`

~~~java
@Transactional
public void writeChunk(List<ImportRecord> inputs) {
    for (ImportRecord input : inputs) {
        em.persist(ImportedOrder.from(input));
        // SQL INSERT may not have run yet.
    }

    em.flush();
    // Errors may appear here.
}
~~~

Some errors can also surface when the transaction manager commits **after the method body finishes**. Therefore, calling `persist()` is not enough to report an item as committed.

### 7.1. After SQL/flush failure, roll back

Avoid:

~~~java
try {
    em.flush();
} catch (PersistenceException ex) {
    // Unsafe: fixing entity and flushing again
    // on the same broken Session/transaction.
}
~~~

An SQL failure can mark the transaction rollback-only or put the DB into an aborted state, especially on PostgreSQL. The safe standard rule: **roll back and do not reuse the failed Session/EntityManager; retry in a new transaction**.

### 7.2. Do not swallow errors inside `@Transactional`

~~~java
try {
    em.flush();
} catch (RuntimeException ex) {
    log.warn("Chunk failed", ex);
    throw ex;
}
~~~

Let the transaction interceptor roll back. Updating retry/dead-letter status should be coordinated **outside the failed transaction**.

## 8. Optimistic locking and expected row counts

With entity:

~~~java
@Entity
@Table(name = "accounts")
public class Account {

    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal balance;

    protected Account() {}

    public void setBalance(BigDecimal value) {
        this.balance = value;
    }
}
~~~

Hibernate can generate SQL equivalent to:

~~~sql
UPDATE accounts
SET balance = ?, version = ?
WHERE id = ? AND version = ?;
~~~

When the DB version differs from the loaded entity's version, the UPDATE may affect **0 rows**, which Hibernate treats as a stale/optimistic-lock conflict.

### 8.1. Count=0 does not mean the same thing everywhere

| Statement | Count=0 can mean |
| --- | --- |
| Versioned entity UPDATE | Concurrency conflict or entity deleted |
| Status-based bulk UPDATE | No matching rows, possibly valid |
| Inventory reservation | Insufficient stock or unknown SKU |
| Idempotent DELETE | Row already gone, possibly acceptable |

**The business contract** dictates how to handle 0, not JDBC itself.

### 8.2. SUCCESS_NO_INFO and optimistic locking

If the driver returns `SUCCESS_NO_INFO` for a batched UPDATE, the provider lacks exact affected row counts to verify the expected one-row match in the usual way. Behavior depends on Hibernate version, driver, and batching semantics. For systems requiring strict optimistic locking, test on the real driver; never assume counts are always 1.

## 9. Bulk HQL `executeUpdate()` does not always count physical rows

~~~java
int affected = em.createQuery("""
    delete from BaseDocument d
    where d.archived = true
    """)
    .executeUpdate();
~~~

In Hibernate, the bulk HQL return count generally represents **affected entities**. If `BaseDocument` uses JOINED inheritance or multi-table mappings, deleting one entity may touch multiple physical tables. Hence affected entity count does not necessarily equal total physical rows deleted.

Bulk HQL/JPQL also differs from mutating managed entities in a loop:

- No per-instance dirty checking.
- Does not run entity callbacks/cascades like entity operations by default.
- May not increment/check `@Version` like normal entity UPDATEs.
- Can leave managed instances in the persistence context stale.
- Still belongs to the transaction and can roll back after `executeUpdate()` returns a positive number.

Reconciliation must verify **target data state**, not just return values.

## 10. Transaction boundaries: whole job or per chunk?

### 10.1. One transaction for the entire job

~~~text
Job: 100,000 records
└─ Transaction T
   ├─ JDBC batches ...
   └─ COMMIT
~~~

Pros: all-or-nothing. Cons: long transaction, prolonged locks/undo/transaction logs, expensive rollback, a late failure cancels everything.

### 10.2. One transaction per chunk

~~~text
Job: 100,000 records
├─ Chunk 1 / T1 → COMMITTED
├─ Chunk 2 / T2 → COMMITTED
├─ Chunk 3 / T3 → ROLLED_BACK
└─ Chunk 4      → not yet processed
~~~

Pros: lower rollback cost, easier checkpointing/retrying. Cons: job has **partial committed state**, requiring a ledger and reconciliation to verify/finalize.

The choice depends on the business contract; never switch all-or-nothing to partial acceptance purely for performance.

## 11. Spring: dedicated writer per chunk

~~~java
@Service
public class ImportChunkWriter {

    @PersistenceContext
    private EntityManager em;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeChunk(List<ImportRecord> chunk) {
        for (ImportRecord record : chunk) {
            em.persist(ImportedOrder.from(record));
        }

        em.flush();
        em.clear();
    }
}
~~~

Coordinator:

~~~java
@Service
public class ImportCoordinator {

    private final ImportChunkWriter writer;

    public ImportCoordinator(ImportChunkWriter writer) {
        this.writer = writer;
    }

    public void run(List<ImportRecord> items) {
        int chunkSize = 500;

        for (int i = 0; i < items.size(); i += chunkSize) {
            List<ImportRecord> chunk = items.subList(
                i, Math.min(i + chunkSize, items.size()));

            try {
                writer.writeChunk(chunk);
                // With local transaction via Spring proxy,
                // commit has already been handled when method returns.
                markCommitObserved(i, chunk.size());
            } catch (RuntimeException ex) {
                handleChunkError(i, chunk, ex);
            }
        }
    }

    private void markCommitObserved(int start, int size) {
        // Ledger has its own transaction or shares target's.
    }

    private void handleChunkError(
            int start, List<ImportRecord> chunk,
            RuntimeException ex) {
        // Classification, retry, and reconciliation.
    }
}
~~~

`ImportRecord`, `ImportedOrder`, and the helpers are hypothetical models. Add real mappings and ledger implementations for a real application.

### 11.1. Self-invocation and `@Transactional`

With Spring proxy-based transactions, `this.writeChunk()` called inside the same bean bypasses the proxy, preventing `REQUIRES_NEW` from taking effect. Extract the writer into a separate bean as shown or use `TransactionTemplate`.

### 11.2. REQUIRES_NEW has a cost

If the caller holds an outer transaction, a `REQUIRES_NEW` transaction can require a second connection. Avoid wrapping the coordinator in a long transaction and size the connection pool for concurrent workers.

### 11.3. There is a gap between commit and ledger

The writer can commit successfully and the process crash before `markCommitObserved()`. Then the ledger reports incomplete even though the target has the data. Use reconciliation or write target + ledger in the same transaction when they share a DB and design permits.

## 12. Error isolation: splitting a failing chunk

A chunk of 8 items has one item violating a constraint:

~~~text
[A B C D E F G H] → FAIL
   /             \
[A B C D]     [E F G H]
 SUCCESS        FAIL
               /    \
             [E F] [G H]
             FAIL  SUCCESS
             /  \
           [E]  [F]
           FAIL SUCCESS
~~~

Workflow:

1. Roll back the failed transaction.
2. Classify the error.
3. If it is an isolatable data error and business policy allows partial acceptance, split the chunk.
4. Try each half in a **new transaction**.
5. Route individual bad items to quarantine/dead-letter.
6. Confirm successful items only after commit.

Do not use binary splitting for deadlock/serialization/network errors. Transient errors usually retry the transaction per policy; unknown commits require reconciliation first.

### 12.1. Duplicates within the same input

Two items sharing a business key can compete, making split outcomes order-dependent. Deduplicate the source first or define a clear first-wins/last-wins/reject/version-based policy.

### 12.2. Do not silently alter atomicity

If the job requires all-or-nothing, never silently commit successful halves. That changes the business contract.

## 13. Bounded retries and fresh transactions

Pseudocode:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        writer.writeChunk(chunk); // new transaction
        return;
    } catch (RuntimeException ex) {
        if (!classifier.isRetryable(ex)) {
            throw ex;
        }
        if (attempt == maxAttempts) {
            throw ex;
        }
        backoff.pause(attempt); // outside transaction
    }
}
~~~

`classifier` and `backoff` are application abstractions. Add max attempts, exponential backoff/jitter, monitoring, and dead-lettering as needed.

More important than retry code is **idempotency**. If the previous transaction committed yet the client timed out, retrying an INSERT without a unique business key duplicates data.

## 14. Idempotency via business keys

An item should carry source identity:

~~~text
tenantId        = 42
sourceSystem    = ERP
externalOrderId = P-2026-00991
sourceVersion   = 3
payloadHash     = ...
~~~

Schema:

~~~sql
CREATE TABLE imported_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    source_system VARCHAR(80) NOT NULL,
    external_order_id VARCHAR(150) NOT NULL,
    source_version BIGINT NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    amount DECIMAL(19,2) NOT NULL,
    CONSTRAINT uk_business_order
      UNIQUE (tenant_id, source_system, external_order_id)
);
~~~

On retry:

1. Verify target by business key.
2. If a row exists with matching version/hash/business outcome → potentially `ALREADY_APPLIED`.
3. If the row has a different payload/version → follow conflict/update policy.
4. If absent → attempt safe INSERT/UPSERT in a new transaction.
5. Confirm commit or reconciliation before reporting success.

### 14.1. Check-then-insert still races

~~~text
Worker A: SELECT key → absent
Worker B: SELECT key → absent
Worker A: INSERT → COMMIT
Worker B: INSERT → unique violation
~~~

A preceding SELECT alone is insufficient. **A DB unique constraint** is the barrier against duplicates under concurrency. On conflict, roll back the failed transaction and inspect target in a new transaction.

### 14.2. UPSERT is not synonymous with "new insert"

PostgreSQL `INSERT ... ON CONFLICT` and other DBs have `MERGE` or vendor syntax. An upsert command can either INSERT new or UPDATE existing rows. Affected counts vary by DB/driver, so if new/updated/skipped metrics are needed, document exact semantics and test.

### 14.3. A unique conflict can be a real error

If two records share `externalOrderId` yet have different amounts or `sourceVersion`, never blindly mark duplicate as success. They may be conflicting commands requiring review or versioned update rules.

## 15. Ledgers and staging to support reconciliation

A reliable import pipeline usually has:

1. **Staging**: inputs keyed by jobId, tenantId, sourceKey, payloadHash.
2. **Target**: final business data.
3. **Job ledger**: current status, attempts, error code, target ID.
4. **Outbox**: events to publish post-commit.

Ledger example:

~~~sql
CREATE TABLE import_jobs (
    job_id VARCHAR(100) PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE import_items (
    job_id VARCHAR(100) NOT NULL,
    source_key VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    target_id BIGINT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    error_code VARCHAR(80),
    PRIMARY KEY (job_id, source_key),
    FOREIGN KEY (job_id) REFERENCES import_jobs(job_id)
);
~~~

States:

| State | Meaning |
| --- | --- |
| `PENDING` | Received, not yet finished |
| `IN_PROGRESS` | Worker processing; commit not yet proved |
| `COMMITTED` | Durable business outcome confirmed |
| `ALREADY_APPLIED` | Same operation was already applied earlier |
| `RETRY_PENDING` | Transient failure, awaiting retry |
| `PERMANENT_FAILURE` | Failing item needing repair/manual resolution |
| `UNKNOWN` | Uncertain whether transaction committed |

**Never lump UNKNOWN into FAILED.** An UNKNOWN item may have already committed in the database.

### 15.1. If sharing a DB, write ledger and target in the same transaction

~~~text
BEGIN
  INSERT/UPDATE target
  UPDATE import_items SET status='COMMITTED', target_id=...
COMMIT
~~~

On rollback, both changes roll back. If target and ledger live across separate DBs/queues/services, there is no default atomicity; an explicit reconciliation/outbox/saga or distributed transaction is required.

### 15.2. Crashes in the gap still happen

If target commit and coordinator ledger update are two separate transactions, a worker can crash between them. The reconciler must query target by business key/hash to update the ledger, rather than re-INSERTing.

## 16. "Successful item count" differs from physical row count

One source item can create:

- One main table row.
- Several child table rows.
- One audit record.
- One outbox event.

Therefore, metrics must use distinct units:

| Metric | Unit |
| --- | --- |
| `inputCount` | Source items |
| `attemptCount` | Item attempts |
| `knownJdbcAffectedRows` | Physical rows with exact counts reported by driver |
| `successNoInfoCount` | Succeeded statements with unknown counts |
| `committedItemCount` | Confirmed business items |
| `alreadyAppliedCount` | Idempotent items already present |
| `retryPendingCount` | Items awaiting retry |
| `permanentFailureCount` | Items unable to auto-resolve |
| `unknownCount` | Items with uncertain outcome |
| `mismatchCount` | Items failing reconciliation |

A ledger accounting formula:

~~~text
accepted source items =
    COMMITTED + ALREADY_APPLIED + RETRY_PENDING
  + PERMANENT_FAILURE + UNKNOWN + PENDING + IN_PROGRESS
~~~

This assumes each accepted item holds strictly **one current state**. If the ledger stores multiple attempts, never sum all attempts as independent items.

## 17. SQL for key and content reconciliation

Staging:

~~~sql
CREATE TABLE import_staging (
    job_id VARCHAR(100) NOT NULL,
    tenant_id BIGINT NOT NULL,
    source_key VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    amount DECIMAL(19,2) NOT NULL,
    PRIMARY KEY (job_id, source_key)
);
~~~

Illustrative target:

~~~sql
CREATE TABLE imported_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    source_key VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    amount DECIMAL(19,2) NOT NULL,
    UNIQUE (tenant_id, source_key)
);
~~~

### 17.1. Finding source keys missing from target

~~~sql
SELECT s.job_id, s.tenant_id, s.source_key
FROM import_staging s
LEFT JOIN imported_orders t
  ON t.tenant_id = s.tenant_id
 AND t.source_key = s.source_key
WHERE s.job_id = :jobId
  AND t.id IS NULL;
~~~

Missing results must be cross-checked against the ledger: they may be pending, permanent failures, or awaiting retry—do not assume all missing keys are data loss.

### 17.2. Finding mismatches by hash

~~~sql
SELECT
    s.source_key,
    s.payload_hash AS expected_hash,
    t.payload_hash AS actual_hash
FROM import_staging s
JOIN imported_orders t
  ON t.tenant_id = s.tenant_id
 AND t.source_key = s.source_key
WHERE s.job_id = :jobId
  AND s.payload_hash <> t.payload_hash;
~~~

The example assumes non-null hashes. When NULL is possible, use dialect-appropriate null-safe comparisons.

### 17.3. Comparing aggregates scoped to the job's exact keys

~~~sql
SELECT COUNT(*) AS source_count,
       SUM(amount) AS source_amount
FROM import_staging
WHERE job_id = :jobId;
~~~

For target, join back by the source job's business keys:

~~~sql
SELECT COUNT(*) AS target_count,
       SUM(t.amount) AS target_amount
FROM import_staging s
JOIN imported_orders t
  ON t.tenant_id = s.tenant_id
 AND t.source_key = s.source_key
WHERE s.job_id = :jobId;
~~~

Never count all orders for the tenant to compare against the job; orders from other jobs will skew the figures.

### 17.4. Matching counts can still be wrong

10,000 source items matching 10,000 target rows does not prove every key and amount matches. Five keys could be missing while five duplicates/wrong mappings exist. **Key reconciliation**, **hash/version reconciliation**, and appropriate business aggregates are essential.

## 18. UNKNOWN commit outcome

Scenario:

~~~text
Client sends batch
DB executes statements
Client sends COMMIT
Connection drops before receiving COMMIT result
~~~

The client cannot know for sure whether:

- DB committed yet response was lost.
- DB rolled back or never committed.

`getUpdateCounts()` does not resolve this because counts belong to the execution phase, not COMMIT confirmation.

Workflow:

1. Mark UNKNOWN; do not declare FAILED definitively.
2. Open a new transaction/connection.
3. Read target by stable business keys.
4. Compare payload hash/version/outcome.
5. Target matches → COMMITTED or ALREADY_APPLIED.
6. Target absent → verify read-source consistency, then retry idempotently.
7. Target differs → CONFLICT/manual review.
8. Unable to verify → keep UNKNOWN and alert.

**Read replica lag** can make a freshly committed primary record invisible. For commit-unknown checks, read from primary or a strongly consistent source before concluding a row is missing.

## 19. Outbox protects event flows after DB commit

If the application INSERTs an order then sends a message:

~~~text
DB COMMIT succeeds
     ↓ process crash
Message never published
~~~

If sending the message before commit:

~~~text
Message publish succeeds
     ↓
DB transaction rolls back
~~~

Consumers receive an event for a non-existent order.

**Transactional outbox** writes the event in the same transaction as the target:

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_key VARCHAR(150) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

~~~text
BEGIN
  INSERT/UPDATE imported_orders
  INSERT outbox_events
COMMIT
~~~

A separate publisher dispatches outbox events and then records `published_at`. The publisher can send and crash before updating, causing **redelivery**. Consumers must be idempotent by event ID.

An outbox narrows the "DB commit vs durable event" window, yet does not automatically create end-to-end exactly-once delivery.

## 20. Logging, metrics, and reconciliation backlog

Structured log:

~~~json
{
  "jobId": "import-2026-11-15-001",
  "chunkId": "00042",
  "attempt": 2,
  "inputCount": 500,
  "transactionOutcome": "ROLLED_BACK",
  "errorCategory": "UNIQUE_CONSTRAINT",
  "sqlStateClass": "23",
  "durationMs": 480,
  "retryable": false
}
~~~

Track:

- Confirmed committed items/second (instead of only attempted items).
- Failed chunks, retries, permanent failures.
- Overdue UNKNOWNs, key/hash mismatches.
- Transaction latency, rollback rate, deadlocks/lock waits.
- Connection pool pressure, memory, DB transaction log.
- Outbox lag and downstream duplicates.

Hibernate 6 can enable:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
hibernate.generate_statistics=true
~~~

Bind logs can expose sensitive data; avoid blanket TRACE logging in production.

`SessionFactory.getStatistics()` helps inspect prepared statements and entity actions, yet is typically SessionFactory-wide and **is not** a ledger of committed business items.

## 21. Choosing batch size and chunk size via benchmarks

Large batches reduce round trips, yet can raise memory, lock contention, transaction duration, rollback/retry costs, and connection pool pressure.

Illustrative benchmark matrix:

~~~text
JDBC batch size: 20, 50, 100
Chunk size:     200, 500, 1000
Worker count:   1, 2, 4
~~~

Measure:

- Confirmed committed items/second.
- P95/P99 chunk latency.
- Deadlocks/timeouts.
- Retry attempts/item.
- Memory and connection usage.
- Reconciliation backlog.
- Business mismatch rate.

Never assume a larger batch size is always faster. Under unique-index contention or overlapping rows, adding workers can reduce throughput.

## 22. Essential integration tests

Test on a production-like DB/driver, e.g., Testcontainers matching your stack.

1. **Unique duplicate:** chunk rolls back cleanly, retry avoids duplicates, distinguishes identical payload from conflict.
2. **FK/CHECK constraint:** failure surfaces at flush or commit; roll back and never reuse failed Session.
3. **Optimistic conflict:** two transactions modify the same entity version, later one gets a stale exception.
4. **Deadlock/serialization:** retry entire transaction with backoff and max attempts.
5. **Deferred constraint:** flush succeeds yet commit fails; ledger does not report COMMITTED.
6. **Crash post-commit before ledger:** reconciler verifies target and fixes ledger without re-INSERTing.
7. **`SUCCESS_NO_INFO`:** code never sums -2 and never uses it to claim count=1.
8. **Partial BatchUpdateException:** code handles truncated/EXECUTE_FAILED arrays and rolls back.
9. **Tenant scope:** two tenants sharing `sourceKey` never cross-reconcile.
10. **Replica lag:** never declare missing immediately from an unsynchronized replica.
11. **Outbox retry:** redelivered events still leave consumers idempotent.
12. **Load test:** benchmark chunk size, batching, and worker concurrency on representative data.

## 23. How to finalize job status?

| Job contract | When is it complete? |
| --- | --- |
| All-or-nothing | Whole contract transaction committed |
| Partial acceptance | Every item has a definitive outcome: committed/already-applied or accepted error |
| Eventual processing | Separate DB import complete from downstream delivery complete |
| Checkpointed batch job | All batches durably processed, checkpoints consistent, idempotent retries |

Never record an unqualified `COMPLETED` while UNKNOWN/retry-pending items remain if the contract demands complete processing.

Recovery runbook:

1. Isolate the failing job to stop multiple workers retrying concurrently.
2. Record job/chunk/attempt/SQLState.
3. Identify transaction boundaries and committed chunks.
4. Route UNKNOWN items into reconciliation.
5. Read target by business keys on a consistent source.
6. Compare payload hashes/versions, counts, and aggregates.
7. Classify committed, already applied, retry, permanent, unknown.
8. Retry in new transactions with idempotency and backoff.
9. Verify outbox/downstream state.
10. Produce final summary and audit all repairs.

## 24. Common misconceptions

| Misconception | Reality |
| --- | --- |
| BatchUpdateException has full counts for every command | Driver may stop early or continue |
| `SUCCESS_NO_INFO` is an error | Succeeded without exact row count |
| Count=1 means committed | Statement execution differs from transaction commit |
| Flush=commit | Flushes can still roll back later |
| Count=0 is always an error | Depends on business contract |
| One entity equals one SQL row | Mappings can span multiple tables |
| HQL executeUpdate counts every physical row | Uses entity-count semantics |
| jdbc.batch_size equals chunk size | Two configurations at different layers |
| Hibernate's k-th statement is the k-th input | Hibernate can reorder/group |
| Catch SQL exception and continue Session | Post-flush errors normally require rollback and discarding context |
| Retrying duplicates is safe | Requires business keys and payload/version verification |
| Timeout means rollback | Commit outcome may be UNKNOWN |
| Source count equals target count is enough | Key/hash/aggregate reconciliation is required |
| Unique constraint guarantees end-to-end exactly-once | External side effects still need idempotency/outboxes |
| Outbox guarantees single event delivery | Publisher can redeliver; consumers must dedupe |
| Writing ledger after commit has no gap | Process can crash between the two steps |
| Statistics prove committed item count | Statistics are not a business ledger |

## 25. Practice exercises

### Exercise 1 — JDBC counts

A batch returns `[1, 1, -2, 0, 1]`. Explain `-2`, `0`, and why you cannot sum the array directly to get committed business records.

### Exercise 2 — BatchUpdateException

A 10-statement batch throws an exception containing 3 update counts. Can you conclude the fourth statement failed on every driver? Contrast stop-on-error vs continue drivers.

### Exercise 3 — Flush and commit

Hibernate persists 100 entities, flush succeeds, yet commit fails due to a deferred constraint. Can you record 100 COMMITTED?

### Exercise 4 — Optimistic locking

A versioned UPDATE returns 0 rows. Why is this usually a concurrency conflict? When is a count of 0 a valid outcome?

### Exercise 5 — IDENTITY

Why can IDENTITY reduce Hibernate INSERT batching capability? What must be evaluated before switching to a sequence?

### Exercise 6 — Chunk transactions

Chunks 1–17 committed; chunk 18 rolled back. How should the job resume without rewriting committed data?

### Exercise 7 — Error isolation

An 8-item chunk hits one unique violation. Describe binary splitting with fresh transactions and cases where splitting arbitrarily is wrong.

### Exercise 8 — Duplicate conflict

Two records share `externalOrderId` yet differ in payload hash. Can it be treated as ALREADY_APPLIED?

### Exercise 9 — Commit unknown

The client loses connection after sending COMMIT. Design reconciliation before retrying, including a read source with sufficient consistency.

### Exercise 10 — Count reconciliation

10,000 source records, 10,000 target records. List three checks beyond total count.

### Exercise 11 — SQL missing keys

Write a staging-to-target LEFT JOIN by tenantId and sourceKey to find keys missing from target.

### Exercise 12 — Bulk HQL

An HQL DELETE on a JOINED inheritance entity reports affected=10, yet SQL modifies two tables. Why can physical row counts differ?

### Exercise 13 — Self-invocation

`this.writeChunk()` calls a method annotated `@Transactional(REQUIRES_NEW)`. With Spring proxies, what can go wrong? How do you fix it?

### Exercise 14 — Outbox

Why is there a gap between DB commit and message sending? How does an outbox help, and why do consumers still need idempotency?

### Exercise 15 — Retry policy

Classify unique violation, deadlock, validation error, optimistic lock, and connection loss at commit into permanent/transient/unknown by context.

### Exercise 16 — Metrics

Measure attempted throughput or confirmed committed items/second to judge job success? Why?

### Exercise 17 — Read replica

The reconciler does not see a row on a replica right after a commit timeout. Can you conclude the row is missing?

### Exercise 18 — Finalizing a job

The ledger still shows 4 UNKNOWN, 20 RETRY_PENDING, and one PERMANENT_FAILURE. Should you report complete success?

### Suggested answers

- **Exercise 1:** `-2` = SUCCESS_NO_INFO; `0` depends on the SQL; no proof of commit.
- **Exercise 2:** Drivers may return partial counts or continue with EXECUTE_FAILED; never guess definitively from array length.
- **Exercise 3:** No; flushes can roll back.
- **Exercise 4:** Entity version mismatches usually indicate stale conflicts; a bulk no-op can validly return 0.
- **Exercise 5:** IDENTITY usually requires early INSERTs to retrieve keys; evaluate provider/driver/DB, ID semantics, and benchmarks.
- **Exercise 6:** Preserve committed chunks and retry only what is needed idempotently.
- **Exercise 7:** Each split needs a fresh transaction; transient/unknown failures need different policies.
- **Exercise 8:** No; differing payloads can signal a conflict.
- **Exercise 9:** UNKNOWN; query target by business key/hash on a consistent source, then retry idempotently if missing.
- **Exercise 10:** Key reconciliation, hash/version comparison, aggregates/outbox.
- **Exercise 11:** LEFT JOIN on tenant/sourceKey, filter `target.id IS NULL`.
- **Exercise 12:** One entity can span multiple tables, so physical row count differs from entity count.
- **Exercise 13:** Self-invocation bypasses the proxy; use a separate bean or `TransactionTemplate`.
- **Exercise 14:** Outbox writes in the same transaction; publisher can redeliver, so consumers must dedupe.
- **Exercise 15:** Deadlocks are typically transient; validation/unique conflicts typically permanent; commit loss can be UNKNOWN.
- **Exercise 16:** Use confirmed committed business outcomes.
- **Exercise 17:** No; replicas can lag, so read primary/strongly consistent source.
- **Exercise 18:** No; resolve UNKNOWN/retries and enforce permanent failure policies.

---

## Summary

**Batching increases throughput; it does not automatically guarantee correctness or exactly-once.** When batches fail, separate:

1. **JDBC update counts** reflect driver-known row counts or sentinels `SUCCESS_NO_INFO` and `EXECUTE_FAILED`; they do not prove commit.
2. **Hibernate flushing** can group/reorder statements and surface constraint/optimistic conflicts late; never use count arrays as a business ledger.
3. **Bulk HQL** returns affected entity counts per ORM semantics, not necessarily total physical rows across multiple tables.
4. **Transaction boundaries** govern rollback/partial acceptance; after an SQL failure, roll back and retry in a fresh transaction.
5. **Idempotency + reconciliation** rely on unique business keys, staging/ledgers, and key/hash/aggregate checks to distinguish COMMITTED, FAILED, and UNKNOWN.
6. **Outboxes, bounded retries, and observability** protect workflows spanning beyond a single DB transaction.

**Report success only when business outcomes are durably confirmed. When commit status is unknown, hold as UNKNOWN and reconcile before retrying instead of blindly rerunning.**
