# Identifying the Canonical Schema and Baseline Milestone

In the **Legacy Database Adoption** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, bringing an existing database under Liquibase management starts with two foundational decisions: **which schema is considered canonical** and **at which milestone Liquibase history begins**. This is the legacy database adoption step, which is typically more complex than running a changelog on a brand-new database because the database already contains tables, keys, indexes, views, data, and possibly undocumented manual changes.

The goal of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When adopting a legacy system, those principles must be applied from the very start: know the exact current state, define the desired state, separate historical changes from changes that Liquibase will manage going forward, and never let a baseline command mask schema drift.

**A baseline does not create a canonical schema.** It records that a database is already at a specific change milestone. The canonical schema must be identified and verified first; only then do you choose how Liquibase will continue managing the existing database without re-running changes that already exist.

## 1. Three Concepts to Distinguish

| Concept | Meaning | Question to Answer |
|---|---|---|
| Canonical schema | The schema model accepted by the organization as the standard for an application version | What tables, columns, keys, indexes, views, and objects should exist? |
| Observed schema | The objects that actually exist in a specific database | What does this database currently have, and where does it differ from the standard? |
| Baseline point | The historical milestone from which Liquibase begins tracking and managing changesets | Which changes occurred before Liquibase took over? |

These three concepts are not synonymous:

- A production database may be running stably yet contain extra objects, legacy names, or manual edits. It does not automatically become the canonical schema.
- A canonical schema may be defined in changelogs and design documents while individual databases still need to be reconciled against it.
- A baseline can mark a set of changesets as already executed without running DDL/DML. It does not automatically alter a database to make it match the standard.

You can remember them via three questions:

- **Canonical schema:** What structure should the system have?
- **Observed schema:** What structure does the database actually have?
- **Baseline:** From what point does Liquibase begin managing history?

Confusing these three questions can lead adoption to either mark an incorrect database as complete or re-run DDL on a system holding live data.

## 2. Why Identify the Canonical Schema Before the Baseline?

A legacy system may have multiple sources describing its schema:

- DDL committed to the repository years ago.
- Outdated design documentation.
- A development database frequently modified by engineers.
- A staging database rebuilt from an old backup.
- A production database that received manual DBA patches.
- Migrations from older tools like Flyway, internal tools, or SQL scripts.
- JPA/Hibernate entities and mappings in the application.
- Stored procedures, views, triggers, and operational jobs managed outside the repository.

These sources can conflict. For instance, the repository might say `customer.email` is `VARCHAR(255)`, production has `VARCHAR(320)`, and staging has `VARCHAR(255)`. Simply taking production DDL as the standard without understanding why it differs can legitimize an unplanned change. Taking an old DDL file as the standard could result in a baseline describing a structure production never had.

The canonical schema must be chosen based on **verifiable technical decisions**, usually including:

1. The supported application version and business requirements.
2. The database structure confirmed to work in the target environment.
3. Traceable historical migrations and deployment evidence.
4. Dependencies from applications, reports, ETL, CDC, and other services.
5. Intentional differences by DBMS, environment, or tenant.
6. Objects to keep, remove, or convert in a later phase.

Do not use "the newest database" or "the database with the most tables" as the sole criterion. The canonical schema is an **approved version**, not an arbitrary snapshot.

## 3. Defining the Schema Scope to Be Managed

Before comparing, define the scope clearly:

- Which database/catalog?
- Which application schema?
- Which tables belong to the module?
- Is a schema shared with other applications?
- Are there tables created by extensions or external tools?
- Which objects will Liquibase manage?
- Is reference data in scope?
- Will permissions, owners, sequences, triggers, functions, partitions, and synonyms be managed?

Example:

~~~text
Database: customer_service
Application schema: app
Reporting schema: reporting
Monitoring schema: observability

Liquibase adoption scope:
- app: tables, columns, PK/FK/UNIQUE/CHECK, indexes, views, sequences, and selected reference data
- reporting: only specific application-owned views
- observability: outside this module's migration scope
~~~

This is an illustrative layout. Do not unilaterally take ownership of an entire database if multiple systems share it. Only a team with clear ownership should put an object into its changelog.

In particular, do not treat **`DATABASECHANGELOG`** and **`DATABASECHANGELOGLOCK`** as business tables to include in the application baseline. They are Liquibase's history/locking management tables with their own lifecycle and configuration. If the database already contains Liquibase history, investigate that history before adopting.

## 4. Inventorying the Existing Database

A good inventory must be thorough enough for someone else to repeat the check and explain why a given schema was chosen as the standard.

