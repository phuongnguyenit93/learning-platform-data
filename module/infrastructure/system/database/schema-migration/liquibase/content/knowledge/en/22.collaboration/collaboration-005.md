# Controlling Dependent Change Ordering Across Branches

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Collaboration** chapter, multiple contributors often develop migrations in parallel across different Git branches. One branch might create the **customer** table, another creates **sales_order** and a foreign key referencing customer; a third adds data or a view based on both tables. Each branch may work cleanly in isolation, yet when merged into a shared changelog, **the deployment order must respect dependencies**.

Liquibase manages schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and history in **DATABASECHANGELOG**. The tool executes changesets in declared changelog order, combined with history and run conditions. Liquibase does not inspect relationships between Git branches to infer that branch B must wait for branch A. The team must design a deliberate integration order, keep changeset identities stable, and verify results after merging.

This lesson teaches how to identify dependencies between changes, structure changelogs across branches, resolve merges/rebases without corrupting history, coordinate multi-person deployments, and build CI/CD checks that catch ordering errors early. This is a key practical part of the module's goal: managing verified, rollback-capable schema and data changes, coordinating across environments, and integrating with Spring Boot or CI/CD.

## 1. Why Changes From Multiple Branches Can Conflict

Suppose three teams develop concurrently:

- **Branch A — customer-domain**: creates the **customer** table and columns **id**, **email**.
- **Branch B — order-domain**: creates the **sales_order** table, column **customer_id**, and then adds a foreign key to **customer.id**.
- **Branch C — customer-reporting**: creates a summary view counting orders per customer, using both **customer** and **sales_order**.

Looking solely at its own branch, each team's changelog may be syntactically valid. Yet when merged, if branch C or B is included before the foundational objects are created, the migration fails:

~~~text
customer-domain:
    create table customer
          |
          +-------------------------+
                                    |
order-domain:                       |
    create table sales_order        |
          |                         |
    add FK sales_order.customer_id -+
          |
          +------------------------------+
                                         |
customer-reporting:                     |
    create view v_customer_order_count <-+
~~~

This is a **dependency graph**. Changes creating foundational objects must be deployed before changes referencing them.

Common collaboration pitfalls:

- Branch B creates a foreign key while the `customer` table does not yet exist on the test database.
- Branch C creates a view referencing a column branch A has not added yet.
- Two branches add a column or constraint with different names but duplicate semantics.
- Two changesets share the same identifier within the same changelog path.
- Changelog files end up included in the wrong order after merging.
- One branch already deployed to a shared database while another branch lacks the foundational changeset.
- A team edits an already-executed changeset to "fit" a new branch, altering checksums and history.

The solution starts by modeling **dependencies between changes**, then organizing include order and release schedules so every environment runs the same valid sequence.

## 2. Distinguishing Git Branch Dependencies from Database Dependencies

These dependency types are related but not identical:

| Dependency type | Example | How to control |
|---|---|---|
| **Git branch dependency** | Order branch needs code or migrations from customer branch | Branch protection, merge order, pull request dependencies |
| **Changelog dependency** | Changeset adding an FK needs target table and column to exist | Include/changeset ordering, preconditions, integration tests |
| **Schema dependency** | View requires both source tables and columns | Object graph, creation/removal order |
| **Data dependency** | Backfill requires new column and reference data to exist | Migration order, job completion gates, data checks |
| **Application dependency** | New app release writes a column that migrations must create first | Deploy expand step first, roll out compatible app |
| **Release dependency** | Contract `NOT NULL` can only run after backfill | Pipeline gates, verified job status and artifacts |

A Git branch may be merged while its migration is not yet cleared for deployment. Conversely, a changeset may already have run on a shared database even though the code branch containing it has not merged to main. Therefore, manage **source control state**, **changelog state**, and **database state** separately.

Liquibase has no automatic scheduler based on Git branch relationships. It does not automatically know that `feature/order` must wait for `feature/customer`. That relationship must be represented in the shared changelog and integration process.

## 3. Representing Dependencies as a Directed Graph

Each changeset or group of changesets can be modeled as a node. If B requires A to finish first, draw an edge:

~~~text
A: create customer
        |
        v
