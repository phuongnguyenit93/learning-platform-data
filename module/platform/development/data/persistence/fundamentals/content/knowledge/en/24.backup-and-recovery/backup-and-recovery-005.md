# Data Consistency During Backup

A Java service is receiving orders continuously. At 10:00, the system starts backing up the `orders` table; a few minutes later, it backs up `order_items` and `payments`. During that interval, transactions keep adding items, settling payments, and updating order statuses. If tables are copied ad hoc one by one, the copy may end up with **orders in an old state alongside line items in a new state** — a combination of data that never existed as a valid transactional state.

Therefore, the critical question is not just "did the backup finish?", but rather: **Upon restore, does the data correspond to a valid consistency point, which committed transactions are present, and which parts fall outside that boundary?**

In the **Backup and Recovery** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson connects directly to transactions, isolation, WAL, data durability, connections, and Java persistence boundaries. We will distinguish consistency across *logical backups*, *physical backups*, and infrastructure snapshots, examine how PostgreSQL preserves data correctness while the app keeps writing, and build a verifiable backup–restore workflow.

## 1. A "complete" copy is not necessarily "consistent"

Consider two illustrative tables:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE order_items (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)
);
```

At time A, order 42 has `total_amount = 100` and line items summing to 100. Another transaction updates the order to 150 **simultaneously** with adding a line item of 50:

```sql
BEGIN;
INSERT INTO order_items(item_id, order_id, quantity, unit_price)
VALUES (1003, 42, 1, 50);
UPDATE orders SET total_amount = 150 WHERE order_id = 42;
COMMIT;
```

If a homemade tool reads `orders` **before this transaction commits** and reads `order_items` **after commit**, the copy can record `total_amount = 100` while the line items sum to 150. Each individual query read committed data, yet **the two queries did not share the same observation point**.

```text
Time                       T0          T1               T2
                            |           |                |
Write transaction           |       COMMIT 100 -> 150     |
                            |           |                |
Uncoordinated backup     read orders                    read items
                         total=100                       sum=150

Result: the copy mixes two transactional states.
```

A useful backup must protect at least two properties:

- **Transactional consistency:** never restore "half a transaction" that committed atomically; either capture a state equivalent to a valid snapshot per DB mechanics, or retain sufficient logs to recover to a valid state.
- **Recoverability:** the required files, log records, metadata, and software versions can actually bring the DB back to a serving state.

Beyond that, the system also needs **business consistency**: do paid orders, ledgers, inventory, outbox, and external systems still satisfy published rules? A transactionally consistent backup **cannot automatically fix business data that was already wrong beforehand**.

## 2. Consistency layers to distinguish

| Layer | Right question | Example mismatch |
| --- | --- | --- |
| **File/storage page** | Are pages and metadata sufficient for DB startup and recovery? | Copying the data directory while DB is running; files copied at different times without WAL |
| **Transaction** | Are updates from one transaction restored atomically? | New `orders` present while corresponding `order_items` are missing |
| **Multi-table snapshot** | Do rows across tables share the same observation boundary? | Dumping table A and table B under two independent snapshots |
| **Whole cluster/database** | Does the backup include all required databases, roles, extensions, tablespaces, sequences, and config? | Data restores, yet roles/extensions are missing or schema version is incompatible |
| **Multi-database/service** | Can different systems be restored to a coordinated state? | Orders DB reverts to T0 while payment service remains at T2 |
| **External side effects** | Do already-executed emails, broker messages, files, or payment gateway calls require reconciliation? | Restoring outbox to before an event was published, then re-emitting it |

Never use the single word "consistent" without stating its **scope**. PostgreSQL `pg_dump` takes a consistent snapshot within one database, yet that does not simultaneously snapshot other databases, message brokers, or payment APIs. A block-synchronized volume snapshot likewise does not make restored content business-meaningful without transaction recovery.

## 3. The role of MVCC in logical backups

In PostgreSQL, **MVCC** (*multi-version concurrency control*) allows a transaction to read an appropriate snapshot without blocking all write transactions. Each row version carries visibility information determining which snapshots can see it. An in-progress write transaction is never treated as committed merely because a data page was written to disk.

Under PostgreSQL's `READ COMMITTED` isolation, each ordinary statement takes its own snapshot when the statement starts. Running two consecutive `SELECT` statements while a writer commits between them can reflect two different points in time.

```sql
-- Read-only example under default READ COMMITTED isolation:
BEGIN;
SELECT total_amount FROM orders WHERE order_id = 42;  -- may be 100

