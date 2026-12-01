# Creating a Migration Draft from diff-changelog

As an application evolves, schemas in the reference database and the deployment database can diverge. The development team added tables, columns, indexes, or constraints in the reference environment; the target environment is still on an older version. Instead of rewriting all changes by hand, Liquibase can **compare two databases and generate a draft changelog** from the differences it detects.

The **diff-changelog** command is used for this purpose. You must establish the right comparison direction: the **reference database is the desired schema state**, while the **target database is the database to be updated**. The generated changelog describes changes to bring target closer to reference. Swapping the two endpoints can produce a reversed draft and lead to dangerous changes.

This lesson belongs to the **Schema Diff** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on the workflow for creating a migration draft from `diff-changelog`, preparing both databases, reading comparison output, reviewing generated SQL, filtering out-of-scope differences, and testing before committing the draft into release history.

## 1. What Problem Does `diff-changelog` Solve?

Suppose the team has two PostgreSQL databases:

- **reference:** schema updated by the development team and treated as the desired state.
- **target:** schema in staging or an environment needing synchronization.

Reference has a new table `customer_profile`, column `customer.email_verified`, and a supporting query index; target lacks these objects. `diff-changelog` can read metadata from both databases, identify supported differences, and generate a changelog containing corresponding change types.

~~~text
Reference database (desired)
  customer
    - id
    - email
    - email_verified
  customer_profile
  new index

             │
             │ Liquibase diff-changelog
             ▼

Generated changelog (draft)
  - create missing column
  - create missing table
  - create missing index
  - other detected changes allowed by configuration

             │
             │ review / validate / test
             ▼

Target database (after migration)
  schema moves closer to reference
~~~

The result is a **migration draft**, not proof that target has been updated. `diff-changelog` compares and generates changelog content; executing changes is a separate step, typically via Liquibase `update` after the draft has been reviewed and tested.

### 1.1. When Should You Use It?

- Synchronizing schemas between a standardized source database and a target database.
- Creating a draft baseline when onboarding an existing database.
- Detecting structural changes made outside the changelog process.
- Supporting difference review between development and testing environments.
- Creating a starting point for a manual migration involving many objects.

### 1.2. When Should You Not Treat `diff-changelog` as a Complete Solution?

- When you need business data transformations or backfilling millions of rows.
- When business logic decisions are required for renaming or merging columns.
- When preserving existing data inside replaced objects is necessary.
- When two databases differ in DBMS/version/configuration so much that metadata cannot be compared equivalently.
- When you need to prove all privileges, triggers, extensions, jobs, configs, or runtime behaviors are identical.

`diff-changelog` can only generate changes recognized by Liquibase, the JDBC driver, and selected object types. Never interpret "no remaining diff" as meaning every operational aspect of the two databases is identical.

## 2. Getting the Reference and Target Direction Right

This is the most critical decision before running the command.

| Parameter | Role | Interpretation |
|---|---|---|
| reference-url | Reference database connection | Holds the desired schema state |
| url | Target database connection | Will receive migrations when the changelog is applied |
| changelog-file | Output draft path | Where Liquibase writes the generated changelog |
| reference username/password | Reference access credentials | Should have required metadata read privileges |
| username/password | Target access credentials | Used to read metadata for comparison; needs alter privileges when deploying |

**Reference → Target** is the intended direction: modify target to match reference.

Examples:

- Reference has table `orders`, target does not: the draft may contain a change creating table `orders`.
- Reference has column `orders.status`, target does not: the draft may contain a change adding the column.
- Target has an index that reference lacks: depending on diff type, version, and config, output may represent dropping the extra object. This is a potentially destructive category and must be reviewed with extra care.

Do not use vague names like "source" and "destination" in internal docs. Explicitly record which database is reference, which is target, and which target will be updated.

### 2.1. Comparison Direction Diagram Example

