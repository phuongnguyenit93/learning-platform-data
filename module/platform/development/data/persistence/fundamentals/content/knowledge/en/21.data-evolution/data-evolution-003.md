# Adding Fields with Default Values and Existing Data

> **Chapter:** Data Evolution  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — from data modeling, schemas, queries, and indexes to transactions, concurrency control, persistence boundaries for Java, error handling, security, backups, and operations.

## Learning Objectives

After this lesson, learners can:

1. Explain the value of a new column on **existing rows** when using `ADD COLUMN` with or without `DEFAULT`.
2. Distinguish **database defaults**, defaults in Java/JPA, `NULL` values, `backfill` operations, and `NOT NULL` constraints.
3. Choose default values with accurate **business semantics**, avoiding turning unknown historical data into false information.
4. Design migrations using the **expand → backfill → validate → contract** strategy so old and new Java versions can coexist during rollout.
5. Identify the impact of PostgreSQL `ALTER TABLE`, DDL locks, the **fast default** mechanism (from PostgreSQL 11 for non-volatile default expressions), and table rewrite risks.
6. Plan testing, reconciliation, and rollback/forward-fix for large datasets without losing historical data.

## 1. Adding a New Column Looks Simple, Yet Changes the Data Contract

Suppose a document management system has the table:

```sql
CREATE TABLE document_record (
    id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO document_record(id, title)
VALUES (1, 'Guide'), (2, 'Minutes');
```

A new application version wants an `is_archived` column to mark archived documents. Before adding the column, answer:

- What value will the two existing documents have in `is_archived`?
- What value will a newly created document receive if this column is omitted?
- Can an old Java version, unaware of the new column, still perform `INSERT`?
- Is `NULL` acceptable? If so, does it mean "undetermined" or "not archived"?
- When can `NOT NULL` be added without blocking ongoing write traffic?
- Will the DDL operation lock the table or force PostgreSQL to rewrite all data?

This is a change to the **schema**, the **API/persistence contract**, and potentially **data semantics**. Completing a SQL migration does not guarantee all application versions and historical data are correct.

## 2. Basic Rules of `DEFAULT` and Old Data in PostgreSQL

### 2.1. Key Cases

| Statement | Value Seen on Existing Rows | New `INSERT` Behavior When **Omitting Column** | Notes |
| --- | --- | --- | --- |
| `ADD COLUMN is_archived BOOLEAN` | `NULL` | `NULL` | Nullable column, no default yet. |
| `ADD COLUMN is_archived BOOLEAN DEFAULT FALSE` | `FALSE` per SQL semantics | `FALSE` | Can still write explicit `NULL` if there is no `NOT NULL`. |
| `ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT FALSE` | `FALSE` | `FALSE` | Use when certain all historical rows carry meaning `FALSE`. |
| `ALTER COLUMN is_archived SET DEFAULT FALSE` **after column exists** | **Does not auto-update** old values, including `NULL` | `FALSE` | Changing old rows requires appropriate `UPDATE`/backfill. |
| `ALTER COLUMN is_archived DROP DEFAULT` | Does not change stored values or logical values of old rows | If column omitted: `NULL` or `NOT NULL` error | Drops default rule for new writes; not a data deletion operation. |

In PostgreSQL, when adding a column with `DEFAULT`, old rows must **read back the default value under SQL semantics**. Starting in PostgreSQL 11, non-volatile defaults are typically optimized to avoid physically updating every row during `ALTER TABLE`; therefore, do not infer from "no table rewrite" that historical rows will return `NULL`.

If an `INSERT` statement **passes `NULL` explicitly**, the database does not replace `NULL` with `DEFAULT`. To use the default, **omit the column from the INSERT column list** or write the keyword `DEFAULT`:

```sql
-- Assuming NOT NULL DEFAULT FALSE has been added.
INSERT INTO document_record(id, title)
VALUES (3, 'New document');
-- is_archived = FALSE because the column is omitted.

INSERT INTO document_record(id, title, is_archived)
VALUES (4, 'Another document', DEFAULT);
-- is_archived = FALSE.

-- This statement is rejected by NOT NULL, not converted to FALSE:
-- INSERT INTO document_record(id, title, is_archived)
-- VALUES (5, 'Invalid document', NULL);
```

