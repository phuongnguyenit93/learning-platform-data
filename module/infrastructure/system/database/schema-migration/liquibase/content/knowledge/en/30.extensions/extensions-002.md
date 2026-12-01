# CustomTaskChange, CustomSqlChange, and Rollback Capability

In the **Extensions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase allows adding change types in Java when standard change types or declarative SQL cannot express the requirement. Two commonly used extension points are `CustomTaskChange` and `CustomSqlChange`. They serve different purposes: one executes Java work directly; the other generates `SqlStatement` objects for Liquibase to execute. This difference affects SQL previewability, transactions, portability, observability, and especially rollback.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** is mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history—practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson covers how to select the right custom change type, implement rollback contracts, and test behavior on the target DBMS.

Full orientation of the curriculum: Master how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

A custom change is not automatically safe just because it runs. Before using it, you must be able to answer what it changes, whether it can generate SQL for review, whether it can be re-run, whether rollback actually restores real data, and which runners require that class on the classpath.

## 1. Distinguishing the Two Custom Change Types

| Criterion | CustomTaskChange | CustomSqlChange |
|---|---|---|
| How it works | Executes Java logic via a task method | Generates a `SqlStatement` array for Liquibase |
| Primary output | Side effects performed by code | SQL statements executed by Liquibase |
| Best suited for | Tasks needing Java orchestration or processing not easily expressed in SQL | Engine-specific SQL or generating statements per DBMS |
| Previewability | Does not fully reflect Java behavior in SQL preview | Can render SQL preview from generated statements |
| Rollback | Requires defining separate task rollback behavior | Can generate separate rollback statements |
| Testing | Must test Java logic, transactions, and side effects | Must test generated statements and SQL on a real DBMS |
| Key risk | Hidden behavior, hard to observe, non-SQL side effects | Dialect-specific SQL, DBMS differences, and flawed rollback |

Both are custom changes declared inside a changeset. They still participate in Liquibase changeset history, but they do not share the same observability and SQL management characteristics.

**Quick selection rule:**
- If the change can be expressed with a standard change type, prefer the standard change type.
- If SQL is needed that lacks a built-in Liquibase change type, consider plain SQL or `CustomSqlChange`.
- Only use `CustomTaskChange` when directly executing Java logic is genuinely necessary and the limits on SQL preview, portability, and operations are acceptable.
- Never choose `CustomTaskChange` merely to wrap a simple `INSERT`/`UPDATE`/DDL statement.

## 2. Common Lifecycle of a Custom Change

A custom change is instantiated and configured by Liquibase as part of parsing the changelog. The `CustomChange` contract provides setup, resource accessor injection, validation, and confirmation message steps; the specific subtype adds task execution or SQL generation.

Conceptually, the lifecycle consists of:

1. Liquibase parses the changelog and identifies `customChange`.
2. Instantiates the declared class.
3. Maps configuration parameters from the changelog to corresponding properties.
4. Invokes setup and provides `ResourceAccessor` according to the active version's API.
5. Invokes `validate` to catch invalid configuration before execution.
6. For `CustomSqlChange`, invokes `generateStatements` to retrieve the statement array.
7. For `CustomTaskChange`, invokes `execute` to perform the Java task.
8. Records the changeset in Liquibase history if execution completes.
9. On rollback, invokes the supported undo logic or declared rollback block.

Exact methods and base classes may vary across Liquibase versions. When building an extension, compile and test against the exact Liquibase version pinned in the CLI and application.

## 3. The `CustomChange` Contract

The two custom change types commonly extend their respective base classes:
- `AbstractCustomTaskChange` for tasks.
- `AbstractCustomSqlChange` for SQL.

The base classes implement common `CustomChange` lifecycle methods. Your class still defines the core behavior and can override validation, setup, or confirmation message as needed.

The shared contract covers these responsibilities:
- **Setup:** checking and preparing custom change configuration.
- **Resource access:** accessing resources provided by Liquibase when required.
- **Validation:** validating parameters, formats, and input preconditions.
- **Confirmation:** providing a meaningful confirmation message after execution.
- **Execution/generation:** executing the task or generating SQL statements.

