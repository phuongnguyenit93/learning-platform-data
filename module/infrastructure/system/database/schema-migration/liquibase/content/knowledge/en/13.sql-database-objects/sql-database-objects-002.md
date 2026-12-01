# Using `sqlFile` and Managing External SQL Resources

## 1. Context and Learning Objectives

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the focus is on managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **SQL and Objects** section, not every operation is convenient to express using change types like `createTable`, `addColumn`, or `createIndex`.

Some changes are written more naturally as SQL: view definitions, functions, procedures, triggers, DBMS-specific indexes, multi-step data updates, or operations supplied by a DBA as scripts. When SQL is long, putting everything inside the `sql` attribute in YAML makes the file hard to read and review. **`sqlFile`** allows a changeset to reference **an external SQL resource**, while Liquibase still manages execution order and changeset state.

After this lesson, you will be able to:

1. Distinguish between the `sql` change type, `sqlFile`, and a formatted SQL changelog.
2. Organize `.sql` files alongside changelogs in a repository, classpath, or deployment artifact.
3. Intentionally configure `path`, `relativeToChangelogFile`, `encoding`, `splitStatements`, `endDelimiter`, and `stripComments`.
4. Handle SQL with multiple statements, semicolons inside functions/procedures, comments, and DBMS-specific syntax.
5. Understand the relationship between SQL file contents, checksums, `runOnChange`, `DATABASECHANGELOG`, and modifying deployed changesets.
6. Create dedicated rollbacks, test data changes, and avoid conflating Liquibase rollback with transaction rollback.
7. Verify resources are properly packaged into a Spring Boot JAR or CI/CD artifact and validate SQL before running `update`.

**Key takeaway:** `sqlFile` separates **SQL content** from **migration orchestration metadata**. It does not automatically convert SQL across DBMSs, does not automatically back up data, and does not bypass Liquibase's history mechanism.

## 2. What is `sqlFile` and how does it differ from `sql`?

Liquibase loads the changelog to determine which changesets need to be executed. A changeset can declare `sqlFile` to point to a SQL file containing the actual statements. Liquibase reads the specified resource content, processes it according to the corresponding configuration, and uses the configured connection channel to execute it on the DBMS.

Comparing three approaches:

| Approach | Where does the SQL live? | When is it suitable? | What to watch out for |
|---|---|---|---|
| `sql` | Inside the `changes` section of a YAML/XML/JSON changelog | Short SQL, easy to read right inside the changeset | Long SQL makes the changelog hard to review |
| `sqlFile` | In a `.sql` file referenced by the changeset | Views, functions, procedures, long DML, DBMS-specific SQL | Must manage paths, encoding, checksums, and packaging |
| **Formatted SQL changelog** | In a `.sql` file with Liquibase headers/markers declaring changesets | Wanting to place changeset definitions and SQL directly inside the SQL file | This is a **changelog format**, distinct from plain SQL loaded by `sqlFile` |

Example using inline `sql`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-update-flag-inline
      author: schema-team
      changes:
        - sql:
            sql: >
              UPDATE app.feature_flags
              SET enabled = TRUE
              WHERE flag_key = 'invoice_export'
```

Equivalent in purpose, but extracting the SQL externally:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-update-flag-external
      author: schema-team
      changes:
        - sqlFile:
            path: sql/update_invoice_flag.sql
            relativeToChangelogFile: true
            encoding: UTF-8
```

Content of the resource `sql/update_invoice_flag.sql`:

```sql
UPDATE app.feature_flags
SET enabled = TRUE
WHERE flag_key = 'invoice_export';
```

The two example changesets above have **different IDs**; they only illustrate organization approaches and **should not both be deployed** if they affect the same target. Once a project chooses a style, maintain traceable changeset history rather than arbitrarily converting styles and changing IDs to re-run.

### 2.1. Plain SQL is not a formatted SQL changelog

A file referenced by `sqlFile` normally contains only the SQL statements to run. It does not need a `--liquibase formatted sql` header or `--changeset author:id` markers. The outer YAML changelog remains the place that defines `id`, `author`, preconditions, contexts, labels, and rollbacks.

Conversely, a formatted SQL changelog contains Liquibase control markers itself, for example:

```sql
--liquibase formatted sql

--changeset schema-team:001-create-view
CREATE VIEW app.v_invoice AS
SELECT invoice_id, status FROM app.invoice;
```

The snippet above only illustrates a **different format**. Do not confuse a SQL file containing changeset markers with plain SQL for `sqlFile` to read, because how Liquibase parses the file, identifies changesets, and organizes history differs.

## 3. Directory structure and a complete example

A convenient layout for a Java/Spring Boot project is placing changelogs and SQL side by side under the resources directory:

```text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── sql/
            ├── views/
            │   └── v_order_status.sql
            └── rollback/
                └── drop_v_order_status.sql
```

In this example, `db.changelog-master.yaml` is the root changelog, while the two SQL files are referenced resources. The paths below are **illustrative templates**; they must be created in a real project before running. This lesson does not create SQL files or execute migrations.

### 3.1. YAML changelog pointing to SQL

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-create-order-status-view
      author: schema-team
      dbms: postgresql
      runOnChange: true
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - sqlFile:
            path: sql/views/v_order_status.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
            stripComments: false
      rollback:
        - sqlFile:
            path: sql/rollback/drop_v_order_status.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
```

Meaning of the attribute groups:

- `id`, `author`, and the changelog file identifier form the changeset identity in history.
- `dbms: postgresql` restricts the changeset to PostgreSQL; this SQL is not applied across all DBMSs.
- `runOnChange: true` is appropriate when a view definition may be intentionally updated within the same changeset; you must understand checksums and deployment impacts.
- `preConditions` verifies that the `app.orders` table exists before applying the view.
- `sqlFile.path` is the SQL file location; `relativeToChangelogFile: true` resolves the path relative to the changelog file.
- `encoding: UTF-8` tells Liquibase the character encoding of the resource.
- `splitStatements: false` is used for a file containing **a single SQL statement**, preventing accidental splitting of complex content.
- `rollback` points to a separate reversal SQL resource.

### 3.2. Referenced SQL to create the view

Content of `sql/views/v_order_status.sql`:

```sql
CREATE OR REPLACE VIEW app.v_order_status AS
SELECT
    status,
    COUNT(*) AS order_count
FROM app.orders
GROUP BY status;
```

This is a PostgreSQL-style view definition. For more complex changes, `CREATE OR REPLACE VIEW` has restrictions regarding columns, types, and dependencies; not every modification is guaranteed to be safely replaceable. If the view does not exist yet, the statement creates it; if it already exists and the statement is supported by PostgreSQL, it can update the definition.

### 3.3. Referenced rollback SQL

Content of `sql/rollback/drop_v_order_status.sql`:

```sql
DROP VIEW IF EXISTS app.v_order_status;
```

This rollback is suitable for **dropping the view** when the changeset created the view for the first time and dependencies permit. However, if the changeset has `runOnChange: true` and has updated the view definition multiple times, the `DROP VIEW` script **does not restore the previous version's view definition**. To revert to an older definition, you must preserve that version and design a compensating migration or an appropriate rollback procedure.

Do not treat a single `DROP VIEW` statement as a complete rollback strategy for all view changes. Objects referencing the view can cause the command to fail; using `CASCADE` carelessly can affect other objects.

### 3.4. Execution sequence

```mermaid
flowchart TD
    A["YAML Changelog"] --> B["Liquibase selects changeset"]
    B --> C["Compare DATABASECHANGELOG / checksum"]
    C --> D["Check preconditions"]
    D --> E["Load sqlFile resource by path"]
    E --> F["Apply encoding, splitStatements, delimiter"]
    F --> G["JDBC / executor"]
    G --> H["DBMS executes SQL"]
    H --> I["Liquibase records history"]
```

The diagram is a logical model to understand responsibilities. Loading SQL, computing checksums, and evaluating preconditions in internal implementations may occur in slightly different specific orders depending on the version. In essence, **Liquibase orchestrates**, **the SQL resource holds the statements**, **the driver/executor sends the commands**, and **the DBMS executes and enforces permissions**.

## 4. Path management: `path` and `relativeToChangelogFile`

This is a very common cause of migrations working on a developer machine but failing in CI/CD or when packaged into a JAR.

### 4.1. `path` is the path to the SQL resource

Example:

```yaml
- sqlFile:
    path: sql/views/v_order_status.sql
    relativeToChangelogFile: true
