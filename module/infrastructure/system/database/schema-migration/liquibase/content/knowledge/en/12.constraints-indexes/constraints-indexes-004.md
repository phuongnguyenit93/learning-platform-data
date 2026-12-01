# Unique Constraints and Duplicate Data in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes with Liquibase using **changelogs, changesets, preconditions, checksums, and deployment history**; while practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. One of the schema changes requiring the utmost care is adding a **UNIQUE** constraint to a table that already contains data: the statement may fail due to duplicate values, or enforce a uniqueness rule that does not match business requirements.

This lesson belongs to the **Constraints and Indexes** section, focusing on understanding uniqueness, identifying and handling duplicate records, expressing constraints in Liquibase, as well as deploying safely while the application is still writing data. The primary examples use YAML changelogs and PostgreSQL; differences across DBMSs are noted explicitly to avoid mechanical application.

## 1. What Does Uniqueness Actually Protect?

A unique constraint requires the database to reject any two rows sharing the same key value combination under the DBMS's comparison rules. It protects a **data invariant** even when multiple application instances, import jobs, or scripts write concurrently.

For example, a multi-tenant system stores members in the `app_member` table:

| id | tenant_id | email | deleted_at |
|---:|---:|---|---|
| 101 | 10 | `an@example.com` | `NULL` |
| 102 | 10 | `binh@example.com` | `NULL` |
| 103 | 11 | `an@example.com` | `NULL` |

If the business requires email to be unique only **within each tenant**, then the combination `(tenant_id, email)` must be unique; two different tenants are still allowed to have the same email. Conversely, placing `UNIQUE(email)` enforces uniqueness across the entire table and can block a valid scenario.

Distinguish clearly:

| Mechanism | Primary Role | Key Notes |
|---|---|---|
| **Primary key** | Identifies rows; combines uniqueness with non-`NULL` | A table typically has one primary key, which may consist of multiple columns |
| **Unique constraint** | Prevents duplicate values in a column or column combination | Behavior with `NULL`, collation, and data types varies by DBMS |
| **Unique index** | Can also enforce uniqueness and accelerate queries | Not completely identical to a unique constraint across all DBMSs; expression/conditional index support depends on the engine |
| **Application-level check** | Fast feedback, displays business messages | Does not eliminate race conditions between two requests without DB-level enforcement |
| **Liquibase precondition** | Checks state before running a changeset | Does not replace a unique constraint; does not prevent new rows inserted between check time and DDL execution |

**Design rule:** use application-level checks for a good user experience, but use database-level uniqueness enforcement for invariants that must hold under concurrent writers.

## 2. Defining Exactly What Counts as "Duplicate"

Not all records that look alike are treated as duplicates by the database, and not all records that differ character-for-character differ in business meaning.

### 2.1. Table-Wide or Scoped Uniqueness?

- `UNIQUE(email)`: each email appears only once across the entire table per the DBMS comparison rules.
- `UNIQUE(tenant_id, email)`: each tenant and email pair appears only once; the same email can repeat in another tenant.
- `UNIQUE(country_code, phone_number)`: checks uniqueness on a country code combined with phone number, though storage normalization is still required.

Do not add a constraint broader than business requirements demand. An overly strict constraint can block valid data; an overly loose one can allow two records representing the same real-world entity.

### 2.2. `NULL` in UNIQUE Constraints

`UNIQUE` does not automatically imply `NOT NULL`. Under PostgreSQL's default behavior, multiple rows can hold `NULL` in a uniquely constrained column because `NULL` values are treated as distinct for uniqueness enforcement. For multi-column unique constraints, combinations containing `NULL` must also be evaluated separately.

DBMSs are not identical here: MySQL typically allows multiple `NULL` values in a unique key, whereas SQL Server has different rules for combinations containing `NULL`. Newer versions of PostgreSQL offer options like `NULLS NOT DISTINCT` to alter the default behavior. Never generalize PostgreSQL's behavior to every database engine.

