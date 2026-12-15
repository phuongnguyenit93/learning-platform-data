# Migration tool

## Learning Objectives

After this lesson, you can:

- Explain the role of migration tools in schema changes and moving data across data stores.
- Identify migration runners, migration scripts, changelogs, metadata tables, connection credentials, and pipelines as attack surface components.
- Distinguish schema migration, data migration, ETL, replication, and change data capture (CDC).
- Assess risks when migration tools execute with overly broad database or cloud privileges.
- Protect integrity and provenance of migration artifacts, controlling ordering, checksums, versions, and approvals.
- Design source/target isolation, secret handling, network policies, and least-privilege execution identities.
- Plan migrations with preflight checks, backups, expand-contract, validation, and rollback/recovery.
- Test migrations for security, data integrity, compatibility, and recoverability within approved scope.
- Monitor migration jobs, detect anomalous changes, and respond when migration tools or credentials are compromised.

## 1. What is a migration tool?

A **migration tool** is a tool or component that automates modifying data store structures or moving data from a source to a target. Tools may manage schema versions, run DDL/DML, transform data, synchronize changes, or orchestrate transitions across databases, warehouses, object storage, and other systems.

Common tools fall into categories such as:

- Schema migration: Flyway, Liquibase, Alembic, Entity Framework migrations, Prisma Migrate, and equivalents.
- Data migration/ETL: pipelines extracting, transforming, and loading data.
- Replication/CDC: tools reading transaction logs or change streams to synchronize data.
- Cloud migration services: managed services moving databases, storage, or workloads across environments.
- Custom migration runners: internal scripts or jobs running SQL, code, or conversion tasks.

Migration tools typically hold rights to read or write large datasets, alter schemas, and sometimes create/drop database objects. They often execute with privileged credentials in production. Consequently, migration tools are a key part of the **data-store attack surface** and must be governed as high-privilege workloads.

### 1.1. Why Are Migration Tools Sensitive?

A migration can:

- Modify tables, columns, indexes, constraints, roles, or permissions.
- Read, copy, transform, and rewrite sensitive data.
- Move data across accounts, regions, cloud providers, or tenants.
- Create new accounts, credentials, or database objects.
- Delete or overwrite data if scripts are flawed or tampered with.
- Disrupt applications when locking, scanning, or rewriting large tables.
- Bypass application-layer authorization by running directly under a database identity.

Migration tools become attack paths if scripts, pipelines, secrets, runners, or target databases are controlled without authorization.

### 1.2. Lesson Scope

This lesson focuses on securing tools and workflows for data-store migrations: schema migrations, data migrations, ETL/CDC, and database cutovers. Principles apply equally to commercial, open-source, and custom tools.

## 2. Migration flow and trust boundaries

A typical migration flow includes these components:

~~~text
Developer / Data owner
          |
          v
Migration source repository
          |
          v
Review + CI validation
          |
          v
Artifact / release package
          |
          v
Migration runner / job
          |
          +------> Secret manager / workload identity
          |
          v
Source database / storage
          |
          v
Transform / transfer
          |
          v
Target database / storage
          |
          v
Validation + application cutover
~~~

Every arrow is a trust boundary requiring clear identities, privileges, data scope, and control evidence.

### 2.1. Trust Boundaries to Review

- Developers and repositories.
- Pull requests, reviewers, and branch protection.
- CI runners, build artifacts, and release systems.
- Migration orchestrators and runtime jobs.
- Secret managers and credential providers.
- Source databases, replicas, or object storage.
- Network paths among source, runner, and target.
- Target databases, schemas, and cloud accounts.
- Application cutovers, DNS, and downstream consumers.
- Backups, audit logs, and migration result stores.

### 2.2. Threat Modeling Questions

- Who can create, modify, approve, and run migrations?
- Which identity does the migration runner use, and what permissions does it hold?
- Can migrations be run manually outside the pipeline?
- Which databases or accounts can scripts connect to?
- Could source and target be swapped accidentally?
- How are artifact checksums/provenance verified?
- Is data encrypted in transit and at rest?
- Do tested backups and restores exist?
- Can migrations run concurrently or be re-executed?
- Upon failure, does the system halt, roll back, or remain in an intermediate state?

