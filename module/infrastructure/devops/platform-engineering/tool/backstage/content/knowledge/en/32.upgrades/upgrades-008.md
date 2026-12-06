# Saving Deployment Images, Data Backups, and Verified Rollback Plans

> **Chapter:** Upgrades  
> **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; practicing plugin development, DevOps tool integration, identity management, and safe portal deployment.

## Objectives

Upgrading Backstage is more than swapping a container image. A portal stores state across multiple places: databases for Catalog and plugins, object storage for TechDocs, runtime configuration, identity providers, Git repositories, template sources, search indexes, and integrated DevOps systems. Saving only the old image without protecting data and configuration can leave you unable to restore the pre-upgrade experience when rolling back.

This lesson explains how to design a reproducible release package, point-in-time consistent backups, rehearsed restores, and actionable rollback/roll-forward plans.

Upon completion, learners will be able to:

1. Identify all stateful components and external dependencies of Backstage.
2. Record images/artifacts by digest, commit, dependency lockfile, and configuration revision.
3. Classify data requiring backups, data that can be rebuilt, and data preserved in upstream sources.
4. Design consistent backups for PostgreSQL, object storage, configuration, secrets, and Kubernetes resources.
5. Define RPO, RTO, retention, encryption, and backup access controls.
6. Verify schema migrations and compatibility before upgrading plugins or backends.
7. Restore into an isolated environment and verify Catalog, Scaffolder, TechDocs, identity, and integrations.
8. Distinguish image rollback, config rollback, data restore, and forward-fix.
9. Write a runbook with triggers, owners, execution order, decision points, and completion criteria.
10. Capture evidence proving the rollback plan succeeded during a rehearsal.

## 1. Context: What Must Backstage Protect?

A Backstage Developer Portal typically comprises a frontend app, backend, and plugins. The backend may use PostgreSQL for Catalog, Scaffolder, and plugin state; TechDocs may store built documentation in object storage; source metadata may reside in Git; authentication depends on identity providers and secrets; integration plugins may read from CI/CD, Kubernetes, Git providers, or internal systems.

Recovery must therefore protect **deployment artifacts**, **portal state**, **authoritative upstream sources**, and **configuration to reconnect dependencies**.

### 1.1. Sample Upgrade Scenario

The portal currently runs release **portal-2026.11** and is preparing to upgrade to **portal-2026.12**.

Planned changes:
- Upgrade Backstage package versions.
- Upgrade several backend plugins and custom plugins.
- Potentially run database migrations.
- Update configuration for several integrations.
- Update Software Templates.
- Update the TechDocs build pipeline.
- Adjust policies or permission rules.

Throughout the upgrade, preserve the ability to:
- Restore the previous image and config.
- Restore the database to a chosen recovery point if data incidents occur.
- Restore TechDocs artifacts and required objects.
- Re-ingest the Catalog from trusted Git sources if needed.
- Verify User/Group identity mappings.
- Handle in-flight Scaffolder tasks and already-published repositories.
- Reconnect integrations without exposing or losing credentials.

### 1.2. Recovery Objectives

Define objectives before selecting tools:

| Objective | Meaning | Illustrative Example |
|---|---|---|
| RPO | Maximum acceptable data loss | 15 minutes |
| RTO | Maximum time to restore service | 60 minutes |
| Backup frequency | Interval between recovery points | Hourly snapshots + PITR |
| Retention | How long copies are kept | 30 days |
| Restore testing | Rehearsal frequency | Quarterly and before major migrations |
| Integrity | Proof that restored data is accurate | Row counts, checksums, entity checks |
| Availability | Scope of functionality required to operate | Login, Catalog read, Scaffolder, TechDocs |

These numbers are examples only. Platform and business owners must approve RPO/RTO targets based on portal criticality. A system requiring near-zero RPO needs matching replication/PITR; a staging portal may accept sparser recovery points.

## 2. Inventorying State and Dependencies

Before backing up, list where state resides and identify the source of truth for each data category.

### 2.1. Backup Inventory

| Component | Data / State | Protection Method | Reproducible / Rebuildable? |
|---|---|---|---|
| Container image | Built runtime binaries | Immutable registry, digest, retention | Rebuildable, though approved artifacts should be preserved |
| Source repository | Code, plugins, Dockerfile, lockfile | Git protection, mirror/backup per policy | Cloneable from remote if remote remains intact |
| Release manifest | Commit, image digest, config revision | Version control or release store | Partially reconstructible |
| Runtime config | URLs, plugin config, feature settings | Git versioning, encrypted config store | Restorable from revision |
| Secrets | OAuth secrets, Git tokens, DB credentials, signing keys | Secret manager backup/replication, rotation records | Old values cannot be regenerated; can be rotated |
| PostgreSQL | Catalog/plugin/task state and metadata in DB | Managed snapshots, PITR, logical exports | Partially re-ingestible; never assume all data is |
| TechDocs object storage | Built docs, indexes, and artifacts | Versioning, replication, backups | Rebuildable from Git if sources and pipeline work |
| Catalog sources | `catalog-info.yaml`, locations, providers | Git repositories and provider configs | Usually re-ingestible from source |
| Scaffolder | Task state, task logs/metadata per backend | DB backup and task lifecycle policy | In-flight tasks may need special handling |
| Search index | Search indexes | Snapshot if needed or rebuild from source | Usually rebuildable |
| Kubernetes resources | Deployment, Service, Ingress, RBAC, ConfigMap refs | GitOps/IaC and versioned manifests | Recreated from IaC |
| TLS/DNS | Certificate references, hostnames, DNS records | Certificate manager, DNS IaC, renewal process | Re-issuable, though takes time |
| Identity provider | OAuth/OIDC app config, redirect URIs, group mappings | Config exports/backups and owner records | External system; save configs and procedures |
| Plugin integrations | Endpoints, project mappings, scopes | Config versioning, secret refs, provider records | Recreated if owners and credentials remain |
| Audit/release records | Who deployed, when, which artifact | Central audit store | Requires separate retention |

