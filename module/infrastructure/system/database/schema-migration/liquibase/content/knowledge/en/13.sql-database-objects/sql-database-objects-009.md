# Coordinating Dialect-Specific SQL with dbms, preconditions, and rollback in Liquibase

## 1. Context and objectives

Liquibase provides declarative change types such as <code>createTable</code>, <code>addColumn</code>, <code>createIndex</code>, and <code>addForeignKeyConstraint</code>. These change types let Liquibase generate statements suited to each database management system (DBMS) when supported by the tool and version. However, not every operation can be fully expressed using generic change types. Examples include creating concurrent indexes on PostgreSQL, declaring PL/pgSQL functions, controlling locks during table alterations in MySQL, or using Oracle-specific DDL constructs.

In such cases, you can place **DBMS-specific SQL** inside a changelog. In return, the migration must answer three additional questions:

1. **Which DBMS is permitted to run it?** Use the <code>dbms</code> attribute to restrict the changeset or SQL change.
2. **What state must exist beforehand?** Use <code>preConditions</code> to verify assumptions about tables, columns, data, and execution accounts.
3. **If reversal or incident handling is needed, what must happen?** Declare <code>rollback</code> intentionally, understanding transaction boundaries and data recovery plans.

This lesson belongs to the **SQL and Objects** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on coordinating those mechanisms so DBMS-dependent SQL is never executed accidentally in the wrong environment or left in a hard-to-trace state.

After this lesson, learners will be able to:

- Distinguish the <code>dbms</code> filter from a precondition checking DBMS type.
- Write a changeset using dialect-specific SQL with safe preconditions and matching rollbacks.
- Organize two SQL branches for two DBMSs without creating ambiguous deployment history.
- Control statement splitting, transactions, DDL commands forbidden inside transactions, and multi-statement SQL.
- Verify changes using <code>validate</code>, <code>status</code>, SQL previews, testing on the target DBMS, and actual object states.

## 2. When to use dialect-specific SQL instead of generic change types?

The primary design principle is to **use declarative change types whenever they express the requirement and have solid support on the target DBMS**. Switch to raw SQL only when leveraging engine-specific features or when change types cannot accurately express the desired operation.

| Need | Approach | Reason |
|---|---|---|
| Add an ordinary column | <code>addColumn</code> | Easy to read, generates matching SQL cleanly, and usually supports good rollbacks |
| Create table and primary key | <code>createTable</code> | Avoids writing separate per-DBMS DDL unnecessarily |
| Create regular index | <code>createIndex</code> | Expresses intent at the Liquibase level |
| Create PostgreSQL index with <code>CONCURRENTLY</code> | PostgreSQL-specific SQL if change type/version falls short | Requires specialized syntax and transaction rules |
| Implement DBMS-specific functions or procedures | <code>sql</code>, <code>sqlFile</code>, or dedicated change if supported | Must preserve block syntax and delimiters cleanly |
| Use hints, online DDL, or single-DBMS options | Per-DBMS SQL | No safe equivalent exists across all engines |
| Migrate data using complex differing expressions | SQL/changesets split by DBMS, combined with data checks | Must manually govern rerunnability and data rollback |

Using direct SQL is not automatically faster or safer. Raw SQL reduces Liquibase's ability to infer rollbacks automatically and increases coupling to syntax, drivers, privileges, data types, transactions, and DBMS versions.

### 2.1. Three layers of control

A helpful mental model:

~~~text
Select candidate changeset
    │
    ├── dbms / context / label filter
    │         │
    │         ▼
    │    Evaluate preconditions
    │    (preConditions)
    │         │
    │         ▼
    │    Execute dialect-specific SQL
    │         │
    │         ▼
    │    Record deployment history
    │         │
    │         ▼
    └── Rollback / incident recovery when needed
~~~

This is a conceptual diagram. Liquibase also checks changeset identity, status in <code>DATABASECHANGELOG</code>, checksums, and other execution attributes. Do not treat the sequence depicted here as a guarantee of every internal step across all Liquibase versions.

## 3. The dbms attribute: specifying where SQL applies

In Liquibase, the <code>dbms</code> attribute is typically used at the **changeset level** to select which DBMS types may run that changeset. Certain change types, including <code>sql</code>, also support their own <code>dbms</code> setting; exact availability and syntax must be verified for your version.

Example PostgreSQL-only changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-pg-only-example
      author: db-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              COMMENT ON TABLE orders
              IS 'Business orders table';
      rollback:
        - sql:
            sql: |
              COMMENT ON TABLE orders IS NULL;
~~~

On PostgreSQL, the changeset qualifies for execution; on non-matching DBMSs, it is skipped according to Liquibase's DBMS filter. **Being filtered out is not proof that the changelog is business-valid for the remaining DBMSs**; a corresponding branch is needed if the release truly supports additional engines.

Example with the same SQL change scoped at the SQL change level:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-postgres-sql-change
      author: db-team
      changes:
        - sql:
            dbms: postgresql
            sql: |
              COMMENT ON TABLE orders
              IS 'Generated only on PostgreSQL';
      rollback:
        - sql:
            dbms: postgresql
            sql: |
              COMMENT ON TABLE orders IS NULL;
