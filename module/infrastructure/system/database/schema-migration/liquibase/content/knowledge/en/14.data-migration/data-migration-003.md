# Loading CSV Data with loadData

Data in a system does not originate only from user actions. Many applications need **reference data** right from database initialization: country codes, status categories, unit-of-measure catalogs, shared configuration tables, or initial data for migrations. If environments enter this data manually, structure and content easily drift. Liquibase provides the **loadData** change type to read delimiter-separated data from a CSV file and insert rows into an existing table inside a versioned changeset.

This lesson belongs to the **Data Migration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Here, the focus is on formatting CSVs, declaring loadData, mapping columns and types, managing paths/encodings, testing on both fresh and existing databases, and controlling duplicate loads, rollbacks, and operations.

## 1. What loadData Does, and What It Does Not Do

**loadData** is a change type that reads a character-delimited data file—typically comma-separated—and inserts the records into a target table. It is normally placed inside a changeSet in a YAML, XML, or JSON changelog. Liquibase determines whether the changeset needs to run based on its identity and change history on the target database.

Example scenario: an application needs a country table containing a minimal list of countries for form dropdowns. One changeset creates the country table, and the next changeset loads the list via CSV. When provisioning a new environment, the reference records are created alongside the application version; when upgrading an older environment, Liquibase uses changeset history to avoid re-inserting an already-completed changeset during a normal update flow.

What loadData does **not** automatically guarantee:

- It does not design or create the table; the table and columns must already exist with appropriate types/constraints before loading.
- It does not check for and skip rows with duplicate keys by default. By nature, it performs **data loading**, not a general-purpose upsert.
- It does not cleanse bad data, infer foreign key relationships, or resolve inter-table dependency ordering.
- It does not automatically provide a safe data recovery plan on rollback.
- It does not enforce immutability of CSV contents deployed in earlier releases; the team needs discipline in managing files under source control.

When you need to update or insert by a stable key, consider **loadUpdateData**, dedicated SQL changesets, or an appropriate data synchronization workflow. Never switch mechanically from loadData to loadUpdateData, because updating existing records has completely different semantics from initial loading.

## 2. CSV Is a Data Contract, Not Just a Plain Text File

CSV (comma-separated values) usually consists of a header row followed by data rows. How Liquibase splits fields depends on the configured delimiter, quote character, and encoding.

Example **countries.csv** file:

~~~csv
code,name,region,active
VN,Viet Nam,APAC,true
JP,Japan,APAC,true
US,United States,AMER,true
~~~

This file describes four columns:

| CSV Column | Meaning | Expected Database Type | Example |
|---|---|---|---|
| code | Stable country code | VARCHAR(2) / primary key | VN |
| name | Display name | VARCHAR(120) | Viet Nam |
| region | Region group | VARCHAR(12) | APAC |
| active | Active status | BOOLEAN | true |

**The first row is typically the header.** Header names in the CSV must match your mapping declarations if you use the header attribute. Avoid typos, trailing/leading whitespace, or exporting extra unmapped columns.

A field containing a comma must be enclosed in double quotes when the delimiter is a comma:

~~~csv
code,name,region,active
VN,"Viet Nam",APAC,true
KR,"Korea, Republic of",APAC,true
~~~

A double quote inside a field is represented per CSV rules by doubling the quote inside a quoted field:

~~~csv
code,name,region,active
XX,"Sample ""quoted"" country",TEST,false
~~~

Do not split strings naively on every comma to "validate" a CSV: that approach breaks on commas inside quoted values. Use a quote-aware CSV parser or run the actual Liquibase flow in a test environment.

### 2.1. Choosing Encoding and Delimiters

CSV files should be saved consistently as UTF-8, especially if names contain Vietnamese diacritics or non-ASCII characters. Some spreadsheet tools export with a UTF-8 BOM or another encoding; inspect the header after exporting to prevent the first column name from being misparsed.

Many CSV exporters use semicolons instead of commas due to regional locale settings. If a file uses semicolons, declare the matching separator. Never assume a `.csv` extension guarantees commas are used.