```

If the changelog resides at `db/changelog/db.changelog-master.yaml`, setting `relativeToChangelogFile: true` causes the path to be resolved relative to the changelog's location. In the structure from section 3, the target resource is `db/changelog/sql/views/v_order_status.sql`.

Do not assume paths are always relative to **the terminal's current working directory**. When `relativeToChangelogFile` is not enabled, Liquibase resolves resources according to the search mechanism and path configuration of the running environment/version, such as search path or classpath. Therefore, results can differ when moving between CLI, containers, and Spring Boot.

### 4.2. Resources must exist in the actual runtime artifact

In Spring Boot, files under `src/main/resources` are normally packaged into the application's classpath. However, verify that the actual JAR contains both the YAML changelog **and the referenced SQL files**. Simply having sources in the repository does not prove the artifact contains all resources, especially when builds have resource filtering or exclusion rules.

With standalone Liquibase CLI, ensure the path or search path can see the corresponding resources. If CI checks out or copies only a single changelog file while omitting the `sql` directory, the changeset will report resource not found.

### 4.3. Stable paths and portability

Several practical rules:

1. Use relative paths anchored cleanly to the changelog where appropriate.
2. Keep SQL files in the same version control branch as the changelog that invokes them.
3. Do not reference absolute paths on personal machines such as `C:\Users\...` or `/home/developer/...`.
4. Check exact filename casing; Linux filesystems are typically case-sensitive, whereas some developer machines are case-insensitive.
5. Avoid chained `../` segments that escape the resource root and rely on specific build layouts.
6. If moving a changelog or SQL file, assess the impact on path resolution, checksums, and changeset identity.
7. Do not assume resource files sit on a real filesystem when running from a packaged JAR; libraries must read resources through supported mechanisms.

**In particular:** `sqlFile.path` references a SQL resource; whereas `include` or `includeAll` brings **changelogs** into the loading process. If an `includeAll` configuration accidentally scans a plain SQL directory, Liquibase may attempt to interpret those files as changelogs and fail. Separate directories or include scopes to avoid mixing the two roles.

### 4.4. Changing paths and history

Changeset identity typically depends on ID, author, and the path identifier of the **changelog containing the changeset**. Renaming or relocating a changelog file can cause Liquibase to treat an old changeset as new if `logicalFilePath` is not handled properly.

Changing a `sqlFile` resource path must also be reviewed because it can make the resource unfindable or alter the definition used to calculate the checksum, depending on version and calculation rules. Do not change paths solely to evade checksums or force re-execution of a deployed change.

## 5. Text encoding: `encoding`, BOM, and line endings

A `.sql` file may contain object names, literals, comments, or Unicode data. To reduce cross-environment discrepancies, standardize on **UTF-8** for SQL resources and declare it when needed:

```yaml
- sqlFile:
    path: sql/data/seed_description.sql
    relativeToChangelogFile: true
    encoding: UTF-8
```

Example SQL content:

```sql
UPDATE app.localization
SET display_name = 'Hóa đơn điện tử'
WHERE localization_key = 'invoice.title';
```

If the file was saved in a different encoding while Liquibase reads it as UTF-8, accented characters may become corrupted or cause the SQL to fail. When committing SQL exported from a DBA tool into the repository, verify the source encoding; do not just rename the file extension and assume it is UTF-8.

Several factors to check:

- **BOM** (byte order mark): depending on the parser, a leading BOM can cause failure to recognize the first keyword or introduce stray characters. Test with actual files and standardize formatting via team tooling.
- **CRLF/LF**: most parsers handle multiple line-ending styles, but statement separators or specialized script syntax may be line-dependent. Normalize through repository settings and validate the SQL.
- **Unicode normalization**: names and literals containing Unicode characters can look visually identical while having different byte sequences. Avoid complex identifiers when unnecessary.
- **Client/DBMS encoding**: UTF-8 in the file is not enough if the database, JDBC connection, or collation uses a different policy. Verify stored values and query real data.

Do not use `encoding` to alter business semantics. It only helps read **characters from the SQL resource**; it does not handle quoting, escaping, or data types.

## 6. Statement splitting: `splitStatements` and `endDelimiter`

This is the most error-prone area when SQL files are long or structurally complex.

### 6.1. Why is statement splitting necessary?

A file may contain multiple statements:

```sql
UPDATE app.settings SET enabled = TRUE WHERE key_name = 'feature_a';
UPDATE app.settings SET enabled = FALSE WHERE key_name = 'feature_b';
```

When using the standard JDBC executor, Liquibase has a mechanism to split content into individual statements to send separately. The `splitStatements` attribute controls splitting for supported SQL change types. To understand and control behavior, **do not rely on defaults**: specify it explicitly when a file contains multiple statements and inspect the actual SQL.

Example:

```yaml
- sqlFile:
    path: sql/data/update_feature_flags.sql
    relativeToChangelogFile: true
    encoding: UTF-8
    splitStatements: true
    endDelimiter: ";"
```

This configuration expresses the intent to split the file on the `;` terminator when the parser recognizes statement boundaries. However, splitting SQL is not as simple as cutting on every `;` character: semicolons can appear inside string literals, comments, or procedure/function bodies.

### 6.2. When the file is **a single complex statement**

Suppose a PostgreSQL function has internal statements ending with `;`:

```sql
CREATE OR REPLACE FUNCTION app.normalize_code(input_code text)
RETURNS text
LANGUAGE plpgsql
AS $function$
BEGIN
    IF input_code IS NULL THEN
        RETURN NULL;
    END IF;

    RETURN upper(trim(input_code));
