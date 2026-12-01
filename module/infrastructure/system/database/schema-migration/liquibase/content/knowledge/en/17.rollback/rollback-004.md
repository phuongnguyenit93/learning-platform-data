# Marking Checkpoints with `tag` and the `tagDatabase` Change Type in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Rollback** chapter focuses on how to set a **database state checkpoint (tag)**, specifically the difference between the **`liquibase tag` command** and the **`tagDatabase` change type** inside a changelog.

Tags are useful when you need to state clearly: *"If the new release hits an error, the database must return to its state at this verified checkpoint."* However, a tag only marks a boundary **in Liquibase execution history**; it is **not a data copy, does not automatically generate rollbacks for every changeset, and does not guarantee the system returns to its prior business state**.

The goal of this lesson is to know how to choose a tagging approach, read tag metadata in `DATABASECHANGELOG`, preview rollback scope, verify revertibility, and build a traceable release/CI/CD workflow.

## 1. What Does a Tag Mark?

Liquibase tracks executed changesets in the **DATABASECHANGELOG** table of the target database. A changeset is normally identified by **id**, **author**, and **changelog path**; the history table also stores execution timestamp, ordering, checksum, and execution type.

A **Tag** is a label attached at a **point in that history**, for example:

- `release_2026_11_19`: schema checkpoint for a release;
- `before_customer_status_not_null`: state prior to tightening a constraint;
- `baseline_v2`: confirmed checkpoint in a database onboarding process;
- `staging_candidate_17`: test checkpoint in a staging database.

Visualizing history:

~~~text
State S0
    |
    v
changeset 001: create customer table         -> S1
    |
    v
changeset 002: add status column             -> S2
    |
    +---- TAG: release_1_0 -------------------+
    |                                        |
    v                                        |
changeset 003: backfill status               -> S3
    |                                        |
    v                                        |
changeset 004: add NOT NULL                  -> S4
                                             |
rollback to release_1_0  <-------------------+
  goal: reverse changes after boundary S2
~~~

In this example, **rolling back to the tag** aims to remove the effects of changesets after the marker, while changesets belonging to state S2 stay outside the rollback scope. How Liquibase handles **the `tagDatabase` metadata row itself** during rollback may depend on the tagging mechanism, Liquibase version, and related options; verify on your exact version rather than assuming from a diagram alone.

**Tags belong to the target database**, not a Git tag that automatically syncs across environments. The same tag name on development, staging, and production may represent different moments or not yet exist in one environment. Therefore, always verify the exact database, changelog, and history before using a tag for rollback.

## 2. Two Tagging Mechanisms: `tag` Command vs. `tagDatabase` Change Type

Liquibase offers two common mechanisms:

1. **CLI `tag` command:** tags the current state of a database already managed by Liquibase.
2. **`tagDatabase` change type:** places a tagging step **inside the changelog**, so Liquibase executes it as a changeset when updating up to that position.

| Criterion | `liquibase tag` | `tagDatabase` in changelog |
|---|---|---|
| Trigger point | Operator or pipeline invokes the `tag` command | Liquibase runs the changeset containing `tagDatabase` during `update` |
| Stored in changelog source | Not necessarily | Yes, as a versioned changeset |
| Marker position | End of history executed at the moment of invocation | Predetermined position in changeset order |
| Stored in DATABASECHANGELOG | Typically populates TAG on the latest relevant record | Has its own dedicated marker changeset row in history |
| Best suited for | Marking after postflight/smoke tests pass | Marking a fixed logical migration boundary |
| Watch out for | Pending changesets remaining or someone running an interleaved update | Changelog/contexts/labels preventing the tag from applying in the target environment |

The two mechanisms **do not automatically substitute for one another**. If the requirement is *"set a checkpoint after real deployment checks pass,"* the `tag` command in the pipeline usually expresses that intent better. If the requirement is *"every database reaching this changeset must share the same rollback boundary,"* `tagDatabase` in the changelog usually fits better.

Do not treat a tag as both an accepted release sign-off and a schema checkpoint if the tag is created **before** running post-condition checks. Tag names and processes must state clearly what the tag represents.

## 3. Using the `liquibase tag` Command

