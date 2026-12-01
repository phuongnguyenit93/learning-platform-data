# Reading Missing, Unexpected, and Changed Object Results

## 1. Purpose of Reading Schema Diff Results

When taking over a legacy database, standardizing environments, or checking for drift across releases, the team needs to know how closely two databases align structurally. Liquibase provides the **diff** command to compare a *reference* database against a *target* database, then report objects identified as missing, unexpected, or changed.

Diff results are very useful, yet easy to misread if the comparison direction is not explicitly established. A "missing" object does not mean it vanished from every database; it means the object exists in reference but was not found in target under the current scope and comparison rules. Similarly, "unexpected" indicates an object exists in target but not in reference. If you swap the two databases, those two categories switch roles.

This lesson belongs to the **Schema Diff** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Accurately reading missing/unexpected/changed results helps the team distinguish real drift, intentional differences, and tool limitations before creating or applying changesets.

After this lesson, you will be able to:

1. Identify reference, target, and the interpretation direction of a diff report accurately.
2. Distinguish missing, unexpected, and changed objects; understand examples at the table, column, index, constraint, and view levels.
3. Classify differences as real drift, environment-specific differences, externally managed differences, or artifacts of scope/privileges.
4. Read detailed definitions and evaluate dependencies rather than looking solely at object names.
5. Treat a diff changelog as a draft proposal requiring review, not an automatic command to alter a database.
6. Verify findings against catalogs, DDL, changelogs, and testing on the actual DBMS.

## 2. Reference and Target: Establish Comparison Direction First

Liquibase diff requires two sides:

- **Reference database:** the side used as the baseline standard. This may be a verified source database, a standard environment, or a schema state the team wants target to reach.
- **Target database:** the side under inspection. This is the database for which the team wants to understand what is missing, extra, or different relative to reference.

Example:

~~~text
Reference: approved staging
Target:    production under inspection

Missing    = in staging, not found in production
Unexpected = in production, not found in staging
Changed    = in both, but definitions differ
~~~

Suppose:

- Reference has table <code>orders</code>, column <code>status_code</code>, and index <code>idx_orders_status</code>.
- Target has table <code>orders</code>, lacks <code>status_code</code>, and has an extra table <code>orders_archive</code>.
- Both have column <code>orders.amount</code>, but with different precision.

Interpreted in the direction above:

| Result | Example | Meaning |
|---|---|---|
| Missing | <code>orders.status_code</code> or index present in reference but absent in target | Target lacks an expected object |
| Unexpected | <code>orders_archive</code> only in target | Target has an object outside reference |
| Changed | <code>orders.amount</code> in both with differing definitions | Check which field differs and whether it is intentional |

If target and reference are swapped, table <code>orders_archive</code> becomes missing in the new direction, while columns/indexes only in the old reference become unexpected. **Report section labels do not declare which side is right**; that is determined by reference/target roles and the goal of the comparison.

### 2.1. Reference Is Not Necessarily Production

Reference can be:

- A database approved as the standard.
- A release-ready environment, provided its state has been verified.
- A fresh database built from a baseline changelog.
- A snapshot or other reference source supported by the tool in an appropriate configuration.

Do not pick a reference merely because it is newer or has more objects. If staging has unreviewed manual changes, using staging as the standard can turn drift into the "desired design." Establish the authoritative source before running diff.

### 2.2. Diff Does Not Decide Which Database Is Right

Liquibase reports differences between the two supplied states. The tool does not know that an archive table is valid under a retention policy, or that an index in production was added by a DBA to handle traffic. The team must classify each difference's meaning based on architecture, business needs, and deployment history.

A report with many missing items does not mean target is definitely wrong. Target might be an intentionally minimal environment. Conversely, a "no differences" report does not prove two systems are completely equivalent in every respect.

## 3. The Three Core Result Groups

### 3.1. Missing Objects — Objects Absent in Target

An object is reported missing when Liquibase identifies it in reference but finds no corresponding object in target, given the current scope and snapshot capability.

Examples:

- Reference has table <code>customer_address</code>; target does not.
- Reference has column <code>orders.status_code</code>; target lacks that column.
- Reference has foreign key <code>fk_order_customer</code>; target has no matching constraint.
- Reference has view <code>v_monthly_revenue</code>; target lacks the view.

