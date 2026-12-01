
# Comments and Metadata for Change Traceability

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Each changeset holds technical operations, yet a long-lived migration system must also answer **who described the change, what problem it solves, which source revision introduced it, which databases applied it, and what the execution outcome was**.

Those answers come from **comments and metadata** inside changesets, combined with the `DATABASECHANGELOG` history table, source control, and deployment pipelines. Clear metadata streamlines code reviews, lowers the risk of accidentally editing old migrations, speeds up incident diagnostics, and serves as evidence when comparing development, staging, and production states.

This lesson in the **Changeset** chapter covers declaring comments, identifying and classifying metadata, establishing traceability conventions, reading history in the database, and connecting migrations with Spring Boot or CI/CD. The goal is not merely knowing syntax, but knowing **what information Liquibase actually persists** and **what information the team must track via external tools**.

## 1. What problems do comments and metadata solve?

Suppose an order-management system has a changeset adding a `status` column to the `customer` table. The `addColumn` statement only tells you a column is being created. It does not explain:

- Why is the `status` column needed and which systems will consume it?
- Why is the column nullable during the initial phase?
- How will legacy data be migrated?
- Which requirement or pull request does this change belong to?
- Which environments have already executed the changeset?
- Can it be rolled back without losing data created after deployment?

A useful comment records **context and intent**, while metadata provides **identity and execution conditions** for change traceability. These two layers complement SQL or change types; they do not replace checking the actual schema and migration execution results.

For example, a comment saying "Add status column" only repeats what a reader already sees in YAML. A comment saying "Prepare transition of customer review workflow to status; keep nullable so older application instances can continue writing during parallel rollout" explains the design decision. Attaching a stable work-item ID lets operators trace back to the original requirement if an issue occurs.

## 2. Three layers of information for traceability

When investigating a migration, distinguish three layers of information:

| Layer | Source | Questions answered | Limitations |
|---|---|---|---|
| Changeset declaration | Changelog in Git: `id`, `author`, `comment`, `context`, `label`, `precondition`, `changes`, `rollback` | What is intended, why, and under what conditions | Does not prove the database executed it |
| Liquibase history | `DATABASECHANGELOG` in each database | Which changesets were recorded, when, checksum, and execution status | Does not store full PRs, Git SHAs, application logs, or full actual schema |
| Release history | Git, pull requests, issue tracker, artifacts, CI/CD logs, release records | Who reviewed, which commit, which build, which job, where deployed | Reliable only when consistently saved and linked |

For instance, from Git you find the change in commit A; from CI/CD you see commit A's artifact deployed to staging; from staging's `DATABASECHANGELOG` you confirm commit A's changeset was recorded. Linking these three facts forms a useful traceability chain.

Never equate one row in `DATABASECHANGELOG` with an entire application deployment. A single deployment may apply multiple changesets, or zero new changesets if the database is already at the desired state.

## 3. Core metadata groups of a changeset

A changeset has many attributes. Some form its **identity**, some describe its purpose, some control execution conditions, and some govern how Liquibase re-processes it.

| Attribute | Meaning | Usage tip |
|---|---|---|
| **id** | Changeset identifier within `author` and changelog path scope | Use stable, searchable values; never reuse arbitrarily |
| **author** | Author/team declared on the changeset | Pick a stable identifier per team convention; avoid changing after deployment |
| **Changelog path / FILENAME** | Path component Liquibase uses to identify the changeset | Do not rename or move released files without control |
| **comment** | Explains intent, context, or constraints | Focus on "why", not just repeating the change type |
| **context / contextFilter** | Limits or conditions changeset selection by context | Use only with explicit deployment rules |
| **labels** | Expression tags for grouping and filtering changesets | Use stable, meaningful labels reviewed in PRs |
| **dbms** | Specifies the DBMS the changeset applies to | Use for dialect-specific SQL or DBMS features |
| **runOnChange** | Allows re-execution when valid changeset content changes | Suitable only for intentionally rerunnable cases, not as a general fix for editing migrations |
| **runAlways** | Evaluates changeset for execution on every matching update | Weigh impact and idempotency carefully |
| **runInTransaction** | Controls running inside a transaction when supported by DBMS and change type | Assess impact when a change contains multiple statements |
| **preConditions** | Checks conditions before applying the migration | Specify explicit behavior on condition failure |
| **rollback** | Describes how to reverse changes when possible | Check data impact and compatibility with running application versions |

