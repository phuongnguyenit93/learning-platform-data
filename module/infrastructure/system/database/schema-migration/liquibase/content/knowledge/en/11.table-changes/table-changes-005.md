# Changing Data Types and Checking Compatibility

## 1. Why Is Changing a Data Type a Risky Migration?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes via changelogs, changesets, preconditions, checksums, and deployment history. Practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration is especially critical when changing the data type of a column that already holds records.

For example, the `billing_invoice` table stores amounts as `VARCHAR(32)`. The development team wants to convert it to `NUMERIC(14,2)` for arithmetic and precision control. Running a direct type change without checking could encounter values such as `"N/A"`, currency symbols, thousand-separator commas, numbers with too many digits, or blank values. Even if the type change succeeds, if the application keeps writing strings in the old format, the system can fail immediately after deployment.

This lesson in the **Table Changes** chapter answers four interconnected questions:

1. How does Liquibase represent a data type change operation?
2. Can existing data be converted accurately without losing information?
3. Do the application, constraints, and dependent objects remain compatible?
4. How do you verify, roll out in stages, and recover when errors occur?

**Core point:** `modifyDataType` describes a schema change, yet it does not automatically guarantee clean data, application compatibility, or rollback capability. A safe workflow must inspect both structure and data before applying changes.

## 2. Classifying Data Type Changes by Risk Level

A type change can widen the value domain, narrow the domain, convert representation, or alter business semantics.

| Change | Typical Risk | What to Check |
|---|---|---|
| `VARCHAR(100) → VARCHAR(255)` | Usually low, though may lock the table or affect indexes/DDL depending on DBMS | Actual limits, indexes, locks, database version |
| `INTEGER → BIGINT` | Widens range, though may change return types and index size | ORM/JDBC, foreign keys, indexes, DDL operations |
| `BIGINT → INTEGER` | Numeric overflow if data exceeds 32-bit range | `MIN`, `MAX`, constraints, application code |
| `DECIMAL(10,2) → DECIMAL(14,2)` | Increasing precision is usually relatively safe, yet DDL still matters | Total digits, constraints, lock duration |
| `DECIMAL(14,4) → DECIMAL(14,2)` | Rounding or losing two decimal places | Actual scale, rounding rules, monetary reconciliation |
| `VARCHAR → INTEGER/NUMERIC` | Unparseable strings, locale formats, precision overflow | Regex/parsing, value range, NULLs, invalid data |
| `TEXT → UUID` | Strings not in valid UUID format | Invalid data, normalization, key dependencies |
| `TIMESTAMP → TIMESTAMP WITH TIME ZONE` | Reinterprets instants if timezone assumptions are wrong | Source timezone, UTC, DST boundary data, driver |
| `VARCHAR → BOOLEAN` | Inconsistent meanings of `"Y"`, `"N"`, `"1"`, `"0"` | Explicit mapping, out-of-set values, NULLs |
| `DATE → TIMESTAMP` | Loses or assumes time of day | Timezone, business rules, default conventions |
| Collation/charset change | Sort order, uniqueness, and indexes can change | Unicode data, string comparison, unique constraints |

A wider target type **does not automatically mean** the change always runs quickly or lock-free. PostgreSQL, MySQL, SQL Server, Oracle, and other DBMS engines differ in conversion rules, locking, and DDL support. Never use results from H2 or a different test database engine to draw conclusions about production behavior.

### 2.1. Compatibility Must Be Evaluated Across Layers

| Layer | Assessment Question |
|---|---|
| Data | Can every existing value convert to the new type without error or loss of meaning? |
| Schema | Are defaults, NOT NULL, CHECK, UNIQUE, FKs, indexes, generated columns, views, or procedures affected? |
| Database/driver | Does the DBMS support the type change, CAST expression, transactions, locking, and DDL rollback as expected? |
| Application | Do entities/JPA, DTOs, validation, serialization, JDBC mappings, and running app versions understand the new type? |
| Integrations | Can APIs, ETL, BI, CDC, background jobs, reports, and downstream readers still process data properly? |
| Operations | Is the migration fast enough, safely repeatable, monitored, and backed by a recovery plan? |

