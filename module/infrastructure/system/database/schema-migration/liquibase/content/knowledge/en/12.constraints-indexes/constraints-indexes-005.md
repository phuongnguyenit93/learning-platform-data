# Adding or Dropping NOT NULL Constraints

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, chapter **Constraints and Indexes**, a **NOT NULL** constraint ensures that a column cannot store the SQL **NULL** value. It is a vital data integrity rule, yet enabling or removing it on a table with existing data must be designed as a **verified migration**: checking old rows, coordinating new write paths, evaluating table locks, choosing deployment timing, and preparing rollbacks.

Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history in **DATABASECHANGELOG**. For existing columns, the two direct change types are **addNotNullConstraint** and **dropNotNullConstraint**. This lesson explains how they differ from the **nullable** attribute at column creation time, when to use them, steps for handling existing data, and how to apply them across environments, including integration with Spring Boot or CI/CD.

After this lesson, learners can: explain precisely what NOT NULL controls; write YAML changesets to add/drop the constraint; detect NULL data prior to changes; structure migrations using the expand–backfill–contract model; construct state-aware rollbacks; and verify both schema metadata and write behavior.

## 1. What Does NOT NULL Protect?

In SQL, **NULL** usually represents an unknown, missing, or not-applicable value. It is **different** from an empty string, zero, `false`, or a string containing the text `"NULL"`.

Example table with data:

| customer_id | contact_channel | Meaning |
|---|---|---|
| 101 | EMAIL | Known contact channel |
| 102 | SMS | Known contact channel |
| 103 | NULL | Not yet determined |
| 104 | *(empty string)* | Has an empty string value, not NULL in most DBMSs |

When setting **contact_channel NOT NULL**, the database must reject write operations that produce a SQL NULL in this column. Because the rule is enforced at the database layer, it protects even write paths that bypass application validation, such as JDBC scripts, batch jobs, or direct SQL.

**NOT NULL does not automatically guarantee business-valid values.** A `VARCHAR` column with `NOT NULL` can still store empty strings or values outside the allowed set. If only `EMAIL` or `SMS` should be accepted, a **CHECK constraint**, lookup table, or appropriate business validation may be needed. Likewise, `NOT NULL` does not guarantee **uniqueness** and does not create an index.

Some DBMSs interpret values specially. For instance, Oracle typically treats empty strings as NULL for relevant string types. Therefore, if empty-string behavior matters, test on your exact target DBMS and version.

## 2. Distinguishing NOT NULL, Default Values, and the nullable Attribute

Three concepts are frequently confused:

| Concept | Purpose | Primary Effect |
|---|---|---|
| **NOT NULL** | Forbids storing NULL in a column | Violating INSERT/UPDATE operations fail |
| **DEFAULT** | Supplies a value when a write omits the column per DBMS rules | Can automatically populate a value for new INSERTs |
| **nullable: false** in Liquibase column definitions | Declares a NOT NULL constraint when creating or adding a column | Becomes a schema property after the migration is applied |

For example, when **creating a new table**, nullability can be declared right inside the column definition:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer-profile"
      author: "platform"
      changes:
        - createTable:
            tableName: customer_profile
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: contact_channel
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
~~~

This specifies `NOT NULL` from table creation; no historical data exists yet, so backfilling is unnecessary.

For an **existing column** that currently allows NULL, changing the constraint is expressed via **addNotNullConstraint**. To allow NULL again, use **dropNotNullConstraint**. These two operations modify the schema; they do not inherently mean "fix all old data."

Specifically, **DEFAULT does not replace NOT NULL**. A column with `DEFAULT 'EMAIL'` can still accept NULL if the column allows NULL and an application explicitly passes NULL. Conversely, a `NOT NULL` column without a `DEFAULT` requires the writer to supply a valid value whenever the database lacks an automatic value-generation mechanism.

## 3. Before Adding NOT NULL: Verify Data State

Suppose the **customer** table already exists with a nullable **contact_channel VARCHAR(20)** column. The team wants to ensure all customers have a contact channel.

First, inspect existing NULL data:

~~~sql
SELECT COUNT(*) AS null_count
FROM customer
WHERE contact_channel IS NULL;
~~~

If the result is greater than 0, enabling `NOT NULL` will hit a data barrier: the database cannot confirm that all rows satisfy the new rule. In operations, never simply add the constraint and expect Liquibase to know what value customers with NULL should receive.

You must answer:

1. **What does the current NULL mean?** Unknown, not yet collected, or not applicable?
2. **Is there a business-valid replacement value?** Do not assign `EMAIL` by default to every customer merely to satisfy `NOT NULL` if it does not reflect real data.
3. **Is any system still writing NULL?** REST APIs, message consumers, data imports, batch jobs, or older application instances?
4. **What are the table size and write frequency?** A full-table `UPDATE` and `ALTER COLUMN` can generate heavy load.
5. **If rollback is needed, can original data be restored?** Replacing NULL with a synthetic placeholder can destroy information about the original state.

If business rules allow storing **UNKNOWN** to represent undetermined values, that is a distinct data convention from SQL NULL and must be agreed upon and documented. If no valid value exists, you may need to keep the column nullable or adjust the data design instead of forcing `NOT NULL`.

## 4. Adding NOT NULL with addNotNullConstraint

Once you confirm the column exists, data has zero NULLs, and all write paths are compatible, you can write the changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-customer-contact-channel-not-null"
      author: "platform"
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: customer
            columnName: contact_channel
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE contact_channel IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(20)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(20)
~~~

**Part-by-part explanation:**

- **tableName** and **columnName** specify the target column; if using multiple schemas, set **schemaName** appropriately.
- **columnDataType** describes the current column type so Liquibase has the metadata needed to generate DDL when the DBMS requires it. The value must match the actual schema to avoid inadvertently altering the data type.
- **columnExists** detects missing migration dependencies or targeting the wrong database/schema.
- **sqlCheck** requires the NULL row count to be 0; **onFail: HALT** stops execution if data is not ready.
- **rollback** drops `NOT NULL`, returning the column to its pre-migration nullable state (assuming the column originally was nullable).

**Preconditions do not replace database constraints.** If the application writes continuously, a NULL row can arrive after `sqlCheck` counts and before `ALTER` executes. In that event, the `ALTER` statement still protects integrity and may fail. Eliminate NULL write sources via application rollout planning and choose a suitable deployment window. A pre-migration count cannot be treated as an absolute safety guarantee.

### Generated SQL Depends on the DBMS

In PostgreSQL, the intent above typically translates to:

~~~sql
ALTER TABLE customer
ALTER COLUMN contact_channel SET NOT NULL;
~~~

On other DBMSs, the operation may use **MODIFY COLUMN**, **ALTER COLUMN** with full data type specification, or engine-specific DDL. Thus, Liquibase YAML expresses the intent uniformly, but **does not guarantee every database engine generates or executes the exact same SQL**.

## 5. Dropping NOT NULL with dropNotNullConstraint

Suppose starting in a new release, **contact_channel** becomes optional. The team wants to accept customers who have not specified a contact channel.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-customer-contact-channel-nullable"
      author: "platform"
      changes:
        - dropNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(20)
      rollback:
        - addNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(20)
~~~

After applying:

- The database accepts NULL in the column per DBMS rules, provided no other constraint forbids it.
- Existing non-NULL values **are not automatically deleted**.
- No default value changes occur unless another migration alters `DEFAULT`.
- Applications and API contracts must tolerate receiving `null` when reading data once new write paths begin storing NULL.

Equivalent SQL example in PostgreSQL:

~~~sql
ALTER TABLE customer
ALTER COLUMN contact_channel DROP NOT NULL;
~~~

**Rollback hazard:** Once `NOT NULL` is removed, new records can be saved with `contact_channel` as NULL. If you roll back the changeset by re-adding `NOT NULL`, the rollback **will fail** as long as any NULL rows exist. Therefore, declaring a rollback in YAML does not mean reversal is always guaranteed to succeed: before rolling back, inspect and remediate any NULL data created while the column was nullable.

For live applications, review backward compatibility before dropping the constraint. Legacy code paths might assume the field is never null and fail when encountering NULL in new rows. Release ordering between application and schema should follow the actual data contract.

## 6. Phased Rollout Scenario for Adding NOT NULL

For tables with existing data, the safe pattern is usually **expand → update write paths → backfill → contract**. A business goal like "every customer must have a `contact_channel`" can be split across multiple verified changesets or deployment waves.

### Phase A — Expand: Add a Nullable Column

If the column does not exist yet, start with a change compatible with old application code:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-customer-channel-expand"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: contact_channel
                  type: VARCHAR(20)
~~~

The new column permits NULL during the transition phase. After running it, verify the schema truly has the column and expected data type. If the column already existed, **do not add it again**—start from the data-audit step.

### Phase B — Update All Write Paths