### 2.2. Data Classification

Divide data into four categories:

1. **Authoritative source:** upstream source data outside the portal, such as Git repositories holding `catalog-info.yaml`, source code, and MkDocs docs.
2. **Operational state:** data generated by the portal during operation, such as database rows, task states, plugin state, and processed metadata.
3. **Derived/cache state:** data generated from other sources, such as search indexes or Catalog processing caches.
4. **Configuration/credentials:** how the portal runs and authenticates to other systems.

Not all data needs identical backup strategies. Search indexes can be rebuilt; databases holding task histories may need restoration; secrets usually belong in a secret manager or follow rotation procedures; Catalog can re-ingest from Git yet requires preserving source locations and provider configuration.

### 2.3. Identifying Database Ownership

Backstage may use a single shared database or separate databases per backend/plugin depending on configuration. Never assume only one PostgreSQL database exists.

Build a table tracking:
- Database name/instance.
- Consuming plugins/modules.
- Schema/table ownership.
- Migration mechanism.
- Backup policy.
- Data retention.
- Restore order.
- Compatibility with previous/next versions.

If a plugin provisions its own database or uses an external store, add it to the inventory. Verify via deployment configs and documentation for the exact installed plugin version.

## 3. Locking Release Artifacts Before Upgrading

To roll back reliably, you must know exactly which version is running and which artifact passed testing.

### 3.1. Release Identity

Record:
- Backstage framework/package versions.
- Custom plugin versions.
- Git commit SHA.
- Lockfile checksum.
- Node.js and package manager versions.
- Build pipeline ID.
- Container image digest.
- SBOM and vulnerability scan results.
- Signatures/provenance if used by the organization.
- Config revision.
- Secret references/version IDs—never secret values.
- Database schema/migration revision.
- TechDocs build pipeline revision.
- Kubernetes manifest/Helm chart/GitOps revision.

Mutable tags like `latest` or `staging` are insufficient as release identities because tags can be reassigned to different images. Use immutable digests in deployment manifests.

### 3.2. Sample Release Manifest

```yaml
release:
  application: backstage
  environment: production
  release_id: portal-2026.12.0
  source:
    repository: platform/backstage-portal
    commit: "<git-commit-sha>"
    lockfile_sha256: "<lockfile-checksum>"
  runtime:
    node_version: "<node-version>"
    package_manager: "<package-manager-version>"
    backstage_version: "<framework-version>"
  image:
    reference: "registry.example.internal/platform/backstage@sha256:<image-digest>"
    sbom: "artifacts/sbom-portal-2026.12.0.json"
    signature_verified: true
  configuration:
    revision: "portal-config-2026.12.0"
    secret_refs:
      - "secret://backstage/db-credentials/current"
      - "secret://backstage/github-app/current"
  data:
    postgres_schema_revision: "<migration-revision>"
    techdocs_build_revision: "<docs-pipeline-revision>"
  deployment:
    manifest_revision: "gitops/portal/production@<commit>"
    deployed_at: "<UTC timestamp>"
```

Angle-bracketed values are placeholders. Release manifests must never contain passwords, tokens, or private keys—store only secret references/versions.

### 3.3. Retaining Both Running and Target Records

Before rollout, save:
- Current image digest.
- Current config revision.
- Current Helm charts/manifests.
- Plugin list and versions.
- Current database schema revision.
- Key feature flags.
- TechDocs publisher settings.
- Integration endpoints and secret references.
- Replica counts and resource settings.

After building the candidate, record the identical set of metadata for the new version. This makes it straightforward to distinguish code, config, migration, and dependency failures.

## 4. Designing Consistent Backups

### 4.1. Database Backups

For managed PostgreSQL, common options include:
- Automated backups and point-in-time recovery (PITR).
- Provider-managed snapshots.
- Logical backups such as `pg_dump` for export/portability.
- Cross-account or cross-region replication/backup copies per disaster recovery requirements.

Choose based on RPO/RTO, storage size, restore capabilities, and service limits. A snapshot does not prove restorability; rehearse it.

Example logical backup in a lab environment:

```bash
pg_dump \
  --format=custom \
  --no-owner \
  --file=backups/backstage-pre-upgrade.dump \
  "$BACKSTAGE_DATABASE_URL"
```

