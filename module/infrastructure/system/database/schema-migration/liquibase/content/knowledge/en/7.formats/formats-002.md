# Writing YAML Changelogs and Avoiding Data Type and Indentation Errors

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. YAML changelogs are a popular way to describe those changes. YAML is easy to read, but **indentation, hyphens, and value representations are all semantically significant**: a single line placed at the wrong nesting level can prevent Liquibase from reading the file, cause it to misinterpret changeset contents, or generate unexpected SQL.

This lesson covers valid YAML structure, how Liquibase interprets data types, common indentation errors, and the verification workflow before applying migrations. The illustrative examples primarily use PostgreSQL; for other DBMSs, check data type support and the generated SQL.

## 1. Distinguishing Three Verification Layers

A changelog can be valid at one layer yet invalid at another:

| Layer | Question to Answer | Error Examples |
|---|---|---|
| **YAML syntax** | Can the file be parsed into valid mappings, sequences, and scalars? | Missing indentation, using tabs for indentation, misplaced `:` |
| **Liquibase structure** | Do the YAML keys match `databaseChangeLog`, `changeSet`, `changes`, `columns`, and change type attributes? | Using `changeSets` instead of `changeSet`, placing `tableName` at the wrong level |
| **Database semantics** | Does the generated SQL match the target DBMS, schema, and actual data? | Unsupported data type, creating an already-existing table, foreign key violation |

A standard YAML parser can confirm syntax without knowing Liquibase rules. Conversely, `liquibase validate` helps catch many structural and changeset history errors, but it does not replace reviewing generated SQL and testing on a database equivalent to the target.

## 2. Understanding the Basic Structure of a YAML Changelog

In YAML:

- A **Mapping** is a set of `key: value` pairs, such as `tableName: customer`.
- A **Sequence** is a list where each item typically begins with `-`, such as a list of changesets or a list of columns.
- A **Scalar** is a single value, such as a string, number, boolean, or `null`.
- **Indentation** indicates which elements belong to a parent element. YAML uses spaces; do not use tab characters for indentation.

Typical Liquibase structural tree:

```text
databaseChangeLog                     (root mapping)
└── - changeSet                        (an element in the list)
    ├── id                             (changeset identifier)
    ├── author                         (creator/team)
    ├── preConditions                  (conditions before execution, if any)
    ├── changes                        (list of changes)
    │   └── - createTable              (a change type)
    │       ├── tableName
    │       └── columns                (list of columns)
    │           └── - column
    │               ├── name
    │               ├── type
    │               └── constraints
    └── rollback                       (reversal steps, if any)
```

Not every change needs `columns`; the structure inside `changes` depends on the change type. Liquibase key names must follow exact casing per the documentation, such as `databaseChangeLog`, `changeSet`, `createTable`, `tableName`, `autoIncrement`, and `defaultValueBoolean`.

## 3. Complete Sample Changelog: Creating a Table and Initial Setup

Suppose we need an `app_customer` table with an auto-incrementing ID, email, active status, and creation timestamp. Save the following content to `db/changelog/001-create-customer.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer"
      author: "database-team"
      comment: "Create customer table for Liquibase example"
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: app_customer
      changes:
        - createTable:
            tableName: app_customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
                    unique: true
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: true
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: app_customer
```

Key points to notice in this example:

1. `databaseChangeLog:` is the root key whose value is a **list**. The `-` before `changeSet` begins an item in that list.
2. `id` and `author` sit **inside** `changeSet`. Together with the changelog path, they help identify the changeset in `DATABASECHANGELOG`.
3. `preConditions` is a list of conditions. `not` negates the result of `tableExists`; `onFail: HALT` instructs Liquibase to stop if the condition fails.
4. `changes` is a list of change types. Here there is only one `createTable`, though there can be multiple changes and Liquibase will process them in the declared order.
5. `columns` is a list of `column` items. `constraints` is a mapping belonging to **each individual column**, not to `createTable` as a whole.
6. `autoIncrement`, `primaryKey`, `nullable`, `unique`, and `defaultValueBoolean` are typed attributes; they require appropriate boolean values.
7. The `rollback` in this example drops the entire table. Only practice this rollback on a test database because all data in the table will be lost.

