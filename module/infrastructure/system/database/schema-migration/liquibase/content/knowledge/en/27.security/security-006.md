# Controlling Changelog Edit Permissions and Production Approvals

A Liquibase changelog is source code capable of altering database structure and data. Anyone with permission to modify changelogs can insert arbitrary SQL, change migration ordering, bypass preconditions, delete data, or distort deployment history. Anyone authorized to run production migrations can execute those changes using the pipeline's DDL/DML privileges. Consequently, migration security must simultaneously govern **who can edit changelogs, who can review them, who can approve deployments, and which identity is permitted to execute against the production database**.

This lesson belongs to the **Security** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's scope is mastering how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson focuses on repository access control, protecting branches and changelog files, separation of duties between authors and approvers, binding production approvals to verified artifacts, protecting database credentials, and retaining audit trails. Liquibase tracks changesets and coordinates migrations; human permissions and deployment approvals must be enforced by the source control platform, CI/CD, secret manager, and DBMS.

After completing this lesson, you will be able to:

1. Identify security risks arising from changelog edit permissions and migration execution privileges.
2. Design repository permissions, branch protection, and `CODEOWNERS` for sensitive files.
3. Apply the principles of least privilege and separation of duties.
4. Establish a review process for SQL, preconditions, rollbacks, and destructive changes.
5. Configure production approvals bound to the exact artifact, environment, and check results.
6. Protect migration credentials, secrets, and DDL privileges on the DBMS.
7. Retain audit trails, manage emergency exceptions, and harden CI/CD.

## 1. Why Are Changelog Edit Permissions Sensitive?

A changeset can create, alter, or drop tables/columns/indexes/constraints; update or delete data; create views, functions, procedures, and triggers; modify privileges and owners; or run arbitrary SQL via `sql`, `sqlFile`, or formatted SQL.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "SEC-101-remove-expired-records"
      author: "platform-team"
      changes:
        - sql:
            sql: |
              DELETE FROM app.session
              WHERE expires_at < CURRENT_TIMESTAMP;
~~~

The SQL may be valid and useful, yet if an editor omits the `WHERE` clause, the effect becomes wiping out the entire table. A tiny change in a changelog can severely impact production data and operations.

Therefore, write access to the changelog directory must be treated as permission to propose database changes. Anyone authorized to merge into a deployment branch can indirectly authorize the pipeline to execute SQL in environments holding critical data.

### 1.1. Assets to Protect

| Asset | Risk |
|---|---|
| Changelogs and SQL files | Injecting dangerous DDL/DML, bypassing checks |
| Root/master changelog | Including unreviewed migrations or altering ordering |
| Build/deployment pipelines | Executing a different artifact than the one approved |
| Production credentials | Unauthorized database access or command execution |
| `DATABASECHANGELOG` | Corrupting historical evidence if edited directly |
| `DATABASECHANGELOGLOCK` | Interfering with migration coordination |
| Release artifacts | Tampering with content after review |
| Approval/audit records | Losing traceability of actors and decisions |

### 1.2. Three Distinct Permissions to Separate

1. **Edit permission:** creating or modifying changelogs in the repository.
2. **Approval permission:** confirming changes and authorizing release.
3. **Execution permission:** the pipeline or authorized identity running migrations on the database.

A developer can open a pull request but should not self-approve their own changes. A release manager can approve production without needing permission to edit SQL. A pipeline may hold DDL privileges on the database, yet users must not invoke the pipeline with arbitrary parameters.

## 2. Control Model from Source Code to Production

~~~mermaid
flowchart TD
    A[Developer creates changeset] --> B[Pull request]
    B --> C[Static checks and Liquibase validation]
    C --> D[Review by code owner and DB owner]
    D --> E[Merge into protected branch]
    E --> F[Build immutable artifact]
    F --> G[Integration tests and SQL review]
    G --> H[Production approval]
    H --> I[Pipeline runs Liquibase]
    I --> J[Verify schema, history, and audit]
~~~

Each step requires a corresponding identity, permission, and piece of evidence. A reviewed pull request does not mean the pipeline is free to deploy any subsequent commit. Production approval must bind to a specific artifact that passed verification.

Design principles:

- Grant permissions based on role and job need.
- Default to zero production write access.
- Separate the change author from the approver when risk warrants it.
- Release only verified artifacts.
- Never allow users to supply arbitrary production URLs or credentials to pipelines.
- Every production action has an audit trail.
- Emergency exceptions have a defined scope, expiration, and accountable owner.
- Permissions are reviewed periodically and revoked when no longer needed.

## 3. Repository Permissions Following Least Privilege

Repositories storing changelogs need clear role separation.

