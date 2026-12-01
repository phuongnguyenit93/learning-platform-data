# Comparing Expressiveness Across XML, YAML, JSON, and Formatted SQL in Liquibase

## 1. Why Compare Changelog Formats?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to master managing schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A key architectural decision is choosing the **changelog format**: XML, YAML, JSON, or formatted SQL.

Liquibase applies the same core model across formats: a changelog contains changesets with identity, execution conditions, and change content; execution state is tracked in `DATABASECHANGELOG`, and concurrent runners are coordinated via `DATABASECHANGELOGLOCK`. However, **expressiveness**, dependency on the database management system (DBMS), syntax checking, and file organization capabilities are not identical across formats.

A distinction to make right away:

- **XML, YAML, and JSON** are structured changelog formats. They can express Liquibase-provided *change types*, such as `createTable`, `addColumn`, `addForeignKeyConstraint`, `createIndex`, `insert`, or `sql`; Liquibase then generates the corresponding SQL when the change type is supported by the DBMS.
- **Formatted SQL** is a SQL file containing special directive comments so Liquibase recognizes the changelog and changeset boundaries. Developers write DBMS-specific SQL directly; Liquibase manages changeset discovery, checksums, history, execution scope, and rollbacks declared using the version's supported syntax.

There is no rule that "format A is always better than B." The choice depends on migration complexity, how many DBMSs must be supported, review requirements, team tooling, changelog organization rules, and the Liquibase version in use.

## 2. Shared Mental Model Before Looking at Syntax

A well-designed changelog must answer the same questions across all four formats:

| Component | Design Question | Runtime Impact |
|---|---|---|
| Changelog entry point | Which root file does Liquibase load? | Determines the set and order of changesets evaluated |
| Changeset identity | What are `id`, `author`, and file identity? | Matched against history in `DATABASECHANGELOG` |
| Change operation | Create table, add column, update data, or raw SQL? | Determines the DDL/DML sent to the DBMS |
| Conditions | Which preconditions, contexts, labels, or `dbms` filters are needed? | Blocks, selects, or restricts execution |
| Transaction | Can the changeset execute atomically? | Affects recovery behavior on failure |
| Rollback | Can the operation be safely reversed? | Defines how to return to the prior state |
| History and checksum | Were deployed changeset content/identity altered? | Affects change detection and re-execution risk |

In the three structured formats, Liquibase parses nodes/properties into changelog and change type objects. In formatted SQL, Liquibase splits the file by directive comments like `--changeset`, then processes the corresponding SQL statements. Both approaches produce changesets tracked by Liquibase, though **not every feature shares identical syntax or support levels**.

## 3. The Same Migration Written in Four Formats

Assume we are using **PostgreSQL**, already have a `customer` table, and want to add an optional `preferred_name VARCHAR(120)` column. The four examples below illustrate **the same schema intent**, not four changesets to run sequentially. When practicing, pick only **one** example on a test database; running all four will fail on the second run because the column already exists.

### 3.1. XML: Expressing Changes with Tags and Attributes

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="add-preferred-name" author="database-team">
        <addColumn tableName="customer">
            <column name="preferred_name" type="VARCHAR(120)"/>
        </addColumn>
        <rollback>
            <dropColumn tableName="customer" columnName="preferred_name"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
```

XML uses nested structure easily recognized via tags: `<changeSet>`, `<addColumn>`, `<column>`, and `<rollback>`. Declaring namespaces and schemas is essential in standard XML examples; the XSD URL and accepted attributes depend on the Liquibase version. Some teams pin a versioned XSD to tightly control schema changes rather than always using `dbchangelog-latest.xsd`.

XML's strength is its explicit structure and IDE XSD validation support. Common drawbacks are verbose syntax, many opening/closing tags, and reduced readability when a changeset has deeply nested attributes. Beyond valid XML, you must still ensure valid **Liquibase semantics**; an XML parser accepting syntax does not guarantee the migration will execute cleanly.

### 3.2. YAML: The Same Change Type with Indented Structure

```yaml
databaseChangeLog:
  - changeSet:
      id: add-preferred-name
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: preferred_name
                  type: VARCHAR(120)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: preferred_name
