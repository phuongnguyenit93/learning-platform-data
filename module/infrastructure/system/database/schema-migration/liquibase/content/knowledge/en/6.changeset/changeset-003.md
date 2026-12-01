# Choosing Changeset Granularity and the Single-Purpose Principle

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, chapter **Changeset**, a critical design decision is: **how many database changes should go into a single changeset?** Overly large changesets are hard to verify and hard to recover from when deployment fails; changesets split down to every single SQL statement obscure business intent and dependency order. The right unit is usually **a change with a clear technical or business purpose that can be verified and tracked independently**.

Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Choosing the right changeset boundaries directly impacts safety during updates, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

After this lesson, you will be able to explain what makes a changeset "right-sized", decide when to group or split changes, design a migration sequence with dependencies, and evaluate transaction, table-locking, data, and rollback risks.

## 1. Distinguishing changelog, changeset, and change

A **changelog** is the document Liquibase reads to determine which changes to deploy. A changelog contains multiple **changesets**; each changeset can in turn contain one or more **changes** such as adding a column, creating a table, creating an index, updating data, or running a SQL statement.

Conceptual structure example:

~~~text
Changelog
├── Changeset A: create notification table
│   ├── createTable
│   └── createIndex
├── Changeset B: add status to customer
│   └── addColumn
└── Changeset C: migrate legacy status data
    └── update
~~~

Liquibase identifies a changeset primarily by the tuple **id + author + changelog path** (potentially affected by `logicalFilePath`), then checks history in the **DATABASECHANGELOG** table. Once a changeset is deployed and recorded, Liquibase stores execution metadata along with its **checksum**. On subsequent updates, Liquibase uses history and checksums to determine whether an executed changeset still matches its current definition.

Therefore, **a changeset is the unit of deployment history**: it does not have to equal one SQL statement, one complete feature, or one release. A single business requirement may require multiple changesets, whereas a single changeset may contain multiple changes serving one shared goal.

For example, to create a brand-new table cleanly, a team can place the table creation and its essential index in the same changeset if they deploy together, share a cohesive goal, carry low risk, and have a clear recovery path. Conversely, widening a column, transforming data, and dropping an old column should usually be split into independently verifiable steps.

## 2. Core principle: one changeset, one purpose

Try describing the changeset in one active sentence:

> "Add a nullable `tier` column to the `customer` table in preparation for customer classification."

This sentence states the **target**, the **impact**, and the **purpose**. If you have to string together unrelated clauses—such as "add customer column, drop log table, and modify promotion data"—that is a sign the changeset is taking on too many responsibilities.

A well-designed changeset should have these traits:

1. **A single purpose**: the changes inside serve one clear outcome.
2. **Evaluable boundaries**: reviewers can clearly state what the changeset will do and what proves it succeeded.
3. **Transparent dependencies**: it is clear what preconditions the changeset needs and what outcomes subsequent changesets depend on.
4. **Comparable risk**: avoid accidentally mixing a sub-second metadata operation with a multi-million-row data operation that may run for hours.
5. **Recoverable or backed by a recovery plan**: the impact of failure or reversal is understood.
6. **Immutable after release**: avoid editing the contents of a changeset already recorded in deployment history.

**"One purpose" does not mean "one SQL statement."** For instance, creating an empty table along with its basic index can be a sensible single unit. However, altering a schema and running a large data backfill usually differ in deployment timing, locking profile, and verification method, so splitting should be considered.

## 3. Criteria for deciding when to group vs. split

| Design question | Can group when | Should split when |
|---|---|---|
| Do the operations share the same goal? | Together they create one consistent structure or rule | They belong to unrelated business needs |
| Must they deploy at the exact same time? | Neither operation makes sense standalone in the release plan | Observation or an application rollout is needed between steps |
| Can they be verified by the same outcome? | One set of checks suffices to prove success | Schema and data need separate verification |
| Do they carry the same operational risk? | Runtime, locks, and blast radius are comparable | One step may lock a large table or run for a long time |
| Do they share the same rollback policy? | They can be reversed as one logical unit | One step rolls back automatically while another loses data if reversed |
| Do they share the same transaction behavior? | The DBMS supports consistent execution as expected | One change must run outside a transaction or auto-commits DDL |
| Do they have the same execution conditions? | They apply to the same set of environments and conditions | One step requires a different context, label, `dbms`, or precondition |
| Is keeping separate history worthwhile? | A combined history log remains easy to explain during investigation | You need to know precisely which phase ran in which environment |

