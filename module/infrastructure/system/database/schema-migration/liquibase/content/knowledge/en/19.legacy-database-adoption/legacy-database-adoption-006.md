# Marking a Baseline with changelog-sync After Reconciliation

A legacy database may have been operating for years with hundreds of tables, views, indexes, sequences, triggers, and procedures created by manual scripts or other tools. When beginning to manage it with Liquibase, the team does not want to re-run `CREATE TABLE` across objects that already exist. The appropriate adoption approach is **reconciling the current schema against a changelog describing the desired state, and then marking the pre-existing baseline changesets as already processed**.

Liquibase provides the **`changelog-sync`** command for this purpose. The command records unapplied changesets within the selected scope in Liquibase history without **executing the schema/data changes inside those changesets**. After syncing the baseline, subsequent **`update`** runs can focus strictly on the new changesets that genuinely need to be deployed.

This lesson belongs to the **Legacy Database Adoption** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

**Learning objective:** after this lesson, you will be able to plan legacy database adoption, inventory and reconcile schemas, construct a baseline changelog, preview sync SQL, run **`changelog-sync`** with proper scope, verify `DATABASECHANGELOG`, and manage new changesets post-adoption.

## 1. What Is a Baseline During Legacy Database Adoption?

A **baseline** is the verified state milestone of a database at the point Liquibase management begins. It describes the foundational structures or data already existing and accepted before Liquibase takes over.

For example, an order database already has:

- Tables **`orders`**, **`customer`**, and **`order_item`**.
- Primary keys, foreign keys, unique constraints, and indexes.
- Reporting views.
- Sequences or identities.
- Functions, procedures, and triggers.
- Columns, data types, defaults, nullability, and comments.
- Changes previously deployed through legacy scripts.

The team wants all schema changes from this point forward managed via changelogs. Passing a changelog containing `CREATE TABLE` directly into **`update`** will cause Liquibase to attempt recreating existing tables and fail.

Instead, the adoption workflow consists of:

1. Capturing the actual database state.
2. Generating or refining a changelog reflecting the existing state.
3. Comparing the desired changelog/schema against the target database.
4. Resolving all unexpected discrepancies.
5. Only once equivalence is confirmed, running **`changelog-sync`** for the baseline scope.
6. Verifying Liquibase history and running `update` for new changesets.

### 1.1. Baselining Does Not Mean Recreating the Database

Two goals must be distinguished:

| Goal | How to Handle |
|---|---|
| **Adopting an existing database** | Reconcile the schema, then use `changelog-sync` to record the baseline without re-running DDL |
| **Initializing a fresh database** | Use `update` to execute the schema-creation changesets from scratch |

The exact same baseline changelog can serve both paths if designed properly: legacy databases **sync** pre-existing changesets, while empty databases **`update`** to create objects. Post-baseline, both continue sharing the same new changesets.

**Never run `changelog-sync` on an empty database expecting it to create the schema.** That command only marks changesets as processed; it does not create the tables or columns they describe.

## 2. What Does `changelog-sync` Do?

The **`changelog-sync`** command marks unrecorded changesets in the database as processed under Liquibase mechanics, within the loaded changelog and applied filters. This command **does not execute the changes inside the changesets**, such as `CREATE TABLE`, `ALTER TABLE`, `INSERT`, or `CREATE INDEX`.

Example:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml changelog-sync
~~~

After running, Liquibase writes metadata into **`DATABASECHANGELOG`** for the synced changesets. Subsequent **`update`** runs see those changesets as already recorded and normally do not execute them as pending migrations.

You can visualize it as:

~~~mermaid
flowchart TD
    A[Legacy database with existing schema] --> B[Reconcile schema and changelog]
    B --> C{Equivalent to baseline?}
    C -->|No| D[Investigate and resolve discrepancies]
    D --> B
    C -->|Yes| E[changelog-sync]
    E --> F[DATABASECHANGELOG records baseline]
    F --> G[Add new changesets]
    G --> H[update applies only new changes]
~~~

### 2.1. What `changelog-sync` Does Not Do

- Does not create tables, columns, indexes, constraints, or views described in changesets.
- Does not fix a schema that diverges from the changelog.
- Does not automatically detect all drift or repair the database.
- Does not prove existing data satisfies business rules.
- Does not replace backups, snapshots, or recovery procedures.
- Does not guarantee a flawed baseline changelog is safe merely because the command exited cleanly.

**The prerequisite is that the database already matches the baseline content.** `changelog-sync` only records a verified milestone; it is not a discrepancy-repair tool.

### 2.2. Which Changesets Will Be Synced?

The command can process any unrecorded changesets within the loaded changelog scope and active runtime filters. Therefore, if the master changelog also contains future migrations, the command could mark those unexecuted changesets too.

This is the biggest adoption risk:

> If baseline and future migrations are mixed inside the same `changelog-sync` scope, non-existent changes can be recorded as processed and skipped during subsequent `update` runs.

Constrain the scope using a separate baseline changelog, a clean include hierarchy, or verified filters. Never assume Liquibase automatically knows which changesets are "old" and which are "new."

## 3. Inventorying the Database Before Creating a Baseline

Do not start by writing `CREATE TABLE` from memory or relying solely on an outdated DDL file. Inventory the database **actually running in operations**.

