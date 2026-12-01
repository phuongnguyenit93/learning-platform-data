# Boundaries of Responsibility Between Liquibase, JDBC, and the DBMS

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is controlled management of schema and data changes: describing changes via changelogs, tracking deployed changesets, validating conditions before execution, handling checksums, and coordinating deployments across environments. To design safe migrations, you must clearly understand the three components involved in an update: **Liquibase orchestrates the migration**, **JDBC provides the Java communication channel**, and **the database management system (DBMS) actually executes SQL and manages data**.

The three components work closely together without replacing each other's responsibilities. Liquibase is not a database engine; JDBC is not a universal SQL translator across all DBMSs; and the DBMS does not understand the business intent of a changeset in a changelog on its own.

## 1. The Big Picture

A typical flow works as follows:

- Liquibase reads the changelog, determines which changesets need to run, and selects the change representation appropriate for the target DBMS.
- Liquibase uses JDBC to obtain a connection, read metadata, send statements, and receive results.
- The JDBC driver translates JDBC calls into protocol messages the DBMS understands, and returns results and errors back to the application.
- The DBMS parses, checks permissions, plans, and executes statements; it manages transactions, locks, constraints, indexes, data, and storage.
- Liquibase records deployment state in the database's history tables after a changeset is successfully processed according to the run's mechanism.

```mermaid
flowchart LR
    A["Changelog and configuration"] --> B["Liquibase"]
    B --> C["JDBC API"]
    C --> D["JDBC Driver"]
    D --> E["DBMS"]
    E --> D
    D --> C
    C --> B
    B --> F["DATABASECHANGELOG"]
    B --> G["DATABASECHANGELOGLOCK"]
    E --> H["Schema, data, transactions, and constraints"]
```

In a typical JDBC setup, Liquibase is the orchestrator and request generator; JDBC is the transport channel; the DBMS decides whether a statement is valid and can execute. An error at any layer can fail the migration, yet diagnosis and remediation depend on which layer raised the error.

## 2. Liquibase Is Responsible for the Migration Lifecycle

Liquibase manages **change intent and deployment history**. Its inputs are the changelog and runtime configuration; its outputs are the statements or operations sent to the database and the records showing that changesets have been processed.

### 2.1. Reading and Planning from the Changelog

The changelog describes changes using changesets. Each changeset is typically identified by the combination of `id`, `author`, and changelog file identifier. Liquibase reads directives and attributes such as `include`, `includeAll`, `context`, `label`, `dbms`, `preConditions`, and `runInTransaction` to determine what applies to the current run.

Liquibase compares changesets in the changelog against history in the `DATABASECHANGELOG` table. From there, it decides which changesets have not run, which need to re-run under settings like `runOnChange` or `runAlways`, and which have checksum issues. Changeset selection is a Liquibase-layer decision; the DBMS does not read the changelog to make this decision.

### 2.2. Translating Change Descriptions into Appropriate Statements

For structured change types such as `createTable`, `addColumn`, `createIndex`, or `addForeignKeyConstraint`, Liquibase uses DBMS metadata and capabilities to generate the corresponding SQL. For example, the same intent to add a column may require different SQL syntax depending on the DBMS and version.

Liquibase maintains an abstraction layer for each DBMS and corresponding SQL generators. **Selecting DBMS-specific syntax belongs primarily to Liquibase**, not to the JDBC driver magically rewriting Oracle syntax into PostgreSQL syntax. If a changeset contains hand-written SQL, the author is responsible for that SQL's compatibility. You can restrict changesets with the `dbms` attribute or organize separate changelogs when different DBMSs require different implementations.

### 2.3. Checking Conditions and Changelog Integrity

Liquibase can evaluate preconditions before running a changeset, such as checking for a table, column, schema, DBMS, or conditional query. Outcomes are handled per policies such as `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN`. These are migration orchestration rules; preconditions do not replace constraints and integrity checks enforced by the DBMS.

Checksums help Liquibase detect when a changeset definition changed compared to the content recorded in deployment history. A checksum reflects the migration definition under Liquibase's mechanism; it is **not** a checksum of the entire current schema or data. Therefore, a valid checksum does not prove the database was not manually altered or has no schema drift.

### 2.4. Tracking History and Deployment Locks

Liquibase uses two standard management tables:

- `DATABASECHANGELOG` stores details of processed changesets, including changeset identity, source file, checksum, timestamp, and execution type.
- `DATABASECHANGELOGLOCK` coordinates permission to run changelog updates, preventing two Liquibase processes from concurrently applying migrations against the same history scope.