If business rules require an email, declare both **`nullable: false`** and unique. If email is optional, explicitly decide whether multiple rows without an email may coexist, and choose a constraint compatible with your DBMS.

### 2.3. Casing, Whitespace, Unicode, and Collation

Consider three values:

```text
An@example.com
an@example.com
 an@example.com
```

They differ at the character level, yet may represent the same email under business rules. Whether the database considers them duplicates depends on collation, data type, and the expression/index used. For instance, comparisons in PostgreSQL with a specific type/collation may be case-sensitive, whereas many MySQL or SQL Server configurations default to case-insensitive collations.

If the application defines email identity using a normalized value, agree on that exact rule: whether leading/trailing whitespace is trimmed, which parts are lowercased, how Unicode is handled, and whether comparisons change during DBMS upgrades. Do not blindly assert that lowercasing every email is universally right for every system. Whichever strategy you pick, **duplicate-detection queries must use the exact same rule as the constraint actually deployed**.

### 2.4. Soft-Deleted Data

Many systems retain old rows via a `deleted_at` column instead of physical deletion. This creates two distinct business policies:

1. An email may exist only once per tenant, including soft-deleted rows.
2. An email must be unique only among **active rows** (`deleted_at IS NULL`); emails on soft-deleted rows may be reused.

`UNIQUE(tenant_id, email)` enforces the first policy. The second policy typically requires a **partial/conditional unique index** or a DBMS-specific solution—you cannot simply add a standard unique constraint and expect Liquibase to ignore soft-deleted rows.

## 3. Checking Duplicate Data Before Writing a Changeset

For live tables, **audit before applying DDL**. Never guess that data is clean merely because the current application validates emails. Data may have been inserted by legacy scripts, imports, administrative operations, or concurrent runs.

### 3.1. Detecting Exact Duplicates Across Two Columns

Suppose `app_member` has `tenant_id` and `email` both `NOT NULL`. Basic SQL query:

```sql
SELECT tenant_id, email, COUNT(*) AS duplicate_count
FROM app_member
GROUP BY tenant_id, email
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, tenant_id, email;
```

The result returns **duplicated key groups**. If `(10, 'an@example.com')` appears twice, that group violates uniqueness on `(tenant_id, email)`. A row in tenant 11 does not conflict with tenant 10.

If columns allow `NULL`, `GROUP BY` grouping `NULL` rows together does not necessarily mean the DBMS unique constraint treats those rows as violations. When auditing uniqueness under default PostgreSQL behavior, you can add `WHERE tenant_id IS NOT NULL AND email IS NOT NULL`; however, never apply that filter to DBMSs with different unique/`NULL` rules without verifying.

### 3.2. Detecting Duplicates Under a Normalization Rule

In PostgreSQL, if you plan to enforce uniqueness on email after trimming whitespace and lowercasing:

```sql
SELECT
    tenant_id,
    lower(btrim(email)) AS normalized_email,
    COUNT(*) AS duplicate_count
FROM app_member
WHERE email IS NOT NULL
GROUP BY tenant_id, lower(btrim(email))
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, tenant_id, normalized_email;
```

This is a **supplementary business query**, not equivalent to checking duplicates for a plain `UNIQUE(tenant_id, email)` constraint. A unique constraint on raw columns and a unique index on the expression `lower(btrim(email))` can yield different results.

### 3.3. Pinpointing Exact Rows to Process

The following window query helps classify duplicate groups under an example policy, *without automatically deleting rows*:

```sql
SELECT
    id,
    tenant_id,
    email,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id, lower(btrim(email))
        ORDER BY id
    ) AS duplicate_rank
FROM app_member
WHERE email IS NOT NULL
ORDER BY tenant_id, lower(btrim(email)), duplicate_rank;
```

`duplicate_rank = 1` is merely the first row ordered by `id` in this example; it is **not automatically the right record to keep**. A merge policy must weigh creation date, active status, foreign keys, business history, and data origin. Sometimes the newest record must be kept, sometimes the verified record, and sometimes references must be reassigned before removing duplicates.