Possible causes:

1. Migration has not yet been executed on target.
2. Changeset was skipped by a DBMS/context/label filter.
3. Target has the schema, but comparison configuration excluded that schema from scope.
4. Object exists under a different name or casing due to identifier rules.
5. Snapshot failed to read the object due to missing privileges or unsupported object type.
6. Object was manually dropped or a prior deployment failed partway through.

Never immediately write a changeset to add an object solely based on the word "missing." First confirm target actually needs the object and has all required dependencies.

### 3.2. Unexpected Objects — Extra Objects in Target

An object is reported unexpected when Liquibase finds it in target but finds no matching object in reference.

Examples:

- Target has table <code>debug_event</code> absent from reference.
- Target has index <code>idx_orders_created_tmp</code> created manually during a performance investigation.
- Target has a view or trigger not yet captured in the changelog.
- Target has its own sequence absent from reference.

Unexpected can represent:

- Drift from manual operations or scripts run outside Liquibase.
- Environment-specific objects, such as platform-created audit/extension tables.
- Temporary objects left over from a deployment.
- Objects managed by a DBA or another system.
- Result of choosing the wrong schema/reference or filter.

**Unexpected does not mean "should be dropped."** A target-only table may hold valid data, an index may serve production queries, or a role/object may belong to the platform. Drop only after confirming owner, dependencies, retention, and data preservation.

### 3.3. Changed Objects — Objects in Both with Differing Definitions

An object is reported changed when Liquibase matches the corresponding object on both sides but detects differences in attributes supported by snapshot/diff.

Examples:

- Column <code>orders.amount</code> is <code>DECIMAL(12,2)</code> in reference and <code>DECIMAL(10,2)</code> in target.
- Column <code>orders.created_at</code> is nullable in target but NOT NULL in reference.
- Same-named index has different column order or uniqueness property.
- Same-named view has different SQL definition.
- Same-named constraint has different expression or participating columns.

Changed items must be read in detail. Matching object names do not prove definitions are equivalent; a small difference in precision, collation, predicate, or validation state can impact data and queries.

Not every difference is surfaced by every Liquibase version under a "Changed Objects" section in the same way. Some object types/attributes may be categorized, normalized, or skipped depending on snapshot generator and DBMS. Inspect detailed output and documentation for the exact version in use.

## 4. Reading a Diff Report from Top to Bottom

Diff output typically includes info about both databases, counts of compared objects, and differences grouped by category. Exact formatting varies by version and CLI invocation, but a reading order can follow:

1. **Connection info:** do reference/target point to the right server, database, DBMS, and schema?
2. **Comparison scope:** which schemas/objects are included, and what filters are active?
3. **Summary of compared objects:** did Liquibase detect the expected object types?
4. **Missing:** what is target missing compared to reference?
5. **Unexpected:** what extra items does target have?
6. **Changed:** which attributes differ on matching objects?
7. **Warnings/errors:** are there unsupported objects, unreadable metadata, or uncomparable items?

Abbreviated **illustrative output example**:

~~~text
Reference Database: baseline_db
Target Database:    production_db

Compared Objects:
  Tables:  18
  Columns: 142
  Indexes: 27
  Views:   4

Missing Objects:
  Column: orders.status_code
  Index:  idx_orders_status

Unexpected Objects:
  Table:  debug_event
  Index:  idx_orders_created_tmp

Changed Objects:
  Column: orders.amount
    reference: DECIMAL(12,2), NOT NULL
    target:    DECIMAL(10,2), NULL
~~~

In this example, baseline is reference and production is target. Thus production lacks an expected column/index, has an extra table/index, and `amount` differs in both precision and nullability. You cannot yet conclude you should add, drop, or alter immediately: inspect migration history, the purpose of target-only objects, and existing data.

### 4.1. Checking the "Compared Objects" Section

If the team expects to compare 10 schemas yet output shows only one schema, missing/unexpected results are unreliable. Check:

- URLs and database names.
- Default schema/catalog on each side.
- Schema include/exclude settings.
- Case folding and quoting.
- Metadata read accounts.
- DBMS/version and snapshot capabilities.