The connection string must be injected securely via a secret manager or environment variables; never record it in shell history or logs. Depending on policy, `pg_dumpall --globals-only` may be needed to preserve role/grant metadata, though inspect for sensitive attributes before storing.

### 4.2. Transaction Consistency and Write Quiescence

If the portal keeps writing while backing up multiple components, copies may reflect different points in time:
- Database snapshot taken at T1.
- TechDocs objects updated at T2.
- Catalog sources/config changed at T3.
- Scaffolder task continues publishing a repository at T4.

To obtain a consistent recovery point:
1. Establish a release cut-off point.
2. Pause or restrict side-effecting tasks as needed.
3. Wait for in-flight Scaffolder tasks to finish or reach a safe state.
4. Record the database recovery point / PITR timestamp.
5. Capture object storage version markers or an inventory timestamp.
6. Record the Git/config revision.
7. Save a manifest linking all timestamps together.

If your database provider offers snapshots/PITR with consistency guarantees, follow provider documentation. Across independent databases or storage systems, plan cut-off synchronization and post-restore verification.

### 4.3. Backing Up TechDocs Object Storage

If the TechDocs publisher writes to S3-compatible object storage:
- Enable versioning where appropriate.
- Configure replication or backup copies matching RPO.
- Protect bucket policies and encryption keys.
- Record bucket name, prefix, region/account, and versioning state.
- Verify read/write permissions for the portal and CI publishers.
- Capture an inventory or object version manifest at backup time.
- Test restoring a specific entity's docs and confirm the portal reads it.

Even when TechDocs can be rebuilt from Git, ensure Git sources, MkDocs configs, plugin dependencies, and builder images remain preserved. Rebuilds may not reproduce the exact previous artifact if dependencies or toolchains changed.

### 4.4. Backing Up Configuration and Secrets

Configuration:
- Store `app-config` and deployment config in Git/IaC.
- Record revisions rather than creating uncontrolled ad-hoc copies.
- Separate staging and production.
- Run schema/validation checks prior to deployment.
- Record feature flag and permission policy revisions.

Secrets:
- Store in a secret manager with appropriate backup/replication.
- Never place secret values into release manifests.
- Record secret versions/references, owners, expiration dates, and rotation policies.
- Verify the ability to reissue or rotate secrets post-recovery.
- Ensure backup encryption keys remain accessible during disaster recovery.

If secrets cannot be restored because keys were lost, the portal cannot connect to its database or identity provider even after images and databases recover.

### 4.5. Backing Up Kubernetes and GitOps State

Prefer GitOps/IaC as the source for recreation:
- Deployment, Service, Ingress.
- ConfigMap references.
- ServiceAccount, Role, RoleBinding.
- NetworkPolicy.
- HPA/PDB.
- Secret references / ExternalSecret definitions.
- PersistentVolumeClaims if plugins actually store state on volumes.
- Helm chart values and release revisions.

Never commit raw Kubernetes Secret manifests containing base64-encoded secrets into unprotected repositories. Base64 is encoding, not encryption.

### 4.6. Data That Does Not Necessarily Require Backup

Direct backups may be unnecessary when data can be reliably regenerated:
- Search indexes.
- Caches.
- Catalog processing caches.
- Ephemeral build workspaces.
- Temporary scaffolder working directories after task completion.

However, verify that:
- Authoritative sources remain intact.
- Rebuilding completes within RTO.
- Credentials and permissions are sufficient.
- Rebuilding introduces no unintended side effects.
- Temporary loss of caches/indexes during recovery is acceptable.

Never call data disposable just because it is named "cache." If a plugin treats a cache as its sole state store, manage it as stateful data.

## 5. Defining RPO, RTO, and Retention

### 5.1. RPO

RPO (Recovery Point Objective) is the maximum acceptable data loss measured backward in time from an incident.

For instance, a 15-minute RPO means the organization accepts restoring data to a recovery point no older than 15 minutes before the incident, as formally measured.

RPO varies by component:
- PostgreSQL catalog and task data.
- TechDocs artifacts.
- Git sources.
- Audit and release records.
- Plugin-specific state.

Git sources may achieve zero RPO with protected remotes and synchronous replication, yet never assume every external system shares the same RPO.

### 5.2. RTO

RTO (Recovery Time Objective) is the maximum allowable time to restore service to a defined operational level.

Explicitly define what "service restored" means:
- Portal returns HTTP 200?
- Login works?
- Catalog is readable?
- Scaffolder runs?
- TechDocs is accessible?
- Integration plugins work?
- Developers complete an end-to-end task?

A portal serving its home page while Catalog and Scaffolder fail has not met RTO. Define service tiers:
- Tier 1: portal login and catalog reads.
- Tier 2: self-service templates and TechDocs.
- Tier 3: plugin integrations and advanced search.

### 5.3. Retention and Immutability

Backup policies must specify:
- Frequency.
- Daily, weekly, and monthly retention.
- Cross-account / cross-region copies.
- Encryption at rest and in transit.
- Immutable/WORM retention where required.
- Access controls and auditing.
- Key management.
- Restore permissions.
- Expiration and deletion processes.

