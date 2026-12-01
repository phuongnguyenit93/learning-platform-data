# Updating Data from CSV with `loadUpdateData` in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to master managing schema and data changes with Liquibase using **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Beyond structural table changes, systems often need to update **reference data**, such as customer tiers, code tables, default configurations, or business catalogs. Liquibase provides the `loadUpdateData` change type to read a CSV file and apply data using an **update existing rows, insert missing rows** mechanism.

This lesson belongs to the **Data Migration** section. The focus is not only `loadUpdateData` syntax, but also identifying matching keys, designing reliable CSVs, managing changeset history, verifying written values, and preparing rollbacks when updating existing data. Examples are demonstrated on PostgreSQL; SQL generation, option support, and value conversion behavior should be verified against your actual Liquibase version and DBMS.

## 1. What Problem Does `loadUpdateData` Solve?

Suppose the `customer_tier` table stores membership tier configurations by customer code. Initially:

| `customer_code` | `tier` | `credit_limit` | `active` |
|---|---|---:|---|
| `C001` | `BRONZE` | 10,000.00 | `true` |
| `C002` | `SILVER` | 25,000.00 | `true` |

A new CSV file version contains:

| `customer_code` | `tier` | `credit_limit` | `active` |
|---|---|---:|---|
| `C001` | `GOLD` | 150,000.00 | `true` |
| `C003` | `SILVER` | 30,000.00 | `false` |

When using `loadUpdateData` with `primaryKey: customer_code`:

- Row `C001` **already exists**: Liquibase matches on `customer_code` and updates the supplied columns.
- Row `C003` **does not exist**: Liquibase inserts a new row, unless configured in an update-only mode supported by your version.
- Row `C002` **is absent from the CSV**: it remains intact; `loadUpdateData` is **not** a sync tool that deletes rows absent from the source.

This behavior is commonly called **upsert** (*update or insert*). Do not assume Liquibase emits an exact DBMS-specific `MERGE` or `INSERT ... ON CONFLICT` statement: the generated SQL and execution method depend on the version and database access layer. Always inspect the SQL preview when behavior or performance matters.

### Comparing Data Loading Tools

| Approach | Primary Behavior | When to Use? |
|---|---|---|
| `loadData` | Reads CSV and inserts rows | Initial loading into empty tables or when rows are guaranteed not to exist yet |
| **`loadUpdateData`** | Looks up rows by key; updates if present, inserts if absent | Modifying reference data, seeding with stable keys, batch config updates |
| `insert` / `update` | Explicitly declares each change in the changelog | Small sets of values needing clear conditions and line-by-line review |
| `sql` / `sqlFile` | Executes custom SQL | Complex transformation logic, joins, DBMS-specific expressions, or large-volume operations with dedicated strategies |

**Important:** "upsert" here describes the **behavior of a single changeset execution**. It does not mean Liquibase automatically re-reads the CSV on every application startup. `DATABASECHANGELOG` history still determines whether the changeset has already run.

## 2. Designing CSV as a Data Contract

CSV carries no complete schema: the parser sees plain text and must be told how to split rows and columns, handle quotes, and convert types. Before writing the changelog, finalize:

1. **Matching key**: which field identifies a row? Is it unique and non-null?
2. **Column headers**: are header names fixed, and how are casing, spaces, whitespace, or special characters handled?
3. **Encoding**: standardize on UTF-8; verify Vietnamese characters, commas, and quotes.
4. **Delimiter**: comma, semicolon, or another character? File and changelog must match.
5. **Missing data**: distinguish omitted columns, blank cells, empty strings, and SQL `NULL`.
6. **Numeric/date/boolean values**: use a locale-independent format unaffected by application settings.
7. **Update scope**: may columns in the CSV overwrite data already edited by the application?
8. **Release process**: is the CSV clearly versioned/committed and packaged alongside the changelog?

Example valid CSV (saved as `customer-tiers-2026-11.csv`):

```csv
customer_code,tier,credit_limit,active,note
C001,GOLD,150000.00,true,"Priority customer, verified"
C003,SILVER,30000.00,false,"New registration"
```

Notable details:

- The first line is the **header**, not data.
- `150000.00` uses a dot as the decimal separator; never use `150.000,00` from Vietnamese locale formatting.
- `true`/`false` are represented consistently for boolean conversion.
- The first `note` field contains **an internal comma**, so it must be enclosed in double quotes to prevent the parser from splitting it into two columns.
- In a CSV file, if a cell contains a double quote, standard CSV rules double that quote inside the quoted value; test with your actual parser configuration.
- `customer_code` is a **string identifier**, not a number for arithmetic. Values like `000123` must preserve leading zeros.

Never place passwords, tokens, API keys, or unnecessary sensitive personal data into CSVs stored in Git. If a migration requires controlled real data, use a separate transfer channel and security process.

## 3. Directory Layout So CLI, Spring Boot, and CI Find the CSV

Example Java project:

```text
src/main/resources/
└── db/
    └── changelog/
        ├── master.yaml
        ├── changes/
        │   ├── 001-create-customer-tier.yaml
        │   └── 002-upsert-customer-tier.yaml
        └── data/
            └── customer-tiers-2026-11.csv
```

The `master.yaml` file can include child changelogs:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer-tier.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-upsert-customer-tier.yaml
      relativeToChangelogFile: true
```

Because the changelog containing `loadUpdateData` resides in `changes/`, the relative path to the CSV is `../data/customer-tiers-2026-11.csv`. Set `relativeToChangelogFile: true` so Liquibase locates the CSV **from the location of the file containing the change type**, independent of the CLI's arbitrary working directory.

When running Spring Boot from a JAR, classpath resource names typically start with `db/changelog/...` without the `src/main/resources/` prefix. Ensure both YAML and CSV files are copied into the build artifact; merely existing in the source tree is not enough.

**Identifier note:** Liquibase identifies a changeset by `id`, `author`, and changelog path (or configured `logicalFilePath`). Moving files across classpath roots or changing how the CLI runs can affect filenames recorded in history. For already-deployed systems, inspect `FILENAME` in `DATABASECHANGELOG` before changing directory layouts.

## 4. Preparing the Target Table and Test Data

For a self-contained example, create the `customer_tier` table first via changeset `001`. The following changelog can live in `changes/001-create-customer-tier.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer-tier"
      author: "db-team"
      changes:
        - createTable:
            tableName: customer_tier
            columns:
              - column:
                  name: customer_code
                  type: VARCHAR(24)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: tier
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
              - column:
                  name: credit_limit
                  type: DECIMAL(14,2)
                  constraints:
                    nullable: false
              - column:
                  name: active
                  type: BOOLEAN
                  constraints:
                    nullable: false
              - column:
                  name: note
                  type: VARCHAR(255)
      rollback:
        - dropTable:
            tableName: customer_tier
```

In this example, `customer_code` is the table's true primary key. That lets Liquibase match each record and lets the DBMS enforce uniqueness even under concurrent writes.

To observe both the **update** and **insert** paths, on a *disposable test database*, run the table-creation changeset first, then stage two rows:

```sql
INSERT INTO customer_tier
    (customer_code, tier, credit_limit, active, note)
VALUES
    ('C001', 'BRONZE', 10000.00, TRUE, 'Old value'),
    ('C002', 'SILVER', 25000.00, TRUE, 'Not in CSV');
```

This is sample data for practice. In a real project, the table may already contain data and this test insert is unnecessary. Never run this `INSERT` in production just to prove the migration works.

## 5. Complete `loadUpdateData` Changelog

File `changes/002-upsert-customer-tier.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-upsert-customer-tier-2026-11"
      author: "db-team"
      comment: "Update customer tiers from verified CSV"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_tier
      changes:
        - loadUpdateData:
            file: ../data/customer-tiers-2026-11.csv
            relativeToChangelogFile: true
            tableName: customer_tier
            primaryKey: customer_code
            separator: ","
            quotchar: '"'
            encoding: UTF-8
            columns:
              - column:
                  header: customer_code
                  name: customer_code
                  type: STRING
              - column:
                  header: tier
                  name: tier
                  type: STRING
              - column:
                  header: credit_limit
                  name: credit_limit
                  type: NUMERIC
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
              - column:
                  header: note
                  name: note
                  type: STRING