```

YAML expresses hierarchy through indentation and lists through `-`. It is shorter than XML and quite convenient for Git reviews and teams already using YAML in Spring Boot, Kubernetes, or CI pipelines. However, wrong indentation can move an attribute under another node or break changelog parsing; scalar types (string, boolean, number) can also be inferred unexpectedly. When values contain special characters, `:`, `#`, or type-ambiguous shapes, quote/escape appropriately.

YAML does not automatically make migrations more "flexible" than XML. In both examples above, Liquibase receives the `addColumn` and `dropColumn` change types; DBMS compatibility primarily comes from the change types, data types, and database capabilities.

### 3.3. JSON: Explicit Structure Suited for Automation

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "add-preferred-name",
        "author": "database-team",
        "changes": [
          {
            "addColumn": {
              "tableName": "customer",
              "columns": [
                {
                  "column": {
                    "name": "preferred_name",
                    "type": "VARCHAR(120)"
                  }
                }
              ]
            }
          }
        ],
        "rollback": [
          {
            "dropColumn": {
              "tableName": "customer",
              "columnName": "preferred_name"
            }
          }
        ]
      }
    }
  ]
}
```

JSON uses strict object/array structures and quoting rules, making it convenient when changelogs are generated, transformed, or checked by JSON-processing tools. All key names and string values must be wrapped in double quotes; **standard JSON disallows comments and trailing commas**. As a result, adding inline notes for human readers is less convenient than in YAML/XML, and files become verbose when multiple change types nest deeply.

Like XML/YAML, JSON holds Liquibase change types, so it can leverage Liquibase's SQL generation and changeset metadata mechanisms. The differences are primarily representation, editing ergonomics, and syntax handling.

### 3.4. Formatted SQL: Writing SQL Directly and Marking Changesets with Comments

```sql
--liquibase formatted sql

--changeset database-team:add-preferred-name
ALTER TABLE customer ADD COLUMN preferred_name VARCHAR(120);

