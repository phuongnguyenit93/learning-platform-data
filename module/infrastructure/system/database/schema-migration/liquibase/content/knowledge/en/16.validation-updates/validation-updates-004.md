# Previewing SQL with update-sql and Identifying Preview Limitations

## 1. Why preview SQL before updating the database?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to manage schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When promoting a change from development to QA, staging, and production, the deployment team needs to answer: **What SQL does Liquibase expect to send to the database, in what order, and under what conditions?**

`update-sql` is a command that **generates a preview of the expected SQL statements** for an update process, based on the changelog, connection, filter configuration, and existing history. It is very useful for reviewing DDL/DML, catching overly broad queries, spotting DBMS differences, and verifying the pending changeset set before approving `update`. However, **a preview is not a full dry-run execution**: it does not prove the actual SQL will succeed, avoid holding locks, avoid losing data, run fast enough, or roll back safely.

After this lesson, you should be able to:

1. Distinguish `validate`, `status --verbose`, `update-sql`, and `update`.
2. Generate and read an SQL preview using the exact changelog, DBMS, schema, contexts, labels, properties, and version that will be used for deployment.
3. Understand why `DATABASECHANGELOG` state and preconditions can make previews differ across environments.
4. Identify what a preview **cannot** verify: data, privileges, transactions, locks, load, running applications, and recoverability.
5. Build a workflow for reviewing SQL, testing migrations on a representative database, deploying, and reconciling results.

## 2. Four verification tools that cannot replace one another

| Tool | What question does it answer? | Limitations to remember |
|---|---|---|
| `validate` | Are changelog structure, changesets, and supported Liquibase rules valid? | Does not test all SQL against real data/DBMS |
| `status --verbose` | Which changesets are pending under the current connection and filters? | Does not prove they will execute successfully |
| `update-sql` | Which SQL statements are expected to be generated on update? | Does not apply the migration's business DDL/DML |
| `update` | How does the database get updated and history recorded? | Has real impact on schema, data, and Liquibase state |

For rollbacks, Liquibase also provides command variants that output rollback SQL by tag, count, or date depending on the version. That is a **different** check from `update-sql`, and likewise does not guarantee safe data rollback.

```mermaid
flowchart TD
    A[Version-pinned changelog and artifact] --> B[validate]
    B --> C[status --verbose]
    C --> D[update-sql]
    D --> E{Do SQL and pending set match expectations?}
    E -- No --> F[Fix config or unreleased changeset]
    F --> A
    E -- Yes --> G[Test update on representative DB copy]
    G --> H{Data, performance, and recovery pass?}
    H -- No --> F
    H -- Yes --> I[Approve and run update in target environment]
    I --> J[Reconcile DATABASECHANGELOG, schema, and data]
```

This is a recommended operational workflow, not a mandatory sequence of Liquibase commands. In the interval between preview and update, the database can still change due to the application, other transactions, or another pipeline.

### 2.1. What does "Dry-run" mean?

In normal usage, `update-sql` connects to the database, reads the required state, and generates SQL instead of executing business changes. It is not a sandbox that runs changes and automatically rolls them back. Do not assume every extension, `customChange`, Java logic, or custom hook is side-effect-free across all versions: custom code may act outside the scope of the displayed SQL statements. Only use trusted, controlled changelogs and extensions.

## 3. Running update-sql with the right configuration

### 3.1. Basic command sequence

Suppose the project has a configuration file for a test database:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

The defaults file must point to the appropriate changelog and database; credentials should come from the environment's secret management mechanism rather than being written into examples or public logs. Command names, flag placement, and flag names may vary across Liquibase releases; once a version is pinned, consult that exact version's CLI help.

With inline configuration:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://db-test.example.internal:5432/orders" \
  --username=liquibase_migrator \
  update-sql
```

The URL is purely illustrative. A trailing `\` denotes Bash line continuation, **not** universal syntax for PowerShell or Command Prompt. In multi-schema environments, also specify `default-schema-name`, `liquibase-schema-name`, and search path where relevant; the same table name can resolve to different objects if these values differ.

### 3.2. Contexts and labels must match update time

When a changelog uses filter conditions, you must pass the exact filters that will be used at execution time:

```bash
liquibase \
  --defaults-file=config/liquibase-prod.properties \
  --context-filter=production \
  --label-filter="release-2026-11 AND approved" \
  status --verbose

