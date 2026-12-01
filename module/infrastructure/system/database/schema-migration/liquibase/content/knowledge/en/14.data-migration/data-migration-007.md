# Transforming and Backfilling Legacy Data Before Tightening Constraints

## 1. The Core Problem: New Schemas Must Accommodate Existing Data

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. The curriculum also covers verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In an active system, adding data constraints is not just running a DDL statement: **both legacy records and new records created during deployment must satisfy the new rules**.

Suppose the `customer_account` table previously had a string column `status_text` allowing `active`, `enabled`, `disabled`, `suspended`, empty strings, and `NULL`. The new version wants a `status_code` column holding strictly the three codes `ACTIVE`, `SUSPENDED`, and `PENDING`, disallowing `NULL`, and enforcing a foreign key to the `account_status_catalog` lookup table.

If you create the new column and immediately add `NOT NULL`, the migration fails because every legacy row has `status_code = NULL`. If you transform data using an unverified `UPDATE`, unexpected values can lose meaning or be misassigned. If you backfill and an older application instance keeps inserting rows without `status_code`, tightening the constraint later will still fail.

Therefore, the reliable order is:

```text
Profile legacy data + agree on business rules
                    |
                    v
EXPAND: add backward-compatible structures
                    |
                    v
Normalize and backfill data
                    |
                    v
VERIFY: reconcile and prevent new invalid writes
                    |
                    v
CONSTRAIN: add NOT NULL / FK / UNIQUE / CHECK
                    |
                    v
CONTRACT: deprecate and remove legacy structures when safe
```

This workflow is commonly called **expand–migrate–contract**. In practice, you may need to repeat backfilling and verification while writes continue, or split each phase across separate releases.

## 2. Distinguishing Transformation, Backfilling, and Constraint Tightening

These three groups of operations complement each other yet solve different problems:

| Category | Examples | What Must Be Proven Before Proceeding |
|---|---|---|
| Data transformation | `"enabled" → "ACTIVE"`, date strings to standard dates, text amounts to numeric | New representation preserves business meaning with zero data loss outside approved rules |
| Backfilling legacy data | Populating `status_code` on existing rows, creating status catalogs, adding reference keys | Zero unprocessed rows remain; newly arriving rows continue to be populated accurately |
| Constraint tightening | `NOT NULL`, `FOREIGN KEY`, `UNIQUE`, `CHECK` | All existing data satisfies the rule, and the application can maintain that invariant going forward |

**Schema migration** describes structural changes, while **data migration** describes changes to table values. A Liquibase changeset can contain both DDL and DML, but for risky steps, separating them makes verification, rollout timing, and root-cause analysis far clearer.

Every replacement rule must originate from business ownership. For instance, `NULL` might mean "undetermined," "in progress," or "legacy status unrecorded"; **never assume `NULL` automatically equals `PENDING`**. Throughout this lesson's example, assume the business team **approved** the rule `NULL`/empty string → `PENDING`. Without such approval, undetermined records must stay in an exception list or be quarantined for manual review.

## 3. Profile Legacy Data Before Writing Changesets

The first step is understanding actual data, rather than relying solely on column types and API docs. The queries below use PostgreSQL; function syntax and system catalogs may differ on other DBMSs.

### 3.1. Inventory Values and Anomalies

```sql
SELECT
    CASE
        WHEN status_text IS NULL THEN '<NULL>'
        WHEN btrim(status_text) = '' THEN '<BLANK>'
        ELSE lower(btrim(status_text))
    END AS normalized_legacy_status,
    COUNT(*) AS row_count
FROM customer_account
GROUP BY 1
ORDER BY row_count DESC;
```

This query surfaces unanticipated cases such as `"waiting"` or `"terminated"`. Also inspect data across time ranges, business regions, or customer segments so you do not dismiss a rare valid value as garbage and overwrite it with a default.

### 3.2. Publish the Approved Mapping Table

In this example, the approved transformation rules are:

| Legacy `status_text` after trim/lowercase | New `status_code` | Rationale |
|---|---|---|
| `active`, `enabled` | `ACTIVE` | Both represent an active account |
| `suspended`, `disabled` | `SUSPENDED` | Both represent a suspended account |
| `NULL` or empty string | `PENDING` | Confirmed business decision |
| Any other value | Do not auto-convert | Must investigate or remediate source data |

