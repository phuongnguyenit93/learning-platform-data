# Writing a Custom Precondition and Handling Errors

In the **Extensions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, preconditions allow Liquibase to verify conditions before executing a changeset. Built-in preconditions such as `tableExists`, `columnExists`, `dbms`, `runningAs`, and `sqlCheck` cover most needs. However, there are business-dependent rules or system-specific structures that standard conditions cannot express cleanly. In those cases, you can write a **custom precondition** in Java and package it with your Liquibase extension or runtime.

A custom precondition must answer a concrete question about the current database state—for instance, whether a configuration table holds a marker record for a data migration batch, whether a schema has reached a minimum version, or whether a specialized set of metadata conditions is satisfied. The outcome must clearly distinguish two cases: **the condition was checked and not satisfied**, versus **the check itself could not be executed**. The first is a precondition failure; the second is a precondition error. Distinguishing them properly helps the team choose whether to halt, skip, or warn appropriately, preventing migrations from running on an unready database.

This lesson covers when to use a custom precondition, the Java API, passing parameters from changelogs, distinguishing failure from error, `onFail`/`onError` policies, testing and packaging the class, and common pitfalls. The objective of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** is managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A custom precondition extends Liquibase's verification capabilities while preserving reviewable, repeatable, and auditable migrations.

## 1. When Do You Need a Custom Precondition?

Preconditions are checks evaluated before Liquibase executes a changeset or proceeds through a changelog. They validate assumptions about the database: a table already exists, a column does not exist yet, the target DBMS matches, or data is already in an appropriate state.

Liquibase includes many built-in preconditions:

| Precondition | Purpose |
|---|---|
| **dbms** | Restrict a changeset by DBMS type |
| **runningAs** | Verify the connected database user |
| **tableExists** | Check whether a table exists |
| **columnExists** | Check whether a column exists |
| **indexExists** | Check whether an index exists |
| **sequenceExists** | Check whether a sequence exists |
| **foreignKeyConstraintExists** | Check a foreign key constraint |
| **primaryKeyExists** | Check a primary key |
| **uniqueConstraintExists** | Check a unique constraint |
| **viewExists** | Check a view |
| **changeSetExecuted** | Verify another changeset already ran |
| **changeLogPropertyDefined** | Check a changelog property |
| **sqlCheck** | Run a query and compare the result against an expected value |
| **customPrecondition** | Invoke a team-implemented Java class |

Before writing custom code, check whether built-in preconditions or `sqlCheck` can express the rule. A custom precondition increases the number of components that must be built, tested, versioned, and deployed alongside Liquibase. Never create a Java class solely to check a table or column that Liquibase already supports natively.

A custom precondition is appropriate when the check involves multi-step logic, requires calling metadata APIs, enforces domain-specific rules, or needs a complex check reused across multiple changelogs.

### 1.1. Examples of Rules That May Warrant an Extension

- Confirming a migration marker table holds a record for a specific backfill batch.
- Checking that a group of tables shares an internally managed schema version.
- Inspecting DBMS-specific metadata or object types.
- Verifying data has been normalized per business rules prior to adding a constraint.
- Checking a specialized database setting not exposed by standard preconditions.
- Checking the state of a database extension or feature before using it in a changeset.

Do not use a custom precondition to replace database constraints, foreign keys, unique constraints, or validation across all writers. A precondition only evaluates right before migration time. After the check passes, the application or another process can still modify data.

## 2. Distinguishing Precondition Failure from Precondition Error

This is the most critical distinction when implementing a custom precondition.

**Failure** means the check ran successfully and concluded the condition is not satisfied. For example, the query executed, but the required marker was not found.

**Error** means Liquibase could not complete evaluating the check. For example, it could not connect to the database, the query threw an error, configuration parameters were invalid, or the custom class failed to read necessary metadata.

| Outcome | Meaning | Example |
|---|---|---|
| **Pass** | Condition is satisfied | Backfill marker was found |
| **Failed** | Checked and condition is false | Required marker is missing |
| **Error** | Condition could not be determined | Connection timeout, SQL exception, missing parameter |

Never convert every exception into a failure. If the database times out, the custom precondition cannot conclude that the marker does not exist; it only knows the check failed technically. Misclassification can cause a pipeline using `MARK_RAN` or `WARN` to proceed on an unverified state.

A practical rule:

- Business/target condition not met: throw `CustomPreconditionFailedException`.
- Cannot execute the check: throw `CustomPreconditionErrorException`.
- Condition met: return normally from `check`.

Error messages should state the condition name and enough context to investigate, without containing passwords, tokens, personal data, or full connection strings.

## 3. Java API for Custom Preconditions

Liquibase provides the **`liquibase.precondition.CustomPrecondition`** interface for implementing custom checks. The class typically needs to:

- Implement `CustomPrecondition`.
- Provide a public no-arg constructor so Liquibase can instantiate it.
- Expose public JavaBean property setters for configuration parameters.
- Implement the `check` method accepting a `Database` object.
- Throw the right exception type to separate failure from error.
- Be present on the Liquibase runtime classpath.

Class skeleton:

~~~java
package com.example.database.liquibase;

import liquibase.database.Database;
import liquibase.exception.CustomPreconditionErrorException;
import liquibase.exception.CustomPreconditionFailedException;
import liquibase.precondition.CustomPrecondition;

public class RequiredMigrationMarker implements CustomPrecondition {

    private String schemaName;
    private String tableName;
    private String markerKey;

    public RequiredMigrationMarker() {
        // Liquibase instantiates the class via its no-arg constructor.
    }

    public void setSchemaName(String schemaName) {
        this.schemaName = schemaName;
    }

    public void setTableName(String tableName) {
        this.tableName = tableName;
    }

    public void setMarkerKey(String markerKey) {
        this.markerKey = markerKey;
    }

    @Override
    public void check(Database database)
            throws CustomPreconditionFailedException,
                   CustomPreconditionErrorException {
        // Validate parameters, query the database, and classify the result.
    }
}
~~~

The package names of the two exceptions and interface above belong to the Liquibase API. When building the extension, declare a Liquibase API/core dependency compatible with the target runtime. Do not bundle a separate Liquibase core inside the extension if the application or CLI already provides the library, as classloader conflicts may occur.

### 3.1. Role of the `Database` Object

The `Database` object passed by Liquibase represents the database executing the changelog. It can be used to obtain:

- Database product name and version.
- Default catalog/schema.
- The Liquibase-managed connection.
- Table/column identifier escaping rules.
- DBMS capability information.

Prefer Liquibase APIs or JDBC metadata rather than hardcoding assumptions about schema names, identifier casing, or dialect. A custom precondition executing direct SQL must account for differences across PostgreSQL, MySQL, Oracle, SQL Server, and other engines if the extension claims multi-engine support.

### 3.2. Do Not Manage Connections Arbitrarily

Liquibase owns the migration connection lifecycle. A custom precondition should use the connection provided via `Database`, not open a second connection via `DriverManager` with separate URLs/credentials. Opening a separate connection can:

- Target the wrong database or schema.
- Bypass Liquibase TLS/configuration settings.
- Operate outside the current transaction/session.
- Leak connections if not closed properly.
- Introduce unexpected access permissions.

If you must use JDBC APIs directly, obtain the current connection from `Database` and close any `Statement`/`ResultSet` created by the custom precondition. Never close the primary connection managed by Liquibase.

## 4. Example: Checking a Migration Marker via JDBC

Suppose the system has a table `APP_MIGRATION_MARKER` with column `MARKER_KEY`. A data backfill step must be completed by a separate job and write a marker before Liquibase adds a `NOT NULL` constraint.

Desired condition: a marker with value `CUSTOMER_REGION_BACKFILL_V2` must exist. If not found, the changeset must halt. If the query cannot be executed, that is an error.

The Java example below illustrates using `PreparedStatement` to bind the marker value. Table and column names are fixed in sample code to avoid interpolating arbitrary identifiers from input:

~~~java
package com.example.database.liquibase;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import liquibase.database.Database;
import liquibase.database.jvm.JdbcConnection;
import liquibase.exception.CustomPreconditionErrorException;
import liquibase.exception.CustomPreconditionFailedException;
import liquibase.precondition.CustomPrecondition;

public class RequiredMigrationMarker implements CustomPrecondition {

    private String markerKey;

    public RequiredMigrationMarker() {
    }

    public void setMarkerKey(String markerKey) {
        this.markerKey = markerKey;
    }

