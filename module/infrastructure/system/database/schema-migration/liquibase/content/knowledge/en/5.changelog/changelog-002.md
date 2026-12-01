# Splitting Changelogs by Release Version, Business Domain, or Component

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; it also supports verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson in the **Changelog** chapter focuses on a design question: **should changelog files be organized by release version, business domain, or system component?** The answer directly affects reviewability, migration ordering, change ownership, conflicts during concurrent team development, and deployment safety.

After this lesson, you should be able to:

- Explain how a root changelog aggregates child changelogs and why execution order matters.
- Compare three organization strategies: release-based, domain-based, and component-based.
- Choose a structure suited to monoliths, monorepos, multi-team setups, or multi-service architectures.
- Use include, includeAll, and stable paths to build an extensible structure.
- Avoid losing changeset identity, causing checksum mismatches, or breaking dependency order when reorganizing directories.
- Move changes through review, SQL verification, deployment, and controlled rollback workflows.

## 2. Principles to Understand Before Splitting Files

### 2.1. Root Changelog and Child Changelogs

A changelog is a document declaring a set of changesets for Liquibase to evaluate. The **root changelog** (root/master changelog) is the entry point passed to Liquibase at runtime. From there, it can load child changelogs using include or includeAll.

~~~text
db/changelog/
├── db.changelog-master.yaml          # single entry point
├── releases/
│   ├── 2026-11.yaml                  # changelog for a single release
│   └── 2026-12.yaml
└── ...
~~~

A child file does not run automatically simply by existing in a directory. It must be referenced by the root file or an already-loaded changelog. Therefore, adding a new file must go hand in hand with updating the load path or following the appropriate includeAll configuration.

### 2.2. Splitting Files Does Not Change the Unit of Execution

The **changeset** remains the unit Liquibase identifies, checks conditions for, executes, and records in the DATABASECHANGELOG table. Each changeset is identified by the triplet **id + author + changelog path** (or logical path when logicalFilePath is used).

Splitting a large file into smaller files does not create a new transaction boundary for the entire file: transactions are controlled at the changeset level and are subject to DBMS constraints. Conversely, moving a changeset into another file can alter its identity and cause Liquibase to treat it as an unexecuted change.

**Practical rule:** choose a file-splitting strategy early; keep changeset identifiers stable once they have been deployed; create new changesets to fix the schema rather than editing executed history.

### 2.3. Load Order and Dependency Relationships

Liquibase processes changesets in the order constructed by the changelog hierarchy. If changeset B creates a foreign key referencing a table created by changeset A, A must precede B. Even if A and B belong to two different business domains or two different components, the dependency between them must still be reflected in the execution order.

Dependency example:

~~~mermaid
flowchart TD
    A["Create table customer"] --> B["Create table orders"]
    B --> C["Add foreign key orders.customer_id"]
    C --> D["Create index and verify queries"]
~~~

Do not assume that splitting by directories automatically resolves dependencies. The changelog design must provide a clear place where the sequence of cross-domain changes is expressed.

## 3. Strategy A: Splitting by Release Version

With the **release-based** strategy, each release has its own changelog or directory. Names can use the application version number, release date, or migration sequence number.

~~~text
db/changelog/
├── db.changelog-master.yaml
└── releases/
    ├── 2026-10/
    │   ├── release.yaml
    │   ├── 001-create-customer.yaml
    │   └── 002-create-orders.yaml
    ├── 2026-11/
    │   ├── release.yaml
    │   ├── 001-add-customer-status.yaml
    │   └── 002-add-order-index.yaml
    └── 2026-12/
        └── release.yaml
~~~

The root changelog explicitly declares each release:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026-10/release.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026-11/release.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026-12/release.yaml
      relativeToChangelogFile: true
~~~

Each release changelog lists the changesets for that release:

~~~yaml
databaseChangeLog:
  - include:
      file: 001-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: 002-add-order-index.yaml
      relativeToChangelogFile: true
~~~

**Advantages:** easy to look up which release a change belongs to; convenient for release planning, SQL review, setting rollback points or tags per deployment milestone; easy to freeze the history of past releases.

**Limitations:** changes from multiple business domains are grouped into one release; when multiple teams append entries to the release file, merge conflicts can increase; a single feature spanning multiple releases will have its migrations scattered across releases.

**Best suited when:** the application is deployed in centralized versioned releases, a release team controls migration order, or history auditing per release is required.