--rollback ALTER TABLE customer DROP COLUMN preferred_name;
```

The `--liquibase formatted sql` line declares the file as a Liquibase SQL changelog. `--changeset author:id` opens a changeset; the SQL below is the change content. `--rollback` specifies the reversal SQL for the changeset. Directives use special comment syntax that must be preserved accurately for Liquibase to recognize them; they are not ordinary SQL comments as far as Liquibase processing is concerned.

With formatted SQL, the author intentionally picks the exact `ALTER TABLE` syntax for PostgreSQL. This is an advantage when the team needs engine-specific SQL or explicit optimizations, but it also carries responsibility: the statement may not run on another DBMS or an older DBMS version. Liquibase **does not translate arbitrary PostgreSQL SQL into equivalent SQL for Oracle, SQL Server, or MySQL**.

Without an explicit rollback declaration, never assume Liquibase can automatically infer a reversal statement from handwritten SQL. Furthermore, even with `DROP COLUMN`, rolling back can still destroy data written to that column after deployment. Practical testing should confirm rollback safety using representative data.

### 3.5. Four Files with the Same Intent Do Not Share Historical Identity

The examples share the same `id` and `author` for easy comparison, but in practice **changeset identity also includes the changelog file path/identity** (or `logicalFilePath` if configured). Thus `changes/001.xml`, `changes/001.yaml`, `changes/001.json`, and `changes/001.sql` can be treated by Liquibase as distinct changesets. Never load all four into the same changelog expecting Liquibase to recognize them as equivalent translations.

Once a changeset is deployed, changing its format or moving its path is a history-impacting operation, not merely a stylistic refactor.

## 4. Expressiveness and Limitations Matrix

| Requirement | XML | YAML | JSON | Formatted SQL |
|---|---|---|---|---|
| Declare change types like `createTable`, `addColumn`, `createIndex` | Yes, via elements | Yes, via mappings/lists | Yes, via objects/arrays | Does not use declarative change types; typically write equivalent SQL |
| Write handwritten SQL | Yes, via supported SQL change types | Yes | Yes | Primary body of the changeset |
| Split changelogs with `include`/`includeAll` | Supported via XML structure | Supported via YAML structure | Supported via JSON structure | Directive support depends on version; verify before use |
| Preconditions | Structure can express many condition types | Equivalent structure | Equivalent structure | Uses directive comments for supported checks; not assumed 1:1 equivalent |
| Contexts, labels, DBMS limits | Changeset attributes/nodes | Changeset fields | Object properties | Version-supported changeset directives/attributes |
| Rollback declaration | `<rollback>` containing changes or SQL | `rollback` containing change types or SQL | `rollback` as structured array | Usually written via `--rollback` or supported SQL mechanisms |
| Leverage DBMS-specific Liquibase SQL generation | Yes, for matching change types | Yes | Yes | No for arbitrary author-written SQL |
| Syntax checking | XML parser, XSD, and Liquibase validation | YAML parser and Liquibase validation | JSON parser and Liquibase validation | Formatted SQL directive recognition and Liquibase parse/validate; SQL still validated by DBMS |
| Diff readability | Explicit but verbose | Concise, indentation-sensitive | Machine-friendly but punctuation-heavy | Close to actual DBMS SQL; easy for SQL-fluent DBAs to review |

**Version note:** this table compares common capabilities, not a support guarantee for every Liquibase Community, Pro, or release version. A feature available in XML does not automatically mean your current CLI supports the same syntax in formatted SQL. Check documentation for your exact version, installed plugins, and target DBMS.

## 5. Topics Where Expressiveness Commonly Differs

### 5.1. Preconditions: Structured Checks vs. SQL-Based Checks

In XML, you can attach a table-existence check directly to the changeset:

```xml
<changeSet id="add-preferred-name" author="database-team">
    <preConditions onFail="HALT">
        <tableExists tableName="customer"/>
    </preConditions>
    <addColumn tableName="customer">
        <column name="preferred_name" type="VARCHAR(120)"/>
    </addColumn>
</changeSet>
```

In YAML, the same idea is expressed using a `preConditions` list:

```yaml
databaseChangeLog:
  - changeSet:
      id: add-preferred-name
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: preferred_name
                  type: VARCHAR(120)
```

In JSON, the same metadata takes object/array form:

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "add-preferred-name",
        "author": "database-team",
        "preConditions": [
          { "onFail": "HALT" },
          { "tableExists": { "tableName": "customer" } }
        ],
        "changes": [
          {
            "addColumn": {
              "tableName": "customer",
              "columns": [
                { "column": { "name": "preferred_name", "type": "VARCHAR(120)" } }
              ]
            }
          }
        ]
      }
    }
  ]
}
```

Formatted SQL supports certain preconditions via specially formatted comment directives. For instance, on PostgreSQL you can use a SQL check returning an expected result:

```sql
--liquibase formatted sql
--changeset database-team:add-preferred-name
--preconditions onFail:HALT
--precondition-sql-check expectedResult:1 SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = 'customer';
ALTER TABLE customer ADD COLUMN preferred_name VARCHAR(120);
--rollback ALTER TABLE customer DROP COLUMN preferred_name;
```

The SQL condition above is PostgreSQL-flavored and checks only the current schema. It demonstrates **a different way of expressing conditions**, not that SQL checks are a drop-in replica of `tableExists` (especially across different schemas, privileges, or DBMSs). Check which preconditions are permitted in formatted SQL for your version. If a policy requires complex preconditions combining `and`/`or` branches, abstract metadata checks, or structured error handling, XML/YAML/JSON are usually easier to express and review.

