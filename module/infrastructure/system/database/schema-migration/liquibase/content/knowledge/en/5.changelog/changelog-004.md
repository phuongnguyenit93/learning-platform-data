# Using includeAll and Controlling Dependency Order

In Liquibase, a root changelog can contain changesets directly or reference child changelogs. As the number of migrations grows, splitting by file helps teams review, trace history, and collaborate across multiple developers. The **includeAll** attribute automatically loads files within a directory, but brings an important responsibility: **Liquibase does not infer a business dependency graph to automatically sort migrations**. Teams must design the directory structure, file naming conventions, and verification workflow to ensure migrations execute in a valid order.

This lesson belongs to the **Changelog** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. Throughout the module, learners manage schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; they practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Here, the focus is organizing changelogs with includeAll, understanding execution order, and avoiding subtle dependency bugs when deploying to databases that already hold data.

## 1. What Problem Does includeAll Solve?

Suppose a project has hundreds of changes: creating customer tables, creating order tables, adding foreign keys, adding indexes, and updating reference data. Placing every changeset in a single file makes that file increasingly unwieldy and prone to merge conflicts when multiple people edit the same spot.

A common approach is placing each change or small group of changes in its own file and using a root changelog as the entry point:

~~~text
db/changelog/
├── db.changelog-master.yaml
└── changes/
    ├── 0001-create-customers.yaml
    ├── 0002-create-orders.yaml
    ├── 0003-add-order-customer-fk.yaml
    └── 0004-seed-reference-data.yaml
~~~

Instead of manually listing each file, the root changelog can use:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
~~~

Liquibase discovers loadable changelogs inside the specified directory, feeds their changesets into the processing pipeline, and decides which changesets to execute against the target database based on recorded history. When a valid file is added to the directory, subsequent runs automatically pick it up without modifying the include list in the root changelog.

**Benefits:** fewer edits to the root file, each PR can carry its own migration, easy grouping by module, and convenient scaling as the team grows.

**Trade-off:** a new file also automatically becomes part of the deployment plan. If its name or location puts it in the wrong order, Liquibase cannot deduce on its own that a table must be created before a foreign key or that data must be prepared before adding a constraint.

## 2. Distinguishing include and includeAll

Both mechanisms organize changelogs into multiple files, but differ in how sources are selected and ordered.

| Criterion | include | includeAll |
|---|---|---|
| Target referenced | A specific file designated via file | A directory designated via path |
| Selection behavior | Loads only explicitly declared files | Loads discovered changelogs inside matching directory |
| Ordering | Follows position of each include in root changelog | Follows position of includeAll in root changelog, then the order of resources enumerated and sorted by includeAll |
| Adding a migration | Must add a corresponding include directive | Can often just place the file in the right directory |
| Dependency control | Explicit; critical ordering is easy to review | Relies on naming conventions, structure, and sorting configuration |
| Primary risk | Forgetting to add an include or misordering manually | Accidentally loading files or shifting order when adding, renaming, or moving files |

Example using explicit include:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/0001-create-customers.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/0002-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/0003-add-order-customer-fk.yaml
      relativeToChangelogFile: true
~~~

The file attribute of include points to a single specific resource; the path attribute of includeAll points to a directory. Both can be used in the same root changelog. For migrations with strict dependencies, explicit include helps reviewers see order directly in the PR. For independent migrations or sets backed by strict naming rules, includeAll reduces file-list maintenance.

You do not need to pick only one mechanism for the whole project. You can use include to orchestrate mandatory phases and includeAll to load independent migrations within each phase.

## 3. Ordering Rules of includeAll

### 3.1. Sort Order Is Resource Name Order, Not File Creation Order

Under normal behavior, includeAll processes discovered changelogs in **alphabetical/lexicographic order of resource path**. Never rely on file creation time, Git commit timestamps, filesystem traversal order, or numeric ordering interpreted arithmetically.

For example:

~~~text
1-create-customer.yaml
10-add-index.yaml
2-create-order.yaml
~~~

Under string comparison, 10 can sort ahead of 2. If add-index depends on the order table, running against an empty database can fail.

Use fixed-width sequence numbers:

~~~text
0001-create-customer.yaml
0002-create-order.yaml
0010-add-index.yaml
~~~

Rules to standardize:

- Use a fixed-width numeric prefix large enough for project scale (such as 0001, 0002, 0003).
- Keep casing, separators, and file extensions consistent; avoid mixing uppercase/lowercase names that make sort order hard to predict.
- Order according to true dependency relationships, not merely creation date or author name.
- Avoid changing names or paths of already-deployed migrations just for cosmetic formatting.
- Keep the directory dedicated strictly to changelogs meant for deployment; keep drafts, backups, and scratch files outside the includeAll scope.

Filename order is only an **operational convention**, not a dependency correctness checker. A migration named 0001 can still fail if it references an object that has not been created yet.

### 3.2. Position in the Root Changelog Also Determines Order

If the root changelog declares multiple include/includeAll elements, Liquibase traverses them in their order of appearance in the changelog. Example:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: schema/
      relativeToChangelogFile: true
  - includeAll:
      path: constraints/
      relativeToChangelogFile: true
  - includeAll:
      path: reference-data/
      relativeToChangelogFile: true
~~~

This configuration expresses three phases: table structure, constraints, then reference data. Files **within each directory** are processed according to includeAll's sorting rules. Thus, there are two ordering levels: group declaration order in the root changelog and file order inside each group.

Ensure every changeset in an earlier group actually supplies the prerequisites for the next group. Reference data does not always run after all constraints: for instance, adding a new NOT NULL constraint to a populated table may require backfilling data first. In that case, split phases appropriately rather than forcing a rigid directory template.

### 3.3. Subdirectories Can Alter the Resource Set and Ordering

includeAll may traverse subdirectories depending on configuration and the Liquibase version in use. When a directory has multiple levels, do not guess order solely from the final filename: the full resource path and Liquibase's comparator can also influence sorting.

If the project uses a complex directory tree, there are three ways to reduce risk:

1. Use a flat directory for migrations that must execute in a single linear sequence.
2. Declare each directory by explicit phase in the root changelog.
3. Use explicit include for sections with especially sensitive ordering.

Some Liquibase versions offer options to bound directory traversal depth or filter by file extension. Check exact syntax and support on the **actual Liquibase version** before using them. Even with filters, always inspect the list of discovered changesets in the pipeline.

## 4. Complete Example: Designing Order for Tables and Foreign Keys

Suppose an ordering system needs a customers table, an orders table, and a foreign key from orders.customer_id to customers.id. The dependency graph is:

~~~mermaid
flowchart TD
    A["Create table customers"]
    B["Create table orders"]
    C["Add FK orders.customer_id → customers.id"]
    D["Insert sample order data"]
    A --> C
    B --> C
    C --> D
~~~

The customers and orders tables can be created independently. The foreign key changeset depends on **both** tables. The subsequent order insert needs valid customer records once the foreign key is active.

### 4.1. Root Changelog

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
~~~

### 4.2. File 0001-create-customers.yaml

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 0001-create-customers
      author: team
      changes:
        - createTable:
            tableName: customers
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(255)
                  constraints:
                    nullable: false
                    unique: true
~~~

This changeset creates the customers object. On the lab PostgreSQL instance, check the auto-increment type generated by Liquibase with your actual database version and driver.

### 4.3. File 0002-create-orders.yaml

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 0002-create-orders
      author: team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: bigint
                  constraints:
                    nullable: false
~~~

At this step, the customer_id column exists, though the foreign key has not yet been added. Separating the constraint helps learners see the relationship between table creation order and constraint creation order.

### 4.4. File 0003-add-order-customer-fk.yaml

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 0003-add-order-customer-fk
      author: team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customers
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: customer_id
      changes:
        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableName: customers
            referencedColumnNames: id
            constraintName: fk_orders_customers
~~~

Preconditions inspect database state before adding the foreign key. If a table or column does not exist yet, Liquibase stops with HALT instead of recording an incomplete deployment step.

This is only a safeguard. Preconditions **do not replace** proper file ordering, because the workflow can still fail or diverge between fresh and existing environments if a migration is misplaced.

### 4.5. When Data Dependencies Arise

Suppose file 0004-insert-orders.yaml inserts an order for customer ID 1. This migration only succeeds if customer ID 1 already exists; having the table and foreign key creation order right is still not enough.

The team can add a changeset seeding customers before inserting orders, using stable identifiers or key-lookup queries rather than assuming auto-increment ID always equals 1. If running a data migration targeting production, ensure statements are intentionally idempotent, have explicit data conditions, and are tested on databases with existing data.