In particular, **schema compatibility** and **deployment compatibility** are two distinct issues. The database may accept the new type while multiple old application instances continue running during a rolling deployment. In that case, a direct type change can create an incompatibility window.

## 3. Liquibase Supports Type Changes via modifyDataType

The `modifyDataType` change type lets you declare a column's new type. Example widening an email column from `VARCHAR(160)` to `VARCHAR(320)`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-widen-customer-email
      author: schema-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: email
      changes:
        - modifyDataType:
            tableName: customer
            columnName: email
            newDataType: varchar(320)
```

In this example:

- `tableName` and `columnName` select the target column.
- `newDataType` specifies the target type. Type syntax may depend on the DBMS.
- Preconditions detect missing tables/columns before running, yet **do not confirm** that all constraints and dependent programs are compatible.
- The changeset has a stable `id`, `author`, and changelog path so Liquibase can track history.

This is a widening change example. It does not prove every DBMS executes the operation without a table rewrite or extended lock. Generate planned SQL via `update-sql` on your target DBMS and review the operational plan.

An equivalent XML representation:

```xml
<changeSet id="20261119-01-widen-customer-email" author="schema-team">
    <modifyDataType tableName="customer"
                    columnName="email"
                    newDataType="varchar(320)"/>
</changeSet>
```

This XML snippet illustrates the changeset section; in practice, place it inside a valid XML changelog file with a `databaseChangeLog` element and proper namespace declarations. Never include both XML and YAML versions with the same purpose in the active changelog, as they have different file paths and may be treated as two separate changesets.

### 3.1. When Should You Avoid Direct modifyDataType?

For conversions requiring custom expressions—such as `VARCHAR → NUMERIC` in PostgreSQL needing a `USING` clause to specify how to parse text—`modifyDataType` may not generate suitable SQL. In such cases, use `sql` or `sqlFile` scoped by `dbms` and verified beforehand.

`modifyDataType` also does not automatically clean strings like `"1,250.50"` into numbers, deduce the right timezone, or decide rounding policies. Those rules must be designed, tested, and recorded as explicit data changes if needed.

## 4. Inspecting Data Before Deciding on a Type Change

Before authoring the changeset, inspect actual schema and data on a production-representative database. Never rely solely on tiny sample datasets.

### 4.1. Verify Current Types and Constraints

A standard `information_schema` query to inspect column details (exact details may vary by DBMS):

```sql
SELECT column_name,
       data_type,
       character_maximum_length,
       numeric_precision,
       numeric_scale,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'billing_invoice'
ORDER BY ordinal_position;
```

Next, also check:

- Primary keys, foreign keys, unique constraints, check constraints, and indexes referencing the column.
- Views, stored procedures, triggers, generated columns, and reports reading/writing the column.
- Partitioning, table size, row count, concurrent write rate, and lock sensitivity.
- JDBC driver, ORM, and application mapping code, including versions running prior to deployment.

Reading `information_schema.columns` alone is insufficient to identify all dependencies; query DBMS-specific system catalogs or use appropriate dependency-analysis tools.

### 4.2. Using Summary Queries to Detect Incompatible Data

Suppose `billing_invoice.amount_text` stores monetary amounts as strings. Before converting to `NUMERIC(14,2)`, inspect total rows, NULLs, blank strings, and improperly formatted strings on PostgreSQL:

```sql
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE amount_text IS NULL) AS null_rows,
       COUNT(*) FILTER (
           WHERE amount_text IS NOT NULL
             AND btrim(amount_text) = ''
       ) AS blank_rows,
       COUNT(*) FILTER (
           WHERE amount_text IS NOT NULL
             AND btrim(amount_text) !~
                 '^-?[0-9]{1,12}(\.[0-9]{1,2})?$'
       ) AS invalid_rows