Connection and platform details:

- DBMS, server version, edition, and compatibility mode.
- JDBC driver and Liquibase/extension version.
- Database, catalog, schema, and search path/default schema.
- Collation, character set, and timezone if relevant.
- Enabled extensions, modules, or DBMS features.
- Migration account, metadata read privileges, and DDL privileges.
- Replication, partitioning, clustering, or multi-tenancy mechanisms.

Schema objects:

| Group | Details to Record |
|---|---|
| Tables | Name, schema, owner, partitions, comments, storage options |
| Columns | Name, type, length, precision/scale, NULL, default, identity |
| Keys | PK, FK, UNIQUE, CHECK, and column order |
| Indexes | Name, columns, order, predicate, expression, uniqueness, valid state |
| Sequences | Start, increment, cache, current value, linked owner/identity |
| Views | Definition, dependencies, materialized/refresh behavior |
| Routines | Functions, procedures, triggers, and source code |
| Permissions | Roles, grants, default privileges, owner |
| Other objects | Synonyms, types, domains, partitions, extensions, and DBMS-specific objects |

Not every snapshot/diff tool can read all objects or all DBMS attributes. Some objects require extensions, dedicated metadata queries, or manual inspection. Clearly note **what is automated and what is not covered by tooling**.

Data also needs its own inventory:

- Row counts for key tables.
- NULL values, duplicate keys, or orphaned references.
- Reference data and business codes.
- Whether sequences/identities are ahead of existing IDs.
- Special records, historical data, or user-managed data.
- Data rules not fully expressible via constraints.

Do not export sensitive data into inventory files. Store only aggregate counts, metadata, and approved evidence; never copy passwords, tokens, or personal data into changelogs.

## 5. Distinguishing the Canonical Schema from an Environment's Schema

A system usually has multiple databases:

| Environment | Role | Potential Differences |
|---|---|---|
| Development | Feature development | May have experimental tables or demo data |
| Testing | Automated testing | Has seed data; schema is recreated frequently |
| Staging | Release rehearsal | Near-production configuration, different data |
| Production | Live operations | Real data, high availability requirements, controlled changes |

The canonical schema should describe the **logical structure that must be supported**. Intentional differences are managed separately:

- Different DBMSs may require separate SQL changesets or `dbms` filters.
- Schema names may vary by environment and be passed via changelog parameters.
- Extensions or features existing in only one environment must be documented.
- Demo data must not leak into the production baseline.
- Roles/permissions may be managed by a separate security process.

Do not create a separate baseline simply because environment names differ if the logical structure is identical. Conversely, do not force databases with genuine technical differences into a single model without documenting exceptions.

If staging has an experimental index absent from production, decide whether that index is:
1. Part of the canonical schema to standardize everywhere.
2. An experimental object to remove.
3. An intentional difference to manage separately.

Only after this decision can you know which objects the baseline should describe.

## 6. Using `snapshot`, `diff`, and `generate-changelog` Appropriately

Liquibase provides commands to help inspect schemas. Exact syntax and options may vary by version, but common concepts include:

| Command | Purpose | Do Not Misunderstand As |
|---|---|---|
| `snapshot` | Captures a metadata model of the database | Not a data backup |
| `diff` | Compares a reference database and a target database | Does not decide which difference is right |
| `diff-changelog` | Generates a changelog describing differences in the reference/target direction | Cannot be blindly reviewed and run immediately |
| `generate-changelog` | Generates a changelog from an existing schema | Does not reconstruct full historical migration history |

CLI survey example, assuming URL and credentials are configured securely:

~~~bash
liquibase --url="$REFERENCE_URL" --username="$REFERENCE_USER" snapshot
~~~

Actual `snapshot` syntax may require an output format or corresponding configuration. Its goal is to capture metadata from the reference database.

Comparing a canonical database with the database being adopted:

~~~bash
liquibase   --url="$TARGET_URL"   --username="$TARGET_USER"   --reference-url="$REFERENCE_URL"   --reference-username="$REFERENCE_USER"   diff
~~~

In this command model, clearly verify which database is **reference** and which is **target** as defined by Liquibase. With `diff-changelog`, the generation direction matters greatly: the generated changelog describes changes to bring target closer to reference. Read the output carefully and verify the direction before using it.

You can generate a changelog from an existing database:

~~~bash
liquibase   --url="$SOURCE_URL"   --username="$SOURCE_USER"   generate-changelog   --changelog-file=db/changelog/baseline/legacy-schema.yaml
~~~