`onFail: HALT` stops execution when prerequisites are unmet. Avoid using `MARK_RAN` to mask a missing mandatory schema step: the changeset could be marked ran without executing the SQL, causing environments to diverge later.

### 5.2. Selecting Changesets by Context, Label, and DBMS

Fields like context, label, and `dbms` control changeset scope. In structured formats, they are typically metadata on `changeSet`. YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: seed-customer-development
      author: database-team
      contextFilter: development
      labels: seed
      dbms: postgresql
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 1001
```

A formatted SQL changeset can also carry attributes like `dbms` and context/label per the syntax supported by the Liquibase version; a common form is:

```sql
--liquibase formatted sql
--changeset database-team:seed-customer-development dbms:postgresql contextFilter:development labels:seed
INSERT INTO customer (id) VALUES (1001);
--rollback DELETE FROM customer WHERE id = 1001;
```

CLI/Spring Boot filter parameters and changeset context syntax can vary across versions (older releases use `context`, newer releases use `contextFilter`). More importantly, contexts/labels are **execution filters**, not a mechanism for Liquibase to infer dependencies: a foreign-key changeset will fail if the prerequisite table-creation changeset was filtered out of the current environment.

### 5.3. Abstract Schema Operations vs. DBMS-Dependent Syntax

With `addColumn` in XML/YAML/JSON, Liquibase knows the operation is adding a column and can select the appropriate SQL generator for each supported DBMS. Still, portability is not absolute: `VARCHAR(120)`, identity attributes, default expressions, generated columns, indexes, constraints, and transactional DDL still vary across DBMSs. A change type may be unsupported on a specific DBMS or generate SQL needing adjustment.

With formatted SQL, the author explicitly writes PostgreSQL, MySQL, Oracle, or SQL Server syntax. This suits specialized expressions, engine-specific indexes, CTEs, or complex backfills; switching DBMSs generally requires writing separate SQL branches or maintaining separate conditionally filtered changelogs.

Even in XML/YAML/JSON, authors can write handwritten SQL via `sql` or `sqlFile` change types. Thus the real distinction is **how much you rely on Liquibase change types**, not merely whether a file contains SQL.

### 5.4. Transactions, Statements Containing Semicolons, and `runInTransaction`

Changesets normally run inside a transaction when the DBMS and operation allow it. Liquibase exposes `runInTransaction` metadata across supported formats. Setting `runInTransaction: false` may be required for certain specialized statements, but it increases the risk of partial migrations if multiple statements run and a later one fails. Never flip this setting just to bypass an error without understanding DBMS behavior.

In formatted SQL, there is also a distinction between **Liquibase splitting SQL statements** and **the DBMS executing SQL statements**. A function, stored procedure, or block containing internal `;` characters may require version-appropriate delimiter/`splitStatements` configuration, or execution via a native executor if used. For manual SQL in XML/YAML/JSON, `sql`/`sqlFile` change types expose similar statement-splitting options. Never assume merely changing a file extension to `.sql` handles every stored procedure.

## 6. Rollback and Recoverability

### 6.1. Every Format Requires Rollback Design Grounded in Real Data

Some declarative change types allow Liquibase to generate corresponding rollbacks on supported DBMSs. However, not every change can be automatically reversed—especially `dropTable`, `dropColumn`, data migrations, or custom SQL. In formatted SQL, rollbacks for manual SQL usually must be **explicitly written** via supported directives like `--rollback`.

For example, adding `preferred_name` can be rolled back by dropping the column, but once the application writes data to that column, dropping it destroys that data. A syntactically valid rollback statement is not necessarily a safe recovery strategy. For data updates or multi-table normalizations, consider backups, forward-fixes, mapping tables, or snapshotting prior values before altering data.

### 6.2. Comparing Rollback Expression

| Concern | XML/YAML/JSON | Formatted SQL |
|---|---|---|
| Reversing `addColumn` | Can declare `dropColumn` or rely on auto-rollback if DBMS supports it | Write `ALTER TABLE ... DROP COLUMN` SQL via rollback directive |
| Reversing data `UPDATE` | Can declare `update`/`sql`, but still requires knowing prior values | Usually requires explicit reversal SQL or a data recovery strategy |
| Multi-step rollback | Structured sequence of changes inside `rollback` | May need multiple rollback directives/SQL lines per supported Liquibase syntax |
| Pre-deployment testing | Use rollback SQL preview tools and test on a test DB | Must also generate/review rollback SQL and test on a test DB |

A sound production strategy prioritizes backward-compatible changes following the expand–migrate–contract pattern. When an application rollback is needed, the new schema still supports the previous application release during transition; dropping old structures occurs only once no dependencies remain.

## 7. Include, includeAll, and Multi-File Organization

With XML/YAML/JSON, a root changelog can organize child files via `include` and `includeAll`. YAML example:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-preferred-name.yaml
      relativeToChangelogFile: true
```