A **many-to-one** mapping can discard distinctions from the original data: once only `ACTIVE` remains, you can no longer tell whether a row originally held `active` or `enabled`. This is why data rollbacks can be **irreversible**, even when the old schema still exists.

### 3.3. Count Rows That Cannot Be Converted by Rule

```sql
SELECT COUNT(*) AS unmapped_rows
FROM customer_account
WHERE status_text IS NOT NULL
  AND btrim(status_text) <> ''
  AND lower(btrim(status_text)) NOT IN
      ('active', 'enabled', 'suspended', 'disabled');
```

Expect `unmapped_rows = 0` before automated backfilling. If non-zero, remediate the data via a traceable change or an exception-approval process. Never put `ELSE 'PENDING'` for unknown values just to make the migration pass.

Beyond column values, inspect row counts, write rates, indexes, foreign keys, defaults, triggers, and data jobs, as they affect locking, runtime, and deployability.

## 4. Define Verifiable Invariants

A safe migration declares its **invariants** before rollout. For our example:

1. Every row in `customer_account` has `status_code` in `ACTIVE`, `SUSPENDED`, or `PENDING`.
2. Every `status_code` exists in `account_status_catalog.code`.
3. After backfilling, zero rows have `status_code IS NULL`.
4. New values match the approved legacy mapping rules at conversion time.
5. Application transactions creating/updating accounts do not introduce new invariant violations.
6. No records outside the migration scope are lost or erroneously modified.
7. Across every environment, Liquibase consistently identifies changesets by `id`, `author`, and changelog path.

You do not need to cram every invariant into Liquibase `preConditions`. Some can be measured via post-check queries, business tests, or application monitoring. However, conditions that **must hold before adding constraints** should have explicit gates that halt safely on failure.

## 5. EXPAND Phase: Prepare Structures Without Breaking Legacy Apps

Suppose `customer_account` currently has primary key `id` and column `status_text`, without `status_code`. First create the status catalog table, load reference data, and add the new column **allowing NULL**.

### 5.1. Create the Catalog and Reference Data

YAML changelog example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-create-account-status-catalog
      author: migration-team
      changes:
        - createTable:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  type: varchar(20)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: varchar(100)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: account_status_catalog

  - changeSet:
      id: 20261119-02-seed-account-status-catalog
      author: migration-team
      changes:
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: ACTIVE
              - column:
                  name: display_name
                  value: Active
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: SUSPENDED
              - column:
                  name: display_name
                  value: Suspended
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: PENDING
              - column:
                  name: display_name
                  value: Pending
      rollback:
        - delete:
            tableName: account_status_catalog
            where: "code IN ('ACTIVE', 'SUSPENDED', 'PENDING')"
```

The catalog entries `ACTIVE`/`SUSPENDED`/`PENDING` are **required reference data**, not test fixtures. They must appear in every environment running this schema, including production.

Rolling back reference data is only safe while no other tables reference those rows and no subsequent data relies on them. Once foreign keys and live business rows exist, you cannot arbitrarily delete these three codes just to roll back a changeset.

### 5.2. Add the New Nullable Column

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-add-status-code
      author: migration-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: status_code
                  type: varchar(20)
      rollback:
        - dropColumn:
            tableName: customer_account
            columnName: status_code
```

Do not add `NOT NULL` in this same step: legacy rows lack values. Do not prematurely drop `status_text` either: older application versions may still read and write it during a rolling deployment.

To set a default for **new** records, Liquibase supports `addDefaultValue`. However, a schema default does not prove legacy data was assigned accurate business values, and how defaults interact with existing rows depends on the DBMS and DDL implementation. Never use defaults to mask undetermined historical statuses.

## 6. MIGRATE Phase: Checked Backfill and Exception Handling

Backfilling populates the new structure from existing data. For small tables and controlled deployment windows, it may run via a changeset containing `sql`. For large tables, batch it (Section 10).

### 6.1. Block Unmapped Data Before Updating

PostgreSQL example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-04-backfill-status-code
      author: migration-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer_account
        - columnExists:
            tableName: customer_account
            columnName: status_code
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account
              WHERE status_code IS NULL
                AND status_text IS NOT NULL
                AND btrim(status_text) <> ''
                AND lower(btrim(status_text)) NOT IN
                    ('active', 'enabled', 'suspended', 'disabled')
      changes:
        - sql:
            sql: |
              UPDATE customer_account
              SET status_code =
                  CASE
                      WHEN status_text IS NULL
                        OR btrim(status_text) = ''
                        THEN 'PENDING'
                      WHEN lower(btrim(status_text)) IN
                           ('active', 'enabled')
                        THEN 'ACTIVE'
                      WHEN lower(btrim(status_text)) IN
                           ('suspended', 'disabled')
                        THEN 'SUSPENDED'
                  END
              WHERE status_code IS NULL;
