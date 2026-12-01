# File Naming Conventions and Maintaining an Auditable Structure

When a project uses Liquibase over a long period, the number of changelogs and changesets can grow from a handful of files to hundreds of files. If filenames are ambiguous, old changes are moved casually, or include ordering lacks control, a migration whose SQL is technically valid can still become hard to review, hard to re-deploy, and hard to reconcile with database history. File naming conventions and directory structure are part of migration operability, not merely repository aesthetics.

This lesson belongs to the **Changelog** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is mastering how to manage schema and data changes in Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; and practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

After this lesson, you will be able to design stable file naming conventions, organize root and child changelogs, choose between **include** and **includeAll**, understand the impact of renaming or moving deployed files, and establish a review workflow so the development team can easily identify upcoming changes.

## 1. Distinguishing Changelog Files from Changesets

In Liquibase:

- A **Changelog** is a file describing or referencing database changes. A changelog can hold multiple changesets or include other changelogs.
- A **Changeset** is the unit of change tracked by Liquibase. A changeset normally has an **id**, **author**, change operations, and optional rollback, precondition, context, or label declarations.
- The **Root changelog** is Liquibase's entry point at execution time; it can orchestrate the read order of child changelogs.
- **DATABASECHANGELOG** is the table storing the history of processed changesets in the target database.

Crucially, the identifier Liquibase uses for a changeset relies on the combination of **id + author + changelog file path (filename/logicalFilePath)**. Changing a file path can cause Liquibase to treat an old changeset as a different changeset, even when the SQL content has not changed.

Therefore, a filename serves two simultaneous roles:

1. Helps readers know what the migration does, which phase it was added in, and what needs reviewing.
2. Helps preserve changeset identity in deployment history when the file path participates in identification.

Renaming or moving an already-deployed file should never be treated as a purely cosmetic edit.

## 2. Criteria for a Good Naming Convention

A useful convention should satisfy these criteria:

| Criterion | Practical Meaning |
|---|---|
| Easy to search | Migrations can be found by table, business area, or change type. |
| Easy to sort | Sequence order is obvious; avoids confusing orders like 1, 10, 2. |
| Sufficiently stable | Does not require renaming merely when release stages shift or ownership changes. |
| Content-distinguishable | Reviewers see from the name whether it creates a table, adds a column, updates data, or creates an index. |
| Minimizes team conflicts | Reduces the risk of two independent branches picking the same filename or changeset ID. |
| Format-accurate | File extension accurately reflects YAML, XML, JSON, or formatted SQL. |
| Cross-platform friendly | Avoids spaces, special characters, and OS case-sensitivity discrepancies. |
| Easy to audit | Names, paths, and root changelog enable traceability from PR to deployment. |

A convention only works when everyone applies it consistently. A small project can start simple; a larger project needs automated checks and collaboration guidelines.

### 2.1. Pick One Language and One Casing Style

For technical filenames, the common convention is English, lowercase, hyphen-separated:

~~~text
001-create-customer-table.yaml
002-add-customer-email-index.yaml
003-backfill-customer-status.sql
~~~

Avoid styles such as:

~~~text
CreateCustomerTable.yaml
create customer table.yaml
new_update_final_v2.yaml
fix.sql
abc123.yaml
~~~

Generic names like **fix.sql** or **update.yaml** fail to communicate scope. Version tags like **final-v2** also quickly go stale once the file has been deployed or promoted across environments.

### 2.2. Use Clear Action Verbs

A consistent verb vocabulary typically includes:

| Verb | Scenario |
|---|---|
| create | Creating a new table, view, sequence, or object |
| add | Adding a column, constraint, or index |
| alter | Modifying structure or attributes |
| rename | Renaming an object |
| drop | Removing an object |
| backfill | Populating data for a new column or structure |
| seed | Initializing reference data |
| migrate | Moving data from an old model to a new model |
| cleanup | Cleaning up unused data or structure, with explicit scope |
| reconcile | Adjusting data or state for a business reason |

Name files after their primary effect. For instance, **014-add-payment-status-column.yaml** is clearer than **014-update-payment.yaml**. When a migration contains multiple independent effects, consider splitting into separate changesets or files to keep review and rollback scopes small.

