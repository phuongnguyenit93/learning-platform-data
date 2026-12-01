# Writing JSON Changelogs and Verifying Structure

A **JSON changelog** is a way to declare Liquibase migrations using JSON syntax instead of XML, YAML, or formatted SQL. Liquibase reads the JSON document, parses the objects into changesets and changes, compares them against deployment history in `DATABASECHANGELOG`, and applies eligible changesets. Therefore, writing syntactically valid JSON is only the first step: the changelog must also conform to **the structure Liquibase expects** and **the intended semantics on the target database**.

This lesson belongs to the **Formats** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The goal of the module is to master managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. Within that scope, this lesson focuses on creating readable, verifiable, and maintainable JSON changelogs, along with a workflow for catching errors before executing migrations.

## 1. Anatomy of a JSON Changelog

At the top level, a typical JSON changelog contains the `databaseChangeLog` property, whose value is **an array of elements**. Elements in this array can be `changeSet`, `include`, `includeAll`, `property` declarations, or other configurations supported by the Liquibase version in use.

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "001-create-customer",
        "author": "db-team",
        "changes": []
      }
    }
  ]
}
```

This is a **structural skeleton**, not a useful migration yet because `changes` is empty. It illustrates three layers:

```text
JSON document
└── databaseChangeLog                        (array)
    ├── changeSet                           (object)
    │   ├── id                              (string)
    │   ├── author                          (string)
    │   ├── preConditions (if present)      (array)
    │   ├── changes                         (array)
    │   │   ├── createTable                 (object)
    │   │   └── addColumn / insert / sql... (object)
    │   └── rollback (if present)           (array)
    ├── include (if present)                (object)
    └── next changeSet...