Not every attribute is stored verbatim in `DATABASECHANGELOG`; the history table holds a standard column set and values Liquibase computes at runtime. To see full migration semantics, preserve the changelog at the exact released revision.

**id + author + changelog path** is the standard changeset identifier. Comments and labels help with searching or filtering, but **must never be used in place of the identifier**. If two changesets have identical comments, they remain two distinct changesets whenever their identifiers differ.

## 4. YAML example: comment explaining change context

Consider a changeset saved in `db/changelog/changes/2026/20261119-01-add-customer-status.yaml`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-add-customer-status
      author: customer-team
      comment: >-
        CUSTOMER-142: Extend schema for customer status management workflow.
        Keep status nullable during transition so older application versions
        stay compatible; backfill and NOT NULL constraint will run in a
        changeset in a subsequent release.
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  constraints:
                    nullable: true
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

This declaration conveys several layers of information:

1. **id** encodes date and action so readers recognize the change; Liquibase itself does not use the date inside `id` to sort changesets.
2. **author** identifies the owning team that declared it. It does not prove who clicked deploy.
3. **comment** records the ticket ID and why the column stays nullable, helping reviewers understand why a tighter constraint is not yet present.
4. **preConditions** requires the `customer` table to exist and halts if the check fails.
5. **changes** performs the actual schema modification.
6. **rollback** declares dropping the column if reversal is needed; dropping a column can lose data and must be evaluated before running.

YAML syntax uses a folded multi-line string with `>-`. When parsed, lines fold into a single string value, convenient for longer comments. For short text, you can write it inline:

~~~yaml
comment: "CUSTOMER-142: Add status column to prepare review workflow transition."
~~~

Put only useful, stable, safe information into comments. Never write passwords, tokens, sensitive personal data, or production data in descriptions, since changelogs and history tables may be copied across environments or exported into reports.

## 5. Liquibase comments vs. regular file comments

In YAML, the two forms below are not equivalent:

~~~yaml
databaseChangeLog:
  # CUSTOMER-142: Add status to customer.
  - changeSet:
      id: 20261119-01
      author: customer-team
      comment: "CUSTOMER-142: Prepare transition of review logic to status."
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
~~~

A line starting with **#** is a YAML syntax comment. YAML parsers normally ignore it when building the data structure. It helps readers of the source file, yet it is not a changeset `comment` field that Liquibase records via its comment handling.

By contrast, the **comment** attribute inside `changeSet` is changeset metadata. Liquibase can write this value into the `COMMENTS` column of `DATABASECHANGELOG` when recording the changeset. Thus, Liquibase's `comment` attribute is ideal for recording the reason for a change so it stays traceable in the database.

Use YAML `#` comments for brief notes about file structure or include organization; use changeset `comment` attributes to explain migration context that should travel alongside deployment history.

Similarly, comments inside SQL statements or editor comments do not automatically become changeset comment metadata. When converting between YAML, XML, and formatted SQL, use each format's corresponding syntax.

## 6. Comments in XML and formatted SQL

Liquibase supports multiple changelog formats. Metadata serves the same purpose, while declaration syntax differs.

### 6.1. XML changelog

In XML, place a **comment** element inside **changeSet**:

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261119-02-create-index" author="customer-team">
        <comment>
            CUSTOMER-147: Create index for customer email lookup queries.
        </comment>
        <createIndex indexName="idx_customer_email" tableName="customer">
            <column name="email"/>
        </createIndex>
    </changeSet>

</databaseChangeLog>
~~~

`id` and `author` are attributes on `changeSet`, whereas `comment` is a child element. Liquibase versions use matching XSD/namespaces; in real projects, pin the version and validate changelogs against the running version.

### 6.2. Formatted SQL changelog

Example illustrating formatted SQL syntax:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-03-create-order-index
--comment: ORDER-233: Speed up order queries filtered by customer ID.
CREATE INDEX idx_purchase_order_customer_id
ON purchase_order(customer_id);

--rollback DROP INDEX idx_purchase_order_customer_id;
~~~

The **--changeset** line declares `author` and `id`; **--comment:** is Liquibase's metadata directive in formatted SQL; **--rollback** supplies reversal SQL. These are special markers parsed by Liquibase when the file is read in formatted SQL mode.