A suspiciously short or "no differences" report can signal narrowed scope or insufficient privileges rather than synchronized databases.

### 4.2. Reading Warnings and Uncomparable Objects

Certain specialized objects, metadata, or attributes lacking full support may not appear as normal differences. If the tool warns that an object cannot be snapshotted or skips an object type, document the unverified scope and supplement with DDL/catalog inspection.

Never treat an object's absence from Missing, Unexpected, or Changed as proof that it is identical. It may never have entered the comparison.

## 5. Analyzing Missing Items by Object Type

### 5.1. Missing Table or Column

If reference has a table/column that target lacks, check:

- Does the table/column belong in the target environment by design?
- Has the changeset creating it already executed? Was it filtered by context/label/DBMS?
- Does target have an equivalent object under a different name?
- Do applications or views depend on it?
- Does data require backfilling before adding NOT NULL or constraints?
- Will the DDL adding the object lock/rewrite a large table?

For example, adding a nullable column is usually lower risk than adding a NOT NULL column with a default on a large table, though actual behavior depends on DBMS/version. Do not jump straight from a missing column report to writing a production <code>addColumn</code>.

### 5.2. Missing Constraint

If target lacks a primary key, unique, foreign key, or check constraint:

- Check existing data for duplicates/orphans/invalid values.
- Confirm target columns and keys have matching types and order.
- Check whether constraint status is enabled/validated.
- Check whether supporting indexes are needed and the impact of creating the constraint on a large table.
- Determine ON DELETE/ON UPDATE behavior and application impact.

For example, a missing FK in target does not always mean a migration was skipped. One DBMS might not support the same syntax, or the constraint may reside in another schema. Verify the catalog.

### 5.3. Missing Index

A missing index can slow queries or increase parent/child table operation costs. Before adding:

- Check if an index with the same function exists under a different name.
- Compare column order, uniqueness, expressions, predicates, and included columns.
- Inspect query plans and real workloads.
- Evaluate online/concurrent index creation per DBMS/version.
- Confirm an index with the same name does not already exist in another schema or in an invalid state.

Do not create duplicate indexes just to make diff "green"; redundant indexes raise write and storage overhead.

### 5.4. Missing View, Sequence, Trigger, and Function

A missing view may entail missing functions or privileges; a missing sequence can break ID inserts; a missing trigger can lose audit trails or update logic. Trace the dependency graph and creation order rather than blindly appending missing objects at the end.

If an object uses platform-specific syntax, you may need DBMS-specific SQL/SQL files and dedicated rollbacks. Check original definitions, owners, grants, security modes, and dependent objects.

## 6. Analyzing Unexpected Items: Keep, Manage, or Remove?

Unexpected items easily lead to destructive actions if read as "extra means drop." Classify first:

| Unexpected Category | Example | Typical Decision Needed |
|---|---|---|
| Unapproved drift | DBA manually added a column without a ticket | Verify purpose, bring into changelog or revert via process |
| Environment-specific object | Production-only audit table | Record exception and scope; do not drop just because reference lacks it |
| Platform-managed object | Extension, role, or metadata created by managed DB | Identify owner and provisioning mechanism |
| Temporary/expired object | Staging table left behind after import | Check retention, data, and dependencies before dropping |
| Renamed object | Old table remains in target while reference uses new name | Determine if this was a rename or two independent objects |
| Out-of-scope object | Schema belonging to another service | Adjust scope/reference if architecturally sound |

### 6.1. Do Not Drop Unexpected Items Automatically

Suppose target has table <code>debug_event</code> with several million rows. Diff reports it as unexpected because reference lacks it. If you run diff changelog and apply it to target, the tool may propose a drop operation to align target with reference, depending on object and generated content. That could wipe production data.

Before dropping:

1. Identify the object owner and actual consumers.
2. Find dependent applications, jobs, reports, triggers, or consumers.
3. Check data, retention, and audit requirements.
4. Determine whether the object is managed by another tool.
5. Prepare an archive/backup plan and retention period.
6. Author a dedicated drop changeset with preconditions, rollback/restore plan, and approval.