### 2.2. Do Not Confuse `NULL` with a Default Value

`NULL` represents **no known/recorded value** in the relational model; it is not synonymous with `FALSE`, `0`, or an empty string.

In Java:

- `boolean` can only represent `true/false`, not `NULL`.
- `Boolean` can represent `true/false/null`; handle null according to rules when used as input.
- `ResultSet.getBoolean(...)` returns `false` even when the SQL column is `NULL`; call `rs.wasNull()` if you need to distinguish them.

If all old documents **were definitely never archived** because the archiving feature did not exist, `DEFAULT FALSE` for the new column may make sense. However, if another historical source performed archiving without syncing, defaulting all old data to `FALSE` conceals the truth.

**Principle:** choose a default because business evidence confirms that value is accurate, not to keep `ALTER TABLE` short or avoid handling `NULL`.

## 3. Simple Case: All Old Data Actually Shares One Default

With `document_record` from section 1, assume **no document archiving feature previously existed**, so both old documents are validly unarchived.

The PostgreSQL migration can be written as:

```sql
ALTER TABLE document_record
ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT FALSE;
```

After migration:

```sql
SELECT id, title, is_archived
FROM document_record
ORDER BY id;
-- id=1, id=2 both have is_archived = FALSE.

INSERT INTO document_record(id, title)
VALUES (3, 'Document written by old app');
-- Even though the old INSERT omits is_archived, DB applies DEFAULT FALSE.
```

**Why does this fit rollouts?** Old Java versions typically omit the new column from `INSERT`, so the database fills `FALSE`. New Java versions can read and write that column. The `NOT NULL` constraint ensures writers attempting to send `NULL` get an error instead of corrupting the data model.

However, at least four conditions must be checked:

1. `FALSE` is genuinely true for every historical row per business requirements.
2. Old `INSERT` statements specify an **explicit column list**; code using `INSERT ... VALUES (...)` without listing columns can break when the schema changes.
3. Queries/mappers do not depend on the column count or order of `SELECT *`.
4. No old reader performs whole-row `UPDATE` operations that accidentally write an object's default value back into the new column.

Even though adding a column with a non-volatile default on PostgreSQL 11+ can be very fast, `ALTER TABLE` still acquires a **DDL lock**, typically `ACCESS EXCLUSIVE` in this case. It can wait behind long transactions and block other operations while waiting/executing. "Fast default" **does not mean lock-free**.

### 3.1. Setting Lock Wait Limits

For environments under load, run the migration in a session with wait limits:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE document_record
ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT FALSE;

COMMIT;
```

These numbers are illustrative: choose based on SLOs, table size, traffic, and migration tools. If timed out, the migration fails and rolls back; do not retry indefinitely in a loop during peak hours. Monitor lock waits, long transactions, and test on a staging copy with near-production structure/load.

## 4. When Does PostgreSQL Have to Rewrite the Table?

PostgreSQL's **fast default** optimization from version 11 applies to **non-volatile** default expressions when adding a column; the default value can be stored in metadata and presented as the value of old rows. When the table is later rewritten for another reason, that logical value can be materialized into rows.

A **volatile** default expression, such as `clock_timestamp()`, may require per-row evaluation and cause a rewrite:

```sql
-- Should NOT be run casually on large tables.
ALTER TABLE audit_record
ADD COLUMN observed_at TIMESTAMPTZ
DEFAULT clock_timestamp();
```

This also raises a **semantic** problem: were all old rows really created at the moment of migration? If you want the original creation timestamp, backfill from reliable data/audit sources rather than using DDL execution time as historical event time.

| Factor | Risk |
| --- | --- |
| PostgreSQL prior to 11 | Modern default optimizations cannot be assumed to exist. |
| Volatile default or type change causing rewrite | High I/O, WAL spike, long locks, replication and storage impact. |
| Tables with billions of rows | Even scanning to verify `NOT NULL` or backfilling has significant cost. |
| Long-running transactions | DDL can get stuck waiting for a lock; subsequent requests queue behind it. |
| Business-incorrect default value | Fast DDL, yet post-migration data is semantically wrong. |

**Do not use "fast default" as an excuse to skip deployment planning.** Check the behavior of the exact PostgreSQL version and inspect locks, WAL/replica costs, rollback plans, and application compatibility.

## 5. Hard Case: The New Column Must Be Computed from Historical Data

Suppose a support system has a `support_ticket` table with `severity` (1 to 5), and the new version wants to add `priority_band`:

- `severity = 1` or `2` → `HIGH`.
- `severity = 3` → `MEDIUM`.
- `severity = 4` or `5` → `LOW`.

This is **assumed to be an approved business rule** for the example. If old data contains invalid `severity`, classify and fix it against an authoritative source first; do not guess.

```sql
CREATE TABLE support_ticket (
    id BIGINT PRIMARY KEY,
    severity SMALLINT NOT NULL CHECK (severity BETWEEN 1 AND 5),
    summary TEXT NOT NULL
);