Backups must be isolated from the same credentials and failure domains as production. If an attacker can wipe both production and backups using a single credential, backups do not provide trustworthy recovery.

## 6. Evaluating Migrations and Compatibility Before Upgrading

### 6.1. Dependency Compatibility

Before upgrading:
- Read release notes and migration notes for Backstage packages and plugins.
- Verify Node.js and package manager support.
- Verify peer dependencies and package version alignment.
- Check custom plugin API changes.
- Check backend system migrations.
- Check `app-config` schema changes.
- Check authentication and permission API changes.
- Check database driver and PostgreSQL version compatibility.
- Check TechDocs builder and publisher compatibility.

Never assume upgrading individual packages independently is safe. Some packages must advance along the same release line.

### 6.2. Database Migrations

Backends and plugins may execute migrations at startup or through separate workflows. Prior to production:
1. Identify every migration that will run.
2. Inspect SQL/schema diffs and lock behavior.
3. Determine whether any migration is destructive.
4. Benchmark runtime against production-scale data.
5. Check lock duration and traffic impact.
6. Determine whether migrations can roll back or require forward-fix.
7. Verify whether the old version can operate against the new schema.

**Never automatically downgrade images after the schema has changed without verifying backward compatibility.** The old image may fail to parse the new schema, or the migration may have dropped required data.

### 6.3. Expand–Contract

When schema changes require old and new versions to coexist:

1. **Expand:** add backward-compatible columns, tables, or indexes.
2. Deploy code capable of reading both old and new schemas.
3. Backfill data in checkpointed batches.
4. Switch reads/writes to the new fields.
5. Verify invariants and record counts.
6. Preserve compatibility throughout the rollback window.
7. **Contract:** drop old fields only after no dependent versions/plugins remain and approval is granted.

This pattern lowers image rollback risk. Not every migration can be reversed with a down command.

### 6.4. External State Compatibility

Check as well:
- Changes to Software Template action names, inputs, or outputs.
- Catalog entity schemas and processor changes.
- Entity provider and location configurations.
- TechDocs builder, MkDocs plugins, and artifact formats.
- Permission policy behavior.
- Auth resolvers and User/Group mappings.
- Search index schemas.
- Plugin-specific DB schemas.
- Kubernetes API/resource versions if plugins inspect clusters.

Record findings in a compatibility matrix:

| Component | Previous Version | New Version | Backward-Compatible? | Action |
|---|---|---|---|---|
| Backend packages | | | | |
| Custom plugins | | | | |
| PostgreSQL schema | | | | |
| Catalog entity processors | | | | |
| Scaffolder actions | | | | |
| TechDocs artifacts | | | | |
| Permission policy | | | | |
| Auth resolver | | | | |
| Search index | | | | |
| Kubernetes plugin | | | | |

## 7. Pre-Upgrade Backup Procedure

### 7.1. Pre-Upgrade Checklist

- [ ] Release owner and approver assigned.
- [ ] Current release ID, commit, and image digest locked.
- [ ] Tested candidate image digest locked.
- [ ] Config, secret reference, and permission policy revisions locked.
- [ ] Database schema/migration revision locked.
- [ ] Database backup/PITR status verified.
- [ ] Snapshot/logical export created per policy.
- [ ] Backup completion, checksums, and metadata verified.
- [ ] TechDocs object storage versions backed up/verified.
- [ ] Git sources and template repositories confirmed reachable.
- [ ] Kubernetes/GitOps revisions saved.
- [ ] Side-effecting tasks paused if required.
- [ ] Recovery point and UTC timestamp recorded.
- [ ] Restore credentials and encryption keys verified available.

### 7.2. Backup Manifest

```yaml
backup:
  id: backstage-preupgrade-2026-12-01-01
  release_before: portal-2026.11
  created_at: "2026-12-01T02:00:00Z"
  database:
    provider: managed-postgresql
    instance: backstage-production
    snapshot_id: "snapshot-portal-001"
    pitr_recovery_time: "2026-12-01T01:58:00Z"
    schema_revision: "catalog-schema-42"
  techdocs:
    bucket: backstage-techdocs
    prefix: production/
    versioning: enabled
    inventory_id: "techdocs-inventory-001"
  source:
    git_commit: "<commit-sha>"
    config_revision: "portal-config-2026.11"
    gitops_revision: "<gitops-commit>"
  artifacts:
    image_digest: "sha256:<previous-image-digest>"
  secrets:
    secret_version_refs:
      - "secret://backstage/db/current#version-12"
      - "secret://backstage/github-app/current#version-4"
  verification:
    backup_job: "backup-run-001"
    checksum_manifest: "checksums-001.txt"
    status: verified
```

IDs and timestamps are illustrative. Backup manifests must reference real artifacts and be stored in an auditable location. Never mark a manifest `verified` without checking job results and restore evidence.

### 7.3. Verifying Backups