B: create sales_order
        |
        v
C: add FK sales_order -> customer
        |
        v
D: create reporting view
~~~

In practice, B and other changes can proceed in parallel when independent:

~~~text
                +--> B: create sales_order -----+
A: create base -|                               +--> D: create view
                +--> C: create customer_profile-+
~~~

A valid deployment sequence is a **topological ordering** of the graph: every node runs only after all its predecessor nodes. Multiple valid orderings may exist for independent branches; however, dependent steps must never be inverted.

### 3.1. At What Granularity Should Nodes Be Defined?

Dependencies can be modeled at several levels:

- **Object**: table, column, index, constraint, view, sequence.
- **Changeset**: a single Liquibase unit of change.
- **Migration file**: group of changesets within a business domain.
- **Release**: set of changes approved together for a rollout.
- **Application version**: code release requiring schema before or after a given step.

Do not lump everything into one coarse "feature branch" node. One branch may contain multiple changesets—some independent, some dependent. Separating them clarifies merge points and rollback boundaries.

### 3.2. Distinguishing Technical Dependencies from Business Dependencies

For example, `sales_order.customer_id` having a foreign key to `customer.id` is an explicit technical dependency. By contrast, backfilling `customer.status` before a new application filters by status is a business dependency. The database may allow creating a view beforehand, yet the data will be incomplete and yield wrong results.

Document both types. Preconditions verify certain database states; they do not replace business coordination or application rollout planning.

## 4. Organizing Changelogs by Branch and Business Domain

A folder structure that lets multiple teams work independently:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── baseline/
│   └── db.changelog-baseline.yaml
├── features/
│   ├── customer/
│   │   └── customer-2026-001.yaml
│   ├── orders/
│   │   └── orders-2026-001.yaml
│   └── reporting/
│       └── reporting-2026-001.yaml
└── releases/
    └── release-2026-11.yaml
~~~

Each branch can own its own changelog file, avoiding multiple people editing the same file. After merging, the **master changelog** dictates integration order:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/db.changelog-baseline.yaml
      relativeToChangelogFile: true

  - include:
      file: features/customer/customer-2026-001.yaml
      relativeToChangelogFile: true

  - include:
      file: features/orders/orders-2026-001.yaml
      relativeToChangelogFile: true

  - include:
      file: features/reporting/reporting-2026-001.yaml
      relativeToChangelogFile: true
~~~

In this example, the customer file is included before orders and reporting because later changes depend on it. However, **including a file does not automatically declare a dependency**: it only inserts the child changelog into the execution stream at the declared position. If reporting requires `sales_order` and `customer.region`, ensure both foundational changesets precede reporting.

Files may contain multiple changesets; order inside each file must also be clear. Never rely on folder names or Git merge order to infer execution order.

### 4.1. Use Explicit Includes When Order Matters

For critical dependencies, **explicit `include`** is usually easier to review because order is visible right inside the master changelog. Reviewers directly see customer → orders → reporting.

If using **includeAll**, Liquibase generally sorts files by name/path according to runtime rules. In that case, prefixes can be used such as:

~~~text
010-customer.yaml
020-orders.yaml
030-reporting.yaml
~~~

Keep in mind:

- File name ordering only gives deterministic sorting, not automatic dependency modeling.
- Adding a new file whose name sorts earlier can alter the chain in master.
- Sorting rules and include behavior must be verified against your Liquibase version.
- Out-of-scope or experimental files in an `includeAll` folder can be picked up accidentally.
- For high-risk migrations, explicit `include` makes ordering changes obvious during code review.

Do not treat directory names like **customer** or **orders** as proof that Liquibase will run in business order.

## 5. Example: Two Relatively Independent Branches with a Dependency

Suppose the team divides work as follows:

**Branch `feature/customer-schema`:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "CUST-001-create-customer"
      author: "customer-team"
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
~~~

**Branch `feature/order-schema`:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-001-create-sales-order"
      author: "order-team"
      changes:
        - createTable:
            tableName: sales_order
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: total_amount
                  type: DECIMAL(18,2)
                  constraints:
                    nullable: false

  - changeSet:
      id: "ORD-002-add-customer-foreign-key"
      author: "order-team"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: id
      changes:
        - addForeignKeyConstraint:
            baseTableName: sales_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_sales_order_customer
