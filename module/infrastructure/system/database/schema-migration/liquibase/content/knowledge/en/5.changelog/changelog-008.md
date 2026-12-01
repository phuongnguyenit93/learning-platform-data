# Avoiding Circular References, Duplicate Loads, and Implicit Dependencies in Liquibase Changelogs

## 1. Why Does Changelog Structure Affect Migration Safety?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**; they also practice verifying migrations, rollbacks, multi-environment coordination, and integrating with Spring Boot or CI/CD. Even a changeset with valid SQL can cause an incident if **the organization of changelog files** causes it to load out of order, load multiple times, or depend on an undeclared condition.

Liquibase allows a root changelog to load child files via `include` or `includeAll`. As the number of files grows, this is no longer merely splitting a document: file-loading relationships form a **reference graph**, and graph expansion order determines the order in which Liquibase evaluates changesets. Three major error classes are:

| Error Class | Characteristics | Common Consequences |
|---|---|---|
| Circular reference | A loads B, B loads C, and C loads A back, directly or indirectly | Changelog cannot expand normally; parsing/loading errors or unbounded recursion depending on version and include method |
| Duplicate load | One file or one business change enters the load stream via multiple paths | Duplicate changeset identifiers, changes recognized as new changesets due to differing paths, or DDL/DML execution errors |
| Implicit dependency | Changeset B requires A's outcome, yet that relationship relies only on filename, environment state, or luck | B runs before A, migration fails on a fresh database, or staging succeeds while production fails |

**Design goal:** one changelog with a clear entry point; every file loaded through a single intentional path; stable changeset identities; explicit and verified dependency order; and reproducible results on both a clean database and a database with existing deployment history.

## 2. Understanding `include`, `includeAll`, and the Reference Graph Properly

### 2.1. `include`: Declaring Explicit Paths

In a YAML changelog, `include` loads a specific changelog file. Example:

```yaml
# db/changelog/db.changelog-master.yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-order-fk.yaml
      relativeToChangelogFile: true
```

The declaration order of `include` entries is the order in which Liquibase expands files and evaluates their changesets. Here, table-creation changes precede the foreign-key addition. `relativeToChangelogFile: true` instructs Liquibase to resolve child paths relative to the changelog containing the `include` entry, reducing sensitivity to the CLI working directory.

`include` fits when order is a business requirement—such as creating a table before adding constraints or creating a new column before backfilling data. The trade-off is updating the root changelog whenever adding a new file; that is also an opportunity to review ordering explicitly.

### 2.2. `includeAll`: Loading by Directory

`includeAll` loads resources inside a specified directory. For example:

```yaml
# db/changelog/db.changelog-master.yaml
databaseChangeLog:
  - includeAll:
      path: changes/release-01
      relativeToChangelogFile: true
```

Liquibase normally sorts resources found by `includeAll` by name, ascending by default, prior to processing. Specific filtering and sorting options vary by version. When using `includeAll` for order-sensitive migrations, verify the **exact discovered list and load order** in your actual Liquibase version rather than treating OS filesystem order as authoritative.

The major risk with `includeAll` is that a new file accidentally placed in the directory automatically joins the migration flow. Another aggregator file, a previously included changelog, or an unexpectedly named file can alter the load graph. `includeAll` is helpful for independent changeset groups with tightly governed directory structures; complex dependencies should use `include` with explicit ordering.

### 2.3. Illustrating Good and Bad Load Graphs

An easily managed graph normally has **one root changelog** and each changeset file appears **once in the load stream**:

```mermaid
flowchart TD
    M[db.changelog-master.yaml] --> A[release-01.yaml]
    M --> B[release-02.yaml]
    A --> A1[001-create-customer.yaml]
    A --> A2[002-create-order.yaml]
    B --> B1[003-add-order-fk.yaml]
```

Conversely, the graph below contains both duplicate-load branches and the potential for a cycle if a child file references back to a parent file:

```mermaid
flowchart TD
    M[master.yaml] --> A[release.yaml]
    M --> C[003-fk.yaml]
    A --> C
    A -.-> M
```