```

| Component | Common JSON Data Type | Meaning |
|---|---|---|
| `databaseChangeLog` | Array | Ordered list of entries in the changelog as declared. |
| `changeSet` | Object | The migration unit Liquibase identifies and records in history. |
| `id` | String or value readable as an identifier by the parser | Identifier; write as a string for clarity and stability. |
| `author` | String | Author or team owning the changeset. |
| `changes` | Array | Operations Liquibase executes in order. |
| `createTable`, `addColumn`, `insert`… | Object | A specific change type with its own parameters. |
| `columns` | Array | List of columns for changes supporting column structures. |
| `column` | Object | Definition of a column or a column value. |
| `constraints` | Object | Constraints such as `nullable`, `primaryKey`, `unique`. |
| `preConditions` | Array | Conditions evaluated before running the changeset. |
| `rollback` | Array | Changes to revert the operation, when supported. |

JSON is the data serialization syntax; field names like `databaseChangeLog` or `createTable` are Liquibase conventions. A JSON document can parse cleanly yet still be an invalid changelog due to misspelled field names or missing structures required by Liquibase.

## 2. JSON Rules to Know Before Writing Migrations

In standard JSON:

- Object keys and strings must be wrapped in **double quotes** (`"`), never single quotes.
- Objects use `{ }`, with properties separated by commas.
- Arrays use `[ ]`, containing ordered elements.
- Boolean values are written `true` or `false`, without double quotes when a boolean type is needed.
- `null` is the null value; an omitted field and a field set to `null` are not always equivalent to the parser.
- Do **not** place a trailing comma after the last item of an object or array.
- Do **not** use `//` or `/* ... */` comments in standard JSON.
- Backslashes inside strings must be properly escaped, e.g., `\\` to represent a single `\` character.
- Multi-line content inside a string must be encoded as `\n`, not raw line breaks between double quotes.

Example of a valid JSON snippet:

```json
{
  "id": "002-add-status",
  "author": "db-team",
  "runInTransaction": true,
  "labels": "release-1",
  "changes": [
    {
      "sql": {
        "sql": "UPDATE customer_record SET status = 'ACTIVE' WHERE status IS NULL"
      }
    }
  ]
}
```

This is only an **illustrative changeset object**; it must be placed inside `databaseChangeLog` and the table/column must already exist before execution. The SQL string may contain single quotes inside a double-quoted JSON string.

Some common mistakes:

```text
Wrong: { 'databaseChangeLog': [] }             # Single quotes used
Wrong: { "databaseChangeLog": [], }            # Trailing comma
Wrong: { "runInTransaction": True }            # Non-standard JSON boolean
Wrong: { "databaseChangeLog": [ // comment ] } # Invalid comment
Correct: { "databaseChangeLog": [] }
```

The lines with `#` above are only **error illustrations**, not executable JSON files.

## 3. Complete Example: Creating a Table and Declaring Rollback

Suppose we need to create a `customer_record` table with primary key `id` and a required email. A minimal JSON changelog with a real change and an explicit rollback can be written as follows:

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "001-create-customer-record",
        "author": "db-team",
        "changes": [
          {
            "createTable": {
              "tableName": "customer_record",
              "columns": [
                {
                  "column": {
                    "name": "id",
                    "type": "BIGINT",
                    "constraints": {
                      "primaryKey": true,
                      "nullable": false
                    }
                  }
                },
                {
                  "column": {
                    "name": "email",
                    "type": "VARCHAR(255)",
                    "constraints": {
                      "nullable": false
                    }
                  }
                }
              ]
            }
          }
        ],
        "rollback": [
          {
            "dropTable": {
              "tableName": "customer_record"
            }
          }
        ]
      }
    }
  ]
}
```

Save the example as `db/changelog/001-create-customer.json` or a path following project conventions. Once referenced in the root changelog or run directly, Liquibase reads the `createTable` change, generates SQL suited to the target database, and records the changeset upon successful execution.

Explanation of key points:

1. `databaseChangeLog` is an array; each item holds a Liquibase-recognized structure.
2. `changeSet.id` and `changeSet.author` identify the migration together with the changelog path.
3. `changes` is an array because one changeset can contain one or more changes.
4. `createTable` takes `tableName` and a `columns` array.
5. Each element of `columns` is an object containing the `column` key, inside which `name`, `type`, and `constraints` are declared.
6. `primaryKey` and `nullable` are genuine JSON boolean values.
7. `rollback` specifies how to undo table creation when a corresponding rollback command is run.

**Data warning:** rolling back with `dropTable` deletes the table and all data inside it. On real systems, only use it after assessing consequences and ensuring backups and appropriate recovery procedures are in place. A syntactically valid rollback does not guarantee data recovery is safe.

## 4. Adding Changesets in Sequence

Once the table exists, the team wants to add a `status` column with a default value and a non-null constraint. Add **a new `changeSet` element** to the end of the `databaseChangeLog` array; do not modify the already-deployed `001` changeset.

Example of an entry that can be placed after the table-creation changeset:

```json
{
  "changeSet": {
    "id": "002-add-customer-status",
    "author": "db-team",
    "preConditions": [
      {
        "onFail": "HALT"
      },
      {
        "tableExists": {
          "tableName": "customer_record"
        }
      },
      {
        "not": {
          "columnExists": {
            "tableName": "customer_record",
            "columnName": "status"
          }
        }
      }
    ],
    "changes": [
      {
        "addColumn": {
          "tableName": "customer_record",
          "columns": [
            {
              "column": {
                "name": "status",
                "type": "VARCHAR(16)",
                "defaultValue": "ACTIVE",
                "constraints": {
                  "nullable": false
                }
              }
            }
          ]
        }
      }
    ],
    "rollback": [
      {
        "dropColumn": {
          "tableName": "customer_record",
          "columnName": "status"
        }
      }
    ]
  }
}
```

The snippet above is **a single array element**, not a standalone changelog. In an actual file, separate array elements with commas:

```json
{
  "databaseChangeLog": [
    { "changeSet": { "id": "001", "author": "db-team", "changes": [] } },
    { "changeSet": { "id": "002", "author": "db-team", "changes": [] } }
  ]
}
```

The second example only illustrates how elements are separated; the empty `changes` arrays are not usable as-is. In practice, replace them with full changes like the two preceding examples.

In changeset `002`:

- `tableExists` requires the table to exist; `not` + `columnExists` requires the column not to exist yet.
- `onFail: HALT` halts deployment if the check fails. This is a conservative choice so the changeset is not marked as executed when the schema differs from expectations.
- `defaultValue` combined with `constraints.nullable` specifies the value and requiredness of the column; behavior when adding a column to a populated table also depends on the database and data volume.
- `rollback` specifies dropping the column. If data already exists in the column, this rollback destroys that data.

Preconditions do not replace checking `DATABASECHANGELOG` history. Liquibase identifies previously executed changesets by identifier and verifies checksums; preconditions protect assumptions about database state prior to execution.

## 5. Organizing JSON Changelogs with `include`

As the number of changesets grows, avoid putting hundreds of changes in one monolithic file. A root changelog can declare child files in order:

```text
db/
└── changelog/
    ├── root.json
    └── changes/
        ├── 001-create-customer.json
        └── 002-add-customer-status.json