New application versions must write a valid `contact_channel` when creating or updating a customer. External write sources must also be audited:

- Do APIs or batch imports send `contact_channel`?
- Do consumers processing older messages write NULL?
- Does the ORM populate a valid value automatically, or still emit `INSERT` with explicit NULL?
- Are older application versions still running during a rolling deployment?
- Is the fallback value business-accurate, or should creation be rejected when the field is missing?

During rollout, the column typically must stay nullable until **every write source** stops producing NULLs, or another verified compatibility strategy is active. Testing only one new Spring Boot instance is insufficient while old instances run alongside it.

### Phase C — Backfill Legacy Records

If business rules permit converting NULL to an explicit value such as **UNKNOWN**, a data changeset can be used:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-021-customer-channel-backfill"
      author: "platform"
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: contact_channel
                  value: UNKNOWN
            where: contact_channel IS NULL
~~~

**UNKNOWN must be a business-accepted value**, not merely a trick to pass database validation. On large tables, updating all NULL rows in one statement can create a long transaction, hold locks, spike WAL/redo logs, strain replication, and hurt performance. You may need primary-key batching or an external backfill job with checkpointing, monitoring, and remaining-row verification.

If backfilling is performed by a job outside Liquibase, the pipeline must obtain proof of job completion before deploying the constraint. **The mere presence of a backfill changeset does not prove data is valid** if backfilling is asynchronous, partially failed, or NULL writers remain active.

### Phase D — Contract: Add NOT NULL

Once all write sources comply and legacy data is resolved, run the **addNotNullConstraint** changeset as in Section 4, with a `COUNT(*) = 0` precondition. Some systems also observe a soak period to verify the NULL row count does not climb back up.

Note: **splitting into multiple changesets in one changelog does not create a time gap between phases**. If they are all in one artifact and eligible to run in a single `update` invocation, Liquibase executes them sequentially right away. You must design stopping points via release strategy, labels/contexts, changelog scoping, or controlled migration jobs so `contract` never runs before application rollout and backfill are genuinely complete.

## 7. addNotNullConstraint with defaultNullValue: When to Use It?

Liquibase provides the **defaultNullValue** attribute on **addNotNullConstraint** for supported versions and DBMSs. This attribute means **updating existing NULL values to a specified value before applying NOT NULL**; it is **different** from configuring a column `DEFAULT` for future `INSERT`s.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-030-task-priority-not-null"
      author: "platform"
      changes:
        - addNotNullConstraint:
            tableName: task
            columnName: priority
            columnDataType: INTEGER
            defaultNullValue: "0"
      rollback:
        - dropNotNullConstraint:
            tableName: task
            columnName: priority
            columnDataType: INTEGER
~~~

On an `INTEGER` `priority` column, this example intends to assign **0** to currently NULL rows before setting `NOT NULL`. Verify that **0** is business-valid and inspect the actual SQL generated by your Liquibase/DBMS version.

**Do not equate defaultNullValue with defaultValue or addDefaultValue:**

| Mechanism | Existing NULL Data | New INSERT Omitting the Column |
|---|---|---|
| **defaultNullValue** in addNotNullConstraint | Can be updated to the specified value during migration | Does not set a persistent column DEFAULT |
| **addDefaultValue** | Normally does not alter stored data | Can receive the default on qualifying INSERTs |
| **addNotNullConstraint** without defaultNullValue | Does not fix old NULLs; fails if violating data exists | Forbids storing NULL, but does not generate replacement values |

For large datasets or strict value-provenance auditing, consider separating backfill from constraint modification for easier runtime control and rollback. `defaultNullValue` expresses small/concise cases cleanly, but does not automatically solve performance, business-logic, or original-data recovery challenges.

If backfilling replaced NULL with `0`, rolling back solely by **dropping NOT NULL** does not restore the old NULLs; accurately reverting data requires an original data source or a way to identify exact modified rows. Setting every `0` back to NULL would be wrong if valid `priority = 0` records already existed beforehand.

## 8. Diagnosing Errors and Pre-Constraint Conditions