Two paths—`master → 003-fk` and `master → release → 003-fk`—cause one file to appear twice. The `release → master` edge (dashed) closes a cycle if added. **An acyclic graph is still not enough:** if two branches both point to the same leaf file, duplicate loading still exists. Good practice is defining *a single designated location responsible for loading each change file*.

## 3. Circular References: Recognition, Causes, and Prevention

### 3.1. Direct and Indirect Cycles

A direct cycle occurs when file A loads itself. An indirect cycle occurs when A loads B, B loads C, and C loads A back. Erroneous example:

```yaml
# db/changelog/db.changelog-master.yaml
databaseChangeLog:
  - include:
      file: releases/release-01.yaml
      relativeToChangelogFile: true
```

```yaml
# releases/release-01.yaml -- WRONG
databaseChangeLog:
  - include:
      file: ../db.changelog-master.yaml
      relativeToChangelogFile: true
```

When expanding from master, the loader loops back to master instead of terminating at a leaf file. A subtler case occurs when `includeAll` scans a directory containing the parent file itself, or scans into a subdirectory holding an `include` pointing back upward.

Cycle-detection behavior depends on `include` vs. `includeAll` and the Liquibase version. For `includeAll`, some versions provide cycle detection and error-reporting options; never assume that mechanism catches every cycle created by `include`. A cycle can trigger deep recursion errors or file-loading failures. Therefore, inspecting the reference graph during code review remains essential.

### 3.2. Designing a Strictly One-Way Hierarchy

Assign clear roles to file layers:

```text
db/changelog/
  db.changelog-master.yaml       # Single entry point
  releases/
    release-01.yaml              # Loads only child files for release-01
    release-02.yaml
  changes/
    001-create-customer.yaml     # Leaf changelog containing changesets
    002-create-order.yaml
    003-add-order-fk.yaml
```

A crucial convention is that **lower-tier changelogs never reference higher-tier changelogs**. Master loads releases; releases load changeset files; leaf files define changesets and never include master or parent releases back. If a change relates to multiple releases, do not let multiple releases `include` that file. Decide which release owns the changeset and include it exactly once.

When adding an `include`, ask: "Is there any path from the target file back to the file containing this `include`?" If yes, the new edge creates a cycle. Also ask: "Does the target file already appear along another branch from master?" If yes, fix the structure to prevent duplicate loading.

### 3.3. Avoid Letting `includeAll` Scan the Entry Point Itself

Never place the master changelog inside a directory that master itself scans with `includeAll`. If you need to auto-load multiple files, create a directory **strictly for intended child files**, separate from master and higher-level aggregator changelogs. Extension, depth, or sort filters help constrain resources; still, isolating directories and maintaining a single entry point remain far easier to audit.

If changing directory layout after deployment, also weigh changeset identity stability: moving files can change the `FILENAME` stored in `DATABASECHANGELOG`. Avoid treating "cleaning up folders" as an inherently harmless edit.

## 4. Duplicate Loads: One File Loaded Twice and Changes Executed Twice

### 4.1. Scenarios That Cause Duplicate Loads

Common cases include:

1. Master directly `include`s file A while also `include`ing an aggregator file that `include`s A.
2. Master uses `includeAll` scanning `changes/`, while a separate `include` directive also points to a file inside that folder.
3. Two changelogs owned by different teams both load a shared change file.
4. One file is referenced via two inconsistent paths or logical names; Liquibase may recognize the same content under distinct changeset identities.
5. A changeset is copied into a new file with identical or altered `id` and `author` yet still performs the exact same business change.

Example **to avoid**:

```yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-order-fk.yaml
      relativeToChangelogFile: true
```

File `003-add-order-fk.yaml` already falls under `includeAll`; the `include` entry below causes it to appear a second time in the load graph.

### 4.2. Changeset Identity: `id` + `author` + File Path

Liquibase tracks executed changesets in `DATABASECHANGELOG`. A changeset's standard identity derives from **`id`, `author`, and `filename`/changelog file path**, taking `logicalFilePath` into account if configured. A safe mental model is:

```text
changeset identity = (id, author, changelog file identity)
```

For example, these two files can be treated as **two distinct changesets** despite sharing the same `id` and `author` because their file identities differ:

```text
db/changelog/release-01/001-create-customer.yaml
db/changelog/release-02/001-create-customer.yaml
```

If both create the `customer` table, the second execution may fail with "table already exists." Conversely, if one file is loaded twice under the same identity, validation may flag duplicate identifiers. Never rely on an assumption that "if Liquibase sees it already ran, it will definitely skip every copy," because outcomes depend on how files are referenced, logical identifiers, and the current version's duplicate-checking behavior.

`runAlways` and `runOnChange` govern re-execution conditions for a changeset with existing history; they are **not** tools for fixing a file loaded from two branches. Likewise, preconditions check database state prior to execution but do not fix a changelog tree with duplicate load paths.

### 4.3. `logicalFilePath` Keeps Identity Stable, When Used Intentionally

When moving or renaming a changelog file after deployment, the new path can cause Liquibase to treat an old changeset as new. `logicalFilePath` provides a stable logical identity decoupled from physical location. Example in a changelog supporting this attribute:

```yaml
databaseChangeLog:
  - changeSet:
      id: create-customer
      author: database-team
      logicalFilePath: db/changelog/legacy/001-create-customer.yaml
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
```

The logical path in the example must match the identity Liquibase previously recorded if the goal is preserving history; never pick an arbitrary new value and assume history stays continuous. Attribute placement and `logicalFilePath` inheritance across `include`/`includeAll` vary by Liquibase version, so check documentation for your actual version.

Never assign the same `logicalFilePath` to distinct changeset sets simply to dodge path errors. Doing so risks identity collisions, complicates checksum analysis, or causes old changes to be misinterpreted. `logicalFilePath` is a controlled identity-management tool, not a "deduplication" shortcut.

### 4.4. Single Source of Ownership for Business Changes

Every schema or data change must have one responsible changeset, one consistent identifier, and one load path from master. If two teams both need the `customer` table, never duplicate two identical `createTable` changesets across two modules. Place the table-creating changeset in the schema-owning branch, and ensure the other team's changeset runs after it.

When spotting a duplicate load, fix the reference paths in the changelog first; avoid editing `DATABASECHANGELOG` history or using `onFail: MARK_RAN` preconditions to mask structural bugs. Such workarounds may get past an immediate error yet make fresh environments hard to guarantee.

## 5. Implicit Dependencies: Bugs Not Found in YAML Syntax

An implicit dependency is a schema or data state requirement that the changelog fails to express explicitly and verify consistently. Examples include:

- A foreign-key changeset only works if both parent table, child table, and involved columns already exist.
- A data-update changeset only works after the new column exists and legacy data remains in its expected shape.
- An index-creation changeset depends on column presence, data types, or DBMS-specific characteristics.
- A column-drop changeset depends on the application having stopped using that column.
- A changeset tagged with context `production` relies on prerequisites only created by a changeset carrying context `development`.
- A changeset in `20-add-constraint.yaml` depends on `10-create-table.yaml`, while both files load via unreviewed `includeAll` branches.

Liquibase executes changesets according to the changelog stream and applicable filters; it does not infer a business dependency graph across all changesets. In particular, succeeding on a database that already contains objects **does not prove** the changelog can bootstrap a clean database.

### 5.1. Misordered Include Example

```yaml
# WRONG example: foreign key appears before table creation
databaseChangeLog:
  - include:
      file: changes/030-add-order-customer-fk.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/010-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-create-order.yaml
      relativeToChangelogFile: true
```

Even though filenames carry sequence numbers, the explicit `include` entries above place the foreign key first. Liquibase does not auto-sort `include` lists by numeric prefix. Fix by placing dependencies properly in the load stream:

```yaml
# RIGHT: create tables before adding the foreign key
databaseChangeLog:
  - include:
      file: changes/010-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-create-order.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/030-add-order-customer-fk.yaml
      relativeToChangelogFile: true
```

With `includeAll`, `010`, `020`, `030` prefixes aid name-based sorting; however, if dependencies are complex or span multiple folders, prefer explicit `include`.

### 5.2. Changeset Structure for DDL Dependencies

Example parent table creation changeset:

```yaml
# changes/010-create-customer.yaml
databaseChangeLog:
  - changeSet:
      id: create-customer
      author: database-team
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
      rollback:
        - dropTable:
            tableName: customer
```

