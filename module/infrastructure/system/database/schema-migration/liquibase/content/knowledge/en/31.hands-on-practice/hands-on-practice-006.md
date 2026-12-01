# Simulating Branch Conflicts and Managing Migration Order

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This hands-on practice simulates a scenario where multiple development branches modify the database concurrently, then get merged and must deploy in a consistent order.

Migration conflicts can occur even when a Git merge succeeds cleanly. Two branches may add the same column, create two equivalent indexes, or one branch may add a foreign key depending on a table another branch has not created yet. A changeset may pass when run in isolation on its branch database, yet fail once all changes are assembled into the release root changelog.

Three classes of issues must be distinguished:

1. **Source code conflicts:** Git cannot automatically merge changelog content or root includes.
2. **Identity/history conflicts:** two changesets share the same Liquibase identity with different contents, or a changelog path changed.
3. **Database semantic conflicts:** changesets have distinct identities yet affect the same object, or execution order violates dependencies.

The goal is to simulate these scenarios, determine dependency ordering, merge changelogs safely, and verify the exact same artifact against both fresh databases and databases with existing history.

## 1. Branch Development and Migration Model

A team may develop features in parallel against the same schema. Each branch typically contains application code alongside one or more changesets.

Example:

~~~text
main
 |
 +-- feature/order-status
 |      +-- add delivery_status column
 |      +-- update code writing status
 |
 +-- feature/order-status-check
 |      +-- add CHECK on delivery_status
 |      +-- assumes column already exists
 |
 +-- feature/customer-index
        +-- create index on orders.customer_id
~~~

Upon merging, changes cannot simply be combined syntactically. They must be ordered so that:

- Referenced objects already exist.
- Columns and data types match assumptions of dependent changesets.
- Constraints are created only after data satisfies conditions.
- Indexes are not duplicated or misdefined.
- Already-deployed changesets have immutable contents.
- Every environment receives the exact same reproducible migration sequence.

### 1.1. A Git Branch Is Not a Migration Lifecycle

A Git branch scopes source development. Liquibase history lives inside each target database. Creating, renaming, or deleting a branch does not automatically alter DATABASECHANGELOG.

If a branch already ran migrations against a shared database, that database holds real state. Deleting the branch or resetting commits does not undo DDL/DML. Before merging or rebasing, identify where the branch was deployed and which changesets ran.

### 1.2. Distinguishing Isolated vs. Shared Environments

| Environment Type | Usage | Merge Implications |
|---|---|---|
| Ephemeral per-branch database | Created fresh and torn down after tests | Can be reset when branch changes; never treat its history as production history |
| Shared integration database | Multiple branches deploy together | High risk of schema/history conflicts; requires release coordination |
| Release staging | Runs merged artifact | Must follow official changeset sequence |
| Production | Receives only approved artifacts | Never edit deployed history; use forward-fixes when needed |

Prefer isolated databases per branch when testing parallel migrations. If sharing an integration database is unavoidable, establish rules for which branches may deploy, schema naming, and post-test cleanup.

## 2. Three Classes of Conflicts to Recognize

### 2.1. Git Conflicts

Two branches editing the same root changelog or YAML file can produce conflict markers. Example:

~~~text
<<<<<<< feature/order-status
- include:
    file: db/changelog/orders/add-delivery-status.yaml
=======
- include:
    file: db/changelog/orders/add-order-state.yaml
>>>>>>> feature/order-state
~~~

These markers render YAML invalid and must never leak into an artifact. Resolving conflicts requires keeping every necessary include in the right order without dropping changesets.

### 2.2. Liquibase Identity Conflicts

Liquibase identifies changesets using an identity tuple typically consisting of `id`, `author`, and changelog file path (logical path). If two branches use the same `id`, `author`, and path with different contents, a database that already ran one branch will hit a checksum mismatch when receiving the other branch's artifact.

For example, both branches create:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-120-add-delivery-status
      author: team-orders
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: delivery_status
                  type: VARCHAR(20)
~~~

The other branch uses the same `id`/`author`/`path`, but defines `VARCHAR(30)` or adds a different default. This is a history conflict, not merely a Git conflict.