liquibase \
  --defaults-file=config/liquibase-prod.properties \
  --context-filter=production \
  --label-filter="release-2026-11 AND approved" \
  update-sql
```

The context/label names in the example follow a team convention; real changelogs must use the same names. A changeset with a normal context/label can still be selected when **no** filter is provided, per Liquibase rules. For contexts, the `@` prefix is supported to require explicit specification in appropriate scenarios. **Do not omit filters and treat the output as the production plan.**

`--context-filter=production` does not prove the connection points to production. If the URL accidentally points to QA, the runtime context will not stop Liquibase from applying SQL to QA when `update` is invoked. Environment verification must be an independent check layer.

### 3.3. Exporting to a file for review

Some CLI versions support exporting output to a file:

```bash
liquibase \
  --defaults-file=config/liquibase-test.properties \
  --output-file=artifacts/liquibase-preview.sql \
  update-sql
```

Check the option name and placement for the version in use. If using stdout redirection (`>`) instead, verify that logs and status messages are not mixed into the SQL. This is a pipeline example, not a command executed in this lesson. A preview may expose internal structures or sensitive data; keep the artifact within restricted permissions and do not post it to public logs.

## 4. End-to-end example: from changelog to expected SQL

Suppose PostgreSQL currently has the table:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    created_at TIMESTAMP NOT NULL
);
```

The application needs to add `processing_state`; new rows omitting the column should receive `PENDING`, while existing rows without a state should be populated with `LEGACY`. The YAML changelog contains three changesets in order:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-001-expand
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: purchase_order
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: processing_state

  - changeSet:
      id: order-state-002-default
      author: database-team
      changes:
        - addDefaultValue:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
            defaultValue: PENDING
      rollback:
        - dropDefaultValue:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)

  - changeSet:
      id: order-state-003-backfill
      author: database-team
      changes:
        - update:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  value: LEGACY
            where: "processing_state IS NULL"
```

For a representative DBMS, the business SQL **equivalent in intent** might look like:

```sql
-- Illustrates the intent, NOT a copy of Liquibase output
ALTER TABLE purchase_order
    ADD COLUMN processing_state VARCHAR(24);

ALTER TABLE purchase_order
    ALTER COLUMN processing_state SET DEFAULT 'PENDING';

UPDATE purchase_order
SET processing_state = 'LEGACY'
WHERE processing_state IS NULL;
```

Do not assume `update-sql` will emit those exact lines above: quoting, schema qualifiers, transactions, value representations, `DATABASECHANGELOG` inserts, and lock operations can vary by DBMS, driver, Liquibase version, and configuration.

### 4.1. What does the preview help catch?

| Review item | What to inspect |
|---|---|
| `addColumn` | Column `processing_state`, type `VARCHAR(24)`, right schema and target table |
| `addDefaultValue` | Default `PENDING` is a string literal, not a mistyped expression |
| `update` | Has `WHERE processing_state IS NULL`; not an unconditional full-table `UPDATE` |
| Ordering | DDL adding the column precedes SQL statements referencing that column |
| DBMS | `ALTER TABLE` statements match the target database engine |
| Metadata | May include SQL recording `DATABASECHANGELOG` status or coordinating locks |

### 4.2. What cannot be inferred from the three SQL statements

- How many rows are currently `NULL`, and should all of them actually become `LEGACY`?
- Will an older writer still insert `NULL` during the backfill?
- How many transactions, WAL/redo volume, and replica lag will the `UPDATE` cause?
- Does the connected user already have `ALTER`/`UPDATE` privileges?
- Will the new column break running application code or legacy `SELECT *` queries?
- If rolling back via `dropColumn`, will data written by the application after deployment be lost?

Answering these requires querying data, testing execution, evaluating application impact, and planning recovery. **`update-sql` is not a full production simulation.**

### 4.3. Do not blindly execute the preview file as a release script

Liquibase output may mix business-modifying SQL with metadata/lock SQL or statements serving Liquibase's history management. Manually running part or all of the script with another SQL client can bypass Liquibase's preconditions, checksums, transactions, or history-recording sequence.

If an organization requires DBAs to run SQL offline, a dedicated SQL-first process must be designed, explicitly stating **who records Liquibase state and how results are reconciled**. Never just copy the preview into an SQL console and hand-edit `DATABASECHANGELOG` to match.

## 5. Previews depend on DATABASECHANGELOG state

### 5.1. The same changelog produces different output on different databases

Liquibase identifies an ordinary changeset by `id`, `author`, and changelog file identity (which may use `logicalFilePath`). `DATABASECHANGELOG` stores records of changeset processing, checksums, and deployment order.

For example:

- **Database A** has not run the three changesets: `update-sql` is expected to generate SQL for all three if they match the filters.
- **Database B** has run `order-state-001-expand` and `order-state-002-default`: only the backfill changeset remains pending in this scenario.
- **Database C** has run all three: no new business SQL is emitted for them during a normal `update`, aside from configured rerun mechanisms.

Therefore, you cannot take a preview from an empty database and claim production will generate the exact same SQL set. Differing history across development, staging, and production is something to verify, not a rare edge case.

### 5.2. Seeing no SQL does not mean the schema is right

If `update-sql` outputs no new business SQL, it could be because:

1. All relevant changesets have already been recorded.
2. Context/label/`dbms` filters excluded the expected changesets.
3. The connection is pointing to the wrong database, schema, or catalog.
4. The master changelog no longer includes the new file properly.
5. A precondition or filtering/marking mechanism affected the changeset set.
6. Manual edits caused the schema to drift from history, which Liquibase cannot infer from `DATABASECHANGELOG` alone.

Cross-check `status` against the actual schema and history before concluding "nothing needs to be deployed."

### 5.3. Querying history without hand-editing metadata

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED,
       ORDEREXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

This example is strictly for reading metadata; table/schema names and quoting depend on the DBMS and configuration. Changesets with `runAlways` or `runOnChange` are evaluated for re-execution under their own rules; "already in history" is not enough to conclude no SQL will appear. Never delete history, change `id`/`author`, or run `clear-checksums` just to make the preview look "right."

## 6. Preconditions and limitations of simulated state

### 6.1. Preconditions that depend on runtime data

Consider the changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: enforce-order-state-not-null
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM purchase_order
              WHERE processing_state IS NULL
      changes:
        - addNotNullConstraint:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
```