~~~mermaid
flowchart LR
    R["Reference DB<br/>Desired schema"] --> D["Liquibase diff-changelog"]
    T["Target DB<br/>Current schema"] --> D
    D --> C["Generated changelog<br/>Draft"]
    C --> V["Review / validate / test"]
    V --> U["Liquibase update"]
    U --> T
~~~

Reference defines the desired state; target is the object described in the draft. Only after review and testing does `update` actually modify target.

## 3. Distinguishing `diff`, `diff-changelog`, and `generate-changelog`

These three commands are related but do not replace one another.

| Command | Goal | Primary Output |
|---|---|---|
| diff | Compare reference and target | Report of differing objects |
| diff-changelog | Compare reference and target, generate changes into a changelog | Migration draft aimed at bringing target closer to reference |
| generate-changelog | Read an existing database and generate a changelog describing its structure | Changelog describing current state, typically used for baselining |

**diff** is suited for inspecting and classifying discrepancies before deciding what to do. **diff-changelog** converts part of the detected discrepancies into change types. **generate-changelog** does not require a reference/target pair; it builds a changelog from a single existing database.

Examples:

- Have a legacy database needing initial Liquibase management: consider `generate-changelog` to create a baseline description.
- Have an approved reference database and a target database to synchronize: consider `diff` first, then `diff-changelog`.
- Only want to know which environment is missing indexes or columns: `diff` may suffice; no need to auto-generate a migration.

Do not use `generate-changelog` to replace a two-environment comparison workflow when the real question is "where does target differ from reference?"

## 4. Preparing Both Databases Before Comparing

Diff results are only meaningful if both connections point to the right targets and can see the objects being compared.

### 4.1. Same DBMS and Compatible Versions

Ideally compare two databases of the same DBMS type and same version or tested compatible versions. If reference is PostgreSQL while target is MySQL, datatypes, sequences, identities, indexes, constraints, and metadata lack a simple one-to-one correspondence. Diff may reflect DBMS differences rather than changes the team wants to deploy.

If the goal is a DBMS migration, that is a separate migration project: it requires type mapping, SQL conversion, sequence/identity design, function/procedure migration, collation/transaction alignment, and application testing. Never treat `diff-changelog` as an automatic cross-DBMS converter.

### 4.2. Same Schema Scope

Verify:

- Database name and default schema.
- Search path or default schema.
- Which schemas are included in the comparison.
- Whether object names are case-sensitive under the DBMS.
- Whether users have sufficient metadata read privileges on both sides.
- Which internal tables or system schemas should be excluded from scope.

If reference uses schema `app` while target searches `public`, the tool may report scores of missing/extra objects even when both environments are logically equivalent.

### 4.3. Stable State During Comparison

Never let another pipeline create tables or alter constraints while diff is reading metadata. If either database changes continuously, results may reflect two different points in time.

A stable workflow should:

1. Select a reviewed reference artifact/snapshot.
2. Freeze schema changes during the comparison window.
3. Record timestamps and versions of both databases.
4. Run diff with the exact schemas and filters.
5. Save the report to review alongside the draft changelog.

### 4.4. Connection Privileges

The reference account typically only needs required metadata read privileges; the target account during comparison-only runs should likewise be read-only if supported by the tool. Only the approved update process needs DDL/DML privileges.

Never write real passwords into command history, repositories, or pipeline logs. Use a secret store or organization-approved credential provider.

## 5. Preparing Artifacts and CLI Configuration

Liquibase needs to know:

- JDBC driver matching the DBMS.
- Reference URL and reference connection details.
- Target URL and target connection details.
- Changelog output path.
- Default schema or list of schemas to compare.
- Object type filters and include/exclude scope if needed by the project.

Connections can be configured via properties or environment secrets. Example command skeleton for PostgreSQL:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/app_target" \
  --username="$TARGET_DB_USER" \
  --password="$TARGET_DB_PASSWORD" \
  --reference-url="jdbc:postgresql://db-host:5432/app_reference" \
  --reference-username="$REFERENCE_DB_USER" \
  --reference-password="$REFERENCE_DB_PASSWORD" \
  --changelog-file="build/generated/schema-diff.yaml" \
  diff