## 3. Migration types and distinct risks

| Type | Purpose | Primary Risks |
|---|---|---|
| Schema migration | Modify tables, columns, indexes, constraints | Locks, data loss, privilege changes, incompatibility |
| Data migration | Move or transform records | Mapping errors, data leakage, record loss or duplication |
| ETL/ELT | Extract, transform, load | Broad source/target scopes, intermediate copies |
| Replication | Maintain data copies | Wrong privileges, lag, reversed write direction |
| CDC | Continuously read and emit changes | Transaction data exposure, bad checkpoints, replay |
| Database consolidation | Merge multiple databases | Tenant mix-ups, duplicates, conflicts |
| Cloud migration | Move across accounts/regions/providers | Public exposure, key access, data residency |
| Version upgrade | Upgrade engine or schema | Incompatibilities, extension and driver mismatches |

Never apply an identical plan across all migration types. Schema migrations focus on compatibility and locks; data migrations require record reconciliation and lineage; CDC requires checkpoint, ordering, and replay management.

## 4. Migration tool and dependency inventory

Organizations need to know exactly which tools can execute changes against data stores.

### 4.1. Components to Inventory

- Migration frameworks and versions.
- Database drivers, ORMs, and native libraries.
- Migration runners, container images, and base images.
- Changelogs, migration scripts, and templates.
- Plugins, extensions, callbacks, and hooks.
- Cloud migration services or connectors.
- CI/CD workflows, runners, and deployment identities.
- Secret providers, certificates, and network endpoints.
- Metadata tables storing versions/checksums/locks.
- Backups, staging storage, and temporary workspaces.

### 4.2. Minimum Inventory

For each migration component, record:

- Name and version.
- Repository and owner.
- Consuming services/data stores.
- Source/target environments.
- Runtime identity and effective permissions.
- Network paths and permitted endpoints.
- Artifact source and checksum/signature.
- Secret management method.
- Locking, retry, and rollback mechanisms.
- Execution schedule, approvals, and audit evidence.

### 4.3. Do Not Overlook Manual Scripts

A script launched from a laptop, bastion, or ad-hoc CI runner may still carry production privileges. Inventory scheduled tasks, notebooks, shell scripts, stored procedures, and helper tools operated by data teams. Migration paths outside the main pipeline require owners and equivalent controls.

## 5. Migration scripts and artifact integrity

Migration scripts are code capable of altering data and schemas. Review them as rigorously as high-privilege application code.

### 5.1. Versions and Checksums

Tools typically maintain a migration history or changelog tracking which scripts have executed. Many store version, timestamp, status, or checksum. If an already-applied script is modified silently and the tool misses it, environments diverge or behave inconsistently.

- Never edit migrations already applied to shared environments outside a defined hotfix procedure.
- Create new migrations to adjust state.
- Verify checksums and history prior to execution.
- Protect metadata tables from unauthorized edits.
- Keep migration artifacts consistent across environments.
- Never delete history entries simply to force a pipeline through.

### 5.2. Code Review

Reviews should inspect:

- DDL/DML and affected table/collection scope.
- Deletions, truncates, drops, or overwrites.
- Changes to roles, grants, owners, and permissions.
- Dynamic SQL or expressions.
- Data transformations and mappings.
- Locks, transactions, and execution duration.
- Re-runnability and failure behavior.
- Impact on live running applications.
- PII, secrets, and data written to intermediate locations.

### 5.3. Dynamic SQL and Inputs

If migrations accept parameters such as schema, table, tenant, or source names, never concatenate untrusted inputs directly into statements. Use parameter binding for values and allowlists for identifiers. Migrations should rely on approved configurations rather than accepting arbitrary database targets from requests or uncontrolled environment variables.

### 5.4. Immutable Migrations and Reproducibility

Approved artifacts must remain immutable across test, staging, and production. Never rebuild scripts with altered contents under the same version. Tie releases to commits, artifact digests, tool versions, and target scopes for traceability.