    @Override
    public void check(Database database)
            throws CustomPreconditionFailedException,
                   CustomPreconditionErrorException {

        if (markerKey == null || markerKey.trim().isEmpty()) {
            throw new CustomPreconditionErrorException(
                "RequiredMigrationMarker: markerKey is required"
            );
        }

        String sql =
            "SELECT 1 FROM APP_MIGRATION_MARKER " +
            "WHERE MARKER_KEY = ?";

        try {
            JdbcConnection liquibaseConnection =
                (JdbcConnection) database.getConnection();

            Connection jdbc = liquibaseConnection.getUnderlyingConnection();

            try (PreparedStatement statement = jdbc.prepareStatement(sql)) {
                statement.setString(1, markerKey);
                statement.setMaxRows(1);

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        throw new CustomPreconditionFailedException(
                            "Required migration marker was not found: " + markerKey
                        );
                    }
                }
            }
        } catch (CustomPreconditionFailedException e) {
            throw e;
        } catch (Exception e) {
            throw new CustomPreconditionErrorException(
                "Could not verify migration marker using the Liquibase connection",
                e
            );
        }
    }
}
~~~

This example targets a JDBC-backed database and a fixed marker table name. In production projects, verify identifier casing, default schema, and DBMS identifier quoting rules. If the table lives in a dedicated schema, extend the class to accept `schemaName`, validate identifiers, and apply Liquibase/DBMS escaping rules. Never concatenate marker values or untrusted input into SQL; use `PreparedStatement` for values.

### 4.1. Why Do Markers Work Well with Preconditions?

A marker represents the outcome of an external data task, such as a batch backfill. Liquibase does not need to infer job completion via an expensive count query over huge tables; it checks a milestone recorded after the job successfully verified its work.

However, a marker is only trustworthy if the marker-writing process is controlled:

- The job writes the marker only after all batches finish.
- The job verifies row counts and data invariants before writing.
- The marker is tied to the exact backfill version/run.
- Regular application accounts cannot write markers unnecessarily.
- Operational audit evidence exists for marker creation.

Never let a generic marker like `BACKFILL_DONE` represent multiple different migrations.

## 5. Declaring a Custom Precondition in a YAML Changelog

A custom precondition is invoked by `className` and parameters matching JavaBean setters.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-030-add-region-constraint"
      author: "platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - customPrecondition:
            className: com.example.database.liquibase.RequiredMigrationMarker
            param:
              - name: markerKey
                value: CUSTOMER_REGION_BACKFILL_V2
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: region
            columnDataType: VARCHAR(40)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: region
            columnDataType: VARCHAR(40)
~~~

When the changeset runs:

1. Liquibase instantiates the specified class.
2. Liquibase sets the `markerKey` parameter via its setter.
3. Liquibase calls `check` with the current `Database`.
4. If the marker exists, the precondition passes and the changeset can run.
5. If the marker does not exist, the custom class throws `CustomPreconditionFailedException`.
6. If the query cannot execute, the custom class throws `CustomPreconditionErrorException`.
7. Liquibase applies `onFail` or `onError` per the configured scope.

The class name must be fully qualified and present on the Liquibase runtime classpath. YAML must follow the `param` list structure expected by your Liquibase parser/version. Run `validate` and integration tests using the exact pinned runtime.

### 5.1. JavaBean Parameters

Every parameter declared in YAML must have a matching setter:

~~~yaml
param:
  - name: markerKey
    value: CUSTOMER_REGION_BACKFILL_V2
  - name: schemaName
    value: app
~~~

Corresponding setters:

~~~java
public void setMarkerKey(String markerKey) {
    this.markerKey = markerKey;
}

public void setSchemaName(String schemaName) {
    this.schemaName = schemaName;
}
~~~

Do not rely on parameterized constructors or private fields without setters if Liquibase's instantiation mechanism requires JavaBean properties. Verify spelling, data types, and default values. If a required parameter is missing, throw `CustomPreconditionErrorException` with a clear message because Liquibase cannot perform a valid check.

### 5.2. Avoid Sensitive Parameters in Changelogs

Custom precondition parameters are stored in changelog source files and may appear in logs. Pass only non-sensitive metadata such as marker keys, schema names, or check thresholds. Never pass passwords, tokens, private keys, or secret data via `param`.

## 6. Choosing `onFail` and `onError` Correctly

Liquibase provides handling policies when a precondition fails or errors. These two attributes have distinct meanings:

- **`onFail`** handles the case where the condition was evaluated and did not pass.
- **`onError`** handles the case where evaluating the condition could not be completed.

Common values:

| Value | Behavior |
|---|---|
| **HALT** | Stops the update process and reports an error |
| **CONTINUE** | Skips the current changeset and continues processing; the changeset is not marked as executed and may be re-evaluated on the next update |
| **MARK_RAN** | Marks the changeset as already executed without running it |
| **WARN** | Logs a warning and continues through the deployment flow |

`CONTINUE` and `MARK_RAN` are changeset-scope options; do not use them as changelog-level policies if your Liquibase version does not support them there. At changelog scope, typically choose `HALT` or `WARN`. Always verify rules for your Liquibase version.

### 6.1. When to Choose `HALT`?

Use `HALT` when the condition is mandatory for migration safety:

- Backfill is incomplete.
- Required table or column is missing.
- Connected to the wrong DBMS/schema.
- NULL values still exist before adding `NOT NULL`.
- Current account violates deployment policy.
- State could not be verified.

This is typically the safest option for custom preconditions verifying data readiness before breaking changes.

### 6.2. When to Choose `CONTINUE`?

`CONTINUE` fits when a changeset can wait for an external condition and be retried on a subsequent deployment. For example, an optional migration that runs only once a feature has been enabled.

Note that a skipped changeset does not automatically become completed. The pipeline must recognize that part of the migration remains pending and not report full release readiness if the application requires that changeset.

### 6.3. When to Choose `MARK_RAN`?

`MARK_RAN` should only be used when failure proves the exact effect the changeset intends to create already exists and the changeset can safely be considered applied.

For example, a baseline workflow might need to record a pre-existing state. However, checking only "a table with this name exists" and setting `MARK_RAN` can mask a broken schema: the table exists, but lacks columns, has wrong types, or lacks constraints.

If the condition failed because the migration has not occurred yet, `MARK_RAN` will cause Liquibase to record the changeset in `DATABASECHANGELOG` even though the change never happened. History and actual schema then diverge. Before choosing `MARK_RAN`, verify the full target state with evidence and review.

### 6.4. When to Choose `WARN`?

`WARN` is meant for advisory checks, not mandatory safety gates. Because the pipeline continues, do not use `WARN` for missing data, wrong schemas, or connection errors that the changeset depends on.

If a custom precondition encounters an unverifiable state due to a database timeout, `WARN` could let the changeset execute anyway. That behavior is usually dangerous. Classify failures vs. errors properly and use `HALT` when there is no safe basis to proceed.

## 7. Exception Handling Inside a Custom Precondition

A clean custom precondition follows a simple control flow:

1. Validate input parameters.
2. Acquire the connection from the `Database` passed by Liquibase.
3. Perform a read-only check.
4. If the condition is false, throw `CustomPreconditionFailedException`.
5. If a technical error occurs, throw `CustomPreconditionErrorException` preserving the cause.
6. If satisfied, return normally.

Classification example:

~~~java
if (markerKey == null || markerKey.trim().isEmpty()) {
    throw new CustomPreconditionErrorException(
        "markerKey must be configured"
    );
}

try {
    boolean markerExists = queryMarker(markerKey);

    if (!markerExists) {
        throw new CustomPreconditionFailedException(
            "Required migration marker is missing"
        );
    }
} catch (CustomPreconditionFailedException e) {
    throw e;
} catch (Exception e) {
    throw new CustomPreconditionErrorException(
        "Unable to evaluate migration marker",
        e
    );
}
~~~

This snippet demonstrates flow control; `queryMarker` must use the Liquibase-managed connection and close JDBC resources it creates.

Never catch all exceptions and return `false`. Doing so turns network outages, SQL syntax errors, and permission denials into business failures. The pipeline could then apply `onFail` even though the check never actually ran.

### 7.1. Preserve the Root Cause

When throwing `CustomPreconditionErrorException`, pass the `cause` when supported by your API version's constructor. This preserves the stack trace and helps distinguish:

- Connection refused/timeout.
- Authentication failed.
- SQL syntax/permission error.
- Class cast or API mismatch.
- Data conversion error.
- Metadata not provided by the DBMS.

Operator-facing messages should include the precondition name and check step, without printing passwords or URLs containing secrets.

### 7.2. Do Not Use Generic Exceptions for Normal Branches

A failure is an expected check result, represented by `CustomPreconditionFailedException`. An error is a problem executing the check. Do not throw a generic `RuntimeException` for every outcome when the API supports explicit classification.

## 8. Changelog-Scope vs. Changeset-Scope Preconditions

Preconditions can be applied at two scopes:

- **Changelog-level**: overall conditions checked before Liquibase processes changesets in the changelog.
- **Changeset-level**: conditions specific to a single changeset.

Changelog-level suits foundational requirements such as DBMS, schema, or environment demanded by the entire changelog. Changeset-level suits localized conditions like a backfill marker or a table/column needed by one migration.

Changelog-level example:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql
  - changeSet:
      id: "BASE-001"
      author: "platform"
      changes:
        - createTable:
            tableName: migration_audit
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Changeset-level example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "DATA-024"
      author: "platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - customPrecondition:
            className: com.example.database.liquibase.RequiredMigrationMarker
            param:
              - name: markerKey
                value: CUSTOMER_REGION_BACKFILL_V2
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: region
            columnDataType: VARCHAR(40)
~~~

Do not place a condition relevant to a single changeset at changelog scope if it would halt unrelated changesets. Conversely, mandatory foundational checks should live at an explicit scope so new changesets cannot omit them.

## 9. Combining Custom Preconditions with Built-in Conditions

A custom precondition does not have to replace built-in preconditions. Combine them for clarity:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "DATA-025"
      author: "platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - tableExists:
            schemaName: app
            tableName: APP_MIGRATION_MARKER
        - customPrecondition:
            className: com.example.database.liquibase.RequiredMigrationMarker
            param:
              - name: markerKey
                value: CUSTOMER_REGION_BACKFILL_V2
      changes:
        - addNotNullConstraint:
            schemaName: app
            tableName: customer
            columnName: region
            columnDataType: VARCHAR(40)
~~~

Conditions inside `preConditions` are combined using `AND` logic by default unless another logic container is specified. If `OR`/`NOT` is required, use the appropriate container syntax and verify grouping carefully. Do not build an oversized custom class just to replicate `dbms`, `tableExists`, or `columnExists`.

Placing `tableExists` before `customPrecondition` can produce clearer error messages, though the custom class should still handle cases where the table disappears between checks or the schema differs from expectations.

## 10. Designing Safe and Efficient Custom Preconditions

Custom preconditions run during migrations, often with elevated database privileges. Therefore, design them as high-reliability deployment components.

### 10.1. Read-Only, No Side Effects

Preconditions should only observe database state. Never execute:

- `CREATE`/`ALTER`/`DROP`.
- `INSERT`/`UPDATE`/`DELETE`.
- Stored procedures with side effects.
- Writing markers or altering migration state.
- Persistent session setting changes.
- Calls to external services that mutate data.

If a check needs to create or modify data, that belongs in a change or operational step, not a precondition. Side effects inside preconditions occur before the changeset runs without being recorded as an independent changeset, complicating rollback and auditing.

### 10.2. Small, Bounded Queries

Do not run `COUNT(*)` over a huge table when you only need to know whether at least one matching row exists. Use an `EXISTS` or `SELECT 1` query with an engine-appropriate row limit. Ensure filtered columns are indexed if needed.

A precondition scanning millions of rows on every Liquibase update can slow startup, prolong locks, and spike database load. Measure real execution time against production-scale data.

### 10.3. Avoiding SQL Injection and Identifier Bugs

- Use `PreparedStatement` for values.
- Never concatenate inputs into `WHERE` clauses.
- Identifiers like schema/table/column cannot be bound via JDBC placeholders; validate against an allowlist and quote per DBMS.
- Never accept arbitrary SQL from changelogs without strict review controls.
- Never log secret values from inspected records.

If the class supports multiple DBMS engines, use `Database.escapeTableName`/`escapeColumnName` or appropriate metadata instead of manually concatenating quote characters.

### 10.4. Nulls, Data Types, and Collation

YAML parameters are often passed as strings. Explicitly parse numbers, booleans, dates, or enums; validate null/empty values and valid ranges. Do not rely on casual string comparisons when databases differ in collation/case sensitivity.

For example, a marker key may be case-sensitive in one DBMS and case-insensitive in another. If it acts as an identifier, define a canonical format and test on every supported engine.

## 11. Correctness Under Concurrency

A precondition inspects a point in time. After it passes, another application instance or job can still modify data before the changeset runs. This is a check-then-act race condition.

Example:

1. Custom precondition confirms no `customer` rows have `region IS NULL`.
2. An older writer inserts a `customer` row with `region = NULL`.
3. Liquibase executes `addNotNullConstraint`.
4. The DDL fails because a new row violates the constraint.

