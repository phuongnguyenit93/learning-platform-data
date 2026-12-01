# Hotfix Workflow and Backporting Changes to Related Branches

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Collaboration** chapter covers the **hotfix** workflow when production encounters an issue, as well as bringing that exact change back into development branches and actively maintained release branches.

A hotfix usually starts from an already-released version that needs a rapid fix to reduce user impact. When the fix involves the database, the team must coordinate two histories: **Git source control history** and **Liquibase migration history in each database**. A fix deployed straight from a release branch without backporting to `main` can cause the next release to miss the migration or re-apply an existing change. Conversely, introducing the same change with a different identifier can make Liquibase treat it as a new changeset and execute it again.

The goal of this lesson is to create hotfixes from the exact running version, write safe migrations, test and release with control, and backport changes to related branches while keeping changeset identity, checksums, changelog order, and per-environment states consistent.

## 1. What Is a Hotfix and When Is It Needed?

A **hotfix** is a tightly scoped, prioritized change to resolve a critical incident or risk on a live running release. Examples:

- A production query is abnormally slow due to a missing index.
- A new column causes errors due to an unsuitable default or nullability.
- A foreign key exhibits unintended cascading delete behavior.
- An earlier migration missed a backfill step, causing data writes to fail.
- A stored procedure or view has a bug disrupting business operations.
- A release causes application incompatibility with the current schema.

Hotfixes share three traits: **small scope**, **short turnaround time**, and **high regression risk if actual production state is not verified**. "Fast" never means skipping reviews or executing raw SQL without recording history.

With Liquibase, a hotfix must be expressed as a changeset with a stable identity, appropriate preconditions, a rollback or forward-fix plan, and testing on a compatible database prior to deployment.

### Application Hotfix vs. Database Hotfix

Not every application hotfix needs a migration. If only Java logic is fixed and the current schema already supports it, do not create a changeset just to match the release. Conversely, if the fix requires adding an index, column, constraint, or fixing data, the migration must be managed with the release.

Clearly document which parts are included:

| Component | Example | Where managed |
|---|---|---|
| Application code | Fix query using `status` column | Git branch and application artifact |
| Schema migration | Create index or add constraint | Liquibase changelog |
| Data migration | Backfill `status` for legacy rows | Data changeset or managed job |
| Configuration | Feature flags, timeouts, connection pools | Config/secret management |
| Operations | Stop writers, maintenance window | Runbooks and pipelines |

Never let a manual SQL intervention become an undocumented "secret hotfix" lacking a commit, evidence, or changelog representation.

## 2. Identifying the Production Version Before Branching a Hotfix

The starting point must be **the exact Git commit or tag that built the affected production release**. Never branch a hotfix from the latest `main` if `main` already contains unreleased changes.

Illustrative branching model:

~~~text
main
  |
  +---- feature A ---- feature B ---- release/2.x
                                      |
                                      +---- release 2.4.0
                                      |
                                      +---- hotfix/2.4.1
                                                |
                                                +---- fix + Liquibase changeset
                                                |
                                                +---- release 2.4.1
                                                         |
                                                         +---- backport -> main
                                                         +---- backport -> release/1.x (if still supported)
~~~

Process:

1. Identify the deployed application version and commit.
2. Identify the corresponding release branch or branch from the exact production tag/commit.
3. Inspect the changelog on that branch: master changelog, `include`, `includeAll`, logical paths, and existing changesets.
4. Check the database state of the affected environment via `DATABASECHANGELOG` and the actual schema.
5. Create the hotfix branch with minimal change scope.

**Never infer which changesets ran on a database purely from a Git tag.** Git tags describe source code/artifacts; `DATABASECHANGELOG` records which changesets Liquibase applied on a specific database. Both sources must be cross-checked.

If production scales across multiple tenants or databases, inspect every deployment unit within incident scope. One tenant may have received a migration while another has not.

## 3. Assessing Database State Before Making Fixes

Before writing a hotfix, gather state from the affected database:

- DBMS and server version.
- Database, catalog, schema, and migration account.
- Changesets recorded in `DATABASECHANGELOG`.
- Checksum, `EXECTYPE`, and execution timestamp of relevant changesets.
- Current table/column/index/constraint structures.
- Relevant data and affected row counts.
- Other migration processes, `DATABASECHANGELOGLOCK`, and active writers.
- Previous manual changes or hotfixes not yet captured in changelogs.

Example history query on PostgreSQL, assuming metadata lives in `public`:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

To check a specific changeset:

~~~sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM public.databasechangelog
WHERE id = '20261119-add-invoice-status-index'
  AND author = 'billing-team';
~~~

Changeset identity requires checking **id + author + changelog path** (including logical path if configured). Do not query by `id` alone because multiple files may share similar IDs.

History alone cannot prove schema correctness. If `DATABASECHANGELOG` records a run yet a DBA later dropped the index, the database is still missing the index. Conversely, an object might have been created manually without recording a changeset. Always inspect DBMS metadata and actual data.

**Stop condition:** unable to determine the production commit, target database, migration state, or data impact. Never write a changeset based on unverified schema assumptions.

## 4. Designing Hotfixes as Forward Fixes

A database hotfix should favor a **forward-fix**: creating a new change to bring the current state into alignment rather than editing an already-deployed old changeset.

For example, production lacks an index needed for querying invoices by status. If the index does not exist and data/schema are healthy, the hotfix adds a new changeset creating the index. Never edit the old table-creation changeset to insert the index, because environments that already ran that changeset will report checksum mismatches.

A hotfix changeset must define:

- Unique ID, author, and stable file path.
- Purpose and modified objects.
- Supported DBMS or version.
- Preconditions verifying exact assumptions.
- Minimal DDL/DML change.
- Meaningful rollback or documented limitations.
- Postconditions for verification.
- Compatibility with both old and new application versions.

Do not bundle unrelated changes into a hotfix. Keep each changeset small enough to review, deploy, and recover if it fails.

## 5. Example: PostgreSQL Index Hotfix

Suppose the `invoice` table has a `status` column, production queries frequently filter on it, and the team confirmed the index does not exist. On large tables, PostgreSQL can use **CREATE INDEX CONCURRENTLY** to avoid blocking writes compared to standard index creation.

Example changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-create-invoice-status-index
      author: billing-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: invoice
        - columnExists:
            schemaName: public
            tableName: invoice
            columnName: status
        - not:
            - indexExists:
                schemaName: public
                tableName: invoice
                indexName: idx_invoice_status
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_invoice_status
              ON public.invoice (status);
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS public.idx_invoice_status;
~~~

Design choices to review:

- **dbms: postgresql** restricts the statement to this DBMS.
- **runInTransaction: false** because PostgreSQL forbids running `CREATE INDEX CONCURRENTLY` inside a transaction block.
- **onFail/onError: HALT** stops if conditions fail or cannot be checked; never silently marks ran if an index with the same name exists.
- **Single SQL statement per changeset** reduces the risk of partial success before another statement fails.
- **Rollback** proposes reversal, though `DROP INDEX CONCURRENTLY` also has restrictions; test on a compatible database.

If concurrent index creation fails, PostgreSQL can leave behind an invalid index. `indexExists` only checks whether an object with that name exists, not whether it is valid. Before retrying, inspect metadata:

~~~sql
SELECT
    ns.nspname AS schema_name,
    idx.relname AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_class AS idx
JOIN pg_namespace AS ns ON ns.oid = idx.relnamespace
JOIN pg_index AS i ON i.indexrelid = idx.oid
WHERE ns.nspname = 'public'
  AND idx.relname = 'idx_invoice_status';
~~~

If the index is invalid, verify the creation process has ended, check logs and dependencies, and only then decide to drop/recreate or use another recovery path. Never use `MARK_RAN` simply because an index name exists.

## 6. Never Modify Deployed Changesets

A core rule of Liquibase collaboration: **a changeset deployed to any shared environment must be treated as immutable**.

If an old changeset has a bug:

- Keep the historical content untouched.
- Create a new changeset to fix the state.
- Document why the fix is needed and which environments were affected.
- Test the new change on a database matching production state.
- Bring the new change to every actively supported branch.

