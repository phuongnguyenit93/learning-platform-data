# Keeping Identifiers and Paths Stable When Merging Code

## 1. Why Changeset Identity Matters When Multiple People Collaborate

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Real-world projects typically involve multiple feature branches, multiple contributors adding migrations, multiple deployment environments, and Spring Boot applications or CI/CD pipelines sharing a single changelog set. When merging code, keeping **changeset identifiers and changelog paths stable** allows Liquibase to accurately recognize which changes have already run on each database.

Liquibase does not identify a changeset solely by file name or a sequence number in the name. The core identifying tuple of a changeset consists of:

1. Changeset `id`.
2. Changeset `author`.
3. Logical path of the changelog containing the changeset (typically stored in `FILENAME` of `DATABASECHANGELOG`).

This can be expressed as:

```text
changeset identity =
    (id, author, logical changelog file path)
```

When a changeset is applied, Liquibase records this identity along with its checksum and execution metadata in `DATABASECHANGELOG`. On subsequent runs, it reconciles the current changelog against database history to determine which changesets have already executed, which are still pending, and which no longer match their stored content.

Therefore, a seemingly minor edit like "renaming a file to look cleaner" or "changing an ID for consistency after merge" can make Liquibase treat an already-executed migration as a brand-new changeset. Consequences include re-executing DDL/DML, raising checksum mismatches, skipping needed changes, or causing history divergence across environments.

This lesson in the **Collaboration** chapter guides you on designing identities, structuring paths, resolving branch conflicts, and merging changesets without breaking historical continuity.

## 2. The Identity Tuple and the Role of Checksums

Example of a changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-20-add-customer-email
      author: platform-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: email
                  type: varchar(320)
```

Suppose this changeset resides in:

```text
db/changelog/changes/2026-11-20-add-customer-email.yaml
```

Liquibase identifies it based on `id`, `author`, and the file's logical path. The physical file path usually becomes the path component recorded in `FILENAME`, unless the project explicitly configures a custom logical path.

### 2.1. ID Is Not a Global Sequence Number

`id` is a string chosen by the team, not an auto-incrementing database sequence. Teams commonly use:

- Ticket or issue keys, such as `DB-482-add-customer-email`.
- Date plus description, such as `2026-11-20-add-customer-email`.
- Short descriptive change name, unique within the changelog scope.
- Team/domain prefix combined with a work-item key.

IDs must remain stable once deployed. Never reuse the same identity for a different change. Your ID naming pattern should help reviewers understand the change and minimize the chance of two branches picking the same ID.

### 2.2. Author Is Part of Identity, Not the Migration Runner

`author` is typically a team name, account, or agreed author identifier in the project. It does not have to be the username of whoever runs Liquibase in production. Changing the `author` of a deployed changeset alters the identity tuple.

Do not change `author` after execution merely to reflect who reviewed or merged it. To track individual contributions, use Git history, code reviews, and release metadata.

### 2.3. Logical Path Is Part of Identity

Two changesets with the same `id` and `author` at two different logical paths can be treated by Liquibase as two distinct changesets.

Example:

```text
db/changelog/feature-a/001-add-email.yaml
db/changelog/feature-b/001-add-email.yaml
```

Even though both have `id: 001-add-email` and `author: platform-team`, different logical paths produce different identities. This does not mean teams should intentionally duplicate the same migration across two files; it simply explains why moving a file affects history.

### 2.4. Checksums Answer a Different Question Than Identity

The checksum in `MD5SUM` helps Liquibase detect whether the content of an already-identified changeset has changed compared to when it was recorded. It does not replace the identity tuple.

| Component | Question |
|---|---|
| `id` | Which identifier does the changeset carry? |
| `author` | Which author/team is the changeset attributed to? |
| Logical path | Which changelog does the changeset belong to? |
| `MD5SUM` | Does the identified changeset's content match the stored checksum? |

If you edit the content of an executed changeset while keeping its identity unchanged, Liquibase can report a checksum mismatch. If you change the path or ID, Liquibase may fail to find the old identity and treat the change as a new changeset. These two errors require different handling.

## 3. What Happens When You Move a Changelog File?

Suppose initially:

```text
db/changelog/
└── changes/
    └── 010-add-customer-email.yaml