Once the database has been updated to the desired state, you can run the tag command from the Liquibase CLI:

~~~shell
liquibase tag --tag=release_1_0
~~~

CLI examples in this lesson assume `liquibase.properties` or equivalent flags already provide **changelog-file, JDBC URL, driver, and credentials**; flag syntax can vary by Liquibase version. Verify syntax using your project's pinned CLI version before putting it into CI/CD.

The `tag` command writes the marker into `DATABASECHANGELOG` metadata; it **does not execute pending changesets** in place of `update` and creates no snapshot of table data. If a tag is placed before the database finishes running the intended changelog, the marker will represent a state different from the release goal.

A controlled operational flow:

~~~shell
liquibase validate
liquibase status --verbose
liquibase update
liquibase status --verbose
liquibase tag --tag=release_1_0
~~~

**Do not** copy this sequence straight into production while skipping SQL review and data post-verification. The right order is: identify the right database → validate, review changesets/SQL → update → verify post-conditions → **tag after passing gates**.

Verify the update session finished completely and no other job interleaved updates between verification and tagging. If an update slipped in between, the tag could mark a state different from what was approved.

### How Does the `tag` Command Modify History?

Under the standard CLI mechanism, the tag is written into the **TAG** column of a recently executed row in `DATABASECHANGELOG`, rather than inserting a new changeset. That has two consequences:

- You cannot treat every `tag` invocation as an independent **append-only audit record**. If multiple tags are set at the same point, verify how your Liquibase version stores or overwrites the TAG value.
- Tag placement depends on the history executed at invocation time. The pipeline must ensure all expected changesets finished before tagging.

On a database with completely empty Liquibase history, never assume the `tag` command has a trailing changeset ready to label. Initialize and verify your baseline process per the Liquibase version/edition in use.

## 4. Using the `tagDatabase` Change Type in a YAML Changelog

`tagDatabase` is a change type placed inside a changeset's `changes`. Its job is not to alter business tables; it marks the state reached at that point in the migration sequence.

Illustrative complete YAML changelog example, assuming a fresh PostgreSQL database where the `customer` table does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: database-team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(255)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer

  - changeSet:
      id: 002-add-customer-status
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status

  - changeSet:
      id: 003-tag-release-1-0
      author: database-team
      changes:
        - tagDatabase:
            tag: release_1_0

  - changeSet:
      id: 004-create-customer-status-index
      author: database-team
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            tableName: customer
            indexName: idx_customer_status
~~~

**How to read this:**

- Changesets 001 and 002 build the initial schema state.
- Changeset 003 places the **release_1_0** tag at the boundary **after** 002 and **before** 004.
- Changeset 004 sits **after the tag**; when bringing the database from the state where 004 ran back to the tag boundary, 004 is in the set evaluated for rollback.
- If `update` has not yet run up to 003, merely having the YAML line **does not mean the tag exists in the database**.
- If running `rollback` to the marker when the table holds real data, assess the impact of dropping indexes, constraints, columns, or tables; a syntactically successful rollback does not necessarily revert business data.

Placing `tagDatabase` as its own changeset makes boundaries easy to review and cross-check in history. Use stable IDs and authors, and do not move the file containing the changeset after deployment unless managing `logicalFilePath`.

## 5. Tags in `DATABASECHANGELOG`

On PostgreSQL, if Liquibase's metadata table resides in the `public` schema, you can inspect:

~~~sql
SELECT
    id, author, filename, tag,
    exectype, dateexecuted, orderexecuted, md5sum
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

A way to inspect a specific tag:

~~~sql
SELECT
    id, author, filename, tag, exectype, orderexecuted
FROM public.databasechangelog
WHERE tag = 'release_1_0'
ORDER BY orderexecuted;
~~~

Here:

- **TAG** holds the marker label recorded by Liquibase.
- **ID/AUTHOR/FILENAME** identifies the changeset tied to the history row, especially important with `tagDatabase`.
- **EXECTYPE** shows how the changeset was recorded, such as `EXECUTED`, `RERAN`, or `MARK_RAN` depending on the case.
- **ORDEREXECUTED** helps understand ordering in current history; do not rely on it as an immutable audit log across repeated rollbacks and re-runs.
- **MD5SUM** is the checksum used to detect changeset edits, not a checksum of the entire database.