A backup job reporting success is not enough. Verify:
- The snapshot ID exists and is in a completed state.
- Logical dumps have expected sizes and valid checksums.
- The PITR window covers the required recovery point.
- Object versioning/inventories contain data.
- Config revisions can be checked out.
- Secret references are valid and accessible.
- The previous image digest still exists in the registry.
- Restore roles have permissions to use the backup.
- Backup copies do not share a single failure domain with production.

## 8. Restore Rehearsal in an Isolated Environment

A backup is only useful if it can be restored. Rehearsals must run in an isolated namespace, account, or project without overwriting production.

### 8.1. Preparing the Recovery Environment

- Dedicated namespace, cluster, or account.
- Internal DNS or temporary hostname.
- Dedicated restore database instance.
- Recovery object storage bucket or prefix.
- Staging/recovery secret references.
- Selected image digest.
- Matching config revision.
- Test identity provider or separate callback URI.
- Egress policies blocking side effects against production systems.
- Test users and synthetic catalog entities.

Never allow a recovery portal to publish repositories, send notifications, or deploy to production due to mispointed configuration.

### 8.2. Reference Restore Sequence

1. Provision the database from the selected snapshot or PITR point.
2. Restore required roles and extensions per provider procedures.
3. Restore object storage/TechDocs versions or prefixes.
4. Check out source, config, and GitOps revisions.
5. Supply isolated recovery secrets or credentials.
6. Deploy the image digest matching the schema.
7. Verify backend startup and database migration state.
8. Initialize/refresh Catalog providers and locations.
9. Verify the TechDocs read path.
10. Verify auth, permissions, Scaffolder, and plugin integrations.
11. Run a synthetic task with zero production side effects.
12. Record timings and evidence for every step.

If the old image is incompatible with the database recovery point, use the verified image/schema pair. Never arbitrarily restore a newer database and boot an old image against it.

### 8.3. Integrity Checks

Checks should cover:
- Correct database schema revision.
- Row counts across key tables, if schema inspection is permitted.
- Readability of known entity references.
- Valid Owner/User/Group relationships.
- Presence of Catalog source locations.
- Accessibility of Scaffolder task history/metadata per retention policy.
- Readability of TechDocs artifacts for selected Components.
- Completion of search index rebuilds if indexes were not restored.
- Correct plugin configuration and permissions.
- Working login and an end-to-end task.

Do not compare total row counts alone; identical counts can hide corrupted values. Combine checksums, invariants, and functional tests.

### 8.4. Restore Report

| Step | Expected | Actual | Evidence | Result |
|---|---|---|---|---|
| Database restore | Accurate snapshot/PITR | | | |
| Schema check | Compatible revision | | | |
| Catalog read | Sample entities readable | | | |
| Ownership | Owners resolve | | | |
| TechDocs | Sample pages open | | | |
| Authentication | Test user logs in | | | |
| Scaffolder | Test task completes | | | |
| Plugins | Staging dependencies operational | | | |
| RTO | Within target | | | |
| RPO | Within target | | | |

## 9. Distinguishing Image, Config, and Data Rollbacks

Rollback is a set of coordinated decisions, not a single command.

| Component | Rollback Action | Risks to Consider |
|---|---|---|
| Container image | Deploy previous digest | Is old code compatible with the new schema? |
| Runtime config | Check out previous revision | Are secret references still valid? |
| Plugin registration | Restore package/module list | Are plugin DB migrations compatible? |
| Database | Restore snapshot/PITR or forward repair | Will writes occurring after the recovery point be lost? |
| TechDocs | Restore object versions or rebuild | Will newer artifacts be lost? |
| Catalog | Re-ingest from Git/providers | Are source locations and credentials intact? |
| Search | Rebuild index | Does rebuild time fit within RTO? |
| Secrets | Restore references or rotate | Were old credentials revoked or compromised? |
| Kubernetes | Apply previous GitOps revision | Have external side effects been handled? |

### 9.1. Image Rollback Does Not Equal Database Rollback

Examples:
- New release runs a migration adding a nullable column. Old image still works: image rollback can be safe if tested.
- New release changes column types and drops the old column. Old image expects the dropped column: image rollback breaks portal startup.
- New release writes data in a new format unknown to the old plugin: image rollback leaves incompatible rows untouched.
- New release changes permission schemas: old image may misread policies or fail startup.

Therefore, verify migration and data compatibility before rollout. When schemas are not backward-compatible, prepare a forward-fix plan or a data-loss-assessed database restore.

### 9.2. When to Restore the Database

Database restoration may be necessary when:
- Data is corrupted.
- A migration caused unrecoverable in-place data loss or corruption.
- Widespread bad writes occurred.
- A chosen recovery point represents a clean pre-incident state.

Before restoring:
- Lock down the write-stop timestamp.
- Quantify valid writes after the recovery point that will be lost.
- Inspect audit trails and external side effects.
- Plan how to replay or reconcile lost valid transactions.
- Obtain data owner approval.
- Ensure images and config match the post-restore schema.

Never restore an old snapshot solely to revert code if newer data remains valid and can be handled via a forward fix.

### 9.3. Forward Fix