~~~

The command above creates a diff report without generating a changelog. After reviewing the report, you can run:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/app_target" \
  --username="$TARGET_DB_USER" \
  --password="$TARGET_DB_PASSWORD" \
  --reference-url="jdbc:postgresql://db-host:5432/app_reference" \
  --reference-username="$REFERENCE_DB_USER" \
  --reference-password="$REFERENCE_DB_PASSWORD" \
  --changelog-file="build/generated/schema-diff.yaml" \
  diff-changelog
~~~

This command illustrates common CLI syntax; exact option names and config loading can vary by Liquibase version. Never place real passwords in repository examples or production runbooks. If using a config file, verify it points to the exact two databases and URLs are not swapped.

**Important:** the output changelog path must be checked beforehand to avoid overwriting an actively managed changelog. Specify a fresh output filename in a test workspace, then review its contents before bringing anything into source control. In this lesson, commands are illustrative only; do not run them on live databases.

## 6. Object Types That Can Be Compared

Detected object scope depends on Liquibase version, JDBC driver, DBMS, metadata permissions, and configured diff types. Common categories:

| Object Group | Example | Review Question |
|---|---|---|
| Catalog/schema | Schema `app` | Are we comparing the right namespace? |
| Table | `customer`, `orders` | Is a table missing, or just different owner/metadata? |
| Column | `email`, `created_at` | Are type, nullability, and default right? |
| Primary key | `PK_customer` | Are column order and constraint name equivalent? |
| Foreign key | `FK_orders_customer` | Are referenced columns and update/delete rules right? |
| Unique constraint | `UQ_customer_email` | Are uniqueness rules equivalent? |
| Check constraint | `CK_order_amount` | Are expression and DBMS semantics identical? |
| Index | `idx_orders_created` | Are columns, order, uniqueness, predicate, expression right? |
| View | `active_customers` | Are SQL definition and dependencies recognized? |
| Sequence | `order_seq` | Do current value and sequence config need syncing? |
| Trigger/function/procedure | Audit update trigger | Supported by current version/extension? |

Not every object in a DBMS is recognized identically by Liquibase diff. Some types require extensions, snapshot support, or manual SQL statements. Certain attributes are also not compared or emitted as change types in the way operators might expect.

### 6.1. Schema Diff Is Not Data Synchronization

`diff-changelog` is typically used to generate migrations for **database structure**. Never assume it transfers all table rows, compares row contents, or generates ETL. Reference data and data migrations must be managed via `loadData`, `loadUpdateData`, SQL, or dedicated processes.

If a specific version/edition supports certain data-related diff types, verify exact scope and limits. Never use a schema diff result to conclude data across two environments is synchronized.

## 7. Reading the Diff Report Before Generating a Changelog

Do not skip the `diff` step and jump straight to `diff-changelog`. The report helps classify:

- Objects present in reference but missing in target.
- Objects present in target but absent from reference.
- Objects with the same name but differing attributes.
- Objects that cannot be compared or are not recognized.
- Differences that may simply be schema name, owner, or default configuration.

An internal classification table might look like:

| Comparison Result | Question to Answer | Possible Decision |
|---|---|---|
| Missing object | In reference, missing in target? | Create object if within migration scope |
| Unexpected object | In target, absent from reference? | Keep, exclude from scope, or consider dropping |
| Changed object | Same object, differing definition? | Author intentional change or handle manually |
| Unknown/unsupported | Insufficient metadata to compare? | Investigate driver, privileges, extensions, and tool |
| Different schema/name | Same logical object? | Normalize schema mapping before generating changelog |

Not every difference must be "fixed" to make two databases identical. For instance, target may have an operations-managed audit table absent from reference; dropping that table to make diff clean could lose data or break another system.

## 8. Generating the `diff-changelog` Draft

