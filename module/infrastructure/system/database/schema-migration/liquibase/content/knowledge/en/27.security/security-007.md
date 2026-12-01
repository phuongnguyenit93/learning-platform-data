# Protecting History Tables, Locks, and Deployment Evidence

In the **Security** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the two management tables `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` are critical components of the deployment mechanism. The history table records which changesets Liquibase has registered; the lock table coordinates migration processes on the same database. If these tables are modified, deleted, or accessed without authorization, teams can lose track of migration state, re-execute dangerous DDL, or conceal changes that occurred.

The scope of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** service is mastering how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson applies those principles to protect history, locks, and deployment evidence through permissions, identity separation, pipeline controls, independent auditing, backups, and incident response procedures.

Full orientation of the service: Master how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history. Practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The goal is to ensure only approved migration processes have permission to update schemas and Liquibase metadata; operators can inspect history without modifying it; and evidence for every release remains retrievable even if the database or deployment system fails.

## 1. Distinguishing Liquibase History, Locks, and Audit Trails

Three types of information are often confused:

| Component | Role | What It Does Not Prove |
|---|---|---|
| `DATABASECHANGELOG` | Records changesets Liquibase has processed, identity, timestamp, order, execution type, and checksum | Does not prove the entire current schema has not been altered manually |
| `DATABASECHANGELOGLOCK` | Coordinates Liquibase runners to prevent concurrent migrations on the same database | Is not a lock protecting against all DDL or any application modifying the schema |
| Audit/deployment evidence | Records who approved, which artifact was deployed, which commands ran, results, and verification evidence | Does not substitute for the database's actual physical state |

`DATABASECHANGELOG` is the execution history managed by Liquibase. It typically contains fields such as `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, and `MD5SUM`; exact structure depends on the version.

`DATABASECHANGELOGLOCK` holds Liquibase's lock state. A migration process acquires the lock before performing updates and releases it upon completion per the workflow. This table typically holds fields such as `ID`, `LOCKED`, `LOCKGRANTED`, and `LOCKEDBY`; do not rely on a fixed column structure without verifying your version.

An audit trail must record details outside these two tables: human/job identity, approvals, commits or artifact digests, environment, timestamps, check results, and logs. If someone can modify both the schema and `DATABASECHANGELOG`, relying solely on history inside the same database will not suffice to prove a change was legitimate.

## 2. Threat Model to Defend Against

Common risks:

- The application runtime account holds `UPDATE`/`DELETE` privileges on `DATABASECHANGELOG`.
- Developers or DBAs edit/delete history rows to bypass validation or force migrations to re-run.
- CI/CD jobs share high-privilege credentials with the application.
- One individual can edit a changelog, approve it, and deploy that exact change without independent oversight.
- The migration artifact is swapped after review.
- An attacker modifies the schema directly and edits history to cover their tracks.
- Lock-release permissions are granted too broadly, allowing someone to interfere with an active migration.
- Logs contain JDBC passwords, tokens, SQL literals, or personal data.
- Backups contain history and sensitive data yet lack encryption or access controls.
- Emergency procedures run `clear-checksums`, `changelog-sync`, or direct SQL without approval and evidence.

Assets to protect must be identified:
1. Changelog source and released artifacts.
2. Business schema and data.
3. `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
4. Migration credentials and privileges.
5. Pipelines, approvals, and deployment identities.
6. Logs, preview SQL, audit records, and backups.
7. Tools, drivers, and extensions used to run migrations.

## 3. Separating Application, Migration, and Audit Identities

Never use a single database account for all activities. A baseline model:

| Identity | Required Permissions | Permissions to Avoid |
|---|---|---|
| Runtime application | Read/write business data per functional requirements | DDL, modify/delete Liquibase history, lock operations |
| Liquibase migration | DDL/DML required for changesets and history/lock management | Unrelated server administrative rights |
| Read-only auditor | Read permitted metadata, `DATABASECHANGELOG`, and logs | `UPDATE`/`DELETE`/DDL |
| DBA break-glass | Administrative rights under emergency procedures | Routine usage or unaudited actions |
| CI/CD orchestrator | Fetch secrets, launch jobs, and store artifacts per role | Broader direct access than required |

The runtime user only needs permissions on the tables/views used by the application. It does not need permission to alter schemas or modify Liquibase metadata.