Do not place significant business logic in the constructor. Object instantiation may happen during parse/validation or multiple times depending on the flow; the constructor should stay simple, never connecting to databases, writing data, or calling external services.

## 4. `CustomTaskChange`: Executing a Java Task

`CustomTaskChange` is appropriate when you need Java logic that cannot be reasonably described by a set of Liquibase-managed SQL statements. Examples:
- Data transformations requiring complex Java algorithms over a small scope.
- Reading a resource packaged with the artifact and transforming data by explicit rules.
- Running a specialized administrative operation through a supported database API.
- Orchestrating an observable, controllable internal task inside the migration transaction.

A task change provides an execution method receiving a `Database` object and may throw `CustomChangeException`. The base class reduces common lifecycle boilerplate.

Skeleton example:

~~~java
package com.example.database.migration;

import liquibase.change.custom.AbstractCustomTaskChange;
import liquibase.change.custom.CustomTaskRollback;
import liquibase.database.Database;
import liquibase.exception.CustomChangeException;
import liquibase.exception.ValidationErrors;

public final class NormalizeCustomerCode
        extends AbstractCustomTaskChange
        implements CustomTaskRollback {

    private int batchSize = 500;

    public void setBatchSize(int batchSize) {
        this.batchSize = batchSize;
    }

    @Override
    public ValidationErrors validate(Database database) {
        ValidationErrors errors = new ValidationErrors();
        if (batchSize <= 0 || batchSize > 5000) {
            errors.addError("batchSize must be between 1 and 5000");
        }
        return errors;
    }

    @Override
    public void execute(Database database) throws CustomChangeException {
        // Implement Java logic using Liquibase APIs matching the pinned version.
        // Partition work by batchSize with clear termination conditions.
        // Do not manually commit/rollback the transaction managed by Liquibase.
    }

    @Override
    public void rollback(Database database) throws CustomChangeException {
        // Only undo if the exact data to restore can be identified.
        // If restoration is impossible, design a separate forward-fix/restore.
    }

    @Override
    public String getConfirmationMessage() {
        return "Customer codes normalized in controlled batches";
    }
}
~~~

This is a skeleton demonstrating the contract and responsibilities, not a complete data-processing implementation. `validate(Database)` returns `ValidationErrors` so Liquibase can check parameters before execution; verify exact validation error creation methods against your pinned version's API.

A well-built task change must have clear boundaries: target record set, selection criteria, batch size, resume method, retryable errors, and completion verification criteria. If the task must run for hours or needs independent load throttling, a dedicated data job is usually better than holding a migration process open.

## 5. `CustomSqlChange`: Generating `SqlStatement` for Liquibase

`CustomSqlChange` is appropriate when you want Java to construct statements while still letting Liquibase manage their execution. Its primary method is `generateStatements(Database database)`, returning a `SqlStatement[]`.

Example creating an index with engine-specific SQL:

~~~java
package com.example.database.migration;

import liquibase.change.custom.AbstractCustomSqlChange;
import liquibase.change.custom.CustomSqlRollback;
import liquibase.database.Database;
import liquibase.exception.CustomChangeException;
import liquibase.statement.SqlStatement;
import liquibase.statement.core.RawSqlStatement;

public final class CreateCustomerSearchIndex
        extends AbstractCustomSqlChange
        implements CustomSqlRollback {

    @Override
    public SqlStatement[] generateStatements(Database database)
            throws CustomChangeException {
        if (!"postgresql".equalsIgnoreCase(database.getShortName())) {
            throw new CustomChangeException(
                "This custom change supports PostgreSQL only"
            );
        }

        return new SqlStatement[] {
            new RawSqlStatement(
                "CREATE INDEX ix_customer_email_lower " +
                "ON app.customer (lower(email))"
            )
        };
    }

    @Override
    public SqlStatement[] generateRollbackStatements(Database database)
            throws CustomChangeException {
        return new SqlStatement[] {
            new RawSqlStatement(
                "DROP INDEX IF EXISTS app.ix_customer_email_lower"
            )
        };
    }
}
~~~