```

Key components:

| Attribute | Meaning | Rule to Remember |
|---|---|---|
| `file` | CSV path | Must exist in the runtime artifact and be readable by ResourceAccessor |
| `relativeToChangelogFile` | Resolve CSV relative to current changelog | Keeps directory structure portable across local/CI/JAR |
| `tableName` | Target table for upsert | Table must exist with matching schema and compatible columns |
| **`primaryKey`** | One or more columns used to match rows | Must hold stable, unique values aligned with real data |
| `separator` | CSV column delimiter | Comma in this example; semicolon files must declare `;` |
| `quotchar` | Character enclosing fields containing delimiters | Double quote expressed as a single-quoted YAML string |
| `encoding` | Character encoding | Choose UTF-8 and verify Vietnamese text |
| `columns` | Maps CSV headers to table columns and types | Controls column naming and value parsing |
| `preConditions` | Pre-execution checks for the changeset | Does not replace full CSV or unique-key validation |

`header` is the column name in the CSV file; `name` is the target column name in the database. They may match or differ. For instance, if the CSV header is `customerCode` while the table uses `customer_code`, declare `header: customerCode` and `name: customer_code`.

In this example, `type` in the CSV mapping defines how Liquibase parses the **input value** (such as `STRING`, `NUMERIC`, `BOOLEAN`). It does **not** create or alter the database column type. Target column types were already defined by `createTable` or an earlier migration.

### 5.1. Expected Results After Execution

After a successful `update` on the test data from Section 4:

| `customer_code` | `tier` | `credit_limit` | `active` | `note` | Behavior |
|---|---|---:|---|---|---|
| `C001` | `GOLD` | 150000.00 | `true` | Priority customer, verified | **Updates** existing row |
| `C002` | `SILVER` | 25000.00 | `true` | Not in CSV | **Unchanged** |
| `C003` | `SILVER` | 30000.00 | `false` | New registration | **Inserts** new row |

`loadUpdateData` does not delete row `C002` simply because it is missing from the CSV. If you need full-sync behavior ("CSV is the complete desired state; delete any rows absent from it"), separately design logic to identify surplus rows, review impact, and delete safely. Never assume `loadUpdateData` has replace-all behavior.

### 5.2. The Matching Key Must Uniquely Identify One Row

`primaryKey: customer_code` names the column used to look up the row to update. Although the attribute is named `primaryKey`, the design must ensure **the matching key combination uniquely identifies a single row**. Ideally it matches the real primary key or has an appropriate unique constraint.

Risks to watch for:

- Two database rows share the same matching key → may update multiple rows or produce unexpected results if the DB does not enforce uniqueness.
- Two CSV rows share the same key → can cause repeated overwrites, errors, or order/SQL-generation-dependent outcomes; detect and resolve beforehand, **never rely on "last row wins"**.
- Empty keys, keys with whitespace, or casing differences → matching depends on parsing and database collation.
- Keys with leading zeros read as numeric → `000123` can turn into `123`, breaking matches.
- Mutable values used as keys (such as display names) → makes record tracking fail when data is edited.

For multi-tenant data, choosing a stable composite key like `tenant_id` + `code` is usually safer than `code` alone.

## 6. Using a Composite Key in `loadUpdateData`

Suppose table `tenant_config` has two columns `tenant_id` and `config_key` constrained as a composite unique key. CSV file:

```csv
tenant_id,config_key,config_value
10,theme,dark
10,timezone,Asia/Ho_Chi_Minh
11,theme,light
```

Corresponding changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-upsert-tenant-config"
      author: "db-team"
      changes:
        - loadUpdateData:
            file: ../data/tenant-config.csv
            relativeToChangelogFile: true
            tableName: tenant_config
            primaryKey: tenant_id,config_key
            encoding: UTF-8
            columns:
              - column:
                  header: tenant_id
                  name: tenant_id
                  type: NUMERIC
              - column:
                  header: config_key
                  name: config_key
                  type: STRING
              - column:
                  header: config_value
                  name: config_value
                  type: STRING
```

`primaryKey` accepts a comma-separated list of column names for composite keys; here `theme` can exist for multiple tenants, but one tenant cannot have two `theme` rows. Before using this pattern, `tenant_config` must exist with the proper constraint/key, and the input dataset must be verified to contain no duplicate `(tenant_id, config_key)` pairs.

