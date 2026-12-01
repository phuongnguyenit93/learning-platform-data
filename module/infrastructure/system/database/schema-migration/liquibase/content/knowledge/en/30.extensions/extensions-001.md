# When You Need a Custom Change Instead of a Built-in Change Type

## 1. Context: Extending Liquibase at the Right Time

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to manage schema and data changes verifiably using changelogs, changesets, preconditions, checksums, deployment history, rollbacks, and multi-environment coordination workflows. In the **Extensions** chapter, an important design question is: **when should you develop a custom change instead of using a built-in change type?**

Liquibase provides many built-in change types such as `createTable`, `addColumn`, `createIndex`, `addForeignKeyConstraint`, `insert`, `update`, `renameColumn`, and `sqlFile`. Most ordinary schema migrations should start with these primitives. A **custom change** is a team-authored extension, typically in Java, that Liquibase invokes when processing a changeset. It is necessary in specific scenarios involving specialized logic that standard change types or plain SQL cannot express well.

The decision to use a custom change has consequences beyond a single changelog file: you must maintain Java code, package dependencies for CLI/Spring Boot/CI/CD, control bytecode versions, implement rollbacks, test against the target DBMS, and track state when a change fails. Therefore, **a custom change is a last resort after evaluating built-in Liquibase APIs and custom SQL** — not the default choice merely because the author is comfortable with Java.

After this lesson, you will be able to:

- Choose between standard change types, `sql`/`sqlFile`, and a Java custom change using verifiable criteria.
- Distinguish `CustomTaskChange`, `CustomSqlChange`, and their associated rollback mechanisms.
- Design a custom change with validation, parameters, data processing, and clear responsibility boundaries.
- Evaluate transactions, idempotency, checksums, portability, SQL preview, and operational risks.
- Package an extension into Spring Boot or a migration job and test it in CI/CD without skewing history.

## 2. Three Solution Tiers: Declarative → SQL → Custom Code

For a new migration requirement, compare the three approaches in order of priority:

| Approach | Examples | Advantages | Costs / Risks |
|---|---|---|---|
| **Built-in change type** | `addColumn`, `createIndex` | Concise declaration, easy to review, Liquibase generates DBMS-specific SQL and tracks clear metadata | Cannot express every vendor-specific feature or complex business logic |
| **Custom SQL** | `sql`, `sqlFile`, formatted SQL | Transparent SQL, supports engine-specific DBMS syntax, easy to preview | Depends on dialect, delimiter, and transaction behavior; rollback usually must be written manually |
| **Java custom change** | Implementing `CustomSqlChange` or `CustomTaskChange` | Supports algorithms, Java libraries, and dynamic statement selection from metadata | Requires classpath setup, code testing, and version control; harder to preview/rollback |

For example, if the requirement is **adding a nullable column**: choose `addColumn`.

If the requirement is **creating an index with engine-specific syntax** not sufficiently covered by a built-in change type: consider `sql` or `sqlFile`, scope it by `dbms`, and write a rollback.

If the requirement is **decoding legacy binary data using an internal Java library and migrating it into a new table**, which cannot be expressed reliably and clearly in SQL: you can consider `CustomTaskChange` after evaluating whether a separate backfill job outside Liquibase would be more appropriate.

### 2.1. Decision Tree

```text
Does a standard Liquibase change type meet the requirement?
  ├─ Yes → Prefer the standard change type
  └─ No
      |
      v
Can it be written as short, clear, testable SQL/sqlFile?
  ├─ Yes → Custom SQL + dbms + rollback/tests
  └─ No
      |
      v
Does it significantly require Java algorithms, specialized libraries,
or metadata-driven dynamic SQL generation?
  ├─ No → Redesign the migration / split steps
  └─ Yes
      |
      v
Can you package, test, observe the extension,
and control retries and recovery plans?
  ├─ No → Separate job or architectural change
  └─ Yes → Consider a controlled custom change
```

Do not treat the decision tree as an absolute rule. For instance, a standard change type might generate SQL unsuitable for a specific DBMS's online migration requirements; in that case, explicit SQL is easier to review safely.

## 3. Why Prefer Built-in Change Types?

