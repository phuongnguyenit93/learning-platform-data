# Loading Reference Data and Verifying Safe Re-runs

Many applications require a small, stable dataset to function properly: country codes, currencies, order statuses, permission groups, document types, or configuration catalogs. This is **reference data**. It is typically deployed alongside the schema because the application needs those codes and relationships immediately after the database is initialized or upgraded.

Liquibase supports loading data from CSV via `loadData` and syncing by primary key via `loadUpdateData`. However, the fact that a changeset is recorded in DATABASECHANGELOG does not mean a data-loading statement can be re-run arbitrarily. You must distinguish the safety of the `update` command at the changeset level from the idempotency of the data-writing operation itself. Misusing `runAlways`, `runOnChange`, identity keys, or rollbacks can cause reference data to be duplicated, overwritten, or lost.

This lesson belongs to the **Hands-on Practice** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This guide walks through designing reference CSV sets, choosing `loadData` vs. `loadUpdateData`, organizing immutable changesets, verifying loaded data, and testing re-runs on both fresh databases and databases with existing history.

## 1. What Is Reference Data?

Reference data describes a set of codes or catalogs shared across multiple parts of an application. It usually changes much less frequently than transactional data.

Examples:

| Category | Example | Characteristics |
|---|---|---|
| Country | VN, JP, US | Stable codes; display names may be updated |
| Currency | VND, USD, EUR | ISO codes, decimal precision |
| Status | PENDING, APPROVED, REJECTED | Application logic depends on the codes |
| Document Type | PASSPORT, INVOICE | Catalog used for validation |
| Permission Group | ADMIN, AUDITOR, SUPPORT | Can be linked to roles/permissions |
| Shipping Method | AIR, SEA, ROAD | Catalog used for business workflows |

Reference data typically has these characteristics:

- Small or moderate volume, suitable for packaging in source control.
- Has a stable key such as a code or business identifier.
- Shared across multiple environments with the same definition.
- Must be present before the application processes dependent transactional data.
- May require updates to descriptions or attributes across releases.
- Should not be unintentionally overwritten by user-generated data.

Not every slow-changing table is reference data. User-created records, transactional data, customer-specific settings, and data synced from external systems typically need their own lifecycle. Never put entire production datasets into migration CSVs.

## 2. Choosing Between loadData and loadUpdateData

Both change types read CSV files, but they serve different purposes.

| Change Type | High-Level Behavior | When Appropriate |
|---|---|---|
| `loadData` | Inserts rows from a CSV into a table | Initial data seeding or a dataset that only needs a one-time insert |
| `loadUpdateData` | Uses a primary key to update existing rows and insert missing rows | Syncing a reference dataset whose values may need updates across releases |

With `loadUpdateData`, declaring the primary key or corresponding identifying key is essential. Key values in the CSV must uniquely identify target rows. If keys are duplicated in the CSV or do not match the table's key model, execution may fail or produce unintended results.

Both change types still live inside changesets and are tracked by Liquibase history. During a normal `update`, an already-recorded changeset will not automatically re-run simply because the CSV changed on the filesystem.

**Do not choose `loadUpdateData` solely because "Update" is in its name.** If the data is a one-time immutable seed with no intention of re-syncing, `loadData` in a single-run changeset can be clearer. When existing records must be updated by a stable key, `loadUpdateData` is usually more suitable.

## 3. Designing the Reference Table Before Creating CSVs

Example country table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-country
      author: database-team
      changes:
        - createTable:
            tableName: country
            columns:
              - column:
                  name: code
                  type: VARCHAR(3)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: true
                  constraints:
                    nullable: false
~~~

The primary key `code` is a stable country code. The display name can be updated without changing identity. The `active` column represents usage state; deactivating a code is usually safer than deleting it outright if transactional tables reference it.

Before loading data, determine:

- Which primary key or natural key identifies a row.
- Whether key values are unique and stable across releases.
- Which columns are migration-managed and which are user-managed.
- Whether NULLs are allowed.
- What defaults apply when the CSV omits a column or value.
- Whether foreign keys from business tables reference this reference table.
- How to retire a code that is already referenced.

Do not use display names as keys if names can change or collide. Prefer stable business codes.

## 4. Organizing CSVs and Resource Paths

A manageable layout:

~~~text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      changes/
        001-create-country.yaml
        002-load-country-reference.yaml
        003-update-country-names.yaml
      data/
        countries-v1.csv
        countries-v2.csv
~~~

Child changelogs can reference CSVs relative to themselves:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-load-country-reference
      author: database-team
      changes:
        - loadData:
            file: ../data/countries-v1.csv
            relativeToChangelogFile: true
            tableName: country
            encoding: UTF-8
            separator: ","
            quotchar: '"'
            columns:
              - column:
                  header: code
                  name: code
                  type: STRING
              - column:
                  header: name
                  name: name
                  type: STRING
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
~~~

If the changeset file resides in `db/changelog/changes`, the path `../data/countries-v1.csv` resolves to `db/changelog/data/countries-v1.csv`.

Using `relativeToChangelogFile: true` keeps paths independent of the shell's current working directory. When running from an IDE, CLI, executable JAR, or container, ensure CSVs are packaged alongside the changelogs. File and directory names must match exact casing, especially when building on Windows and running on Linux.

## 5. Defining Headers and Column Mappings

Example CSV:

~~~csv
code,name,active
VN,Viet Nam,true
JP,Japan,true
US,United States,true
~~~

In the `columns` declaration:

- `header` is the column name in the CSV header row.
- `name` is the target column name in the database.
- `type` specifies the data type Liquibase uses when reading values.

You can map a header whose name differs from the database column. For example, if the CSV uses `country_code` while the table uses `code`, declare `header` and `name` accordingly. Do not rely on positional column order when explicit headers can be declared, as reordering CSV columns could misalign data.

If column configuration is omitted, Liquibase can infer mappings from headers in supported cases. For important migrations, explicit declarations help reviewers see exactly where data goes.

## 6. Encoding, Delimiters, Quotes, and Empty Values

CSV is a simple format that easily breaks when data contains Unicode, commas, quotes, or newlines.

Example:

~~~csv
code,name,active
VN,"Việt Nam",true
US,"United States, of America",true
JP,"Japan ""Nihon""",true
~~~

Items to standardize:

- **encoding:** consistently use UTF-8 across source and runtime.
- **separator:** field delimiter, typically a comma.
- **quotchar:** character enclosing values that contain separators or special characters.
- **header:** column names in the first line when the file has a header.
- **newline:** standardize line endings when generating CSVs.
- **BOM:** avoid unintended BOMs that corrupt the first header name.
- **empty/NULL values:** clearly define representation and verify behavior on your Liquibase version.

Do not assume an empty CSV cell means the same thing under every configuration. Empty strings, NULLs, and omitted values can behave differently. If you need to represent NULL explicitly, use a placeholder supported by your Liquibase version or design a separate file/changeset, then verify actual stored data via SQL.

For Vietnamese text, verify both the UTF-8 bytes and the content after loading. A file that looks right in an editor may store corrupted characters if built or read with a different encoding.

## 7. Loading Initial Data with loadData

Example changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-seed-country
      author: database-team
      changes:
        - loadData:
            file: ../data/countries-v1.csv
            relativeToChangelogFile: true
            tableName: country
            encoding: UTF-8
            separator: ","
            quotchar: '"'
            columns:
              - column:
                  header: code
                  name: code
                  type: STRING
              - column:
                  header: name
                  name: name
                  type: STRING
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
~~~

When the changeset executes for the first time, Liquibase reads the CSV and inserts rows into the table. Once recorded in DATABASECHANGELOG, normal `update` runs skip that changeset.