Do not place arbitrary delimiters or whitespace in column names; check how your Liquibase version parses `primaryKey`. If a key field contains a comma **inside its value**, that is handled by the CSV parser; do not confuse it with the comma separating **column names** in the `primaryKey` attribute.

## 7. When Should You Update Only Without Inserting?

Some migrations may only update configuration on **already-existing rows**. Creating new records automatically could violate business logic. Some Liquibase versions support the `onlyUpdate` attribute on `loadUpdateData`:

```yaml
- loadUpdateData:
    file: ../data/customer-tiers-2026-11.csv
    relativeToChangelogFile: true
    tableName: customer_tier
    primaryKey: customer_code
    onlyUpdate: true
```

The snippet above is only the `changes` section and must be placed inside a valid `changeSet`. When supported by your Liquibase version, it restricts logic to updating existing rows, **without inserting** unmatched rows. If your project's version does not support it, choose another approach (such as conditional `update`, controlled SQL, or upgrading after testing).

**Do not use `onlyUpdate` as a way to silently ignore missing data.** If the CSV asserts all keys must already exist, verify unmatched key counts beforehand and fail the migration on anomalies. "Did not insert" does not mean "source fully validated."

Some teams use `loadUpdateData` in dev to seed data while allowing only updates in production. If you choose two different execution behaviors, model them cleanly as controlled changesets/deployment flows; avoid directly editing an already-deployed changeset and altering history and checksums.

## 8. Data Type Mapping and Special Values

CSV is purely text. When importing, explicitly specify types under `columns` and test against the target DBMS:

| CSV Data | Suggested Type | Risks to Check |
|---|---|---|
| `C001`, `000123` | `STRING` | Preserve leading zeros; avoid numeric coercion |
| `150000.00` | `NUMERIC` | Use consistent decimal point; check target column precision/scale |
| `true`, `false` | `BOOLEAN` | Do not confuse string `"false"` with boolean; verify parser-accepted literals |
| `2026-11-19` | `DATE` if applicable | Standardize date format; check target DATE/TIMESTAMP type |
| Vietnamese text | `STRING` | UTF-8, BOM, newlines, and column length |
| SQL expressions | Appropriate type/attribute, never default to `STRING` | Never feed untrusted expressions from CSV into SQL |

### 8.1. Blank Cells, Empty Strings, and `NULL`

Three cases can behave very differently:

1. Column omitted from CSV (though present in the table): the database may apply its column default on `INSERT` when no value is supplied.
2. Header includes the column, but the cell is blank: the parser/change type may apply specific rules, often requiring checking whether it becomes `NULL`.
3. Cell contains the literal characters `NULL` or quotes around an empty string: **never guess** whether the outcome is SQL `NULL`, string `"NULL"`, or `""`.

How empty values are interpreted depends on Liquibase version, column mapping type, and DBMS. Build test cases covering all variations: blank cells, quoted empty strings, literal `NULL`, and whitespace. Verify stored values with `SELECT`; do not tweak files purely by visual inspection of the CSV.

This is especially dangerous when updating existing rows: if a blank cell is interpreted as `NULL`, existing data may be **unintentionally cleared**. For columns that must not be overwritten, consider omitting them from the source file or separating the update logic. Never treat `loadUpdateData` as an "update non-null fields only" mechanism without verifying exact behavior.

### 8.2. Commas, Quotes, UTF-8, and Newlines

A CSV might contain:

```csv
customer_code,note
C010,"Customer ""VIP"", priority"
C011,"Multi-word note, with comma"
```

With `separator: ","` and `quotchar: '"'`, fields with internal commas are quoted; double quotes inside text are doubled per standard CSV rules. If a file uses semicolons as delimiters, update `separator` accordingly.

Common pitfalls:

- Excel exports CSV using a locale-dependent `;` instead of `,`, or alters decimal separators.
- CSV includes a UTF-8 BOM causing the first header to fail matching `customer_code`; verify BOM handling in your parser/version.
- A field contains a newline with malformed quoting, causing the parser to split one record across multiple rows.
- Date/time values contain time zones or regional formats unfamiliar to the parser/DBMS.
- Values containing `#` or strings resembling `null` are handled differently than expected.