~~~

The order branch creates its own table first, then adds the foreign key in the following changeset. Thus, the order table structure can be developed and tested fairly independently; the FK step is valid once `customer` exists.

However, the preconditions **tableExists** and **columnExists** only **check conditions**. If `customer` does not exist yet, **onFail: HALT** stops the migration. It does not locate the customer branch, merge code, run prerequisite migrations, or verify the entire customer schema contract.

### 5.1. After Merging

The master changelog includes customer before order. When Liquibase runs update:

1. Changeset `CUST-001` creates `customer` if not already recorded and conditions pass.
2. Changeset `ORD-001` creates `sales_order`.
3. Changeset `ORD-002` adds the FK after the referenced table and column exist.
4. Subsequent changesets can create views referencing both tables.

If order is included before customer, the precondition HALTs at `ORD-002`. That catches the ordering mistake early, yet the team must fix the master changelog or dependency; never use `MARK_RAN` to skip an FK.

## 6. ID, Author, and Filename: Avoiding Collisions Between Branches

Liquibase identifies a changeset through the combination of **id, author, and changelog path** (controllable via **logicalFilePath**). When multiple branches develop concurrently, teams need conventions to prevent ambiguous identities.

Example convention:

~~~text
<DOMAIN>-<SEQUENCE>-<ACTION>

CUST-001-create-customer
ORD-001-create-sales-order
RPT-001-create-customer-order-view
~~~

Or using a ticket/feature prefix:

~~~text
CRM-482-add-customer-region
ORD-731-add-order-customer-fk
RPT-205-create-order-summary
~~~

What to avoid:

- Two teams copying the same ID such as **001-create-table** into the same file and author.
- Reusing ID/author/filepath for two distinct changes.
- Changing author or moving files after a changeset has run without a `logicalFilePath` plan.
- Using short timestamps prone to collision across a multi-person team.
- Relying on ID ordering to assume execution order while master includes files differently.

A unique ID identifies a change; **it does not automatically resolve dependencies**. A changeset named `CUST-001` can still run after `ORD-002` if the master changelog includes them in the wrong order.

### 6.1. Filename Is an Important Part of History

Suppose changeset `CUST-001` already ran from **features/customer/customer-2026-001.yaml**. If the team later renames the file to **customer-schema.yaml**, Liquibase may treat the different filename as a different identity unless the logical path is preserved. Update may then try to re-execute the changeset.

Before relocating a released changelog, evaluate **logicalFilePath** capabilities for your Liquibase version, test on a database with real history, and keep logical identifiers intact. Never rename paths merely to tidy up filenames.

## 7. Merge and Rebase: Handling Co-Evolving Changelog Changes

When two branches edit the same master changelog, Git may report a conflict. Resolution is not simply picking one side; you must consider **dependency order**.

Merge review steps:

1. List new changesets from each branch.
2. Map dependencies across objects, data, and applications.
3. Determine which file must be included first.
4. Place independent changesets where they can run without depending on other branches.
5. Test on both a clean database and a database upgraded from the prior integrated state.
6. Review rollback order following the actual deployment order.
7. Commit the master changelog once checks pass.

When using `rebase` to update a feature branch, distinguish **reordering Git commits** from **reordering Liquibase changesets**. Rebase may rewrite commit history, but should not change ID/author/content of already-deployed changesets. If the feature branch was already deployed to a shared database, changing files or IDs after rebasing can desynchronize database history.

### 7.1. Do Not Arbitrarily Squash Deployed Changesets

Squashing Git commits is fine when it only cleans up source control history before release. However, merging multiple already-executed changesets into one new changeset or deleting old files can prevent Liquibase from matching existing history.

Safety rules:

- Before any database applies it: changesets can be refactored per review and team process.
- After it has been applied to any shared environment: keep historical identity/content intact.
- When changes are needed: add a new changeset with a new ID explaining its purpose.
- If history has drifted: investigate `DATABASECHANGELOG` and the schema before running checksum or sync commands.

