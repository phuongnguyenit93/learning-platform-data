# Changeset and File Naming Conventions in a Liquibase Team

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When multiple developers, DBAs, and service teams contribute migrations together, naming conventions become part of safety: they help identify changes, avoid duplicates, keep history easy to read, scope reviews accurately, and preserve identifiers after deployment.

This lesson belongs to the **Collaboration** chapter, focusing on how to name **changesets, changelog files, directories, SQL files, and the master changelog** within a team. Good conventions must be clear enough for multiple people to work together, while also respecting how Liquibase identifies changesets and stores checksums. The examples use YAML and formatted SQL; a project should agree on a single standard suited to its Liquibase version and active DBMS.

## 1. Why Changeset Names and File Names Matter

Names are not just for readability. Liquibase uses a set of attributes to identify a changeset in history, typically consisting of:

```text
id + author + changelog file path
```

Where:

- `id` is chosen by the team to distinguish one change from other changes.
- `author` identifies the responsible author/team in the changelog metadata.
- The changelog file path (or configured logical file path) is part of the identifier.
- `MD5SUM` is stored in `DATABASECHANGELOG` to verify changeset content via Liquibase's checksum mechanism.

Therefore, two changesets with the same `id` and `author` located in different changelog paths may be treated by Liquibase as two different identifiers. That does not mean a team should intentionally reuse IDs: a **project-wide unique ID** convention helps prevent confusion for reviewers, operators, and release management tools.

Clear names quickly answer:

1. Which business domain or service does the change belong to?
2. Which object does it create, add, modify, or drop?
3. Is this a new change or an existing migration that has already been deployed?
4. Who/which team is responsible for explaining and supporting it during an incident?
5. Which file needs to be opened to review SQL, preconditions, and rollbacks?

Names do not replace technical content. A changeset named `add-customer-index` could still contain a drop-table statement; reviewers must inspect the actual change type, SQL, and data scope.

## 2. Distinguishing File Names, IDs, Authors, and Database Object Names

These elements are related but cannot be used interchangeably:

| Element | Example | Purpose |
|---|---|---|
| Changelog file name | `20261119-001-add-customer-status.yaml` | Organize files, aid search and review |
| Changeset `id` | `DB-4821-add-customer-status` | Identify the change within the changelog |
| Changeset `author` | `customer-platform` | Record the responsible team/author |
| Table name | `customer` | Database object being changed |
| Column name | `status` | Attribute of the table |
| Constraint name | `ck_customer_status` | Identify the constraint in the DBMS |
| Index name | `idx_customer_status` | Identify the index structure |
| Release tag name | `release-2026.11` | Mark a milestone in deployment history |

Example of a file that can contain a changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4821-add-customer-status"
      author: "customer-platform"
      comment: "Add status for customer profile"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