The migration user needs sufficient privileges to execute approved changesets. Depending on the DBMS, DDL rights may attach to a schema owner or a specialized role. Never grant server-wide administrative rights when only one application schema needs changes.

Read-only auditors can query history to reconcile releases without modifying history. This permission also needs scoping per data classification and security policies.

Separating identities allows logs and audits to answer **who performed the action**. If every process shares one admin account, distinguishing application, pipeline, and operator actions becomes difficult.

## 4. Placing Liquibase Metadata Tables in a Protected Schema

History/lock tables can be separated from the business schema for clearer permission management. Spring Boot configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: migration_meta
~~~

`default-schema` is the default schema for changes that do not specify a schema; `liquibase-schema` specifies where Liquibase management tables are stored. Exact property names and behavior must be verified against your Spring Boot/Liquibase version.

Benefits:
- Separates migration metadata from business data.
- Allows granting history read access separately to auditors.
- Restricts runtime application access to management tables.
- Simplifies applying scoped auditing and retention.
- Reduces the risk of the application accidentally reading/writing metadata tables.

The `migration_meta` schema must be provisioned and granted permissions beforehand or during an approved bootstrap step. Do not assume Liquibase can create the schema itself if the account only holds privileges within an existing schema.

If changing the schema or history table names after prior deployments, plan a verified migration transition. Misconfiguration can make Liquibase look for a fresh `DATABASECHANGELOG` table and mistakenly treat old changesets as unexecuted.

## 5. Protecting `DATABASECHANGELOG` from Unauthorized Modification

Key controls:

- Runtime applications have no `UPDATE`, `DELETE`, `TRUNCATE`, or `DROP` privileges on history tables.
- Developers never use runtime accounts to manipulate metadata.
- The migration user is used only inside approved jobs or processes.
- Read-only auditors hold `SELECT` only.
- Owner/schema privileges are managed separately; never make every developer an owner.
- Direct DDL/DML actions on history tables are audited where supported by the DBMS.
- Backups/PITR exist to recover if history is damaged.
- History is reconciled against external artifacts and deployment evidence.

PostgreSQL privilege principle example (illustrative only; adjust to real owners/schemas/roles):

~~~sql
REVOKE ALL ON TABLE migration_meta.databasechangelog
FROM app_runtime;

REVOKE ALL ON TABLE migration_meta.databasechangeloglock
FROM app_runtime;

GRANT SELECT ON TABLE migration_meta.databasechangelog
TO migration_auditor;

GRANT SELECT ON TABLE migration_meta.databasechangeloglock
TO migration_auditor;
~~~

Exact syntax, actual table names, and inherited rights depend on the DBMS. In PostgreSQL, owner and superuser privileges can bypass regular grants/revokes; control owner roles and memberships carefully. For MySQL, SQL Server, Oracle, or other engines, use the corresponding grant model.

Do not grant broad `SELECT` across all staff if history could reveal schema names, source paths, authors, or internal metadata. Auditors need strictly sufficient access.

## 6. Protecting `DATABASECHANGELOGLOCK`

The lock table serves a special operational role. Liquibase needs to read and update lock state; others must not modify it arbitrarily.

Rules:
- Only the Liquibase migration principal and DBAs following a runbook may update locks.
- Runtime applications have no permission to modify or delete locks.
- Auditors only read lock state when authorized.
- Never drop `DATABASECHANGELOGLOCK` to deal with timeouts.
- Never manually set `LOCKED=false` without verifying that the lock-holding process/session has stopped.
- Never let multiple pipelines deploy to the same database without coordination.
- Log every break-glass action involving locks.

Inspect lock state with an appropriate DBMS query:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM migration_meta.databasechangeloglock;
~~~

Schema/table names may vary by configuration. An active lock does not automatically indicate a stale lock. The process may still be executing DDL, waiting on a business table lock, or awaiting a database response.

Before intervening:
1. Identify the job/pod/host recorded in `LOCKEDBY` if present.
2. Check the process status in the orchestrator.
3. Check database sessions and running SQL statements.
4. Confirm no migration is still active.
5. Preserve logs and history.
6. Execute lock release following an approved runbook.
7. Verify lock, history, and schema afterward.

## 7. Checksums Detect Changes, Not Forgery