Never resolve this by editing `MD5SUM`, running `clear-checksums`, or deleting DATABASECHANGELOG rows to force Liquibase to accept new content. First determine which databases executed which version.

### 2.3. Schema Semantic Conflicts

Two changesets may have different IDs yet both add the `delivery_status` column. Liquibase treats them as distinct changesets, while the database can create the column only once.

For example:

- Branch A adds `delivery_status VARCHAR(20)`.
- Branch B adds `delivery_status VARCHAR(30) DEFAULT 'PENDING'`.

When executed sequentially on an empty database, the second changeset fails because the column already exists. Similarly, if one branch creates an index before the other creates the column, migration fails due to an unmet dependency.

This is a business/schema conflict. Git cannot detect it via line-by-line text diffs.

## 3. Understanding Changeset Identity and Checksums

A changeset typically comprises:

- `id`: identifier chosen by the development team.
- `author`: author or owning team.
- `filepath`/`logicalFilePath`: changelog path used for identification.
- Change definitions and attributes affecting the checksum.
- Context, labels, DBMS filters, and related execution attributes.

Two changesets sharing the same `id` but differing in `author` or file path can be treated by Liquibase as separate identities. However, do not rely on path differences to avoid collisions. Establish a traceable naming convention unique within the module.

### 3.1. ID Naming Conventions

Example:

~~~yaml
- changeSet:
    id: ORD-1842-001-add-delivery-status
    author: team-orders
    changes:
      - addColumn:
          schemaName: app
          tableName: orders
          columns:
            - column:
                name: delivery_status
                type: VARCHAR(20)
~~~

You can include a ticket/feature key, domain, and sequence number. The aim is to reduce the chance of two branches generating identical IDs while tracing each changeset back to its requirement and owner.

An ID convention does not replace semantic review. Two distinct IDs can still try to create the same object.

### 3.2. File Path and logicalFilePath

Moving changelog files alters changeset identity unless the logical path stays stable. When refactoring directories, verify how your Liquibase version handles `logicalFilePath` and existing history.

Do not rename or move already-deployed files without a compatibility plan. When preserving historical identity is required, verify `logicalFilePath` configuration against a copy of the database before merging.

### 3.3. Checksum Mismatch After Merge

When Liquibase reports a checksum mismatch:

1. Identify the changeset `id`, `author`, and `filename`.
2. Read the stored checksum in DATABASECHANGELOG.
3. Compare current artifact contents against the released version.
4. Determine which branch deployed and which environments are affected.
5. Check whether a historical changeset was edited, its path changed, or property substitutions shifted.
6. Choose to restore the original content or create a new changeset.

A checksum mismatch is a signal to investigate history immutability. Do not suppress the warning before understanding its origin.

## 4. Representing Dependencies Between Changesets

Migration order must follow dependency relationships rather than commit timestamps or branch names.

Example:

~~~text
Create customers table
          |
          v
Create orders table
          |
          v
Add orders.delivery_status
          |
          +------------------+
          |                  |
          v                  v
Backfill status       Create supporting index
          |                  |
          v                  |
Validate status             |
          |                  |
          v                  |
Add CHECK / NOT NULL         |
          |                  |
          +---------+--------+
                    |
                    v
             Add foreign key
                    |
                    v
             Application switch
~~~

This diagram is illustrative. In practice, indexes may be needed before or after an FK depending on DBMS/workload; constraints may be added `NOT VALID` and validated later. Model your actual dependencies.

### 4.1. Dependency Graph

Each changeset can be represented as a node. An edge A → B means B may execute only after A completes.

Example:

| Changeset | Depends On | Rationale |
|---|---|---|
| create-customers | None | Creates parent table |
| create-orders | None | Creates initial child table |
| add-delivery-status | create-orders | Column must be added to existing table |
| backfill-delivery-status | add-delivery-status | Column must exist |
| add-status-check | backfill-delivery-status | Data must satisfy condition |
| add-orders-customer-fk | create-customers, create-orders | Both tables and parent key must exist |

A valid order is a topological ordering of the dependency graph. If the graph has a cycle, revisit the design or split changes across phases.

### 4.2. Commit Order Is Not Execution Order

A branch merged later might hold changesets that must run earlier because they create foundational objects. Commit time is not a dependency criterion.