Once the diff report is reviewed, run `diff-changelog` with the exact same reference, target, schemas, and filters. Output is typically a changelog in the chosen format or the format Liquibase generates per config/runtime.

The draft may contain change types such as:

- `createTable`, `addColumn`.
- `addPrimaryKey`, `addForeignKeyConstraint`.
- `addUniqueConstraint`, `addNotNullConstraint`.
- `createIndex`.
- `createView` or corresponding SQL if supported.
- Other operations depending on object and diff types.

This list is illustrative only. Actual changelog output depends on detected differences and the change-generation capabilities of your Liquibase version.

**Never assume every difference produces a complete migration.** For unsupported objects, custom SQL definitions, functions, triggers, or data, you may need separate SQL changesets or manual migration work.

### 8.1. Example Generated Changelog

Suppose reference has table `customer_profile` while target does not. The draft may look similar to:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: generated-001
      author: liquibase
      changes:
        - createTable:
            tableName: customer_profile
            columns:
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(120)
~~~

This is a structural illustration, not a guarantee of exact IDs, authors, filenames, or syntax emitted by every `diff-changelog` version. Always inspect the actual output.

After generating, review:

1. Does the table have the right `schemaName`?
2. Do columns have the right type, default, nullable, and auto-increment/identity settings?
3. Are primary keys and foreign keys described accurately?
4. Do indexes have the right names, columns, and column order?
5. Are there any DROP operations or destructive changes?
6. Does changeset ordering respect dependencies?
7. Are any critical objects or attributes missing?
8. Are generated rollbacks complete and safe?

## 9. Risks of Generating DROP Operations or Destructive Changes

A diff draft may contain object drop or replacement operations depending on diff types, version, and configuration. These operations require closer scrutiny than pure additions.

For example, target has table `legacy_report` while reference does not. That difference does not prove `legacy_report` is junk. Perhaps:

- Target holds historical data existing only in that environment.
- Another service uses the table.
- The operations team or a third-party system manages the table.
- Reference is outdated or missing part of the schema.
- The difference comes from schema mapping or metadata permissions.

Before approving DROP TABLE, DROP COLUMN, DROP INDEX, or DROP CONSTRAINT, identify owner, dependencies, data, and application impact. Never send destructive statements to production just because `diff-changelog` emitted them.

### 9.1. Review Principles for Destructive Changes

| Change | Risk | Mandatory Questions |
|---|---|---|
| DROP TABLE | Loss of all data and dependent objects | Is the table still used by apps/jobs? Is there a backup? |
| DROP COLUMN | Loss of column values | Must data be retained? Do any app versions still read it? |
| DROP INDEX | Slow queries or broken constraint backing | Does the index serve a workload or constraint? |
| DROP CONSTRAINT | Weakened integrity protection | Will violating data enter after removal? |
| ALTER TYPE | Conversion failure or precision loss | Can existing data convert cleanly? |
| RENAME | Old app code still references old name | Is a compatibility phase needed? |

For production, prefer an expand–migrate–contract strategy: add the new structure, migrate apps/data, observe, and only then drop the old structure in a separate release.

## 10. `diff-changelog` Does Not Automatically Recognize Rename Intent

A difference between two databases might be:

- Reference has column `email_address`.
- Target has column `email`.

A human recognizes this as the same field renamed. However, if the tool sees one missing column and one extra column, the draft may represent it as adding the new column and dropping the old column, depending on object matching capabilities.

Consequences:

1. The new column is created, but data is not migrated.
2. The application may read an all-NULL new column.
3. The old column is dropped and data is lost if the DROP is accepted.
4. The migration looks structurally right yet is semantically wrong for data.

For renames, engineers usually need an intentional changeset like `renameColumn`, or a workflow to add the new column, backfill, verify, and drop the old column later. Never expect `diff-changelog` to infer business intent from column names.