Forward fix is appropriate when:
- Schema migrations are committed and cannot be downgraded safely.
- The candidate wrote new state that code can be patched to read/repair.
- Restoring would discard valid tasks or catalog updates.
- External side effects already happened and cannot be fully undone.

A forward fix requires:
- A new patched image.
- Any supplemental compatible migrations.
- Checkpointed data repair or backfill scripts.
- Before/after validation.
- A stop plan if repairs increase errors.
- Audit records and an owner.

## 10. Upgrade and Recovery Runbook

### 10.1. Pre-Deploy Gates

Proceed only when:
- Candidate image passed tests and security scans.
- Release manifest is complete.
- Database and object storage backups are verified.
- Recent restore rehearsal met criteria.
- Migration compatibility reviewed.
- RPO/RTO and rollback owner confirmed.
- Dashboards and alerts ready.
- Change window and communication paths approved.

### 10.2. Deploying the Candidate

1. Lock the maintenance/release window.
2. Pause or drain side-effecting Scaffolder tasks per policy.
3. Create the recovery point and record the backup manifest.
4. Apply migrations in the approved order.
5. Deploy the candidate image digest.
6. Apply the candidate config revision.
7. Wait for health/readiness probes and inspect logs.
8. Run smoke tests for login, Catalog, TechDocs, and plugins.
9. Re-open task submissions.
10. Monitor metrics and business outcomes.

### 10.3. Stop or Rollback Triggers

Pre-define thresholds prior to release:
- Backend fails `Ready` within allowed window.
- Database migration fails or locks exceed threshold.
- Authentication or identity resolution fails.
- Catalog cannot read critical entities.
- Scaffolder task failures spike abnormally.
- TechDocs fails to read or publish as required.
- Permission policy grants excessive access.
- Error rates or latency breach SLOs.
- Data integrity checks fail.
- External integrations point at the wrong environment.

Security breaches or permission bypasses are hard stops; immediately halt exposure and remediate credentials/policies.

### 10.4. Rollback Sequence

1. Halt rollout and block new side-effecting tasks if necessary.
2. Record release ID, current image digest, config revision, and migration revision.
3. Diagnose whether the incident stems from code, config, schema, data, or dependencies.
4. Revert image/config if compatibility is verified.
5. For data corruption or irreversible migrations, trigger the approved data recovery plan.
6. Restore TechDocs object versions if needed.
7. Restore/reconcile Catalog source locations and providers.
8. Verify authentication, permissions, and integrations.
9. Run smoke tests and outcome tests.
10. Confirm RPO/RTO and re-open task submissions once safe.
11. Record the incident timeline and lessons learned.

### 10.5. Quick Decision Checklist

| Situation | Priority Action |
|---|---|
| Candidate image broken, schema backward-compatible | Revert to previous image digest |
| Config broken, secrets still valid | Restore previous config revision |
| Secret exposed | Revoke/rotate and deploy new config reference |
| Additive migration, data still valid | Image rollback possible after compatibility testing |
| Destructive migration | Never downgrade blindly; forward-fix or approved restore |
| Catalog entities missing, Git source intact | Fix provider/location and re-ingest |
| TechDocs artifacts lost, docs source intact | Rebuild/publish using pinned toolchain |
| Search index broken | Rebuild index if RTO permits |
| In-flight Scaffolder tasks | Determine idempotency/side effects before retrying |
| External plugin service outage | Disable/hold integration per policy; keep portal core up |

## 11. Handling Scaffolder Tasks and External Side Effects

Scaffolder tasks can create repositories, open pull requests, provision resources, or trigger CI/CD. Restoring the database cannot automatically undo external side effects.

Before upgrading:
- Identify in-flight tasks.
- Stop accepting new tasks during the required window.
- Wait for safe completion or flag tasks requiring reconciliation.
- Record task IDs, step states, and external resource IDs.
- Verify actions implement idempotency or duplicate protection.
- Never auto-retry tasks without confirming whether they already published a repository.

After restoring:
- Reconcile task states against Git providers and CI.
- Identify already-created repositories.
- Verify whether tasks can safely resume or retry.
- Re-register catalog entities if publishing succeeded before registration failed.
- Never delete repositories already claimed by teams without approval.

This is why database backups alone are insufficient for self-service portal recovery.

## 12. Protecting and Validating Backups

### 12.1. Encryption and Access

- Encrypt backups in transit and at rest.
- Use key management with its own recovery plan.
- Separate backup writer and restore operator permissions.
- Require MFA/approval for production restore operations.
- Audit downloads and exports.
- Never share database dumps over insecure channels.
- Time-bound backup access.
- Verify backups do not expose raw secrets outside policy.

### 12.2. Integrity and Tamper Detection

Record checksums or manifests:
- File size.
- SHA-256.
- Backup job ID.
- Snapshot ID.
- Creation timestamp.
- Source instance.
- Encryption key reference.
- Retention/immutability status.

Checksums prove a file has not changed since computation; they do not prove logical data integrity. Perform actual restores and functional validation.

### 12.3. Restore Permissions

Backups must remain restorable even if the production identity provider or secret manager fails. Prepare:
- Approved break-glass roles.
- Independently protected recovery credentials.
- Key access inside DR accounts/regions.
- Runbooks not hosted solely inside the broken portal.
- Clearly designated authorized operators and approvers.