This mechanism prevents seed data from being re-inserted on every application startup. However, it also means **editing an old CSV does not automatically update data in already-deployed databases**. If the catalog needs changes, create a new changeset with a newly versioned data file or an intentional update operation.

Never set `runAlways: true` on a `loadData` changeset just to re-read the CSV on every update. Re-running it can insert duplicates or cause primary key violations.

## 8. Updating and Inserting by Key with loadUpdateData

When existing reference data must be updated by a stable code, use `loadUpdateData`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-sync-country-reference
      author: database-team
      changes:
        - loadUpdateData:
            file: ../data/countries-v2.csv
            relativeToChangelogFile: true
            tableName: country
            primaryKey: code
            encoding: UTF-8
            separator: ","
            quotchar: '"'
            columns:
              - column:
                  header: code
                  name: code
                  type: STRING
              - column:
                  header: name
                  name: name
                  type: STRING
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
~~~

According to `loadUpdateData` semantics, Liquibase uses the declared key value to identify rows:

- Key already exists: updates the supplied values according to the change type's behavior.
- Key does not exist: inserts a new row.
- Row exists in the database but is absent from the CSV: should not be assumed to be automatically deleted.

Example new CSV version:

~~~csv
code,name,active
VN,Viet Nam,true
JP,Japan,true
US,United States of America,true
SG,Singapore,true
~~~

If the table already contains VN, JP, and US, this changeset can update US's name and insert SG. Other rows not listed in the file should not be treated as deleted; to retire a code, represent it as an explicit change such as `active=false` if that aligns with business rules.

### 8.1. The Key Must Be Truly Unique

If `primaryKey: code` is declared but the table lacks a corresponding unique/primary-key constraint, duplicate rows can make row targeting ambiguous or cause errors. The declared key must reflect a unique identifier enforced by the database.

For composite keys, verify syntax and support in your exact Liquibase version; do not assume a comma-separated list of column names works identically across all versions. Test against the real DBMS.

## 9. Distinguishing Update Idempotency from Data Idempotency

This is the most critical distinction when discussing "safe re-runs".

**At the Liquibase level:** a normal `update` compares changesets against DATABASECHANGELOG. Previously recorded changesets will not re-run as new changesets.

**At the data level:** if the data-loading section executes again, results may differ. `loadData` typically inserts rows and can hit duplicate-key errors. `loadUpdateData` upserts by key, making it better suited for certain intentional sync workflows, yet it can still overwrite values modified by the application or operators.

Example:

| Scenario | loadData | loadUpdateData |
|---|---|---|
| First run, key does not exist | Inserts row | Inserts row |
| Re-execution with identical data | Can hit duplicate key | Can re-update by key |
| Description changes in CSV | Completed changeset does not auto-rerun | Does not auto-update unless changeset re-executes |
| Row exists in DB but absent in CSV | Not deleted | Should not be assumed auto-deleted |
| User modified a field | Re-run may conflict | Can overwrite the synced field |

Never use the word "idempotent" without specifying which level you mean. An `update` command may skip an executed changeset, yet the underlying data operation inside that changeset could still be unsafe if re-executed.

## 10. runAlways and runOnChange Can Alter Behavior

Understand these two attributes before attaching them to data-loading changesets:

- `runAlways: true`: the changeset executes on every qualifying update, per Liquibase behavior.
- `runOnChange: true`: the changeset re-runs when the checksum of its contents changes, per Liquibase's checksum mechanism.

Putting `runAlways` on `loadData` causes every update to attempt re-inserting the CSV and produce duplicates. Putting it on `loadUpdateData` reapplies CSV data and can overwrite values changed in the database. Use it only when this is an explicitly designed and tested sync policy.

With `runOnChange`, do not assume editing an external CSV always triggers change detection as expected. How checksums incorporate external resources and exact behavior must be verified on your Liquibase version. A more traceable strategy is keeping versioned CSV files immutable and creating a new changeset for each data update batch.