## 3. Numbering and Naming Strategies

There is no single mandatory naming pattern for every Liquibase project. The development team should pick one strategy, document its rules, and keep it stable throughout the module's lifecycle.

### 3.1. Ascending Sequence Numbers

Example:

~~~text
001-create-customer-table.yaml
002-add-customer-email-column.yaml
003-create-customer-email-index.yaml
~~~

Strength: easy to read order in a small team. Limitation: when multiple branches develop concurrently, two people can pick the same number; numbers also carry no timestamp or release meaning.

If using sequence numbers, standardize digit width and add duplicate-detection checks during branch integration. In a directory with hundreds of migrations, fixed-width prefixes such as **0001**, **0002**, and **0100** sort cleanly.

### 3.2. Creation Date/Timestamp Plus Description

Example:

~~~text
20261119-001-create-customer-table.yaml
20261119-002-add-customer-email-index.yaml
20261120-001-backfill-customer-status.sql
~~~

Strength: convenient when viewing change history chronologically. Limitation: the date in the filename is organizational metadata; it does not guarantee Liquibase executes it on that exact date. Two branches can still pick the same sequence number on the same day.

You can use a more detailed timestamp or a team/feature identifier if the project frequently runs many parallel branches. Avoid relying solely on minutes/seconds for uniqueness, because creation times can still collide and tempt people to change filenames later.

### 3.3. By Release or Business Domain

Example:

~~~text
releases/2026-11/001-create-customer-table.yaml
releases/2026-11/002-add-customer-email-index.yaml

domains/billing/001-create-invoice-table.yaml
domains/identity/001-add-user-status.yaml
~~~

Organizing by release simplifies reviewing the set of migrations shipping with a release package. Organizing by business domain helps teams owning specific database areas locate files quickly. However, domain or release paths must be treated as stable paths after deployment; moving a file to a different release or shifting domain ownership can alter identity unless a logicalFilePath strategy is in place.

**Practical recommendation:** For learning modules or mid-sized services, **year/month + fixed-width sequence + action description** works well. For large organizations, you can add business domains or releases, provided historical identities are tightly managed.

## 4. Designing an Auditable Directory Structure

A structure suitable for a Spring Boot application:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── releases/
            └── 2026/
                ├── 10/
                │   ├── 001-create-customer-table.yaml
                │   └── 002-add-customer-email-column.yaml
                └── 11/
                    ├── 001-add-customer-email-index.yaml
                    ├── 002-add-customer-status-column.yaml
                    └── 003-backfill-customer-status.sql
~~~

This is an illustrative layout, not a mandatory Liquibase requirement. Notable design principles:

- There is **one clear entry point** per database deployment stream, usually the root changelog.
- Child files are grouped by predictable rules, such as year/month or release.
- Filenames convey both readable sequence and change intent.
- Each child file is small enough in scope for reviewers to read and map against business requirements.
- Deployed files keep their exact paths even when application code modules reorganize.
- The root changelog explicitly specifies which files participate in the deployment flow.

Some projects split by schema, tenant, or service. In those cases, operations teams must clarify which root changelog maps to which database, whether DATABASECHANGELOG is shared, and which entry point CI/CD selects. Pretty folder names never substitute for configuring the right target database.

## 5. The Root Changelog: Where Order Is Expressed

A root changelog usually acts as an orchestrator rather than holding hundreds of changes directly. For projects demanding high control, list child files explicitly with **include**.

Example **db.changelog-master.yaml**:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/10/001-create-customer-table.yaml
      relativeToChangelogFile: true

  - include:
      file: releases/2026/10/002-add-customer-email-column.yaml
      relativeToChangelogFile: true

  - include:
      file: releases/2026/11/001-add-customer-email-index.yaml
      relativeToChangelogFile: true

  - include:
      file: releases/2026/11/002-add-customer-status-column.yaml
      relativeToChangelogFile: true

  - include:
      file: releases/2026/11/003-backfill-customer-status.sql
      relativeToChangelogFile: true
~~~