```

**Technical decisions to understand:**

- `dbms: postgresql` explicitly notes that this example uses `btrim` and PostgreSQL SQL choices; when supporting multiple DBMSs, write and test corresponding SQL.
- `sqlCheck` returns the count of rows outside the mapping table; `expectedResult: "0"` blocks the migration if unclassifiable data remains.
- `onFail: HALT` stops intentionally. Never replace it with `MARK_RAN`, because marking the changeset complete while data remains unpopulated diverges history from actual state.
- `WHERE status_code IS NULL` limits overwriting previously populated values. However, it is **not sufficient** to handle all source changes or concurrent writes.
- If weird legacy values exist on rows that already have `status_code`, this precondition does not necessarily halt; reconcile the full table after backfill and investigate discrepancies.

With a many-to-one transformation, you cannot write a rollback to accurately restore `active` versus `enabled` once the old column is dropped. Accordingly, the example above **does not declare fake rollback SQL** for the data operation. Before permitting automatic rollback through this changeset, have an approved snapshot/restore plan or a verified compensating migration.

### 6.2. Why Not Assign a Default for Invalid Values?

Consider a record with `status_text = 'closed'`. If logic used `ELSE 'PENDING'`, it could turn a closed account into an account pending activation, violating business logic and even affecting access permissions.

The proper workflow is logging the count and affected IDs, classifying anomalies, obtaining business decisions, and applying a separate reviewable change. When remediating many historical values, build a version-controlled mapping table or use `loadData`/`loadUpdateData` with a well-sourced CSV—paying attention to encoding, delimiters, types, and matching keys.

## 7. VERIFY Phase: Verify Data Before Tightening Constraints

After backfilling, do not treat "changeset executed" as sufficient proof. Measure live state.

### 7.1. No Remaining NULLs or Uncataloged Codes

```sql
SELECT COUNT(*) AS unresolved_count
FROM customer_account c
WHERE c.status_code IS NULL
   OR NOT EXISTS (
       SELECT 1
       FROM account_status_catalog s
       WHERE s.code = c.status_code
   );
```

Expect `unresolved_count = 0`. This query catches both `NULL`s and codes absent from the catalog, matching the two constraints about to be added.

### 7.2. Reconcile Against Legacy Mapping Rules

In PostgreSQL, inspect rows that still carry `status_text`:

```sql
SELECT COUNT(*) AS mismatch_count
FROM customer_account c
WHERE c.status_code IS DISTINCT FROM
    CASE
        WHEN c.status_text IS NULL
          OR btrim(c.status_text) = ''
          THEN 'PENDING'
        WHEN lower(btrim(c.status_text)) IN ('active', 'enabled')
          THEN 'ACTIVE'
        WHEN lower(btrim(c.status_text)) IN ('suspended', 'disabled')
          THEN 'SUSPENDED'
    END;
```

Expect `mismatch_count = 0` **if** the application still maintains `status_text` with identical semantics and no unclassified source records exist. Once the system switches to `status_code` as the primary source of truth, the legacy column may stop receiving updates; at that point, this comparison can no longer serve as an absolute check. Clearly define snapshot cutoffs, sync rules, and acceptable exceptions.

Inspect post-migration distribution:

```sql
SELECT status_code, COUNT(*) AS row_count
FROM customer_account
GROUP BY status_code
ORDER BY status_code;
```

Compare pre/post counts, boundary samples, and business invariants. For financial or identity data, reconciliation must also cover monetary totals, record counts, logical keys, and any fields susceptible to precision or information loss.

### 7.3. Verify Applications Still Creating New Data

Seeing `unresolved_count = 0` at 10:00 does not guarantee it remains 0 at 10:05. If an older application instance keeps inserting rows without `status_code`, NULLs will reappear. Control writers via one or more measures:

1. Deploy a transitional application writing both `status_text` and `status_code` within an appropriate transaction.
2. Re-backfill records created before cutover, with checkpointing and reconciliation.
3. Briefly restrict writes at constraint-tightening time if the system allows.
4. Use database-level synchronization only when truly necessary, testing triggers and operational lifecycles thoroughly.
5. Add constraints only when running application versions are compatible.

A data-checking precondition and a DDL statement do not automatically create a "concurrent-write-free window." Atomicity and locking depend on the DBMS, isolation level, and changeset transaction boundaries.

## 8. CONSTRAIN Phase: Add NOT NULL and Foreign Keys Only After Data Is Clean

Once reconciled and writers are controlled, tighten constraints.

### 8.1. Enforce NOT NULL with a Verification Gate

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-05-require-status-code
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account
              WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer_account
            columnName: status_code
            columnDataType: varchar(20)
      rollback:
        - dropNotNullConstraint:
            tableName: customer_account
            columnName: status_code
            columnDataType: varchar(20)
```