```

Contents of `root.json`:

```json
{
  "databaseChangeLog": [
    {
      "include": {
        "file": "changes/001-create-customer.json",
        "relativeToChangelogFile": true
      }
    },
    {
      "include": {
        "file": "changes/002-add-customer-status.json",
        "relativeToChangelogFile": true
      }
    }
  ]
}
```

Each child file contains its own `databaseChangeLog`, with one or more `changeSet` entries. `relativeToChangelogFile: true` resolves include paths relative to the parent file containing the declaration, reducing reliance on the terminal's current working directory.

`includeAll` can load multiple files from a directory, but you must understand the sorting rules of the Liquibase version in use. For interdependent migrations, explicit `include` entries are usually easier to review for ordering. Either way, **changeset load order is part of migration design**.

### 5.1. Do Not Change Identifiers When Renaming Executed Files

Liquibase identifies a changeset primarily via the triplet of `id`, `author`, and changelog identifying path. When moving `001-create-customer.json` to another directory, editing only `include.file` can change the identifying path. Inspect the `FILENAME` column in `DATABASECHANGELOG` before deciding to configure `logicalFilePath` to preserve the old identity.

`logicalFilePath` and `include.file` serve two different purposes: one preserves **historical identity**, while the other helps Liquibase **locate the physical file**. Any directory reorganization must be tested against an already-deployed database, not only a fresh database.

## 6. Three Verification Layers for JSON Changelogs

A file eligible for the pipeline should pass three independent layers:

```mermaid
flowchart TD
    A[JSON changelog written or edited] --> B{Layer 1: Valid JSON parse?}
    B -->|No| C[Fix brackets, commas, escaping, data types]
    B -->|Yes| D{Layer 2: Liquibase validate passes?}
    D -->|No| E[Fix changelog structure, field names, changeset, checksum]
    D -->|Yes| F{Layer 3: SQL and migration behavior correct?}
    F -->|No| G[Fix new change or migration design]
    F -->|Yes| H[Allow to proceed to review and deployment]
