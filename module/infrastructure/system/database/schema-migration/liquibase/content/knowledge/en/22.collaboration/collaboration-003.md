# Working Across Multiple Branches and Resolving Changelog Conflicts

In a development team, multiple features often modify the database at the same time. Branch A adds a column for orders, branch B creates an index for reporting, and branch C updates a view. Each branch may run fine on its own database, yet when source code is merged, changelogs can conflict on file names, include order, changeset identifiers, or schema dependencies. If those branches have already been deployed to the same database in different orders, the problem is even harder: Liquibase history and the actual schema may no longer match the assumptions of a new branch.

This lesson belongs to the **Collaboration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson focuses on organizing changelogs when multiple people work across multiple Git branches, avoiding identifier and ordering collisions, resolving conflicts during merge/rebase, and aligning release processes so databases receive the same predictable migration history.

After this lesson, you will be able to:

1. Explain why changelogs are part of source code that must be reviewed and managed alongside feature branches.
2. Design changeset ID, author, filename, and directory conventions to minimize collisions.
3. Distinguish Git textual conflicts from semantic migration conflicts.
4. Order includes and dependencies when merging multiple branches.
5. Handle checksum mismatches and already-deployed changesets following history immutability principles.
6. Understand the limits of DATABASECHANGELOGLOCK when multiple pipelines or users update concurrently.
7. Design CI/CD, isolated test databases, and branch integration workflows to catch errors before release.

## 1. Why Multiple Git Branches Easily Conflict on Changelogs

Suppose a team has a main branch and three feature branches:

~~~text
main
 ├── feature/order-status
 ├── feature/report-index
 └── feature/customer-view
~~~

Each branch creates its own database changes:

- feature/order-status: adds column `orders.status`.
- feature/report-index: creates an index on `orders.created_at`.
- feature/customer-view: creates or modifies the `customer_summary` view.

The changes may be independent in application code yet touch the same root changelog, the same `orders` table, or depend on one another. When merging, the team can run into several types of issues:

| Issue type | Example | Consequence |
|---|---|---|
| Textual conflict | Two branches both edit `db.changelog-master.yaml` | Git requires selecting and merging the content |
| Duplicate identifier | Two changesets share the same ID, author, and logical path | Liquibase may treat them as the same identity or detect duplicate definitions |
| Wrong order | A view is created before the table/column it references | Migration fails |
| Hidden dependency | Branch B assumes a column created by branch A already exists | B works alongside A in dev, but fails on release |
| Checksum mismatch | A branch modifies an already-deployed changeset | `validate`/`update` may report a checksum mismatch |
| Environment drift | Branch A updated a shared dev DB; branch B rolled back or edited schema manually | Database no longer matches the integrated changelog |
| Rollback conflict | Two branches modify the same object and rollbacks are not independent | Reverting one branch can break the other branch's change |

The key point is that **a clean Git merge does not mean the integrated changelog is valid for the database**. Git resolves file text conflicts; Liquibase and the database determine whether migrations can execute in the actual order and state.

## 2. Changelogs Are Source Code with Deployment History

Changelogs should be managed in the repository alongside application code or in a dedicated database repository. Every changeset is a unit of change with an identity, content, and deployment history.

Example:

~~~text
db/
  changelog/
    db.changelog-master.yaml
    baseline/
      001-create-customer.yaml
      002-create-orders.yaml
    releases/
      2026/
        11/
          ORD-241-add-order-status.yaml
          RPT-118-add-orders-created-index.yaml
          CRM-092-update-customer-summary.yaml
~~~

File names can use ticket or work-item IDs to reduce collisions. However, **file names do not replace changeset identity**; IDs, authors, and logical paths must still be managed.

The following changes must go through code review:

- New changelogs and include order.
- Changeset content and custom SQL.
- Preconditions and rollbacks.
- Contexts, labels, dbms, and rerunnability attributes.
- Changes to file paths or how files are included.
- Impact on already-deployed environments.

Never treat a changelog as secondary config that can be patched quickly after merging. It is part of the schema contract between the application and the database.

## 3. Properly Understanding Changeset Identity

Liquibase typically identifies a changeset by the tuple:

~~~text
ID + AUTHOR + FILENAME (or logicalFilePath)
~~~

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-241-add-order-status"
      author: "orders-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
~~~

Suppose two branches have changesets with the same ID located in two different files. Even if the author is the same, different filenames result in a different identity tuple. Still, using repository-wide unique IDs is a good convention because it simplifies searching, reviewing, and prevents confusion when moving files.

### 3.1. ID Conventions Should Be Unique and Traceable