~~~

Understand the different scoping levels: if a changeset holds multiple changes and only one inner change sets <code>dbms</code>, the remaining changes may still be evaluated according to their own rules. If **the entire changeset** depends on PostgreSQL, scoping at the changeset level is usually easier to review. Do not assume a single change's filter protects every change in the same changeset.

### 3.1. dbms does not verify the target server

<code>dbms: postgresql</code> only describes the database **type**; it does not verify:

- Whether you are connected to the right staging or production server.
- Whether database/catalog and schema names match the release.
- Whether the PostgreSQL version supports the syntax used.
- Whether tables, columns, indexes, and input data satisfy requirements.
- Whether the migration account has sufficient privileges or whether DDL is safe under live load.

Therefore, verify connection settings and data conditions independently of the dbms filter.

### 3.2. dbms filter vs. dbms precondition

| Mechanism | Meaning | What to avoid |
|---|---|---|
| <code>dbms</code> on changeset | Selects which DBMSs the changeset applies to | Treating a skipped changeset as a deployment-halting error |
| <code>dbms</code> on SQL change | Restricts a specific SQL change | Forgetting that other changes may still be processed |
| <code>preConditions</code> containing <code>dbms</code> | Evaluates a true/false check governed by <code>onFail</code> | Confusing evaluation failure with natural filtering |

Example precondition requiring PostgreSQL:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - dbms:
      type: postgresql
~~~

This snippet is a **precondition fragment**, which must sit at the appropriate changelog or changeset scope. When evaluated against the wrong DBMS, <code>onFail: HALT</code> halts execution. Conversely, a changeset carrying only <code>dbms: postgresql</code> on MySQL may simply be filtered out of the execution plan. The two mechanisms serve distinct purposes.

If you place both changeset-level <code>dbms</code> and an inner <code>dbms</code> precondition on the same changeset, the precondition will not necessarily be evaluated on a DBMS where the changeset was already filtered out. If you want a pipeline to **fail when the whole changelog runs against the wrong DBMS**, use a dedicated gate at the appropriate scope or validate the target connection before invoking Liquibase.

### 3.3. Supporting multiple DBMSs

Depending on version, <code>dbms</code> may accept a list of DBMSs and inclusion/exclusion syntax. For instance, <code>dbms: postgresql,mysql</code> in supporting versions lets a changeset target both engines. Yet if the SQL inside is valid only on PostgreSQL, adding MySQL to the filter **does not make the SQL compatible**.

When two different syntaxes are required, use two separate changesets with separate IDs and independently tested rollbacks; or choose a common change type when semantics match.

## 4. preConditions: checking state before dialect-specific SQL

<code>preConditions</code> expresses assumptions that SQL requires to run safely: table exists, column absent, index missing, data clean, or account/DBMS matches.

Commonly used conditions:

| Precondition | Purpose |
|---|---|
| <code>tableExists</code> | Target table already exists |
| <code>columnExists</code> | Input column for index, constraint, or data migration is present |
| <code>indexExists</code> | Index already exists, avoiding duplicates or detecting prior state |
| <code>foreignKeyConstraintExists</code> | Foreign key already exists per metadata |
| <code>dbms</code> | Matching DBMS type |
| <code>runningAs</code> | Matching execution role if supported by DBMS |
| <code>sqlCheck</code> | Checks a data/metadata expression lacking a dedicated precondition |
| <code>and</code>, <code>or</code>, <code>not</code> | Combines or negates conditions |

For example, conditions to create an index are: table <code>orders</code> exists, column <code>created_at</code> exists, and index <code>idx_orders_created_at</code> does not exist yet.

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - and:
      - tableExists:
          tableName: orders
      - columnExists:
          tableName: orders
          columnName: created_at
      - not:
          - indexExists:
              tableName: orders
              indexName: idx_orders_created_at
~~~

This is a precondition fragment to place inside a complete changeset. AND requires every assumption to hold; NOT expresses that the index must not yet exist. For identically named indexes in another schema, qualify the schema via proper attributes or parameters. Name existence alone also does not prove an index has the expected definition or valid state.

### 4.1. onFail and onError are not synonymous

- <code>onFail</code> handles cases where **the condition evaluated cleanly to false**; for example, the table does not exist.
- <code>onError</code> handles cases where **evaluation itself failed**; for example, a metadata query failed, connection dropped, or SQL inside <code>sqlCheck</code> errored.

For high-risk DDL, <code>HALT</code> is usually the right default. <code>WARN</code> may allow continuing despite false assumptions; <code>CONTINUE</code> or <code>MARK_RAN</code> carry special semantics and should only be used where supported by Liquibase.

Never use <code>MARK_RAN</code> to bypass an "object already exists" error unless you have proven the existing object **has the exact definition**. Marking a changeset as ran when its SQL never executed can desynchronize deployment history from the real schema.