Preconditions reduce the risk of proceeding erroneously, while the database constraint itself enforces `NOT NULL` on all future writes. Before applying to a large table, inspect generated SQL, validation runtime, and DBMS lock behavior.

### 8.2. Add a Foreign Key to Protect Valid Values

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-06-add-status-reference
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account c
              WHERE c.status_code IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1
                    FROM account_status_catalog s
                    WHERE s.code = c.status_code
                )
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_customer_account_status
            baseTableName: customer_account
            baseColumnNames: status_code
            referencedTableName: account_status_catalog
            referencedColumnNames: code
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: customer_account
            constraintName: fk_customer_account_status
```

A foreign key guarantees every status code exists in the catalog; it does **not** disallow NULL by itself, so both `NOT NULL` and FK are required as specified. Ensure referencing and referenced column types match, the catalog has an index/key on the target column, and `ON UPDATE`/`ON DELETE` policies fit business rules.

Splitting into separate changesets clarifies which step failed. However, never change `id`/`author` or content of an already-run changeset for a "quick fix" in production: Liquibase relies on identity and checksums to track history. Post-deploy fixes normally require a new changeset.

### 8.3. Should You Also Add a CHECK Constraint?

If an FK already constrains `status_code` to the catalog table, a CHECK like `status_code IN ('ACTIVE','SUSPENDED','PENDING')` duplicates the same goal and adds friction when adding new statuses. Use an FK when the allowed set is evolving reference data; use CHECK when rules are simple, static, and aligned with the design. Some systems may legitimately combine both for distinct invariants, but avoid adding redundant constraints without reason.

## 9. Other Constraints Also Require Backfilling and Data Cleansing

### 9.1. UNIQUE: Deduplicate Data First

Suppose email must be unique after normalization. Before creating a unique constraint, check duplicates under business rules:

```sql
SELECT lower(btrim(email)) AS normalized_email,
       COUNT(*) AS occurrences
FROM customer_account
WHERE email IS NOT NULL
  AND btrim(email) <> ''
GROUP BY lower(btrim(email))
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
```

Never blindly delete "duplicate" rows, because each row may own orders, permissions, or history. Identify the surviving master record, merge strategy, referencing foreign keys, and retain an ID mapping for reconciliation.

**Note:** a plain `UNIQUE(email)` constraint does not necessarily match uniqueness under `lower(btrim(email))`. If business rules require case-insensitive uniqueness, you may need a normalized email column or a DBMS-specific functional index/collation, alongside updating the application to maintain normalization. Verify NULL rules and collation for your DBMS.

Once data satisfies the target constraint, Liquibase supports `addUniqueConstraint` where appropriate. Never add it before duplicate analysis.

### 9.2. CHECK: Validate Legacy Values and NULL Semantics

For example, `amount >= 0` requires checking for negative amounts and NULLs. In SQL, `CHECK (amount >= 0)` permits NULL because the predicate evaluates to UNKNOWN; if NULL must be forbidden, add `NOT NULL` separately. Check live data and confirm whether negative refunds are valid before tightening the constraint.

### 9.3. NOT NULL: A Default Does Not Equal Valid Backfilling

Adding a `DEFAULT` to a column helps new INSERTs that omit the field, but does not replace checking legacy data. Liquibase offers options like `defaultNullValue` on `addNotNullConstraint` where supported; if used, understand it replaces NULLs with a single static value. For business data, prefer explicit transformation and reconciliation over auto-assigning a status that loses meaning.

### 9.4. Foreign Keys: Detect Orphan Records

Before adding an FK on `orders.customer_id`, find rows whose referenced key does not exist. Never bulk-replace them with a dummy "unknown customer" ID without an explicit decision covering data modeling, privacy, and business reporting.

```sql
SELECT COUNT(*) AS orphan_orders
FROM orders o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customer_account c
      WHERE c.id = o.customer_id
  );