FROM billing_invoice;
```

This pattern intentionally accepts an optional minus sign, up to 12 integer digits, and 1–2 fractional digits, or no fractional part. It is an **illustrative rule** for `NUMERIC(14,2)`, not a universal currency parser. It rejects plus signs, thousand separators, scientific notation, and strings with commas; if source data uses those formats, define a verified normalization rule.

Verify not only whether data "parses cleanly", but also whether data **retains its true meaning** after conversion. For example, `"000123"` may be an identifier whose leading zeros must be preserved rather than converted into the integer `123`. For currency, confirm units, decimal places, and rounding rules before changing types.

### 4.3. Define Migration Blocking Criteria

Examples of pre-deployment criteria:

| Criterion | Example Requirement |
|---|---|
| Invalid data | `invalid_rows = 0` |
| Required data | No NULLs or blank strings remain if target column will be `NOT NULL` |
| Precision/scale | No values exceed `NUMERIC(14,2)` or require unintended rounding |
| Reconciliation | Total monetary sum or row count post-conversion matches accepted rules |
| Application | Both old and new versions operate cleanly during transition |
| Operations | Migration tested on a database with representative data and scale |

Preconditions help **partially automate** criteria checks; business validation, performance testing, and application behavior require separate verification steps.

## 5. Two Strategies: Direct Type Change vs. Expand-and-Contract

### 5.1. Direct Type Change

This replaces the type of the existing column directly. It fits best when the change is verified compatible, data volume permits, a maintenance window exists, or the DBMS supports the operation efficiently.

```text
customer.email VARCHAR(160)
         |
         | modifyDataType
         v
customer.email VARCHAR(320)
```

Advantages: short changelog, minimal application coordination steps. Risks: locks, table rewrites, CAST failures, schema dependencies, and older application versions.

### 5.2. Expand–Migrate–Contract

When altering data semantics or supporting rolling deployments, a more controllable strategy is:

```text
Phase 1 — EXPAND
  add new column, keep old column untouched
            |
            v
Phase 2 — MIGRATE
  app dual-write/dual-read + verified backfill
            |
            v
Phase 3 — VERIFY
  reconcile, monitor, and confirm app versions
            |
            v
Phase 4 — CONTRACT
  stop using old column, add new constraints, drop old column later
```

Advantages: enables controlled application transition and lowers the risk of altering a large table's column type in place. Trade-offs: requires extra application code, maintaining two representations temporarily, and a data synchronization plan.

**Never cram all phases into one giant changeset** if the application must deploy between steps. Each release needs a valid intermediate state capable of running before the next step happens.

## 6. Complete Example: Converting Amount Strings to NUMERIC(14,2)

Suppose the system has this table:

```text
billing_invoice
├── id              BIGINT PRIMARY KEY
└── amount_text     VARCHAR(32)
```

The existing application uses `amount_text`, while a new payment feature needs `amount_decimal NUMERIC(14,2)` for calculations. The example below targets PostgreSQL. Steps are separated to illustrate migration phases; in real deployments, align execution timing with application upgrades.

### 6.1. Step 1: Add the New Column, Nullable During Transition

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-10-add-amount-decimal
      author: schema-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: billing_invoice
        - columnExists:
            tableName: billing_invoice
            columnName: amount_text
      changes:
        - addColumn:
            tableName: billing_invoice
            columns:
              - column:
                  name: amount_decimal
                  type: numeric(14,2)
      rollback:
        - dropColumn:
            tableName: billing_invoice
            columnName: amount_decimal
```

Adding the column as nullable lets older application builds continue operating while unaware of the new column. The `dropColumn` rollback is only appropriate **before** the new column becomes a source of data that must be preserved and before application code depends on it. Once the new application writes data stored only in the new column, dropping it will lose data.

In PostgreSQL, if the table or column lives outside `public`, configure `schemaName` or the appropriate search path instead of silently assuming a default schema.

### 6.2. Step 2: Validate Data Before Backfilling