```

The file name can be `DB-4821-add-customer-status.yaml`. The file name and `id` can share the descriptive part for easy lookup, though Liquibase does not require them to match. The team should choose a consistent convention rather than deriving the ID automatically from the file name.

## 3. Designing a Changeset ID Convention

A good ID has four characteristics:

- **Stable:** after deployment, it is not changed just to fix a typo, change owners, or restructure directories.
- **Unique:** no collisions within the scope defined by the team; ideally unique across the entire module or repository.
- **Meaningful:** readers can tell its purpose without opening all of its contents.
- **Safe for parallel creation:** two Git branches or two teams do not accidentally generate the same ID.

### 3.1. A Suitable ID Pattern for Multi-Person Teams

Recommended pattern:

```text
<ticket-or-date>-<sequence>-<action>-<object>
```

Examples:

| ID | Meaning |
|---|---|
| `DB-4821-add-customer-status` | Change linked to ticket DB-4821 |
| `DB-4822-create-payment-attempt` | Create payment attempt table/history |
| `20261119-001-add-order-source` | First change of the day in team sequence |
| `20261119-002-create-order-source-index` | Next change on the same day |
| `CRM-731-backfill-customer-tier` | Data transformation for ticket CRM-731 |

In teams with many parallel branches, ticket-based IDs generally avoid collisions better than a local counter like `001`, `002`. If using a date and sequence number, there must be a shared numbering mechanism across the project or a team/ticket prefix to prevent duplicates.

### 3.2. Use Explicit Strings in YAML

Quote IDs, authors, and scalars that look like numbers or dates:

```yaml
id: "20261119-001-add-order-source"
author: "order-platform"
```

Quoting helps both human readers and the parser treat these as string identifiers. Avoid unquoted IDs that consist only of numbers or dates, as a YAML parser may interpret the scalar as a different type than intended.

### 3.3. Verb and Object Naming Rules

Use consistent verbs that describe the actual action:

| Verb | When to use | Example |
|---|---|---|
| `create` | Create a new table or object | `create-invoice` |
| `add` | Add a column, constraint, or component | `add-customer-status` |
| `alter` / `modify` | Change an existing definition | `alter-payment-amount-type` |
| `rename` | Rename an object | `rename-customer-code` |
| `drop` / `remove` | Remove an object | `drop-legacy-flag` |
| `create-index` | Create an index | `create-order-created-at-index` |
| `backfill` | Populate/transform existing data | `backfill-customer-tier` |
| `seed` / `load` | Load reference data | `seed-country-codes` |
| `add-constraint` | Add a constraint | `add-order-number-unique` |

Do not use vague names like `update-database`, `fix-bug`, `new-change`, or `final-version`. An ID can live for many years; words like "new" or "latest" quickly lose meaning.

## 4. Author Convention: Recording the Responsible Team

`author` is a component of changeset identity. A team can use individual names, but in projects with many members and long-term maintenance, a stable team identifier is usually easier to maintain:

- `customer-platform`
- `billing-team`
- `database-platform`
- `inventory-service`

Do not use personal emails that can be revoked, display names that change, or usernames tied to a single company if the project needs to preserve long-term history. If the organization requires tracking the individual who made the change, use Git author, pull requests, audit logs, or the release system to store that information; do not modify `author` in old changelogs when ownership changes.

### 4.1. Author Is Not the Database Connection Account

Three concepts must be kept separate:

| Concept | Example | Role |
|---|---|---|
| Changeset author | `customer-platform` | Metadata identifying the changeset |
| Git author/committer | Member who creates the commit | Trace changes in source control |
| Database user | `liquibase_runner` | Account executing DDL/DML |

Do not put passwords or secrets into `author`. Nor does `author` determine permission to run migrations; that permission comes from the database account and the approval process.

## 5. Changelog File Naming Conventions

File names should:

- Be lowercase, using unaccented Latin letters, digits, and hyphens.
- Describe the action along with the primary object.
- Avoid spaces, OS-specific characters, and overly generic names.
- Have a stable prefix if ordering is needed when using a multi-file loading mechanism.
- Not contain environment hints like `prod-only` if that is merely execution configuration; express conditions using context/label/DBMS where appropriate.
- Not contain version words like `latest`, `final`, or `new` that quickly become outdated.

Examples:

| File name | Assessment |
|---|---|
| `20261119-001-create-customer.yaml` | Clear date, sequence, and purpose |
| `DB-4821-add-customer-status.yaml` | Good when using tickets as a collision-prevention key |
| `billing-create-invoice-index.yaml` | Includes business domain and action |
| `update.yaml` | Too generic |
| `new-final-v2.yaml` | Does not express a specific change |
| `Customer Status Final.yaml` | Has spaces, mixed case, and vague wording |

The file name is typically part of the changeset identifier. Therefore, **do not rename or move an already deployed file just to tidy up the structure** without a plan to preserve the logical path.

## 6. Organizing Directories by Business Domain

A structure applicable to a multi-team project:

```text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
├── teams/
│   ├── customer/
│   │   └── changelog.yaml
│   ├── billing/
│   │   └── changelog.yaml
│   └── inventory/
│       └── changelog.yaml
├── changes/
│   ├── customer/
│   │   ├── DB-4821-add-customer-status.yaml
│   │   └── DB-4890-create-customer-search-index.yaml
│   ├── billing/
│   │   └── BILL-731-create-invoice.yaml
│   └── inventory/
│       └── INV-228-add-stock-reserved.yaml
└── sql/
    └── billing/
        └── BILL-812-backfill-invoice-reference.sql