This example illustrates generating a statement for PostgreSQL. In production, verify drop index syntax, schema qualification, transaction behavior, and online/concurrently requirements per DBMS/version. If using `CREATE INDEX CONCURRENTLY`, handle the requirement to run outside a transaction and manage invalid index states after interruption; never just swap the `CREATE INDEX` keyword while ignoring those semantics.

`CustomSqlChange` has the advantage that statements participate in Liquibase's SQL execution pipeline. This typically allows `update-sql` to produce an SQL preview so statements can be reviewed before deployment. However, actual previewability still depends on the statement type, database implementation, and Liquibase version. Test output with your pinned CLI; do not assume all Java code inside custom changes is previewable.

## 6. Declaring a Custom Change in a Changelog

A custom change is referenced by class name inside a changeset. XML example:

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261120-001-normalize-customer-code"
               author="team-db">
        <customChange class="com.example.database.migration.NormalizeCustomerCode">
            <param name="batchSize" value="500"/>
        </customChange>
    </changeSet>
</databaseChangeLog>
~~~

Liquibase maps parameters to corresponding Java properties using the version's bean/property mechanism. Parameter names, setters, and data types must match. If the class lacks a setter or uses the wrong name, validation/instantiation may fail.

With XML, custom change declarations are explicit. YAML/JSON can use the corresponding `customChange` structure supported by your parser and version; verify syntax with a test changelog in the exact toolchain. Do not copy speculative YAML syntax into production.

Parameters should:
- Have sensible defaults where safe.
- Be validated before execution.
- Enforce upper/lower bounds.
- Never contain passwords/tokens.
- Never originate directly from request inputs or end users.
- Be recorded in a manifest when they influence migration outcomes.

## 7. Rollback Capability of `CustomTaskChange`

Liquibase cannot infer how to reverse an arbitrary Java program. If a task modifies data or schema, you must provide undo behavior via the corresponding rollback contract, typically `CustomTaskRollback`.

A task rollback must answer:
- Were pre-change values preserved?
- Can the exact rows modified by the task be identified?
- Can newly created post-migration data be distinguished?
- Can rollback be safely executed multiple times?
- Does it depend on external resources or services that already changed?
- Can it recover in the same transaction or does it need a separate procedure?

For example, a task normalizing customer codes from lowercase to uppercase cannot restore original casing if multiple representations existed beforehand and original values were not saved. `toUpperCase()` has no unique inverse.

A safer approach is recording old values in a scoped staging/audit table with clear retention before transforming, or creating a mapping sufficient for rollback. However, auxiliary tables and temporary data also require changesets, privileges, cleanup, and testing.

If exact reversal is impossible, do not claim rollback is supported. Explicitly document that the change is irreversible and designate forward-fix or backup restore as the recovery path.

## 8. Rollback Capability of `CustomSqlChange`

`CustomSqlChange` can provide undo statements via the `CustomSqlRollback` contract, typically by implementing the method that generates rollback statements. Liquibase can use these statements when generating or executing rollbacks in supported versions.

Logic examples:
- Forward: `CREATE INDEX`.
- Rollback: `DROP INDEX`.
- Forward: `ADD COLUMN`.
- Rollback: `DROP COLUMN`, though data written into the column will be lost.
- Forward: `INSERT` reference row.
- Rollback: `DELETE` row, safe only if the application has not yet used or modified that row.

Rollback SQL must reflect actual impact, not mere syntactic inversion. A `DROP` can structurally invert `CREATE`, but it does not restore deleted data. An `ADD COLUMN` rolls back via `DROP COLUMN`, but written values are not preserved.

If an SQL change generates multiple statements, rollback must invert dependencies in reverse order. If the third statement fails after the first two succeeded on a DBMS without transactional DDL, state can be partial. Always test mid-sequence failures.

## 9. Automatic Rollback vs. Custom Rollback

Liquibase can auto-generate rollbacks for certain standard change types that have unambiguous inverses. Do not expect that mechanism to understand Java code or dynamically generated SQL in a custom change.

Cases:

| Change Type | Undo Mechanism |
|---|---|
| Standard change type with inverse | Liquibase can auto-generate rollback |
| `CustomTaskChange` with `CustomTaskRollback` | Code provides Java rollback operations |
| `CustomSqlChange` with `CustomSqlRollback` | Code provides rollback `SqlStatement`s |
| Custom change with changelog `rollback` block | Changelog describes undo changes/SQL in supported syntax |
| Irreversible change | Forward fix, restore, or compensating workflow |

Do not declare multiple conflicting rollback mechanisms simultaneously or perform the same undo action twice. Choose one clear rollback definition source and test via `rollback-sql`/`rollback` on a disposable database.

Check rollback APIs and precedence in your version's documentation; do not assume every version handles combinations of interfaces, rollback blocks, and custom changes identically.

## 10. Transaction Boundaries and Connection Management

Liquibase typically manages changeset transactions according to configuration and DBMS capabilities. Custom changes must respect that transaction boundary.

Do not:
- Manually call `commit` on the Liquibase-managed connection.
- Manually roll back external transactions without understanding the executor.
- Open a second connection to the database without justification.
- Hold a transaction open for long-running large-data tasks.
- Leave partial side effects outside the transaction without recovery.
- Swallow exceptions and return normally.
- Close the connection owned by Liquibase.

With `CustomSqlChange`, Liquibase receives `SqlStatement`s and coordinates execution. This is usually the better option when work can be expressed in SQL.

With `CustomTaskChange`, if database access is required, use the supported Liquibase API for your target version and follow its connection/transaction management. If direct JDBC is unavoidable, clearly define connection ownership, resource cleanup, parameter binding, transaction scope, and exception mapping; never grab a connection and commit arbitrarily.

A task with side effects outside the database transaction—writing files, making HTTP calls, sending messages—cannot be automatically rolled back simply because the DB transaction rolls back. Avoid such side effects in migrations; if unavoidable, design idempotency, outbox/compensation, and a dedicated runbook.

## 11. Idempotency and Retryability

Liquibase marks executed changesets to avoid re-running them during normal updates. However, mid-run failures, non-atomic transactions, DBA intervention, or manual retries can produce unexpected states.

A custom change should be designed to:
- Detect already-completed state.
- Avoid duplicating data when retries are allowed.
- Use unique keys or conditional updates appropriately.
- Maintain checkpoints if processing multiple batches.
- Record progress somewhere auditable.
- Distinguish transient errors from permanent errors.
- Refuse to proceed from an ambiguous state.

Do not add `runAlways` or `runOnChange` to patch around a non-idempotent custom change. Those attributes alter execution rules and require separate justification. An unexpectedly re-executed custom change can send duplicate notifications, rewrite files, or transform data a second time.

## 12. `CustomTaskChange` Does Not Replace Long-Running Backfill Jobs

A Java task running inside Liquibase can hold the migration process and lock for its entire duration. On large tables, this can:
- Hold transactions open for too long.
- Create lock contention.
- Inflate WAL/redo/transaction logs.
- Cause replication lag.
- Exceed CI/CD or startup timeouts.
- Be difficult to pause/resume.
- Be hard to rate-limit.
- Make rollback expensive.

If a backfill involves tens of millions of rows and needs checkpoints, throttling, progress metrics, and resume, consider a dedicated data job. Liquibase can manage schema changes before/after the job and use changesets/preconditions to verify completion state.

`CustomTaskChange` is better suited for short, tightly scoped, deterministic operations verifiable within the allowed migration window.

## 13. Comparing `update-sql` and Reviewability

This is a critical distinction:

- `CustomSqlChange` generates `SqlStatement[]`, allowing Liquibase to render statements into DBMS-specific SQL. Reviewers can inspect `update-sql` output when supported by the statement and executor.
- `CustomTaskChange` runs Java logic. A Java program can read data, branch, and call APIs; its entire behavior cannot be converted into a generic SQL preview file.
- Therefore, SQL preview is not sufficient evidence for a `CustomTaskChange`.
- When using a task change, supplement with code review, test results, configuration manifests, logs, metrics, and post-checks.

