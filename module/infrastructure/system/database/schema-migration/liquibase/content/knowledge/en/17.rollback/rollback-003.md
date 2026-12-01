# Writing Rollbacks for Formatted SQL and sqlFile

A successful migration does not only describe how to **take a database from state A to state B**, it must also answer: if the release needs to be canceled, **what step can return the database to its prior state without losing data or breaking the running application version?** With Liquibase, the answer depends on the change type, the DBMS's transactional capabilities, and **how you declare the rollback in the changelog**. In particular, hand-written SQL via *formatted SQL* or loaded via *sqlFile* cannot be assumed to have an automatic rollback simply because Liquibase manages history.

This lesson belongs to the **Rollback** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The overall module goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The content here focuses on **two ways to write rollbacks for custom SQL**: the `--rollback` directive in formatted SQL changelogs, and the `rollback` element pointing to a corresponding `sqlFile` in XML/YAML changelogs. After studying this, you will be able to choose the right implementation approach, write runnable lab examples, and understand the operational limits of rollbacks.

## 1. Understanding Rollback: Technical Operation vs. Business Outcome

**Rollback** in Liquibase is the execution of reverse changes corresponding to one or more recorded changesets, within a scope selected by count, tag, or date (depending on command and version). Liquibase relies on history in **DATABASECHANGELOG** to determine which changesets executed, rather than inferring from current table state how to reverse the SQL.

Example:

~~~text
Before migration
  orders table does not have index idx_orders_created_at

After migration
  index idx_orders_created_at exists

Desired rollback
  newly created index is dropped, orders records remain unchanged
~~~

This case is fairly easy to reverse. Now suppose the migration is:

~~~sql
UPDATE orders SET status = 'CANCELLED' WHERE status = 'PENDING';
~~~

A naive rollback changing CANCELLED back to PENDING would be **wrong** if some rows were already CANCELLED beforehand, or if statuses were modified by the application after the migration. For data changes, "writing the opposite SQL statement" does not mean "restoring the exact original data."

| Scenario | Can it be rolled back with simple SQL? | Main risk |
|---|---|---|
| Standard CREATE INDEX | Usually via DROP INDEX | Locks, slower queries, index backing a constraint |
| Newly added ADD COLUMN with no data | Structurally possible via DROP COLUMN | Loss of data written to the column post-deploy |
| New CREATE VIEW | Can DROP VIEW | Dependencies from other views or applications |
| CREATE OR REPLACE existing VIEW | Must restore the **old definition**, not just DROP | Loses the view needed by the previous app version |
| INSERT reference catalog data | Can DELETE new keys if safe | Foreign keys and newly generated business dependencies |
| Bulk UPDATE/DELETE of data | Usually needs a snapshot, history table, or forward-fix | Cannot recover overwritten information |
| DROP TABLE or DROP COLUMN | Cannot recover data merely by re-CREATING | Loss of data, indexes, constraints, and relationships |

**Principle:** design rollbacks based on the target recovery state and real data, not merely on symmetrical SQL syntax.

## 2. Formatted SQL and sqlFile Are Two Different Mechanisms

Both approaches let you write SQL directly, but Liquibase parses them differently.

| Aspect | Formatted SQL changelog | sqlFile change type |
|---|---|---|
| Primary file | A `.sql` file with `--liquibase formatted sql` header and changeset directives | XML/YAML/JSON changelog declaring the `sqlFile` change type |
| Changeset boundary | `--changeset author:id` line inside the SQL file | `changeSet` element in the parent changelog |
| Forward SQL | Written right after the changeset directive | Read from the declared `path` |
| Custom rollback | `--rollback` directive inside the formatted SQL changeset itself | `rollback` block inside the changeSet, optionally containing `sqlFile` pointing to a reverse SQL file |
| Path/encoding | Formatted SQL file must be recognized by Liquibase as a changelog | Watch `path`, `relativeToChangelogFile`, `encoding`, and packaging |
| Common mistake | Writing `--rollback` as an ordinary SQL comment, missing header, or wrong placement | Thinking Liquibase auto-infers reverse SQL or reads `--rollback` inside a raw SQL file |