Some patterns:

~~~text
ORD-241-add-order-status
RPT-118-add-orders-created-index
CRM-092-refresh-customer-summary
20261119-001-add-invoice-reference
~~~

Prefer:

- Unique ticket or work-item keys.
- Short names describing the change.
- Never reusing IDs that have appeared in history.
- Avoiding local per-branch incremental numbers if multiple people might pick the same number.
- Standardizing author conventions across teams.
- Keeping filename/logicalFilePath stable after deployment.

You do not need real personal names in `author` if organizational policy uses team or service-owner names; what matters is clear accountability traceability.

### 3.2. Duplicate IDs Are Not the Only Conflict to Avoid

Even with distinct identity tuples, two changesets can still both create `idx_orders_status` or both add column `orders.status`. Git will not necessarily flag a conflict, yet the database will fail with a duplicate object error or two semantically redundant changes.

Reviews must check both **Liquibase identifiers** and **the database objects affected by the changeset**.

## 4. Each Branch Should Have Its Own Changeset File

One convention that reduces conflicts is having each branch create its own migration file instead of everyone editing one large file.

Example:

~~~text
feature/order-status
  -> ORD-241-add-order-status.yaml

feature/report-index
  -> RPT-118-add-orders-created-index.yaml

feature/customer-view
  -> CRM-092-update-customer-summary.yaml
~~~

After merging, the root changelog includes these files:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/11/ORD-241-add-order-status.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026/11/RPT-118-add-orders-created-index.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026/11/CRM-092-update-customer-summary.yaml
      relativeToChangelogFile: true
~~~

This reduces conflicts within migration content files. However, **the master file can still conflict** because multiple branches append includes. Define clearly who or which step is responsible for integrating the include list into the main branch.

### 4.1. Should You Use includeAll?

Liquibase provides **includeAll** to load files in a directory according to its rules. This reduces the need for branches to edit master for every new file, but requires weighing:

- Are file names and load order deterministic and stable?
- Could experimental or incomplete files be picked up accidentally?
- Can dependencies between changesets be expressed via file ordering?
- Might a new file alter deployment ordering upon merge?
- Can recursion and file types be constrained in your current configuration?

Do not rely on `includeAll` ordering as a complex dependency management mechanism. If migrations require a specific order, **explicit `include`** is easier to review and control. Verify `includeAll` behavior for your Liquibase version and changelog format.

## 5. Structuring the Master Changelog to Reduce Conflicts

Several patterns exist:

| Model | How it works | Suitable for |
|---|---|---|
| **Explicit master include** | Every new file is added to master | Small projects needing explicit ordering |
| **Directory includeAll** | Liquibase loads files in a directory by rule | Many independent changes, stable file-naming conventions |
| **Release-based master** | Master includes release changelogs; releases include child changesets | Multiple services/database teams |
| **Partitioned root changelog** | Split by domain/schema, then root includes each area | Large systems with clear ownership |

Release-based master example:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/11/db.changelog-2026-11.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026/12/db.changelog-2026-12.yaml
      relativeToChangelogFile: true
~~~

Release file:

~~~yaml
databaseChangeLog:
  - include:
      file: ORD-241-add-order-status.yaml
      relativeToChangelogFile: true
  - include:
      file: RPT-118-add-orders-created-index.yaml
      relativeToChangelogFile: true
~~~

This structure groups changes by release cycle, though conflicts in the release file still need resolution if multiple branches add includes concurrently.

**Do not reorder includes arbitrarily after changesets have been deployed.** Changing order can break dependencies or cause execution history to differ on fresh databases compared to existing ones.

## 6. Resolving Textual Conflicts in Git

When two branches both append entries to the master changelog, Git can produce conflict markers:

~~~yaml
databaseChangeLog:
  - include:
      file: ORD-241-add-order-status.yaml
      relativeToChangelogFile: true
<<<<<<< HEAD
  - include:
      file: CRM-092-update-customer-summary.yaml
      relativeToChangelogFile: true
=======
  - include:
      file: RPT-118-add-orders-created-index.yaml
      relativeToChangelogFile: true
>>>>>>> feature/report-index
~~~

These are markers generated by Git, not valid YAML. The person resolving the conflict must:

1. Keep both includes if both changes need to be integrated.
2. Determine the dependency order between them.
3. Remove all `<<<<<<<`, `=======`, `>>>>>>>` markers.
4. Verify indentation and YAML syntax.
5. Verify relative paths to each file.
6. Run `validate` and inspect `status`/`update-sql` on a test database.

