# Changeset Structure and How to Name id and author

In the **Changeset** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, this lesson focuses on Liquibase's fundamental unit of change: a **changeset**. Mastering changeset structure and how to name **id** and **author** is essential for managing schema and data changes with changelogs, validating migrations before execution, tracking checksums and deployment history, writing rollbacks, and promoting the same migration set across environments through Spring Boot or CI/CD.

A changeset describes a change step managed by Liquibase. When running a migration, Liquibase checks whether that changeset has already been recorded on the target database, then decides whether to apply it or handle it according to configured attributes. Therefore, `id` and `author` are not just metadata for reading source code; they are components of the **historical identifier**.

## 1. From changelog to changeset

Three concepts need to be distinguished:

- **Changelog** is the file that declares a list of changesets, or declares child changelog files via `include`/`includeAll`.
- **Changeset** is an identifiable unit of change. It contains one or more changes, execution conditions, and optionally a corresponding rollback.
- **Change** is a specific operation such as `createTable`, `addColumn`, `createIndex`, `insert`, `update`, or `sql`.

Relationship diagram:

~~~text
db.changelog-master.yaml        (root changelog)
├── include changes/001.yaml   (child changelog)
│   ├── changeSet A
│   │   ├── id + author
│   │   ├── changes
│   │   └── rollback
│   └── changeSet B
└── include changes/002.yaml
    └── changeSet C
~~~

Liquibase reads the changelog in the order determined by its contents and `include` directives. Execution order depends on position in the changelog and how files are loaded, **not** on sorting `id` alphabetically or numerically.

A changeset should represent a change with a clear purpose, verifiable impact, and an appropriate rollback or recovery strategy. Not every SQL statement has to become its own changeset; closely related operations can belong to the same changeset if doing so aligns with the DBMS's transactional capabilities and the recovery strategy.

## 2. Minimal changeset structure in YAML

Example of creating a customer table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer
~~~

The structure consists of four parts:

1. **databaseChangeLog** is the root element of the YAML document.
2. **changeSet** opens a new migration unit.
3. **id** and **author** are the two required fields for Liquibase to identify the changeset along with the changelog path.
4. **changes** contains the list of operations; **rollback** describes the reversing action when needed.

All attributes reside inside the same `changeSet` object; YAML is sensitive to whitespace and indentation levels. Placing `changes` or `rollback` at the wrong indentation level can cause parse errors or produce an unintended structure.

In this example, the rollback drops the entire table to illustrate syntax. That action can cause data loss; on systems that already hold live data, you must carefully evaluate the risk and use an appropriate recovery strategy. Do not treat a syntactically valid rollback block as proof that rolling back is safe.

### Key fields

| Field | Role | Notes |
|---|---|---|
| id | Author-defined identifier | Required; should be stable and unique within the changelog file |
| author | Author or owning team identifier | Required; part of the identifying key |
| changes | Deployment operations | Typically consists of one or more change types |
| rollback | Recovery operations | Can be defined explicitly; some change types support automatic rollback, though you should not assume every operation does |
| comment | Explains the purpose of the change | Useful during reviews and history investigations |
| preConditions | Conditions checked before execution | Can halt, warn, skip, or mark as ran depending on configuration |
| contextFilter | Selects changesets by context | Must align with the deployment command's contexts |
| labels | Tags for filtering execution scope | Not an access-control mechanism |
| dbms | Selects the target DBMS type | Prevents running dialect-specific SQL on an incompatible DBMS |
| runInTransaction | Controls changeset transaction wrapping | Actual behavior depends on the DBMS's DDL transaction support |
| runOnChange | Allows re-running when content changes | Suitable for certain recreatable objects; should not be used indiscriminately for data migrations |
| runAlways | Re-runs every time Liquibase processes the changelog | Use only for cases designed to repeat safely |

Supported attributes and their exact representation names may differ across Liquibase versions or changelog formats. When applying examples to a specific project, consult the documentation and run the `validate` command of the Liquibase version in use to verify.

## 3. The actual identifier key: id + author + filename

Liquibase identifies a changeset by the tuple:

~~~text
(ID, AUTHOR, FILENAME)
~~~

Where:

- **ID** comes from the changeset's `id` attribute.
- **AUTHOR** comes from the `author` attribute.
- **FILENAME** is the changelog path Liquibase uses to record the changeset, or the configured logical path if `logicalFilePath` is used.

For example, the following two changesets have the same `id` and `author`:

~~~text
changes/customer/001.yaml  | id=add-phone | author=team-db
changes/order/001.yaml     | id=add-phone | author=team-db
~~~

