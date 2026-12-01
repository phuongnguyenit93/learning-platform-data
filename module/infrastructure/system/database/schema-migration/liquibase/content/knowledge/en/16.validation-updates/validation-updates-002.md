# Viewing Pending Changesets with `status`

Before letting Liquibase update a schema, an operator needs to answer the question: **"If we run the migration with the current configuration, which changesets does Liquibase identify as not yet deployed?"** The `status` command lets you inspect the set of pending (*undeployed/pending*) changesets without **directly applying** changes such as `createTable`, `addColumn`, or `insert`. This is a critical verification step before every `update` across development, staging, and production.

This lesson belongs to the **Validation and Updates** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The module's goal is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The focus of this lesson is how to invoke `status`, interpret its output, cross-check `DATABASECHANGELOG`, and recognize situations where "nothing pending" **does not mean** the database has the expected structure.

## 1. What does `status` measure?

Liquibase reads the changelog, selects the changesets matching the execution configuration, and compares their identifiers against the history stored in the target database. In the standard case, a changeset with **no corresponding record** in `DATABASECHANGELOG` is considered undeployed.

| Changeset in changelog | Purpose | History on staging | Expected in `status` |
|---|---|---|---|
| `001-create-customer` | Creates the customer table. | Recorded `EXECUTED`. | No longer pending. |
| `002-add-customer-email` | Adds the email column. | Recorded `EXECUTED`. | No longer pending. |
| `003-create-customer-index` | Creates an index on email. | No record yet. | Pending. |

Assuming all three are within the deployment scope, `status` will report **one** pending changeset: `003-create-customer-index`. The `status` command does not create the index; it simply supports deciding what needs to be reviewed before updating.

### 1.1. Pending is not an error

Right before a release with five new changesets, reporting **5 pending** can be the exact expected result. After a successful `update`, the pending count for ordinary changesets is expected to drop. What matters is not just the count, but **which IDs** are pending and whether they match the release plan.

### 1.2. What `status` does not assert

- It does not prove that the actual table/column/index still exists or has the right types and constraints.
- It does not prove that a precondition will pass at `update` time.
- It does not test whether the SQL can actually execute against the DBMS data, privileges, transactions, and locks.
- It does not prove there is no schema drift caused by manual SQL outside Liquibase.
- It does not prove that every `runAlways` or `runOnChange` changeset will do nothing during the next update.
- It does not verify rollback quality, data restorability, or production safety.

**Principle:** `status` is an **observation of changeset selection and history**, not a full audit of schema and data.

## 2. How to run `status` and `status --verbose`

Illustrative syntax with Liquibase CLI:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml status
liquibase --changelog-file=db/changelog/master.yaml status --verbose
~~~

`--changelog-file` points to the root changelog. From there, Liquibase also reads child changelogs loaded via `include`, `includeAll`, or supported mechanisms. The `--verbose` option provides a more detailed list to identify the pending changesets rather than only a summary count.

Flag names, argument placement, and output formatting may vary across CLI versions. Always use the Liquibase version pinned in the project, consult `liquibase status --help` for that exact version, and do not assume console output is standardized across every version.

### 2.1. The target database is part of the question

To know whether a changeset has run, Liquibase must read **the target database's history**. Therefore, `status` results depend on:

1. JDBC URL, database/catalog, and default schema.
2. Account, metadata access privileges, and connectivity.
3. Root changelog and resource path resolution.
4. Context filter, label filter, and connected DBMS.
5. History table name if the application customizes Liquibase metadata.
6. Liquibase Core/CLI version, JDBC driver, and extensions.

Illustrative example on a test PostgreSQL database:

~~~bash
liquibase --url=jdbc:postgresql://localhost:5432/customer_test --username=migration_reader --changelog-file=db/changelog/master.yaml status --verbose
~~~

Connection details and credentials must be sourced from configuration or a securely managed secret; never embed real passwords in lessons, source control, or CI logs. The user needs appropriate access privileges. For a database that has never run Liquibase, some metadata initialization during setup may require write privileges depending on version/configuration; do not equate "does not apply business changes" with a guarantee that every internal command is strictly read-only.

### 2.2. How to read the output

| Invocation | What to inspect |
|---|---|
| `status` | The count of changesets Liquibase identifies as pending in the current scope. |
| `status --verbose` | The ID, author, and changelog path of each pending changeset, plus details supported by the version. |