For text fields containing newlines, check the parser, quoting, and formatting behavior of your specific Liquibase version. CSV does not have a single locale rule reliable enough across all numeric, date, and Boolean formats.

## 3. Preparing the Target Table Before Loading

Reference layout for a Spring Boot application:

~~~text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
├── changes/
│   ├── 001-create-country.yaml
│   └── 002-load-country.yaml
└── data/
    └── countries.csv
~~~

The master changelog coordinates the two steps in order:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-country.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-load-country.yaml
      relativeToChangelogFile: true
~~~

Step one creates the target table:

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
                  type: VARCHAR(2)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: VARCHAR(120)
                  constraints:
                    nullable: false
              - column:
                  name: region
                  type: VARCHAR(12)
                  constraints:
                    nullable: false
              - column:
                  name: active
                  type: BOOLEAN
                  constraints:
                    nullable: false
~~~

The country table uses **code as a stable primary key**, making it easy for reference data to link without assuming auto-increment IDs will match across local, staging, and production.

In real systems, table structures and constraints can be more complex. What matters is that **the table-creation changeset runs before the loadData changeset**, and every CSV column value is compatible with the table's types and data rules.

## 4. Writing a loadData Changeset in YAML

File **changes/002-load-country.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-load-country
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: country
      changes:
        - loadData:
            file: ../data/countries.csv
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
                  header: region
                  name: region
                  type: STRING
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
      rollback:
        - delete:
            tableName: country
            where: "code IN ('VN', 'JP', 'US')"
~~~

This is an **intentionally scoped** example: the CSV contains the three codes VN, JP, and US from Section 2. If the CSV changes its set of codes, rollback handling must be reviewed and updated via a new changeset rather than silently editing a deployed changeset.

### 4.1. Meaning of Key Attributes

| Attribute | Role | What to Verify |
|---|---|---|
| file | CSV resource to load | Correct name, directory, and presence in the build artifact |
| relativeToChangelogFile | Resolve file relative to the changelog containing loadData | Path works from both CLI and packaged JAR |
| tableName | Target table receiving data | Already exists before the changeset runs |
| schemaName | Target table's schema when explicit qualification is needed | Does not accidentally load into a same-named table in another schema |
| encoding | Character decoding for CSV | Matches UTF-8 or actual source encoding |
| separator | Field delimiter character | Matches CSV file, does not split quoted commas |
| quotchar | Character quoting CSV fields | Matches how the CSV exporter quotes fields |
| columns | Header/column/type mapping | No mismatched names, ordering, or types |
| usePreparedStatements | Option to use prepared statements when supported by the version | Consider data types, generated SQL, and performance |

Not every extended attribute behaves identically across all Liquibase versions. For advanced options such as filtering comment lines or NULL conventions, check the documentation and test on the exact runtime version in use.

### 4.2. How Do header, name, and type Differ?

In each column entry of loadData:

- **header** is the field name read from the CSV header row.
- **name** is the target column name in the database table.
- **type** guides Liquibase on how to interpret CSV values, such as STRING, NUMERIC, DATE, or BOOLEAN per the types supported by your version.

If the CSV header is country_code while the database column is named code, you can map it as:

~~~yaml
columns:
  - column:
      header: country_code
      name: code
      type: STRING
~~~

This snippet illustrates only one item in loadData's columns list. In a full changelog, declare the remaining columns accordingly.

Do not confuse **loadData's type** with SQL column definitions like VARCHAR(2) in createTable: one guides CSV value conversion, while the other defines the actual database column type. Verify both align.

## 5. Equivalent XML Form

If the project uses XML changelogs, loadData can be written as follows. Assume this XML file sits in the changes directory just like the YAML example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="002-load-country" author="database-team">
        <preConditions onFail="HALT" onError="HALT">
            <tableExists tableName="country"/>
        </preConditions>

        <loadData
            file="../data/countries.csv"
            relativeToChangelogFile="true"
            tableName="country"
            encoding="UTF-8"
            separator=","
            quotchar="&quot;">
            <column header="code" name="code" type="STRING"/>
            <column header="name" name="name" type="STRING"/>
            <column header="region" name="region" type="STRING"/>
            <column header="active" name="active" type="BOOLEAN"/>
        </loadData>

        <rollback>
            <delete tableName="country">
                <where>code IN ('VN', 'JP', 'US')</where>
            </delete>
        </rollback>
    </changeSet>