**Note:** the folder name is organizational metadata, not a guarantee that an entire release is one large transaction that can roll back atomically. Rollback must be designed and verified for the actual changesets.

## 4. Strategy B: Splitting by Business Domain

With the **domain-based** strategy, changelogs are grouped by business areas with relatively independent responsibilities: customer, ordering, billing, inventory, etc.

~~~text
db/changelog/
├── db.changelog-master.yaml
└── domains/
    ├── customer/
    │   ├── customer-changelog.yaml
    │   ├── 001-create-customer.yaml
    │   └── 002-add-customer-status.yaml
    ├── ordering/
    │   ├── ordering-changelog.yaml
    │   └── 001-create-orders.yaml
    └── billing/
        ├── billing-changelog.yaml
        └── 001-create-invoice.yaml
~~~

The master changelog can reference each domain:

~~~yaml
databaseChangeLog:
  - include:
      file: domains/customer/customer-changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: domains/ordering/ordering-changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: domains/billing/billing-changelog.yaml
      relativeToChangelogFile: true
~~~

**Advantages:** migration files sit close to business source code; easy to assign ownership and reviewers; supports long-term evolution of a bounded context; a team can manage most changes on its own tables.

**Limitations:** when domains depend on each other, loading strictly domain-by-domain becomes awkward. For example, customer's third migration depends on a new billing table, yet all customer changesets are loaded before billing. If organized solely by folders, the team may miss the ordering error.

Ways to handle dependencies:

1. Prefer schema designs that minimize foreign keys or direct operations across domain boundaries if the architecture allows.
2. Place dependent changesets in release milestones with explicit load order.
3. Combine a domain-based structure with an upper release-coordination layer, especially for cross-domain migrations.
4. Review the dependency graph before changing include order; never rely on alphabetical order of domain names.

**Best suited when:** the system has clear business boundaries, each domain has an owner, teams work relatively independently, and there is an established process for cross-domain migrations.

## 5. Strategy C: Splitting by Technical Component

With the **component-based** strategy, changelogs live close to software component boundaries: a service, module, plugin, bounded subsystem, or library with its own schema.

~~~text
modules/
├── identity/
│   └── src/main/resources/db/changelog/identity.yaml
├── catalog/
│   └── src/main/resources/db/changelog/catalog.yaml
└── reporting/
    └── src/main/resources/db/changelog/reporting.yaml
~~~

If these components **share a single database** and a single Liquibase workflow, a root changelog can declare the load order of components and run against the same connection. If each service has **its own database**, each service typically has its own root changelog, DATABASECHANGELOG table, and deployment pipeline. Never bundle multiple independent databases into one update as if they formed a single transaction.

**Advantages:** migration ownership aligns with code modules; easy to package, test, and deploy a component; works well as a system evolves into independent services.

**Limitations:** technical component boundaries do not always align with data boundaries. A shared table can lead multiple teams to modify it concurrently; migration order across components and deployment versions can become unclear.

**Best suited when:** the project has well-defined modules, plugins manage their own data resources, or services own separate databases.

### Distinguishing Two Commonly Confused Scenarios

| Scenario | Organization to Consider | What to Control |
|---|---|---|
| Multiple modules sharing one database | One root changelog coordinating modules, or a centralized release index | Dependency order, write authority over shared tables, single migration deploy stream |
| Each service has its own database | Each service owns its own changelog and pipeline | Inter-service API compatibility, system-level deployment order, do not expect cross-database rollback |

Do not interpret "splitting by service" as a Liquibase mechanism that automatically executes across multiple data sources. Liquibase operates against the connection and configuration specified for a given run.

## 6. Combining Strategies: Release on the Outside, Domain on the Inside

For medium or large applications using **a single shared database**, a hybrid structure is often easier to manage: the outer layer expresses release order; inside, changesets are split by domain or component. That way each team owns its own files, while the pipeline has a centrally reviewed deployment sequence.

~~~text
db/changelog/
├── db.changelog-master.yaml
└── releases/
    ├── 2026-11/
    │   ├── release.yaml
    │   ├── customer/
    │   │   ├── 001-add-loyalty-tier.yaml
    │   │   └── 002-backfill-loyalty-tier.yaml
    │   └── ordering/
    │       └── 003-create-order-item.yaml
    └── 2026-12/
        ├── release.yaml
        └── billing/
            └── 001-add-invoice-due-date.yaml