This is an inventory starting point, not an automatic canonical schema. The generated changelog may contain DBMS-generated object names, vendor-specific constructs, ordering, or hard-to-maintain metadata. Review it, normalize it in a controlled manner, and cross-check it against module scope.

**Never run a generated `diff-changelog` directly against production merely because the command succeeded.** The tool detects physical differences; responsible engineers must decide which differences are intentional, which are drift, and which changes could corrupt data.

## 7. Building the Canonical Schema from Evidence

A structured selection process can follow these steps:

1. Select the supported application version and identify target DBMSs.
2. Collect snapshots/metadata from relevant environments.
3. Compare against DDL, historical changelogs, and application mappings.
4. Classify each difference: canonical, unplanned drift, intentional environment difference, experimental object, or unknown origin.
5. Assess impact on applications, reports, jobs, CDC, and external integrations.
6. Finalize the desired schema model with the database owner.
7. Author a changelog describing that model as ordered changesets.
8. Test building a fresh database from the changelog on the exact target DBMS/version.
9. Compare the newly created database against the approved canonical model.
10. Only after passing acceptance criteria use that changelog as the baseline foundation for the legacy database.

The output should be a **clear canonical version**, e.g., `legacy-schema-v1`, tied to a specific commit or artifact. Do not simply keep an untraceable DDL file without knowing when it was approved or which application version it corresponds to.

If multiple DBMSs are involved, the canonical schema may be a shared logical model with separate physical implementation branches. Do not assume identical column/index/sequence semantics across PostgreSQL, MySQL, SQL Server, and Oracle.

## 8. Choosing a Reference Database Responsibly

In practice, production is often a primary source of evidence, though not always the sole canonical source.

Before choosing a database as the reference, ask:

- Are there any unrecorded manual migrations?
- Are there leftover objects from hotfixes or external tools?
- Do legacy structures still exist that the application no longer uses?
- Does this database match the application version currently supported?
- Are there differences due to tenants or extensions?
- Can this structure be reproduced on a brand-new database?
- Are there data or constraints that must be preserved even though they are missing from changelogs?

A production database may run well because of a manual index that prevents a critical query from slowing down. Omitting that index from the canonical schema could degrade performance on new builds or other environments. Conversely, production might have a duplicate index created during an incident investigation that does not belong everywhere.

Therefore, the reference database is an **observation source**, while the canonical schema is a **post-review decision**. They may coincide, but they should not be treated as identical by definition.

## 9. Classifying Schema Drift Before Baselining

Schema drift is the divergence between actual structure and the model/changelog treated as canonical.

| Drift Type | Example | How to Handle |
|---|---|---|
| Missing canonical object | Production lacks an index present in the changelog | Investigate cause; add via a new changeset or fix state prior to baseline |
| Extra object | Debug table or experimental index | Confirm owner and dependencies; keep intentionally or plan removal |
| Attribute difference | `VARCHAR(255)` instead of `VARCHAR(320)` | Evaluate data, application, and compatibility before altering |
| Naming difference | FK with same semantics but different name | Standardize or accept exception per convention |
| Reference data drift | One environment lacks a standard code | Seed/reconcile data separately, not only schema baseline |
| DBMS difference | Vendor-specific data type or index | Split changesets by `dbms` or supported branch |
| Unknown origin | Trigger missing from repository | Investigate owner, impact, and history before deciding |

Do not try to "make everything identical" in a single baseline step. On a live database, even a small change such as dropping an index, altering a column type, or adding `NOT NULL` can trigger locks, data loss, or application errors.

Each drift item should be documented with:
- Affected object.
- Observed state per environment.
- Canonical state.
- Origin or responsible owner.
- Data and application impact.
- Decision: keep, fix, drop, or monitor.
- Verified evidence.

Unexplained discrepancies must be treated as **blockers for the baseline**, never silently turned into exceptions.

## 10. Designing a Baseline Changelog Capable of Building New Databases

A solid baseline must serve two different scenarios:

- Legacy database that already has structure: Liquibase must record the baseline changesets as already executed without re-running DDL.
- Fresh database: Liquibase must execute those changesets to construct the canonical structure from scratch.

Example master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/001-create-reference-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/002-create-core-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/003-create-constraints-indexes.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261120-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

The baseline files contain changesets describing the canonical structure at an agreed milestone. New change files contain modifications after that milestone.

Example table-creation changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-v1-001-create-customer"
      author: "db-adoption"
      comment: "Baseline schema v1: customer table"
      changes:
        - createTable:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customer
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
~~~