END;
$function$;
```

If Liquibase splits the file on a `;` inside the function body, the SQL will be cut incorrectly and the DBMS will throw a syntax error. A commonly appropriate choice when the file contains **one complete CREATE FUNCTION statement** is:

```yaml
- changeSet:
    id: 011-create-normalize-code
    author: schema-team
    dbms: postgresql
    runOnChange: true
    changes:
      - sqlFile:
          path: sql/functions/normalize_code.sql
          relativeToChangelogFile: true
          encoding: UTF-8
          splitStatements: false
```

When `splitStatements: false` is set, Liquibase avoids splitting internal statements via this mechanism. The file should contain only a single SQL unit that the configured executor/driver executes properly. Do not bundle arbitrary multiple statements into a file and disable splitting without knowing whether the driver and DBMS can process the entire string.

### 6.3. `endDelimiter`: not every delimiter is the same

Some SQL tools use different separators, such as `GO` in scripts for SQL Server or `/` on its own line in Oracle-related conventions. `endDelimiter` lets you configure the terminator used by Liquibase's processing mechanism when appropriate.

Illustrative example for an environment and SQL designed to use the `GO` separator:

```yaml
- sqlFile:
    path: sql/sqlserver/batch.sql
    relativeToChangelogFile: true
    splitStatements: true
    endDelimiter: "GO"
```

This example only shows how to declare it; for it to work, you must verify the **Liquibase version**, file contents, executor, and actual DBMS. `GO` is a batch marker in certain tools, not a standard SQL statement understood by every DBMS. Do not send a raw `GO` string as a SQL command if the executor does not handle it.

### 6.4. Executing with a native executor

Some deployment methods, editions, or Liquibase features allow using a native database tool's executor, such as a specialized CLI client. In that case, the native tool can handle delimiters and scripts itself. `splitStatements` or `endDelimiter` choices suited for the JDBC executor **are not necessarily suitable for a native executor**.

Verify support in your Liquibase version, executor configuration, licensing policies if applicable, and delimiter handling rules. Do not enable a native executor simply because a script had a syntax error; first determine whether the file is being split incorrectly, lacks DBMS syntax, or uses commands only the CLI tool understands.

### 6.5. Configuration selection rules

| File type | Control suggestion | What to verify |
|---|---|---|
| A single `CREATE VIEW` | `splitStatements: false` or tested mechanism | The entire file's SQL is one valid statement |
| A `CREATE FUNCTION` containing multiple internal `;` | Usually `splitStatements: false` with JDBC | The driver processes the complete function definition |
| Multiple independent SQL statements, each ending with `;` | `splitStatements: true` and an appropriate delimiter | No false splits inside strings, comments, or blocks |
| Scripts with `GO` or special markers | Appropriate `endDelimiter` / executor | Supported by Liquibase version and DBMS tooling |
| Scripts for backup tools, shell, or database CLI | May not suit JDBC-based `sqlFile` | Requires a dedicated supported process/executor |

**Important:** There is no single optimal `splitStatements` or `endDelimiter` value for every file. You must read the SQL content, understand the DBMS, inspect the generated SQL, and test on the actual executor.

## 7. Handling comments: `stripComments`

SQL files may contain various forms of comments:

```sql
-- Update feature status for the release
UPDATE app.feature_flags
SET enabled = TRUE
WHERE flag_key = 'invoice_export';

/* Deployment note:
   verify locks and dependencies before updating. */
```

The `stripComments` attribute controls whether Liquibase removes SQL comments according to parser capabilities when processing the file:

```yaml
- sqlFile:
    path: sql/data/enable_feature.sql
    relativeToChangelogFile: true
    stripComments: false
```

Do not enable `stripComments: true` mechanically. Some DBMSs or tools use comments that carry special meaning, such as optimizer hints `/*+ ... */` or executor directives. If the parser strips them, SQL behavior may change or directives may be lost. Conversely, if preserving comments, ensure comment content does not trick the statement splitter.

Review rule: comments should not contain passwords, tokens, or personal information; keeping comments in SQL files can cause them to appear in logs, SQL previews, or observability systems.

## 8. DBMS-specific SQL and migration portability

`sqlFile` sends the prepared SQL content to the DBMS through the configured execution channel. It does **not** automatically translate PostgreSQL syntax into Oracle or SQL Server syntax.

Example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON app.orders(created_at);
```

`CONCURRENTLY` is a PostgreSQL-specific option for certain index operations. If you embed this SQL in a file and run it on another DBMS, errors may occur. Furthermore, `CREATE INDEX CONCURRENTLY` in PostgreSQL has special transaction requirements; a changeset running inside a default transaction may not be compatible. It must be isolated and tested according to DBMS mechanics.

You can restrict the changeset using the `dbms` attribute:

```yaml
- changeSet:
    id: 101-pg-special-index
    author: schema-team
    dbms: postgresql
    runInTransaction: false
    changes:
      - sqlFile:
          path: sql/postgresql/create_orders_index_concurrently.sql
          relativeToChangelogFile: true
          encoding: UTF-8
          splitStatements: false
```

This is an example for a PostgreSQL context; before using it in production, verify the DBMS version, command validity, privileges, locks, and especially mid-execution failure scenarios. `runInTransaction: false` can lead to a partially applied state if a file contains multiple statements, so in this example the file must contain **one controlled operation**.

### 8.1. Do not treat SQL file edits as "just editing a resource"

Once a SQL file belongs to a deployed changeset, its content is part of the migration definition that must be governed and reviewed. Changing the target table, `WHERE` condition, or DDL in an old file can alter the checksum or cause history conflicts. SQL files must be reviewed like migration code, not arbitrary helper scripts that can be edited at any time.

### 8.2. Schema names and property substitution

With hand-written SQL, you may need to vary schema names across environments:

```sql
SELECT COUNT(*) FROM ${targetSchema}.orders;
```

This is a Liquibase property reference in contexts where substitution is supported. However, **property substitution is text replacement**, not a JDBC bind parameter, and provides no SQL injection protection. If the `targetSchema` value is unvalidated, the SQL can become invalid or dangerous. Use an allowlist of schema names, authoritative configuration sources, and inspect generated SQL in the target environment.

Do not assume every file or every native executor mechanism substitutes properties identically; verify against your actual Liquibase and executor versions.

## 9. Checksums, `runOnChange`, and SQL file immutability

Liquibase records changesets in `DATABASECHANGELOG` along with their identity and checksum. With `sqlFile`, **the SQL resource content is included in the changeset checksum calculation as supported by Liquibase**; therefore, modifying an already-deployed SQL statement is usually no longer a harmless change.

### 9.1. Default changesets: create a new one for later changes

Example data migration changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: 200-normalize-old-status
      author: schema-team
      changes:
        - sqlFile:
            path: sql/data/normalize_old_status.sql
            relativeToChangelogFile: true
            encoding: UTF-8
```

After running it, the team discovers an additional status needs updating. The controllable approach is to **create a new changeset**, with a new SQL file or new SQL content and a new ID; do not silently edit `normalize_old_status.sql` after deployment. This keeps change history reconcilable across environments.

If one environment has deployed the old file while another has not, editing the old file can cause checksum mismatches or execution differences, making releases unpredictable.

### 9.2. `runOnChange: true` for replaceable objects

For view or procedure definitions designed to be re-created, `runOnChange: true` allows Liquibase to consider re-running when related content changes according to checksum detection.

```yaml
- changeSet:
    id: 301-upsert-view
    author: schema-team
    runOnChange: true
    dbms: postgresql
    changes:
      - sqlFile:
          path: sql/views/v_order_status.sql
          relativeToChangelogFile: true
          encoding: UTF-8
          splitStatements: false
```

Suitable when the file contains `CREATE OR REPLACE VIEW ...` and the DBMS allows updating the corresponding definition. This is **not** a silver bullet for every change: changing view column types, dropping columns, or modifying dependencies may require explicit migrations.

Changes affecting only whitespace/comments may not cause the checksum mechanism to trigger re-execution, depending on the change type and version. Therefore, do not expect "any character change in the SQL file always re-runs"; verify actual behavior when needed.

### 9.3. `runAlways` vs. `runOnChange`

- `runOnChange: true`: re-runs when the changeset definition changes according to Liquibase's detection mechanism.
- `runAlways: true`: re-runs every time the update process selects that changeset, even if the file is unchanged.
- If using both: you must understand both checksum mechanics and repetition side effects. Never use `runAlways` for `CREATE TABLE` or non-idempotent `INSERT` just to "make sure it runs".

Do not edit IDs, authors, or move a changelog to another path to force the system to treat an old changeset as new. Nor should you delete `DATABASECHANGELOG` rows or refresh checksums simply to cover up out-of-band SQL file edits.

## 10. Rollback when SQL lives in external resources

A SQL file describing only forward migration does not automatically provide a reversal path. `sqlFile` cannot infer how to reverse an arbitrary operation, especially data updates or dropped columns/tables.

### 10.1. Organizing a separate rollback file

A changelog can reference one forward file and one reversal file:

```yaml
databaseChangeLog:
  - changeSet:
      id: 401-create-demo-view
      author: schema-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/views/create_demo_view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
      rollback:
        - sqlFile:
            path: sql/rollback/drop_demo_view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
