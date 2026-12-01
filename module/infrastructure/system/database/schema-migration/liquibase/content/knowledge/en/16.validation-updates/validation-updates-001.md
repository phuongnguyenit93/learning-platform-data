# Checking Changelog Structure with `validate` in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to master how to manage schema and data changes using Liquibase with **changelogs, changesets, preconditions, checksums, and deployment history**; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A migration is only reliable when the team can confirm that the changelog is properly structured, resources are found, changesets have valid identifiers, and deployed history has not been unintentionally modified.

The **`liquibase validate`** command is an early verification step serving that goal. It parses the changelog and executes the validation rules supported by Liquibase, **without applying the schema/data changes described in the changesets**. However, a "validation successful" message **does not mean** the migration is guaranteed to run, that existing data satisfies every constraint, or that rollback is safe. This lesson belongs to the **Validation and Updates** section, explaining how to use `validate` within its proper scope, read errors, and combine it with a real migration testing workflow.

## 1. What does `validate` do, and how does it differ from `update`?

Liquibase takes a root changelog, reads the referenced files, and builds the changeset model. When running `validate`, the tool performs the checks supported by the Liquibase version and change types in order to detect errors **before executing the migration**.

| Command | Purpose | Does it apply changes in the changelog? |
|---|---|---|
| `validate` | Checks the changelog, verifiable structures/attributes, and history consistency | **Does not** run changeset DDL/DML |
| `status` | Shows changesets not yet recorded as completed, according to configured filters | Does not execute migrations |
| `update-sql` | Generates the expected SQL for eligible changesets | Does not execute the previewed migration SQL itself |
| `update` | Applies unexecuted changesets, according to contexts/labels/DBMS/preconditions and history | **Yes**, modifies the actual database |
| Corresponding rollback command | Reverts certain changesets according to the chosen strategy | **May modify or delete data/schema** |

`validate` is useful when an author has just edited a YAML, XML, JSON, or formatted SQL changelog; when a pull request changes the directory structure; or when CI/CD needs to block a release whose changelog cannot be parsed. This command can be used early, but its results must be supplemented by `update-sql` and testing `update` on a dedicated database.

**Impact limitation:** `validate` does not run the changesets' data-modifying SQL statements. However, depending on the version, configuration, and connection method, using Liquibase may still access metadata or initialize components used for history management. Do not claim unconditionally that every `validate` run has "zero interaction with the database"; always test using appropriate permissions and environments.

## 2. Three verification layers to distinguish

A changelog may be valid YAML yet invalid in Liquibase structure; it may also be valid to Liquibase yet fail SQL execution on a real database.

| Layer | Question | Example |
|---|---|---|
| **Format syntax** | Can the YAML/XML/JSON/formatted SQL changelog be read by the parser? | Incorrect YAML indentation, unquoted string containing `:` |
| **Liquibase structure and identifiers** | Are `databaseChangeLog`, `changeSet`, change types, attributes, and paths valid? | Missing `id`, duplicate identifier, `include` pointing to a non-existent file |
| **DBMS/data semantics** | Is the final SQL valid and executable against the target database state? | Table already exists, duplicate data when adding `UNIQUE`, missing `ALTER` privilege |

The `validate` command focuses on checks **that Liquibase implements for layers 1–2** and a portion of checks related to history/DBMS. It does not replace an actual SQL execution test on a real database for layer 3. The depth of attribute and auxiliary file validation can vary by **Liquibase version, changelog format, and extensions**; do not assume `validate` catches every structural error.

For example, `validate` can read a valid `addUniqueConstraint` changeset, whereas a subsequent `update` fails because the table currently has two rows with the same email. The UNIQUE constraint is enforced by the database at execution time, not merely by parsing YAML.

## 3. A valid changelog structure for practice

Use a Java project with Liquibase resources:

```text
src/main/resources/
└── db/
    └── changelog/
        ├── master.yaml
        └── changes/
            ├── 001-create-category.yaml
            └── 002-add-category-code.yaml
```

The `master.yaml` file declares the two child files in order:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-category.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-category-code.yaml
      relativeToChangelogFile: true
```

File `changes/001-create-category.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-category"
      author: "db-team"
      changes:
        - createTable:
            tableName: demo_category
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: VARCHAR(120)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: demo_category
```

File `changes/002-add-category-code.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-category-code"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_category
            columns:
              - column:
                  name: code
                  type: VARCHAR(40)
      rollback:
        - dropColumn:
            tableName: demo_category
            columnName: code