The example below only **illustrates the meaning**, not the exact output of any fixed CLI version:

~~~text
Status summary: 1 undeployed changeset

Pending:
  db/changelog/changes/003-index.yaml
  db-team :: 003-create-customer-index
~~~

When building pipelines, do not write parsers that depend on exact whitespace or delimiters from an example. If automation is needed, choose an interface or structured output format actually supported by the version in use and test its behavior in CI.

## 3. How does Liquibase identify deployed changesets?

A changeset is typically identified by the triplet:

1. `id` — the changeset identifier.
2. `author` — the author or owning team.
3. **Changelog identifier path** — normally the file path, which can be kept stable via `logicalFilePath`.

When a changeset runs and is recorded, the `DATABASECHANGELOG` table stores fields such as:

| History column | Role |
|---|---|
| `ID` | Changeset identifier. |
| `AUTHOR` | Author. |
| `FILENAME` | Identifier path used for history matching. |
| `DATEEXECUTED` | Timestamp when recorded. |
| `EXECTYPE` | Status such as `EXECUTED`, `MARK_RAN`, `RERAN` depending on the case. |
| `MD5SUM` | Checksum used to detect definition changes. |
| `ORDEREXECUTED` | Recorded execution order in history. |

Read-only query for verification:

~~~sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED,
       EXECTYPE, MD5SUM, ORDEREXECUTED
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED DESC;
~~~

If the history table name has been customized, adjust the query accordingly. Querying `DATABASECHANGELOG` answers **"what has been recorded?"**, whereas `status` answers **"what remains to be considered in the current changelog?"**. They do not replace one another.

### 3.1. Renaming or moving a changelog can create false pending entries

Suppose history contains:

~~~text
ID: 001-create-customer
AUTHOR: db-team
FILENAME: db/changelog/changes/001-customer.yaml
~~~

Later, the team moves the file to:

~~~text
db/changelog/archive/001-customer.yaml
~~~

If Liquibase uses the new path as the identifier, the triplet no longer matches the old history. The changeset may be detected as not yet run, even though the SQL is unchanged. When moving an already-deployed file, read the **verbatim** `FILENAME` from the real database, update the `include` path to load the physical file, and preserve the identity using `logicalFilePath` if needed.

Do not blindly edit `DATABASECHANGELOG` or use `MARK_RAN` to mask an identity issue. In particular, a `CREATE TABLE` mistakenly detected as new can re-run and fail or cause duplicate data.

### 3.2. Checksum differs from identifier

The `MD5SUM` checksum checks for content changes in an already-recorded changeset. Even when the SQL does not change, altering the identifier triplet can cause Liquibase to treat it as a new changeset. Conversely, if the identifier stays the same but old code is modified improperly, Liquibase may raise a checksum error during validation/update.

Therefore, do not use `clearCheckSums` as a default fix when encountering unexpected pending entries. Identify the real root cause: wrong connection target, wrong include, wrong `id`/`author`/`FILENAME`, or wrong checksum.

## 4. Example changelog with three changesets

Consider a simple YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: db-team
      changes:
        - createTable:
            tableName: customer_record
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
  - changeSet:
      id: 002-add-customer-email
      author: db-team
      changes:
        - addColumn:
            tableName: customer_record
            columns:
              - column:
                  name: email
                  type: VARCHAR(255)
  - changeSet:
      id: 003-index-customer-email
      author: db-team
      changes:
        - createIndex:
            tableName: customer_record
            indexName: idx_customer_record_email
            columns:
              - column:
                  name: email
~~~

This is a structurally complete example changelog to practice on a fresh database. On a database that already has `001` and `002` in `DATABASECHANGELOG`, `status --verbose` will help identify `003` as pending. On a database with no history yet, all three are normally pending candidates unless excluded by filters. On a database where all three have already run, normally no new changesets remain to run.

### 4.1. Does checking order matter?

Yes. `003` requires the `email` column created by `002`, and `002` requires the table created by `001`. Although `status` gives you the pending list, do not treat the pending count as proof that dependency ordering is correct. Changelog authors are responsible for ordering `include`s or entries properly, verifying the SQL preview, and testing execution.

### 4.2. Execution history does not prove the object still exists