Baseline IDs should follow a dedicated, recognizable, and stable naming convention. Never reuse IDs already present in old Liquibase history. Each changeset's `FILENAME` must also remain stable; if directories are reorganized later, evaluate `logicalFilePath` and history before deploying.

**A baseline should not be written solely from an unverified dump.** The changelog must be able to recreate the canonical schema on an empty database or isolated schema, and then be compared back against the canonical model.

## 11. Baselining a Legacy Database Without Re-Running DDL

This is the most critical point when adopting an existing database.

If the database already has the exact structure described by the baseline changesets, running `update` directly may cause Liquibase to attempt `CREATE TABLE` or other DDLs, typically failing with "object already exists" errors.

Liquibase provides the **`changelog-sync`** command to mark unrecorded changesets in the current changelog as already executed in database history, without executing their corresponding DDL/DML changes.

Example:

~~~bash
liquibase   --changelog-file=db/changelog/baseline-only.yaml   changelog-sync
~~~

In this example, `baseline-only.yaml` includes only the changesets belonging to the verified baseline milestone. The connection configuration must point to the exact legacy database being adopted.

After syncing, Liquibase records the corresponding changesets in `DATABASECHANGELOG` according to the command's mechanics; rows typically show an `EXECTYPE` indicating they were marked rather than executed as DDL. Inspect the actual history behavior for your Liquibase version.

**`changelog-sync` does not thoroughly verify that the actual schema matches the changelog.** It can mark a changeset as executed even if tables, columns, or constraints are missing. Using it prior to reconciliation can turn a broken database into one that Liquibase believes is cleanly baselined.

Therefore, only run sync after:
1. Finalizing the canonical schema.
2. Comparing the legacy schema against canonical.
3. Resolving or approving every drift item.
4. Verifying data and required constraints.
5. Confirming the baseline-only changelog contains only historical changesets up to the exact milestone.
6. Securing a backup and approval for recording history.
7. Reviewing the SQL the sync command plans to generate if your version supports `changelog-sync-sql`.

## 12. Why Use a Separate Baseline Changelog?

A major risk is running `changelog-sync` against a master changelog that contains both historical baseline files and new post-baseline changesets.

Example:

~~~text
db.changelog-master.yaml
  ├── baseline-v1.yaml
  ├── change-20261120-add-customer-status.yaml
  └── change-20261122-add-payment-index.yaml
~~~

If you run `changelog-sync` on the entire master, Liquibase may mark **all unrecorded changesets in the selected scope** as already executed, including post-baseline changes that were never applied to the legacy database.

As a result, new migrations could be skipped during subsequent `update` runs.

The safe structure is a baseline entry point containing only the changesets belonging to the milestone to be recorded:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/001-create-reference-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/002-create-core-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/003-create-constraints-indexes.yaml
      relativeToChangelogFile: true
~~~

After the baseline sync succeeds, the master changelog used for future deployments can include those same baseline files followed by new changesets:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/001-create-reference-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/002-create-core-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/003-create-constraints-indexes.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261120-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

Crucial condition: the logical path/filename of the baseline changesets must continue to resolve identically to when they were synced. Do not create a duplicate copy of the same changesets with different IDs/authors/files just for the new master.

Another option is running a sync command scoped to a tag or boundary supported by your Liquibase version. If used, verify the exact boundary of changesets marked. For an easily auditable workflow, a baseline-only changelog is usually clearer to explain.

## 13. How Baseline, `changelog-sync`, and `update` Differ

| Action | Runs DDL/DML from Changesets? | Writes Liquibase History? | Purpose |
|---|---:|---:|---|
| `update` | Yes, for eligible unrun changesets | Yes | Executes changes |
| `changelog-sync` | Does not run changes in synced changesets | Yes | Records changesets already present on the database |
| `changelog-sync-sql` | Outputs only planned SQL for sync | Does not auto-apply SQL | Review prior to sync |
| `generate-changelog` | Does not deploy schema | Does not auto-mark history | Generates description from existing database |
| `diff` | No | No | Compares reference and target |
| `diff-changelog` | Generates changelog content | Does not auto-deploy | Describes differences needing attention |

Exact command names and flags depend on the Liquibase version. Check the help/docs for your CLI/extension version before putting them into pipelines.

A baseline is also not necessarily a single command. It is an **approved workflow** consisting of inventory, standard selection, changelog creation, verification, history sync, milestone tagging, and final confirmation.

## 14. Verifying Before Sync: Comparing Both Schema and Data