</databaseChangeLog>
~~~

In XML attributes, double quotes delimit attribute values, so a quote character is written using the XML entity **&quot;**. Keep the namespace URI and schemaLocation matched to the Liquibase version in use.

XML and YAML serve equivalent goals here. A project does not need to mix multiple formats for the same migration; pick a consistent, clear, and reviewable organization.

## 6. CSV Paths: Local, Relative to Changelog, and Classpath

Given this structure:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── changes/
│   └── 002-load-country.yaml
└── data/
    └── countries.csv
~~~

When **002-load-country.yaml** contains:

~~~yaml
file: ../data/countries.csv
relativeToChangelogFile: true
~~~

Liquibase resolves the resource relative to the child changelog containing loadData—moving up one level from changes and into data. If you relocate the child changelog, re-evaluate the relative path.

Common mistakes:

1. Works from the IDE but fails inside a JAR because the CSV was not packaged into resources.
2. Specifies paths relative to the terminal's working directory instead of the changelog containing loadData.
3. A master changelog includes multiple child changelogs, and the author assumes loadData paths are always relative to the master changelog.
4. Filename casing mismatches between Windows and Linux environments.
5. The CSV resides outside the deployment package/image or gets stripped by the build pipeline.

**Rule:** Package changelogs and CSVs together as a version-controlled resource bundle; inspect the actual JAR/image contents rather than testing paths only in development. Never bundle files containing sensitive data or credentials in resources for broad distribution.

## 7. Safe Data Mapping and Type Conversion

CSV is inherently plain text. Even when a field looks like a number or date, clarify its semantics before mapping.

### 7.1. Identifiers with Leading Zeros

For example, a postal code or branch code might be 00125. If declared as NUMERIC, conversion can strip the leading zeros. If it is an **identifier** rather than a numeric quantity, usually use STRING in loadData and VARCHAR/CHAR in the target table.

### 7.2. Numbers and Locale Formatting

Never assume `1,234` means one thousand two hundred thirty-four or decimal `1.234` across all locales. Standardize CSV formatting before committing to the changelog; for currency data, verify DECIMAL/NUMERIC precision in the target table.

### 7.3. Dates, Times, and Time Zones

For date columns, prefer explicit formats such as ISO 8601 per your runtime parser and DBMS configuration, rather than ambiguous forms like 03/04/26. Distinguish DATE, TIMESTAMP, TIMESTAMP WITH TIME ZONE, and your application's time zone policy. In multi-timezone environments, test the outcome instead of assuming automatic parsing behavior.

### 7.4. Booleans

Test the example's true/false values against loadData's BOOLEAN type and your DBMS. Do not assume `1`, `Y`, `Yes`, and `true` are interpreted identically across every Liquibase version.

### 7.5. Columns You Do Not Want to Import

Sometimes a CSV includes an internal notes field or auto-generated column the database does not need to ingest. Liquibase provides column configuration options to skip source columns in supported versions, but verify exact syntax/SKIP behavior and inspect the output. The cleanest approach for static data is normalizing the input CSV to contain only the columns actually needed.

Do not rely on automatic type inference for critical values. Declaring columns explicitly shows reviewers the CSV contract and reduces errors when someone re-exports the file later.

## 8. Blank Fields, NULL, and Empty Strings

Database **NULL** differs from an empty string, and both differ from the literal text `N-U-L-L`. This is a major source of loadData bugs.

A CSV might contain:

~~~csv
code,name,region,active
VN,Viet Nam,APAC,true
ZZ,Unknown,,false
~~~

The empty `region` cell on row ZZ may be interpreted differently depending on Liquibase version, column type, and configuration. Some versions support a placeholder convention for NULL values; exact conditions and attribute names must be checked against your version's documentation.