```

Meaning:

- `db.changelog-master.yaml` is the entry point configured by CLI/Spring Boot.
- `teams/` holds coordinating changelogs per team/business domain.
- `changes/` holds migration files with clear identifiers.
- `sql/` holds SQL referenced from changesets when formatted SQL or `sqlFile` is needed.

It is not mandatory to have every directory. A small project may only need a master changelog and one changes directory. Large projects should pick a structure that facilitates review ownership and finding maintainers, while avoiding overly deep directory nesting that makes paths hard to read.

### 6.1. Master Changelog and Include Order

Master example:

```yaml
databaseChangeLog:
  - include:
      file: teams/customer/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: teams/billing/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: teams/inventory/changelog.yaml
      relativeToChangelogFile: true
```

Customer team changelog:

```yaml
databaseChangeLog:
  - include:
      file: ../../changes/customer/DB-4821-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: ../../changes/customer/DB-4890-create-customer-search-index.yaml
      relativeToChangelogFile: true
```

`relativeToChangelogFile: true` resolves paths relative to the changelog file containing the include. When moving files, re-check relative paths; a path that works on Windows can still fail on Linux due to case sensitivity.

Prefer explicit `include` when migration order has dependencies or when you want to review the exact list of files that will run. If using `includeAll`, standardize prefix/file naming rules, understand how your Liquibase version sorts resources, and verify with `status`/`update-sql`. Never rely on local file creation order or OS directory listing order.

## 7. One Changeset per File or Multiple Changesets in One File?

Liquibase allows multiple changesets in the same changelog file. The organization choice should reflect how the team reviews and releases:

| Organization style | Advantages | Drawbacks |
|---|---|---|
| One file per changeset | Easy to review, fewer branch conflicts, easy to look up by ID | Increases number of files |
| One file for a group of related migrations | Fewer files, easy to read a cohesive topic | Multiple people editing the same file easily conflict |
| One huge file for the entire module | Simple include configuration | Hard to review, hard to assign ownership, frequent merge conflicts |

For multi-person teams, **one file per changeset or per small business change** is usually convenient. Multiple change types can be grouped into one changeset when they form a single logical change that should be applied/rolled back together, such as adding a column and its corresponding constraint. Avoid bundling unrelated changes just to reduce file count.

Example of a changeset that adds a column and then creates a constraint:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4902-add-order-external-code"
      author: "order-platform"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: external_code
                  type: VARCHAR(64)
        - addUniqueConstraint:
            tableName: orders
            columnNames: external_code
            constraintName: uq_orders_external_code
      rollback:
        - dropUniqueConstraint:
            tableName: orders
            constraintName: uq_orders_external_code
        - dropColumn:
            tableName: orders
            columnName: external_code
```

This is a simple example on a table already in a suitable state; if the table contains data, adding a unique constraint may fail due to duplicate values or null semantics. Splitting into multiple changesets may be necessary to backfill and validate data before adding the constraint.

## 8. Naming Conventions for Formatted SQL Changelogs and SQL Files

A team may use YAML/XML/JSON changelogs or formatted SQL. Do not mix styles arbitrarily within the same domain without a clear convention.

### 8.1. Formatted SQL

Example file `DB-4821-add-customer-status.sql`:

```sql
--liquibase formatted sql

--changeset customer-platform:DB-4821-add-customer-status
ALTER TABLE customer
    ADD COLUMN status VARCHAR(20);

--rollback ALTER TABLE customer DROP COLUMN status;
```

In formatted SQL, the `--changeset` line contains the author and ID using the `author:id` syntax. Keep the exact same ID/author convention as YAML so reviewers recognize changes uniformly. Verify the formatted SQL parser and any additional attributes against the Liquibase version in use.

### 8.2. Changelog Referencing a SQL File

When SQL is long or DBMS-specific, YAML can reference a separate file:

```yaml
databaseChangeLog:
  - changeSet:
      id: "BILL-812-backfill-invoice-reference"
      author: "billing-team"
      changes:
        - sqlFile:
            path: ../../sql/billing/BILL-812-backfill-invoice-reference.sql
            relativeToChangelogFile: true
            splitStatements: false
      rollback:
        - sqlFile:
            path: ../../sql/billing/BILL-812-rollback-invoice-reference.sql
            relativeToChangelogFile: true
            splitStatements: false
```

The example only illustrates splitting SQL into a file; `splitStatements` and delimiter must match the script, DBMS, and how the driver executes statements. If the script contains procedures/functions or multi-statement syntax, preview and test it on the target database type.

SQL file names should use the same ticket/ID as the changeset for easy traceability. Do not use generic names like `script.sql`, `data.sql`, or `rollback.sql` across multiple directories without a convention. Referenced SQL files are also release artifacts: they must be reviewed, packaged, and kept stable after the changeset has run.

## 9. Naming Constraints, Indexes, and Database Objects

DB object names should be consistent with project conventions, DBMS identifier limits, and business purpose.

| Type | Suggested pattern | Example |
|---|---|---|
| Primary key | `pk_<table>` | `pk_customer` |
| Foreign key | `fk_<child>_<parent>` | `fk_order_customer` |
| Unique constraint | `uq_<table>_<columns>` | `uq_customer_tenant_email` |
| Check constraint | `ck_<table>_<rule>` | `ck_invoice_amount_nonnegative` |
| Regular index | `idx_<table>_<columns>` | `idx_order_created_at` |
| Unique index | `ux_<table>_<columns>` | `ux_member_normalized_email` |
| Sequence | `seq_<table>_<column>` | `seq_invoice_id` |
| View | `vw_<purpose>` or another consistent convention | `vw_monthly_revenue` |

The prefixes above are team conventions, not Liquibase requirements. If the DBMS enforces identifier length limits, choose a predictable abbreviation strategy and avoid truncating the distinguishing part. For expression-based or partial unique indexes, the name should convey its purpose, such as `ux_member_active_email`, and the condition should be documented in the changelog.

Do not reuse the same constraint name across different tables if the DBMS or administrative tools require a wider naming scope than expected. Check actual metadata before picking a name, especially when the baseline database already contains names created manually by DBAs.

## 10. Changeset Names Must Reflect the Change, Not Branch State

Some names seem convenient during development but become meaningless a few months later:

| Avoid | Prefer |
|---|---|
| `new-change` | `DB-4821-add-customer-status` |
| `fix-final` | `BILL-812-correct-invoice-reference` |
| `v2-update` | `DB-4902-add-order-external-code` |
| `prod-hotfix` | `OPS-231-add-payment-timeout-index` |
| `test-script` | `QA-129-seed-order-fixtures` |
| `latest-schema` | `DB-5100-create-audit-entry` |

A name like `prod-hotfix` also implies that the changeset only runs in production. If a migration is truly intended for a single environment or purpose, express that condition via appropriate contexts/labels/DBMS and understand filter semantics. Do not rely on file names to have Liquibase automatically restrict environments.

Do not put secrets, customer data, or sensitive content in IDs, filenames, comments, or authors, as these fields can appear in Git, logs, and history tables.