Liquibase stores changeset checksums in `DATABASECHANGELOG` to detect when deployed content differs from current content. Upon a mismatch, validation reports an error.

However:
- Checksums do not prove who created an artifact.
- Checksums do not prove the database was not altered manually.
- Anyone with write permissions to both changelogs and history tables can attempt to hide discrepancies.
- `MD5SUM` must not be treated as a digital signature or artifact origin authentication mechanism.
- Checksums do not replace artifact signatures, commit protection, or independent auditing.

Origin protection requires combining:
- Pull request reviews of changes.
- Branch protection and independent approvals.
- Immutable artifacts tied to commit SHAs/digests.
- Separation of deployment rights from source edit rights.
- Persisting generated SQL and logs by deployment ID.
- Reconciling `DATABASECHANGELOG` against approved artifacts.
- Auditing direct DDL outside Liquibase.

Never edit an already-executed changeset merely to make validation pass. If content must change, add a new changeset. `clear-checksums` and `validCheckSum` alter validation behavior; use them only when thoroughly understood, approved, and backed by documented rationale.

## 8. Never Modify History with Manual SQL

Never delete or edit `DATABASECHANGELOG` rows to:
- Force an old changeset to re-run.
- Bypass a checksum mismatch.
- Mask a failed deployment.
- Mark a migration as run without verifying the schema.
- Artificially make environments show identical histories.

Editing history can cause:
- DDL re-executing against already-existing objects.
- Changesets being skipped even though objects are missing from the database.
- Loss of ability to explain deployment ordering.
- Divergence between staging and production.
- Loss of evidence for audits or incident response.

Commands such as `changelog-sync`, `changelog-sync-sql`, `clear-checksums`, `mark-next-changeset-ran`, or similar history operations must be treated as special administrative actions. Use them only for their exact purpose, within exact scope, on a reconciled database, and with approval. Command names/syntax depend on the Liquibase version.

If history is corrupted:
1. Halt subsequent deployments.
2. Preserve snapshots of history and logs.
3. Compare physical schema against canonical state/changelogs.
4. Identify which changesets actually executed, were merely marked, or never started.
5. Plan reconciliation with DBAs and application owners.
6. Record the history adjustment as a special audited event.
7. Re-verify status, schema, data, and artifacts before proceeding.

## 9. Protecting Changelog Source and Artifacts

Database history is meaningful only when reconcilable against approved source code.

Controls to establish:
- Changelogs reside in a repository with branch protection.
- Pull requests require review by someone other than the author when changes affect production.
- `CODEOWNERS` or equivalent ownership rules cover migration directories.
- Production pipelines cannot pull changelogs from arbitrary branches.
- Artifacts are built once and the exact same artifact is promoted across environments.
- Record commit SHA, artifact digest, and Liquibase version.
- Pin JDBC drivers, Liquibase core, and extensions.
- Scan dependencies and control package download sources.
- Never execute changelogs retrieved from end users or untrusted sources.
- Protect SQL files, CSVs, include paths, and changelog parameters against unintended substitution.

An artifact that was reviewed but rebuilt from modified source is no longer guaranteed to be the approved artifact. Use digests to bind the reviewed artifact to the deployed artifact.

## 10. Separating Approval Rights and Execution Rights

A secure workflow should distinguish:
- Changeset author.
- Content and generated-SQL reviewer.
- Production deployment approver.
- Execution identity running the migration job.
- Post-deployment verification operator.

Not every role must be a separate individual in every organization, yet high-risk changes require independent checkpoints. Someone who can edit changelogs should not be able to grant themselves bypasses around all production approval gates.

The pipeline should:
1. Validate changelogs in pull requests.
2. Run tests against an isolated database.
3. Generate `update-sql` with exact DBMS/filters.
4. Review and approve.
5. Issue short-lived credentials to the migration job.
6. Execute the immutable artifact.
7. Collect logs and history.
8. Run post-deployment checks.
9. Record the deployment record.

Approvals must bind to a specific commit/artifact, environment, and timestamp. Generic approvals lacking a digest could be reused for a different artifact.

## 11. Migration Credentials and Secrets

The migration user holds higher privileges than the runtime user, so its credentials must be strictly protected.