If the database already has the column and clean data, `sqlCheck` verifies the NULL row count before applying the constraint. However, when previewing the entire changelog on a database **that does not have the column yet**—while the preceding changeset has only had its **SQL generated** and not executed—evaluating a precondition querying the new column will not see the same intermediate state as a real `update`. Depending on how the Liquibase version handles it, you may hit errors or differences during SQL generation.

Even a precondition that passes in the morning does not prove it will still pass when `update` runs in the evening. Concurrent writers could insert NULL values or new data that causes a constraint to fail.

### 6.2. Distinguishing onFail and onError

When an evaluated condition **fails**, the `onFail` policy applies; when **evaluating it encounters an error**, `onError` has a different meaning. At the changeset level, common behaviors include:

- `HALT`: stops the migration; appropriate for mandatory prerequisites.
- `WARN`: emits a warning and continues per Liquibase rules.
- `CONTINUE`: skips the changeset on the current run and may reconsider it later.
- `MARK_RAN`: marks it as processed without executing the changeset's contents.

Do not use `MARK_RAN` to mask missing columns or bad data. `DATABASECHANGELOG` may show completion while the schema does not match the intended target. Supported options differ between changelog-level and changeset-level preconditions; do not copy configurations mechanically.

### 6.3. Custom logic does not necessarily have an SQL equivalent

`customChange`, extensions, Java-based operations, or resources outside the database may not express their full behavior in emitted SQL. If custom code has side effects when accessing the system, "only generating SQL" should not be treated as an absolute security boundary. Test and review custom code separately rather than claiming `update-sql` captures every effect.

## 7. SQL depends on DBMS, version, schema, and parameters

| Input variable | Why does it affect output? |
|---|---|
| DBMS and version | Column types, `ALTER TABLE`, indexes, syntax, and feature support differ |
| Driver/JDBC | How DBMS is detected, metadata read privileges, schema/catalog handling |
| Liquibase version and extensions | SQL generator, parser, properties, and behavior can change |
| Changelog and `include`s | Determines file set, identity, and changeset ordering |
| `context-filter`, `label-filter`, `dbms` | Determines which changesets qualify for the run |
| Changelog parameters/property substitution | Can substitute schema names, table names, or literal values in SQL |
| `modifySql` | Can rewrite SQL statements after Liquibase generates them |
| `DATABASECHANGELOG`/checksum | Determines which changesets are pending or eligible to rerun |
| Default schema/search path | An unqualified table name can resolve to a different object |