## 8. DATABASECHANGELOG and DATABASECHANGELOGLOCK in Collaboration

Liquibase uses **DATABASECHANGELOG** to record executed changesets, and **DATABASECHANGELOGLOCK** to coordinate updates against the same database.

These two tables serve distinct roles:

| Table | Role | Does not solve |
|---|---|---|
| **DATABASECHANGELOG** | Stores ID, author, filename, checksum, timestamp, and execution status | Does not automatically order dependencies across Git branches |
| **DATABASECHANGELOGLOCK** | Prevents concurrent Liquibase processes from updating one database simultaneously via locking | Does not lock the Git repository or coordinate releases across separate databases |

If two developers run `liquibase update` against **the same database**, locking serializes the processes within Liquibase/DBMS capabilities. Yet if each uses a separate database, there is no shared lock between them. And even with a lock, the second command can still fail if its changelog lacks foundational changesets.

**Locks do not replace dependency management.** Locking solves concurrent contention on a single database; changeset ordering must still be designed in changelogs and release processes.

### 8.1. Do Not Clear Locks Before Investigating

If Liquibase reports that the lock is held, inspect active migration processes, logs, and database state first. A process may genuinely be running or may have crashed while holding the lock. Use **release-locks** only after confirming no legitimate migration process is still running. Never manually edit `DATABASECHANGELOGLOCK` just to push a pipeline through without knowing the cause.

## 9. Branch-Isolated Databases vs. Shared Databases

Both development models carry trade-offs:

| Model | Advantages | Risks / Management |
|---|---|---|
| **Dedicated DB per feature branch** | Branches test migrations independently; minimal cross-impact | Requires consistent seed/baseline; must re-test after merging onto the integration chain |
| **Shared team database** | Easy to share test data and integration checks | One branch can leave changesets unknown to another branch; conflicts and hard-to-reset history |
| **Ephemeral CI database** | Rebuilt from artifact; tests ordering from scratch | Provisioning overhead; needs fixture data and exact DBMS version |
| **Integration DB deployed only from main** | Consistent history matching merged commits | Developers cannot ad-hoc deploy unmerged features |

A good practice is using dedicated or ephemeral databases for feature branches, while shared databases only receive **controlled integrated artifacts**. This reduces situations where a database has branch A's changesets while source branch B lacks A.

If you must share one database across branches, strictly define who is allowed to run migrations, which branch is authoritative, how test data resets work, and how history is checked before each update. Never let every developer arbitrarily run local changelogs against a shared environment.

## 10. Contexts and Labels Do Not Create Dependencies

Liquibase provides **context** and **label** attributes to select changeset subsets by environment or release goal. However, they do not replace dependency ordering.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "CUST-010-create-customer"
      author: "customer-team"
      contextFilter: "dev,test,prod"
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

  - changeSet:
      id: "ORD-020-add-customer-fk"
      author: "order-team"
      labels: "release-2026-11"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addForeignKeyConstraint:
            baseTableName: sales_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_sales_order_customer
~~~

If a pipeline selects `ORD-020`'s label without including `CUST-010` in the matching scope, the FK can fail. Conversely, a changeset with no label/context can also qualify under Liquibase's default matching rules; do not assume filters act as a strict whitelist matching only tagged items.

Verify actual runtime filters and ensure **every required dependency is either eligible to run or already present**. A `HALT` precondition catches missing prerequisites; it does not re-enable changesets excluded by filters.

## 11. Dependencies in Data Migrations and Application Rollouts

Cross-branch dependencies go beyond `CREATE TABLE`/FKs. One feature may span multiple stages:

~~~text
Branch A:
    add column customer.region (nullable)
            |
            v
Branch B:
    deploy application writes region
            |
            v
Branch C:
    backfill old customer rows
            |
            v
Branch D:
    verify no NULL
            |
            v
Branch E:
    add NOT NULL constraint
~~~

In this chain, B is an application change, C may be a backfill job, D is a verification check, and E is a schema contract. If all schema changesets are merged into one master changelog and executed in a single `update`, Liquibase may proceed straight to E without waiting for the external application rollout or backfill job.

Design genuine **release gates**:

1. Deploy schema expand.
2. Deploy compatible writer.
3. Run backfill and record checkpoints.
4. Verify data satisfies invariants.
5. Only then allow the contract changeset to run.

Separate release artifacts/changelog scopes or deliberate pipeline/context/label orchestration can be used. Crucially, filters must be passed explicitly and tested; omitting a filter can run more changes than intended.

## 12. Rollback When Multiple Branches Are Integrated

Suppose deployment order was:

~~~text
CUST-001: create customer
ORD-001: create sales_order
ORD-002: add FK sales_order -> customer
RPT-001: create reporting view
~~~

A full rollback typically reverses that order:

~~~text
RPT-001: drop view
ORD-002: drop FK
ORD-001: drop sales_order
CUST-001: drop customer
~~~

Yet if `sales_order` already holds production data, rolling back `dropTable` destroys data. Correct order only satisfies technical dependencies; it does not make a rollback business-safe.

When a branch fails after deployment, assess:

- Which changesets were recorded in `DATABASECHANGELOG`?
- Which changesets depend on that branch's objects?
- Has another branch already started using the new objects?
- Have new data or new applications already written against the new schema?
- Can the faulty change be rolled back individually, or is a roll-forward needed?
- Will rolling back lose data or break another branch's contract?

Never delete a branch's changelog file expecting Liquibase to automatically drop the created objects. Both database history and schema objects remain; you need an explicitly designed rollback or corrective migration.

### 12.1. Prefer Forward Fixes Once Changes Are in Use

If feature A is deployed and feature B has already generated dependent data, rolling back A can cause severe damage. In many cases, adding a new changeset to fix the bug or retire the feature is safer than dropping foundational objects.

Do not edit executed changeset A to "invert" it. Create a new changeset with proper dependencies and rollback, coordinating with feature B's owner.

## 13. Rules for Changing Changelogs After Merging

Principles for keeping history stable:

- **Do not edit deployed changeset content** merely to change order or patch SQL. Add a new changeset for subsequent changes.
- **Do not rename ID/author/filename** once databases have recorded the changeset, unless following a tested identity/`logicalFilePath` plan.
- **Do not use `clear-checksums`** to mask checksum mismatches caused by content edits.
- **Do not insert changesets before a released baseline or release marker** if doing so alters historical meaning.
- **Do not use `MARK_RAN`** to skip missing dependencies unless the target state already exists and was independently verified.
- **Do not arbitrarily reorder includes** once databases have run changesets under the old order.
- **Do not delete an included changelog file** without handling history and logical paths.

If changelog refactoring is necessary, do it before release or design a transition plan tested against a database with real history. A clean Git merge does not guarantee clean Liquibase history.

## 14. End-to-End Collaboration Workflow from Feature Branch to Release

A template workflow:

### Phase A — Analyze Dependencies Before Coding

1. Split requirements into schema, data, and application changes.
2. Draw the dependency graph across changes.
3. Assign changeset/file ownership per team.
4. Agree on ID, author, filename, and naming conventions.
5. Identify target DBMSs/environments for testing.

### Phase B — Independent Development

1. Each branch creates its own changelog file.
2. Use a branch-isolated or ephemeral database to test migrations.
3. Add preconditions for critical dependencies.
4. Test `update-sql`, `update`, and rollback on the target DBMS.
5. Never deploy unmerged feature branches ad hoc to shared integration databases.

### Phase C — Review and Merge

1. Review changeset content, schema/data impact, and rollback.
2. Confirm no ID/author/path collisions.
3. Update the master changelog in topological order.
4. Resolve conflicts using the dependency graph, not branch naming order.
5. Run integration tests from a clean database and from a baseline upgrade.

### Phase D — Release

1. Package a specific commit/artifact.
2. Run Liquibase `validate` and SQL previews.
3. Verify contexts/labels/dbms and preconditions.
4. Execute migrations across environments in release order.
5. Monitor `DATABASECHANGELOGLOCK` and migration logs.
6. Verify schema, data, and application health post-deploy.
7. Archive release evidence and applied changeset lists.

### Phase E — Incident Handling