In XML, the same loading pattern is expressed with `<include file="..." relativeToChangelogFile="true"/>`. In JSON, the corresponding item is an `include` object with `file` and `relativeToChangelogFile`.

Support for `include` and `includeAll` directly inside formatted SQL changelogs has expanded across Liquibase releases. Do not assume every version supports identical directives, filtering, relative paths, or recursive behavior. Before choosing formatted SQL as the master changelog of a large repository, verify **the include capabilities of the version pinned in CI/CD**; if insufficient, use an XML/YAML/JSON master changelog to load child formatted SQL files.

When organizing multiple files, all four formats share these rules:

1. **Avoid circular references:** if changelog A includes B, B must not include A.
2. **Avoid duplicate includes:** each changeset file should have one intentional inclusion path from the master.
3. **Explicit ordering:** table-creation changesets must appear before foreign-key changesets referencing those tables.
4. **Stable paths:** avoid renaming or moving executed files without a plan to preserve identity.
5. **Environment-aware verification:** the same master with different contexts/labels can yield different executed changeset sets.

File format alone does not prevent structural mistakes. A YAML repository can still duplicate files with `includeAll`; an XML repository can still create cycles; a master loading multiple formatted SQL files can still order dependent SQL incorrectly.

## 8. Checksums, `DATABASECHANGELOG`, and Post-Deployment Format Conversion

When Liquibase executes a changeset, it records metadata in `DATABASECHANGELOG`, including identifying columns commonly named `ID`, `AUTHOR`, `FILENAME`, along with the checksum (`MD5SUM`), execution timestamp, and execution type. Changeset identity is typically determined by **id + author + changelog file identity**. `logicalFilePath` can preserve logical identity via mechanisms supported by your version.

Suppose `db/changelog/changes/002-add-preferred-name.xml` has already run. If you replace it with `002-add-preferred-name.yaml`, even though the conceptual schema change is equivalent, Liquibase may recognize it as a brand-new changeset because `FILENAME` changed. If you try to keep the old identity via `logicalFilePath`, you must also check **how the changeset checksum is computed from logical content**; switching representation can alter the checksum depending on the change type and conversion. Never conclude "same generated SQL means identical checksum" without testing.

To safely switch formats when a system already has migration history:

1. **Prefer leaving deployed changesets untouched.** You can adopt the new format for future changesets without translating history.
2. If moving files is unavoidable, capture `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM` of legacy changesets from a representative database copy.
3. Determine how to preserve logical identity and verify whether your Liquibase version supports `logicalFilePath` at the required declaration site.
4. Run `validate`, `status --verbose`, and `update-sql` against a database with existing history, confirming old changesets are not unexpectedly queued as pending.
5. Test on a clean database to ensure structural include changes did not drop changesets or reorder dependencies.
6. If checksums differ, analyze why and follow a controlled transition procedure; never manually edit `DATABASECHANGELOG`, change `id`, or run `clear-checksums` to mask an unverified conversion.