The root changelog must express execution order explicitly. Never rely on pull request merge order to implicitly define database order.

## 5. Organizing the Root Changelog for Branch Merges

For critical changes, explicit includes make execution order obvious to reviewers:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/00-foundation/create-customers.yaml
      relativeToChangelogFile: false

  - include:
      file: db/changelog/00-foundation/create-orders.yaml
      relativeToChangelogFile: false

  - include:
      file: db/changelog/10-orders/add-delivery-status.yaml
      relativeToChangelogFile: false

  - include:
      file: db/changelog/20-orders/backfill-delivery-status.yaml
      relativeToChangelogFile: false

  - include:
      file: db/changelog/30-orders/add-status-constraint.yaml
      relativeToChangelogFile: false
~~~

Illustrative paths must match the resource root and actual artifact structure. If using `relativeToChangelogFile`, verify resolution relative to file location.

### 5.1. One Changelog File per Feature

Each feature can live in its own file:

~~~text
db/changelog/
  db.changelog-master.yaml
  00-foundation/
    create-customers.yaml
    create-orders.yaml
  10-orders/
    add-delivery-status.yaml
    backfill-delivery-status.yaml
    add-status-constraint.yaml
  20-customer/
    create-customer-index.yaml
~~~

This reduces file conflicts when multiple branches add separate files. The root changelog still needs merging and review to lock in execution order.

### 5.2. includeAll and File Ordering

`includeAll` is convenient when a folder holds many files, but resolution order can depend on filenames, resource accessors, and Liquibase version behavior. When order is dependency-critical, prefer explicit `include`s or strict ordered naming conventions, then verify via SQL preview.

Do not name files casually and assume every OS filesystem returns the same sort order. Verify actual order inside the packaged artifact running in CI and production.

### 5.3. Avoid Including the Same Changelog Multiple Times

A file included repeatedly or reachable through multiple branches of a changelog tree can cause confusing behavior, duplicate errors, or ambiguity for reviewers. Maintain one canonical root and one clear include path per file.

## 6. Hands-on Scenario: Branch B Depends on Branch A

Suppose Branch A adds the `delivery_status` column. Branch B adds a CHECK constraint relying on that column.

**Branch A:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ORD-1842-001-add-delivery-status
      author: team-orders
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: delivery_status
                  type: VARCHAR(20)
~~~

**Branch B:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ORD-1850-001-add-delivery-status-check
      author: team-orders
      changes:
        - sql:
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT ck_orders_delivery_status
              CHECK (delivery_status IN ('PENDING', 'SHIPPED', 'CANCELLED'));
~~~

If the root changelog includes B before A, a fresh database will report that `delivery_status` does not exist. Including A before B satisfies the structural dependency.

However, the constraint can still fail if existing rows hold other values. Therefore, ordering must also place data backfill/normalization ahead of the enforcement step.

### 6.1. Root Changelog After Merge

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/orders/ORD-1842-add-delivery-status.yaml
  - include:
      file: db/changelog/orders/ORD-1842-backfill-delivery-status.yaml
  - include:
      file: db/changelog/orders/ORD-1850-add-delivery-status-check.yaml
~~~

Filenames are illustrative. Never edit an executed changeset to alter its ID or contents. If a backfill step is needed, create a new changeset/job and place it at the right dependency point in the release.

## 7. Scenario: Two Branches Create the Same Column

Suppose:

- Branch A adds `delivery_status VARCHAR(20)`.
- Branch B adds `delivery_status VARCHAR(30)` with default `PENDING`.

Both changesets have distinct IDs yet create the same column. Once merged, a fresh database runs A and then fails on B because the column already exists.

### 7.1. When Neither Branch Has Deployed

Consolidate the design into one canonical changeset before release. Pick the data type, default, nullability, and semantics matching requirements. Remove the duplicate un-deployed change and update the root changelog.

Once a changeset has deployed to any environment whose history must be preserved, never edit or delete it arbitrarily. Switch to a state-convergence workflow.

### 7.2. When One Branch Has Deployed

Suppose Branch A already ran in staging while Branch B has not. Inspect staging schema and history, then design a new changeset bringing the schema to the final target state. To widen the column or add a default, issue the corresponding `ALTER` rather than re-running `addColumn`.

