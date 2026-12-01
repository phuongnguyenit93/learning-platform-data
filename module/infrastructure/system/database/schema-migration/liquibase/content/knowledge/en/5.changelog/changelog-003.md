
# Declaring include and Controlling File Load Order in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a changelog is a versioned specification of schema and data changes to be deployed. Liquibase reads the changelog to identify changesets, evaluate preconditions, verify checksums and history in DATABASECHANGELOG, and then apply pending changes. To maintain a project with many migrations, we typically split the changelog into multiple files and use **include** or **includeAll** from a root changelog. Splitting files is only safe when you understand **paths, load order, execution order, and changeset identification**.

This lesson in the **Changelog** chapter focuses on how to declare child files, organize dependency order, maintain identical migration history across development, test, staging, and production, and verify results when running via Spring Boot, Maven, Gradle, or CI/CD.

After completing this lesson, you should be able to: trace a changelog tree from master down to each changeset; choose appropriately between include and includeAll; explain why inserting an older file into the middle of the list can cause differences between a fresh database and an upgraded database; and verify the expected order before running actual migrations.

## 1. From One Large Changelog to a Changelog Tree

A small project can declare every changeset in a single file. As the project grows, a single massive file makes reviewing, dividing work across teams, and tracing change history difficult. Liquibase allows a parent changelog to reference child changelogs.

~~~text
db.changelog-master.yaml
    |
    +-- 001-create-customer.yaml
    |
    +-- 002-add-customer-status.yaml
    |
    +-- 003-create-order.yaml
    |
    +-- 004-add-order-customer-fk.yaml
~~~

In this example, master specifies the **read order**. Each child file contains one or more changesets, and each changeset contains operations such as createTable, addColumn, addForeignKeyConstraint, or data updates.

Three concepts must be distinguished:

| Concept | Meaning |
|---|---|
| File load order | The order in which Liquibase traverses include/includeAll directives to read child files |
| Changeset order | The order in which changesets appear after the entire changelog tree is expanded |
| Actual execution order | The changesets eligible to run, still pending on the **target database**, that Liquibase executes during the current update |

Load order establishes the order in which changesets are evaluated, but **it does not mean every changeset will run**. Changesets already recorded in history are normally skipped; context, label, DBMS, and preconditions can affect whether a changeset is executed, skipped, or halts the update.

For example, if the staging database has already run 001 and 002 while production has only run 001, the same changelog can produce different sets of pending changesets. The changelog defines the intended order; each environment's DATABASECHANGELOG table shows which part of that history has been recorded.

## 2. Purposeful Directory Organization

An easy-to-follow structure for Java and Spring Boot applications:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── changes/
            ├── 2026/
            │   ├── 001-create-customer.yaml
            │   ├── 002-add-customer-status.yaml
            │   ├── 003-create-order.yaml
            │   └── 004-add-order-customer-fk.yaml
            └── 2027/
                ├── 005-add-order-status.yaml
                └── 006-create-order-index.yaml
~~~

Several organization principles:

- **One unified entry point:** the application and build tools all point to db.changelog-master.yaml.
- **One changeset with a clear purpose:** a file may contain one or more related changesets, but it must be easy to review and easy to trace dependencies.
- **Names reflecting order and intent:** a sequence or date prefix paired with the change name; do not rely on filenames as the sole ordering mechanism if using explicit includes.
- **Append over time:** once a changeset has been deployed, avoid casually changing its content or moving the file.
- **Environment-independent:** changelog names and paths do not depend on development, staging, or production; connection settings are passed separately.

You can group by domain, year, or release phase. What matters is that every team member knows how to trace from master to the exact changeset and confirm the order of dependent operations.

## 3. Declaring Explicit includes

The clearest way to control order is to write **include** directives in the exact desired sequence:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/2026/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/002-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/003-create-order.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/004-add-order-customer-fk.yaml
      relativeToChangelogFile: true
~~~

These directives live in **db.changelog-master.yaml**. With relativeToChangelogFile: true, the file path is resolved relative to the directory of the changelog containing the include directive. Thus, the master file can reside in db/changelog while child files reside in db/changelog/changes/2026.

Liquibase evaluates includes in the order declared. Within a child file, changesets are also evaluated in order of appearance. Consequently, if 004 creates a foreign key referencing both customer and order, it must be placed after the changesets that create those two tables.

