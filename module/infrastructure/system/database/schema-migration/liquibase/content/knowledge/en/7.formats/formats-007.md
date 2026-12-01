# Coordinating Multiple Formats in a Single Project

## 1. Context and Goals

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners practice managing schema and data changes with Liquibase: organizing changelogs and changesets, using preconditions, verifying checksums and deployment history, preparing rollbacks, coordinating multiple environments, and integrating with Spring Boot or CI/CD. A real-world project does not have to restrict itself to a single file format. A team can write table-creation migrations in XML, seed data in YAML, define changes in JSON, and use SQL when needing dialect-specific DBMS syntax.

Liquibase supports multiple **changelog formats**. These formats differ in representational syntax, yet all are ultimately parsed by Liquibase into changes applied to the database. The essential skill is combining them into **one consistent deployment history stream**: specifying an entry point, controlling execution order, referencing resources properly, keeping changeset identifiers stable, and verifying results across every environment.

After this lesson, you will be able to:

- Distinguish XML, YAML, JSON, and formatted SQL changelogs from plain SQL/CSV files used solely as input data.
- Organize a root changelog referencing child changelogs in different formats.
- Determine execution order, relative paths, and resource handling in a JAR or CLI run.
- Understand the role of `id`, `author`, changelog paths, and checksums when changing formats.
- Design consistent preconditions, rollbacks, and CI/CD workflows for mixed-format migrations.

## 2. File Types That Can Coexist in the Same Repository

| File Type | Typical Role | Advantages | Considerations |
|---|---|---|---|
| XML changelog (`.xml`) | Declares changesets using XML tags and attributes | Explicit structure; schema supports validation tooling | Tag-heavy; verbose with many columns or changes |
| YAML changelog (`.yaml`, `.yml`) | Declares changesets using key–value and list structures | Readable, minimal punctuation; convenient to review | Sensitive to indentation and value type inference |
| JSON changelog (`.json`) | Declares changesets using objects and arrays | Suits generated configs and machine processing | Braces-heavy; easy to mistype types or array nesting |
| Formatted SQL changelog (`.sql`) | Writes SQL with Liquibase directive comments | Direct expression of DBMS-specific SQL | Lower portability; rollback and feature support can depend on version |
| Plain SQL (`.sql`) | Contains statements invoked via `sqlFile` | Reuses complex SQL scripts | Does not become a changelog automatically just by having a `.sql` extension |
| CSV or other resources | Data imported via `loadData`/`loadUpdateData` | Separates data from migration structure | Dependent resource, not an independent changelog |

One repository can contain all six types. However, **only changelog files loaded by Liquibase as changelogs contribute changesets to history**. A plain SQL file invoked via `sqlFile` is simply the payload of its enclosing changeset; the SQL file itself creates no separate identifier. Likewise, CSV serves as a data source for a change, not a standalone changeset.

XML, YAML, and JSON can all express most common change types like `createTable`, `addColumn`, `addForeignKeyConstraint`, `insert`, or `createIndex`. With formatted SQL, raw SQL statements express the actual operations while comment directives tell Liquibase how to identify changesets and execution properties. Exactly which features are declarable in which format also depends on your Liquibase version and edition; verify against the version your team actually runs.

## 3. Choosing One Root Changelog as the Entry Point

Even with multiple formats, every Liquibase execution should be configured with **one clearly defined root changelog**. The root changelog gathers child files and establishes sequence. A maintainable pattern is keeping the root in XML, YAML, or JSON, then using `include` to load child files in the same or different formats.

Example layout:

```text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        ├── changes/
        │   ├── 001-create-customer.xml
        │   ├── 002-seed-customer.yaml
        │   ├── 003-index-customer-email.sql
        │   └── 004-add-customer-active.json
        └── resources/
            └── seed-customers.csv
```

Root changelog `db.changelog-master.yaml`:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.xml
      relativeToChangelogFile: true
  - include:
      file: changes/002-seed-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-index-customer-email.sql
      relativeToChangelogFile: true
  - include:
      file: changes/004-add-customer-active.json
      relativeToChangelogFile: true