Key lesson: **dependencies across migrations include schema, constraints, data, and application version compatibility**, not just table creation order.

## 5. Design Dependency Rules Before Naming Files

An effective practice is mapping dependency edges first, then choosing names or directories. For each migration, ask:

- Which existing tables, columns, data types, schemas, views, or extensions does it require?
- Which existing reference rows does it require?
- Does it alter a constraint that existing data might not yet satisfy?
- Does it require the previous application version to keep working during rollout?
- On rollback, which objects must be removed or restored first?

Example of a valid sequence for column changes:

~~~text
0001-add-new-column.yaml
0002-backfill-new-column.yaml
0003-validate-backfill.yaml
0004-add-not-null-constraint.yaml
0005-switch-read-path.yaml  (application step, usually not inside changelog)
0006-drop-old-column.yaml   (after confirming no clients still use it)
~~~

In practice, the application cutover step usually occurs in a separate deployment, not a Liquibase file. Distributed systems should follow the **expand–migrate–contract** strategy: expand schema backward-compatibly, migrate data and application, and only contract the old schema afterward. includeAll only controls the load order of files; it does not orchestrate the full application release lifecycle.

### When Is Explicit include Needed?

Use explicit include if:

- A change with critical dependencies must be immediately visible to reviewers in the root changelog.
- Migrations from multiple directories must be interleaved in an order that cannot be cleanly expressed by names.
- Automatically picking up new files in a directory poses high risk.
- The team wants to lock the exact list of migrations for a release prior to testing and production rollout.

A hybrid structure might look like:

~~~yaml
databaseChangeLog:
  - include:
      file: bootstrap/0001-create-core-schema.yaml
      relativeToChangelogFile: true
  - includeAll:
      path: features/
      relativeToChangelogFile: true
  - include:
      file: constraints/0900-add-critical-constraints.yaml
      relativeToChangelogFile: true
~~~

Confirm that files under features do not depend on constraints declared later and do not accidentally duplicate a migration already explicitly included. Never overlap a parent directory scan with individually included subdirectories if doing so causes duplicate changes.

## 6. Common includeAll Attributes to Know

| Attribute | Purpose | What to Control |
|---|---|---|
| path | Specifies the directory containing child changelogs | Path must match actual resource location at runtime |
| relativeToChangelogFile | Determines whether path is resolved relative to the changelog containing includeAll | Useful when packaging resources with the application |
| errorIfMissingOrEmpty | Controls behavior when the specified directory does not exist or has no valid files | For mandatory migration directories, fail loudly rather than silently |
| endsWithFilter | Filters resources by filename suffix (when supported by Liquibase version) | Prevents loading non-changelog files; verify exact syntax and version support |
| minDepth / maxDepth | Bounds directory traversal depth (when supported) | Helps govern directory tree; revisit when restructuring |
| resourceComparator | Enables a custom resource comparator in supported environments | Increases complexity, depends on Java code and classpath; avoid if naming rules suffice |

Example showing YAML file filtering:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
      errorIfMissingOrEmpty: true
      endsWithFilter: .yaml
~~~

Supported options and syntax vary across Liquibase versions. Check documentation for your exact running version and run validate via the CLI/application before adopting advanced attributes.

**Do not use a custom comparator to hide confusing dependency rules.** If reviewers cannot see the order and rationale from the changelog structure itself, operations and debugging become harder. Only consider resourceComparator when a tested, specific need exists and the team controls both comparator code and runtime version.

## 7. Keeping Changeset Identity Stable When Reorganizing Directories

A changeset is identified by the combination of **ID, author, and changelog file path** (or a correspondingly configured logical file path). The DATABASECHANGELOG table stores these fields so Liquibase knows which changes have already run.

Original example:

~~~text
db/changelog/changes/0001-create-customers.yaml
~~~

Later, the team moves it to:

~~~text
db/changelog/2026/0001-create-customers.yaml
~~~

Even though ID and author remain unchanged, the changed path can cause Liquibase to view this as a different changeset and attempt to execute it again. Outcomes include "table already exists" errors, duplicate constraint names, or re-inserted data. If the old file also remains inside the includeAll region, the changeset could even be discovered in both locations.

To reduce risk:

1. Establish stable naming and directory structures early.
2. Treat migrations already executed in shared environments as immutable history.
3. When adjusting a released migration, prefer creating a new changeset rather than editing or renaming the old file.
4. If a move is unavoidable, research **logicalFilePath** behavior for your specific Liquibase version, verify inheritance/path rules, and test on a database with existing history before deploying.
5. Compare the list of changesets Liquibase plans to run before and after moving; never assume changing a path is harmless.

**Checksums** detect modifications to already-deployed changeset contents, but do not replace identity and path management. A misconfigured includeAll layout can cause changes to be re-recognized even when content has not changed.

## 8. Adding New Migrations to an Already-Deployed System

This is the most critical scenario in long-term operations.

Suppose production has already run files 0001, 0002, and 0003. The team creates a new file 0000-create-extension.yaml thinking it needs to run before everything else. When the changelog runs again:

- On a **fresh database**, Liquibase processes 0000 before 0001 by filename order; the outcome may differ from the original design flow.
- On the **production database**, changesets 0001–0003 are already recorded in DATABASECHANGELOG, while 0000 is unexecuted. Liquibase can apply 0000 after the system already has the schema and data from the other three changesets.

Thus, a single changelog can produce two distinct execution histories depending on database state. This is not automatically wrong in every case, but it must be deliberately designed and tested.

For projects using ascending prefixes, **new migrations should normally be appended to the end of the existing release chain**. If data or structure that an older migration expected must be prepared, write an appropriate follow-up change for the current database state; never assume choosing a smaller filename prefix makes Liquibase rewrite history.

Likewise, renaming files to reorder them after deployment does not make Liquibase re-run recorded changesets in the new order. It can also alter changeset identity due to path changes. Review workflows must therefore test both **fresh install** and **upgrade from prior versions**.

## 9. Do Preconditions, Contexts, and Labels Replace Dependency Ordering?

### 9.1. Preconditions Are Guards, Not a Sorter

Preconditions can check whether a table exists, a column exists, the database is in a given state, or matching data rows exist. They are useful for failing early with clear messages. For instance, HALT on a missing table is a far better signal than letting a DDL statement fail ambiguously.

However, preconditions do not move a table-creating migration forward in the queue. If a prerequisite migration is missing, fix the changelog structure or changeset selection; do not use preconditions as a substitute ordering orchestrator.

Exercise particular caution with MARK_RAN: it can mark a changeset as having run even though the change was never actually executed. Used improperly, the database ends up with an apparently complete history while missing required structure or data.

### 9.2. Contexts and Labels Can Break Dependency Chains

Contexts and labels allow selecting changesets by environment or purpose. Yet they can also cause only half of a dependency chain to be selected.

Example: the changeset creating the order_status table is restricted to the dev context, while the changeset adding a foreign key to order_status is unrestricted. In production, the table is not created, yet the foreign key is still attempted, resulting in an error.

Rules:

- Migrations creating core schema must share consistent scope across environments that share that schema.
- If a changeset depends on another filtered by context/label, filter expressions must be compatible.
- Sample data intended only for development must be separated from reference data required by production.
- Test the exact context/label combinations used by the pipeline rather than only running local defaults.

Do not use contexts/labels as an access-control mechanism. Who is permitted to alter schema is governed by database permissions, pipelines, and deployment policy.

## 10. Interaction with Rollback and Teardown Dependency Order

A migration sequence that is valid moving forward does not guarantee rollback is always safe. If the orders table holds a foreign key referencing customers, customers cannot be dropped before removing the foreign key or handling dependent objects.

Normally, when rolling back by changeset count or to a suitable tag/point, Liquibase processes recorded changes in reverse order. Yet rollback capability per changeset still depends on change type, database engine, and how rollback was declared. Custom SQL or one-way data migrations may lack automatic rollback.

With our example structure:

~~~text
Forward deploy:
0001 create customers
0002 create orders
0003 add FK orders → customers

Rollback to before 0001:
0003 drop FK
0002 drop orders
0001 drop customers
~~~

If a changeset deleted or transformed data, structural rollback does not automatically restore lost information. For production, maintain tested backup/restore or forward-fix procedures.

When deciding to place a file under includeAll, migration authors should answer both questions: what conditions must exist **before execution**, and which objects or data must be handled **during rollback**.

## 11. Verifying Order Before Running Real Migrations