Liquibase's `DATABASECHANGELOGLOCK` prevents multiple Liquibase processes from updating the changelog table concurrently via locking. It does not lock application writers or block data changes outside Liquibase.

Ways to mitigate this risk:

- Deploy application code that stops producing violating data before the migration.
- Use DBMS-appropriate database constraints/transactions/locks.
- Run backfill and verification close to the migration window.
- Use expand-contract migrations.
- Pause writers or enable maintenance mode if necessary.
- Keep database constraints as the final line of defense.

Do not treat a precondition as a synchronization lock. If correctness requires state not to change between check and DDL, enforce synchronization at the database or deployment orchestration level.

## 12. Packaging a Custom Precondition as a Liquibase Extension

Because a custom precondition is a Java class, it must be on Liquibase's runtime classpath. You can package the class in an extension JAR.

Illustrative project layout:

~~~text
liquibase-custom-preconditions/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/database/liquibase/
                └── RequiredMigrationMarker.java
~~~

Declare the Liquibase API/core dependency with the appropriate scope. If loaded by the Liquibase CLI, place the JAR in `classpath`/`lib` as supported by the CLI distribution. If running inside Spring Boot, include the extension JAR on the application's runtime classpath.

### 12.1. Version Compatibility

A custom class compiled against one Liquibase version and executed on another can encounter:

- `NoSuchMethodError`.
- `NoClassDefFoundError`.
- `ClassCastException`.
- Package/API changes.
- Parser or reflection behavior differences.

Pin the API version the extension compiles against and test with the actual Liquibase runtime. Never bundle two copies of Liquibase core side-by-side where a classloader could load the wrong one.

### 12.2. Extension Discovery and `className`

With `customPrecondition` declaring `className`, Liquibase loads the class by its fully qualified name. Therefore:

- The class must be `public` and have a no-arg constructor.
- The class must implement the exact Liquibase runtime interface.
- All dependencies of the class must be present.
- The class name in YAML must match package and casing exactly.
- Setters must be `public` and match `param` names.
- The class must be packaged in the executed artifact, not merely present in a source module.

If using other Liquibase extension mechanisms, verify their discovery/service registration rules. Never assume every custom class is auto-discovered just because a JAR exists in the repository.

## 13. Testing Custom Preconditions

A custom precondition should be tested across three layers:

| Test Layer | Objective |
|---|---|
| Unit tests | Validate parameters and pass/fail/error classification logic |
| Integration tests | Execute against a real database or container matching the DBMS |
| Packaging tests | Verify the class and dependencies exist in the runtime artifact |

### 13.1. Unit Tests

Verify:

- Missing `markerKey` produces an error.
- Valid `markerKey` with existing marker passes.
- Missing marker produces a failure.
- `SQLException` maps to an error and preserves its cause.
- Messages do not contain credentials.
- The Liquibase-provided connection is not closed.

If mocking `Database`/`Connection`, only treat it as unit logic coverage; mocks do not replace integration tests against a real DBMS.

### 13.2. Integration Tests with Testcontainers

Use a container matching the production DBMS:

1. Initialize an empty database.
2. Create the marker table using a fixture or setup changeset.
3. Run the changeset with the custom precondition when the marker exists.
4. Verify the changeset executed and `DATABASECHANGELOG` recorded it.
5. Delete the marker in the test database.
6. Run in a fresh database or reset state; confirm `HALT`/`CONTINUE`/`MARK_RAN` behaves as configured.
7. Simulate a connection or permission error to verify `onError`.
8. Verify the custom class is loaded from the built artifact, not only the IDE classpath.

Do not reuse a database already marked `MARK_RAN` to test the failure branch; Liquibase may skip the changeset because it is already recorded in `DATABASECHANGELOG`. Spin up a fresh database or reset test state in a controlled manner.

### 13.3. Testing Multiple Liquibase Versions

If the extension supports multiple Liquibase versions, run a test matrix covering all supported versions. If it only supports a narrow range, document that range clearly in docs and artifact manifests. Never claim broad compatibility after testing only a single version.