A `NOT NULL` change can fail despite valid YAML syntax. Distinguish the causes:

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Precondition COUNT(*) is non-zero | Legacy data still contains NULL | Check row counts, backfill logic, and active write paths |
| columnExists fails | Missing migration dependency, wrong schema/table/column | Verify migration order, `schemaName`, and connection target |
| ALTER COLUMN fails with NULL error | NULL arrived between check and ALTER, or check scoped wrong | Stop violating writers, re-query data, and inspect transactions |
| DDL unsupported by DBMS as expected | DBMS/Liquibase version differences | Check `update-sql` and compatibility matrix |
| SQL reports wrong column type | `columnDataType` mismatch or DBMS requires full definition | Compare catalog metadata and generated SQL |
| ALTER blocks for too long | Table locks, open transactions, or expensive validation | Monitor locks, active queries, and maintenance window |
| After dropping NOT NULL, INSERT still fails | Another CHECK constraint, trigger, permission/validation, or app block | Check schema, triggers, logs, and actual SQL |
| Rollback of drop NOT NULL fails | NULL rows were created while column was nullable | Inspect and remediate data via approved plan |

**Preconditions should reflect real prerequisites** rather than serving as a trick to skip a failing migration. For example, using **onFail: MARK_RAN** when NULL data remains marks the changeset as executed even though the constraint does not actually exist. When `NOT NULL` is mandatory, **onFail: HALT** is usually proper to prevent history from diverging from the schema.

If the database already has `NOT NULL` from prior manual work, investigate why and agree on how to reconcile history. Never edit **DATABASECHANGELOG** rows directly to trick Liquibase.

## 9. Rollback: Dropping vs. Re-Applying Constraints Carry Different Risks

Rolling back an **add NOT NULL** operation is usually **dropNotNullConstraint**. Removing a constraint to return to nullable is relatively clean at the schema level, though the application may already rely on `NOT NULL`; verify application compatibility.

Rolling back a **drop NOT NULL** operation is usually **addNotNullConstraint**, which carries higher risk: once the column allowed NULL, new data may contain NULLs. A syntactically valid rollback command can still fail because the data no longer satisfies the condition.

Guidance table:

| Forward Migration | Prior State | Meaningful Rollback | What Must Be Verified |
|---|---|---|---|
| Add NOT NULL | Nullable column, non-NULL data | Drop NOT NULL | Whether the post-rollback application accepts NULL |
| Drop NOT NULL | NOT NULL column | Re-add NOT NULL | Whether new NULLs were inserted while nullable |
| Backfill NULL → UNKNOWN | Legacy NULL rows existed | Restore original data from trusted source | Cannot blindly flip every UNKNOWN back to NULL |
| Add nullable column then tighten NOT NULL | Column did not exist | Phase-dependent: drop constraint, handle data, possibly drop column | Dropping column can lose newly created data |

**Rolling back one changeset does not mean reverting an entire release.** If subsequent changesets have already run, the database may still hold later constraints or data produced by later steps. Recovery plans must account for reverse ordering, dependencies, application versions, and acceptable downtime windows.

Ideally, test rollback on a representative database containing data created both before and after the migration. Never test rollback in production just to prove syntax works.

## 10. Different DBMSs Implement NOT NULL Differently

Liquibase attempts to generate database-appropriate SQL, yet DDL syntax differences, locking, and version limitations remain a migration design responsibility.

| DBMS | Typical SQL Form or Characteristics | Risks to Consider |
|---|---|---|
| **PostgreSQL** | ALTER TABLE ... ALTER COLUMN ... SET NOT NULL / DROP NOT NULL | May scan table and acquire DDL locks; duration and mechanism depend on version/structure |
| **MySQL/MariaDB** | Often uses MODIFY/CHANGE COLUMN with type and nullability definition | May rebuild table or choose different DDL algorithms depending on version/engine |
| **Microsoft SQL Server** | ALTER TABLE ... ALTER COLUMN &lt;type&gt; NOT NULL/NULL | Must specify full type; may hit dependencies, schema locks, and existing limitations |
| **Oracle** | MODIFY column with NULL/NOT NULL syntax, with validate/novalidate mechanisms in some contexts | DDL/transactions and validation differ from PostgreSQL; verify exact behavior |
| **SQLite or specialized DBMS** | May not support altering nullability directly via simple ALTER | May require table recreation or Liquibase/DBMS-specific handling |

Examples in the table provide **technical orientation**, not a syntax guarantee for every version. SQL generated cleanly by **update-sql** does not guarantee fast execution or lock-free behavior on a real table.

Especially on large tables:

- Verifying every row is non-NULL may require a table scan or rely on DBMS-specific optimizations.
- `ALTER` may acquire locks impacting `SELECT`/`INSERT`/`UPDATE` depending on lock mode and DBMS.
- Long-running application transactions can significantly extend DDL lock wait times.
- When a DBMS does not support transactional DDL rollback, partial changes or `ALTER` failures require specific investigation and recovery.
- A maintenance window or dedicated online schema change workflow may be necessary for very large tables with high availability requirements.