```

Notable points:

1. The root uses YAML, yet each child file can use a different format.
2. Liquibase loads files in the declared `include` order.
3. `relativeToChangelogFile: true` resolves child paths relative to the root's directory rather than implicitly depending on the current working directory.
4. The order is deliberate: create table first, then seed data, create index, and add column.
5. Reordering includes can break dependencies even when individual file contents remain unchanged.

With multiple nested includes, relative paths resolve from the changelog directly containing the include statement. If a child file includes further files, do not assume the original root serves as the base directory for all references.

### 3.1. Why Aren't All Files Forced into One Format?

Liquibase parses each changelog with its matching parser and processes changesets under one unified model. Hence, format choice can match the nature of the change: XML for complex schema constraints, YAML for readable structural updates, JSON for tool-generated definitions, and formatted SQL for PostgreSQL-specific or engine-specific DDL. You do not need to convert all historical files into one format just to run them together.

Still, the more formats you mix, the higher the review overhead and convention maintenance cost. Choose one default format for most migrations and use another only when it offers a clear benefit. That is a source-code governance choice, not a Liquibase limitation.

## 4. End-to-End Example: Four Changelogs, Four Formats

This example uses PostgreSQL and assumes the target schema does not yet have a `customer` table. Changeset IDs and file names are illustrative; in real deployments, follow a consistent naming convention and keep applied values immutable.

### 4.1. XML — Creating a Table

File `changes/001-create-customer.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="001-create-customer" author="db-team">
        <createTable tableName="customer">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="email" type="VARCHAR(320)">
                <constraints nullable="false"/>
            </column>
        </createTable>
        <rollback>
            <dropTable tableName="customer"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
```

In XML, each change is an element, attributes hold parameters, and child elements express nested structure. The changeset has `id` and `author`; the XML file path is the third component of identity. Rollback demonstrates dropping the table, which is safe only when table data can be discarded per plan and dependent objects have been rolled back first.

### 4.2. YAML — Inserting a Sample Record

File `changes/002-seed-customer.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 002-seed-customer
      author: db-team
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 100
              - column:
                  name: email
                  value: demo@example.invalid
      rollback:
        - delete:
            tableName: customer
            where: "id = 100"
```

YAML expresses the same changeset and change concepts using indented lists. The insert step depends on the `customer` table created by the preceding XML file. Rollback deletes the specific inserted row; ensure ID `100` is reserved for this sample record so real user records are never deleted.

String values containing `:`, `#`, special characters, or boolean/number-like shapes should be explicitly quoted in YAML. Attribute data types matter too: `valueNumeric` for numbers differs from `value` for strings.

### 4.3. Formatted SQL — Creating an Index

File `changes/003-index-customer-email.sql`:

```sql
--liquibase formatted sql

--changeset db-team:003-index-customer-email
CREATE INDEX idx_customer_email ON customer (email);

--rollback DROP INDEX idx_customer_email;
```

The first line `--liquibase formatted sql` tells Liquibase this is a **formatted SQL changelog**, not a plain SQL file. `--changeset db-team:003-index-customer-email` defines `author` and `id`. The index creation statement is loaded as the changeset body. The `--rollback` directive provides the reversal SQL.

The example `DROP INDEX idx_customer_email` fits PostgreSQL in this illustrative setup; index drop syntax and options like concurrent index creation differ on MySQL, SQL Server, and Oracle. Engine-specific SQL should carry appropriate `dbms` attributes/filters or be separated by DBMS to avoid accidental execution on the wrong engine.

**Note:** Formatted SQL does not automatically have feature parity with XML/YAML/JSON across all Liquibase versions and editions. In particular, using formatted SQL as a *root* to include other changelogs requires verifying whether your running version supports it. In this example, YAML acts as the root while SQL is included as a child changelog.

### 4.4. JSON — Adding a Column

File `changes/004-add-customer-active.json`:

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "004-add-customer-active",
        "author": "db-team",
        "changes": [
          {
            "addColumn": {
              "tableName": "customer",
              "columns": [
                {
                  "column": {
                    "name": "active",
                    "type": "BOOLEAN",
                    "defaultValueBoolean": true
                  }
                }
              ]
            }
          }
        ]
      }
    }
  ]
}
```

JSON uses objects and arrays to represent the changelog tree. Braces, commas, and `true`/`false` literals are part of JSON syntax, so they cannot be omitted or mixed with comments like in YAML. This example adds a boolean column to the table created in the XML changeset.

Each of the four files holds a changeset with its own identifier. Liquibase does not require them to share the same format; what must stay consistent is **ordering**, **logical paths**, **execution conditions**, and **change semantics**.

## 5. Difference Between Formatted SQL and sqlFile

This is the most common source of confusion when mixing formats.

A **Formatted SQL changelog** contains Liquibase directives and declares its own changesets:

```sql
--liquibase formatted sql
--changeset db-team:010-create-audit-table
CREATE TABLE audit_event (
    id BIGINT PRIMARY KEY,
    message VARCHAR(500) NOT NULL
);
--rollback DROP TABLE audit_event;
```

**Plain SQL** contains only SQL statements:

```sql
UPDATE customer
SET active = TRUE
WHERE active IS NULL;
```

For Liquibase to run plain SQL, an enclosing changeset in XML/YAML/JSON (or another format supporting an equivalent change) must reference the file with `sqlFile`. YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 011-backfill-customer-active
      author: db-team
      changes:
        - sqlFile:
            path: ../sql/backfill-customer-active.sql
            relativeToChangelogFile: true
            splitStatements: true
            stripComments: true
      rollback:
        - sql: "UPDATE customer SET active = NULL WHERE id IN (100);"
```