Before baselining, build a verification matrix for every critical object:

| Item | Check | Acceptance Criteria |
|---|---|---|
| Tables | All canonical tables present, no unexplained extra tables | Names and scope align |
| Columns | Type, length, precision, NULL/default | Matches canonical or has approved exception |
| PK/FK/UNIQUE/CHECK | Definitions and participating columns | Correct relationships and semantics |
| Indexes | Columns, order, predicate, state | Covers workload with no unplanned indexes |
| Views/routines/triggers | Definitions and dependencies | Matches application and DBMS logic |
| Sequences/identities | Value, increment, column linkage | No ID collisions after takeover |
| Permissions | Owner, roles, grants | Runtime and migration accounts have appropriate privileges |
| Reference data | Mandatory codes, unique keys | Identical meaning across environments |
| Business data | NULLs, duplicates, orphans, constraints | Does not violate canonical rules |
| History | Old scripts, Liquibase/Flyway history | No lost track of past changes |

Schema diff cannot replace data checks. For example, if the `payment` table has the right `status_code` column and FK yet contains a status code absent from the lookup table, the data is still invalid. Conversely, existing data might be clean even without a physical FK; in that case, add the constraint after assessing impact.

For large datasets, audit queries should use appropriate execution plans and resource limits. Do not run a full-table `COUNT`/`GROUP BY` on production during peak traffic without evaluating cost.

## 15. Baselining Reference Data Separately from Schema Baseline

A schema baseline describes structure. Reference data such as country codes, payment statuses, or order types may require a separate baseline.

For example, a legacy database has a `payment_status` table with stable codes:

~~~text
PENDING
SUCCEEDED
FAILED
~~~

However, one environment is missing `CANCELED` or has a different label for `SUCCEEDED`. Syncing the changeset that created `payment_status` does not automatically synchronize its data.

Distinguish between:

- **Schema changesets:** create tables, columns, keys, indexes.
- **Reference-data changesets:** insert/update standard codes keyed by stable codes.
- **Transactional data:** orders, payments, customers; generally excluded from static baseline seeds.
- **Operational configuration:** runtime values that may belong in another management source.

If Liquibase manages reference data, verify each code and its meaning—not just row counts. Use stable business codes instead of auto-increment IDs across environments. Never delete codes referenced by historical transactions.

## 16. Legacy History from Manual Scripts or Other Tools

A legacy database may never have used Liquibase. Or it may have been managed by:

- Flyway with a schema history table.
- An internal migration tool.
- Release-numbered SQL script bundles.
- DBAs executing manual ticket-based changes.
- Another automated deployment system.

Do not delete old history tables or attempt to migrate the entire history into Liquibase by guessing IDs/filenames.

The adoption workflow should:

1. Archive copies of existing scripts and history.
2. Identify schema releases/versions previously deployed.
3. Compare scripts against the live schema to uncover missing migrations or hotfixes.
4. Determine whether legacy tool history must be retained for audit purposes.
5. Choose a clear handoff milestone.
6. Create a baseline changelog describing the canonical state at that milestone.
7. Run `changelog-sync` over the verified baseline scope.
8. Record pre-baseline history provenance in operational docs or an appropriate governance artifact.

If both an old tool and Liquibase continue modifying the same schema, establish strict ownership boundaries. Two tools do not synchronize each other's history. A schema should have only one primary migration workflow at a time unless a deliberate coordination design exists.

## 17. Tagging and Marking the Takeover Milestone

Once the baseline is recorded, establish an easily searchable milestone, such as:

~~~text
legacy-schema-v1
~~~

Tags let the team state clearly at which version the database was adopted. Liquibase supports the **`tag`** command and **`tagDatabase`** change type in appropriate workflows; exact usage depends on version and deployment ordering.

An illustrative sequence:

~~~bash
liquibase   --changelog-file=db/changelog/baseline-only.yaml   changelog-sync

liquibase   --changelog-file=db/changelog/baseline-only.yaml   tag legacy-schema-v1
~~~

Before running, verify the version-specific tag syntax and which changeset/history row the tag attaches to. If creating a tag via a `tagDatabase` changeset, understand it is a separate history entry and ensure it does not unexpectedly alter the baseline scope.

A tag is neither a checksum nor a backup, and it does not prove the actual schema has zero drift. It is a **history milestone** enabling the team to identify the takeover point or rollback scope per procedure.

## 18. Testing the Baseline on an Empty Database

A good baseline changelog must reproduce the canonical schema on an empty database or isolated schema.

Procedure:

1. Create a test database matching the target production DBMS/version.
2. Use the full master changelog and run `update` from an empty state.
3. Check all tables, columns, PK/FK/UNIQUE/CHECK constraints, indexes, sequences, views, and routines in scope.
4. Check mandatory reference data.
5. Run snapshot/diff against the canonical model or approved reference database.
6. Verify application compatibility with the newly built schema.
7. Test rolling back new changesets in dependency order on a recoverable test database.
8. Document objects unsupported by snapshot tools and inspect them separately.

If a baseline changelog works only when synced on the legacy database and cannot build a fresh database, it is not yet a complete reproducible specification. It may be missing sequences, defaults, extensions, permissions, triggers, or reference data.

## 19. Testing the Baseline on a Legacy Database Copy

Once the empty database builds cleanly, test next on a structurally equivalent legacy copy:

1. Obtain an authorized backup/snapshot.
2. Read metadata and compare against the canonical schema.
3. Resolve approved drift items.
4. Run `changelog-sync-sql` or the equivalent preview tool if supported by your version.
5. Review the exact changesets that will be marked.
6. Run `changelog-sync` on the test database.
7. Query `DATABASECHANGELOG` and confirm `ID`/`AUTHOR`/`FILENAME` and `EXECTYPE`.
8. Run `status --verbose` to confirm only post-baseline changesets remain pending.
9. Run `update-sql` for subsequent changesets and verify no baseline DDL repeats.
10. Execute the next changeset on the copy and verify schema/data.

What must be proven:
- Baseline sync **does not re-run historical DDL/DML**.
- History records the exact baseline scope.
- New changesets remain pending and executable.
- Post-adoption structure still matches the canonical schema.
- Evidence exists for every exception.

Never test `changelog-sync` for the first time directly on production. Rehearse on a copy with representative history and data, then execute using the exact approved artifacts and plan.

## 20. Multiple Divergent Legacy Databases

An organization may run multiple customer instances or deployment regions upgraded at different times:

~~~text
legacy_A: schema v1 + manual index
legacy_B: schema v1 missing an FK
legacy_C: schema v2 already has a new column
~~~

Do not run a single blanket baseline command without classifying them.

Build a matrix:

| Database | Compared to Canonical | Pre-Baseline Decision |
|---|---|---|
| `legacy_A` | Extra index of unknown origin | Investigate workload; keep or drop per approval |
| `legacy_B` | Missing FK | Audit data; add FK beforehand or bring in via controlled standard migration |
| `legacy_C` | Already has column from newer release | Trace source history and avoid re-running that change |
| `legacy_D` | Different DBMS | Use appropriate changeset/SQL branch and test separately |

If a database already has a subset of post-baseline changes, determine exactly which changesets were executed. Do not mark the entire changelog up to the latest version simply because some objects exist.

Options:
- Reconcile the database back to the chosen baseline before syncing.
- Verify each existing change and apply a milestone-appropriate baseline workflow.
- Branch by DBMS or specialized objects while keeping shared canonical logic.
- Halt adoption if the current state cannot be explained.

Do not create multiple duplicate changesets with matching logic to "guess" which environment has which object. Identifiers must stay consistent, while differences must be expressed through verified history, filters, and migrations.

## 21. Spring Boot and CI/CD After Adoption

After baselining, a Spring Boot application can configure Liquibase as follows:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

The goal is for Liquibase to manage changes while Hibernate validates application mappings at an appropriate level. Never leave `ddl-auto: update` altering production schemas alongside Liquibase, as two management sources cause drift and inconsistent history.

For CI/CD, the post-baseline pipeline should:
- Use the exact tested master changelog and artifact.
- Confirm the database has already been adopted and holds baseline history.
- Run `validate`/`status`/`update-sql`.
- Inspect which changesets remain pending.
- Never re-run `changelog-sync` on routine deployments.
- Run `update` for new changesets according to the approval workflow.
- Verify `DATABASECHANGELOG` and actual schema after deployment.

A typical command sequence once the baseline is complete:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
# After review and approval:
liquibase update
liquibase history
~~~

`changelog-sync` is an adoption/baseline operation, **not a replacement for `update` on every release**. Putting `changelog-sync` into a per-release pipeline can mistakenly mark new changesets as executed without modifying the database.

If Liquibase runs on Spring Boot startup, ensure the database is baselined before starting an application version carrying new changelogs. With multiple instances, `DATABASECHANGELOGLOCK` coordinates Liquibase processes, but it does not replace rollout ordering between old and new application versions.

## 22. Rollback and Recovery During the Adoption Phase