If `002` was previously marked `EXECUTED` and the `email` column was later dropped via manual SQL, `status` does not automatically detect that schema drift to put `002` back into pending. You must inspect the actual metadata—for instance using snapshot/diff or DBMS-specific queries—and then design a migration that repairs the state properly.

## 5. Pending sets change with contexts, labels, and DBMS

A `status` result is only meaningful within the **selection scope** of that invocation. Context, label, and DBMS filters can cause two checks against the same database to produce different lists.

### 5.1. Context filter

XML example:

~~~xml
<changeSet id="seed-dev-users" author="db-team"
           contextFilter="development">
    <insert tableName="demo_user">
        <column name="username" value="sample-user"/>
    </insert>
</changeSet>
~~~

When a run selects the `production` context, a changeset belonging only to `development` will not be selected under that filter expression.

**Note:** in certain Liquibase versions/syntaxes, **omitting a context filter** may still allow changesets with contexts to be considered for execution. Never assume "leaving context blank" means "blocking all context-tagged changesets." Configure and verify the actual filtering policy, especially for seed data or development-only operations.

### 5.2. Label filter

Labels group changesets by feature or release:

~~~xml
<changeSet id="add-reporting-index" author="db-team"
           labels="reporting,release-42">
    <createIndex tableName="report_event"
                 indexName="idx_report_event_created">
        <column name="created_at"/>
    </createIndex>
</changeSet>
~~~

Choosing the appropriate label/filter determines whether the changeset is in scope for evaluation. Labels **do not check whether the table** `report_event` already exists and do not guarantee safe index creation.

### 5.3. DBMS filter

~~~xml
<changeSet id="create-pg-index" author="db-team"
           dbms="postgresql">
    <sql>
        CREATE INDEX idx_event_payload_gin
        ON event_log USING gin (payload)
    </sql>
</changeSet>
~~~

The changeset above is for PostgreSQL only; do not use `status` results on PostgreSQL as evidence of an equivalent pending list on SQL Server or Oracle.

### 5.4. Use the exact same filters for `status` and `update`

Illustrative CLI example with a production context and release label:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml --context-filter=production --label-filter=release-42 status --verbose
~~~

In a real pipeline, invoke `update` with the **same** JDBC URL, default schema, changelog artifact, contexts, labels, and tool version. If `status` uses one configuration while `update` uses another, the check no longer reliably predicts the deployment.

## 6. Pending does not guarantee a changeset will execute successfully

A changeset can be listed as pending yet fail to execute successfully because:

- A precondition fails and `onFail="HALT"` stops the command.
- Precondition `CONTINUE` skips it temporarily, or `MARK_RAN` records it without executing the change.
- A preceding changeset fails; Liquibase stops before reaching the changeset in question.
- DDL/SQL fails due to a missing table, data violating a constraint, locks, missing privileges, or DBMS differences.
- The database changes between the `status` check and deployment.
- Context, label, changelog, or JDBC URL configuration changes.

Example precondition guarding an index:

~~~xml
<changeSet id="004-add-email-index" author="db-team">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="customer_record"/>
        <columnExists tableName="customer_record"
                      columnName="email"/>
    </preConditions>
    <createIndex tableName="customer_record"
                 indexName="idx_customer_email">
        <column name="email"/>
    </createIndex>
</changeSet>
~~~

An unexecuted changeset may be listed by `status`, yet if the table or column does not exist at `update` time, the precondition halts the migration. `status` is **not a guarantee** that every precondition will pass.

### 6.1. `runAlways` and `runOnChange` require separate evaluation

- `runAlways="true"`: the changeset may re-run on every eligible `update` according to Liquibase rules.
- `runOnChange="true"`: the changeset may re-run when its content changes according to the checksum mechanism.
- Ordinary changesets that are already `EXECUTED` and do not fall under re-run rules will not be processed like never-executed changesets.

Do not assume a "0 pending" result means `update` will definitely generate no SQL when `runAlways`/`runOnChange` exist. How these changesets appear in `status` must be verified with your **specific Liquibase version**; combine `validate`, SQL preview, and reading changeset attributes.

## 7. How does `status` differ from `validate`, `update-sql`, and `update`?