### 4.2. Preconditions are checks, not transaction locks

If <code>NOT indexExists</code> passes at time T1, yet another process creates an index with the same name before T2, the SQL at T2 will still fail. Likewise, checking data with <code>sqlCheck</code> does not block another writer from inserting bad rows right after the check.

Preconditions detect state drift early; they **do not guarantee atomicity** for DDL operations or block concurrent modifications. You still need migration coordination, access controls, and an understanding of DBMS transactions/locking.

## 5. Complete example: creating a PostgreSQL index with CONCURRENTLY

In PostgreSQL, <code>CREATE INDEX CONCURRENTLY</code> is designed to reduce write-blocking impact compared to standard index builds, yet carries an important rule: **it cannot run inside a transaction block**. This is a classic example for coordinating dialect-specific SQL, DBMS filters, preconditions, transaction configuration, and rollback.

Assume table <code>orders</code> already has column <code>created_at</code>. A YAML changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-orders-created-at-index-pg
      author: db-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: orders
            - columnExists:
                tableName: orders
                columnName: created_at
            - not:
                - indexExists:
                    tableName: orders
                    indexName: idx_orders_created_at
      changes:
        - sql:
            dbms: postgresql
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_orders_created_at
              ON orders (created_at);
      rollback:
        - sql:
            dbms: postgresql
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS idx_orders_created_at;
~~~

**Layer-by-layer explanation:**

1. <code>dbms: postgresql</code> on the changeset restricts this branch to PostgreSQL.
2. <code>runInTransaction: false</code> is required because PostgreSQL forbids <code>CREATE INDEX CONCURRENTLY</code> inside a transaction block.
3. <code>preConditions</code> verifies the table and column exist and no identically named index exists yet.
4. <code>sql</code> holds the specialized syntax the project wants to control. <code>splitStatements: false</code> suits a single complete SQL command.
5. <code>rollback</code> removes the index using PostgreSQL-appropriate SQL; <code>DROP INDEX CONCURRENTLY</code> also cannot run inside a transaction block.

**Critical risk:** <code>runInTransaction: false</code> reduces changeset-level atomicity. If the operation fails or is interrupted mid-way, PostgreSQL may leave behind an **invalid index**. Subsequent runs cannot assume they can simply recreate it as before; inspect the catalog and clean up the invalid index per an approved DBA procedure.

The <code>indexExists</code> precondition checks existence only; it does not prove <code>indisvalid</code>/<code>indisready</code> state or matching column/expression definitions. Inspect real metadata whenever incidents occur.

### 5.1. Verifying the actual index on PostgreSQL

In a test environment, after running the migration you can query the catalog:

~~~sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    i.indisvalid,
    i.indisready
FROM pg_index i
JOIN pg_class idx
  ON idx.oid = i.indexrelid
JOIN pg_class tbl
  ON tbl.oid = i.indrelid
JOIN pg_namespace ns
  ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'public'
  AND tbl.relname = 'orders'
  AND idx.relname = 'idx_orders_created_at';
~~~

The example assumes the table resides in schema <code>public</code>; substitute your actual schema. If the query returns zero rows or shows an invalid index, never treat deployment as successful merely because prior step logs reported no errors. Correlate catalog results with Liquibase logs and <code>DATABASECHANGELOG</code> status.

### 5.2. Rollback is not an instant recovery guarantee

Rolling back with <code>DROP INDEX CONCURRENTLY</code> may wait on other transactions and follows PostgreSQL's own constraints. If the changeset itself failed before completing history recording, Liquibase's standard rollback command may **not** automatically clean up a leftover invalid index.

Incident recovery workflow:

1. Determine exactly whether the index exists and is valid.
2. Check changeset state in <code>DATABASECHANGELOG</code>.
3. Confirm whether another index build process is still active.
4. Choose to drop/recreate the index via reviewed SQL or an appropriate corrective changeset.
5. Never delete/edit history rows or checksums to force a rerun without inspecting physical objects first.

## 6. MySQL branch example for the same goal

If the application also runs on MySQL, you cannot send <code>CREATE INDEX CONCURRENTLY</code> there. A business-equivalent change can use MySQL online DDL syntax, for example on **InnoDB and supporting versions**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 011-create-orders-created-at-index-mysql
      author: db-team
      dbms: mysql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: created_at
        - not:
            - indexExists:
                tableName: orders
                indexName: idx_orders_created_at
      changes:
        - sql:
            dbms: mysql
            sql: |
              ALTER TABLE orders
              ADD INDEX idx_orders_created_at (created_at),
              ALGORITHM=INPLACE, LOCK=NONE;
      rollback:
        - sql:
            dbms: mysql
            sql: |
              ALTER TABLE orders
              DROP INDEX idx_orders_created_at;
~~~

This example illustrates **a feature-dependent choice**. In MySQL, support for <code>ALGORITHM=INPLACE</code>/<code>LOCK=NONE</code> depends on version, storage engine, index type, and table state. If the engine cannot support the requested online DDL level, let the migration fail cleanly or pick another evaluated plan—do not casually drop <code>LOCK=NONE</code> in production and accept uncontrolled lock durations.