**Never immediately run `DELETE WHERE duplicate_rank > 1` in production.** Direct deletion can lose orders, payment history, referenced data, or cause foreign key violations.

## 4. Handling Duplicate Data According to Plan

Before adding a constraint, determine how to resolve each duplicate group. A practical workflow:

1. **Finalize business policy**: table-wide or per-tenant; case-sensitive or insensitive; how `NULL` and soft-delete are treated.
2. **Measure current state**: count duplicate groups, affected rows, distribution per tenant; save pre-migration metrics.
3. **Identify canonical records**: business owners select retained records using auditable rules, not arbitrarily via `MIN(id)`.
4. **Inspect referential relationships**: foreign keys and child table rows may need repointing to the canonical record.
5. **Prepare a recovery plan**: snapshots/backups, reconciliation logs, and mid-run abort scenarios. For critical data, prepare an `old_id → canonical_id` mapping.
6. **Clean in batches** when needed, avoiding oversized transactions and monitoring locks, write load, and replication lag.
7. **Re-run duplicate checks** using the exact expression of the planned constraint and confirm zero violations remain.
8. **Put recurrence prevention in place** during the transition period, then let the database enforce uniqueness.

Data cleanup operations are inherently business changes and may not be fully reversible. They should be tested, reviewed, and, where appropriate, placed in separate changesets with logging/rollback or a forward-fix plan. Never sneak a "silent" duplicate-row delete statement into a changeset that creates a unique constraint.

## 5. Creating UNIQUE Directly When Creating a New Table

When a table has no data yet, uniqueness can be declared directly inside `createTable` via column `constraints`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-user-account"
      author: "db-team"
      changes:
        - createTable:
            tableName: user_account
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: username
                  type: VARCHAR(80)
                  constraints:
                    nullable: false
                    unique: true
                    uniqueConstraintName: uq_user_account_username
      rollback:
        - dropTable:
            tableName: user_account
```

`unique: true` requests a unique constraint on `username`, while `nullable: false` forbids `NULL` values. `uniqueConstraintName` gives the constraint an explicit name. Choose constraint names compliant with DBMS length limits and naming rules.

This syntax fits well when a **single column** needs uniqueness at table creation time. For uniqueness across a **combination of columns**, using a changeset with `createTable` followed by `addUniqueConstraint` is usually clearer and easier to inspect.

## 6. Adding a UNIQUE Constraint to an Existing Table with Liquibase

In real projects, tables usually already exist and hold data before a uniqueness requirement arises. The standard change type is `addUniqueConstraint`; the corresponding rollback uses `dropUniqueConstraint`.

### 6.1. Example Creating a Baseline Table for Practice

If you do not yet have a sample table, the following changeset creates `app_member`. This step is for a **fresh test database**, not for recreating an already-existing production table:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-app-member"
      author: "db-team"
      changes:
        - createTable:
            tableName: app_member
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: tenant_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
              - column:
                  name: deleted_at
                  type: TIMESTAMP
      rollback:
        - dropTable:
            tableName: app_member
```

This changeset does not yet create uniqueness on `(tenant_id, email)`. We intentionally separate adding the constraint into a later changeset to simulate upgrading a table that already contains data.

### 6.2. Changeset Checking for Duplicates Then Adding Unique

With `app_member` already existing, clean data, and both `tenant_id` and `email` set to `NOT NULL`, we can write a changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-app-member-tenant-email-unique"
      author: "db-team"
      comment: "Each email is unique within a single tenant"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |-
              SELECT COUNT(*)
              FROM (
                  SELECT tenant_id, email
                  FROM app_member
                  GROUP BY tenant_id, email
                  HAVING COUNT(*) > 1
              ) duplicate_groups
      changes:
        - addUniqueConstraint:
            tableName: app_member
            columnNames: tenant_id, email
            constraintName: uq_app_member_tenant_email
      rollback:
        - dropUniqueConstraint:
            tableName: app_member
            constraintName: uq_app_member_tenant_email