-- Another transaction COMMITs order and line-item updates here.

SELECT COALESCE(SUM(quantity * unit_price), 0)
FROM order_items WHERE order_id = 42;                 -- may be 150
COMMIT;
```

If two reads must observe the **same snapshot** in PostgreSQL, place them inside one `REPEATABLE READ` transaction:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT total_amount FROM orders WHERE order_id = 42;

SELECT COALESCE(SUM(quantity * unit_price), 0)
FROM order_items WHERE order_id = 42;

COMMIT;
```

In this example, reads inside the transaction share one snapshot even when writers commit mid-read. A snapshot is a **logical image at an observation point**, not a guarantee that the DB stops changing. An older snapshot can be valid without containing the latest commits at the moment the backup finishes.

**Note on isolation:** `REPEATABLE READ` does not automatically enforce all business invariants and may behave differently across DBMSs. It solves mixed timestamps across reads in this model, rather than replacing proper write-side transactions, constraints, or multi-row invariant checks.

## 4. Logical backup: one snapshot across multiple tables

A **logical backup** exports schemas and data as SQL statements or a logical archive format. In PostgreSQL, `pg_dump` uses a consistent MVCC snapshot for **one database's** data, so dumped rows reflect one consistent observation point even as other transactions keep writing.

Example command run by a least-privilege backup job:

```bash
# Illustrative. Output file must reside in protected backup storage.
# Supply credentials via the environment's secure mechanism;
# never put passwords in command arguments.
pg_dump \
  --host=db-primary.internal.example \
  --username=backup_reader \
  --dbname=orders_db \
  --format=custom \
  --file=/secure/backups/orders_001.dump
```

A solid logical dump covers both *schema* and *data*. Practical dumps can include table definitions, indexes, constraints, sequence metadata, functions, and other objects depending on privileges and selected scope. If a backup is narrowed via table/schema selection flags, do not assume every dependency is included.

**Limitations to keep in mind:**

1. **Single-database scope:** multiple `pg_dump` invocations across different databases do not by default share one system-wide snapshot. Global objects such as role/tablespace definitions require a separate backup procedure; verify restoring alongside them.
2. **Concurrent DDL:** a data snapshot does not mean arbitrary schema changes are harmless during a dump. `ALTER/DROP` statements can contend on locks with the dump or cause the backup to fail; maintain migration windows.
3. **Sequences:** sequence increments have non-transactional semantics compared to regular tables. Dumped/restored sequence states should be checked; do not assume they match the exact same snapshot as every row.
4. **Out-of-DB data:** uploaded files, object storage, brokers, and external services are not inside `pg_dump`; coordinate their backups and recovery points separately.
5. **Staleness risk:** the snapshot usually begins before the dump finishes; transactions committed after the snapshot will not appear in the dump, even if the application acknowledged success before the backup file finished writing.

### 4.1. Parallel dump and synchronized snapshots

When using multiple workers to dump tables in parallel, each worker opens its own connection. If each worker sees a different snapshot, the backup can become inconsistent across tables. PostgreSQL supports **synchronized snapshots** for `pg_dump --jobs` on compatible versions/conditions; this is why you should not build a DIY parallel exporter by splitting tables across JVM threads without coordinating snapshots.

Illustrative official tool usage:

```bash
# Directory format is used by pg_dump for parallel jobs.
pg_dump \
  --host=db-primary.internal.example \
  --username=backup_reader \
  --dbname=orders_db \
  --format=directory \
  --jobs=4 \
  --file=/secure/backups/orders_dir_001
```

Running multiple jobs can shorten dump time when CPU/disk/network have headroom, yet it **increases connection count and I/O contention**. Moreover, the backup tool can still hit DDL lock conflicts; never treat parallel dumps as zero-impact on production.

### 4.2. Exporting/importing snapshots when building multi-reader tools

If you truly must build a multi-connection exporter, PostgreSQL provides `pg_export_snapshot()` and `SET TRANSACTION SNAPSHOT`. The example below illustrates usage conditions, **not a recommendation to replace `pg_dump`**:

```sql
-- Session A: start transaction, export snapshot, and KEEP IT OPEN
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT pg_export_snapshot();
-- Example result: 00000003-0000001B-1

-- Session B: start separate transaction, before any data query:
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET TRANSACTION SNAPSHOT '00000003-0000001B-1';
SELECT COUNT(*) FROM orders;
COMMIT;

-- Session A: COMMIT only after all readers have imported the snapshot.
COMMIT;
```

The snippet shows two sessions in one code block for readability; in practice, **do not submit the whole thing as a script in a single session**. The exported snapshot must remain valid when readers import it, and isolation levels plus PostgreSQL version rules must be satisfied. Never keep the exporting transaction open indefinitely, as long-lived snapshots retain dead row versions that the system needs to reclaim.

## 5. Physical backup: files copied at different times, yet recovery must be consistent

A **physical backup** preserves the DB's storage pages/files for engine-level recovery. While the DB is writing, copied files may reflect **different physical instants**. What matters is not "every file looks byte-for-byte identical at 10:00," but that **the DB has sufficient metadata and WAL to recover to a transactionally valid state**.

PostgreSQL uses the **Write-Ahead Log (WAL)** to record changes for crash recovery and backup/recovery. In a proper physical backup workflow, the DB establishes backup boundaries, the backup tool copies data files, and **all required WAL** is collected so recovery can replay to a consistent point upon restore.

```text
                   Database still accepting writes
                           |
                           v
                     Data files + WAL
                      /           \
            Copy base files       Collect WAL
            (across phases)       (covering exact boundary)
                      \           /
                       v         v
                         Base backup
                             |
                      Restore + WAL replay
                             |
                             v
                  Consistent DB state
```

A PostgreSQL example using `pg_basebackup`, run with a dedicated backup identity and protected target path:

```bash
# Illustrative creation of a plain physical base backup.
# Target must not contain data that could be dangerously overwritten.
pg_basebackup \
  --host=db-primary.internal.example \
  --username=backup_operator \
  --pgdata=/secure/backups/base_001 \
  --format=plain \
  --wal-method=stream \
  --progress

# Verify manifest and components supported by the verification tool.
pg_verifybackup /secure/backups/base_001
```

In `--wal-method=stream` mode, `pg_basebackup` streams the WAL needed for the base backup to recover consistently per the tool's guarantee. **This does not mean the backup automatically contains all WAL to recover to any later minute**: performing *point-in-time recovery* (PITR) past the span covered by the base backup requires continuous WAL archiving/retention and an unbroken log chain.

`pg_verifybackup` detects manifest errors, missing/altered files, and verifies WAL within the tool/version's scope, yet **does not prove the application will run correctly post-restore**. You must test-restore the actual DB in an isolated environment and run checks on data, schemas, privileges, extensions, and Java use cases.

**Never use `cp -r` or file-copy a live data directory and call it a valid physical backup.** Copying files without coordinating with backup/WAL protocols can lose data or produce an unrecoverable state. For disk/volume snapshots, understand how all volumes holding data, tablespaces, and WAL are "frozen" atomically to guarantee sufficient logs for crash recovery; snapshotting only the data volume when WAL lives on another volume can be unsafe.

## 6. Storage snapshot consistency and backing up from replicas

Many storage platforms support **storage snapshots** or managed-service backups. A point-in-time block image can be **crash-consistent**: similar to a sudden power loss, the DB can use WAL to recover. Yet that guarantee depends on:

- Is the snapshot **atomic across all relevant volumes**, or was each volume captured at a different instant?
- Are WAL, tablespaces, transaction status, and metadata complete within one valid snapshot domain?
- Are DB hooks/procedures needed to guarantee recoverability?
- How are the snapshot's recovery point and retention documented and tested?

**Crash-consistent** does not mean **application-consistent across multiple services**. One DB may recover cleanly at T0 while another service holds T1 state. Multi-DB systems need coordinated checkpointing, log offsets, business IDs, or distributed backup tools with clear consistency contracts.

Backing up from a **read replica/standby** can offload backup read I/O from the primary depending on DB and configuration, yet the replica may be lagging, paused in replay, or restricted from certain backup operations depending on version. Never automatically assume "backup on replica = latest backup on primary." Determine the **actual log/replay position**, permissions, recovery state, and RPO of that copy.

## 7. Consistent snapshots in Java/JDBC: reading multiple tables in one transaction