```

Forward file:

```sql
CREATE VIEW app.demo_view AS
SELECT order_id, status
FROM app.orders;
```

Rollback file:

```sql
DROP VIEW IF EXISTS app.demo_view;
```

This approach may suit creating a new view and wanting to drop it during rollback. Check dependencies and DBMS version. If an earlier version of the view existed, a `DROP VIEW` rollback only drops the object; it does not restore the previous definition.

### 10.2. When data changes, rollback needs old data

Example SQL:

```sql
UPDATE app.orders
SET status = 'ARCHIVED'
WHERE status = 'LEGACY';
```

You cannot assume the reverse statement `UPDATE ... SET status='LEGACY' WHERE status='ARCHIVED'` is safe: some rows might already have had status `ARCHIVED` beforehand. If exact rollback is required, design storage for affected IDs and original values, a reliable data copy, or a verifiable business compensation plan.

For `DROP TABLE` and `DROP COLUMN`, recreating the object does not automatically restore deleted values. Backups/restores and recovery testing tailored to the DBMS are required.

### 10.3. Rollback differs from transaction rollback

JDBC/DBMS transaction rollback only handles changes still inside an active suitable transaction, depending on DBMS support. Liquibase rollback is **a reverse migration** over deployed history. They are not synonymous. Some DDL performs an implicit commit or cannot be completely undone even if the changelog has a `rollback` block.

To prepare a release, preview the rollback SQL with the exact Liquibase version tool, evaluate ordering and privileges, and test on a database in a matching state. Do not assume having a `rollback.sql` file is enough to satisfy RPO/RTO.

## 11. Data migration with `sqlFile`: performance and safety

External SQL files are often well suited for backfills or multi-step data migrations. However, large data operations require special consideration.

Suppose `app.orders` has `legacy_status` and `normalized_status` columns. A script that updates only rows lacking a new value:

```sql
UPDATE app.orders
SET normalized_status = upper(trim(legacy_status))
WHERE normalized_status IS NULL
  AND legacy_status IS NOT NULL;
```

This is illustrative SQL; the `upper(trim(...))` mapping is only appropriate if the business confirms that transformation is valid. This lesson does not recommend using this exact SQL on real order statuses without checking the value domain.

Changelog:

```yaml
databaseChangeLog:
  - changeSet:
      id: 501-backfill-normalized-status
      author: schema-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: normalized_status
      changes:
        - sqlFile:
            path: sql/data/backfill_normalized_status.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
```

### 11.1. Assessing database impact

Before running a large DML operation, inspect:

1. Expected number of rows updated and percentage of the entire table.
2. Indexes, locks, runtime, transaction logs, replication lag, and timeout risks.
3. Effects of triggers, constraints, and business rules.
4. State of applications concurrently reading/writing data.
5. Behavior if the script re-runs after failure or when a pipeline retries.
6. Source storing old values if data rollback is needed.
7. Compatibility across environments and DBMS versions.

A script with a `WHERE` clause that looks "rerunnable" is not necessarily truly idempotent if data changes concurrently or the script contains non-deterministic functions. Test on sufficiently representative data.

### 11.2. Batching and transactions

A SQL file containing a full-table update can hold long locks and generate massive logs. For multi-million-row tables, a batched backfill job with business checkpoints and progress monitoring is usually better than stuffing everything into a single changeset. If using Liquibase, define a clear changeset-splitting, transaction, and retry strategy.

A changeset with `runInTransaction: false` is not inherently safer. On DBMSs without transactional DDL or with non-atomic scripts, mid-flight failures can leave data modified while history remains incomplete. Record the actual state before retrying.

## 12. Integrating `sqlFile` with Spring Boot

In a Spring Boot project, Liquibase can be configured to read the changelog from the classpath:

```yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

When the application runs, Spring Boot invokes Liquibase according to its startup configuration. With the resource tree in section 3, the YAML changelog points to SQL files relatively within the same resource area. If the built JAR omits `sql/views/v_order_status.sql`, Liquibase cannot load the changeset referencing it.

Points to verify:

- The build packages all YAML/XML and `.sql` files into `src/main/resources` or the target classpath.
- `spring.liquibase.change-log` points to the exact root changelog.
- `relativeToChangelogFile: true` resolves to the right location inside the actual artifact.
- The connection user has privileges to execute DDL/DML, write to `DATABASECHANGELOG`, and acquire Liquibase locks in the configured schema.
- Local, staging, and production profiles do not accidentally alter paths or SQL resources.
- SQL files containing DBMS-specific statements are constrained by `dbms` or appropriate changelog design.
- Restarts or multiple replicas can trigger Liquibase multiple times; `runAlways` changesets or non-idempotent migration logic must be managed carefully.

For multi-replica production deployments, a **dedicated migration job** before bringing up the new application version can separate DDL privileges from application DML privileges and coordinate schema change timing. This decision depends on deployment architecture and compatibility requirements across application versions.

## 13. CI/CD integration: one artifact, one resource set, one review result