```

Meaning of each part:

- `id` + `author` + changelog path contribute to the changeset identity; keep them stable once deployed.
- `sqlCheck` checks how many **duplicate key groups** exist. The expected value `"0"` is a string compared against the query result.
- `onFail: HALT` stops execution if the query returns a non-zero duplicate group count; `onError: HALT` stops if the check query errors.
- `addUniqueConstraint` instructs the database to enforce uniqueness on the **combination** `tenant_id, email`.
- `constraintName` names the constraint for later metadata inspection, modification, or rollback.
- `dropUniqueConstraint` in rollback removes the newly added constraint, but **does not undo** any data edits made beforehand.

This example assumes the precondition query has been tested on the target DBMS and read permissions exist. When the table resides in a non-default schema, specify `schemaName` consistently across the change type, rollback, and SQL queries. Supported attribute names and options for `addUniqueConstraint` can vary by Liquibase/DBMS version; verify the SQL preview on the actual target.

**Timing note:** the duplicate query in a precondition does not permanently lock the table. Another process can still insert duplicate rows after the check completes and before the constraint is created. In that case, DDL can still fail; handle race conditions and error states deliberately rather than treating `sqlCheck` as an absolute atomic guarantee.

### 6.3. Testing on a Database with Duplicate Data

After deploying **only** table creation changeset `001` on a test database, seed mock data as follows before introducing `002` into the migration flow:

```sql
INSERT INTO app_member (id, tenant_id, email)
VALUES
    (101, 10, 'an@example.com'),
    (102, 10, 'an@example.com'),
    (103, 11, 'an@example.com');
```

The duplicate query in Section 3 will detect the pair of rows `101` and `102` in tenant 10. Row `103` in tenant 11 is valid under the composite key. When testing changeset `002`, the precondition must halt because duplicates remain. Only after fixing the test data via the agreed method and re-running the query to get 0 can the unique change succeed.

In a learning setup, you can recreate the database between test runs. In an environment with real data, every record update or deletion must follow an approval workflow and have a corresponding recovery plan.

## 7. Unique Constraint vs. Unique Index: Choosing the Right Tool

Many DBMSs implement a unique constraint using an underlying unique index. However, the two concepts are not identical:

- A unique constraint expresses a table-level **data integrity rule**, typically managed through constraint metadata.
- A unique index expresses an index structure with a uniqueness requirement, sometimes supporting **expressions**, **filter predicates**, or DBMS-specific index build options.
- Creating an additional regular index on the exact same columns after already having a unique constraint can be redundant, increasing write overhead and storage usage without corresponding benefit.

Choose `addUniqueConstraint` when you need uniqueness on column(s) under standard DBMS semantics. If you need normalized values or want to protect only active rows, examine your DBMS's **functional/partial unique index** capabilities while accepting reduced portability.

### 7.1. Case-Insensitive Uniqueness via Expressions (PostgreSQL)

If business rules require email uniqueness by `lower(btrim(email))` within each tenant, a unique constraint on the raw two columns does not guarantee that across all configurations. A PostgreSQL-specific option is:

```sql
CREATE UNIQUE INDEX uq_app_member_tenant_email_normalized
ON app_member (tenant_id, lower(btrim(email)));
```

This is **PostgreSQL-specific** SQL. Check for duplicates using **that exact expression** `lower(btrim(email))` before creating the index. Also align Unicode handling and normalization rules in the application; do not treat `lower` as a catch-all email normalization solution.

If Liquibase manages this engine-specific SQL, here is an optional changeset **in place of** the simple unique constraint in Section 6:

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-add-normalized-email-unique-pg"
      author: "db-team"
      dbms: postgresql
      changes:
        - sql:
            sql: |-
              CREATE UNIQUE INDEX uq_app_member_tenant_email_normalized
              ON app_member (tenant_id, lower(btrim(email)));
      rollback:
        - sql:
            sql: |-
              DROP INDEX IF EXISTS uq_app_member_tenant_email_normalized;
```