Never edit an already-deployed changeset just to force a re-run. Doing so causes checksum mismatches or history divergence across environments.

## 11. Managing Immutable CSV Versions

Instead of continually editing `countries.csv`, use versioned or release-tagged names:

~~~text
data/
  countries-v1.csv
  countries-v2.csv
  countries-v3.csv
~~~

Each file maps to its corresponding changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-load-country-v1
      author: database-team
      changes:
        - loadData:
            file: ../data/countries-v1.csv
            relativeToChangelogFile: true
            tableName: country
            encoding: UTF-8

  - changeSet:
      id: 020-update-country-v2
      author: database-team
      changes:
        - loadUpdateData:
            file: ../data/countries-v2.csv
            relativeToChangelogFile: true
            tableName: country
            primaryKey: code
            encoding: UTF-8
~~~

This example illustrates keeping old files intact and adding new files. In a real project, explicitly declare `columns`, `separator`, `quotchar`, and data types matching the CSV.

Benefits:

- Exact traceability of data per release.
- Inputs to previously deployed changesets remain untouched.
- Easy to diff two catalog versions.
- Easy to reproduce fresh installs.
- Easy to investigate discrepancies between staging and production.

Released CSVs should be treated as an immutable part of the migration artifact.

## 12. Do Not Sync Deletions by Removing Rows from CSV

A common misconception is that deleting a code from a newer CSV makes Liquibase delete the matching row from the database. `loadUpdateData` should not be treated as an automatic full-table mirror.

When a code is no longer used, decide:

- Can it be marked inactive?
- Are transactional records referencing it?
- Do foreign keys prevent deletion?
- Might older application instances still send that code?
- Must it be retained for historical display?

Example changeset to deactivate a code:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-deactivate-obsolete-country
      author: database-team
      changes:
        - update:
            tableName: country
            columns:
              - column:
                  name: active
                  valueBoolean: false
            where: code = 'XX'
~~~

This is an explicit change. Verify that code XX exists and that the inactive semantics match application expectations. If physical deletion is required, design a separate changeset with preconditions, dependency checks, and rollback/backup plans.

## 13. Preconditions Before Loading Data

Preconditions prevent loading data into a table that has not been created yet or has the wrong structure. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-load-country-v1
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: country
      changes:
        - loadData:
            file: ../data/countries-v1.csv
            relativeToChangelogFile: true
            tableName: country
            encoding: UTF-8
~~~

This precondition confirms the table exists. It does not prove:

- The `code` column has the right data type and constraints.
- The CSV contains no duplicate keys.
- Data does not already exist.
- Foreign keys from other tables will remain valid.
- Every code in the CSV conforms to business rules.

For critical datasets, additional structural and validity checks may be warranted before loading. However, avoid writing a full-table-scan `sqlCheck` when only a small invariant needs verification. Measure cost against representative data and keep conditions meaningful.

Never use `onFail: MARK_RAN` simply to skip seed data when a table does not exist or data is invalid. With `MARK_RAN`, history records the changeset as executed even though no data was loaded. That easily causes hard-to-diagnose failures in dependent changesets.

## 14. Validating CSV Data Before Deployment

Before committing a CSV to a changelog, verify:

1. Header includes all required columns.
2. No empty primary keys.
3. No duplicate keys.
4. Data types match the schema.
5. Boolean/Date/Number values follow formats supported by Liquibase/DBMS.
6. Strings containing commas, quotes, and Unicode are properly escaped.
7. NULL/empty values follow a clear convention.
8. Lengths do not exceed column limits.
9. Foreign keys reference existing codes.
10. No duplicate rows or conflicting business semantics.

Examples of data errors:

~~~csv
code,name,active
VN,Viet Nam,true
VN,Vietnam,true
,Unknown,true
JP,Japan,yes
~~~