Liquibase understands the semantics of standard change types. When it encounters `createTable` or `addColumn`, it can:

- Parse and validate the relevant attributes.
- Generate SQL based on the database implementation and supported capabilities.
- Record identity and checksum in deployment history.
- Provide certain automatic rollback mechanisms for supported change types.
- Express changes at the intent level, making them easier for reviewers to read than verbose SQL.
- Support extension/database-specific SQL generators via Liquibase mechanisms.

YAML example for adding a column:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-add-account-status"
      author: "schema-team"
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(20)
```

This is a declarative migration. The team does not need to write Java, manage JDBC connections, or build SQL per DBMS manually.

If the requirement is simply adding a column, renaming a table, creating an index, adding a constraint, or loading a small set of reference data, a custom change usually adds cost without commensurate benefit.

### 3.1. Try Combining Change Types and Preconditions First

Many problems that appear to need Java can actually be solved with built-in primitives:

- `preConditions` to validate input conditions.
- `sqlCheck` to verify query results.
- `dbms` to restrict the engine.
- Contexts/labels to scope environments or release stages.
- Multiple changesets to break a large operation into clear steps.
- `sqlFile` containing vendor-specific SQL reviewed separately.
- `runInTransaction` to adjust transaction behavior according to DBMS support and actual requirements.

Using these capabilities is usually clearer than writing a Java class full of branching logic.

## 4. When Is Custom SQL Better Than a Custom Change?

Custom SQL is a reasonable choice when the requirement is still **essentially one or a few SQL statements**, but standard change types cannot express it:

- Creating an index with DBMS-specific options.
- Using engine-specific functions, expression indexes, or operators.
- Performing a data migration with a clear `UPDATE ... CASE` statement.
- Running DDL with engine-specific online/concurrently options.
- Creating complex procedures, triggers, or views.

PostgreSQL example creating an expression index:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-index-email-lower"
      author: "schema-team"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX idx_account_email_lower
              ON customer_account (lower(email));
      rollback:
        - sql:
            sql: |
              DROP INDEX IF EXISTS idx_account_email_lower;
```

This example is intended for PostgreSQL and a test database you are permitted to modify. You must verify locking, index creation cost, and rollback SQL on the actual DBMS version.

If you already have short, predetermined SQL, using custom Java just to execute that exact SQL is rarely worthwhile: it is harder to preview, adds dependencies, and forces reviewers to read Java source code as well.

### 4.1. `sqlFile` When SQL Is Long

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-refresh-reporting-view"
      author: "schema-team"
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/003-refresh-reporting-view.sql
            relativeToChangelogFile: true
            splitStatements: false