Standardize a canonical CSV template in the repository, review file diffs per release, and avoid editing CSVs in spreadsheet apps that silently reformat types or strip leading zeros.

## 9. Checking Source Data Quality Before Applying

`loadUpdateData` does not replace a data validation pipeline. Verify:

| Check | Acceptance Criterion | Action on Failure |
|---|---|---|
| Header | Exact names, no duplicates, no extra/missing columns outside contract | Block release; fix CSV/mapping |
| Keys | Non-null, unique within file, valid format | Block upsert, investigate source |
| Types | Numbers/dates/booleans parse cleanly, no precision overflow, right units | Block before DML |
| Size | Row count and payload size within agreed limits | Consider batching or bulk loading tools |
| Value domain | `tier` in allowed catalog, `credit_limit >= 0` | Enforce via SQL constraints or pre-validation |
| Target data | Matching key is unique, table/columns already exist | Fix target schema or data first |
| Overwrite impact | CSV columns are authorized to overwrite existing values | Review with data owners |
| Provenance | File matches the right release/commit, contains no secrets | Halt deploy, fix source |

Example checking **target** data in PostgreSQL before upsert:

```sql
SELECT customer_code, COUNT(*) AS duplicate_count
FROM customer_tier
GROUP BY customer_code
HAVING COUNT(*) > 1;
```

If `customer_code` is already the primary key as in Section 4, the database prevents duplicates. For legacy tables without PK/unique constraints, cleanse data and add proper constraints before relying on that key for upserts.

Example checking invalid business values in a temporary source table, if your ETL loads the CSV into a staging table first:

```sql
SELECT *
FROM customer_tier_staging
WHERE customer_code IS NULL
   OR credit_limit < 0
   OR tier NOT IN ('BRONZE', 'SILVER', 'GOLD');
```

This is an **optional staging-table validation pattern**, not a table created automatically by `loadUpdateData`. When migrations are huge or require complex normalization, loading into staging and validating via SQL can be more reliable than direct CSV upserts.

## 10. `preConditions`: Checking the Database Before Migration

You can add preconditions to guarantee the target table and schema exist:

```yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      tableName: customer_tier
  - columnExists:
      tableName: customer_tier
      columnName: customer_code
```

The snippet above is a `changeSet` property (not a standalone changelog file). `onFail: HALT` stops execution if a check fails; `onError: HALT` stops if evaluating the check errors.

Preconditions inspect DB metadata and SQL conditions, but they are **not a complete CSV validator**. For example, `tableExists` cannot detect duplicate keys inside a CSV, validate date/time values, or prevent another process from altering rows while the migration runs.

In write-heavy environments, checking first and updating later can hit race conditions. `PRIMARY KEY`/`UNIQUE` constraints protect uniqueness, yet you still must account for transactions, locking, and how the application handles write conflicts.

## 11. Updating a CSV Does Not Re-Run the Changeset Automatically

Liquibase stores changeset history in `DATABASECHANGELOG`. For normal changesets without rerun attributes:

1. First `update`: Liquibase sees the changeset has not executed and runs `loadUpdateData`.
2. After success: Liquibase records changeset identity metadata, checksum, and status.
3. Subsequent `update`: once recorded, Liquibase normally **does not re-execute it** on app restarts or repeated runs.

Do not treat a CSV at a fixed path like a "live-synced" config table. **Editing values in a CSV after the changeset has run** can trigger checksum validation differences or version/change-type-dependent behavior, and must never be relied on as a mechanism for shipping new data releases.

### Recommended Rule: Immutable Released Data

Example:

```text
002-upsert-customer-tier.yaml   -> customer-tiers-2026-11.csv
003-upsert-customer-tier.yaml   -> customer-tiers-2026-12.csv
```

When tiers or limits must change next month, create a **new changeset** with a new `id` and a new CSV version rather than editing already-deployed changesets/CSVs. This gives you:

- Clear history: which release changed which data.
- Clean per-release diffs and review of overwrite authority.
- Protection against environment A applying the old CSV while environment B applies the new CSV for the first time under the same changeset identity.
- Easy error reproduction on a test database matching that release.