### 3.1. Schema Scope to Inventory

| Object Group | Details to Confirm |
|---|---|
| Table | Name, schema, columns, types, column order if significant, defaults, nullability |
| Primary key | Participating columns, constraint name, rules |
| Foreign key | Referenced table/columns, `ON DELETE`/`ON UPDATE` behavior |
| Unique/check constraint | Expression, name, enabled/validated state |
| Index | Columns, order, uniqueness, predicate, method, DBMS options |
| View/materialized view | Definition, dependencies, and permissions |
| Sequence/identity | Value, increment, cache, column linkage |
| Trigger | Event, ordering, linked function/procedure |
| Function/procedure | Signature, body, language, permissions, and dependencies |
| Synonym/extension/type | DBMS-specific objects |
| Partition | Parent/child structure, partition strategy, bounds |
| Comment/metadata | Table/column descriptions and related metadata |
| Grant/role | Application and migration privileges |
| Schema owner | Owner and default schema |

Not every DBMS or Liquibase version compares or represents all objects identically. Document what falls inside the baseline scope and what must be managed by separate scripts.

### 3.2. Schema Is Not All Data

A schema diff can show whether table structures differ, but it does not prove row data is identical. For legacy databases, distinguish:

- **Schema baseline:** object definitions.
- **Reference/seed data:** standard lookup catalogs requiring intentional management.
- **Operational data:** transactional data generated during operations.
- **Sensitive data:** data requiring protection, anonymization, or restricted access.

Never create a baseline changelog by exporting all production data and committing it to the repository. If seed data exists, manage it per its own scope, origin, and data policy.

## 4. Choosing How to Author the Baseline Changelog

There are several ways to create a changelog for an existing database.

### 4.1. Reverse-Engineering with `generate-changelog`

Liquibase can read a database and generate an initial changelog:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-legacy.internal:5432/orders" \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  generate-changelog
~~~

**`generate-changelog`** produces changeset descriptions from objects Liquibase can detect and express. The output is a **starting point requiring review**, not an approved baseline.

You must verify:

- Tables and schemas fall within the intended scope.
- Foreign keys and constraints are complete.
- Specialized indexes, partial indexes, functions, triggers, and views are represented.
- Data types and DBMS attributes were not overly normalized or stripped of information.
- The changelog is not unintentionally tied to a specific schema or catalog name.
- Generated SQL can recreate the schema on an empty database.

Not all vendor-specific objects are reverse-engineered completely.

### 4.2. Authoring the Baseline Changelog Deliberately

The database team can write the changelog in YAML/XML/JSON or formatted SQL from verified DDL documentation. This lets you express intent, order dependencies, and add explicit rollbacks/preconditions.

However, authors must cross-check against live catalogs. An old DDL file in the repository may omit changes DBAs applied directly over the years.

### 4.3. Combining Both Approaches

An effective workflow often follows these steps:

1. Run **`generate-changelog`** on a copy of the legacy database for an initial list.
2. Review and standardize the changelog.
3. Add missed objects or attributes using appropriate change types/SQL.
4. Run **`diff`** to compare against the target database.
5. Manually inspect differences the tool cannot reliably compare.
6. Finalize the reviewed baseline artifact.

This leverages automation while keeping verification accountability with the database-owning team.

## 5. Using `diff` and `diff-changelog` in the Right Direction

Liquibase supports comparing databases or schemas via **`diff`**. Typically there are two roles:

- **Reference:** the source state treated as the standard for comparison.
- **Target:** the database being compared against the reference.

Example:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://legacy.internal:5432/orders" \
  diff
~~~

Example intent: use the reference schema as the benchmark and check where the legacy target database differs. Connection syntax, credentials, and options must be configured securely for your actual version.

**`diff-changelog`** can generate a changelog describing changes to bring target closer to reference. Therefore, swapping reference and target reverses the generated changesets from your intent.

### 5.1. `diff` Is Not a Database Repair Command

**`diff`** is an observation tool for differences. It never applies changes to a database.

**`diff-changelog`** generates a changelog for review. Never run `update` immediately on uninspected output, because:

- Differences might be intentional drift.
- Some objects are not compared completely.
- Generated SQL may be DBMS-dependent.
- Data, permissions, or dependencies may be missing.
- A reference schema is not necessarily the desired state for every environment.

### 5.2. Separating Discrepancies to Fix from Accepted Differences

Examples:

| Difference | How to Handle |
|---|---|
| Missing required index | Investigate, then create a corrective migration if valid |
| Nullable column differs from contract | Verify data before altering constraint |
| Differing comment text | Review metadata and standardize if needed |
| Legacy table existing only in old environment | Confirm whether still used; do not auto-drop |
| Owner/grant difference | Check permission policies and comparison capability |
| Vendor-specific extension or function | Inspect catalogs and separate scripts |

Do not demand every difference be "eliminated." A baseline should reflect the **accepted state**, rather than churning out pointless migrations just to achieve an empty diff.

## 6. Separating the Baseline Changelog from Future Migrations

A review-friendly layout separates baseline changelogs from post-adoption changes:

~~~text
db/changelog/
  db.changelog-master.yaml
  baseline/
    001-schema.yaml
    002-views-routines.yaml
  releases/
    2026/
      11/
        001-add-order-status.yaml
        002-index-order-status.yaml
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/001-schema.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/002-views-routines.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026/11/001-add-order-status.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026/11/002-index-order-status.yaml
      relativeToChangelogFile: true
~~~

This is an example structure. When syncing, ensure the command marks **only the baseline**. You can use a separate root changelog including only baseline files, or a tested filter/context/label mechanism.

### 6.1. Why Should the Baseline Have a Clear Boundary?

Suppose a master changelog contains:

- Changeset A: create `orders` table — already exists.
- Changeset B: create index — already exists.
- Changeset C: add `discount` column — does not exist yet, planned for the next release.

If `changelog-sync` runs across all three changesets unbounded, C could also be marked as processed. Subsequent `update` runs will fail to create the `discount` column as expected.

**Sync only changesets whose live state has been reconciled.**

### 6.2. Using Contexts/Labels to Constrain Scope

You can classify baseline changesets using contexts or labels if your project structure and version support it. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-create-orders"
      author: "db-team"
      labels: baseline
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
~~~

When using filters, confirm exactly which changesets are selected. **Unlabeled changesets may still be processed depending on label-filter semantics**, so never assume a filter acts as a closed allowlist. A separate baseline changelog is often easier to control when scope precision is critical.

## 7. Standardizing Changeset Identity Before Syncing

Liquibase typically identifies changesets by:

~~~text
ID + AUTHOR + FILENAME (or logicalFilePath)
~~~

These three components must remain stable across environments.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-create-orders"
      author: "database-platform"
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Notes:

- IDs must be unique within management scope.
- Authors should follow a stable team convention.
- Changelog paths should remain unchanged after syncing.
- If files must move, consider **`logicalFilePath`** per your version's capabilities and verify `FILENAME` values in history.
- Never reuse an ID/author for different content.

### 7.1. Why Does Mismatched Identity Cause Problems?

Suppose a changeset was synced on production under path **`baseline/001-schema.yaml`**. Later, the file is moved to **`schema/baseline.yaml`** without preserving a compatible logical path. Liquibase may treat the new identity as an unrun changeset and attempt to execute `CREATE TABLE` again.

Therefore, standardizing paths and identifiers must finish **before** syncing any environment.

## 8. Preconditions During Baselining

Preconditions can verify required assumptions before processing a changeset, for example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-orders"
      author: "db-team"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: orders
        - columnExists:
            schemaName: public
            tableName: orders
            columnName: id
      changes:
        - createTable:
            schemaName: public
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
~~~

During adoption, baseline changesets describe structures that **already exist**. Preconditions can expose mismatched state if a changeset is evaluated for execution, yet **`changelog-sync` is not a comprehensive schema verification** and does not execute changes the way `update` does.

Do not rely on simple preconditions like `tableExists` to conclude a table is fully equivalent. You must compare column types, constraints, indexes, defaults, and other attributes.

### 8.1. Do Not Use `MARK_RAN` as a Substitute for Reconciliation

A dangerous pattern is declaring:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - onError: HALT
  - tableExists:
      tableName: orders
~~~

That condition only checks whether the table exists. It does not prove the table structure is right. If a table shares the same name yet has wrong column types or missing foreign keys, `MARK_RAN` hides the divergence.

**Baselining must rely on live reconciliation and approval**, not on overly weak preconditions.

## 9. The `changelog-sync` Command and Connection Configuration

Common CLI syntax:

~~~bash
liquibase \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  --url="jdbc:postgresql://legacy.internal:5432/orders" \
  --username="orders_migrator" \
  changelog-sync
~~~

In this example, the loaded file is strictly the reconciled baseline changelog. Passwords should come from a secret manager or secure configuration mechanism, never written directly in commands that end up in shell history or process lists.

Before running, confirm:

- The URL targets the exact legacy database being adopted.
- The baseline changelog matches the exact reviewed artifact and version.
- The user has required privileges for Liquibase to read schemas and write metadata.
- The Liquibase metadata schema is configured accurately.
- No other migration process is running concurrently.
- Context/label filters, if used, are pinned and tested.

### 9.1. Liquibase Metadata Tables

Liquibase generally requires two metadata tables:

- **`DATABASECHANGELOG`**: tracks processed changesets.
- **`DATABASECHANGELOGLOCK`**: coordinates locks during migration runs.

If the database lacks these tables, Liquibase may create them per configuration. Creating metadata tables is an actual database change that must be accounted for in privileges and deployment plans, even though baseline changesets run no business DDL.

### 9.2. `changelog-sync` Is Not `update`

A successful sync writes changeset metadata without running the `CREATE TABLE` or `ALTER TABLE` statements inside. Never use a sync result to claim the baseline changesets' SQL has been tested for execution on an empty database.

To prove the baseline changelog can initialize a fresh database, provision a **separate empty database** and run **`update`** on it.

## 10. Previewing with `changelog-sync-sql`

Before writing history, you can use **`changelog-sync-sql`** to inspect the SQL planned for synchronizing the changelog:

~~~bash
liquibase \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  changelog-sync-sql
~~~

Verify exact command availability and name with your specific Liquibase version. If your version lacks this command or uses different syntax, consult **`liquibase --help`** and version-specific docs.