~~~

The root changelog only loads releases in order:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026-11/release.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2026-12/release.yaml
      relativeToChangelogFile: true
~~~

The release changelog also expresses cross-domain ordering:

~~~yaml
databaseChangeLog:
  - include:
      file: customer/001-add-loyalty-tier.yaml
      relativeToChangelogFile: true
  - include:
      file: customer/002-backfill-loyalty-tier.yaml
      relativeToChangelogFile: true
  - include:
      file: ordering/003-create-order-item.yaml
      relativeToChangelogFile: true
~~~

Example file customer/001-add-loyalty-tier.yaml:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-customer-001
      author: customer-team
      comment: Add customer loyalty tier
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            - columnExists:
                tableName: customer
                columnName: loyalty_tier
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: loyalty_tier
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: loyalty_tier
~~~

The file customer/002-backfill-loyalty-tier.yaml can be a separate changeset to populate existing data. **Separating schema changes from backfills** helps assess runtime, locking, recovery options, and phased rollout capability. On large tables, backfills must be designed in batches with application impact evaluated; never assume a single full-table UPDATE is safe.

This layering supports clear separation of responsibilities:

- **Domain owners** author changesets, verify data rules, and build rollbacks.
- **Release coordinators** confirm include order, compatibility, context/labels, and deployment conditions.
- **CI/CD** validates the single root changelog to ensure the aggregated structure matches what will actually run.

## 7. include and includeAll: Choosing the Aggregation Mechanism

| Criterion | include | includeAll |
|---|---|---|
| Loading approach | Specifies each path individually | Loads matching files in a directory |
| Ordering | Explicit by declaration order | Typically by filename order, or configured comparator |
| Reviewing dependency order | Easy to see from the index | Must inspect entire filename set and sorting rules |
| Adding a migration | Requires updating the index | May only require placing the file in the directory |
| Risk | Merge conflicts in the index | Accidentally loading unwanted files or altering order via rename |
| Best suited for | Formal releases, changes with dependencies | Independent migration groups with strict naming conventions |

Example includeAll:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: releases/2026-11/
      relativeToChangelogFile: true
~~~

If using includeAll, clearly define which files are allowed in the scanned directory, naming rules for sorting, subdirectory scanning behavior, and how order changes are handled. Do not mix the release index and child files within the same includeAll scope if doing so could load changesets twice. For a release requiring an ordered sequence of table creation, data seeding, and constraints, **explicit includes are usually easier to audit**.

In particular, names like 1-create.yaml, 10-index.yaml, and 2-data.yaml may sort unexpectedly in lexicographical order. A 001, 002, 010 convention is more stable when relying on filename order.

Do not switch from include to includeAll or vice versa solely to save lines in an index file. Evaluate changeset volume, dependency ordering, concurrency of edits, and the level of control required.

## 8. Paths, logicalFilePath, and Deployed History

### 8.1. Why Is Moving Files a Sensitive Change?

Liquibase tracks changesets in **DATABASECHANGELOG** using id, author, and the file path used as an identifier. Suppose a changeset has already run with:

~~~text
ID:         2026-10-customer-001
AUTHOR:     customer-team
FILENAME:   db/changelog/legacy/customer.yaml
~~~

If the changeset is later moved verbatim to releases/2026-10/customer/001-create.yaml without preserving a logical path, Liquibase may identify it as a new changeset. That can trigger errors like "table already exists," "column already exists," or repeat data updates.

**logicalFilePath** lets you specify a stable logical path to preserve identity when physical file locations change. However, how this attribute is applied and inherited across includes can depend on the Liquibase version. Consult the documentation for your version and test against a copy of DATABASECHANGELOG before performing bulk moves.

### 8.2. Safe Process When Legacy Changelogs Must Be Refactored

1. Identify already-deployed changesets and the FILENAME paths Liquibase recorded in each environment.
2. Back up existing changelogs and deployment history for review and recovery if needed.
3. Preserve id, author, executed changeset content, and logical path identity; only change source organization according to plan.
4. On a test database **that already has deployment history**, run validate, status, and inspect planned SQL.
5. Expect old changesets **not** to appear as pending. If they do, stop the refactoring to fix the logical path or loading structure.
6. Test next on a completely fresh environment to confirm the entire changelog can also run from scratch.
7. Deploy only after both paths—upgrading an existing database and initializing a fresh database—pass.