Safe design practices:

1. Clearly define which fields are nullable and which are required.
2. Establish a convention for representing NULL in CSV files and document it.
3. Never assume a blank cell is always an empty string or always SQL NULL.
4. Test with a small CSV covering blank cells, quoted values, and intended NULLs.
5. Verify actual loaded values using **IS NULL** and empty-string comparisons after loadData.
6. Enforce NOT NULL constraints in the schema for required fields, and check data before applying constraints to populated tables.

If a CSV originates from an external source, add an input validation step before loading to prevent misinterpreting empty fields.

## 9. Table Dependencies, Foreign Keys, and Load Order

Suppose a system has country and city tables, where city.country_code references country.code. If city loads before country, the foreign key will block the migration.

~~~mermaid
flowchart TD
    A["Create country table"] --> B["Load countries.csv"]
    C["Create city table"] --> D["Load cities.csv"]
    B --> D
    C --> D
    D --> E["Verify foreign keys and row counts"]
~~~

The diagram illustrates two dependencies: the schema must exist before loading, and **parent data must exist before child data** when constraints require it. When legacy data needs backfilling before adding foreign keys, the design sequence may differ; choose based on the real database state.

Use explicit includes or stable naming conventions so table creation, data loading, and constraint changesets execute in an easily reviewable order. includeAll merely loads files by resource rules; it does not construct a business dependency graph.

For production data migrations, distinguish clearly between:

- **Required reference data:** the same canonical code set used across all compatible environments.
- **Development seed data:** needed only in dev/test, typically never shipped to production.
- **Real customer data:** should not be treated as fixed seed files in changelog code, and never embed PII directly in the repository.

If using contexts or labels to filter dev seeds, verify that production changesets never depend on dev-only data.

## 10. Is loadData Safe to Re-Run?

The answer requires separating **changeset execution history** from **SQL loading behavior**.

In normal update mode, Liquibase does not re-execute a changeset already marked completed. That prevents re-inserting the same CSV from an already-applied changeset on application restart. However, **loadData itself does not detect already-existing records**.

If a changeset has never run on a database where the target table already contains code=VN, loading the CSV will hit a primary key violation. If the table lacks a unique key, it risks creating duplicate rows.

Do not default to **runAlways** or **runOnChange** for loadData. Those settings can cause data reloads or unpredictable divergence, and require understanding checksum behavior for the change type in your exact version.

### 10.1. Immutable Seed Data: Recommended Pattern

- Bind one CSV file to one changeset with a stable ID/author/path.
- Never edit files/changelogs already deployed to shared environments.
- When new codes are needed, create a new CSV and new changeset containing only the new rows.
- When modifying names or statuses of existing rows, create a separate update changeset with explicit conditions.
- Test both fresh database provisioning and database upgrades; both paths must reach a valid final state.

Datasets can evolve over multiple releases while keeping every step's history clear, reviewable, and auditable.

## 11. How Does loadUpdateData Differ from loadData?

Liquibase provides the **loadUpdateData** change type, typically used when applying CSV data by key to update existing rows and insert missing ones, depending on DBMS capabilities and Liquibase version.

Example expressing an intent to upsert the country catalog keyed by code:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-sync-country-labels
      author: database-team
      changes:
        - loadUpdateData:
            file: ../data/country-labels-v2.csv
            relativeToChangelogFile: true
            tableName: country
            primaryKey: code
            encoding: UTF-8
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
                  header: region
                  name: region
                  type: STRING
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
~~~

This is a **new** changeset, not an edit to the previously released loadData changeset. The v2 CSV must also be packaged and version-controlled separately.

| Criterion | loadData | loadUpdateData |
|---|---|---|
| Primary intent | Insert new records | Sync inserts/updates by key |
| When key already exists | May violate unique/PK if reloaded | Updates matching row per configuration |
| Key identification requirement | Should have constraints to protect data quality | Must declare matching key, usually via primaryKey |
| Risk | Duplicate rows, unintended inserts | Overwriting environment-specific adjustments in target |
| Testing | Row counts and keys after insert | Whether each column updates as intended and is DBMS-compatible |