| Tool | Primary question | Intended to execute business DDL/DML changes? | Limitation |
|---|---|---|---|
| `status` | Which changesets are pending in the current scope? | No. | Does not assert schema/data correctness or that SQL will succeed. |
| `status --verbose` | What are the ID, author, and file of pending changesets? | No. | Still an observation at the time of execution. |
| `validate` | Does the changelog pass the checks Liquibase performs? | Not intended to apply business changes. | Does not prove DDL can run against production data. |
| `update-sql` | What SQL is expected to be generated on update? | Does not execute changes like `update`. | Preview does not replace real testing. |
| `update` | Executes eligible changesets. | Yes. | Modifies real schema/data and may fail midway. |
| `SELECT` on `DATABASECHANGELOG` | What history has been recorded? | No. | Does not inspect new changesets in the current changelog. |

A common verification sequence:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml validate
liquibase --changelog-file=db/changelog/master.yaml status --verbose
liquibase --changelog-file=db/changelog/master.yaml update-sql
~~~

You must use the same database configuration, filters, schema, artifact, and pinned version. Then test `update` on a representative database before allowing production execution.

### 7.1. Why inspect SQL preview when you already know what is pending?

A single changeset may contain multiple changes, including DBMS-specific SQL, trigger creation, or data backfills. "1 pending" could mean creating a small index or updating millions of rows. `status` alone does not reveal blast radius, transactions, lock duration, or rollback feasibility. SQL preview and testing on representative data help answer those remaining questions.

## 8. Scenarios where `status` results are easily misinterpreted

### 8.1. Nothing pending because of connecting to the wrong database

The CLI points to development instead of staging; both share the same changelog, yet their histories differ. "0 pending" is only development's result. Verify the target database, schema, user, and URL, while avoiding exposing credentials in logs.

### 8.2. A new file has not been included yet

A file `004-new-discount.yaml` was committed, but the root changelog does not `include` it. Because the file is not in the loaded set, `status` does not display its changesets. Check the include graph and artifact/classpath.

### 8.3. An old changeset reappears

Perhaps `id`/`author` or `FILENAME` changed when a file was moved. Or the database/schema being used is not the original target, or the SQL was previously run manually without recording history. Do not retry immediately: compare the identifier triplet first.

### 8.4. `MARK_RAN` makes pending disappear while the object is still missing

A precondition with `onFail="MARK_RAN"` can create an `EXECTYPE=MARK_RAN` record without running the DDL. Afterward, `status` may stop treating the changeset as undeployed, even though the target object does not actually exist. Therefore, query the actual schema.

### 8.5. A rolled-back changeset becomes pending again

When rolling back through a Liquibase workflow, the history record of the rolled-back changeset is normally removed accordingly. If the changelog still contains it and filters still select it, the changeset may appear again as undeployed. Exact behavior depends on the version and rollback method.

### 8.6. Two `status` runs produce different results

Between two checks, another pipeline may have run `update`, altered history, or an operator may have changed filters. `status` is a **point-in-time snapshot**; it does not freeze the database and provides no immutable state guarantee for a future deployment.

## 9. Diagnostic table for unexpected results

| Symptom | Causes worth checking | Remediation |
|---|---|---|
| Too many pending changesets | Wrong database/schema; empty history; changed `FILENAME`; different changelog. | Verify JDBC URL, metadata, and identifier triplet. |
| Fewer pending than expected | File not included; filter excluded changesets; `MARK_RAN`; wrong target. | Check include tree, contexts/labels/dbms, and history. |
| 0 pending but schema is wrong | Schema drift, manual edits, `MARK_RAN`. | Inspect metadata and data, design remediation. |
| `status` shows pending but `validate` fails | Invalid changelog/identifier/checksum. | Fix validation errors before `update`. |
| SQL preview differs from expected changeset count | A changeset has multiple changes, DBMS/filters/preconditions apply. | Use the same configuration, read the actual SQL preview. |
| Cannot read changelog | Wrong path or missing file in classpath. | Check root path, includes, and artifact packaging. |
| Cannot read history | Incorrect privileges/schema/metadata table. | Check connectivity, permissions, and Liquibase config. |
| Old changeset reappears after moving files | Logical file path changed. | Cross-check `FILENAME` and `logicalFilePath`. |
| CI fails solely because pending entries exist | Gate criteria unsuitable for pre-deploy stage. | Compare against the expected list instead of requiring 0. |