Example fragment declaring a boolean column:

```yaml
- addColumn:
    tableName: purchase_order
    columns:
      - column:
          name: requires_review
          type: BOOLEAN
          defaultValueBoolean: false
```

This is only part of `changes`. PostgreSQL natively supports boolean; SQL Server, Oracle, and MySQL have varying boolean/default rules across versions. Liquibase can generate DBMS-specific SQL, yet it does not guarantee a `BOOLEAN` declaration is represented identically on every database engine. If using raw SQL like PostgreSQL's `CREATE INDEX CONCURRENTLY`, Liquibase also will not translate it into equivalent SQL Server or Oracle syntax; declare the DBMS scope and test accordingly.

**Consequence:** production previews should be generated using production's exact DBMS/version and history, or a copy close to real state with clear awareness of differences. A local preview is only evidence for local.

## 8. Operational limitations: seeing SQL does not mean measuring cost

### 8.1. Locks, table rewrites, and transactions

An `ALTER TABLE` statement may look very short in an SQL preview yet still wait on or hold metadata/schema locks, scan/rewrite the table, surge WAL/redo generation, lag replicas, and prolong transactions. Building an index on a large table can consume significant CPU, I/O, temp space, and time. `update-sql` **does not benchmark** those costs, nor does it reflect concurrent application load.

DBMS behavior also differs: PostgreSQL supports `CREATE INDEX CONCURRENTLY` but forbids running it inside a transaction block; MySQL/MariaDB have implicit-commit DDLs; SQL Server and Oracle have their own transaction and online DDL modes. Even when the preview generates valid SQL, `runInTransaction` settings or the execution environment may still be unsuitable. A changeset with `runInTransaction: false` containing multiple statements risks partial state if a later statement fails; test and prepare a repair/recovery plan.

### 8.2. `update-sql` is not `EXPLAIN`

If the expected SQL is:

```sql
UPDATE purchase_order
SET processing_state = 'LEGACY'
WHERE processing_state IS NULL;
```

The preview does not reveal whether the DBMS will use an index scan or table scan, how many rows will be modified, or how long the statement will take. To know, inspect row counts, statistics, and the DBMS execution plan such as `EXPLAIN` or an actual execution plan. **Caution:** `EXPLAIN ANALYZE` on an `UPDATE` in DBMSs that support it can **actually execute the write statement**; never test it on production without a controlled, approved procedure.

### 8.3. Preview does not know which application version is writing to the table

During rolling deployments, old and new application versions may write concurrently. An *expand–backfill–constrain–contract* strategy involves adding a nullable column, deploying new writers, backfilling, adding `NOT NULL`, and then dropping old structures. `update-sql` does not know whether all replicas have stopped sending `NULL` or stopped depending on old columns. Thus, syntactically valid SQL can still break the system if application rollout ordering is wrong.

## 9. Data limitations: valid SQL does not guarantee business correctness

### 9.1. Missing `WHERE` in data migrations

A changeset like this:

```yaml
- update:
    tableName: purchase_order
    columns:
      - column:
          name: processing_state
          value: LEGACY
```

can generate SQL updating the **entire table**. `update-sql` helps reviewers catch a missing `WHERE`. Yet even after adding `where: "processing_state IS NULL"`, the team must still prove that every NULL row should receive `LEGACY`, rather than some recent orders lacking a state due to a write bug.

Before executing, check scope on a database that already has the column:

```sql
SELECT COUNT(*) AS null_count
FROM purchase_order
WHERE processing_state IS NULL;

SELECT processing_state, COUNT(*) AS row_count
FROM purchase_order
GROUP BY processing_state;
```

If the column does not exist yet on the current database, those queries cannot run: run them at the proper migration stage or test the changeset chain on a database copy.

### 9.2. Constraints can fail due to existing data

`addUniqueConstraint` can fail on duplicate keys, `addForeignKeyConstraint` can trip over orphaned foreign keys, and `addNotNullConstraint` can fail if NULLs remain. The preview only shows constraint creation, not that data satisfies it.

Example query to check duplicate keys once the columns exist:

```sql
SELECT tenant_id, external_order_id, COUNT(*) AS duplicate_count
FROM purchase_order
GROUP BY tenant_id, external_order_id
HAVING COUNT(*) > 1;
```