Metadata table paths and names may be configured differently, such as a dedicated schema for Liquibase. Do not blindly run `public.databasechangelog` queries in production if your organization uses a custom metadata schema.

With `tagDatabase`, you usually see a row for the dedicated tagging changeset. With the `tag` command, the TAG column is typically populated on an already-executed changeset row. Either way, **a TAG row does not prove business data is in a valid state**. Always verify tables/columns/constraints and data post-deployment.

## 6. How to Choose a Rollback Checkpoint?

A sensible checkpoint sits at a **verified state**, not merely wherever it happens to be convenient to insert a YAML line.

For example, an ordering system needs to upgrade to schema v2:

~~~text
v1: customer(id, email)
      |
      | addColumn status (nullable)
      v
v1.1: customer has status column, old app remains compatible
      |
      +-- TAG: before_status_enforcement
      |
      | backfill status
      | addNotNullConstraint
      v
v2: status required
~~~

Placing the **before_status_enforcement** tag before backfill and constraints clearly defines the scope to reverse if v2 turns out incompatible. Still, rolling back to that marker may require:

- Reversing the NOT NULL constraint.
- Handling backfill side effects (what data was written by the application afterward?).
- Checking whether the v2 application is still running.
- Deciding whether to roll back the database, roll back only the application, or apply a forward fix.

Never place a tag before a destructive operation and assume rollback can "resurrect" a dropped column or deleted rows. Data recovery may require backup/PITR or a prior state capture mechanism.

### Is a Tag an Absolute "Safe Save Point"?

**No.** A tag is like **an address in migration history**, not a transaction checkpoint and not a snapshot. The rollback mechanism can only run reverse operations that were defined or supported by Liquibase. Arbitrary raw SQL changes, data migrations, or DBMS-specific DDL may lack automatic rollbacks.

Before relying on a tag, clarify:

1. Which changesets lie **after the tag**?
2. Do they have valid rollbacks tested on the target DBMS?
3. Can the DBMS roll back DDL inside a transaction, or does it trigger implicit commits?
4. Do data, privileges, triggers, sequences, or out-of-scope objects also need recovery?
5. Will running applications remain compatible with the old schema after rollback?

## 7. Previewing a Rollback to a Tag

Liquibase provides a command to preview planned rollback SQL. With typical CLI syntax:

~~~shell
liquibase rollback-sql --tag=release_1_0
~~~

This command lets you inspect rollback scope **without applying the rollback**. Flag names and argument order may change across CLI versions; verify via `liquibase --help` or the documentation bundled with your version.

When reviewing output, check:

| Question | Why it must be checked |
|---|---|
| Right database, schema, and tag? | Avoid reversing the wrong environment or wrong marker |
| Does the tag actually exist in target history? | A tag name in Git is not enough |
| Which changesets sit after the marker? | May span more than the just-deployed release |
| Are there `DROP TABLE`, `DROP COLUMN`, or `DELETE` statements? | Risk of data loss and broken dependencies |
| Is the rollback SQL in the right reverse order? | Foreign keys, views, indexes, and triggers depend on ordering |
| Are any `sql`/data migration changesets missing rollbacks? | Liquibase may fail to generate a complete rollback plan |
| Is there non-transactional DDL behavior? | May fail mid-way and leave partial state |
| Does the rollback require monitoring privileges and locks? | Reverse DDL may lock tables or require elevated privileges |

If `rollback-sql` errors because a changeset lacks a rollback, **that is a blocker to resolve**, not a reason to skip the preview step. Even if preview output generates cleanly, that alone does not prove the SQL will succeed or recover all data.

A production workflow should require reviewing rollback output and assessing impact before authorizing execution, especially on schemas with active writers.

## 8. Executing a Rollback to a Tag

Once the marker, reverse SQL, data, and application compatibility are verified, you can execute:

~~~shell
liquibase rollback --tag=release_1_0
~~~

**Rolling back to a tag steps backward from the current state to the tagged boundary.** It does not mean Liquibase brings the database "back to release day" at the byte level or business-data level; it processes changesets within the history range according to rollback logic.