Never habitually pick one side with accept ours or accept theirs without reading the migration content. One side may contain schema changes required by the other.

### 6.1. Conflicts Inside a Changeset File

If two branches edit the same undeployed migration file, merge the intent into a valid changeset or split into separate changesets. Do not leave two near-duplicate SQL blocks just to clear the conflict.

If the file has already been deployed to any shared environment, treat it as a historical change: check checksums and the actual schema before editing. Once a changeset is released, adding a new changeset is normally preferable to rewriting old content.

## 7. Semantic Conflicts: Invisible to Git

Example branch A:

~~~yaml
- changeSet:
    id: "ORD-241-add-status"
    author: "orders-team"
    changes:
      - addColumn:
          tableName: orders
          columns:
            - column:
                name: status
                type: varchar(24)
~~~

Branch B:

~~~yaml
- changeSet:
    id: "RPT-118-add-status-index"
    author: "reporting-team"
    changes:
      - createIndex:
          tableName: orders
          indexName: idx_orders_status
          columns:
            - column:
                name: status
~~~

Git can merge both files without conflict. Yet if the index-creation changeset runs before the add-column changeset, the migration will fail.

This is a **dependency conflict**. Reviewers must understand relationships between objects:

~~~mermaid
flowchart TD
    A[Add column orders.status] --> B[Create index on orders.status]
    B --> C[Application queries status]
~~~

The correct order must guarantee the column exists before the index is created. A precondition checking `columnExists` can catch an unmet state, but it does not replace ordering dependencies in the changelog.

## 8. Designing Dependencies Between Branches

Before development, the team should explicitly document dependent migrations:

- Branch B needs a column created by branch A.
- Branch C updates a view based on A's column.
- Branch D adds a foreign key referencing another team's table.

Three common organizational patterns exist:

**Approach 1 — Coordinate merge order.** Merge the foundational migration first, then merge dependent branches.

**Approach 2 — Use an integration branch.** Merge related branches into an integration branch, verify ordering, and test on a clean database.

**Approach 3 — Split changes into compatible steps.** For instance, add a nullable column first, deploy compatible application code, backfill later, and then add constraints.

Never let a branch silently rely on a developer database that was updated manually. Each branch must declare all changes it requires.

### 8.1. Preconditions Cannot Fix Wrong Dependencies

Example:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - columnExists:
      tableName: orders
      columnName: status
~~~

This condition halts execution if the column does not exist yet. But if the index-creation changeset is included before the add-column changeset, the migration still fails. **Preconditions detect unmet conditions; they do not reorder the changelog automatically.**

Avoid using `MARK_RAN` for missing dependencies. If the column does not exist yet, marking the index changeset as ran corrupts history and leaves the index missing.

## 9. Changeset Ordering After Merging

Liquibase evaluates changesets in the order changelogs are loaded, governed by `include`, `includeAll`, and configuration/filters. Therefore, the order of Git merge commits is not necessarily migration execution order.

Example:

~~~text
db.changelog-master.yaml
  1. baseline
  2. add-order-status
  3. add-order-status-index
  4. update-customer-view
~~~

When integrating multiple branches:

- Place migrations creating foundational objects before migrations referencing those objects.
- Preserve reviewed dependency ordering.
- Do not reorder files merely for prettier file names.
- Do not change released include order without an impact assessment.
- Run tests on a fresh database to confirm the ordering builds the schema cleanly.

### 9.1. Changelog Order Is Not Git Commit Order

A single Git commit can contain multiple changeset files. Liquibase does not read commit timestamps to determine execution order. It follows the configured changelog and load order.

Therefore, never rely on commit timestamps or PR merge order to assume migrations will execute in that sequence.

## 10. Immutability Rule: Do Not Modify Deployed Changesets

A changeset that has already run on shared integration, staging, or production should be treated as **immutable**.

Example of a deployed changeset:

~~~yaml
- changeSet:
    id: "ORD-241-add-status"
    author: "orders-team"
    changes:
      - addColumn:
          tableName: orders
          columns:
            - column:
                name: status
                type: varchar(24)
~~~

After it runs, a branch wants to change `varchar(24)` to `varchar(32)`. If the old changeset is edited directly:

- Its content may no longer match the checksum stored in `DATABASECHANGELOG`.
- Already-deployed databases and undeployed databases may behave differently.
- A fresh environment might create a 32-char column while an older environment still has 24 chars.
- History no longer accurately reflects what changes occurred.

The right approach is usually to create a new changeset:

~~~yaml
- changeSet:
    id: "ORD-318-expand-status-length"
    author: "orders-team"
    changes:
      - modifyDataType:
          tableName: orders
          columnName: status
          newDataType: varchar(32)
