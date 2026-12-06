# Verifying Integrity After Recovery

> **Chapter:** Data Durability  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data persistence in applications; connecting data models, schemas, indexes, queries, transactions, and isolation levels to Java persistence design, error handling, schema evolution, security, backups, recovery, and performance optimization.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **a runnable recovery**, **physical integrity**, **relational integrity**, **business integrity**, and **completeness relative to recovery targets**.
2. Design a verification pipeline for an isolated restored instance before allowing Java applications to connect and accept new writes.
3. Use appropriate PostgreSQL tools and queries to inspect backups, storage structures, constraints, indexes, table relationships, and data invariants.
4. Explain the meaning of recovery points, `RPO`, `RTO`, and how to reconcile with external event sources without confusing unrecovered data with corrupted data.
5. Automate verification checks using Java/JDBC, classify outcomes, and preserve evidence to decide whether the system is eligible to resume service.

## 1. Why “Restore Succeeded” Is Not Enough

A restore process may report success and PostgreSQL may accept connections, yet the data may still fail application expectations:

- The backup was taken **before** several critical transactions; this may be expected data loss matching the chosen recovery point, yet must be identified and reconciled.
- A table holds rows, yet some child rows lost parent links or a constraint was never revalidated.
- Indexes or data pages carry physical errors not yet surfaced by simple startup queries.
- An order’s stored total in `purchase_order` disagrees with the sum of its lines in `purchase_order_line`.
- The system restored onto a schema version incompatible with the deployed Java application version.
- A payment succeeded at an external provider, yet the DB confirmation record fell **after the recovery point** and is missing.

**Post-recovery integrity verification** means gathering sufficient evidence that the restored system’s data, structures, and business state satisfy required conditions **at the chosen recovery point**, within the detection capability of the checks run.

There is no universal `CHECK DATABASE` command across every DBMS capable of proving all business rules hold. Integrity verification is a collection of scoped checks with defined assumptions and outcomes.

### 1.1. Integrity Layers to Distinguish

| Verification layer | Question to answer | Common evidence | Limitations |
| --- | --- | --- | --- |
| **Backup and recovery chain** | Are backup files, manifests, and required WAL present, readable, and matching expectations? | Checksum/manifest checks, backup, restore, and WAL logs. | Valid backups do not prove the app works properly post-restore. |
| **Physical** | Do data pages, files, and index structures show DB-detectable errors? | Page checksum checks if enabled; `pg_amcheck` in PostgreSQL. | Does not catch all corruption, especially business errors. |
| **Schema and constraints** | Are tables/columns, PK/FKs, constraints, and indexes at expected version and state? | System catalogs; comparison with expected schema/migrations. | Constraints may not express multi-row business invariants. |
| **Logical and business** | Does data satisfy relationships and real-world rules? | Queries finding orphans, duplicate keys, mismatched sums, invalid states. | Depends on complete business rule specifications. |
| **Completeness at recovery point** | Which transactions should exist and which need replay/reconciliation? | Timestamps/LSNs, transaction logs, outbox, and independent receipts. | Records past the recovery point may legitimately be absent by design. |
| **Application compatibility** | Can the Java service read/write correctly per current persistence contracts? | Connectivity, migration, workflow, and permission tests on a test copy. | Sample smoke tests do not prove every code path works. |

These layers complement one another. For instance, `pg_verifybackup` can validate a backup against its manifest, yet cannot tell whether a refund was processed according to business rules.

## 2. Determine “How Far to Recover” Before Reconciling

Before concluding data is missing or complete, you must first know the **target recovery point**. Two common operational concepts:

- **RPO — Recovery Point Objective:** maximum acceptable data loss measured in time or an equivalent commitment criterion. For example, a 15-minute RPO means targeting no more than 15 minutes of data loss from the failure; it does not mean the actual restore automatically hit that target.
- **RTO — Recovery Time Objective:** maximum allowed duration to restore serviceability per defined requirements. A restore with perfect data taking hours past RTO still fails the recovery objective.

Beyond targets, record **actuals**: which base backup, which WAL or logs were applied, exact recovery end milestone, timeline, and post-recovery DB status. With PostgreSQL point-in-time recovery (PITR), the configured target timestamp or LSN governs which changes were replayed. Distinguish application wall-clock time, DB commit time, and external provider timestamps.

Example: an incident occurs at 10:20, and the system recovers to state around 10:12:

| Event | Observation | Interpretation |
| --- | --- | --- |
| Order X committed at 10:05 | Present in recovered DB | Matches recovery point. |
| Order Y committed at 10:17 | Missing from recovered DB | Potential data loss within RPO requiring reconciliation/replay; not automatically physical corruption. |
| Payment receipt Y at 10:18 in external system | Provider reports success; DB lacks Y | **Cross-system divergence** requiring reconciliation workflow. |
| Record Z has `created_at = 10:02` yet committed at 10:15 | May be absent | `created_at` column is not reliable proof of commit order. |

Never rely solely on `MAX(created_at)` to "prove the DB recovered up to 10:12": row timestamps may be app-supplied, edited, or differ from commit timestamps. Use recorded recovery metadata/tooling alongside reconciliation of transactions carrying durable IDs.

**An important invariant:** reconciliation must compare **the same data scope, same schema version, and same logical timestamp**. Comparing today’s DB row counts with stats captured past the PITR point produces meaningless noise unless scope is adjusted.

## 3. Layered Verification Workflow

Restore into an **isolated verification environment** before routing traffic. Prevent test-restored instances from connecting to live queues, email servers, payment gateways, or external portals and causing real side effects.

```mermaid
flowchart TD
    A["Identify backup, RPO/RTO, and PITR target"] --> B["Verify manifest, files, and WAL per backup type"]
    B --> C["Restore into isolated environment"]
    C --> D["Check startup, recovery logs, and physical structure"]
    D --> E["Check schema, constraints, indexes"]
    E --> F["Check relationships and business invariants"]
    F --> G["Reconcile independent sources at recovery point"]
    G --> H["Run Java app smoke tests and check performance"]
    H --> I{"Sufficient evidence and acceptable risk?"}
    I -- "No" --> J["Isolate, investigate, recover or remediate data per runbook"]
    I -- "Pass" --> K["Approve traffic cutover and monitor"]
```

Each step should record **PASS / FAIL / INCONCLUSIVE** along with timestamp, tool version, check scope, and log/evidence paths. `INCONCLUSIVE` fits when reconciliation data is missing, tool permissions are insufficient, or only a partial check ran.

**Intentional ordering:** first prove the restored files are trustworthy and the DB opens; next verify structure, data, and business contracts; finally test application flows before cutover. If physical checks uncover severe errors, investigate backups and storage before trusting SQL aggregates that might skip corrupted rows.

## 4. Verifying Backups, WAL, and Recovery Status

### 4.1. Distinguishing Physical Backups and Logical Backups

PostgreSQL **physical backups** contain cluster data files and require WAL recovery mechanics to reach consistency. **Logical backups** such as `pg_dump` contain schema/data declarations in dump format, restored via `psql` or `pg_restore` depending on file type. Verification tools differ between the two.

For physical backups created by `pg_basebackup` **with a backup manifest**, verify the backup **before** restoring:

```bash
# Example run on a physical backup with manifest, prior to starting as a DB.
pg_verifybackup /backups/postgres/base_2026_11_22
```

`pg_verifybackup` compares files and contents against the manifest and runs WAL checks supported by the tool. However, it does not prove the entire archived WAL chain needed for a PITR target is present, does not confirm business invariants, and does not replace an actual restore test. If the backup lacks a manifest or came from another tool, use that tool’s verification mechanism.

For custom/tar/directory logical backups, `pg_restore --list` inspects the dump’s table of contents:

```bash
# List catalog of a previously created custom-format dump file.
pg_restore --list /backups/postgres/app_2026_11_22.dump
```

Reading the catalog **does not guarantee** all dump contents are valid. Test-restore into an isolated database and inspect schemas, data, constraints, and error logs; restore failures must be treated as verification failures.

In both cases, record backup identity, checksums if present, origin, size, tool, and compatible versions. For PITR, confirm both base backup and required continuous WAL sequence exist, detect archive gaps, and review actual replay logs up to the target milestone.

### 4.2. Confirming Restore Actually Completed

Collect logs from restore tools/PostgreSQL, exit codes, PostgreSQL version, recovery settings, data paths, and timeline info. Confirm the system reached the expected recovery state with no remaining recovery errors or missing files reported in logs.

Once the restored instance serves read queries, run basic connectivity and status checks:

```sql
SELECT version();

SELECT current_database(), current_user, now();

SELECT pg_is_in_recovery() AS still_recovering;

SELECT pg_size_pretty(pg_database_size(current_database()))
       AS approximate_database_size;
```

`pg_is_in_recovery() = TRUE` indicates the server remains in recovery/standby mode; it **does not by itself prove replay reached the exact PITR target**. `FALSE` does not prove completeness either. Combine with recovery logs, target config, timeline, and backup provenance.

Database size, table counts, or successful login are only sanity indicators. A table missing part of its rows can still show a similar overall size.

## 5. Checking Physical Integrity of the Restore

### 5.1. Page Checksums

PostgreSQL can be configured with cluster-wide **data page checksums**. When enabled, checksums help detect certain forms of data-page alteration/corruption. Checksums **do not prove business content is right**, do not catch every fault class, and do not replace full-table checks.

On a **cleanly stopped cluster copy** with page checksums enabled, administrators can verify:

```bash
# Use only on a cleanly shut down PostgreSQL copy;
# never run against a live serving instance.
pg_checksums --check -D /srv/pg-restore-cluster
```

If the cluster does not enable checksums, this step cannot supply corresponding evidence. Tool and PostgreSQL versions must also match; never toggle checksums or stop a live production DB just to test without an operational plan.

### 5.2. Checking Tables and Indexes with `amcheck`

PostgreSQL provides `pg_amcheck` to run checks offered by the `amcheck` extension on heap and B-tree indexes. On an **isolated, running restored database**:

```bash
# Example: connect to restored database using secure connection settings.
pg_amcheck --database=app_restore
```

Inspect exit codes and full output to pinpoint problematic relations/indexes. Inspection tools cover only the structures and algorithms they support; **clean results do not guarantee zero physical flaws remain**. A damaged index may require rebuilding per procedure after investigation; avoid blindly running `REINDEX`/modifying data on the sole forensic copy before preserving root-cause evidence.

**Keep tool scopes distinct:** `pg_verifybackup` validates a *backup* with a manifest; `pg_checksums` checks page checksums on a *stopped cluster* when enabled; `pg_amcheck` checks supported structures on a *running database*. Never substitute one for another or assume one command audited every table, constraint, and transaction.

## 6. Checking Schemas, Constraints, and Indexes

A database may open yet hold a schema out of sync with the current Java codebase: missing columns, unvalidated foreign keys, dropped unique indexes, altered column types, or partially applied migrations.

Maintain an **expected schema manifest** from the deployed release/migration rather than assuming whatever objects exist in the DB are right. Cross-check migration versions, tables, columns, types, nullability, primary keys, foreign keys, unique/exclusion constraints, indexes, and required extensions.

In PostgreSQL, locate `CHECK`/`FOREIGN KEY` constraints marked unvalidated:

```sql
SELECT
    conrelid::regclass AS table_name,
    conname AS constraint_name,
    contype AS constraint_type,
    convalidated
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
  AND contype IN ('c', 'f')
  AND convalidated = FALSE
ORDER BY table_name, constraint_name;
```

Non-empty results **do not automatically mean corrupted data**: `NOT VALID` can be a valid temporary migration state. However, older rows are not yet proven to satisfy those constraints. Cross-check against the schema plan and verify underlying data accordingly.

Locate indexes that are not ready or invalid:

```sql
SELECT
    i.indrelid::regclass AS table_name,
    i.indexrelid::regclass AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_index AS i
WHERE NOT i.indisready OR NOT i.indisvalid
ORDER BY table_name, index_name;
```

An index not yet `VALID` may stem from an interrupted concurrent build or ongoing migration. Reconcile against the schema manifest and operational state; never assume every hit means table data is wrong.

**Never use ordinary `SELECT` results to prove an index is error-free**; the planner may choose a different scan, or queries may not touch every page. Check indexes using dedicated tools alongside physical checks from Section 5.

## 7. Checking Relational Integrity with SQL