Never store recovery passwords in the same location as backups without independent access controls.

## 13. Restore Rehearsals and Periodic Drills

Each rehearsal should test at least three scenarios:

### Scenario A — Application Image Loss

- Deploy the previous image from its immutable digest.
- Restore the config revision.
- Verify backend and frontend.
- Measure time until portal core is healthy.

### Scenario B — Failed Database Migration

- Restore snapshot/PITR into an isolated database.
- Deploy the matching image/schema pair.
- Verify Catalog, Scaffolder, and plugin states.
- Reconcile external side effects created after the recovery point.
- Measure actual data loss against RPO and total recovery time.

### Scenario C — Deleted or Corrupted TechDocs Objects

- Restore object versions or rebuild from source.
- Verify publisher credentials and paths.
- Open documentation from a Component page.
- Verify revisions and access controls.

During every drill:
- Record operators and observers.
- Record start and end times.
- Record the recovery point.
- Save commands, outputs, and test evidence.
- Log defects found in the runbook.
- Create action items with owners and deadlines.
- Re-rehearse after fixing severe defects.

### 13.1. Rehearsal Scorecard

| Criterion | Target | Result |
|---|---|---|
| Image identity | Pre-restore digest matches | |
| Database restore | Accurate snapshot/PITR | |
| Schema compatibility | Backend boots cleanly on schema | |
| Catalog | Entities and owners valid | |
| Scaffolder | Task state and side effects reconciled | |
| TechDocs | Artifacts readable | |
| Authentication | Test user logs in | |
| Authorization | Permissions accurate, not widened | |
| Integrations | Endpoints and scopes accurate | |
| RPO | Within target | |
| RTO | Within target | |
| Evidence | Auditable and reproducible | |

## 14. Sample Upgrade Timeline

An illustrative plan for a portal with a 60-minute RTO:

| Time | Activity | Gate |
|---|---|---|
| T-60 min | Freeze release/config and verify artifacts | Digests and configs locked |
| T-45 min | Pause side-effecting tasks; create backup | Backup verified |
| T-30 min | Verify migration plan and recovery point | Data owner confirms |
| T+00 | Run approved migrations | Migrations complete |
| T+10 | Deploy candidate image/config | Pods Ready |
| T+20 | Smoke test auth, catalog, and TechDocs | Core flows pass |
| T+30 | Re-open Scaffolder; observe | Errors and latency within thresholds |
| T+45 | Verify business outcomes | Owner and task tests pass |
| T+60 | Close change window or trigger recovery | RTO upheld |

This timeline is illustrative. Actual step durations must reflect real rehearsal measurements. If a migration takes 40 minutes, this exact schedule cannot be used.

## 15. Deliverables and Acceptance Criteria

Submit a Recovery Readiness Bundle containing:

| Deliverable | Minimum Content |
|---|---|
| D1. State inventory | Database, object storage, Git, secrets, config, plugin state |
| D2. Release manifest | Commit, lockfile, package versions, image digest, config revision |
| D3. Backup policy | Frequency, RPO, retention, encryption, access |
| D4. Backup manifest | Snapshot/PITR ID, timestamp, checksums, object inventory |
| D5. Compatibility matrix | Image/plugin/schema/config compatibility |
| D6. Migration plan | Migration order, lock risk, expand-contract, forward/rollback path |
| D7. Restore runbook | Isolated environment, restore order, validation |
| D8. Rollback runbook | Triggers, decision tree, owners, and actions |
| D9. Rehearsal report | Measured RPO/RTO, test evidence, defects |
| D10. Reconciliation plan | Scaffolder, Git, CI/CD, and external side effects |
| D11. Security evidence | Encryption, key access, RBAC, audit, and retention |
| D12. Follow-up register | Residual risks, owners, deadlines |

### 15.1. Acceptance Conditions

Recovery readiness is achieved when:
- Old and new artifacts are identified by digest and commit.
- Config and secret references can be restored or rotated.
- Every stateful dependency has a backup policy.
- Backups carry metadata, checksums, and retention.
- Database restoration has been executed in an isolated environment.
- TechDocs object restoration or rebuild has been verified.
- Catalog and owner relationships are verified.
- Scaffolder tasks and external side effects have a reconciliation plan.
- Migration compatibility has been reviewed.
- Image rollback is never assumed equivalent to database rollback.
- RPO and RTO have been measured in a rehearsal.
- Runbooks have owners, triggers, and evidence.

If a backup has not been restored yet, never mark it `verified` simply because the backup job succeeded.

## 16. Common Mistakes