## 6. Privileges and identities of migration runners

Migration runners require higher privileges than runtime applications. Never share an identity with the application service when duties differ.

### 6.1. Separating Identities

- Application runtime identities hold only rights needed for normal operations.
- Migration identities receive rights strictly for the migration window and scope.
- Backup/restore identities hold separate privileges.
- CI build identities do not automatically hold production database rights.
- Human break-glass identities require approval, MFA, and auditing.

### 6.2. Least Privilege

Restrict rights by database, schema, table, and operation. If a migration alters schemas inside one database, never grant cluster-wide or cloud-account-wide admin privileges.

Separate DDL rights from data-read rights when supported by the tool and database. For data migrations, grant source-read and target-write rights separately rather than sharing one administrative credential across both.

### 6.3. Just-in-Time Privileges

Grant migration permissions for a narrow window after approvals and preflight checks pass. Revoke privileges or credentials once the job finishes. Monitor sessions, principals, and runtimes to verify privileges do not linger beyond need.

### 6.4. Separation of Duties

The migration author need not be the production approver or executor. Separating responsibilities reduces the chance a single account or pipeline alters production data without independent review.

## 7. Sources, targets, and environments

Confusing source and target can destroy data or copy sensitive records to improper environments.

### 7.1. Confirming Targets Before Execution

Prior to running migrations, verify:

- Account/project/subscription.
- Database/cluster identifier.
- Hostname, region, and environment.
- Schema and tenant scope.
- Source read endpoint and target write endpoint.
- Encryption keys and data classification.
- Target owner and approval.

Never rely solely on names like `prod` or `staging`; verify managed resource IDs and connection targets.

### 7.2. Separating Environments

- Production and non-production use distinct identities/credentials.
- Never copy production data into development without approval and masking.
- Restrict targets outside the organization.
- Never share staging buckets for sensitive exports.
- Control cross-account and cross-region transfers.
- Verify data residency and retention mandates.

### 7.3. Source Read vs. Target Write

Data migrations typically require reading the source and writing the target. Segregate credentials and policies by direction. Avoid granting the target read access to the source unnecessarily, or granting the source identity write access to the production target.

### 7.4. Network Isolation

Open network paths from runners strictly to required sources/targets. Use private endpoints, firewalls, and egress allowlists. Never expose database listeners publicly just so a migration job can connect; use approved network paths or place runners inside the appropriate network.

## 8. Secret and credential handling

Migration jobs connect to databases, storage, cloud APIs, or message brokers. Credentials can leak in pipelines, logs, process environments, or temporary files.

### 8.1. Never Hardcode Secrets

Never place passwords, tokens, private keys, or sensitive connection strings in:

- Migration scripts or changelogs.
- Repositories and manifests.
- Dockerfiles, image layers, or build arguments.
- CI logs, shell traces, and command lines.
- Notebooks, tickets, or documentation.
- Unencrypted backups.

### 8.2. Secret Managers and Workload Identities

Prefer secret managers or workload identities issuing short-lived credentials. Scope credentials per job, source/target, and timeframe. Never reuse one long-lived secret across all environments.

### 8.3. Processes and Temporary Files

Prevent secrets from appearing in process arguments, environment dumps, temporary files, and debug bundles. If a tool requires a config file, enforce strict permissions, an isolated workspace, and post-job cleanup. Never print connection strings on errors.

### 8.4. Rotation and Revocation

Maintain procedures to rotate credentials post-migration or upon suspected exposure. During incidents, revoke at target systems; deleting a local file or Secret object does not invalidate the underlying credential.

## 9. Schema migrations and backward compatibility

Schema migrations frequently run against live applications. Breaking changes can disrupt services or cause running app versions to read/write inconsistent shapes.

### 9.1. Expand-Contract

A common pattern:

1. **Expand:** add new columns/tables/indexes in a backward-compatible way.
2. **Migrate:** backfill data or perform controlled dual-writes.
3. **Switch:** deploy application versions reading/writing the new structure.
4. **Verify:** confirm traffic and data have transitioned.
5. **Contract:** drop old structures only once zero consumers remain.