For example, changeset `010` added `invoice.status` as `VARCHAR(20)`, yet new requirements need `VARCHAR(30)`. Do not edit `010` to `VARCHAR(30)`. Create changeset `025` to `ALTER COLUMN`. Databases that ran `010` will run `025`; fresh databases will run `010` followed by `025`.

If an old changeset is modified, Liquibase may raise a **checksum mismatch** on environments that already recorded the previous checksum. Never use `clear-checksums`, `validCheckSum`, or direct `MD5SUM` edits to force a pipeline green without a reviewed reconciliation decision. Those tools do not fix schemas.

## 7. Changeset Identity Must Be Preserved When Backporting

Liquibase identifies changesets by **id**, **author**, and **filename/path**; checksums verify the recorded definition. Therefore, when bringing a hotfix from a release branch back to `main` or another release branch, preserve migration identity.

Suppose the hotfix changeset lives at:

~~~text
db/changelog/releases/2.x/2026/20261119-create-invoice-status-index.yaml
~~~

And contains:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-create-invoice-status-index
      author: billing-team
      changes:
        - createIndex:
            tableName: invoice
            indexName: idx_invoice_status
            columns:
              - column:
                  name: status
~~~

When cherry-picking the commit containing this file into `main`:

- Keep changeset content identical.
- Keep `id` and `author` identical.
- Keep the path/logical path identical so Liquibase recognizes the same changeset.
- Ensure the target branch's master changelog includes the file exactly once.
- Never create a second changeset with a new ID and identical DDL merely because you are on a different branch.

If production already ran this changeset and `main` later deploys to that same database, Liquibase recognizes the changeset as already recorded and skips it—**provided id/author/path and corresponding checksum still match**. This is what enables safe backporting without re-running DDL.

### Role of filename and logicalFilePath

The changelog path is part of changeset identity. Moving a file from one folder to another can cause Liquibase to treat the changeset as a distinct identity if the logical path changes.

Liquibase supports **logicalFilePath** to keep logical identity stable when files must be reorganized, depending on declaration style and version. Decide early and test thoroughly. Never arbitrarily change `logicalFilePath` after a migration has deployed without a historical compatibility plan.

For the safest backport, keep the file path and migration content from the hotfix commit intact. If the target branch has a different changelog layout, review includes and logical paths carefully before merging.

## 8. Backporting Workflow with Git

Suppose the hotfix was branched from `release/2.x` and successfully deployed to production. The team needs to bring the same fix to `main` and `release/1.x` if `1.x` is still supported.

Illustrative workflow:

~~~shell
git switch release/2.x
git switch -c hotfix/2.4.1
# Fix code and add hotfix changeset
git add .
git commit -m "fix: add invoice status index"

# After testing and releasing the hotfix:
git switch main
git cherry-pick <hotfix-commit>

# If release/1.x is still supported:
git switch release/1.x
git cherry-pick <hotfix-commit>
~~~

This illustrates Git commands; replace branch names and commit placeholders with real project values. Before cherry-picking, check whether the target branch already has an equivalent change. If so, do not blindly apply the same DDL again.

After cherry-picking:

1. Confirm the migration file has identical content and path.
2. Confirm `id`/`author` did not change.
3. Confirm the target branch's master changelog loads the file exactly once.
4. Run `validate` and inspect planned SQL on a test database matching that branch.
5. Confirm corresponding application code was backported completely.
6. Confirm the changeset shows as recorded or pending appropriately for each database state.
7. Open a PR to review the target branch changes, referencing the original hotfix commit.

You do not always have to cherry-pick an entire commit if it bundles unrelated changes or target branches diverge. When splitting commits, ensure the migration file preserves identity and no required code is dropped.

## 9. Including the Hotfix in the Master Changelog Exactly Once

A changeset file sitting in the repository without being loaded by the master changelog will not be executed by Liquibase via that root changelog. Conversely, including the same file multiple times or via both explicit `include` and `includeAll` can load duplicate changesets.

Example master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2.x/2026/20261119-create-invoice-status-index.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2.x/2026/20261120-fix-invoice-query.yaml
      relativeToChangelogFile: true
~~~

When backporting, the target branch may have its own master changelog. Place the include at the right spot so migration order fits. Never add a second include if `includeAll` already loads that file.