INSERT INTO support_ticket(id, severity, summary)
VALUES
    (1001, 2, 'Login incident'),
    (1002, 3, 'Report not visible'),
    (1003, 5, 'Label update request');
```

Here you cannot pick `DEFAULT 'MEDIUM'` for all old rows: ticket 1001 must be `HIGH`, ticket 1003 must be `LOW`. If you only want to add the column with an `UNKNOWN` status carrying its own meaning, design handling rules for `UNKNOWN`; do not equate it with verified classification results.

The solution is phased rollout instead of immediately adding `NOT NULL DEFAULT 'MEDIUM'`.

## 6. The Expand → Backfill → Validate → Contract Pattern

### 6.1. Expand: Add a Backward-Compatible Column

```sql
ALTER TABLE support_ticket
ADD COLUMN priority_band TEXT;

ALTER TABLE support_ticket
ADD CONSTRAINT ck_ticket_priority_band_values
CHECK (priority_band IN ('HIGH', 'MEDIUM', 'LOW'))
NOT VALID;
```

`priority_band` starts nullable: old rows read `NULL`, and old application versions unaware of the new column can still create tickets before the tightening phase. `CHECK` allows `NULL` under SQL semantics, while **non-null** values outside the three options are rejected. Depending on PostgreSQL version/config, adding `NOT VALID` can avoid scanning all existing data when creating the constraint, though DDL still acquires locks and must be measured.

**Do not set `NOT NULL` too early.** While old writers still send only `severity`, they will produce rows with `priority_band = NULL` and fail if the column is required upfront.

### 6.2. Upgrade Application: Write Both Old and New Fields

During transition, **all new write paths** should compute `priority_band` from `severity` in the same transaction. A straightforward approach is computing on the server and passing both columns in the same `INSERT`/`UPDATE`.

```sql
INSERT INTO support_ticket(id, severity, priority_band, summary)
VALUES (1004, 1, 'HIGH', 'System inaccessible error');

UPDATE support_ticket
SET severity = 4,
    priority_band = 'LOW'
WHERE id = 1001;
```

Before allowing `severity` updates from APIs/workers, ensure all active application versions **enforce the same rule**. If an old instance modifies `severity` without updating a backfilled `priority_band`, data can drift even though both fields are `NOT NULL`.

In long-lived rollout environments, options include:

- Moving `priority_band` computation into a **shared DB mechanism** (such as a generated column when the rule strictly depends on `severity`, or a carefully designed/tested trigger), if all writers including legacy ones must stay consistent.
- Temporarily disallowing old writers from updating `severity` after cutover, or deploying the compatible version first before backfilling.
- With application-level dual-write, ensuring each update uses conditional/optimistic versioning in the same transaction and having drift reconciliation queries.

If `priority_band` can always be derived strictly from `severity`, consider **not storing two independent fields** and instead using a computed expression, view, or appropriate generated column. Storing redundant data increases drift risk and migration cost.

### 6.3. Backfill: Populate Legacy Data in Batches

If the table is large and storing both fields is a settled requirement, avoid a giant `UPDATE` holding locks for a long time. PostgreSQL allows selecting unbackfilled rows in batches:

```sql
-- Run in short transactions, looping until 0 rows are updated.
BEGIN;