Example of an intentional rename in YAML:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-rename-customer-email
      author: database-team
      changes:
        - renameColumn:
            tableName: customer
            oldColumnName: email
            newColumnName: email_address
            columnDataType: VARCHAR(255)
      rollback:
        - renameColumn:
            tableName: customer
            oldColumnName: email_address
            newColumnName: email
            columnDataType: VARCHAR(255)
~~~

This illustrates a real rename; check apps, views, procedures, indexes, triggers, and DBMS behavior. On a live traffic system, renaming directly can break compatibility with older application versions.

## 11. Filtering Comparison Scope: Schemas, Objects, and Diff Types

Two databases may contain many schemas, tables, and objects outside your application's scope. Comparing everything can produce noisy reports or drafts with changes outside your team's ownership.

Scopes to define:

- Which application schemas to compare.
- Which object types matter: tables, columns, indexes, constraints, views, sequences...
- Which objects are managed by extensions or the platform.
- Whether system schemas or internal tool tables should be excluded.
- Whether objects should be included/excluded by pattern.

Liquibase provides scope/schema/diff-type options in supporting versions. Verify exact names and syntax in your runtime's help. Common settings relate to default schema, reference default schema, schemas, reference schemas, diff types, or include/exclude objects. Never copy filter strings from another project without verifying how the parser interprets patterns.

### 11.1. Excluding Objects Outside Migration Scope

For example, target contains:

- System schemas.
- Platform-managed audit tables.
- Internal Liquibase tables.
- Temporary objects created by an extension.
- Tables belonging to another service sharing the database.

Including all of them can inject changes outside the current module into the draft. Before filtering, list owners and permitted scope; never exclude an object merely because it produces an inconvenient difference.

### 11.2. Never Exclude an Object Just to Make the Report Clean

If table `orders` is missing an FK in target, excluding foreign keys reduces reported differences without fixing integrity. Filters must reflect ownership boundaries, never hide schema defects that need attention.

## 12. Default Schema, Object Naming, and Inconsistent Metadata

A frequent source of false positives is the same logical object created in different schemas or under different naming conventions.

Example:

- Reference has `app.customer`.
- Target has `public.customer`.
- Both are the `customer` table, but apps use different `search_path` settings.

If compared without specifying schemas properly, the tool may report missing/unexpected instead of matching the corresponding object.

Other attributes can also differ:

- Identifier case folding.
- Default values stored under different SQL representations.
- DBMS datatype aliases.
- Collation and character set.
- Identity/sequence strategies.
- Storage parameters.
- Owners and grants.
- Constraint/index naming conventions.

Not every metadata difference carries the same runtime impact. Determine which attributes are part of the application schema contract and which are intentional environment differences. If conversion across representations is required, write manual migrations or normalize before running diff.

## 13. Why You Should Not Compare Continuously Changing Databases

Suppose `diff-changelog` reads reference at 10:00:00. Another migration adds a column at 10:00:02, and target is read at 10:00:05. The draft may reflect a set of objects that never belonged to a single consistent logical state.

Ways to reduce risk:

1. Use a reference database frozen to a specific artifact/release.
2. Do not run concurrent migrations on either database during diff.
3. Record the application/changelog version that built the reference.
4. When possible, compare snapshots/clones taken at fixed points in time.
5. Re-run diff after any input changes to verify the draft still reflects current state.

For high-traffic production databases, never create snapshots or clones in ways that impact service without an operational procedure. Use organization-supported backup/clone mechanisms.

## 14. From Draft to Reviewable Changesets

A generated changelog is engineering input, not an automatically accepted artifact.

A useful review workflow:

**Step 1 — Verify direction:** reference is desired state, target is the database receiving changes.

**Step 2 — Classify changes:** additions, attribute changes, drops, or renames with potential data implications.

**Step 3 — Filter out noise with justification:** skip out-of-scope environment differences, documenting reason and owner.

**Step 4 — Add semantics:** write explicit renames, backfills, preconditions, contexts/labels, rollbacks, or custom SQL where the draft falls short.