Never manually update DATABASECHANGELOG to hide identification errors, and never use clear-checksums as a blanket workaround for moving files. Checksums detect modified historical content; preserving identity alone is insufficient if you also edited changeset content and caused a checksum mismatch.

## 9. Organizing Migrations Across Multiple Environments

The same changelog structure should be used across development, testing, staging, and production. File paths should not hardcode secrets or local machine configurations. Connection URLs, credentials, and environment parameters must be provided by the deployment mechanism.

**Context and label** are tools for filtering changesets by deployment intent, not replacements for dependency-order design. For example, sample data can be tagged to run only in dev, while changesets creating foundational tables must still exist in every environment that needs them. Verify how context/label evaluation works in your Liquibase version and actual runtime setup.

A helpful rule:

- Structural changes serving the product belong in the history stream controlled across environments.
- Seed data meant only for development or testing should be clearly tagged and reviewed for execution conditions.
- When staging and production run different filters, accept that execution history may intentionally differ; never assume production contains all data from dev.

With Spring Boot, the entry point is specified in one place:

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    enabled: true
~~~

If CI/CD runs migrations as a separate step, align application configuration to prevent multiple processes from attempting to execute changes simultaneously. When services share a database, a single pipeline coordinating migrations generally controls order better than individual services running overlapping changelog sets on their own.

## 10. Naming Conventions and Ownership

A practical convention for file names might be:

~~~text
<release>/<domain>/<sequence>-<action>-<object>.yaml
2026-11/customer/001-add-loyalty-tier.yaml
2026-11/customer/002-backfill-loyalty-tier.yaml
2026-11/ordering/003-create-order-item.yaml
~~~

For changeset ids, use stable, meaningful values and never reuse them within the same author + logical path scope. The id does not have to match the filename; avoid embedding actual run dates because release dates can shift.

Establish rules such as:

1. Each change has one changeset with a clear purpose, small enough to review impact and rollback.
2. Authors record a comment or ticket for complex changes; domain owners verify data correctness.
3. Deployed releases are treated as immutable history; fix mistakes with new changesets.
4. Cross-domain dependency order has a designated reviewer.
5. The root changelog and release index files must be reviewed by the deployment coordinator.
6. Breaking changes are rolled out across multiple steps when needed, such as expand → migrate application → contract.

This convention reduces cross-team friction and helps newcomers answer three questions: "who owns this change?", "what must it run after?", and "which release contains it?".

## 11. Parallel Branches and Merge Conflicts

When two branches both add migrations to the same release, the risk goes beyond textual merge conflicts. After merging, subtle ordering changes or hidden dependencies can emerge.

For example:

~~~text
Branch A: adds column customer.status
Branch B: creates index on customer.status
~~~

If the index from Branch B is loaded before the column addition from Branch A, a fresh environment will fail to deploy. During review, inspect the **combined changeset set after merge**, not just each branch in isolation. The fix is to place both files into the release index in an intentional order and re-run validate along with planned SQL from the root.

If two branches modify the same already-released changelog file, avoid merging new content into an old changeset. Each change should have a new changeset with its own id; when needed, use a new release index to preserve chronological history.

In multi-team systems, contention can be reduced by letting teams own separate domain leaf files while an integrator manages the release index file. This only works when CI/CD verifies both the upgrade history path and the clean-database build path.

## 12. Verification and Rollback Under the New Structure

Deployment order should be evaluated from the **actual root changelog**, not from child files executed in isolation, because a single file does not reflect dependencies before and after it.

A typical verification cycle:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

These commands assume database connectivity and the root changelog path are properly configured. validate catches checkable issues early; status reports pending changes; update-sql displays planned SQL; update executes changes; history helps inspect deployment history.

Before running update in critical environments, review:

| Checkpoint | Question to Answer |
|---|---|
| Order | Do changesets creating tables/columns precede dependent indexes, FKs, and backfills? |
| Integrity | Did any old changeset suddenly appear as pending due to a path change? |
| Checksum | Are there warnings that an already-executed changeset had its content modified? |
| Compatibility | Do the actual DBMS and version support the corresponding change type, transaction behavior, and DDL? |
| Data | Do backfills, updates, or deletes heavily impact data or lock duration? |
| Rollback | Is there a tested undo path, and does rolling back lose data? |
| Filters | Could context, label, or dbms filters accidentally skip a critical migration? |
| Ownership | Have table, business domain, and release owners reviewed the change? |