If the object is architecturally valid, add it to the appropriate reference or adjust comparison scope instead of dropping it to match a baseline that does not represent target.

### 6.2. An Unexpected Index May Still Be Necessary

A production-only index may have been added by a DBA to handle a new query while the changelog has not yet caught up. Dropping the index just to clear an unexpected entry could spike p99 latency. Compare definitions, workloads, and execution plans; if the index is accepted long term, document its origin and manage it via a reviewed changeset.

## 7. Analyzing Changed Items by Attribute

### 7.1. Column: Type, Nullability, Default

Examples:

| Attribute | Reference | Target | Question to Answer |
|---|---|---|---|
| Type | <code>DECIMAL(12,2)</code> | <code>DECIMAL(10,2)</code> | Do current values exceed target precision? |
| Nullability | NOT NULL | NULL | Are there NULL rows? Does the app rely on allowing NULL? |
| Default | <code>0</code> | No default | Will INSERTs from older app versions behave differently? |
| Length | <code>VARCHAR(120)</code> | <code>VARCHAR(80)</code> | Does existing data exceed the new limit? |
| Collation | Case-sensitive | Case-insensitive | Will unique checks or lookups change results? |
| Time type | Timestamp with time zone | Timestamp without time zone | Do historical timestamps need conversion? |

Before narrowing a type, query value distributions and test on a data copy. Before adding NOT NULL, count NULLs and ensure active writers cannot insert new NULLs. Before changing a default, audit INSERT paths that omit the column.

### 7.2. Index: Same Name Does Not Mean Same Definition

When an index is reported changed, compare:

- Unique vs. non-unique.
- Column list and order.
- Expression/function index.
- Predicate/partial index.
- Included/covering columns.
- Access method, operator class, collation, or tablespace if supported by DBMS.
- Valid/usable status.

Two indexes with the same name and columns where one is unique completely change data validity enforcement. Never drop/recreate based solely on name.

### 7.3. Constraint: Expression and Status

For FK, compare child table/columns, parent table/columns, composite column order, and ON DELETE/ON UPDATE. For CHECK, compare the expression and NULL semantics. For unique, compare column sets and collation. Verify whether the constraint is enabled/validated or merely declared without checking legacy rows.

A constraint that exists but is unvalidated protects new writes on some DBMSs without proving historical data is valid. Diff results and catalog state must be read together.

### 7.4. View/Function/Procedure: Definition Body

Differences in a view or function may be:

- Changed calculation expressions.
- Changed joins/filters or referenced schemas.
- Changed execution privileges or security mode.
- Changed language, volatility, or signature.
- Differences from DBMS syntax normalization when storing metadata.

Do not assume a minor text diff is definitely a business logic change; nor assume matching names mean equivalence. Read normalized DDL and test query results against representative data.

## 8. Distinguishing Real Drift from Environment-Specific Differences

Not every environment must share an identical schema for every object. Valid intentional differences can exist:

- Production has indexes serving specific workloads.
- Test has sample data tables or test-only extensions.
- Each tenant has isolated schemas and objects.
- Managed databases contain provider-created system objects.
- An environment does not have a feature enabled yet, so related objects are absent.

To avoid missing real drift, document **valid difference rules** per environment.

| Question | If "Yes" | How to Handle |
|---|---|---|
| Is the object outside managed scope? | Likely a valid difference | Document scope/filters and owner |
| Is the object managed by platform/DBA? | Not necessarily part of app changelog | Identify provisioning source and check privileges |
| Does the object differ only due to DBMS? | May require separate changeset branches | Compare per engine and test each branch |
| Is the difference approved for workload? | May be retained | Record ticket/owner, update docs and matching baseline |
| Nobody knows when the object was created? | Likely uncontrolled drift | Investigate audit/logs; do not drop hastily |

### 8.1. Scopes Must Be Equivalent

Before comparing, ensure both sides use equivalent scope:

- Same set of business schemas, or explicit schema mapping.
- Same default schema/catalog rules.
- Same handling of case sensitivity and quoted identifiers.
- Same include/exclude filters for object types.
- Metadata read accounts have equivalent privileges.
- DBMS/versions are recorded.