In a pipeline, ensure **the changelog and SQL files always come from the same commit/artifact**. If the changelog comes from a new revision while SQL files are fetched from an old revision, checksums, SQL, and execution outcomes may mismatch.

### 13.1. A controlled deployment workflow

```mermaid
flowchart TD
    A["Checkout commit / artifact"] --> B["Verify changelog + sqlFile resources"]
    B --> C["Package consistent artifact"]
    C --> D["Liquibase validate"]
    D --> E["Status / inspect pending changesets"]
    E --> F["Update-sql and review SQL"]
    F --> G{"Right environment and approved?"}
    G -- "No" --> H["Stop, fix issues"]
    G -- "Yes" --> I["Liquibase update"]
    I --> J["Verify DATABASECHANGELOG and database"]
```

Across every step, use the same:

- Release commit/tag and changelog path.
- Liquibase version and extensions/JDBC drivers.
- Database, schema, context/label filters, and changelog parameters.
- Artifact containing the inspected SQL resources.
- Migration identity and appropriate secret-provisioning mechanism.

Do not download a `.sql` file from a mutable URL at deploy time without content pinning and trusted provenance. SQL migrations require provenance and traceability just like source code.

### 13.2. Illustrative verification commands

After configuring secure connections in the runtime environment, you can use the corresponding CLI operations:

```bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
```

These are illustrative commands following modern CLI naming conventions. Command names, flag positions, or URL configuration methods may differ by version; check the documentation for your specific version. `validate` checks the changelog within Liquibase's capabilities but does not prove the SQL will succeed. `status` shows changesets expected to run based on history and filters. `update-sql` helps review the SQL Liquibase plans to generate/send. These steps do not replace testing on a real DBMS.

### 13.3. Inspecting SQL files inside the artifact

Beyond running `validate`, the pipeline should verify:

1. Every `sqlFile.path` actually exists inside the artifact.
2. Files are saved as UTF-8 without abnormal characters.
3. Files are reviewed and contain no secrets, credentials, or unplanned destructive commands.
4. SQL objects target the correct schema/database and match the driver/DBMS.
5. `splitStatements`, delimiters, and the executor do not mis-split procedures/functions.
6. Checksum integrity is not broken by modifying already-deployed files.
7. Rollback resources are present and reviewed just like forward files.
8. Migration tests run against both a clean database **and** a database with existing history, as the two cases can behave differently.
9. The SQL preview for the exact target environment/version has been reconciled against the release plan.

Do not treat a commit "validated locally" as proof that the artifact running in staging/production has all files and selects the right changesets.

## 14. Diagnosing common errors

| Symptom | Possible cause | What to inspect |
|---|---|---|
| SQL file not found | Wrong `path`, missing resource during packaging, wrong classpath/search path | Inspect artifact, `relativeToChangelogFile`, case sensitivity, and path |
| Works locally, fails in JAR | SQL file not copied into resources or path relied on terminal directory | Compare JAR contents and how Liquibase loads resources |
| SQL error at `END` line or inside function | `splitStatements` split an internal `;` | Keep one statement per file, try `splitStatements: false` where appropriate |
| Error near `GO` or `/` | Native SQL tool delimiter passed verbatim to DBMS | Choose appropriate `endDelimiter`/executor and test |
| Vietnamese/accented characters corrupted | Mismatched file encoding, BOM, or client/database charset | Verify UTF-8, driver, and actual stored data |
| SQL missing comments/hints | `stripComments: true` or parser comment handling | Inspect configuration and executed SQL |
| Changelog reports checksum mismatch | Content of SQL file in an already-deployed changeset was edited | Compare revisions, restore old file, or create a new changeset |
| View not updated as expected | One-time changeset, `runOnChange` unsuitable, or checksum unchanged | Check `DATABASECHANGELOG`, logs, and view definition |
| Rollback drops view instead of restoring old version | Rollback file only contains `DROP VIEW` | Design a compensating migration or script restoring prior definition |
| DML runs slowly and holds locks | Script too large, long transaction, or index/trigger overhead | Estimate data volume, batching, transactions, and monitoring |
| PostgreSQL SQL runs on another DBMS | Missing `dbms` filter or wrong datasource selected | Check DBMS/driver and migration branches |
| SQL preview differs from actual run | Data, history, artifact, or filters changed after review | Pin inputs and reconcile closely before deployment |

### 14.1. Troubleshooting principles

- Diagnose in layers: path/resource → parser/delimiter → connection/DBMS → data and privileges → Liquibase history.
- Before retrying, identify which SQL executed and which transactions committed; especially for multi-statement scripts.
- Do not delete `DATABASECHANGELOG` rows, alter IDs, or refresh checksums solely to avoid errors.
- Do not fix "SQL file not found" by randomly copying files into multiple directories; fix the actual resource loading mechanism.
- If DBMS differences must be handled, split changes or deployment branches clearly and test them.
- When modifying an external file of a previously deployed changeset, assess checksum and history impacts across all environments.