These tables reside in the target database and are accessed by Liquibase over the connection. The Liquibase lock protects the changelog update process; it does not lock all application queries, does not prevent a DBA from running manual DDL, and does not replace DBMS transaction locking.

Liquibase also provides operations such as `update`, `rollback`, `updateSQL`, and `status`. `updateSQL` produces an SQL preview for inspection or deployment workflows; generating a preview does not mean the database has been updated. Meanwhile, Liquibase rollback executes defined or auto-generated undo operations—it is not simply calling JDBC `rollback()` on every deployed change.

## 3. JDBC Is Responsible for Communication from Java

JDBC (Java Database Connectivity) is the standard Java API for working with databases. Liquibase typically uses JDBC to obtain connections, send SQL, read results, and query metadata. JDBC does not manage changelog semantics and does not decide business ordering of migrations.

### 3.1. JDBC API and JDBC Driver

Two parts must be distinguished:

- **JDBC API** defines interfaces and calls such as `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, and `DatabaseMetaData`.
- **JDBC driver** is the implementation for a specific DBMS or DBMS family. The driver handles network or protocol communication, converts data types and results, and maps DBMS errors into JDBC exceptions such as `SQLException`.

Liquibase calls the JDBC API. The driver is loaded and used to connect to the target database. If the URL, driver class, credentials, TLS, DNS, or network has issues, Liquibase cannot establish a connection even if the changelog is completely valid.

### 3.2. What JDBC Provides to Liquibase

Through JDBC, Liquibase can:

- Open and close connections to the database.
- Send SQL statements and receive affected row counts or result sets.
- Query metadata about catalogs, schemas, tables, columns, keys, and data types.
- Control certain connection and transaction properties, such as auto-commit mode, commit, and rollback where appropriate.
- Receive error details via `SQLException`, SQLState, and vendor-specific error codes.

JDBC has no knowledge of which `changeSet` has run, does not compute changeset checksums, does not evaluate contexts/labels, does not decide preconditions, and does not record migration history on Liquibase's behalf. A Java application using JDBC directly can run DDL, yet without a management layer of its own, JDBC itself provides no migration lifecycle like Liquibase.

### 3.3. A JDBC Driver Is Not a Cross-DBMS SQL Translator

A driver translates JDBC calls into protocol messages suitable for the database the driver supports. It does not guarantee a given SQL statement will run on every DBMS. For example, a statement with PostgreSQL-specific syntax will still be rejected by Oracle when sent through the Oracle JDBC driver. The driver is not responsible for inferring an `addColumn` intent from a changelog to rewrite the statement for another DBMS.

Therefore, migration portability comes from using appropriate change types and Liquibase's SQL generation, or from authors intentionally providing DBMS-specific SQL. JDBC simply provides the transport for sending the chosen statements.

## 4. The DBMS Is Responsible for Execution and Data Protection

The DBMS is the system that actually manages the database. After receiving a statement, the DBMS parses syntax, checks permissions, resolves objects, optimizes or plans execution, and applies changes to schema or data.

Responsibilities belonging to the DBMS include:

- Validating SQL syntax and version-specific feature support.
- Checking privileges of the connected account on the database, schema, tables, and related objects.
- Executing DDL and DML, updating catalogs, data, indexes, and dependent objects.
- Enforcing constraints, triggers, rules, data types, and integrity rules.
- Managing transactions, isolation, locks, deadlocks, concurrency, and recovery.
- Determining exact DDL behavior, including whether DDL participates in transactions or triggers an implicit commit.
- Storing data and returning results or errors to the client.

Liquibase can request creating a foreign key, yet the DBMS checks whether existing rows violate the foreign key and enforces the constraint going forward. Liquibase can request adding a column, yet the DBMS determines whether the statement is valid, whether privileges suffice, whether it is blocked by locks, and whether it can complete under current resource conditions.

A migration written with valid Liquibase syntax can still fail because the database lacks privileges, the target schema does not exist, existing data violates a constraint, the DBMS version lacks a feature, or another transaction holds a lock.

## 5. How Does a Changeset Flow Through All Three Layers?

Suppose we need to add a `status` column to the `orders` table. The changelog can express the intent with a change type rather than DBMS-specific SQL:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-add-order-status
      author: platform-team
      preConditions:
        - onFail: HALT
        - not:
            - columnExists:
                tableName: orders
                columnName: status
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(20)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: status
```