~~~

Actual SQL and rollback behavior must be verified per DBMS. If the old changeset has not been deployed to any shared environment, the team may edit it on the feature branch before release, provided they confirm no database has recorded that identity.

### 10.1. Do Not Use clear-checksums to Legalize Rewriting History

`clear-checksums` exists for managing checksums in controlled situations; it does not make editing deployed changesets safe, nor does it synchronize schemas across environments.

When facing a checksum mismatch:

1. Identify the changeset identity and where it was deployed.
2. Retrieve the previously released changelog artifact.
3. Compare contents and checksums.
4. Inspect the actual schema.
5. Create a new changeset for subsequent changes if appropriate.
6. Only use special checksum management operations after a reviewed decision and plan.

## 11. Filename and logicalFilePath Conflicts

A branch might move a migration file from:

~~~text
releases/2026/11/ORD-241-add-order-status.yaml
~~~

to:

~~~text
domains/orders/ORD-241-add-order-status.yaml
~~~

Liquibase can treat the changed path as part of the identity. On a database that already stored the old `FILENAME`, the new path may cause the changeset to be recognized as a different identity.

If directory restructuring is needed:

- Preserve a compatible logical path using `logicalFilePath` when supported by the version/format.
- Check the syntax and scope of `logicalFilePath` in the version in use.
- Cross-check `FILENAME` values in `DATABASECHANGELOG`.
- Test against both a copy of a deployed database and a fresh database.
- Never just move paths in Git and assume Liquibase automatically recognizes it as the same changeset.

This is why changelog structure should be stabilized before broad releases.

## 12. Multiple Branches Creating Changesets Affecting the Same Object

For example, two independent branches both want to add an index to the `orders` table:

- Branch A creates `idx_orders_created_at`.
- Branch B also creates an index on the same column named `idx_orders_created`.

Git reports no conflict because the files differ. Yet after merging, two nearly identical indexes may exist, increasing write and storage overhead.

Before merging:

1. Search changelogs across the repository by table/column/index name.
2. Check existing and in-flight changesets.
3. Discuss with the table owner.
4. Decide between one shared index or two indexes with distinct purposes.
5. Inspect query plans and workloads if needed.
6. Remove redundant migrations prior to deployment.

Similarly, two branches adding columns with different meanings under the same name is a schema conflict that must be resolved in data design, not by renaming a changeset ID.

## 13. Conflicts Caused by Data Changes

Data migrations can conflict even when schemas do not.

For example, branch A normalizes values:

~~~sql
UPDATE customer
SET status = upper(status);
~~~

Branch B assumes `status` is already normalized and uses that value to backfill another column.

If B runs before A, rows may be missed. If A runs after B, conditions or mappings may no longer hold.

You must:

- Document data dependencies between changesets.
- Design updates with well-defined, verifiable scopes.
- Verify row counts before and after.
- Ensure reruns do not multiply effects.
- Determine whether rollback can restore prior values.
- Test with representative data, including NULLs, legacy values, and edge cases.

Do not rely on Git branch order to guarantee data ordering; express dependencies in the release changelog and deployment process.

## 14. Contexts and Labels Do Not Replace Branch Management

Contexts or labels can be attached to a changeset:

~~~yaml
- changeSet:
    id: "RPT-118-add-reporting-index"
    author: "reporting-team"
    labels: reporting
    context: reporting
    changes:
      - createIndex:
          tableName: orders
          indexName: idx_orders_created_at
          columns:
            - column:
                name: created_at
~~~

These attributes filter changesets when running Liquibase based on runtime configuration. However, contexts/labels should not be used to tag "which Git branch a changeset belongs to."

Reasons:

- The branch may merge to main while the old context remains.
- Environments may run different filters.
- A changeset skipped during one update can leave missing dependencies.
- Contexts/labels do not replace include order or identity.

Use them for genuine deployment purposes such as feature groups, DBMS targets, or environments under a clear policy—not to hide unintegrated changesets.

## 15. Shared Development Databases: Convenient but Risky

Multiple developers may share a dev database for testing. This gives quick feedback but easily breeds drift:

- Branch A runs an update and adds a column.
- Branch B lacks A's changeset, yet B's app still works because the column exists in the shared dev DB.
- B merges and deploys to a clean database, failing because the column is missing.
- One developer rolls back branch A, breaking the environment branch B is using.

**A shared database is not a reliable representation of any single branch's state.**

Prefer:

- A dedicated database per branch or per CI job.
- Ephemeral containers/databases running the same DBMS as target environments.
- Versioned, reproducible seed data.
- Shared integration databases reserved only for scheduled integration testing.
- Clear tracking of which changesets have been applied to which environment.

### 15.1. If You Must Use a Shared Database

Establish rules:

1. Only one pipeline or designated person runs migrations at a time.
2. Never arbitrarily roll back another branch's changesets.
3. Record artifacts and the list of executed changesets.
4. Reset/rebuild the environment via an agreed process if drift grows too large.
5. Never treat a shared database as sole proof that an isolated branch can build the schema.

## 16. What Problem Does DATABASECHANGELOGLOCK Solve?

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate migration execution on a database. This mechanism prevents two Liquibase processes from running concurrent updates against the same database metadata in an uncontrolled way.

However, this lock **does not solve all collaboration conflicts**:

- It does not merge changelog files in Git.
- It does not detect two branches creating the same index before execution.
- It does not guarantee correct include ordering.
- It does not stop DBAs from running DDL directly.
- It does not stop applications from writing data during a migration.
- It does not make implicit-commit DDL transactional.
- It does not replace reviews and CI.

### 16.1. When a Pipeline Waits on the Lock

If one job is running Liquibase, another job may wait or fail to acquire the lock depending on configuration and timeouts.

Handling procedure:

1. Identify which job/pipeline holds the lock.
2. Check whether the process is still active.
3. Inspect logs of the running job.
4. Never delete the lock simply because a new job is waiting.
5. Clear a stuck lock only after confirming no migration process is active.
6. Afterward, inspect both the schema and `DATABASECHANGELOG`.

Releasing the lock does not automatically undo a changeset that already altered the schema before the process stopped.

## 17. Rebase and Merge: Impact on Changelogs

A long-lived feature branch may have created changesets based on an older state of `main`. Meanwhile, `main` received other migrations.

When rebasing:

- New changelogs from `main` enter the branch history.
- The feature's changeset file must still be preserved.
- Master includes may need updating to match the new layout.
- Dependencies must be re-evaluated.
- Never alter ID/author/path merely to resolve conflicts.
- Re-run `validate` and integration tests on a fresh database.

Illustrative Git commands:

~~~bash
git fetch origin
git rebase origin/main
~~~

Or merge:

~~~bash
git fetch origin
git merge origin/main
~~~

Git commands only resolve source-code history. Afterward, you still must verify changelogs, include order, SQL, and schema. Never assume a finished rebase/merge means migrations are properly integrated.

### 17.1. When Rebase Rewrites Commits

Rebasing creates new commits without automatically changing changeset identity. Liquibase does not use Git commit hashes as default changeset identifiers. However, if changelog contents or paths are altered during a rebase, checksums/identities can change.

## 18. Recommended Feature Branch Integration Workflow

An applicable workflow:

~~~mermaid
flowchart TD
    A[Developer creates feature branch] --> B[Add separate changeset file]
    B --> C[Check ID, dependencies, and rollback]
    C --> D[CI runs validate and isolated DB test]
    D --> E[Review PR]
    E --> F[Merge into integration/main]
    F --> G[Check master includes and order]
    G --> H[Test changelog on clean database]
    H --> I[Test upgrade from representative baseline]
    I --> J[Review update-sql and release]
~~~

Details:

1. Create a separate changeset file with a unique ID.
2. Document affected tables/columns/objects and dependencies.
3. Add appropriate preconditions; do not use `MARK_RAN` to mask errors.
4. Write a rollback or explicitly document a forward-fix plan if irreversible.
5. CI runs `validate` and tests on an isolated database.
6. Review SQL, include paths, identity, and ordering.
7. Merge into the integration branch.
8. Test from both an empty database and a baseline database.
9. Generate `update-sql`/`rollback-sql` for review.
10. Release in the approved order.

## 19. Two Essential Types of Test Databases

A branch test suite should cover two different baselines:

| Database type | Purpose | What it catches |
|---|---|---|
| **Empty database** | Run the full changelog from scratch | Missing includes, wrong order, missing dependencies, or broken baseline construction |
| **Baseline database** | Simulate an existing environment then apply new migrations | Upgrade failures, precondition issues, checksums, and legacy schema differences |

If the project officially supports multiple DBMSs, run tests on every supported DBMS/driver. Testing only on H2 may miss dialect differences, implicit DDL commits, or locking behavior in PostgreSQL/MySQL/Oracle/SQL Server.

### 19.1. Dedicated Test Database per Branch

Each CI job should get its own database/schema, potentially named after the pipeline run ID. This prevents:

- Another branch's changesets from altering test state.
- Rollbacks from breaking data in an active job.
- A branch from accidentally relying on migrations not yet in the repository.
- Previous job's `DATABASECHANGELOG` affecting subsequent jobs.

Clean up test databases per CI policy after saving logs and required results.

## 20. Checking Changelogs After Merging

After merging, run steps appropriate for your project's Liquibase version:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate

liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose

liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

Review:

- Does the root changelog include all required files?
- Is any file included twice?
- Are any changeset IDs/authors/paths unintentionally duplicated?
- Do dependent changesets appear after foundational objects?
- Does the SQL target the right schema?
- Do context/label filters omit any needed migrations?
- Are any changes unexpectedly using `MARK_RAN`, `runAlways`, or `runOnChange`?
- Did a merge conflict leave any destructive `DROP`/`ALTER` behind?

`status` does not replace `validate`, and `update-sql` does not prove SQL will execute cleanly. Run integration tests on the target DBMS.

## 21. Checksum Conflicts When Two Branches Edit the Same Changeset

Suppose a changeset is already deployed to staging. Branch A changes a data type, and branch B changes a comment. During merge, one branch may have edited the old changeset file directly.

The result can be a checksum mismatch on staging/production, while fresh databases build schemas with the edited definition. Two environments using the same changelog repository end up diverging.

Resolution:

1. Identify where the changeset has already been deployed.
2. Restore the previously released content as the historical record if needed.
3. Create a new changeset for the data type/comment change.
4. Inspect `update-sql` against a database with real history.
5. Verify data and schema.
6. Never run `clear-checksums` or manually edit `DATABASECHANGELOG` just to turn a pipeline green.

If the changeset only exists on personal branches and has never been deployed to any shared database, the team may edit it before merging, provided they align on one final version.

## 22. When Two Branches Have Migrations Already Run on the Same Shared Environment

This scenario is trickier than a Git conflict.

Suppose:

- Branch A already ran changeset A on shared dev.
- Branch B also already ran changeset B on shared dev.
- A depends on B, yet the integrated master changelog orders A before B.

The shared dev database succeeds because B was applied earlier, whereas a clean database fails because A executes before B.

**Execution history on a shared database does not reflect integrated changelog ordering.**

Handling steps:

1. Record the actual history of the shared database.
2. Determine the dependency between A and B.
3. Inspect both the schema and `DATABASECHANGELOG`.
4. Provision a fresh database and run the integrated changelog from scratch.
5. If the integrated order is wrong, fix the changelog before release.
6. Do not alter the ID/path of already-deployed A or B merely to shift order.
7. If a corrective migration is needed, create a new changeset with explicit dependencies.

## 23. Rollback When Changes Come From Multiple Branches

A rollback can impact another branch's changes if two changesets touch the same object.

Example:

- A adds column `orders.status`.
- B creates an index on `orders.status`.
- C updates a view using `orders.status`.

If A is rolled back first, B/C may still depend on the `status` column and the rollback will fail or leave the schema invalid.

Rollback order must reverse dependencies:

~~~text
Rollback C: restore/drop dependent view
Rollback B: drop index
Rollback A: drop column
~~~

This is the logical sequence. Exact SQL depends on the DBMS and object definitions.

**Never roll back an isolated changeset simply because its Git branch was closed.** Once a changeset is released and others depend on it, you need a full chain rollback plan or a forward fix.

## 24. Forward Fixes Usually Beat Rewriting History

After a changeset deploys, teams sometimes realize the initial design was imperfect. Editing the old file directly is tempting, yet it breaks consistency between deployed and fresh databases.

A forward fix adds a new changeset to move the schema from its current state to the desired state.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-352-correct-order-status-default"
      author: "orders-team"
      changes:
        - addDefaultValue:
            tableName: orders
            columnName: status
            defaultValue: NEW
~~~

This example only illustrates the concept; verify data types, default values, and behavior on your actual DBMS.

Benefits of a forward fix:

- History clearly shows both the mistake and the correction.
- Deployed databases and fresh databases run the exact same sequence of changes.
- No need to force old changeset checksums to match again.
- Easier to review and investigate.

However, a forward fix must also include proper preconditions, a rollback/forward plan, and data testing.

## 25. Handling Dependent Migrations via Expand–Migrate–Contract

When multiple branches modify the same data contract, split work into compatible phases:

**Expand:** add new columns or structures while the legacy app keeps working.

**Migrate:** update data and deploy applications compatible with both old and new structures.

**Switch:** move reads/writes to the new structure.

