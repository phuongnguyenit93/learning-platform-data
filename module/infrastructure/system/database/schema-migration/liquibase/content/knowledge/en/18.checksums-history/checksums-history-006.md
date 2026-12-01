# Contrasting runOnChange with Replaceable SQL Objects

## 1. Two Mechanisms Answering Two Different Questions

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**, while practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. For views, functions, procedures, triggers, or SQL objects with long definitions, a common requirement is updating an existing definition without dropping and recreating it in an uncontrolled way.

Two concepts must be distinguished:

- **`runOnChange`** is an execution policy at the **Liquibase changeset level**. Liquibase compares the checksum against the changeset content recorded in history; if the content changes in a way that alters the checksum, the changeset can be re-executed.
- A **replaceable SQL object** is a capability at the **DBMS/DDL level** to replace the definition of an existing object, such as `CREATE OR REPLACE VIEW`, `CREATE OR REPLACE FUNCTION`, or the corresponding engine-specific syntax.

One mechanism answers **when Liquibase re-runs the changeset**; the other answers **how the DDL statement handles an existing object**. They complement rather than replace each other.

For example, `runOnChange: true` can make Liquibase re-run a view-definition changeset when its query changes. Yet if the SQL inside is simply `CREATE VIEW v_report AS ...`, the database may report that the view already exists. Conversely, `CREATE OR REPLACE VIEW` can replace a view definition when executed directly, yet if the Liquibase changeset is already recorded without a re-run policy, Liquibase will normally skip it on the next `update`. Combining both layers properly produces an intentional update workflow.

## 2. Checksums and the Changeset Lifecycle

### 2.1. Identity and History