```

Characteristics to recognize:

- `databaseChangeLog` is the root structure with a list of elements underneath it.
- `include` points to a child file; `relativeToChangelogFile: true` makes the path relative to the file containing the include.
- Each `changeSet` has an `id` and an `author`. The changelog path also contributes to the history identifier.
- `changes` is a list of change types, here `createTable` and `addColumn`.
- `columns` is a list of `column` items, each having a name and type.
- `rollback` is explicitly defined for illustration, but **the presence of rollback in YAML does not prove that rolling back is safe with real data**.

`validate` must be able to locate the master and included files. If you intentionally omit `002-add-category-code.yaml` from the artifact while keeping the reference, changelog parsing will hit a path error. On packaged builds, also verify that resources under `src/main/resources` are actually present in the JAR.

## 4. Preparing a CLI environment for running validate

To run `validate` in common scenarios, you need:

1. A **Liquibase CLI** version standardized across the project.
2. A valid **root changelog**, with included files discoverable by the ResourceAccessor.
3. Database configuration when required by the CLI/version/changesets: JDBC URL, an account with the necessary permissions, and the JDBC driver.
4. Consistent environment rules for search path, default schema, and changelog resource naming.

Suppose you are in the project root directory and have a `liquibase.properties` file with illustrative contents:

```properties
changeLogFile=src/main/resources/db/changelog/master.yaml
url=jdbc:postgresql://localhost:5432/liquibase_training
username=liquibase_runner
```

Here `liquibase_training` is a **test database** that the practitioner prepares independently. Passwords are not hardcoded in the example: provide them via a secret manager or environment variables suitable for the Liquibase/CI version in use. In real environments, also protect the URL if it contains sensitive details, restrict permissions, and avoid printing credentials in logs.

Basic command:

```bash
liquibase --defaults-file=liquibase.properties validate
```

If passing the changelog directly, an illustrative way is:

```bash
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml validate
```

These commands assume Liquibase can find the JDBC driver and any remaining connection details. Option syntax placement, parameter names, or connection requirements may vary across Liquibase versions; check `liquibase --help` for the version in use. If the CLI configures a search path treating `src/main/resources` as the root, you can use the resource path `db/changelog/master.yaml` instead of the source directory prefix; the key is to **keep path resolution consistent across runs**.

### 4.1. When running Spring Boot

In Spring Boot, a common root changelog configuration is:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

When Spring Boot starts, the Liquibase integration can execute the schema update flow according to application configuration. **That is not the same as running the standalone `validate` CLI command**. Although Liquibase performs checks during execution, a successful application startup should not be treated as a full replacement for a dedicated validation step in CI and independent migration testing.

To verify the deployed artifact, confirm that `master.yaml` and its child files exist in the classpath/JAR of that build. The `src/main/resources` path is only a source location and does not necessarily exist on the production runtime host.

## 5. What errors can `validate` detect?

Common error categories and how to interpret them:

| Error category | Scenario | Notes |
|---|---|---|
| Cannot parse changelog | Malformed YAML structure or invalid XML | Usually fails immediately when reading the file |
| Changelog file does not exist | `master.yaml` or an `include` file cannot be found | Check relative path, search path, classpath, and packaging |
| Invalid changeset structure | Missing required keys/attributes, wrong change type name | Detection capability depends on parser, change type, and version |
| Duplicate changeset identifier | Same `id`, `author`, and identifier path within the changelog set | May lead to duplicate changeset validation errors |
| Invalid reference or attribute | Some change types have missing or unsupported configuration | Not all SQL errors are detected |
| Checksum/history mismatch | An already-executed changeset had its content changed or its history identity altered | Must cross-check `DATABASECHANGELOG`, configuration, and the deployed changelog |
| Extension/schema validation | Specific formats or extensions have custom rules | Must inspect the actual error message of that exact version |

**Key point:** `validate` results depend on being able to read the changelog and the command context. If the database does not exist yet or the URL/JDBC driver is wrong, the command may fail **before even reaching structural parsing**. In that case, you cannot conclude whether the changelog is valid; you must classify the root cause properly.

## 6. Error examples to recognize when reading YAML

Each example in this section illustrates **an intentionally broken version**, not snippets to combine into a single valid changelog.

### 6.1. Incorrect indentation level

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-category"
      author: "db-team"
      changes:
        - createTable:
            tableName: demo_category
          columns:
            - column:
                name: id
                type: BIGINT
```