Principles:
- Retrieve secrets from a secret manager or platform provisioning mechanism.
- Prefer short-lived/rotatable credentials where supported by the DBMS and infrastructure.
- Never commit passwords in `liquibase.properties` or `application.yaml`.
- Never pass secrets on the command line where process lists could expose them.
- Never print the full environment while debugging pipelines.
- Never pass secrets in changelog parameters.
- Never share the same credential across multiple environments.
- Revoke or rotate credentials after any suspected exposure.
- Audit secret reads and usage of migration identities.

Example configuration without secret values:

~~~yaml
spring:
  liquibase:
    url: ${MIGRATION_DB_URL}
    user: ${MIGRATION_DB_USERNAME}
    password: ${MIGRATION_DB_PASSWORD}
~~~

Environment variable injection must be protected by the CI runner, container runtime, or secret provider. Environment variables are not automatically safe if an application logs its entire environment or processes can inspect process metadata.

## 12. Protecting Changelog Parameters and Dynamic SQL

Liquibase supports parameter substitution for environment-specific values. Parameters can affect schemas, object names, or SQL content; inputs must therefore be controlled.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-create-tenant-audit"
      author: "team-db"
      changes:
        - createTable:
            schemaName: "${appSchema}"
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

`appSchema` must come from controlled configuration and accept only values from an allowlist. Never use HTTP inputs, arbitrary tenant names, or end-user-supplied values to construct identifiers or SQL.

Controls:
- Validate parameters before migrations run.
- Restrict values using an allowlist.
- Never use parameters for passwords/tokens.
- Never concatenate arbitrary strings into SQL.
- Review generated SQL after substitution.
- Use fixed identifiers whenever parameterization is not genuinely needed.
- Test across each profile/database.

Dynamic SQL can expand impact unexpectedly if parameters are altered. High migration privileges make this risk far greater than with ordinary application rights.

## 13. Recording Evidence for Every Deployment

A deployment record should capture sufficient details for traceability:

| Category | Evidence |
|---|---|
| Identity | Author, reviewer, approver, job/service identity |
| Artifact | Repository, commit SHA, artifact digest, changelog revision |
| Tooling | Liquibase version, JDBC driver, extensions, Java runtime |
| Target | Environment, DBMS/version, database alias, schema |
| Scope | Master changelog, contexts, labels, parameters |
| Preview | `validate` output, `status`, generated `update-sql` |
| Execution | Job ID, start/end timestamps, exit code, migration logs |
| History | `DATABASECHANGELOG` snapshot/reconciliation as needed |
| Outcome | Schema/data assertions, smoke tests, health status |
| Approval | Approval ID, timestamp, and approved scope |

Do not store passwords, tokens, or raw business data in deployment records. Store only enough metadata to identify the environment and artifact.

Evidence can live in the CI/CD platform, artifact store, or an audit platform independent of the target database. If the database is compromised or history is altered, external evidence enables reconciliation.

## 14. Making Evidence Tamper-Resistant

For critical environments, logs and deployment artifacts should be shipped to a centralized system with access controls and retention policies.

Applicable controls:
- Append-only log ingestion.
- Object storage with retention lock/object lock if required by policy.
- Separation between log deletion rights and log write rights.
- Encryption in transit and at rest.
- Auditing of every read/export/delete action.
- Separate backups for deployment evidence.
- Digests or digital signatures for artifacts and manifests.
- Synchronized timestamps.
- Storing logs in an account/project isolated from the production database.

Not every debug log needs permanent retention. Classify accordingly:
- Deployment summaries and approval records: retain per audit requirements.
- Migration logs: retain long enough to support investigations and policy.
- Temporary `DEBUG`/`TRACE`: shorter retention window.
- Database audits: per security/compliance policy.
- Backups: per RPO/RTO and data regulations.

If logs are stored solely inside the same pod or database managed by migrations, losing the pod or database destroys both application and evidence.

## 15. Auditing Schema Changes Outside Liquibase

`DATABASECHANGELOG` reflects only changesets recorded by Liquibase. A DBA or another tool might run DDL directly without creating a corresponding changeset.

To detect this:
- Enable database auditing for critical DDL where supported by the DBMS.
- Collect login logs and executing principals.
- Run scheduled snapshot/schema diffs.
- Alert whenever a runtime principal executes DDL.
- Audit grants and ownership periodically.
- Record tickets/change requests for break-glass actions.
- Reconcile audit events against deployment records.