This is a **decision framework**, not a rigid rule. Every changeset adds another ID, history row, checkpoint, and management overhead. Do not create dozens of changesets just because a new table has many columns; equally, do not cram dozens of operations together merely because they came from the same ticket.

Practical rule: **group operations closely bound in purpose and deployment timing; split when purpose, risk level, verifiability, or operational timing differ**.

## 4. Good fit for grouping: creating a new table with its index

Suppose the system needs a new **notification_outbox** table to store pending notifications. Because the table does not exist yet and holds no data, creating the table along with a timestamp lookup index can be one changeset with a clear purpose: "initialize outbox structure".

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-001-create-notification-outbox
      author: platform
      changes:
        - createTable:
            tableName: notification_outbox
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
              - column:
                  name: payload
                  type: VARCHAR(4000)
                  constraints:
                    nullable: false
        - createIndex:
            indexName: idx_notification_outbox_created_at
            tableName: notification_outbox
            columns:
              - column:
                  name: created_at
      rollback:
        - dropTable:
            tableName: notification_outbox
~~~

**Why can these be grouped?** The table and index are directly related; the index is built while the table is empty; verification centers on confirming the outbox structure matches the design. On a DBMS with appropriate DDL transaction support, the operations can be handled consistently in a single changeset.

**Limits to keep in mind:** You cannot assume every DBMS rolls back DDL transactionally. The rollback example above drops the entire table and any data generated later, so it is only appropriate when you have confirmed no data needs to be preserved. In environments with real data, a different recovery plan is needed instead of mechanically applying `dropTable`.

If the requirement is creating a large index on an existing table with hundreds of millions of rows, that is a different decision: the index may take a long time, require lock minimization, or use DBMS-specific syntax. In that case, split it into a dedicated changeset with its own monitoring and deployment window.

## 5. Good fit for splitting: expand schema, backfill data, tighten constraint

Suppose the **customer** table already exists in production with live data. The team wants to add a **tier** column to classify customers; all existing customers initially receive **STANDARD**, and eventually `tier` must be non-null.

If you lump adding the column, updating all rows, and adding `NOT NULL` into one changeset, the team can run into these problems:

- A huge backfill prolongs deployment time and raises lock or contention risk against application traffic.
- If the backfill fails, understanding the post-failure state is harder, especially on DBMSs that do not roll back DDL as expected.
- Old application instances may still insert rows with null `tier`, causing the `NOT NULL` step to fail.
- Schema rollback and data rollback behave differently; data generated after the migration can be lost when reversing steps.

An intentional plan cleanly separates into three changesets or three phases.

### Phase A — Expand: add backward-compatible column

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-010-customer-tier-expand
      author: platform
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: tier
                  type: VARCHAR(20)
~~~

This changeset does one job: add a nullable **tier** column. The old application can continue running. Verification checks that the column exists with the right data type and introduces no constraint that breaks existing write paths.

### Phase B — Backfill: populate legacy data

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-011-customer-tier-backfill
      author: platform
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: tier
                  value: STANDARD
            where: tier IS NULL
~~~

This changeset has its own purpose: populating missing values. The `WHERE` clause restricts updates to rows currently null; it does not turn the operation into a safe rollback. When data volume is large, **do not use a single massive `UPDATE` just because it is concise**. You can switch to a batched backfill job that throttles resource usage and proceeds only when the remaining unpopulated row count reaches 0. If an external tool outside Liquibase handles the backfill, explicitly document the responsibility boundary and completion evidence in the release process.

### Phase C — Contract: enforce constraint

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-012-customer-tier-not-null
      author: platform
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE tier IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: tier
            columnDataType: VARCHAR(20)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: tier
            columnDataType: VARCHAR(20)
~~~

This changeset has a single purpose: **locking in the data rule** once the system is ready. The precondition here checks that no null `tier` rows remain; if it fails, **HALT** stops the rollout instead of silently recording success. On large tables, a count query can be resource-intensive; choose a verification approach suited to the DBMS, table size, and deployment window.

Important: the three changesets in this example are presented separately to highlight each purpose. **Merely splitting into three changesets in one changelog does not create a time gap between phases.** If all three are passed to a single `update` run, Liquibase can execute them back-to-back. A real release plan normally deploys the updated application capable of writing valid `tier` values, completes the backfill, and only then runs the contract step in a later release. While write traffic is active, ensure no new null records appear between the check and applying the constraint.

### Why must rollback be thought through per phase?