1. **Saving only container images.** Portals also rely on databases, object storage, and config; backups must cover state and dependencies.
2. **Using mutable tags as rollback artifacts.** Tags can shift to different images; pin digests.
3. **Backing up the database while ignoring TechDocs.** Docs artifacts may be lost or rebuilds may fail to reproduce identical outputs; enable object store versioning/backups.
4. **Assuming Catalog represents all portal data.** Scaffolder/plugin states and external integrations also hold state; inventory every component.
5. **Assuming all Catalog data is lost if the DB breaks.** Many entities can be re-ingested from Git/providers; identify authoritative sources and test re-ingestion.
6. **Assuming all Catalog data is rebuildable.** Locations, provider configs, processing state, or plugin-specific metadata may need backups; verify specifically.
7. **Failing to save config revisions.** A valid image can still fail to start if URLs, providers, or policies differ; version configuration.
8. **Putting secrets into release manifests.** Creates credential exposure risks; record only secret references/versions.
9. **Treating base64 as encryption.** Kubernetes Secret manifests still expose plain values; use secret managers and proper encryption.
10. **Backing up multiple systems at unsynchronized timestamps.** Restores can mix mismatched database and object states; enforce cut-off/recovery points.
11. **Skipping restore testing.** Backups may be corrupted or lack decryption keys; rehearse regularly.
12. **Immediately downgrading images after a migration.** Old code may not understand the new schema; check backward compatibility.
13. **Assuming every migration has a safe down migration.** Data can be irreversibly lost; design forward recovery.
14. **Restoring an old database without accounting for newer writes.** Loses valid repositories, tasks, and metadata; plan data reconciliation.
15. **Ignoring in-flight Scaffolder tasks.** Tasks may publish repositories or deploy external resources; drain and reconcile side effects.
16. **Failing to preserve Git sources and lockfiles.** Prevents rebuilding matching artifacts; protect source, commits, and dependencies.
17. **Forgetting identity providers and secret rotation.** Portal boots yet logins or integrations fail; document recovery procedures.
18. **Treating search indexes as authoritative.** Indexes are usually rebuildable but take time; classify them as derived state.
19. **Measuring RTO only up to HTTP 200.** Portal core may respond while self-service is broken; define recovery by business outcomes.
20. **Failing to isolate backups from production failure domains.** One compromised credential could wipe both production and backups; separate accounts/roles and enforce immutable retention.
21. **Not archiving rehearsal evidence.** Fails to prove the plan works; save reports, timestamps, and test results.
22. **Having no recovery owner.** Runbooks sit idle during incidents; designate decision makers and operators.

## 17. Self-Check Questions

**Question 1.** Why is backing up container images insufficient for Backstage recovery?

*Suggested answer:* Images contain only application code. The portal also depends on databases, TechDocs objects, configuration, secrets, source locations, plugin state, and external dependencies.

**Question 2.** Distinguish RPO and RTO.

*Suggested answer:* RPO limits how much data can be lost measured backward in time; RTO limits how long it takes to restore service to a defined operational level.

**Question 3.** Why back up or version TechDocs object storage when documentation sources live in Git?

*Suggested answer:* Rebuilds depend on toolchains and dependencies, may not reproduce identical artifacts, or may exceed RTO. Versioned objects enable rapid recovery and comparison.

**Question 4.** Can you always roll back to an old image after running a database migration?

*Suggested answer:* Only if the schema and data remain compatible with the old image and have been tested. Destructive migrations can force a forward fix or database restore.

**Question 5.** Why must in-flight Scaffolder tasks be handled before the backup cut-off?

*Suggested answer:* Tasks may create repositories, pull requests, or external resources. Database snapshots and external side effects do not automatically stay synchronized.

**Question 6.** When can the Catalog be re-ingested instead of restored in place?

*Suggested answer:* When source locations/providers and Git metadata are authoritative, remain reachable, and ingestion has been tested; owner relationships and entity references must still be verified afterward.

**Question 7.** Does a backup checksum prove restoration will succeed?

*Suggested answer:* No. Checksums only detect file tampering or corruption relative to computation time. Actual restores and functional/integrity checks are required.

**Question 8.** Why must rehearsals run in an isolated environment?

*Suggested answer:* To prevent recovery tests from overwriting production, sending notifications, or creating real repositories/deployments, while safely measuring RPO/RTO without impacting live services.

**Question 9.** When is a forward fix safer than restoring an old database?

*Suggested answer:* When the new state remains valid, migrations cannot be downgraded, and restoring would lose valid writes created after the recovery point. Forward fixes require controlled migrations or data repairs.

**Question 10.** What is the minimum evidence required to call a rollback plan verified?

*Suggested answer:* An actual rehearsal using matching images, configs, and schemas where backups were restored, critical flows succeeded, RPO/RTO were measured, and a report captures evidence and owners.

## Conclusion

A trustworthy Backstage rollback plan starts with a state inventory, release identity, and clear RPO/RTO targets. Save images by digest, version-control configuration, protect secrets, back up databases with explicit recovery points, safeguard TechDocs objects and authoritative Git sources, and clarify which derived data can be rebuilt.

Before upgrading, validate migrations and compatibility across old/new images, schemas, and plugin states. Rehearse restores in an isolated environment, verifying Catalog, owners, Scaffolder, TechDocs, authentication, and integrations. During incidents, choose image/config rollback, data restore, or forward fix based on proven compatibility and side effects. Only consider a plan verified when restores have actually succeeded, RPO/RTO have been measured, and someone else can execute the runbook.