```

`sqlFile` allows reviewing a separate SQL file while keeping the changeset identity in the parent changelog. Verify delimiters, resource paths, and rollbacks. An SQL file used via `sqlFile` is not automatically a formatted SQL changelog.

## 5. Scenarios Where a Custom Change Is Truly Worth Considering

A custom change can be justified when several of the following conditions hold:

1. **The logic cannot be expressed reliably with built-in change types or concise SQL.** For example, decoding a legacy format, normalizing via a complex algorithm, or reading specialized resource data.
2. **A specialized Java library is required.** Porting the algorithm to SQL would be error-prone or unmaintainable.
3. **Database metadata must be inspected to determine the SQL plan in a structured way.** However, first check whether an existing SQL generator extension or standard change type already supports it.
4. **Inputs, outputs, and invariants can be clearly defined.** A custom change should not try to do "everything" in a single run.
5. **A recovery plan exists.** Either a true rollback, a compensating migration, backup/PITR, or an approved forward-fix.
6. **Reliable testing and packaging environments exist.** The exact class implementation and dependencies must be present in every environment where Liquibase runs.
7. **There is a valid reason to run inside Liquibase rather than a separate business job.** For high-volume backfills, moving to an observable batch job is usually safer.

A reasonable example: legacy data is stored using a proprietary Java codec, needs to be converted into a normalized structure, and must reuse an already-tested decoder library. A custom task can apply that library record-by-record and update the results. However, if hundreds of millions of rows must be processed over many hours, a separate batch job with checkpoint/resume is likely better than holding the Liquibase lock and extending startup time.

## 6. Scenarios Where You Should Not Use a Custom Change

Do not write a custom change merely because:

- Developers prefer writing Java over YAML/XML.
- A standard change type lacks a minor option that can be written in a few clear lines of SQL.
- You want to hide SQL from code review.
- You want to bypass Liquibase checksums or history.
- You want to open connections and commit arbitrarily at any time.
- You want to call external APIs, send emails, or manipulate files as routine operational tasks.
- You want to process large data volumes uncontrollably without checkpoints or timeout evaluation.
- You cannot reliably deliver the extension JAR to the migration CLI, Spring Boot, and pipeline.
- You want to replace a backfill or ETL job that ought to have its own progress tracking.

A custom change is part of a migration recorded in `DATABASECHANGELOG`. It does not natively provide queuing, per-record resume, long-running monitoring, or distributed orchestration.

## 7. Key Java Custom Change Interfaces

Liquibase provides APIs for implementing custom changes. Two common approaches are:

| Interface | Role | Operational Characteristics |
|---|---|---|
| `CustomTaskChange` | Executes Java logic when Liquibase runs the changeset | Can access Database/connection, but SQL preview cannot fully show Java side effects |
| `CustomSqlChange` | Builds SQL statement objects for Liquibase to execute | Suitable when structured SQL must be generated from metadata; SQL preview has a chance to inspect generated statements |
| `CustomTaskRollback` | Provides rollback logic for a custom task | Applicable only when meaningful reversal behavior can be defined |
| `CustomSqlRollback` | Provides SQL statements to roll back custom SQL | Rollback SQL must be verified on the target DBMS |

These are prominent APIs across Liquibase 4.x releases; method signatures, instantiation mechanisms, XSD/parameter binding, and classpath behavior can vary by version. Before copying a pattern, verify the exact API and pinned Liquibase runtime of your project.

### 7.1. `CustomTaskChange`

A `CustomTaskChange` implementation receives the database and executes logic. It is useful for transformations requiring Java, but special attention must be paid to:

- Transaction consistency.
- Processing speed, batch size, and timeouts.
- SQL injection and access privileges.
- Partial effects on failure.
- SQL preview visibility.
- Rollback/forward recovery planning.

### 7.2. `CustomSqlChange`

`CustomSqlChange` generates `SqlStatement` objects instead of executing all the work itself inside a task. This can be the right option if the algorithm primarily selects SQL structures based on metadata/DBMS.

Do not assume every statement produced by a custom SQL generator is portable or automatically rollbackable. Verify preview and execution commands on every supported DBMS.

## 8. Lifecycle, Metadata, and Validation of a Custom Change

A custom change typically requires the following responsibilities:

- Receiving parameters from the changelog via property setters or the mechanism supported by the target version.
- Initializing with `setUp()`.
- Receiving the resource accessor via `setFileOpener(ResourceAccessor)` when packaged resources must be read.
- Validating parameters and configuration preconditions in `validate(Database)`.
- Executing effects via `execute(Database)` or generating SQL via `generateStatements(Database)`.
- Returning a status message via `getConfirmationMessage()`.

Do not use validation to execute DDL/DML or trigger side effects. Validation should check conditions known ahead of time: required parameters, batch size range, supported DBMS, and configuration format. Data conditions such as duplicates/nulls should additionally be checked with preconditions and tests in a representative environment.

### 8.1. Example Class Skeleton with `CustomTaskChange`

The example below illustrates a **skeleton**; `LegacyStatusCodec` is a project-provided domain library, not a Liquibase API. You must add imports, dependencies, unit tests, and confirm exact API signatures for your Liquibase version.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import liquibase.change.custom.CustomChangeException;
import liquibase.change.custom.CustomTaskChange;
import liquibase.change.custom.SetupException;
import liquibase.database.Database;
import liquibase.database.jvm.JdbcConnection;
import liquibase.exception.ValidationErrors;
import liquibase.resource.ResourceAccessor;

public final class DecodeLegacyStatusChange implements CustomTaskChange {

    private int batchSize = 250;

    // Liquibase can bind the "batchSize" parameter via this setter.
    public void setBatchSize(String value) {
        this.batchSize = Integer.parseInt(value);
    }

    @Override
    public void setUp() throws SetupException {
        // Do not run DDL/DML in the setup step.
    }

    @Override
    public void setFileOpener(ResourceAccessor accessor) {
        // Keep ResourceAccessor if packaged resources need to be read.
    }

    @Override
    public ValidationErrors validate(Database database) {
        ValidationErrors errors = new ValidationErrors();
        if (batchSize < 1 || batchSize > 1000) {
            errors.addError("batchSize must be within [1, 1000]");
        }
        return errors;
    }

    @Override
    public void execute(Database database) throws CustomChangeException {
        if (!(database.getConnection() instanceof JdbcConnection)) {
            throw new CustomChangeException("JDBC connection required");
        }

        Connection jdbc = ((JdbcConnection) database.getConnection())
            .getUnderlyingConnection();

        String selectSql =
            "SELECT id, legacy_status_bytes " +
            "FROM customer_account " +
            "WHERE status_code IS NULL ORDER BY id";

        String updateSql =
            "UPDATE customer_account SET status_code = ? " +
            "WHERE id = ? AND status_code IS NULL";

        try (PreparedStatement read = jdbc.prepareStatement(selectSql);
             ResultSet rs = read.executeQuery();
             PreparedStatement update = jdbc.prepareStatement(updateSql)) {

            int pending = 0;
            while (rs.next()) {
                // The decoder is a domain library and must be tested separately.
                String value = LegacyStatusCodec.decode(rs.getBytes(2));
                update.setString(1, value);
                update.setLong(2, rs.getLong(1));
                update.addBatch();

                if (++pending >= batchSize) {
                    update.executeBatch();
                    pending = 0;
                }
            }
            if (pending > 0) {
                update.executeBatch();
            }
        } catch (SQLException | RuntimeException ex) {
            throw new CustomChangeException(
                "Failed to convert legacy status", ex);
        }
    }

    @Override
    public String getConfirmationMessage() {
        return "Completed legacy status conversion";
    }
}
```