A baseline usually introduces no schema changes; `changelog-sync` primarily writes history. Therefore, do not think of rolling back a baseline the same way as rolling back a DDL changeset.

Distinguish two aspects:

**Structural rollback:** if you altered the schema to align a legacy database with canonical, you must have rollback, backup, or forward-fix plans for those edits. Adding an FK, changing a column type, or dropping an index can impact data and performance.

**History rollback:** if a baseline sync mistakenly marks changesets as run, deleting `DATABASECHANGELOG` rows or tampering with history can cause Liquibase to re-run dangerous DDL. Do not arbitrarily delete these rows to "redo the baseline."

Before baselining:
- Back up the database and existing history.
- Record the exact changelog/commit used.
- Confirm the target database/schema and the list of changesets to sync.
- Review sync SQL if supported by the tool.
- Obtain approvals and prepare a recovery plan.

If an incorrect sync is detected:
1. Halt further deployments.
2. Read the exact history rows just written.
3. Compare the actual schema against canonical.
4. Determine which changesets were genuinely executed and which were merely marked.
5. Plan a controlled history reconciliation with backups and the DB owner.
6. Only then resume `update`.

Do not use `clear-checksums` to reverse a baseline sync; `clear-checksums` resets checksums under its own rules, neither deletes nor repairs schema structure, and is not a baseline history recovery command.

## 23. Diagnosing Common Errors When Establishing a Baseline

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Running `update` hits "table already exists" | Not baselined yet or changesets recognized as new | Stop; compare schema, `ID`/`AUTHOR`/`FILENAME`, and history |
| `changelog-sync` finishes but tables/columns are missing | Sync marked changesets despite mismatched schema | Cross-check canonical, author forward-fix migration; do not trust history alone |
| Old changesets appear pending after directory move | `FILENAME` changed | Check `logicalFilePath` and stored paths |
| Staging and production have different changeset counts | Different deployment histories or different filters | Compare identifiers, `EXECTYPE`, contexts/labels, and artifacts |
| `diff` reports many unrelated differences | Wrong schema, system objects, or extensions compared | Narrow scope, schemas, and object types |
| `generate-changelog` outputs odd constraint names | DBMS auto-generated names or manual schema history | Review and standardize in a controlled way |
| Triggers/functions missing from `diff` | Unsupported by snapshot/extension or missing metadata privileges | Inspect via catalogs and dedicated queries |
| Baseline schema passes but app fails | Missing reference data, permissions, or out-of-scope objects | Check application contracts and data baseline |
| `changelog-sync` marks new migrations too | Used full master instead of baseline scope | Stop; inspect recorded history and reconcile before `update` |
| Database already has prior Liquibase history | Adopting a database already managed by the tool | Preserve history, establish ownership, and plan continuation baseline |
| Post-baseline `update` skips needed changes | New changeset was mistakenly synced | Inspect `EXECTYPE` and actual state; plan history recovery |
| Cannot recreate schema from baseline | Changelog missing objects or environment dependencies | Complete the changelog and retest on an empty database |

When diagnosing, always distinguish:
- **Canonical model error**: the standard is undefined or contradictory.
- **Schema drift error**: the actual database diverges from the standard.
- **Identity/history error**: `ID`/`AUTHOR`/`FILENAME` mismatch.
- **Baseline scope error**: `changelog-sync` marked the wrong scope.
- **Snapshot coverage error**: the tool missed objects.
- **Application contract error**: schema/data are partly right, yet the app depends on another structure.

## 24. Hands-On Exercise: Adopting a Legacy Database

**Context:** a Spring Boot application uses PostgreSQL. The legacy database already has `customer`, `payment`, `payment_status` tables and FKs, but no `DATABASECHANGELOG`. The team wants to bring the schema under Liquibase management without re-running existing DDLs.

### Part A — Inventory and Select Standard

1. Confirm DBMS/version, database, schema, permissions, and extensions.
2. Capture current schema snapshot/metadata.
3. Check repository DDL and historical migrations.
4. Compare staging with production; list differing tables/columns/constraints/indexes.
5. Classify differences and agree on the approved canonical schema.
6. Check reference data and existing FKs.
7. Record objects not covered by snapshots.

### Part B — Create the Baseline Changelog

1. Generate an initial changelog from the canonical schema using an appropriate tool or write it manually by convention.
2. Review every `createTable`, column, PK/FK/UNIQUE, index, sequence, view, and routine.
3. Separate a baseline-only changelog containing the exact changesets up to `legacy-schema-v1`.
4. Create a future master changelog including those baseline files with stable paths plus post-milestone changesets.
5. Test the master changelog on an empty database and compare against canonical.
6. Test the baseline-only changelog on a legacy copy.