```

After deployment, the team wants to reorganize into:

```text
db/changelog/
└── schema/
    └── customer/
        └── 010-add-customer-email.yaml
```

The changeset content and `id`/`author` remain unchanged, but the logical path can change. In `DATABASECHANGELOG`, Liquibase recorded the old path; when loading the new path, it may treat the changeset as a new identity and try to execute it again.

For changesets **never deployed to any shared environment**, moving files is usually simpler, though you must still check other branches, built artifacts, and whether any environment has already run that file.

For **deployed** changesets, you must preserve logical identity or have a reviewed history transition plan. Never just update include paths and hope Liquibase recognizes the new file as the old one.

## 4. Using logicalFilePath to Preserve the Logical Path

Liquibase provides the `logicalFilePath` attribute to specify the logical path used to identify changesets independently of physical file location. This attribute is helpful when reorganizing directories or moving changelogs while preserving historical identity.

For example, suppose a changelog previously had the logical path:

```text
db/changelog/changes/010-add-customer-email.yaml
```

After moving the file to a new directory, you can declare the old logical path at the changelog level using the syntax supported by your Liquibase version:

Example of the invariant to preserve:

```text
logical file path: db/changelog/changes/010-add-customer-email.yaml
physical file path: db/changelog/schema/customer/010-add-customer-email.yaml
```

In XML changelogs, `logicalFilePath` is declared on the root `databaseChangeLog` element. Exact syntax for YAML or formatted SQL depends on the format and Liquibase version; verify the relevant documentation before applying it. Logical path is an identity value, not an arbitrary field that can be placed anywhere in YAML.

The snippet above illustrates the changelog configuration concept; verify the exact placement/format of `logicalFilePath` for your Liquibase version and changelog format. Some versions support this attribute at the changelog level, include level, or other scopes; do not copy syntax blindly without checking.

**The logical path value must match the path already stored in history**, not the new physical path the author prefers. Before making changes, query `FILENAME` for the changeset across each relevant database and confirm the exact value to preserve.

### 4.1. logicalFilePath Does Not Rewrite Recorded History

This attribute controls how Liquibase identifies the current file/changelog. It does not modify existing `DATABASECHANGELOG` rows and does not guarantee resolution of already-duplicated identities.

If some environments already ran the old path while others ran the new path, create an identity reconciliation matrix per database. Never add `logicalFilePath` by guesswork and run update on production.

### 4.2. When Is logicalFilePath Unnecessary?

If a file has never been deployed and no shared environment has recorded the changeset, the team can move the file and update includes through normal workflows. Even then, check older artifacts, open branches, and test environments to ensure no database has already run the file prior to moving.

If the change only adjusts include order without altering logical paths, do not add `logicalFilePath` "just in case." Keep configuration simple and stable.

## 5. Changeset Conflict Scenarios When Two Branches Develop in Parallel

Suppose two developers both create migrations from a shared base branch:

```text
main
 |
 +-- feature/customer-email
 |      010-add-customer-email.yaml
 |
 +-- feature/customer-phone
        010-add-customer-phone.yaml
```

If both branches use the same `id`, `author`, and same file path when merged, they create a duplicate identity. If their contents differ, one database might execute one branch first; when the other branch later introduces a changeset with the same identity and different content, a checksum mismatch or workflow conflict occurs.

If file paths differ, Liquibase may treat them as two separate identities despite the duplicate ID. While that may not always fail technically, it makes history confusing and increases the risk of conflicting changes. Standardize ID naming and review identities before merging.

### 5.1. Designing Collision-Resistant IDs

Example using work-item keys:

```yaml
databaseChangeLog:
  - changeSet:
      id: DB-482-add-customer-email
      author: platform-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: email
                  type: varchar(320)
```

Another branch:

```yaml
databaseChangeLog:
  - changeSet:
      id: DB-497-add-customer-phone
      author: platform-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: phone
                  type: varchar(32)