Example file **001-create-customer.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: schema-team
      changes:
        - createTable:
            tableName: customer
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
                  constraints:
                    nullable: false
~~~

Example file **002-add-customer-status.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: schema-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  defaultValue: ACTIVE
                  constraints:
                    nullable: true
~~~

If file 002 is moved ahead of 001, the precondition detects that the customer table does not exist yet and halts changes on a fresh database. This illustrates the roles of include order and preconditions: **order guarantees dependencies**, while **preconditions verify actual state before running**. Preconditions do not automatically reorder migrations to fix ordering bugs.

Syntax, data types, and rollbacks for changes must be verified against the project's Liquibase version and DBMS. The YAML snippets here illustrate structure and order, not a complete script for every database.

## 4. Paths in include: Relative, Classpath, and Stability

Two configurations may look similar yet resolve paths differently:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/2026/001-create-customer.yaml
      relativeToChangelogFile: true
~~~

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/2026/001-create-customer.yaml
~~~

In the first example, the path is resolved relative to **the parent changelog file**. In the second example, Liquibase must locate the resource via the current runner's resource lookup or search path mechanism. That mechanism can be affected by classpath, working directory, or Liquibase configuration.

To avoid situations that work on a local machine but fail when packaged as a JAR or run in CI, you should:

1. Use relativeToChangelogFile: true for includes between changelogs within the same directory tree.
2. Choose one consistent master path across Spring Boot, Maven/Gradle plugins, and the Liquibase CLI.
3. Verify files are packaged into the required artifact or classpath.
4. Avoid absolute paths tied to a developer's machine.
5. Never move or rename deployed files without assessing changeset identity impact.

If the parent sits at db/changelog/db.changelog-master.yaml, the string **changes/2026/001-create-customer.yaml** is valid when the child file truly lives under db/changelog/changes/2026. If the parent is placed in another directory, the relative path must adjust accordingly.

Liquibase being able to read a file is not enough to guarantee safe migration history. The **changelog path** also participates in changeset identification, so moving a file after deployment can cause the changeset to be recognized as a different identity. Identification is analyzed in detail below.

## 5. Nested Includes: Expanding in Parent-to-Child Order

Not every include has to reside directly in master. A child changelog can in turn include smaller changelogs:

~~~text
db.changelog-master.yaml
    |
    +-- modules/customer/customer.yaml
    |       +-- changes/001-create-customer.yaml
    |       +-- changes/002-add-customer-status.yaml
    |
    +-- modules/order/order.yaml
            +-- changes/003-create-order.yaml
            +-- changes/004-add-order-customer-fk.yaml
~~~

Contents of master:

~~~yaml
databaseChangeLog:
  - include:
      file: modules/customer/customer.yaml
      relativeToChangelogFile: true
  - include:
      file: modules/order/order.yaml
      relativeToChangelogFile: true
~~~

Contents of modules/customer/customer.yaml:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

Contents of modules/order/order.yaml:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/003-create-order.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-add-order-customer-fk.yaml
      relativeToChangelogFile: true
~~~

Liquibase expands files at the include site: changesets belonging to customer are evaluated before changesets belonging to order. Each relativeToChangelogFile path is resolved relative to its **immediate parent file**, not always relative to master.

This approach is useful when a development organization has multiple domains yet still requires a single shared release order. However, cross-domain dependencies must be represented explicitly. If order requires the customer table, master must place customer before order, or the team must redesign the migrations so they do not depend on that order.

Avoid circular includes, such as master including A, A including B, and B including A back. Depending on the format and version, reference cycles can cause processing errors or recursion issues. Do not include the same file multiple times from different branches; when structural reuse is needed, redesign the changelog tree so each changeset is defined and referenced along a single clear path.

## 6. includeAll: Loading an Entire Changelog Directory

**includeAll** lets you specify a directory instead of listing each file individually. Example:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/2026
      relativeToChangelogFile: true
~~~

If changes/2026 contains only valid changelogs named as follows:

~~~text
001-create-customer.yaml
002-add-customer-status.yaml
003-create-order.yaml
004-add-order-customer-fk.yaml
~~~

Liquibase typically processes resources loaded via includeAll in **ascending alphabetical/path order**. Therefore, numeric prefixes help establish a readable sequence. Specific rules for paths, subdirectory traversal, and filtering options depend on the Liquibase version and the ResourceAccessor mechanism.