Unlike ordinary SQL comments, formatted SQL directives carry syntax and positioning significant to Liquibase. Directive names, metadata parameters, and rollback support also depend on Liquibase version and DBMS. For example, `DROP INDEX` syntax varies across DBMSs; adapt SQL before live use.

**Never convert changelog formats by copying comment syntax verbatim from one format to another.** After converting, run `validate`, inspect planned SQL, and verify how Liquibase identifies the changeset.

## 7. Distinguishing changeset author, reviewer, and deployer

The `author` attribute is often mistaken for whoever last executed the migration. In reality, `author` is **metadata declared in the changelog**, not the authenticated identity of the deployment process.

| Role | Data source to use | Meaning |
|---|---|---|
| Creator/owning team of changeset | `author` in changelog | Stable identifier in Liquibase history |
| Pull request author or editor | Git and source control | Tracks contributions to source code |
| Reviewer and approver | Pull requests, review workflow | Evidence of inspection and approval decision |
| Account executing migration | Pipeline logs, IAM/secret store | Technical principal executing against the database |
| Production approver | Release approval or change management | Deployment authorization in critical environments |

You can set `author` to an individual account or a team name depending on organizational convention. What matters is that **`author` stays stable once the changeset is deployed**, traces cleanly to the responsible team, and never changes based on who triggered the pipeline.

If you want to know "who deployed at 15:20?", querying `AUTHOR` in `DATABASECHANGELOG` alone cannot tell you. Check deployment logs or the release management system to see which account or workflow ran `update`.

## 8. Changeset identity: id, author, and FILENAME

Suppose the master changelog includes `changes/2026/20261119-01-add-customer-status.yaml`. Liquibase identifies the changeset by `id`, `author`, and the effective changelog file path. That path is typically stored in the **FILENAME** column of `DATABASECHANGELOG`.

If you move the file from:

~~~text
db/changelog/changes/2026/20261119-01-add-customer-status.yaml
~~~

to:

~~~text
db/changelog/archive/20261119-01-add-customer-status.yaml
~~~

without preserving a stable logical path identifier, Liquibase may treat the changeset at the new path as never executed. The outcome can be re-running the add-column statement and failing because the column already exists.

**logicalFilePath** is the mechanism Liquibase provides to keep logical identity stable during certain file reorganizations. Scope and inheritance rules vary by Liquibase version and changelog format. When moving an already-deployed file, you must:

1. Read the actual `FILENAME` from `DATABASECHANGELOG` in deployed databases.
2. Verify the `logicalFilePath` mechanism supported by your Liquibase version.
3. Simulate the change on a database with existing history.
4. Confirm that after moving, `status` does not flag the old changeset as pending due to the path change.
5. Separately review the identifier change before pushing to production.

Never edit `id`, `author`, or filenames of deployed changesets just to make them "look prettier". Those values are tied directly to history; to improve descriptions, add documentation or new changesets while keeping original metadata intact.

## 9. Organizing comment and ticket-ID conventions

A good comment can follow a memorable pattern:

**Ticket ID — business purpose — special technical rationale — limitations or next steps.**

Example:

~~~text
PAYMENT-812: Add foreign key from payment to purchase_order
to enforce referential integrity. Orphan payment records without
a matching order must be normalized before enabling the constraint.
~~~

Useful conventions:

- **State the "why":** explain key decisions, especially when the schema temporarily allows missing data.
- **Attach stable references:** issue keys, RFCs, or change requests locate full context; avoid bare links to ephemeral resources.
- **Stay concise and accurate:** comments are not the place to paste entire business specs or SQL execution logs.
- **Highlight long-term risks:** such as DDL locking large tables, batched backfills, or non-data-preserving rollbacks.
- **Exclude secrets:** never include credentials, PII, sensitive test payloads, tokens, or URLs containing passwords.
- **Avoid false expectations:** if a rollback simply drops a column, recognize its data will be lost; comments must not claim "100% safe rollback".
- **Do not edit comments on old migrations as a routine habit:** deployed history may retain old comments, and checksum rules depend on content and Liquibase version.

Comments should complement filenames and code. You can use a technical `id` like `20261119-01-create-customer-status` while putting business rationale inside `comment`. Avoid cramming excessive detail into `id`, because `id` must remain immutable.