Although the example uses generic change types, the exact SQL for `autoIncrement`, `BOOLEAN`, `TIMESTAMP`, and `CURRENT_TIMESTAMP` still depends on the DBMS. Review `update-sql` and test on the exact DBMS, server version, and Liquibase version in use.

## 4. Indentation Rules and the `-` Marker

For readability, standardize on **two spaces per nesting level** throughout the changelog. YAML allows various valid indentation widths, but using one consistent convention prevents mistakes. Tabs are not valid indentation characters in standard YAML usage.

### 4.1. Which Parent Level Does a Mapping Belong To?

**Wrong:** `columns` is placed at the same level as `createTable` instead of as an attribute of `createTable`:

```yaml
changes:
  - createTable:
      tableName: app_customer
    columns:
      - column:
          name: id
          type: BIGINT
```

**Correct:** `columns` and `tableName` are both attributes of `createTable`:

```yaml
changes:
  - createTable:
      tableName: app_customer
      columns:
        - column:
            name: id
            type: BIGINT
```

In the wrong example, a YAML parser can still produce a valid mapping, but Liquibase sees `columns` in an unexpected location. Therefore, distinguish between **YAML syntax** errors and **Liquibase structural** errors.

### 4.2. Lists Always Require Hyphens

**Wrong:** Two `column` entries are not declared as a list:

```yaml
columns:
  column:
    name: id
    type: BIGINT
  column:
    name: email
    type: VARCHAR(255)
```

This is also an example of **duplicate keys** within a mapping. Depending on the YAML parser, the file may be rejected or one key may silently overwrite the other. Do not rely on duplicate-key override behavior.

**Correct:**

```yaml
columns:
  - column:
      name: id
      type: BIGINT
  - column:
      name: email
      type: VARCHAR(255)
```

Similarly, a changelog containing multiple changesets needs multiple `- changeSet:` entries, and a changeset with multiple changes needs multiple `-` entries under `changes:`.

### 4.3. A `-` Starts a New List Item, Not Decoration

**Wrong:** Putting `author` as a separate list item instead of an attribute of the same changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer"
  - author: "database-team"
```

**Correct:**

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer"
      author: "database-team"
```

If you are unsure which level you are on, visualize whether the value after a key is a mapping or a sequence. For instance, `changes` holds a list, so a `-` is required before each `createTable`, `addColumn`, `insert`, or other change type.

## 5. YAML Scalars: Strings, Numbers, Booleans, Null, and Dates

YAML does not treat everything after a `:` as a string. Unquoted values may be inferred by the parser as numbers, booleans, null, or timestamps. Inference rules also vary by YAML version and the parser library used by Liquibase. Therefore, **be explicit about value types**.

| Data to Represent | Recommended Example | Why |
|---|---|---|
| Changeset ID | `id: "001-create-customer"` | Keeps `id` as a string, preserving leading zeros and intended formatting |
| Author | `author: "database-team"` | Explicit string type |
| Text containing `:` | `comment: "Reason: create table"` | Prevents `:` followed by whitespace from being parsed as a key/value delimiter |
| Boolean-like string | `value: "false"` | When the column is actually a string, preserves the literal text `false` |
| Boolean attribute | `autoIncrement: true`, `nullable: false` | Passes an actual boolean value to the Liquibase attribute |
| Integer | `valueNumeric: 42` | Uses the Liquibase attribute intended for numeric values |
| Decimal preserving format | `valueNumeric: "19.90"` | Preserves decimal representation at the YAML layer and lets Liquibase handle the numeric type |
| Date/time | `valueDate: "2026-11-19T09:30:00"` | Prevents YAML from auto-inferring a timestamp when the goal is passing a value to Liquibase |
| String starting with `#` | `value: "#pending"` | Prevents `#` from being interpreted as a comment |
| String with leading zeros | `value: "000123"` | Avoids stripping leading zeros in business identifiers |