Points to keep in mind:

- Changes after the marker must have **matching explicit rollbacks or Liquibase automatic rollback support**, otherwise execution may halt.
- Rollback can be rejected by the DBMS due to constraints, data dependencies, privileges, or version differences.
- Already-executed rollback steps may not automatically undo themselves if a later step errors, especially on DBMSs with implicit DDL commits or non-transactional changesets.
- Upon a successful rollback, **DATABASECHANGELOG** updates to reflect the rolled-back changesets; on a subsequent update, those changesets may execute again.
- **Whether the `tagDatabase`/tag entry is retained after rollback** must be verified for your tagging mechanism, Liquibase version, and related options. In versions/editions supporting options like `keepTagOnRollback`, policy can control marker retention. Never write retry scripts assuming the tag always stays present.

### Distinguishing Tag-Based Rollback from Count/Date-Based Rollback

- **Rollback by tag:** picks a logical boundary, such as `release_1_0`.
- **Rollback by count:** reverts a number of executed changesets; error-prone if change counts differ across environments.
- **Rollback by date:** targets a point in history, requiring attention to timezones, timestamp precision, and actual changesets.

Tags are usually easier to explain in release operations because they carry **business or release-version meaning**. Even so, accuracy still depends on the tag truly recorded in the database and history remaining untampered.

## 9. Behavior When Rollback Reaches `tagDatabase`

`tagDatabase` is a **changeset with an identity and position in the changelog**, whereas CLI `tag` typically attaches to an existing history record. This difference affects how Liquibase identifies the boundary and handles the tag record itself during rollback.

**Operational principle:** a tag in the changelog acts as a marker to bring the schema back to the state of changesets executed **before or up to the tag boundary**. Normally, rolling back to a marker does not intend to reverse migrations prior to the marker. However, verify **whether the metadata marker itself is preserved or removed during rollback** on your Liquibase version. Depending on version/edition, an option to retain tags on rollback (such as `keepTagOnRollback` where supported) may exist.

Example:

~~~text
001 create customer       [EXECUTED]
002 add status            [EXECUTED]
003 tagDatabase v1_0      [EXECUTED + TAG=v1_0]
004 create index          [EXECUTED]

rollback to v1_0:
  - index created by 004 should be reversed per 004's rollback
  - customer and status from 001/002 are the target state
  - metadata row 003 should be verified for your version/options
~~~

Therefore, test the **full cycle: update → tagDatabase → additional update → rollback to tag → query DATABASECHANGELOG and schema → update again** on a test database before standardizing your pipeline. Never write automation that checks success merely by querying a TAG row after rollback while ignoring the actual schema.

One more point: a `tagDatabase` changeset can be applied as `update` reaches it, **before** subsequent changesets in the same update run. If the update fails later on, the earlier tag does not prove the overall release succeeded. A tag only marks a position in history, not a postflight gate pass.

## 10. Implementation Example with Preconditions and Rollback

Suppose the goal is to mark the state after creating the `customer` table, right before adding a UNIQUE constraint on `email`. This boundary is chosen so the constraint can be reversed while keeping the initial table and data.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 101-customer-before-email-unique-tag
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: email
      changes:
        - tagDatabase:
            tag: before_customer_email_unique

  - changeSet:
      id: 102-customer-email-unique
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*) FROM (
                SELECT email
                FROM customer
                WHERE email IS NOT NULL
                GROUP BY email
                HAVING COUNT(*) > 1
              ) duplicate_emails
      changes:
        - addUniqueConstraint:
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
      rollback:
        - dropUniqueConstraint:
            tableName: customer
            constraintName: uq_customer_email
~~~

**Assumptions:** the `customer` table already exists from prior changesets in the target schema, and the DBMS supports the duplicate-email check SQL shown. Adjust schema, collation, email normalization, and NULL handling per your actual DBMS. Preconditions only detect invalid data prior to execution; concurrent writers can still insert duplicates before the constraint is applied.

When rolling back to `before_customer_email_unique`, Liquibase must be able to reverse the newly added UNIQUE constraint. However, if the new application version already relies on this constraint to prevent duplicate emails, rolling back can introduce a data-integrity gap even though the SQL succeeds. Review application versions and business checks before executing.