If `FILENAME` differs, these are two distinct historical identifiers. However, when the same file contains two changesets with the **same id and same author**, their identifiers collide and must be fixed before deployment.

The `DATABASECHANGELOG` table records this key alongside fields such as `DATEEXECUTED`, `EXECTYPE`, and `MD5SUM`. You can look up a changeset using SQL:

~~~sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '20261119-001-create-customer'
  AND AUTHOR = 'team-db';
~~~

The query above may return multiple rows if the same `id` and `author` are used across multiple files. When matching a specific changeset, you must also inspect `FILENAME` and, when needed, filter by the exact `FILENAME` value stored by Liquibase. Never rely on `id` alone to conclude that a change has already run.

A recorded changeset normally will not run again simply because `update` is invoked again. Liquibase compares the three-part tuple above and handles exceptions according to attributes such as `runOnChange` or `runAlways`.

### Why does the changelog path matter?

Suppose a changeset was deployed while located at:

~~~text
db/changelog/changes/2026/customer.yaml
~~~

Later, you move the file to:

~~~text
db/changelog/customer.yaml
~~~

If Liquibase sees a different `FILENAME`, the same `id` and `author` may be treated as a new changeset and selected to run again. For operations like `createTable` or `addColumn`, this can lead to "object already exists" errors or unintended data changes.

When you need to reorganize directories after deployment, you must control the identifier path. Liquibase supports the **logicalFilePath** mechanism to decouple the logical name stored in history from the file's physical location. Configure the scope and syntax supported by your Liquibase version, then compare it against the `FILENAME` values stored in `DATABASECHANGELOG` before redeploying.

Practical rule: **keep the id–author–filename tuple stable after release**. Renaming files, changing `author`, or editing `id` after execution must all be treated as identifier changes, not harmless code cleanup.

## 4. How to name id: unique, stable, and traceable

Liquibase itself does not require `id` to be an incrementing number or a UUID. Semantically, `id` is a string convention defined by the development team. A good convention should simultaneously satisfy four goals:

1. **Unique** within scopes where changelogs could collide, especially within the same file.
2. **Immutable** once deployed to any environment.
3. **Readable and searchable** when inspecting logs, PRs, or `DATABASECHANGELOG`.
4. **Parallel-friendly** across multiple branches with minimal merge conflicts.

Several common strategies exist:

| Naming style | Example | Pros | Things to watch out for |
|---|---|---|---|
| Sequential numbers | 001, 002, 003 | Short, easy to scan in small files | Prone to collisions across branches and renumbering during merges |
| Date/time + sequence | 20261119-001 | Easy to trace by creation batch | Can still collide if multiple people create changesets at the same time |
| Ticket code + action | DB-184-add-phone | Tied directly to business requirements | Requires consistent ticket codes and no reuse |
| Date/time + meaningful name | 20261119-001-add-phone | Easy to find in logs, reduces confusion | Names can get long; must remain unchanged after deployment |
| UUID | 8f42... | Very low collision probability | Hard to read during manual investigation |

No single convention fits every project. For teams working concurrently across multiple branches, a practical option is:

~~~text
YYYYMMDD-NNN-action-target
20261119-001-create-customer
20261119-002-add-index-customer-email
20261120-001-add-customer-phone
~~~

In projects using issue trackers, you can include the ticket code:

~~~text
20261119-DB184-add-customer-phone
~~~

These strings are **immutable identifiers**, not sorting keys. Liquibase executes according to changelog order, so changing an `id` suffix from `001` to `002` will not make the changeset run earlier or later; instead, it may create a new identifier if history already exists.

### Guidelines to avoid id collisions

- Document the `id` naming convention in team guidelines and enforce it in code reviews.
- Check `id` + `author` within the file being edited, especially when two branches append changesets to a shared file.
- Keep changesets in stably managed files; avoid consolidating, renaming, or renumbering already-released changesets.
- Use concise descriptions of the action and target, such as `add-customer-phone` instead of `fix` or `update`.
- Never include passwords, customer data, tokens, or secrets inside an `id`.
- Preserve exact casing and characters of `id` after deployment. Do not assume two case variants are guaranteed to be treated as equivalent.
- Do not rely on having the same `id` in two separate files to dodge naming discipline; prefer unique, easily searchable identifiers across the entire module.

### Why put id inside YAML quotes?

Example:

~~~yaml
id: "001"
id: "20261119-001"
id: "DB-184-add-phone"
~~~

Using quotes consistently makes it explicit that `id` is a string, especially for numeric-only values, values with leading zeros, or patterns that a YAML parser might interpret as another data type. This keeps the `id` consistent across source files, logs, and `DATABASECHANGELOG`.