Here `columns` is at the same level as `createTable` inside the item, **not** nested inside `createTable`. The YAML parser may still produce a valid mapping structure, yet Liquibase does not receive `columns` at the expected location. Fix it by indenting `columns` to align with `tableName` under `createTable`. This is a classic example of the difference between **YAML syntactically valid** and **Liquibase structurally valid**.

### 6.2. Missing `-` in a list

```yaml
columns:
  column:
    name: id
    type: BIGINT
  column:
    name: name
    type: VARCHAR(120)
```

The snippet above places two duplicate `column` keys inside a single mapping. Some parsers reject it, while others may overwrite or ignore one; either way, it is not a valid column list structure. Write it as:

```yaml
columns:
  - column:
      name: id
      type: BIGINT
  - column:
      name: name
      type: VARCHAR(120)
```

### 6.3. Wrong Liquibase attribute

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-rename-category"
      author: "db-team"
      changes:
        - renameColumn:
            tableName: demo_category
            oldColumnName: name
            newColumn: display_name
```

`newColumn` in this example is an **incorrect attribute name for this purpose**: the `renameColumn` change type uses an attribute such as `newColumnName` to specify the new column name. Depending on the parser/schema validation mechanism, the tool may report an unrecognized attribute or a missing required attribute. Fix it to:

```yaml
        - renameColumn:
            tableName: demo_category
            oldColumnName: name
            newColumnName: display_name
            columnDataType: VARCHAR(120)
```

`columnDataType` may be required or recommended depending on the DBMS/change type; including it in the example does not guarantee that the rename SQL is portable across every database engine.

### 6.4. Duplicate changeset identifier

Two changesets sharing the same `id`, `author`, and **changelog identifier path** are considered duplicates in the standard model:

```yaml
databaseChangeLog:
  - changeSet:
      id: "004-fix-code"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_category
            columns:
              - column:
                  name: code
                  type: VARCHAR(40)
  - changeSet:
      id: "004-fix-code"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_category
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
```

Do not work around this by arbitrarily changing `author` or moving the file to mask the duplication. Assign a new identifier reflecting the actual change while keeping already-executed changesets intact. Some Liquibase versions/configurations have specific mechanisms regarding duplicate identifiers; the project policy should still require every changeset to have a stable, unambiguous identifier.

### 6.5. Include missing a resource

```yaml
databaseChangeLog:
  - include:
      file: changes/099-does-not-exist.yaml
      relativeToChangelogFile: true
```

If the file does not exist in source yet, or was created in source but not copied into the runtime artifact, Liquibase cannot build the complete changelog tree. Verify the path **relative to the parent file**, check forward slashes `/` and artifact contents, and do not assume the CI working directory matches your local machine.

### 6.6. Scalar type mismatches can cause subtle bugs

```yaml
databaseChangeLog:
  - changeSet:
      id: "001"
      author: "db-team"
      comment: "Code: 001, keep leading zeros"
      changes:
        - sql:
            sql: "SELECT 1"