Rolling back a release is not as simple as "deleting the release directory." Liquibase uses changeset history and rollback mechanisms aligned with tags, counts, or deployment points to perform undo operations. Some change types roll back automatically; others require explicit rollback definitions and may not restore lost data. Therefore, release index design should accompany a rollback plan tested on a staging database with comparable data.

For breaking changes (such as renaming a column that an older application version still reads), use the **expand-contract** strategy: add the new structure compatibly, migrate data and application code, confirm no consumers remain on the old structure, and only then remove the old structure in a new changeset.

## 13. Which Structure Fits Each Project?

| Criterion | Release-Based | Domain-Based | Component-Based |
|---|---|---|---|
| Primary goal | Traceability per release | Centralize business ownership | Align migrations with module/service architecture |
| Team organization | Centralized releases | Teams by bounded context | Teams by module or service |
| Migration ordering | Easy to coordinate in release index | Must handle cross-domain dependencies | Must handle cross-component dependencies |
| Key strength | Release-level review, audit, rollback | Ownership and long-term evolution | Packaging and deployment per component |
| Key challenge | Conflicts when multiple teams edit release | Cross-domain dependencies | Modules sharing a database, table ownership |
| When to combine | Large releases with multiple teams | When explicit release milestones are needed | When multiple components share one database |

**Selection guidelines:**

- **Small application, single team:** start with a root changelog + files numbered chronologically or by release. Avoid unnecessary directory nesting.
- **Large application, single shared database:** use root → release index → domain/component directories; keep cross-domain order explicit.
- **Multiple services, each with its own database:** each service owns its own changelog verified in its own pipeline; manage data compatibility at service integration boundaries.
- **Legacy application with extensive history:** prefer keeping already-deployed files untouched; introduce the new strategy in upcoming releases. If history must be moved, preserve identity and test against a database with existing DATABASECHANGELOG history.

Do not apply one folder rule to every system. A good structure is one that clearly answers: who is responsible, when changes are loaded, whether historical records stay intact, and whether CI/CD can verify execution order.

## 14. Practice Exercise

An e-commerce system has three teams—customer, ordering, and billing—sharing one PostgreSQL database. The upcoming release needs to:

1. Add column customer.loyalty_tier.
2. Backfill loyalty_tier values for existing customers.
3. Add column orders.customer_tier_snapshot populated from the normalized value.
4. Create an index on customer_tier_snapshot.

**Prompt:** propose a directory structure and include order clear enough for teams to review independently while the pipeline deploys in the exact required sequence.

One approach:

~~~text
db/changelog/
├── db.changelog-master.yaml
└── releases/
    └── 2026-11/
        ├── release.yaml
        ├── customer/
        │   ├── 001-add-loyalty-tier.yaml
        │   └── 002-backfill-loyalty-tier.yaml
        └── ordering/
            ├── 003-add-tier-snapshot.yaml
            └── 004-index-tier-snapshot.yaml
~~~

release.yaml uses explicit includes in order 001 → 002 → 003 → 004. The customer team owns the column and customer backfill; the ordering team owns the snapshot column and index; the release coordinator verifies dependencies and compatibility. If data must stay synchronized gradually while the application is running, design compatible migration steps and pinpoint when application code switches over—never assume a single update run safely handles all large data volumes.

To test your understanding, answer: if file 001 is moved to a different path after running on staging, will DATABASECHANGELOG still recognize it as the same changeset? What happens if 004 is loaded before 003? If rollback drops the loyalty_tier column, can the data written to that column be recovered? These three questions test the core risks of changelog organization.

## 15. Takeaways

Splitting changelogs is a decision about **change ordering, ownership, and history stability**. Organizing by release helps govern deployment milestones; organizing by business domain helps teams manage data they own; organizing by component aligns migrations with software architecture. With a shared database and multiple teams, a combined root → release → domain/component structure usually provides clear control.

Whichever approach you choose, keep id/author/logical path stable for deployed changesets, review dependencies through the root changelog, verify planned SQL and rollbacks on a test database, and maintain a deployment workflow traceable through DATABASECHANGELOG. This forms the foundation for safely managing schema and data changes with Liquibase across multiple environments and releases.