## 11. Immutability Rule: Do Not Edit or Rename Deployed Changesets

Once a changeset has been applied to an environment, treat its content and identity as **immutable**. The following actions can corrupt history alignment:

- Changing `id` or `author`.
- Moving/renaming a file in a way that alters the identifying path.
- Editing the change type, SQL, precondition, or rollback of an old changeset.
- Modifying the contents of an already referenced `sqlFile`.
- Reordering includes in a way that changes execution order on unsynchronized environments.

Liquibase stores changeset records in `DATABASECHANGELOG`, including `ID`, `AUTHOR`, `FILENAME`, and checksum. Changing the content can trigger checksum validation errors. Changing the identifying path can cause the tool to treat it as a different changeset and attempt to execute it again.

### 11.1. When Business Requirements Change, Create a New Changeset

Example of an older changeset creating a column:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4821-add-customer-status"
      author: "customer-platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
```

Later, the business requires increasing the length to 40 characters. Do not edit `VARCHAR(20)` in the deployed changeset. Add a new changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4977-expand-customer-status-length"
      author: "customer-platform"
      changes:
        - modifyDataType:
            tableName: customer
            columnName: status
            newDataType: VARCHAR(40)
```

The new ID clearly describes the schema progression and preserves the original change history. When using `modifyDataType`, inspect the SQL preview and verify DBMS/version support; type changes can affect existing data.

### 11.2. When You Truly Must Move a File

Sometimes directory restructuring is necessary. Liquibase provides `logicalFilePath` to preserve logical identity when physical paths change, depending on version and changelog format. Before using it:

1. Query `FILENAME` in `DATABASECHANGELOG` across environments.
2. Determine the exact stored logical path.
3. Verify the `logicalFilePath` syntax/placement supported in the active version.
4. Test against a database copy that already has history, not only on a blank database.
5. Run `validate`, `status`, and verify that old changesets do not reappear as pending.
6. Review all relative includes and accompanying SQL/CSV resources.

Do not treat `logicalFilePath` as an excuse to rename files frequently. The safest approach remains keeping deployed changelog paths stable.

## 12. Collaborating via Git Branches and Pull Requests

Multiple teams often develop in parallel. Conflicts can arise over IDs, file names, the master changelog, or migration ordering.

### 12.1. Avoiding Duplicate IDs in Parallel Development

Suppose two branches both create changesets:

```text
feature/customer-status
  DB-4821-add-customer-status.yaml

feature/billing-status
  DB-4821-add-billing-status.yaml
```

If two teams share a ticket or have an insufficiently distinguishing ID convention, collisions can occur. Base IDs on each change's actual ticket, or use a business-domain/team prefix:

```text
CUSTOMER-4821-add-customer-status
BILLING-731-add-invoice-status
```

If the ticketing system does not issue repository-wide unique IDs, a prefix is required to avoid collisions. Do not resolve this by changing the ID of an already deployed changeset; handle it while both branches are still in review.

### 12.2. Reducing Master Changelog Conflicts

If every team appends lines to a single master file, merge conflicts will happen frequently. A coordinating changelog per team/domain as shown in Section 6 can be used:

- Each team owns its own child changelog file.
- The master maintainer/team is responsible for integrating child files.
- New pull requests add includes in the reviewed order.
- Do not let two teams edit the same migration file currently under review.

Another approach is including each changeset file directly in master. Whichever approach is chosen, there must be clear ownership and a conflict-resolution process.

### 12.3. Merge Order Does Not Always Equal Business Order

Two pull requests may be merged at times that differ from their dependency order. For example:

1. PR A creates the `customer_segment` table.
2. PR B creates a foreign key from `customer` to `customer_segment`.
3. If PR B enters the execution stream before PR A, the migration may fail.

Reviewers must identify dependencies and ensure the proper include/changelog order. If changes can be deployed independently, design them not to depend on merge order; if ordering is mandatory, make it explicit in master and in the release plan.