MySQL performs **implicit commits** on many DDL operations; declaring <code>runInTransaction</code> or relying on Liquibase transactions does not give all DDL PostgreSQL-style transactional rollback. Always plan for mid-flight failures and inspect catalog state before retrying.

### 6.1. Why use separate changeset IDs?

The two changesets <code>010-...-pg</code> and <code>011-...-mysql</code> create two independently identifiable deployment paths. Each path has:

- Independent DBMS filtering.
- Matching SQL and preconditions.
- Rollback meaningful on that engine.
- History and checksum bound strictly to its own changeset content.

Do not reuse the same id/author/path across incompatible SQL variants in poorly controlled branches. For a shared multi-DBMS changelog, verify each engine selects its intended branch and **neither selects both nor misses both**.

If specialized online DDL is not strictly required, Liquibase's <code>createIndex</code> can be simpler with fewer branches. Two SQL variants should not be viewed as equivalent in lock duration, execution plan, or rollback behavior; they merely share the goal of indexing column <code>created_at</code>.

## 7. Combining data conditions with sqlCheck

Metadata preconditions such as <code>tableExists</code> are insufficient when SQL touches **existing data**. If a migration is about to add a constraint requiring clean data, use <code>sqlCheck</code> returning a single scalar value.

PostgreSQL example: ensure table <code>invoice</code> has no negative amounts before adding a CHECK constraint.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-invoice-amount-check-pg
      author: db-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: invoice
            - columnExists:
                tableName: invoice
                columnName: amount
            - sqlCheck:
                expectedResult: "0"
                sql: |
                  SELECT COUNT(*)
                  FROM invoice
                  WHERE amount < 0
      changes:
        - sql:
            dbms: postgresql
            sql: |
              ALTER TABLE invoice
              ADD CONSTRAINT ck_invoice_amount_nonnegative
              CHECK (amount >= 0);
      rollback:
        - sql:
            dbms: postgresql
            sql: |
              ALTER TABLE invoice
              DROP CONSTRAINT ck_invoice_amount_nonnegative;
~~~

Meaning: requires the table/column to exist and the count of rows with <code>amount &lt; 0</code> to equal 0. When false, <code>onFail: HALT</code> blocks the SQL; when the SQL check cannot evaluate, <code>onError: HALT</code> blocks deployment.

Limits to evaluate:

- PostgreSQL treats <code>CHECK (amount >= 0)</code> as satisfied by NULL; if business rules forbid NULL, add a separate <code>NOT NULL</code> constraint after cleaning data.
- If a constraint with the same name already exists, the SQL will fail; verify catalog/definitions or add matching preconditions.
- A COUNT query on a large table can be expensive. Plan cost measurements or use DBMS staged validation mechanisms where appropriate.
- If another writer modifies data after <code>sqlCheck</code> passes, the DDL can still hit contention or fail. Preconditions are not synchronization locks.
- Rollback drops the constraint; it **does not revert** data cleanups performed prior to the migration.

### 7.1. Handling violating data before applying a constraint

If <code>SELECT COUNT(*) ... WHERE amount &lt; 0</code> is non-zero, make a business remediation decision first. Never silently clamp negative values to 0 or delete invoices just to make the migration pass.

An auditable action sequence:

1. Export violating records and identify root causes.
2. Reconcile authoritative data sources; assign an approver for the fix.
3. Test the fix in a safe environment with representative data.
4. Re-run <code>sqlCheck</code> against the exact target connection/schema.
5. Only then run the constraint-creation changeset.

If data cleanup is destructive or irreversible, prepare a dedicated backup/restore or forward-fix plan. Never write a rollback assuming original values can be reconstructed from cleaned values.

## 8. Designing rollbacks for raw SQL

For many declarative change types, Liquibase can provide automatic rollback support. **With raw SQL, do not assume Liquibase can auto-generate business-accurate reverse SQL.** Declare rollbacks intentionally and test them.

| SQL change | Rollback idea | Limitations to explain |
|---|---|---|
| <code>CREATE INDEX</code> | <code>DROP INDEX</code> | Depends on DBMS syntax, schema, name, and index state |
| <code>ADD CONSTRAINT</code> | <code>DROP CONSTRAINT</code> | Does not revert prior data cleanups |
| <code>CREATE VIEW</code> (new) | <code>DROP VIEW</code> | Safe only if view did not exist prior and has no new dependencies |
| <code>ALTER TABLE ... ADD COLUMN</code> | <code>DROP COLUMN</code> | Can lose data written to the new column; must assess |
| <code>UPDATE</code> data | Restore from traced snapshot/mapping | Cannot infer original values via naive reverse update |
| <code>DELETE</code> data | Restore from backup or staging archive | Cannot recover deleted rows without prior state capture |
| <code>CREATE OR REPLACE FUNCTION/VIEW</code> | Restore prior version's definition | <code>DROP</code> can wipe out an object that already existed |

