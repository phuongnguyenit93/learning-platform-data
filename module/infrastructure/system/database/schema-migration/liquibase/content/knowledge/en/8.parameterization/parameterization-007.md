# Using modifySql for Controlled SQL Differences

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, you learn how to manage schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Parameterization** chapter focuses on **modifySql**: a mechanism for modifying the SQL text prepared by Liquibase for execution to address intentional differences across database management systems (DBMSs) or environments.

For example, a changeset declaring a shared **createTable** can create a table on both PostgreSQL and MySQL. If MySQL needs an explicit **ENGINE=InnoDB**, you can append that clause to the generated SQL rather than duplicating the entire changeset. However, modifySql operates on the **output SQL statement**, so you must strictly bound its scope and inspect the expected SQL. It does not replace choosing the right change type, preconditions, data migrations, or review processes.

## 1. Distinguishing parameterization from output SQL modification

Liquibase lets you express changes across two layers:

- **Migration definition layer:** changelogs, changesets, change types such as **createTable**, **addColumn**, **createIndex**, and their parameters. Liquibase uses a dialect and SQL generator to produce statements suited to the target database.
- **Generated SQL layer:** before execution, Liquibase can apply **modifySql** operations to add, remove, or replace a segment in the SQL statement matching the modifier's conditions.

For example, the same change type can produce equivalent but differing syntax between MySQL and PostgreSQL. For differences supported directly by Liquibase—such as generic data types, auto-increment, or object names—prefer built-in change types and attributes. **modifySql** fits when the output SQL needs a small, clear, and verifiable adjustment with no suitable direct declarative attribute.

Another easily confused concept is **changelog properties**. A property like `${schemaName}` is substituted in configuration/changelogs to select a schema name, tablespace name, or other value; it is not a find-and-replace over generated SQL. To change **parameter values**, consider properties. Only when changing **output SQL syntax** should you consider modifySql.

### When should you choose modifySql?

| Need | Mechanism to consider | Reason |
|---|---|---|
| Select schema or tablespace name per environment | Changelog properties, CLI/Spring Boot configuration | Clear inputs and avoids editing SQL strings |
| Append a vendor-specific suffix to MySQL CREATE TABLE | **modifySql** with **dbms** and **append** | Small SQL difference, directly inspectable via update-sql |
| Create tables/columns/indexes using standard Liquibase-supported syntax | Declarative change types | Portable, readable, and less coupled to output SQL formatting |
| Run changes specific to Oracle or PostgreSQL | Changeset **dbms**, DBMS-organized changelogs, or preconditions | Execution scope must be bounded explicitly; modifiers only alter SQL text |
| Perform complex DBMS-dependent backfills or DDL | New changeset or separately reviewed **sqlFile** | Requires control over transactions, data, idempotence, and rollback |
| Ensure SQL runs only on staging | Changeset context/label and deployment configuration | That is an execution condition, not merely a SQL syntax adjustment |

When the same business behavior is needed, try to express that behavior at the change layer. When only a DBMS-required SQL token differs, a modifier can be the right choice.

## 2. Where does modifySql live in a changelog?

In an XML changelog, **modifySql** is placed inside a **changeset**, alongside the change types producing the SQL to modify. Example changeset with a single table-creation operation:

~~~xml
<changeSet id="001-create-audit-event" author="db-team">
    <createTable tableName="audit_event">
        <column name="id" type="bigint" autoIncrement="true">
            <constraints primaryKey="true" nullable="false"/>
        </column>
        <column name="event_type" type="varchar(80)">
            <constraints nullable="false"/>
        </column>
        <column name="created_at" type="timestamp"/>
    </createTable>

    <modifySql dbms="mysql" applyToRollback="false">
        <append value=" ENGINE=InnoDB"/>
    </modifySql>

    <rollback>
        <dropTable tableName="audit_event"/>
    </rollback>
</changeSet>
~~~

This is **content inside a valid XML changelog**; a complete file still requires the root **databaseChangeLog** element with namespace/schema declarations matching your project's Liquibase version.

Meaning of the example:

1. Liquibase reads **createTable** and generates table-creation SQL for the target DBMS.
2. When the DBMS is **MySQL**, the modifier appends the string **ENGINE=InnoDB** to the table-creation SQL.
3. When the DBMS is **PostgreSQL**, the **dbms="mysql"** condition does not match, so the append does not apply.
4. **applyToRollback="false"** explicitly states not to apply this SQL modification to rollback statements; **DROP TABLE** does not receive an invalid ENGINE suffix.
5. Table creation or rollback is recorded in standard changeset history inside **DATABASECHANGELOG**.