Diagram:

~~~mermaid
flowchart LR
  A["Formatted SQL .sql"] --> B["--changeset"]
  B --> C["Forward SQL"]
  B --> D["--rollback reverse SQL"]
  E["XML/YAML Changelog"] --> F["changeSet"]
  F --> G["sqlFile: forward.sql"]
  F --> H["rollback / sqlFile: rollback.sql"]
~~~

**Crucial point:** a SQL file loaded by **sqlFile** as plain SQL content **does not automatically become a formatted SQL changelog** just because it contains `--rollback`-style comments. For Liquibase to manage rollback for a sqlFile, you must declare it in the changeset's rollback structure inside the parent changelog.

## 3. Minimal Syntax: Rollback in Formatted SQL

The SQL file must begin with the identification header and a changeset directive:

~~~sql
--liquibase formatted sql

--changeset database-team:20261119-001-create-status-table
CREATE TABLE status_code (
    code VARCHAR(24) PRIMARY KEY,
    description VARCHAR(120) NOT NULL
);

--rollback DROP TABLE status_code;
~~~

How to read this:

1. `--liquibase formatted sql` tells Liquibase to parse the file as a Liquibase SQL changelog.
2. `--changeset database-team:20261119-001-create-status-table` starts a changeset with a stable author and id.
3. `CREATE TABLE ...` is the *forward SQL*.
4. `--rollback DROP TABLE status_code;` is a **rollback metadata directive**, not a statement executed during a normal `update`.
5. When a rollback is requested for a scope including this changeset, Liquibase executes the declared `DROP TABLE` command.

**Warning:** this example is suitable for a lab or when the table contains no real data. If status_code is used by the system and already has rows or FK references, DROP TABLE may fail or cause data loss. Having a syntactically valid rollback directive does not mean it is safe in production.

### 3.1. Requirements for Liquibase to Recognize the Rollback Properly

- The file must be a **formatted SQL changelog**, not plain SQL.
- The `--rollback` directive must sit inside the exact changeset it is meant to reverse.
- The directive name and comment format must match the Liquibase version in use.
- If the rollback is a SQL statement, express it clearly with a statement terminator matching the delimiter configuration.
- Do not write the rollback as an ordinary forward SQL statement at the bottom of the file: it would execute during `update`, accidentally undoing the change just applied.

**Wrong** example:

~~~sql
--liquibase formatted sql

--changeset team:wrong-example
CREATE TABLE status_code (code VARCHAR(24) PRIMARY KEY);
DROP TABLE status_code;
~~~

The DROP statement here is not marked as a rollback; it belongs to forward SQL. Avoid writing this.

## 4. Rolling Back Multiple SQL Statements in One Formatted SQL Changeset

If a changeset contains two operations, the rollback must reverse them in **reverse dependency order**. PostgreSQL example:

~~~sql
--liquibase formatted sql