SQL preview typically reveals the metadata operations Liquibase plans to use to record changesets. It does not execute schema changes from the baseline.

### 10.1. Checklist for Reviewing Preview Output

- Only baseline changesets are selected.
- No future changesets appear in the sync scope.
- IDs, authors, and filenames match expectations.
- Target metadata table/schema is correct.
- Context/label filters apply as intended.
- No unexpected business DDL such as `CREATE TABLE`/`ALTER TABLE` is generated.
- Previously recorded changesets are not misidentified as pending.
- Output comes from the exact approved artifact and Liquibase version.

If SQL preview includes more changesets than the inventoried baseline, **stop and fix the scope** before running `changelog-sync`.

## 11. Running `changelog-sync` on a Legacy Database

After reconciliation and reviewing SQL preview, execute against the verified database:

~~~bash
liquibase \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  changelog-sync
~~~

Then run read-only verification steps:

~~~bash
liquibase \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  history

liquibase \
  --changelog-file=db/changelog/baseline/db.baseline.yaml \
  status --verbose
~~~

Expectations:

- Baseline changesets in the sync scope are recorded in `DATABASECHANGELOG`.
- They are no longer listed as pending within that changelog scope.
- No business DDL re-ran due to the sync operation.
- Future migrations outside the baseline scope remain pending.

**Never judge success by exit code alone.** Query `DATABASECHANGELOG` and cross-check the live schema.

## 12. Querying `DATABASECHANGELOG` After Sync

Read-only query example:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Some columns may vary by Liquibase version and metadata history. If the table resides in a dedicated schema or uses a custom name, query the configured name.

Verify:

1. Are all baseline changeset identities present?
2. Does `FILENAME` match the approved path?
3. Were any future changesets synced by mistake?
4. Are checksums stored against the current artifact?
5. Does history reflect the intended target database?
6. Are there pre-existing rows requiring explanation?

**Never manually edit `DATABASECHANGELOG`** to force results to look right. If history differs from expectations, identify the root cause before intervening.

### 12.1. `EXECTYPE` and Interpretation

`changelog-sync` marks changesets as processed without running their content. How Liquibase represents that state in metadata can depend on command, version, and context. Never infer solely from a history row that SQL actually executed.

Inspect actual `EXECTYPE` values and always cross-check schema catalogs. When auditing sync events, retain CLI/pipeline logs, artifacts, timestamps, and approvers outside `DATABASECHANGELOG`.

## 13. Verifying the Schema After Sync

Post-sync, inspect **live objects** to be certain the baseline matches. PostgreSQL examples:

~~~sql
SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
~~~

Check columns:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
~~~

Check indexes:

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;
~~~

These queries illustrate PostgreSQL. For MySQL, Oracle, SQL Server, or other DBMSs, use the corresponding system catalogs.

### 13.1. Cross-Checking by Object Category

Do not check only table counts. Two databases with the same table count can still differ in:

- Columns, data types, or lengths.
- Defaults and nullability.
- Primary/foreign/unique/check constraints.
- Indexes and column ordering.
- View definitions.
- Triggers/functions/procedures.
- Sequences/identities and permissions.

For critical objects, build a reconciliation table tracking status (**match / accepted exception / needs fix**) and sign-off owner.

## 14. Distinguishing `changelog-sync` from Related Commands

| Command | Purpose | Runs Changeset DDL? |
|---|---|---|
| **`generate-changelog`** | Generates a changelog from an existing database | Does not apply changelog |
| **`diff`** | Compares two databases/schemas | No |
| **`diff-changelog`** | Generates a changelog expressing differences to align target with reference | Does not auto-apply |
| **`changelog-sync`** | Records undeployed changesets as processed | Does not execute internal changes |
| **`changelog-sync-sql`** | Previews planned metadata SQL for sync when supported by version | No |
| **`update`** | Applies pending changesets | Yes |
| **`mark-next-changeset-ran`** | Marks the next changeset per dedicated command mechanics | Does not execute normal changes in the marking sense |
| **`clear-checksums`** | Clears stored checksums so Liquibase recomputes them on next run per rules | Does not modify schema |

**Never use these commands interchangeably.** In particular, **`clear-checksums`** is not a baseline tool; it creates no structures and verifies no schemas.

### 14.1. `changelog-sync` vs. `mark-next-changeset-ran`

**`changelog-sync`** typically applies to all unrecorded changesets within the command/filter scope. **`mark-next-changeset-ran`** targets only the next pending changeset in Liquibase's evaluation order.

When you only need to handle one specific changeset in an exceptional situation, do not run `changelog-sync` across the entire changelog if other changesets have not been reconciled. Match the command to the goal and verify exact scope.

## 15. Adopting Multiple Environments

A product may span:

- Long-running legacy production.
- Staging rebuilt from an old backup.
- Development with schemas altered by multiple teams.
- Customer environments with approved variations.

Do not assume syncing production means you can copy its metadata straight to other environments. Each database must be **reconciled and synced individually**.

### 15.1. Reconciliation Matrix