```

This makes the change origin explicit and reduces ID collisions. Even so, unique IDs do not guarantee two migrations will not conflict structurally: both can still modify the same column, alter the same constraint, or depend on the same schema state.

### 5.2. Do Not Resolve Collisions by Editing Already-Executed Changesets

If a changeset has already run on staging or production, do not change its ID/author/path to "make room" for another branch. Keep the deployed identity and create a new changeset for any adjustment. If neither branch has deployed to any shared environment yet, identities can be adjusted prior to merge per team policy.

## 6. Merging Branches: Handling Both Git Conflicts and Migration Conflicts

Git can merge two YAML files without textual conflict, yet that does not prove migration ordering is valid. Conversely, Git may flag a conflict in the root changelog even when two changesets are schema-independent.

When merging, check two layers:

1. **Source-code conflicts:** two branches edit the root changelog, the same file, or the same include block.
2. **Database operational conflicts:** two changesets share duplicate identities, wrong dependency ordering, or incompatible schema assumptions.

Example initial root changelog:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
```

Branch A adds:

```yaml
  - include:
      file: changes/010-add-customer-email.yaml
      relativeToChangelogFile: true
```

Branch B adds:

```yaml
  - include:
      file: changes/020-add-customer-phone.yaml
      relativeToChangelogFile: true
```

After merging, the root changelog needs both includes in an appropriate order:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/010-add-customer-email.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-add-customer-phone.yaml
      relativeToChangelogFile: true
```

Putting `010` before `020` is just an example; if two changesets are independent, order may not matter structurally, yet if `020` depends on the `email` column or changes created by `010`, the exact order must be enforced. Never rely on numbers inside IDs for Liquibase to sort automatically.

### 6.1. include and includeAll

`include` declares specific files, letting reviewers see exact order and dependencies. `includeAll` loads files from a directory using Liquibase/resource accessor sorting rules. When using `includeAll`:

- Use file names with deterministic ordering.
- Keep draft files, backups, or environment-specific drafts out of that directory.
- Verify the exact set of files loaded.
- Never rely on filesystem creation order.
- Review the impact of adding a new file because it may shift processing order.

For interdependent migrations or multi-team contributions, explicit `include` is generally easier to govern. If using `includeAll`, enforce naming rules and automated checks so new files do not slip into the middle of an already-deployed sequence.

## 7. Keeping Deployed Changelogs Append-Only

A helpful collaboration rule is treating deployed changesets as immutable history:

- Add new changesets for new changes.
- Do not edit executed changesets to append DDL/DML.
- Do not reuse an identity for a different purpose.
- Do not move executed files without preserving logical paths.
- Do not delete old changelogs just because a release finished.
- Do not change includes/paths arbitrarily across branches.
- Document rationale and scope for exceptions such as `validCheckSum` or `runOnChange`.

For example, if you need to add a `phone` column after `010-add-customer-email` has deployed, create `020-add-customer-phone`. Do not go back and add the `phone` column to changeset `010`.

### 7.1. Why Append-Only Keeps Multiple Environments Consistent

Suppose staging ran `010` and production also ran `010`. If `010`'s content changes, both environments share the same identity while holding different actual schemas. If the pipeline later runs `update`, Liquibase may report a checksum mismatch in one or both environments.

When historical changesets stay intact, new changes are expressed through new identities. Every database progresses through the same migration sequence while history clearly explains which step applied where.

Append-only does not mean changelogs can never be reorganized. It means **never changing the identity and semantics of already-recorded migrations**. File refactoring must preserve logical paths and be verified against real history.

## 8. Choosing a Stable File and Root Changelog Strategy

A collaboration-friendly layout:

```text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
├── changes/
│   ├── 001-create-customer.yaml
│   ├── DB-482-add-customer-email.yaml
│   └── DB-497-add-customer-phone.yaml
└── sql/
    └── views/
```

Root changelog:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/DB-482-add-customer-email.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/DB-497-add-customer-phone.yaml
      relativeToChangelogFile: true
```