**Contract:** drop old columns or constraints once no dependencies remain.

Example:

~~~text
Branch A:
  add orders.status_new (nullable)

Branch B:
  deploy application dual-write / compatible read

Integration:
  backfill status_new
  verify consistency

Release:
  switch reads to status_new
  enforce constraint

Later release:
  drop legacy_status
~~~

This is a release coordination pattern—not every step belongs in one changeset. Clearly define owners and integration order between database branches and application branches.

## 26. Ownership and Code Review for Changelogs

A team can use CODEOWNERS or review rules to assign responsibility for:

- Root/master changelog.
- Each domain's schema.
- Data-destructive migrations.
- Stored procedures/functions.
- Privileges and security grants.
- Baselines and `logicalFilePath`.
- Changes impacting multiple services.

Reviewers must understand not only YAML syntax but also the generated SQL and database behavior.

### 26.1. Pull Request Review Checklist

- Is the ID unique and meaningful?
- Does `author` follow conventions?
- Is `filename`/`logicalFilePath` kept stable?
- Has the root changelog included the file properly?
- Are dependencies declared and ordered?
- Do preconditions reflect expected state accurately?
- Is `MARK_RAN` hiding errors?
- Can the rollback restore the data/objects?
- Was any previously deployed changeset modified?
- Is any SQL dependent on the DBMS or executor?
- Have tests on both a clean database and a baseline database passed?
- Are any other migrations affecting the same object?

## 27. Automated Conflict Detection Before Merging

CI can check several mechanical errors:

- Two changesets with duplicate ID/author/path.
- Duplicate IDs under internal conventions.
- Unincluded changelog files.
- Non-existent include paths.
- Leftover conflict markers.
- Invalid changelog validation.
- New changesets modifying already-deployed files against repository policy.
- SQL or migration tests failing on a clean database.
- Changesets depending on objects that do not exist at execution time.

Some checks—such as dependencies between views and columns—require SQL or catalog understanding, making pure regex insufficient. CI should combine static checks with **integration tests executing Liquibase** against a real database.

### 27.1. Do Not Write a Custom Script to Infer All Identities Unless Needed

If uniqueness checks are required, use parser tools or Liquibase's own validation mechanisms for your version. Simple regex over YAML can miss anchors, nested includes, formatted SQL, or `logicalFilePath`.

The goal is early detection, not building an incomplete parser and trusting it as a source of truth.

## 28. Sample Workflow Template for Development Teams

A practical workflow can be standardized:

| Stage | Responsible role | Evidence |
|---|---|---|
| Change design | Feature owner + DBA/domain owner | Dependencies, schema contract |
| Author changeset | Developer | Separate file, ID/author, rollback |
| Local verification | Developer | Validate, update-sql, DB test |
| PR review | Code owner | Identity, SQL, dependencies, data risk |
| Integration | Maintainer/release owner | Master includes and order |
| CI integration | Pipeline | Clean DB + baseline tests |
| Release | Release owner | Artifact, history, deployment ID |
| Post-deploy | On-call/database owner | Schema verification, drift, logs |

One person need not do everything; what matters is that each step has an owner and verifiable output.

## 29. Practice Scenario: Two Branches Modifying the orders Table

**Context:** Two developers work independently.

Branch A creates a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-410-add-status"
      author: "orders-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
~~~

Branch B creates an index:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "RPT-208-index-status"
      author: "reporting-team"
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
~~~

### 29.1. Requirements

1. Create two separate changeset files.
2. Document the dependency that the index requires the `status` column.
3. Integrate both files into master in the right order.
4. Run `validate` and `status`.
5. Run `update-sql`.
6. Test on a clean database.
7. Test on a database with a baseline.
8. Verify the actual index in the catalog.
9. Review rollback order: index first, then column.
10. Save CI results.

### 29.2. Questions

- If master includes B before A, what happens?
- If developer B tested on a shared DB that already had `status` from branch A, while a clean DB lacks the column, why can local testing mislead?
- If A already deployed to staging and then changed the column type in the old file, how should that be handled?
- If B is already deployed to production, can A be rolled back independently?
- Does `DATABASECHANGELOGLOCK` prevent two developers from creating semantically duplicate changesets in Git?

### 29.3. Guided Answers

- B can fail because the column does not exist yet.
- The shared database has drift from another branch, so it does not represent an isolated branch state.
- Deployed changesets should remain untouched; create a new changeset to modify the type.
- Dependency B → A must be respected; rolling back A first can break B.
- Liquibase locking only coordinates Liquibase processes on a database; it does not detect Git conflicts or duplicate designs.