| Environment | Actual Schema | Baseline Equivalent? | Action |
|---|---|---|---|
| Development | Inventoried | Yes | Sync baseline |
| Staging | Has an accepted index difference | Needs review | Document exception; decide scope |
| Production | Verified via catalog and diff | Yes | Sync after approval |
| Customer A | Has custom extension objects | Not yet | Classify extensions and standardize |

This table is a governance example. Never use `changelog-sync` to hide unexplained discrepancies.

### 15.2. Keeping the Same Baseline Artifact

Once the baseline is approved:

- Use the exact same changelog artifact across environments.
- Keep IDs, authors, and logical paths stable.
- Record the Liquibase version.
- Archive sync logs separately for each database.
- Do not edit baseline changesets post-sync without evaluating checksums and history.

If an environment is not equivalent, do not sync it just to align history row counts. First decide whether to fix the schema, manage extensions separately, or design a controlled variant baseline.

## 16. Testing Whether a Fresh Database Can Be Built from the Baseline

This step is commonly overlooked.

After adopting a legacy database, history and schema may match, yet the baseline changelog might still fail to build an empty database. It may be missing:

- Functions or procedures.
- Triggers.
- Sequences or permissions.
- Extensions and custom data types.
- Dependency-ordered views.
- Specialized indexes.
- Mandatory reference data.
- Objects created by DBAs outside the changelog.

Therefore, use a **separate empty database** to verify:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate

liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update
~~~

This is a fresh initialization test, distinct from running `changelog-sync` on a legacy database.

After `update`, compare the newly created schema against the approved baseline. If they differ, update the changelog or document exceptions before claiming the environment is reproducible.

### 16.1. Checking Reference Data Too

An empty database may have every table yet still crash the app due to missing status lookups, currencies, countries, or default configuration. Clearly distinguish **reference data** that must be managed from operational data outside the schema baseline.

## 17. Managing Checksums and Post-Sync Baseline Changes

Once baseline changesets are recorded in `DATABASECHANGELOG`, Liquibase stores metadata/checksums according to its mechanics. Editing baseline content afterward can trigger **checksum mismatches** or alter how changesets are identified.

Example:

~~~yaml
- changeSet:
    id: "baseline-001-orders"
    author: "db-team"
    changes:
      - createTable:
          tableName: orders
          columns:
            - column:
                name: id
                type: bigint
~~~

After syncing multiple environments, someone edits the changeset into a different structure. Legacy databases will not automatically receive an `ALTER` for the new content because the changeset is already marked as processed.

**Safe management approach:**

1. Keep baseline changesets immutable post-adoption.
2. Author new changesets for every subsequent change.
3. If the baseline contains an error, evaluate every environment and its history before modifying anything.
4. Decide whether a corrective changeset, forward fix, or dedicated migration plan is required.
5. Never use `clear-checksums` or manually edit `DATABASECHANGELOG` to mask discrepancies.

### 17.1. A Baseline Is Not a Document to Edit Casually

A baseline changelog is both a specification of existing state and part of Liquibase's tracked history. Even a "cosmetic YAML cleanup" post-sync must be reviewed under checksum, identity, and cross-environment compatibility rules.

## 18. Preconditions and `changelog-sync`: Limits to Remember

Preconditions are useful in normal migrations, but they do not replace baseline comparison workflows.

A condition like:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      tableName: orders
~~~

only checks that the table exists. It does not thoroughly compare:

- All columns and data types.
- Nullability/defaults.
- Constraints/indexes.
- Views/triggers/functions.
- Permissions and DBMS attributes.
- Business data.

Additionally, verify exact precondition behavior under **`changelog-sync`** for your Liquibase version. Never assume sync executes the full validation semantics of `update` or proves the changeset matches the database.

**Pre-sync reconciliation must be an independent, evidence-backed step.**

## 19. Preventing Accidental Sync of Future Changesets

Here is a risky scenario:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-create-orders"
      author: "db-team"
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint

  - changeSet:
      id: "release-2026-11-add-discount"
      author: "orders-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: discount
                  type: numeric(12,2)
~~~

Suppose the legacy database already has `orders` but **does not yet have the `discount` column**. If `changelog-sync` runs unbounded across this entire changelog, the `discount` changeset may also be recorded as processed. Subsequent `update` runs will skip it and `discount` will never be created.

How to prevent this:

- Separate the baseline changelog from new releases.
- Or use a verified filter scope with clear rules.
- Inspect `changelog-sync-sql` before syncing.
- Post-sync, run `status` and confirm future changesets remain pending.
- Never rely merely on changeset names containing the word "baseline."

## 20. Adopting Databases That Already Have Liquibase Metadata

A legacy database may not be completely new to Liquibase: a previous team might have used Liquibase or created `DATABASECHANGELOG`.

In that case:

1. Inspect the metadata tables and schema in use.
2. Review existing history.
3. Locate old changelog artifacts and changeset identities.
4. Compare checksums and live schema state.
5. Never run `changelog-sync` blindly, as changesets may already be recorded or carry different identities.
6. Reconcile against the actual state before deciding on a continuation baseline.

If metadata exists yet the schema has drifted, resolve drift separately. `changelog-sync` does not automatically fix diverged history or schemas.

## 21. Adopting Databases Altered Manually Outside Liquibase

One reason baselining is necessary is that databases often hold DBA edits made outside changelogs.

Examples:

- A DBA added an index during an incident.
- A table was manually `ALTER`ed during a maintenance window.
- A trigger was modified for a business requirement.
- A column default changed without updating the repository.

Before syncing:

1. Gather manual changes and approval records.
2. Compare the database against the current changelog.
3. Decide which changes belong in the baseline.
4. Standardize the baseline changelog to reflect the accepted state.
5. Verify fresh-database reconstruction.
6. Sync only once every discrepancy is classified.

**Do not sync to erase traces of manual edits.** Turn the actual state into a verifiable, manageable contract going forward.

## 22. Risks of Syncing Against the Wrong Schema or Database

A configuration mistake can make Liquibase write `DATABASECHANGELOG` into the right database while inspecting business schemas in the wrong schema.

Explicitly verify:

- **URL/database/catalog**: target connection endpoint.
- **`defaultSchemaName`**: default schema for changes when unspecified.
- **`liquibaseSchemaName`**: schema storing metadata if configured separately.
- **username**: connecting principal.
- **`schemaName`/`catalogName`** inside individual changesets.
- **`search_path`** or the equivalent DBMS schema-resolution mechanism.

Never infer the real schema from database names in environment variables or Spring profile names. Check metadata/catalogs using the exact connection Liquibase uses.

## 23. Protecting the Database During Reconciliation and Sync

`changelog-sync` executes no business DDL, yet it still **writes metadata** and may create Liquibase tables if absent. Therefore:

- Use only authorized accounts.
- Obtain approvals for production adoption.
- Confirm the endpoint via database-identification queries.
- Keep the baseline changelog immutable throughout the operation.
- Prevent other pipelines from running `update` concurrently.
- Retain logs and deployment records.
- Never put secrets in command lines or artifacts.
- Archive diff outputs and approval records.

If inventorying requires broad catalog read access, use a dedicated read account and restrict privileges per organizational policy.

## 24. Integrating with Spring Boot

Once the baseline is synced, the Spring Boot application can continue using Liquibase with the master changelog.

Configuration example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://legacy.internal:5432/orders
    username: orders_migrator
    password: "<inject-from-secret-manager>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
~~~

This is an illustrative example containing no real credentials.

Key points:

- The application artifact must package the exact baseline and release changelogs.
- The CLI used during adoption and the Spring Boot runtime must share identical changelog identities, versions, and metadata settings.
- Never run `update` for the first time against a legacy database before the baseline is synced.
- For production, consider running Liquibase as a dedicated deployment job rather than letting every application instance auto-run migrations on boot.
- Use a separate migration datasource/account when DDL privileges should not be granted to the runtime application.

### 24.1. Post-Boot Verification with Spring Boot

After configuring, check logs to confirm Liquibase connects to the right database and applies only new release changesets. Query `DATABASECHANGELOG` and catalogs to verify. If startup fails, never assume the database is unchanged; inspect auto-committed DDLs and actual state.

## 25. CI/CD Pipeline for Legacy Database Adoption

You can structure the pipeline into stages:

~~~text
Stage 1 — Inventory
  - Collect DBMS/version/schema
  - Authorized snapshot or copy
  - Inventory objects and permissions

Stage 2 — Baseline authoring
  - Generate changelog or author deliberately
  - Review identities and dependencies
  - Separate baseline from future migrations

Stage 3 — Reconciliation
  - Validate changelog
  - Diff reference/target in the right direction
  - Classify every discrepancy
  - Test building a fresh database from baseline

Stage 4 — Sync preview
  - Confirm target URL/schema/user
  - Run changelog-sync-sql if supported by version
  - Review exact set of changesets to record

Stage 5 — Adoption
  - Approval
  - Run changelog-sync on each reconciled database
  - Query history and DATABASECHANGELOG
  - Verify schema is unchanged aside from Liquibase metadata

Stage 6 — Normal operation
  - Add new release changesets
  - Status/update-sql
  - Update environments in order
  - Monitor history and schema drift
~~~

### 25.1. Artifacts and Evidence to Retain

- Liquibase version and JDBC driver.
- DBMS/version, adopted database/schema.
- Baseline artifact and commit hash.
- Reviewed `generate-changelog`/`diff` outputs.
- List of accepted differences.
- `changelog-sync` SQL preview.
- List of synced changeset identities.
- CLI/pipeline logs and execution timestamp.
- `DATABASECHANGELOG` query results.
- Post-sync catalog verification results.
- Approvers and deployment/adoption ID.

Never store passwords, tokens, or sensitive data in evidence records.

## 26. Handling Accidental `changelog-sync` Marking

Suppose a **`add-discount-column`** changeset was accidentally synced even though the column does not exist yet.

Consequence: Liquibase considers the changeset processed; subsequent `update` runs will not execute `ADD COLUMN` as intended.

Do not edit `DATABASECHANGELOG` immediately. Follow this workflow:

1. Halt dependent updates.
2. Verify changeset identity and `EXECTYPE`.
3. Check whether the `discount` column exists.
4. Check which other changesets depend on that column.
5. Determine whether the entire changelog was mis-synced or just one changeset.
6. Design a reconciliation plan: execute the missing DDL via an appropriate corrective changeset, or adjust history state through an approved recovery procedure if genuinely required.
7. Test on a database copy.
8. Verify checksums, history, schema, and the next `update`.
9. Document the incident and add pipeline guards.