`runOnChange` or `runAlways` can cause a changeset to re-run under certain conditions, but they are **not the default choice** for "auto-syncing CSVs." They can cause repeated updates, overwrite legitimate production edits, and complicate auditing. Choose them only after understanding the exact semantics/checksum behavior of your Liquibase version and testing thoroughly.

## 12. Rollback and Preserving Prior Data Before Upsert

This is the most critical area for avoiding data loss. `loadUpdateData` can simultaneously **insert new rows** and **overwrite existing row values**. Liquibase cannot infer from the new CSV that `C001` previously had `tier = BRONZE`, `credit_limit = 10000.00`, and a specific note unless you saved a snapshot or prior values.

Therefore, **there is no automatic full-recovery rollback by default** for this kind of migration. A rollback that simply deletes all codes present in the CSV is **wrong** if any code already existed before the run: it would delete real existing rows instead of only removing newly inserted ones.

### 12.1. Distinguishing Three Impact Types

| `loadUpdateData` Impact | What Is Needed to Reverse It? |
|---|---|
| Updated existing `C001` | Prior values of **every modified column**, for that exact key |
| Inserted new `C003` | Exact list of **newly inserted rows** from that run |
| `C002` absent from CSV | No change to roll back |

For example, if you know for certain from a pre-migration snapshot that `C001` was `BRONZE` and `10000.00`, you can craft a rollback restoring `C001` and deleting only `C003` on a **test database with fixed state**:

```sql
-- Illustrates rollback logic, DO NOT auto-apply in production
UPDATE customer_tier
SET tier = 'BRONZE',
    credit_limit = 10000.00,
    active = TRUE,
    note = 'Old value'
WHERE customer_code = 'C001';

DELETE FROM customer_tier
WHERE customer_code = 'C003';
```

In practice, that script is only safe if you verify `C003` was genuinely **inserted** by this migration, no dependent references were created afterward, and `C001` received no valid post-migration updates from the application. Once data keeps changing, automatic rollback can wipe out valid writes.

### 12.2. Controlled Recovery Workflow

A stronger production workflow typically includes:

1. Pre-run: capture a snapshot of target rows matching CSV keys, separating existing rows from new keys; protect the snapshot with proper access controls and retention limits.
2. Lock down timing and write access: under concurrent traffic, define locking/maintenance windows or design non-destructive operations.
3. Execute on an equivalent database clone, testing mid-flight failure handling and recovery procedures.
4. Post-run: log inserted/updated row counts, reconcile values, and verify `DATABASECHANGELOG` metadata.
5. When recovery is needed: decide between rollback and a **forward-fix** via a new changeset accounting for post-deploy changes.

For potentially destructive or non-fully-reversible changes, document the limitations clearly in code reviews and release notes. `rollbackCount` or `rollbackToDate` cannot magically recover overwritten prior data.

## 13. Transactions, Performance, and Write Contention

A CSV with dozens of reference rows behaves very differently from one with millions of records. Factors to measure:

- **Rows × lookups**: missing indexes on matching keys can severely slow row lookups.
- **DBMS transaction support**: verify how Liquibase/driver executes statements and handles rollback on mid-flight errors.
- **Locks and write load**: updating a high-traffic table causes row-lock contention, latency spikes, or deadlocks.
- **WAL/redo logs and replication**: bulk updates generate heavy log volume and replication lag.
- **Triggers/defaults/updated_at columns**: each update may fire triggers or audit hooks; inspect effects beyond the direct CSV columns.
- **Data types and indexes**: modifying indexed, foreign-key, or unique-constrained columns is more expensive.
- **Retry safety**: if a job fails, inspect transaction state and Liquibase history before retrying.

For large data changes, consider a staging-table workflow, native DBMS bulk loading, and verified batched `UPDATE`/`INSERT` joins. `loadUpdateData` fits well when records have clear keys and manageable volume; never assume it is the fastest approach for every scale.

## 14. Verified Test Runs with the CLI

Assume JDBC connection, driver, and master changelog are configured in `liquibase.properties`. On a **test database**, run:

**Step 1 — Prepare schema:** run only table-creation changeset `001` and seed the two test rows `C001`, `C002`. Using the master layout in Section 3, you can deploy `001` in an initial pass before adding `002` to the exercise's master changelog.

**Step 2 — Validate changelog:**

```bash
liquibase --defaults-file=liquibase.properties validate
```

**Step 3 — Check pending changesets:**

```bash
liquibase --defaults-file=liquibase.properties status
```

**Step 4 — Preview planned SQL:**

```bash
liquibase --defaults-file=liquibase.properties update-sql
```

Inspect key matching, updates, and inserts from `loadUpdateData` in the SQL preview if your version and execution mode display full details. Never use the preview as the sole proof of final values: the actual database must still be tested.

**Step 5 — Execute when targeting the right database:**

```bash
liquibase --defaults-file=liquibase.properties update
```

**Step 6 — Reconcile data:**

```sql
SELECT customer_code, tier, credit_limit, active, note
FROM customer_tier
ORDER BY customer_code;
```

Expect `C001` updated to `GOLD`, `C003` newly created, and `C002` preserved. Then query history:

```sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM databasechangelog
WHERE id = '002-upsert-customer-tier-2026-11';
```

Lowercase metadata table/column names in the query merely follow PostgreSQL unquoted identifier rules; on other DBMSs, use the proper schema and identifier resolution rules. Once the changeset is recorded as successful, running `update` again must confirm no matching pending changes remain. **Never edit the CSV just to re-trigger the changeset.**

### 14.1. Recommended Data Test Cases

- Edit a value for an existing key → observe the update branch.
- Add a non-existent key → observe the insert branch.
- Remove a key from the CSV → verify that row **is not deleted**.
- Two CSV rows sharing `customer_code` → source validator must block before deploy.
- UTF-8 values with commas and double quotes → verify parser preserves exact content.
- Codes with leading zeros and numeric-looking strings → confirm stored as text.
- Numbers exceeding precision/scale, invalid booleans, oversized strings → migration must fail cleanly with clear errors.
- Empty CSV, missing file, and wrong headers → observe error messages and post-halt DB state.
- Keys differing in case or trailing spaces → verify collation and key-normalization policy.
- Re-running the same changelog → confirm `DATABASECHANGELOG` prevents unintended re-execution.

## 15. Running via Spring Boot and CI/CD

In Spring Boot, a common root changelog configuration is:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

When building the artifact, it must contain at least:

```text
BOOT-INF/classes/db/changelog/master.yaml
BOOT-INF/classes/db/changelog/changes/001-create-customer-tier.yaml
BOOT-INF/classes/db/changelog/changes/002-upsert-customer-tier.yaml
BOOT-INF/classes/db/changelog/data/customer-tiers-2026-11.csv
```

This is the standard layout inside an executable Spring Boot JAR; plain library JARs differ. If YAML files are copied while CSVs are excluded from packaging, runtime will fail to find the data file. Inspect resources inside the **packaged artifact**, not just inside the IDE.

In CI/CD, organize the pipeline as:

```text
Commit immutable changelog + CSV
       |
       v
Review CSV: headers, keys, types, values, sensitivity
       |
       v
Build artifact + verify YAML/CSV exist inside package
       |
       v
Validate + status + SQL preview on equivalent DB
       |
       v
Approval, snapshot, verify DB URL/schema/credentials
       |
       v
Update -> verify data and DATABASECHANGELOG
```

All environments should use **the exact same reviewed changelog and CSV**. Environment differences belong primarily in JDBC URL/schema, accounts, and secrets. If seed data should only run in specific environments, set intentional `contextFilter` or labels on the changeset, while understanding filter semantics; filters are not a security control. Never accidentally load demo data or fake records into production.

If the pipeline already runs a Liquibase job prior to deploy, decide whether Spring Boot should still run migrations at startup. Avoid two processes applying two different changelog/CSV sets to the same database; locking does not resolve inconsistent build artifacts.

## 16. Common Troubleshooting