**Step 5 — Split changesets:** give each step a clear goal and verification boundary. Separate large DDL, data migrations, and destructive operations.

**Step 6 — Standardize identifiers:** stabilize ID, author, path, and naming conventions prior to deployment.

**Step 7 — Commit to source control:** review diff like code; record reference source, target, Liquibase version, and object scope.

### 14.1. Never Edit an Already Deployed Changelog

Before applying to any shared environment, the team can review and refine the draft. Once a changeset is recorded in an environment, never edit deployed content to make future diffs "look cleaner." Liquibase relies on history and checksums to track changes; add a new changeset for subsequent adjustments.

## 15. Checking the Generated Changelog with `validate` and `update-sql`

After review, check parsing and generated SQL.

Common commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **validate:** checks changelog syntax, formatting, references, and config issues detectable at runtime.
- **status --verbose:** shows which changesets are pending on the configured database.
- **update-sql:** displays planned SQL for `update` so it can be reviewed before execution.

Exact syntax and behavior depend on Liquibase version. These commands do not prove a migration will succeed against real data. For example, SQL adding a unique constraint may be syntactically valid yet fail at runtime because target contains duplicate values.

### 15.1. Inspecting Destructive SQL

In the output, look closely for changes such as:

- DROP TABLE / DROP COLUMN.
- DROP INDEX / DROP CONSTRAINT.
- ALTER TYPE with potential conversion data loss.
- Default or nullability changes.
- Recreating views/functions with dependencies.
- Dropping sequences or altering identities.

Evaluate whether the operation needs backups, backfilling, release splitting, or preconditions. Never deploy solely because `validate` and `update-sql` reported no errors.

## 16. Testing on Both Fresh and Upgraded Databases

A diff draft may align the current target with reference yet still fall short across the full database lifecycle.

At least two test types are needed:

### 16.1. Fresh Install

Create a clean database and run the entire official changelog from scratch. Verify:

- Changeset ordering.
- Final tables/columns/constraints/indexes.
- Views, sequences, and related objects.
- Required seed data.
- Rollbacks where appropriate.

### 16.2. Upgrade from Old Target

Clone the pre-migration target database, run the reviewed draft, then verify:

- Existing data remains intact as required.
- Columns/types converted accurately.
- Constraints do not fail on legacy data.
- Indexes are built and valid.
- Old/new application versions remain compatible during rollout.
- `DATABASECHANGELOG` records exact changesets.

Never test only on an empty database. A `diff-changelog` generated from two schemas can miss data rules or behaviors needed when upgrading a real database containing millions of rows.

## 17. Rollbacks for a Generated Changelog

Never assume every changeset generated by `diff-changelog` has a rollback appropriate for your data and dependencies.

Some standard change types support automatic rollback or have Liquibase-generated rollback logic; custom SQL changes, unsupported objects, or destructive operations may require hand-written rollbacks. Verify actual rollback behavior for every changeset under your Liquibase version.

Questions to ask:

- Creating a new table: will rollback DROP TABLE? Could the table already hold newly written data?
- Adding a column then rolling back by dropping it: will post-deploy writes be lost?
- Changing a column type: can old data be restored accurately?
- Rename: does rollback restore the old name and dependencies?
- Dropping an object: are definition and data backed up?
- Unique/FK constraint: will rollback impact data integrity or the application?

For changes that cannot be cleanly reversed, prepare backup/restore or forward-fix plans. Syntactically valid rollback SQL does not necessarily restore pre-migration business state.

## 18. `diff-changelog` and `DATABASECHANGELOG` History

`diff-changelog` compares schema state between two databases. It **does not automatically synchronize changeset history** between target and reference.

After running `diff-changelog`:

- The new changelog is a generated migration file.
- Target has not been modified just because the draft was created.
- Target's `DATABASECHANGELOG` has not been updated for changesets in the draft.
- Only when the draft is executed via `update` does Liquibase record those changesets through the normal flow.
- Reference is not automatically assumed to share identical changeset history with target.