**Never delete history rows or edit `EXECTYPE` manually as a default fix.** If metadata must be corrected, understand its impact on identity/checksums and review it as a formal recovery operation.

## 27. Common Errors When Adopting a Database with `changelog-sync`

| Symptom | Common Cause | Remediation |
|---|---|---|
| Post-sync, database lacks tables in changelog | Sync only writes history; executes no DDL | Sync only when schema exists; fresh DBs need `update` |
| New release changeset does not run | Mistakenly synced into baseline | Inspect sync scope and history; plan reconciliation |
| History has changeset yet column/index missing | Sync marked without creating object | Inspect catalogs and `EXECTYPE` |
| Changesets re-run after moving files | `FILENAME`/`logicalFilePath` changed | Stabilize logical paths and identities |
| Diff still shows many differences post-sync | Sync does not alter schema | Resolve differences pre-sync; never use sync instead of diff |
| `generate-changelog` missed triggers/functions | Reverse-engineering could not represent objects | Add separate SQL/changesets and test |
| Fresh database fails to build from baseline | Missing objects or dependencies | Test `update` on an empty database |
| One environment syncs cleanly, another fails | Schema drift or different filters | Reconcile each database individually |
| `changelog-sync-sql` contains non-baseline changesets | Changelog/filter scope too broad | Stop, separate baseline or fix filters |
| Spring Boot tries to re-run `CREATE TABLE` | Baseline not synced or metadata schema mismatch | Verify Liquibase metadata and connection |
| Checksum mismatch after editing baseline | Changeset already synced/deployed was edited | Keep baseline immutable; use a new changeset |
| Manual DDL absent from changelog | Drift from tools outside Liquibase | Classify and bring into baseline/correction via review |
| User cannot read catalogs | Insufficient metadata privileges | Grant appropriate read rights; never escalate blindly |
| Synced wrong database | Wrong JDBC URL/profile | Verify endpoint via identification query before writing |

## 28. Hands-On Exercise: Adopting an Existing PostgreSQL Database

**Context:** a legacy PostgreSQL database already has table **`legacy_customer`** with columns **`id`**, **`email`**, and an index. The team wants to manage it going forward with Liquibase.

**Constraint:** use only a test database or authorized copy; never run sync operations against live production in this exercise.

### 28.1. Step 1 — Inspect the Database

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS connected_user;
~~~

Inspect tables/columns:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'legacy_customer'
ORDER BY ordinal_position;
~~~

Inspect indexes:

~~~sql
SELECT
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'legacy_customer';
~~~

Record the findings as the current baseline.

### 28.2. Step 2 — Create the Baseline Changelog

Illustrative YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-legacy-customer"
      author: "adoption-team"
      dbms: postgresql
      changes:
        - createTable:
            schemaName: public
            tableName: legacy_customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
      rollback:
        - dropTable:
            schemaName: public
            tableName: legacy_customer
~~~

The changelog describes an existing object. The `dropTable` rollback here only illustrates change expressiveness; **never run rollback on a database containing data you must keep**.

### 28.3. Step 3 — Validate and Reconcile

~~~bash
liquibase --changelog-file=db/changelog/baseline.yaml validate
~~~

Run `diff` with clearly oriented reference/target, or cross-check catalogs directly. Confirm equivalent data types, nullability, primary key, indexes, and schema. If discrepancies exist, fix the changelog or align the baseline per approved state.

### 28.4. Step 4 — Preview Planned Sync SQL

~~~bash
liquibase --changelog-file=db/changelog/baseline.yaml changelog-sync-sql
~~~

Proceed only if supported by your version and the output records strictly baseline changesets. If no preview command is available, use the verification method documented for your version and review the sync command scope.

### 28.5. Step 5 — Run `changelog-sync`

~~~bash
liquibase --changelog-file=db/changelog/baseline.yaml changelog-sync
~~~

This command does not recreate `legacy_customer`. It records the baseline changeset as processed in Liquibase metadata.

### 28.6. Step 6 — Verify Post-Sync

~~~bash
liquibase --changelog-file=db/changelog/baseline.yaml history
liquibase --changelog-file=db/changelog/baseline.yaml status --verbose
~~~

Check `DATABASECHANGELOG` and catalogs:

- Is the exact baseline identity present?
- Is `legacy_customer` intact?
- Are indexes and constraints unchanged?
- Were any non-baseline changesets synced?
- Does `status` accurately report unsynced changesets?

### 28.7. Step 7 — Add a New Migration

Post-baseline, add a new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "release-001-add-customer-status"
      author: "adoption-team"
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: legacy_customer
      changes:
        - addColumn:
            schemaName: public
            tableName: legacy_customer
            columns:
              - column:
                  name: status
                  type: varchar(24)
      rollback:
        - dropColumn:
            schemaName: public
            tableName: legacy_customer
            columnName: status
~~~

Run `status` and `update-sql` to confirm the new changeset is pending and the planned SQL is right. Only then run `update` on the test database.

**Expected outcome:** Liquibase has adopted the legacy structure via the baseline; the new `status` change deploys cleanly through normal `update`.

## 29. Advanced Exercise: Catching Accidental Sync of Future Changesets