Never drop columns or change data types while older application instances can still query them.

### 9.2. Zero-Downtime Considerations

DDL can lock or rewrite tables depending on database/engine. Inspect locking behavior, online index modes, transaction semantics, and replication lag. Test against production-sized datasets.

### 9.3. Sequential Execution

Use locks or orchestration to prevent two runners from applying the same migration simultaneously. Across multiple regions/clusters, define sequencing and sync state. Never assume migration tools automatically block all race conditions across every deployment topology.

### 9.4. Idempotency

Migrations may retry after timeouts or dropped connections. Determine whether scripts are safely re-runnable or how the tool records step state. Never use naive existence checks to mask half-finished states without reconciliation.

## 10. Data migration, ETL, and CDC

### 10.1. Data Migration

Data migrations read records from sources, transform them, and write to targets. Ensure accurate mapping without dropped records, duplicates, or cross-tenant mixing.

### 10.2. ETL/ELT

Pipelines may create staging tables, intermediate files, or object storage artifacts. These copies hold sensitive data and require encryption, access controls, retention, and cleanup.

### 10.3. Change Data Capture

CDC reads transaction logs or change streams to propagate updates to targets. Protect log-reading privileges, replication slots, offsets/checkpoints, and message queues. CDC events can contain entire rows or sensitive fields.

### 10.4. Ordering and Replay

Define event ordering, duplicate handling, checkpoints, and retry semantics. If consumers replay events, operations must be idempotent or deduplicated. Never skip events merely to catch up without reconciliation.

### 10.5. Data Lineage

Record source, transformation version, timestamp, target, and job ID. Lineage helps pinpoint which data was copied, transformed, or deleted if a migration fails.

## 11. Data integrity and validation

A zero exit code from a migration does not prove the data is correct.

### 11.1. Pre-Migration Checks

- Row/document counts.
- Schema versions and constraints.
- Nullability and unique keys.
- Referential integrity.
- Data classification and tenant boundaries.
- Source/target storage capacity.
- Replication lag and write activity.
- Backup/restore readiness.

### 11.2. Post-Migration Checks

- Record counts by table, partition, or tenant.
- Controlled checksums/hashes or aggregates.
- Foreign keys and constraints.
- Nulls, duplicates, and orphan records.
- Min/max values, ranges, and distributions.
- Encoding, timezones, decimal precision, and collations.
- Permissions, owners, indexes, and schema versions.
- Application smoke tests and read/write behavior.

Do not compare only total row counts if transformations filter or aggregate rows. Define business invariants and reconcile by key/scope.

### 11.3. Validating Without Exposing Data

Use counts, checksums, aggregates, and controlled sampled checks. Never dump full PII or row contents into logs to prove migration accuracy.

## 12. Backups, rollback, and recovery

Migrations cannot always roll back cleanly, particularly after transforming or deleting data.

### 12.1. Pre-Migration Backups

- Identify backup points and consistency guarantees.
- Verify backup encryption and access policies.
- Confirm retention covers the migration window.
- Test restores before relying on backups.
- Identify owners and recovery times.
- Protect backups against modification/deletion by the migration identity.

### 12.2. Schema Rollback

Some DDL rolls back inside transactions; other operations are non-transactional or hold long locks. Migration tools may support down migrations, yet down scripts cannot always restore lost data.

Assess rollback per operation. For irreversible changes, prepare recovery plans via backups, forward fixes, or restores.

### 12.3. Forward Fixes

In production, deploying a new forward migration is often safer than running a down migration. Plan data recovery, compatibility, and application checks.

### 12.4. Point-in-Time Recovery

For data stores supporting PITR, check retention, log availability, and restore duration. Run test restores in isolated environments and verify both data and permissions prior to cutover.

### 12.5. Independent Backups

Migration runners should never hold privileges to delete both a database and its backups. Separate backup identities, storage accounts, and deletion policies so one compromised credential cannot destroy both data and recoverability.

## 13. Locking, concurrency, and availability

Migrations can disrupt active user workloads.

### 13.1. Locks and Transactions