Use an `sqlCheck` precondition to block values that cannot convert according to the chosen rule:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-11-backfill-amount-decimal
      author: schema-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM billing_invoice
              WHERE amount_text IS NOT NULL
                AND btrim(amount_text) !~
                    '^-?[0-9]{1,12}(\.[0-9]{1,2})?$'
      changes:
        - sql:
            sql: |
              UPDATE billing_invoice
              SET amount_decimal =
                  btrim(amount_text)::numeric(14,2)
              WHERE amount_text IS NOT NULL
                AND amount_decimal IS NULL;
```

Points to read carefully:

- `dbms: postgresql` scopes the changeset because `!~`, `btrim`, and `::numeric` syntax are PostgreSQL-specific.
- `sqlCheck` requires the query result to equal `"0"`, meaning no non-NULL value violates the rule at check time.
- The `amount_decimal IS NULL` predicate ensures the backfill **does not overwrite** values already present in the new column. However, if the source changes after backfill, this condition does not re-sync automatically; you need dual-write or a catch-up process.
- NULL strings are not converted into numbers; if the business requires every invoice to have an amount, handle NULLs and enforce `NOT NULL` later.
- Actual data can change between the precondition check and the UPDATE execution depending on isolation and concurrent writes. Never treat preconditions as a full-table lock on the source data.

**Performance warning:** A full-table UPDATE can create huge transactions, locks, WAL/redo spikes, and I/O pressure. On tables with millions of rows, design a monitored batched backfill with checkpoints and per-batch reconciliation. Do not arbitrarily split one changeset into un-transactional chunks without verifying failure recovery.

### 6.3. Step 3: Coordinate Application Behavior While Both Columns Exist

A multi-release deployment may move through these states:

| State | App Reads | App Writes | Transition Condition |
|---|---|---|---|
| Legacy | `amount_text` | `amount_text` | New column not needed yet |
| Transitional compatibility | Prefer verified data; defined fallback | Both `amount_text` and `amount_decimal` | Writing both columns must stay consistent within the same business transaction |
| Post-backfill | `amount_decimal` | `amount_decimal`, plus keep old column synced if old consumers remain | Reconciliation passes; no legacy instance still requires the old representation |
| Post-contract | `amount_decimal` only | `amount_decimal` only | Dependencies removed and old column dropped |

"Dual-write" can introduce drift if writing to one column succeeds while the other fails. When both columns sit in the same row of one database, update them inside the same business transaction. For cross-system synchronization, add retry/idempotency and reconciliation mechanisms.

Never allow reading fallback from the old string column indefinitely. Set a cutoff date and post-checks; otherwise the system accumulates two competing sources of truth.

### 6.4. Step 4: Verify Data After Backfill

A basic check query:

```sql
SELECT COUNT(*) AS not_backfilled
FROM billing_invoice
WHERE amount_text IS NOT NULL
  AND amount_decimal IS NULL;
```

Expect `not_backfilled = 0`, yet that alone does not prove **values are accurate**. Given the chosen conversion rule, cross-check rows still carrying valid source text:

```sql
SELECT COUNT(*) AS mismatch_count
FROM billing_invoice
WHERE amount_text IS NOT NULL
  AND btrim(amount_text) ~
      '^-?[0-9]{1,12}(\.[0-9]{1,2})?$'
  AND amount_decimal IS DISTINCT FROM
      btrim(amount_text)::numeric(14,2);
```

Expect `mismatch_count = 0` at the verification snapshot. This query can be resource-intensive on large tables; test on staging and consider batched verification. With concurrent writes, choose a consistent point in time or snapshot mechanism so reconciliation results remain meaningful.

If conversion involves complex rounding or normalization rules, reconcile against the **published business specification**, not simply by re-applying a CAST that could mask the original bug.

### 6.5. Step 5: Tighten Constraints at the Right Time

Once the application reliably populates `amount_decimal` and the business confirms the column is mandatory, add a `NOT NULL` constraint in a separate changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-12-require-amount-decimal
      author: schema-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM billing_invoice
              WHERE amount_decimal IS NULL
      changes:
        - addNotNullConstraint:
            tableName: billing_invoice
            columnName: amount_decimal
            columnDataType: numeric(14,2)
      rollback:
        - dropNotNullConstraint:
            tableName: billing_invoice
            columnName: amount_decimal
            columnDataType: numeric(14,2)
```