1. Halt the pipeline before dependent changesets if a foundational step fails.
2. Inspect history and actual schema state.
3. Decide between targeted rollback, release rollback, or roll-forward.
4. Coordinate with owners of branches sharing affected objects.
5. Author new corrective changesets if needed while preserving old history.

## 15. CI/CD: Automated Testing of Ordering and Dependencies

CI should validate both changelogs and database state.

| Check | Goal | Defects caught |
|---|---|---|
| **Changelog validation** | Parse master and included files | Broken YAML/XML, missing includes |
| **Changeset identity check** | Check ID/author/path conventions | Duplicate or unstable identifiers |
| **Fresh database update** | Run full chain from empty database | Wrong object creation order, missing dependencies |
| **Upgrade database test** | Run from baseline/older version | Changesets assuming nonexistent state |
| **SQL preview** | Review generated SQL for target DBMS | Wrong dialect, unintended DDL |
| **Dependency test** | Confirm FKs/views/indexes and source objects exist | Dependent branch included too early |
| **Rollback test** | Test reverting deployed scope | Wrong rollback order, irreversible data |
| **Application integration test** | Run app against post-migration schema | Code and schema incompatibility |

### 15.1. Both Clean Database Tests and Upgrade Database Tests Are Required

A clean database only tests greenfield creation. An upgrade database tests changeset history, baselines, legacy data, and pre-existing dependencies. Both paths can behave differently.

For example, branch B might pass on a clean database because test fixtures created `customer`, yet fail on an upgrade database because production uses an older schema lacking the expected column name on `customer.id`. Test both states.

### 15.2. Post-Merge CI Integration

A pipeline can operate as follows:

~~~text
PR branch A:
    validate changelog A
    update isolated database
    integration test

PR branch B:
    validate changelog B
    test with dependency fixture or integrated branch A

After merge:
    build canonical master changelog
    provision clean DB
    run update
    verify schema and dependencies
    run rollback test
    run application integration tests
~~~

This is a process flow, not syntax for any specific CI platform. When branch B depends on A, run integration tests against an artifact with A merged or a fixture accurately representing the contract; never let single-branch tests create the illusion that B is independent when it is not.

## 16. Spring Boot and Multiple Application Instances

Spring Boot can run Liquibase automatically at startup if enabled. In multi-instance environments:

- Multiple instances may start concurrently and trigger migrations simultaneously.
- `DATABASECHANGELOGLOCK` coordinates updates against the same database.
- An older instance may still be running against the old schema while migrations execute.
- Different branches can package different changelogs unless deployments share a canonical artifact.
- An older instance may be incompatible with schema changes introduced by a newer instance.

Therefore, enforce **one canonical artifact/changelog source** per release. For critical systems, a dedicated migration job in CI/CD is usually easier to govern than letting every app instance run potentially mismatched changelogs.

The expand–contract strategy reduces rolling deployment risk:

1. Create new structures in a backward-compatible way.
2. Deploy code able to read/write transitional state.
3. Migrate and verify data.
4. Drop legacy structures once all instances have upgraded.
5. Keep rollbacks aligned with newly produced data.

Never let two unintegrated releases alter the master changelog independently and run against a shared database.

## 17. Common Collaboration Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| FK fails after merge | Table creation file included after FK file | Order master according to dependency graph |
| View creation fails | Source column or table missing | Move foundational changesets earlier; add `HALT` precondition |
| Passes on branch, fails after merge | Branch used different fixtures or missed real dependency | Test integrated master from clean DB and upgrade DB |
| Duplicate changeset identifier | Two teams collided on ID/author/path | Use domain/ticket ID conventions and CI checks |
| Update waits on lock | Another Liquibase process holds `DATABASECHANGELOGLOCK` | Check processes/logs before releasing lock |
| Shared DB has unexpected changesets | Developer deployed unmerged feature branch | Allow only canonical artifacts on integration DBs |
| Old changeset checksum mismatch | Content edited after deployment | Preserve history; add a new changeset |
| Wrong execution order via `includeAll` | Filenames do not reflect dependencies or unexpected sort | Use explicit includes or verified prefix conventions |
| `MARK_RAN` leaves missing constraint | Precondition skipped unmet dependency | `HALT`, inspect schema, and fix order |
| Rolling back feature A breaks feature B | B created dependent data/objects on A | Follow dependency graph, reverse-order rollback, coordinate owners |
| New branch runs contract too early | Pipeline did not wait for backfill/app rollout | Enforce release gates with `VERIFIED` state |
| App instance fails post-migration | Schema incompatible with running app version | Use expand–contract and coordinate rollout |