Benefits:

- The root file sits in a stable location.
- Independent changesets live in separate files.
- Load order is reviewed explicitly.
- Work-item keys reduce ID collisions.
- Supporting SQL files live in a dedicated folder so they are not included accidentally.

File names are only part of organization; logical paths and include contents determine how Liquibase identifies changelogs. If changing structure, confirm legacy identities are not altered inadvertently.

### 8.1. Do Not Create a Second Root File Just to Dodge Conflicts

If two branches edit the root changelog concurrently, creating a second root file can split the project into two divergent deployment histories. Some environments might run root A while others run root B, making later reconciliation extremely difficult.

Resolve conflicts in the shared root and maintain one consistently configured entry point. If the architecture genuinely needs multiple root changelogs (such as separate modules or separate databases), clearly document which database uses which root and which history belongs in each scope.

## 9. Handling Cherry-Picks and Hotfixes

Cherry-picking a commit containing a changeset from another branch is not merely copying code; it introduces a migration identity into the target deployment changelog.

Before cherry-picking:

1. Check whether the changeset has already run in any environment.
2. Confirm its identity: ID, author, and logical path.
3. Check whether the root changelog already includes the file.
4. Verify the changeset's dependencies are present in the target branch.
5. Check if the changeset assumes a column, table, or data created by another commit.
6. Verify whether the same identity exists with different content on the target branch.
7. Review SQL and rollback behavior on the target DBMS.

### 9.1. Hotfixes Already Executed in Production

If a hotfix migration already ran in production, keep its exact identity and logical file path when merging back into `main`/release branches. Do not create a new changeset with the same effect just because the original commit was not merged yet; otherwise, databases may apply the change twice.

Check production history to confirm under which path the changeset was recorded. If cherry-picking alters the path, handle the logical path before deploying to other environments.

### 9.2. Two Branches Solving the Same Bug

If two branches created two different migrations for the same goal, do not merge both mechanically. Compare the DDL/DML, check which branch already deployed, preserve the identity of the executed change, and create a compensating migration for any remaining gap. Never rewrite production history just to make two branches share identical files.

## 10. Reviewing Changeset Order and Dependencies Separately

IDs or file names may suggest order, yet actual dependencies must be enforced through changelog ordering and migration design.

Example:

```text
001-create-account-status
        |
        v
002-seed-status-values
        |
        v
003-add-account-status-column
        |
        v
004-backfill-account-status
        |
        v
005-add-not-null
        |
        v
006-add-foreign-key
```

If a branch carries only changeset `005` without `002`–`004`, including the file can cause Liquibase precondition failures or DDL errors. Therefore, cherry-picks must bring along required dependencies or use a migration redesigned for the target state.

### 10.1. Avoid Merging a Changeset That Depends on an Unmerged Change

For instance, `DB-600-add-status-index` assumes column `status_code` exists. If merged to `main` before the migration creating that column, the root changelog may load the index first and fail. Place dependencies in the same release chain and verify include order.

Liquibase does not parse business meaning from ID names to sort dependencies automatically. Preconditions catch certain missing prerequisites, but do not replace ordered design.

## 11. Verifying Identity and History Before/After Merge