Avoid changing an `id` merely for cosmetic formatting after deployment. For instance, if a migration was recorded with id `001`, do not change it to `1` even though the two strings may look like mere formatting differences.

## 5. How to name author: individual writer or owning team?

The `author` attribute identifies who or which team is responsible for creating the changeset. Liquibase uses this value in the identifying key, but `author` is **not** a database login account and does not determine execution privileges.

Two common ways to manage `author`:

**By individual:** each team member uses a stable identifier, such as `minh.nguyen`. This lets you search changes by creator, though the organization must handle account renames, team transfers, or departures.

**By team:** use a stable identifier such as `team-db` or `platform`. This fits shared changelogs well and stays resilient through staffing changes; who opened and reviewed the PR can be tracked in Git for detailed traceability.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-DB184-add-customer-phone"
      author: "team-db"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
~~~

Several rules should be agreed upon:

- Choose a stable `author` standard at the start of the project; avoid mixing personal names, emails, and team names without convention.
- Do not change `author` just because someone else takes over maintenance.
- Do not set `author` to environment names such as `dev` or `prod`; environments are controlled via runtime configuration and filters.
- Do not use `author` to differentiate two changesets that ought to have distinct `id` values in the same file.
- If you need to know who performed a deployment, use CI/CD audit logs, migration service accounts, and release history; `author` primarily records who created the migration.

For example, if a changeset originally had `author` set to `team-db` and already ran, and was later changed to `platform`, Liquibase may treat it as a different changeset even though `changes` and `id` stayed the same. Therefore, standardizing the `author` naming must happen **before** the initial deployment; older historical data requires a controlled compatibility plan.

## 6. One changelog with multiple changesets

Consider a three-step example that creates a table, adds a constraint, and inserts reference data:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-country"
      author: "team-db"
      comment: "Create country reference table"
      changes:
        - createTable:
            tableName: country
            columns:
              - column:
                  name: code
                  type: VARCHAR(2)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: country

  - changeSet:
      id: "20261119-002-unique-country-name"
      author: "team-db"
      changes:
        - addUniqueConstraint:
            tableName: country
            columnNames: name
            constraintName: uq_country_name
      rollback:
        - dropUniqueConstraint:
            tableName: country
            constraintName: uq_country_name

  - changeSet:
      id: "20261119-003-insert-country-vn"
      author: "team-db"
      changes:
        - insert:
            tableName: country
            columns:
              - column:
                  name: code
                  value: "VN"
              - column:
                  name: name
                  value: "Viet Nam"
      rollback:
        - delete:
            tableName: country
            where: "code = 'VN'"
~~~

Note the following:

- All three changesets live in one changelog, share the same `author`, and have **different ids**.
- The file is processed in declaration order: create the table first, add the constraint next, and insert data last.
- Each changeset has its own rollback; rolling back multiple changesets is normally executed in reverse order of deployment.
- The data rollback in the example is illustrative only. If the application has modified the `VN` record or created foreign-key references to it, the `delete` operation may cause data loss or fail due to foreign-key constraints.
- Do not lump all three steps into one changeset just to have fewer `id` values; splitting into independent steps makes history and impact easier to track when business rules allow.

If you need to adjust a column or data later, create a **new** changeset rather than editing an already-executed changeset. Each time a new changeset is added, previous history remains intact so Liquibase knows what has already been deployed.

## 7. Structure in XML and formatted SQL

The semantics of `id`, `author`, and `changeset` do not depend on whether you choose YAML, XML, JSON, or Liquibase formatted SQL. Each format has its own representation, yet all participate in the same identification and history mechanism.

### XML

The example below illustrates where `id` and `author` go on the `changeSet` element. In a real project, `databaseChangeLog` requires the XML namespace and `schemaLocation` matching the Liquibase version in use.

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261119-004-add-country-region" author="team-db">
        <addColumn tableName="country">
            <column name="region" type="VARCHAR(50)"/>
        </addColumn>
        <rollback>
            <dropColumn tableName="country" columnName="region"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

### Formatted SQL

Liquibase can also read SQL files using directive comments:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-005-create-audit-event
CREATE TABLE audit_event (
    id BIGINT PRIMARY KEY,
    event_name VARCHAR(100) NOT NULL
);

--rollback DROP TABLE audit_event;
~~~

In formatted SQL, the `--changeset author:id` syntax places `author` before and `id` after the colon. This is easy to mix up when switching from YAML/XML to SQL. Writing it backwards as `id:author` will cause Liquibase to record a different identity than intended.

Do not treat plain SQL without Liquibase markers as equivalent to a formatted SQL changelog. In formatted SQL, the special comment lines are part of the control structure and must be preserved accurately.