Not all DBMSs provide audits with equal granularity or overhead. Test audit configuration for performance, storage volume, and queryability.

Any change outside Liquibase must be investigated:
1. Who executed it and under which principal?
2. At what time and in which session?
3. Which objects changed?
4. Was there an approval/ticket?
5. Was data or the application affected?
6. Is a new changeset required to bring the change into canonical history?

Never alter `DATABASECHANGELOG` to make manual DDL look like a changeset ran. Produce separate evidence and a reconciliation plan.

## 16. Protecting Backups and History Copies

Database backups typically contain both business data and `DATABASECHANGELOG`. Backups therefore require the same protection level as the source data.

Controls:
- Encrypt backups and copies.
- Restrict who can create, download, restore, or delete backups.
- Separate backup administration rights from migration rights.
- Enforce retention and lifecycle policies.
- Verify backup integrity.
- Perform periodic restore tests.
- Record timestamp, database version, and related artifact.
- Never use production backups in unauthorized environments without masking data first.
- Ensure post-restore history matches the restored schema state.

If restoring a schema from an older backup while running current changelogs, Liquibase may see history at an older point and propose running subsequent changesets. Determine the exact changeset the backup followed, the corresponding artifact, and whether any out-of-band changes happened afterward.

A backup is useful only if it can be restored and verified. An untested backup file is not proof of recovery readiness.

## 17. Procedure When History Tampering Is Suspected

If `DATABASECHANGELOG` is suspected of unauthorized deletion or modification:

1. Halt further migration jobs on the affected database.
2. Do not manually tweak history to match expectations.
3. Preserve logs, database audits, CI jobs, and deployment artifacts.
4. Capture current `DATABASECHANGELOG`/`LOCK` state and schema through authorized procedures.
5. Identify the principal and timestamp of anomalous activity.
6. Compare against history backups and external deployment evidence.
7. Determine whether the schema actually changed or only metadata was altered.
8. Assess whether data, constraints, and applications were impacted.
9. Build a reconciliation plan with DBAs, security, and application owners.
10. Resume deployments only once history and schema state are understood, approved, and documented.

Never run `update` immediately "to see if Liquibase fixes it". If history entries are missing, Liquibase may try re-executing changesets, causing errors or altering data.

## 18. Procedure for Abnormal Locks

If `DATABASECHANGELOGLOCK` shows `LOCKED=true` for an extended period:

1. Record the observation time, database alias, and deployment ID.
2. Check `LOCKEDBY`/`LOCKGRANTED` if present.
3. Check whether the migration job is still active.
4. Inspect DB sessions and active SQL statements.
5. Check lock waits, deadlocks, and transactions inside the DBMS.
6. Cross-reference runner and orchestrator logs.
7. Confirm the process has stopped and no migration statement is still executing.
8. Obtain approval per runbook if lock release is required.
9. Execute the release using an authorized principal.
10. Verify lock, history, and schema afterward.

Never delete the lock row, drop the lock table, or update `LOCKED=false` arbitrarily. A process may still be executing non-transactional DDL or waiting on database resources.

After releasing the lock, never auto-retry without first checking whether the prior changeset partially altered the schema.

## 19. Controlling Special Administrative Operations

Certain commands and actions can affect migration history or state:

| Action | Risk | Control |
|---|---|---|
| `changelog-sync` | Marks changesets as processed without executing changes | Use only for a reconciled baseline, scoped to the exact changelog |
| `clear-checksums` | Clears stored checksums so Liquibase recalculates them | Require justification, backup, and approval |
| `validCheckSum` | Accepts a specific checksum | Review old/new checksums and changeset scope |
| `mark-next-changeset-ran` | Marks a changeset without normal execution | Verify schema before and after |
| Editing `DATABASECHANGELOG` | Distorts history | Never use as routine troubleshooting |
| Manual lock release | Can allow two concurrent migration runners | Verify process/session and follow runbook |
| Running direct SQL | Changes unrecorded in Liquibase history | Break-glass, auditing, and reconciliation via new changesets |

Exact command names and behavior depend on Liquibase version. The table above classifies risk—it is not a blanket instruction to run these commands in all situations.