## 10. Metadata for environment conditions and changeset selection

Some metadata describes **the conditions under which a changeset may be selected**, rather than directly explaining why the change was created:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-04-test-fixture
      author: qa-platform
      comment: >-
        QA-91: Create fixture data exclusively for integration test scenarios.
        Do not deploy this data to production.
      context: "@test"
      labels: integration-fixture
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 900001
              - column:
                  name: email
                  value: fixture@example.invalid
~~~

In this example, a context prefixed with **@** requires the context filter to explicitly include `test` on Liquibase versions supporting that syntax. With a normal unprefixed context, omitting the context filter at runtime might still evaluate and run the changeset. Therefore, **attaching a context without controlling how `update` is invoked is not enough** to keep test data out of production.

Context, label, and `dbms` metadata should be reviewed alongside the pipeline and verified with `status` or `updateSQL` under the matching configuration. They do not change the nature of `id`/`author`/`FILENAME`; rather, they govern whether the changeset is selected or applied during a given run.

Avoid using contexts to create divergent core schemas across environments when the goal is promoting a single release. Keep core migrations uniform, isolating only items with clear justification such as test fixtures or DBMS-specific SQL.

## 11. How DATABASECHANGELOG records metadata

When Liquibase executes and records a changeset, it updates the default **DATABASECHANGELOG** history table inside the target database. Depending on Liquibase version and DBMS, the table typically includes columns such as:

| Column | Traceability information |
|---|---|
| `ID` | `id` declared in the changeset |
| `AUTHOR` | `author` declared in the changeset |
| `FILENAME` | Effective changelog path used for identification |
| `DATEEXECUTED` | Timestamp when the changeset was recorded as executed |
| `ORDEREXECUTED` | Execution order recorded by Liquibase |
| `EXECTYPE` | How the changeset was recorded, e.g., `EXECUTED`, `RERAN`, `MARK_RAN` |
| `MD5SUM` | Checksum used to verify changeset content |
| `DESCRIPTION` | Short technical summary generated by Liquibase from change operations |
| `COMMENTS` | Changeset comment as recorded by Liquibase |
| `TAG` | Liquibase tag when applied, depending on usage and version |
| `LIQUIBASE` | Liquibase version recorded at execution time |
| `CONTEXTS` / `LABELS` | Context and label metadata as stored by Liquibase |
| `DEPLOYMENT_ID` | Execution batch ID assigned by Liquibase to group changesets from one update run |

Not every column is present or behaves identically across every version or configuration. Moreover, `DESCRIPTION` is only a brief technical summary and does not replace a comment carrying business context.

Reference history query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    COMMENTS,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Connect to the exact database and schema containing `DATABASECHANGELOG`. Some environments place the history table in a dedicated schema or customize its table name via Liquibase settings, so adjust the query accordingly.

**Do not treat `ORDEREXECUTED` as a globally unique sequence across all time**, and do not use `DEPLOYMENT_ID` as a Git commit hash. These columns trace Liquibase runs, while commits and artifacts come from Git or CI/CD. For audits, combine multiple sources and avoid inferring who deployed from `AUTHOR`.

History also does not prove the current schema is completely accurate: the database could have been altered manually after the changeset ran. To detect drift, compare schemas using snapshots/diffs or targeted structural checks.

## 12. Do comments affect checksums or prior execution history?

Checksums let Liquibase detect whether a changeset's content differs from what was recorded during prior execution. However, **you cannot assume every text edit alters the checksum in the same way**. Which fields enter checksum calculation, formatting normalization, fields excluded from checksums, and exact behavior can vary by Liquibase version.

Therefore, uphold three principles:

1. Once a changeset has run in a shared environment, treat its deployed content as **immutable**.
2. If business or schema adjustments are needed, create a **new changeset** to record the corrective history clearly.
3. Never rely on editing comments, clearing checksums, or `validCheckSum` to silently alter deployed migrations.

For example, if an old changeset comment has the wrong ticket code, editing it in Git after deployment **does not guarantee** `COMMENTS` in `DATABASECHANGELOG` on databases that already ran it will automatically update to the new text. This creates a discrepancy between the current changelog and what was recorded at execution time.

When released descriptive metadata needs correction, establish a consistent team policy: add notes in the issue/release record, verify checksum impact on your current Liquibase version, and avoid fabricating history. Never manually edit `DATABASECHANGELOG` just to sync comments.