## 18. Practice Exercise: Merging Three Dependent Branches

**Context:** Three teams work on one release:

- Branch A creates table **customer**.
- Branch B creates table **sales_order** and an FK to **customer.id**.
- Branch C creates view **v_customer_order_count** from both tables.

### Step 1 — Draw the Graph

Determine:
- A must precede B-FK.
- B-create-table must precede B-FK.
- A and B must precede C-view.

One valid ordering:

~~~text
A: create customer
B1: create sales_order
B2: add FK
C: create view
~~~

If B1 does not depend on A, B1 could run before A in some designs; however, B2 still waits for both A and B1. The order above favors review clarity.

### Step 2 — Create Separate Files

- Each branch has its own changelog file.
- Use domain/ticket-based IDs.
- Attach appropriate rollbacks.
- Add `HALT` preconditions for critical foundational objects.
- Do not edit another branch's files during independent development.

### Step 3 — Merge Master

Include A before B, then C. Review ordering in master and file paths. Confirm includes do not pull in draft changelogs or unrelated files.

### Step 4 — Integration Testing

- Provision a clean database.
- Run `validate`, `update-sql`, and `update`.
- Verify `customer`, `sales_order`, the FK, and the view.
- Inspect `DATABASECHANGELOG` to confirm execution order.
- Run a test query against the view.

### Step 5 — Test Wrong Ordering on a Temporary Database

Swap include order so B-FK runs before A. Confirm the `HALT` precondition or DBMS rejects the FK. Then fix master and re-run on a properly reset/restored database.

Never delete history or manually edit `DATABASECHANGELOG` just to "make the rerun work." Use a fresh test database or restore a clean test snapshot.

### Step 6 — Test Rollback

Inspect rollback SQL and confirm:
1. Drop view.
2. Drop FK.
3. Drop `sales_order`.
4. Drop `customer`.

If test data was inserted, note explicitly that `dropTable` destroys data. Never use this exercise to roll back a real business database.

## 19. Cross-Branch Changeset Ordering Review Checklist

Before merging or releasing, confirm:

- Have all new changesets across branches and their owners been listed?
- Have dependencies across tables, columns, constraints, indexes, views, data, and apps been mapped?
- Have technical dependencies been distinguished from business/rollout dependencies?
- Does the master changelog include files in a valid topological order?
- Does `includeAll` maintain deterministic ordering without pulling in draft files?
- Are changeset IDs/authors/filenames collision-free and stable?
- Were any deployed file paths/`logicalFilePath` settings altered?
- Do preconditions check critical dependencies and `HALT` when required prerequisites are missing?
- Do context/label filters avoid excluding required foundational changesets?
- Do branch test DBs and integration DBs follow clear deployment policies?
- Does CI run against both a clean database and a baseline-upgraded database?
- Have SQL previews been reviewed on the target DBMS?
- Do rollbacks execute in reverse order without unintentionally destroying another branch's objects/data?
- Are `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` inspected properly?
- Do Spring Boot instances share the same artifact and compatible schema during rolling deployments?
- Are previously executed changesets kept intact, using new changesets for fixes?
- Do release gates wait for application/backfill completion before contracting?
- Is there post-deploy verification evidence covering schema, data, and applications?

**Conclusion:** When multiple branches evolve Liquibase changelogs simultaneously, **Git merge order does not guarantee correct migration order**. Teams must model dependencies between changesets, order the master changelog validly, keep IDs/authors/paths stable, use preconditions to halt on missing foundational objects, and test on both clean and upgraded databases. `DATABASECHANGELOG` records history and `DATABASECHANGELOGLOCK` coordinates concurrent processes on the same database; neither replaces cross-branch dependency management. Combining collaboration conventions with CI/CD, release gates, and reverse-order rollbacks allows teams to develop in parallel while keeping schemas and data consistent.