## 13. Conventions for include, includeAll, and File Ordering

### 13.1. Use include When Explicit Control Is Needed

```yaml
databaseChangeLog:
  - include:
      file: changes/2026/DB-4821-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/DB-4977-expand-customer-status-length.yaml
      relativeToChangelogFile: true
```

An explicit include list makes execution order clear during code review. This approach fits when changes have dependencies or releases need tight control.

### 13.2. Use includeAll with Strict Conventions

```yaml
databaseChangeLog:
  - includeAll:
      path: changes/customer
      relativeToChangelogFile: true
```

If using `includeAll`, files need sortable and clearly identifiable names, for example:

```text
20261119-001-create-customer.yaml
20261119-002-add-customer-status.yaml
20261120-001-create-customer-index.yaml
```

However, resource sorting, filtering, and `includeAll` behavior must be verified for the specific Liquibase/ResourceAccessor version. Do not rely on file creation timestamps, Explorer display order, or filesystem order. When dependencies matter, explicit `include` is generally easier to review.

### 13.3. Do Not Use Directories to Represent Environments

Directories like `prod/`, `dev/`, or `test/` can mislead readers into thinking Liquibase automatically selects files by environment. Only include paths and changeset conditions determine what gets loaded/executed. If changes genuinely differ by DBMS, context, or label, configure them deliberately and test every path.

## 14. Conventions for Comments and Changeset Descriptions

Comments should explain **business rationale or risks**, not repeat the ID verbatim.

Not helpful:

```yaml
comment: "Add customer status"
```

More helpful:

```yaml
comment: "Store profile processing status to support the new approval flow"
```

For data migrations or risky changes, comments can document:

- Data source or version of referenced files.
- Scope of affected tables or tenants.
- Prerequisites required before execution.
- Why the change needed to be split into multiple changesets.
- Rollback limitations or why forward-fix was chosen.

Do not record passwords, tokens, personal data, or secret content in comments. Comments can appear in the repository, history tables, and deployment reports.

## 15. Establishing Naming Conventions as Team Policy

A convention is only valuable when everyone understands and follows it. Document it in the repository's contribution guide or pull request template, covering:

| Item | Rule to agree upon |
|---|---|
| ID | Ticket/domain prefix + verb + object; quoted strings in YAML |
| Author | Stable team/service name, no credentials |
| File name | Lowercase kebab-case, unaccented, descriptive of purpose |
| Folder | Organized by domain/team or resource type |
| Constraint/index | Consistent prefixes and names reflecting table/columns/rule |
| SQL file | Tied to changeset ticket/ID, stable path |
| Master | Single owner, reviewed include order |
| Immutability | Never edit/rename deployed changesets; create new changesets |
| Path migration | Check `FILENAME` and `logicalFilePath` before moving |
| Review | Check uniqueness, dependencies, SQL, preconditions, rollback, and filters |

### 15.1. Migration Pull Request Checklist

- [ ] Changeset ID is new, clear in purpose, and unique per project conventions.
- [ ] `author` matches the responsible team/service.
- [ ] File name is lowercase, unaccented, free of vague terms like `new`, `final`, `latest`.
- [ ] File is placed in the right domain/folder and does not alter paths of deployed files.
- [ ] `include`/`includeAll` paths, order, and case sensitivity on Linux are correct.
- [ ] Constraint, index, view, sequence, and object names follow conventions.
- [ ] Comment explains the reason for the change and contains no secrets.
- [ ] Changeset has sensible granularity and does not bundle unrelated changes.
- [ ] Preconditions, context/label/DBMS, and rollback are reviewed.
- [ ] Referenced SQL/CSV files are packaged and keep stable paths.
- [ ] `validate`, `status`, `update-sql` were run against target version/config.
- [ ] Deployed changes remain immutable; new requirements use new changesets.
- [ ] Dependencies with other teams' changesets are confirmed.