If reference compares schema <code>sales</code> while target uses <code>sales_prod</code>, configure mapping or establish the right comparison method. Never rename objects just to clear missing/unexpected items when the true difference is schema naming.

### 8.2. Watch System Objects and Extension-Created Objects

Managed databases or extensions can create objects not owned by the application. Including all of them in the app baseline may make changesets depend on privileges or features unavailable elsewhere. Excluding them from scope requires ensuring no business objects in the same schema are inadvertently omitted.

Include/exclude decisions should be saved as reviewable rules rather than tweaking filters ad hoc until the report "looks clean."

## 9. What Schema Diff Does Not Prove

Schema diff primarily compares **object definitions that Liquibase can snapshot**. Do not use it as complete proof of:

1. **Data contents:** two tables with identical structures do not guarantee identical rows or business values.
2. **Business correctness:** identical <code>VARCHAR</code> types do not prove status code sets share the same semantics.
3. **Performance:** an existing index does not prove good query plans, fresh statistics, or SLO latency.
4. **Full effective privileges:** an object may exist while the application user lacks permissions or is blocked by a policy.
5. **Validity of all constraints:** enabled/validated states may require separate DBMS checks.
6. **External database dependencies:** code, jobs, BI, queue consumers, or scripts may reference objects.
7. **Application compatibility:** identical schemas can still behave differently due to data or configuration differences.
8. **Rollback capability:** a diff report does not supply a data recovery plan.

In particular, **never use schema diff results to conclude two databases have identical data**. When data verification is needed, use a dedicated reconciliation process with business keys, data checksums, or appropriate statistics; that scope carries its own security and performance requirements.

## 10. Using `diff` and `diff-changelog` for Their Intended Purpose

### 10.1. `diff`: Observation and Analysis

The <code>diff</code> command produces a difference report between reference and target. It serves investigation, review, and decision-making. Running diff by itself does not mean Liquibase altered the target schema.

Reference CLI example:

~~~bash
liquibase \
  --reference-url=jdbc:postgresql://reference-host:5432/app \
  --url=jdbc:postgresql://target-host:5432/app \
  diff
~~~

How URLs, credentials, schemas, and other options are passed depends on version/configuration. In real environments, never place passwords directly in shell history or logs; use organization-approved secrets mechanisms.

### 10.2. `diff-changelog`: Generating a Proposed Change Draft

<code>diff-changelog</code> can generate a changelog containing changes needed to bring target closer to reference, within the objects and operations Liquibase supports.

Example:

~~~bash
liquibase \
  --reference-url=jdbc:postgresql://reference-host:5432/app \
  --url=jdbc:postgresql://target-host:5432/app \
  diff-changelog \
  --changelog-file=generated-diff.yaml
~~~

This illustrates modern CLI syntax; check your project version's help output. The generated file is only a **draft requiring review**. Do not send it straight into a production pipeline just because file generation succeeded.

### 10.3. Direction of `diff-changelog`

When reference is the desired state and target is the database needing changes, `diff-changelog` aims to generate changes moving target toward reference. Therefore:

- Objects missing in target may produce object creation changes.
- Objects unexpected in target may produce object drop changes, if supported by object type and generator.
- Changed objects may produce definition modification changes, if expressible by a change type/SQL.

Not every difference converts automatically into a complete changeset. Some objects may be unsupported, lack rollback generation, require custom SQL, or need data handling beforehand. A generated changelog also does not understand the business purpose of unexpected objects.

### 10.4. Checklist for Reviewing a Generated Changelog

- [ ] Are reference and target pointed in the right direction?
- [ ] Are database, schema, DBMS, and version accurate?
- [ ] Are object-creating changesets ordered properly by dependencies?
- [ ] Are there operations dropping data or target-only objects?
- [ ] Could datatype/precision/default/nullability changes cause data loss?
- [ ] Is SQL missing for triggers, functions, grants, or specialized objects?
- [ ] Are there duplicate or overly long constraint/index names?
- [ ] Can rollbacks restore prior data/definitions?
- [ ] Do preconditions protect state and prevent running in the wrong environment?
- [ ] Have changesets been tested on both an empty database and a database resembling target's state?