| Role | Appropriate Permissions |
|---|---|
| Developer | Read repository, create branches and pull requests |
| Database developer | Propose changesets within domain scope |
| Domain/database owner | Review schema and data impact |
| Security reviewer | Review permissions, credentials, pipelines, or sensitive SQL |
| Maintainer | Merge once protection rules are satisfied |
| Release manager | Coordinate releases and production approvals |
| CI service identity | Read source, build, and publish artifacts |
| Deployment identity | Execute migrations for authorized environments |

Smaller teams may combine roles, yet must define when independent review is mandatory and who can bypass rules.

### 3.1. Separating Read and Write Access

Most team members may need to read changelogs. However, not everyone needs push access to the main branch or permission to edit production pipelines.

- Grant repository read access as needed.
- Minimize write/admin permissions.
- Restrict who can edit branch protection rules and `CODEOWNERS`.
- Restrict who can edit secrets and production environments.
- Never share a single account across multiple developers.
- Revoke access upon team transfers or offboarding.

Repository admin rights are especially sensitive because they allow altering review policies and branch protections. Limit the number of admins and enable audit logging for administrative actions.

## 4. Protecting the Root Changelog and All Included Files

Sensitive paths typically include:

- The root changelog such as `db.changelog-master.yaml`.
- Directories holding production changesets.
- SQL files referenced via `sqlFile`.
- Baseline changelogs and historical migrations.
- Build configuration files or Liquibase runner scripts.
- Pipeline workflows and deployment definitions.
- Configurations for contexts, labels, schemas, and datasources.

Use `CODEOWNERS` or an equivalent mechanism to require owner reviews.

Example:

~~~text
/db/changelog/                 @database-platform
/db/changelog/baseline/        @database-platform @data-architecture
/db/changelog/releases/        @database-platform
/db/changelog/sql/             @database-platform @db-security
/.github/workflows/            @platform-engineering
/deploy/                       @release-engineering
~~~

Syntax and enforcement depend on the source control platform. Verify that rules actually enforce required reviews; merely adding a `CODEOWNERS` file without enabling required code-owner reviews provides no control.

### 4.1. Protecting Indirectly Loaded Dependencies

A root changelog may include another YAML file, which in turn references an external SQL file:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/11/release.yaml
      relativeToChangelogFile: true
~~~

That release file can reference SQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "DB-201-create-report"
      author: "reporting-team"
      changes:
        - sqlFile:
            path: ../sql/create_report.sql
            relativeToChangelogFile: true
~~~

Protect the release file, referenced SQL, and helper scripts alike. CI should resolve the dependency graph so reviewers can inspect the full executable content.

### 4.2. Protecting Builds and Pipelines

A pull request might leave changelogs untouched while editing a workflow to skip approvals, swap database URLs, or invoke a different script. Therefore, review requirements must cover CI/CD workflows, Liquibase invocation scripts, dependency/plugin versions, runner images, datasource config, secret handling, and environment selection rules.

Pipeline changes can neutralize every changelog control if not reviewed at the appropriate level.

## 5. Branch Protection and Pull Request Policies

Deployment branches like `main` or release branches should be protected by appropriate policies:

- Disallow direct pushes; accept changes only through pull requests.
- Require one or more approvals.
- Require code owner reviews for changelogs and pipelines.
- Require defined CI checks to pass.
- Require branches to be up to date with the base branch before merging.
- Dismiss stale approvals when new commits alter reviewed content.
- Restrict force pushes and deletion of protected branches.
- Restrict rule bypasses, even for administrators.
- Retain audit logs of policy modifications.

Exact option names differ across GitHub, GitLab, Bitbucket, and internal systems. Verify behavior using a test pull request rather than trusting UI checkboxes alone.

### 5.1. Approvals Must Apply to the Final Version

A reviewer may approve a pull request, and then the developer pushes another commit containing new SQL. If old approvals remain valid, unreviewed content could be merged.

Enable dismissing stale approvals or requiring re-review upon new commits. For high-risk database changes, approvals must attach to the final diff.

### 5.2. Authors Cannot Satisfy Independent Approval Requirements

Depending on platform policy, exclude the author from valid approval counts or require at least one independent approval. One person should not author a change, self-approve it, and bypass production deployment checks without a documented exception.

## 6. `CODEOWNERS` and Review Responsibilities

`CODEOWNERS` routes reviews to people accountable for files. It does not automatically evaluate whether SQL is safe.

Example:

~~~text
/db/changelog/releases/orders/       @orders-db-owners
/db/changelog/releases/billing/      @billing-db-owners
/db/changelog/releases/security/     @database-security
/db/changelog/baseline/              @database-platform
~~~

Avoid overly broad ownership rules that force every pull request through one central group, creating bottlenecks and turning reviews into rubber-stamping. Owners should understand the domain and hold authority to reject unsuitable changes.

### 6.1. Risk-Based Review Requirements