`onFail: HALT` stops execution if any NULL remains. If multiple DBMS engines must be supported, verify constraint syntax and support on each engine. Preconditions cannot guarantee data will not change immediately afterward; the deployment plan must control writers and constraint rollout timing.

### 6.6. Step 6: Drop the Old Column Once Dependencies Are Gone

Only in a subsequent release, when no application, ETL, API, or report uses `amount_text` anymore, consider:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-13-drop-legacy-amount-text
      author: schema-team
      changes:
        - dropColumn:
            tableName: billing_invoice
            columnName: amount_text
```

This is the **contract** step, usually difficult to reverse safely because dropping the column deletes the legacy representation. Require backups, a transitional retention window, release approval, and an explicit recovery plan. Never assume rolling back with `addColumn amount_text` can restore the original values.

## 7. When Direct PostgreSQL-Specific SQL Conversion Is Required

When a system allows a maintenance window, data volume is small, or the application upgrades atomically, you may convert `amount_text` directly to `NUMERIC(14,2)`. PostgreSQL may require a `USING` expression to cast text content into numeric form.

Example **alternative** to the expand–contract workflow in Section 6; do not run both approaches against the same schema:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-direct-convert-amount
      author: schema-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM billing_invoice
              WHERE amount_text IS NOT NULL
                AND btrim(amount_text) !~
                    '^-?[0-9]{1,12}(\.[0-9]{1,2})?$'
      changes:
        - sql:
            sql: |
              ALTER TABLE billing_invoice
              ALTER COLUMN amount_text TYPE numeric(14,2)
              USING btrim(amount_text)::numeric(14,2);
```

This command keeps the column name `amount_text` while changing its data type. Before running it, inspect existing defaults, indexes, constraints, and dependent objects; an unconvertible string default can cause `ALTER` to fail and must be handled in a dedicated migration design.

Additionally, `ALTER COLUMN TYPE` can rewrite the table and hold strong locks for a significant duration depending on the conversion. Test with production-like data sizes and concurrency, plan for disruption, and monitor locks. Never use a passing `validate` to conclude the `ALTER` statement will finish within an acceptable window.

## 8. Compatibility Scenarios Commonly Underestimated

### 8.1. Narrowing VARCHAR or Changing Collation

Converting `VARCHAR(320)` down to `VARCHAR(160)` requires length checks:

```sql
SELECT COUNT(*) AS too_long_rows
FROM customer
WHERE email IS NOT NULL
  AND char_length(email) > 160;
```

If `too_long_rows > 0`, do not apply the narrowing change until a data-handling policy is decided. Automatic truncation can lose information or create duplicate values triggering UNIQUE violations. Some DBMS engines measure length in characters while others enforce byte limits or type-specific rules; check real Unicode data and collations.

### 8.2. INTEGER and BIGINT

Widening `INTEGER → BIGINT` generally preserves numeric values, yet JPA entities using `Integer`, JSON contracts, or referencing foreign key columns may become incompatible. When narrowing, verify the valid data range:

```sql
SELECT MIN(external_id) AS min_id,
       MAX(external_id) AS max_id
FROM customer;
```

The standard signed `INTEGER` range is `-2147483648` to `2147483647`, though check the exact numeric types of your DBMS and application. If identifiers exceed that range, narrowing cannot occur without losing information.

### 8.3. DECIMAL, NUMERIC, and FLOAT

`NUMERIC(p,s)` represents `p` total digits, of which `s` digits sit after the decimal point. Converting `NUMERIC(12,4)` to `NUMERIC(12,2)` can round values, whereas converting `NUMERIC(12,2)` to `NUMERIC(14,2)` allows a wider range. Avoid using `FLOAT` to store monetary amounts requiring exact reconciliation down to the smallest unit if business rules demand exact decimals.