`DATABASECHANGELOG` is the source of truth for changesets processed on each database. A common read-only query is:

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED, DATEEXECUTED;
```

Column structure may vary by version/configuration; verify actual schema and metadata table names before running. Never use raw SQL to mutate history.

### 11.1. Comparing Identities Across Two Environments

Build a comparison table covering:

- ID.
- AUTHOR.
- FILENAME or logical path.
- Checksum.
- Execution status and timestamp.
- Deployed artifact/changelog version.

If staging contains an identity not yet in production, that may simply be a normal pending state. But if the same change appears under two different paths, investigate whether the file was moved post-deployment or the same migration was included twice.

### 11.2. Do Not Compare by ID Alone

Same `ID` with different `AUTHOR` or `FILENAME` can still represent distinct identities. Conflict-detection reports must check the full tuple, not merely grep for duplicate IDs.

Conversely, if the tuple matches but checksums differ, identify which branch deployed which content. Never resolve this by updating `MD5SUM` directly.

## 12. Recommended Team Merge Workflow

A collaborative workflow can follow these steps:

1. Developer creates a new changeset with a team-convention ID and consistent author.
2. Place the file in a stable folder and add the include at the right spot in the root changelog.
3. Run changelog validation, inspect planned SQL, and test on the target DBMS.
4. Pull/rebase the latest branch; resolve root changelog conflicts by retaining all valid changes in dependency order.
5. Verify identities of all new changesets and deployed changesets.
6. Confirm no historical files/identities were modified; if moving files, prepare a `logicalFilePath` plan.
7. Run `validate`, `status --verbose`, and `update-sql` against a test database with representative history.
8. Review preconditions, rollbacks, contexts/labels, and DBMS-specific SQL.
9. Merge code and build an immutable changelog artifact.
10. Deploy the same artifact across environments; verify `DATABASECHANGELOG` and actual schema afterward.

### 12.1. Merged Already, Not Deployed Yet: Identity Can Still Be Adjusted

If a changeset has not been applied to any shared database, the team can still adjust its ID or path to resolve conflicts prior to release. However, confirm no personal/staging database has already executed the older version and no artifact has been deployed.

Once any shared environment records the identity, treat it as historical and create a new migration if changes are needed.

### 12.2. Do Not Rewrite the Changelog Around a Single Environment's State

A change may have run on staging but not yet on production. Even so, changelog content must remain stable because staging already recorded it. Do not edit that changeset just to match production; add a new changeset if changes are required.

## 13. Common Collaboration Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Liquibase re-runs a changeset after moving a file | Logical path changed, producing a different identity | Restore old logical path via supported mechanism and verify history |
| Checksum mismatch after merge | Two branches edited the same already-executed changeset | Restore historical content; create a new changeset for adjustments |
| A changeset appears twice | Same migration included from multiple roots/paths | Establish one entry point and identity; remove duplicate includes before deploy |
| Same ID, two different changes | Weak ID convention or branch collision | Compare full ID/author/path; resolve prior to deploy |
| Changeset depends on non-existent table | Include order or cherry-pick omitted dependency | Bring prerequisite steps into the sequence and check preconditions |
| Clean Git merge, but update fails | Operational conflict missed by text merge | Review dependencies, SQL, and database history |
| Staging and production show different `FILENAME` | File moved or inconsistent logical path configuration | Compare per-environment history and preserve identity |
| Prod hotfix appears as new when merged back | Cherry-pick altered path or content | Preserve deployed identity and verify `logicalFilePath` |
| Two pipelines update one database concurrently | No single migration owner | Coordinate pipelines and monitor `DATABASECHANGELOGLOCK` |
| Accidentally rolled back another branch's changeset | Interleaved history; count/tag rollback unreviewed | Verify exact identities and rollback targets before previewing |

Never fix these issues by deleting `DATABASECHANGELOG` rows, directly editing checksums, or marking changesets as ran without reconciling the actual schema. Such shortcuts mask conflicts rather than solving them.

## 14. Spring Boot and CI/CD: Keeping One Consistent Changelog Source

Spring Boot typically configures Liquibase via the classpath:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

In a multi-branch team:

- All artifacts must use the same reviewed root changelog.
- All included files must be packaged into the artifact.
- Never let one environment run root A while another runs root B unless architecturally intentional.
- If a pipeline owns migrations, consider configuring the app not to auto-run Liquibase in that environment by design.
- If apps run migrations at startup, coordinate release ordering and avoid two concurrent orchestration sources.

`DATABASECHANGELOGLOCK` lets Liquibase serialize concurrent processes on the same database, yet it does not resolve ID, path, or checksum conflicts. Nor does the lock prevent a different artifact from running unintended migrations after the first process finishes.

### 14.1. What Should Automated CI Gates Check?

A pipeline can check:

1. Root changelog exists and parses cleanly.
2. Every include/path references a file present in the artifact.
3. No unintended duplicate `ID`/`author`/logical path tuples exist.
4. Deployed changesets have not been altered relative to historical artifacts.
5. File moves with logical path declarations are flagged for review.
6. Dependency ordering and DBMS/context/label filters are appropriate.
7. `validate` and `update-sql` pass against a representative DBMS.
8. Rollbacks are declared/evaluated for risky changes.
9. Previews and updates use identical artifacts, configuration, and filters.
10. Post-deploy verification compares `DATABASECHANGELOG` against the actual schema.

Automated checks do not replace domain reviews, yet they catch many identity and path mistakes before migrations reach shared environments.

## 15. Practice Exercise: Merging Two Liquibase Branches

**Context:** Branch A adds an `email` column; branch B adds a `phone` column to `customer_account`. Both start from the old root changelog and each adds one new changeset file.

### Step 1. Create Two Branches

- Branch A creates `DB-482-add-customer-email`.
- Branch B creates `DB-497-add-customer-phone`.
- Each branch adds its include to the root changelog.

### Step 2. Intentionally Simulate an Identity Conflict in the Lab

In an isolated lab copy, give two changesets with different content the same `id`, `author`, and logical path. Attempt to merge and observe verification/deployment results on a test database. Never introduce this conflicting identity into a shared environment.

### Step 3. Resolve Identity

Change the ID of changesets **not yet deployed to any shared database** to unique work-item keys. If one changeset has already run, preserve its deployed identity and content; create a new changeset for adjustments.

### Step 4. Merge the Root Changelog

Include both entries in root, ordered by dependencies. Confirm no file is included twice across `include` and `includeAll`.

### Step 5. Test Moving a File

Move a changeset that already ran in the lab database. Observe the `FILENAME` change and how Liquibase identifies it. Restore identity using `logicalFilePath` per your version's syntax; verify `status` does not treat it as a new migration.

### Step 6. Reconcile History

Run `history`, `status --verbose`, and read-only queries against `DATABASECHANGELOG`. Confirm identity tuples, checksums, and execution order match across two lab environments.

### Step 7. Verify the Pipeline

Build the artifact, confirm the root changelog and included files are on the classpath, and run `validate` and `update-sql` against a test database.

**Completion criteria:** both independent changes are preserved; no identity is duplicated unexpectedly; deployed files keep their logical paths; dependency ordering is clear; post-test history and schema are consistent.

## 16. Pre-Merge Changelog Checklist

- [ ] New changesets have convention-compliant IDs that do not collide with existing identities.
- [ ] `author` is used consistently; deployed changeset authors are unchanged.
- [ ] Files sit in stable folders and the root changelog includes each exactly once.
- [ ] Logical paths of executed changesets are preserved.
- [ ] If moving files, `logicalFilePath` is designed from real historical `FILENAME` values and version syntax.
- [ ] Deployed changesets have not had content, ID, author, or path modified arbitrarily.
- [ ] Both Git conflicts and database dependency conflicts have been reviewed.
- [ ] Cherry-picks/hotfixes keep executed identities intact and carry required dependencies.
- [ ] Include ordering is explicitly defined; never rely on ID numbers for automatic sorting.
- [ ] `includeAll` does not load unintended files and enforces stable ordering rules.
- [ ] Root changelog is consistent across applications, CI/CD, and environments.
- [ ] `validate`, `status`, `update-sql`, and representative DBMS tests pass.
- [ ] Checksum mismatches are investigated via content/commits/artifacts rather than editing `MD5SUM` directly.
- [ ] Post-deploy `DATABASECHANGELOG` verification confirms expected identities and checksums.
- [ ] A clear resolution process exists if two branches edit an already-deployed migration.

**Conclusion:** Safe Liquibase collaboration requires the entire team to keep the `id`, `author`, and logical path tuple stable. Checksums detect modified content; they do not replace identity. When merging branches, resolve conflicts before deploying, keep deployed changelogs append-only, use verified `logicalFilePath` settings when relocating files, and review dependency ordering. Doing so ensures development, staging, and production databases progress through a clear, explainable, and traceable migration history.