In a pipeline where policy requires every change to have a complete SQL preview, `CustomTaskChange` may be unsuitable. In that case, move logic to `CustomSqlChange`, SQL changesets, or a separate job with corresponding evidence.

Never accept an empty `update-sql` file—or one missing the task portion—as proof that a custom task has no impact. Explicitly identify what the command rendered versus what behavior only happens during `update`.

## 14. When to Choose `CustomSqlChange` Over Plain SQL?

`CustomSqlChange` can be helpful when:
- Statements must be generated dynamically from the `Database` object/DBMS.
- A SQL generation rule must be reused across many changelogs.
- Java-level configuration validation is needed before generating statements.
- An internal abstraction with a stable contract is shared across multiple projects.

Plain SQL is usually simpler when there is only one clear statement. `CustomSqlChange` adds:
- Java classes and dependencies.
- Extension loading mechanisms.
- Unit/integration tests.
- Version compatibility overhead.
- Packaging pipelines for CLI and Spring Boot.
- Rollback implementation.
- Documentation and ownership.

If a custom class just returns a single fixed `RawSqlStatement`, consider using a standard change type or `sql` directly. Keep the abstraction only if reuse or DBMS-control benefits outweigh the overhead.

## 15. Parameter Validation and Intentional Failures

A custom change should reject invalid inputs before making any changes.

Parameter validation examples:
- `batchSize` must be greater than 0 and within bounds.
- Schema/table identifiers must belong to an allowlist.
- Files/resources must exist inside the artifact.
- Enum values must be within the supported set.
- DBMS/version must appear in the compatibility matrix.

Validation must not make network calls, mutate data, or cause side effects. It must return specific errors so reviewers know which parameter is invalid.

During execution, throw `CustomChangeException` with an actionable root cause. Never catch broad exceptions, log a WARN, and return normally—otherwise Liquibase may mark the changeset successful even though the work failed.

Error messages must avoid leaking passwords, tokens, personal data, or sensitive SQL literals. Include changeset identity and deployment ID in logs to correlate incidents.

## 16. Handling Different DBMS Engines

`CustomSqlChange` receives the `Database` object and can inspect DBMS metadata to generate appropriate statements. However, branching must be explicit and transparent.

Examples:
- PostgreSQL uses expression indexes.
- MySQL has different index syntax and limitations.
- SQL Server has filtered indexes and distinct identifier quoting.
- Oracle has distinct sequence/identity mechanisms and DDL behavior.

Do not build a "roughly similar" SQL string and send it to every engine. Instead:
1. Declare supported DBMS engines.
2. Generate explicit statements per engine.
3. Reject unsupported DBMS engines.
4. Run integration tests on every DBMS/version.
5. Compare final semantics, not just syntax.

If a standard change type already handles engine differences in Liquibase, avoid writing custom DBMS branches yourself.

## 17. Resources, Classpath, and Packaging

The custom change class must exist on the classpath of every process running Liquibase:
- Liquibase CLI.
- Spring Boot application if migrations run at startup.
- CI/CD migration container/job.
- Test runtime.
- Rollback or `update-sql` tooling.

A class present in the application JAR but missing from the CLI runner will prevent the pipeline from loading the custom change. Conversely, having the extension in the CLI while missing it from application runtime will fail if Spring Boot runs migrations itself.

Requirements:
- Pin the Liquibase version.
- Pin the extension version.
- Manage transitive dependencies.
- Build reproducible artifacts.
- Verify the actual runtime classpath.
- Never load classes or JARs dynamically from untrusted sources.
- Run tests against the packaged artifact, not only from the IDE.
- Maintain an upgrade procedure for extension APIs.

Never change the implementation of a custom change already referenced by historical changesets without evaluating checksums and semantics. Even if Java code changes while changelog text stays unchanged, execution behavior can shift without the changeset checksum reflecting the code edit. This is why extension versions must be pinned and artifact digests recorded.

## 18. Protecting Immutability and Checksums

Liquibase checksums reflect changeset contents according to algorithm/version, not a signature of the Java class or dependencies.