A standard changeset is identified by `id`, `author`, and changelog file identity (path/filename per Liquibase rules; `logicalFilePath` can preserve logical identity when file layout changes). When executed, Liquibase records metadata in `DATABASECHANGELOG`, typically including `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, and `MD5SUM`.

The checksum is a fingerprint for comparing previously executed changeset content against current content under the algorithm and rules of your Liquibase version. Do not treat checksums as a simple byte-for-byte hash of the entire file. Liquibase has normalization rules and per-change-type handling; certain whitespace-only or comment-only edits do not alter the checksum in a way that triggers `runOnChange`.

### 2.2. Default Behavior

Example view-creation changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-customer-summary
      author: database-team
      changes:
        - createView:
            viewName: v_customer_summary
            selectQuery: |
              SELECT customer_id, COUNT(*) AS order_count
              FROM purchase_order
              GROUP BY customer_id
~~~

After the changeset has run, if the team modifies the query without enabling `runOnChange`, Liquibase normally detects the checksum mismatch and raises an error instead of treating it as a valid update. This is a history-protection mechanism: deployed changesets are expected to be immutable.

### 2.3. Enabling runOnChange

If updating the view definition is an intentional part of the release workflow, you can use:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-customer-summary
      author: database-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_summary
            selectQuery: |
              SELECT customer_id, COUNT(*) AS order_count
              FROM purchase_order
              GROUP BY customer_id
~~~

The changeset runs the first time as normal. On subsequent `update` runs, if the checksum changes under Liquibase's rules, the changeset can be re-executed. If only whitespace or comments change in cases Liquibase strips from checksum calculation, the changeset will not necessarily re-run.

When re-running, Liquibase still uses the existing changeset identity; this does not become a new changeset just because the SQL content changed. History may record an execution type such as `RERAN`. Therefore, `DATABASECHANGELOG` **is not a full archive of every historical source version of a view/procedure**. To know which definition shipped in each release, keep source in Git, tags/commits, and release artifacts.

### 2.4. runOnChange vs. runAlways

| Attribute | Re-run condition | Typical purpose |
|---|---|---|
| Default | Runs once; changing checksum after execution usually causes an error | Immutable schema/data migrations |
| `runOnChange: true` | Re-runs when checksum changes per Liquibase rules | View, procedure, and function definitions updated from source |
| `runAlways: true` | Executed again on every eligible update | Certain intentionally repeated operations requiring explicit idempotency |

Do not use `runAlways` just to "make sure the view stays fresh". It can re-run even when source has not changed, increasing deploy duration and database impact. For SQL objects that change with source content, `runOnChange` is usually more suitable because it reacts to the checksum.

## 3. Replaceable SQL Objects

Some DBMSs support DDL that replaces an existing object's definition without requiring the author to perform two separate `DROP` and `CREATE` steps. For example:

~~~sql
CREATE OR REPLACE VIEW v_customer_summary AS
SELECT customer_id, COUNT(*) AS order_count
FROM purchase_order
GROUP BY customer_id;
~~~

Or for a function in PostgreSQL:

~~~sql
CREATE OR REPLACE FUNCTION customer_order_count(p_customer_id BIGINT)
RETURNS BIGINT
LANGUAGE SQL
AS $$
    SELECT COUNT(*)
    FROM purchase_order
    WHERE customer_id = p_customer_id
$$;
~~~

These are DBMS-specific SQL examples. Not every DBMS, version, or object type supports the exact `CREATE OR REPLACE` syntax. Some engines use `CREATE OR ALTER`; some object types require drop/create or have restrictions when changing return types, column lists, parameter signatures, or security attributes.

### 3.1. Replace Does Not Mean Dropping and Recreating Everything

A replace/alter command may preserve object identity and avoid a window where the object does not exist, yet exact behavior depends on the DBMS:

- It may preserve certain permissions, attributes, or dependent links.
- It may mark dependent objects invalid and require recompilation.
- It may reject incompatible structural changes, such as changing the type of an already-published view column.
- It may require different privileges than initial object creation.
- It may acquire metadata locks or wait on concurrent transactions.

Do not assume `CREATE OR REPLACE` is always safer than `DROP` + `CREATE` in every scenario. Test behavior against the actual object type and DBMS.

### 3.2. replaceIfExists in Liquibase

Some Liquibase change types, such as `createView` or `createProcedure` in supporting versions, offer the `replaceIfExists` attribute. This attribute instructs Liquibase to generate a statement that replaces an existing object according to DBMS and change-type capabilities.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: publish-customer-summary-view
      author: database-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_summary
            replaceIfExists: true
            selectQuery: |
              SELECT customer_id, COUNT(*) AS order_count
              FROM purchase_order
              GROUP BY customer_id
~~~

Always check documentation for your **exact Liquibase version** and the SQL generated by `update-sql`. The attribute may not apply to every DBMS or every object; do not assume it always emits exact `CREATE OR REPLACE` syntax. When a change type cannot express your requirement, use `sql`, `sqlFile`, or formatted SQL with DBMS-specific DDL.

## 4. Combining runOnChange with Replaceable Objects

### 4.1. Views via Change Type

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-summary-view
      author: database-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.full_name,
                  COUNT(o.id) AS order_count
              FROM customer c
              LEFT JOIN purchase_order o
                  ON o.customer_id = c.id
              GROUP BY c.id, c.full_name
      rollback:
        - dropView:
            viewName: v_customer_summary
~~~

On initial deployment, Liquibase creates the view. When source changes alter the checksum, `runOnChange` lets the changeset be evaluated for re-execution; `replaceIfExists` tells the change type to replace the existing definition where supported. Both attributes have distinct responsibilities:

- `runOnChange`: decides whether the changeset re-runs when content changes.
- `replaceIfExists`: decides how the change type handles an already-existing object, within supported capabilities.

The `dropView` rollback in this example is only appropriate if the goal is removing the view when rolling back an initial creation and no previous definition needs restoration. If the changeset replaced an older view with a new definition, `dropView` **does not restore the old definition**; it drops the view. Choose an appropriate rollback strategy as covered in section 8.

### 4.2. Stored Procedures in Separate Files

For long procedures, teams often keep SQL in a separate file for easier review:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: recalculate-customer-balance
      author: database-team
      runOnChange: true
      changes:
        - createProcedure:
            procedureName: recalculate_customer_balance
            path: procedures/recalculate_customer_balance.sql
            relativeToChangelogFile: true
            replaceIfExists: true
~~~

This is a structural example; confirm `replaceIfExists`, `path`, and change-type support in your active Liquibase version. The SQL file must contain DBMS-compatible DDL and be packaged with the changelog. If using `sqlFile` instead of `createProcedure`, configure `splitStatements`, `endDelimiter`, or equivalent options suitable for a body containing multiple semicolons.

With manual SQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: recalculate-customer-balance
      author: database-team
      runOnChange: true
      dbms: postgresql
      changes:
        - sqlFile:
            path: procedures/recalculate_customer_balance.sql
            relativeToChangelogFile: true
            splitStatements: false
~~~

In this example, the SQL file itself must contain PostgreSQL-appropriate replacement DDL, such as `CREATE OR REPLACE FUNCTION` or a procedure with valid syntax/signature. `sqlFile` does not automatically turn a `CREATE PROCEDURE` into a replace statement simply because the changeset has `runOnChange: true`.

### 4.3. Formatted SQL

~~~sql
--liquibase formatted sql

--changeset database-team:customer-summary-view runOnChange:true dbms:postgresql
CREATE OR REPLACE VIEW v_customer_summary AS
SELECT customer_id, COUNT(*) AS order_count
FROM purchase_order
GROUP BY customer_id;

--rollback DROP VIEW IF EXISTS v_customer_summary;
~~~

This is a PostgreSQL example. The `runOnChange:true` directive belongs to Liquibase metadata; the `CREATE OR REPLACE VIEW` statement is DBMS SQL. If modifying an existing view and needing rollback to the prior definition, the rollback line must be designed to **restore the old source** rather than merely dropping the object. If there is no clear old definition to restore, choose a different versioning approach.

## 5. Two-Layer Comparison Table

| Criterion | runOnChange | Replaceable SQL object / replaceIfExists |
|---|---|---|
| Layer | Liquibase changeset policy | DDL / change type at DBMS object level |
| Question answered | When is an already-run changeset allowed to re-run? | When an object already exists, how does the statement replace its definition? |
| Trigger condition | Checksum changes per Liquibase rules | Replace/alter statement is executed |
| Detects source edits itself? | Yes, via changeset checksum | No; DDL does not track changelog files |
| Executes changeset itself? | No; requires an eligible Liquibase update run | No; requires a runner to execute the statement |
| Guarantees object exists? | No | Depends on DDL/change type and DBMS state |
| Portable across DBMSs? | Policy is general, though checksum/change types vary by version | No; syntax and capabilities depend on DBMS |
| Preserves grants/dependencies? | Does not decide | Depends on DDL and DBMS |
| Rolls back old definition? | Does not automatically store old source | Does not automatically store old source |
| Version control need | Must track source edits | Must track replacement source/DDL and object versions |

**Practical takeaway:** if you need Liquibase to detect source edits and re-run a changeset, use `runOnChange`; if DDL must replace an existing object's definition, use `CREATE OR REPLACE`, `CREATE OR ALTER`, `replaceIfExists`, or the appropriate DBMS mechanism. For frequently updated views/procedures/functions, both layers are usually needed.

## 6. Differences by DBMS

There is no single replaceable SQL statement valid across all DBMSs. The table below is directional; verify exact version, edition, and object type:

| DBMS | Common approach | What to verify |
|---|---|---|
| PostgreSQL | `CREATE OR REPLACE VIEW`, `CREATE OR REPLACE FUNCTION`; procedures have version-specific syntax | Views cannot arbitrarily change existing column types/names; functions have signature/return-type restrictions; dependencies |
| MySQL | `CREATE OR REPLACE VIEW` is supported; stored routines often require drop/create workflows per specific capabilities | Do not assume procedures/functions support `OR REPLACE` like views; permissions, delimiters, and impact on routines |
| SQL Server | Modern versions have `CREATE OR ALTER VIEW/PROCEDURE` | Minimum version, batch syntax; `GO` is a client batch separator, not a standard T-SQL statement |
| Oracle | `CREATE OR REPLACE VIEW/PROCEDURE/FUNCTION/PACKAGE` per object type | Dependent objects may become invalid requiring recompilation; signatures, editions, privileges, and transactional DDL |

### 6.1. PostgreSQL

`CREATE OR REPLACE VIEW` is generally suitable for updating a view definition, but it does not allow arbitrary structural mutations. Changing an existing view column's type or renaming columns incompatibly may be rejected; some changes such as appending new columns at the end may be supported. If a view's contract must change, plan for consumers, create a new versioned view, or perform a transitional migration.

For functions, changing the body while keeping a compatible signature is the typical use case. Changing return types or parameter types may require drop/recreate and checking dependent objects. Functions/procedures may be called by views, triggers, or applications; inspect dependencies before replacing.

### 6.2. MySQL

MySQL supports replace syntax for views, but do not generalize that stored procedures/functions share the same `CREATE OR REPLACE`. For routines, drop-and-recreate may be needed, which can affect `EXECUTE` privileges, metadata, dependencies, or leave a window where the object is absent. Check client `DELIMITER` directives and how Liquibase splits statements; `DELIMITER` is typically a MySQL client command, not a server-executed SQL statement.

### 6.3. SQL Server

Modern SQL Server supports `CREATE OR ALTER` for certain objects like views and procedures. The syntax requires appearing at the start of a batch; `GO` is a batch separator understood by client tools, not a server T-SQL statement. When using Liquibase, configure `splitStatements`, `endDelimiter`, and batch submission properly. Never copy an SSMS script full of `GO` statements straight into `sqlFile` assuming Liquibase processes it identically to SSMS.

### 6.4. Oracle

Oracle provides `CREATE OR REPLACE` DDL across many programmable objects. Replacing a procedure or package can mark dependent objects invalid until dependencies are recompiled or resolved. Check object catalogs, compilation errors, and grants under active privileges. With package specifications/bodies, update order and compatibility between public contract and implementation are critical.

## 7. Keeping Changesets Stable and Managing Source

### 7.1. Preserve Changeset Identity

A `runOnChange` changeset remains the same changeset in history. Do not change `id`, `author`, or casually move the file just to trigger a new run. If you move a file, the `FILENAME` identity can change; evaluate `logicalFilePath` and deployed history.

For SQL objects stored in separate files, paths must remain stable, files must be packaged, and content must be versioned with releases. A file edited on a developer's machine that is missing from the CI/CD artifact will cause environments to diverge.

### 7.2. runOnChange Does Not Detect Drift in the Database

If an administrator manually modifies a view/procedure directly in the database, Liquibase does not automatically read the DBMS definition back into source. The next `update` only evaluates changelog content and checksums; if the checksum has not changed, the changeset may not re-run even though the live object was manually altered.

To detect drift, you need a process comparing live object definitions against released source, or rebuilding databases from changelogs in a verification environment. `runOnChange` does not replace schema drift detection.

### 7.3. Whitespace, Comments, and Checksums

Liquibase has checksum rules that ignore certain whitespace-only or comment-only differences; thus reformatting SQL or adding comments does not necessarily trigger `runOnChange`. This is intentional to avoid re-running objects merely for cosmetic formatting edits. If a real change is needed, alter logical content; do not insert meaningless characters just to try to force a checksum change.

### 7.4. Do Not Use clearCheckSums to Force a Rerun

`clearCheckSums` makes Liquibase clear stored checksums so they are recomputed on the next eligible run; it is not the proper way to release a new view/procedure definition. Running it without control can mask unintended changes across many changesets. For objects managed with `runOnChange`, edit source under review and let Liquibase evaluate checksums per policy.

## 8. Rollback: Replaceable Objects Do Not Automatically Save Old Versions

When `CREATE OR REPLACE VIEW` replaces an old definition, the database normally holds one current object with the new source; it does not automatically keep a full snapshot of prior source for Liquibase to restore.

### 8.1. Why Isn't DROP VIEW the Right Rollback for Every Rerun?

Suppose release 1 creates `v_customer_summary` with definition A, release 2 replaces it with B via `runOnChange`, and release 3 hits an incident and needs to revert to A. If rollback is merely `DROP VIEW v_customer_summary`, the result is that the view disappears—**not** a return to A. If rollback rewrites definition A, that works when reverting from B to A, yet would be wrong when rolling back initial object creation on a database that never had A.

You must define whether the intended rollback is:

1. Dropping an object created for the first time.
2. Restoring the source definition immediately preceding the release.
3. Restoring a known contract version.
4. Performing a forward-fix with a new release rather than rolling back.

### 8.2. Two Versioning Strategies

| Strategy | Approach | Appropriate when |
|---|---|---|
| Mutable definition with `runOnChange` | One changeset manages current source; whenever source changes, Liquibase re-runs it | Object is a frequently updated implementation; team tracks source in Git and has a separate rollback strategy |
| Immutable changesets per release | Every definition change is a new changeset with explicit versioned rollback/forward steps | Per-change auditing, exact rollback, or release-by-release approval is required |

An internal view may use a mutable definition; a procedure affecting payments or regulatory reporting may require immutable release history and clearer rollback guarantees.

### 8.3. Designing Rollback for Replaceable Objects

For replaceable objects, rollback should specify a clear target source definition:

- Keep previous source versions in Git and prepare a reviewed rollback script.
- Use a new release changeset to restore the object to the old contract.
- If rolling back initial object creation, drop the object only when no consumers/dependencies exist and dropping is truly the goal.
- For routines that cannot be replaced in place on the DBMS, plan drop/create and required permissions.

Do not write a rollback assuming it can restore any arbitrary prior version without actually preserving that version. When exact repeatable rollbacks are required, immutable changesets or versioned release artifacts are usually much clearer.

## 9. Dependencies, Grants, and Compatibility

A view or routine may be consumed by many components: other views, functions, procedures, triggers, jobs, Spring Boot applications, BI reports, or operational scripts. Changing the body can keep the same object name yet break its contract: column count, column names/types, nullability, result semantics, exceptions, side effects, execution time, or required permissions.

### 9.1. Implementation-Only vs. Contract Changes

**Implementation-only:** optimizing a query, adding internal predicates without changing published output, or fixing an algorithm while preserving signature/contract. This is a much better fit for `runOnChange` + replace where DBMS supports it.

**Contract change:** renaming view columns, changing return types, parameter ordering, execution privileges, semantics, or side effects. This typically affects consumers and should be managed as a versioned migration with transitional phases and compatibility testing.

### 9.2. Dependency Ordering

If a view calls a function, the function must be created/updated before the view in changelog order. If a routine changes signature, inspect all dependent consumers. Never allow context/label filters to skip a dependency-creating changeset while still running a downstream object-replacement changeset.

On some DBMSs, replacing an object can mark dependent objects invalid or alter metadata; check compilation status and run smoke tests after deployment. Also verify grants: how privileges are retained or changed can differ between `CREATE OR REPLACE`, `CREATE OR ALTER`, and drop/create.

## 10. Pre- and Post-Deployment Verification

### 10.1. Liquibase Workflow

With proper DBMS and changelog configuration:

~~~bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
~~~

For `runOnChange`, set up a test scenario where source **has changed** relative to the stored checksum. If the test database already ran the changeset and source is identical, the preview may contain no replacement SQL—that is expected. Use a database copy in the pre-release state to verify both initial execution and rerun behavior.

### 10.2. Verifying Three States

| Database state | Changeset source | Conceptual expected result |
|---|---|---|
| Object/changelog not yet deployed | Source version A | Runs first time to create object |
| Already deployed version A | Source remains A | Does not rerun if checksum unchanged |
| Already deployed version A | Source moves to B | `runOnChange` allows rerun if checksum differs; DDL must replace object properly |

After real `update`, check:

1. Object exists, with correct owner/schema and valid status.
2. Object definition matches the intended source version.
3. View returns expected schema/columns/results; procedure/function has proper signature and grants.
4. Primary consumers operate normally.
5. `DATABASECHANGELOG` records the changeset and rerun as expected, such as the appropriate `EXECTYPE`.
6. Metrics, locks, execution duration, and compilation errors are within bounds.

### 10.3. Inspecting Live Objects

PostgreSQL example:

~~~sql
SELECT schemaname, viewname, definition
FROM pg_views
WHERE viewname = 'v_customer_summary';

SELECT n.nspname, p.proname, pg_get_functiondef(p.oid)
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE p.proname = 'customer_order_count';
~~~

Catalog names, viewing privileges, and queries vary across DBMSs; do not run PostgreSQL queries on SQL Server/Oracle/MySQL. Compare the deployed definition against the source artifact and run smoke tests on representative data.

## 11. Spring Boot and CI/CD

### 11.1. Object Source Must Travel with the Artifact

Spring Boot can run Liquibase via configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Referenced SQL files must exist inside the JAR/container at the exact path. A file present on a developer's machine but omitted from the artifact can break production. CI must verify packaging and digests of SQL source files, not just YAML.

### 11.2. Pipeline for runOnChange Objects

1. Review the diff of the view/procedure/function source and changeset.
2. Verify contract: columns, types, parameters, grants, dependencies, and side effects.
3. Run `validate`, `status --verbose`, and `update-sql` with exact DBMS/version/contexts/labels.
4. Test both initial deployment and source-change rerun on a test database.
5. Verify object definition, compilation status, grants, and smoke tests.
6. Prepare a rollback/forward-fix and test on a safe database.
7. Publish an immutable artifact and apply migrations via the designated Liquibase runner.
8. Reconcile `DATABASECHANGELOG` and live objects after deployment.

### 11.3. Multiple Replicas

When Spring Boot runs Liquibase on startup, all replicas must share the same artifact, Liquibase version, extensions, configuration, and database. `DATABASECHANGELOGLOCK` serializes runners sharing the lock table, but it does not resolve cases where one replica uses new source while another uses old source or a different context. For critical objects, a dedicated migration job prior to application rollout offers clearer ordering and approval control.

## 12. Common Errors and Remediation

| Symptom | Possible cause | Remediation |
|---|---|---|
| Checksum mismatch after editing view/procedure | Changeset does not enable `runOnChange` or edit is disallowed | Identify released changeset; add new changeset or intentionally adopt `runOnChange` |
| `runOnChange` reruns but reports object already exists | SQL uses plain `CREATE` without proper replace/alter | Use supported `replaceIfExists` or native DBMS replace DDL |
| Source changed but did not rerun | Checksum unchanged due to whitespace/comment-only edit or referenced file not updated | Inspect checksum, source path, artifact, and contents |
| `replaceIfExists` does not generate expected SQL | Unsupported by change type/version/DBMS or misplaced property | Check version docs and `update-sql` output |
| PostgreSQL rejects replacing view | Column/type change incompatible with existing view | Create a new versioned view or phased contract migration |
| SQL Server batch/`GO` error | SQL script uses client batch separator incompatible with runner | Configure `endDelimiter`/`splitStatements` per Liquibase and DBMS |
| MySQL routine interrupted during deploy | Unplanned drop/create permissions or failure between steps | Check DDL, grants, backup source, and outage window |
| Object invalid after replacement | Dependency or compilation error | Check catalog, compilation errors, and changeset ordering |
| Rollback only drops object | Rollback uses `dropView`/`dropProcedure` instead of old source | Restore prior version definition or forward-fix |
| History has one row despite multiple object edits | `runOnChange` keeps one changeset identity, not every source version | Use Git/tags/artifacts; if per-release audit is needed, use immutable changesets |
| Works locally but production misses SQL file | Resource not packaged or path depends on working directory | Check JAR/container and `relativeToChangelogFile` |

Never use `clearCheckSums`, change `id`, or manually edit `DATABASECHANGELOG` to hide an unreviewed change. Determine which source was released, the live object state, and history state before fixing.

## 13. Choosing a Strategy by Object Type

| Object / scenario | Strategy often considered | Reason |
|---|---|---|
| Internal view whose definition changes frequently with stable contract | `runOnChange` + `createView`/`replaceIfExists` if supported | Easy to redeploy source changes via checksum |
| Stored procedure with changing body and stable signature | `runOnChange` + DBMS-appropriate replace/alter DDL | Maintains one current source and controlled reruns |
| Function with changing return type/signature | New changeset or versioned function | May not be replaceable in place; requires migrating consumers |
| Public view shared across multiple applications | Immutable changesets/versioned view or contract rollout | Requires auditing and backward compatibility |
| Trigger with critical side effects | Carefully review dependencies, transactions, behavior; consider immutable changesets | Changes can affect every write operation |
| DBMS-specific object | Native SQL with `dbms` filter and dedicated tests | Non-portable DDL |
| Strict per-release rollback required | New changeset per version with explicit rollback source | History does not depend on a single mutable source |

## 14. Pre-Merge Checklist

- [ ] Determined whether this is an implementation-only change or a public contract change.
- [ ] Understood that `runOnChange` is a checksum-based rerun policy, not an object-replacement syntax.
- [ ] Verified whether the change type supports `replaceIfExists` on the real version/DBMS or requires native SQL.
- [ ] DDL uses the right `CREATE OR REPLACE`, `CREATE OR ALTER`, or drop/create syntax for the DBMS.
- [ ] Kept `id`, `author`, file identity, and `logicalFilePath` stable.
- [ ] SQL source and changelogs are versioned and packaged in the artifact.
- [ ] Checked checksum differences; did not rely on whitespace/comment edits to trigger reruns.
- [ ] Reviewed dependencies, grants, owner, signature, return type, view columns, and consumers.
- [ ] `validate`, `status --verbose`, `update-sql`, and rerun tests passed on a test database.
- [ ] Verified live object definition and smoke tests after real update.
- [ ] Rollback restores the exact prior version or has an approved forward-fix; did not confuse `DROP` with restore.
- [ ] Chose mutable `runOnChange` vs. immutable changesets based on audit/rollback needs.
- [ ] CI/CD and Spring Boot use identical Liquibase version, DBMS, artifact, properties, and filters.
- [ ] Did not edit deployed changesets outside agreed policy, nor manually edit metadata to bypass checksums.

**Conclusion:** `runOnChange` and replaceable SQL objects address two separate layers. Liquibase uses checksums to decide **whether to re-run a changeset**; the DBMS and change type decide **how to replace an existing object's definition**. Combining them properly helps manage views, functions, and procedures that evolve with source, while still accounting for DBMS capabilities, dependencies, grants, checksums, history, rollbacks, and version control. For objects with critical contracts or strict audit/rollback needs, release-immutable changesets may fit better than a mutable source. This brings SQL object management into the verifiable workflow of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`.