Keep released changeset A intact. Ensure the release artifact contains A's history followed by the new changeset in order.

### 7.3. When Both Branches Deployed to Different Environments

This is more complex because two databases now diverge in both history and schema. You must:

1. Collect DATABASECHANGELOG from each environment.
2. Compare column definitions, defaults, constraints, and data.
3. Determine which changesets executed in each location.
4. Define the canonical target state.
5. Design convergence changesets guarded by state-checking preconditions.
6. Test against copies of both states.
7. Roll out sequentially and verify history in each environment.

Never mass-apply `MARK_RAN` to paper over differences. Use it only when the exact postcondition already holds and is verified; if definitions differ, perform the actual `ALTER`/repair.

## 8. Scenario: Two Branches Create the Same Changeset Identity

If two branches share the same `id`, `author`, and logical file path with different contents, Liquibase treats them as the same changeset having been modified.

Example:

~~~yaml
# Branch A
- changeSet:
    id: ORD-1900-add-index
    author: team-orders
    changes:
      - createIndex:
          schemaName: app
          tableName: orders
          indexName: idx_orders_created
          columns:
            - column:
                name: created_at
~~~

~~~yaml
# Branch B
- changeSet:
    id: ORD-1900-add-index
    author: team-orders
    changes:
      - createIndex:
          schemaName: app
          tableName: orders
          indexName: idx_orders_customer
          columns:
            - column:
                name: customer_id
~~~

With both definitions at the same logical path, they are not two safe independent changesets. An environment may already store A's checksum; a new artifact carrying B will fail with a checksum mismatch.

Resolution steps:

- Determine where either changeset has already been deployed.
- If deployed nowhere, reconcile content and identity before release.
- If already deployed, keep the released content unchanged and create a new changeset for the missing index.
- Never alter database checksums to turn B into A.
- Test the upgrade path on a database carrying the old history.

## 9. Detecting Conflicts via Schema Inspection

`git diff` shows which files changed, not whether two changesets create the same database object. Combine changelog review with schema verification.

Pull request review questions:

- Do two changesets share a table/column/index/constraint name?
- Do they modify the type or default of the same column?
- Do they alter the same view/function/trigger?
- Does a new changeset reference an object created on another branch?
- Could existing data violate a new constraint?
- Do two changesets seed the same business key?
- Does the root changelog include files in the right order?
- Could context/label/DBMS filters drop a dependency?

You can use snapshot/diff between a baseline database and a post-migration database to spot schema drift. Diff tools do not understand business intent, so reviewers must still verify expected changes.

## 10. Preconditions When Merging Branches

Preconditions can verify that an object exists or data satisfies conditions before running. Example checking a column before adding a constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ORD-1850-002-verify-status-column
      author: team-orders
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: delivery_status
      changes:
        - sql:
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT ck_orders_delivery_status
              CHECK (delivery_status IN ('PENDING', 'SHIPPED', 'CANCELLED'));
~~~

The precondition confirms the column exists, though it does not prove the data type, default, or stored values are right. For critical requirements, verify metadata and data invariants as well.

### 10.1. MARK_RAN Is Not a Merge Conflict Tool

`MARK_RAN` records a changeset as executed even though its change body did not run. If used to skip a colliding changeset, you must prove the existing object matches the exact desired postcondition.

Never use `MARK_RAN` merely because a column already exists. The column might have the wrong type, length, default, or semantics. Weak preconditions combined with `MARK_RAN` yield green history over a broken schema.

### 10.2. onFail and onError

- `onFail`: the precondition evaluated and failed.
- `onError`: an error occurred while evaluating the precondition.

For mandatory dependencies, `HALT` is usually right so execution stops when assumptions fail. `WARN` or `MARK_RAN` demands clear justification and testing across known database states.

## 11. Context, Label, and DBMS Filters in the Dependency Graph

A column-creation changeset might run only under context `dev`, while the constraint changeset runs in `prod`. Then the dependency is absent in the target environment.

Post-merge checks:

- Contexts passed to Liquibase CLI or Spring Boot.
- Label expressions.
- DBMS filters.
- Property substitutions.
- Environment profiles.
- Actual root changelog used.
- Which changesets get filtered out of the execution plan.