**Do not use `onFail: MARK_RAN` on the tag or the UNIQUE addition step just to bypass failing checks.** If a constraint with the same name already exists, compare its definition first; MARK_RAN can make history claim deployment succeeded when the database is not in the expected state.

## 11. Verifying Tags and History Before/After Rollback

Useful CLI commands (depending on version/edition and supported flags):

~~~shell
liquibase validate
liquibase status --verbose
liquibase tag-exists --tag=before_customer_email_unique
liquibase rollback-sql --tag=before_customer_email_unique
~~~

**Tag existence** is necessary for rolling back to a tag, but not sufficient. Before acting, check:

1. Database/schema identity and DBMS version.
2. Exact tag name with no cross-environment confusion.
3. Which changesets follow the marker and the rollback plan for each.
4. New data that could be lost or invalidated after rollback.
5. Tested backup copy or recovery procedure.
6. Whether application processes or other migrations are writing data or holding locks.

After rollback:

~~~sql
SELECT id, author, filename, tag, exectype, dateexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Combine with live metadata—for instance, on PostgreSQL to check the constraint:

~~~sql
SELECT
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE conrelid = 'public.customer'::regclass
  AND conname = 'uq_customer_email';
~~~

**Expected outcome when rolling back to before UNIQUE:** the `uq_customer_email` constraint is gone; tables/columns created **before the marker** still exist. If product requirements demand uniqueness, that is not a state where the application should continue operating without an alternative safeguard.

Never rely solely on `DATABASECHANGELOG` to conclude post-conditions passed. A DDL change may leave unexpected side effects; a rolled-back data migration may not restore original values; a mid-way failed rollback can leave metadata and schema out of sync.

## 12. Differences Between Tag, Rollback, Restore, and Forward-Fix

| Concept | Purpose | Does not guarantee |
|---|---|---|
| **Tag** | Sets a boundary in migration history | Does not store full data or a schema snapshot |
| **Rollback to tag** | Runs reverse logic for changesets after the marker | Does not auto-recover lost data or external resources |
| **Transaction rollback** | Discards uncommitted changes in a transaction if DBMS supports it | Does not undo previously committed changesets |
| **Restore/PITR** | Recovers database from backup or saved point in time | May lose valid transactions after the recovery point |
| **Forward-fix** | Creates new changesets to repair current state | Does not automatically revert the system to an older version |
| **Git tag** | Marks a source-code commit or artifact | Does not create a Liquibase tag in DATABASECHANGELOG |

A release may require **rolling back the application** first, **keeping the schema** if compatible, and then using a forward-fix to repair data issues. Not every application incident needs a database rollback. Conversely, a data-destroying migration may be unfixable with rollback SQL even if a tag was placed beforehand.

For steps risking data deletion, irreversible type conversions, or one-way data updates, ensure tested backup/restore plans, defined RPO/RTO, and clear rules on keeping or pausing writers during recovery.

## 13. Organizing Releases with Tags in CI/CD

Two main strategies are common.

### Strategy A — Tag Declared Inside the Changelog

~~~text
Review changelog
  -> 001/002 schema updates
  -> 003 tagDatabase: schema_release_1_0
  -> 004/005 subsequent changes
  -> Verify DATABASECHANGELOG and schema
~~~

Pros: the tag boundary is tied to source code and changeset order, convenient when environments should share an identical schema checkpoint **after running up to the tagging changeset**.

Limitation: the tag is applied during `update`, without waiting for the pipeline to finish all post-checks. If you want a *"production-accepted"* label, add a release tracking mechanism after verification gates.

### Strategy B — Tag via CLI After Postflight

~~~text
Build artifact from reviewed commit
  -> preflight database & history
  -> validate + review update-sql
  -> Liquibase update
  -> postflight schema/data/app smoke tests
  -> if PASS: liquibase tag --tag=release_1_0
  -> record logs/commit/build/tag metadata
~~~

Pros: creates the tag only when mandatory checks pass. Limitation: the tag depends on operational workflow rather than a declared changelog changeset; avoid races between postflight and tagging.