```

| Layer | How to Check | What It Can Catch | What It Does Not Guarantee |
|---|---|---|---|
| **1. JSON syntax** | JSON parser, `jq`, IDE | Mismatched brackets, quotes, commas, escaping, invalid JSON. | Correct Liquibase property names; executable SQL. |
| **2. Liquibase structure** | `liquibase validate` | Invalid changelog and changeset structure, duplicate IDs, or checksum issues per validation rules. | That all preconditions will pass; that all SQL is safe for real data. |
| **3. Database behavior** | `status`, SQL preview, test run on representative DB | Pending changesets, generated SQL statements, DB privileges and specifics, data impact. | That a production run is guaranteed free of locks, edge-case data, or environment differences. |

Because the three layers answer different questions, never stop at an editor's "Valid JSON" indicator and assume the migration is ready.

### 6.1. Layer 1: Checking with a JSON Parser

If `jq` is installed, you can run:

```bash
jq empty db/changelog/root.json
```

This command exits with an error if JSON syntax is invalid. Without `jq`, you can open the file in a JSON-aware IDE or use PowerShell:

```powershell
Get-Content -LiteralPath 'db/changelog/root.json' -Raw -Encoding UTF8 | ConvertFrom-Json | Out-Null
```

`ConvertFrom-Json` verifies whether the file parses as JSON; duplicate-key detection capabilities vary across parser versions. Automation should use a parser and duplicate-key policy appropriate for the target environment.

Common errors at this layer include:

- A missing `}` or `]`.
- A trailing comma after the last item of an array.
- Copying YAML syntax into JSON, such as `id: 001` without double quotes.
- Pasting multi-line SQL directly inside a JSON string.
- Windows file paths with unescaped `\` characters.
- Using `True`, `False`, or `None` instead of `true`, `false`, `null`.

### 6.2. Layer 2: Checking Liquibase Structure

Once JSON parses cleanly, run `validate` using **the exact Liquibase version** used for deployment:

```bash
liquibase --changelog-file=db/changelog/root.json validate
```

The CLI may require connection configuration or additional parameters to compare against database state. Details such as JDBC URL, user, secret, default schema, and context/label will depend on the environment. Never put real credentials into changelog files or pipeline logs.

`validate` catches many changelog errors such as invalid attribute structures, inconsistent change metadata, duplicate identifiers, or mismatched checksums on deployed changesets. The exact scope of checks depends on the Liquibase version, loaded plugins/extensions, and change types. It **does not prove** that all SQL will succeed.

If validation fails:

1. Read the error message to locate the file name, changeset `id`, and `author` involved.
2. Verify field name casing and compatibility with the change type.
3. Verify object/array/boolean values match the Liquibase schema.
4. Check that `include` finds the child files and resolves the expected identifiers.
5. If `MD5SUM` is involved, compare the deployed changeset with history; do not rush to run `clearCheckSums`.

### 6.3. Layer 3: Reviewing Pending Changesets and Generated SQL

After validation, inspect the deployment plan Liquibase intends to execute:

```bash
liquibase --changelog-file=db/changelog/root.json status --verbose
liquibase --changelog-file=db/changelog/root.json update-sql
```

Command names and option placement may differ across CLI versions; some older versions/docs use names like `updateSQL`. Use the syntax matching the project's pinned version.

Inspect `status` to see which changesets are not yet recorded. Inspect the SQL preview to review table/column names, data types, constraints, indexes, operation order, and table locking risks. SQL preview is only a simulation based on current state and configuration at generation time; it does not replace testing on a representative database.

Finally, run the migration on a test database with schema and data similar to production. Afterward, inspect the actual structures and rows in `DATABASECHANGELOG`. If rollback is required, test the rollback scenario separately and inspect data impact.

## 7. Verifying Structure with a Checklist

Before review, the JSON changelog author can check each category:

**File Structure**

- Exactly one root JSON object.
- Contains the `databaseChangeLog` key with an array value.
- No comments, trailing commas, unescaped strings, or unquoted keys.
- File is saved as UTF-8 in the exact path expected by `include` or Liquibase configuration.

**Identity and History**

- Every changeset has a clear `id` and `author`, with no accidental identifier-triplet collisions with other changesets.
- Released changesets remain unmodified; create a new changeset when altering schema.
- If moving files, verify `logicalFilePath` and historical `FILENAME` values.
- Never alter `id`, `author`, or file path to force Liquibase to re-run a changeset.

**Migration Content**

- Each change uses the proper name, object structure, and attribute types for the Liquibase version.
- Changeset ordering satisfies dependencies: create tables before adding related columns/constraints/indexes.
- Preconditions reflect assumptions to guard; `onFail`/`onError` are deliberately chosen.
- Appropriate rollback is present if required by business rules; data loss risks are understood.
- Changesets target the expected database type, schema, contexts, and labels.

**Deployment Verification**

- JSON parser reads the file cleanly.
- Liquibase `validate` passes with the exact Core/driver/extension bundle.
- `status` and `update-sql` show no unexpected old migrations.
- Migration was tested on a representative database; post-run history and schema are verified.
- CI and the Spring Boot application use the exact same changelog and verified dependency versions.

## 8. Common Errors and How to Fix Them

| Symptom | Typical Cause | How to Check and Fix |
|---|---|---|
| JSON parser reports `Unexpected token` or `Expected ','` | Mismatched braces, commas, or unclosed strings. | Format JSON and inspect the error location; run `jq empty` or an equivalent parser. |
| Liquibase reports changelog unreadable | File missing from classpath, wrong include path, or missing dependency. | Check file location, `relativeToChangelogFile`, and runtime configuration. |
| Valid JSON but Liquibase ignores or rejects the change | Wrong field name, wrong object/array nesting, unsupported change type. | Compare change syntax against the current Liquibase version reference. |
| Duplicate changeset reported | Colliding `id`, `author`, and logical file path in the changelog set. | Change the identifier of the **new undeployed** changeset, or fix duplicate includes. |
| Old changeset appears unexecuted | Identifying path changed when moving/renaming a file. | Inspect `DATABASECHANGELOG.FILENAME` and configure `logicalFilePath`. |
| `validate` reports checksum mismatch | An executed changeset was edited or parsed differently and needs investigation. | Compare content and history; add a new changeset instead of modifying old migrations. |
| `update` reports table/column already exists | Changeset treated as new, missing precondition, or out-of-band DB modification. | Stop to compare history, schema, and SQL preview before making changes. |
| Valid SQL fails during execution | Missing privileges, data violating constraints, different DBMS, or locks. | Test on a representative database and read the specific SQL error. |
| Rollback deletes unintended data | Destructive rollback definition or wrong data assumptions. | Test rollback, verify backups, and review recovery strategy. |
| Works locally but fails in Spring Boot/CI | Different resource paths, driver, versions, credentials, or context configuration. | Compare packaged artifact, classpath, changelog path, DB target, and config. |

An often-overlooked case is **duplicate JSON keys**: an object with two keys sharing the same name may be accepted by some JSON parsers using last-write-wins behavior. For example, two `"changes"` fields inside a single `changeSet` could cause one group of changes to be silently lost during parsing. Use a linter with duplicate-key detection and enforce code review checks to avoid this.

## 9. Hands-on: Verifying a JSON Changelog End to End

**Scenario:** a team is building a customer management service on PostgreSQL. They need to create the `customer_record` table, add a `status` column, and ensure a second execution does not re-run completed migrations.

### Phase A: Authoring the Changelog

1. Write `001-create-customer.json` from the example in section 3.
2. Write `002-add-customer-status.json` with a `databaseChangeLog` containing the `changeSet` element from section 4.
3. Write `root.json` following the `include` example in section 5.
4. Review table/column names, data types, `constraints`, and include order.
5. Ensure `id` and `author` are stable and each child file has a valid JSON root.

### Phase B: Pre-Execution Checks

1. Use a JSON parser or `jq empty` to validate all three files.
2. Run `liquibase validate` against the test database connection configuration.
3. Run `status --verbose` to confirm two pending changesets.
4. Run `update-sql` to verify the table creation and column addition SQL in order.
5. Fix any reported errors and re-run the checks.

### Phase C: Verified Execution

1. Run `update` on the test database.
2. Verify that `customer_record` has columns `id`, `email`, and `status`, with appropriate default values.
3. Query the history:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

4. Re-run `status` or `update-sql`. The two normal executed changesets should no longer be queued to run again.
5. Test rollback in an isolated test environment and inspect the affected data.

**Success criteria:** JSON parses cleanly; Liquibase detects the two changesets in order; no duplicate migrations are triggered on re-run; `DATABASECHANGELOG` records identifiers and checksums; rollback behavior is evaluated against realistic data.

## 10. Integrating into Spring Boot or CI/CD

In Spring Boot, the JSON changelog can be placed on the classpath and referenced in configuration:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/root.json
```