```

For `id`, `author`, or data codes, proactively quote values if they look like numbers, dates, booleans, or contain special characters. Do not assume unquoted strings like `001`, `2026-11-19`, or `false` will retain their intended text meaning under the parser. `validate` is not a complete business-semantics validator for every scalar: a type-coerced value can still produce a parseable changelog.

## 7. Validation with checksums and `DATABASECHANGELOG` history

The standard identifier of a changeset consists of:

```text
id + author + changelog file path
```

The path can be overridden with `logicalFilePath` when configured. The `DATABASECHANGELOG` table stores the identifier, execution timestamp/result, checksum, and other metadata. Therefore, `validate` is not only about the current text: when a connection is available and history is accessed, it can also detect discrepancies between an already-deployed changeset and the version currently being supplied.

Suppose a changeset has already been executed:

```yaml
databaseChangeLog:
  - changeSet:
      id: "010-create-audit"
      author: "db-team"
      changes:
        - createTable:
            tableName: demo_audit
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
```

After deployment, someone edits `tableName: demo_audit` to `tableName: audit_event` **inside that same old changeset**. When comparing against history, Liquibase may report a checksum mismatch and block execution. Certain attributes like `runOnChange` or checksum acceptance settings have specific mechanics, but they do not turn arbitrary history edits into a safe workflow.

### 7.1. Rules for fixing errors after execution

If a changeset **has never been run in any environment**, you can edit it directly on the development branch and re-validate.

If a changeset **has already been run in at least one environment**, prefer:

1. Restoring the released changelog content for the old identifier.
2. Creating a **new changeset** to perform the desired schema/data modification.
3. Checking the migration order and impact on environments where it was already deployed.
4. Running `validate`, `status`, `update-sql`, and testing on a database copy with realistic history.

Do not delete the `DATABASECHANGELOG` table, manually edit `MD5SUM`, or run bulk checksum resets just to make `validate` report success. If an intentional exception must be handled, understand the reason, target the exact changeset, and preserve auditability.

### 7.2. Path changes also matter

For example, a changeset may have been executed from `src/main/resources/db/changelog/changes/010.yaml`, and later recognized as `db/changelog/changes/010.yaml` after switching to classpath/JAR execution. The content may be unchanged, yet the **identifier path** changed, causing Liquibase to treat it as a different changeset unless a consistent `logicalFilePath` rule is in place.

`validate` does not replace proactively verifying `FILENAME` in history. Before changing directory layouts or switching execution between CLI and Spring Boot, verify the existing identifiers in each environment's database rather than generating new records by running `update` to "see what happens."

Example query (PostgreSQL with unquoted metadata names):

```sql
SELECT id, author, filename, md5sum, exectype, dateexecuted
FROM databasechangelog
WHERE id = '010-create-audit';
```

## 8. Issues `validate` does not guarantee

This is the most critical boundary to understand in order to avoid a false sense of security:

| Issue | Why `validate` is not enough | What to add |
|---|---|---|
| SQL runs on the target DBMS | SQL or change types may fail only when executed by the engine | `update-sql` + run on a database of the same type/version |
| Existing data satisfies constraints | Duplicates, `NULL`s, or foreign key errors only surface during DDL/DML | Data-check queries + preconditions + migration tests |
| Sufficient DDL/DML privileges | An account may read metadata yet lack privileges to alter schema | Test with the exact migration role in staging |
| Lock/performance impact | Creating indexes or backfilling may lock tables or generate heavy logs | Measure on comparable data/volume |
| Rollback is actually safe | Rollback logic may delete data or fail to restore previous values | Preview and rehearse rollback on a recoverable database |
| Correct business order | A structurally valid changelog may still miss a backfill step | Design review, testing against real data states |
| Context/label matches environment | Filters depend on runtime config and changelog contents | `status`/`update-sql` with the **exact same filters** used for update |
| No race conditions | Check results can become stale when multiple apps write concurrently | Constraints, transactions, synchronized deployment plan |
| No secrets included | The parser does not evaluate sensitive data policies | Secret scanning and code review |
| Safe across artifact packaging | Resources in the IDE may differ from the JAR/container | Validate/test the final artifact |

For example, the following snippet may be structurally valid:

```yaml
databaseChangeLog:
  - changeSet:
      id: "020-make-email-unique"
      author: "db-team"
      changes:
        - addUniqueConstraint:
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
```

Yet if `customer` already contains two rows with the same email, the database will reject creating the constraint. Query for duplicate data and plan cleanup beforehand. Similarly, `validate` being able to read a `sql` changeset does not mean every DBMS-specific SQL statement inside it is syntactically valid at execution time.

## 9. Verification workflow from local to CI/CD

A reliable workflow orders checks by increasing impact:

```text
Edit changelog in Git
        |
        v
YAML/XML lint + verify included files
        |
        v
Liquibase validate (same release version)
        |
        v
status and update-sql with exact contexts/labels
        |
        v
update on a temporary database with realistic schema/history
        |
        v
Data verification + test rollback when possible
        |
        v