**Limitations of this example:** this is a skeleton to explain the interface, not a production-ready batch backfill. It uses hypothetical JDBC queries and `LegacyStatusCodec`; you must inspect how the JDBC driver streams `ResultSet`, memory consumption, schema, locking, timeouts, transactions, and resumability. Do not close or manually commit the Liquibase-managed connection. For large datasets, extract this into a checkpointed job instead of running a long transaction and holding the migration lock throughout.

### 8.2. Binding the Class in an XML Changelog

```xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.30.xsd">

    <changeSet id="050-decode-legacy-status"
               author="schema-team">
        <customChange class="com.example.migration.DecodeLegacyStatusChange">
            <param name="batchSize" value="250"/>
        </customChange>
    </changeSet>
</databaseChangeLog>
```

Prerequisites to run:

1. The class is compiled and present on the classpath of the **actual Liquibase process**.
2. All `LegacyStatusCodec` dependencies are present in compatible versions.
3. The runtime supports `customChange` and parameter binding using the chosen syntax.
4. The database and role have privileges to read the legacy column and update the target column.
5. Preconditions and tests confirm the input schema already exists.

Do not copy this example verbatim into production without a real decoder, test data, a recovery plan, and volume controls.

## 9. Validating Inputs with Preconditions Before a Custom Change

A custom change should not bear every defensive check on its own. Leverage declarative preconditions to fail early when the schema is incorrect, avoiding writing data against the wrong structure.

YAML example that might precede a custom change:

```yaml
databaseChangeLog:
  - changeSet:
      id: "049-check-legacy-columns"
      author: "schema-team"
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: customer_account
            columnName: legacy_status_bytes
        - columnExists:
            tableName: customer_account
            columnName: status_code
      changes:
        - sql:
            sql: SELECT 1
```

This example only illustrates how to place preconditions; in real designs, attach preconditions to the **same changeset that requires the condition** rather than creating a dummy changeset containing only `SELECT 1` as a fake gate. With the XML `customChange` above, you can add `<preConditions>...<columnExists .../>...</preConditions>` directly before `<customChange>` inside that changeset.

Data preconditions such as NULL counts, unsupported codes, or orphans should use queries tailored to the DBMS and be tested on both passing and HALT branches. Do not use `MARK_RAN` to mask the fact that a custom change did not actually produce the expected effect.