**Upsert is not automatically the right strategy.** If production operators manually adjusted `name` under a valid policy, loadUpdateData could overwrite it. Determine the source of truth, which columns may be updated, and whether local values in target environments must be preserved.

## 12. Preconditions and Row-Count Verification

For fixed reference CSVs, check pre-existing state before loading to avoid cryptic errors. For example, on a fresh database, require that the country table exists and none of the three codes to be loaded exist yet:

~~~xml
<changeSet id="004-seed-country" author="database-team">
    <preConditions
        onFail="HALT"
        onError="HALT"
        onFailMessage="MIG-COUNTRY-001: A country code intended to be seeded already exists; inspect data and history before loading."
        onErrorMessage="MIG-COUNTRY-002: Unable to inspect country; check schema, permissions, and connection.">
        <tableExists tableName="country"/>
        <sqlCheck expectedResult="0"><![CDATA[
            SELECT COUNT(*)
            FROM country
            WHERE code IN ('VN', 'JP', 'US')
        ]]></sqlCheck>
    </preConditions>

    <loadData
        file="../data/countries.csv"
        relativeToChangelogFile="true"
        tableName="country"
        encoding="UTF-8"/>
</changeSet>
~~~

This check suits **a known seed set**. If a CSV holds hundreds of thousands of frequently changing rows, hardcoding every key in sqlCheck is impractical; use a dedicated staging and reconciliation workflow instead.

After loading the sample CSV, verify with:

~~~sql
SELECT code, name, region, active
FROM country
WHERE code IN ('VN', 'JP', 'US')
ORDER BY code;
~~~

And count the expected codes:

~~~sql
SELECT COUNT(*) AS loaded_reference_rows
FROM country
WHERE code IN ('VN', 'JP', 'US');
~~~

Counting exactly three rows is only a necessary condition. You must also verify names, regions, active flags, constraints, and any data rules the application relies on. Automate this with SQL tests or pipeline assertions.

## 13. Rolling Back CSV Data: Often Riskier Than Schema Rollback

With createTable, rollback can be dropTable, though that destroys data. With loadData, the inverse seems as simple as deleting the newly loaded rows. The catch is that after deployment, those rows may already be referenced by the application or edited by users.

Example rollback by stable code:

~~~yaml
rollback:
  - delete:
      tableName: country
      where: "code IN ('VN', 'JP', 'US')"
~~~

Consider at least four risks:

1. **Dependent data:** city or address may reference country.code; DELETE will violate FKs or cascade-delete data.
2. **Modified data:** operators may have updated name or region; rollback deletes the entire row rather than restoring prior values.
3. **Changed CSV:** if the code set changed without updating rollback, deletion may miss rows or delete the wrong ones.
4. **Data recoverability:** a successful delete cannot recreate the history of deleted rows.

An alternative is a **forward-fix**: add a corrective changeset to adjust data without deleting referenced keys. If rolling back critical data is mandatory, use backups/restores or snapshots and test against a representative environment.

Do not declare rollback as a mere formality; evaluate it against foreign key relationships and real data lifecycles.

## 14. Transactions, Performance, and Large CSVs

For a CSV with a few reference rows, loadData is usually straightforward. With millions of rows, it is a very different story:

- Number of INSERTs, support for prepared statements or batching, and Liquibase's version-specific implementation heavily affect runtime.
- Indexes and constraints on the target table add per-row write and validation overhead.
- Long database transactions increase WAL/redo log pressure, lock duration, and replication lag.
- Bad data near the end of the file can fail the changeset after consuming substantial resources.
- Atomicity on failure depends on DBMS, operation type, runInTransaction, and configuration; never assume every scenario rolls back cleanly automatically.

### 14.1. Options to Evaluate

**For small reference data:** loadData in a version-controlled changeset with proper constraints and post-deployment checks is clean and clear.