**relativeToChangelogFile: true** instructs Liquibase to resolve the include path relative to the changelog containing the include declaration. This makes path meaning clearer when tools run from different working directories; you still need to verify classpath and resource access mechanisms in the runtime environment.

With explicit include:

- Reviewers immediately see the order in which Liquibase intends to read changelogs.
- Adding a new migration becomes an intentional edit in the root changelog.
- Files omitted from the deployment flow can be caught during code review.
- Files sitting in the repository without being included will not be executed automatically by Liquibase through the root changelog.

Distinguish **include declaration order** from **when a changeset actually executes**. Contexts, labels, DBMS conditions, preconditions, or entries already present in DATABASECHANGELOG can cause certain changesets to be skipped or handled under different rules.

## 6. When Should You Use includeAll?

**includeAll** lets Liquibase load changelogs inside a directory matching the scanning, filtering, and sorting rules of the version in use. It is a convenient option when many migrations are governed by strict naming conventions.

Conceptual YAML example:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: releases/2026/11
      relativeToChangelogFile: true
~~~

When using includeAll, Liquibase sorts files, by default typically alphabetically by path name. Therefore, **001**, **002**, **010** behave more predictably than **1**, **2**, **10**. However, extension filtering, subdirectory traversal, and sorting options can vary by version or configuration; confirm behavior directly with the exact Liquibase version in use.

### 6.1. Comparing include and includeAll

| Aspect | include | includeAll |
|---|---|---|
| File selection | Lists each file explicitly | Loads files by directory/scanning rules |
| Order visibility in PR | Very clear in root changelog | Requires understanding sorting rules |
| Adding a file | Must edit root changelog or related manifest | Matching files may load automatically |
| Detecting unintended files | Easy to review include list | Must inspect full directory file listing |
| Risk when renaming files | Yes, because identifier path can change | Yes, and load order can also shift |
| Best suited for | Projects prioritizing explicit review | Projects strictly controlling naming, folders, and scanning |

Do not adopt includeAll merely to skip reviewing the root file. If choosing includeAll, put equivalent controls in place: standardized naming conventions, proper format filters, and inspection of the upcoming changeset list.

### 6.2. Watch Out for Ordering Within the Same Directory

Example:

~~~text
1-create-customer.yaml
10-create-index.yaml
2-add-email.yaml
~~~

Alphabetical sorting can place **10** ahead of **2**, contrary to what the author intended. Change to:

~~~text
001-create-customer.yaml
002-add-email.yaml
010-create-index.yaml
~~~

Even when names sort cleanly, never treat filenames as a guarantee of dependency constraints. If migration 010 requires the email column created by 002, verify the changelog loads in the right order and use proper validation and SQL review steps.

### 6.3. Avoid Accidentally Loading Unintended Files

If an includeAll directory holds scratch files, duplicated old changelogs, or SQL files not following expected formatting, scanning can yield unintended results. Restrict the directory strictly to changelogs meant for deployment, configure filters where needed, and verify the changeset list before running update.

Never "move a file to an archive directory" as a casual way to disable an already-executed migration. For changesets already recorded in history, doing so can lose the definition needed for validation or rollback, and if included under a new path, can even create a new identity.

## 7. Example of an Easy-to-Review Child Changelog

Example **002-add-customer-status-column.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002"
      author: "db-team"
      comment: "Add status column for customer lifecycle"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(24)
                  defaultValue: ACTIVE
                  constraints:
                    nullable: false
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

This file expresses one primary objective: adding the **status** column to the **customer** table. The filename describes the goal; **id** and **author** identify the changeset inside the file; **rollback** illustrates structural reversal for a simple example.

Points to note:

- **id** does not have to equal the sequence number in the filename, though a clear relationship between them aids traceability.
- A file may hold multiple changesets; when it does, each changeset must have a distinct, independent ID.
- In this example, rolling back by dropping the column destroys data in that column if rows already hold values; evaluate risk before using rollback in live environments.
- Adding a NOT NULL column with a default to a large table can incur significant cost depending on the DBMS; analyze and split into multiple deployment steps if needed.
- Filenames and comments aid review, yet generated SQL and the actual schema still require verification.