**Changeset order matters.** A hotfix may depend on a column or table created by an earlier changeset. If backporting to an older branch lacking that dependency, adding a single include is not enough. You must also backport the prerequisite migration or design a hotfix compatible with that branch's schema.

Before merging, review the dependency graph:

~~~text
001-create-invoice
       |
       v
010-add-invoice-status
       |
       v
025-hotfix-invoice-status-index
~~~

If an older release branch lacks `010`, `025` cannot run safely. Choose a compatible path: backport the prerequisite, design a tailored migration that will not re-run on databases that already applied the hotfix, or omit that branch if safety cannot be guaranteed.

## 10. When the Target Branch Already Has an Equivalent Change

This is a tricky situation: `main` already contains a different changeset solving the same issue, yet the production hotfix was deployed under its own identifier.

Example:

- Production hotfix: id `20261119-create-invoice-status-index`, author `billing-team`, file path A.
- `main` already has changeset `030-add-invoice-index`, author `platform-team`, file path B, creating a similar index.

Never simply merge both and expect Liquibase to realize they are equivalent. With different identifiers, Liquibase treats them as two independent changesets and tries to create the index again.

Cross-check:

1. Do both changes share the exact same structure, schema, name, and attributes?
2. Which environments has the `main` changeset already deployed to?
3. Which hotfix identity has production recorded?
4. Could remaining environments be in different states?
5. Can one common identity be kept and the duplicate change removed before release?

The most traceable strategy is usually **unifying source history so one changeset identity represents the same change**, when compatible with deployed environments. If impossible, create a reconciliation plan per database state backed by full metadata checks and preconditions.

Never put a blanket `onFail: MARK_RAN` on `indexExists` to dodge duplicate errors. An index with the same name may differ in columns, uniqueness, predicates, or validity state. When marking an externally created object as already present, prove complete structural equivalence and record a controlled baseline decision.

## 11. Backporting Does Not Mean Editing Changeset Content per Branch

A hotfix may need different application code between `release/2.x` and `main` due to differing APIs or code layouts. However, if the same database may receive migrations across versions, keep migration identity consistent.

Distinguish:

- **Different application code:** may require adapters or version-specific calls.
- **Identical schema migration:** keep the exact changeset identity/content if the same change already deployed.
- **Genuinely different schema migration:** define intentionally separate changesets, control which branch loads which changeset, and avoid running both on the same database.
- **Different DBMS:** use `dbms`, contexts/labels, or reviewed branched changelogs; never mutate an executed changeset arbitrarily to adapt.

If an older branch cannot use the hotfix migration due to missing DBMS features or schema prerequisites, explicitly document that the branch needs a separate compatible migration. Whenever a database may upgrade across branches over time, ensure Liquibase history continues recognizing already-applied changes accurately.

## 12. Verifying Checksums and History After Backporting

After backporting, run `validate` and inspect history across environments in differing states:

~~~shell
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

On databases that already received the hotfix, the changeset with identical identity and checksum must be recognized as already ran. On databases that have not received it, the changeset must appear as pending when selected by the branch/changelog and filters.

Cross-check `DATABASECHANGELOG`:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted
FROM public.databasechangelog
WHERE id = '20261119-create-invoice-status-index'
  AND author = 'billing-team';
~~~

Interpret results per database:

| Database | Expected state |
|---|---|
| Production (already received hotfix) | Record exists with matching identity and checksum |
| Staging (not yet hotfixed) | Changeset pending; will apply on next release |
| Fresh test database | Changeset runs from scratch and creates the expected index |
| Older branch lacking prerequisite | Must not run until dependency is resolved |

If a checksum mismatch occurs, compare changeset contents, file/logical paths, and Liquibase versions. Never edit `MD5SUM` directly, run `clear-checksums` to erase traces, or add `validCheckSum` merely to silence an unexplained discrepancy.

**Matching checksums do not prove the actual schema is right.** If someone manually dropped the index in production after the hotfix, `DATABASECHANGELOG` still holds the record; inspect index metadata before concluding.

## 13. Testing Hotfixes on a Production-Compatible Database

Before deploying, test against the actual state of the target release branch:

- Build a database from the exact production release changelog.
- Apply migrations deployed up to that commit.
- Seed representative data and relevant workloads.
- Run the hotfix update; inspect planned SQL and logs.
- Verify schema/data postconditions.
- Test the hotfix application code against the post-migration schema.
- Test old-app compatibility if rolling deployments apply.
- Test rollback or forward-fix on a copy if risk warrants.

For PostgreSQL concurrent indexes, beyond verifying the index exists, verify `pg_index.indisvalid`, column definitions, and query plans if the hotfix targets performance. For constraint changes, verify existing data complies and applications handle violations properly.

**Never use an empty database as the sole test environment.** Hotfixes apply to production databases carrying accumulated data and history; test on a clone or a database built to match the corresponding release history.

## 14. Production Deployment and Release Recording

A hotfix release sequence:

1. Lock in the production commit/tag and hotfix branch.
2. Confirm databases/tenants within incident scope.
3. Run preflight checks: target, DBMS, `DATABASECHANGELOG`, checksums, schema, and data.
4. Review the changelog and planned SQL.
5. Verify backups/restore readiness or the forward-fix plan.
6. Approve the hotfix release.
7. Run Liquibase via one designated migration process.
8. Monitor `DATABASECHANGELOGLOCK`, logs, duration, and errors.
9. Run postflight schema/data/app smoke tests.
10. Record release artifact, commit, changeset identity, and results.
11. Mark the hotfix complete only after post-checks pass.

With multiple tenants or multiple databases, check status per unit. Never declare a release complete just because a single canary database succeeded.

You can apply a **Git tag** to the hotfix commit and a **Liquibase tag** to the accepted database state. Both tags serve different purposes; record the mapping among commit/artifact, Liquibase changeset, and environment. Never use a Liquibase tag to replace a Git tag or vice versa.

## 15. Backporting Changes Back to Main and Release Branches

Once the hotfix is verified, bring the change back to every active branch so the bug does not reappear in the next release.

A standard workflow:

1. List branches needing the hotfix: `main`, supported releases, maintenance branches.
2. Check whether each branch already has an equivalent change.
3. Cherry-pick the hotfix commit or open appropriate backport PRs.
4. Preserve the migration file, `id`, `author`, content, and logical path when representing the same changeset.
5. Resolve master changelog/include conflicts without altering migration identity.
6. Verify prerequisites and changeset order on each target branch.
7. Run `validate`, `status`, `update-sql`, and tests on matching databases.
8. Review application code and migrations together.
9. Merge after checks pass, linking back to the original hotfix and released version.
10. Audit branches post-merge to confirm no supported branch still lacks the fix.

Do not backport to end-of-life branches unless product policy requires it; explicitly record branch scope and decisions. If a branch cannot accept the hotfix due to divergent schemas, craft a dedicated plan instead of forcing a cherry-pick.

## 16. Synchronizing Branches in Safe Order

When multiple release branches exist, maintain a clear convention, for example:

~~~text
hotfix/2.4.1
   |
   +--> PR -> release/2.x
   |
   +--> backport -> main
   |
   +--> backport -> release/1.x (if still supported)
~~~

Some teams prefer another flow: merge hotfix into the release branch first, then merge the release branch forward into `main`. Either works as long as history stays intact and unreleased changes are not pulled backward.

Things to avoid:

- Cherry-picking the same commit repeatedly, creating confusing duplicates or conflicts.
- Merging all of latest `main` into a release branch just to grab one small hotfix.
- Hand-copying SQL into an unnecessary new changeset ID.
- Changing changelog paths during backporting without checking filename identity.
- Registering the same file via both `include` and `includeAll`.
- Changing include order so a migration runs before its prerequisite exists.
- Ignoring checksum mismatches by wiping metadata.

If a merge commit bundles unreleased features, cherry-pick the small hotfix commit or open a PR with only the backport scope. Focused commits simplify auditing and source rollbacks.

## 17. Rollback Hotfix or Create a Forward-Fix?

Not every flawed hotfix should trigger a database rollback. The choice depends on newly written data and application compatibility.