Here, `011-backfill-customer-active` is the identity tracked by Liquibase. The referenced SQL file has no changeset identifier of its own. The path `../sql/...` resolves relative to the YAML file containing `sqlFile`; in the directory structure from section 3, you would add the `db/changelog/sql` folder and the matching SQL file when using this pattern.

Pay attention to rollback semantics: an UPDATE statement can erase original state information. The illustrative rollback is only accurate if you have proof that the targeted row previously held NULL; for live data, record pre-migration values or design an exact compensating update. Never assume a simple inverse SQL statement is safe in all cases.

If a plain SQL file is mistakenly added directly to `include` as a changelog without valid Liquibase formatting, the parser can throw an error. Conversely, pointing `sqlFile` to a formatted SQL file treats it as raw SQL to execute rather than parsing it as an independent set of changesets. Pick the loading mechanism based on the file's actual role.

## 6. Declaration Order and Dependencies Are Format-Independent

Liquibase determines order from the changelog structure and execution configuration, not by file extension (e.g., running XML before SQL or YAML after JSON). In the example's root changelog:

```text
001-create-customer.xml       create table
          |
          v
002-seed-customer.yaml        insert sample record
          |
          v
003-index-customer-email.sql  create index
          |
          v
004-add-customer-active.json  add active column
```

Step 2 depends on the table created in step 1; step 3 depends on the `email` column from step 1; step 4 depends on the `customer` table. Dependency graphs can branch, but every change must appear after its prerequisites.

`includeAll` can load files from a directory automatically:

```yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
```

By default, Liquibase processes files discovered by `includeAll` in filename order. Therefore, numeric prefixes and naming conventions matter. However, if the directory also contains plain SQL, CSV, or non-changelog files, `includeAll` may attempt to parse invalid files or include unintended content. Keep only valid changelog files inside scanned directories; store helper SQL and CSV files in separate directories.

For tight dependencies, explicit `include` entries let reviewers immediately see which files load and in what order. When multiple formats and teams contribute migrations, explicit includes are usually easier to control.

## 7. Paths, Classpath, and Resource Loading

Paths serve two roles: helping Liquibase **locate files** and contributing to **changeset identity** in history. These roles are related but not identical.

### 7.1. Reference Paths

For `include`, `includeAll`, `sqlFile`, and `loadData`, distinguish between:

- Paths relative to the referencing changelog when `relativeToChangelogFile: true` is set (on change types supporting this attribute).
- Paths resolved via Liquibase's resource accessor or search path.
- Classpath locations when running a Java/Spring Boot application with packaged resources.

Spring Boot configuration example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Files under `src/main/resources/db/changelog` are loaded under the resource path `db/changelog` after building, provided the build configuration packages all XML, YAML, JSON, and SQL files. Do not include `src/main/resources` in the classpath path of a packaged application.

With the Liquibase CLI, the root path can be passed via `--changelog-file` and an appropriate search path:

```bash
liquibase \
  --search-path=src/main/resources \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate
```

Database connection parameters must be configured appropriately via flags, properties files, or environment variables before running commands that need database access. Ensure both the CLI and Spring Boot resolve the exact same file tree, not merely the same root filename.

### 7.2. Logical Path in Changeset Identity

Liquibase identifies a changeset by the combination of `id`, `author`, and the logical path of the changelog file containing it. In the `DATABASECHANGELOG` table, the path component is normally stored in the `FILENAME` column.

Suppose you have the changeset:

```text
(id=002-seed-customer, author=db-team,
 file=db/changelog/changes/002-seed-customer.yaml)
```

Once that file has run, if you convert its format to `002-seed-customer.xml` and update the include path, the file path changes and Liquibase can treat it as a different changeset. Even with `id` and `author` unchanged, changing the physical path can alter identity unless a matching logical path is preserved.

`logicalFilePath` is the mechanism for preserving the historical logical path when relocating or changing how a file is loaded, within supported scopes and versions. Its value must match the deployed changeset's `FILENAME` **exactly**. Never guess the path from a new directory name or manually edit `DATABASECHANGELOG` to force a match.