## 10. Choosing Between `CustomTaskChange` and `CustomSqlChange`

A simple selection guide:

| Question | `CustomTaskChange` | `CustomSqlChange` |
|---|---|---|
| Is the logic a Java algorithm manipulating data? | Usually a better fit | May not fit |
| Is the logic generating SQL based on DBMS metadata? | Not the first choice | Usually a better fit |
| Do you need to inspect SQL before update? | Hard to observe fully | Can generate SQL for review |
| Do you need rollback? | Requires designing a rollback task or suitable mechanism | Requires designing rollback SQL |
| Does it depend on a domain library? | Can leverage it directly | Only when building SQL |
| Is it a very large migration needing checkpoint resume? | Usually consider a job outside Liquibase | Can generate SQL, but still needs operational controls |

### 10.1. Avoid Turning `CustomSqlChange` into an Uncontrolled "SQL String Builder"

If the logic merely concatenates SQL strings from changelog inputs, consider SQL injection, identifier quoting, and dialect differences. Never interpolate user-supplied table/column names directly into raw SQL. For data values, use parameter binding when executing JDBC directly; for identifiers, use an allowlist or appropriate SQL builder APIs.

If there is only a single fixed statement, placing it directly in `sql` or `sqlFile` is more transparent and easier to review.

## 11. Transactions: A Custom Change Must Not Arbitrarily Manage the Connection

Liquibase manages changeset execution and typically scopes transactions per changeset when the DBMS and operations support it, with `runInTransaction` configured accordingly. Custom code must respect the lifecycle of the connection provided by Liquibase.

Dangerous mistakes:

- Opening a separate connection and committing independently of the Liquibase transaction.
- Calling `commit()` or `setAutoCommit(true)` arbitrarily on the managed connection.
- Writing to a secondary database without proper transactional/distributed coordination.
- Calling an HTTP API that produces side effects Liquibase rollback cannot undo.
- Processing millions of rows in a single long transaction, causing locks, log growth, and timeouts.

**Rule:** do not manually manage commits on the Liquibase connection unless there is an exceptional, carefully designed and tested reason. If an external connection must be used, explicitly document the atomicity boundary and reconciliation mechanism.

### 11.1. DDL Can Commit Implicitly

Several DBMS engines perform implicit commits for many DDL operations. `runInTransaction: true` does not turn every DDL statement into a rollbackable operation. A custom task may mix DDL and DML, making post-failure state even more complex.

Before release, test the custom change against the production DBMS/version—including mid-run failures—to know exactly what committed, what rolled back, and whether the `DATABASECHANGELOG` record was written.

## 12. Idempotency and Retryability

When a changeset fails, Liquibase may not have recorded it as completed. If custom code already caused partial side effects and is re-run later, it can duplicate data or trigger errors.

A well-designed custom change must answer:

1. If re-run with the same inputs, will results be duplicated?
2. Is there a natural key or idempotency key to prevent duplicates?
3. If it stops after batch 7, does the next run know where to resume?
4. Are before/after counts or values verified?
5. If transactional rollback is unsupported, is there a compensating migration or snapshot?
6. If invalid data is encountered, does it halt safely or skip with logging and reconciliation?

In the Java example, `UPDATE ... WHERE status_code IS NULL` helps avoid overwriting already-converted records, but **does not guarantee the entire migration is idempotent in all cases**. Records might change concurrently, the decoder could be non-deterministic, or the source table could change between runs.

For large datasets needing checkpoints and resume, an out-of-band batch job is usually better suited than a Liquibase changeset. Do not try to turn a custom change into a long-running ETL engine.

## 13. Rollback: A Mandatory Design Property

A custom change does not automatically get a meaningful rollback. Liquibase provides `CustomTaskRollback`, `CustomSqlRollback`, or explicit rollback declarations depending on the change type and version. However, the ability to invoke rollback does not mean lost information can be recovered.

Taking the legacy bytes-to-status-code decoding example:

- If the source column is retained and the transformation is pure, rollback might only need to reset the target column to its pre-migration state—provided you know what original values existed.
- If the custom change deletes source data or performs a lossy transformation, you cannot simply reverse it with a reverse SQL statement.
- If the application has already written new data after the migration, rolling back the schema can lose or corrupt data.

### 13.1. Classifying Recovery Strategies

| Change Category | Commonly Considered Approach |
|---|---|
| Additive schema that can be dropped | Tested rollback DDL |
| Reversible data transformation with audit trail | Custom rollback or SQL rollback based on original data |
| Lossy data transformation | Backup/PITR, compensating migration, forward fix |
| External system side effects | Independent compensation and reconciliation workflow |
| Large batched backfill | Resumable job, checkpoints, and stop/continue strategy |

Do not write a "dummy" rollback just so preview commands pass. If a migration cannot be safely rolled back, document the limitation, require backups, and obtain approval before execution.

## 14. SQL Preview and Observability of Custom Changes

With standard change types or `sqlFile`, `update-sql` typically displays the statements that will be executed. With **`CustomTaskChange`**, most logic resides inside Java's `execute(Database)`, so the full SQL cannot be inferred from the changelog alone. Therefore:

- Do not treat an empty or incomplete SQL preview as evidence that a custom change does nothing.
- Do not assume reviewers have seen all task DML just because the pipeline archives `update-sql`.
- Document the algorithm, target tables, expected row counts, read/write patterns, and recovery plan.
- Run integration tests confirming schema/data effects on the target DBMS.
- Provide controlled logging/metrics to observe processed row counts and failure conditions.

With `CustomSqlChange`, previews can be more useful because the extension produces `SqlStatement` objects; you must still verify against the exact engine version and filters.

### 14.1. Do Not Log Sensitive Data

Custom Java code can see database contents. Logs should only record counts, batch IDs, or appropriate statistics; avoid writing personal payloads, secrets, connection passwords, or raw records to CI/CD consoles.

If auditing is required, follow policy-compliant logging and retention mechanisms. Do not expose stack traces containing SQL with sensitive literals in public build artifacts.

## 15. Checksums, Identity, and Java Class Versioning

Liquibase identifies a changeset by the tuple:

```text
(id, author, logical changelog file path)
```

A changeset's checksum reflects the changelog content Liquibase uses for checksum calculation, **and you must not assume it reflects the bytecode, dependencies, or Java algorithm of a custom class**. This is a critical risk: if `DecodeLegacyStatusChange` changes between two builds while the XML changelog remains identical, history may fail to reflect the algorithmic difference.

Consequences:

- Environment A may execute version 1 of the custom class.
- Environment B, using the same changeset identity, may execute version 2.
- The two environments can end up with different data outcomes despite identical changelog text.

Mitigations:

1. Pin extension artifacts and dependencies per release.
2. Record the commit/digest of the migration job and extension JAR.
3. Never alter the behavior of a class already used by historical changesets.
4. For new logic, create a new changeset and consider a new class version.
5. Maintain reproducible builds, or at least verifiable provenance.
6. Test the upgrade path using the exact artifact that will be released.

Do not resolve custom code discrepancies by editing `MD5SUM` or deleting `DATABASECHANGELOG` records. Keep history truthful and add a compensating migration when needed.

## 16. Packaging and Classpath for CLI, Spring Boot, and CI/CD

A Java custom change must be present in the **Liquibase process executing the migration**. This could be:

- Standalone Liquibase CLI.
- A Spring Boot application running Liquibase at startup.
- A dedicated migration job/container in CI/CD.
- A separately managed plugin/extension runtime.

If the class or a dependency fails to load, Liquibase may throw `ClassNotFoundException`, `NoClassDefFoundError`, class instantiation errors, or parameter binding errors. A syntactically valid changelog still cannot execute.

### 16.1. Deployment Path

```text
Custom change source code
          |
          v
Build + test extension JAR
          |
          v
Pin artifact version/digest
          |
          v
Package into Liquibase runtime classpath
          |
          v
validate / migration integration tests
          |
          v
Preview + approval
          |
          v
Production migration job or Spring Boot startup
```

### 16.2. Spring Boot