A Java application may need to **export business data** or compute statistics across multiple tables. When doing so, it needs a consistent read boundary even when not using `pg_dump`. The example below uses **PostgreSQL** and Java 17+, returning a DTO with two totals read under the same snapshot.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ConsistentOrderReader {
    public record Totals(
            BigDecimal orderTotal, BigDecimal lineItemsTotal) {
        public boolean sameAmount() {
            return orderTotal.compareTo(lineItemsTotal) == 0;
        }
    }

    private final DataSource dataSource;

    public ConsistentOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Totals readAtOneSnapshot(long orderId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Configure before the transaction starts executing SQL.
            connection.setReadOnly(true);
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
            connection.setAutoCommit(false);

            try {
                BigDecimal header = readOrderTotal(connection, orderId);
                BigDecimal details = readItemsTotal(connection, orderId);
                connection.commit();
                return new Totals(header, details);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static BigDecimal readOrderTotal(
            Connection c, long orderId) throws SQLException {
        String sql = """
            SELECT total_amount
            FROM orders WHERE order_id = ?
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                            "orderId does not exist");
                }
                return rs.getBigDecimal(1);
            }
        }
    }

    private static BigDecimal readItemsTotal(
            Connection c, long orderId) throws SQLException {
        String sql = """
            SELECT COALESCE(SUM(quantity * unit_price), 0)
            FROM order_items WHERE order_id = ?
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                rs.next(); // Aggregate without GROUP BY returns one row.
                return rs.getBigDecimal(1);
            }
        }
    }
}
```

**Limitations of this example:**

1. Both SELECT statements share the **same `Connection` and same `REPEATABLE READ` transaction**, so they do not mix an old snapshot with a new one. `setReadOnly(true)` is a JDBC hint/setting per driver, **not an authorization mechanism**; database roles and SQL queries must still be enforced.
2. `sameAmount()` is only a business check. If data at the snapshot already violated the invariant, the result will still fail even though the snapshot is consistent. The application must ensure order headers and details are written in the same transaction or use an accurate summation model.
3. The connection returns to the pool after `try-with-resources`. The pool/driver must reset `readOnly`, isolation, and `autoCommit` before lending it to another request.
4. Never hold a read transaction open for hours across HTTP requests just to "pin a snapshot." Long transactions retain old row versions, increasing bloat and blocking VACUUM/cleanup.
5. This illustrates **consistent reading**, not a full-database logical backup algorithm. Exporting many tables to multiple files also demands snapshot protocols, DDL handling, formatting, atomic file writes, and restore testing; with PostgreSQL, usually prefer the official `pg_dump`.

## 8. Retaining WAL and selecting recovery points (PITR)

A base backup has a **time/LSN boundary**. With a continuous, available WAL chain after the base backup, PostgreSQL can replay committed changes up to a **suitable recovery target** (*point-in-time recovery*). This shrinks the data loss window for operator mistakes or physical failures.

```text
T0: base backup starts ---------- T1: base backup completes
             Required WAL for backup is available
                                 |
                                 +----- continuous WAL archive ---- T3
                                                      |
                                        T2: accidental DELETE bug
                                                      |
                      Restore base backup + replay to before T2
```

Not every timestamp is an exact cut point for every event; you must evaluate transaction commits, timelines/LSNs, and recovery policy. If the target precedes a bad event, valid transactions **committed after the target** may also be excluded; pick the point based on business goals and reconciliation plans.

**PITR does not replace reliable backups.** If WAL goes missing between the base backup and target, recovery may not reach as far as expected. Enabling `archive_mode` while the archive command repeatedly fails is not a working PITR plan.

### RPO and RTO cannot be inferred solely from the backup schedule

| Concept | Meaning | What to measure |
| --- | --- | --- |
| **RPO** (*Recovery Point Objective*) | Maximum committed data allowed to be lost in an incident | Gap between last recoverable commit and error time; WAL/replica storage, archive continuity |
| **RTO** (*Recovery Time Objective*) | Target duration to restore service | Downloading backup, verifying, replaying WAL, checking DB, switching endpoints, bringing Java service back |
| **Backup freshness** | Time elapsed since the last successful backup and corresponding log point | Creation time, version, scope, endpoint, and archive health |
| **Recovery confidence** | Is there evidence the backup actually restores? | Restore drill, integrity checks, business data, and actual timing |

For instance, an organization runs nightly full backups without continuous WAL archiving: even with two backups present, an incident near the end of the day can lose nearly a full day of transactions. If RPO requires minutes, you must design and test log/replication mechanisms rather than merely multiplying backup files.

## 9. Multiple databases, outbox, and external side effects: business consistency points

Suppose service A owns the orders database and service B owns the payments database. A transaction in A writes `orders.status='PAID'` and `outbox_events` to emit an event; a worker sends the message to a broker, and B updates its ledger. Upon recovery:

- A's backup was captured at T0.
- B's backup was captured at T1, later than T0.
- The broker or email service already processed the event between T0 and T1.

Each separate database can be **individually completely consistent**, yet together they form a hard-to-reconcile business state: B records a payment whose corresponding order does not yet exist in A at the restore point.

```text
Database A: [Order + Outbox] ------- backup A at T0
                  |
                  v
               Broker ----------- delivered E1
                  |
                  v