If reference is already managed by an official changelog, the generated diff does not automatically replace the original changelog or carry over its history. When merging into the project, determine whether the draft is an incremental migration, a baseline, or a temporary review artifact.

Never add a generated changelog to production merely because it reflects a schema snapshot. Align ID/author/path, checksums, and its relationship to deployed history.

## 19. Common Limitations and False Positives

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Many tables reported missing/unexpected | Wrong schema/default schema or search path | Standardize schemas and connections |
| Bulk datatype differences | Different DBMS/version or type aliases | Compare same DBMS/version; review mapping |
| Diff generates DROP for an active object | Target has objects outside reference | Verify owner/dependencies, exclude with reason or keep |
| Triggers/functions not visible | Driver or diff support does not detect them | Check support, add manual SQL |
| Generated changelog misses rename | Tool sees old object gone and new object added | Design intentional rename/backfill |
| Changelog creates unique constraint but update fails | Target has duplicate data | Inspect and clean data before constraint |
| Update fails due to dependencies | Wrong changeset order or undetected object | Reorder before deploy, add preconditions |
| Repeated diff runs give varying results | Databases changed during comparison | Use stable snapshots and pin versions |
| Generated SQL differs across environments | Different DBMS/version/schema config | Test against exact target and manage filters |
| Validate passes but migration fails | Data, privileges, locks, or DBMS runtime | Test update on a clone with data |
| New changelog conflicts with history | ID/path/author violate conventions | Merge and standardize before deployment |

Never try to make a diff report empty by ignoring objects you do not understand. Classify every difference and record a decision: migrate, keep, exclude from scope, or handle manually.

## 20. Hands-On Workflow: Creating a Draft from Two PostgreSQL Databases

Use two isolated lab databases:

- `app_reference`: holds the desired target schema.
- `app_target`: holds the older schema needing updates.

### Step 1 — Create Two Differing States

In reference, create table `customer` and add column `email_verified` plus an appropriate index. In target, create only the older version of table `customer`.

Do not use real data; use only disposable lab databases that can be dropped and recreated.

### Step 2 — Verify Connections and Scope

Check database name, schema, user, DBMS/version, and metadata read privileges. Confirm reference is the desired side and target is the side to be updated.

### Step 3 — Run `diff`

~~~bash
liquibase \
  --url="jdbc:postgresql://localhost:5432/app_target" \
  --username="$TARGET_DB_USER" \
  --password="$TARGET_DB_PASSWORD" \
  --reference-url="jdbc:postgresql://localhost:5432/app_reference" \
  --reference-username="$REFERENCE_DB_USER" \
  --reference-password="$REFERENCE_DB_PASSWORD" \
  diff
~~~

Read the report and classify each difference. If the report shows out-of-scope objects, find the cause before filtering.

### Step 4 — Generate Draft

~~~bash
liquibase \
  --url="jdbc:postgresql://localhost:5432/app_target" \
  --username="$TARGET_DB_USER" \
  --password="$TARGET_DB_PASSWORD" \
  --reference-url="jdbc:postgresql://localhost:5432/app_reference" \
  --reference-username="$REFERENCE_DB_USER" \
  --reference-password="$REFERENCE_DB_PASSWORD" \
  --changelog-file="build/generated/schema-diff.yaml" \
  diff-changelog
~~~

The `build/generated` path is just an output example. In real projects, pick an appropriate storage path and never overwrite released changelogs.

### Step 5 — Review and Refine

Read the draft, inspecting `schemaName`, types, constraints, indexes, dependencies, destructive changes, and rollbacks. Where the tool could not infer renames or data migrations, add intentional changesets.

### Step 6 — Validate and Inspect SQL

~~~bash
liquibase validate
liquibase update-sql
~~~

Ensure both commands use the right output changelog and target config. Do not check syntax alone; read every SQL statement that could alter or delete data.