- **Expand**: dropping the column to reverse may also wipe `tier` data already written, so only do this after evaluating the data.
- **Backfill**: you cannot safely revert every `STANDARD` value back to null, because that could mistakenly erase values legitimately updated later by the application. Accurate recovery requires a pre-prepared snapshot, audit log, or data strategy.
- **Contract**: dropping the `NOT NULL` constraint can serve as a structural rollback, though compatibility with the running application must still be checked.

A well-designed migration sequence separates what can be undone automatically, what requires conditional recovery procedures, and what can only move forward via a corrective migration.

## 6. How does changeset granularity relate to transactions?

Liquibase normally tries to execute each changeset within a single transaction when configuration and the DBMS allow; the **runInTransaction** attribute defaults to **true**. This gives operations inside the same changeset a chance to succeed or fail together.

However, there are three important limitations:

1. **Transactional capability depends on the DBMS and statement type.** Some DDL statements perform an implicit commit or do not roll back like normal DML.
2. **A changeset's transaction does not wrap the entire changelog by default.** If changeset A completes and changeset B fails, A may already be recorded in history and will not automatically roll back just because B failed.
3. **runInTransaction: false reduces atomicity guarantees inside the changeset.** It may be necessary for certain specialized statements, but if a changeset contains multiple statements and fails mid-way, the database may be left in a partial state requiring manual recovery.

Hence, choosing granularity is not merely about "fewer lines" or "more lines". You must understand **actual transaction boundaries**, lock hold duration, failure observability, and the recovery plan.

For example, creating an index using syntax that requires running outside a transaction on a specific DBMS should usually live in its own changeset, separated from other schema changes. Whenever choosing **runInTransaction: false**, document the technical reason, test behavior on the exact DBMS, and avoid chaining unrelated statements in the same changeset.

## 7. Preconditions: guarding each purpose's prerequisites

**Preconditions** let Liquibase check required conditions before executing a changeset. When each changeset has a single purpose, preconditions can also focus precisely on that purpose.

For instance, a constraint-enforcement step should only run when existing data already satisfies the rule. Splitting changesets allows the team to verify "column exists", "data has been backfilled", and then "safe to tighten constraint" at distinct checkpoints.

Notes:

- **onFail: HALT** is appropriate when a missing condition warrants investigation; it catches skipped steps or state drift.
- **MARK_RAN** can record a changeset as processed without executing its changes. Use it only when the changeset's semantics allow and you have confirmed the expected state genuinely exists. Using `MARK_RAN` arbitrarily to bypass errors can make history say "done" while the schema is still wrong.
- Preconditions do not replace transaction testing, do not automatically make SQL infinitely re-runnable, and do not guarantee deployed application logic is compatible.
- If a condition depends on environment, describe that nature explicitly; avoid hiding major differences across environments inside an overly generic changeset.

## 8. Checksums, identifiers, and immutability after deployment

Changeset granularity affects the **immutability boundary**: once a changeset has run, its contents are tied to a checksum in **DATABASECHANGELOG**. If you modify an operation inside a released changeset and alter its checksum, Liquibase may raise a validation error in environments where it already ran.

With an overly large changeset, even a tiny tweak affects the historical definition of the entire unit. Therefore:

- Assign meaningful, stable **id** values paired with consistent **author** and changelog paths.
- Never reuse an `id` to rewrite an old goal. When new requirements arrive, normally create a new changeset.
- Keep dependency order clear. Do not reorder or edit already-deployed migration content in ways that cause history divergence.
- Avoid using **clear-checksums** or **validCheckSum** as a routine shortcut to bypass errors from editing old changesets. These mechanisms require verified justification and do not automatically re-sync the schema.
- Only apply **runOnChange** when intentionally managing an object meant to be recreated or replaced, such as certain views or stored procedures; do not treat it as a trick to keep a large schema changeset freely editable.

Connecting this to granularity: **changes with different lifecycles and update policies should have separate changeset boundaries**. For example, a replaceable view definition should generally not be mixed with a one-time column addition or data deletion migration.

## 9. Reasonable granularity in common scenarios