Additional attributes supported by your Liquibase version can be configured, such as errorIfMissingOrEmpty so a directory expected to hold migrations is not silently skipped:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/2026
      relativeToChangelogFile: true
      errorIfMissingOrEmpty: true
~~~

**Note:** includeAll requires careful thought because changes to directory contents alter the set of loaded files without necessarily editing master. If the directory contains documentation files, sample files, or unfinished changelogs, Liquibase may attempt to read them depending on filters and supported formats.

When using includeAll, always:

- Dedicate that directory strictly to valid changelogs; do not mix in drafts or arbitrary docs.
- Use a fixed naming convention with zero-padded sequence numbers, such as 001, 002, 010.
- Verify sorting rules for nested directories on the Liquibase version in use.
- Review the entire list of added/deleted/renamed files, because a new file can shift load order.
- If filtering by file extension is needed, check filter attributes supported by your Liquibase version before applying them.
- Never treat includeAll as an automatic dependency solver across migrations.

**Explicit include** is generally better for migration chains with complex dependencies or where exact file-by-file order review is required. **includeAll** fits file groups with strict conventions, clear dependencies, and a pipeline that verifies the loaded file list.

## 7. How Do include and includeAll Differ?

| Aspect | include | includeAll |
|---|---|---|
| Purpose | Load a single specified child changelog | Load changelogs inside a directory |
| Order control | Follows the order of include directives in parent changelog | Follows resource sorting rules, typically by name/path |
| Adding a migration | Requires adding a new include directive | Usually only requires placing a file in the scanned directory |
| Pull request review | Order changes are immediately visible in master | Must inspect names, paths, and file listing |
| Cross-module dependencies | Can be expressed explicitly via include order | Indirectly depends on naming and sorting rules |
| Primary risk | Inserting/reordering already-released includes | New file sorted into an unintended spot or wrong file scanned |
| When to prefer | Core migrations, complex order, tightly controlled releases | Migration directories with consistent conventions and strong automation checks |

There is no universally optimal choice for every team. In large repositories, you can combine both: master uses **explicit include** to define ordering across packages/domains, while each package uses **includeAll** for internal migrations governed by naming conventions and checks.

Combined example:

~~~yaml
databaseChangeLog:
  - include:
      file: modules/customer/customer.yaml
      relativeToChangelogFile: true
  - includeAll:
      path: modules/order/changes
      relativeToChangelogFile: true
~~~

In this design, all changesets from customer are evaluated before the files loaded via includeAll in order/changes. Using includeAll does not alter the order of groups declared in master.

## 8. Filename Order Is Not the Same as Changeset ID Order

A common misconception is that Liquibase automatically sorts changesets by id, file creation date, or Git commit timestamp. **That is not true**. Filenames only dictate order when the loading mechanism, such as includeAll, sorts resources by name. With explicit includes, the order is strictly the declaration order.

Consider master:

~~~yaml
databaseChangeLog:
  - include:
      file: 020-add-status.yaml
      relativeToChangelogFile: true
  - include:
      file: 010-create-customer.yaml
      relativeToChangelogFile: true
~~~

Starting a filename with 010 does not automatically move that file ahead of 020. On a fresh database, Liquibase evaluates 020 first and then 010. If 020 requires the customer table to already exist, the migration will fail or behave incorrectly.

Similarly, a file containing three changesets with ids C, A, B is still evaluated in **declaration order within the file**, rather than re-sorted alphabetically by id.

The id value is used to **identify a changeset**, not to instruct Liquibase how to sort changesets. Sequential naming conventions help humans verify dependencies, but they do not override the include mechanism.

## 9. Why Should You Not Insert New Migrations Earlier in Old History?

This is the single biggest pitfall when managing includes across multiple environments.

Suppose the first release contains:

~~~text
010-create-customer.yaml
030-add-customer-email.yaml
050-create-customer-index.yaml
~~~

All three changesets have already run in production. Later, a developer adds **020-add-customer-status.yaml** under includeAll. When initializing a fresh database, the load order becomes:

~~~text
010 -> 020 -> 030 -> 050
~~~

In production, however, history already records 010, 030, and 050. Liquibase recognizes that only **020** has not run, so it executes 020 now—after production has already completed 030 and 050.

| Database | Chronological Execution Sequence |
|---|---|
| Fresh database built from current changelog | 010 → 020 → 030 → 050 |
| Production that ran earlier release | 010 → 030 → 050 → 020 |