The example only illustrates how SQL is adjusted. Actual SQL syntax generated by Liquibase may vary in data types, quotes, schema names, and auxiliary statements depending on Liquibase version, JDBC driver, and DBMS. Observe actual SQL with **update-sql** before using it in a real system.

### SQL before and after modification

You can visualize the simplified output as:

~~~sql
-- Generated SQL before applying modifier (illustrative)
CREATE TABLE audit_event (
    id BIGINT NOT NULL AUTO_INCREMENT,
    event_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMP,
    PRIMARY KEY (id)
);

-- SQL for MySQL after modifier (illustrative)
CREATE TABLE audit_event (
    id BIGINT NOT NULL AUTO_INCREMENT,
    event_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB;
~~~

The difference lies in the trailing suffix. This is an example of a **bounded syntax adjustment**, not a business data-model change. Actual formatting and statement-terminator placement must be verified in Liquibase's output.

## 3. Operations in modifySql

Liquibase provides common SQL modification operations: **append**, **prepend**, **replace**, and **regExpReplace**. They serve different purposes and carry different risk levels.

| Operation | Meaning | Best suited for | Risks to check |
|---|---|---|---|
| **append** | Appends text to the end of target SQL statements | DBMS-specific suffixes such as CREATE TABLE options | May append to multiple statements in the changeset |
| **prepend** | Prepends text to the start of target SQL statements | Intentional comments/hints or syntax prefixes | Prefix may be invalid for certain SQL statement types |
| **replace** | Replaces exact matching text strings | Specific token differences verified after viewing SQL | May match multiple places or fail to match due to casing/formatting |
| **regExpReplace** | Replaces using regular expressions | Controlled patterns with known variations | Overly broad regex may corrupt unintended segments |

Example XML structure for each operation, presented as **independent** modifiers to illustrate syntax:

~~~xml
<!-- Choose an appropriate operation for each verified scenario -->
<modifySql dbms="mysql">
    <append value=" ENGINE=InnoDB"/>
</modifySql>

<modifySql dbms="postgresql">
    <prepend value="/* generated by Liquibase */ "/>
</modifySql>

<modifySql dbms="mysql">
    <replace replace="SOME_EXACT_TOKEN" with="SOME_VENDOR_TOKEN"/>
</modifySql>

<modifySql dbms="mysql">
    <regExpReplace replace="SOME_PATTERN" with="REPLACEMENT"/>
</modifySql>
~~~

The strings **SOME_EXACT_TOKEN**, **SOME_VENDOR_TOKEN**, **SOME_PATTERN**, and **REPLACEMENT** are illustrative placeholders, not ready-to-apply SQL. **replace** and **regExpReplace** are only meaningful once you know the exact generated SQL and have scoped the replacement. In particular, test regexes against real SQL output, including escaping when written inside XML/YAML.

A common mistake is trying to replace **VARCHAR** with another type using an overly broad expression. If a changeset has multiple columns, the replacement can affect unintended columns. To change a column's data type, directly edit the **type** attribute on an undeployed migration, or create a new **modifyDataType** migration if the old changeset has already been deployed—that is far easier to control.

## 4. Limiting scope by DBMS and environment

The **dbms** attribute on **modifySql** controls **when the modifier is applied**. For example:

~~~xml
<modifySql dbms="mysql" applyToRollback="false">
    <append value=" ENGINE=InnoDB"/>
</modifySql>
~~~

On a MySQL database, Liquibase generates SQL with the appended suffix. On other databases, **the changeset can still run**; only the MySQL modifier does not apply. This is a critical difference compared to setting **dbms** at the changeset level or using a precondition to restrict the entire changeset.

If a changeset contains a statement supported only on PostgreSQL, setting **dbms="postgresql"** on modifySql **does not stop** Liquibase from running the original content on MySQL. To restrict the entire changeset, place execution constraints at the changeset level or organize changelogs accordingly.

**Contexts** and **labels** can control modifier application according to configuration supported in your project's Liquibase version. Distinguish modifier conditions from changeset contexts/labels:

- **Changeset conditions** decide whether the changeset is in scope to execute.
- **Modifier conditions** decide whether to alter the SQL of an already-selected changeset.
- **Deployment command parameters** decide which context/label expressions are active during an update run.

For example, you might want an optional suffix only on MySQL in a test environment. In that case, verify both DBMS and environment conditions, and avoid relying on a modifier as the sole safeguard preventing business operations from running in the wrong environment.

Exact condition attributes and context/label syntax must be checked against the documentation of **your running Liquibase version**. Never guess unfamiliar attributes while skipping **validate** and pre-deployment SQL inspection.

## 5. Why keep changesets small when using modifySql?

**modifySql** acts on the SQL text generated by changes in the changeset within the modifier's scope. If one changeset creates a table, adds an index, and updates data, a blanket append operation can break the other SQL statements.

Example to avoid:

~~~xml
<changeSet id="bad-mixed-changes" author="db-team">
    <createTable tableName="audit_event">
        <column name="id" type="bigint"/>
    </createTable>
    <createIndex tableName="audit_event" indexName="idx_audit_id">
        <column name="id"/>
    </createIndex>
    <modifySql dbms="mysql">
        <append value=" ENGINE=InnoDB"/>
    </modifySql>
</changeSet>
~~~

The original goal was only to add **ENGINE=InnoDB** to **CREATE TABLE**. However, the changeset also generates **CREATE INDEX**, which does not accept an ENGINE suffix in this way. The resulting SQL may be invalid.

The safer approach is to **split into two changesets with clear responsibilities**:

~~~xml
<changeSet id="010-create-audit-event" author="db-team">
    <createTable tableName="audit_event">
        <column name="id" type="bigint">
            <constraints primaryKey="true" nullable="false"/>
        </column>
    </createTable>
    <modifySql dbms="mysql" applyToRollback="false">
        <append value=" ENGINE=InnoDB"/>
    </modifySql>
</changeSet>

<changeSet id="011-index-audit-event" author="db-team">
    <createIndex tableName="audit_event" indexName="idx_audit_id">
        <column name="id"/>
    </createIndex>
</changeSet>
~~~

These are illustrative examples, not a recommendation to run two conflicting examples against the same database. In real projects, include only one reviewed version in the changelog, along with rollbacks suited to requirements and target DBMS.

Splitting into small changesets bounds which SQL statements are affected, simplifies review, makes logs easier to read, and reduces the risk of **replace** or **regExpReplace**. It also allows rollbacks to be tailored to each individual change.

## 6. modifySql and rollback: forward validity does not imply reverse validity

Rollback is a separate operation generated by Liquibase or declared in the changeset. Rollback SQL can look completely different from update SQL. A suffix valid on **CREATE TABLE** may be invalid on **DROP TABLE**; a prefix/hint meant for **UPDATE** may not apply to a rollback SQL statement.

Example:

~~~xml
<modifySql dbms="mysql" applyToRollback="false">
    <append value=" ENGINE=InnoDB"/>
</modifySql>
~~~

Here **applyToRollback="false"** explicitly prevents modifying rollback SQL under the same rule. When rollback modification is needed, enable it only after inspecting the actual **rollback SQL** and verifying the modification is valid for each statement type.

A proper review workflow includes: checking that update SQL has the right suffix, checking that rollback remains valid SQL, confirming rollback data impact, and testing on a disposable database or suitable replica. Do not treat a successful rollback execution as proof that data completely returned to its prior state: dropping columns or tables can still erase data written after the migration.

If the DBMS does not support transactional DDL for certain statements or SQL has side effects outside transactions, rollback may not automatically undo every effect of a failed deployment. In such cases, a recovery plan or forward-fix changeset is required.

## 7. modifySql, checksums, and deployment history

**DATABASECHANGELOG** is where Liquibase records processed changesets, along with fields such as **ID**, **AUTHOR**, **FILENAME**, **MD5SUM**, **DATEEXECUTED**, and **EXECTYPE**. Checksums are used by Liquibase to detect whether a recorded changeset's content differs from its current definition.

Importantly, **modifySql is part of the migration definition**. If you change an **append**, **replace**, or applicability condition after a changeset has already run, you are altering how a historical step generates SQL. Never assume the next update will automatically re-run the new SQL or that every environment will update identically.

Depending on how Liquibase computes checksums and the change types involved, the impact of editing a modifier on checksums must be **verified with your exact Liquibase version**. Regardless of whether a checksum mismatch triggers, an already-recorded changeset generally will not re-run just because you changed its SQL content. Follow these rules:

1. **Not yet deployed to a shared environment:** you may revise the modifier under review, then re-verify SQL for each target DBMS.
2. **Already deployed to a shared environment:** prefer creating a new changeset expressing the required adjustment; leave applied history intact.
3. **Need to adjust a special re-runnable changeset:** separately evaluate idempotency, runOnChange/runAlways, Liquibase version, and deployment workflow. Do not use those two flags to legitimize arbitrary edits.
4. **Encountering a checksum error:** verify the changelog file, id/author, path, and deployment history before acting. Never use **clear-checksums** as a default step to force a pipeline forward.

Checksums do not confirm that post-modifySql statements achieved the desired schema state. That is the job of migration testing, schema comparison, and post-deployment data checks.

## 8. Real-world scenario: one changelog for PostgreSQL and MySQL

Suppose an application stores audit records across two database engines:

- **PostgreSQL:** creates the audit_event table with default Liquibase-generated syntax.
- **MySQL:** also creates the audit_event table, but the operations team wants to explicitly specify InnoDB for the new table.

Instead of writing two table-creation changeset versions (prone to column or constraint drift), use one shared change type and add a small modifier with **dbms="mysql"**.

<text>Execution flow:</text>

~~~text
              Shared changelog
                    |
                    v
            createTable audit_event
                    |
                    v
           Liquibase generates SQL per DBMS
                    |
               +----+----+
               |         |
         PostgreSQL     MySQL
               |         |
         Keep SQL     append
         as-is        ENGINE=InnoDB
               |         |
               +----+----+
                    |
                    v
         Preview SQL / verify
                    |
                    v
           Run on target environment
                    |
                    v
          Reconcile history and schema
~~~

Before putting it into a pipeline, test the **same changelog** against test PostgreSQL and test MySQL connections. The expected outcome is PostgreSQL SQL without the ENGINE suffix, MySQL SQL with that suffix, and both creating tables matching the desired schema. Check rollback statements as well if defined.

Even though both databases record a changeset with the same **id/author/path**, the actual executed SQL can still differ. Therefore, sharing a changelog does not eliminate the responsibility to test on every supported DBMS.

### When this solution is no longer suitable

If MySQL requires an entirely different data structure—such as different table types, partitioning, or a sequence of operations not expressible as one small shared change—do not build long **replace** chains to "transform" one SQL dialect into another. Use clearly managed DBMS-specific changesets or verified dedicated SQL instead. The goal is readable, reviewable differences, not maximizing replace directives.

## 9. Verifying SQL before updating the database

**validate** catches structural changelog errors that Liquibase can detect; it does not prove post-modifier SQL is valid on the DBMS. **update-sql** previews the generated SQL, while **update** actually executes the migration. With the CLI already configured with connection and driver settings, the basic workflow is:

~~~shell
liquibase validate
liquibase update-sql
liquibase update
liquibase status --verbose
~~~

The commands above assume **changeLogFile**, URL, credentials, JDBC driver, and environment options are already supplied via the corresponding configuration. Never run update commands on production just to "see what happens." Use an appropriate test database and approval workflow before touching real environments.

Before running **update**, carefully inspect **update-sql** output with these questions:

- Was the modifier applied to the intended DBMS only?
- Was the suffix appended at the exact right position in the table-creation SQL? Was it duplicated?
- Were any unintended **CREATE INDEX**, **ALTER TABLE**, **UPDATE**, or metadata SQL statements modified?
- Did replacements affect table/column names or string literals?
- Is the DBMS-specific clause valid for the running database version?
- If using contexts/labels, does output change properly when filters are toggled on/off?
- Is rollback SQL, if present, valid and acceptable in data impact?

After running on a test database, inspect the actual schema rather than relying solely on an **update successful** message. On MySQL, inspect table metadata to confirm the actual storage engine; on PostgreSQL, inspect columns, constraints, and indexes. Record results alongside Liquibase version, DBMS, driver, and changelog so reviewers can reproduce them.

## 10. Common mistakes and fixes

### Mistake 1: specifying dbms on the modifier and thinking the changeset is blocked

For example, a changeset contains MySQL-only SQL, while the modifier has **dbms="mysql"**. On PostgreSQL, the modifier is skipped, yet the original changeset can still be evaluated for execution. The fix is placing the DBMS condition at the **changeset** level, using preconditions, or splitting changesets per DBMS. A modifier only decides whether to alter SQL, not whether to restrict the whole migration.

### Mistake 2: appending in a changeset with multiple SQL statement types

A changeset creating a table and adding an index receives the same **ENGINE=InnoDB** suffix, risking syntax errors on the index statement. The fix is splitting the changeset so only **CREATE TABLE** receives the append, then verifying update-sql on MySQL.

### Mistake 3: overly broad string replacement

A replace targeting **VARCHAR(255)** can alter every column of that type when only one column should differ. Express each column's type at the change-type layer or use separate changes. If replace is unavoidable, verify match counts and all output SQL.

### Mistake 4: failing to watch for changes after upgrading Liquibase

A newer Liquibase version may change SQL formatting or representation, causing a **replace** pattern to stop matching. The fact that the new SQL still runs without error does not prove the modifier took effect. The fix is pinning the Liquibase version in CI and always comparing expected SQL on upgrades.

### Mistake 5: modifier keeps update SQL valid but breaks rollback

Adding append without scoping rollback can attach an invalid suffix to **DROP TABLE**. Set **applyToRollback** explicitly, inspect rollback SQL, and test in an appropriate environment.

### Mistake 6: editing an old changeset to "fix" production

If a changeset is already deployed, editing a modifier in the old file can give new and old environments divergent histories. Create a new changeset to transition from the deployed state to the desired state, or execute a reconciliation plan with verification evidence.

### Mistake 7: using modifySql to hide migration design issues

Large table alterations requiring lock minimization, batched backfills, or expand–contract deployments cannot be solved merely by SQL string replacement. Design the deployment strategy, transaction boundaries, execution timing, data checks, and rollback/forward-fix plan.

## 11. Verified hands-on exercise

You can build a test XML changelog following the **audit_event** table scenario across MySQL and PostgreSQL. Never share a production database as a testbed.

**Step 1 — Create the shared changeset.** Declare createTable with id, event_type, and created_at. Add **modifySql dbms="mysql"** with **append ENGINE=InnoDB**. Separate any index change into another changeset if needed.

**Step 2 — Verify PostgreSQL.** Configure Liquibase to connect to test PostgreSQL. Run **validate**, then **update-sql**. Verify SQL contains no ENGINE suffix. Run **update**, then inspect the table and **DATABASECHANGELOG**.

**Step 3 — Verify MySQL.** Switch URL/driver/credentials to test MySQL without editing the changelog. Re-run **validate** and **update-sql**, confirming the InnoDB suffix appears only on the target CREATE TABLE. Run **update**, then confirm the table's storage engine and changeset history.

**Step 4 — Verify re-running.** Run **update** a second time on each database. For standard already-executed changesets, Liquibase normally does not re-apply the change type or modifySql. Subsequent structural changes must be expressed as new changesets.

**Step 5 — Verify rollback.** On a disposable database, inspect rollback SQL (via the rollback-sql command matching your CLI version). Ensure SQL does not receive the suffix meant for createTable. If executing a test rollback, verify the table is dropped properly and evaluate data-loss impact.

**Step 6 — Test modifier edits.** On a test copy, adjust the modifier syntax and re-observe **update-sql** and checksum behavior. Never bring an experiment that edits already-executed changesets into staging/production. The outcome helps you understand how SQL text changes behave in your actual Liquibase version.

**Step 7 — Record results.** Save evidence in your review/CI system: Liquibase version, DBMS, pre-execution SQL, database inspection results, and rollback approach. That forms the basis for approving a controlled SQL difference.

## 12. Acceptance criteria for modifySql in a project

A modifier should be reviewed against these criteria:

1. **Clear rationale:** what DBMS difference requires it? Can Liquibase change types or properties handle it directly?
2. **Minimal scope:** the changeset emits only the SQL statements the modifier is allowed to touch; unrelated statements remain untouched.
3. **Correct conditions:** dbms/context/label are configured accurately; modifier conditions are not confused with changeset execution conditions.
4. **Stability:** replacement strings or regexes are verified against actual SQL from the exact Liquibase version and DBMS.
5. **Explicit rollback:** applyToRollback is chosen deliberately, and rollback SQL is reviewed separately.
6. **History untouched:** deployed changesets remain immutable; new changes get new changesets when needed.
7. **Multi-environment verification:** validate, update-sql, update/rollback tests, actual schema inspection, and DATABASECHANGELOG history checks.
8. **Deployment integration:** tool version, configuration, and secrets are supplied consistently in Spring Boot or CI/CD, with audit logs and failure recovery plans.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, **modifySql** is a tool for handling **output SQL syntax** differences within a narrow scope. Used with explicit dbms conditions, small changesets, controlled rollbacks, and pre-execution SQL inspection, it lets a single shared changelog serve multiple environments while keeping changes transparent. When differences grow into behavioral or major structural changes, choose dedicated changesets and proper migration workflows instead of expanding string-manipulation chains.