**For large datasets:** consider chunking, staging tables, native DBMS bulk-load mechanisms, monitored ETL, or a dedicated data job. You may need to separate schema migrations from long-running data migrations, with checkpointing, progress metrics, error handling, and dedicated rollback/forward-fix plans.

**For sensitive data:** avoid storing CSVs in the repository; enforce access control, encryption, and data governance, and keep real customer data out of logs and unapproved artifacts.

Never try to speed up loads by disabling constraints/FKs or skipping validation without a concrete plan to guarantee post-load integrity. A fast pipeline that ingests bad data costs far more to remediate.

## 15. Tracking Checksums and Deployed CSV Contents

Liquibase identifies changesets primarily by **ID, author, and changelog path** (or logicalFilePath when configured). DATABASECHANGELOG records execution status and checksums according to change-type support.

Teams should distinguish two types of edits:

1. **Editing changelog content:** can cause a checksum mismatch once a changeset has been deployed.
2. **Editing a referenced CSV file:** impact on checksums and re-execution can depend on the change type, version, and configuration. Do not guess that editing a CSV always triggers a reload—or is always safely ignored.

The most reliable governance rule is **never modify an already-released CSV**. Create a new file and changeset for each meaningful data change. In CI, you can check CSV checksums or hashes at the repository/artifact level to catch unintended file edits.

If an old CSV is accidentally edited, do not default to clear-checksums, runOnChange, or deleting rows from DATABASECHANGELOG to bypass the error. Verify what was actually deployed, inspect live environment data, and design an appropriate corrective migration.

## 16. Spring Boot, CI/CD, and Multi-Environment Integration

Common Spring Boot configuration with a YAML master changelog:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
~~~

The application requires Liquibase dependencies, JDBC driver, and datasource or dedicated Liquibase configuration. For loadData to work after packaging, both child changelogs and CSVs must reside inside the deployed artifact.

A CI/CD pipeline should verify in order:

1. **Repository and artifact:** correct changelogs, intentionally committed CSVs, UTF-8 encoding, no unauthorized secrets/PII.
2. **Schema:** target tables and columns exist with proper constraints before loadData changesets.
3. **CSV structure:** headers, column counts, separator, quoting, types, and NULL representation follow conventions.
4. **Liquibase validate:** configuration and changelogs match the active runtime.
5. **SQL preview:** inspect planned changes as supported; note that SQL generation may expose seed values in logs.
6. **Fresh install:** provision a database from scratch and verify the entire reference dataset.
7. **Upgrade:** upgrade a database with previous release history; ensure no duplicate inserts or data loss.
8. **Post-update checks:** row counts, sample queries, FK/unique constraints, and DATABASECHANGELOG.
9. **Recovery:** test rollback/forward-fix on a clone with representative data relationships.
10. **Production rollout:** execute migration via a coordinated process with logging, permissions, and monitoring.

CLI example once URL, user, driver, and changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

The update command applies real changes, so verify the exact target database before running. Command names, flags, and validation depth vary by Liquibase version; passing validate or SQL preview does not replace actual load testing on the target database.

If multiple Spring Boot replicas boot simultaneously, clarify which process owns migration execution. DATABASECHANGELOGLOCK coordinates Liquibase runs, but it does not replace throttling plans for large CSV loads.

## 17. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| CSV not found | Wrong file path/relativeToChangelogFile, resource missing from JAR | Check child changelog location, build artifact, and filename |
| Header mismatch | Renamed CSV columns, BOM, or extra whitespace | Inspect raw encoding/header and column mappings |
| Misaligned columns | Unquoted commas inside values, wrong separator | Fix CSV formatting, test parser on sample file |
| Garbled Vietnamese characters | Source file and encoding mismatch | Save as UTF-8, declare encoding, verify stored values |
| Type conversion error | Incompatible numeric/date/Boolean values | Normalize CSV formatting and declare explicit type mappings |
| NOT NULL violation | Blank cells/NULLs violate rules | Clarify runtime NULL representation and fix data |
| Duplicate key or unique violation | Reloading existing rows, duplicate keys in source | Check existing data, primary keys, and INSERT vs. upsert intent |
| FOREIGN KEY violation | Loading child data before parent data | Fix changeset ordering and verify reference keys |
| Works locally but fails in prod | Different schema, user, data, or DBMS version | Test with production-like config and state |
| Old CSV edited after release | Missing history immutability discipline | Restore released file; create a new changeset for changes |
| Rollback deletes critical data | DELETE ignores FKs or post-seed edits | Test rollback and prepare forward-fix/backup |
| CSV migration too slow | Large file, heavy indexes/constraints, huge transaction | Measure runtime; consider staging/bulk load/separate job |