Both databases might end up with the same schema if the operations are completely independent. But if 030 depends on data or structure from 020, results can diverge or the migration will fail. Inserting a file into the middle of past history also makes it harder to reproduce exact production deployment steps.

Practical rules:

1. Once a migration sequence has been released, **append new changesets to the end of the history order**.
2. With explicit include, add new include directives after already-released includes.
3. With includeAll, use a new sequence number higher than all released numbers and verify actual resource order.
4. Do not rename old files just to place them at a new position in name order.
5. Evaluate dependencies and order on both a clean database and a database running the previous release.
6. If deployed structure needs changes, create an additional changeset rather than editing a deployed file.

An **append-only** history keeps upgrades following a predictable progression and narrows the behavioral gap between fresh database initialization and upgrading existing databases.

## 10. Changeset Identification When Files Are Included

Liquibase identifies a changeset primarily by the triplet **id + author + changelog file path**. This path can be a logical path if the project intentionally configures logicalFilePath using a supported mechanism.

Suppose changes/2026/010-create-customer.yaml contains:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010
      author: team-a
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

When applied, DATABASECHANGELOG records details including ID, AUTHOR, FILENAME, MD5SUM, DATEEXECUTED, and EXECTYPE. The changelog file's name and location can affect the stored FILENAME.

Later, if the path changes from changes/2026/010-create-customer.yaml to archive/010-create-customer.yaml without preserving an appropriate logical identity, Liquibase may treat the changeset at the new location as a different, unexecuted changeset. This can lead to duplicate-table errors or dangerous re-execution of operations.

**logicalFilePath** is a mechanism to keep logical identity stable when physical paths must change. However, the declaration scope and inheritance behavior of logicalFilePath can vary across Liquibase versions and changelog formats. Before refactoring deployed files, the team must inspect actual FILENAME history, check the documentation for the version in use, and test migrations against a database copy with prior history.

Likewise, never edit the content of an already-executed changeset to change ordering. Liquibase stores checksums, and altering content can trigger checksum validation errors. **Creating a new changeset** is the standard way to adjust already-deployed results.

Also keep in mind: removing an include directive from master does not make Liquibase automatically roll back old changesets. The database history table still retains what was executed. Changing the include tree only affects the set of changelogs read in subsequent runs.

## 11. How Do Context, Label, DBMS, and Preconditions Affect Behavior?

Include order determines the order in which changesets are **evaluated**. However, an individual changeset may be selected or skipped by its own conditions.

| Mechanism | Role | Does It Automatically Change Include Order? |
|---|---|---|
| Context | Filters changesets by deployment context | No |
| Label | Filters changesets by team-defined labels | No |
| dbms | Applies changeset only to specified DBMS types | No |
| preConditions | Checks database state before execution | No |
| DATABASECHANGELOG | Shows which changesets are already recorded | No, though it changes the pending set |
| runOnChange / runAlways | Controls re-running changesets per Liquibase rules | No |

For instance, a test-data seed file can be loaded in master but tagged with a required context:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 060-seed-test-customer
      author: schema-team
      context: "@test"
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 900001
              - column:
                  name: email
                  value: test@example.invalid
~~~

A required context prefixed with @ requires a matching filter at runtime in Liquibase versions supporting that syntax. This is useful because **without a context filter**, a changeset with a normal context can still be executed by Liquibase. Never assume simply adding context: test makes production automatically skip the changeset.

A child changelog may be loaded into the tree while some changesets inside it do not run in a given environment. That does not cause Liquibase to move selected changesets to the top of the list; they are still evaluated in their original position.

**Preconditions must not be used to mask a broken include order.** If migration B needs a table created by A, place A before B, and optionally use preconditions to halt deployment when the actual state is invalid. Choices such as HALT, WARN, CONTINUE, or MARK_RAN must be carefully evaluated because they affect outcomes and deployment history.

## 12. Designing Safe Ordering with Multiple Teams Developing Concurrently

When multiple feature branches develop in parallel, each team may add new files. Conflicts do not occur only in source code text, but also in **migration order**.

An example:

- The Customer team creates a new customer table.
- The Billing team creates an invoice table containing customer_id.
- The Reporting team creates a view based on both customer and invoice.