## 13. Reading metadata properly with runOnChange or runAlways

Normally, a recorded changeset will not execute again when Liquibase updates the same database. Two attributes change that behavior: **runOnChange** and **runAlways**.

- **runOnChange:** a changeset designed to re-run whenever Liquibase-tracked content changes. Usually fits recreatable objects like views or stored procedures per DBMS capabilities.
- **runAlways:** a changeset designed to run on every matching update even when already in history. With additive inserts or non-idempotent SQL, this can cause unintended effects.

Example illustrating `runOnChange` with a view:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-05-customer-active-view
      author: reporting-team
      runOnChange: true
      comment: >-
        REPORT-76: Manage view definition used for active customer reporting.
      changes:
        - createView:
            viewName: v_active_customer
            replaceIfExists: true
            selectQuery: >-
              SELECT id, email
              FROM customer
              WHERE status = 'ACTIVE'
~~~

Apply this example only in accordance with `createView`, `replaceIfExists`, and SQL support on your project's DBMS. `runOnChange` metadata defines re-execution policy, but does not replace testing the view's behavior and output data.

When a changeset re-runs, `DATABASECHANGELOG` may show `EXECTYPE` such as `RERAN` and update certain fields per Liquibase mechanics. Do not read `COMMENTS` or `DATEEXECUTED` and assume they record every historical invocation: `DATABASECHANGELOG` is not a full immutable event-audit log. To retain per-deploy history, keep pipeline logs or dedicated migration reports.

## 14. Preconditions, rollbacks, and comments for incident handling

Comments are most valuable when tied to decisions that spark debate during an incident: preconditions, rollbacks, and data migration paths.

For example, suppose a team must normalize legacy email values before enforcing a unique constraint. A comment can explain:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-06-normalize-email
      author: customer-team
      comment: >-
        CUSTOMER-151: Normalize legacy email values before applying new constraint.
        Normalization must be verified for duplicate records and invalid data;
        data changes may not be fully reversible without a stored snapshot.
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - sql:
            sql: >-
              UPDATE customer
              SET email = LOWER(email)
              WHERE email IS NOT NULL
~~~

This illustrates comments and preconditions and **is not yet a complete production migration**: `LOWER` can collide with existing unique constraints or discard case information that needed preservation. For real usage, profile duplicate records, check collation, run a verified backfill, and design a recovery plan.

Comments should explain why the change is made, its risks, and key assumptions. Preconditions are **executable checks** evaluated by Liquibase; rollbacks are **executable operations** for recovery within supported bounds. Comments neither enforce conditions on their own nor guarantee rollback success.

When reading a changelog during an emergency, follow this order:

1. Identify `id`, `author`, `FILENAME`, `EXECTYPE`, and checksum of the problematic changeset.
2. Locate the exact changelog file from the released revision and read its `comment`, `preConditions`, `changes`, and `rollback`.
3. Cross-reference the PR or issue holding the design decision.
4. Inspect actual schema and data on the affected database.
5. Choose rollback, forward fix, or backup restoration based on data impact.
6. Record outcomes and deployment details in the release system.

Never alter deployed metadata to conceal an incident. Traceability exists to preserve an auditable chain of evidence.

## 15. Linking comments with Git and CI/CD

A complete traceability workflow pairs Liquibase metadata with build and deployment records:

~~~text
Requirement / Issue
      |
      v
Pull request: code + changeset + comment
      |
      v
Review and merge commit
      |
      v
CI builds artifact from exact commit
      |
      v
Migration job runs Liquibase per environment
      |
      v
DATABASECHANGELOG records executed changesets
      |
      v
Release record links commit, job, environment, and outcome
~~~

A deployment tracking record can include these fields:

| Release record field | Source |
|---|---|
| Release version, artifact digest, Git SHA | Build pipeline or artifact repository |
| Target environment, database identifier | Verified deployment job configuration |
| Start/end timestamps and job URL | CI/CD |
| Approver, execution account | Release/IAM workflow |
| Changelog revision | Commit or packaged artifact |
| Changeset `id`, `author`, `filename`, checksum | Liquibase report and `DATABASECHANGELOG` |
| Schema/data verification results | Integration tests and post-migration checks |
| Business ticket ID | Comments, PRs, and issue tracker |