| Symptom | Root Cause to Check | Fix |
|---|---|---|
| `CSV file not found` | Wrong relative path, file missing from classpath/JAR | Verify child changelog location, `relativeToChangelogFile`, and artifact contents |
| Header not recognized | BOM, casing mismatch, whitespace, or renamed header | Lock CSV schema; check `header`/`name` and encoding |
| Numbers/dates/booleans fail to parse | Locale, wrong format, or `type` setting | Standardize values; test columns on target DBMS and Liquibase version |
| Inserts duplicate row instead of updating | Unstable matching key, non-unique data, collation/whitespace mismatch | Check `primaryKey`, constraints, and source/target key values |
| No new rows inserted | Update-only mode enabled (if supported) or changeset skipped | Inspect `onlyUpdate`, `status`, context, and history |
| Rows absent from CSV remain | By design: upsert does not delete missing rows | Design a separate cleanup step if business rules require deletion |
| Existing data overwritten unexpectedly | CSV includes unmanaged columns, blank cells misinterpreted | Review data contract and authorized updatable columns |
| Edited CSV yet DB unchanged | Changeset already recorded in history and does not re-run | Create a new changeset/CSV for the next release |
| Checksum validation error | Edited deployed changeset/source or changed identity | Compare old revision, preserve immutability, analyze history |
| Upsert too slow or causes locks | High row count, unindexed key, heavy write load | Measure volume and consider staging/bulk SQL |
| Cannot roll back old values | No pre-update snapshot of affected rows | Plan snapshots/forward-fixes before deployment |
| Works locally, fails in Spring Boot JAR | CSV excluded from resources or path mismatch | Inspect final build artifact and ResourceAccessor |

## 17. Capstone Lab

On a disposable fresh database, execute sequentially:

1. Create `customer_tier` using `001-create-customer-tier.yaml`.
2. Insert the two test rows `C001`, `C002` from Section 4.
3. Save the CSV from Section 2 with `C001` to update and `C003` not yet present.
4. Write changeset `002` as in Section 5; verify the `../data/...` path and header/`type` mappings.
5. Run `validate`, `status`, and `update-sql`, reviewing expected overwrites.
6. Run `update`; use `SELECT` to verify both update/insert branches and that `C002` remained unchanged.
7. Run `update` again; observe the changeset does not re-run thanks to Liquibase history.
8. Create a test CSV containing two duplicate `customer_code` rows, a number using a decimal comma, and a code starting with 0; build a validation step that catches these before updating.
9. On a database clone, take a pre-upsert snapshot and rehearse restoring old row values without deleting pre-existing rows.
10. Create a **new changeset** for a subsequent data batch while keeping the deployed CSV and changeset intact.

### Pre-Merge / Pre-Release Checklist

- [ ] `loadUpdateData` chosen intentionally; understood that it **updates/inserts** and never auto-deletes rows missing from CSV.
- [ ] Matching `primaryKey` is stable, non-duplicate, non-null, and backed by an appropriate DB constraint.
- [ ] CSV has consistent headers, UTF-8 encoding, and accurate delimiter/quotchar.
- [ ] `STRING`/`NUMERIC`/`BOOLEAN`/date-time types tested on target DBMS.
- [ ] Tested codes with leading zeros, commas inside strings, blank cells, and `NULL`.
- [ ] Explicit rules defined for which columns may be overwritten by the CSV.
- [ ] Source data validated and free of unauthorized sensitive info.
- [ ] Directory layout checked and CSV verified inside the runtime artifact.
- [ ] `validate`, `status`, `update-sql`, and test run on an equivalent database passed.
- [ ] Accounted for write contention, performance, indexes, transactions, and log volume.
- [ ] Snapshot/rollback or forward-fix plan prepared for both inserted and updated rows.
- [ ] Deployed changesets/CSVs preserved immutable; every data change gets new history.
- [ ] Verified JDBC URL/schema, permissions, and a single migration runner in CI/CD/Spring Boot.

**Conclusion:** `loadUpdateData` is an effective way to update reference data from CSV when every row has a stable matching key and input data is validated upfront. However, a safe upsert takes more than YAML syntax: it requires protecting existing data, distinguishing updates from inserts, standardizing types, versioning CSVs and changesets, testing SQL on the real DBMS, and preparing recovery plans. Combining these principles with preconditions, checksums, and `DATABASECHANGELOG` history ensures data migrations in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` can be reviewed, verified, and deployed consistently across local, Spring Boot, and CI/CD.