The examples below use a simple order schema assuming **no discounts, taxes, shipping fees, or refunds**. Each order’s total must therefore equal the sum of quantity times unit price across its lines.

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email_key TEXT NOT NULL UNIQUE
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    status TEXT NOT NULL CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE purchase_order_line (
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**This schema illustrates the rules to verify**, not an instruction to recreate tables on a restored database. In real systems, adapt queries to actual table/column names and pricing rules. `CREATE TABLE` statements here are purely explanatory and must not run on a restored copy whose evidence must be preserved.

### 7.1. Detecting Child Records Without Parent Records

```sql
-- Order lines missing a parent order.
SELECT l.order_id, l.line_no
FROM purchase_order_line AS l
LEFT JOIN purchase_order AS o
       ON o.id = l.order_id
WHERE o.id IS NULL
ORDER BY l.order_id, l.line_no;
```

If FKs are enforced and validated properly, the database normally prevents this. Direct verification still helps when data was imported with constraints disabled, went through special migrations, or requires independent proof.

Similarly, orders missing a customer:

```sql
SELECT o.id, o.customer_id
FROM purchase_order AS o
LEFT JOIN customer AS c ON c.id = o.customer_id
WHERE c.id IS NULL;
```

If these queries return rows, isolate and investigate: source data may have predated constraints, restore/migration may lack data, or constraints were bypassed. Never blindly delete child rows to "clean results" without evaluating business impact.

### 7.2. Checking Duplicate Business Keys

```sql
SELECT email_key, COUNT(*) AS duplicates
FROM customer
GROUP BY email_key
HAVING COUNT(*) > 1
ORDER BY duplicates DESC;
```

With a valid unique constraint and valid writes, this query should return empty. However, **business duplicates** can differ from SQL duplicates: `A@Example.com` and `a@example.com` may require identical normalization per policy. Check normalized keys, collations, and app rules rather than raw display columns alone.

### 7.3. Reconciling Stored Totals Against Line Sums

```sql
SELECT
    o.id AS order_id,
    o.total_amount,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS computed_amount
FROM purchase_order AS o
LEFT JOIN purchase_order_line AS l ON l.order_id = o.id
GROUP BY o.id, o.total_amount
HAVING o.total_amount IS DISTINCT FROM
       COALESCE(SUM(l.quantity * l.unit_price), 0)
ORDER BY o.id;
```

`IS DISTINCT FROM` compares safely with `NULL`, even though `total_amount` is `NOT NULL` here. `COALESCE` gives orders without lines a computed total of 0; if policy mandates **every order has at least one line**, add a query detecting empty orders. For domains with taxes, vouchers, shipping, or refunds, adapt the formula; never flag valid differences as data corruption.

### 7.4. Checking Required Existence of Subsets

```sql
-- If every PAID order must have at least one line by policy.
SELECT o.id
FROM purchase_order AS o
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM purchase_order_line AS l
      WHERE l.order_id = o.id
  );
```

Checks must be **derived from actual business invariants**. For example, a system might permit draft unpaid orders with zero lines while forbidding empty paid orders. Verification rules must match the state lifecycle.

## 8. Reconciling Completeness and External Transactions

SQL checks in Section 7 can all PASS and still be incomplete. If both `purchase_order` and `purchase_order_line` omit an entire order due to PITR stopping before its commit, every foreign key and total among **remaining rows** still checks out.

Detecting missing records requires evidence **independent of the restored DB itself**:

- Request intake logs carrying immutable **`request_id`**, stored in a system with defined durability and retention.
- Transaction IDs/receipts from payment providers, banks, or shipping systems.
- Queue events or outbox messages already exported outside the DB with reliable processing records.
- Signed/hashed audit reports, watermarks, or summaries generated **pre-incident** and stored independently.

Payment reconciliation example:

1. Identify the actual recovery point and the provider’s list of `payment_id`/`request_id` in the reconciliation window.
2. Match against recovered transaction records using durable keys, not amounts or timestamps alone.
3. Classify: present and matching; present with mismatched status/amount; external receipt exists while DB lacks record; DB has record without matching external receipt.
4. For externally confirmed successes missing from the DB, use reconciliation/idempotent workflows to reconstruct valid state **from evidence**, never blindly re-charging customers.
5. Record outcomes and business decisions for every case, including items requiring manual review.

Reconciliations must account for **in-flight transactions at the recovery point** and asynchronous behavior: a request may have arrived without committing, a message may have published before its processing state saved, or a refund may have occurred after the backup snapshot.

**Comparing row counts alone does not prove identical datasets.** To compare data versions, use stable keys and compare per-entity or deterministic canonical digests. Pre-incident digests must be stored independently and standardize numeric formatting, `NULL`s, Unicode, and schema versions. Matching hashes or counts never replace all business checks.

## 9. Verification at the Java/JDBC Layer

A Java application can execute verification queries over a **read-only connection** with a consistent snapshot. JDBC (Java 17+) example applied to Section 7’s order schema:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class RestoreIntegrityVerifier {
    private final DataSource dataSource;

    public RestoreIntegrityVerifier(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record FindingCounts(long orphanLines, long mismatchedTotals) {
        public boolean passed() {
            return orphanLines == 0 && mismatchedTotals == 0;
        }
    }

    public FindingCounts verify() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Configure before transaction begins.
            connection.setReadOnly(true);
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
            connection.setAutoCommit(false);

            try {
                long orphans = count(connection, """
                    SELECT COUNT(*)
                    FROM purchase_order_line l
                    LEFT JOIN purchase_order o ON o.id = l.order_id
                    WHERE o.id IS NULL
                    """);

                long wrongTotals = count(connection, """
                    SELECT COUNT(*)
                    FROM (
                        SELECT o.id
                        FROM purchase_order o
                        LEFT JOIN purchase_order_line l
                          ON l.order_id = o.id
                        GROUP BY o.id, o.total_amount
                        HAVING o.total_amount IS DISTINCT FROM
                          COALESCE(SUM(l.quantity * l.unit_price), 0)
                    ) AS invalid_orders
                    """);

                // Read-only transaction: end and release snapshot.
                connection.rollback();
                return new FindingCounts(orphans, wrongTotals);
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    private long count(Connection connection, String sql)
            throws SQLException {
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setQueryTimeout(60);
            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Expected one count result");
                }
                return rs.getLong(1);
            }
        }
    }
}
```

**Using the result:** `FindingCounts.passed()` only indicates **these two illustrative checks** found no errors within the read snapshot. It does not certify integrity across the entire database. Every additional invariant needs its own query and proper interpretation.

In PostgreSQL, `REPEATABLE READ` gives both count queries a consistent snapshot. If the restored instance under test is completely isolated with writes disabled, the chance of concurrent changes between checks drops further. Verify that `Connection.setReadOnly(true)` is actually honored by the DB/driver; for hard guarantees, enforce read-only DB privileges and network isolation. Never connect with write-privileged production credentials simply because JDBC calls `setReadOnly`.

For large datasets, full-table `COUNT`/joins can be resource-heavy. Plan scan strategies, timeouts, indexes, key-range batching, and incremental result logging. When scanning in multiple batches, determine how to share one snapshot or document any drift; never compare batches captured at different timestamps while claiming they reflect a single state.

**Outcome classification for verification pipelines:**

| Outcome | Interpretation | Handling |
| --- | --- | --- |
| `PASS` | Check ran across full scope with zero violations | Save evidence and proceed to next step. |
| `FAIL` | Detected violating rows/pages/constraints or discrepancies needing action | Halt traffic cutover decision; investigate root cause. |
| `INCONCLUSIVE` | Timeouts, connection errors, missing permissions, insufficient reconciliation baseline | Do not mark `PASS`; rerun or gather missing evidence. |

Never swallow `SQLException`, turn a timeout into "0 invalid rows," or mutate data automatically while checks run. Log queries, error codes, timestamps, restored DB IDs, and check scopes while keeping sensitive data out of logs.

## 10. Application Smoke Tests and Schema Compatibility

After SQL data verification, prove the **current Java application** works properly against the restored schema:

1. Boot the application against a **disposable test copy** pointed at the test-restored DB with external side effects disabled.
2. Verify migration/version status matches the target release; avoid auto-running write migrations onto the forensic copy.
3. Exercise **read** flows: fetch orders and lines, primary/unique key lookups, pagination, indexed queries, and Unicode data.
4. Exercise **write and rollback** flows on a disposable copy: create multi-line orders, inject a mid-transaction error, and confirm no half-written data persists.
5. Exercise reconnect handling, connection pools, transaction timeouts, and retry/idempotency logic for replayable calls.
6. Re-evaluate query plans, table statistics, index sizes, and latency: post-restore, caches/stats/indexes may differ from the original host, leaving valid queries slow.

**Never use write smoke tests to mutate the forensic restored copy preserved as evidence.** If schema fixes, `ANALYZE`, `REINDEX`, or migrations are required, run them on an approved copy after preserving initial state and logs, backed by verifiable review/approval.

Checking permissions is also part of readiness: an app may read successfully yet fail on prepared statements or `INSERT`s due to missing table, sequence, schema, or extension grants. Conversely, recovery must never inadvertently widen access or expose backups holding personal data.

## 11. When Is It Ready to Return to Service?

The cutover decision should follow **pre-agreed criteria**, such as:

| Criterion | Minimum evidence |
| --- | --- |
| Recovery point fits target | Backup/restore logs, PITR point, identified out-of-scope data window, and actual RPO assessment. |
| Backups and physical structures usable | Manifest/file checks where applicable; tool-supported physical checks; zero unexplained critical errors. |
| Valid schema | Migrations/versions, constraints, and indexes match expectations; any `NOT VALID`/invalid indexes explained. |
| Relational and business integrity holds | Results of key invariant queries, zero violations or explicitly approved/reconciled exceptions. |
| External system reconciliation | List of missing/divergent transactions by request ID, handling status, and owner. |
| Java application operational | Smoke tests on copy, transaction, permission, config, queue, and connectivity checks. |
| Operational readiness | Actual RTO, query latency, post-cutover alerts, rollback/fallback plan, and sign-off owner. |

**A minimal report** should capture: `restore_run_id`, backup ID/timestamp, PITR target/timeline, DB and app versions, environment, tools and commands run, verification queries, scope/filters, violation counts per invariant, exit codes/logs, reconciliation outcomes, RPO/RTO evaluation, open exceptions, and final decision.

If a critical invariant reports `FAIL` or `INCONCLUSIVE`, continue investigating; never stamp "integrity verified" merely because dashboards and health endpoints turn green. Remediation is normally a **controlled recovery workflow**: picking a better backup, replaying WAL to the right milestone, reconstructing records from independent sources, or running reviewed repair scripts with post-repair reconciliation.

## 12. Practice: Verifying Recovery of an Order System

**Context:** at 14:20, an order system suffers storage drive failure. Operations restores a backup and WAL into database `app_restore`, estimating state around 14:12. The payment provider may have processed transactions between 14:12 and 14:20.

**Tasks:**

1. Build an `RPO`, `RTO`, and recovery-point verification table grounded in backup/WAL evidence rather than `MAX(created_at)` alone.
2. Determine whether the backup is physical or logical. Choose appropriate verification tools and note each tool’s limits.
3. Verify the database opens, read schema, constraint/index status, and run enabled physical checks.
4. Apply the three queries from Section 7: orphan order lines, duplicate business keys, and mismatched order totals. State business assumptions regarding pricing, discounts, and taxes.
5. Compare `request_id` or `payment_id` between the recovered DB and independent receipts; build a reconciliation list rather than automatically re-charging payments.
6. Run the read-only JDBC verifier and smoke tests on a disposable copy; classify `PASS`/`FAIL`/`INCONCLUSIVE`.
7. Write a conclusion report documenting evidence, unverified gaps, risks, and remediation plans before reopening traffic.

**Self-Assessment Questions**

1. Why does `pg_verifybackup` passing not prove post-recovery business integrity?
2. Why is `pg_is_in_recovery() = FALSE` insufficient to confirm the right PITR milestone?
3. If all FKs and unique constraints pass, can an entire order still be missing? Why?
4. When does a "missing record" finding reflect RPO rather than corruption? What evidence distinguishes them?
5. Why check `convalidated` and `indisvalid` when verifying schema?
6. When checking order totals, why must tax, discount, and shipping rules be confirmed first?
7. Under what conditions must a verification pipeline return `INCONCLUSIVE` instead of `PASS`?
8. Why can editing data or running migrations on the sole restored copy hinder root-cause investigation?
9. If the payment provider reports "succeeded" while the DB has no payment record, what workflow is safer than re-calling payment?

## Takeaways

**Post-recovery integrity verification is a multi-layered problem.** You must establish the target data milestone, verify backups and recovery execution, inspect physical structures, schemas, relationships, and business invariants, and reconcile independent evidence for transactions along the PITR boundary. Every check has defined scope and limits; "the DB opened" or "one query showed no errors" does not equal comprehensive verification.

For Java applications, keep verification environments isolated, execute queries inside transactions with suitable snapshots, log failures auditably, run write tests only on disposable copies, and avoid repeating external side effects when commit outcomes are uncertain. Return the system to service only once critical invariants, recovery targets, and discrepancy-handling plans are backed by evidence.