## 8. Execution-control attributes attached to a changeset

Beyond `id` and `author`, a changeset can carry conditions and filters that decide when it runs:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-006-add-debug-note"
      author: "team-db"
      contextFilter: "dev"
      labels: "experimental"
      dbms: "postgresql"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: debug_note
                  type: VARCHAR(200)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: debug_note
~~~

Here:

- **contextFilter: dev** restricts changeset selection by context.
- **labels: experimental** allows filtering by deployment labels.
- **dbms: postgresql** restricts the changeset to PostgreSQL.
- **preConditions** verifies that the `customer` table already exists before adding the column.
- **rollback** describes how to drop the column during recovery.

With a non-matching filter, the changeset may not be selected for the run even if it is not yet in `DATABASECHANGELOG`. If a precondition fails, behavior depends on `onFail` or `onError`; for example, `HALT` stops the deployment, whereas `MARK_RAN` can record the changeset as ran without executing its changes.

Filters and preconditions **do not replace** `id` or `author`. The same changeset is identified by the same three-part tuple across all environments; whether it executes in a particular environment is a separate concern.

## 9. Attributes that allow a changeset to re-run

Normally, a recorded changeset will not run again on subsequent `update` invocations. Two attributes alter this rule:

- **runOnChange: true**: Liquibase may re-run the changeset when content changes alter its checksum. Often used for definitions of re-applicable objects such as certain views or stored procedures.
- **runAlways: true**: Liquibase runs the changeset on every matching `update`, even when previously recorded.

Example illustrating a changeset that can re-run when a view definition changes:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-007-view-customer-email"
      author: "team-db"
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_email
            replaceIfExists: true
            selectQuery: "SELECT id, email FROM customer"
~~~

Actual behavior of `replaceIfExists` and view redeployment depends on the DBMS, so it must be verified on the target system. Do not enable `runOnChange` on a column-addition or data-insertion migration just to avoid creating a new `id`; doing so can cause non-idempotent operations to execute repeatedly.

When Liquibase records history, **MD5SUM** helps detect whether a changeset's content has changed compared to its previous execution. If an already-executed changeset is modified without being designed for re-execution, Liquibase can report a checksum error. This is an important safeguard: the default resolution is to restore the old changeset content and create a new changeset for the adjustment, not to delete history or bypass checksums.

## 10. Lifecycle of id and author from pull request to production

A healthy workflow includes these steps:

1. **Create the changeset** in its assigned changelog, choosing `id` and `author` according to team convention.
2. **Review the content**: inspect the goal, change types, identifying key, ordering, data compatibility, and rollback.
3. **Technical validation**: run `validate`, `status`, and `update-sql` against a test database configured like the target environment.
4. **Execute in development**: run `update`, then verify the schema, data, and `DATABASECHANGELOG`.
5. **Promote the exact same artifact** through staging and production, keeping the tested `id`, `author`, `filename`, and content unchanged.
6. **Track history**: save deployment logs and verify `EXECTYPE`, `MD5SUM`, and execution timestamps.
7. **Future changes**: if adjustments are needed, add a new changeset and keep older changesets immutable.

Spring Boot configuration can point to the changelog via **spring.liquibase.change-log**; CLI or CI/CD pipelines specify the corresponding changelog and connection. All rely on the target database's history. As a result, a changeset that has already run in development may still be pending in production even though its `id` and `author` are identical.

When multiple developers work concurrently, two branches may introduce changesets with the same `id` and `author` in one file. Collisions must be caught during review/merge before the migration runs in any shared environment. Resolve conflicts before release; once a changeset has been recorded on a real database, arbitrarily changing `id` or `author` is no longer safe.

## 11. How to check recorded and pending changesets

Assuming the database connection and root changelog are properly configured in Liquibase CLI:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **validate** checks changelog structure and catches errors such as duplicate identifiers within the loaded scope.
- **status --verbose** shows which changesets Liquibase currently considers unapplied for the active configuration.
- **update-sql** generates the planned SQL for an update, making it convenient to review before execution.

After confirming the target database and SQL impact:

~~~bash
liquibase update
liquibase history
~~~

`history` displays the history Liquibase has recorded. You can also query directly with SQL:

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

When interpreting results:

- **EXECUTED** generally means the changeset's contents were executed.
- **RERAN** can appear when a changeset was executed again.
- **MARK_RAN** means the changeset was recorded as ran while its changes may not have executed, for example due to preconditions or history-sync operations.

