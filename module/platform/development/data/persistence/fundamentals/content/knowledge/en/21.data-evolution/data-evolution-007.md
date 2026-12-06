# The Expand-then-Contract Strategy (Expand–Contract)

## Learning Objectives

After completing this lesson, learners can:

1. Explain why a direct schema change can break running Java applications even though the SQL migration executed successfully.
2. Present the phases **expand → migrate/backfill → read/write cutover → contract** and the safety conditions to advance to each phase.
3. Design compatibility between **old and new application versions** during rolling deployments, canary, blue–green deployments, or rollbacks.
4. Handle updates happening concurrently with backfill without losing data or picking stale records.
5. Write PostgreSQL and JDBC examples for controlled column evolution, atomic dual-writes, and batched backfills.
6. Analyze DDL locks, transactions, indexes, replication lag, timeouts, security, observability, and recovery plans.
7. Build a deployment checklist and criteria proving no consumers still depend on the old structure before deleting it.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers principles of persistent data storage in Java applications: data models, schemas, queries, indexes, transactions, isolation, concurrency, connection failures, backups, security, and performance. When evolving schemas, the requirement is not merely "DDL runs", but **every active application version can read/write accurate data throughout the transition**.

## 1. Why Can One Column-Change Command Crash the System?

Suppose an ordering service has a PostgreSQL table:

~~~sql
CREATE TABLE orders (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id      BIGINT NOT NULL,
    delivery_note  TEXT,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Application version **V1** uses `delivery_note` to read and write delivery notes.

A direct migration:

~~~sql
ALTER TABLE orders
RENAME COLUMN delivery_note TO shipping_note;
~~~

may complete very quickly, yet immediately afterward **V1 is still running** and keeps sending:

~~~sql
SELECT id, delivery_note
FROM orders
WHERE tenant_id = ? AND id = ?;
~~~

This SQL query will fail because the old column no longer exists. PostgreSQL renaming metadata successfully **does not mean all service instances, background jobs, APIs, consumers, reports, or operational tools switched simultaneously to the new name**.

In real deployments there is typically a window where:

- Load balancers still route requests to both V1 and V2.
- Workers or batch jobs restart on a different schedule than APIs.
- A process's connection pool is still finishing in-flight requests from before rollout.
- Rolling back to the old build remains an active recovery option.
- Reporting queries, event consumers, or scheduled jobs still use the old column.

Hence, a **breaking** schema change in a single step easily causes production outages even with valid SQL.

**Expand–contract** splits the change into compatible steps so old and new structures coexist across a transition period.

## 2. Expand–Contract Is Truly a State Transition Protocol

Typical workflow:

~~~text
Old schema + old application
          |
          v
EXPAND: add new structure, keep old structure
          |
          v
Transitional application supports both structures
          |
          v
BACKFILL: convert old data to new structure in batches
          |
          v
READ CUTOVER: verify new data, switch read source
          |
          v
WRITE CUTOVER: app no longer depends on writing old column
          |
          v
CONTRACT: delete old column/constraint/API after rollback window
          |
          v
New schema + new application
~~~

This is a **logical workflow**, not a fixed requirement on deployment count. Simple changes can combine some steps; major changes can span multiple releases and multi-day backfills.

| Phase | Data Structure | Application Responsibility | Condition to Advance |
| --- | --- | --- | --- |
| **Expand** | Add new column/table/index/constraint compatibly | Old version continues running normally | New schema exists without breaking V1 |
| **Transition** | Both old and new coexist | Transitional version reads/writes per explicit protocol | Versions can deploy side by side |
| **Backfill** | Move historical data into new structure | New writes and backfill do not clobber each other | New data complete and reconciled |
| **Read cutover** | Both columns still present | Read new data, keep revert option during rollback window | No old writers leaving new structure stale |
| **Write cutover** | Old structure kept for compatibility/observability | Stop writing old after defining rollback boundary | Zero consumers requiring old column |
| **Contract** | Drop old structure | Run only code compatible with final schema | Rollback window expired; dependencies and data verified |

Three foundational principles:

1. **Every migration step must be compatible with all versions running concurrently at that moment.**
2. **Never shift the source of truth implicitly.** State explicitly when the old or new column is trusted if both differ.
3. **Deletion is the final step.** A structure appearing "unused" may still serve rollbacks, batch jobs, CDC consumers, or rarely executed code paths.

## 3. Running Example: Renaming `delivery_note` to `shipping_note`

We will roll out the new name without disrupting V1. To focus on mechanics, both columns are nullable `TEXT` with **identical business semantics**.

Application states:

- **V1:** knows only `delivery_note`; reads and writes the old column.
- **V2:** transitional version, knows both columns, **reads the old column** while V1 stays active, **writes both in the same transaction**.
- **V2 post-cutover:** switches reads to `shipping_note`, still writes both so rolling back to V1 stays possible within the defined window.
- **V3:** reads/writes only `shipping_note` once rolling back to V1 is no longer needed; old column remains temporarily until all V2 instances stop.
- **Final schema:** drop `delivery_note` once zero V1/V2 instances, queries, jobs, or integrations use it.

### 3.1. Version/Schema Matrix

| State | V1: old-only | V2: dual-write | V3: new-only |
| --- | --- | --- | --- |
| **S0:** only `delivery_note` | Works | Incompatible: V2 needs new column | Incompatible |
| **S1:** both columns exist, new is nullable | Works | Works | Safe only after write/read rules cut over |
| **S2:** new data backfilled and verified | Can still write old column, causing drift | Works | Safe after eliminating old writers |
| **S3:** only `shipping_note` | Incompatible | Incompatible: V2 still writes old column | Works |

**Important:** a version executing without errors against a two-column schema **does not guarantee data stays consistent**. V1 writes only the old column; if V2 already reads the new column while V1 updates an order, V2 sees stale data. Therefore rollout plans must govern **both SQL executability and data semantics**.

## 4. EXPAND Phase: Adding Without Breaking

In PostgreSQL, the first migration:

~~~sql
-- Migration M1: schema is expanded.
ALTER TABLE orders
ADD COLUMN shipping_note TEXT;
~~~

Notes:

- The new column **allows NULL**, so historical rows lacking `shipping_note` remain valid.
- V1 does not access the new column, so SQL statements listing columns explicitly continue working.
- In many PostgreSQL versions, adding a nullable column with no default can be a short metadata operation; however, `ALTER TABLE` may still require an **ACCESS EXCLUSIVE lock** and wait for other transactions to release locks.
- Never blindly conclude "adding a column never locks the table". In production, plan `lock_timeout` and watch long-running transactions.
- Code using `INSERT INTO orders VALUES (...)` without an explicit column list breaks easily when schemas change. Always use `INSERT INTO orders (tenant_id, delivery_note) VALUES (?, ?)`.

Example running DDL with a bounded lock wait in a managed environment:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '2s';
ALTER TABLE orders ADD COLUMN shipping_note TEXT;
COMMIT;
~~~

If the lock is not acquired in time, PostgreSQL errors; the transaction must roll back. Reschedule migration retries via operational procedures—**never retry infinitely** causing lock contention. Migration tooling must record which steps succeeded and enforce deployment order.

When using Flyway or Liquibase, let a single controlled mechanism manage migration versions. Those tools cannot determine backfill logic, cutover timing, or application rollback readiness on their own.

### 4.1. Why Not Add `NOT NULL` Immediately?

If the new column is required to hold data, adding `shipping_note TEXT NOT NULL` directly on a table with historical rows typically fails when values are missing or requires heavy operations across the whole table.

The standard sequence is:

1. Add the new column in a compatible state (nullable).
2. Ensure all new writers supply values when business rules require it.
3. Backfill historical rows and check for `NULL`.
4. Only then enforce stricter constraints in a DBMS-appropriate manner.

In the `shipping_note` example, **`NULL` is valid** because customers may omit delivery notes; do not add `NOT NULL` mechanically. Migration design must preserve **business semantics**, not just satisfy "every column has a value".

## 5. TRANSITION Phase: V1 and V2 Coexisting

V2 can perform **dual-write in a single `UPDATE`**:

~~~sql
UPDATE orders
SET delivery_note = ?,
    shipping_note = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = ?
  AND id = ?;
~~~

Both note parameters pass **the same logical value**. Because it is one statement inside one DB transaction, it cannot produce "old column committed while new column rolled back" within that transaction.

Avoid doing:

~~~text
UPDATE delivery_note in transaction A -> COMMIT
UPDATE shipping_note in transaction B -> COMMIT
~~~

If the app crashes, network drops, or one statement fails midway, the two columns diverge. If multiple statements are unavoidable, they must share **the same transaction**, with rollback on error and idempotency when commit outcomes are uncertain.

### 5.1. Do Not Switch to Reading the New Column Too Early

Suppose before rollout, both columns hold `"Call before delivery"`. While V1 and V2 coexist:

~~~text
T1: V2 reads both columns (currently equal)
T2: V1 UPDATEs delivery_note = "Deliver after 6pm"
T3: V1 COMMITs
T4: shipping_note is still "Call before delivery"
T5: If V2 reads shipping_note, it sees stale data
~~~

**Explicit rules for this example:**

- While **V1 can still write**, `delivery_note` is the **authoritative source** for V2's read path.
- V2 dual-writes to populate new data, yet **does not yet trust** `shipping_note` as its read source.
- Once confirmed zero V1 writers remain, run a final sync pass before switching reads to `shipping_note`.

An alternative is a DB-side trigger syncing old column updates from V1 to the new column. However, triggers add complexity: precedence when both columns are updated, `NULL` handling, recursion avoidance, and testing across all write paths. Never add triggers merely to skip overlap analysis without assessing risks.

### 5.2. Why Is `COALESCE(shipping_note, delivery_note)` Not Enough?

While V1 still writes, `shipping_note` can be **non-null yet stale**. Then:

~~~sql
SELECT COALESCE(shipping_note, delivery_note)
FROM orders
WHERE tenant_id = ? AND id = ?;
~~~

picks the new column's outdated value instead of the old column just updated by V1. `COALESCE` solves **missing NULL data**, not **which source is most current**.

While V1 can still write, reading the old column directly under a clear protocol is more reliable. If reading new-first is mandatory, build a synchronization/versioning mechanism proven correct under concurrent writes rather than a simple fallback.

## 6. Java/JDBC: Atomic Dual-Write Still Has Clear Boundaries

Java 17 example for V2:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class OrderNoteRepositoryV2 {
    private final DataSource dataSource;

    public OrderNoteRepositoryV2(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean changeNote(
            long tenantId, long orderId, String note)
            throws SQLException {

        String sql = """
            UPDATE orders
            SET delivery_note = ?,
                shipping_note = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE tenant_id = ?
              AND id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            bindNullableText(statement, 1, note);
            bindNullableText(statement, 2, note);
            statement.setLong(3, tenantId);
            statement.setLong(4, orderId);

            // Example uses one statement in autocommit.
            // For multi-table business logic, use a service-owned transaction.
            connection.setAutoCommit(true);
            return statement.executeUpdate() == 1;
        }
    }

    private static void bindNullableText(
            PreparedStatement statement, int index, String text)
            throws SQLException {
        if (text == null) {
            statement.setNull(index, Types.VARCHAR);
        } else {
            statement.setString(index, text);
        }
    }
}
~~~

This is an illustrative class, not a complete application. Boundaries to keep in mind:

- `DataSource` must be configured and lifecycle-managed externally.
- `changeNote` confirms a single row updated only if both statement and autocommit complete cleanly; if a network `SQLException` hits while waiting on the driver response, **the write outcome may be unknown**.
- If a service owns a multi-SQL transaction, the repository must not force `autoCommit=true` as in this example; it must participate in the existing transaction. Provide a JDBC variant accepting an existing connection.
- `WHERE tenant_id = ?` scopes data per tenant, yet **does not replace authentication and authorization**.
- With optimistic locking, the `UPDATE` needs `AND version = ?` and must increment `version`; dual-writing two columns does not prevent lost updates across writers.
- Closing a pooled connection via `try-with-resources` typically returns the handle to the pool; never hold a shared connection in a singleton.

Example V2 read path **before read cutover**:

~~~java
String sql = """
    SELECT delivery_note
    FROM orders
    WHERE tenant_id = ?
      AND id = ?
    """;
~~~

After read cutover (once zero V1 writers remain and data is synced):

~~~java
String sql = """
    SELECT shipping_note
    FROM orders
    WHERE tenant_id = ?
      AND id = ?
    """;
~~~

The read path switches via release or controlled feature flag. When using flags, monitor flag state across all instances and batch/worker paths; **toggling a flag in a controller does not prove every consumer switched**.

### 6.1. What Must JPA/Hibernate Entities Watch Out For?

A V2 entity can map both fields:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private Long id;

    @Column(name = "delivery_note")
    private String deliveryNote;

    @Column(name = "shipping_note")
    private String shippingNote;

    protected OrderEntity() {}

    public void changeNote(String note) {
        this.deliveryNote = note;
        this.shippingNote = note;
    }
}
~~~

This example only shows two-column mapping, not a full entity with tenant, business constructors, transactions, and optimistic versioning. Inspect the **actual SQL** generated by the ORM: dirty checking, merges, bulk updates, native queries, batch jobs, or reflection-based edits might bypass `changeNote()`.

A `@PreUpdate` callback does not substitute for auditing all non-ORM writers. During multi-version coexistence, a V1 build mapping only one column still writes the old column. With Spring Data JPA, `save()` likewise does not promise dual-writing unless mappings and behavior are designed accordingly.

## 7. BACKFILL Phase: Processing Legacy Data in Batches

After adding the column, historical rows have `shipping_note = NULL`. While V2 reads the old column, the system continues working. Backfill can run **off the user request path** in small batches.

### 7.1. Basic Backfill

On a small table:

~~~sql
UPDATE orders
SET shipping_note = delivery_note
WHERE shipping_note IS DISTINCT FROM delivery_note;
~~~

PostgreSQL `IS DISTINCT FROM` compares `NULL` deterministically: two `NULL`s are not distinct; `NULL` and an empty string are distinct. This preserves optional notes without accidentally turning `NULL` into `""`.

**Never run an unassessed full-table UPDATE in large production environments:** a single transaction can hold row locks long, generate massive WAL, cause bloat, I/O pressure, replication lag, and long rollbacks if it fails.

### 7.2. Batching in PostgreSQL

Select up to 500 mismatched rows, lock them to coordinate with writers, and update in the same statement:

~~~sql
WITH batch AS (
    SELECT id
    FROM orders
    WHERE shipping_note IS DISTINCT FROM delivery_note
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET shipping_note = o.delivery_note
FROM batch AS b
WHERE o.id = b.id;
~~~

Execute the statement in short transactions, repeating on a rate-limited schedule while monitoring updated counts and DB load. The sample assumes `id` is a unique primary key and `orders` has a single business data source.

**Key concurrency points:**

- `FOR UPDATE SKIP LOCKED` avoids waiting on rows currently locked by other transactions; a batch may temporarily skip busy rows.
- A normal `UPDATE` locks rows in the DB; when V2 updates both columns together, row operations serialize on DB row locks instead of two writers interleaving partial updates.
- While V1 still writes `delivery_note`, it can modify rows **after a backfill pass**. Then `shipping_note` drifts again.
- Therefore backfill can run repeatedly, yet **must only be declared finished after V1 writes stop and a final reconciliation pass completes**.
- `SKIP LOCKED` does not guarantee one pass touched every row; loop until convergence and verify independently.
- Filtering `IS DISTINCT FROM` on very large tables can scan expensively per batch; depending on workload, use ID ranges/watermarks, job queues, or tracking strategies to avoid repeatedly scanning the whole table.

**Syntax note:** `SKIP LOCKED` is a PostgreSQL feature; other DBMSs have their own syntax and locking semantics. Test on your actual engine/version.

### 7.3. Backfills Must Be Rerunnable

A job can stop due to deploys, connection drops, or timeouts. A safe design requires:

- **Idempotency**: reruns do not duplicate data or lose newer state.
- **Progress tracking**: count batches/rows, save checkpoints if needed, and avoid relying solely on shifting offsets as completion proof.
- **Resource bounds**: small batches, per-batch commits, sleep/throttling, and pausing when the DB is overloaded.
- **Observability**: remaining mismatched rows, errors, WAL/replication lag, lock waits, and ETA based on real progress.
- **Anti-overwrite**: define explicitly which column holds authority in each phase.

If migrating data via an irreversible transform—such as splitting one name string into distinct semantic fields—define cleaning and exception-handling rules. Never assume all `NULL`s, empty strings, or Unicode strings will parse cleanly via one simple SQL expression.

## 8. Concurrency Between Backfill and User Updates

Suppose V2 writes both columns while a backfill batch is running:

~~~text
T1: Backfill picks order 501, old value "Call first"
T2: V2 wants to change it to "Deliver weekend"
T3: Backfill and V2 contend on the row lock in DB
T4: DB serializes both UPDATEs on the row by lock order
~~~

If backfill writes `shipping_note = delivery_note` **via an expression reading the row's value at UPDATE time inside the DB**, while V2 writes both columns with the same value in one UPDATE, the final state stays consistent once both transactions finish.

Conversely, **the following backfill pattern is dangerous**:

~~~text
SELECT delivery_note at T1 -> gets "Call first"
... wait seconds in Java ...
UPDATE orders SET shipping_note = "Call first" at T5
~~~

If the user updated both columns at T3, backfill using the value cached in Java heap from T1 can **overwrite the new column with stale data**. Never pass old data through a slow queue and update without a version guard.

Backfills involving complex transformations typically need:

1. Reading alongside `version` or an `updated_at` with suitable semantics.
2. When writing, using a **conditional UPDATE** against the observed version/source value and checking affected row count.
3. On conflict, reloading source and recomputing; never overwrite newer data.
4. Keeping row-locked transactions short when used, avoiding locks across external API calls.
5. Running verification after all old writers exit the system.

For conflict-preventing `version`, every participating writer must check and increment it under the same rule; an out-of-ORM SQL client ignoring `version` undermines safety.

### 8.1. Source of Truth per Phase

| Phase | Column Used as Authoritative Truth | Consequence |
| --- | --- | --- |
| V1 still writing | `delivery_note` | Do not use `shipping_note` as read source despite backfill |
| All V1 writers stopped; V2 dual-write | Final sync from `delivery_note` to `shipping_note` | After verification, read cutover is allowed |
| V2 reading new, still dual-writing | `shipping_note` serves reads; `delivery_note` kept synced for rollback | Can revert to V1 while no new-only writers exist |
| V3 starts new-only | `shipping_note` | V1 is no longer a safe rollback target |
| Contracted | `shipping_note` | Old column dropped; rollback needs forward fix/new migration |

**This is a rollout architectural commitment, not just a code convention.** Observe and block old write paths before changing authority.

## 9. READ CUTOVER: When Can the New Column Be Trusted?

Before V2 switches from old reads to new reads, verify:

1. Zero V1 processes receive write traffic: APIs, workers, scheduled jobs, queue consumers, admin scripts, migration tools, and batch integrations audited.
2. V2 dual-writes properly on every update path capable of modifying notes.
3. Final backfill ran after old writers drained.
4. `shipping_note` and `delivery_note` reconciled, including NULL/empty strings and edge cases.
5. Canary reads of the new column tested and results compared in an appropriate environment.
6. Rollback plan ready if discrepancies appear, since both columns still exist.

SQL checking drift:

~~~sql
SELECT COUNT(*) AS mismatched_rows
FROM orders
WHERE shipping_note IS DISTINCT FROM delivery_note;
~~~

On large tables, this `COUNT(*)` may scan heavily and should be scheduled carefully. You can inspect by ID ranges, tenants, representative samples, and aggregate comparisons; however, **sampling alone does not prove zero mismatched rows remain**. Completion criteria must match data risk.

Example listing a sample of mismatched rows for investigation:

~~~sql
SELECT id, tenant_id, delivery_note, shipping_note
FROM orders
WHERE shipping_note IS DISTINCT FROM delivery_note
ORDER BY id
LIMIT 50;
~~~

Do not dump sensitive note contents broadly into monitoring logs; restrict data access and mask or hash when appropriate.

### 9.1. Implementing Cutover via Feature Flag

When using a flag:

~~~text
read_from_shipping_note = false  (read old)
                              |
             Backfill/reconciliation passed
                              |
                              v
read_from_shipping_note = true   (read new)
~~~

Flags need clear owners, explicit scope (global/tenant/instance), change audits, metrics, and rollback procedures. Some instances might not have received the flag or a job might bypass it; ensure deployment/flag propagation matches requirements.

Because V2 keeps dual-writing both columns during the rollback window, you can temporarily flip reads back to old if bugs appear **before V3 new-only rolls out**.

## 10. WRITE CUTOVER: Dropping Old Writes Without Breaking Rollback

This step is frequently underestimated. Once V3 writes only `shipping_note`, `delivery_note` is no longer updated for those requests. A rolled-back V1 instance will read stale data or NULL.

Therefore, before deploying V3 new-only:

- Confirm the decision that **direct rollback to V1 is no longer allowed** past this point, unless a designed, tested reverse-sync exists.
- If functional rollback is needed, prepare to roll back to **V2 reading the new column** (and dual-writing) while the old schema still exists.
- Ensure zero producers write only `delivery_note`.
- Update runbooks, feature flags, and migration status; keep operations from deploying an incompatible old build.

In our example, because the old column allows NULL, V3 can run:

~~~sql
UPDATE orders
SET shipping_note = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = ?
  AND id = ?;
~~~

If the old column had `NOT NULL` or other constraints, **new-only INSERTs can still fail before the column is dropped**. An extra expand-like step to safely relax old constraints may be needed while checking active versions. Do not ignore constraints merely because new code changed.

V3 can deploy while V2 still runs: V2 reads new and dual-writes, V3 reads new and writes new-only, so both run against the **two-column schema**. Rolling V3 back to V2 still works because V2 reads new; **rolling back to V1 is no longer data-safe**.

## 11. CONTRACT: When Can the Old Column Finally Be Dropped?

Only when all conditions hold:

- Every V1 and V2 instance has stopped; including scheduled workers, delayed queues, batches, admin tools, and canaries.
- Zero direct SQL/ORM mappings/views/reports/BI tools/CDC consumers still use `delivery_note`.
- V3 has run stably and all operations use `shipping_note` exclusively.
- Observation has covered infrequent paths and the rollback window has elapsed.
- Backups, PITR, and incident plans are tested per business requirements.
- The team accepts that **dropping is hard to reverse immediately**.

Final migration:

~~~sql
-- Migration M2: execute only after verifying all dependencies are gone.
ALTER TABLE orders
DROP COLUMN delivery_note;
~~~

PostgreSQL typically marks column metadata in its own way, yet `ALTER TABLE` still needs appropriate locks and may wait on long transactions. Never assume short DDL has zero production impact. On large tables, evaluate bloat/physical space reclamation and separate maintenance plans.

**Once DROPped, you cannot roll back simply by renaming the new column back to the old name** if records created after write cutover have differing schema/semantics or lossy transforms occurred. Recovery may require forward migrations, backup restoration, or prebuilt reverse synchronization.

### 11.1. Contract Can Also Mean Removing Old APIs and Events

Expand–contract does not apply solely to tables:

- **APIs:** accept new request fields while still supporting old ones, migrate clients, then retire old fields.
- **Event schemas:** producers emit compatible formats; consumers upgrade; only then remove old fields/versions.
- **Cache keys:** during transition, read/write under both keys with explicit protocols; manage staleness/invalidations.
- **Indexes:** add new indexes, shift queries and inspect plans, then drop old indexes if unneeded.
- **Service contracts:** independently deployed consumers require contract timing aligned with consumer upgrades, not just API deploys.

When both DB and event consumers evolve together, build a **multi-dimensional** compatibility matrix, because rolling back an app does not roll back emitted events or consumer-processed state.

## 12. Online DDL: Locks, Indexes, and Technical Limits

The phrase "zero-downtime migration" should mean **deploying without breaching availability SLOs**, not "DDL never acquires locks".

### 12.1. Operations Carry Distinct Risks

| Operation | Primary Risk | How to Evaluate |
| --- | --- | --- |
| Add nullable column without default | Short DDL lock, yet can wait long for lock | Lock timeout, long transactions, rollout timing |
| Add column with complex default | May rewrite/backfill expensively depending on DBMS/version | Verify engine behavior, benchmark |
| Change column type | Can rewrite data and lock long | Expand to new column and backfill if needed |
| Create index on large table | CPU/I/O, WAL, locks, and build time | Use supported online option; measure live load |
| Add `UNIQUE` | Duplicate data, locks/index build | Clean data, build unique index via safe workflow |
| Add `NOT NULL` | Legacy `NULL`s, scan/locks | Backfill and validate first |
| Drop column/table | Old code breaks, loses data/rollback path | Contract after dependency verification |
| Direct column rename | Old queries stop running | Coexist two columns during overlap |

### 12.2. `CREATE INDEX CONCURRENTLY` Example

If the new read path frequently filters by `tenant_id` and `updated_at`, an index candidate is:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_updated
ON orders (tenant_id, updated_at DESC, id DESC);
~~~

In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces write blocking compared to regular index creation, yet:

- Cannot execute inside a standard transaction block.
- Can run long, wait on transactions, and consume substantial CPU/I/O/WAL.
- If the build fails, can leave an invalid index requiring inspection and handling.
- Do not create indexes just because a column was added; indexes must serve **concrete queries and real execution plans**.

If your migration framework wraps migrations in transactions by default, configure `CONCURRENTLY` migrations appropriately per framework version. Never place this inside `BEGIN ... COMMIT` like the `ADD COLUMN` example.

### 12.3. Adding Constraints Incrementally

For constraints supporting unvalidated creation, PostgreSQL offers paths such as `ADD CONSTRAINT ... NOT VALID` followed by `VALIDATE CONSTRAINT` for applicable constraint types. This decouples introducing new rules from scanning historical data.

Not every constraint supports `NOT VALID` identically: `UNIQUE` constraints cannot simply use that syntax. For `UNIQUE` on large tables, consider **creating a unique index concurrently** first, checking duplicates, and attaching the constraint when supported conditions hold. Verify exact behavior on your PostgreSQL version.

Do not add constraints mid-rolling-deployment while V1 can still insert rows violating them. Contract includes **tightening write rules** once all writers are compatible.

## 13. Coordinated Rollout Across Multiple Java Versions

A viable plan for multi-instance systems:

| Release/Milestone | Database | Application | Verification |
| --- | --- | --- | --- |
| R0 | Only `delivery_note` | V1 | Baseline metrics and backups |
| R1 | Add nullable `shipping_note` | V1 keeps running | Zero SQL errors from V1; safe lock/DDL |
| R2 | Both columns | Rolling V2: read old, dual-write | V1/V2 coexist cleanly; dual-write SQL/metrics accurate |
| R3 | Both columns, batched backfill | V2 + possibly V1 remaining | Idempotent backfill; no overload; no read cutover yet |
| R4 | Both columns, data synced | V2 only; no V1 writers | Final backfill pass, mismatches = 0 |
| R5 | Both columns | V2 reads new, dual-writes | Canary/read parity, rolling back to old reads still possible |
| R6 | Both columns | Rolling V3 reads new, writes new-only | No rollback to V1; V2/V3 coexist safely |
| R7 | Both columns | V3 only | Zero old queries/mappings/consumers; rollback window ended |
| R8 | Only `shipping_note` | V3 | DDL drop succeeds, monitor errors and traffic |

If any step fails conditions, **halt at that phase**, diagnose root cause, then proceed. Never run a pipeline forced to push R1–R8 in one shot regardless of application and data state.

### 13.1. Points of No Easy Rollback

Rollback generally has these tiers:

- **Before read cutover:** can revert to V1/V2 reading old while code and schema remain compatible.
- **After read cutover but before V3 new-only:** V2 dual-write keeps both columns synced, so rolling reads back to old remains viable.
- **Once V3 new-only has written data:** V1 is no longer a safe rollback target; new/updated rows may not be synced to `delivery_note`.
- **After `DROP`:** only code not referencing the old column can run; recovery typically requires extra migrations/restores.

A "deployment rollback" is not a "data rollback" or "schema rollback". Those are three distinct activities requiring independent runbooks.

## 14. Observability: Measure Properly Before Declaring Done

Recommended per-phase metric set:

| Category | Metric | Meaning |
| --- | --- | --- |
| Compatibility | SQL errors: `undefined_column`, missing table, mapping errors | Is any code still using an incompatible schema? |
| Deployment | Count of V1/V2/V3 instances, active jobs/consumers | Have old writers really stopped? |
| Backfill | Rows processed/batch, remaining mismatched rows, rate, errors | Has data converged? |
| Database | Lock wait, transaction age, WAL bytes, replication lag | Is the migration destabilizing the system? |
| API | p95/p99 latency, read/write errors, response accuracy | How does the schema change impact users? |
| Data quality | Null/empty distinction, mismatched notes, sample parity | Did conversion preserve semantics? |
| Rollback | New-only writer count, V2/old read readiness | Which rollback targets remain valid? |
| Security | Cross-tenant access, logs exposing sensitive data | Did migration leak data or omit tenant predicates? |

In PostgreSQL, inspect active locks and transactions via `pg_stat_activity` and `pg_locks` per granted permissions. Yet never rely solely on DB sessions to know whether **unexecuted code paths** depend on the old column. Inventory source code, logs, metrics, query stats, job schedulers, and consumers.

Never log `delivery_note` and `shipping_note` values in bulk as they may contain addresses or personal data. Use in-DB comparisons, aggregate counts, and access-controlled diagnostics.

## 15. Connection Failures and Restarts Mid-Migration

Expand–contract does not eliminate distributed failures or infrastructure incidents:

- **DDL migration timeout:** schema may remain unchanged; inspect migration state before rerunning.
- **Backfill job crashes mid-run:** active transaction rolls back; committed batches remain persisted. Job must be resumable/idempotent.
- **Lost `COMMIT` response:** a batch may have committed unbeknownst to the worker. Safe retries must rely on actual data conditions, not just client-side batch counters.
- **Replica lag:** replica reads may not see expected columns/data yet; control promotion/replication and read from authoritative sources for reconciliation.
- **Long-lived pooled connections:** prepared statements, query plans, or cached metadata may need refreshes depending on driver/provider; controlled rollout/reconnect beats assuming every session updates instantaneously.
- **Failover during backfill:** stop/restart the job against the true authority, preserve committed progress, and watch for duplicate processing.

Define RPO/RTO clearly and test backup/restore for critical business data before dropping or running lossy transforms. Backups do not excuse skipping verification; restoring from backup can lose transactions newer than the snapshot.

## 16. Testing Expand–Contract Across Phases

### 16.1. Schema and Code Compatibility Tests

| Schema | Version | Scenario | Expectation |
| --- | --- | --- | --- |
| S0 old-only | V1 | Normal single read/write | PASS |
| S1 two-column | V1 | Read/write old column | PASS |
| S1 two-column | V2 | Read old / dual-write | PASS |
| S1 two-column | V1 + V2 | Concurrent requests editing same row | No lost updates under chosen concurrency control |
| S1 two-column | V1 updates after backfill | Compare both columns | May diverge; V2 still reads old |
| S2 synced | V2 only | Read cutover | New reads accurate, dual-write active |
| S2 two-column | V2 + V3 | Rolling new-only | New reads accurate, no longer relies on old |
| S3 new-only | V3 | Read/write | PASS |
| S3 new-only | V1 or V2 | Run old queries | **Expected fail**; prevent running these versions in production |

### 16.2. Backfill vs. Writer Race Tests

Use two independent PostgreSQL connections or a latch-equipped test DAO:

1. Seed a row with `delivery_note = "A"` and `shipping_note = NULL`.
2. Start backfill and block it at a chosen test point.
3. Have V2 update both columns to `"B"` and commit.
4. Resume backfill.
5. Read both columns on a fresh connection; assert neither reverted to `"A"`.
6. Repeat while V1 updates only the old column during overlap to demonstrate why final sync must run **after draining V1**.

Distinguish testing SQL backfills reading source values inside `UPDATE` from Java backfills reading old values and writing later. Both carry different race profiles.

### 16.3. Rollback and Failure Tests

- Deploy V2 then roll back to V1: while dual-writing and old-canonical, does data read accurately?
- Switch back to old reads after read cutover: do both columns stay synced during the rollback window?
- After V3 writes new-only: are mechanisms in place blocking V1 rollback or alerting clearly?
- DDL waiting behind a long transaction: does `lock_timeout` abort cleanly instead of stalling the system?
- Backfill crashes mid-way: does rerunning bring data to the right state?
- Tables containing `NULL` and empty strings: are both preserved without lossy conversion?
- Batch jobs/CDC consumers referencing old fields: are they detected before contract?
- Network timeout at commit: does the system reconcile state rather than double-writing?

Test on real databases and drivers, especially with JPA/Hibernate: providers may emit unexpected SQL/DDL and metadata caches may need attention.

## 17. Common Mistakes

**"A fast `RENAME COLUMN` migration means zero downtime."** Even with short DDL, old apps send SQL to a vanished column name.

**"Once the column is added, switch all V2 reads to the new column."** While V1 still writes the old column, new data can be stale even when non-NULL.

**"`COALESCE(new, old)` solves every transition case."** It cannot tell a stale non-null new value apart from a fresh old value just committed by V1.

**"Dual-writing in two separate transactions is enough."** If one transaction commits and the other fails, columns diverge.

**"Finishing one backfill pass means final data is complete."** Old writers can keep writing afterward and reintroduce mismatches.

**"Java backfill doing SELECT then later UPDATE is safe."** Previously read values can overwrite newer updates unless guarded by version/locking.

**"Every new column must be `NOT NULL` immediately."** Historical data and old versions may omit values; evolve constraints in phases.

**"Code rollback works after any step."** Once V3 writes new-only, rolling back to V1 reads stale data; after `DROP`, V1/V2 fail immediately.

**"`DROP COLUMN` takes no time since it is metadata-only."** DDL still acquires locks and waits; lost rollback paths, broken consumers, and new data pose greater risks than DDL CPU time.

**"Having backups means dropping anytime is fixable."** Restores take time and can lose transactions after the snapshot; verify RPO/RTO and procedures.

**"If the new API works, nobody uses the old column anymore."** Nightly jobs, reports, CDC, and scheduled consumers may still read it.

**"Migration tools guarantee data correctness automatically."** Flyway/Liquibase manage versioned execution; authority, dual-write, transformations, and rollout design still belong to engineering.

## 18. Practice Exercises

**Exercise 1 — Design a rollout.** V1 reads/writes `orders.delivery_note`, which must become `shipping_note` across 10 instances and an hourly batch job. Outline expand, V2, backfill, read cutover, V3, and contract order, stating required evidence before each step.

**Exercise 2 — Spot the flaw.** A team adds `shipping_note`, runs one backfill, then configures V2 to read `COALESCE(shipping_note, delivery_note)` while V1 still runs. Construct a V1 UPDATE schedule after backfill showing how stale reads occur.

**Exercise 3 — Fix JDBC.** A service runs two `UPDATE delivery_note` and `UPDATE shipping_note` calls on separate autocommit connections. Rewrite as one two-column `UPDATE` in a single transaction, binding `NULL` safely and checking affected rows.

**Exercise 4 — Safe batching.** For a multi-million-row table, design a backfill with batch size, commits, retries, checkpoints, WAL/replication lag limits, and stop conditions. Contrast idempotent SQL backfill against Java reading a value then writing it later.

**Exercise 5 — Rollback matrix.** Given V1 old-only, V2 dual-write, V3 new-only: for states R1, R5, R6, and R8 in the deployment table, determine which rollback targets remain safe for both schema **and data**. Identify where V1 rollback must be forbidden.

**Exercise 6 — Verify contract.** List consumers that may use `delivery_note` outside HTTP APIs; specify metrics or evidence needed to confirm zero remaining dependencies. Why is searching source code alone insufficient?

**Exercise 7 — Evolving constraints.** A new column must be required on every row after final deployment. Propose adding nullable, backfilling, checking, updating writers, and tightening `NOT NULL`. On multi-million-row tables, how should locks/validation be assessed?

**Exercise 8 — Indexes and schema migration.** A large table needs a new index when switching queries. Compare regular index creation vs. `CREATE INDEX CONCURRENTLY` in PostgreSQL. Why can't concurrent creation run in a transaction block, and how do you handle failed invalid indexes?

## Takeaways

**Expand–contract is not merely a trick splitting DDL into two statements.** It is a transition protocol across **data, application versions, and consumers**: expand schema compatibly, coexist old and new code, keep source of truth explicit, backfill and reconcile, switch reads then writes, and delete old structures last.

In Java applications, closely verify JDBC/ORM behavior during rolling deployments, dual-write atomicity, races between backfill and legacy writers, rollback correctness, DDL lock limits, and WAL/replication costs. **Contract only with proof zero legacy dependencies remain and acceptance of the point of no direct rollback.** A migration succeeds when data stays accurate and the service honors its contracts throughout evolution—not merely when SQL statements finish.