Never conclude order is correct simply by glancing at filenames. Verify the changes Liquibase actually discovers when running with the chosen classpath, search path, context, label, and version.

### 11.1. Inspecting Structure and Planned List

With the Liquibase CLI configured with the proper database connection, changelog, and permissions, you can run the corresponding commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Meaning of each step:

- **validate:** checks validity at the level Liquibase can verify, catching declaration errors, broken references, and changeset issues.
- **status --verbose:** lists unapplied changesets on the target database; useful for cross-checking list and position.
- **update-sql:** previews generated SQL for pending changes so reviewers can inspect target objects, order, and planned syntax.

Exact command names, options, and validation scope should be checked against the Liquibase version your team uses. All three steps **do not replace** execution testing on a representative database: preconditions can depend on data state, DDL can lock tables, and syntactically valid SQL can still fail due to permissions or constraints.

When actually running update on a lab database, check history:

~~~sql
SELECT id, author, filename, orderexecuted, dateexecuted, exectype
FROM databasechangelog
ORDER BY orderexecuted;
~~~

DATABASECHANGELOG records applied history for a database. It does not prove every environment holds identical data; verify objects, constraints, and data outcomes with independent queries.

### 11.2. Testing Against Two Database States

A reliable verification workflow requires at least two scenarios:

| Scenario | Purpose | Must Confirm |
|---|---|---|
| Completely fresh database | Verify the entire changelog builds the system from scratch | All tables, indexes, constraints, and required data are created in proper order |
| Database already running prior release | Verify safe upgrade when changeset history already exists | Only needed new changesets are applied, old history does not re-run due to path changes, existing data is intact |

When a project supports multiple database engines or engine versions, test on each supported configuration. If the pipeline uses different contexts/labels than local runs, test those exact combinations too, especially paths that might skip prerequisite migrations.

### 11.3. Verifying includeAll Scope Inside Packaged Artifacts

With Spring Boot, changelogs typically live on the classpath, such as the resources directory:

~~~text
src/main/resources/
└── db/changelog/
    ├── db.changelog-master.yaml
    └── changes/
        ├── 0001-create-customers.yaml
        ├── 0002-create-orders.yaml
        └── 0003-add-order-customer-fk.yaml
~~~

Common configuration:

~~~properties
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
~~~

Ensure child changelog files are genuinely packaged inside the JAR or container image. A configuration that works from source directories yet omits resources after build can cause file-not-found errors or produce a different migration set than expected.

Do not rely on OS filesystem listing order. Verify directly through Liquibase in the artifact's actual runtime environment. For multi-replica applications, teams should clearly decide whether migrations run in a pre-deployment job or at application startup, and ensure no deployment processes overlap.

## 12. Common Pitfalls When Using includeAll

| Symptom | Likely Cause | Resolution |
|---|---|---|
| File 0010 runs before 0002 | Inconsistent numeric width in filenames | Use fixed-width prefixes for new files; for deployed files, assess path-change risks before renaming |
| Error: table/column does not exist | Dependent changeset ran before object-creating changeset | Map dependency graph; fix order with appropriate structure and follow-up files |
| Unintended files get loaded | Directory holds draft changelogs or traversal config is too broad | Narrow directory scope, apply version-supported filters, move drafts outside includeAll |
| Works in IDE but fails in JAR | Child changelogs missing from artifact or classpath differs | Check resource packaging and relativeToChangelogFile/search path settings |
| Existing database reports table already exists after moving files | ID/author stayed the same while changeset identifier path changed | Inspect DATABASECHANGELOG; review logicalFilePath and safe migration procedures |
| Fresh database passes but production upgrade fails | Only fresh install was tested, skipping existing history | Test upgrading from baseline/previous version to new version as well |
| Dev succeeds but production lacks table | Context/label filtered out prerequisite changesets | Cross-check environment filters and dependency scope |
| Duplicate changelog or reference cycle | Overlapping include/includeAll or changelog indirectly reloads itself | Separate directory scopes, remove duplicate declarations, and inspect reference paths |
| Rollback fails due to FK | Reversed changesets fail to satisfy dependency relationships | Test rollback on representative database; write explicit rollback where needed |
| New migration runs out of expected order on existing database | Added a file whose prefix sorts ahead of already-executed files | Inspect history before naming; release new migrations continuing from current state |