Not every field in this table is saved automatically in `DATABASECHANGELOG`. For instance, Liquibase does not automatically write Git SHAs or pipeline URLs into each history row. If the team needs audit evidence, the pipeline must record those intentionally without exposing secrets.

When deploying across multiple environments, use the exact same tested artifact/changelog revision. Each database has its own `DATABASECHANGELOG` and may be at a different point at any moment; comments explain a changeset's intent, while the history table tells you which changesets are recorded in that specific environment.

## 16. Metadata and Spring Boot

In a Spring Boot application, Liquibase can run on startup when the dependency and configuration are set. Example:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

This configuration specifies the master changelog and database connection. `id`, `author`, `comment`, and execution conditions live in the changesets included from the master changelog. When multiple Spring Boot instances start together, `DATABASECHANGELOGLOCK` helps coordinate updates on the shared database, though teams must still govern deployment order and which process runs migrations.

Another pattern runs Liquibase in a dedicated Maven/Gradle/CLI job and disables automatic runtime migration. Either way, evidence to correlate includes changelog revision, `update` output, and the target database's history table.

When Spring Boot fails at startup due to a migration, inspect the logs for changeset `id`, `author`, `filename`, and the DBMS error. Comments in the changelog can point back to the ticket or design decision for context. Never rely on comments alone to conclude the schema is right; confirm against the live database and execution history.

## 17. Which metadata belongs in comments vs. elsewhere?

A hallmark of clean design is not stuffing everything into comments.

| Information | Recommended location | Reason |
|---|---|---|
| Change goal, business context | `comment` in changeset | Travels with the migration definition |
| Change identity | `id`, `author`, `filename` | Used by Liquibase for identification and history |
| DBMS or environment restrictions | `dbms`, `context`/`label` | Participates in changeset selection |
| Prerequisite checks | `preConditions` | Checked by Liquibase at runtime |
| SQL or schema modification | `changes` | Executed against the database |
| Reversal plan | `rollback` | Used by the tool during rollback |
| Long business analysis or detailed design | RFC/issue/PR | Versioned, reviewed, discussed |
| Who approved and when | Pull request/release workflow | Requires evidence outside the changelog |
| Exact Git SHA and artifact | Build/release record | Tied to a specific build |
| Migration logs and test results | CI/CD and observability | Multiple runs and environments |
| Actual post-deploy schema | Database and schema-inspection tools | Liquibase history does not capture external changes |

Documentation and metadata should reinforce each other. Longer comments are not necessarily better: repeating an entire RFC makes them go stale fast. A crisp comment stating "why" and referencing a stable ticket ID is usually far more valuable.

## 18. Common mistakes and how to handle them

| Symptom | Possible cause | How to handle |
|---|---|---|
| Comment exists in YAML but `COMMENTS` is empty | Wrote `#` notes instead of the changeset `comment` field | Check comment metadata syntax, run `validate`, and test on a sandbox DB |
| Comment is present but schema did not change | Changeset already ran, was filtered out, not included, or blocked by precondition | Check `status`, master changelog, `context`/`label`, and live schema |
| Operators assume `AUTHOR` is who deployed | Confused changeset author with CI/CD service account | Check pipeline logs and approvals to find who deployed |
| Old changeset treated as new | Changed `id`, `author`, or changelog path | Compare with `DATABASECHANGELOG`; handle logical identity with verification |
| Database holds old comment despite Git edit | Changeset ran before the comment was edited | Do not arbitrarily edit history table; note updates in release record/issue |
| Checksum mismatch after editing file | Content of an already-deployed changeset was modified | Compare revisions; create a new changeset for actual changes |
| Context was set yet fixture still ran in production | Filter not passed properly or context semantics misunderstood | Use explicit filtering rules and check `status`/`updateSQL` with production config |
| Unable to tell which commit deployed | Relied solely on `DATABASECHANGELOG` without saving release metadata | Link commit/artifact/job in release records |
| Comment claims rollback is safe yet data was lost | Comment failed to reflect real rollback impact | Test rollback on representative data and update the recovery plan |
| `DATABASECHANGELOG` says executed yet schema drifted | Manual DB edits outside Liquibase or migration differed from expectations | Run snapshot/diff/DDL checks, investigate drift, and fix via controlled migration |