The valid dependency order is creating customer, creating invoice with required constraints, and then creating the view. If two pull requests merge with colliding sequence numbers or master inserts an include in the wrong position, a fresh database may fail to initialize.

A workflow teams can adopt:

1. Each pull request declares its migration files and the purpose of its changesets.
2. Reviewers identify tables, columns, constraints, and data touched by new changesets.
3. Dependent migrations are arranged in explicit order in master or via naming conventions verified by CI.
4. After another pull request is merged, developers re-verify ordering against the latest master.
5. CI tests migrations on both an empty database and a database containing the previous release's history.
6. Upon release, promote the exact verified changelog revision across all environments.

Do not use file creation time or commit timestamps to assume a new file will automatically run later. If the team uses includeAll, sequence numbers must be coordinated on merge, avoiding new filenames that sort into the middle of already-released history.

For breaking migrations, such as renaming or dropping a column still used by older code, design using **expand–migrate–contract**: add the new structure, gradually migrate application code and data, and only drop the old structure in a later release. Include order must reflect those stages.

## 13. Integrating Spring Boot and Build Tools

The same master changelog can be used by Spring Boot, the Maven Liquibase Plugin, the Gradle Liquibase Plugin, or the Liquibase CLI. What must stay aligned are **resource paths, revision, and filter parameters**.

Example Spring Boot configuration:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

Here Spring Boot locates the master changelog on the application classpath. When master uses relativeToChangelogFile: true, child includes resolve relative to the parent's location.

With Maven or Gradle, the plugin must be configured to point to the same master changelog. Exact command invocations depend on the build tool and plugin version; typical steps include:

~~~text
validate  ->  status  ->  updateSQL  ->  review  ->  update
~~~

Never run update on production just to test order. **validate** helps catch many structural or changelog reference errors early. **status** shows which changes are pending against the current database. **updateSQL** lets you inspect the SQL planned for execution. To know whether dependency order actually works, you still need to test on a test database matching the DBMS type and representative data.

Watch out for subtle differences that cause confusion:

- The Maven plugin may use filesystem paths, whereas Spring Boot uses classpath paths.
- The Gradle Liquibase task has its own classpath and may require placing resources where the plugin looks.
- Default context, label, or schema filters may differ between pipeline and runtime.
- Multiple Spring Boot replicas starting simultaneously may attempt to update the same database concurrently; DATABASECHANGELOGLOCK helps with locking but does not replace a clear migration orchestration workflow.

If CI already updates the database before deploying the application, the team may choose to disable automatic Liquibase execution in Spring Boot runtime. Designating one primary owner for running migrations helps control deployment order.

## 14. Verifying the Include Tree Before Release

A reliable verification workflow must check both the **file tree** and the **actual database state**.

### Step 1: Review Master and Child Files

Read master from top to bottom, following every nested include. Check:

- Are any files missing or any paths resolved incorrectly?
- Are there duplicate includes, circular includes, or unintended files scanned by includeAll?
- Does any change depend on a table/column not yet created?
- Did any new file accidentally end up before a file from an earlier release?
- Was any already-deployed file renamed or moved?

### Step 2: Run validate and Generate Planned SQL

Run Liquibase validate and updateSQL using the test environment configuration. Read the output and confirm DDL/DML order matches expectations: create tables before adding columns, create foreign keys after referenced tables, migrate data after the target schema is ready.

Remember: validate passing does not mean the SQL will succeed on the real DBMS; updateSQL also only generates SQL and does not guarantee the migration executes cleanly or preserves data properly.

### Step 3: Test Against a Clean Database

Create an empty test database and run the entire changelog. This tests history from start to finish in the current load order. Then verify the schema, required seed data, and DATABASECHANGELOG history.

### Step 4: Test Upgrading from the Previous Release

Use a database copy containing the deployment history of the previous release, and run the same new changelog revision. Compare results with the clean database in Step 3. This catches errors caused by inserting a new file into old history or by legacy data failing migration constraints.

### Step 5: Post-Deployment Verification

In the target database, cross-check DATABASECHANGELOG against the released revision, check for any remaining pending changesets, and verify the actual schema. Never edit DATABASECHANGELOG directly to force ordering or bypass a checksum error.

For multi-environment production systems, record the deployed commit or artifact along with migration check results. This makes it possible to reproduce the exact set of files and ordering used at deployment time.