## 8. Post-Deployment Format Conversion: The Highest Risk

Suppose version 1 used YAML:

```text
db/changelog/changes/020-add-order-status.yaml
```

This ran in production. Later, the team decides to "standardize" on XML:

```text
db/changelog/changes/020-add-order-status.xml
```

Even though both files describe the exact same column addition, two independent risks arise:

1. **Identity change**: the logical path shifts from `.yaml` to `.xml`. Liquibase can treat it as a brand-new changeset and re-run the already-applied operation.
2. **Checksum change**: even if identity is preserved, the parser's representation of the content and its computed checksum may differ; Liquibase can report a checksum mismatch.

Therefore, format conversion is not a harmless "rename extension" operation. Never assume two changesets are equivalent just because the resulting SQL looks identical.

### 8.1. Preferred Strategy

Leave already-executed historical changelogs intact and author **new changesets** in the team's desired format going forward. A mixed root changelog can keep including old YAML files alongside new XML files. This preserves historical identity while letting the team adopt the new convention for future work.

If converting an already-executed changelog is unavoidable, execute a verified migration plan:

1. Query `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM` for the affected changesets across every environment.
2. Back up and snapshot the baseline structure for comparison.
3. Determine how to preserve logical paths, e.g., using `logicalFilePath` where supported.
4. Compare parsed changeset content and checksums against actual history; never assume format conversion keeps checksums identical.
5. Run `validate`, `status --verbose`, and `update-sql` against a database copy containing representative history.
6. Confirm no old changesets unexpectedly appear in pending status or planned SQL.
7. Deploy only after concrete identity/checksum conflicts have a verified resolution plan.

`clearCheckSums` cannot fix an altered identifier caused by a changed file path. Using `runOnChange` or `runAlways` to bypass conversion errors can trigger unsafe re-execution. For ordinary schema and data migrations, create a new changeset rather than rewriting historical ones.

## 9. Shared Preconditions, Contexts, Labels, and Parameters

A mixed root changelog can be deployed across multiple environments. Liquibase still applies the exact same filtering and condition rules at the changeset level: `dbms`, contexts, labels, preconditions, and re-run attributes. Only the declarative syntax differs per format.

Example of a YAML changeset using a precondition:

```yaml
databaseChangeLog:
  - changeSet:
      id: 050-create-customer-audit
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - createTable:
            tableName: customer_audit
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
```

This condition ensures the `customer` table exists before creating the audit table; however, it will not execute the `customer` table-creation changeset if it is missing or filtered out. When using contexts or labels, ensure prerequisite changesets are also selected in every target environment.

In formatted SQL, preconditions and certain attributes use special comment syntax; feature support depends on the Liquibase version. Never copy YAML syntax verbatim into SQL comments. When requirements are complex or require portability, write the changeset in XML/YAML/JSON and use `sql`/`sqlFile` to hold the executable SQL.

Changelog parameters and placeholders (if used) must be supplied consistently from the CLI, Spring Boot, or pipeline. Watch how YAML, JSON, XML, and SQL interpret quotes, escapes, and value types. For instance, `true` in JSON is a boolean while `"true"` is a string; in SQL, boolean representation depends on the database. Inspecting generated SQL before execution catches many cross-format data type discrepancies.

## 10. Rollbacks and Transactions When Mixing Formats

Evaluate rollback capability for each changeset by **change type**, not by file extension. Liquibase can auto-generate rollbacks for certain change types, but cannot automatically reverse arbitrary SQL or data mutations. With formatted SQL, explicit rollback declarations are especially necessary.

In the section 4 example, rolling back by changeset count (within applicable scope) reverses applied changesets backward: the JSON change, SQL index, YAML seed row, and finally the XML table. Every rollback must be valid on the target database. If a changeset performs an operation that cannot recover lost data, separate backups, fallback data, or recovery procedures are needed.

Never assume that because XML and YAML passed validation, SQL in formatted SQL will behave identically with transactions or rollbacks. DBMS engines differ in transactional DDL support; some statements commit implicitly or disallow transactions. Review `runInTransaction` and database behavior per changeset, especially for PostgreSQL-specific statements like concurrent index creation.

Mixing formats does not alter the core principle: **every migration must have a clear expected outcome, execution conditions, history trail, and failure-handling plan**.

## 11. Integrating Spring Boot and CI/CD for Mixed Changelogs

A Spring Boot configuration only needs to point to the root changelog:

```yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    enabled: true
```