**Key takeaway:** format choices should be made early and applied consistently. Changing the format of already-deployed changelogs affects migration history and must be verified on both clean databases and databases containing `DATABASECHANGELOG` records.

## 9. Which Format Should You Choose for Each Scenario?

| Scenario | Reasonable Starting Point | Rationale and Conditions |
|---|---|---|
| Java/Spring Boot app on a single DBMS where the team wants concise, reviewable changelogs | YAML | Easy to read with change types, preconditions, and rollbacks; requires indentation discipline |
| Organization requiring explicit structure, schema validation, and XML tooling | XML | XSD provides IDE assistance; fits files with complex attributes if verbosity is acceptable |
| Changelogs generated by automation or JSON-processing pipelines | JSON | Machine-friendly objects/arrays; strict syntax rules and no standard comments |
| DBAs reviewing and tuning PostgreSQL/SQL Server/Oracle-specific SQL | Formatted SQL | Explicit SQL easy to compare against execution plans; requires manual DBMS compatibility and rollback control |
| Multi-DBMS support with mostly standard DDL changes | XML/YAML/JSON with change types | Leverages SQL generators; still test every target DBMS, especially data types and constraints |
| Existing reusable SQL library needing structured metadata/preconditions | XML/YAML/JSON with `sqlFile` or `sql` | Keeps Liquibase metadata clear while running manual SQL where needed |
| Multiple parallel teams, many releases, complex includes | XML/YAML/JSON master or version-verified alternative | Clear include order, ownership boundaries, and changeset identity control |

You do not have to force a single format across every file. For example, a YAML root changelog can include a formatted SQL file for a complex PostgreSQL data migration. However, mixing formats requires conventions for file placement, code review, naming, and validation so the changeset set remains predictable.

### 9.1. Suggested Repository Convention

A team might standardize on:

```text
db/changelog/
  db.changelog-master.yaml
  releases/
    2026-01.yaml
    2026-02.yaml
  changes/
    2026-01/
      001-create-customer.yaml
      002-add-preferred-name.yaml
    2026-02/
      001-backfill-preferred-name.sql
```

The master YAML loads releases in order; each release includes only the files it owns. `001-backfill-preferred-name.sql` only acts as **formatted SQL** if it contains valid directives or is loaded via `sqlFile` per design; those two mechanisms differ in how changeset boundaries and rollbacks are defined. Never infer how Liquibase interprets a file solely from its `.sql` extension.

Conventions should define `id`, `author`, file paths, rollback usage, precondition policies, context/label selection criteria, and review guidelines for large data migrations. This matters far more than debating which format saves a few lines.

## 10. Verification Workflow Across XML, YAML, JSON, and SQL

### 10.1. Verifying Against the Same Criteria

A verified lab or deployment does not stop at parsing the file. Core workflow:

1. **Pin the DBMS and Liquibase version** for the exercise; confirm drivers, permissions, and metadata configuration.
2. **Pick one of the four equivalent files**, point `changeLogFile` or `--changelog-file` to it; start with a test database that has the `customer` table without `preferred_name`.
3. Run `validate` to catch structural and reference errors detectable by Liquibase.
4. Run `status --verbose` to confirm pending changesets.
5. Run `update-sql` and review the expected SQL; compare SQL generated from the three declarative change types against the formatted SQL statement.
6. Run `update`, then inspect schema state and `DATABASECHANGELOG` to confirm `id`, `author`, `FILENAME`, and execution type.
7. Test the rollback path using your version's supported command on a test database, confirm the column is dropped, and assess affected data.
8. Repeat the workflow on a fresh database and on a copy of a database with existing history if preparing a format conversion or production release.

Example read/verification command sequence in a test environment:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

The sample commands assume the defaults file points to the target changelog and test database. If CLI commands or flags vary by version, consult `liquibase --help` and command-specific help. `update-sql` previews the expected SQL without executing DDL; only `update` modifies the schema. Test rollbacks on a safe copy because rollbacks can delete data.