```

Orphan records must be resolved traceably: restore valid parent records, correct foreign keys, quarantine to an exception queue, or remediate per business policy.

## 10. Backfilling Large Tables: Batching, Concurrency Control, and Resumability

A full-table `UPDATE` can create long transactions, generate heavy WAL/redo, hold locks, spike I/O, or cause replication lag. At large scale, you typically need an observable, checkpointed backfill job.

Illustrative ID-based batching concept in PostgreSQL:

```sql
UPDATE customer_account
SET status_code =
    CASE
        WHEN status_text IS NULL
          OR btrim(status_text) = '' THEN 'PENDING'
        WHEN lower(btrim(status_text)) IN
             ('active', 'enabled') THEN 'ACTIVE'
        WHEN lower(btrim(status_text)) IN
             ('suspended', 'disabled') THEN 'SUSPENDED'
    END
WHERE id >= :batch_start
  AND id < :batch_end
  AND status_code IS NULL;
```

`:batch_start` and `:batch_end` are illustrative parameters supplied by the backfill job, **not a standalone runnable SQL script**. Check each batch for unmapped values and log ID bounds, updated row counts, runtime, and reconciliation outcomes. Do not rely solely on UPDATE row counts, as some rows may already have been populated via dual-write.

A backfill workflow might:

1. Record the active schema version and mapping rules.
2. Select a batch using stable ID bounds or time boundaries.
3. Inspect and classify invalid rows within the batch.
4. Update rows lacking target values per approved rules.
5. Commit the batch, save the checkpoint, and record processed counts.
6. Continue until complete, then sweep newly created rows.
7. Run full-table reconciliation or reconcile against a trusted snapshot.
8. Add constraints only once writers are compatible and zero invalid rows remain.

If the backfill runs **outside** Liquibase (e.g., an application batch job), add a pipeline verification step before allowing constraint-tightening changesets to run. Never mark a Liquibase changeset "ran" while the batch job is incomplete. If splitting a backfill across multiple changesets, design stable identifiers, ordering, transactions, and resumability carefully; avoid creating endless changesets as a substitute for proper checkpointing.

### 10.1. Idempotency Alone Does Not Solve Every Error

`WHERE status_code IS NULL` keeps re-runs from overwriting populated values. However, if a partial batch or buggy app wrote an incorrect `status_code`, re-running will skip that bad row. Therefore, perform **post-migration correctness verification**, rather than merely confirming the command re-runs without throwing errors.

### 10.2. Preventing Race Conditions Between Checks and Constraints

One `SELECT COUNT(*) = 0` check does not prevent concurrent INSERT/UPDATEs from writing NULL immediately afterward. The final DDL constraint can still fail or block older app instances. Mitigations include upgrading all writers, dual-writing inside the same transaction, using intermediate constraints when supported by the DBMS, and scheduling maintenance windows at cutover. Test concurrent writes and lock modes instead of relying on assumptions.

## 11. PostgreSQL: Phased Constraint Addition and Validation

In PostgreSQL, certain constraints support `NOT VALID` and `VALIDATE CONSTRAINT`, useful when you want to **enforce compliance on new rows** while validating legacy data separately. This is a **conditional alternative**, not a universal recipe for every DBMS or a direct replacement for the `addNotNullConstraint`/FK changesets in Section 8.

### 11.1. CHECK to Prepare for NOT NULL

```sql
ALTER TABLE customer_account
ADD CONSTRAINT ck_customer_status_code_present
CHECK (status_code IS NOT NULL) NOT VALID;

ALTER TABLE customer_account
VALIDATE CONSTRAINT ck_customer_status_code_present;

ALTER TABLE customer_account
ALTER COLUMN status_code SET NOT NULL;
```

In PostgreSQL, a `NOT VALID` CHECK enforces the rule on newly inserted or updated rows right away without scanning existing rows at creation time. `VALIDATE CONSTRAINT` scans legacy rows; if any NULL exists, validation fails and data must be fixed before retrying. On supported PostgreSQL versions, a validated CHECK can allow `SET NOT NULL` to skip re-scanning the table, though you must not assume the entire sequence is lock-free. Each ALTER still acquires locks; test under your target version and load.

After applying `NOT NULL`, consider dropping the intermediate CHECK if it only duplicates the same rule and has no dependencies. Plan this cleanup as an explicit changeset when running through Liquibase.

### 11.2. Phased Foreign Key

```sql
ALTER TABLE customer_account
ADD CONSTRAINT fk_customer_account_status
FOREIGN KEY (status_code)
REFERENCES account_status_catalog(code)
NOT VALID;