Rollbacks for dialect-specific SQL must satisfy **exact target object**, **accurate prior state**, and **correct DBMS syntax**.

### 8.1. Do not use DROP when replacing an existing object

Suppose a changeset runs:

~~~sql
CREATE OR REPLACE VIEW v_order_summary AS
SELECT id, created_at FROM orders;
~~~

If <code>v_order_summary</code> already existed before the migration, rolling back with <code>DROP VIEW v_order_summary</code> is not a reversal: it deletes the pre-existing view altogether. Save and restore the previous definition via managed artifacts or a verified recovery changeset.

This differs from a <code>CREATE VIEW</code> for an object guaranteed not to exist, guarded by an absence precondition and corresponding rollback.

### 8.2. Rollback in formatted SQL

If a project uses **Liquibase formatted SQL** changelogs, changes and rollbacks can be declared using Liquibase special comments. Illustrative example:

~~~sql
--liquibase formatted sql

--changeset db-team:030-create-index-pg dbms:postgresql runInTransaction:false
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);

--rollback DROP INDEX CONCURRENTLY IF EXISTS idx_orders_created_at;
~~~

This example is **an alternative representation** for the stated goal, not an extra changeset to run alongside section 5's YAML changeset. Formatted SQL requires matching metadata syntax and tool version support. When using multi-statement commands, stored procedures, or custom delimiters, test how your Liquibase version's parser splits commands.

### 8.3. Testing rollback before deployment

Review rollback SQL using your CLI version's rollback-preview command and test in an isolated environment. A verified rollback must confirm:

- It targets the exact created/modified object and schema.
- It does not destroy data or definitions that existed prior to the migration.
- It runs under the migration role's privileges.
- It fits the DBMS's transaction/locking model, including implicit DDL commits.
- It does not assume other changesets have not run or that applications no longer access the object.

Do not pick a rollback merely because its syntax is valid. For risky data operations or DDL, a **forward fix** or backup restore may be safer than automatic rollback.

## 9. runInTransaction and differences across DBMSs

Liquibase normally tries to wrap changesets in a transaction when supported by the DBMS. However, engine-specific SQL may require running outside a transaction, or engine DDL may commit through its own mechanism.

| Scenario | Operational consequence |
|---|---|
| Standard PostgreSQL DDL inside transaction | Many DDL commands roll back transactionally, though not every DDL statement is allowed inside a transaction |
| PostgreSQL <code>CREATE INDEX CONCURRENTLY</code> | Cannot run inside a transaction block; requires <code>runInTransaction: false</code> |
| MySQL DDL such as <code>ALTER TABLE</code> | May implicitly commit; do not assume transaction rollback reverses DDL |
| SQL Server/Oracle or other DBMSs | Transaction, locking, commit, and supported DDL rules vary |
| Multi-SQL changeset with <code>runInTransaction: false</code> | Earlier successful operations may persist when a later statement fails; risk of history diverging from physical state |

Principle: when an operation requires <code>runInTransaction: false</code>, **prefer small changesets focused on a single action**. Do not bundle index creation, data updates, and unrelated constraint changes into one non-transactional changeset. After failures, inspect catalog and history rather than blindly rerunning.

### 9.1. Atomicity is not business rollback capability

A transaction that succeeds or can roll back in the DBMS does not guarantee business data can be restored after a new application deploys. For example, changing the meaning of a monetary column via <code>UPDATE</code> means rollback SQL may need original values no longer retained once the transaction committed.

Distinguish clearly:

- **Transaction rollback:** DBMS aborts uncommitted work within its supported scope.
- **Liquibase rollback:** executes reverse changes/SQL across selected changesets.
- **Business recovery:** returns schema and data to an application-usable state, potentially requiring backups, business logic, or forward migrations.

Do not conflate these three forms when approving a release.

## 10. Multi-statement SQL, sqlFile, and delimiters

Dialect-specific SQL often contains blocks such as procedures, triggers, anonymous blocks, or syntax with internal semicolons. If tooling splits statements on <code>;</code> without understanding DBMS syntax, SQL can be sliced incorrectly.

Liquibase provides relevant options on several change types:

| Option | Role |
|---|---|
| <code>splitStatements</code> | Controls splitting SQL into statements |
| <code>endDelimiter</code> | Specifies statement terminator per supported config |
| <code>stripComments</code> | Controls stripping SQL comments |
| <code>sqlFile.path</code> | Path to SQL file external to the changelog |
| <code>relativeToChangelogFile</code> | Resolves relative paths from the changelog where supported |
| <code>encoding</code> | Decoding charset for SQL file contents |

Example <code>sqlFile</code> change snippet inside a changeset:

~~~yaml
changes:
  - sqlFile:
      path: sql/postgresql/create-order-audit-function.sql
      relativeToChangelogFile: true
      dbms: postgresql
      encoding: UTF-8
      splitStatements: false
      stripComments: false
~~~

The path above is **purely illustrative** of a project layout. No SQL files are created in this lesson. In real use, verify the path, packaged artifact, and Liquibase version support for each attribute.