## 8. When Child Changelogs Use Formatted SQL

Liquibase can manage changesets written in **formatted SQL**. When stored as SQL, proper markers are required for Liquibase to recognize changesets per your version's syntax.

Example **003-backfill-customer-status.sql**:

~~~sql
--liquibase formatted sql
--changeset db-team:20261119-003
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;

--rollback UPDATE customer SET status = NULL WHERE status = 'ACTIVE';
~~~

This example demonstrates syntax, **not** a universally safe data rollback. If rows already held status ACTIVE prior to the migration, the illustrative rollback statement cannot distinguish pre-existing values from backfilled values. In practice, data migrations typically require an audit log or targeted undo mechanism, or an explicit decision that data rollback is infeasible and a forward-fix strategy applies instead.

Naming conventions for SQL files should clearly signal **backfill/seed/data-migration**, distinguishing them from DDL migrations:

~~~text
003-backfill-customer-status.sql
004-seed-country-reference-data.sql
005-reconcile-duplicate-customer-codes.sql
~~~

Do not place plain SQL files lacking formatted SQL headers into an include stream expecting Liquibase to treat every statement as an independent changeset. Verify changelog type, parser behavior, and file loading rules on your Liquibase version.

## 9. Relationship Between Filename, id, author, and History

Suppose a changeset was initially deployed with:

~~~text
ID       = 20261119-002
AUTHOR   = db-team
FILENAME = db/changelog/releases/2026/11/002-add-customer-status-column.yaml
~~~

Liquibase uses this identifier tuple to match records in **DATABASECHANGELOG**. If you keep id and author unchanged while changing the file path to:

~~~text
db/changelog/domains/customer/002-add-customer-status-column.yaml
~~~

then the identifier path may differ. Liquibase may view the changeset at the new location as an unexecuted changeset and attempt to execute it again.

This is why file paths must be treated as part of a historical compatibility interface. Git can track a rename, yet that does not automatically make Liquibase treat the old and new changesets as the same.

### 9.1. What Does logicalFilePath Solve?

**logicalFilePath** allows defining a logical path used for changeset identification, decoupled from the file's physical location in certain contexts. When a module needs to reorganize directories while preserving historical identity, the team can establish and maintain a stable logicalFilePath value.

Key rules:

1. Prefer setting a stable logicalFilePath early if the project expects to move files.
2. For already-deployed changesets, determine the exact **FILENAME currently stored** in relevant databases.
3. Only choose a new logicalFilePath when you know it matches prior history or have a verified migration plan.
4. Test impact on a database copy representative of deployed environments.
5. Confirm Liquibase does not unexpectedly classify old changesets as pending before applying to production.

Syntax and applicability of logicalFilePath at changelog or changeset scope depend on file format and Liquibase version. Consult documentation for your exact version and confirm outcomes via status checks instead of copying untested snippets.

### 9.2. What Not to Do When Restructuring

Never:

- Delete rows directly from DATABASECHANGELOG to "match" a new filename.
- Bulk-change ids, authors, and paths of already-executed changesets.
- Copy an old changeset to a new file while keeping both included.
- Assume identical checksums cause Liquibase to recognize two paths as the same changeset.
- Edit already-deployed changelogs to make history look prettier without evaluating live environments.

When a released schema needs fixes or extensions, normally add a new changeset. Reorganizing old changelogs is a dedicated metadata-migration task requiring matching process and verification.

## 10. Choosing a Reasonable Size per File

Two extremes hurt maintainability:

- One gigantic file holding every changeset in the entire project, making PRs painful to review and specific migrations hard to track down.
- Putting every single SQL statement in its own file even when statements belong to one small operation, fragmenting directories and adding coordination overhead.

A good rule of thumb: **each file represents one change or a cohesive group of changes with a clear goal, testability, and rollback plan**.

Example for adding customer status management:

| File | Goal |
|---|---|
| 001-add-customer-status-column.yaml | Prepare structure |
| 002-backfill-customer-status.sql | Transform existing data |
| 003-enforce-customer-status-not-null.yaml | Add constraint once data is valid |
| 004-add-customer-status-index.yaml | Optimize queries when needed |