Every special operation requires:
- Requestor and approver.
- Target database/schema.
- Rationale and related incident/ticket.
- Artifact/changelog revision.
- Pre-action backup or evidence snapshot.
- Reviewed command/SQL.
- Timestamp and executing principal.
- Outcome and post-action verification.

## 20. Controlling Spring Boot and Runtime Applications

If Spring Boot runs Liquibase at startup, the application may need migration privileges. In production, consider separating the migration job from runtime to reduce privileges:

~~~yaml
spring:
  liquibase:
    enabled: false
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}
~~~

The runtime application disables auto-run. The pipeline executes Liquibase with a dedicated migration principal prior to deploying the application.

If startup migration is still chosen:
- Use a separate datasource/credentials for Liquibase if supported by your Spring Boot version.
- Never grant DDL to the runtime user.
- Ensure only one process holds migration authority.
- Control `DATABASECHANGELOGLOCK`.
- Record instance/deployment identity.
- Configure appropriate readiness checks and timeouts.
- Avoid giving every replica broad DDL privileges unnecessarily.

Hibernate should use `validate` or a mode that never alters schemas in production when Liquibase is the primary manager. Never allow `ddl-auto: update` to make changes outside history.

## 21. Protecting Logs and Preview SQL

Logs, `update-sql`, and history snapshots can reveal sensitive data or internal structures.

Required actions:
- Redact JDBC URLs, passwords, tokens, and sensitive bind values.
- Never enable broad bind-parameter logging in production without assessment.
- Restrict read access to generated SQL.
- Never store SQL artifacts in public repositories.
- Never paste raw logs into unauthorized tickets/chats.
- Encrypt logs and artifacts.
- Enforce retention and access auditing.
- Separate short-lived debug logs from long-term deployment evidence.

Preview SQL can expose table names, column names, indexes, and data logic. Treat it as a classified deployment artifact, not a harmless text file.

## 22. Permission Control Checklist

| Check | Runtime | Migration | Auditor |
|---|---:|---:|---:|
| Read required business tables | Yes | As needed | Not by default |
| Write business data | Per functionality | Per changeset | No |
| Create/alter/drop schema | No | Yes within scope | No |
| `SELECT` `DATABASECHANGELOG` | Not by default | Yes | Yes |
| `UPDATE`/`INSERT`/`DELETE` `DATABASECHANGELOG` | No | Per required Liquibase rights | No |
| `UPDATE` `DATABASECHANGELOGLOCK` | No | Per required Liquibase rights | No |
| DDL outside owned schema | No | Not by default | No |
| Database/server administration | No | Not by default | No |

This table is a logical permission model. Actual grant mechanisms vary by DBMS and require verifying role memberships, ownership, default privileges, and inherited rights.

## 23. Deployment Evidence Checklist

Every release must be traceable for:

- [ ] Deployment ID/run ID.
- [ ] Triggering human or service identity.
- [ ] Reviewers and approvers.
- [ ] Commit SHA and artifact digest.
- [ ] Master changelog and revision.
- [ ] Liquibase/driver/extension versions.
- [ ] DBMS/version and database alias.
- [ ] Effective contexts, labels, and parameters.
- [ ] `validate`/`status`/`update-sql` outputs.
- [ ] Migration log and exit code.
- [ ] Changeset identities and history state.
- [ ] Schema/data post-checks.
- [ ] Start/end timestamps.
- [ ] Incidents, retries, or break-glass actions if any.

Never store secrets or personal data inside manifests. Artifact digests and logs must be protected against unauthorized modification or deletion.

## 24. Lab Exercise: Protecting History and Locks in a Release

**Scenario:** A Spring Boot application uses PostgreSQL. Liquibase runs in a dedicated CI/CD job. The runtime user may access only business data; the migration user has DDL privileges on the `app` schema and manages metadata in `migration_meta`.

### Part A — Assigning Permissions

1. Create or identify runtime, migration, and auditor roles.
2. Place `DATABASECHANGELOG`/`LOCK` in the metadata schema.
3. Grant runtime the required rights on business tables.
4. Revoke runtime rights on both Liquibase tables.
5. Grant the auditor scoped `SELECT`.
6. Verify runtime cannot `UPDATE`/`DELETE` history or alter locks.
7. Verify the migration job still runs under its separate principal.

### Part B — Protecting Source and Artifacts