| Scenario | Potentially suitable approach |
|---|---|
| Hotfix only added an index that can be dropped safely | Roll back index or create corrected index if misdefined |
| Hotfix added a nullable column with no dependent code yet | Keep schema and roll back application |
| Hotfix performed a one-way data backfill | Usually needs forward-fix or restore; SQL rollback may not recover old values |
| Hotfix changed a constraint that new app code depends on | Check compatibility before rolling back schema |
| Non-transactional changeset failed partway | Reconcile objects and `DATABASECHANGELOG` before retrying |
| Hotfix caused data loss | Stop writers, evaluate backup/PITR and recovery procedures |

Liquibase rollback executes the changeset's reverse logic; it does not automatically recover deleted data or external side effects. A migration already backported to `main` but not yet deployed may stay in code; rolling back production does not mean deleting the migration from branches.

If a hotfix itself needs correction, prefer a **new forward-fix changeset**. Never modify a hotfix changeset already applied in production, as that creates checksum mismatches and divergent histories across environments.

## 18. Handling Backport Conflicts

Conflicts typically appear in three places:

1. **Master changelog:** two branches appended includes at the end of the file.
2. **Migration file:** two changes touched the same file content or file name.
3. **Application code:** the hotfix relies on an API or layout that changed on the target branch.

For master changelog conflicts, keep each include exactly once and order by dependencies. Never resolve a conflict by dropping the hotfix include just to finish the merge.

For migration conflicts, prioritize keeping already-deployed changesets untouched. If the target branch's change truly differs, create a separate migration with a new identity and assess whether databases that already received the hotfix will run through that branch. Never alter old recorded changeset contents.

For code conflicts, write an adapter or port hotfix logic to the older/newer API. Separate differing code from the changeset when the schema effect is identical; share migrations whenever possible.

After resolving any conflict, re-run `validate` and inspect SQL on a test database. A conflict-free Git merge can still leave changelog includes misordered or duplicated.

## 19. Coordinating with Contexts, Labels, and DBMS

A hotfix may target only PostgreSQL or a specific tenant/feature group. Use intentional filters:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-postgresql-invoice-index
      author: billing-team
      dbms: postgresql
      context: production
      changes:
        - createIndex:
            tableName: invoice
            indexName: idx_invoice_status
            columns:
              - column:
                  name: status
~~~

This example only illustrates filters; in practice, ensure the changeset is selected in every environment needing the hotfix. If staging does not use the `production` context, design an equivalent testing mechanism explicitly; never let filters cause a hotfix to run only in production without prior testing.

Contexts/labels select changesets—they do not check whether schema objects exist. If a hotfix depends on a DBMS version or capability, verify version and capability during preflight and test on that exact database engine.

When backporting to a branch targeting a different DBMS, never rewrite an already-executed changeset into different SQL. Separate DBMS-specific migrations and ensure each database selects only its matching deployment path.

## 20. Hotfix Runbook Template

A runbook can follow this structure:

~~~text
INCIDENT:
  incident_id:
  severity:
  affected_service:
  affected_tenants/environments:

SOURCE:
  production_release:
  production_commit:
  hotfix_branch:
  hotfix_commit:

DATABASE:
  dbms/version:
  database/schema:
  migration_identity:
  current_DATABASECHANGELOG_state:
  current_schema_state:

CHANGE:
  application_fix:
  changelog_file:
  changeset_id:
  author:
  preconditions:
  expected_postconditions:
  rollback_or_forward_fix:

VALIDATION:
  validate:
  update_sql_review:
  test_database_result:
  production_preflight:
  production_postflight:

RELEASE:
  deployment_job:
  start/end:
  result:
  evidence_links:

BACKPORT:
  main:
  active_release_branches:
  equivalent_change_check:
  cherry_pick_or_PR:
  validation_results:

DECISION:
  completed / blocked / follow_up
~~~

This is an operational record template, not a mandatory file in the repository. Never put passwords, tokens, personal data, or secret-bearing connection URLs into a runbook.

## 21. CI/CD Integration for Hotfixes and Backports

A well-structured pipeline can link two flows:

~~~text
Hotfix PR
   |
   v
Validate + unit/integration tests
   |
   v
Build immutable artifact
   |
   v