## 11. Reading Diff in Dependency Order

Do not process missing/changed lines independently. Objects commonly have dependency relationships:

~~~text
Schema / type / sequence
          |
          v
        Table
       /  |  \
      v   v   v
   Column PK/UK Index
             |
             v
        Foreign key
             |
             v
       View / Trigger
             |
             v
      Function / Grant
~~~

This is a simplified diagram; real dependencies can be complex and cyclic. For example:

- A missing table can entail missing columns, indexes, FKs, and views.
- A changed type in a parent table can break dependent FKs or functions.
- An unexpected column may be referenced by a trigger or view.
- A changed view may just be SQL formatting differences, or it may change business filtering.

Group diff items by **root object and dependencies**, then build a migration plan in order. Processing alphabetically or in report appearance order can run changesets before prerequisite objects exist.

### 11.1. Dependency Example When a Column Is Missing

Reference has:

- <code>customer.id</code> as primary key.
- <code>orders.customer_id</code> with foreign key to <code>customer.id</code>.
- An index on <code>orders.customer_id</code>.

Target lacks column <code>orders.customer_id</code> and its corresponding FK/index. The plan cannot start by creating the FK or index. You need to:

1. Determine the column to add, its datatype, and nullability.
2. Add the column using a data-compatible strategy.
3. Backfill/map data if needed.
4. Detect orphan records.
5. Create the appropriate index.
6. Add the FK once data and parent keys satisfy requirements.

A diff reporting three missing objects may reflect **one root change** not yet applied. Handling by dependency avoids creating duplicate or unnecessary changesets.

## 12. Comparing Datatype Changes with Data-Loss Risk

When diff reports a changed column, classify risk level:

| Change | Risk to Check |
|---|---|
| <code>VARCHAR(80)</code> → <code>VARCHAR(120)</code> | Usually widening, though check charset/indexes/DBMS |
| <code>VARCHAR(120)</code> → <code>VARCHAR(80)</code> | Longer values may error or truncate |
| <code>DECIMAL(10,2)</code> → <code>DECIMAL(12,2)</code> | Expands range, still inspect DBMS/DDL behavior |
| <code>DECIMAL(12,4)</code> → <code>DECIMAL(10,2)</code> | May overflow or lose fractional digits |
| NULL → NOT NULL | Must resolve NULL rows and active writers |
| NOT NULL → NULL | Changes data contract; app may need to handle NULLs |
| Timestamp without time zone → with time zone | Must establish source time zone and conversion |
| Collation A → B | Comparisons, uniqueness, and ORDER BY results may change |
| Integer → text | Data mapping and formatting may be irreversible |

Example check before narrowing a decimal:

~~~sql
SELECT
    MAX(ABS(amount)) AS max_abs_amount,
    COUNT(*) AS total_rows
FROM orders;
~~~

This query alone is insufficient to prove scale can shrink safely; inspect actual decimal digits and target precision. For timezone/collation changes, test boundary data and application queries. Never blindly accept generated <code>modifyDataType</code> without assessing impact.

## 13. Reconciling Diff with Changelog and Deployment History

Diff compares object state readable by snapshot. <code>DATABASECHANGELOG</code> records changesets Liquibase executed or synced. The two sources answer different questions:

- **Diff:** how does physical structure currently differ from reference?
- **DATABASECHANGELOG:** which changesets does Liquibase believe were applied, with what identifiers and checksums?

A changeset may be recorded as executed while the object was manually dropped by a DBA; history and physical state then diverge. Conversely, an object may have been created manually with no matching changeset; diff sees the object while history records no origin.

### 13.1. Four Situations to Distinguish

| Changeset History | Diff Object | Possible Interpretation |
|---|---|---|
| Executed | Matches reference | State appears consistent; still inspect out-of-scope objects |
| Executed | Missing/changed | Post-deployment drift, manual edit, partial failure, or snapshot difference |
| Not executed | Missing | Migration may still be pending; check filters and dependencies |
| Not executed | Object already exists | Manually created, unsynced baseline, or change from another tool |

Do not directly edit <code>DATABASECHANGELOG</code> to make diff "show no differences." Investigate root cause, verify the object, and follow a controlled baseline/sync or corrective changeset workflow.