1. Place changelogs on a branch with branch protection.
2. Require independent review for production migrations.
3. Build the artifact and record its digest.
4. Run `validate`, `status`, and `update-sql`.
5. Store preview SQL and the approval record.
6. Issue migration credentials solely to the approved job.
7. Tag logs and artifacts with the deployment ID.

### Part C — Auditing Checks

1. Run a successful migration on a test database.
2. Reconcile changesets against `DATABASECHANGELOG`.
3. Inspect CI and DB server logs by deployment ID.
4. Attempt an `UPDATE` on history using the runtime user; confirm denial.
5. Attempt reading history using the auditor; confirm read-only access.
6. Inspect lock state after migration completes.
7. Verify backups and metadata restore procedures.

### Part D — Incident Drill

1. On a dedicated test database, simulate a job killed mid-migration.
2. Collect logs, history, lock state, and schema state.
3. Determine whether any process/session remains active.
4. Execute the lock-release runbook only after verification and approval.
5. Check whether the changeset applied partially.
6. Reconcile and re-run as planned.
7. Save the incident record with the artifact and post-remediation results.

### Self-Check Questions

- Is `DATABASECHANGELOG` an immutable audit trail? **No.** It is Liquibase history inside the database and can still be altered by a sufficiently privileged principal.
- Do checksums prove an artifact was created by an approved person? **No.** Commit protection, artifact digests/signatures, and approval records are needed.
- Does the runtime user need `UPDATE` rights on history? **No.**
- Does `DATABASECHANGELOGLOCK` block all DDL in the database? **No.** It coordinates Liquibase runners.
- Can you immediately release a lock upon seeing `LOCKED=true`? **No.** Verify active processes/sessions and migration state first.
- Should you clear history on a checksum mismatch? **No.** Preserve evidence and investigate the cause.
- Why store logs outside the database? **To maintain independent evidence if the database or history fails or is tampered with.**
- How does separating the migration job help? **It reduces runtime privileges and creates dedicated review/approval gates for DDL.**

## 25. Checklist for Protecting History Tables, Locks, and Evidence

**Identities and Permissions**
- [ ] Runtime, migration, auditor, and DBA have distinct identities.
- [ ] Runtime has no DDL privileges or rights to alter `DATABASECHANGELOG`/`LOCK`.
- [ ] Migration user holds privileges strictly within required scope.
- [ ] Auditor reads only permitted metadata.
- [ ] Owner/schema roles and inherited permissions are verified.
- [ ] Break-glass access requires approval and auditing.

**History and Locks**
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` reside in a protected schema.
- [ ] History is never edited/deleted via SQL as routine troubleshooting.
- [ ] `clear-checksums`/`validCheckSum`/`changelog-sync` are never used arbitrarily.
- [ ] Locks are investigated across processes, sessions, and database logs.
- [ ] Locks are never released while a migration is still active.
- [ ] Backups and history reconciliation plans exist.

**Source and Artifacts**
- [ ] Changelogs are protected by branch protection/reviews.
- [ ] Approvals bind to commit/artifact digests.
- [ ] Artifacts are built once and promoted immutably.
- [ ] Liquibase, JDBC drivers, and extensions are pinned.
- [ ] Migration jobs use separate credentials with appropriate lifetimes.
- [ ] Parameters and dynamic SQL are allowlisted/validated.

**Evidence and Auditing**
- [ ] Deployment ID, release, commit, artifact, and approver are recorded.
- [ ] `validate`/`status`/`update-sql`, migration logs, and exit codes are stored.
- [ ] History/schema/data post-checks are recorded.
- [ ] Database auditing covers critical DDL where feasible.
- [ ] Logs ship to an independent system with access controls and retention.
- [ ] Secrets/PII are redacted.
- [ ] Backups are encrypted and restore-tested periodically.
- [ ] Runbooks exist for history tampering, stale locks, and migration failures.

**Conclusion:** Protecting `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` requires combining database permissions, separating runtime from migration identities, controlling source/artifacts, restricting special administrative commands, and storing independent deployment evidence. History and checksums help Liquibase detect changeset state, while locks coordinate migration runners; neither replaces security audits or physical schema verification. When every release has an immutable artifact, approval, logs, reconcilable history, and clear incident procedures, teams can safeguard migration integrity across Spring Boot and CI/CD.