The file above has a repeated `VN` code, an empty key, and a Boolean value outside the chosen convention. Do not wait until a production update to catch these. Validate CSVs during review/build and re-verify on a test database.

## 15. Post-Load Verification with SQL Assertions

After migration, verify both row counts and contents.

Check required codes:

~~~sql
SELECT code, name, active
FROM country
WHERE code IN ('VN', 'JP', 'US')
ORDER BY code;
~~~

Check unique code count:

~~~sql
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT code) AS distinct_codes
FROM country;
~~~

Check for blank keys:

~~~sql
SELECT COUNT(*)
FROM country
WHERE code IS NULL OR code = '';
~~~

Check for missing referenced codes:

~~~sql
SELECT DISTINCT o.country_code
FROM customer_order o
LEFT JOIN country c ON c.code = o.country_code
WHERE o.country_code IS NOT NULL
  AND c.code IS NULL;
~~~

Queries must be adapted to your DBMS, schema, and business rules. Total `COUNT` alone does not prove data correctness; compare specific codes and values. For large catalogs, an expected code set or managed hash can help detect drift, though you still need a way to inspect individual rows.

## 16. Verifying Safe Re-runs at the Changeset Level

A test suite should distinguish these cases:

### First Run on a Clean Database

- Create schema and reference table.
- Run `update`.
- Confirm row count and values.
- Confirm the data-loading changeset appears in DATABASECHANGELOG.

### Second Update Run

- Run the same artifact against the same database.
- Confirm completed changesets do not re-execute during a normal update.
- Confirm no duplicates or unexpected modifications occurred.
- Reconcile DATABASECHANGELOG.

### Upgrading CSV in a New Release

- Create a new changeset and a newly versioned CSV file.
- Run `update`.
- Confirm new codes are inserted and target attributes are updated.
- Confirm user-managed data outside scope was not overwritten.
- Confirm codes absent from the CSV were not automatically deleted.

### Testing Intentional Repeated Execution

If the design uses `runAlways` or a process that re-invokes `loadUpdateData`, write dedicated tests proving:

- Identity keys do not create duplicates.
- Values update accurately.
- Fields omitted from CSV behave as intended.
- User-managed data is not overwritten.
- Retrying after failure does not leave a half-completed state.

Never simulate a "re-run" by deleting DATABASECHANGELOG on a database that already has the schema. That breaks the relationship between history and actual state.

## 17. DATABASECHANGELOG and the Data Load Trail

Liquibase records changesets in DATABASECHANGELOG. You can inspect:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
WHERE id IN (
    '010-load-country-v1',
    '020-update-country-v2'
)
ORDER BY orderexecuted;
~~~

Verify:

- Correct ID and author.
- Correct filename/logical path.
- `EXECTYPE` matches the execution.
- Checksum has not changed unintentionally.
- Timestamp and order align with the release.

A history record proves Liquibase recorded the changeset under its mechanism; it does not prove every CSV row was loaded correctly. Combine history checks with SQL assertions on the data table.

If a changeset was `MARK_RAN`, data may not have been loaded. If a changeset failed midway, history might not record completion while the database may contain partial data depending on transaction/DBMS behavior. Investigate both sides before retrying.

## 18. Rolling Back Reference Data

Rolling back data requires greater caution than rolling back a newly created table. Reference codes may already be used by transactions or other tables after the migration runs.

Before rolling back, determine:

- Which rows were created by the changeset.
- Which rows existed prior to the migration.
- Which rows were updated by the changeset.
- Whether foreign keys or transactional rows reference them.
- Whether manual edits occurred post-deploy.
- Whether prior values can be restored accurately.

Do not drop or wipe the entire `country` table to roll back a CSV if the table already holds subsequently created data.

For newly seeded data with no consumers yet, you can write a rollback deleting the exact set of codes inserted by the changeset, after checking dependencies. For changesets that update names or statuses on existing rows, rollback requires knowing the previous values; if those were not saved, you cannot restore accurately from the new CSV alone.