YAML 1.1 and 1.2 differ on special unquoted strings such as `yes`, `no`, `on`, and `off`. Never leave these words as bare scalars when you intend them as strings. Quote them to reduce parser dependency. Use `true`/`false` as explicit booleans for boolean attributes, as shown in the examples above.

Another case: `null`, `~`, and empty values can mean null at the YAML layer. They are not necessarily equivalent to the literal string `"null"` or SQL `NULL`. When updating data to SQL `NULL`, check which change type and Liquibase attribute support it instead of guessing with `value: null`.

### 5.1. `id` Is an Identifier, Not an Expression

Write it like this:

```yaml
id: "2026-11-19-add-email"
author: "db-team"
```

Do not use unquoted values that resemble dates (`2026-11-19`), leading-zero numbers (`001`), or scientific notation (`1e3`) and expect YAML to keep the exact original text. Making a habit of quoting `id`, `author`, labels, or business codes reduces differences across parsers.

### 5.2. Do Not Confuse Column `type` with YAML Scalar Types

```yaml
- column:
    name: amount
    type: DECIMAL(19, 4)
```

Here, `type` is a Liquibase attribute describing the database column type. The value `DECIMAL(19, 4)` is passed to Liquibase to process and map to the DBMS; it does not mean YAML is storing a decimal number. You can write `type: "DECIMAL(19,4)"` to express the string type explicitly. Whether the DBMS supports this type is a separate verification step.

A `VARCHAR(12)` column can hold the string `"000123"`, but if you pass that value through a numeric attribute or let YAML convert it into a number, the data can lose its leading zeros before reaching the database.

## 6. Distinguishing Data Input Attributes from Default Value Attributes

Liquibase provides attributes to represent different kinds of values inside `column`. Attribute semantics also depend on the change type such as `createTable`, `addColumn`, `insert`, or `update`:

| Attribute | Common Meaning | Notes |
|---|---|---|
| `value` | String value written to the column | Use quotes when the string looks like a number, boolean, or special character |
| `valueNumeric` | Numeric value to write | Do not use for codes with leading zeros; must match column precision/scale |
| `valueBoolean` | Boolean value to write | Use `true` or `false`; verify boolean support on the DBMS |
| `valueDate` | Date or timestamp value | Use a clear string format; verify timezone and target column type |
| `valueComputed` | Database-computed expression | A SQL expression; must be DBMS-compatible |
| `defaultValue` | String default value when creating/altering a column | Applies to new rows according to DBMS behavior |
| `defaultValueNumeric` | Numeric default value | Specify in the desired numeric format |
| `defaultValueBoolean` | Boolean default value | Write `true`/`false`; do not confuse with the string `"true"` |
| `defaultValueDate` | Date/time default value | Verify change type and DBMS capabilities |
| `defaultValueComputed` | Default expression computed by the database | E.g., `CURRENT_TIMESTAMP`; not equivalent to that literal string |

Example creating a table with a boolean default:

```yaml
- createTable:
    tableName: feature_flag
    columns:
      - column:
          name: flag_key
          type: VARCHAR(80)
          constraints:
            primaryKey: true
            nullable: false
      - column:
          name: enabled
          type: BOOLEAN
          defaultValueBoolean: false
          constraints:
            nullable: false
```

Example inserting a record in a subsequent changeset:

```yaml
- changeSet:
    id: "002-add-flag"
    author: "database-team"
    changes:
      - insert:
          tableName: feature_flag
          columns:
            - column:
                name: flag_key
                value: "NEW_CHECKOUT"
            - column:
                name: enabled
                valueBoolean: true
    rollback:
      - delete:
          tableName: feature_flag
          where: "flag_key = 'NEW_CHECKOUT'"
```

The second snippet is a `changeSet` entry that must be placed **under the `databaseChangeLog` list**. Do not place `- changeSet` directly at the file root without `databaseChangeLog:`. `defaultValueBoolean: false` defines the column's default; `valueBoolean: true` specifies the concrete value written during `insert` — two distinct purposes.