Determine lock levels, lock durations, transaction boundaries, and impact on active queries. Use online index operations or batching where supported and appropriate.

### 13.2. Connection and Resource Limits

Cap connections, CPU, I/O, and concurrency for migration jobs. Never let migrations exhaust connection pools or starve application workloads.

### 13.3. Retries and Timeouts

Retry only when operations have safe semantics. Avoid infinite retries on DDL or non-idempotent transforms. Verify current state before resuming.

### 13.4. Maintenance Windows

Choose windows accounting for workload, replication, backups, and rollback capacity. Online migrations still require active monitoring and abort thresholds if latency or errors spike.

## 14. CI/CD, approvals, and execution controls

Migration pipelines can act as direct pathways into production databases. Protect them as privileged deployment pipelines.

### 14.1. Pipeline Separation

- Building artifacts must not confer production migration execution rights.
- Separate test, staging, and production jobs.
- Require protected environments and approvals for production.
- Restrict who can edit pipelines and secrets.
- Isolate production runners from untrusted jobs.
- Never run migrations from untrusted forks or unreviewed pull requests.

### 14.2. Artifact Promotion

Promote the exact tested artifact across environments. Verify digests, commits, and versions. Never rebuild a differently packaged migration for production.

### 14.3. Preflight and Dry Runs

Before executing:

- Verify source/target identities.
- Inspect current schema/version and migration history.
- Verify checksums and artifact provenance.
- Estimate locks, storage space, and runtime.
- Confirm backups and recovery readiness.
- Check permissions and network paths.
- Review destructive operations.
- Ensure approvals and on-call operators are in place.

Dry runs catch certain errors yet do not replace testing on representative datasets or verifying backup restores.

### 14.4. Single Execution Control

Use orchestration/locks to prevent concurrent runners. Depending on the tool/database, use advisory locks or migration metadata locks. Monitor active jobs and never blindly restart a job that timed out client-side while its server-side statement is still running.

## 15. Migration tool supply chain

Migration tools and plugins are high-privilege dependencies. Vulnerabilities or tampered artifacts can lead to production data tampering.

### 15.1. Dependency Inventory

Record tool versions, drivers, plugins, runtimes, container images, native libraries, and source registries. Monitor security advisories and end-of-life dates.

### 15.2. Artifact Integrity

- Pull packages from approved registries.
- Pin versions and image digests.
- Verify checksums/signatures as supported by the ecosystem.
- Protect release artifacts and build runners.
- Review plugins and custom extensions.
- Generate SBOMs for migration runner images where appropriate.

### 15.3. Runtime Hardening

Run runners as non-privileged OS users with restricted filesystems and network allowlists. Never mount Docker sockets, host paths, or unneeded secrets. Separate runners by environment and data classification.

### 15.4. Updating and Rolling Back Tools

Upgrading tools/drivers requires testing compatibility with the database, migration history, and checksum behavior. Retain old artifacts for rollback, yet do not keep running versions with known vulnerabilities without managed exceptions.

## 16. Logging, monitoring, and auditing

### 16.1. Events to Record

- Migration ID, version, checksum, and artifact digest.
- Runner identity, actor, approver, and pipeline run ID.
- Source/target resource IDs and environments.
- Start/end times, duration, and exit status.
- Schema changes and operation categories.
- Row counts, batch counts, and validation outcomes.
- Lock waits, timeouts, retries, and error categories.
- Backup IDs and recovery points.
- Cutover events and application versions.

Never log raw secrets, connection strings, PII, or full row data. Logs should provide traceability without becoming another sensitive data copy.

### 16.2. Signals That Should Alert

- Migrations running outside change windows.
- Artifact checksums differing from reviewed versions.
- Unusual runner identities or target databases.
- Scripts executing unplanned `DROP`/`TRUNCATE`/`GRANT`.
- Modified row counts exceeding thresholds.
- Elevated migration lock waits or query durations.
- Source/target endpoints changing.
- CDC lag, duplicates, or dropped events.
- Missing or unrestorable backups.
- Migration metadata tables modified outside runners.
- Credentials accessed from unexpected pipelines/jobs.