Therefore:
- Deployed changesets must remain immutable.
- Custom extensions need explicit versioning.
- Extension artifacts need cryptographic digests.
- Migration releases must pin dependencies.
- Never overwrite a JAR under the same version after release.
- Never use `clear-checksums` to mask implementation changes.
- Logs should record Liquibase and extension versions.
- Rollbacks must run with compatible artifacts/APIs.

A code change in a custom change can cause the same changeset to produce different SQL or side effects even though changelog text never changed. Extension version management is part of migration history management.

## 19. Designing Rollbacks for Data Transformations

For data migrations, rollback is often harder than DDL. Examples:
- Normalizing emails may discard original casing.
- Merging two columns into one may lose original field boundaries.
- Encrypting data requires retaining keys and algorithm versions.
- Deduplicating records may make it ambiguous which record to restore.
- State transitions may be updated further by the application post-migration.

Before writing a rollback, classify it:
1. **Reversible:** an exact inverse transformation exists.
2. **Reversible with retained source:** recoverable if original values are kept.
3. **Compensating:** individual operations cannot be literally inverted, but a business compensating action exists.
4. **Irreversible:** requires forward-fix or backup restore.

Do not equate rollback with compensation. Sending an email cannot be "unsent" via rollback; a published event may need a compensating event. `CustomTaskChange` should not perform such side effects during migrations without an independent coordination mechanism.

## 20. Testing Rollbacks Across Failure Points

Do not only test a single clean rollback after the changeset finishes. Test scenarios such as:
- Failure before any data changes.
- Failure between two batches.
- Failure after one statement succeeds.
- Failure while recording history.
- Connection loss mid-task.
- Process kill.
- Calling rollback twice.
- Rollback after the application has written new data.
- Rollback on every supported DBMS.

For DBMS engines with differing DDL transaction behavior, tests must reflect the real engine. Never rely on H2 to validate rollback behavior for PostgreSQL/MySQL/Oracle.

If a task executes multiple batches and commits per batch, the changeset transaction no longer covers the whole job. Store checkpoints and build resume/compensation logic; rollback must know which batches completed.

## 21. Testing `CustomSqlChange`

A test suite should include:
- Mock or simulated `Database` tests to verify DBMS branching where appropriate.
- Tests verifying `generateStatements` returns the expected count and statement contents.
- Parameter validation tests.
- Tests confirming unsupported DBMS engines are rejected.
- `update-sql` output tests.
- Integration tests executing against real DBMS engines.
- Rollback statement tests.
- State inspection after the second statement fails.
- Schema/data assertion tests.
- Packaging tests in CLI and Spring Boot.

Do not only assert SQL strings. Verify final database state: does the index exist with the right columns/expressions, does the constraint have the right semantics, and does rollback actually drop the intended object?

## 22. Testing `CustomTaskChange`

For task changes, test:
- Setup and parameter mapping.
- Pre-execution validation.
- Target record selection scope.
- Batch boundaries and checkpoints.
- Idempotency/retry behavior.
- Transaction behavior.
- Resource cleanup.
- Exception mapping.
- Rollback or compensation.
- Absence of out-of-scope side effects.
- Logs/metrics/progress reporting.
- Process interruption.
- DBMS/version compatibility.

Use database integration tests with representative data. For sensitive datasets, use synthetic or masked fixtures. Tests must assert row counts and contents, not merely that `execute` threw no exception.

## 23. Declaring Rollback and Verifying with Liquibase

After declaring the custom change, run version-appropriate verification commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase rollback-sql --tag=before-custom-change
~~~

Option names and rollback targets must match your CLI version and actual tags. `rollback-sql` renders planned rollback SQL; it does not execute the rollback.

For `CustomTaskChange`, Java rollback logic is not necessarily represented as SQL in `rollback-sql`. Test actual rollback execution on an isolated database. Do not approve a rollback solely from an SQL file if the task includes non-SQL Java logic.

After running `update` on a test database:
1. Read the logs.
2. Inspect `DATABASECHANGELOG`.
3. Verify schema and data.
4. Run rollback.
5. Verify post-rollback state.
6. Rebuild the database and re-run `update`.
7. Confirm the exact extension artifact/version used.