Do not add DBMS-specific DDL options into changelogs based on guesswork. If custom SQL or extensions are needed, explicitly document supported versions, `dbms`, transaction requirements, and the corresponding rollback plan.

## 11. Observing Reality: Right Schema and Right Data

After enabling `NOT NULL`, obtain at least **two independent pieces of evidence**: schema metadata confirms the column is non-nullable, and write paths truly cannot insert NULL data.

### Querying Data

~~~sql
SELECT COUNT(*) AS null_count
FROM customer
WHERE contact_channel IS NULL;
~~~

Expected: **0**. This query only reflects data at read time; without `NOT NULL` enforced, concurrent writers could still introduce NULL afterward.

### Example Metadata Query for PostgreSQL

~~~sql
SELECT column_name, is_nullable, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
  AND column_name = 'contact_channel';
~~~

When `NOT NULL` is active, **is_nullable** typically indicates the column does not allow NULL. SQL and metadata representation differ on other DBMSs; query your target database's catalog.

### Testing INSERT or UPDATE Behavior

In a **test database**, attempt to write NULL into the column:

~~~sql
INSERT INTO customer (id, contact_channel)
VALUES (900001, NULL);
~~~

If other required columns are supplied and `contact_channel`'s `NOT NULL` is active, the database must reject the operation. When testing on tables with triggers, defaults, other constraints, or multiple required columns, construct a valid fixture so you know precisely which constraint raises the error.

In environments with live traffic, never insert test data directly into production to verify constraints. Rely on representative databases, DDL output, and monitoring.

## 12. Verifying with the Liquibase CLI

Basic commands to use when preparing migrations:

~~~bash
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **--version** confirms the actual Liquibase binary being executed.
- **validate** checks changelog structure and engine-supported validation rules.
- **status --verbose** lists changesets pending deployment.
- **update-sql** previews the SQL expected for the connected DBMS, including `ALTER` clauses and column type details.

After review and testing on a representative database, you can run:

~~~bash
liquibase update
~~~

Configure URL, credentials, schema, changelog, contexts, and labels accurately. Never put passwords in changelogs or release logs. After `update`, inspect **DATABASECHANGELOG**, column metadata, and data/`null_count`.

Notes:

- Passing `validate` does not prove existing data satisfies `NOT NULL`.
- `update-sql` displays the SQL plan, not lock duration when executing against a real table.
- If a precondition fails, `update` may stop before DDL runs; watch for this protective stop in logs.
- Test both a **brand-new** database and an **upgraded legacy** database. Fresh builds have no NULL rows, whereas production may have violating historical data.
- To verify rollback, run version-appropriate `rollback`/`rollback-sql` commands on a **test database**, and inspect state afterward.

## 13. Spring Boot and CI/CD Integration

Spring Boot can launch Liquibase at application startup, for example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

If an **addNotNullConstraint** changeset fails because NULL rows remain or the DBMS disallows the `ALTER` in its current state, schema updating errors out and can prevent the application from starting as expected. Therefore, `NOT NULL` migrations must be coordinated as part of the application release, not merely merged as an isolated YAML file.

A safe deployment sequence:

1. **Verify current schema and data**: column type, NULL row count, total rows, write rate, and database/version.
2. **Align business rules**: which values are truly required; whether an `UNKNOWN` fallback is acceptable.
3. **Update applications and writers** to stop producing NULLs, including across rolling deployments.
4. **Backfill legacy data** using a scale-appropriate method; record results and completion criteria.
5. **Run validate and update-sql** with the exact Liquibase/DBMS versions of the target release environment.
6. **Apply NOT NULL** using a verified changeset with preconditions, in controlled release order.
7. **Verify metadata and data post-update**, while monitoring write errors, locks, latency, and replication.
8. **Record artifact, commit, Liquibase version, and results** for traceability if rollback or remediation becomes necessary.

In multi-instance systems, Liquibase's migration locking coordinates concurrent update processes, **but does not automatically make new changes compatible with old application instances**. Specifically during rolling deployments, an old instance still writing NULL will fail once `NOT NULL` is enabled. A dedicated CI/CD migration job can serve as a controlled gate before deploying application instances, provided the release plan preserves compatibility order.

Contexts/labels in Liquibase can select changesets per deployment phase, but verify filters are actually passed at runtime. Omitting a filter in certain setups can run a broader set of changesets than intended; never rely on labels as the sole barrier preventing `contract` from running prematurely.