Effective troubleshooting flow: **resource path → CSV content and encoding → mapping/types → table/constraint state → Liquibase history → generated SQL or loaded data**. Never fix errors by manually editing DATABASECHANGELOG.

## 18. Verified Hands-On Lab

On a PostgreSQL lab instance, create a dedicated database for this lesson and perform:

1. Create the master/changes/data layout from Section 3 using the country table with code as the primary key.
2. Create countries.csv with three rows—VN, JP, and US—saved as UTF-8; write a loadData changeset mapping all four columns.
3. Run validate, status, and SQL preview, then update on an empty lab database.
4. Query country and DATABASECHANGELOG to verify row counts, content, and changeset status.
5. Re-run update with the same changelog and confirm completed changesets do not insert duplicate data.
6. On a separate lab database, pre-insert code=VN and then run an unrecorded loadData changeset; observe the duplicate key error and explain the difference between changeset history and INSERT idempotency.
7. Test a CSV with a quoted comma inside name; then test a CSV with the wrong separator to practice diagnosing parse errors.
8. Test a code with leading zeros and explain why STRING should be used for identifiers.
9. Simulate updating a record's name via **a new changeset**, evaluating loadUpdateData with an appropriate primaryKey.
10. Test rollback on a copy containing only seed data and verify which rows are deleted; then explain why that rollback should not be used once city references country.
11. Package a test Spring Boot application, verify the CSV is actually inside the JAR, and confirm relativeToChangelogFile paths still resolve.

Completion criteria: the learner can explain how loadData reads and maps CSVs; distinguish loadData from loadUpdateData; design a changeset with sound ordering, preconditions, and rollback; diagnose encoding, NULL, duplicate key, and path issues; and verify final state using SQL.

## 19. Pre-Merge Checklist for loadData Migrations

| Question | Required Evidence |
|---|---|
| Is the CSV reference data permitted in the repository? | Source evaluation, access control, and security review |
| Are headers, separator, quotes, and encoding consistent? | Actual CSV inspection and parser test |
| Do target tables/columns exist with matching types? | Schema-creation migration executes first |
| Is the header/name/type mapping explicit? | Declared columns or verified convention |
| Are identifier codes preserved intact? | STRING/VARCHAR for codes with leading zeros |
| Have NULL and blank-field rules been tested? | Dedicated tests for blank/NULL edge cases |
| Does the dataset violate PK/unique/FK constraints? | Checks for duplicate keys and relationships |
| Do CSV paths remain valid after packaging? | Inspection of resources inside JAR/image |
| Are released changesets and CSVs kept immutable? | Policy enforcing append-only new migrations |
| Was loadData vs. loadUpdateData chosen intentionally? | Reviewed decision between INSERT and upsert |
| Is there post-load data verification? | SQL/assertions for row counts and values |
| Do both fresh install and upgrade pass? | CI/CD results on both database states |
| Could rollback destroy referenced data? | Rollback test and forward-fix/backup plan |
| Is it appropriate for dataset size/load? | Benchmarked runtime or dedicated bulk-load plan |

**Core principle:** loadData brings **a controlled CSV dataset** into Liquibase's migration history. To use it safely, treat CSVs as data contracts with explicit schemas, encodings, keys, and versions; keep released files immutable; test both fresh databases and populated upgrades; and design rollbacks/forward fixes around business constraints. Done right, loadData enables consistent deployments across local, CI, staging, and production without turning reference data into untraceable manual work.