Test migration on release-compatible DB
   |
   v
Review update-sql + approval
   |
   v
Deploy hotfix release
   |
   v
Postflight + record release
   |
   v
Backport PRs to main/active release branches
   |
   v
Validate each target branch + DB compatibility tests
   |
   v
Merge and preserve changeset identity
~~~

Critical gates:

- Build and deploy only from reviewed commits.
- Changelog artifact must match the hotfix code.
- `validate` and `update-sql` use the exact DBMS, version, and filters.
- Test database must represent the affected release's state.
- Production updates run via one designated job/owner.
- Post-update checks inspect `DATABASECHANGELOG`, schema, data, and apps.
- Backports re-run validation on every target branch.
- Release reports link the hotfix commit to all backport PRs.

If Spring Boot runs Liquibase automatically at startup, clarify whether the application owns migrations or a dedicated CI/CD job does. Avoid letting a pipeline job and multiple app replicas uncoordinatedly run hotfix migrations concurrently. `DATABASECHANGELOGLOCK` synchronizes Liquibase processes sharing one metadata database, yet does not replace pipeline-level release locking.

## 22. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Hotfix ran in production, missing on `main` | Forgot to backport commit/changelog | Open a backport PR immediately after release |
| `main` re-runs DDL on production | Changeset recreated with different id/author/path | Preserve identity or perform controlled reconciliation |
| Checksum mismatch after cherry-pick | Changeset content edited or path shifted | Compare commits, restore deployed content, avoid blind `clear-checksums` |
| Changeset does not run on target branch | Master missing include or excluded by filter | Check root changelog, contexts/labels, and `update-sql` |
| Migration runs before prerequisite | Wrong include/backport order | Add dependency or design compatible migration |
| Index exists but is unusable | `CREATE INDEX CONCURRENTLY` failed leaving invalid index | Inspect PostgreSQL metadata before retrying |
| Some tenants hotfixed, others not | Partial rollout | Track per-tenant state and reconcile before retrying |
| Rollback loses newly written data | Data migration impact overlooked | Use forward-fix or planned restore |
| Two pipelines migrate concurrently | Uncoordinated deployments | Enforce one migration owner; monitor `DATABASECHANGELOGLOCK` |
| Hotfix merged but code lacks dependency | Backported only migration or only code | Review code and schema together on target branch |

## 23. Hotfix and Backport Completion Checklist

**Before the hotfix:**

- [ ] Identified the exact production release, commit, and base branch.
- [ ] Checked `DATABASECHANGELOG` and actual schema of every affected database/tenant.
- [ ] Categorized changes: code, schema, data, config, and operations.
- [ ] Created a new changeset; never edited deployed migrations.
- [ ] Established stable `id`/author/file path/logical path.
- [ ] Included preconditions, postconditions, and rollback/forward-fix.
- [ ] Tested on a database matching production state.

**During deployment:**

- [ ] Reviewed `update-sql` and target identity.
- [ ] Verified privileges, locking, backup/restore readiness, and maintenance window.
- [ ] Executed via one designated Liquibase process.
- [ ] Monitored logs, `DATABASECHANGELOGLOCK`, and partial-failure errors.
- [ ] Postflight verified changesets, checksums, schema, data, and application health.

**After deployment:**

- [ ] Recorded release commit, Liquibase changeset identity, and outcome.
- [ ] Backported commits/PRs to `main` and all supported release branches.
- [ ] Preserved identical content, `id`, `author`, and path/logical path for the shared migration.
- [ ] Verified exact single inclusion and proper dependency order.
- [ ] Checked whether target branches already held equivalent changes.
- [ ] Ran `validate`, `update-sql`, and migration tests on each branch.
- [ ] Avoided duplicate changesets or checksum edits to bypass history.
- [ ] Documented branches intentionally excluded from backporting and why.

With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, a hotfix is complete only once the change is verified on the affected environment and backported to all active branches. Git manages commits and branches; Liquibase manages changeset identity, checksums, and per-database history. Keeping deployed migrations immutable, preserving `id`/`author`/path when backporting the same change, verifying includes/dependencies, and confirming per-environment state ensures an emergency fix does not turn into a recurring deployment failure in the next release.