In many cases a forward-fix is safer than a rollback—for instance, correcting an erroneous display name in a new changeset. Test rollbacks on a database with representative data before applying them in critical environments.

## 19. Deployment Order and Foreign Keys

If business tables reference the reference data via foreign keys, the parent table must be populated before loading child data.

Example:

~~~text
country
  |
  +-- customer
        |
        +-- customer_address
~~~

Sensible order:

1. Create the `country` table.
2. Load country codes.
3. Create the `customer` table and foreign keys if dependencies require it.
4. Load customer data.
5. Load `customer_address` referencing customer.

If adding a foreign key after data already exists, validate all referenced values before enabling the constraint. Never use preconditions to skip an FK merely because one environment has missing data; determine how to clean or map the data instead.

## 20. Environment-Specific Reference Data

Some data is identical across all environments; other data is environment-specific:

- Country codes, currencies, status types: typically shared.
- Test service accounts: test environments only.
- Endpoint URLs, secrets, API keys: should never be packaged in shared reference CSVs.
- Tenant IDs or customer configurations: may differ by environment/customer.
- Demo data: load only under the appropriate context.

You can use `context`/`label` to isolate dev/test-only data:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 090-load-demo-categories
      author: database-team
      context: dev
      changes:
        - loadData:
            file: ../data/demo-categories.csv
            relativeToChangelogFile: true
            tableName: category
            encoding: UTF-8
~~~

Ensure demo data never runs in production due to a pipeline passing the wrong context. Verify effective context/label and DATABASECHANGELOG per environment.

## 21. Testing with Testcontainers

Testcontainers enables running changesets on the real DBMS, testing CSV encoding, data types, unique keys, and transaction behavior.

A test suite should cover:

- Completely fresh database.
- Database already containing a subset of reference codes.
- Rows with duplicate keys.
- CSVs with Unicode and quotes.
- CSVs with conventional empty/NULL values.
- Foreign keys referencing nonexistent codes.
- Second `update` run.
- New release using a newly versioned CSV.
- Retry after failure.
- Rollback or forward-fix on data with active consumers.

For PostgreSQL, tests can use `PostgreSQLContainer` and Spring Boot `DynamicPropertySource` to configure the datasource. Assertions should verify row values, unique constraints, and DATABASECHANGELOG.

Do not rely solely on green tests against H2. Boolean types, collations, constraints, SQL, and driver behavior can differ from the production DBMS.

## 22. Common Errors and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Duplicate key on `loadData` | Duplicate key in CSV or changeset re-executed | Check keys and history; do not casually enable `runAlways` |
| `loadUpdateData` fails to update expected row | Wrong `primaryKey` or header mapping | Reconcile key values and column mappings |
| CSV data changed but DB unchanged | Changeset already recorded; `update` does not re-run | Create a new changeset with a newly versioned file |
| Old rows not deleted | `loadUpdateData` is not a mirror/delete sync | Create an explicit deactivate/delete changeset if valid |
| Corrupted Unicode | Incorrect encoding or BOM | Standardize UTF-8 and test the packaged artifact |
| Blank values become NULL or empty string unexpectedly | Undefined CSV semantics | Establish clear rules and assert on the real DBMS |
| FK violation | Child data loaded before parent reference table | Order changesets and check keys |
| Unique violation | CSV or database contains duplicate codes | Clean and validate before loading |
| Retry reports object/data already exists | Previous run partially committed | Inspect schema/data/history before retrying |
| Rollback deletes in-use data | Deletes seeded rows that already have consumers | Design conditional rollback or forward-fix |
| Production data differs from test | CSV overwrote fields unexpectedly | Define column ownership and test upgrades on representative data |

## 23. Hands-on Exercise: Safely Loading a Country Catalog

Use a lab database or Testcontainers. Do not use production.