ALTER TABLE customer_account
VALIDATE CONSTRAINT fk_customer_account_status;
```

PostgreSQL's `NOT VALID` avoids scanning all legacy rows immediately upon FK creation while still checking new writes within DBMS rules. Once the backfill satisfies requirements, `VALIDATE CONSTRAINT` verifies existing data. Separate, test, and monitor these commands for lock behavior on a real database.

When using this custom SQL in Liquibase, place it in a changeset with `dbms: postgresql`, keep SQL explicit, and do not combine it with standard FK changesets that might create the same constraint twice. For Oracle, SQL Server, MySQL, or other DBMSs, research their native equivalents rather than copying `NOT VALID`.

## 12. Rollback and Recovery: Data Can Be Irreversible

Rolling back a data migration differs from rolling back a simple structural change. In our example, `enabled → ACTIVE` and `active → ACTIVE` are many-to-one. Once `status_text` is dropped, you cannot infer the original legacy string from `status_code` alone.

### 12.1. Per-Phase Rollback Analysis

| Phase | What Can Rollback Do? | Risks |
|---|---|---|
| Create catalog table | Drop table if no dependencies or critical data exist | FKs or apps may already use the data |
| Add nullable column | Drop column while not yet primary data source | Loses new writes if apps already write to it |
| Backfill | Restore from legacy source, snapshot, or verified compensating migration | Loss of legacy distinctions, concurrent writes, irreversible transforms |
| Add NOT NULL/FK | Drop constraint with an operational plan | Legacy apps may resume writing invalid data |
| Drop old column | Values can only be restored from backups/snapshots or retained sources | Simply running ADD COLUMN cannot recover lost data |

If a SQL changeset lacks a safe rollback, never invent `UPDATE ... SET status_code = NULL` to undo the entire backfill: it can erase valid values written by the application afterward. Instead, define explicit data scopes, snapshots, recovery procedures, or conditional compensating changesets.

### 12.2. Forward Fix Is Sometimes Safer Than Data Rollback

Once new app versions have written live data and downstream systems consume the new codes, rolling back all data to legacy state may no longer be viable. In that case, use a **forward fix**: add a new changeset to correct bad records, extend mappings, or adjust constraints per business changes. Base this decision on data impact, application state, and approved recovery plans.

Never delete `DATABASECHANGELOG` rows, run `clearCheckSums`, or mark `MARK_RAN` to work around data conversion errors. `DATABASECHANGELOG` records execution history; editing metadata does not undo applied SQL and can leave data, schema, and history out of sync.

## 13. Design Verifiable Preconditions Rather Than Hiding Errors

Changeset-level preconditions are powerful when choosing the right checks:

| Condition | Example Goal | Recommended On-Fail Behavior |
|---|---|---|
| `tableExists` | Source or catalog table already exists | `HALT` to investigate root cause |
| `columnExists` | Legacy and new columns exist at expected phase | `HALT` if prerequisite migration is missing |
| `sqlCheck` counting unmapped rows | Invalid row count equals 0 | `HALT` and generate remediation list |
| `sqlCheck` counting NULLs | Zero un-backfilled rows remain | `HALT` before `NOT NULL` |
| `sqlCheck` counting orphans | Every FK value matches a parent row | `HALT` before FK |
| `sqlCheck` checking duplicates | Zero duplicate keys under unique rules | `HALT` before UNIQUE |

`onFail` handles failed assertions; `onError` handles errors evaluating the check. `WARN` only logs a warning, `CONTINUE` skips the changeset on this run, and `MARK_RAN` marks it executed without running changes per Liquibase semantics. For data checks directly governing constraint validity, `HALT` is normally safest because it forces fixing the root cause.

Preconditions do not replace continuous data quality checks. On huge datasets, repeated `COUNT(*)` queries take time; choose appropriate indexes, statistics methods, checkpoints, and operational gates, while still keeping a final verification before enabling constraints.

## 14. Changelog Structure and Environment Coordination

An easily controlled migration layout:

```text
db/changelog/
├── db.changelog-master.yaml
├── changes/
│   ├── 001-create-status-catalog.yaml
│   ├── 002-seed-reference-status.yaml
│   ├── 003-add-status-code.yaml
│   ├── 004-backfill-status-code.yaml
│   ├── 005-require-status-code.yaml
│   └── 006-add-status-fk.yaml
└── sql/
    └── status-backfill-postgresql.sql