### 10.1. PL/pgSQL block example

A PostgreSQL anonymous block may contain multiple internal <code>;</code> marks:

~~~sql
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_name = 'orders'
    ) THEN
        RAISE EXCEPTION 'orders table is missing';
    END IF;
END;
$migration$;
~~~

When placing the entire block into <code>sql</code> or <code>sqlFile</code>, verify statement-splitting config and how Liquibase passes SQL to the JDBC driver. <code>splitStatements: false</code> is usually suitable when sending an intact block with internal semicolons. It does not automatically guarantee the driver/DBMS accepts multiple independent statements in one submission.

Do not use this example as a default replacement for the <code>tableExists</code> precondition: use dialect-specific SQL only when conditions cannot be clearly expressed by built-in preconditions or when special requirements apply. Also never put data-modifying SQL inside <code>sqlCheck</code> or condition-evaluation logic.

### 10.2. Watch out for comments and delimiters

Common mistakes:

- Parser misinterprets semicolons inside procedure bodies.
- A SQL-client delimiter inside a script does not carry the same meaning for JDBC/Liquibase.
- Comments containing special symbols get stripped or leak into SQL unexpectedly.
- Setting <code>splitStatements: false</code> on multiple independent statements that the driver refuses in one call.
- <code>sqlFile</code> paths resolving from a different working directory in CI than locally.

The fix is running <code>validate</code>, reviewing actual SQL, and testing with the exact Liquibase/JDBC driver/DBMS versions in an isolated environment. Never treat clean syntax highlighting in an editor as proof the parser will handle it right.

## 11. Coordination sequence: dbms, preconditions, rollback

A well-designed dialect-specific SQL change usually follows this reasoning order:

1. **Define intent:** what should objects and state look like afterward?
2. **Identify engine:** which DBMS, minimum version, and privileges does the SQL require?
3. **Identify schema/tenant:** where do tables, columns, and indexes live; do they depend on default schemas or changelog parameters?
4. **Select filters:** place <code>dbms</code> at the right scope to avoid running SQL on the wrong engine.
5. **Define assumptions:** tables/columns exist, index absent, clean data; write <code>preConditions</code> with <code>HALT</code> for mandatory checks.
6. **Design SQL:** choose portable change type or raw SQL; handle delimiters and transactions.
7. **Design rollback:** drop the right object, restore prior definitions, or plan backups/forward fixes.
8. **Verify:** inspect SQL previews, test failure modes, inspect catalogs, and verify rollback output.
9. **Package release:** pin changelogs, Liquibase version, and per-environment parameter sets.

### 11.1. Decision matrix example

| Environment | DBMS | orders exists? | created_at exists? | Index exists? | Expected behavior on PG branch |
|---|---|---|---|---|---|
| staging | PostgreSQL | Yes | Yes | No | Runs index creation after preconditions pass |
| production | PostgreSQL | Yes | Yes | No | Runs after review and approval |
| test | PostgreSQL | Yes | No | No | HALT; does not create index |
| test | PostgreSQL | Yes | Yes | Yes | HALT if policy requires checking definition first |
| staging | MySQL | Yes | Yes | No | Filtered out by <code>dbms: postgresql</code>; PG branch skipped |
| staging | PostgreSQL | No | No | No | HALT; data/schema violates assumptions |

If release policy requires **every environment to have the index post-deploy**, filtering out the PostgreSQL branch on MySQL must be paired with a corresponding MySQL branch. Never treat "pipeline reported no error" as proof that the shared goal was achieved.

## 12. Controlling scope with context, label, and parameters

<code>dbms</code> answers "which engine is this SQL for?". Other mechanisms answer different questions:

- **Context filter:** selects changeset groups by execution context, such as a specific migration phase.
- **Label filter:** selects changesets by release tag, feature, or deployment group.
- **Changelog parameters:** substitutes values such as schema or object names in definitions.
- **Preconditions:** verifies real database assumptions prior to execution.

Structural example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 040-pg-add-audit-index
      author: db-team
      dbms: postgresql
      contextFilter: migration
      labels: performance
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: audit_event
      changes:
        - sql:
            dbms: postgresql
            sql: |
              CREATE INDEX idx_audit_event_created_at
              ON audit_event (created_at);
      rollback:
        - sql:
            dbms: postgresql
            sql: |
              DROP INDEX IF EXISTS idx_audit_event_created_at;
~~~

In this example, understand all four layers: DBMS, context/label, preconditions, and SQL. Filter attribute names and expression syntax may depend on Liquibase version; use the exact tooling pinned by your project. In particular, **do not assume a changeset with a context or label is always skipped when no filter is supplied**; check actual selection rules.

### 12.1. Do not confuse parameters with DBMS selection

A parameter like <code>${app.schema}</code> only supplies a value to substitute a schema name when Liquibase reads the changelog. It does not select the engine. PostgreSQL SQL remains PostgreSQL SQL even if the schema parameter points to a valid schema on MySQL.