**Do not copy all the above examples into the same changelog simultaneously without deciding on a policy.** `002` prevents duplicate raw values; `003` prevents duplicate normalized values. Using both can be redundant and complicate rollback, whereas using only `002` may fail case-insensitive business requirements.

### 7.2. Uniqueness Only for Non-Soft-Deleted Records (PostgreSQL)

If you want to allow email reuse once an old record has `deleted_at IS NOT NULL`:

```sql
CREATE UNIQUE INDEX uq_app_member_active_email
ON app_member (tenant_id, lower(btrim(email)))
WHERE deleted_at IS NULL;
```

Only active rows fall within the enforcement scope of this partial index. Pre-migration duplicate checks must likewise include `WHERE deleted_at IS NULL` and group by the exact index expression.

One notable implication: when restoring a soft-deleted row by setting `deleted_at = NULL`, the database checks the unique index and may reject the restore if another active row already uses that email. Design the restore workflow around the same business invariant.

PostgreSQL's `CREATE INDEX CONCURRENTLY` can reduce write locking in certain scenarios, but requires specific operational handling (cannot run inside a standard transaction block, requires handling invalid indexes on failure). If using Liquibase for this build method, understand `runInTransaction` and appropriate rollbacks, then test with your exact PostgreSQL/Liquibase versions. Do not arbitrarily convert a standard `CREATE UNIQUE INDEX` example into `CONCURRENTLY` in production.

## 8. Adding Uniqueness to a Large Table Under Heavy Write Traffic

A unique constraint must be created when data is clean and concurrent write strategies will not invalidate migration assumptions. Real-world scenarios add concerns around scan/index build duration, locking, and application cutover timing.

A deployment workflow may include:

1. **Measure data and workload**: row count, duplicate group count, write rate, replication lag, table size, and locking tolerance.
2. **Lock down uniqueness rules**: tenant scope, collation, normalization, `NULL`, soft delete; record in design docs.
3. **Prepare the application**: update validation and handling of database unique errors; if possible, block new violating writes during cleanup.
4. **Clean existing data**: resolve duplicates per business policy, log operations, and check referential relationships.
5. **Re-run data checks** right before migration, including records arriving from import jobs or other services.
6. **Deploy the unique constraint/index** using DBMS-appropriate techniques and change windows, with a plan for lock/timeout handling.
7. **Verify results**: constraint/index metadata, rejection of duplicate inserts, business queries, and application logs.
8. **Monitor post-deployment**: conflict error counts, write latency, index usage, and service retry behavior.

**Race conditions:** two transactions can both observe that an email does not yet exist if they only run `SELECT` before `INSERT`. Both try to write. A valid unique constraint/index ensures the database rejects one conflicting write, but the application must catch the constraint error and return an appropriate response instead of treating it as an unexpected crash.

Do not rely on Liquibase preconditions to completely eliminate concurrency races. For large tables or systems requiring zero/low downtime, research online index/constraint creation and locking mechanics for your specific DBMS; execution time and rollback behavior differ across PostgreSQL, MySQL, SQL Server, and Oracle.

## 9. Rollback Does Not Mean Restoring All Data

The rollback for an `addUniqueConstraint` changeset is usually `dropUniqueConstraint`, meaning **removing the uniqueness rule**. It does not restore deleted rows, undo customer merges, or revert emails to their original casing.

Questions to answer before designing a rollback:

- Will removing the constraint allow duplicates to reappear while an older application version runs?
- Did any normalization or data-merge step discard original information?
- Which records received reassigned references? Is a restore from backup or mapping table needed?
- Do other tables/indexes depend on the constraint or its name?
- When rolling back a chain of changesets, is the constraint removal order safe alongside other DDL changes?

When business data is critical, a **forward-fix** via a new changeset is sometimes safer than a destructive rollback. Base the choice on the actual database state, not merely whether Liquibase has a rollback command.

## 10. Validation, SQL Preview, and Liquibase History

A minimal pre-production workflow:

```bash
# Connection/JDBC driver/changelog config loaded via defaults file
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status
liquibase --defaults-file=liquibase.properties update-sql

# Execute only after verifying target DB, data, and generated SQL
liquibase --defaults-file=liquibase.properties update
```

`validate` checks changelog structure and supported history conditions. It **does not prove** that all existing rows satisfy the unique constraint or that index creation will not hold long locks. `update-sql` allows SQL review before execution, yet does not replace real testing on a data clone with production-equivalent history.

After updating, inspect changeset history:

```sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM databasechangelog
WHERE id = '002-add-app-member-tenant-email-unique';
```

This is an example query when metadata table/column names are resolved case-insensitively without quotes, as in default PostgreSQL. On other DBMSs, adjust schema and object identifier casing accordingly.

Verify the unique constraint actually exists in PostgreSQL:

```sql
SELECT constraint_name, table_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'public'
  AND table_name = 'app_member'
  AND constraint_type = 'UNIQUE';
```

If using an **expression-based unique index** or **partial unique index**, not all of them appear as `UNIQUE` constraints in `information_schema.table_constraints`. In that case, query the DBMS index catalog (such as PostgreSQL's `pg_indexes`/`pg_index` system catalogs) instead of concluding the index is absent just because the constraint query returned no rows.

Re-run duplicate check queries using the exact deployed rule and test a duplicate `INSERT` in a test database. The database must reject the violation. In transactional tests, you can roll back the test data; avoid inserting dummy data into production.

### 10.1. Keeping Changeset Identity and Checksums Stable

Liquibase normally identifies changesets by `id`, `author`, and changelog file path (or configured `logicalFilePath`), while storing a checksum in `DATABASECHANGELOG`. Once a unique-creation changeset has been deployed, **do not edit** its column list or expression directly to "change policy" in another environment.

If requirements change from `UNIQUE(email)` to `UNIQUE(tenant_id, email)`, create new changesets in logical order with data checks and a rollback plan. If moving changelog file paths or switching from CLI to Spring Boot, reconcile `FILENAME` so old changesets are not mistaken for new ones. Never manually delete `DATABASECHANGELOG` entries or checksums to hide errors.

## 11. Coordinating Deployment via Spring Boot and CI/CD

In Spring Boot, changelogs are typically packaged under `src/main/resources/db/changelog/` and configured as:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

If you choose to run migrations via the Liquibase CLI in a pipeline rather than at application startup, disable the corresponding auto-run setting in that environment so two migration processes do not compete. All execution paths must use **the same artifact, Liquibase version, changelog, and changeset identification rules**.

For unique constraints on tables with live data, the pipeline should enforce control gates:

| Step | Verification | Pass Criteria |
|---|---|---|
| Requirements Review | Uniqueness scope, `NULL`, normalization, soft delete | Policy agreed by both business and engineering |
| Data Analysis | SQL duplicate statistics on a data clone or target environment per policy | Zero violating groups before DDL |
| Migration Review | `validate` and `update-sql`; preconditions and rollback | Generated SQL matches DBMS, schema, and uniqueness rules |
| Staging | Run on production-like data/volume | Execution duration and lock levels confirmed acceptable |
| Release | Backup, approval, maintenance schedule, target DB verification | Clear owner and abort/recovery plan in place |
| Post-Deployment | Metadata, safe conflict test, insert error metrics | Uniqueness enforced and application handles conflicts properly |

Do not confuse `contexts`/`labels` with uniqueness rules: they only filter which changesets run per execution, not protect data when multiple applications write concurrently. The DBMS itself must enforce the constraint once the change is deployed.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `addUniqueConstraint` fails with duplicate key | Table already has multiple rows with the same key combination | Query duplicate groups using exact uniqueness rule; clean data first |
| Check SQL reports clean yet creating unique still fails | Mismatched collation/`NULL`/normalization rules, or new writes arrived between steps | Compare expressions, DBMS behavior, and control concurrent writes |
| Unique created yet case-variant emails still exist | Collation or constraint on raw data is case-sensitive | Review normalization requirements; consider functional unique index/suitable data type |
| Adding constraint causes frequent application conflict errors | Application lacks unique violation handling or relied on duplicates being allowed | Update application logic and return controlled business errors |
| Rows with `NULL` still get inserted despite unique | Uniqueness and nullability are separate rules, varying across DBMSs | Check `NOT NULL` and DBMS `NULL` policies |
| Need to allow email reuse after soft delete | Table-wide unique is too restrictive | Design a partial index or DBMS-equivalent solution |
| Index creation SQL runs slowly or causes locks | Large table, unsuitable online index option, or high write load | Assess locks, DBMS version, and downtime/online DDL plan |
| Metadata shows no constraint yet index still exists | Created a unique index instead of a unique constraint | Check both constraint and index catalogs |
| Checksum error after editing changelog | An old changeset was modified | Restore already-deployed content; create a new changeset |
| Constraint rolled back and duplicates returned | Removing DB enforcement allows new duplicate data | Align application policy and rollback/forward-fix plan |

## 13. Iterative Verification Practice

Practice on a reproducible database:

1. **Create table** `app_member` using changeset `001` from Section 6, without unique yet.
2. **Seed test data**: two rows sharing `(tenant_id, email)` in the same tenant and one row with the same email in a different tenant.
3. **Count duplicates** via `GROUP BY ... HAVING COUNT(*) > 1`; confirm only the same-tenant group is detected.
4. **Add changeset `002`** with preconditions and `addUniqueConstraint`; run `validate`, inspect `update-sql`, and try `update`. Expect migration to halt due to duplicates.
5. **Fix test data per policy** (e.g., update one row's email when no references/dependencies exist); re-run the check query to get 0, then apply the changeset.
6. **Verify constraint** via DBMS metadata and attempt inserting a duplicate key pair inside a test transaction; verify DB rejection and application error handling.
7. **Explore case differences**: test `An@example.com` and `an@example.com` under your DBMS configuration, then compare against duplicate groups computed by `lower(btrim(email))`.
8. **Test rollback** `dropUniqueConstraint` on a dedicated database, inspecting metadata and data integrity impact.
9. **Design soft-delete policy**: decide whether to forbid duplicates table-wide or only on active rows. If choosing the latter, test a conditional unique index on PostgreSQL instead of copying all examples simultaneously.
10. **Verify history** in `DATABASECHANGELOG`, re-run `update`, and confirm normal changesets are not re-executed.

### Pre-Merge or Pre-Release Checklist

- [ ] Uniqueness rule is specified per business requirements: single vs. composite columns, tenant scope, case sensitivity, `NULL`, and soft delete.
- [ ] Duplicate data checked using the **exact comparison rule** that the constraint/index will enforce.
- [ ] Plan for merging/deleting/updating duplicate data has business review, foreign key checks, and a recovery plan.
- [ ] Preconditions are not relied upon as the sole race-condition guard under active write traffic.
- [ ] Appropriate choice made between `addUniqueConstraint` and DBMS-suitable conditional/expression unique index.
- [ ] Constraint/index names are clear and no redundant overlapping structures are created.
- [ ] YAML changelog, preconditions, `validate`, and SQL preview have been verified.
- [ ] Unique creation duration and lock impact measured on a production-equivalent database.
- [ ] Application properly handles unique violation errors under concurrent requests.
- [ ] Rollback is not mistaken for automatic recovery of deleted or merged data.
- [ ] Changeset identity, checksums, and `DATABASECHANGELOG` history preserved across environments.

**Conclusion:** a unique constraint is a data integrity rule, not merely an option to speed up queries. For new tables, uniqueness can be defined immediately on columns or column sets; for tables with existing data, you must clearly define **what counts as a duplicate**, quantify and resolve violations, and deploy via Liquibase with preconditions, SQL previews, testing, and proper monitoring. Pairing a business-accurate constraint with stable changeset history makes `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` migrations far more reliable across local, staging, production, and Spring Boot/CI/CD workflows.