Evaluate not just `MAX` and `MIN`, but also integer digit counts, scale, and post-conversion totals. For monetary math, rounding rules must be approved and tested with boundary data.

### 8.4. TIMESTAMP and Timezones

When converting from a timezone-naive timestamp to a timezone-aware timestamp, determine which timezone historical data represents. If stored values reflect local time yet are interpreted as UTC, timestamps can shift by hours.

In PostgreSQL, `AT TIME ZONE` expressions can be used inside conversion statements, but first prove the timezone assumption from existing data and application design. Check DST transition instants, how JDBC/ORM maps `LocalDateTime` vs. `Instant`, and API formats. A syntactically successful type conversion does not guarantee business timestamps remain intact.

### 8.5. Enum, Boolean, UUID, and JSON

Strings such as `"yes"`, `"true"`, and `"1"` may carry boolean intent yet are not necessarily parsed identically across DBMS engines. UUID strings should be normalized and validated. For JSON, inspect document schemas, missing values, and consumers rather than testing CAST alone. If data is stored as JSON text while the application requires JSONB in PostgreSQL, comparison behavior, indexing, and key ordering can change.

## 9. Relationships with Constraints, Indexes, and Dependent Objects

Changing a column's type cannot be isolated from objects using that column. Before migrating, build a dependency checklist:

- **Primary keys and foreign keys:** referencing and referenced columns must use DBMS-compatible types; you may need to alter them in sequence and temporarily adjust constraints.
- **Unique constraints, indexes, and expression indexes:** type changes can affect key size, comparison rules, collations, or force index rebuilds.
- **Defaults and check constraints:** default expressions or comparisons written for the old type may become invalid.
- **Views, triggers, functions, stored procedures:** CAST calls or parameter signatures may break.
- **Partitioning and generated columns:** partition keys or generated column expressions may restrict `ALTER` operations.
- **Application:** validators and converters, caches, event payloads, and API contracts may depend on the old type.

Never treat "the command ran without error" as the sole criterion. For instance, if a `price` column changed to numeric while the API still emits strings in a legacy currency format, clients can break; clarify whether the API contract changes or preserves backward compatibility.

## 10. Precondition, validate, and update-sql: What Each Tool Solves

| Tool | What It Checks | What It Does Not Guarantee |
|---|---|---|
| `liquibase validate` | Whether changelog structure/declarations are valid per Liquibase | Whether data parses cleanly, SQL is fast enough, or the app is compatible |
| `sqlCheck`/preconditions | An SQL condition or schema state at evaluation time | Cannot prevent concurrent edits; does not replace app testing |
| `liquibase status --verbose` | Pending changesets given current history and filters | Business correctness after execution |
| `liquibase update-sql` | Planned SQL Liquibase will generate for the DBMS/config | Lock duration, runtime data errors, rollback safety |
| `liquibase update` | Executes migrations and records history on success per Liquibase rules | Does not guarantee zero data loss or bug-free app behavior post-deploy |
| Testing on a data copy | CAST viability, performance, and business invariants in realistic conditions | Does not replace monitoring under concurrent production writes |