WITH batch AS (
    SELECT id
    FROM support_ticket
    WHERE priority_band IS NULL
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE support_ticket AS t
SET priority_band = CASE
    WHEN t.severity IN (1, 2) THEN 'HIGH'
    WHEN t.severity = 3 THEN 'MEDIUM'
    WHEN t.severity IN (4, 5) THEN 'LOW'
    ELSE NULL
END
FROM batch
WHERE t.id = batch.id
  AND t.priority_band IS NULL
RETURNING t.id, t.priority_band;

COMMIT;
```

The SQL above illustrates **one batch**, not a forever-running single statement. An orchestrator (Java/migration job) loops with load limits, commits between batches, and records succeeded row counts, errors, and checkpoints. `SKIP LOCKED` helps multiple workers skip locked rows, yet persistently busy rows may remain unprocessed; a final **no-miss** sweep is needed once traffic stabilizes or writers are controlled.

The advantage of `WHERE priority_band IS NULL` is not overwriting a value updated by a new writer. However, it **does not completely solve** old writers changing `severity` after backfill, because `priority_band` is no longer null then. The write protocol in section 6.2 and subsequent invariant reconciliation must address that.

For datasets with `severity` outside 1–5 (from unvalidated legacy imports), `ELSE NULL` intentionally avoids fabricating a classification. The job should log unbackfillable rows for separate handling. In the illustrative schema, `CHECK` prevents that when data is valid; the scenario is noted as a reminder to inspect real sources.

### 6.4. Validate: Measure Completeness and Semantic Correctness

Once writers follow the new rule and batches finish:

```sql
-- Rows still missing classification:
SELECT COUNT(*) AS missing_priority_band
FROM support_ticket
WHERE priority_band IS NULL;

-- Rows inconsistent with the authoritative source rule:
SELECT COUNT(*) AS inconsistent_priority_band
FROM support_ticket
WHERE priority_band IS DISTINCT FROM
    CASE
        WHEN severity IN (1, 2) THEN 'HIGH'
        WHEN severity = 3 THEN 'MEDIUM'
        WHEN severity IN (4, 5) THEN 'LOW'
        ELSE NULL
    END;

-- Validate only the constraint added during the expand phase:
ALTER TABLE support_ticket
VALIDATE CONSTRAINT ck_ticket_priority_band_values;
```

**Both counts must be 0** before declaring data complete under this model. Explain how measurements work in a continuously writing system: separate `READ COMMITTED` queries can see different snapshots; if the same snapshot is needed as proof, use a transaction with an appropriate isolation level or a controlled cutover.

A validated `CHECK` only proves non-null values fall within the allowed set; it **does not prove** classification matches `severity`. Reconciliation queries comparing both columns remain necessary.

### 6.5. Contract: Tighten Only After Old Writers Stop

Once no old applications/jobs write without `priority_band` and reconciliation checks pass:

```sql
-- Depending on PostgreSQL version and lock plan,
-- a validated CHECK can be used to assist SET NOT NULL.
ALTER TABLE support_ticket
ADD CONSTRAINT ck_ticket_priority_band_present
CHECK (priority_band IS NOT NULL) NOT VALID;

ALTER TABLE support_ticket
VALIDATE CONSTRAINT ck_ticket_priority_band_present;

ALTER TABLE support_ticket
ALTER COLUMN priority_band SET NOT NULL;

-- Only after confirming NOT NULL is in effect,
-- the temporary constraint can be dropped if no longer needed:
ALTER TABLE support_ticket
DROP CONSTRAINT ck_ticket_priority_band_present;
```

In PostgreSQL versions supporting the optimization, a validated `CHECK` proving a column is non-null can allow `SET NOT NULL` to avoid rescanning the whole table. However, **each DDL statement still has lock requirements** and can wait on or impact traffic. Do not assume the optimization applies identically across all versions; test in the target environment.

If `priority_band` is a required field that **new applications must compute and send**, adding a DB `DEFAULT` is not strictly necessary. Keeping a `NOT NULL` column **without a default** helps catch new code that forgets to send data, rather than silently assigning an inaccurate label.

```mermaid
flowchart LR
    A["EXPAND<br/>ADD nullable column"] --> B["APP ROLLOUT<br/>New writers dual-write"]
    B --> C["BACKFILL<br/>Small transactions"]
    C --> D["VALIDATE<br/>Null count + invariant"]
    D --> E["CONTRACT<br/>NOT NULL, remove old path"]
    E --> F["MONITOR<br/>Drift + query latency"]
```

## 7. Why Is `SET DEFAULT` Not a Backfill?

Suppose initially a column was added without a default:

```sql
ALTER TABLE document_record
ADD COLUMN review_state TEXT;

-- Old rows have review_state = NULL.
```

Later the operations team decides to set a default for new records:

```sql
ALTER TABLE document_record
ALTER COLUMN review_state SET DEFAULT 'PENDING';
```

**Existing rows are not automatically changed** from `NULL` to `PENDING` just because of `SET DEFAULT`. New `INSERT` statements **omitting the column** will use `PENDING`, but historical data stays `NULL` until a backfill runs.

If business rules confirm all historical rows should be `PENDING`, perform a controlled backfill:

```sql
UPDATE document_record
SET review_state = 'PENDING'
WHERE review_state IS NULL;
```

On large tables, split into batches as in section 6 rather than running an unmeasured full-table `UPDATE`. If old rows already went through review in another system, `PENDING` would be **false information**: reconcile from the source system or keep `UNKNOWN`/`NULL` per the approved model.

**Note on changing defaults later:** a default is a rule **for new writes**, not an automatic pipeline that edits historical data. Distinguish when defaults are configured, when backfills run, and when `NOT NULL` is enforced.

## 8. Java, JDBC, and JPA: Do Not Let Defaults Conflict in Two Places

### 8.1. JDBC: Omitting a Column Differs from Passing `NULL`

Old Java code may continue writing:

```java
jdbc.update("""
    INSERT INTO document_record (id, title)
    VALUES (?, ?)
    """, id, title);
// DB automatically applies DEFAULT FALSE for is_archived.
```

However, new code explicitly passing `NULL` **will not trigger the default**:

```java
// Example error with a NOT NULL column:
jdbc.update("""
    INSERT INTO document_record (id, title, is_archived)
    VALUES (?, ?, ?)
    """, id, title, null);
```

With `PreparedStatement`, pick one clear approach: omit the column to use the DB default, pass a determined business value, or use the SQL keyword `DEFAULT` when appropriate. Do not expect the driver to convert `NULL` into the default.

### 8.2. JPA: Field Initializer Differs from DB Default

Example Hibernate/JPA entity for documents:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "document_record")
public class DocumentRecord {
    @Id
    private Long id;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "is_archived", nullable = false)
    private boolean archived = false;

    protected DocumentRecord() {}

    public DocumentRecord(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public boolean isArchived() {
        return archived;
    }

    public void archive() {
        archived = true;
    }
}
```

Here, `boolean archived = false` is a **Java object default**. The provider may generate an `INSERT` with an explicit `false` value without using SQL `DEFAULT`. A database default is still needed for other writers omitting the column, and a field initializer does not update old rows if the schema has not migrated.

Conversely, if `Boolean archived` is declared and left `null`, some JPA mappings may generate SQL passing explicit `NULL`, causing the `INSERT` to be rejected by `NOT NULL` even if the DB column has a default. Do not assume `@Column(nullable = false)` or `@Column(columnDefinition = "... DEFAULT ...")` automatically transforms object values at runtime; annotations/DDL generation do not replace schema migrations.

If configuring the ORM to intentionally omit the column from `INSERT` so the DB fills the default, understand how **generated values are synced back** into the managed entity (`refresh`/appropriate mapping) and test with the actual provider/version. Avoid relying on Hibernate-specific annotations without verifying the generated SQL.

### 8.3. Rollout with Both Old and New Entities

In an expand/backfill/contract strategy, the new Java app must **be able to read unbackfilled rows**. With a nullable column:

```java
// Transitional Java/JPA mapping:
@Column(name = "priority_band")
private String priorityBand; // Nullable during the expand phase.

public String effectiveBand() {
    if (priorityBand != null) {
        return priorityBand;
    }
    // Only apply this derivation when business rules are approved
    // and historical severity data is sufficiently reliable.
    return classify(severity);
}
```

Once backfill and `NOT NULL` are complete, mapping/validation can be switched to required in a subsequent compatible release. Avoid having Java automatically write a placeholder back into the DB before proving the old data actually belongs to that group.

**Reading does not imply writing:** the app may temporarily tolerate missing data when reading for compatibility, yet every new write path must enforce the authoritative source rules. With Spring Data JPA, dirty checking may write other changed fields too; inspect actual SQL and optimistic locking when multiple app versions operate on the same row.

## 9. Large Datasets, Locks, and Transactions in Migrations

A migration using a full-table `UPDATE` can generate heavy WAL, I/O pressure, bloat, replication lag, and long transactions. Completion time therefore depends not only on row count, but also on indexes, triggers, FKs, storage speed, and concurrent queries.

| Approach | Benefits | Risks / Conditions |
| --- | --- | --- |
| `ADD COLUMN ... DEFAULT constant NOT NULL` on PostgreSQL 11+ | Usually avoids full-table rewrite if default is non-volatile; fits historical data sharing one value | Still needs DDL lock; default must be business-accurate. |
| Nullable `ADD COLUMN` then batched backfill | Avoids massive update transaction; easier to throttle load and track progress | Must manage coexistence period and null values. |
| Single full-table `UPDATE` | Simple SQL; may suit small tables | Large transaction/lock/WAL; hard to pause or roll back on large tables. |
| `CHECK ... NOT VALID` then `VALIDATE CONSTRAINT` | Separates old-data verification from initial DDL | Constraint still affects new writes; validation lock/scan requires planning. |
| Generated column for purely derived data | Reduces dual-write drift risk | Depends on DB features/versions and storage/write cost; assess schema impact. |

**Each batch needs short transactions** and retry mechanisms for deadlocks/serialization failures when running alongside live workloads. Do not blindly retry a migration that timed out at commit without knowing whether it committed: check progress by keys/state and design idempotent backfill operations.

Lock wait timeouts and total DDL execution limits differ: `lock_timeout` bounds waiting to acquire a lock; `statement_timeout` bounds SQL statement execution under PostgreSQL rules. Both must fit operational policies rather than defaulting to the same value for every table.

## 10. Compatibility Testing and Post-Deployment Verification

### 10.1. Minimum Test Suite

| Scenario | Expectation |
| --- | --- |
| Historical rows before `ADD COLUMN ... DEFAULT FALSE` | Read as `FALSE` if the default is valid for old rows. |
| Old writer `INSERT` omitting new column | Works with DB default if designed that way. |
| Writer passing explicit `NULL` to `NOT NULL` column | Rejected; not auto-converted to default by DB. |
| `SET DEFAULT` on column with existing `NULL` rows | Existing `NULL` rows **stay null**. |
| Repeated backfill batch | Reruns do not alter properly backfilled rows or create fake data. |
| New writer writes during backfill | Not overwritten by backfill; no drift against source column. |
| Old writer changes `severity` | Strategy must keep `severity`/`priority_band` pair consistent. |
| Shut down old app then add `NOT NULL` | All remaining writers supply valid data; validation and constraint pass. |
| Migration times out waiting for lock | Rollback leaves no half-applied schema state; pipeline reports clearly. |
| Restore backup from pre-migration | App/schema compatible with restore point; plan exists to replay migrations in order. |

### 10.2. Authoritative Source Data Checks

For the document table, assuming old data was all unarchived:

```sql
SELECT COUNT(*) AS invalid_archived_flag
FROM document_record
WHERE is_archived IS NULL;
-- Must be 0 once NOT NULL is enforced.
```

For tickets:

```sql
SELECT
    COUNT(*) FILTER (WHERE priority_band IS NULL)
        AS missing_band,
    COUNT(*) FILTER (
        WHERE priority_band IS DISTINCT FROM
            CASE
                WHEN severity IN (1, 2) THEN 'HIGH'
                WHEN severity = 3 THEN 'MEDIUM'
                WHEN severity IN (4, 5) THEN 'LOW'
                ELSE NULL
            END
    ) AS inconsistent_band
FROM support_ticket;
```

A `0` in a single check does not prove future writers comply unless all write paths are controlled. Monitor post-rollout: null row counts, drift rates, lock waits, migration duration, replication lag, constraint errors, and retry frequency.

### 10.3. Testing Java Applications Across Versions

Test:

1. **Old schema + old app**: pre-change baseline.
2. **Expanded schema + old app**: old writers do not break when new columns appear.
3. **Expanded schema + new app**: reads unbackfilled rows, writes column pairs properly.
4. **Backfilled schema + both versions running**: verify no drift under concurrent updates.
5. **Contracted schema + new app only**: `NOT NULL` does not break valid write flows.

You do not need/should not require the new app to run on **unexpanded old schema** if the deployment plan mandates expand DDL always runs first. However, state that ordering constraint explicitly in the pipeline and rollback runbook.

## 11. Rollback, Forward-Fix, and Data Safety

**Application rollback** is not the same as **schema rollback**. In a phased deployment:

- After **expand**, the schema usually stays compatible with the old app, so code can roll back without `DROP COLUMN`.
- After **contract** requires the new field that old writers omit, rolling back code to the old release can cause write errors. Keep a clear rollback plan, such as maintaining a compatibility window before tightening the schema.
- Once the new column holds important business data, `DROP COLUMN` can destroy real data and should not be treated as an "automatic" rollback step.
- If a backfill produced wrong values, identify the accurate data source and write a verified **forward-fix**/corrective migration. Do not use defaults to blur distinct historical truths.
- Backups and restores must be tested: pre-migration snapshots lack the new column, and post-migration apps need matching schema versions or corresponding migration replay procedures.

Restrict DDL permissions and migration runners under least privilege, track schema change history with migration tools (such as Flyway/Liquibase if used by the project), review scripts, and define rollback plans **before release**. Do not use ORM auto-update in production to replace controlled migrations.

## 12. Practice Exercises

**Exercise A — Meaningful Default**

The `document_record` table has 100,000 historical rows, and archiving did not previously exist. Do the following:

1. Write an appropriate PostgreSQL `ALTER TABLE` adding `is_archived BOOLEAN NOT NULL DEFAULT FALSE`.
2. Explain the readable value on old rows and the behavior of old Java writers omitting the column.
3. Test inserting with `is_archived = NULL` and explain why the default does not replace `NULL`.
4. Measure lock wait and DDL duration; explain why fast default still needs a deployment plan.
5. Write a null-row check and a post-backup-restore test.

**Exercise B — Never Fabricate Historical Data**

The ticket system has `severity` 1–5. Add `priority_band` per the rules in section 5. Do the following:

1. Add the nullable column and valid-value constraint in the expand phase.
2. Design the new app version to write both `severity` and `priority_band`; point out the risk if old instances still alter `severity`.
3. Write a rerunnable backfill in batches of 1,000 rows/transaction, tracking progress and handling locked rows.
4. Write queries to count nulls and detect `priority_band` mismatches against `severity`.
5. Only when all remaining writers are compatible and data is verified, add `NOT NULL` via the contract process.
6. Prepare recovery actions if DDL hits lock timeout, backfill is interrupted, or application rollback is needed.

**Self-Check Questions**

1. How do `ALTER TABLE ... ADD COLUMN x BOOLEAN DEFAULT FALSE` and `ALTER TABLE ... ALTER COLUMN x SET DEFAULT FALSE` differ for **existing rows**?
2. Why does an `INSERT` explicitly passing `NULL` not use the column's default?
3. When is `DEFAULT FALSE` on a new column for historical data business-incorrect even though SQL succeeds?
4. Why is adding a non-volatile default on PostgreSQL 11+ usually faster than a volatile default on large tables?
5. Does fast default eliminate DDL lock requirements?
6. In multi-version rollouts, why must `NOT NULL` be delayed until old writers are upgraded?
7. Why is backfilling only `priority_band IS NULL` insufficient if old writers still update `severity`?
8. Does `@Column(nullable = false)` automatically update production schemas and old data?
9. How do JPA `flush`/`commit` relate to DB defaults and constraint errors?
10. Once meaningful data has been written to the new column, why is `DROP COLUMN` not a safe rollback strategy?

## Takeaways

**A default is not merely SQL syntax; it is a commitment to data meaning.** When adding a column with `DEFAULT`, PostgreSQL gives existing rows a corresponding logical value; when only calling `SET DEFAULT` on an existing column, historical data **is not automatically backfilled**. Any `INSERT` omitting the column can use the default, whereas explicit `NULL` is not automatically replaced by the default.

For new columns where one shared value is not accurate for all historical data, use **expand → upgrade writers → batched backfill → validate → contract**. Design transactions, control old/new writers, inspect PostgreSQL locks and performance, align JDBC/JPA mappings, reconcile invariants, and plan rollback paths before deploying. The ultimate goal is not just adding a column successfully, but **keeping old data accurate in meaning and allowing all Java versions to operate safely during schema evolution**.