### 16.3. Incident Response

1. Halt runners or stop further migration execution if safe to do so.
2. Identify artifacts, versions, identities, sources/targets, and executed operations.
3. Preserve audit logs, migration history, redacted job outputs, and database events.
4. Determine modified data/schemas and affected record scope.
5. Prevent additional jobs from running or writing to targets as needed.
6. Revoke credentials and pipeline tokens if exposure is suspected.
7. Evaluate restore, forward fix, or replay from source.
8. Verify post-recovery data and application compatibility.
9. Confirm runners, artifacts, and dependencies are clean.
10. Update the inventory, approvals, and guardrails.

## 17. Scoped testing of migration tools

Testing must define databases, sources/targets, environments, datasets, runner identities, and time windows. Use test data or approved copies; never run destructive migration tests on live production outside approved plans.

| Category | Cases to Verify | Expected Outcome |
|---|---|---|
| Artifacts | Script modified post-review | Checksum/provenance mismatch detected |
| Authorization | Runner uses out-of-scope rights | Rejected |
| Environment | Target accidentally points across prod/non-prod | Preflight halts job |
| Secrets | Credentials in logs/manifests/args | Not exposed |
| Network | Runner connects to out-of-allowlist DB | Blocked |
| Concurrency | Two runners run same migration | Only one executes |
| Idempotency | Retry after timeout or restart | No duplicates or data corruption |
| Schema compatibility | Old and new apps coexist | No unplanned breaking changes |
| Data integrity | Mappings, counts, checksums, constraints | Defined invariants met |
| Tenant isolation | Records from other tenants | Never mixed or misrouted |
| Backups | Pre-migration restore | Restores within RTO/RPO targets |
| Rollback | Down migration or forward fix | Behavior and limits proven |
| Resources | Large tables, locks, batching | Within operational limits |
| CDC | Duplicates, ordering, checkpoints | Replay/dedup/reconciliation verified |
| Logging | PII and secrets in outputs | Redacted |
| Auditing | Actor, approval, artifact, target | Complete traceability |
| Supply chain | Tools/plugins/images with advisories | Inventoried with patch plans |

### 17.1. Post-Change Testing

Re-evaluate when:

- Adding migration tools, plugins, drivers, or runner images.
- Changing source/target databases or cloud accounts.
- Changing credentials, workload identities, or network routes.
- Changing migration scripts, changelogs, or naming/version conventions.
- Changing CI/CD, approvals, artifact promotion, or GitOps.
- Making major schema, partition, index, or replication changes.
- Changing ETL/CDC, checkpoints, or transformations.
- Changing backup, restore, retention, or cutover plans.

Link each finding to migration ID, artifact digest, runner identity, source/target, data scope, evidence, and retest result.

## 18. Example: migrating customer database to a new schema

A SaaS service needs to separate shipping addresses from the customer table to support multiple addresses. The application remains live with multiple deployed versions running.

### 18.1. Risky Design

- Developers edit production schemas directly.
- Migration runner uses a database admin account.
- Script drops old columns in the same release.
- Pipeline pulls connection strings from shared variables.
- No backup restore tests exist.
- No record count or tenant relationship checks run.
- Two runners can execute concurrently.
- Logs print sample data rows and connection strings.

These flaws risk data loss, downtime, credential leakage, or migrating the wrong target.

### 18.2. Safer Design

1. Create versioned migration artifacts with checksums in the repository.
2. Review DDL/DML, privileges, and compatibility.
3. Run under a runner identity scoped solely to relevant schemas.
4. Fetch short-lived credentials from a secret manager.
5. Verify target resource IDs and backup restore capability.
6. Expand: add the new address table and compatible indexes.
7. Deploy applications capable of reading both old and new structures.
8. Backfill in batches scoped by tenant with checkpoints.
9. Reconcile counts, keys, duplicates, and controlled samples.
10. Switch applications to the new structure and monitor.
11. Contract: drop old columns only after zero consumers remain.
12. Revoke migration credentials and store audit evidence.

### 18.3. Layered Controls