`rollback` uses `delete` with a specific condition to remove only the seeded row. On shared databases, consider whether the row may have been used or modified by the application after deployment before designing data rollbacks; a technically reversible operation does not guarantee business safety.

## 7. Special Characters That Can Alter YAML Meaning

When a value contains `:`, `#`, `{}`, `[]`, quotes, newlines, or characters with special meaning in YAML, wrap it in quotes or use a block scalar. For example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-seed-status"
      author: "db-team"
      comment: "Status: seed data, code #003"
      changes:
        - insert:
            tableName: feature_flag
            columns:
              - column:
                  name: flag_key
                  value: "#beta:2026"
              - column:
                  name: enabled
                  valueBoolean: false
      rollback:
        - delete:
            tableName: feature_flag
            where: "flag_key = '#beta:2026'"
```

The `#` character starts a comment when placed in a YAML-valid comment position. A string like `"Code: 007"` must stay intact rather than letting `: ` be interpreted as part of a mapping. There is no reason to omit quotes on business strings just to save a few characters.

### 7.1. Multi-Line SQL: Prefer `|` or `|-`

When PostgreSQL-specific SQL is needed, you can write:

```yaml
databaseChangeLog:
  - changeSet:
      id: "004-normalize-email"
      author: "database-team"
      dbms: postgresql
      changes:
        - sql:
            sql: |-
              UPDATE app_customer
              SET email = LOWER(email)
              WHERE email IS NOT NULL;
```

`|-` preserves internal newlines and strips the trailing newline at the end of the block. `|` keeps the trailing newline; `>` folds newlines into spaces, so avoid `>` if the SQL depends on line breaks, `--` comments, or multi-statement syntax. Check how Liquibase splits statements (`splitStatements`) and handles delimiters per DBMS when SQL is complex.

The example above intentionally omits `rollback`: lowercasing emails has no general reversal because original casing cannot be inferred. Run this only on recoverable test databases. In real systems, you need backups or compensating migrations, and you must assess the risk that two previously distinct email addresses collide after normalization.

### 7.2. Quotes Inside Strings

YAML has two common ways to represent quoted strings:

```yaml
comment: "String containing single quotes: 'ready'"
comment: 'String containing double quotes: "ready"'
```

These are **two separate examples**, not two `comment` keys placed side by side inside the same mapping. If using outer single quotes and you need a literal single quote inside, write two consecutive single quotes to escape it. With outer double quotes, `\` acts as an escape character and must be handled properly. Be especially careful with Windows paths containing `\`; in resource changelogs, prefer `/`.

## 8. `include`, Parameters, and Cross-File Type Errors

A large changelog is usually split into multiple files for easier review and history tracking:

```yaml
databaseChangeLog:
  - include:
      file: "changes/001-create-customer.yaml"
      relativeToChangelogFile: true
  - include:
      file: "changes/002-add-feature-flag.yaml"
      relativeToChangelogFile: true
```

The `relativeToChangelogFile: true` attribute resolves the paths in the example relative to the parent changelog directory, reducing reliance on the working directory when running the CLI or packaging Spring Boot. Each included file still needs a valid `databaseChangeLog:` structure; you cannot put bare `- changeSet` entries in a standalone changelog file.

For values that differ across environments, use Liquibase parameters instead of maintaining separate copies of changelogs:

```yaml
databaseChangeLog:
  - changeSet:
      id: "005-create-audit-table"
      author: "database-team"
      changes:
        - createTable:
            schemaName: "${appSchema}"
            tableName: app_audit
            columns:
              - column:
                  name: audit_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            schemaName: "${appSchema}"
            tableName: app_audit