When running `liquibase update`, the chain of responsibility proceeds as follows:

1. **Liquibase reads the changelog.** It identifies the changeset by `id`, `author`, and file, applies configured filters, and reconciles history in `DATABASECHANGELOG`.
2. **Liquibase checks the precondition.** It needs to know whether the `status` column already exists. To retrieve database state, Liquibase sends metadata queries or required queries over the JDBC connection.
3. **JDBC relays the request.** Liquibase invokes the JDBC API; the specific driver forwards the request to the DBMS and returns results.
4. **The DBMS returns metadata.** The DBMS supplies table/column information according to the catalog and schema visible to the connection. Liquibase interprets the result to decide whether to continue or halt per `onFail`.
5. **Liquibase generates the appropriate statement.** For the `addColumn` change type, Liquibase selects SQL generation based on the detected DBMS.
6. **JDBC sends the SQL.** The driver transmits the statement to the DBMS. JDBC neither decides to add the column on its own nor guarantees the statement succeeds.
7. **The DBMS executes.** The DBMS checks privileges, locks, validity, and related constraints, then updates the schema or returns an error.
8. **Liquibase updates history.** When the changeset completes successfully in the execution flow, Liquibase records the changeset in `DATABASECHANGELOG`. If an error occurs, Liquibase reports the failure, and whatever remains in the database depends on transactions, DDL behavior, and the DBMS's actual state.

This example shows that even a small operation passes through all three layers: Liquibase decides *what to do and whether it is eligible to run*; JDBC provides *how requests and responses are transported*; the DBMS decides *how it executes and what the actual outcome is*.

## 6. Transactions and Rollback: Do Not Conflate the Two Concepts

Two different undo mechanisms are frequently confused.

### 6.1. JDBC Rollback Undoes the Current Transaction

JDBC provides transaction operations on `Connection`, such as `commit()` and `rollback()`. While a transaction remains open and the DBMS supports undoing operations executed inside that transaction, calling rollback instructs the DBMS to discard uncommitted changes.

However, this capability depends on the DBMS and statement type. Some DBMSs support transactional DDL; other DBMSs or specific DDL commands perform an implicit commit or cannot run inside a transaction. The driver relays the JDBC call, while the DBMS determines actual transaction semantics.

### 6.2. Liquibase Rollback Is a Compensating Migration

Liquibase rollback executes the changes defined in the `rollback` block or undo operations Liquibase can auto-generate. This is a reverse migration, typically executed in a separate run. It cannot restore lost data if the rollback definition has no way to reconstruct that data.

For example, the rollback for adding a column may drop the column. If the application wrote data into that column after deployment, dropping the column destroys that data. For dropping tables, dropping columns, or transforming data, design rollbacks intentionally and understand potential data loss.

### 6.3. Role of `runInTransaction`

By default, Liquibase attempts to execute changesets inside a transaction when configuration and the DBMS permit. The `runInTransaction` attribute controls how Liquibase handles transactions at the changeset level. Setting `runInTransaction: false` should only be used when a statement requires running outside a transaction or the DBMS imposes that limitation.

When a changeset contains multiple statements that cannot run atomically, a failure partway through can leave partial changes in the database. In that situation, changeset history may not be recorded as completed while some objects have already changed. Blindly re-running can hit errors like "object already exists." Inspect the actual state, identify what was applied, and prepare a clear recovery procedure.

Therefore, split migrations into small changesets with clear purpose; avoid bundling multiple hard-to-reverse changes into one changeset; and test against the exact DBMS type, version, and transaction configuration intended for deployment.

## 7. Limits and Coordination Across the Three Layers

| Task | Primarily Responsible Layer | Limit to Remember |
|---|---|---|
| Reading changelog, selecting changesets by context/label/dbms | Liquibase | The DBMS does not interpret these filters on its own |
| Computing and comparing changeset checksums | Liquibase | Does not prove the current schema has no drift |
| Generating SQL from change types | Liquibase | Hand-written SQL remains the author's responsibility for compatibility |
| Opening connections, sending statements, reading results | JDBC API and driver | Does not manage changeset history |
| Protocol and data-type translation | JDBC driver | Not a universal SQL translator |
| Checking privileges, syntax, constraints, and executing DDL/DML | DBMS | Does not know intended migration ordering on its own |
| Managing database locks and transactions | DBMS, controlled by Liquibase/JDBC | Liquibase's deployment lock differs from transaction locks |
| Recording deployed changesets | Liquibase via JDBC inside the DBMS | History rows do not replace verifying the actual schema |
| Undoing deployed changes | Liquibase rollback and/or DBMS recovery operations | JDBC rollback does not replace migration rollback |