| Layer | Control |
|---|---|
| Source control | Versioned migrations, reviews, and checksums |
| CI/CD | Protected environments, approvals, and artifact promotion |
| Identity | Dedicated runner, just-in-time privileges |
| Secrets | Secret manager, short-lived credentials |
| Network | Private paths to source/target |
| Database | Schema scope, locks, and timeouts |
| Data | Batching, checkpoints, reconciliation, and tenant validation |
| Recovery | Backup restores, forward fixes, and cutover plans |
| Operations | Auditing, monitoring, and post-job revocation |

## 19. Common mistakes

- **Using database admin accounts for all migrations:** expands blast radius if a runner is compromised.
- **Running scripts straight from laptops:** lacks artifact integrity, approvals, and consistent audits.
- **Editing already-applied migrations:** breaks checksums and history across environments.
- **Assuming migration tools always prevent concurrency:** deployment setups can still spawn parallel runners or races.
- **Skipping target verification:** risks running against the wrong account, region, or database.
- **Copying unmasked production data to staging:** creates new sensitive data copies.
- **Placing credentials in scripts or images:** creates lingering secrets hard to revoke.
- **Ignoring dynamic SQL:** inputs or configs can alter query structure.
- **Treating exit code 0 as data correctness:** validation and reconciliation are still required.
- **Assuming all DDL is reversible:** many operations cannot roll back or are non-transactional.
- **Skipping backup restore tests:** backups may exist yet fail recovery.
- **Retrying infinitely:** can duplicate work or overload systems.
- **Skipping expand-contract:** older app versions fail during schema transitions.
- **Ignoring CDC checkpoints and replay:** risks lost or duplicated events.
- **Logging full rows/connection strings:** leaks PII and credentials.
- **Failing to revoke runner privileges:** elevated privileges linger after migrations finish.

## 20. Migration tool review checklist

- [ ] Migration tools, runners, drivers, plugins, and versions inventoried.
- [ ] Every migration has an owner, purpose, source/target, and data scope.
- [ ] Scripts/changelogs version-controlled, reviewed, and tied to checksums/digests.
- [ ] Applied migrations never edited directly outside defined processes.
- [ ] Runner identity separated from application identity with least privilege.
- [ ] Production privileges granted time-bound with approvals.
- [ ] Source/target accounts, regions, databases, and environments verified pre-run.
- [ ] Network paths to sources/targets are private or policy-restricted.
- [ ] Credentials fetched from secret managers/workload identities, never hardcoded or logged.
- [ ] CI/CD runners, pipelines, and artifact repositories protected.
- [ ] Migrations blocked from untrusted branches/forks or uncontrolled shared runners.
- [ ] Migrations enforce lock/concurrency controls and explicit retry semantics.
- [ ] Schema changes follow compatibility/expand-contract plans.
- [ ] Data migrations implement batching, checkpoints, idempotency, and tenant scope.
- [ ] ETL/CDC implements ordering, replay, deduplication, and reconciliation.
- [ ] Data integrity verified before and after migration.
- [ ] Backups created, encrypted, and restore-tested.
- [ ] Rollback/forward-fix and cutover plans documented clearly.
- [ ] Resource, lock, timeout, and connection limits enforced.
- [ ] Tools, plugins, drivers, and runner images covered by SBOM/advisory monitoring.
- [ ] Logs/audits capture actor, artifact, target, operation, and outcome without secrets/PII.
- [ ] Alerts configured for target drift, artifact mismatches, destructive ops, and anomalous jobs.
- [ ] Migration credentials and privileges revoked upon completion.
- [ ] Testing executed within approved scope and after changes.

## Conclusion

Migration tools hold rights to alter structures and move massive datasets, making them privileged workloads within the data-store attack surface. Securing migration workflows requires verifying artifact provenance, separating identities, scoping sources/targets, protecting secrets, testing compatibility, verifying data integrity, and maintaining proven backups/restores. CI/CD approvals, concurrency controls, monitoring, and prompt privilege revocation limit abuse of scripts or runners. A migration is complete only when schemas and data are verified, applications operate properly, and temporary privilege paths are closed.