Similarly, changing data types, loading via `loadData`, or running `sqlFile` depends on precision/scale, encoding, CSV source, separator, NULL placeholder, whether files are actually packaged, and DBMS rules. Previews do not necessarily display all bind values of prepared statements or validate input data. Verify resources and test loading on an appropriate database.

## 10. Forward SQL preview does not verify rollback

`update-sql` shows the **forward** direction of the migration. Commands outputting rollback SQL by tag/count/time (depending on Liquibase version) must be used separately with clear targets. A syntactically valid `rollback-sql` likewise **does not guarantee** intact data restoration.

| Change | Rollback risk |
|---|---|
| Add column | `dropColumn` can delete data written by the application after deploy |
| Create index | `dropIndex` can slow queries or affect uniqueness if it is a unique index |
| Backfill/`UPDATE` | Without a snapshot/diff, old values are unknown |
| Drop column or table | Lost data cannot be restored automatically by reversing DDL |
| Change data type | Reverting can lose precision, overflow types, or fail |
| Drop constraint | May allow invalid data to be written after rollback |

For irreversible data migrations, prepare snapshots/backups, audits, or a *forward-fix* plan. Never design a bulk `DELETE` rollback without clearly scoping which records the changeset owns.

## 11. CI/CD workflow: preview is a gate, not final approval

A pipeline can proceed as follows:

1. **Pin artifact:** changelog, SQL files, CSVs, and Liquibase version with a fixed commit/digest.
2. **Verify target:** exact JDBC URL, schema/catalog, DBMS, driver, and credentials sourced from a secret store.
3. **Lock filters:** contexts, labels, `dbms`, and changelog parameters matching the release.
4. **Validate:** run `validate` and fix errors before deployment.
5. **Inspect pending:** run `status --verbose`, comparing `id`/`author`/`filename` against the expected list.
6. **Generate SQL:** run `update-sql` with the exact same config; store output in a restricted location without mixing secrets into logs.
7. **Review:** inspect DDL/DML SQL, ordering, schemas, `WHERE` clauses, defaults, constraints, data impact, and locks.
8. **Test execution:** run `update` on test/staging or a production-like copy, measuring results, resources, and rollback/forward-fix.
9. **Approve:** owner/DBA confirms large changes or those risking data loss.
10. **Deploy for real:** run `update` with the exact approved changelog artifact, version, filters, and connection.
11. **Reconcile:** verify `DATABASECHANGELOG`, schema, data, logs, and metrics after migration.

### 11.1. Reviewer checklist table

| Item | Question | Evidence |
|---|---|---|
| Changesets | Which changesets are pending and in what order? | `status` + `update-sql` |
| SQL | Which tables/columns/indexes/schemas are affected? | Reviewed SQL output |
| Data | Do `UPDATE`/`DELETE` have proper `WHERE` clauses and how many rows are affected? | Count queries and verification plan |
| DBMS | Are SQL/types/DDL options compatible with the target version? | Test on matching DBMS |
| Constraints | Does data violate `NOT NULL`, `UNIQUE`, or FKs? | Real data checks |
| Locks | Are there index creations, table rewrites, or large backfills? | Benchmark/plan and operational limits |
| Rollback | Can data and application state be recovered? | Rollback/forward-fix test |
| Artifact | Are SQL/CSV/changelogs the exact approved version? | Commit/digest |

Between the preview step and the real `update`, the database can change. Re-check `status` and key conditions close to deployment time, manage release windows, and prevent multiple pipelines from updating concurrently by mistake.

### 11.2. Spring Boot, CLI, and multiple replicas

Spring Boot applications commonly configure:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

If the CLI generates the preview while the Liquibase library embedded in the application executes it, ensure both use **the exact same version, extensions, packaged changelogs, DBMS, schema, contexts, labels, and properties**. A version mismatch or a CSV/SQL file omitted from the JAR can cause discrepancies that only surface at runtime.

`DATABASECHANGELOGLOCK` coordinates runners sharing metadata when multiple replicas start up, yet it does not eliminate DBMS locks, fix misconfigured contexts, or replace coordination with the application version. For large migrations, a dedicated migration job before application deployment usually provides a clearer SQL review gate.

## 12. Troubleshooting: preview differs from expectations or update fails