```

In this example, `${appSchema}` is a **Liquibase parameter supplied by the deployment configuration**, not a variable substitution performed by YAML itself. Include the parameter in both `changes` and `rollback` so both operations target the same schema. If the parameter value is missing or invalid, the migration may run in the wrong schema or fail; verify resolved values before deploying. Never inject untrusted values directly into dynamic SQL strings for schema names, table names, or SQL expressions.

`includeAll` is another option when you want Liquibase to automatically scan files in a directory. When using it, enforce naming conventions, verify load order, and ensure temporary files are not accidentally packaged into artifacts. Already-executed changesets must keep their `id`, `author`, and identifying path unchanged; moving files across directories can affect how Liquibase matches history. If you must change the layout, examine `logicalFilePath` and check the `FILENAME` column of `DATABASECHANGELOG` before moving files.

## 9. Errors That Only Surface When Running Against the Database

Syntactically valid YAML can still produce an incorrect migration. Typical cases include:

| Case | Consequence | Prevention |
|---|---|---|
| `type: VARCHAR(10)` but data is longer | Column limit violation or silent truncation depending on DBMS | Verify real data lengths and generated SQL |
| `nullable: false` on a new column in a populated table | Migration may fail because existing rows have no value | Plan defaults/backfill before adding the `NOT NULL` constraint |
| `valueNumeric` for code `"000123"` | Loss of leading zeros or wrong business data type | Use `VARCHAR` and `value` for text-based identifiers |
| `defaultValueComputed: CURRENT_TIMESTAMP` | Expression interpretation may differ across DBMSs | Verify DBMS compatibility and `update-sql` |
| `autoIncrement: true` | Generated SQL and value generation mechanism differ by DBMS | Verify change type, column type, and driver support |
| Boolean column using `value: "false"` | May produce wrong type data/SQL depending on DBMS | Use `valueBoolean: false` when the change expects a boolean |
| Multi-statement `sql` with wrong delimiter | Liquibase may split statements incorrectly | Check `splitStatements`, `endDelimiter`, and DBMS specifics |
| `dropTable` in rollback | Deletes real data during rollback | Use only when data loss is acceptable or a recovery plan exists |

For large data changes, avoid bundling table creation, full-table backfill, and strict constraints into a single hard-to-rollback changeset. Separate the phases, account for table locks, log volume, and DBMS transactional capabilities; test against production-like data volumes.

## 10. Pre-`update` Error Detection Workflow

Run checks in order from cheapest to most expensive:

1. **Review YAML structure:** verify there are no tabs, duplicate keys, missing `-` markers, or wrong mapping levels. Enable YAML linting in your IDE if available.
2. **Verify changelog paths:** check the root file, `include`, `sqlFile`, and files packaged inside the artifact.
3. **Run Liquibase `validate`** with the actual runtime version to catch structural errors, checksum changes, and issues Liquibase can detect upfront.
4. **Run `status`** to view the list of pending changesets, especially when the database already has history.
5. **Run `update-sql`** and review the DDL/DML statements, schema names, constraints, data types, and change order.
6. **Run `update` on a test database** matching the target DBMS type and version; verify schema and data with queries.
7. **Test re-running and rollback** on a reproducible environment, then compare `DATABASECHANGELOG` against the database state.

Example when connection details and JDBC driver are declared in `liquibase.properties`:

```bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status
liquibase --defaults-file=liquibase.properties update-sql
liquibase --defaults-file=liquibase.properties update
```

Option ordering and syntax vary by CLI version; pin a consistent Liquibase version in the project. **Only run `update` after both validation and SQL review pass**, and on the intended target database. Never store database passwords or license keys in changelogs, commits, or publicly logged commands; supply them via a secret manager or secure configuration mechanism.

After running, inspect the history:

```sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

In PostgreSQL, unquoted identifiers are folded to lowercase; on other DBMSs, metadata table names and schemas may follow different rules. Seeing a changeset recorded in history does not replace business verification: query the actual tables, columns, and expected data.

### 10.1. Do Not Edit Executed Changesets to Fix Formatting