The following illustrative commands require appropriate connection configuration and root changelog settings:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
```

Run `validate`, `status`, and `update-sql` first, review the SQL, and only execute `update` using the **same root changelog, Liquibase version, DBMS, database URL, contexts, and labels** used during verification. Especially for data type conversions, execute the actual migration on a test database with representative data, because `update-sql` does not execute CAST on existing rows.

### 10.1. Notes on Checksums and History

Liquibase identifies a changeset by `id`, `author`, and logical changelog path, storing checksums and deployment status in `DATABASECHANGELOG`. Once a changeset has been applied in a shared environment, do not edit an old `modifyDataType` from `varchar(160)` to `varchar(320)` to "update" the migration. Doing so triggers checksum errors and causes divergent history across environments.

To change a type again, create a **new changeset** with a new identity. Never use `clearCheckSums` or edit `DATABASECHANGELOG` directly to bypass an unanalyzed type-conversion issue. If moving a changelog file, inspect `FILENAME` in history and consider `logicalFilePath` to preserve identity.

## 11. Rollback: Reverting a Type Does Not Guarantee Restoring Old Data

Suppose a column was widened from `VARCHAR(160)` to `VARCHAR(320)` and the new application has already stored 250-character emails. Rolling back via `modifyDataType` back to `VARCHAR(160)` may fail or lose data depending on the DBMS. Similarly, after converting `VARCHAR` to `NUMERIC`, leading zeros, blank strings, or original formatting may no longer be recoverable from the numeric type.

Therefore, distinguish four aspects:

1. **Structural rollback:** restore the previous column, type, and constraints.
2. **Data rollback:** restore exact original values, not merely values that can CAST backward.
3. **Application rollback:** can the previous app version read/write the current schema?
4. **Operational recovery:** use backups, snapshots, point-in-time recovery, or compensating migrations when automatic rollback is insufficient.

With expand–contract, you can delay dropping the old column to keep reversibility during early phases. Once the old column is dropped, data rollback may require backups or time-consuming recovery. When values in the two columns are no longer in sync, keeping the old column **does not automatically guarantee** a safe rollback either.

For instance, a narrowing change should only be permitted after checking values exceeding the target limit; an automatic narrowing rollback lacking guards is inappropriate. Liquibase can auto-generate rollback SQL for some change types, yet never assume `modifyDataType` always has a safe automatic rollback on every DBMS. Design and test `rollback-sql` or an explicit recovery procedure in a test environment.

## 12. Integrating Spring Boot and CI/CD

### 12.1. Spring Boot: Schema and Entities Must Move Under One Plan

In Spring Boot, Liquibase typically reads the root changelog from the classpath:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

An `INTEGER → BIGINT` change may require updating JPA entities from `Integer` to `Long`, repository methods, DTOs, JSON serializers, and validation checks. Changing `VARCHAR amount → NUMERIC` may require mapping to `BigDecimal` instead of `String`. Never alter both schema and code in a single deployment if older instances remain alive concurrently and become incompatible.

With expand–contract, the transitional application release should read/write both representations or rely on a verified sync mechanism. Once all instances use the new type, apply constraints and drop the old column in a separate release.

### 12.2. CI/CD: Verification Gates Before Migration

A pipeline deploying data type changes can include:

1. Review changelog edits and immutability of already-deployed changesets.
2. Validate changelog syntax using `validate`.
3. Confirm root changelog, connection settings, target schema, and environment filters.
4. Use `status --verbose` to identify pending changesets.
5. Generate SQL via `update-sql` and check whether statements rewrite or lock tables.
6. Run migration tests on a database with anonymized production data or a representative clone; measure duration, locks, and reconcile results.
7. Verify both old and new application versions are compatible with transitional schema states.
8. Execute the production migration in the selected deployment window or workflow.
9. Perform post-checks on columns, constraints, data, application logs, and `DATABASECHANGELOG`.
10. Proceed to the contract step only after all dependencies on the old type/column are gone.

In multi-replica systems, running schema updates from a dedicated migration job provides clearer execution timing than letting each Spring Boot instance migrate at startup. `DATABASECHANGELOGLOCK` coordinates concurrent migrations, yet it does not fix compatibility mismatches between application code and schema.

## 13. Diagnosing Common Errors

| Symptom | Possible Cause | How to Verify and Fix |
|---|---|---|
| `modifyDataType` reports CAST failure | Unparseable source data or DBMS requires `USING` expression | Inspect data, build conversion rules, use guarded DBMS-specific SQL when needed |
| Precision or scale overflow error | Values exceed `NUMERIC(p,s)` or unsuitable rounding rules | Check integer/fractional digit lengths, reconcile monetary totals |
| Migration succeeds yet app fails | Entity/JDBC/API still assumes the old type | Check mappings, serialization, running app versions, and consumers |
| ALTER runs slowly or times out | Table rewrite, locks, index/constraint rebuilds, concurrent writes | Inspect actual SQL, test on representative data, adjust strategy |
| Cannot alter type due to constraints/defaults | Incompatible index, FK, check, view, or default | Inventory dependencies, split adjustments into ordered changesets |
| Rollback fails to restore old data | Conversion lost original formatting or old column was dropped | Use backups or designed compensating migrations; never trust reverse CAST |
| Staging passes yet production fails | Differences in data, DBMS version, locks, schema, history, or contexts | Compare environments and representative data clones |
| Checksum mismatch after editing changelog | Executed changeset content was modified | Restore immutable history and add a new changeset |
| `NOT NULL` fails | Incomplete backfill or writers still insert NULL | Reconcile data and upgrade writers before adding constraint |
| Two columns hold divergent values | Dual-write outside transaction, or one-shot backfill while source still writes | Design atomic sync, check snapshots, fix drift before cutover |

Never resolve errors by disabling preconditions, marking `MARK_RAN`, or deleting history rows just to make the pipeline green. Those actions can make Liquibase report completion while actual schema and data have not reached the desired state.

## 14. Hands-On Exercise

**Scenario:** A `customer_profile` table has a `loyalty_points VARCHAR(24)` column containing non-negative integer strings, though `"N/A"` or empty strings may exist. The application wants to use `BIGINT`.

Design the migration with these requirements:

1. Write summary queries counting NULLs, empty strings, strings that are not non-negative integers, and values exceeding the target DBMS `BIGINT` range.
2. Propose a rule for `"N/A"`: NULL, a default value, or a business validation error. Do not arbitrarily substitute `0` if `0` means "zero points".
3. Decide whether `modifyDataType` can convert in place or whether adding a `loyalty_points_bigint` column for phased transition is needed.
4. Use preconditions to block invalid data, and write verification queries for post-backfill checks.
5. Describe how the application handles dual-write and when `NOT NULL` or dropping the old column is allowed.
6. Identify two rollback risks and how to prepare backups/recovery.
7. Execute on a test database following `validate → status → update-sql → update`, then reconcile history and data.

**Completion Criteria:** The migration loses no information outside approved business rules, cannot run accidentally on the wrong DBMS, remains compatible across rollout phases, and includes before/after verification evidence.

## 15. Pre-Merge and Pre-Deploy Checklist

- [ ] Classified the type change: widening, narrowing, representation conversion, or semantic change.
- [ ] Surveyed current types, constraints, indexes, defaults, views, triggers, and dependencies.
- [ ] Checked all source values against parsing rules, precision/scale, NULLs, and boundary cases.
- [ ] Confirmed conversion behavior on the exact production DBMS and version.
- [ ] Made an explicit decision between direct change and expand–migrate–contract.
- [ ] If using `modifyDataType`, inspected generated SQL and lock/rewrite impact.
- [ ] If using engine-specific SQL, applied appropriate `dbms` filters and preconditions.
- [ ] Reviewed application/ORM/APIs and downstream data consumers for compatibility.
- [ ] Planned batched backfill where needed along with data reconciliation.
- [ ] Enforced `NOT NULL`/UNIQUE/FK constraints only after data and writers satisfy invariants.
- [ ] Kept deployed changesets immutable; used new changesets for new changes.
- [ ] Verified `validate`, `status --verbose`, and `update-sql` with deployment configuration.
- [ ] Tested migration on a representative database, tracking duration, locks, and CAST errors.
- [ ] Prepared realistic rollback or data recovery plans, assessing potentially irreversible data loss.
- [ ] Scheduled old-column removal only after all applications and dependent systems stopped using it.
- [ ] Included post-deployment checks on schema, data, application health, and `DATABASECHANGELOG`.

A safe data type change does not stop at changing a `newDataType` attribute in a changelog. Liquibase helps manage ordering, preconditions, history, and migration verification; engineers remain responsible for ensuring data values are interpreted accurately, programs stay compatible at every stage, and every recovery step is grounded in reality. When risk is high, separating expansion, verified data conversion, and later contraction makes deployment far more controllable.