## 24. Selection Examples: Creating an Index or Normalizing Data?

**Scenario A — Creating an expression index:** need an index on `lower(email)` in PostgreSQL. This is DBMS-specific generated SQL with `DROP INDEX` as rollback. `CustomSqlChange` may fit if statement generation is reused across projects; a plain SQL changeset with a `dbms` filter may be even simpler.

**Scenario B — Normalizing a small set of data codes:** need to transform values using a deterministic Java algorithm, preserving an old/new mapping for recovery. `CustomTaskChange` can fit if the task is short, tightly scoped, has clear transaction/recovery handling, and is thoroughly tested.

**Scenario C — Backfilling tens of millions of records:** requires checkpoints, throttling, resume, and progress monitoring. A dedicated data job is usually better. Liquibase can manage pre/post-job schema changes and precondition checks.

**Scenario D — Adding a column:** use standard `addColumn`. No custom class needed.

## 25. Anti-patterns to Avoid

- Using `CustomTaskChange` for a simple SQL statement.
- Calling external HTTP/APIs during migration without compensation.
- Manually committing the Liquibase-managed connection.
- Catching exceptions and treating the task as successful.
- Building SQL from un-allowlisted parameters.
- Letting a task scan/update an entire table without batching or checkpoints.
- Skipping `CustomTaskRollback`/`CustomSqlRollback` while still claiming rollback support.
- Rolling back in a way that silently deletes newly created data.
- Changing extension implementation while keeping the old version/artifact identity.
- Testing only on H2.
- Checking only SQL preview without testing task behavior.
- Using `CustomSqlChange` for static SQL merely to add abstraction.
- Failing to package the extension into CLI/CI runtimes.
- Modifying old changesets to change custom change logic.
- Placing tasks with irreversible side effects into startup migrations.

## 26. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Custom class not found | Extension missing from classpath | Check CLI/Spring Boot/job dependencies |
| Unable to bind parameter | Missing setter or wrong name/type | Check changelog and bean properties |
| Validation not running as expected | Overrode wrong API/version signature | Verify against `CustomChange` contract |
| `update-sql` missing task effects | `CustomTaskChange` runs Java directly | Add code review, tests, and separate evidence |
| SQL preview differs from execution | Different DBMS/config/extension version | Pin and compare against manifest |
| Rollback not found | Missing rollback interface or misconfiguration | Implement rollback contract and test |
| Rollback runs but data is wrong | Transformation has no exact inverse | Retain source values or use forward recovery |
| Task runs too long | Data workload is too large | Move to a separate job with batching/checkpoints |
| Task re-executes | Retry or history not recorded | Check state and design idempotency |
| Partial DDL remains after failure | DBMS lacks atomic DDL rollback | Reconcile objects and inspect history |
| Works in CLI, fails in Spring Boot | Different classpath/versions | Test from real packaged artifacts and runtimes |
| Upgrading Liquibase breaks extension | API/Java compatibility changed | Pin versions and run a compatibility matrix |

When failures occur, preserve logs and database state before retrying. Never delete `DATABASECHANGELOG` rows or force-release locks to mask an unclear state.

## 27. Practical Exercise: Building a Custom Change with Rollback

**Context:** a system needs to normalize legacy customer codes to uppercase. The dataset is small, the transformation rule is deterministic, and original values must be preserved for recovery.

### Part A — Design

1. Define the scope of records to process.
2. Define conversion rules and exception cases.
3. Design storage for original values with foreign/link keys and release ID.
4. Select `CustomTaskChange` since deterministic Java logic is needed.
5. Select `CustomTaskRollback` to restore from original values.
6. Define the transaction boundary and record-count limits.

### Part B — Implementation

1. Create a class extending `AbstractCustomTaskChange`.
2. Declare parameters with setters and validation.
3. Execute only within the specified scope.
4. Save original values before updating.
5. Do not manually commit the transaction.
6. Throw `CustomChangeException` on errors.
7. Implement rollback restoring only records belonging to the corresponding release.
8. Return a clear confirmation message.

### Part C — Changelog and Testing