Evaluate the dependency graph per environment configuration. Two changesets both sitting in root do not automatically run together everywhere.

Never strip filters just to force a migration through if those filters protect other data or environments. Adjust changeset selection intentionally.

## 12. Handling Changes Already Deployed on Branches or Shared Environments

Before merging a branch with executed migrations, build a state table:

| Environment | Changeset A | Changeset B | Actual Schema |
|---|---|---|---|
| Dev branch A | EXECUTED | Not run | Column type `VARCHAR(20)` |
| Dev branch B | Not run | EXECUTED | Column type `VARCHAR(30)`, default `PENDING` |
| Staging | Not run | Not run | Baseline |
| Production | Not run | Not run | Baseline |

This illustrates diverged state. You cannot assume a single root changelog behaves identically across all databases once histories diverge.

Convergence workflow:

1. Lock down the approved target schema.
2. Identify which changes executed and what data was generated.
3. Author supplementary migrations for each state needing convergence.
4. Use verified preconditions to distinguish states.
5. Test on copies of every state.
6. Execute environment-specific rollouts and save evidence.
7. Post-convergence, subsequent releases share one artifact and root changelog.

If a branch environment is purely ephemeral, recreate it from the canonical root after merge. For staging/production or databases holding data to preserve, never reset casually.

## 13. Liquibase Locks and Concurrent Migration Execution

DATABASECHANGELOGLOCK coordinates Liquibase runners sharing the same metadata within a database. It prevents two runners from updating a single target simultaneously.

However, the lock does not solve:

- Git merge conflicts.
- Two changesets creating the same column under different IDs.
- Incorrect dependency ordering.
- Two databases with diverged histories.
- An application writing incompatible data during migration.
- Two Liquibase runners using different metadata tables while modifying the same schema.

Therefore, enforce concurrency control in CI/CD and release orchestration. A database lock is no substitute for a migration plan.

### 13.1. Avoid Deploying Multiple Branches to One Database

If two branches run Liquibase against one integration database, the second runner may wait for the lock and then execute against a schema just modified by the first branch. Its changesets may no longer meet initial assumptions.

Ideally provision an isolated database per branch or allow only one designated release candidate to deploy to integration.

## 14. Step-by-Step Workflow for Git Merge Conflicts

When the root changelog or a YAML file hits a conflict:

1. Pause the merge at the conflicted state.
2. Read both versions and understand each changeset's intent.
3. Compare dependencies and affected objects.
4. Resolve YAML/XML/JSON into valid syntax.
5. Order includes according to the dependency graph.
6. Verify no changeset from either branch was dropped.
7. Run `validate` and SQL preview.
8. Run `update` on a fresh baseline database.
9. Run the upgrade path from an earlier release.
10. Review the final diff before committing the merge.

Do not simply delete conflict markers and accept one side. Doing so can discard migrations built on the other branch.

### 14.1. Do Not Arbitrarily Reorder Already-Deployed Changesets

Liquibase only executes pending changesets according to the active changelog/config; changesets already in history do not re-run simply because include order shifts. However, reordering pending changesets alters the execution sequence for fresh databases or environments that have not run them yet.

Once a migration sequence is released, treat its order as part of the release contract. Append new changesets at the end or follow a structured include layout; avoid rearranging released history without an explicit migration plan.

## 15. Post-Merge Testing

A merge is complete only after testing both fresh databases and upgraded databases.

### 15.1. Validate and SQL Preview

Run with the exact expected Liquibase version, root changelog, context, label, DBMS, and properties:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Review the SQL preview to confirm:

- Expected changesets are selected.
- Order matches dependencies.
- No duplicate objects are created.
- No changesets from other environments are included.
- SQL is compatible with the target DBMS.
- No unintended destructive statements appear.

### 15.2. Fresh Install

Provision a fresh database and execute the entire merged root changelog. Verify final schema, constraints, indexes, seed data, and DATABASECHANGELOG.

Fresh installs frequently catch missing dependencies or wrong include order.

### 15.3. Upgrade Path

Initialize a database from the latest supported baseline release, seed representative data, and run the post-merge artifact. Confirm old changesets keep unchanged checksums and new changesets run in order.