All XML, YAML, JSON, and formatted SQL files included from the root must exist inside the packaged artifact at the exact resource paths and be compatible with the application's Liquibase version. Remember that a packaged artifact can differ from the local filesystem when running from an IDE. To inspect JAR contents without starting the application, list archive entries during build verification:

```bash
jar tf path/to/application.jar
```

A CI/CD pipeline can standardize these steps:

1. Run static review: check naming policies, file ordering, and edits to already-deployed changelogs.
2. Verify the root changelog and all included child/SQL/CSV files are present in the artifact.
3. Run `validate` using the exact Liquibase configuration.
4. Inspect pending changesets via `status --verbose` against the target database.
5. Generate planned SQL via `update-sql` and review DBMS-specific differences.
6. Run the migration in a controlled deployment step.
7. Verify `DATABASECHANGELOG` and post-migration schema/data state.
8. Practice rollback on a test environment with representative history before real rollbacks are ever needed.

Conceptual command sequence once connection and root changelog are configured:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
```

Using a single changelog bundle across dev, test, staging, and production does not guarantee every database shares identical history. Contexts/labels, database-specific SQL, and failed deployments can cause histories to diverge. Before converting files or adding dependent migrations, inspect the target environment's actual history rather than assuming it matches another environment.

If multiple Spring Boot instances boot simultaneously, Liquibase provides locking via `DATABASECHANGELOGLOCK`; nevertheless, running a dedicated migration step in the pipeline provides clearer deployment timing and prevents multiple instances from racing to apply changes.

## 12. Practical Scenarios and Architectural Decisions

### Scenario A: Legacy Team Used XML, New Team Prefers YAML

Keep already-deployed XML files in the changelog tree; add new YAML files for upcoming migrations and include them from the root. Do not rewrite old XML contents solely for repository uniformity. Conventions for new YAML should standardize indentation, `id`/`author` naming, rollbacks, and include paths.

### Scenario B: A Migration Requires PostgreSQL-Specific SQL

Use formatted SQL if the entire change is cleanly expressed in SQL and the team manages rollbacks cleanly; or wrap `sqlFile` in YAML/XML/JSON when complex preconditions or shared policies are required. Attach appropriate DBMS filters, review SQL prior to deployment, and test against the target environment's exact PostgreSQL version.

### Scenario C: Wanting to Use includeAll Across All Formats

Scan only directories containing valid changelog files, enforce stable numeric prefixes, and guard against helper SQL/CSV files being picked up accidentally. If dependencies are highly order-sensitive, switch to explicit `include` entries. Never rely on file extensions to sort dependency order.

### Scenario D: Already Deployed YAML, Now Wanting to Move to JSON

Leave executed YAML changesets alone; add new JSON changesets alongside them. If tooling mandates converting historical files, establish a dedicated identity/checksum preservation plan, test on a database copy, and inspect `status`/`update-sql` before releasing.

### Scenario E: SQL File Works in CLI but Spring Boot Cannot Find It

Verify whether the SQL file is a formatted SQL changelog or a `sqlFile` resource; confirm relative paths from the referencing changelog; verify files are packaged inside the JAR. In Spring Boot, the root usually resolves from the classpath; in the CLI, the search path determines discoverable files. Use a consistent resource layout and inspect the real artifact.

## 13. Pre-Merge Review Checklist

- [ ] Project has a clear root changelog accessed properly by both CLI and Spring Boot.
- [ ] Every child file is a valid changelog in a Liquibase-supported format; plain SQL is referenced via the right change type.
- [ ] `include` order accurately reflects schema and data dependencies; `includeAll` directories contain no stray helper files.
- [ ] `id`, `author`, and logical paths of deployed changesets remain stable.
- [ ] Executed files are never converted or renamed without a `DATABASECHANGELOG` and checksum verification plan.
- [ ] Formatted SQL-specific features are confirmed compatible with the running Liquibase version/edition.
- [ ] Accompanying SQL/CSV resources are packaged properly and `relativeToChangelogFile` paths resolve from the referencing file.
- [ ] Data changes and engine-specific SQL have a viable rollback or clear recovery plan.
- [ ] Contexts, labels, preconditions, and DBMS filters do not omit prerequisite changes.
- [ ] `validate`, `status --verbose`, and `update-sql` have been checked against representative environment configuration.
- [ ] Pipeline and application use the exact same changelog bundle, verified in the final deployment artifact.

Coordinating XML, YAML, JSON, and formatted SQL lets teams pick the best syntax for each migration type while preserving a unified deployment system. Reliability hinges on root changelog organization, stable changeset identities, accurate resource paths, dependency ordering, and verification discipline — not on forcing every file into a single format.