Review, approval, deploy using the verified artifact
```

### 9.1. On a developer machine

With `liquibase.properties` configured:

```bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status
liquibase --defaults-file=liquibase.properties update-sql
```

Only after reviewing the SQL and verifying on a dedicated database:

```bash
liquibase --defaults-file=liquibase.properties update
```

Do not run `update` against a production database using commands copied from a lesson. Ensure that the URL, schema, credentials, and privileges belong to an environment you are authorized to operate on.

### 9.2. In CI/CD

The pipeline should pin the Liquibase version, DBMS driver, and extensions; and build the exact changelog/artifact to be deployed rather than validating a different copy in the workspace. The `validate` step must **halt** the pipeline if it exits with an error code; do not proceed to `update` just because the log contains a few "OK" lines.

Example shell logic:

```bash
set -e
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status
liquibase --defaults-file=liquibase.properties update-sql
# Review or approve SQL before a separate deployment job
```

Note: `set -e` belongs to the shell in the example, not a Liquibase parameter. On Windows/PowerShell, process exit-code handling differs; the pipeline must handle exit codes appropriately for its runtime environment. Do not expose passwords in job output or stored artifacts.

### 9.3. Choosing verification databases

- A **brand-new** database catches errors when running from an empty state.
- A database **with `DATABASECHANGELOG` history from the previous release** catches checksum, identifier, upgrade-order, and existing-data issues.
- A database **with the same DBMS/version/configuration close to production** catches differences in SQL syntax, collation, permissions, and data types.

A thorough test suite covers both the fresh-install path and the upgrade path from an older version. Running `validate` only against a fresh database may miss checksum mismatches on a changeset already executed in production.

## 10. Reading validation errors and identifying root causes

Actual messages vary by version, but you can use the following diagnostic guide:

| Symptom | First causes to check | Resolution |
|---|---|---|
| Cannot read `master.yaml` | File name, CLI path, search path, or JAR missing resource | Fix root config, inspect artifact contents |
| Cannot find `include` file | `relativeToChangelogFile`, relative path, letter-case mismatch on Linux | Check path relative to parent changelog and case-sensitive filename |
| YAML parser reports mapping/sequence error | Indentation, `-`, `:`, tabs, or quoting issues | Fix syntax, run lint and re-validate |
| Invalid change type attribute | Misspelled key name, unsupported in current version | Cross-check change type reference for the exact Liquibase version |
| Duplicate changeset identifier | Two items sharing `id`/`author`/path | Assign a unique identifier; do not arbitrarily edit executed changesets |
| Checksum differs from history | Executed changeset was modified or resource content differs | Compare with released version and `DATABASECHANGELOG` |
| JDBC connection failed | URL, DNS, driver, credentials, TLS, or access permissions | Check connectivity in an authorized environment; do not judge changelog content yet |
| `validate` succeeds but `update` fails | Different DB state, missing privileges, incompatible SQL, data violations | Review `update-sql`, preconditions, and test on a real database |
| Works locally, fails in CI/JAR | Different classpath, unpackaged files, or different Liquibase/extension version | Pin versions, compare artifact and resource loader |
| Reports no pending changesets when some are expected | Context/label, `dbms`, history, or identifier mismatch | Run `status` with matching filters and inspect `DATABASECHANGELOG` |

**Investigation rule:** start from the first error and classify it as a file-read error, parse error, validation error, history error, or connection error. A single path error can trigger multiple downstream messages; fix the first error and re-run rather than changing unrelated parts at the same time.

Do not use dangerous "quick fixes" such as deleting history, changing deployed `id`/`author` values, marking unexecuted changesets as executed, or bulk-resetting checksums to mask an issue you do not understand.

## 11. Validation with contexts, labels, preconditions, and DBMS

A changelog may contain multiple changes organized by purpose or platform:

```yaml
databaseChangeLog:
  - changeSet:
      id: "030-create-core-table"
      author: "db-team"
      changes:
        - createTable:
            tableName: core_setting
            columns:
              - column:
                  name: setting_key
                  type: VARCHAR(80)
                  constraints:
                    primaryKey: true
                    nullable: false
  - changeSet:
      id: "031-insert-test-setting"
      author: "db-team"
      contextFilter: "@test-fixtures"
      changes:
        - insert:
            tableName: core_setting
            columns:
              - column:
                  name: setting_key
                  value: "TEST_MODE"
