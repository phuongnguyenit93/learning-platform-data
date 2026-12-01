# Role of the Root Changelog and Organizing the File Tree

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes with an auditable history: the changelog defines the set of changes, changesets identify each step, preconditions check conditions, checksums detect unexpected edits, and history tables show which steps have already been deployed. For these mechanisms to operate consistently across developer machines, testing environments, staging, and production, a project needs a **root changelog** and a **migration file tree** with clear conventions.

This lesson in the **Changelog** chapter explains what the root changelog does, how Liquibase reads the file tree, where files should be placed, and how to avoid common mistakes when a multi-person team adds migrations concurrently. The examples use YAML and PostgreSQL, though the principles regarding ordering, identification, paths, and history also apply when changelogs use XML, JSON, or Liquibase-formatted SQL.

## 1. The Root Changelog Is the Entry Point of Migration History

A **changelog** is a document that instructs Liquibase on how to locate and process database changes. A changelog can contain changesets directly or reference other changelogs. The **root changelog** (*root/master changelog*) is the file that the application, CLI, or pipeline declares as the starting point for reading.

For example, in a Spring Boot application:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

This path tells Spring Boot which file to load when activating Liquibase. From the root file, Liquibase follows **include** or **includeAll** elements, reads the referenced changesets, and decides which changesets need to be executed on the current database.

The root changelog typically handles four responsibilities:

1. **Publishing a stable entry point.** Both the application and pipelines reference the same version-controlled path.
2. **Defining scope and order.** Reviewers can see which migration groups are loaded and their precedence relationships.
3. **Organizing history.** Child files can be separated by phase, feature, or domain, making changesets easier to find and review.
4. **Preserving reproducibility.** Given the same source code and a database meeting initial conditions, Liquibase can apply the sequence of changes in the declared order.

The root changelog does not need to have a fixed name. Names such as **db.changelog-master.yaml**, **db.changelog-root.yaml**, or **master.xml** can all be used; the actual name must match the Liquibase execution configuration exactly. The root changelog is also not required to contain only includes, though placing most changesets in child files usually helps projects scale and makes reviews easier.

### The File Tree and Database History Are Two Distinct Artifacts

The file tree in Git describes **the changes that have been declared**. The target database holds the history of **the changes actually recorded as executed** in the **DATABASECHANGELOG** table. During execution, Liquibase compares the changesets found in the tree against the history in the database. Changesets that have already run normally will not re-run automatically on every application startup; exceptions such as **runAlways** or **runOnChange** must be intentionally configured.

The **DATABASECHANGELOGLOCK** table helps coordinate updates to prevent multiple Liquibase processes from modifying the schema on the same database simultaneously. It does not resolve ordering errors between two files, nor does it replace reviewing the changelog tree.

## 2. Minimal File Tree for an Application

For a Spring Boot application, an easy structure to start with is:

~~~text
customer-service/
└── src/
    └── main/
        └── resources/
            ├── application.yml
            └── db/
                └── changelog/
                    ├── db.changelog-master.yaml
                    └── changes/
                        ├── 001-create-customer.yaml
                        ├── 002-create-order.yaml
                        └── 003-add-order-index.yaml
~~~

In this structure:

- **application.yml** configures the path to the root changelog.
- **db.changelog-master.yaml** serves as the entry point and specifies the file loading order.
- **changes/** contains the actual change definitions, typically changesets.
- The numeric prefix in file names helps readers visualize sequence; it only provides automatic sorting value if the chosen include mechanism uses name-based sorting rules.

If using the Liquibase CLI and a separate migration repository, you can keep the same logical structure under **db/changelog/**:

~~~text
database-migrations/
├── liquibase.properties
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── changes/
            ├── 001-create-customer.yaml
            ├── 002-create-order.yaml
            └── 003-add-order-index.yaml
~~~

The difference is that the CLI uses filesystem paths or configured search paths, whereas Spring Boot typically loads changelogs from the classpath. The migration tree should be packaged and executed with the matching source code version of the associated application, even when migrations are run by a separate CI/CD job.

## 3. Declaring the Root Changelog with include

Create **db/changelog/db.changelog-master.yaml** with the following content:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true

  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true

  - include:
      file: changes/003-add-order-index.yaml
      relativeToChangelogFile: true
~~~

Each **include** element references a child changelog. Liquibase reads includes in the order they appear in the root changelog; changesets within each child file are also traversed in their declared order. The result is an ordered sequence of changesets for Liquibase to compare against deployment history.

**relativeToChangelogFile: true** means that the path **changes/001-create-customer.yaml** is resolved relative to the directory containing **db.changelog-master.yaml**. This reduces dependency on the working directory when running commands and is convenient when packaging into a JAR. Without changelog-relative paths, Liquibase resolves paths according to the runtime environment's resource/search path mechanism, which must be explicitly configured and verified.

For practical verification, make sure that:

- Child files exist with the exact name, extension, and letter casing.
- Child files declare a valid format, such as YAML starting with **databaseChangeLog**.
- The master file does not accidentally include the same file twice.
- There are no circular includes pointing back to a parent file.
- Include ordering reflects dependencies between database objects.

Do not rename already-deployed files merely to make names sort more neatly. The file path is part of the changeset identifier, which will be analyzed closely in a later section.

## 4. Child Files Contain Changesets, Not Free-Form Programs

A child changelog file can contain one or more changesets. Example **changes/001-create-customer.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer"
      author: "db-team"
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: customer
      changes:
        - createTable:
            tableName: customer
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
      rollback:
        - dropTable:
            tableName: customer
~~~

Example **changes/002-create-order.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "002-create-order"
      author: "db-team"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            - tableExists:
                tableName: purchase_order
      changes:
        - createTable:
            tableName: purchase_order
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: bigint
                  constraints:
                    nullable: false
                    foreignKeyName: fk_order_customer
                    referencedTableName: customer
                    referencedColumnNames: id
      rollback:
        - dropTable:
            tableName: purchase_order
~~~

These YAML snippets illustrate syntax and dependency relationships, not a complete business schema. Details regarding auto-increment, foreign keys, data types, and rollback must be verified on the target DBMS. Rolling back with **dropTable** deletes data in the table; execute it only after assessing the impact.

The changelog tree here expresses an explicit dependency: the **customer** table must exist before creating the foreign key from **purchase_order**. If the two files are reversed in order, the second migration may fail even though both files are syntactically valid.

The **003-add-order-index.yaml** file can contain a changeset that adds an index to support queries. In this way, each change lives in an easy-to-inspect file; when adding features, the team adds a new file and appends an include to master.

### Can One File Contain Multiple Changesets?

Yes. For example, a file for the *orders* feature can contain changesets to create a table, create an index, and insert reference data. However, only group changesets with a clear relationship, because each step needs to be reviewed, identified, rolled back, and verified individually. The file name does not replace the changeset id; id and author must still be declared completely.

## 5. Understanding Execution Order Properly

There are three types of order learners need to distinguish:

1. **Declaration order:** the sequence of includes in master and the sequence of changesets within child files.
2. **Initial execution order:** on a fresh database, Liquibase typically evaluates unrecorded changesets in declaration order while applying filters or preconditions.
3. **Pending order on an already-deployed database:** Liquibase skips changesets already recorded as successful in DATABASECHANGELOG under normal behavior and proceeds to process unexecuted changesets.

For instance, if staging has already run 001 and 002, and the next release only adds file 003, **update** will process 003. If a developer inserts file 001b before 002 after 002 has already run in staging, this insertion does not cause Liquibase to roll back and re-run 002 to replay the exact historical order. File 001b remains a pending changeset and may run during the new update, but the actual execution order that occurred differs from the order on a freshly created database.

Therefore, for changes that have already reached shared environments, **append new migrations to the end of the deployment sequence** instead of inserting a change that depends on the past and assuming every environment will share the same historical order.

### When the Tree Has Multiple Layers

A master changelog can include group changelogs, and group changelogs can further include change files:

~~~text
db.changelog-master.yaml
├── modules/customer/customer-changelog.yaml
│   ├── 001-create-customer.yaml
│   └── 002-add-customer-status.yaml
└── modules/order/order-changelog.yaml
    ├── 001-create-order.yaml
    └── 002-add-order-index.yaml
~~~

Example root file:

~~~yaml
databaseChangeLog:
  - include:
      file: modules/customer/customer-changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: modules/order/order-changelog.yaml
      relativeToChangelogFile: true
~~~

Intermediate file **modules/customer/customer-changelog.yaml**:

~~~yaml
databaseChangeLog:
  - include:
      file: 001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: 002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

Each include level is resolved from its respective parent file when using relative paths. This hierarchy lets domain-owning teams manage their own files; master remains the place that expresses ordering across domains. Do not add layers just to have many directories: with only a handful of migrations, one master and one **changes/** directory are enough.

## 6. How Do include and includeAll Differ?

Liquibase supports both referencing individual files with **include** and loading multiple files in a directory with **includeAll**. Example:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
~~~

With **includeAll**, Liquibase searches for changelogs in the specified directory and normally processes them in filename order, following the rules of the Liquibase version and configuration. When designing with includeAll, you must check subdirectory traversal behavior, file filters, and sorting behavior in the version in use. A misnamed new file can alter the intended execution order.

| Criterion | include | includeAll |
|---|---|---|
| Declaration | Explicitly lists each file in desired order | Specifies a directory; Liquibase discovers matching files |
| Order control | Explicit in master | Depends on sorting rules and filters |
| Adding a new migration | Requires adding an include entry | New file can be loaded automatically |
| Pull request review | Order changes are easy to spot | Must check both content and file name |
| Risk | Forgetting to declare a new file, duplicate include | Including the wrong file or changing order via rename |
| Best suited for | Projects needing tight dependency tracking | File sets named and governed by consistent conventions |

If choosing includeAll, use names with a fixed-width order prefix, such as **001**, **002**, **010**. Avoid naming **1**, **2**, **10** and assuming natural numeric sorting; lexicographical string sorting can produce an unexpected order.

Some includeAll filtering, custom sorting, and file-control capabilities depend on the Liquibase version or feature tier. Do not copy such configurations into a project without running **validate** and inspecting the generated SQL order on the version in use.

**Recommendation:** start with explicit includes, and move to includeAll only once directory conventions, naming rules, and pipeline checks are strong enough. The convenience of automatic directory scanning does not compensate for losing order control in changes with complex dependencies.

## 7. File Paths Participate in Changeset Identification

Liquibase identifies a changeset by the combination commonly described as **id + author + filename** (the changelog path according to Liquibase's identification mechanism). In DATABASECHANGELOG, columns such as **ID**, **AUTHOR**, and **FILENAME** allow Liquibase to match already-executed changesets. This is why the file path is not merely a directory-organization detail.

Suppose an already-deployed changeset has:

~~~text
ID:       001-create-customer
AUTHOR:   db-team
FILENAME: db/changelog/changes/001-create-customer.yaml
~~~

Later, the team moves the file to **db/changelog/customer/001-create-customer.yaml** without managing path identity. Liquibase may treat the changeset at the new path as a different changeset. When that happens, update may attempt to recreate an existing table or produce unintended history.

Practical rules:

- Paths of already-deployed files should be kept stable.
- Do not change the id or author of changesets that have already run in shared environments.
- Do not move files between directories just to reorganize the repository.
- If a move is unavoidable, research and verify the **logicalFilePath** mechanism appropriate for your Liquibase version, use a stable logical identifier value, and test on both a database with real history and a fresh database before deploying.
- Never delete or manually edit DATABASECHANGELOG to mask identification errors.

**logicalFilePath** is a way to declare a logical path used for changeset identification in appropriate cases. Where it is declared and how it is inherited across the changelog tree depend on the Liquibase format and version; confirm this in your specific environment before refactoring. This lesson discourages moving already-executed changelog trees unless there is a clear need and a testing plan.

Checksums answer a different question: **did the changeset content change unexpectedly compared to the version that ran?** Identification by id/author/file and checksums are complementary mechanisms. Editing an already-executed file can cause a checksum error; changing the path can cause Liquibase to identify a different changeset before even checking the checksum against old history.

## 8. Organize by Domain, Release, or Environment?

There is no single file tree structure right for every project. Choose an organization approach based on changeset volume, dependency complexity, and how the team reviews source code.

### Chronological Order

~~~text
db/changelog/
├── db.changelog-master.yaml
└── changes/
    ├── 2026-11-01-create-customer.yaml
    ├── 2026-11-04-create-order.yaml
    └── 2026-11-10-add-order-index.yaml
~~~

Easy to follow the sequence of changes; well suited for small projects or a single team. If multiple people create files on the same day, add a unique code or sequence convention to avoid name collisions. The date in the file name is only a hint; it does not guarantee deployment order outside the order declared in the changelog.

### By Domain

~~~text
db/changelog/
├── db.changelog-master.yaml
├── customer/
│   ├── customer-changelog.yaml
│   └── changes/
│       ├── 001-create-customer.yaml
│       └── 002-add-customer-status.yaml
└── order/
    ├── order-changelog.yaml
    └── changes/
        ├── 001-create-order.yaml
        └── 002-add-order-index.yaml
~~~

Well suited when multiple teams own different business areas. The root changelog needs to define ordering across domains, especially when a table in one domain holds a foreign key referencing another domain. Only split by domain when doing so reduces review conflicts; do not assume every domain is migration-independent.

### By Release

~~~text
db/changelog/
├── db.changelog-master.yaml
├── release-1/
│   ├── 001-create-customer.yaml
│   └── 002-create-order.yaml
└── release-2/
    ├── 003-add-order-index.yaml
    └── 004-add-customer-status.yaml
~~~

Makes it easy to associate changes with application versions, though a migration may need to be deployed before or after a release according to a compatibility plan. Do not create completely separate changelogs per release and lose a unified entry point for continuous history. The release folder name is an organizational device; it does not automatically become an execution condition.

### Should You Create One Root Changelog for Dev and Another for Production?

Typically, **you should keep the same history tree** across environments. If development runs root A while production runs root B, verifying that both share the same core changesets becomes difficult. Environment differences should usually live in connections, configuration, or intentionally declared execution conditions.

Liquibase supports **context**, **label**, and DBMS-dependent conditions to select appropriate changesets. Even so, every conditional change must still be reviewed and verified against target environments; do not use contexts to arbitrarily skip core schema changes. Test data and dev-only operations should be clearly separated to avoid accidentally loading them into production.

## 9. When to Use context, label, and sqlFile in the Changelog Tree?

A changeset can carry tags or conditions to control its execution scope. For example, a changeset meant only for test data can use a context following the team's convention:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "seed-demo-customer"
      author: "db-team"
      context: "dev"
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 9999
              - column:
                  name: email
                  value: demo@example.test
~~~

This example only illustrates the context metadata structure. How Liquibase evaluates context and filter values at runtime also depends on execution configuration and version; to ensure data is loaded only in dev, configure an appropriate context filter in the command or application and also test the case where no filter is supplied. Never assume attaching a context automatically blocks a changeset in every production run.

**label** can be used to group changesets by a deployment attribute, while **dbms** conditions or preconditions can restrict behavior by database management system. They clarify the scope of a change but do not replace controlling the root changelog and reviewing each migration.

When SQL content is lengthy, you can use **sqlFile** inside a changeset to reference an external SQL file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "005-backfill-customer-status"
      author: "db-team"
      changes:
        - sqlFile:
            path: sql/005-backfill-customer-status.sql
            relativeToChangelogFile: true
~~~

The SQL file remains under the changeset's management: Liquibase knows which changeset owns the operation and records it in DATABASECHANGELOG. The SQL path must resolve correctly relative to the file containing the changeset; the file name should remain stable after deployment. When using raw SQL files, assess rollback capability and the safety of the SQL statement on real data.

## 10. Integrating a Root Changelog with Spring Boot, CLI, and CI/CD

### Spring Boot

When the changelog resides under **src/main/resources/db/changelog/**:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Spring Boot loads the root changelog from the classpath, and Liquibase proceeds to load child files. Setting Hibernate to **validate** verifies the current mapping without modifying the schema outside Liquibase history. Never let Hibernate **update** and Liquibase both own schema changes at the same time.

### Liquibase CLI

With a standalone migration repository:

~~~properties
changeLogFile: db/changelog/db.changelog-master.yaml
url: jdbc:postgresql://localhost:5432/customer_db
username: customer_migrator
driver: org.postgresql.Driver
~~~

The PostgreSQL driver must be on the CLI classpath via proper installation or configuration; the example above does not specify the driver path. Passwords should be supplied via environment variables or a secret store, never committed to the repository.

From the directory containing the configuration file, you can run:

~~~shell
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties update-sql
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update
~~~

**validate** checks changelog structure and evaluable references; **update-sql** lets you review planned SQL statements; **status** shows which changesets are still pending; only **update** actively applies changes. For production pipelines, execution commands should run only after appropriate checks and approvals.

If alternating between CLI and Spring Boot, ensure both reference **the same changeset history** and resolve paths consistently. Check FILENAME in DATABASECHANGELOG when switching execution mechanisms; differences between classpath and filesystem paths can introduce identification risks if configuration is not unified and verified.

### CI/CD

The pipeline should use the exact changelog set that was reviewed, packaged, or checked out from the same source revision:

~~~text
Pull request
    |
    v
Validate changelog + check included files
    |
    v
Run migration on test database
    |
    v
Review schema, planned SQL, and test application
    |
    v
Promote same changelog set to staging/production
    |
    v
Apply migration and verify DATABASECHANGELOG
    |
    v
Deploy compatible application version
~~~

If CI/CD owns the migration step, an appropriate Spring Boot runtime configuration can set **spring.liquibase.enabled=false** to prevent multiple instances from running migrations on their own. Although Liquibase has a lock for coordination, clear ownership boundaries help pinpoint errors and control migration timing.

## 11. Evolving the Changelog Tree in a Multi-Person Team

When multiple pull requests edit the master changelog concurrently, merge conflicts often appear in the include section. This is a signal to review ordering, not a reason to automatically pick one version and discard the other's content.

A helpful workflow:

1. Each feature creates a new changeset with a stable id and author.
2. The team adds the include to master or the domain changelog according to the chosen convention.
3. After merging, check that no file was omitted, duplicated, or reordered.
4. Run validate and test migrations on a clean database to verify the entire chain.
5. Also run against a database already at the previous release to catch errors that only occur on the upgrade path.
6. Keep changesets already executed in shared environments immutable; fix behavior with new changesets.

**Two testing paths are required:** a fresh database verifies schema creation from scratch; a database on an older version verifies the real upgrade path. The exact same changelog tree can succeed on a fresh build yet fail on an upgrade because existing data violates a constraint, or because a new changeset was inserted retroactively into earlier history.

If a large change must roll out across multiple application versions, use the **expand → migrate → contract** strategy: add compatible structure, migrate data, confirm no older version still depends on the old structure, and only then drop the old structure. Steps are recorded as new changesets at the appropriate stages rather than rewriting already-deployed changesets.

## 12. Common Issues and How to Check Them

| Issue | Possible Cause | Resolution |
|---|---|---|
| Child changelog not found | Incorrect include path or resolved relative to a different directory | Check master path, relativeToChangelogFile, and file location |
| CLI config works but Spring Boot fails | File not packaged on classpath, different root, or different search path | Verify resources in artifact and change-log setting |
| Database already has table yet tries to create it | Changeset not recognized in DATABASECHANGELOG or was moved/renamed | Compare ID/AUTHOR/FILENAME and schema state before fixing |
| Files executed in wrong order | includeAll sorted by name or merge reversed includes | Use explicit includes, naming conventions, and order reviews |
| Checksum error | Content of already-deployed changeset was modified | Inspect diff, restore deployed definition, or create a follow-up changeset |
| Two teams concurrently create index or column | Lack of dependency coordination, duplicate change names | Review related files and add appropriate preconditions |
| Only one environment is missing changes | Different root, context/label filter, or deployment history | Compare runtime config, status, and DATABASECHANGELOG |
| Migration waits for a long time | Another process is holding DATABASECHANGELOGLOCK | Inspect logs and owning process before using a lock-release operation |

In particular, never use **changelog-sync**, **clear-checksums**, or manual edits to **DATABASECHANGELOG** to mask file-tree mistakes. Changelog-sync is only appropriate for baseline workflows that verify actual database state; clear-checksums and checksum-acceptance mechanisms require careful evaluation when repairing history. They do not guarantee on their own that the current schema is correct.

## 13. Hands-On Exercise: Extending a Changelog Tree with Verification

Suppose the team manages a store system with customer and purchase_order tables and needs to add an index for querying orders by customer.

**Step 1 — Choose the entry point.** Identify the root file currently used by Spring Boot or the CLI. In this example, it is **db/changelog/db.changelog-master.yaml**; keep the path unchanged.

**Step 2 — Create a new file.** Add **changes/003-add-order-index.yaml** with one changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "003-add-order-index"
      author: "db-team"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: purchase_order
        - not:
            - indexExists:
                tableName: purchase_order
                indexName: idx_order_customer
      changes:
        - createIndex:
            tableName: purchase_order
            indexName: idx_order_customer
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropIndex:
            tableName: purchase_order
            indexName: idx_order_customer
~~~

**Step 3 — Wire into master.** Add an include for file 003 after file 002. If includeAll is in use, ensure the new name follows conventions and verify the actual ordering of changes.

**Step 4 — Check before running.** Use **validate**, then generate **update-sql** for review. Test on a database that already has customer and purchase_order; confirm only the new index is created. On a completely empty database, run the entire tree to verify no dependencies are missing.

**Step 5 — Verify history.** After update succeeds on the test database, inspect DATABASECHANGELOG to confirm changeset 003 is recorded with the right id, author, and file. Run **status** again to see whether any changes remain pending.

**Step 6 — Evaluate real deployment.** On large tables, creating an index can cause locking or increased load depending on the DBMS and syntax used. Evaluate online/concurrent index creation options if available, execution timing, timeouts, and an appropriate rollback strategy. Do not treat the example above as a production command already optimized for every database.

The desired outcome is that the change is discovered via the root, applied in order, recorded once in history, and reproducible on a fresh database.

## 14. Root Changelog Design Checklist

Before adopting a changelog tree into shared workflows, verify:

- [ ] Root changelog resides at a stable path used consistently by CLI/Spring Boot/CI.
- [ ] File tree has a clear organization rule: chronological, by domain, or by release.
- [ ] All child files have valid formatting and are included exactly once.
- [ ] Include order matches dependency relationships across tables, indexes, constraints, and data.
- [ ] If using includeAll, file sorting and filtering rules have been verified for the Liquibase version.
- [ ] Paths, ids, and authors of already-deployed changesets are kept stable.
- [ ] Already-deployed changesets are not edited to rewrite history.
- [ ] validate can be run and planned SQL can be reviewed before update.
- [ ] The tree has been tested on both a clean database **and** a database at a prior version.
- [ ] Contexts, labels, and environment configs are accounted for when checking pending changesets.
- [ ] There is a process to inspect DATABASECHANGELOG to verify actual deployments.
- [ ] Risky migrations are evaluated for rollback, execution duration, and application compatibility.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, the root changelog is not just a list of filenames. It is the **controlled entry point for the entire history of database changes**; how the tree is organized determines reviewability, reproducibility, maintainability, and coordination across environments. Keeping the root stable, maintaining durable changeset identifiers, and verifying load order form the foundation for reliably applying preconditions, checksums, rollbacks, and Spring Boot or CI/CD deployments.