Upgrade paths uncover history conflicts, legacy data violations, and deployed-state issues that fresh installs cannot catch.

### 15.4. Testing Branch-Deployed States

If Branch A or B already ran on a database whose history must be preserved, clone each state and run the merged artifact against it. Never test solely on an empty database.

## 16. Post-Merge Rollback Verification

After merging, review rollback order in reverse dependency order. If changeset B creates a constraint on a column created by A, rollback must normally drop the constraint before dropping the column.

Still, rollback is not automatically safe if the application wrote data to the new column or new consumers appeared. Test:

- Rollback SQL preview.
- Reverse dependency drop order.
- Potential data loss.
- Whether the old application runs after rollback.
- Whether environments share consistent history.
- Whether a forward-fix is safer.

Never roll back a target solely to make its DATABASECHANGELOG match another target if its data and schema are actively serving traffic.

## 17. CI/CD Workflow for Branches and Releases

A pipeline can be structured as:

~~~text
Feature branch
    |
    v
Review changeset identity + object impact
    |
    v
Build changelog artifact
    |
    v
Validate + dependency/order checks
    |
    v
Fresh database migration test
    |
    v
Upgrade baseline test
    |
    v
Application compatibility test
    |
    v
Merge to release branch
    |
    v
Resolve root changelog order
    |
    v
Run merged artifact against branch-state fixtures
    |
    v
SQL preview + approval
    |
    v
Promote same artifact through environments
    |
    v
Post-check history/schema/data
~~~

### 17.1. Immutable Artifacts

After merging and testing, produce a versioned/digest-pinned artifact. Staging and production consume the exact same artifact; never rebuild or edit changelogs per environment after approval.

Contexts/labels/credentials may differ per environment, but must be managed explicitly. Record the root changelog, Liquibase version, JDBC driver, digest, and execution results.

### 17.2. Pull Request Checklist

Every PR containing migrations should specify:

- Changeset ID/author/file path.
- Affected database objects.
- Dependencies on other changesets.
- Whether existing data might violate constraints.
- Context/label/DBMS filters.
- Rollback plan or reason rollback is unsupported.
- Impact on old/new application versions.
- Results of validate, SQL preview, fresh install, and upgrade tests.
- Branch deployment status if migrations already ran anywhere.

## 18. Hands-on Exercise: Simulating Two Branches Modifying orders

**Goal:** create two independent feature branches, simulate dependency and schema conflicts, merge the root changelog, and verify ordering. Use an isolated, disposable lab database.

### Step 1. Create the Baseline

Create a lab database and apply a baseline changelog containing `customers` and `orders`:

~~~sql
CREATE SCHEMA app;

CREATE TABLE app.customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE app.orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    status VARCHAR(20) NOT NULL
);
~~~

Record the baseline DATABASECHANGELOG and artifact version.

### Step 2. Create Branch A

Branch A adds a nullable `delivery_status` column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: LAB-210-add-delivery-status
      author: lab-team
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: delivery_status
                  type: VARCHAR(20)
~~~

Run on isolated Database A. Verify the column exists and the old app still runs.

### Step 3. Create Branch B

Branch B adds a CHECK constraint assuming the column already exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: LAB-211-add-delivery-status-check
      author: lab-team
      changes:
        - sql:
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT ck_orders_delivery_status
              CHECK (delivery_status IN ('PENDING', 'SHIPPED', 'CANCELLED'));
~~~

Run on isolated Database B without Branch A. Observe the dependency failure. Record the changeset ID and root cause; do not edit history manually.

### Step 4. Merge the Root Changelog

Create a canonical root including Branch A before Branch B. If there is a backfill, place it between `addColumn` and adding the constraint. Run `validate` and `update-sql` to review execution order.

### Step 5. Run Fresh Install After Merge

Create a fresh database and run the merged root. Verify tables, columns, data, and the CHECK constraint. Test inserting one valid value and one invalid value.

### Step 6. Simulate a Same-Object Conflict

On another lab branch, create a changeset adding `delivery_status` as `VARCHAR(30)` or with a different default. Merge that file into root to observe the duplicate-object failure on a fresh database.