When handling these issues, prioritize confirming the target database, Liquibase version, and changelog revision. Never edit `DATABASECHANGELOG` directly to "pretty up" reports without evaluating consequences to identity and history.

## 19. Practice exercise: setting up traceability for a migration

Suppose the system needs a new table storing order status transition history. The work is tracked under **ORDER-319**.

**Step 1 — Define metadata:** pick a stable `id`, set `author` to the owning team, and write a `comment` explaining status-auditing intent and noting data growth considerations. Place the file in the migration directory for the same revision.

**Step 2 — Write the changeset:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-07-create-order-status-history
      author: order-team
      comment: >-
        ORDER-319: Store order status transition history for business
        investigations and reconciliation. Assess data growth and
        retention policy before production release.
      changes:
        - createTable:
            tableName: order_status_history
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: varchar(30)
                  constraints:
                    nullable: false
              - column:
                  name: changed_at
                  type: timestamp
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: order_status_history
~~~

This is a basic schema example; foreign keys, indexes, ID generation strategy, timezones, retention policies, and performance requirements must be added according to your actual DBMS and business rules. Rolling back via `dropTable` will wipe historical data once records arrive; evaluate separately before deployment.

**Step 3 — Link to origin:** in the PR, cite `ORDER-319` and describe how the application writes to the table. Reviewers verify table/column names, permissions, indexes, backfill needs if any, rollback, and comment. The ticket ID points to design decisions without bloating the changeset.

**Step 4 — Test:** run `validate`, `status`, generate planned SQL, and run `update` on a test database. Confirm the `order_status_history` table and its corresponding record in `DATABASECHANGELOG`.

**Step 5 — Reconcile history:** run a query filtering by the changeset identifier:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM,
    COMMENTS,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
WHERE ID = '20261119-07-create-order-status-history'
  AND AUTHOR = 'order-team';
~~~

Never omit `FILENAME` when reconciling, because `id` + `author` is not the entire identifier. Multiple databases or changelogs may share the same `id`/`author` with different paths. When exact verification is needed, match `FILENAME` against the effective path Liquibase recorded.

**Step 6 — Release handoff:** record the Git SHA, artifact, environment, pipeline job, and check results. Promote the same tested revision to staging and then production. Verify each database's own history after `update`.

**Step 7 — Practice an investigation scenario:** suppose two months later a status-update bug occurs. From `order_status_history`, find when the data appeared; from `DATABASECHANGELOG`, locate the table-creation changeset and comment `ORDER-319`; from the PR and release record, trace the design, application version, and related deployment.

Through this workflow, comments serve to **explain purpose**, metadata serves for **identification**, `DATABASECHANGELOG` serves for **reconciling deployment status**, and the release system serves for **tracing decisions alongside deployments**.

## 20. Checklist before merge and deployment

- [ ] The changeset has a stable `id`, `author`, and changelog path.
- [ ] The comment explains *why* the change is needed, rather than repeating the change type name.
- [ ] The comment includes a ticket code or appropriate design reference.
- [ ] The comment contains no credentials, personal data, or sensitive information.
- [ ] Preconditions, rollback, and DBMS/environment restrictions are declared via verifiable attributes.
- [ ] Contexts/labels were verified against actual filters and CI/CD configuration.
- [ ] Already-deployed changesets have not been arbitrarily modified.
- [ ] Old files are not moved without a plan preserving `FILENAME`/`logicalFilePath`.
- [ ] The changelog passed `validate`; planned SQL was reviewed.
- [ ] The migration was tested on both a fresh database and a database with representative data.
- [ ] `DATABASECHANGELOG` and actual schema were reconciled after `update`.
- [ ] Git SHA, artifact, deployment job, and environment are recorded in the release record.
- [ ] Reviewers understand how to roll back or forward-fix if the migration runs into trouble.
- [ ] History rows and comments can be traced back to the exact PR/issue.
- [ ] `AUTHOR`, `COMMENTS`, or `DEPLOYMENT_ID` are not treated as complete proof of approvers or the full deployment process.

**Remember:** changeset comments preserve **rationale and context**; `id`, `author`, and changelog path establish **identity**; conditional attributes describe **when Liquibase may consider running**; `DATABASECHANGELOG` records **execution state per database**. Combining those signals with Git and CI/CD produces a reliable audit trail for schema and data changes across the application's lifecycle.