In both strategies, establish **one migration-owning process**. If Spring Boot is configured to auto-run Liquibase across multiple starting replicas, or both a CI job and the app auto-update, CLI tagging must be coordinated so it does not mark the wrong boundary. `DATABASECHANGELOGLOCK` prevents concurrent Liquibase schema updates, but does not substitute for a release approval gate.

A Spring Boot sample when the application is responsible for running Liquibase:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

If the pipeline runs Liquibase separately prior to app deployment, runtime profiles can disable `spring.liquibase.enabled` to prevent unintended execution. Follow one ownership model per chosen architecture; never alter ownership between environments without operational documentation.

## 14. Tag Naming and Uniqueness Control

Tag names should be readable, stable, unambiguous, and aligned with release versioning. An illustrative convention:

~~~text
schema_release_2026_11_19_01
before_customer_email_unique
baseline_customer_v2
~~~

Recommendations:

- **Avoid overly generic names** like `latest`, `prod`, or `stable` if they can point to different checkpoints over time.
- **Do not reuse the same tag name for multiple checkpoints in one database.** Even if a DBMS or version permits duplicate tag writes, finding the rollback point becomes ambiguous and dangerous.
- **Do not use database tags as a substitute for Git tags.** You may align their names, but record the mapping across release artifact, changelog commit, and database tag.
- **Do not rely on date alone as proof**: multiple pipelines can run on the same day. Include release/build identifiers when needed.
- **Keep deployed tag names immutable.** Editing `tag:` inside an old `tagDatabase` changeset can cause history/checksum conflicts and will not automatically update every database uniformly.
- **Explicitly state environment scope**: tag `release_1_0` on staging does not prove production updated to that boundary.

To use a tag as a release recovery point, also log post-check status, timestamp, build ID, DBMS/version, approver, and tested rollback scripts.

## 15. Common Risks

### Risk 1 — Tag exists, but no viable rollback exists

A raw SQL changeset performed a backfill without saving old values. During rollback, original values cannot be inferred. Having a tag does not solve missing reversal data.

**Solution:** design rollbacks when writing changesets, record pre-change data where permitted, test `rollback-sql`, and consider restore/forward-fix.

### Risk 2 — Tagging while changesets remain pending

The pipeline saw the earlier `update` exit with 0, yet changesets were skipped due to context/label filters or the desired migration had not run. The `tag` command marks a state different from expected.

**Solution:** verify exact contexts/labels, cross-check mandatory changesets, schema post-conditions, and history; tag after verification gates rather than after a "SUCCESS" log line.

### Risk 3 — `tagDatabase` marked as `MARK_RAN`

If `tagDatabase` or related changesets undergo special precondition handling, history may not reflect the boundary meaning expected by changelog readers.

**Solution:** keep tag changesets simple with clear conditions; inspect `DATABASECHANGELOG` and confirm the marker was genuinely recorded in test/target databases before relying on it.

### Risk 4 — Rollback breaks application version compatibility

The new application already requires a column added after the tag; rolling back drops that column, breaking the new app even though the reverse migration succeeded.

**Solution:** plan application and database together; use expand/contract, pause writers when needed, smoke test, and consider application rollback or forward-fix instead of schema-only rollback.

### Risk 5 — Database changed outside Liquibase

A DBA modified an index/constraint or data directly via SQL. Tag history looks intact while actual database state has drifted.

**Solution:** combine metadata comparisons, verification SQL, and out-of-band change logs; never assume a TAG or changeset MD5SUM guarantees all DB objects remain accurate.

### Risk 6 — Tag lost or altered after rollback

Depending on the mechanism and Liquibase version, the metadata row holding a tag may be handled differently during rollback. Automation scripts relying on that same tag for retries without re-checking can fail.

**Solution:** re-check the tag after rollback, use tag-retention options if supported and reviewed in your version; store release logs independently of DATABASECHANGELOG for traceability.

### Risk 7 — Two pipelines affecting one database simultaneously

One pipeline runs `update` while another attempts to tag or roll back. Despite Liquibase locking, multi-step sequences outside a single update command may not be atomic as expected.