Database B: [Payment ledger] ------ backup B at T1

Restoring A to T0 and B to T1 does not yield a system-wide snapshot.
```

Strategies to consider based on requirements:

1. **Designate a coordinated recovery point:** record corresponding LSN/timestamp/offset points across components if products and workflows support it, then restore per plan.
2. **Post-restore reconciliation:** compare transaction IDs, order IDs, payment operation IDs, and ledger statuses; remediate via audited compensating business entries rather than silently editing one side.
3. **Design end-to-end idempotency:** events/commands carry stable IDs; post-restore, workers may re-emit from outbox or brokers may redeliver. Consumers must deduplicate by ID persisted in durable storage.
4. **Saga/reconciliation workflows:** steps lacking a shared transaction are verified and compensated via state machines; compensation is a new business operation, not a DB rollback.
5. **Block side effects in the restore environment:** never let a test-restored copy automatically send emails, charge cards, emit outbox events, or call production APIs without explicit isolation and authorization.

**Transactional outbox** makes the order state and the *intent to emit an event* atomic within **the same source database**. It does not turn the broker and another database into a single distributed transaction. Furthermore, restoring the source DB to before an event was published can cause the outbox to replay; hence idempotent protocols and reconciliation remain essential.

## 10. Consistent backups still carry performance impact

A long logical dump must hold a snapshot while reading. In PostgreSQL, long-lived snapshots can **prevent VACUUM from reclaiming dead row versions**, causing bloat or storage pressure under heavy write workloads. Dumps also read many pages and compete for CPU/disk/cache with the live API.

Physical backups likewise consume I/O, network, WAL bandwidth, and storage; if WAL streaming or archiving falls behind, the backup pipeline can increase latency and exhaust disk at source or destination.

| Symptom during backup | Possible cause | What to inspect |
| --- | --- | --- |
| API p95/p99 spikes | Backup contends for I/O or causes cache eviction | Disk throughput, IOPS, buffer hit, SQL latency |
| Abnormal table/index growth | Old snapshot, churn, VACUUM blocked from reclaiming | Long transactions, vacuum status, dead tuples |
| WAL/archive backlog grows | WAL generation outpaces archival/transfer capacity | Archive errors, disk, replication slots, lag |
| Connection pool pending rises | Slow queries, long read transactions, queries blocked by DDL | Acquire time, usage time, active transactions |
| Dump hangs or fails | DDL waiting on/holding locks or resource exhaustion | Wait events, blocker PIDs, backup logs |
| Replica lags during backup | CPU/I/O/network contention or slowed replay | Replay lag, throughput, and recovery point |

Ways to reduce impact include **scheduling around load**, capping parallel workers, throttling I/O if supported, setting timeouts, and avoiding overlap with heavy DDL migrations. Never stretch application transactions waiting on backups; conversely, never manually lock entire tables for hours when the backup tool already provides consistent snapshot mechanics.

## 11. Test restores: how to verify a consistent backup

A backup job should only be considered **trustworthy** after a restore test. Checking file existence or valid checksums is necessary, yet does not prove schemas, permissions, and the application will start.

### 11.1. Logical restore in an isolated environment

Assume an empty `restore_lab` database has been created in an environment isolated from production systems. You can run:

```bash
# Applies only to a prepared isolated restore_lab database.
# --no-owner/--no-acl can help in a lab lacking source roles.
pg_restore \
  --host=restore-db.internal.example \
  --username=restore_operator \
  --dbname=restore_lab \
  --no-owner \
  --no-acl \
  --exit-on-error \
  /secure/backups/orders_001.dump