```

The root changelog includes steps in dependency order:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-status-catalog.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-seed-reference-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-status-code.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-backfill-status-code.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/005-require-status-code.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/006-add-status-fk.yaml
      relativeToChangelogFile: true
```

This tree illustrates **logical order**, not a requirement to run all six steps in a single deployment. When the application needs transitional releases, split across releases and gate when the next step unlocks. Add constraints only once data and writers are proven compliant.

**Path note:** Liquibase identifies changesets by `id`, `author`, and logical changelog path. Moving already-run files alters `DATABASECHANGELOG.FILENAME`, risking Liquibase treating them as new changesets. Keep identities stable, use `logicalFilePath` appropriately when needed, and verify across all environments before restructuring files.

### 14.1. Environments with Divergent History

Development often has clean or sparse data; production carries years of real records. A precondition may pass in staging yet fail in production. Never conclude "passes in test" means every legacy value has been accounted for.

Contexts/labels select changesets by environment or release stage, but should never be used to **skip** mandatory production backfills. When multiple environments share the same target schema, reference changes and required backfills should follow a consistent deployment history; keep test data separate.

## 15. Spring Boot and CI/CD: Deploying Data Changes Across Releases

Spring Boot commonly configures Liquibase via:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

When executing expand–migrate–contract, coordinate changelogs with code releases:

1. **Release A:** add nullable `status_code` and the catalog table without breaking `status_text` mapping.
2. **Release B:** deploy transitional application code. On account create/update, write `status_code` per approved rules; while legacy consumers remain, maintain required legacy data.
3. **Backfill:** update legacy rows via batches or appropriate changesets, reconcile, and monitor.
4. **Release C:** application relies only on canonical data while remaining tolerant of transitional state until constraints tighten.
5. **Constraint migration:** add `NOT NULL`, FK, and other constraints once verified.
6. **Release D:** drop the old column once zero consumers remain and recovery plans are ready.

When multiple instances boot concurrently, Liquibase uses `DATABASECHANGELOGLOCK` to serialize migrations, yet that lock **does not** synchronize dual-write logic across application instances. A dedicated CI/CD migration job typically provides clearer control over DDL/DML timing; if the app also runs Liquibase at startup, establish a unified migration ownership strategy.

### 15.1. Pipeline Verification Gates

The pipeline should follow this sequence:

1. Review changelog changes, data mappings, and schema/consumer impacts.
2. Verify root changelog, Liquibase version, DBMS, credentials, and contexts/labels.
3. Run `liquibase validate` to check changelog structure.
4. Run `liquibase status --verbose` to inspect pending changesets.
5. Run `liquibase update-sql` to review generated SQL.
6. Run the migration on a test database with representative data, measure locks/runtime, and reconcile.
7. Verify invariants via SQL, recording invalid/NULL/orphan/duplicate counts.
8. Run `liquibase update` on the target environment only with verified config and an appropriate rollback/recovery plan.
9. Post-verify `DATABASECHANGELOG`, row counts, business outcomes, and application error rates.
10. Never deploy the contract step while instances, jobs, or APIs still depend on the legacy representation.