## 14. Diagnosing Custom Precondition Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Class not found | Custom precondition JAR missing from runtime classpath | Check CLI `lib` or Spring Boot runtime dependencies |
| Could not instantiate class | Class not public, missing no-arg constructor, or constructor threw an error | Fix constructor and inspect class loading |
| Property/parameter not found | `param` name does not match setter | Match YAML `param` names to JavaBean setters |
| `NoSuchMethodError` | Extension and Liquibase runtime incompatible | Pin and verify versions |
| `ClassCastException` | Two copies of Liquibase API/core loaded or non-`JdbcConnection` connection | Inspect dependency tree and `DatabaseConnection` type |
| Always fails | Wrong query logic, schema, or marker key | Check test data, default schema, and query |
| Always errors | SQL exception, missing privileges, or connection error | Read redacted root cause |
| Migration proceeds despite failed condition | `onFail=WARN` or unsuitable policy | Use `HALT` for mandatory conditions |
| Changeset marked ran without changing schema | `onFail`/`onError=MARK_RAN` | Inspect `DATABASECHANGELOG` and actual state; plan remediation |
| Precondition takes too long | Large table scan or missing index | Optimize query, limit rows, benchmark on representative data |
| Works in IDE, fails in CLI | Extension only on application classpath | Package JAR into CLI runtime |
| Works locally, fails in container | Image missing extension or wrong mount/classpath | Inspect artifacts inside the container |

### 14.1. Investigation Order

1. Identify the changeset and custom class invoked.
2. Check `className` in YAML.
3. Verify the JAR is on the exact runtime's classpath.
4. Confirm Liquibase API/runtime version compatibility.
5. Inspect constructor and setters.
6. Read the root exception to separate failure from error.
7. Check schemas, privileges, and data the query depends on.
8. Inspect `onFail`/`onError` at the right scope.
9. Check `DATABASECHANGELOG` if the changeset was marked `MARK_RAN`.
10. Re-run in a clean test database matching the exact DBMS.

Never delete `DATABASECHANGELOG` rows to force a re-run before understanding the schema state. If a changeset was wrongly marked `MARK_RAN`, evaluate a reviewed plan to reconcile history with actual schema.

## 15. Integrating with Spring Boot and CI/CD

When using a custom precondition in a Spring Boot application:

- Package the extension JAR as a runtime dependency.
- Ensure Liquibase auto-configuration loads the intended datasource.
- Keep changelogs and extension classes in the same release version.
- Use a migration account with required privileges.
- Run Hibernate `validate` after migrations complete if using JPA.
- Check startup logs to confirm the class loaded.

When using a standalone migration job:

- Package the CLI, extension JAR, JDBC driver, and changelogs in the same artifact.
- Pin the Liquibase version.
- Run `validate` and integration tests using that exact artifact.
- Inject runtime secrets via a secret manager.
- Fail the pipeline if a custom precondition errors or fails under `HALT`.
- Archive redacted logs, artifact digests, and changeset history.
- Never use `WARN` to downgrade mandatory gates into advisory checks.

### 15.1. Separating Build and Deploy

CI builds the extension and migration artifact once. CD promotes the exact same artifact across development, staging, and production. Do not recompile custom classes per environment or download a different extension version at deploy time.

The manifest should record:

- Artifact version and digest.
- Source commit.
- Liquibase version.
- Java runtime.
- Custom extension version.
- JDBC driver version.
- Tested DBMS/version.
- Master changelog path.
- Unit/integration/packaging test results.

Credentials, private keys, and URLs containing passwords must not appear in the manifest.

## 16. Anti-patterns to Avoid

**Using a custom precondition for something a built-in precondition handles**: adds code and dependencies without adding control.

**Putting DDL/DML inside a precondition**: creates side effects outside changesets, complicating auditing and rollback.

**Swallowing all exceptions and returning `false`**: turns connection errors into business failures, triggering `onFail` incorrectly.

**Using `WARN` for mandatory conditions**: lets the pipeline continue despite an unsafe database state.

**Using `MARK_RAN` to bypass errors**: `DATABASECHANGELOG` may record the changeset as run while the schema has not reached the target state.

**Scanning an entire table on every update**: lengthens Liquibase lock duration and increases database load.

**Concatenating input directly into SQL**: introduces SQL injection risk or identifier quoting errors.

**Opening a separate connection with hardcoded credentials**: bypasses Liquibase's configured datasource, TLS, and permissions.

**Not pinning the Liquibase API**: extensions can break when the runtime upgrades.

**Testing only in the IDE**: CLI, JAR, or container runtimes may lack the custom class.

**Relying on preconditions instead of constraints**: data can change after the check; the database still needs durable constraints.

## 17. Practical Exercise: Blocking a Constraint Until Backfill Completes