This split lets you assess data risk and table lock duration step by step, especially under an **expand–migrate–contract** strategy in systems minimizing downtime.

A single changeset can contain multiple related change types, though DBMS transaction limits must be checked. Splitting into multiple changesets does not automatically make a migration safer; it simply clarifies scope and verification checkpoints.

## 11. Filenames Do Not Replace Changeset IDs

A well-chosen filename still does not prevent duplicate changeset identities. Two developers can create two different files while reusing the same id; with different filenames, full identities differ, yet ambiguous IDs make manual auditing harder.

One convention to adopt:

~~~text
Filename : 20261119-002-add-customer-status-column.yaml
ID       : 20261119-002
AUTHOR   : customer-team
~~~

Or:

~~~text
Filename : 00042-add-customer-status-column.yaml
ID       : customer-0042
AUTHOR   : customer-team
~~~

What matters is standardizing how IDs are generated, looked up, and de-conflicted. You do not need to force IDs to match filenames verbatim if another convention keeps team workflows more stable.

Once released, treat **id**, **author**, logical path, and changeset content as immutable under normal conditions. To update structure, write a new changeset instead of editing an old one.

## 12. Coordinating Multiple Branches and Avoiding Conflicts

Common scenario: two teams develop concurrently on separate branches.

~~~text
Branch feature/customer-status:
  007-add-customer-status-column.yaml

Branch feature/customer-search:
  007-add-customer-email-index.yaml
~~~

Both chose **007** because each branch started from the same repository state. Upon merging, colliding sequence numbers cause sorting ambiguity and confusion in reviews, even when Liquibase distinguishes changesets by full identity.

Teams can adopt one of these strategies:

- Assign final sequence numbers only after the branch integrates, prior to releasing and deploying the migration.
- Use a date prefix plus a short ID independent of global sequence numbers.
- Separate namespaces or directories by business domain when ownership boundaries are clear.
- Enforce checks on filenames, IDs, and root changelog edits in CI.

**Important boundary note:** Renaming a migration to resolve a conflict should only happen if that migration has not yet run in any environment. If the branch already ran on a persistent database or shared environment, inspect history before renaming.

When two migrations modify the same table, reviewers must check dependency ordering. Ascending filenames alone cannot resolve schema contention, table locking, or application rollout sequencing.

## 13. Workflow for Introducing a New Migration into the Repository

A clear workflow may include:

### Step 1: Identify Change and Scope

List affected tables, columns, or data; state the objective; decide DDL vs. data migration; evaluate step dependencies. If a change touches multiple unrelated tables, consider splitting into separate migrations.

### Step 2: Pick a Filename Following Conventions

Example:

~~~text
releases/2026/11/004-add-order-payment-reference.yaml
~~~

Before picking a new name, check existing sequence numbers and repository conventions. For timestamp-based projects, define how to avoid collisions across parallel branches.

### Step 3: Declare a Changeset with Stable Identity

Specify ID, author, and a clear comment or description. Add preconditions when assumptions must hold before migrating. Evaluate rollback, especially for data migrations and drop operations.

### Step 4: Register in the Root Changelog

With explicit include, add an include line in the proper order. With includeAll, verify the name and directory are picked up accurately without pulling in unwanted files.

### Step 5: Verify Before Running Update

On a test database:

- Run **validate** with the changelog and expected Liquibase version.
- Run **status --verbose** to see which changesets are treated as pending.
- Run **update-sql** to review generated planned SQL.
- Verify changeset order, target schema, context, label, and preconditions.
- Execute the migration and verify schema, data, and DATABASECHANGELOG.
- Test rollback or the designed recovery plan where lab scope permits.

### Step 6: Review and Integrate

Reviewers inspect both the new file and edits to the root changelog. If an older file was renamed, moved, or edited, require an explanation of history impact and verification results on deployed environments.

### Step 7: Deploy the Same Artifact

Keep the exact same changelog/artifact version as it promotes through test, staging, and production. Differences in endpoints, credentials, contexts, or labels belong in environment configuration and release policy. Never rewrite old migrations per environment.

## 14. Code Review Checklist

A migration PR should answer these questions:

| Question | Purpose |
|---|---|
| Does the filename follow convention? | Improves searchability and avoids ambiguous names. |
| Is the path placed in the right group? | Keeps repository structure understandable. |
| Is this a new file or a rename of an executed file? | Catches risk of altering changeset identity. |
| Are changeset ID and author stable and clear? | Enables traceability in DATABASECHANGELOG history. |
| Does the root changelog include it in the right order? | Ensures the migration joins the execution flow. |
| Are any files duplicated or unexpectedly swept in by includeAll? | Prevents redundant runs or conflicts. |
| Are there dependencies across changesets? | Ensures objects exist before being referenced. |
| Do SQL and preconditions fit the target DBMS/schema? | Avoids environment-specific discrepancies. |
| Is there an appropriate rollback or forward-fix plan? | Assesses recovery options upon failure. |
| Were any old deployed files edited in content or checksum? | Preserves historical consistency. |
| Were status, validate, and planned SQL checked? | Catches bugs before deployment. |

Not every PR requires exhaustive testing or automated rollback; verification depth matches risk level. Still, identifying **which files are new, which are already released, and which changed paths** should be a fixed review step.

## 15. Automating Convention Checks in CI/CD

Regardless of repository layout, CI/CD can enforce foundational checks before running Liquibase update:

1. New changelog files have valid extensions and match agreed naming patterns.
2. No duplicate filenames exist within the same directory causing ambiguity.
3. Each changeset has valid id and author; no duplicate logical identities exist within the loaded changelog set.
4. Root changelog does not reference missing files or include the same file unintentionally.
5. Previously released paths are not renamed or deleted without a verified migration plan.
6. Liquibase validate passes cleanly.
7. Pending changeset list and planned SQL are inspected on a representative database.
8. Contexts/labels or preconditions are reviewed against deployment intent.

You do not need overly complex regex checks right away. Simple naming rules paired with validate and Git diff reviews go a long way. When adding automation, prioritize checks that catch real bugs such as identity-breaking renames or missing includes.

Filename checks alone do not prove a migration is safe regarding SQL, transactions, or backward compatibility with the application. They only reduce organizational mistakes and surface unusual changes before deployment.

## 16. Relationship with Checksums, Contexts, Labels, and Preconditions

To maintain an auditable structure, understand the distinct roles of Liquibase mechanisms:

- **Filename and path**: organize changelogs and participate in changeset identification.
- **ID and author**: core components of changeset identity.
- **Checksum**: detects modifications to already-recorded changeset content via Liquibase's checksum mechanism.
- **Context and label**: filter changesets by deployment conditions.
- **Precondition**: verifies assumptions before applying changes.
- **DATABASECHANGELOG**: stores changeset history on each target database.

Naming a file **001-create-table.yaml** does not guarantee that changeset always runs first in every environment. It might already be recorded, filtered out by context, or gated by deployment conditions. Likewise, renaming a file is not a fix for a checksum mismatch: it can cause Liquibase to see the changeset as new, worsening the issue.

When encountering a checksum mismatch, first check whether the old changeset content was edited, which artifact was deployed, and what the actual schema looks like. When further changes are needed, the standard remedy is adding a new changeset.

## 17. Case Study: Restructuring Directories After Deployment

An application has three environments: development, staging, and production. Initially the team used:

~~~text
db/changelog/
  db.changelog-master.yaml
  001-create-customer.yaml
  002-add-customer-email.yaml
~~~