When Liquibase is enabled in Spring Boot, the application typically creates `SpringLiquibase` during context initialization. If the custom class resides in the application JAR with compatible dependencies, Liquibase can load it from the classpath. However, if migrations run via a separate CLI/job, the class being in the application JAR **does not guarantee** it is present in the CLI/job.

Verify the actual packaged artifact, plugin dependencies, Liquibase version, and how the Spring Boot loader exposes classes/resources. For multi-replica systems, consider a dedicated migration job so all replicas do not attempt to run a long custom task concurrently.

### 16.3. Do Not Mix Liquibase Versions

Extension interfaces and dependencies can change across versions. Build and test the extension against the pinned Liquibase version and actual runtime. Do not rely on "it compiles" to conclude it will work on an older CLI or a Spring Boot version managing a different Liquibase release.

## 17. Testing Strategy for Custom Changes

Do not stop at a single unit test for the Java method. At least the following layers are needed:

| Test Layer | Objective |
|---|---|
| Unit tests | Verify codec/algorithm with valid, null, erroneous, and boundary inputs |
| Validation tests | Verify missing/invalid parameters, unsupported DBMS, and setup errors |
| DBMS integration | Execute the actual changeset on the exact production engine |
| Fresh install | Verify the changelog from an empty database |
| Upgrade path | Run from an older schema containing legacy data |
| Partial failure | Intentionally fail mid-run; inspect history, data, and transaction state |
| Retry/idempotency | Re-run from a recovery state; ensure no duplicate data |
| Rollback/forward fix | Exercise the declared recovery path |
| Packaging test | Run using the exact CLI/Boot/job artifact that will be deployed |
| Performance test | Measure throughput, locks, timeouts, and memory with representative data |

### 17.1. Test Database Must Match the Engine

H2 can be useful for fast feedback loops, but it does not prove DDL, transaction, type, locking, or encoding assumptions of PostgreSQL/MySQL/Oracle/SQL Server. Custom tasks using JDBC/SQL and schema-sensitive algorithms must be tested on the production engine or an equivalent environment.

### 17.2. Partial Effect Test

An essential test:

1. Seed several hundred legacy records in a disposable database.
2. Force the decoder to fail intentionally after a number of records/batches.
3. Check whether the transaction rolled back or left partially updated data.
4. Check whether `DATABASECHANGELOG` marked the changeset or not.
5. Verify that retrying neither duplicates nor skips data.
6. Verify that logs/metrics do not leak sensitive payloads.

Never perform fault injection on a production database.

## 18. Security, Performance, and Portability Review

A custom change is code executing with migration privileges. Those privileges are typically broader than application runtime permissions, so it must be reviewed like an infrastructure deployment component.

**Security:**

- Use `PreparedStatement` for data values; never concatenate unvalidated input into SQL.
- Restrict identifiers if dynamic SQL generation is required.
- Do not invoke external shells/processes arbitrarily.
- Do not read secrets or files outside the scope strictly required by the migration.
- Pin dependencies and check vulnerabilities/licenses per policy.
- Never log payloads or secrets.

**Performance:**

- Review batch size, cursors/streaming, and memory usage.
- Measure DB locks, transaction log growth, and migration duration.
- Avoid repeated full-table scans without indexes.
- Define CI/CD/job timeouts and resource limits.
- Avoid blocking Spring Boot startup for long periods on large data migrations.

**Portability:**

- Specify supported DBMS engines via `dbms` or validation.
- Do not assume JDBC drivers return identical data types across all DBMS engines.
- Use SQL generators or dialect-appropriate statements where needed.
- Test on every engine declared as supported.
- Do not claim "cross-platform" just because Java bytecode compiles on multiple operating systems.

## 19. Operating When a Custom Change Fails

Follow a structured incident response order:

1. **Halt the rollout or keep readiness failing** if the new schema is a hard requirement.
2. Identify the exact application/migration artifact, custom class version, and dependencies.
3. Read the root exception and determine whether the failure occurred before or after writing data.
4. Inspect `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` against the actual schema metadata.
5. Reconcile actual data and schema state; do not infer from a "failed" log line that every operation rolled back.
6. Determine the transaction boundary and any external side effects outside the database.
7. Assess whether a retry is safe/idempotent.
8. If unsafe, design a repair/compensating migration or execute a planned restore.
9. Test the recovery procedure on a representative copy before running it in production.
10. Document a postmortem: root cause, artifact, changeset identity, affected data, and preventive changes.