Assuming the changeset creating `purchase_order` has also run, the foreign-key changeset now has all prerequisites to execute:

```yaml
# changes/030-add-order-customer-fk.yaml
databaseChangeLog:
  - changeSet:
      id: add-order-customer-fk
      author: database-team
      changes:
        - addForeignKeyConstraint:
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_order_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: purchase_order
            constraintName: fk_order_customer
```

Table/column existence is guaranteed primarily by **changeset ordering** and complete schema construction in the changelog. Notice rollback order typically reverses deployment order: drop the foreign key before dropping the referenced table. Actual rollback behavior still depends on DBMS, data, and operation type, so test on an appropriate database copy.

### 5.3. `preConditions` Are for Protection, Not Hiding Bad Ordering

Preconditions can block a changeset when the database fails required checks. Example checking parent and child tables before adding a foreign key:

```yaml
databaseChangeLog:
  - changeSet:
      id: add-order-customer-fk
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - tableExists:
            tableName: purchase_order
      changes:
        - addForeignKeyConstraint:
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_order_customer
```

This guard stops cleanly with a clear signal when a table is missing, though it does not yet verify the `customer_id` column, data-type compatibility, or existing rows; deeper protection requires adding corresponding checks. More importantly, **never use preconditions to substitute for a missing table-creation step**. If A must precede B, structure the changelog so A appears before B. When prerequisites fail, `HALT` is generally safer than silently using `MARK_RAN` on mandatory migrations; choose the `onFail` policy deliberately.

### 5.4. Contexts and Labels Can Create Uneven Dependencies Across Environments

Contexts and labels help select changesets per environment or purpose. Yet filtering out a prerequisite change while allowing dependent changes to run leaves the execution graph incomplete.

For example, a `createTable` changeset runs only under context `development`, while a changeset adding a column or foreign key has no context restriction. On a dev database where the table already exists, everything appears fine; on a clean staging/prod database, the table is absent and the downstream changeset fails. Therefore, foundational schema changes should apply consistently or have valid environment equivalents. Contexts/labels fit sample data, environment settings, and explicitly scoped changes far better.

Before merging, test every context/label combination actually used in CI/CD, not merely local machine configurations.

## 6. Changelog Organization Conventions to Curb All Three Error Classes

### 6.1. One Entry Point, One Owner Location per File

You can adopt a layout like:

```text
db/changelog/
  db.changelog-master.yaml
  releases/
    2026-01.yaml
    2026-02.yaml
  changes/
    2026-01/
      001-create-customer.yaml
      002-create-order.yaml
    2026-02/
      001-add-order-customer-fk.yaml
      002-backfill-customer-ref.yaml
```

Master loads releases in order; each release loads the exact `changes/` files belonging to that release; each leaf file holds one or a related group of changesets and never includes master back. If the team chooses `includeAll`, the scanned directory holds only leaf files for that scope and is never concurrently included from another branch.

This is an organizational convention, not a mandatory Liquibase folder layout. Pick the approach with least surprise for the team and apply it consistently so reviewers can read master and understand the entire execution path.

### 6.2. Break Dependencies into Verifiable Steps

For multi-phase changes, split into clear changesets:

1. **Expand:** add new tables/columns backward-compatibly with running applications.
2. **Backfill:** migrate existing data with large-data batching and retry strategies.
3. **Validate:** verify data completeness using SQL queries, preconditions, or appropriate external checks.
4. **Switch:** deploy the application version that switches reads/writes to the new structure.
5. **Contract:** drop old columns/tables only after confirming zero remaining application dependencies and preparing rollback or forward-fix plans.

These steps do not necessarily occur in a single `update` run: timing depends on application releases, cutover windows, and data volume. Never infer from a filename that a step is complete; verify conditions, deployment state, and history before running the next step.

### 6.3. Be Careful When Renaming, Moving, or Merging Files

Once a changeset is deployed, Liquibase uses history and checksums to determine execution status. Changing a file path can alter changeset identity; editing executed changeset content can trigger checksum mismatches or unintended re-execution under special settings. Therefore:

- Prefer adding new changesets to adjust schema rather than editing deployed changesets.
- If a file move is unavoidable, plan to preserve `logicalFilePath` matching old history and test against a database copy with deployment history.
- Never alter `id`/`author` merely to bypass duplicate-load or checksum errors.
- Never use `clear-checksums`, edit `DATABASECHANGELOG`, or delete metadata as a routine fix for reference-structure problems.

Passing on a clean database only proves fresh initialization works; passing on a database with existing history verifies compatibility with prior migrations. Both scenarios are mandatory.

## 7. Verifying the Load Graph and Ordering Before Deployment

### 7.1. Static Review from the Root Changelog

Before running Liquibase, map the reference edges `file A → file B` across all `include` and `includeAll` entries in the root changelog. For `includeAll`, inspect the actual set of files discovered under your current version and settings. Check:

1. Does any file point to itself or an ancestor in the reference chain?
2. Is any leaf file reachable from master via two distinct branches?
3. Did master or an aggregator changelog accidentally end up inside an `includeAll` directory?
4. Do multiple files define the same business change despite differing `id`/`author` or paths?
5. Does every changeset depending on tables/columns/data appear after its prerequisites under every permitted context/label setup?
6. Did any `logicalFilePath` or path edit cause deployed identities to stop matching old history?

Record review findings in a compact table right in the PR description:

| Change | Prerequisite | Owning File | Verification Method |
|---|---|---|---|
| Add `purchase_order.customer_id` | `purchase_order` table exists | `020-add-customer-id.yaml` | `update-sql`, inspect column |
| Create `fk_order_customer` | `customer` table and `customer_id` column exist, valid data | `030-add-order-customer-fk.yaml` | `validate`, verify FK data |
| Drop old column | Application switched to new column | `040-drop-legacy-column.yaml` | App compatibility test, rollback plan |

### 7.2. Using the CLI to Verify Under Target Environment Settings

With the chosen connection settings and root changelog, run this verification sequence on a test database:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

`validate` catches several classes of changelog structure and changeset identity errors; circular references often surface during load/parse, yet **never rely solely on validate to prove all business dependencies are sound**. `status --verbose` lists changesets pending on the connected database; `update-sql` lets you review planned SQL and statement order. Exact commands and flag syntax depend on Liquibase version—check `liquibase --help` when needed.

Clean SQL generation from `update-sql` does not guarantee execution succeeds on the real DBMS, since permissions, existing rows, locking, DDL transaction behavior, and runtime conditions still apply. After static checks, execute against both a **fresh database** and a **database copy carrying existing history**, as change scope requires.

### 7.3. Verifying History After Execution

Once migrations run on a test environment, inspect `DATABASECHANGELOG`. On DBMSs supporting standard syntax, a reference query is:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED,
       ORDEREXECUTED, MD5SUM, EXECTYPE
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

Inspect `FILENAME` to verify stored file identity; inspect `ID` and `AUTHOR` to identify changesets; and inspect `EXECTYPE` and `MD5SUM` to check execution type and checksums. Actual schema/table names may be configured differently—adjust the query for your DBMS and metadata schema. History rows should be cross-checked against real database object states, especially when a changeset performs non-transactional DDL or large data migrations.

### 7.4. Accounting for `DATABASECHANGELOGLOCK` in Parallel CI/CD

Liquibase's lock serializes runners sharing the `DATABASECHANGELOGLOCK` table, preventing two runners from executing migrations concurrently against the same metadata. However, the lock **does not fix** circular references, eliminate duplicate file loads, or supply missing business dependencies. If two pipelines run different changelog artifacts, the second runner can still apply an unintended order or changeset set. Therefore, govern released artifacts, environment configuration, load paths, and locks as complementary safeguards.

## 8. Diagnosing Common Errors