| Scenario | Design suggestion | Reason |
|---|---|---|
| Creating a new table with keys and basic indexes | Can be grouped into one changeset | Single structural initialization goal, little initial data |
| Adding two columns serving the same new concept | Can be grouped if deployed and rolled back together | Same data model change |
| Adding a column then updating millions of records | Should split schema and backfill | Different runtime, locking, verification, and rollback profiles |
| Changing a data type with risk of data loss | Separate changeset, needs a data migration plan | May require compatibility checks, backups, and recovery steps |
| Creating a large index on an active table | Should be separated from other changes | Has distinct operational and DBMS-specific requirements |
| Small reference data change following one rule | Related rows can be grouped | Single purpose and uniform verification |
| Dropping an old column after application cutover | Separate changeset, released later | Must confirm application no longer depends on it |
| Two distinct features releasing together | Usually separate changesets | Easier traceability, testing, and independent fixes |
| Updating a view with `runOnChange` | Separate from non-rerunnable schema migrations | Different execution policy |

There is no rigid quota like "maximum 3 changes per changeset" or "maximum 50 lines of SQL". Granularity must be justified by **purpose and operational boundaries**.

## 10. How to design a group of changesets before writing YAML

For a real migration requirement, you can follow this sequence:

1. **Write the end goal** as a verifiable statement, such as "every customer has a valid tier".
2. **List intermediate states** to reach: add column, update application to write data, backfill, check nulls, tighten constraint.
3. **Identify dependencies**: tightening the constraint requires normalized data and an application that no longer writes nulls.
4. **Flag risks** for each step: locking, data volume, data-loss potential, execution time, rollback feasibility.
5. **Choose changeset boundaries** wherever independent verification is possible, a different release window is needed, or error-handling policies differ.
6. **Assign stable IDs and authors**, writing changelog contents in dependency order.
7. **Write preconditions and rollbacks/recovery plans** for each changeset, avoiding destructive data-dropping rollbacks without safeguards.
8. **Test both fresh-install and upgrade paths** before deploying across multiple environments.

Decision diagram example:

~~~text
A new change
       |
       v
Does it share the same purpose as adjacent changes?
       |
      No ----> Split changeset
       |
      Yes
       v
Does it differ in deployment timing, lock risk,
transaction behavior, or recovery policy?
       |
      Yes ----> Split changeset
       |
      No
       v
Can it be verified as one clear unit?
       |
      Yes ----> Can group
       |
      No ----> Clarify boundaries, then split
~~~

The diagram only aids the decision. Reviewers still need to account for data size, the actual DBMS, and application impact.

## 11. Verifying before entering CI/CD

With Liquibase CLI, common verification steps are:

~~~bash
liquibase validate
liquibase update-sql
liquibase status --verbose
~~~

**validate** checks changelog validity and validation rules supported by Liquibase. **update-sql** previews the planned SQL statements, while **status --verbose** helps identify unapplied changesets. Commands must use the connection, changelog, and Liquibase version matching the test environment.

When testing a migration, cover two cases:

- **Empty database**: run the entire changelog to verify a fresh schema can be built from scratch.
- **Database with prior history**: use a representative copy of a previous version's state to confirm the upgrade path runs cleanly, checksums match, and data is preserved.

In CI/CD, promote the same changelog artifact from test environments through release environments. For multi-phase migrations, the pipeline or release plan must establish proper gates to deploy the application, run backfills, and check preconditions before tightening constraints. Never let a single `update` accidentally run all phases while the application is not ready.

With Spring Boot, Liquibase can run on application startup. If multiple instances start simultaneously, clearly designate which process owns migrations or control concurrency, ordering, and startup outcomes. Liquibase includes a changelog lock mechanism, but locking does not replace a release plan or application compatibility checks.

## 12. Changeset granularity review checklist

Before merging a migration, reviewers should be able to answer:

- Can the changeset's purpose be stated in one clear sentence?
- Does every change inside serve that purpose?
- Should any operation be split out because it needs a different deployment schedule, condition, or rollback?
- If the changeset runs partially and then fails, what could the actual database state look like on the target DBMS?
- Does any operation cause long locks, full large-table scans, data loss, or require a batched job?
- Have already-released changesets been left untouched to avoid checksum errors?
- Are names, `id`, `author`, paths, and dependency order stable and easy to trace?
- Do preconditions check the right condition, and does failure halt deployment when needed?
- Is the rollback genuinely safe for data created after deployment; if not, what is the recovery plan?
- Was the upgrade path tested against a database with history, rather than only building from an empty database?

**Conclusion:** Choosing changeset granularity means choosing a meaningful unit of change management. A changeset should be small enough to reason about, verify, and handle on failure independently, yet cohesive enough that tightly coupled operations serving one purpose are not fragmented. When those boundaries accurately reflect data dependencies, transactions, rollbacks, and release cadence, Liquibase history becomes easier to verify and migrations via Spring Boot or CI/CD become safer and far more traceable.