All three layers must be configured consistently. Liquibase must connect to the right database and schema; the driver must be compatible with the DBMS; the connection account must hold privileges to read metadata, create or alter objects, and update Liquibase history tables. When deploying across multiple environments, the same changelog can produce different SQL or behavior depending on DBMS and version. Do not assume a successful run in development guarantees success in another environment.

Preconditions are not a state-locking mechanism either. For instance, Liquibase checks that a column does not exist and prepares to add it; an external process could modify the schema between check time and execution time. The DBMS remains the layer that decides the final outcome. Restrict schema changes outside the migration workflow and coordinate deployment schedules to reduce race conditions.

## 8. Diagnosing Errors by Originating Layer

When a migration fails, pinpoint which layer produced the error before editing the changelog:

| Symptom | Layer to Inspect | Resolution Approach |
|---|---|---|
| Connection failure, timeout, authentication error, or TLS error | JDBC driver and connection configuration | Check JDBC URL, driver/version, hostname, port, certificates, account, and connection privileges |
| Table/column not found during precondition evaluation | Liquibase, schema/catalog configuration, and DBMS metadata | Verify default schema, object names, metadata read privileges, and query results |
| SQL syntax error or unsupported feature | Liquibase-generated SQL or hand-written SQL; DBMS capabilities | Inspect actual SQL, target DBMS/version, change type, and DBMS-specific SQL branches |
| Permission denied, constraint violation, deadlock, or lock timeout | DBMS | Check privileges, existing data, constraints, active transactions, and locks |
| Checksum mismatch | Liquibase history and changelog | Compare deployed changeset with history; if change is intentional, create a new changeset or follow the team's checksum procedure |
| Liquibase reports an active lock | `DATABASECHANGELOGLOCK` and deployment processes | Verify whether a Liquibase process is still running before clearing a stuck lock |

A useful diagnostic sequence is to read Liquibase logs to identify the failing changeset and step; inspect the SQL Liquibase prepared to send; inspect the JDBC exception along with SQLState/vendor error code; and then inspect schema, transaction, and lock state directly in the DBMS. Never arbitrarily delete rows in `DATABASECHANGELOG`, alter checksums, or release locks just to let the next run pass. Those actions erase audit trails and can cause Liquibase to make wrong decisions on future deployments.

## 9. Migration Design Principles Based on Responsibility Boundaries

1. **Express intent with change types when appropriate.** Change types let Liquibase generate DBMS-specific SQL. Use hand-written SQL when necessary, but specify supported DBMSs and test on the exact version.
2. **Let the DBMS enforce integrity.** Use primary keys, foreign keys, unique, not-null, and appropriate constraints. Preconditions assist orchestration but do not replace constraints.
3. **Keep changesets small and reviewable.** Each changeset should have a focused goal, clear ordering, and a rollback aligned with data recovery capability.
4. **Do not arbitrarily edit deployed changesets.** When schema changes are needed, prefer adding a new changeset. Use `runOnChange` only for intentional cases where checksum impact is well understood.
5. **Verify SQL and privileges on an equivalent environment.** Use SQL previews, logs, compatible drivers, and least-privilege accounts; test on a DBMS version close to the target environment.
6. **Coordinate a single deployment entry point.** Use Liquibase locks to coordinate changelog update processes; avoid letting multiple pipelines or manual actions alter schemas concurrently.
7. **Plan for data and application compatibility.** A migration can alter the schema contract used by the application. For major changes, roll out in backward-compatible phases: expand schema, update application and data, then remove old structures.
8. **Verify state post-deployment.** Reconcile Liquibase history against the actual schema, verify constraints/indexes, and run application tests. A row in `DATABASECHANGELOG` shows Liquibase recorded the changeset; it does not by itself prove all operational and business requirements are met.

Understanding the exact boundaries between Liquibase, JDBC, and the DBMS helps pinpoint where to fix failed migrations, design sound rollbacks, and avoid false assumptions about DDL portability or atomicity. Liquibase manages the change lifecycle; JDBC transports calls and results; the DBMS executes and safeguards actual data state.