### 13.2. Checksums Do Not Prove Current Schema

Checksums help Liquibase detect edits to changeset contents within its mechanism. Checksums do not prove that:

- Objects still exist after the changeset ran.
- Manual DDL has not altered the object.
- All object attributes were snapshotted and compared.
- Data values match.
- Reference and target share identical behavior.

Therefore, when diff and history conflict, use the actual catalog/DDL and deployment logs to explain why. Never clear checksums or edit historical changesets just to silence warnings.

## 14. Step-by-Step Process for Handling Diff Results

### Step 1 — Lock Down Goal and Comparison Direction

Explicitly state: "Reference is standard state X; target is database Y under inspection." Record databases, schemas, DBMS/versions, and execution time.

### Step 2 — Confirm Scope and Privileges

Compare identical schema/object scope; verify default schemas, case sensitivity, include/exclude filters, and metadata read rights. If scope is incomplete, stop before drawing conclusions.

### Step 3 — Read Overview and Warnings

Inspect counts of compared objects, supported object types, snapshot errors, and warnings. Confirm the report truly covers the architectural slice you intend to manage.

### Step 4 — Classify Every Difference

For each missing/unexpected/changed item, document:

- Exact object and definition.
- Reference value and target value.
- Assumed cause.
- Owner and dependencies.
- Risk level across data, locks, security, and application compatibility.
- Decision: add, modify, keep, drop, exclude, or investigate further.

### Step 5 — Group by Dependency

Separate root differences from cascading differences. Determine creation/alteration/drop sequence, especially across types, tables, keys, indexes, FKs, views, triggers, and functions.

### Step 6 — Examine `diff-changelog`

Generate a draft only after aligning on goal and direction. Read every change, adding preconditions, platform-specific SQL, and needed rollbacks. Remove unapproved operations.

### Step 7 — Test on an Appropriate Database

Test against the exact DBMS/version and representative data. Check before/after state, SQL preview, data, locks, rollbacks, and application behavior.

### Step 8 — Approve and Deploy

Use the reviewed artifact, fixed filters/parameters, and verified connections; run a coordinated migration path. After deployment, re-run diff and verify remaining exceptions.

### Step 9 — Archive Evidence

Store the diff report, Liquibase version, scope config, reference/target identities, per-difference decisions, generated changesets, and verification outcomes. Never record passwords/secrets in artifacts or logs.

## 15. Decision Classification Matrix

A sample matrix so reviewers do not act mechanically based on section labels:

| Diff Result | Verification Question | Possible Decision |
|---|---|---|
| Missing table/column | Truly needed in target? Any dependencies/data migration? | Add via changeset or record environment does not need it |
| Missing constraint | Any violating data? Valid target key? | Clean data then enforce, or investigate design |
| Missing index | Does workload need it? Equivalent index present? | Create with DBMS-appropriate technique or keep exception |
| Unexpected table | Any owner/data/dependent jobs? | Keep and manage, archive, or drop after approval |
| Unexpected index | Serving performance? Duplicate of another index? | Keep, adopt into changelog, or remove safely |
| Changed column type | Data loss or semantics change? | Phased migration, keep as-is, or update reference |
| Changed nullability/default | Old writers compatible? Current data state? | Backfill, update app, then enforce |
| Changed view/function | Output logic or privileges changed? | Review SQL, test output and rollback definition |
| Changed object due only to DBMS | Intentional engine/version difference? | Split branch or document comparison adjustment |
| No differences but suspect scope | Were all schemas/objects read? | Do not conclude yet; expand permissions/scope and re-check |

## 16. Sample Analysis of a Composite Report

Suppose a report shows:

~~~text
Missing:
  Column: customer_order.external_ref
  Foreign Key: fk_order_customer

Unexpected:
  Table: import_staging

Changed:
  Column: customer_order.amount
    Reference: DECIMAL(14,2) NOT NULL
    Target:    DECIMAL(12,2) NULL
  Index: idx_order_created
    Reference: (created_at, id)
    Target:    (id, created_at)
~~~

A responsible analysis:

1. **external_ref missing:** ask whether the target application needs the new column, how data will be backfilled, and whether the column should initially be nullable.
2. **FK missing:** inspect parent table, unique/PK key, orphan records, schema, and delete/update behavior before creating.
3. **import_staging unexpected:** verify whether it is a staging table created by an import job, holds data to retain, and whether the job is still active. Do not auto-drop.
4. **amount changed:** check max values, decimal places, NULLs, currency units, and writers. Moving from DECIMAL(12,2) to DECIMAL(14,2) widens range, while NOT NULL requires separate handling.
5. **index order changed:** column order affects query plans; inspect real queries and explain plans. Do not recreate just to match reference column order if target's index serves active workloads.

The final outcome may be a multi-changeset plan, an intentional exception, and a reference update under review. The goal is a managed, application-aligned schema—not forcing every diff line to zero at all costs.

## 17. Common Mistakes When Reading Diff

| Mistake | Consequence | Fix |
|---|---|---|
| Swapping reference and target mentally | Adding/dropping wrong objects | Write down comparison direction before reading missing/unexpected |
| Treating missing as always an error | Adding objects unnecessary in that environment | Check architecture and scope |
| Treating unexpected as must-drop | Data loss or broken workloads | Verify owner/dependencies/retention |
| Looking only at object names | Missing type, precision, predicate, or constraint differences | Read attribute details |
| Trusting a zero-diff report blindly | Missing out-of-scope or unsupported objects | Check Compared Objects, privileges, and warnings |
| Using an unapproved reference | Turning drift into standard | Choose authoritative source and record decision |
| Applying generated diff-changelog immediately | May drop data or break dependency order | Review every changeset and test |
| Ignoring case/schema | Object exists yet reported missing | Verify identifiers, schema mapping, and default schema |
| Ignoring DBMS/version | Engine differences misinterpreted as drift | Compare per engine/version, branch when needed |
| Confusing schema diff with data diff | Concluding data matches on both sides | Reconcile data separately |
| Confusing DATABASECHANGELOG with physical state | Missing post-migration drift | Read history alongside catalog and diff |
| Editing checksums or history to silence reports | History loses trustworthiness | Investigate and write corrective changeset |
| Dropping target-only index without checking query plan | Production performance degradation | Evaluate workload and owner |
| Ignoring dependencies | Creating objects in wrong order | Build dependency graph and group changesets |

## 18. Checklist Before Accepting Schema Diff Results

- [ ] Reference and target are explicitly recorded in the right comparison direction.
- [ ] Correct host/database/DBMS/version and snapshot timestamp.
- [ ] Equivalent schema/catalog scope and include/exclude filters.
- [ ] Account has sufficient metadata read privileges; missing permissions not mistaken for missing objects.
- [ ] Reviewed compared-objects summary and all warnings/unsupported types.
- [ ] Missing items verified as actually needed in target.
- [ ] Unexpected items have clear owner, dependencies, data status, and keep/drop decision.
- [ ] Changed items read in detail for type, nullability, default, precision, collation, constraints, indexes, and definitions.
- [ ] Differences classified into real drift, environment differences, or tool limits.
- [ ] Checked dependency order and impact on apps/jobs.
- [ ] Diff not treated as a data-content comparison.
- [ ] Generated diff-changelog reviewed, especially drop/modify changes.
- [ ] Rollback and data recovery feasibility reviewed.
- [ ] Tested on matching DBMS/version and representative data.
- [ ] Post-deployment diff/metadata verification performed and report archived with decisions.

## 19. Takeaways

When reading Liquibase diff results, start with the question: **what is reference and what is target?** Missing means present in reference and absent in target; unexpected means present in target and absent in reference; changed means both sides have a matching object whose detectable attributes differ. These categories only describe differences—they do not decide whether to add, alter, or drop.

A reliable workflow is **confirm direction and scope → read summary → analyze each object → classify drift and exceptions → check dependencies/data → review diff-changelog → test → deploy under control → re-verify**. Diff, snapshots, and changeset history should be read together, yet none replaces actual catalogs, data checks, application testing, or owner sign-off. This discipline keeps schemas consistent and migration history traceable across Liquibase, Spring Boot, and CI/CD workflows.