### Step 7 — Test on Target Clone

Run `update` in the lab database, then compare the schema against reference. Verify data, constraints, and key queries. Test rollback if possible, then evaluate re-applying when appropriate.

### Step 8 — Re-Check Diff

Once `update` completes, re-run `diff` between reference and target using identical scope and filters. Remaining differences must be explained: out-of-scope objects, unsupported attributes, data, privileges, or real discrepancies.

The goal is not necessarily an empty report at all costs; the goal is understanding and properly handling differences within managed scope.

## 21. Integrating into Spring Boot and CI/CD

Spring Boot can use changelogs managed in `resources`. However, `diff-changelog` usually fits better as a migration-preparation step in a pipeline or database engineering workflow rather than running automatically on every application startup.

A CI/CD workflow can be structured as:

1. Select an approved reference artifact/database.
2. Prepare a target clone or test environment.
3. Run `diff` to produce a report.
4. Review differences and finalize scope.
5. Generate `diff-changelog` into a temporary output directory.
6. Review/standardize the changelog, adding rename/data-migration/rollback logic.
7. Commit the official changelog to source control through a review process.
8. Validate and generate update SQL.
9. Test fresh install and upgrade against representative data.
10. After approval, deploy the immutable changelog artifact through staging/production.

**Never automatically use the current development database as the reference for every production deployment.** Development may hold unreviewed changes, experimental tables, or personal data/extensions. Reference should be an approved state tied to a specific release and reproducible.

If multiple Spring Boot replicas run migrations on startup, coordination is still required as covered in the `DATABASECHANGELOGLOCK` lessons. `diff-changelog` does not replace deployment locks or release planning.

## 22. Security and Connection Credential Management

A diff workflow typically connects to two databases. This is an easy place to leak sensitive details accidentally:

- Never commit reference/target passwords inside changelogs or scripts.
- Never print JDBC URLs containing credentials into logs.
- Never share diff reports broadly if schema/object names or metadata are sensitive.
- Use read-only accounts for comparison-only steps whenever metadata permissions allow.
- Separate permissions for reading reference, reading target, and updating target.
- Never connect to production by mistake when intending only to test draft generation.

Drafts can expose table names, columns, and internal definitions. Govern output artifact access just like database source code.

## 23. Checklist Before Accepting a Generated Changelog

| Question | Required Evidence |
|---|---|
| Are reference and target pointed in the right direction? | Reference is desired state, target is destination to update |
| Are both DBMS/versions compatible for comparison? | Versions and drivers verified |
| Are schema/default schema/search path accurate? | Schema list and connections reviewed |
| Is object/diff-type scope accurate? | Include/exclude rules justified, not hiding differences |
| Are there out-of-scope objects? | Clear owners and keep/drop decisions |
| Are there DROP or destructive changes? | Data impact, dependencies, and approval assessed |
| Are renames handled accurately? | Manual rename/backfill migrations added if needed |
| Do constraints/indexes match target data? | Checked NULLs, duplicates, FKs, and queries |
| Does changeset order respect dependencies? | Ordering and preconditions reviewed |
| Is rollback safe? | Tested on database with representative data |
| Does changelog preserve stable history/ID/path? | Reviewed prior to first deployment |
| Were `validate`/`update-sql` checked? | Parser output and SQL preview verified |
| Did both fresh install and upgrade succeed? | Tested on clean database and old target clone |
| Was diff re-run after update? | Remaining differences explained |
| Are artifacts and secrets protected? | Output access-controlled, credentials unexposed |

**Final principle:** `diff-changelog` is a tool for drafting migrations from differences between a reference database and a target database. Keep the `reference → target` direction straight, standardize scope and metadata, read the diff report before generating the changelog, review every destructive operation, and supply business logic the tool cannot infer. Only after `validate`, SQL inspection, testing on both fresh and populated databases, and verification should the draft become an official changeset in Liquibase history.