When raw SQL constructs object names from parameters, watch additional risks:

- Mixed-case schema names require DBMS-appropriate quoting.
- Invalid names, reserved keywords, or parameters containing quotes break SQL.
- Untrusted input can inject extra SQL syntax.

Take values strictly from controlled deployment configurations, follow consistent naming conventions, and review SQL **after parameter resolution**. Never pass arbitrary user input into migration identifiers.

## 13. Pre-deployment verification in Spring Boot and CI/CD

In Spring Boot systems, Liquibase can run on application startup or via a dedicated CI/CD job. Dialect-specific SQL is often sensitive to DDL privileges, lock durations, and data state; clearly pick **one orchestration strategy**.

Reference pipeline:

| Step | Check |
|---|---|
| 1. Lock artifact | Commit/release, changelog, and accompanying SQL files; never edit mid-deploy |
| 2. Lock runtime | Liquibase version, JDBC driver, DBMS, and connection config |
| 3. Check filters | <code>dbms</code>, context, label, parameters, and target schema |
| 4. Validate | Changelog parses cleanly and structures/identifiers are valid |
| 5. Status | Which changesets remain unrecorded on the target database |
| 6. SQL preview | Planned SQL and rollback SQL within tool version support |
| 7. Data check | Metadata catalog, orphan/NULL/business checks, and query cost |
| 8. Test | Test on exact DBMS/version, failure cases, and rollback/forward-fix plans |
| 9. Approval | Risky DDL, downtime, locks, backup/restore, and run window |
| 10. Deploy | Run with exact reviewed artifact and config set |
| 11. Verify | Physical objects, validation status, DATABASECHANGELOG, and app errors |

Example CLI verification commands:

~~~bash
liquibase --version
liquibase --defaults-file=./config/liquibase-staging.properties validate
liquibase --defaults-file=./config/liquibase-staging.properties status --verbose
liquibase --defaults-file=./config/liquibase-staging.properties update-sql
~~~

In some versions, the SQL preview command has another name such as <code>updateSQL</code>; use the syntax matching your running version. These commands illustrate workflow only—do not run directly against a real database before checking URL/schema and privileges.

**Limitations:** <code>validate</code> does not prove SQL runs safely; <code>status</code> does not dry-run DDL; <code>update-sql</code> does not fully simulate locking, transactions, data, and preconditions across all execution modes. For DBMS-dependent SQL, test on the real engine and inspect the catalog after deployment.

### 13.1. Multiple Spring Boot instances

If every Spring Boot instance enables Liquibase auto-run, instances can boot concurrently and contend for migration timing. Liquibase provides <code>DATABASECHANGELOGLOCK</code> to coordinate execution, yet that **does not eliminate startup impact** or resolve contention with live application writers.

For large DDL migrations or strict downtime control, teams can run a dedicated job before application startup and disable instance auto-run via an effective property such as <code>spring.liquibase.enabled=false</code>. This is an architectural choice requiring consistent operation, not a mandatory rule for every project.

### 13.2. Keeping preview and update consistent

Never review SQL on staging with <code>dbms=postgresql</code> and assume the MySQL branch is safe. Each SQL branch must be tested separately. Never change the changelog, context, label, JDBC URL, or parameters between preview and update while reusing the same approval.

If supporting production across multiple DBMS versions, build a test matrix by engine/version; do not merely match engine names in filters.

## 14. Common errors and diagnosis

| Symptom | Possible cause | Resolution |
|---|---|---|
| Changeset does not run on expected environment | Mismatched <code>dbms</code>, context, or label filter | Check active filters and pending list |
| Pipeline succeeds yet object is missing | Engine-specific changeset was filtered out | Add matching branch or mandatory target-DBMS gate |
| SQL throws syntax error on one engine only | Dialect syntax used on an unsupported DBMS | Split changesets by DBMS; test on exact version |
| PostgreSQL reports CREATE INDEX CONCURRENTLY cannot run inside transaction | Missing <code>runInTransaction: false</code> | Adjust changeset accordingly; test rollback and failure state |
| Post-error index exists yet goes unused | Invalid PostgreSQL index after failed concurrent build | Inspect <code>pg_index</code>; remediate per recovery plan |
| Precondition passes yet DDL still fails | Data/metadata changed between check and update, or missing privileges | Check timing, writers, and DBMS locks/transactions |
| SQL split incorrectly | Unsuitable <code>splitStatements</code> or delimiter | Run matching driver/version; tune statement splitting |
| Procedure SQL split mid-body | Internal semicolons or dollar quoting not handled as expected | Use verified <code>sqlFile</code>/<code>splitStatements:false</code> |
| Rollback fails or drops wrong object | Wrong schema/name/quoting, or object pre-existed migration | Review rollback SQL and original catalog |
| <code>MARK_RAN</code> yet schema unchanged | Used onFail to skip an unmet condition | HALT, investigate state, and fix data/schema |
| Data-changing SQL cannot be restored | Original values unsaved; rollback was an assumed inverse | Approved snapshot/backup or forward fix |
| Right schema locally, wrong in production | Different default schema or parameters | Verify connection, properties, and resolved SQL |
| Rollback script fails on second DBMS | Rollback used dialect SQL from the first engine | Split and test rollbacks per DBMS branch |
| DDL holds locks too long | Locking/online DDL behaves differently than expected | Measure on data copy; consider staged rollout |
| Checksum mismatch after editing old SQL | Modified an already-deployed changeset | Compare original artifact; never delete checksums arbitrarily |