```

The goal of `--no-owner --no-acl` in the lab is to check data/schema without requiring all source roles/ACLs. **This does not replace testing full production privilege restoration**: in formal drills, verify roles, grants, extensions, timezone/collation, sequences, tablespaces, and required settings.

### 11.2. Checking data invariants

Verification queries should anchor to business rules and backup scope, not merely `SELECT COUNT(*)`:

```sql
-- Count orders by status, comparing against manifest or source stats
-- at the matching backup point (do not compare loosely against live source DB).
SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY status;

-- If order total must equal line-item sum per business rules:
SELECT o.order_id, o.total_amount,
       COALESCE(SUM(i.quantity * i.unit_price), 0) AS items_total
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount IS DISTINCT FROM
       COALESCE(SUM(i.quantity * i.unit_price), 0)
LIMIT 20;
```

If the last query returns rows, distinguish: **corrupt backup**, **summation rule omitting discounts/taxes**, or **data already broken before backup**. Never rush to declare a backup corrupt from an incomplete business query.

### 11.3. Verifying the Java application can actually use the data

After restoring in an isolated environment, verify:

- Schema version/migrations match the application release used for recovery; if post-restore migrations are needed, have a plan and rollback/forward-fix option.
- Roles and connection configs have proper permissions; secrets, TLS, and endpoints point **only** to the test database, never accidentally to production.
- Key queries, indexes, foreign keys, unique constraints, sequences, and identities function post-restore; test a transaction write in the test DB and rollback/reconcile.
- Pending outbox records, inbox dedupe tables, background jobs, and integration schedules are handled per plan—**never automatically re-emitting side effects to the real world**.
- Actual RTO can be tracked: downloading backup, decrypting, restoring, replaying WAL, validating data, and reopening service.

**Opening the DB alone is not enough.** A successfully restored DB missing encryption keys for sensitive fields, missing linked object-storage files, or incompatible with the Java service schema still fails to serve the business.

## 12. Runbook before, during, and after backup

| Phase | Tasks | Completion signal |
| --- | --- | --- |
| **Design** | Define DB scope, RPO/RTO, logical/physical backup, external DB dependencies, WAL storage | Written manifest and recovery policy exist |
| **Prepare** | Verify backup privileges, DB/tool versions, capacity, encryption, DDL-avoidance schedule, monitoring | No unclear dependencies or disk shortfalls |
| **Start** | Establish consistent logical snapshot or run engine-proper physical backup protocol | Snapshot/backup point and job ID recorded |
| **In-flight** | Monitor latency, locks, long transactions, I/O, WAL/archive lag, job state | Operational thresholds respected; failures detected |
| **Finish** | Verify exit code success, files/manifests/checksums, required WAL, and backup catalog | Backup complete with no missing dependent data |
| **Store** | Encryption, retention, offsite/immutable copies, authorization, failure-domain separation | Backup remains readable; decryption keys retrievable |
| **Restore drill** | Build isolated DB, replay, verify schema/constraints/queries/app, measure RPO/RTO | Restore evidence and verification results documented |
| **Post-check** | Tune frequency, timing, worker count, and recovery plan after incidents | Gaps against targets addressed |

A job reporting "backup complete" only confirms **writing the copy finished per the tool's logic**. A good backup report also states **scope, consistency model, log/snapshot point, version, readability/decryption, WAL state, and the most recent test restore**.

## 13. Common reasoning errors

| Misconception | Reality to remember |
| --- | --- |
| "Copying every table successfully produces a consistent backup" | Tables may be read from different snapshots, forming invalid state combinations |
| "Backing up while writes occur definitely corrupts data" | Official DB tools use MVCC or physical + WAL protocols to handle concurrent writes |
| "`REPEATABLE READ` freezes the database" | It gives the read transaction a consistent snapshot; it does not lock out all writers |
| "Having a base backup enables PITR to any time" | Requires complete, continuous WAL archiving up to the recovery target |
| "Replicas hold every ACKed transaction from the primary" | Asynchronous replicas can lag, including during backups |
| "Any volume snapshot is recoverable" | Multi-volume snapshots, data directories, tablespaces, and WAL must be recovery-consistent |
| "Valid file checksums mean the app will run" | Requires test restores, schemas/roles/secrets/extensions, and business validation |
| "Backing up PostgreSQL backs up the broker and payments too" | Each system has its own boundary, requiring coordinated points and reconciliation |
| "Restoring an old outbox causes no side effects" | Workers can re-emit events; consumers/side effects must be idempotent |
| "Backing up once is done" | Requires retention, restore-test schedules, monitoring, and drills aligned with RPO/RTO |

## 14. Practice exercises

### Exercise 1 — Two tables, two timestamps

A Java exporter reads `orders` at 10:00 and `order_items` at 10:05 using two separate auto-commit connections. Meanwhile, a transaction settles an order.

**Question:** What inconsistency can appear, and what is the proper fix?

**Answer:** The copy can mix pre-commit and post-commit states, such as order total 100 and items sum 150. Prefer `pg_dump` or a tool with synchronized snapshots; if custom-built, coordinate a consistent transaction snapshot across connections rather than merely adding `ORDER BY` or running faster.

### Exercise 2 — READ COMMITTED vs. REPEATABLE READ

A Java transaction runs two `SELECT` statements under `READ COMMITTED` in PostgreSQL; a writer commits between them. Are both statements guaranteed to see the same snapshot?

**Answer:** No. In PostgreSQL, `READ COMMITTED` normally takes a fresh snapshot per statement. To observe the same snapshot across both reads, use a `REPEATABLE READ READ ONLY` transaction and keep the same connection until reads finish.

### Exercise 3 — Data backup missing WAL

An operator copies a live PostgreSQL data directory directly, then loses the WAL segments spanning the copy window. Can that copy be treated as a safe physical backup?

**Answer:** No. Copied files can hold pages from different instants; WAL and a valid backup protocol are required for consistent replay. Use `pg_basebackup` or a DB-supported snapshot mechanism, retain proper WAL, and test restore.

### Exercise 4 — Nightly backup and RPO

A team runs `pg_dump` at 00:00 daily with no WAL stored for PITR. The DB fails at 23:55, and the service requires a 5-minute RPO. Does this schedule meet the requirement?

**Answer:** No. The latest dump can miss nearly a full day of transactions. Design an RPO-appropriate solution (such as physical backups + WAL archiving/replication) and measure actual recovery; merely increasing dump frequency without verification still carries risk.

### Exercise 5 — Cross-service restore

The orders DB restores to 10:00 while the payments DB and broker remain at 10:10. An already-published `ORDER_PAID` reappears in the outbox after restore. Can the worker be enabled immediately to emit all events?

**Answer:** Not before checking external impact. Isolate the drill environment or prepare reconciliation, event ID deduplication, payment operation ID checks, and proper replay/saga/compensation so customers are not double-charged or notified twice.

### Exercise 6 — Post-restore verification

The backup job succeeded and `pg_verifybackup` reported no errors, yet the Java service fails to start due to missing extensions and roles. Has the backup met all recovery requirements?

**Answer:** Not yet. Manifest/file verification does not replace a full restore drill; include dependencies like extensions, roles, permissions, schema version, encryption keys, connectivity, and application use cases.

### Checklist before declaring backups safe

- Have you documented the **consistency scope**: single transaction, single database, whole cluster, or multiple services?
- Do logical dumps use synchronized snapshots across tables/workers, with a concurrent-DDL policy?
- Do physical backups use an engine-supported mechanism with complete WAL/metadata rather than ad-hoc hot file copies?
- For PITR, are there continuous WAL chains, retention, recovery points, and archive-health checks?
- Have you measured I/O, long snapshots, vacuum/bloat, replication lag, and app latency during backups?
- Are backups protected with encryption, least privilege, separate-failure-domain storage, and decryption-key controls?
- Have you actually restored in an isolated environment and verified schemas, roles, sequences, constraints, data invariants, and the Java service?
- Do outbox, inbox, brokers, payments, and external side effects have separate reconciliation/recovery plans?
- Are RPO/RTO verified by drill metrics rather than inferred from backup schedules or green job logs?

**Conclusion:** **Consistency during backup** is the ability to reconstruct a data state with clear transactional boundaries even while the system keeps running. For logical backups, the focus is a **consistent MVCC snapshot**; for physical backups, the focus is a **backup protocol, files, and complete WAL to replay to a valid point**. For recovery to be truly usable, you must also define cross-system scope, protect backups, drill restores, and reconcile business side effects outside the database.