Suppose a changelog contains:

~~~text
baseline-001-create-customer
baseline-002-create-orders
release-001-add-discount-column
~~~

The legacy database already has `customer` and `orders`, but lacks `discount`.

**Tasks:**

1. If `changelog-sync` runs across the entire changelog, what could happen?
2. Why must `release-001` stay outside the sync scope?
3. What check detects this problem before metadata is written?
4. After syncing the baseline, what should `status` report?
5. If `release-001` was already synced by mistake, how do you handle it?

**Hints:**

- Sync could record the non-existent release changeset as processed.
- Separate a standalone baseline changelog or constrain with verified filters.
- Inspect `changelog-sync-sql` beforehand.
- Verify catalogs and history post-sync.
- If mis-synced, halt rollout, inspect metadata/schema, and test reconciliation on a database copy; do not immediately delete history manually.

## 30. Self-Check Questions

**1. Does `changelog-sync` create tables in a legacy database?**

No. The command records changesets as processed; it does not execute `CREATE TABLE` or internal changes.

**2. When should `changelog-sync` be run?**

When the database already matches the state of the baseline changesets in the selected scope and the team has reconciled and approved it.

**3. Why preview `changelog-sync-sql` beforehand?**

To catch the exact scope of changesets about to be recorded and prevent accidentally syncing future migrations or targeting the wrong metadata.

**4. Can `changelog-sync` initialize a schema on an empty database?**

No. Use `update` to execute schema-creation changesets on an empty database.

**5. Does `generate-changelog` create a finished baseline?**

Never assume so. It generates a starting point from objects Liquibase can reverse-engineer; you must review and add missing objects/attributes.

**6. Are `diff` and `diff-changelog` the same?**

No. `diff` compares and reports differences; `diff-changelog` generates a changelog representing changes along the chosen reference/target direction.

**7. If a table exists yet lacks a foreign key, should you sync the table-creation changeset?**

Do not decide based solely on `tableExists`. Verify the entire structure and decide on the baseline or corrective steps before syncing.

**8. Why inspect `DATABASECHANGELOG` after syncing?**

To verify the right changeset identities were recorded and no future or out-of-scope changesets were marked by mistake.

**9. Post-sync, should you edit a baseline changeset to update the schema?**

Never edit casually. Author a new changeset for subsequent changes to keep history and checksums consistent.

**10. Why test `update` on an empty database?**

To prove the baseline can recreate the schema from scratch rather than merely mirroring an existing legacy database.

**11. What if history lists a changeset yet the object is missing?**

Possible causes include mistaken sync, schema drift, or mismatched metadata. Inspect catalogs, identities, and artifacts before reconciliation.

**12. Can you copy `DATABASECHANGELOG` from production to staging?**

No. Each database must be managed and reconciled individually; never copy history metadata to simulate state.

## 31. Approval Checklist for Baselining via `changelog-sync`

- [ ] Verified exact DBMS, version, URL, database, schema, and user.
- [ ] Approved copy/snapshot or recovery plan is ready.
- [ ] Inventoried tables, columns, constraints, indexes, views, routines, triggers, sequences, partitions, and permissions in scope.
- [ ] Separated schema baseline from reference data and operational data.
- [ ] Baseline changelog authored from live state or verified DDL documentation.
- [ ] Reviewed objects that `generate-changelog`/`diff` cannot fully represent.
- [ ] Reference/target orientation of `diff` and `diff-changelog` is correct.
- [ ] All differences classified: fix, accept, or manage separately.
- [ ] Baseline clearly separated from future migrations.
- [ ] `ID`, `AUTHOR`, `FILENAME`/`logicalFilePath` are stable.
- [ ] Preconditions are not misused as a full schema comparison.
- [ ] Ran `validate`.
- [ ] Reviewed `changelog-sync-sql` if supported by version.
- [ ] Synced changeset set includes only pre-existing, approved changes.
- [ ] Confirmed endpoint and metadata schema before writing.
- [ ] No competing Liquibase processes running concurrently.
- [ ] Ran `changelog-sync` individually on each adopted database.
- [ ] Read `history` and queried `DATABASECHANGELOG` post-sync.
- [ ] Verified actual catalogs/schemas remain unchanged aside from Liquibase metadata.
- [ ] Future changesets remain pending.
- [ ] Tested `update` of the full changelog on a separate empty database.
- [ ] Verified checksums and kept baseline immutable post-adoption.
- [ ] Retained adoption logs, artifact hash, timestamp, approver, and reconciliation results.
- [ ] Never manually edited `DATABASECHANGELOG` to hide discrepancies.
- [ ] CI/CD and Spring Boot use matching artifacts, datasources, and metadata configs.

**Conclusion:** **`changelog-sync`** is an essential baseline-recording step when adopting legacy databases: once you verify the live schema matches the changelog, Liquibase can mark baseline changesets as processed without re-running DDL. Safety hinges on inventory thoroughness, reference/target direction, synced changeset scope, and verifying both `DATABASECHANGELOG` and live catalogs. Separate the baseline from future migrations, preview sync SQL before writing history, test building a fresh database with `update`, and keep the baseline stable. Both legacy and fresh databases can then share one clear, verifiable migration history across environments.