## 15. Common Mistakes with include

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Child changelog not found | Wrong relativeToChangelogFile or wrong classpath/search path | Check path relative to parent location and Liquibase runner mode |
| Foreign key creation fails due to missing table | Includes out of order or dependent file loaded too early | Reorder before release; add dependency checks |
| Fresh database behaves differently from production | New file inserted into the middle of deployed history | Append new migrations at end of history; test both database states |
| includeAll loads unwanted files | Directory contains drafts, docs, or unfiltered files | Isolate changelog directory and use supported filtering |
| Old changeset treated as unexecuted | File renamed/moved, changing its identifier path | Check FILENAME in DATABASECHANGELOG and logicalFilePath strategy |
| Checksum mismatch | Already-deployed changeset was edited | Compare against older revision, create follow-up changeset if needed |
| Staging succeeds but production fails | Differences in data, permissions, DBMS, context/label, or history | Inspect target database, planned SQL, and pending changesets |
| Same change declared in multiple places | Duplicate include or uncontrolled copy-pasted changeset | Remove redundant load path and establish a single owner location |
| Removed old include but table remains | Deleting an include is not equivalent to rollback | Create an intentional migration if schema truly needs to change |
| Migration stalls or hits lock error | Another process holds DATABASECHANGELOGLOCK | Identify the process and state before handling the lock |

When errors occur, record non-sensitive details about Liquibase version, DBMS, database/schema name, deployed commit, and changeset info. Avoid copying passwords, tokens, or sensitive data into logs.

## 16. Practice: Designing Include Order for an Application

Suppose you need to build an order management schema with two tables: customer and purchase_order. The purchase_order table has a foreign key customer_id pointing to customer.id.

File organization:

~~~text
db.changelog-master.yaml
changes/
  001-create-customer.yaml
  002-create-order.yaml
  003-add-order-customer-fk.yaml
  004-add-order-status.yaml
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-order-customer-fk.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-add-order-status.yaml
      relativeToChangelogFile: true
~~~

The child files must ensure:

- 001 creates the customer table and primary key id.
- 002 creates the purchase_order table with id and customer_id of compatible types.
- 003 adds the foreign key constraint to customer.id; it depends on 001 and 002.
- 004 adds the status column to purchase_order.

A self-check: what happens on a clean database if 003's include is moved to the top of master? The answer is that the foreign key change may fail because the tables do not exist yet. If you want to verify state before running, you can add preconditions requiring the needed tables to exist; that does not replace putting the includes in the right order.

Now suppose all four changesets have been released. A developer needs to add an index on purchase_order.status. The new file should go at the end of the list, such as **005-create-order-status-index.yaml**, with a new include added after 004. Do not modify 004 or insert 005 ahead of already-deployed migrations.

Practice twice on two independent test databases: an empty database and a database that has already run the first four changesets. After adding 005, the empty database must execute 001 → 002 → 003 → 004 → 005; the upgraded database only needs to execute 005 on the next update. Both must end with the expected final schema and constraints.

## 17. Include Management Checklist Before Merging

- [ ] Only one primary master changelog exists for the chosen deployment path.
- [ ] Every include has the correct path relative to its parent; relativeToChangelogFile is used consistently.
- [ ] Each child changelog contains changesets with clear id and author.
- [ ] Include order expresses dependencies across tables, columns, indexes, constraints, and data.
- [ ] If using includeAll, filenames and sorting rules have been verified.
- [ ] No circular includes, duplicate includes, or unrelated files are scanned in.
- [ ] Already-deployed files are not moved or renamed without handling logical identity.
- [ ] Already-deployed changesets are not edited; new changes are appended to the end of history.
- [ ] Context, label, DBMS, and preconditions have been evaluated properly for each environment.
- [ ] validate and status have been run, and planned SQL has been reviewed using matching configuration.
- [ ] Tested on both a clean database and a database with the previous release's history.
- [ ] Changelogs, dependencies, artifacts, and configuration are pinned for CI/CD.
- [ ] DATABASECHANGELOG and the actual schema are verified after update.

**Key takeaway:** include lets you **explicitly specify each file and its order**; includeAll helps **load an entire directory following resource sorting rules**. Liquibase evaluates changesets across the expanded changelog tree and compares against the target database's history to determine execution. Therefore, to manage migrations sustainably across environments, teams must keep changeset identifiers stable, append migrations along the release timeline, and verify ordering on both fresh and existing databases.