The commands below are illustrative; supply proper URL, username, secrets, and changelog before executing:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
```

`validate` cannot check all runtime data values; `update-sql` only generates planned SQL without scanning all legacy rows. Combine these checks with real data testing and staged migration observation.

## 16. Errors and Diagnostics

| Symptom | Common Cause | Priority Action |
|---|---|---|
| `addNotNullConstraint` fails | Legacy NULL rows remain or old writers keep inserting NULL | Count NULLs, re-backfill, and control writers before tightening |
| `addForeignKeyConstraint` fails | Codes absent from catalog or incompatible column types | Query orphans, fix mappings/lookups, check types and constraints |
| `addUniqueConstraint` fails | Duplicate rows after trim/lowercase or unexpected collation | Verify uniqueness rules and resolve duplicates traceably |
| Backfill finished yet new rows lack codes | App lacks dual-write or sync job failed | Fix write path, add monitoring, run sweep backfill |
| Precondition HALTs despite earlier migration | Unmapped data remains or environment history differs | Inspect counts, offending IDs, and writes occurring after prior check |
| Data converted to wrong status | Default `ELSE` rule or unapproved mapping | Halt rollout; reconcile against source/snapshot and issue compensating migration |
| Rollback fails to restore original values | Many-to-one mapping or legacy column already dropped | Use backups, snapshots, or recovery procedures; never guess reverse casts |
| Migration on large table runs very slowly | Full-table UPDATE, long transaction, locks, or concurrent writes | Batch, checkpoint, measure load, and coordinate timing |
| Staging passes yet production fails | Data drift, concurrent writes, different DBMS/version or config | Re-verify invariants directly on the target database |
| Old changeset treated as new | Changed `id`, `author`, or changelog path | Inspect `DATABASECHANGELOG`; restore proper logical identity |

An effective diagnostic mindset always asks: **Which legacy data remains unprocessed? Which invariant failed? Which writer is writing bad values? Which constraints are active? What has Liquibase history recorded?** Never tidy up history manually or weaken safety checks to push past errors.

## 17. End-to-End Lab

**Problem:** A test PostgreSQL database has table `customer_account(id, status_text)`. Data includes `active`, `enabled`, `disabled`, `suspended`, `NULL`, empty strings, and an unexpected value `closed`. Business wants `status_code` with `ACTIVE`, `SUSPENDED`, `PENDING` constrained to a catalog table.

Execute in order:

1. Write a distribution query on `status_text` and detect `closed` as unmapped data.
2. Do not convert `closed` into `PENDING`; confirm the rule with business owners or isolate it as an exception.
3. Create `account_status_catalog` and seed reference data.
4. Add nullable `status_code`, without applying `NOT NULL`/FK yet.
5. Write a backfill changeset with `sqlCheck expectedResult: "0"` for unmapped records, `onFail: HALT`, and `dbms: postgresql`.
6. Run `validate`, `status --verbose`, and `update-sql` against a database clone to inspect impact.
7. Execute the migration in the test environment and verify NULL counts, orphan codes, mappings, and total rows.
8. Simulate an old writer inserting a new row without `status_code`; explain why a transitional application release or write guard is required.
9. Once data and writers comply, add `NOT NULL` and FK in separate changesets and verify on PostgreSQL.
10. Plan rollback before and after dropping the legacy column; identify what information cannot be recovered without a snapshot.
11. Compare direct ALTER versus PostgreSQL `NOT VALID`/`VALIDATE CONSTRAINT` on a large table.

**Completion criteria:** zero unmapped records remain, no meaning-destroying default was forced, new constraints enforce exact invariants, the application keeps writing valid data, and pre/post verification evidence exists alongside a realistic recovery plan.

## 18. Pre-Constraint Checklist

- [ ] Defined exact invariants and business meanings of all default values.
- [ ] Profiled legacy values, NULLs, empty strings, invalid codes, duplicates, and orphans.
- [ ] Approved mapping table; unknown values are not arbitrarily assigned a code.
- [ ] Added new structures backward-compatibly with legacy app versions.
- [ ] Loaded and verified mandatory reference data.
- [ ] Backfill includes preconditions, clear UPDATE bounds, and retry/checkpoint strategy.
- [ ] Reconciled row counts, status codes, NULLs, and reference keys after backfill.
- [ ] Application writers are compatible; no code paths write invalid data.
- [ ] New constraints ordered properly: clean data first, constraints second.
- [ ] Evaluated UNIQUE/CHECK/FK/NOT NULL against real semantics and target DBMS.
- [ ] Planned locking, runtime, and batching for large tables.
- [ ] Changesets have stable identities and deployed history is never edited.
- [ ] `validate`, `status`, and `update-sql` use the exact same config as `update`.
- [ ] Prepared rollback/forward-fix/backup plans, explicitly noting irreversible transforms.
- [ ] Post-verified `DATABASECHANGELOG`, constraints, and business outcomes on target DB.
- [ ] Legacy structures dropped only after zero consumers remain and recovery readiness is met.

**Conclusion:** to tighten constraints safely, first **transform legacy data into valid business-compliant values, backfill all missing entries, and prevent new invalid data from arriving**. Liquibase supplies changesets, preconditions, execution ordering, history, and verification commands; defining accurate mappings, reconciling data, controlling concurrent writes, and preparing recovery remain engineering responsibilities. Separating expand, backfill, verify, constrain, and contract into clear phases makes deployments far easier to control—especially when schemas serve live applications continuously.