1. Declare `customChange` in a changeset.
2. Run `validate`.
3. Verify parameter mapping.
4. Run on a test database containing boundary data.
5. Inspect logs and `DATABASECHANGELOG`.
6. Execute rollback on a recoverable database.
7. Verify data matches original values exactly.
8. Simulate mid-run failure and retry per procedure.
9. Test on supported DBMS/versions.
10. Verify the extension is packaged in both CLI and CI jobs.

### Part D — Review Questions

1. If the task cannot store original values, is rollback still accurate?
2. If the application updates records post-migration, will rollback overwrite new data?
3. If the task stops mid-batch, how do you know which records were processed?
4. If the database does not support transactional DDL, how is post-failure state reconciled?
5. If `update-sql` cannot represent the task, what evidence will the pipeline archive?
6. When data grows to millions of rows, should it move to a dedicated job?

### Self-Check Questions

- What does `CustomTaskChange` do? **Executes Java logic directly inside the Liquibase process.**
- What does `CustomSqlChange` do? **Generates `SqlStatement` objects for Liquibase to execute.**
- Which is usually better suited for SQL preview? **`CustomSqlChange`**, because statements can be rendered; still verify with actual version/DBMS.
- Does Liquibase automatically infer rollback for arbitrary Java code? **No.** An explicit rollback contract or recovery plan is required.
- How do `CustomTaskRollback` and `CustomSqlRollback` differ? **One rolls back via a Java task; the other generates SQL rollback statements.**
- Why shouldn't you manually commit the connection? **Because it can break transaction boundaries and leave history/schema inconsistent.**
- Why must extensions be version-pinned? **Because Java code can change changeset behavior even when the changelog checksum stays identical.**
- When should a separate job be used? **For long backfills needing checkpoints, throttling, resume, or out-of-transaction side effects.**

## 28. Pre-Production Checklist for Custom Changes

**Selection**
- [ ] Reviewed standard change types and plain SQL first.
- [ ] Documented why `CustomTaskChange` or `CustomSqlChange` is necessary.
- [ ] Scope and side effects are documented.
- [ ] Not using a custom change merely to wrap a trivial operation.

**Implementation**
- [ ] Uses exact APIs of the pinned Liquibase version.
- [ ] Parameters have setters and validation.
- [ ] No side effects in constructor/setup/validation.
- [ ] No secrets or sensitive data logged.
- [ ] Does not manually commit/rollback the Liquibase-owned connection.
- [ ] Exceptions propagate to Liquibase on failure.
- [ ] Resources are closed according to ownership rules.
- [ ] Unsupported DBMS engines are explicitly rejected.

**Rollback**
- [ ] `CustomTaskChange` implements `CustomTaskRollback` if task reversal is required.
- [ ] `CustomSqlChange` implements `CustomSqlRollback` or an appropriate rollback block.
- [ ] Rollback is tested on a real database.
- [ ] Does not claim an inverse when data is unrecoverable.
- [ ] Has a forward-fix/restore plan when rollback is infeasible.
- [ ] Tested mid-run failures and retries.

**Testing and Release**
- [ ] Unit tests and parameter validation tests exist.
- [ ] Generated SQL/`update-sql` reviewed where applicable.
- [ ] Integration tests pass on target DBMS/versions.
- [ ] Tested fresh install and upgrade paths.
- [ ] Tested transactions, idempotency, and failure recovery.
- [ ] Extension is pinned and packaged in required CLI/CI/Spring Boot runtimes.
- [ ] Artifact digest and version are recorded.
- [ ] Deployed changesets remain immutable.
- [ ] Has an owner and operational documentation.

**Conclusion:** `CustomTaskChange` and `CustomSqlChange` extend Liquibase in two different directions. `CustomTaskChange` executes Java directly, requiring special care around side effects, transactions, idempotency, and evidence beyond SQL preview. `CustomSqlChange` generates statements for Liquibase to execute, fitting more naturally into SQL review workflows, though it still requires DBMS-specific SQL, testing, and accurate rollbacks. When you choose the right type, implement an honest rollback contract, pin extension versions, and test failure paths, custom changes can solve specialized needs while keeping migration history auditable and operable.