Once a changeset is deployed, Liquibase uses its identifier (`id`, `author`, and file path) along with its checksum to verify history. A pure indentation tweak does not necessarily alter the checksum, but misplacing a nesting level changes **the content Liquibase parses**, which can trigger validation errors or different behavior. Do not assume all whitespace changes are harmless.

If you discover incorrect data or structure after deployment, create a **new changeset** to fix it. If changing paths or `logicalFilePath` alters the identifier, check `FILENAME` in `DATABASECHANGELOG` before taking corrective action. Never arbitrarily clear checksums, delete the history table, or mark a change as ran to bypass the root cause.

## 11. Common YAML/Liquibase Troubleshooting Table

| Message or Symptom | First Thing to Check | Resolution |
|---|---|---|
| YAML parser reports missing `:` or invalid mapping | Lines before/after error, quotes, tabs, `: ` inside strings | Fix syntax, use spaces, and quote strings containing special characters |
| `Unexpected node`, unrecognized attribute | Key names and indentation levels of `changeSet`, `changes`, `columns`, `constraints` | Check the reference for the exact change type and Liquibase version |
| Only one column created despite multiple declared | Missing `- column:` in `columns` list or duplicate keys | Rewrite as an explicit sequence and verify with `update-sql` |
| Boolean/string unexpectedly coerced | Unquoted `true`, `false`, `yes`, `on`, `000123`, `null` | Distinguish YAML scalars from Liquibase `value*`/`defaultValue*` attributes |
| `Changelog file not found` | Root path, include paths, `relativeToChangelogFile`, classpath | Verify the file and path inside the actual artifact |
| Migration fails when creating table/column | Schema, privileges, data types, existing data, generated SQL | Test against target DBMS, preconditions, and migration order |
| Checksum changed | Executed changeset content was edited or loaded differently | Compare changelog with history; create a new changeset when fixes are needed |
| Migration only fails when packaged as JAR | Missing YAML/SQL resource or path tied to source directory | Place resources on the classpath and inspect package contents |

## 12. Self-Check Lab Exercise

Create a dedicated database for practice, then perform the following steps:

1. Save the complete changelog from section 3 with a stable `id` and `author`. Run `validate` and inspect `update-sql`.
2. Intentionally create a broken copy by shifting `columns:` to the same level as `createTable:`. Inspect the validator message, then restore the correct structure **before executing**.
3. Add an `insert` changeset with a string column holding `"000123"` and a boolean column with `valueBoolean: false`. Use a `SELECT` query to confirm the data is stored with the right types.
4. Try using a string containing `:` and `#` inside `comment` or `value`; apply quotes to preserve the intended content.
5. Confirm `DATABASECHANGELOG` records the changeset accurately and that re-running `update` does not re-execute completed changesets.
6. On a disposable test database, inspect the rollback SQL and run a rollback once you understand its impact; verify both the database state and history afterward.

### Pre-Merge Checklist for YAML Changelogs

- [ ] File has a single `databaseChangeLog:` root and valid list structure.
- [ ] Only spaces are used for indentation; mappings and sequences are at the right level.
- [ ] No duplicate keys or missing/extra `-` markers.
- [ ] Liquibase attribute names are spelled accurately and supported by the running version.
- [ ] `id`, `author`, leading-zero codes, timestamps, and special strings have explicit types.
- [ ] `value*`, `defaultValue*`, `type`, and `constraints` attributes match the intended semantics.
- [ ] Multi-line SQL uses an appropriate block scalar and has reviewed delimiters.
- [ ] All `include`/`sqlFile` files exist in the artifact and are referenced with valid paths.
- [ ] `validate` passed, `update-sql` was reviewed, and migration was tested on an equivalent DBMS.
- [ ] Executed changesets remain immutable in identifier, content, and history.
- [ ] Rollback has a clear plan and has been tested on a recoverable database.

A reliable YAML changelog must be correct in YAML syntax, Liquibase structure, and database behavior. Explicit value typing, consistent indentation, SQL inspection before execution, and preserving changeset history form the foundation for using Liquibase safely across development, testing, Spring Boot, and CI/CD environments.