| Change | Required Reviewers |
|---|---|
| Adding a nullable column | Domain/database owner |
| Adding `NOT NULL` or unique constraints | Database owner and data owner |
| `DROP TABLE`/`COLUMN` or broad `DELETE` | Database owner, domain owner, and release owner |
| Changing privileges/roles/grants | Security or database security owner |
| Running custom SQL | Reviewers with DBMS and domain expertise |
| Modifying root changelog/baseline | Database platform owner |
| Modifying workflows or secret handling | Platform/security owner |
| Modifying production deployment gates | Release/platform owner |

This is a sample matrix; organizations must define exact rules matching impact severity and compliance requirements.

## 7. Separation of Duties

**Separation of duties** reduces the risk of one individual authoring, approving, and executing sensitive changes without independent verification.

| Activity | Role | Evidence |
|---|---|---|
| Author changeset | Developer/database engineer | Pull request |
| Review SQL/schema | Database/domain owner | Review approval |
| Security review | Security reviewer when needed | Security approval |
| Merge | Maintainer | Merge record |
| Build artifact | CI identity | Artifact digest |
| Production approval | Release approver | Environment approval |
| Execute migration | Deployment identity | Job logs and DB history |
| Post-deployment verification | Operator/monitoring | Verification record |

Small teams may share duties, yet should preserve at least one independent checkpoint for high-impact production changes.

### 7.1. PR Approval and Production Approval Are Different

- PR approval confirms source content is acceptable to merge.
- Production approval authorizes a specific artifact to deploy to a specific environment at a specific time.

Do not substitute one combined approval for both when processes require separate release controls. A PR may be merged yet not authorized for production rollout.

## 8. Reviewing SQL Like High-Privilege Code

SQL in changelogs must be reviewed for syntax, data semantics, and operational impact.

Questions to ask:

- Is there DDL/DML exceeding the ticket's scope?
- Are there broad `DROP`, `TRUNCATE`, `DELETE`, or `UPDATE` statements?
- Are `WHERE` predicates accurate and sufficiently narrow?
- Is there risk of data loss or truncation?
- Are permissions or owners modified?
- Could functions/triggers introduce unexpected side effects?
- Are there DBMS-specific or version-specific operations?
- Could transactions or locks run for too long?
- Can it be rolled back safely?
- Is a backup, snapshot, or forward fix required?

Example needing careful review:

~~~sql
DELETE FROM app.customer;
~~~

This statement deletes every row. If the intent was only clearing test data, the changeset must never enter the production root changelog. Static policies can flag dangerous keywords, but final judgment requires reviewing semantics and target environment.

### 8.1. Custom SQL Must Be Reviewed Together with Its Execution Files

Changes using `sql`, `sqlFile`, formatted SQL, stored procedures, or custom changes can execute extensive logic. Never review only the YAML wrapper while ignoring the SQL file.

CI should resolve dependent files, surface them in pull requests, and ensure reviewers see all content being deployed.

### 8.2. Preconditions Are Not an Authorization Mechanism

Preconditions inspect database state before a changeset runs. They do not verify whether the author is allowed to alter a table, and they do not replace approvals.

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      schemaName: app
      tableName: orders
~~~

This condition only confirms the table exists according to Liquibase's inspection capability. A changelog author could still introduce a risky changeset if reviews fail to block it.

## 9. Reviewing Rollbacks and Destructive Changes

Rollbacks must be reviewed as independent risky changes. A `DROP COLUMN` rollback can discard data written after the update; automatic rollback generation might fail to restore prior object definitions.

During review, determine:

- Is rollback supported?
- Does it cause data loss?
- Does it restore the previous state or merely drop the new object?
- Does it depend on other changesets?
- Is it compatible with the target DBMS?
- Is a forward fix needed instead of a rollback?
- Have backup/restore or snapshots been tested?

For destructive changes, require independent approval and stronger test evidence. Never assume safety merely because Liquibase can auto-generate a rollback.

### 9.1. Documenting the Rollback Plan in Pull Requests

~~~text
Migration:
  Add column app.orders.status and backfill from legacy_state.

Impact:
  Reads/writes the new column; retains the old column.

Rollback:
  Safe only before the application writes new status data.
  After cutover, prefer a forward fix or restoring saved data.

Testing:
  Fresh install, upgrade from prior release, data assertions,
  rollback on a disposable database, and lock duration checks.
~~~

This description helps reviewers evaluate business risk rather than merely glancing at changeset syntax.

## 10. Protecting Deployed Changesets and Checksums

Changesets already applied to shared environments should be treated as immutable. Editing content post-deployment causes checksum mismatches or leads to diverging results between fresh and existing databases.

Required controls:

- CI detects edits to previously released migration files per policy.
- Reviewers inspect deployment history before accepting changes to old files.
- Create new changesets for subsequent changes.
- Retain old release artifacts for comparison.
- Investigate checksum mismatches rather than clearing them automatically.
- Never allow pipelines to run `clear-checksums` automatically to bypass errors.