| Symptom | Likely Cause to Check | Preferred Resolution |
|---|---|---|
| Changelog parsing loops/deep recursion | A loads B and B points back to A; `includeAll` scans master | Map reference graph, remove circular edges, and isolate leaf folder |
| `validate` reports duplicate changeset ID | File loaded twice under same identity or duplicated content | Remove redundant load path and assign single owner; do not randomize `id` |
| "Table already exists" despite prior migration | Duplicate changeset has different path/identity, or table created manually | Compare `DATABASECHANGELOG` with actual schema and inspect include branches |
| "Relation/column does not exist" | Misordered prerequisites, context filtered out base change, clean DB not bootstrapped | Fix include order, add prerequisite changeset, and test all context/label combos |
| Works locally, fails in production | Differing file list, artifact, search path, context/label, or DB history | Compare exact packaged changelog artifacts and effective configs across environments |
| Pending changesets reappear after directory change | `FILENAME` changed without a `logicalFilePath` plan | Inspect stored identity; design history-preserving plan before deploying |
| Rollback fails dropping table/column | Foreign key or data dependencies not reversed in order | Review rollback path and test on database with representative real data |

When troubleshooting incidents, leave historical records intact for investigation. Directly editing `DATABASECHANGELOG` or marking changesets as run destroys evidence and causes environments to diverge. Only intervene in metadata after evaluating impact and preparing a controlled recovery plan.

## 9. Real-World Scenario: Adding a Foreign Key Across Releases

A team has three changesets: `A` creates `customer`, `B` creates `purchase_order`, and `C` adds the foreign key from `purchase_order.customer_id` to `customer.id`. Initially A and B live in `release-01.yaml`; C lives in `release-02.yaml`. When a developer adds C directly to master via `include` while keeping `includeAll` scanning all files in `releases/`, C gets loaded twice if `release-02.yaml` also loads it. If C is instead moved to a new file without preserving historical identity, Liquibase may treat C as a brand-new changeset even though the foreign key already exists in the database.

The proper resolution analyzes **two dimensions**:

1. **Load graph:** master loads only `release-01.yaml` then `release-02.yaml`; C belongs solely to `release-02.yaml`; A and B belong solely to `release-01.yaml`.
2. **Dependency graph:** C depends on A, B, and the `customer_id` column; the release holding C must follow the changesets providing those prerequisites.
3. **Historical identity:** if A/B/C are already deployed, keep `id`, `author`, and logical file identity intact; test any file moves against a database with real history.
4. **Environment configuration:** ensure contexts/labels do not omit A or B while letting C run.
5. **Verification:** run `validate`, `status`, and `update-sql` with target config, review ordered SQL, and execute on both a clean database and an upgraded database copy.

By doing so, the team resolves duplicate loads, execution order, and migration history continuity together. Adding a `foreignKeyConstraintExists` precondition to skip C does not fix C being declared twice or A/B missing on a fresh environment.

## 10. Pre-Merge Changelog Checklist

- [ ] Master changelog is the agreed entry point; lower-tier files never include master or ancestors back.
- [ ] No direct or indirect cycles exist across `include` and `includeAll` branches.
- [ ] Each leaf file belongs to exactly one load path from master; never both `includeAll` and explicit `include` for the same file.
- [ ] Every business change has one clear owning changeset; equivalent DDL/DML is never copy-pasted for reuse.
- [ ] `id`/`author`/file identity remain stable for deployed changesets; any file moves include a `logicalFilePath` plan where needed.
- [ ] Explicit `include` order or `includeAll` sorting is verified for the DBMS and Liquibase version in use.
- [ ] Prerequisites regarding tables, columns, data, and application versions are explicitly documented and controlled.
- [ ] Context/label combinations used across development, staging, and production do not drop prerequisite changesets.
- [ ] Preconditions guard execution appropriately rather than masking duplicate load paths or missing migrations.
- [ ] `validate`, `status --verbose`, and `update-sql` have been reviewed against target configuration and actual artifacts.
- [ ] Tested on both a clean database and a database copy with history when changes touch older migrations.
- [ ] Verified rollback path, constraint teardown order, and forward-fix plans for changes that cannot be safely undone.

Good changelog design makes Liquibase process changesets **predictably**: no backward reference edges, no multiple load paths to the same change, and no critical prerequisites living only in the author's head. Within the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` workflow, these conventions combine with checksums, `DATABASECHANGELOG` history, preconditions, SQL inspection, and CI/CD pipelines so migrations can be explained, verified, re-run in appropriate environments, and recovered when failures occur.