Do not assume the actual schema is guaranteed to be right just because a history row exists. Verify the corresponding objects, constraints, and data. Conversely, if an object already exists while the changeset has no history entry, manual SQL outside Liquibase or an incomplete baseline process may have occurred.

## 12. Common pitfalls when naming id and author

| Symptom | Cause | How to handle |
|---|---|---|
| Two changesets in the same file are flagged as duplicates | Same `id` and `author` | Pick unique `id` values before release; run `validate` |
| An old changeset reappears in `status` | `id`, `author`, or `FILENAME` was edited | Compare all three components with `DATABASECHANGELOG`; restore the historical identifier |
| Migration fails because a table/column already exists | Changeset is treated as new after a path move, or schema drift occurred | Inspect history, `logicalFilePath`, and schema state; avoid blindly re-running |
| Fixing a typo in an old changeset triggers a checksum error | Already-executed migration content was modified | Restore original content, keep history intact, and write a new corrective changeset |
| `id` looks right but is parsed differently by YAML | `id` is numeric or uses special syntax without quotes | Wrap `id` in double quotes from creation |
| Unable to trace who is responsible | `author` chosen arbitrarily or changed to the merger's name | Standardize a stable `author` and link to PRs/tickets via Git |
| Production skips a changeset | Context/label/dbms mismatch or already recorded | Check filters and `DATABASECHANGELOG` on production itself |
| Changeset runs again unexpectedly | `runAlways` or `runOnChange` enabled inappropriately | Review attributes and idempotent design; create a new changeset when needed |
| Rollback impact is larger than expected | Rollback drops a table or data already in use | Check dependencies, take backups, test recovery, and choose a safe strategy |

Never directly edit `ID`, `AUTHOR`, or `FILENAME` in `DATABASECHANGELOG` to mask an error. This table holds Liquibase's history, and manual edits can break pending-changeset detection, checksum verification, or rollback handling. Cases such as baselining, history synchronization, or path migration require a dedicated, verified transition procedure.

## 13. Self-check practice exercise

**Scenario:** the application needs to add a `phone` column to the `customer` table. The team agreed to use `team-db` as `author` and an `id` format of date + sequence + description.

Create the changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-008-add-customer-phone"
      author: "team-db"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: phone
~~~

Follow this sequence:

1. Read the changeset and explain the three parts of its identifying key: `id`, `author`, and file path.
2. Run `validate` to confirm the changelog is valid.
3. Run `status --verbose` against the development database and observe the pending changeset.
4. Run `update-sql` to inspect the planned `ALTER TABLE` statement.
5. Run `update` on a test database, then verify the `phone` column and the history row in `DATABASECHANGELOG`.
6. Run `status` again. The changeset should no longer appear in the pending list.
7. Try **only on a learning/sandbox database**: change the `id` or `author` of the recorded changeset and re-run `status` **without running update**. Observe that Liquibase may treat it as a new identifier.
8. Immediately restore the original `id`/`author`. Never test identifier modifications like this on production.

Self-check question: If a change has already run on development but not yet on staging, should you edit the `id` or keep it unchanged? **Keep it unchanged.** Each database maintains its own `DATABASECHANGELOG`; differing states across environments are normal.

Another question: If you need to change the data type of `phone` after the changeset has been deployed, should you edit changeset `008`? **No.** Create a new changeset such as `20261120-001-alter-customer-phone` with an appropriate data migration and rollback plan.

## 14. Checklist when reviewing a changeset

- [ ] The file containing the changeset is in the root changelog or properly included.
- [ ] `id` is a meaningful, stable string and does not collide with other changesets.
- [ ] `author` follows the team convention and is not changed to match the reviewer.
- [ ] The full `id`–`author`–`filename` tuple has been considered, including any `logicalFilePath` effects.
- [ ] Changeset order in the changelog matches schema and data dependencies.
- [ ] Changes are properly indented/nested in YAML/XML/SQL and pass `validate`.
- [ ] Each changeset has a clear goal, reasonable scope, and a considered recovery approach.
- [ ] Context, label, `dbms`, preconditions, and re-run attributes are used intentionally.
- [ ] Neither `id`, `author`, nor content of already-deployed changesets has been edited.
- [ ] `update-sql` was reviewed and target database/schema confirmed before running `update`.
- [ ] `DATABASECHANGELOG` and actual schema were verified after deployment.
- [ ] The same artifact and changelog are promoted across environments.

Changeset structure tells Liquibase **what needs to change**, while the `id`–`author`–`filename` tuple tells it **which changes have already been recorded** on the target database. When naming conventions remain consistent and released changesets stay immutable, deployment history stays traceable, updates can be verified, and coordinating migrations across Spring Boot or CI/CD becomes far safer.