**Context:** Table `customer` has a nullable `region` column. A job has been backfilling data. Before adding `NOT NULL`, Liquibase must confirm that marker `CUSTOMER_REGION_BACKFILL_V2` exists.

### Step 1 — Prepare the Marker Table

Create the marker table via a versioned changeset with appropriate permissions. The backfill job writes the marker only after verifying all data.

### Step 2 — Write the Custom Precondition

Create class `RequiredMigrationMarker` with parameter `markerKey`. The class uses the Liquibase-provided connection and a `PreparedStatement` to locate the marker. If missing, throw `CustomPreconditionFailedException`; if the query fails, throw `CustomPreconditionErrorException`.

### Step 3 — Declare in the Changelog

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "CUSTOMER-042-region-not-null"
      author: "platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - customPrecondition:
            className: com.example.database.liquibase.RequiredMigrationMarker
            param:
              - name: markerKey
                value: CUSTOMER_REGION_BACKFILL_V2
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: region
            columnDataType: VARCHAR(40)
~~~

### Step 4 — Test the Pass Branch

- Run the backfill job on a test database.
- Verify no `customer` rows remain with `region IS NULL`.
- Write the marker.
- Run Liquibase `update`.
- Verify the constraint is created and the changeset appears in `DATABASECHANGELOG`.

### Step 5 — Test the Failure Branch

- Create a fresh test database.
- Do not write the marker.
- Run Liquibase `update`.
- Confirm the changeset halts per `HALT`.
- Confirm the changeset is not recorded as executed.
- Write a valid marker and re-run to confirm the migration proceeds.

### Step 6 — Test the Error Branch

- Use a test database lacking read permission on the marker table or simulate an unavailable connection.
- Confirm the custom class classifies it as an error.
- Confirm `onError=HALT` stops the migration.
- Restore permissions/connectivity and re-run.

### Step 7 — Verify Packaging

- Build the extension JAR.
- Add the JAR to the Spring Boot runtime or Liquibase CLI classpath.
- Run tests using the built artifact.
- Verify `className` loads inside the container/CI environment.
- Record version, digest, and test results.

### Step 8 — Evaluate Race Conditions

Identify which writers could continue inserting `region = NULL` after the precondition passes. If any such writer remains, deploy backward-compatible writers, pause writers, or use proper synchronization before adding the constraint. A marker alone cannot prevent new violating rows from arriving.

## 18. Custom Precondition Review Checklist

Before releasing a custom precondition:

- Confirmed no built-in precondition or `sqlCheck` satisfies the need?
- Is the check rule clearly specified and verifiable?
- Are failure and error properly distinguished?
- Does the class implement the exact `CustomPrecondition` API for the Liquibase version?
- Does it have a no-arg constructor and setters for all parameters?
- Are parameters validated, with sensible defaults or clear error messages?
- Is the custom class strictly read-only with no side effects?
- Does it use the Liquibase-provided connection?
- Is `PreparedStatement` used for query values?
- Are identifiers validated/escaped per DBMS?
- Are queries bounded without unnecessary large table scans?
- Were schema, catalog, case sensitivity, and DBMS dialect considered?
- Do `onFail`/`onError` match how mandatory the condition is?
- Is `MARK_RAN` used only when equivalent target state is proven?
- Is `WARN` never used to bypass safety checks?
- Do exceptions preserve root causes without leaking secrets?
- Are the extension JAR and Liquibase runtime version-pinned?
- Is the class on the CLI/Spring Boot/container runtime classpath?
- Are there unit tests for pass/failure/error?
- Are there integration tests on a representative DBMS?
- Are there packaging tests using the real artifact?
- Have race conditions between precondition checks and data mutations been evaluated?
- Do database constraints still protect invariants post-migration?
- Are logs, artifacts, and deployment records sufficient for investigation?

**Conclusion:** Custom preconditions extend Liquibase for specialized rules that built-in preconditions cannot express. Implement them via `CustomPrecondition`, pass parameters via JavaBean setters, reuse the current Liquibase-provided connection, and keep checks strictly read-only. Separate failure from error so `onFail`/`onError` behave accurately; use `HALT` for mandatory checks and treat `MARK_RAN` and `WARN` cautiously. Package the class with the runtime, pin versions, test pass/failure/error on a real DBMS, and evaluate race conditions before running DDL. When designed as part of a versioned migration artifact, custom preconditions verify assumptions transparently, keep changeset history consistent, and make deployment pipelines safer.