Both changesets succeeded across all three environments. Several months later, the team wants to move all old files into **releases/2026/11/** to tidy up the repository.

### Risks

If they merely move files and update include lines, the path Liquibase uses to identify changesets can change. The next update may treat already-executed changesets as new. A create-table statement may fail because the table already exists, or a data update may repeat unexpectedly.

### Controlled Approach

1. Inspect relevant rows in DATABASECHANGELOG across each environment to record ID, AUTHOR, FILENAME, and EXECTYPE.
2. Check the Liquibase version, how paths are currently resolved, and how logicalFilePath behaves.
3. Design a way to preserve the exact identity recorded in history.
4. Test on a database copy containing deployment history matching production.
5. Run validate, status --verbose, and update-sql to confirm no old changeset unexpectedly turns pending.
6. Review results and deploy the exact verified artifact across environments.

If the sole goal is making folders look neater and moving files carries high risk, the practical option may be **leaving old files in place** at their released paths and applying the new folder convention only to new migrations. That is often the simplest way to maintain historical compatibility.

## 18. Organizational Anti-Patterns to Avoid

| Problematic Pattern | Why It Causes Trouble | How to Improve |
|---|---|---|
| final.sql, final2.sql, fix-last.sql | Fails to describe scope or change history | Use action + object naming |
| File order 1, 10, 2 under includeAll | Alphabetical sort disagrees with numeric order | Use fixed-width numbers 001, 002, 010 |
| Dumping all changesets into one massive file | Hard to review and trace intent | Split by change or cohesive group of related changes |
| Copying old changelog to new folder while keeping both includes | Risks duplicate identities or unintended execution paths | Maintain one source of definition and check identity |
| Renaming already-deployed files solely to unify naming | Can alter historical FILENAME | Keep old paths or use a verified logicalFilePath process |
| Dropping new file into includeAll without reviewing order | Can alter loaded set and execution sequence | Check pending list and planned SQL |
| Editing old changeset to update schema | Risks checksum mismatches and inconsistent history | Create a new changeset |
| Using filename to infer target environment | Does not guarantee connection targets right database | Configure separate JDBC/endpoints per environment |

## 19. Practice Exercise: Designing a Changelog Structure

**Context:** An order-management service needs to add a **payment** table, a **payment_status** column to the **orders** table, and backfill existing data. The team uses PostgreSQL, Spring Boot, and Liquibase. Current changelogs are deployed stably.

**Task:** Propose filenames, include order, and a review approach so the three changes are easy to audit.

One structure:

~~~text
db/changelog/
  db.changelog-master.yaml
  releases/
    2026/
      11/
        010-create-payment-table.yaml
        011-add-order-payment-status-column.yaml
        012-backfill-order-payment-status.sql
~~~

In the root changelog, include in exact dependency order: create the table, add the column, then backfill data. If the column requires NOT NULL but existing rows must be backfilled first, split adding the constraint into a separate file after the backfill step.

In each file, declare stable ID and author, describe intent, add preconditions where key assumptions apply, and define an appropriate rollback or recovery strategy. During review, inspect the pending list, planned SQL, and impact on existing data. On release, keep all three files identical across environments.

**Self-check questions:**

1. Why is naming a file **012.sql** insufficient? Because you cannot identify its data purpose without opening the file; adding **backfill-order-payment-status** aids traceability and review.
2. Why should you not rename file **010** after it runs on staging? Because the path inside the changeset identifier may change, causing subsequent updates to miss old history.
3. If using includeAll, what must be verified? The exact list of loaded files, sort order, file format, and pending changesets.
4. If an old migration's checksum differs after editing SQL, what should you do? Compare the deployed artifact against the actual edit; normally restore the old changeset and create a new follow-up changeset.

## 20. Project Adoption Checklist

- [ ] Team agrees on one shared file naming convention.
- [ ] Names include sequence/timestamp info and a concrete action description.
- [ ] Lowercase, hyphens, and format-matching extensions are used consistently.
- [ ] Directory layout and changelog entry point are clear.
- [ ] include or includeAll is used with verified order control.
- [ ] ID, author, and logical path of released changesets remain stable.
- [ ] Old files are not renamed, moved, or duplicated casually.
- [ ] Root changelog is reviewed alongside new migration files.
- [ ] Dependencies across changesets and impact on schema/data are checked.
- [ ] validate and status are run and planned SQL is reviewed on an appropriate database.
- [ ] The same changelog artifact promotes across environments with environment-specific connections.
- [ ] Filenames and changesets trace cleanly to DATABASECHANGELOG history.

An auditable changelog structure helps developers locate changes, helps reviewers understand sequence, and helps operations reconcile deployment history. Core value lies not in picking the "prettiest" names, but in preserving the identity of released changesets and clearly identifying which migrations are about to run on every database.