```

The first changeset is core schema, while the second loads fixtures only when the `test-fixtures` context is explicitly enabled. When running `validate`, Liquibase reads the changelog according to the command and version capabilities, but **`validate` does not report the exact set of changesets that will be selected to run under the contexts/labels of a future `update`**.

To determine actual execution, use `status` and `update-sql` **with the exact same contexts/labels/DBMS and connection details** that the deployment job will use. Preconditions must also be tested against an appropriate database state; do not assume `validate` evaluates all runtime conditions the way `update` does.

For instance, a changeset might declare the following `preConditions` block to require the target table to exist before inserting data:

```yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      tableName: core_setting
```

That block must reside **inside a `changeSet`**, not as a standalone changelog file. The YAML structure may parse cleanly during validation, yet the `tableExists` check result depends on the target database at execution time. If the database lacks the table, the `HALT` strategy stops the migration; that is behavior to rehearse during dry runs, not an automatic guarantee from `validate` returning success.

In any case, a context name like `prod` does not prove JDBC is pointing to production. Context is a filter chosen by the operator; the target database must be verified independently via URL/schema/account.

## 12. Deliberate practice: from a valid changelog to each error type

Perform this on a dedicated test database or a recreatable system. Do not modify already-deployed changelog files on a shared database just to induce errors.

1. **Create the valid changelog set** from section 3: master and two child files, adding appropriate CLI/JDBC configuration.
2. **Run `validate`**, record the output and process exit code; then run `status` and `update-sql` to confirm how each step differs.
3. **YAML error**: on a practice copy of the changelog, misindent `columns`. Run `validate`, note the message, and restore the valid content.
4. **Missing resource error**: in the practice copy, change the include path to `changes/099-does-not-exist.yaml`; confirm the error belongs to path/resource resolution rather than the database.
5. **Identifier error**: add a changeset with a duplicate `id`/`author`/path combination in a test file; observe what your Liquibase version reports.
6. **Attribute error**: replace `newColumnName` with `newColumn` in a sample `renameColumn`; check whether the validator catches it or whether reference review is also needed.
7. **Test real execution**: return to the valid changelog and run `update` on the test database; inspect the tables, columns, data, and `DATABASECHANGELOG`.
8. **Check checksum behavior**: strictly on the practice database, modify an **already-executed** changeset's content to observe how `validate` reacts; then restore the original content without arbitrarily editing history metadata.
9. **Test SQL/data discrepancy**: write a structurally valid changeset that adds a unique constraint on a column with duplicates; observe why `validate` is insufficient and `update` can fail.
10. **Compare CLI vs. JAR**: if using Spring Boot, verify that the changelog set and resources are packaged inside the artifact, not just present in the IDE.

The goal of this exercise is not to generate as many errors as possible, but to **know which layer an error belongs to, where to fix it, and when to stop before applying a migration**.

## 13. Checklist before allowing a database update

- [ ] Root changelog, include paths, and runtime artifact classpath have been verified accurately.
- [ ] Liquibase version, extensions, and JDBC driver are pinned and consistent across local, CI/CD, and deployment environments.
- [ ] YAML/XML/JSON or formatted SQL has been linted/reviewed; structures, ids, authors, and attributes have been checked.
- [ ] `validate` succeeds with the expected exit code against the appropriate configuration and database.
- [ ] Already-executed changes retain their identity and content; `DATABASECHANGELOG` and checksums are not manually altered.
- [ ] `status` has been run with the exact contexts/labels planned for the update.
- [ ] `update-sql` has been reviewed for DDL/DML, schema, privileges, defaults, constraints, and execution order.
- [ ] Tested on a database with history from the previous version, not only on an empty database.
- [ ] Necessary preconditions have been reviewed and verified against expected database states.
- [ ] Existing data has been checked prior to changes like `UNIQUE`, `NOT NULL`, foreign keys, and backfills.
- [ ] A backup, rollback, or forward-fix plan has been reviewed for data loss and dependencies.
- [ ] CI/CD blocks deployment when validation fails and does not leak credentials in logs.
- [ ] JDBC URL, schema, and target account have been verified before running any `update` command.

**Conclusion:** `validate` is an essential first step to check changelog structure and catch many formatting, reference, identifier, or history errors early. However, it is **one validation layer**, not a guarantee that a migration will succeed or cause no harm. Combining `validate` with `status`, `update-sql`, testing `update` and rollback on an equivalent database, alongside checksum and `DATABASECHANGELOG` checks, keeps the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` workflow consistent and verifiable across local, Spring Boot, and CI/CD environments.