## 30. Practice Scenario: Master Changelog Conflict

Two branches both add includes to master. Git reports a conflict.

**Resolution requirements:**

1. Read both new changeset files and identify affected objects.
2. Identify dependencies.
3. Merge both includes if both are needed.
4. Set the right order.
5. Remove conflict markers and verify YAML.
6. Run `validate`.
7. Check `status` and `update-sql`.
8. Run the migration on a clean database.
9. Run the migration on a database with a baseline.
10. Verify `DATABASECHANGELOG` and the catalog.

Do not pick just one side merely to get Git to report a clean merge. The result must be valid in both source structure and schema.

## 31. Common Errors and Resolutions

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Git merge succeeds, but update fails | Semantic/dependency conflict | Test on a clean database and check order |
| Duplicate changeset | Duplicate ID/author/path or duplicate include | Inspect identity and changelog graph |
| Duplicate column/index | Two branches created the same object | Consolidate intent; remove redundant migration before deploy |
| Checksum mismatch | Deployed changeset was edited | Keep old content; create a new changeset |
| Changeset runs twice | Path/identity changed or history in wrong schema | Check `FILENAME`/`logicalFilePath` and metadata |
| Changeset file does not run | Missing include or filter mismatch | Check master and context/labels/dbms |
| Index runs before column | Wrong include order | Order dependencies in the changelog |
| View references missing column | View migration merged out of order | Place foundational changesets before the view |
| Rolling back one branch breaks another | Two migrations depend on the same object | Roll back in reverse dependency order or forward fix |
| Dev tests pass, but CI fails | Shared database already had schema from another branch | Dedicated database per branch/job |
| CI waits on `DATABASECHANGELOGLOCK` | Another pipeline is updating | Check active processes; never clear lock blindly |
| `includeAll` loads unwanted files | Directory contains draft files or unclear order | Separate directories and verify `includeAll` rules |
| Noisy diffs between environments | Different filters/schema scopes | Fix scope and DBMS/version |
| Contexts/labels omit changesets | Inconsistent runtime filters | Document filters explicitly and test every environment |
| Editing old file to change order | Deployed changelog was mutated | Add a new changeset; preserve history |
| Merge drops an include | Wrong conflict side chosen | Compare file lists and test master |
| Rebase changes paths | Folder refactoring did not preserve logical path | Verify identity and history |
| Data migration runs repeatedly | Non-idempotent SQL or `runAlways` | Design conditions, markers, and data rollback |

## 32. Pre-Merge Checklist for Multi-Branch Changelogs

- [ ] Each branch uses its own changeset file per convention.
- [ ] IDs are unique and traceable.
- [ ] Authors are consistent.
- [ ] `filename`/`logicalFilePath` remain stable.
- [ ] No duplicate changeset identities or duplicate includes exist.
- [ ] No two migrations unintentionally create/modify the same object.
- [ ] Dependencies among columns, indexes, constraints, views, and data are clear.
- [ ] Include order matches dependencies.
- [ ] No Git conflict markers remain.
- [ ] YAML/XML/JSON/formatted SQL is valid.
- [ ] Previously deployed changelogs have not been altered arbitrarily.
- [ ] Any checksum mismatch has been investigated.
- [ ] Preconditions do not use `MARK_RAN` to hide missing dependencies.
- [ ] Rollbacks follow reverse dependency order and include data checks.
- [ ] Contexts/labels/dbms are used intentionally.
- [ ] `includeAll` does not load out-of-scope files.
- [ ] CI runs on isolated databases without depending on shared dev DBs.
- [ ] Tested on both empty databases and baseline databases.
- [ ] Reviewed `update-sql` and `rollback-sql`.
- [ ] Verified DBMS/version and JDBC/native executor behavior.
- [ ] `DATABASECHANGELOGLOCK` is not touched while processes are running.
- [ ] Post-merge master changelog can rebuild the schema in deterministic order.
- [ ] Artifacts, CI logs, and deployment metadata are saved.
- [ ] Owners approved destructive changes and recovery plans.

**Conclusion:** Collaborating across multiple branches with Liquibase requires simultaneously managing **changeset identity, include structure, dependency order, checksums, and database state across environments**. Creating a separate migration file per branch reduces textual conflicts, yet does not eliminate semantic conflicts when multiple branches touch the same object. Keep deployed changesets immutable, use new changesets for follow-up changes, test on isolated databases, and validate the integrated changelog end-to-end. Only when Git merge, Liquibase `validate`, `update-sql`, and integration tests all pass can a team be confident that the merged migration history is consistent and repeatable.