When investigating, record the timestamp, ID, author, filename, filters, and environment; never place sensitive information into public logs.

## 10. Integrating `status` into CI/CD

A verified release pipeline can follow this sequence:

~~~mermaid
flowchart TD
    A[Checkout reviewed changelog] --> B[Validate with pinned Liquibase version]
    B --> C[Status --verbose on target database]
    C --> D[Match pending list against release]
    D --> E[Review update-sql and lock impact]
    E --> F[Test migration on representative DB]
    F --> G[Approve and run update]
    G --> H[Re-run status, check history and real schema]
    H --> I[Application smoke test]
~~~

### 10.1. Inputs must be consistent

| Component | Why keep it consistent? |
|---|---|
| Changelog commit/artifact | Changing code changes the changeset list or checksums. |
| Liquibase CLI/Core version | Parsing, validation, and SQL generation may change. |
| JDBC driver, extensions | Governs DBMS integration and how SQL is sent. |
| JDBC URL, database/schema | Determines which history is compared against. |
| Context and label filters | Determines the selected subset of changesets. |
| Resource/classpath | Affects includes and `FILENAME`. |
| Connection privileges | Affects reading history and deployment capability. |

### 10.2. Having pending changesets before deploy is not an automatic failure

If a release contains **5 new changesets**, `status` reporting 5 may be correct, whereas 0 could be abnormal because the pipeline is using the wrong commit or DB. The gate condition should compare **the expected list of IDs/authors/files**, not just compare the pending count against 0.

Check at least the following: whether any unexpected changesets exist; whether any expected changesets are missing; whether dependency order makes sense; whether moved files preserve their identifiers; and whether there is DDL sensitive to large data, locks, or downtime.

### 10.3. Verification is still required after deploy

Run `status` with the same config on the same database after `update`, then cross-check `DATABASECHANGELOG`, schema metadata, data correctness, and application smoke tests. Do not conclude overall success solely from "status = 0", especially when `MARK_RAN`, `runAlways`, or out-of-band changes exist.

## 11. Spring Boot and checking `status`

Spring Boot can be configured to run Liquibase on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/master.yaml
~~~

This is a configuration to **execute migrations at startup**, not "status-only inspection." If you want to check pending changesets **before** starting the application, use the CLI or a separately managed Liquibase integration against the exact changelog and target database; do not start the production application just to see how many are pending.

Points to manage:

1. Are the changelog and included files fully packaged inside the JAR/artifact?
2. Does the CLI resource path yield the same logical `FILENAME` as Spring Boot?
3. If multiple instances start concurrently, `DATABASECHANGELOGLOCK` coordinates Liquibase activity, but it does not lock all application DML.
4. If CI/CD already ran `update` before deploy, will the application still run Liquibase on startup? A clear policy is required.
5. If an `update` fails after an auto-committing DDL statement, history may lack the record even though the schema changed: `status` may still list that changeset. **Do not re-run blindly.**

## 12. Locks, transactions, and limits of a `status` result

Liquibase uses `DATABASECHANGELOGLOCK` to prevent multiple Liquibase processes from modifying the changelog/history on the same database simultaneously. Meanwhile, the DBMS has row locks, table locks, and DDL/schema locks for real transactions. The two kinds of locks serve different purposes.

Read-only query when investigating:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

If you see `LOCKED=true` or a command waiting, verify the active migration process before taking action. Do not arbitrarily run `releaseLocks` or edit the lock table just because `status` is slow; releasing the lock while an older process is still running can lead to overlapping deployments.

A `status` run does not freeze the schema/history; the database can change after the command finishes. When a deployment has strict requirements, enforce an approval workflow, environment protection, and a re-check close to `update` time.

## 13. Verified practice

**Goal:** observe pending entries on a fresh database, a partially deployed database, and a fully deployed database; confirm that `status` does not create business tables on its own.

### Phase A — Fresh database

1. Create a dedicated test database containing no production data.
2. Save the three-changeset changelog from section 4 in a practice project.
3. Configure Liquibase, the JDBC driver, and a test account.
4. Run `validate`, followed by `status` and `status --verbose`.
5. Record the pending list and verify that the business table `customer_record` was not created by the status step.