**Solution:** coordinate releases via a single job or pipeline-level deployment lock; never interleave tagging with an update whose state is unverified.

## 16. End-to-End Verification Workflow on a Test Database

Use an isolated test database, never production, and the illustrative changelog from section 4.

**Step 1 — Preflight.** Confirm database, schema, role, and Liquibase/JDBC versions. Ensure no `customer` table exists yet, or prepare a test database matching the example's preconditions.

**Step 2 — Validate and preview update SQL.**

~~~shell
liquibase validate
liquibase update-sql
~~~

Review that 001, 002, 003 (`tagDatabase`), and 004 appear in the right order with no out-of-scope changesets.

**Step 3 — Run update and check the tag.**

~~~shell
liquibase update
liquibase tag-exists --tag=release_1_0
~~~

Then query `DATABASECHANGELOG`, checking the `003-tag-release-1-0` row, TAG column, and actual database constraints/indexes.

**Step 4 — Preview rollback SQL to the marker.**

~~~shell
liquibase rollback-sql --tag=release_1_0
~~~

Expect the scope to involve mainly changesets executed after the marker, such as the index created by 004. If the planned SQL attempts to drop the `customer` table from 001, stop and investigate marker selection or changelog mismatch before executing.

**Step 5 — Roll back in test.**

~~~shell
liquibase rollback --tag=release_1_0
~~~

Verify the index from 004 was removed per rollback, while the `customer` table and `status` column still exist and no unexpected data was lost. Re-read `DATABASECHANGELOG` to confirm how the tag row was retained/handled by your version.

**Step 6 — Update again.** Run `liquibase status --verbose`, review pending changesets, then run `liquibase update` to confirm the re-deployment path works. For `tagDatabase`, check whether Liquibase reapplies the tagging changeset based on remaining history.

**Step 7 — Test CLI tagging.** On a test copy that passed postflight, run `liquibase tag --tag=after_postflight_test`, query TAG, and compare metadata recording with `tagDatabase`. Do not reuse the same name across both methods on a single database.

**Step 8 — Evaluate recovery.** Test a SQL changeset without automatic rollback (within test scope) to see why a tag alone is not enough. Document limitations, forward-fix options, and backup/restore procedures before operating production.

The exercise deliverable is not merely a rollback command that finished, but **evidence of schema, data, history, and application state** matching the intended checkpoint.

## 17. Pre-Production Tag Usage Checklist

- [ ] Verified exact database, schema, role, and changelog artifact.
- [ ] Decided whether tags are created **in the changelog** or **after postflight**; documented their meaning.
- [ ] Tag names are unique, tied to release/commit, and unambiguous across environments.
- [ ] Confirmed required changesets completed before placing the marker.
- [ ] Verified tag exists in `DATABASECHANGELOG` after creation.
- [ ] Know exact changesets **after the tag** and their rollback scope.
- [ ] Reviewed `rollback-sql` and tested rollback on an equivalent DBMS/version.
- [ ] Assessed potential data loss or irreversible changes; backup/restore or forward-fix plan ready.
- [ ] Verified application versions remain compatible with the pre-tag schema.
- [ ] Coordinated CI/CD jobs, Spring Boot, and other Liquibase processes.
- [ ] Appropriate logs/approvals/backups exist; never treat TAG as a snapshot.
- [ ] Re-verified tag, history, and schema after a test rollback.
- [ ] Never edited deployed changesets or `DATABASECHANGELOG` to "patch" a wrong marker.

## 18. Summary and Selection Principles

**`liquibase tag`** fits when operations teams want to place a marker on a **deployed and verified** database state, usually after CI/CD postflight checks. **`tagDatabase`** fits when you want to **declare a rollback boundary inside the changelog itself**, managed by id/author and executed in changeset order.

Whichever you choose, distinguish a **history checkpoint** from **recoverability**: a tag only answers *"how far back do we step?"*, whereas rollback SQL, data state, DBMS transactions, backups, and application compatibility answer *"can we actually return safely?"*. With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, combining tags, immutable changelogs, checksums, preconditions, DATABASECHANGELOG, `rollback-sql` review, rollback testing, and CI/CD gates provides verifiable release management instead of guesswork reverts.