### 10.1. Checksums Are Not Security Signatures

Liquibase checksums detect when changeset content differs from what was recorded under Liquibase's rules. They do not prove a trusted author, replace artifact signatures, or stop someone who holds write access to both changelogs and database metadata.

To protect provenance:

- Use repository access controls and reviews.
- Preserve commit/tag/release metadata.
- Sign commits or artifacts where organizational policy dictates.
- Tie deployments to artifact digests.
- Protect `DATABASECHANGELOG` via DBMS permissions.
- Store audit logs in an appropriate independent system.

## 11. Protecting Root Changelogs, `include`, and `includeAll`

The root changelog determines which files are loaded and in what order migrations execute. Anyone editing the root file can insert unreviewed SQL files, drop includes, or reorder execution.

Controls:

1. Protect the root changelog with code owners.
2. Review every change to `include`/`includeAll`.
3. CI validates paths and dependencies.
4. Restrict `includeAll` directories strictly to managed artifacts.
5. Keep experimental files or ad-hoc scripts out of loaded directories.
6. Inspect the recursive include graph.
7. Review `update-sql` and the selected changeset list prior to release.

### 11.1. Risks of `includeAll`

`includeAll` is convenient, yet its loading scope expands whenever new files are added to the directory. If directory write access is overly broad, unexpected files can become executed migrations without modifying the root changelog.

Restrict write access, enforce naming conventions, verify file lists in CI, and review every new file.

## 12. Disallow Arbitrary Selection of Production Changelogs

Production pipelines should execute the root changelog built and released alongside the artifact. Operators should not enter arbitrary file paths or changelog URLs.

If the pipeline supports parameterization:

- Allowlist valid root changelogs.
- Reject arbitrary paths from untrusted users.
- Disallow URLs outside approved artifact sources.
- Verify artifact signatures/digests if used by the organization.
- Log the root changelog, version, and commit.
- Confirm target environment via protected configuration.

Parameter tampering can cause a pipeline to run a different set of migrations even after a pull request was approved.

## 13. Binding Production Approvals to Specific Artifacts

A production approval must clearly specify:

- Which artifact/version is being deployed.
- Which digest or commit corresponds to it.
- Target database/environment.
- Pending changesets to be executed.
- Reviewed preview SQL.
- Approver identity.
- Timestamp and deployment window.
- Rollback/forward recovery plan.
- Post-deployment verification outcomes.

Never approve generic labels like "deploy latest" when content can change after approval. Whenever the artifact changes, prior approvals must expire or be re-evaluated.

### 13.1. Promoting the Same Artifact Across Environments

A sound workflow builds an artifact once and promotes that exact artifact across dev, staging, and production, rather than rebuilding per environment from source that may have changed.

~~~text
Commit C
  -> Build artifact A (digest D)
  -> Test A on integration
  -> Approve A for staging
  -> Test A on staging
  -> Approve the exact same A for production
  -> Deploy A with production configuration
~~~

Connection/secret configuration varies per environment, while the released changelog content remains identical. This minimizes the risk of production executing a different artifact than what was tested.

### 13.2. Approvals Must Bind to the Target

The same artifact may be approved for staging while not yet authorized for production. Approvals must bind to a specific environment/resource, not merely to an artifact.

## 14. Approval Gates in CI/CD

CI/CD platforms commonly provide protected environments, required reviewers, deployment approvals, or manual gates. Specifics depend on the product.

A production gate should require:

- Deployment jobs run only after quality checks pass.
- Protected environment enforcement.
- Reviewers belong to an authorized group.
- Deployment creators cannot self-approve when policy requires independence.
- Approval binds to the exact artifact and target.
- Timeouts/expirations exist, and approvals invalidate if the artifact changes.
- Every approve/reject/bypass event is audited.
- Only the deployment identity can access production secrets.

### 14.1. Approval Is Not Entering Database Passwords

Reviewers confirm changes through the CI/CD system. Never send production passwords over chat, pull requests, or comments. The pipeline fetches secrets from a secret store once the gate authorizes the job to run.

### 14.2. Approvals Do Not Replace Testing

Clicking Approve cannot substitute for `validate`, integration tests, data assertions, and SQL reviews. Approval is an accountability decision based on existing evidence.

## 15. Least Privilege for Database Migration Accounts

Liquibase needs enough permissions to execute changesets. Never grant superuser/DBA across every environment by default.

Permission design:

- Migration account separate from the application runtime account.
- Permissions scoped solely to the managed database/schema/objects.
- Grant `CREATE`/`ALTER`/`DROP` only when migrations genuinely require them.
- Write permissions on `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Sequence, routine, or grant permissions aligned with changesets.
- No server-wide administrative privileges unless required.
- Separate read-only permissions for inspection/diff from DDL permissions for `update`.
- Review and revoke temporary permissions post-migration if policy requires.

### 15.1. Never Use the Application User to Run Migrations

Runtime applications typically need only `SELECT`/`INSERT`/`UPDATE`/`DELETE` for business functions. If the application holds credentials with `CREATE`/`DROP` rights, an application-layer vulnerability can lead to schema tampering.

Use a separate migration user in the deployment job. Never embed DDL credentials in application images or committed config files.

### 15.2. Checking Effective Permissions

A user that appears to lack direct `DROP` rights may still inherit them through role memberships or schema ownership. Check effective permissions, role inheritance, default privileges, and object ownership according to the DBMS.

Least privilege depends on the connection's actual effective rights, not just its direct `GRANT` list.

## 16. Managing Secrets and Production Connections

Database URLs, usernames, passwords, certificates, private keys, and tokens must never be committed to changelogs or repositories.

Best practices:

- Retrieve secrets from a secret manager or protected CI variables.
- Scope secret read permissions by environment and job identity.
- Use separate secrets per environment.
- Rotate credentials per policy.
- Avoid printing sensitive connection properties in logs.
- Avoid passing passwords as command-line arguments exposed via process lists/history.
- Never place secrets into artifacts or test reports.
- Use TLS and verify certificates when connecting over the network.

Illustrative configuration example:

~~~properties
url=DB_MIGRATION_URL
username=DB_MIGRATION_USER
password=DB_MIGRATION_PASSWORD
changelogFile=db/changelog/db.changelog-master.yaml
~~~

The values above are placeholder names, not credentials. Injection must follow your secret manager and runtime pipeline design. Never create properties files with real passwords and commit them to the repository.

### 16.1. Separating Secrets by Environment

Staging credentials should not have access to production. Production credentials must never be issued to pull requests from forks or jobs running untrusted code.

PR tests should use ephemeral databases with single-use credentials. Production secrets should only be supplied once a job enters a protected environment and obtains approval.

## 17. Controlling Contexts, Labels, and Runtime Parameters

Contexts/labels can change the set of changesets Liquibase selects. Wrong filters can skip mandatory migrations or trigger changesets intended only for another environment.

Controls needed:

- Who can edit contexts/labels in changelogs.
- Who can modify production job filters.
- Which filters are permitted per environment.
- Default values and behavior when parameters are omitted.
- Whether unlabeled/context-free changesets are selected.
- `status` and `update-sql` results under production configuration.
- Logging exact filters used in every deployment.

Do not allow operators to supply arbitrary contexts to skip changesets or activate experimental migrations. Use allowlists and reviewed configurations.

## 18. Restricting Dangerous Liquibase Commands in Production

Certain commands require special controls:

| Command/Operation Group | Risk |
|---|---|
| `update` | Executes pending changesets |
| `rollback` / `rollback-count` | Can delete or revert data/schemas |
| `changelog-sync` | Marks changesets as executed without running changes |
| `mark-next-changeset-ran` | Alters history via marking |
| `clear-checksums` | Modifies checksum metadata |
| `drop-all` | Drops objects within the database/schema scope |
| `tag` | Sets history markers affecting rollback workflows |
| `diff-changelog` | Generates change artifacts requiring careful review |

Not every command must be banned from production; some operations may be needed in controlled procedures. However, developers or PR jobs must not be allowed to run destructive or history-altering commands arbitrarily on production.

### 18.1. Never Manually Edit `DATABASECHANGELOG`

Editing or deleting rows in `DATABASECHANGELOG` can mislead Liquibase about deployed state. Never run manual SQL to turn a pipeline green or ignore a checksum mismatch.

When metadata recovery is needed, require an incident record, an approver, a plan to reconcile against actual schema state, and a test run on a copy first.

## 19. Protecting `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`

Both metadata tables play critical roles:

- `DATABASECHANGELOG` stores changeset identity, checksums, timestamps, and status.
- `DATABASECHANGELOGLOCK` coordinates Liquibase processes targeting the same metadata database.

Protect them with DBMS privileges:

- Application runtime does not need history modification rights without an explicit requirement.
- Developers must not use production accounts to update metadata manually.
- Only the migration identity writes metadata during normal operations.
- Audit modifications to metadata tables.
- Maintain appropriate backups and retention.
- Never release locks manually without verifying active processes first.

### 19.1. Locks Are Not Approval Gates

`DATABASECHANGELOGLOCK` only serializes Liquibase processes. It does not verify whether the runner holds production approval, check whether changeset contents were reviewed, or stop DBAs from running DDL outside Liquibase.

Approvals must be enforced in CI/CD, and database privileges must be restricted independently.

## 20. Audit Trails and Traceability

A production deployment must answer:

- Who authored the change?
- Who reviewed the SQL and schema?
- Who approved production?
- Which artifact was deployed?
- Which root changelog and changesets ran?
- Which database was affected?
- When did the job start/finish?
- What were the outcomes and any errors?
- Were there any manual actions or exceptions?

Evidence sources:

| Source | Information |
|---|---|
| Git/SCM audit | Commits, pull requests, authors, reviewers, merges |
| CI/CD audit | Builds, artifact digests, environment approvals, job logs |
| Secret manager audit | Identities accessing secrets and timestamps |
| Liquibase logs | Evaluated/executed changesets and outcomes |
| `DATABASECHANGELOG` | Changeset history inside the database |
| DBMS audit | DDL/DML or privilege changes per DBMS capabilities |
| Incident/change records | Exceptions, emergency approvals, and recovery actions |

Do not rely on a single source. `DATABASECHANGELOG` is not an immutable audit log of all actions; rollbacks can remove or alter history rows. Store deployment logs in an independent system with restricted modification rights.

### 20.1. Synchronizing Timestamps and Identifiers

To correlate across systems:

- Synchronize clocks per organizational standards.
- Record pipeline run IDs and artifact digests.
- Record database/environment identifiers.
- Link deployment records to commits/tags.
- Avoid shared accounts that obscure individual accountability.
- Protect logs from unauthorized editing or deletion.

## 21. Protecting Pipelines from Unauthorized Modifications

Pipelines running migrations sit inside the trust boundary. Control:

- Who can edit workflows and deployment scripts.
- Who can create or modify environment secrets.
- Who can change runners/images/tool versions.
- Who can select branches, tags, or artifacts.
- Who can retry or rerun production jobs.
- Who can bypass approvals.
- Which networks and databases jobs can access.
- Which registries artifacts are pulled from.

### 21.1. Never Run Untrusted Pull Request Code with Production Secrets

Pull requests from forks or unreviewed branches can contain malicious build scripts. Never provide production secrets to jobs executing that code.

PR checks should use scoped test credentials and test databases only. Production deployment jobs run post-merge, pulling released artifacts and entering protected environments per policy.

### 21.2. Pin Dependencies and Tools

Liquibase versions, JDBC drivers, plugins, and pipeline runner images can affect generated or executed SQL. You should:

- Lock versions in builds.
- Manage dependency upgrades through pull requests.
- Verify artifact origin and integrity.
- Never fetch scripts from arbitrary URLs inside production jobs.
- Record tool versions in deployment records.

## 22. Pre-Production Verification with Concrete Evidence

Prior to approval, pipelines should provide:

1. Artifact digest and commit.
2. Liquibase version, DBMS/version, and driver.
3. Verified target database/environment.
4. `validate` result.
5. `status` and list of pending changesets.
6. `update-sql` preview.
7. Review of destructive DDL/DML or custom SQL.
8. Integration tests on the target DBMS.
9. Data assertions and rollback/forward recovery plan.
10. Expected duration, lock/risk profile, and deployment window.

Reviewers must inspect the exact content that will run. If runtime configuration changes after preview generation, regenerate corresponding evidence.

### 22.1. Previews Provide No Absolute Guarantee

`update-sql` shows planned SQL, yet actual execution still depends on database state, privileges, data, DBMS behavior, and concurrency at runtime. Approvals must rely on testing and risk understanding, not preview SQL files alone.

## 23. Reference Production Deployment Workflow

~~~text
1. Merge pull request into protected release branch.
2. Build artifact from the merged commit.
3. Compute and record artifact digest.
4. Run integration/upgrade tests on a representative DBMS.
5. Generate status and update-sql using target configuration.
6. Review results and rollback/forward plan.
7. Create deployment request for the exact production environment.
8. Required approver confirms artifact, target, and window.
9. Protected deployment job fetches secrets via authorized identity.
10. Run Liquibase with locked root changelog.
11. Verify schema, DATABASECHANGELOG, and application.
12. Store audit evidence and deployment outcomes.
~~~

Disallow swapping the artifact or root changelog after approval without re-running gates. If a deployment is retried, inspect database state before re-executing.

## 24. Post-Production Deployment Verification

Once the job finishes, verify:

- Expected changesets are recorded.
- No out-of-scope changesets ran.
- Actual schema matches the contract.
- Data migration assertions pass.
- Application reads/writes succeed.
- No lock errors or stalled migrations remain.
- No signs of partial DDL exist.
- Deployment logs are persisted.

Example history query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Adjust schema and metadata table names per configuration. Do not check history alone; verify catalog objects and application behavior too.

## 25. Emergency Procedures and Break-Glass Access

Production incidents may require database fixes outside normal deployment schedules. A controlled **break-glass** procedure is needed for timely response.

The procedure should define:

- Trigger conditions and incident severity thresholds.
- Authorized requestors and approvers.
- Temporary accounts, minimal privileges, and expiration windows.
- Target database/schema/object scope.
- Snapshots/backups or appropriate recovery options.
- Session and statement logging.
- Notifications to owners/on-call responders.
- Credential revocation afterward.
- Follow-up changesets/audit records reflecting post-incident state.
- Post-incident review and process updates.

### 25.1. Prevent Emergency Fixes from Becoming Long-Term Drift

If a DBA must patch production directly, record the DDL/DML and bring that state into changelogs through a reviewed workflow. Before adding changesets, inspect schema/history to avoid re-running already-applied operations.

Do not run `changelog-sync` merely to mask manual edits without reconciling state and scope first. Absorbing changes requires an explicit choice: baseline correction, forward migration, or reconciliation.

## 26. Responding When a Malicious or Unauthorized Changelog Is Detected

If an unauthorized changeset or tampering is discovered:

1. Halt affected pipelines and lock deployments per incident procedures.
2. Preserve commits, PRs, artifacts, job logs, and audit evidence.
3. Determine where the artifact was built or deployed across environments.
4. Inspect database history alongside actual schema and data.
5. Identify credentials or service identities potentially exposed.
6. Revoke/rotate credentials as needed.
7. Classify DDL/DML and data impact.
8. Plan containment, restore, or forward fix.
9. Restore branch protection/approval policies.
10. Review repository, CI/CD, and database permissions.
11. Document the incident and check other environments.

Never delete commits or logs to "clean up" history. Preserve evidence for investigations and audit obligations.

## 27. Security Anti-Patterns to Avoid

| Anti-Pattern | Risk | Alternative Control |
|---|---|---|
| Every developer has repo admin | Can bypass reviews | Restrict admins and write access |
| Pushing directly to `main` | Bypasses PR checks | Protected branches |
| Author self-approves | Lacks independent verification | Require reviewer other than author |
| Protecting only root changelog | Included SQL can still be edited | Protect full dependency graph |
| Running latest from mutable branch | Artifact can change post-review | Build and promote immutable artifacts |
| Pipeline accepts arbitrary URLs | Could target wrong database | Target allowlists and protected configs |
| Using runtime DB user for Liquibase | App holds DDL privileges | Dedicated migration identity |
| Using DBA credentials in PR CI | Untrusted code reaches production | Issue secrets only to protected deployments |
| Storing passwords in properties | Exposed in Git/logs | Secret manager |
| Auto-running `clear-checksums` | Masks history tampering | Investigate checksums and new changesets |
| Manually editing `DATABASECHANGELOG` | History loses trustworthiness | Approved reconciliation |
| One shared approval across environments | Lacks target control | Environment-specific approvals |
| Unaudited gate bypasses | Zero accountability | Time-bound, logged break-glass |
| Deploying after only viewing `update-sql` | Misses data/runtime checks | Integration tests and assertions |

## 28. Control Matrix by Stage

| Stage | Controls | Owner |
|---|---|---|
| Authoring | Branch permissions, dedicated changeset files, zero secrets | Developer |
| Pull request | Code owner review, static checks, `validate` | Maintainer/database owner |
| SQL review | Evaluate DDL/DML, data loss, rollbacks, and dependencies | DB/domain owner |
| Merge | Protected branch, independent approvals, required checks | Repository maintainer |
| Build | Artifact digest, tool versions, source provenance | CI identity |
| Pre-production | Integration/upgrade tests, preview SQL, target validation | Release engineering |
| Production approval | Authorized reviewer, specific artifact/target | Release approver |
| Deployment | Protected secrets, least-privilege migration identity | Deployment platform |
| Verification | Schema/history/data assertions, audit records | Database operator |
| Exception | Break-glass, expiry, post-review, and revocation | Incident commander/database owner |

## 29. Example `CODEOWNERS` and Review Policy

~~~text
/db/changelog/                  @database-platform
/db/changelog/releases/orders/  @orders-db-owners
/db/changelog/releases/billing/ @billing-db-owners
/db/changelog/sql/              @database-platform @db-security
/.github/workflows/             @platform-engineering
/deploy/production/             @release-engineering @security-team
~~~

Accompanying policy:

- Every change under `db/changelog` requires approval from the corresponding owner.
- Broad `DROP`/`DELETE` changes require an additional domain owner.
- Privilege or pipeline changes require security/platform review.
- Already-released changesets cannot be edited without a documented exception.
- New commits after approval must be re-reviewed per branch policy.
- Merges proceed only when required CI checks pass.

`CODEOWNERS` designates reviewers; branch protection must be enabled so approval actually gates merging.

## 30. Example Production Approval Record

~~~text
Release:
  service: DATABASE_SCHEMA_MIGRATION_LIQUIBASE
  version: 2.6.0
  commit: COMMIT_SHA
  artifact-digest: SHA256_DIGEST

Target:
  environment: production
  database: orders
  schema: app

Migration:
  pending changesets: 2
  destructive changes: none
  custom SQL: reviewed
  update-sql: attached
  upgrade test: passed
  rollback/forward plan: attached

Approvals:
  database owner: approved
  release approver: approved

Execution:
  identity: production-liquibase-deployer
  job: PIPELINE_RUN_ID
~~~

Values are placeholders. Approval records must reference the artifact digest, environment, and matching evidence. Never approve requests bearing only a release name without knowing which artifact contents will execute.

## 31. Security Checklist Before Authorizing Production Migrations

- [ ] Changelogs and SQL reside in a protected repository.
- [ ] Root changelog, included files, and `sqlFile` dependencies have owner reviews.
- [ ] Branch protection blocks direct pushes and restricts bypasses.
- [ ] Change authors do not satisfy independent approval requirements themselves.
- [ ] Reviewers match the domain and risk level.
- [ ] CI validates structure, identity, checksums, includes, and conflict markers.
- [ ] Liquibase `validate` and integration tests have passed.
- [ ] Preview SQL, preconditions, rollbacks, and data impacts have been reviewed.
- [ ] Deployed changesets are kept immutable per policy.
- [ ] Artifacts are built from merged commits with digests/provenance.
- [ ] Production approvals bind to the exact artifact and target.
- [ ] Approvals invalidate if artifacts or contents change.
- [ ] Production environments are protected with required reviewers.
- [ ] Production secrets are issued solely to authorized deployment jobs.
- [ ] Migration identity is separated from the application runtime user.
- [ ] DBMS privileges are strictly sufficient for the changesets being run.
- [ ] Connections/TLS and secret handling comply with policy.
- [ ] Contexts/labels and root changelog cannot be altered arbitrarily at deploy time.
- [ ] Dangerous commands like `drop-all`, `clear-checksums`, `changelog-sync`, and `rollback` are separately controlled.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` are protected via DBMS permissions.
- [ ] Audit trails record author, reviewer, approver, artifact, target, and outcome.
- [ ] Break-glass procedures, expirations, and post-reviews exist.
- [ ] Post-deployment schema/data/history verification is in place.
- [ ] Production secrets are never used in jobs running untrusted PR code.
- [ ] Repository, CI/CD, secret manager, and DBMS permissions are reviewed periodically.