## 16. Common Pitfalls and How to Handle Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Liquibase treats an old changeset as pending after renaming a file | File path is part of the identifier | Restore the path or evaluate `logicalFilePath` with verification |
| Checksum validation fails | Old changeset content or referenced SQL file was modified | Compare against the deployed version; create a new changeset for new requirements |
| Two teams accidentally create duplicate changesets | IDs are only local `001`, `002` counters | Use ticket/domain prefixes and check in pull requests |
| Migrations run in the wrong order | Master/`includeAll` does not express dependencies clearly | Use explicit includes or a verified prefix convention |
| Works locally but Linux CI cannot find the file | Case mismatch or path separator/relative path issue | Normalize file names and test resource loading on Linux |
| Frequent merge conflicts in master | A single coordinating file is edited by everyone | Split changelogs by domain and assign an owner for master integration |
| Author changes when staff leave | Personal emails/names used as author | Use a stable team/service name; do not alter deployed authors |
| Changeset named `prod-hotfix` still runs elsewhere | File name is not an environment filter | Use context/label/DBMS with proper semantics and verify via preview |
| SQL file missing in JAR | Resource not packaged or wrong relative path | Inspect build artifact and path relative to the changelog |
| Changing folder structure breaks includes | Relative paths resolved from a different changelog | Update includes carefully under review; preserve logical identity of ran changesets |
| Rollback cannot find the expected change | Confusing file name/ID with identity or execution history | Check `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED` in `DATABASECHANGELOG` |

## 17. Practice Exercise: Standardizing a Team's Migrations

Suppose a team of three developers is building changes for customer and billing together. Complete the following:

1. Propose an ID convention using a ticket/domain prefix and `author` using a stable team name.
2. Create a `db/changelog/` structure with a master changelog and two child changelogs `customer` and `billing`.
3. Write two independent changesets: adding `customer.status` and creating the `invoice` table.
4. Name files to match IDs using lowercase kebab-case and relative paths.
5. Register both files in master via explicit includes; review order if dependencies exist.
6. Write a formatted SQL or `sqlFile` changeset, naming the file after the ticket for traceability.
7. Run `validate`, `status`, `update-sql` against a test database and verify that the changesets are recognized.
8. Simulate renaming a file after running it on the test database; observe the effect on `FILENAME` and pending changesets. Restore the path without editing history metadata.
9. Create two branches with duplicate IDs in draft; propose how to resolve them before merging.
10. Add a new changeset to modify the schema while keeping already executed changesets untouched.

### Complete Reference Convention Example for the Team

```text
Changeset ID:
  <TICKET>-<verb>-<object>

Author:
  <stable-team-or-service>

Filename:
  <TICKET>-<verb>-<object>.yaml

Folder:
  db/changelog/changes/<domain>/

Constraint:
  pk_<table>
  fk_<child>_<parent>
  uq_<table>_<columns>
  ck_<table>_<rule>

Index:
  idx_<table>_<columns>
  ux_<table>_<columns>

SQL resource:
  db/changelog/sql/<domain>/<TICKET>-<verb>-<object>.sql

Rule:
  Deployed changesets are immutable.
  New requirements get new changesets.
```

This is a sample convention, not a mandatory Liquibase standard. What matters is that the team chooses one approach, documents it, applies it consistently, and checks it during code review.

**Conclusion:** good changeset and file naming helps teams collaborate while keeping migration history stable. Use meaningful unique IDs, durable team/service authors, file names describing actions and objects, domain-organized folders, controlled include ordering, and consistent constraint/index names. Once a changeset is deployed, keep its identity and content immutable; express every new requirement with a new changeset. Combining these conventions with `validate`, `status`, `update-sql`, dependency reviews, and `DATABASECHANGELOG` management makes the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` workflow easy to collaborate on, trace, and operate across environments.