The application needs the Liquibase Core dependency and the appropriate JDBC driver. If the changelog is not packaged into the artifact or the `change-log` path is wrong, having valid JSON on a developer's machine will not help the application start migrations successfully.

In CI/CD, organize verification gates in order: JSON syntax check, `validate`, `status`/SQL preview review, test migration on a representative database, peer review of changes, and then `update` following the release workflow. Use the same changelog commit and the exact Liquibase/driver/extension versions tested on staging when deploying to production.

Each environment maintains its own database and `DATABASECHANGELOG` history; JSON changelogs must be managed in version control. Never directly edit an already-deployed file just to patch a production incident. When schema or data adjustments are needed, create a new changeset and test it against representative data. If a deployment fails partway through, inspect database transactions, schema state, and history records before re-running.

## 11. Self-Check Questions

1. Why can a file that parses cleanly as JSON still be an invalid Liquibase changelog?
2. How do the roles of `databaseChangeLog`, `changeSet`, `changes`, and `column` differ?
3. Why does `"nullable": false` differ from `"nullable": "false"` in terms of JSON data types?
4. Does standard JSON allow comments or trailing commas in arrays?
5. When adding a column to a table created by an older changeset, should you edit the old changeset or create a new one? Why?
6. What does `preConditions` with `onFail: HALT` protect against during migration execution?
7. How does `include.file` differ from `logicalFilePath` in responsibility?
8. How does `validate` differ from `status` and `update-sql` in verification scope?
9. Why should a changelog be tested on both an empty database and a database with existing history?
10. What must be verified before using rollbacks like `dropTable` or `dropColumn`?

Writing a good JSON changelog combines **accurate JSON syntax**, **supported Liquibase structure**, and **verified migration behavior**. When these three layers are checked before deployment, teams can track changesets clearly, keep history consistent, and promote migrations across environments with lower risk.