When investigating failures, start from the root changelog, includeAll paths, and the changeset list read by Liquibase. Next inspect DATABASECHANGELOG on the target database to see execution state; finally inspect actual tables, constraints, and data. Never edit DATABASECHANGELOG manually or clear checksums to mask ordering bugs.

## 13. Team Conventions and CI/CD Integration

For repositories with multiple contributors, include the following rules in code review:

1. **One primary entry point:** Root changelog is version-controlled and referenced consistently by application and pipeline.
2. **Ascending, fixed-width prefixes:** Migration authors pick clear filenames that do not intrude into already-deployed history ranges without a verified reason.
3. **Small files, clear intent:** Each file holds one or a few tightly related changesets, easy to review and investigate.
4. **Stable identifiers:** Never casually modify ID, author, name, or location of deployed files; use new changesets to adjust database state.
5. **Explicit dependencies:** PRs document which tables, columns, data, or application versions a migration requires.
6. **Consistent filters:** Dependent changesets must operate under compatible contexts/labels.
7. **Two-way verification:** Test from an empty database and test upgrading from a database carrying prior release history.
8. **Preview SQL:** Review planned SQL and preconditions affecting whether migrations run or skip.
9. **Rollback/forward-fix:** Every risky change must have a recovery plan; protect critical data.
10. **Lock release artifacts:** Verify packaged changelog contents, Liquibase version, and target database before production rollout.

A CI/CD pipeline can validate syntax, build artifacts, spin up a test database, execute changelogs, and run schema/data checks. Upgrade pipelines need an additional database migrated to the prior release before applying the new version. If a project develops across parallel release branches, define rules for resolving prefix collisions and dependencies; never assume filenames generated on separate branches will automatically form a valid order upon merge.

## 14. Self-Check Practice Exercise

On the module's PostgreSQL lab, perform the following steps in order:

1. Create a root changelog with includeAll pointing to a changes directory in the same resource tree.
2. Create two files with prefixes 0001 and 0002 to create customers and orders, then create 0003 to add the foreign key.
3. Inspect the changeset list and planned SQL before running update.
4. Run migrations on an empty database; inspect tables and foreign keys, then query DATABASECHANGELOG ordered by orderexecuted.
5. Create a second lab database already at state 0001–0002, then run up to 0003; compare against the freshly built database.
6. On a separate throwaway copy, try naming files 1, 2, 10 to observe the difference between lexicographical string sorting and numeric sorting; do not test this on a shared database.
7. Try adding a file whose prefix precedes executed history. Use status and update-sql to predict what happens on a populated database, then compare with a fresh database.
8. Place a dev-only seed migration in the same directory using context/label; verify no production migration depends on filtered-out data.
9. Test rollback in a disposable environment, verifying dependent objects and remaining data.

Completion criteria: learners can explain why filenames alone do not guarantee valid order, distinguish include from includeAll, read change history on each database, and predict consequences when adding or moving migrations after deployment.

## 15. Pre-Merge Checklist for a PR Using includeAll

| Check Question | Required Evidence |
|---|---|
| Does root changelog load the intended directory? | Path, classpath, and file locations verified |
| Are new files placed inside the right includeAll scope? | Discovered file list matches PR |
| Do filenames comply with ordering conventions? | Fixed-width prefix; no ordering collision introduced |
| Are any dependencies unmet? | Table, foreign key, data, and application version graph reviewed |
| Could contexts/labels skip prerequisite migrations? | Verified with each environment's exact filter settings |
| Were any already-executed files renamed/moved? | If yes, identity-preservation plan and upgrade test completed |
| Are there unexpected checksum changes? | Compared changelog against DATABASECHANGELOG, resolved via proper migration |
| Can a fresh database build from scratch? | Fresh install test results |
| Can an existing database upgrade cleanly? | Upgrade test results with existing data |
| Is recovery possible on failure? | Rollback or forward-fix and backups tested |

**Core principle:** includeAll helps *discover and load* changelogs according to resource sorting rules; ensuring valid dependencies remains the responsibility of the team's migration design and verification workflow. Use includeAll when scaling development, keep filenames consistent, preserve already-deployed history stability, and test both fresh databases and live-upgraded databases. When dependency order is intricate or the deployment list must be strictly locked, move critical sections to explicit includes so reviewers and pipelines maintain clear control.