**Expected:** all three changesets are normally pending on a fresh database unless excluded by filters. Liquibase metadata initialization may depend on version/configuration, so at this step only assert that **business changesets are not applied**.

### Phase B — Partially deployed

1. On the test database, perform a verified run of the first two changesets `001` and `002` first; use a test changelog containing only those two while preserving their logical identifiers.
2. Switch back to the full three-changeset changelog and run `status --verbose`.
3. Predict that `003` is the pending changeset and cross-check `DATABASECHANGELOG`.
4. Verify whether the actual table and column correspond to `001` and `002`.

### Phase C — Fully deployed

1. Run `update-sql` and review the SQL statement that creates the index.
2. Run `update` on the test database.
3. Re-run `status --verbose` and query history; verify that `003` is recorded.
4. Verify that the `idx_customer_record_email` index actually exists.
5. Re-run `update` if safe and confirm it does not recreate the index from an already-completed ordinary changeset.

### Phase D — Detecting issues

On a **copy of the test data**:

- Move a changelog without preserving its identifier: observe why the changeset can reappear.
- Remove a new file from includes: observe why `status` does not see the new changeset.
- Change context/label filters: observe the pending set change.
- Manually drop an index on the copy: observe that `status` may still report nothing pending even though the index is gone.

### Pass criteria

- Explain the relationship between `status` and `DATABASECHANGELOG`, and recognize the identifier triplet.
- Know how to use `--verbose` to match the pending list against a release.
- Distinguish results across fresh, partially executed, and fully executed databases.
- Understand the impact of contexts, labels, DBMS, includes, and `logicalFilePath`.
- Do not confuse `status` with `validate`, SQL preview, schema inspection, or `update`.
- Do not treat a pending entry as sufficient reason to retry after an auto-committed DDL error.

## 14. Pre-release checklist

- [ ] Verify JDBC URL, database, schema, account, and environment.
- [ ] Use the exact root changelog, commit, artifact, and Liquibase/driver version.
- [ ] Keep context/label/DBMS filters consistent between checks and update.
- [ ] Run `validate` and resolve checksum/structure errors before updating.
- [ ] Run `status --verbose`, saving the ID/author/file list for review.
- [ ] Compare the pending list against the planned release, not just the count.
- [ ] Check the `include`/`includeAll` graph and files packaged inside the artifact.
- [ ] Cross-check `FILENAME` if any changelog was renamed/moved.
- [ ] Inspect changesets with `runAlways`, `runOnChange`, and preconditions.
- [ ] Review `update-sql` and test the migration on a database with representative history/data.
- [ ] Identify lock/transaction risks and the rollback/restore plan.
- [ ] After deploy, re-check `status`, `DATABASECHANGELOG`, schema, and data.
- [ ] Never manually edit history or release locks just to make `status` look "clean."

## 15. Self-check questions

1. What question does `status` answer, and does it execute business DDL/DML on its own?
2. How does `status --verbose` improve release review?
3. What is the changeset identifier triplet that Liquibase uses for history matching?
4. Why can changing `FILENAME` after moving a changelog create false pending entries?
5. Does `status` reporting 0 pending guarantee that tables and indexes still exist?
6. How do context/label/DBMS filters affect `status` results?
7. Why must you use the same connection and filters for `status` and `update`?
8. How do `validate`, `update-sql`, and `status` differ in purpose?
9. When a `MARK_RAN` precondition is applied, what misunderstanding can `status` cause?
10. Why must `runAlways`/`runOnChange` be evaluated separately?
11. Why should you not immediately retry a changeset after DDL may have auto-committed?
12. How do you detect a new changelog file that has not been included yet?
13. Why can different pending counts between development and staging be completely valid?
14. In CI/CD, why might 5 pending before a release be correct while 0 pending is suspicious?

## Conclusion

`status` is a core observational tool before and after deployment: it helps identify **which changesets Liquibase considers pending in the current changelog and scope**. By combining `--verbose`, the `id`/`author`/`FILENAME` triplet, and consistent context/label/DBMS settings, teams can catch many mistakes before running `update`. However, only conclude that a migration is safe after also reviewing `validate`, SQL preview, `DATABASECHANGELOG` history, actual schema/data, and testing on a representative database. This is the foundation enabling `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to support verified, traceable deployments with reduced risk across multiple environments.