## 32. Self-Check Questions

**1. Why are changelog edit permissions considered sensitive?**

Because changesets can execute DDL/DML and custom SQL on the database, causing data loss or privilege changes if deployed.

**2. Does `CODEOWNERS` automatically block merges before owner review?**

No. You must enable branch protection or the corresponding required-review rules.

**3. How do PR approval and production approval differ?**

PR approval authorizes merging reviewed content; production approval authorizes deploying a specific artifact to a specific environment.

**4. Why is separation of duties necessary?**

So a single person cannot author, approve, and deploy high-risk changes without independent verification.

**5. Are Liquibase checksums a security signature?**

No. Checksums help detect when changeset content differs from recorded content; they do not authenticate authors or protect artifacts from someone with write permissions.

**6. Why must included SQL files also be protected?**

Because the root changelog can reference external SQL files; actual executable content resides inside those dependencies.

**7. Why should the migration user be separated from the application user?**

So the runtime application does not hold broad DDL rights, limiting impact if the application is compromised.

**8. Should PR pipelines have access to production secrets?**

No. Jobs executing untrusted code should only use scoped test credentials.

**9. Does `DATABASECHANGELOGLOCK` verify approvals?**

No. It coordinates Liquibase processes; it does not verify the runner's identity or approval decisions.

**10. When is break-glass access appropriate?**

When an incident meets defined emergency criteria and remediation cannot wait for normal workflows; it requires temporary privileges, auditing, and post-review.

**11. Why must approvals bind to an artifact digest?**

To ensure the exact tested content is deployed; any modified artifact must be re-verified and re-approved.

**12. What must be verified after a production update?**

Actual schema, data, `DATABASECHANGELOG`, application health, logs, and any signs of partial state.

**Conclusion:** Protecting Liquibase in production requires a continuous chain of controls from repository to database. Restrict changelog edit access, protect root/include/SQL files via code owners and branch policies, enforce independent reviews, keep deployed changesets immutable, build traceable artifacts, and bind approvals to the exact artifact and environment. Pipelines use protected secrets and least-privilege migration identities; DBMS metadata and audit logs are protected separately. When edit rights, approval rights, and execution rights are cleanly segregated, every exception leaves an audit trail, and post-deployment outcomes are verified, teams can manage schema changes responsibly while meeting production operational standards.