Never edit <code>DATABASECHANGELOG</code> or clear checksums to hide a broken SQL branch. History and physical state must be reconciled, especially after non-fully-transactional DDL.

## 15. Practice: three problems to solve

### 15.1. Exercise A — PostgreSQL-specific index

**Requirement:** table <code>orders</code> has <code>created_at</code>; create an index using <code>CONCURRENTLY</code> to minimize write blocking.

Tasks:

1. Write a PostgreSQL-only changeset with <code>dbms</code> and <code>runInTransaction:false</code>.
2. Verify table/column presence and index absence via preconditions.
3. Write a PostgreSQL-compatible rollback.
4. Test scenarios where the index is absent, already exists, and the table is missing.
5. In a test database, simulate an interrupted index build and inspect catalog state before retrying.

Expectation: understand <code>HALT</code> on invalid assumptions and the failure-recovery consequences of <code>runInTransaction:false</code>.

### 15.2. Exercise B — Same goal across two DBMSs

**Requirement:** both MySQL and PostgreSQL need an index on <code>orders(created_at)</code>; each engine uses an allowed online DDL option.

Tasks:

1. Create two changesets with distinct IDs and <code>dbms</code> filters.
2. Test on PostgreSQL: the PG branch runs, the MySQL branch does not execute.
3. Test on MySQL: the MySQL branch runs when engine/version supports it, the PG branch does not execute.
4. Inspect SQL previews and index metadata on both engines.
5. Run rollback on test databases to verify the right index is dropped.

Expectation: identical business outcome does not mean identical locking/transaction behavior. When specialized options are unneeded, compare against <code>createIndex</code>.

### 15.3. Exercise C — Constraint with violating data

**Requirement:** add CHECK <code>invoice.amount >= 0</code> while legacy data contains some negative invoices.

Tasks:

1. Write a <code>sqlCheck</code> counting negative rows, combined with <code>tableExists</code>/<code>columnExists</code>.
2. Verify that with dirty data, the changeset halts with <code>onFail: HALT</code>.
3. Classify and fix data in the test database using an approved mapping rather than blindly setting values to 0.
4. Re-run the changeset; verify the constraint in the catalog.
5. Verify CHECK's behavior with NULLs and propose a separate NOT NULL constraint if business rules require it.
6. Test rollback: dropping the constraint does not revert data back to pre-cleanup values.

Expectation: understand the difference between SQL validity, data conditions, and business reversibility.

## 16. Pre-release review checklist

- [ ] Dialect-specific SQL is genuinely required; generic change types cannot express the requirement.
- [ ] <code>dbms</code> is scoped properly at changeset or SQL change level and tested on target engines.
- [ ] If every engine must reach the state post-release, branches exist per engine or an explicit gate fails.
- [ ] Database/schema names, parameters, contexts, and labels resolve accurately per environment.
- [ ] Preconditions accurately express required tables/columns/indexes/data; <code>onFail</code> and <code>onError</code> are chosen intentionally.
- [ ] Avoided using <code>MARK_RAN</code> to mask differences between catalog and history.
- [ ] SQL/SQL files load with exact paths, encoding, and delimiters.
- [ ] <code>runInTransaction</code> fits engine requirements; team knows what state may remain after failures.
- [ ] Rollback has DBMS-compatible SQL, exact schema, and does not destroy pre-existing objects.
- [ ] Data operations have backups/mappings for recovery or a forward-fix path.
- [ ] SQL preview and rollback were reviewed on matching Liquibase/DBMS versions.
- [ ] Tested PASS, FAIL, and ERROR paths for critical conditions.
- [ ] Changelog artifact and parameter sets stay identical between preview and update.
- [ ] Post-deploy includes checks for metadata, <code>DATABASECHANGELOG</code> history, and application behavior.

## 17. Conclusion

Coordinating dialect-specific SQL with Liquibase requires separating **where it runs**, **conditions permitting execution**, and **how to recover when needed**. The <code>dbms</code> attribute selects the engine; <code>preConditions</code> verifies database state; <code>rollback</code> describes reversal actions or recovery limits. For SQL that cannot run inside transactions or DDL with implicit commits, you must also manage mid-flight failure risks and inspect physical objects after every deployment.

A reliable practical workflow is **pick suitable change type → restrict DBMS → check preconditions → review SQL and transactions → design rollback → test on real engine → deploy immutable artifact → verify catalog and history**. That way, operations unavoidably tied to a DBMS can still be governed with clear changelogs, changesets, checksums, and deployment history whether Liquibase runs through Spring Boot or CI/CD.