Do not delete history records, alter checksums, or use `MARK_RAN` to hide errors. If a lock was left behind, release it only after confirming no legitimate migration process is still running.

## 20. Practical Exercise: Choosing the Right Solution

Suppose a team has four requirements:

| Requirement | Recommended Approach | Rationale |
|---|---|---|
| Add `status_code` column | `addColumn` | Standard change type available |
| Create a PostgreSQL expression index | `sql`/`sqlFile` | Clear, concise, DBMS-specific SQL |
| Backfill 1,000 rows using an internal Java binary decoder | Consider `CustomTaskChange` | Domain algorithm lives in a Java library; requires tests and recovery plan |
| Convert 200 million rows taking hours and needing checkpoint/resume | Separate data job, with Liquibase managing schema and milestones | Should not hold migration locks or block startup for hours |

### Step 1. Write a Decision Record

For the binary backfill requirement, document why SQL or standard change types are insufficient, which Java library is needed, expected volume, DBMS, privileges, and allowed time window.

### Step 2. Build the Custom Class

Implement parameter setters, `validate`, `execute`/`generateStatements`, and confirmation message. Do not manually commit the Liquibase connection. Write unit tests for the decoder.

### Step 3. Create a Changeset with Preconditions

Verify source/target columns exist, validate input data conditions, and assign a stable changeset identity. Define explicit rollback or forward recovery.

### Step 4. Run Integration Tests

Use a database matching the production engine with both normal and boundary data. Confirm row counts are exact, no schema drift occurs, history is recorded, and retries are controlled.

### Step 5. Test Failure/Retry

Intentionally fail the decoder mid-batch in a lab DB. Observe actual commit/rollback behavior, fix the data, and test re-running. If safe retry cannot be proven, do not ship the custom task to production.

### Step 6. Package and Release

Pin the JAR version, Liquibase runtime, and dependencies. Run tests with the exact migration job or Spring Boot artifact. Review side effects that cannot appear in SQL preview.

**Completion criteria:** the team can explain why a custom change is needed, justify its benefit over SQL, has validation/integration/failure tests, knows the rollback/forward-fix path, and produces an immutable artifact for CI/CD.

## 21. Decision Checklist Before Creating a Custom Change

- [ ] Tried standard change types and their supported attributes.
- [ ] Evaluated `sql`/`sqlFile` and vendor-specific SQL.
- [ ] Confirmed the logic genuinely requires Java or complex dynamic SQL generation.
- [ ] Evaluated a separate backfill job if data volume is large or needs checkpoints.
- [ ] Clearly documented inputs, outputs, schema, DBMS, and volume.
- [ ] Custom class implements parameter validation and helpful error messages.
- [ ] Does not manually commit/close the Liquibase-managed connection.
- [ ] Idempotency/retry behavior and partial-effect checks are in place.
- [ ] Rollback or forward recovery/backup is approved.
- [ ] SQL preview limitations for custom tasks are identified.
- [ ] JAR, dependencies, Liquibase version, and artifact digest are pinned.
- [ ] Does not alter class behavior of historical changesets without creating a new migration.
- [ ] Unit/integration tests exist on a DBMS matching production.
- [ ] Verified fresh install, upgrade path, and mid-run failure.
- [ ] CI/CD, CLI, or Spring Boot can all load the exact version of the custom class.
- [ ] No secrets or sensitive data are written to logs.
- [ ] Reviewed migration privileges, performance, lock duration, and rollback feasibility.
- [ ] A runbook exists for handling custom change failures.

**Conclusion:** only use a custom change when standard change types and clear SQL no longer meet the requirement, and the value of Java logic or dynamic SQL generation outweighs the maintenance cost. `CustomTaskChange` suits specialized Java tasks; `CustomSqlChange` fits better when the goal is generating SQL from metadata. In both cases, you must control transactions, retries, rollbacks, classpath, checksum-vs-bytecode drift, CI/CD packaging, and observability. A well-designed extension makes migrations **easier to verify and safer**, rather than merely shifting complexity from the changelog into Java.