## 15. Hands-on Lab: managing a view with `sqlFile`

**Prompt:** A service using PostgreSQL has a table `app.orders(order_id, status)`. The team wants to create a view `app.v_order_status` to aggregate order counts by status. The view needs to be created in the initial migration; when a reviewed definition change occurs, Liquibase should be able to update the view in a later deployment. The team also wants a basic rollback command.

**Suggested design:**

1. Place `db.changelog-master.yaml` and SQL files following the directory tree in section 3.
2. In the changelog, define a changeset with fixed `id` and `author`, `dbms: postgresql`, `runOnChange: true`, and `preConditions` checking `app.orders`.
3. Use `sqlFile` pointing to `sql/views/v_order_status.sql` with `relativeToChangelogFile: true`, `encoding: UTF-8`, and suitable statement-splitting settings.
4. In the SQL file, use `CREATE OR REPLACE VIEW ... AS SELECT ... GROUP BY ...`.
5. Declare `rollback` pointing to `sql/rollback/drop_v_order_status.sql`.
6. Generate preview SQL and check schema, view names, and rollback statement before running.
7. Test on both a clean database and a database that already has the view; inspect checksums, `runOnChange`, view output, and execution time.
8. If complex view changes prevent `CREATE OR REPLACE VIEW` from executing directly, design a new changeset or dependent sequence of changes instead of forcing an update.
9. Package all resources into the Spring Boot or pipeline artifact; verify the packaged artifact and ensure no secrets are in SQL files.

### 15.1. Self-check questions

1. How do `sqlFile` and formatted SQL changelogs differ in where changeset metadata is placed?
2. Why does `relativeToChangelogFile: true` typically reduce errors when running from another directory or environment?
3. What can happen if a `CREATE FUNCTION` file contains multiple `;` characters but `splitStatements` is misconfigured?
4. Why does a new SQL file in the repository not guarantee it exists when running from a Spring Boot JAR?
5. How can editing the content of a SQL file referenced by an already-executed changeset affect checksums?
6. `runOnChange: true` fits views, but why should it not be applied automatically to all data migrations?
7. Does a `DROP VIEW` rollback file restore the view definition from before the update?
8. When running from CI/CD, why must the commit of both the changelog and SQL files be pinned?
9. When should you use per-DBMS SQL instead of trying to write one script for all engines?
10. Is saving a SQL file in UTF-8 sufficient to guarantee all Vietnamese/non-ASCII literals are stored accurately in the DBMS?

### 15.2. Practice review criteria

A passing solution requires: clear resource structure; valid YAML changeset; purposeful forward and rollback SQL; deterministic path resolution; appropriate encoding; tested split/delimiter settings; explanation of checksums, `runOnChange`, and rollback risks; plus a plan to verify the artifact actually contains the files. The examples in this lesson are provided for study and design; **no actual database or Liquibase CLI was executed within the scope of this lesson**.

## 16. Principles to remember

- Use `sqlFile` when managing long or specialized SQL in separate files, while keeping changeset metadata in the changelog.
- Distinguish **plain SQL loaded by `sqlFile`** from a **formatted SQL changelog** containing Liquibase markers.
- Manage SQL files like migration source code: code review, version control, provenance, and immutable artifacts.
- Specify `path`, prefer `relativeToChangelogFile: true` where appropriate, and verify resources on the classpath/JAR.
- Standardize on UTF-8, check for BOMs, and inspect Unicode literals when migrating data.
- Choose `splitStatements`/`endDelimiter` per script type and executor; do not rely blindly on defaults for complex procedures without testing.
- Use `stripComments` only after confirming comments contain no hints/directives that must be kept.
- Restrict dialect-specific SQL using `dbms` or conditional changes; do not assume drivers translate syntax.
- Reconcile SQL file contents against checksums and `DATABASECHANGELOG` history; prefer new changesets for auditable changes.
- `runOnChange` suits certain replaceable object definitions; also account for dependencies and rollbacks.
- Design rollbacks and data recovery separately; Liquibase does not automatically reconstruct deleted data.
- Use the same artifact, configuration, filters, and driver between preview and deployment steps.
- Treat `validate`, `status`, and `update-sql` as pre-update checks, then verify the actual DBMS after updating.

**Conclusion:** `sqlFile` helps decouple SQL from the changelog so migration code is easier to read, review, and reuse in release workflows. Still, migration reliability depends on properly managing **resource files, paths, charsets, SQL statement splitting, checksum history, rollbacks, target DBMSs, and deployment artifacts**. Once these conditions are verified, teams can use external SQL in Liquibase while preserving traceability across the full schema and data change lifecycle.