## 14. Changeset Immutability and Deployment History

Once a changeset executes successfully, Liquibase records it in **DATABASECHANGELOG**, including changeset identity and checksum. If an old changeset is later edited, environments that already ran the prior version can hit a **checksum validation error**.

For instance, if an initial changeset added a nullable column and was later edited in place to `nullable:false` under the same ID, deployed environments have history diverging from the new definition. Standard release practice is:

- Leave already-deployed changesets untouched.
- Add a new changeset using **addNotNullConstraint** once data is ready.
- If NULL needs to be permitted again later, create a new changeset using **dropNotNullConstraint**.
- Keep ID, author, and changelog path stable; avoid accidental identifier shifts.
- Use controlled checksum-handling mechanisms only after identifying root causes; never run **clear-checksums** to bypass an uninvestigated historical edit.

A changeset marked as executed does not guarantee the schema remains valid forever if manual DDL changes occur. Combine Liquibase history with database privileges, schema drift checks, and change-management governance.

## 15. Verified Hands-On Exercise

**Scenario:** The `customer` table has a nullable `contact_channel VARCHAR(20)` column. Some old rows contain NULL. Starting in the new release, every customer must have a valid `contact_channel`.

**Step 1 — Assess current state**

- Query `COUNT(*) WHERE contact_channel IS NULL` and record the count.
- Determine whether `UNKNOWN` is a business-acceptable value or real data must be re-collected.
- Audit the current application, batch/import jobs, consumers, and write sources capable of passing NULL.

**Step 2 — Prepare changes**

- Author a dedicated backfill changeset if rows need remediation.
- Author an `addNotNullConstraint` changeset with preconditions to halt while NULLs remain.
- Author a `dropNotNullConstraint` rollback and document the limits of rolling back backfilled data.
- If the table is very large, document the batching strategy and estimated runtime based on realistic tests.

**Step 3 — Test on an upgraded database**

- Seed a test database with NULL data resembling the live environment.
- Run `validate`, inspect `update-sql`, and test the backfill.
- Confirm `null_count` reaches 0; test a standard application write flow.
- Apply `NOT NULL`, check `is_nullable` metadata, and test `INSERT NULL` in a valid fixture; the database must reject it.

**Step 4 — Test dropping the constraint**

- Run a `dropNotNullConstraint` changeset on a matching test database.
- Verify metadata becomes nullable and test writing NULL in a valid case.
- Before rolling back `dropNotNullConstraint`, insert a new NULL row; observe that the rollback's `addNotNullConstraint` cannot succeed until the violating row is handled.

**Step 5 — Summarize evidence**

Record changeset IDs, migration duration, actual SQL, before/after NULL counts, metadata state, and rollback outcomes. Learners should explain why invalid data must be resolved before applying the constraint, and why a schema rollback does not automatically restore original data.

## 16. Pre-Merge Review Checklist

Before approving a migration adding or dropping `NOT NULL`, reviewers should confirm:

- Exact table, schema, column, and current **columnDataType** are identified.
- Initial column state is known: nullable or `NOT NULL`.
- Business intent is documented; `NOT NULL` is not masking uncleaned data.
- NULL row count and backfill strategy correctness have been verified.
- All new write paths are confirmed to have stopped producing NULL before enabling the constraint.
- If **defaultNullValue** is used, it is distinguished from a persistent `DEFAULT` and update load has been checked.
- Preconditions use **HALT** when data fails checks, avoiding marking changesets run while the schema is incorrect.
- Generated `ALTER` SQL for the exact DBMS/Liquibase version has been reviewed for locks and transactions.
- Migration was tested on a database with representative history and data, not only an empty database.
- Rollback restores the original schema state accurately; if rolling back from nullable to `NOT NULL`, new NULL data handling is addressed.
- Application compatibility before/after the change is verified, especially for rolling deployments.
- Existing historical changesets remain untouched, avoiding checksum drift.
- CI/CD records execution history and includes both metadata and data verification steps.

**Conclusion:** **addNotNullConstraint** converts an existing column to require a value; **dropNotNullConstraint** allows the column to accept NULL again. The reliability of both operations lies not in how short the `ALTER TABLE` statement looks, but in applying them at the exact **moment data and applications are ready**. By designing backfills, preconditions, DBMS-specific verification, and state-aware rollbacks, teams manage `NOT NULL` constraints in Liquibase in a controlled, traceable, and safe manner across environments.