Do not use `MARK_RAN` to hide the error. Pick a canonical definition, remove the duplicate if unreleased; if already released in an environment whose history must be kept, design a new convergence changeset.

### Step 7. Test an Identity Conflict

Create two changelog variants sharing the same `id`, `author`, and logical path but differing in contents. Run one variant on a lab database, then apply the artifact containing the other variant. Observe the checksum mismatch and document how to restore released content or author a new changeset.

### Step 8. Test Upgrade Path and Rollback

Initialize a database from the baseline and run the merged artifact. Execute rollback on a clone, verifying constraint/column drop order and data impact. Test the old app against the post-rollback schema.

### Step 9. Record Evidence

Save in CI/test outputs:

- Merged root changelog.
- Dependency order.
- Artifact digest.
- Liquibase/DBMS versions.
- Before/after DATABASECHANGELOG.
- SQL preview.
- Fresh install and upgrade path results.
- Intentional failure from Branch B.
- Duplicate-object and checksum-conflict resolution outcomes.
- Rollback results and compatibility tests.

## 19. Common Errors When Merging Migrations

| Symptom | Possible Cause | Remediation |
|---|---|---|
| YAML parse error after merge | Conflict markers or bad indentation | Resolve file and re-validate |
| Column already exists | Two branches created the same column | Compare definitions and deploy states; design convergence |
| Checksum mismatch | Same changeset identity with different contents | Restore released version or author new changeset |
| Relation/column does not exist | Wrong include order or dependency | Order per dependency graph |
| FK validation fails | Legacy data contains orphans | Clean data and validate safely |
| Changeset skipped | Context/label/DBMS filter mismatch | Inspect execution scope |
| Changeset runs twice | File included twice or path/identity changed | Inspect include tree and logical path |
| Index already exists | Two branches created equivalent indexes | Compare definitions, inspect history and catalog |
| One environment succeeds, another fails | History/schema diverged | Map per-target state and author convergence migration |
| Liquibase waiting on lock | Another runner updating same metadata | Coordinate runners; verify lock owner |
| Rollback fails | Remaining dependencies or new data | Review rollback order and prefer forward-fix if needed |

## 20. Migration Merge Acceptance Checklist

- [ ] Distinguished Git conflicts, changeset identity conflicts, and schema semantic conflicts.
- [ ] Identified every environment where each branch deployed migrations.
- [ ] Changeset `id`/`author`/path are stable with no unintended collisions.
- [ ] Contents of already-deployed changesets remain untouched.
- [ ] Root changelog orders includes according to the dependency graph.
- [ ] `includeAll` does not make dependency ordering ambiguous.
- [ ] No file is accidentally included multiple times.
- [ ] Context/label/DBMS filters verified per environment.
- [ ] Preconditions do not mask mismatched objects using `MARK_RAN`.
- [ ] Schema and data verified before enforcing constraints.
- [ ] Fresh install passes on a new database.
- [ ] Upgrade path passes from supported baselines.
- [ ] Tested against copies of every branch-deployed state.
- [ ] SQL preview reviewed.
- [ ] Checksums and DATABASECHANGELOG show no unexplained discrepancies.
- [ ] Rollback/forward-fix evaluated against data and compatibility.
- [ ] Old/new application versions operate cleanly on transitional schemas.
- [ ] CI/CD uses the exact tested artifact and records its digest.
- [ ] No uncoordinated Liquibase runners execute concurrently.
- [ ] Post-checks pass for schema, data, constraints, indexes, and history.

## 21. Conclusion

Simulating branch conflicts reveals that migrations can collide across three layers: Git text, changeset identity/checksums, and schema semantics. Two changesets with distinct IDs can still create the same column; two branches with the same ID/author/path and differing bodies corrupt history alignment; and an individually valid changeset can still fail if the root changelog executes dependencies out of order.

Model dependencies as a graph, structure the root changelog clearly, keep deployed changesets immutable, and inspect each environment's state before merging. Fresh installs, upgrade paths, branch-state fixtures, SQL previews, rollback tests, and application compatibility tests must all run against the merged artifact. When branches have already diverged in history, build tested convergence migrations for each state rather than wiping history or abusing `MARK_RAN`. This discipline makes Liquibase releases deterministic, reproducible, and auditable.