### Step 1 — Create the Table

Create the `country` table with `code` as primary key, plus `name` and `active`. Verify constraints in the DBMS.

### Step 2 — Create CSV v1

Create `countries-v1.csv` containing VN, JP, and US. Use UTF-8, clear headers, and unique codes.

### Step 3 — Load with loadData

Create changeset `010-load-country-v1` with `relativeToChangelogFile=true`, UTF-8 encoding, and explicit column mappings. Run `update`.

### Step 4 — Verify Data

Query each code, comparing names and `active`. Check row count and distinct codes. Check DATABASECHANGELOG.

### Step 5 — Run Update a Second Time

Run the same artifact again. Confirm changeset 010 does not re-execute in a normal update and produces no duplicates.

### Step 6 — Create CSV v2 and a New Changeset

Create `countries-v2.csv` with an updated name for US and a new code SG. Use `loadUpdateData` with `primaryKey: code` in changeset 020.

### Step 7 — Verify Updates and Inserts

Confirm US was updated, SG was added, and VN/JP retained their expected values. Add a code directly in the database and prove it is not automatically deleted just because it is absent from the CSV.

### Step 8 — Simulate Bad Data

Create a CSV with a duplicate code or invalid type value. Run it on the lab database, observe the error, and inspect history and data after failure. Restore the fixture and re-run after fixing.

### Step 9 — Test Rollback

Inspect rollback SQL or the rollback mechanism for your Liquibase version. Test on a lab database where reference rows are already used by another table. Identify which rollbacks are safe and when a forward-fix is required.

### Step 10 — Write a Report

Document CSV artifact versions, changeset IDs, expected vs. actual row counts, updated/inserted codes, second update results, failure outcomes, and rollback behavior.

Completion criteria: the learner can explain the difference between `loadData` and `loadUpdateData`, design stable keys, prove a second update does not re-load completed changesets, and handle newly versioned CSVs without unintended deletions or overwrites.

## 24. Pre-Release Checklist for Reference Data

| Question | Required Evidence |
|---|---|
| Is this truly reference data? | Owner, lifecycle, and consumers identified |
| Are identity keys stable and unique? | Primary/unique key and CSV validation |
| Chosen the right `loadData` vs. `loadUpdateData`? | Clear insert-only vs. upsert goal |
| Are CSVs immutable per release? | Versioned files and new changesets |
| Are headers/mappings/types accurate? | Changelog columns reviewed |
| Are UTF-8, delimiter, and quotes correct? | Artifact re-read and Unicode tested |
| Are NULL/empty conventions defined? | Boundary data tested on real DBMS |
| No duplicate keys or invalid rows? | CSV validation |
| Foreign keys loaded in the right order? | Dependencies and assertions |
| Is `runAlways`/`runOnChange` intentional? | Re-run impact analysis |
| Could user data be overwritten? | Column ownership and upgrade tests |
| Could rows absent from CSV be mistaken for deletes? | Explicit deactivate/delete policy |
| Is DATABASECHANGELOG recorded properly? | ID/author/path/EXECTYPE |
| Is a second update safe? | Re-run test results |
| Does rollback preserve referenced data? | Rollback/forward-fix tested |
| Do both fresh install and upgrade pass? | Testcontainers on production-like DBMS |
| Does the packaged artifact include all CSVs? | Resources verified inside JAR/container |

**Final Principle:** Reference data must have stable keys, release-immutable CSV files, and changesets managed via Liquibase history. Use `loadData` for intentional one-time seeds; use `loadUpdateData` when upserting by key with controlled overwrite ownership. Explicitly verify NULL semantics, encoding, duplicate keys, foreign keys, and rollback behavior. Never confuse `update` skipping an already-executed changeset with the underlying data load itself being safe on re-execution. Release only after testing fresh installs, upgrades, second updates, and newly versioned CSVs against the target DBMS.