| Symptom | Possible causes | Where to check |
|---|---|---|
| New changeset not visible | Not included yet, filter mismatch, or already executed | Check master changelog, `status`, and history |
| Output has no business SQL | Nothing pending or pointing to wrong DB/schema | Verify JDBC URL and `DATABASECHANGELOG` |
| SQL differs from dev environment | Different DBMS, driver, Liquibase version, or properties | Compare runner, config, and artifact |
| Wrong SQL ordering | Include order or implicit dependencies | Review ordering and changeset prerequisites |
| `validate` PASSES but `update` fails | Data, locks, transactions, privileges, or runtime syntax | Inspect DBMS error, test on a copy |
| Precondition differs between preview and runtime | Data/timing changed or intermediate state not yet executed | Inspect condition and scope |
| Full-table `UPDATE` appears | Missing or wrong `WHERE` | Block deploy, fix changelog before release |
| Valid SQL runs very slowly | Scans, rewrites, locks, WAL/redo, or index builds | Measure row counts, plan, and resources |
| CLI differs from Spring Boot | Different versions, resources, contexts/labels, or schema | Align artifact and configuration |
| Rollback causes data loss | No snapshot or incomplete reversal logic | Prepare backup/forward-fix |
| Metadata/lock SQL appears in output | Liquibase coordinates history and state | Understand metadata role; do not strip it manually |

Never arbitrarily edit `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK`, or checksums just to make the preview look right. History/schema drift must be diagnosed and resolved with verification.

## 13. Real-world scenario: migrating a 25-million-row table

Suppose `purchase_order` has **25 million rows** and the application uses rolling deployment. A developer runs `update-sql` on a small local database and sees:

```sql
ALTER TABLE purchase_order ADD COLUMN processing_state VARCHAR(24);
UPDATE purchase_order
SET processing_state = 'LEGACY'
WHERE processing_state IS NULL;
```

Both statements look reasonable, yet they are insufficient to approve production:

1. Local does not reflect the cost of updating 25 million rows and generating WAL/redo.
2. `ALTER TABLE` may wait on locks while production has long-running transactions.
3. Old application instances may continue writing NULL after the backfill.
4. The business owner has not confirmed that every NULL row means `LEGACY`.
5. Production's DBMS, driver, and `DATABASECHANGELOG` history may differ from local.
6. If rolling back via `dropColumn`, new data written by the application could be lost.

A safer approach is to inspect the preview on a production-like copy, measure data volume and batched backfill duration, use an expand-first strategy, deploy new writers, finish backfilling, verify zero NULLs remain, and only then apply the constraint. When a backfill is performed by an external job outside Liquibase, `DATABASECHANGELOG` does not prove the background job finished: a separate gate reading actual data state is required.

## 14. Checklist before approving `update`

- [ ] Pinned Liquibase/driver/extension versions and target DBMS.
- [ ] Changelogs, SQL files, and CSVs belong to the exact reviewed artifact/version.
- [ ] JDBC URL, user, schema, catalog, search path, and include paths are confirmed.
- [ ] `validate` and `status --verbose` checked with the exact planned filters.
- [ ] `update-sql` uses the same contexts, labels, parameters, and connection as `update`.
- [ ] Reviewed DDL/DML SQL, ordering, table/column names, data types, defaults, indexes, and `WHERE` clauses.
- [ ] Understand output may include metadata/lock management SQL, not only business SQL.
- [ ] `sqlFile`, `loadData`, and `customChange` verified separately for resources/runtime.
- [ ] Preconditions evaluated against actual DB state, not merely preview assumptions.
- [ ] Measured row counts, execution plans, duration, lock/transaction impact, and replication on representative data.
- [ ] Tested real `update` on a safe database and verified schema/data.
- [ ] Rollback or forward-fix plan ready, with impact on new data assessed.
- [ ] Coexisting application versions during rolling deployment are compatible.
- [ ] Preview/artifacts stored securely without leaking secrets or sensitive data.
- [ ] Approval and re-verification of state scheduled close to production deploy time.
- [ ] Post-`update` reconciliation performed for `DATABASECHANGELOG`, schema, data, and metrics.

**Conclusion:** `update-sql` lets you inspect **the expected SQL before changing the database**, helping catch wrong change types, data scope, changeset ordering, and DBMS syntax early. However, this SQL depends on **configuration and database state at generation time**, and is not a guarantee that every statement will succeed, run fast enough, or roll back safely. Combining `validate`, `status`, `update-sql`, `update`, and `DATABASECHANGELOG` reconciliation with testing on a representative database enables the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module to deliver verified, traceable, and risk-controlled schema and data deployments in Spring Boot or CI/CD.