--changeset database-team:20261119-002-create-audit-objects
CREATE TABLE audit_event (
    id BIGINT PRIMARY KEY,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_audit_event_created ON audit_event (created_at);

--rollback DROP INDEX idx_audit_event_created;
--rollback DROP TABLE audit_event;
~~~

During rollback, the index must be dropped before dropping the table. Multiple `--rollback` lines let you declare separate, clear reverse statements; keep each directive to a complete SQL statement to avoid ambiguity between newlines and statement delimiters.

This example still carries data-loss risk if the audit_event table already received records while the application ran. In production, consider **separating table creation and index creation into distinct changesets**, so you can roll back the index without dropping the table.

### 4.1. One Changeset or Multiple Changesets?

| Organization style | Pros | Cons |
|---|---|---|
| One changeset with multiple SQL statements | Concise, fits operations that truly must be one unit | Harder to split rollbacks, especially when the DBMS cannot roll back all DDL |
| One responsibility per changeset | Easy to review, test, and selectively roll back in order | More IDs and more files/blocks |
| Split into expand/migrate/contract phases | Fits systems with live data and rolling deployments | Requires application coordination and multi-phase rollouts |

Smaller, clearer changesets are usually preferred. Never cram a long data migration together with a DROP COLUMN into one changeset just because the SQL feels convenient to write.

## 5. A Safer Example: Rolling Back CREATE VIEW

Suppose the customer table already exists and we create **a new view** for the application to read active customers:

~~~sql
--liquibase formatted sql

--changeset database-team:20261119-003-create-active-customers-view dbms:postgresql
CREATE VIEW active_customers AS
SELECT id, email
FROM customer
WHERE active = TRUE;

--rollback DROP VIEW active_customers;
~~~

This case is usually easier to roll back than DROP TABLE, provided no other views or features depend on active_customers. The `dbms:postgresql` attribute in the changeset header specifies the intended DBMS; verify attribute syntax for your Liquibase version and actual DBMS SQL.

### 5.1. Replacing an Existing View Requires Restoring the Old Definition

If the view already existed and we write:

~~~sql
CREATE OR REPLACE VIEW active_customers AS
SELECT id, email, status
FROM customer
WHERE active = TRUE;
~~~

Rolling back with `DROP VIEW active_customers` is usually **wrong**: the view existed before the migration. To restore the prior schema, the rollback must recreate the exact old view definition while accounting for dependencies and PostgreSQL version rules. If `CREATE OR REPLACE VIEW` is disallowed by the DBMS when changing the column list that way, design a different migration.

Before writing a `CREATE OR REPLACE VIEW` rollback, capture the **version-controlled definition** from the previous release. Never assume you can read the old definition after the migration has overwritten it without a saved copy.

## 6. sqlFile: Separating Forward SQL from the Changelog

When SQL is lengthy or needs DBMS-specific syntax, you can use **sqlFile** inside an XML/YAML changeset while keeping the actual SQL in a separate file.

Example resource layout (illustrative only; not required to create these files in this lesson):

~~~text
src/main/resources/db/changelog/
├── master.yaml
├── changes/
│   └── 20261119-order-index.yaml
└── sql/
    ├── 20261119-create-order-index.sql
    └── 20261119-drop-order-index.sql
~~~

Forward SQL file:

~~~sql
-- 20261119-create-order-index.sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
~~~

Reverse SQL file:

~~~sql
-- 20261119-drop-order-index.sql
DROP INDEX idx_orders_customer_created;
~~~

For PostgreSQL, these two statements illustrate a standalone index, not an index used by the DBMS to enforce a constraint. Dropping the index can still hurt performance; check target queries before rolling back.

**You do not need `--liquibase formatted sql` in files loaded via sqlFile like this example.** They are raw SQL content for the change type, while ID/author/rollback live in the parent changelog.

## 7. Declaring sqlFile and Rollback in YAML

The `changes/20261119-order-index.yaml` file can contain:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-004-create-order-index
      author: database-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: customer_id
        - columnExists:
            tableName: orders
            columnName: created_at
      changes:
        - sqlFile:
            path: ../sql/20261119-create-order-index.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            endDelimiter: ";"
            stripComments: false
      rollback:
        - sqlFile:
            path: ../sql/20261119-drop-order-index.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            endDelimiter: ";"
            stripComments: false
~~~

**Explanation:**

- `changes` holds forward SQL; `rollback` holds reverse SQL.
- Both live inside **one changeSet**, tying rollback history to the deployed changeset.
- `path` points to the exact SQL file; since the changelog sits in the changes directory, `../sql/...` goes up one level then into sql.
- `relativeToChangelogFile: true` resolves paths relative to **the changelog containing sqlFile**, not the current terminal working directory.
- `encoding: UTF-8` requires the SQL file to be saved in the chosen encoding.
- `splitStatements` and `endDelimiter` control how content is split into SQL statements; in this example each file has a single statement ending with a semicolon.
- `stripComments` determines whether SQL comments are stripped where supported; do not rely on comments containing rollback directives as changelog metadata.

**Version note:** attributes and parser edge-case behavior should be tested against your specific Liquibase runtime. `sqlFile` does not guarantee every complex SQL script can be safely split on semicolons.

### 7.1. Root Changelog Including the Changeset

A master YAML file can reference child changelogs:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/20261119-order-index.yaml
      relativeToChangelogFile: true
~~~

Ensure the orders table and columns are created by prerequisite changesets before the index changeset runs. Liquibase executes changesets in changelog order; it does not infer dependencies from SQL filenames.

## 8. XML Equivalent: Rollback Containing sqlFile

If the system standardizes changelogs on XML, you can declare:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet
        id="20261119-004-create-order-index"
        author="database-team"
        dbms="postgresql">

        <sqlFile
            path="../sql/20261119-create-order-index.sql"
            relativeToChangelogFile="true"
            encoding="UTF-8"
            splitStatements="true"
            endDelimiter=";"
            stripComments="false"/>

        <rollback>
            <sqlFile
                path="../sql/20261119-drop-order-index.sql"
                relativeToChangelogFile="true"
                encoding="UTF-8"
                splitStatements="true"
                endDelimiter=";"
                stripComments="false"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

In XML, `<rollback>` wraps the reverse change; `<sqlFile>` inside it reads the corresponding SQL file during rollback. Reverse SQL is selected by changeset, **not** because a filename contains "drop" or "rollback."

Comparing the two formats:

| Item | Formatted SQL | sqlFile in XML/YAML |
|---|---|---|
| Where rollback is placed | `--rollback` lines | `rollback:` or `<rollback>` |
| Forward SQL | Inside the formatted changelog itself | In the file referenced by `sqlFile.path` |
| Reverse SQL | Inside the formatted changelog itself | Can be a separate sqlFile |
| Review | One file for forward and reverse | Must review changelog, forward file, and rollback file |
| Common pitfalls | Missing directive / placed in wrong changeset | Wrong path or failing to package the rollback SQL |

For very long SQL, splitting into two files makes diffs easier to inspect and works well with dedicated SQL tools. However, more files mean extra care verifying packaging and immutability of every resource.

## 9. Do Not Arbitrarily Mix Formatted SQL and sqlFile Mechanisms

A common mistake is creating a `create.sql` file like this:

~~~sql
--liquibase formatted sql

--changeset team:001
CREATE TABLE example_table (id BIGINT PRIMARY KEY);

--rollback DROP TABLE example_table;
~~~

and then loading that file via `sqlFile` in another YAML changeset while assuming the `--rollback` directive inside will be interpreted as metadata of the parent changeset.

This is a design **to avoid**. Formatted SQL directives apply when a file is processed as a **formatted SQL changelog**. When a file is loaded as raw SQL via `sqlFile`, you must declare rollback in the parent changeset; comments inside the SQL file do not replace the formal rollback section.

Pick **one of the two approaches**:

1. Use `--liquibase formatted sql` and `--changeset` directly inside a SQL changelog, accompanied by `--rollback` directives.
2. Use an XML/YAML changelog containing `sqlFile` for forward SQL and a `rollback` block pointing to reverse SQL.

Even if a project uses both styles, enforce consistent conventions and test the parser on your exact Liquibase version; never switch mechanisms for an already deployed changeset.

## 10. endDelimiter, splitStatements, and Complex Procedural SQL

A multi-statement SQL file is usually split on `;`. However, SQL containing procedures, triggers, DO blocks, or PL/SQL can **contain semicolons inside the statement body**. Splitting on every semicolon breaks the SQL.

PostgreSQL example:

~~~sql
DO $$
BEGIN
    RAISE NOTICE 'Start';
    RAISE NOTICE 'Done';
END
$$;
~~~

When using a `sqlFile` containing such a block, configure statement splitting to match the SQL/DBMS and Liquibase version. For a file containing a single complex SQL unit, `splitStatements: false` may fit better than splitting on semicolons. When multiple blocks exist, define a custom delimiter rule and test it.

DBMSs also have differing mechanics:

- PostgreSQL has dollar-quoted bodies and statements like `CREATE INDEX CONCURRENTLY` with transaction restrictions.
- Oracle has PL/SQL blocks and termination conventions in dedicated SQL tooling.
- SQL Server scripts often use `GO`, which is a client-tool batch separator rather than standard T-SQL.

Never assume the same `endDelimiter` and `splitStatements` work identically across every DBMS. Rollback files must also be tested with **their own** parser configuration.

### 10.1. Comments and Encoding

If keeping comments in SQL, check whether they affect the parser/delimiter or native SQL execution. SQL files containing non-ASCII characters (such as Vietnamese text) should consistently use UTF-8; never change encoding without verification.

Never put passwords, tokens, real customer data, or JDBC URLs with credentials into SQL scripts or rollback files. Changelogs and artifacts are typically distributed across multiple environments and appear in build/deployment logs.

## 11. runInTransaction and Rollback When the DBMS Disallows Transactions

By default, Liquibase tries to run a changeset inside a transaction when supported by the DBMS. Yet not all DDL is rollbackable, and some operations are **prohibited inside a transaction block**.

PostgreSQL example: `CREATE INDEX CONCURRENTLY` cannot execute inside a transaction block. A DBMS-specific SQL changeset can set `runInTransaction: false`.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-005-create-index-concurrently
      author: database-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sqlFile:
            path: ../sql/create-index-concurrently.sql
            relativeToChangelogFile: true
            splitStatements: false
      rollback:
        - sqlFile:
            path: ../sql/drop-index-concurrently.sql
            relativeToChangelogFile: true
            splitStatements: false
~~~

Forward SQL example:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
~~~

Rollback example:

~~~sql
DROP INDEX CONCURRENTLY idx_orders_created_at;
~~~

**Mandatory conditions to evaluate:**

- In PostgreSQL, `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY` have transaction, dependency, and index-type constraints; do not assume this example fits every index.
- If a concurrent index build fails, PostgreSQL may leave an **INVALID** index behind. An index having the expected name does not prove it built successfully.
- `runInTransaction: false` reduces Liquibase's ability to commit the change and its history entry atomically. If the process dies after DDL finishes but before recording the changeset, a retry may hit an already-existing index.
- Rollback should be monitorable and tested on a database resembling production in data and load, not trusted solely on symmetrical DROP syntax.

Do not bundle dozens of unrelated SQL statements into a `runInTransaction: false` changeset, especially when mid-execution failures could leave half-finished state.

## 12. Data Rollback: Distinguishing Migration-Created Data Deletion from Restoring Prior State

Rolling back data is usually harder than rolling back schema. Suppose a migration inserts reference status codes:

~~~sql
INSERT INTO status_code (code, description)
VALUES ('APPROVED', 'Approved'), ('REJECTED', 'Rejected');
~~~

A rollback might be written as:

~~~sql
DELETE FROM status_code
WHERE code IN ('APPROVED', 'REJECTED');
~~~

However, this is safe only when both codes **were truly created by the migration**, with no business references or newly generated data that must be retained. If an order_state table already references those codes, DELETE may be rejected by a foreign key or cause cascading data loss.

For UPDATE migrations, accurate recovery requires knowing **each row's pre-migration value**. Options include:

- Saving pre-change data into a dedicated backup/staging table under an approved process.
- Using a data migration with a forward-fix step instead of direct rollback.
- Restoring from a backup/snapshot when business requirements and recovery time permit.
- Applying expand–migrate–contract to avoid irreversible transformations in a single deploy.

### 12.1. Mathematical Inverses Are Not Enough

Forward SQL example:

~~~sql
UPDATE product
SET price = ROUND(price * 1.1, 2)
WHERE category = 'A';
~~~

You cannot guarantee rollback with `price / 1.1` because rounding lost precision, and prices may have been updated by the application post-deploy. For data DELETEs, without a saved copy of the deleted rows, an INSERT with guessed values will not restore the real records.

**A rollback can legitimately be "cannot be safely undone."** That is critical information to document in the release plan; never invent a fake rollback statement just to check a box.

## 13. What Role Do Preconditions Play During Rollback?

Preconditions typically guard the **update direction** of a changeset—for example, requiring an index not to exist before CREATE INDEX. Yet in the rollback direction, the desired condition may be the opposite: the index **must exist** before DROP INDEX.

Never assume update-direction preconditions sufficiently protect the reverse direction. When a rollback carries risk, verify database state separately in a preflight check outside the changeset (read-only SQL or a controlled CI step), checking dependencies and history rows.

For example, before rolling back an index changeset, inspect the PostgreSQL catalog:

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND indexname = 'idx_orders_customer_created';
~~~

The result confirms whether the index exists, though you still need to check whether it backs a constraint or is relied upon by critical queries. Never release the Liquibase lock or delete DATABASECHANGELOG rows to force a rollback.

**Rollback is a history-scoped changeset operation**, not an arbitrary command to "revert to prior version" based on a single metadata check.

## 14. Selecting Rollback Scope and Previewing SQL

Liquibase provides rollback commands by **changeset count**, **tag**, or **date**, with CLI syntax varying by version. To practice safely, use a changeset count scope on a lab database.

Example once changelog, JDBC driver, URL, and user are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update
liquibase rollback-count-sql --count=1
~~~

After carefully reviewing the reverse SQL, and only on a **confirmed lab database**, run:

~~~bash
liquibase rollback-count --count=1
~~~

Meaning:

1. `validate` catches certain changelog and configuration errors; it does not prove reverse SQL works against real data.
2. `status --verbose` shows pending changesets, not a substitute for rollback history inspection.
3. `update` applies the migration.
4. `rollback-count-sql` prints the planned SQL to roll back the most recent changeset within scope.
5. `rollback-count` executes the rollback against the configured database.

Flag syntax can vary across Liquibase CLI versions; check `help` for your runtime. In production, it is generally better to set an **intentional release tag** and select rollback scope from actual history rather than assuming `count=1` is always the right changeset to cancel.

### 14.1. Warning: Rollback Execution Order

Liquibase rolls back selected changesets in **reverse apply order**. If the sequence:

~~~text
001: CREATE TABLE customer
002: CREATE INDEX idx_customer_email
003: CREATE VIEW active_customers
~~~

ran completely, rolling back all three logically orders as:

~~~text
003: DROP VIEW active_customers
002: DROP INDEX idx_customer_email
001: DROP TABLE customer
~~~

Still, inside **a single changeset** containing multiple SQL statements, you must write the rollback statements in the right order yourself; never assume Liquibase infers dependencies among individual hand-written SQL lines.

## 15. What Must Be Checked Before Running a Real Rollback?

| Question | Why it matters |
|---|---|
| Are target database, schema, and account exact? | Avoid rolling back staging/production by mistake |
| Are changelog artifact and path the right version? | Avoid selecting wrong changesets or logic differing from history |
| Has the tag/count/date scope been verified? | Avoid reverting more changes than intended |
| Can the rollback SQL be parsed by the real runtime? | Delimiters, PL/SQL/DO blocks, or encoding may differ |
| Is there new post-migration data? | DROP/DELETE may destroy data |
| Are there dependent tables/constraints/indexes/views? | DROP may fail or break the application |
| Which old and new application versions are running? | Pre-rollback schema may not support the newer version |
| Does the DBMS have suitable transactional DDL? | Failures may leave half-finished state |
| Is there a viable backup/restore or forward-fix plan? | In case rollback cannot restore properly |
| Is the Liquibase lock held by another job? | Avoid two migration processes colliding |
| Has rollback SQL been reviewed on a representative copy? | Valid syntax alone does not prove safety |

In particular, **rollback does not replace backups**. A rollback that drops a column cannot recover data written to that column since deployment, even when the database executes the rollback cleanly from a technical standpoint.

## 16. Deployed Changelogs and Checksums: Keep Them Immutable

Liquibase records changeset history in **DATABASECHANGELOG**, typically identifying each changeset by ID, author, and changelog path (or logicalFilePath if configured). Once a changeset has been deployed to shared environments, do not edit forward SQL or rollback as an unmonitored "hotfix."

Risks include:

- Changing `id` or `author` can make Liquibase treat it as a different changeset.
- Changing the changelog path can affect changeset identity.
- Modifying forward SQL content can trigger checksum mismatches depending on what the Liquibase version hashes.
- Editing a SQL file referenced by `sqlFile` post-deploy can cause divergence between artifacts and actual database state; exact checksum/behavior impact must be verified per change type and runtime rather than guessed.
- Certain rollback declarations have distinct checksum rules; even if a change passes checksum checks, that does not justify editing deployed files without review.

The safe approach is to ship **additive changesets** for schema/data fixes, keep accompanying SQL files in source control, and preserve traceability to deployed artifacts. If a rollback is found defective after a changeset already ran, handle the fix through a version-controlled release process and test it on a database copy with matching history.

Never delete DATABASECHANGELOG rows or run `clear-checksums` simply to silence warnings after editing files.

## 17. Integrating with Spring Boot and CI/CD

With Spring Boot, an example changelog configuration is:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/master.yaml
~~~

The application needs the Liquibase dependency, JDBC driver, and datasource or dedicated Liquibase config. When changelogs use `sqlFile`, **both forward SQL and rollback SQL must be packaged inside the JAR/image**. A change that runs from an IDE yet omits the rollback file in the built artifact is a serious hazard: during `update` the missing rollback path might go unnoticed, only to fail during an incident.

### 17.1. Recommended CI/CD Workflow

1. **Static review:** verify changeset ID/author, `sqlFile` paths, presence of rollback, and absence of sensitive SQL.
2. **Parser check:** validate the changelog, ensuring formatted SQL is parsed properly or XML/YAML matches the runtime version.
3. **Packaging:** confirm both forward and rollback files are included in the release artifact.
4. **Fresh install:** spin up a blank database to verify changesets execute cleanly.
5. **Upgrade:** run against a database containing previous-release history and representative data.
6. **Rollback preview:** inspect planned reverse SQL for the real changeset scope.
7. **Actual lab rollback:** execute rollback and verify schema, data, and history.
8. **Reapply:** where meaningful, test reapplying migrations after rollback and check consistency.
9. **Application compatibility:** ensure running versions work with pre- and post-migration schemas per the release plan.
10. **Production gate:** allow rollbacks only under designated authority, with backups, logs, an owner, and a forward-fix option.

Some operations cannot be rolled back and reapplied repeatedly against real data. In those cases, the pipeline needs a **risk assessment and alternative recovery path**, rather than equating "skip test" with "rollback supported."

### 17.2. Multiple Replicas and Rollback

DATABASECHANGELOGLOCK coordinates Liquibase processes sharing the lock table, yet it does not protect users from a schema being rolled back while a new application version still serves traffic. In multi-replica deployments, coordinate **application and migration**: manage readiness, pause rollouts, confirm compatible application versions, and run rollback via a single managed job.

Never forcibly release a Liquibase lock out of urgency before checking whether the lock holder is still active.

## 18. Common Mistakes and How to Fix Them

| Symptom | Common cause | Resolution |
|---|---|---|
| Formatted SQL has no rollback | Missing `--rollback` or only forward SQL written | Declare rollback inside the right changeset and test in lab |
| Rollback SQL runs during update | DROP/UPDATE written as forward SQL without directive | Use proper `--rollback` in formatted SQL |
| sqlFile rollback is ignored | Wrote `--rollback` in raw SQL file without declaring rollback in parent changelog | Add `rollback` containing `sqlFile` in the changeSet |
| Works in IDE but file missing during rollback | Wrong `relativeToChangelogFile` or file omitted from JAR | Verify path relative to child changelog and inspect artifact contents |
| Procedural SQL split incorrectly | Incorrect `splitStatements` and `endDelimiter` | Adjust for SQL/DBMS; test parser and rollback separately |
| Rollback loses data after DROP COLUMN | No saved copy of dropped data | Use backup/forward-fix; never treat re-CREATE as full recovery |
| DDL rollback fails due to dependencies | Views, FKs, indexes, or apps still depend on object | Reverse dependency order and assess compatibility |
| CREATE INDEX CONCURRENTLY fails in transaction | Missing `runInTransaction: false` | Verify on PostgreSQL and isolate changeset |
| Retry hits object already exists | DDL partially committed before history recorded | Reconcile schema and DATABASECHANGELOG before retrying |
| Checksum mismatch | Deployed changeset or SQL file was edited | Investigate history and create a corrective changeset |
| Rollback count reverted too much | Wrong scope chosen | Preview SQL, verify tag/history, obtain approval |
| Rollback succeeded but app errors | Pre-rollback schema incompatible with new app | Coordinate application versions and migrations |

When investigating, proceed in order: **right database and changelog → changeset history → rollback declaration → planned SQL → schema/data state → application compatibility**. Never patch around errors by editing the history table directly.

## 19. Hands-On Lab: Formatted SQL and sqlFile Rollbacks

Prepare a separate PostgreSQL lab and store changelog sources in version control. The examples below are for learners to build in a lab environment only; never use production data.

**Exercise A — Basic Formatted SQL**

1. Write formatted SQL creating table `status_code`, with `--rollback DROP TABLE status_code;`.
2. Run validate, update, and verify the table appears.
3. Run rollback preview with count=1 and verify only the expected DROP appears.
4. On a lab database without important data, run rollback count=1 and confirm the table is removed.
5. Run update again to verify the changeset can be reapplied under lab conditions.

**Exercise B — Multiple Rollback Statements and Ordering**

1. Write a changeset creating a table and an index.
2. Add two `--rollback` directives ordered to drop the index first, then the table.
3. Inspect the preview and explain what happens if the table has data or incoming references.
4. Split into two separate changesets and compare selective rollback capability.

**Exercise C — sqlFile with XML/YAML**

1. Create a YAML or XML changelog declaring `sqlFile` to run a CREATE INDEX statement.
2. Declare `rollback` referencing a `sqlFile` containing DROP INDEX.
3. Verify `relativeToChangelogFile` works when invoked from a different working directory.
4. Package a test artifact and confirm the rollback file is included in resources.
5. Run update/rollback in the lab and compare catalog indexes before and after.

**Exercise D — Data That Cannot Be Simply Reversed**

1. Create test rows with some status=PENDING and some status=CANCELLED.
2. Simulate a migration updating PENDING to CANCELLED.
3. Explain why a rollback flipping all CANCELLED back to PENDING is wrong.
4. Propose a backup/staging or forward-fix design and how to verify which rows truly need recovery.

**Exercise E — Transaction-Constrained SQL**

1. On the PostgreSQL lab, test a `CREATE INDEX CONCURRENTLY` changeset with `runInTransaction: false`.
2. Write the `DROP INDEX CONCURRENTLY` rollback in a separate file.
3. Observe catalog state, transaction constraints, failure modes, and INVALID index cases.
4. Never experiment on production.

## 20. Checklist Before Merging Migrations with SQL Rollbacks

| Question | Required evidence |
|---|---|
| Is the SQL file a formatted changelog or a sqlFile? | Chosen the matching rollback declaration method |
| Does formatted SQL have valid header, changeset, and `--rollback`? | Parser/preview detects changes accurately |
| Does the changelog clearly declare rollback for sqlFile? | `rollback` contains `sqlFile` with accurate path |
| Are both forward and reverse files fully packaged? | Inspected JAR/image or deployment bundle |
| Does rollback order properly reverse dependencies? | SQL preview and lab database test |
| Checked NULLs, FKs, indexes, views, and data constraints? | Pre- and post-test schema/data state |
| Does the SQL parser use proper delimiter/encoding? | Tested actual scripts on target DBMS |
| Are atomicity/transaction settings appropriate? | Tested failure and rollback states |
| Could rollback lose newly created data? | Evaluated live data, backups, or forward-fix |
| Are deployed changeset ID/author/path and SQL immutable? | Reviewed history and checksums |
| Was count/tag/date scope approved? | Previewed rollback SQL and verified target DB |
| Are old/new apps compatible with post-rollback schema? | Multi-version release plan |
| Tested rollback and reapply where applicable? | CI/CD evidence on fresh and history-bearing databases |

**Final principle:** with formatted SQL, write rollbacks using `--rollback` directives inside the exact changeset; with SQL loaded via `sqlFile`, declare an explicit rollback in the parent changelog pointing to the reverse SQL. Even with valid syntax, a rollback is safe only after verifying **changeset scope, data state, dependencies, transactions, and application versions**. Always preview SQL, test on a database with representative data, and prepare backups or a forward-fix for changes that cannot be accurately reversed.