### 10.2. Separating Syntax, Semantics, and Database State Checks

| Verification Layer | What You Learn | Example Errors Not Guaranteed to Be Caught Here |
|---|---|---|
| XML/YAML/JSON parser or formatted SQL directives | Is the representation syntactically valid? | Target table missing, missing ALTER TABLE privilege |
| `liquibase validate` | Are changelog structure and Liquibase rules valid? | Data violating foreign keys, SQL incompatible with runtime state |
| `update-sql` | What SQL is planned for the current config and DBMS? | Unsupported transactional DDL, active locks, real data errors |
| Execution on test DB | Does the migration succeed against test state? | Data and privilege differences between test and production |
| Testing on production-like copy | Do migration and rollback fit realistic scenarios? | Load spikes or out-of-band changes occurring after the copy |

Layering checks prevents teams from mistakenly thinking that choosing XML eliminates SQL testing, or choosing formatted SQL removes the need for `validate` and inspecting `DATABASECHANGELOG`.

## 11. Common Misconceptions When Comparing Formats

| Misconception | Accurate Understanding |
|---|---|
| XML, YAML, and JSON are three different migration engines | They express the same Liquibase change type and metadata model; differences are mainly syntax and editing tooling |
| Formatted SQL is just a plain `.sql` file | It requires proper headers/directives for Liquibase to recognize changesets; plain `.sql` loaded via `sqlFile` is handled differently |
| Declarative change types always work on every DBMS | Liquibase generates SQL per DBMS capabilities; not every change type, data type, or option is portable |
| Formatted SQL lacks changesets, checksums, or rollbacks | It can declare changesets, track history, and support directive-based rollbacks; exact features vary by version |
| Same `id`/`author` means converting XML to YAML keeps the same changeset | Identity also includes logical path; changing files can make the changeset appear new |
| Same generated SQL means the checksum never changes | Checksums depend on how Liquibase hashes changeset content; verify in practice during conversions |
| Having preconditions means dependency order no longer matters | Preconditions guard conditions; schema prerequisites and load order must still be structured correctly |
| A generated rollback is a safe rollback | Rollbacks can destroy data or break compatibility with the running application |
| Valid YAML syntax guarantees a valid changelog | You must still run `validate` and check DBMS compatibility, generated SQL, data state, and history |

## 12. Checklist for Choosing and Managing Changelog Formats

- [ ] Team has pinned the target DBMS, Liquibase version, and actual extensions/editions.
- [ ] Everyone understands XML/YAML/JSON use change types, whereas formatted SQL centers on handwritten SQL.
- [ ] A primary changelog syntax is chosen with clear criteria for when formatted SQL is warranted.
- [ ] Examples, property names, preconditions, and directives are verified on the running version.
- [ ] `id`, `author`, file identity, and `logicalFilePath` are kept stable after deployment.
- [ ] Multiple equivalent representations of the same migration are never loaded into the same execution stream.
- [ ] `include`/`includeAll` order and changeset prerequisites are reviewed by the same standards across all formats.
- [ ] DBMS-specific SQL changes have an intentional scoping strategy via DBMS/context/label filters.
- [ ] Each changeset has a rollback or forward-fix plan evaluated against real data.
- [ ] CI/CD runs `validate`, `status`, and `update-sql` review with the right changelog, connection, and contexts/labels.
- [ ] Format conversions of deployed migrations are tested on both clean databases and databases with existing history.
- [ ] Differences between Liquibase CLI and Spring Boot configurations are documented to avoid targeting the wrong changelog or database.

XML, YAML, and JSON all fit well when authoring **declarative changelogs** rich in metadata and leveraging Liquibase change types. Formatted SQL fits well when specific SQL must be controlled and reviewed directly. Migration reliability comes not from the file extension, but from stable changeset identity, clear dependency ordering, sound preconditions, verified rollbacks, and consistent deployment discipline across environments. That is the foundation for `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to manage schemas and data traceably, verifiably, and safely.