### Part C — Controlled History Sync

1. Back up the legacy copy and verify the target connection.
2. Run `validate` and check `status`.
3. Generate sync SQL if supported by your version and review scope.
4. Run `changelog-sync` on the baseline-only changelog.
5. Inspect `DATABASECHANGELOG`: baseline changesets are recorded accurately.
6. Tag the baseline milestone according to your chosen workflow.
7. Run `status` using the master changelog; confirm only post-baseline changesets are pending.
8. Review `update-sql` and test-run the next changeset on the copy.

### Part D — Reconciliation and Handoff

- Compare post-adoption schema against canonical.
- Verify reference data and FKs.
- Boot the application with Hibernate `validate`.
- Run integration tests and smoke tests.
- Archive changelog/artifact revisions, tags, history, and drift reports.
- Only after collecting evidence enable the Liquibase workflow in CI/CD/production.

### Self-Check Questions

- Is the canonical schema necessarily the current production schema? **No.** Production is crucial evidence, but drift and approved requirements must be evaluated.
- Does `changelog-sync` run `CREATE TABLE`? **No**, it marks changesets as processed in history without executing their changes.
- Does `changelog-sync` verify the database matches canonical? **Not thoroughly.** You must compare beforehand.
- Why is a baseline-only changelog important? **To avoid mistakenly marking post-baseline changesets as already executed.**
- Does `generate-changelog` recover manual migration history? **No.** It describes the observed schema, not fully who changed what and when.
- Should you delete `DATABASECHANGELOG` if a baseline goes wrong? **No.** Investigate and reconcile history in a controlled manner.
- If schemas match but reference data differs, is the schema baseline sufficient? **Not yet.** Reference data must be baselined/reconciled separately.

## 25. Pre-Adoption Checklist for Legacy Databases

**Defining the canonical schema**
- [ ] Identified database, schema, catalog, and module object scope.
- [ ] Identified DBMS/version and impactful extensions/features.
- [ ] Collected DDL, snapshots, migration history, and application mappings.
- [ ] Classified differences across development, staging, and production.
- [ ] Agreed on the canonical schema with designated approver sign-off.
- [ ] Documented drift, exceptions, and objects unsupported by snapshot tooling.
- [ ] Verified reference data, FKs, unique keys, sequences, and data rules.

**Designing the baseline**
- [ ] Baseline changelog recreates the schema on an empty database.
- [ ] `ID`/`AUTHOR`/`FILENAME` are stable and do not collide with legacy history.
- [ ] Include paths and `logicalFilePath` are controlled.
- [ ] A baseline-only changelog exists containing only changesets up to the exact milestone.
- [ ] The future master changelog includes the same baseline files and new migrations.
- [ ] Reference data is handled separately from the schema baseline.
- [ ] `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` are excluded from business objects.

**Executing the baseline**
- [ ] Backups are taken and the target database is verified.
- [ ] Target is compared against canonical and drift is resolved.
- [ ] Scope of `changelog-sync`/`changelog-sync-sql` is reviewed.
- [ ] `changelog-sync` is never run on a master containing post-milestone changesets.
- [ ] `DATABASECHANGELOG` and `EXECTYPE` are inspected after sync.
- [ ] Takeover tag/milestone is applied if required by workflow.
- [ ] `status` on master shows only post-baseline changesets as pending.

**Post-baseline**
- [ ] Performed final comparison of live schema against canonical.
- [ ] Verified data, permissions, and application behavior.
- [ ] Tested `update` of the next changeset on a database copy.
- [ ] Tested appropriate rollback/forward-fix procedures.
- [ ] CI/CD uses `update` for regular releases, never repeating `changelog-sync`.
- [ ] Provenance, artifact revision, approvers, and deployment evidence are documented.

**Conclusion:** Safe legacy database adoption begins with defining a **reproducible, approved canonical schema**, and only then choosing a **baseline point** for Liquibase to record history. `snapshot`, `diff`, and `generate-changelog` help observe and produce drafts; they do not replace review. `changelog-sync` marks existing changes without re-running DDL, but it does not verify structural correctness. Combining inventory, drift classification, a baseline-only changelog, `DATABASECHANGELOG` verification, and testing on both empty databases and legacy copies creates a trustworthy foundation for managing future changesets with Liquibase, Spring Boot, and CI/CD.
