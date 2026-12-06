# Testing Service Recovery from Backed-Up Images, Configuration, and Data

## Lesson objectives

After this lesson, you can:

- Identify all components needed to restore DEVOPS_BACKSTAGE back to operation.
- Distinguish application images, runtime configuration, secrets, databases, and external service data.
- Build a recovery manifest tying a release to an image digest, source commit, config revision, and backup point.
- Choose logical backups or PostgreSQL point-in-time recovery (PITR) based on RPO/RTO.
- Restore databases and object storage in an isolated environment before opening traffic.
- Bring Backstage back up using verified images and data-compatible configurations.
- Verify Catalog, Scaffolder, TechDocs, Search, authentication, and internal plugins after recovery.
- Distinguish Deployment rollbacks from database schema/data recovery.
- Conduct DR drills, measure recovery times, and update runbooks.

## 1. Scope and recovery model

DEVOPS_BACKSTAGE is a developer portal combining Software Catalog, ownership metadata, Software Templates, TechDocs, Search, and DevOps integration plugins. After a major outage, merely bringing a container back to Running is not enough. The portal might start yet still miss entities, task states, published docs, authentication config, or permissions to call external systems.

A complete recovery must align all components:

1. **Application:** built and tested Docker image.
2. **Configuration:** `app-config`, Kubernetes manifests/Helm values, feature flags, and plugin settings.
3. **Secrets:** database credentials, OAuth client secrets, SCM tokens, cloud identities, and organization-managed signing material.
4. **Database:** Catalog, Scaffolder, and persistent backend plugin data.
5. **Object storage and file state:** TechDocs, uploads, or plugin data stored outside the database.
6. **Data sources:** repositories holding `catalog-info.yaml`, `template.yaml`, docs, and source code.
7. **Dependent services:** identity providers, Git providers, CI/CD, search engines, caches, monitoring, and secret managers.

Production Backstage deployments usually rely on Docker images, PostgreSQL, authentication providers, and deployment platforms like Kubernetes or ECS. Environments vary by platform, yet the recovery manifest must pinpoint exact matching versions and datasets. [Backstage production deployment](https://backstage.io/docs/next/golden-path/deployment/)

### 1.1. Defining RPO and RTO

Before choosing a backup strategy, system owners must agree on:

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time. A 15-minute RPO means post-incident data may revert to a point no older than 15 minutes before the outage.
- **RTO (Recovery Time Objective):** maximum time to restore the service to its defined operational level.

Illustrative targets for DEVOPS_BACKSTAGE:

| Component | Target RPO | Target RTO | Suggested strategy |
| --- | --- | --- | --- |
| Production PostgreSQL | 15 minutes | 2 hours | Periodic base backups, WAL archiving, and PITR. |
| Released Docker image | 0 for approved releases | 30 minutes | Registry retention/replication, deploy by digest. |
| App config and manifests | 0 for approved commits | 30 minutes | Git, reviews, and release tags. |
| Secrets | Per secret manager policy | 30–60 minutes | Secret manager replication, recovery keys, and audits. |
| TechDocs object storage | 1 hour or per publish pipeline | 2 hours | Bucket versioning/replication or rebuild from repositories. |
| Search index | Rebuildable | 2–4 hours | Rebuild from Catalog and collators. |

These are sample values for structuring the lab. System owners must substitute targets approved by business owners and operations.

### 1.2. Distinguishing primary data from rebuildable data

Not all Backstage data carries the same criticality:

| Data | Source of truth | Rebuildable? | Backup needed? |
| --- | --- | --- | --- |
| Entity descriptors | Git repositories or entity providers | Re-ingestible, though exact commit/source state matters. | Yes; database backups speed recovery and retain processing state. |
| Scaffolder task history/state | Backend database | Cannot be fully derived from templates. | Yes. |
| Custom plugin records | Plugin database or external service | Depends on business logic. | Yes if business data. |
| TechDocs generated sites | Repository docs + CI output or object storage | Regenerable if source and toolchain remain intact. | Yes if tight RTO requires it or sources cannot reproduce identically. |
| Search index | Catalog and collators/sources | Usually rebuildable. | Usually no separate backup needed if rebuild fits RTO. |
| Cache | Database/object storage/source systems | Yes. | Usually no backup needed. |
| Image | Container registry | Should not be rebuilt mid-DR. | Retain images by digest under retention policies. |
| Secrets | Secret manager/KMS | Cannot be reconstructed from public config. | Requires dedicated recovery workflow, encrypted backups, and access controls. |

The Catalog typically ingests entities from authoritative sources like YAML in source control, then stores, processes, and serves them via the database. Thus, repositories remain the primary source of entity descriptors; database backups preserve runtime state and reduce recovery time. [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)

## 2. Recovery manifest: matching images, config, and backups

Every production release should have a manifest recording the components needed for recovery. Never guess with mutable tags like `latest` or use current config blindly when restoring older data.

### 2.1. Recovery manifest contents

| Field | Example | Purpose |
| --- | --- | --- |
| Release ID | `backstage-2026.12.01.3` | Internal release identifier. |
| Source commit | Git commit SHA | Identifies built source code. |
| Image | `registry.example.com/devops-backstage@sha256:...` | Selects the exact immutable image. |
| Build provenance | Attestation/SBOM reference | Verifies which source and pipeline built the image. |
| Node/Backstage version | Per tested release | Cross-checks runtime and compatibility. |
| Config revision | Git commit or config bundle version | Restores matching `app-config` and manifests. |
| Secret references | Secret ID + version, never values | Retrieves right credentials from secret manager. |
| Database backup | Backup ID, database list, timestamp | Selects snapshot or PITR target. |
| Object storage version | Bucket/container + snapshot/version marker | Restores TechDocs and file state. |
| Schema/migration level | Release or migration checkpoint | Verifies compatibility between code and DB. |
| Validation evidence | CI results, smoke-test report | Shows which release passed verification. |

Abbreviated manifest example:

```yaml
release:
  id: backstage-2026.12.01.3
  sourceCommit: 9b3a7c1d2e4f
  image: registry.example.com/platform/devops-backstage@sha256:REPLACE_WITH_DIGEST
  configRevision: 7a61c0e2
  nodeVersion: 24.12.0
  backstageVersion: 1.x
  database:
    backupId: backstage-prod-2026-12-01T00-00Z
    recoveryTarget: "2026-12-01T00:00:00Z"
  techdocs:
    provider: awsS3
    bucket: devops-backstage-techdocs
    versionMarker: techdocs-backup-2026-12-01
  secrets:
    secretManager: production
    versionSet: backstage-prod-release-2026-12-01
```

All values above are placeholders. Never record passwords, tokens, private keys, or secret contents in manifests. Store manifests alongside release metadata in an audited, retained location.

### 2.2. Using image digests instead of mutable tags

Tags like `stable`, `latest`, or `production` can be repointed to another image after build. Digests identify exact image contents:

```bash
docker pull registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
docker image inspect registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
```

Retain release images in registries long enough to cover DR retention. Replicate images to a backup registry or region. During recovery, deploy the tested digest rather than rebuilding images from source mid-incident.

### 2.3. Backing up configuration and secrets

Keep non-secret configuration files in source control:

- `app-config.yaml` and `app-config.production.yaml`.
- Kubernetes Deployment, Service, Ingress, ConfigMap, NetworkPolicy, and Helm values.
- Auth provider, plugin, TechDocs publisher, and database connection structures.
- Release manifests, migration notes, and runbooks.

Store secrets exclusively in a secret manager or organization-approved runtime mechanism. Recovery plans must ensure access to secret managers, KMS keys, workload identities, and key recovery procedures. Secret backups must be encrypted, access-segregated, and audited.

Kubernetes Secrets store values in base64 by default; base64 is not encryption. Enable encryption at rest for Secrets in the cluster or use an appropriate external secret manager. [Backstage Kubernetes deployment](https://backstage.io/docs/deployment/k8s/)

### 2.4. Verifying consistency across artifacts

Before releasing, record:

- Which source commit produced the image digest.
- Whether the config revision is compatible with that image.
- Whether secret references exist in the target environment.
- Whether database schemas/migrations match the release.
- Which bucket/container the TechDocs publisher targets.
- Which plugins hold external state.

Never pair an old database backup with a new image without verifying migrations. Likewise, never use staging config to restore production simply because the structure looks similar.

## 3. Designing backups for Backstage

### 3.1. PostgreSQL as primary state storage

The Backstage Database Service provides a Knex client to each backend plugin. Without `backend.database` configured, plugins can receive an in-memory SQLite database whose data is lost on service restarts. Production should use PostgreSQL managed independently of Backstage pod lifecycles.

The Database Service is plugin-scoped. Depending on deployment configuration, there may be one or multiple logical databases; inventories must list all databases, roles, extensions, schemas, and plugin owners. Never back up only a database named `backstage` assuming every plugin's state lives inside it.

The Backstage Database Service lets plugins run migrations during startup. The framework does not manage schema migrations across all plugins automatically; each plugin or module owns its migrations. [Database Service](https://backstage.io/docs/next/backend-system/core-services/database/) and [Backend plugins](https://backstage.io/docs/plugins/backend-plugin/)

### 3.2. Choosing logical backup vs. PITR

PostgreSQL offers two common backup approaches:

| Method | Tools/mechanism | Suited for | Limitations |
| --- | --- | --- | --- |
| Logical backup | `pg_dump` and `pg_restore` | Small/medium databases, database moves, selective restores, or migrating to newer servers. | Restores to dump timestamp; cannot replay WAL to arbitrary timestamps. |
| Physical backup + WAL | Base backup, WAL archiving, PITR | Low RPO, large databases, or restoring right before an error. | More complex; requires continuous WAL chain and version/cluster compatibility. |
| Managed database snapshot/PITR | Cloud/database provider backup service | Production using managed PostgreSQL. | Subject to provider retention, regions, restore times, and feature constraints. |

`pg_dump` creates a consistent snapshot at dump start and can restore to newer PostgreSQL versions in many cases. Custom archive formats (`-Fc`) work with `pg_restore` for selective or parallel restores. [PostgreSQL SQL Dump](https://www.postgresql.org/docs/current/backup-dump.htm) and [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)

If PITR is needed, combine base backups with continuous WAL archiving. `pg_dump`/`pg_dumpall` are logical dumps lacking the file-level data needed to replay WAL. PITR restores the entire database cluster per base backup/WAL, not an individual plugin database. [PostgreSQL Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html)

### 3.3. Example creating a logical backup

For a small Backstage database or lab environment, create a custom-format dump:

```bash
pg_dump \
  --format=custom \
  --file=backstage.dump \
  --dbname="$DATABASE_URL"

pg_dumpall \
  --globals-only \
  --file=postgres-globals.sql \
  --host="$PGHOST" \
  --port="$PGPORT" \
  --username="$PGUSER"
```

`DATABASE_URL` and connection details come from a secret manager or secure environment. Never pass passwords directly on the command line or log them. If Backstage uses multiple logical databases, dump each database and map them explicitly in the recovery manifest. A globals dump preserves cluster-level roles and objects; review permissions and ownership before applying to a recovery environment.

`postgres-globals.sql` is also sensitive data because it may contain role definitions and hashed credentials. Encrypt and restrict read permissions just like database backups; never commit this file to a repository.

Also record:

- PostgreSQL server major version and `pg_dump` client version.
- Database names, owner roles, extensions, and encoding.
- Dump start timestamp and time zone.
- Exit code, warnings, and file size.
- Checksum of the backup archive.

Never treat the mere creation of a dump file as proof of a valid backup. Check exit codes, warnings, checksums, and perform restore tests.

### 3.4. Example restoring a logical backup into a new database

Restore into an isolated database rather than overwriting active production:

```bash
createdb \
  --host="$RESTORE_PGHOST" \
  --username="$RESTORE_PGUSER" \
  --owner=backstage_app \
  backstage_restore

pg_restore \
  --exit-on-error \
  --no-owner \
  --role=backstage_app \
  --dbname=backstage_restore \
  backstage.dump
```

The `backstage_app` role must be created and granted appropriate privileges before restoring. Restore required extensions and role dependencies per the target environment; never blindly copy superuser privileges. If a dump needs preserved owners/ACLs, design explicit role mappings and test beforehand.

If overwriting an existing database is unavoidable, stop application writers, confirm the target, and back up the current state before using `--clean`. Labs should prefer creating a fresh database to avoid accidental data loss.

### 3.5. Setting up PITR

General PITR workflow:

1. Take a base backup of the PostgreSQL cluster.
2. Enable WAL archiving and store WAL segments on durable storage independent of the database node.
3. Monitor the archive command and alert if WAL archiving stalls.
4. Verify base backups and WAL are reachable from the recovery region.
5. During an incident, provision a new cluster from the selected base backup.
6. Configure recovery to replay WAL to the approved target time or target transaction.
7. Confirm database recovery completes; record the timeline and recovery target.
8. Point Backstage to the restored database only after verifying schema and data.

If a required WAL segment is missing, replay cannot reach the desired target time. Select a target time covered by available backups/WAL and document any potential data loss. PITR must be rehearsed on a compatible PostgreSQL version, not assumed functional just because archive settings are enabled.

### 3.6. Backing up roles, permissions, and extensions

Beyond table data, Backstage may rely on:

- Database roles and grants.
- Schemas, extensions, and collations.
- Sequences, large objects, and migration bookkeeping tables.
- SSL/TLS settings, CA bundles, and network access.
- Connection pool limits and database parameter groups.

Restoring data without roles or extensions can let the backend start while certain plugins fail on queries. Store database infrastructure definitions in a config repository and list extension/role dependencies in the recovery manifest.

### 3.7. Backing up object storage for TechDocs

TechDocs can store generated static files on the local filesystem or external storage such as AWS S3, Google Cloud Storage, and Azure Blob Storage. The recommended setup builds docs in CI/CD and publishes to external storage so content survives Backstage pod restarts or replacements. [TechDocs architecture](https://backstage.io/docs/features/techdocs/architecture/) and [TechDocs configuration](https://backstage.io/docs/features/techdocs/configuration/)

For production buckets/containers:

- Enable versioning or provider-supported snapshots/replication.
- Apply backup policies to objects, metadata, lifecycles, and delete markers.
- Enforce least-privilege read/write permissions.
- Record bucket name, region, prefix, and version markers in the recovery manifest.
- Test restoring representative doc entities, including assets and `index.html`.
- If using the local publisher, place `publishDirectory` on a persistent volume and back up the volume separately; never treat container filesystems as durable.

With `builder: external`, each repository's CI generates and publishes sites. Rebuilding from source is possible, provided the toolchain, MkDocs plugins, TechDocs CLI, and configs remain compatible with the released state. [Configuring CI/CD for TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

### 3.8. Catalog, Search, and external sources

- **Catalog:** keep database backups for fast entity state recovery, while ensuring source repositories/providers remain reachable to refresh entities afterward.
- **Search:** indexes can usually be rebuilt from Catalog and collators. If rebuilds take too long, search engine snapshots can shorten RTO, provided they match the engine version.
- **Scaffolder:** back up the database since task state/history may be needed to audit completed or interrupted runs.
- **Custom plugins:** identify which plugins maintain dedicated tables, object storage, queues, or external state.
- **Identity providers and SCM:** account/repository state belongs to external systems. Backstage stores only connection configs and synced data.

Do not prioritize caches alongside business data. Losing cache may slow warm-up, yet must never lose primary data.

### 3.9. Protecting backups

- Encrypt backups in transit and at rest.
- Store at least one copy outside the production failure domain.
- Use immutable retention or object lock if policy requires tamper/deletion protection.
- Separate permissions for creating backups, reading backups, and deleting backups.
- Log audits for restores and backup data access.
- Verify checksums after uploads/downloads.
- Test restores periodically in an isolated account/project/namespace.
- Never use production backups in test environments without proper protection or sensitive-data masking.

## 4. Service recovery workflow

### 4.1. Activating and isolating the incident

When production fails or data is at risk of corruption:

1. Open an incident and designate incident commander, database owner, platform operator, and service owner.
2. Record detection time, blast radius, last known good data point, and recent changes.
3. Pause deploy pipelines, automation, and write operations that could alter data.
4. Block user traffic or switch to a maintenance page.
5. Stop Backstage replicas and workers that might continue writing to the database or object storage during restore.
6. Preserve logs, audit trails, and current snapshots for investigation.
7. Pick an approved recovery point matching RPO; identify the compatible image/config release.

Never restore directly over active production without confirming the backup, recovery target, and data scope. Whenever possible, restore into a new isolated database/bucket and shift traffic after verification.

### 4.2. Selecting the right recovery point

Cross-check these markers:

- Database backup timestamp or PITR target time.
- Snapshot/version marker for the TechDocs bucket and other object storage.
- Source commits for Catalog/templates/docs.
- Release ID, image digest, and config revision.
- Timestamps of schema, plugin, or credential changes.

Choose a consistent point where components align. If the database restores to before a TechDocs publish, newer docs may still sit in the bucket. Decide whether to keep or roll back docs per business policy; never assume independent snapshots stay synchronized automatically.

### 4.3. Restoring the database before starting the backend

For logical backups:

1. Provision a target PostgreSQL instance/database with compatible version and extensions.
2. Restore required roles, grants, and database ownership.
3. Restore each logical database from its archive.
4. Verify database connectivity, schemas, migration tables, row counts, and permissions.
5. Keep the restored endpoint private, without connecting production Backstage yet.

For PITR:

1. Provision a new cluster from the chosen base backup.
2. Configure WAL restore and target time.
3. Wait for PostgreSQL recovery to finish and accept connections.
4. Verify recovery target/time, database list, roles, extensions, and logs.
5. Keep the new cluster isolated until Backstage verification finishes.

If using managed PostgreSQL, trigger snapshot/PITR restore via provider tooling and note the new endpoint. Do not update Backstage's endpoint until the database is ready.

### 4.4. Restoring object storage and file state

For TechDocs on S3/GCS/Azure Blob:

1. Provision a target bucket/container or isolated restore area.
2. Restore object versions/snapshots per the recovery manifest.
3. Verify read/write permissions, encryption keys, and lifecycle policies.
4. Spot-check sample objects, entity paths, `index.html`, assets, and metadata.
5. Update publisher config to point to the target bucket/container.

If using the local TechDocs publisher, restore the persistent volume or backup directory into the exact `publishDirectory`. Never restore into a container's ephemeral filesystem if data must survive restarts.

### 4.5. Restoring configuration and secrets

Restore the exact config revision:

- Database endpoints and pool settings.
- Auth providers, callback URLs, and public URLs.
- Git/SCM integrations.
- TechDocs builder/publisher.
- Search backend and cache endpoints.
- Plugin configurations and external service URLs.
- Kubernetes resources, ingress, and resource limits.

Retrieve secrets by secret ID/version from the secret manager. If old credentials were rotated or suspected compromised, issue new credentials instead of restoring revoked ones. Verify KMS/secret manager permissions and workload identity in the recovery cluster.

Example Backstage config using PostgreSQL and external TechDocs storage:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}

techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

This illustrates structure only. Credentials are supplied via Secrets or workload identity, never hardcoded in `app-config`. If your environment uses a different publisher or provider, adjust accordingly.

### 4.6. Selecting compatible images and controlling schema migrations

Before starting Backstage, confirm the image digest matches the database recovery point. Pay special attention to migrations:

- Plugins may run migrations during backend initialization.
- The Backstage framework does not guarantee every custom plugin's migrations are reversible.
- A newer image may alter schemas into formats unreadable by older images.
- Rolling back an image does not roll back database schemas or data written by the newer version.

Prefer expand/contract migrations: add compatible schemas first, deploy read/write compatible code, migrate data, and drop old schemas in a subsequent release. If a migration cannot safely roll back, restore the database to a compatible point or deploy a tested forward fix.

During recovery, start one replica first in an isolated environment. Watch migration logs and confirm completion. Scale up replicas only after schema and plugin startup stabilize.

### 4.7. Deploying Backstage by image digest

Abbreviated Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backend
          image: registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
          envFrom:
            - configMapRef:
                name: backstage-runtime
            - secretRef:
                name: backstage-runtime-secrets
          ports:
            - name: http
              containerPort: 7007
```

The manifest illustrates pinning an image digest and referencing ConfigMaps/Secrets. Readiness/liveness probes, service accounts, resource requests/limits, security contexts, and network policies must follow your organization's tested configuration.

After applying:

```bash
kubectl apply -f kubernetes/backstage-deployment.yaml
kubectl rollout status deployment/backstage -n backstage
kubectl get pods -n backstage -l app=backstage
kubectl logs deployment/backstage -n backstage --tail=200
```

Verify the pod runs the exact image digest, reads secrets, connects to the restored database, and accesses object storage/search providers.

### 4.8. Switching traffic and re-enabling writes

Once the test replica passes checks:

1. Sign in with a test account.
2. Verify Catalog entities and ownership.
3. Open TechDocs for representative entities.
4. Check Search and Scaffolder.
5. Check Runbooks/DevOps plugins and external integrations in read-only mode or with test credentials.
6. Confirm zero pending migrations, database errors, or object storage permission errors.
7. Open ingress/load balancer and scale replicas to the target count.
8. Re-enable scheduled tasks, CI webhooks, and write operations incrementally.
9. Monitor metrics, logs, traces, and alerts across the post-recovery window.

Do not re-enable all automation at once. Stale jobs might retry after an outage; check idempotency to prevent duplicate resources or notifications.

## 5. Kubernetes rollback is not a database restore

Kubernetes Deployments keep ReplicaSet history and support rolling back Pod templates:

```bash
kubectl rollout history deployment/backstage -n backstage
kubectl rollout undo deployment/backstage -n backstage
kubectl rollout status deployment/backstage -n backstage
```

Rollback reverts the image/config inside the Pod template to a prior revision. It does not restore PostgreSQL, object storage, secret managers, independently managed ConfigMaps, or external service state. Kubernetes records a Deployment revision when the Pod template changes; scaling replicas does not create a new revision. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Before running `rollout undo`:

- Determine whether the fault lies strictly in the application image/Pod template or involves corrupted data.
- Verify the database schema is compatible with the old image.
- Check whether ConfigMaps/Secrets changed independently of the Pod template.
- Check whether plugin migrations or background jobs wrote new data.

If the database schema has moved forward incompatibly with the old image, rolling back the image can crash the backend or corrupt reads. Restore the database or apply a forward fix per the migration plan.

### 5.1. Distinguishing three operations

| Operation | What it restores | What it does not restore |
| --- | --- | --- |
| Rollback Deployment | Pod template, image, and template-embedded fields. | Database, buckets, secrets, and external service states. |
| Redeploy known-good image | Exact code/runtime version. | Lost data or altered schemas. |
| Restore database/object storage | Data back to a recovery point. | Image, app config, secrets, and plugin code. |

A full DR execution usually coordinates all three alongside compatibility verification.

## 6. Post-recovery verification

Never declare recovery complete solely because Pods are `Running`. Verify data, APIs, integrations, and workflows that users actually rely on.

### 6.1. Infrastructure and runtime checks

| Check | Required evidence |
| --- | --- |
| Image | Pods run the exact digest recorded in the recovery manifest. |
| Config | Config revision and secret versions match the manifest. |
| Database | Connections stable, right databases/roles, migrations complete. |
| Object storage | Backstage reads target bucket/container and sample objects. |
| Kubernetes | Deployment rollout complete, replicas ready, no `CrashLoopBackOff`. |
| Network | Ingress, DNS, TLS, and egress to dependencies operational. |
| Observability | Logs, metrics, traces, and alerts flowing to monitoring systems. |

### 6.2. Functional Backstage checks

Run checks in order from lowest side effects to highest:

1. Open the portal via the production URL or isolated test URL.
2. Sign in as a test user and verify the identity resolver.
3. Query the Catalog API with a test token and inspect known entities.
4. Open TechDocs for entities belonging to different teams.
5. Run a Search query expecting known results.
6. Verify Software Templates render with accurate ownership metadata.
7. Inspect past Scaffolder task statuses and identify interrupted tasks.
8. Check Runbooks/DevOps plugins and integration endpoints.
9. In staging, execute a test template targeting a test repository to verify publish/register workflows.

Example testing the Catalog API with a test token:

```bash
curl --fail --silent --show-error \
  -H "Authorization: Bearer $BACKSTAGE_TEST_TOKEN" \
  "$BACKSTAGE_URL/api/catalog/entities?limit=1"
```

Never use production write tokens solely for smoke tests. For actions creating repositories, opening pull requests, triggering deployments, or sending notifications, test only in staging using scoped credentials.

### 6.3. Data integrity checks

- Compare logical database and schema counts against the recovery manifest.
- Inspect migration states and logs per plugin.
- Compare Catalog entity counts against saved baselines.
- Inspect specific entities by `namespace/kind/name`, owners, and relations.
- Confirm Scaffolder tasks running before the outage are not falsely marked successful.
- Inspect TechDocs assets and pages with relative links.
- Verify the Search index has rebuilt across all required collators.
- Verify custom plugin records, object counts, or business checksums.

If Catalog entities are missing while source repositories remain intact, check providers/locations and trigger refreshes/re-ingestion via Catalog workflows. Never re-enter data manually before identifying the root cause.

### 6.4. Scheduler and automation checks

After restoring the database, some scheduled tasks may re-run or run late. Before re-enabling schedulers and webhooks:

- Identify which tasks had run at backup time and which remain pending.
- Verify tasks are idempotent or checkpointed.
- Ensure CI webhooks do not replay already completed operations.
- Ensure Scaffolder tasks do not create duplicate repositories/resources.
- Ensure notification/email/incident integrations do not replay side effects.
- Re-enable schedulers plugin by plugin after state verification.

### 6.5. Post-traffic monitoring

During the post-recovery observation window, monitor:

- HTTP 5xx, 401/403, and API latency.
- Pod restarts, CPU/memory, readiness, and events.
- Database connection pools, locks, query latency, and replication lag.
- Catalog processing duration/errors.
- Scaffolder task queues, failures, and task age.
- TechDocs storage errors and publish/reader errors.
- Search indexing lag and query errors.
- External integration rate limits and authentication failures.

Keep the incident in monitoring status until metrics stabilize across the defined observation period. Record actual RPO/RTO, lost data, and manual interventions performed.

## 7. Backup verification and DR drills

### 7.1. Backup jobs must be verified

Each backup should generate metadata containing:

- Backup ID, timestamp, and time zone.
- Database/server version and list of databases.
- Backup type: logical, physical, snapshot, or PITR checkpoint.
- Object storage snapshot/version marker.
- Associated image digest/config revision.
- Checksum, size, and storage location.
- Upload status, encryption, and retention.
- Owner and last verification status.

Alert when backups fail, WAL archiving breaks, backup sizes spike unexpectedly, retention nears expiration, or checksums mismatch.

### 7.2. Periodic restore testing

A reliable backup process requires restore drills:

1. Pick a random scheduled backup.
2. Restore into an isolated database and object storage.
3. Deploy the corresponding image and config.
4. Run migrations and smoke tests.
5. Compare sample data against baselines.
6. Measure restore time, warm-up, and functional verification.
7. Tear down the lab environment per procedure after collecting evidence.
8. Record defects and action items.

Restore test frequency should match RPO/RTO and rate of system change. A production backup that has never been test-restored should not be considered verified.

### 7.3. Drill scenarios

| Scenario | Test objective | Expected outcome |
| --- | --- | --- |
| Accidental database deletion | Logical restore or PITR. | Database recovers to target time and plugins access data. |
| Failed migration | Compatible image/schema selection. | No blind image rollback; DB restore or forward fix plan ready. |
| Production region outage | Standby registry, DB backups, object storage, and secrets. | Portal stands up in standby region within RTO. |
| TechDocs bucket deleted | Object versioning/replication or CI rebuild. | Doc pages and assets restored. |
| Container registry unavailable | Image replication/retention. | Approved image digest still pulls from standby registry. |
| Secret manager unreachable | Recovery keys, replicas, and break-glass access. | Secrets restored with audit trail without posting values in tickets/chat. |

### 7.4. Roles during a drill

| Role | Responsibility |
| --- | --- |
| Incident commander | Activates DR, coordinates decisions and communications. |
| Database owner | Picks backup/PITR target, executes restore, and verifies database. |
| Platform operator | Restores cluster, namespace, deployment, ingress, and image. |
| Security/secret owner | Grants break-glass access and safely restores secrets. |
| Backstage service owner | Verifies plugins, Catalog, Scaffolder, TechDocs, and Search. |
| Scribe | Records timeline, actual RPO/RTO, evidence, and action items. |

### 7.5. Evaluation metrics

- Time to detect: time from incident onset to detection.
- Time to declare: time from detection to DR activation decision.
- Time to restore database: time to recover the database to target.
- Time to restore application: time for image/config to deploy and become ready.
- Time to validate: time to finish smoke tests and data validation.
- Actual RPO: gap between incident and final recovery point.
- Actual RTO: time until the service reaches its defined operational level.
- Data integrity: pass rate of entity/plugin record/object checks.

Do not stop the clock at Pod Ready. RTO should end only when users can execute agreed workflows and data is verified.

## 8. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Backend fails to start after restore | Wrong database endpoint, role, extension, or secret. | Check config revision, connectivity, and database logs. |
| Some plugins report missing tables/columns | Migrations not run, wrong logical DB, or incompatible image. | Check plugin database mapping and migration logs. |
| Old image crashes against restored DB | Schema already advanced by a newer release. | Pick schema-compatible image or restore DB to matching point. |
| Catalog entities missing | Older DB target time or entity provider/location inactive. | Inspect Git/provider sources and refresh per procedure. |
| Scaffolder tasks in odd states | Snapshot taken mid-task execution. | Audit task history, external side effects, and resolve cleanly. |
| TechDocs page opens missing assets | Incomplete bucket restore or wrong prefix. | Check `bucketRootPath`, entity path, object counts, and `GetObject` rights. |
| TechDocs backend reports `AccessDenied` | Workload identity/secret not restored or IAM missing permissions. | Grant least-privilege read/write access and check encryption keys. |
| Search returns no results | Index not rebuilt or search backend unready. | Check collators, scheduler, and rebuild index. |
| Login fails after DR | OAuth callback/public URL/secret mismatch for environment. | Restore matching auth config, secret version, and callback URL. |
| Pod Ready yet API returns 5xx | Dependency unready or migration/plugin startup failure. | Check logs, DB, object storage, search, and plugin routes. |
| Restore takes too long | Oversized backup, missing WAL, network, or high object count. | Time database, object storage, and image pulls separately; optimize RTO. |
| PITR misses target time | Missing WAL archive or target outside retention. | Choose closest valid target and record actual RPO. |
| `pg_restore` fails on ownership/extensions | Target role/extension not prepared. | Pre-create roles, extensions, and mapping before restoring. |
| Deployment rollback still errors | Only Pod template rolled back; ConfigMap/DB remain new. | Align config and schema; restore components together. |
| New replica writes to DB during restore | Ingress/workers not isolated. | Scale down or block traffic and verify zero active writers. |

## 9. Hands-on exercise: recovering DEVOPS_BACKSTAGE in staging

### Prompt

Simulate a DEVOPS_BACKSTAGE failure following a bad release. The team has:

- A previously tested image digest.
- A config revision saved in Git.
- A logical PostgreSQL backup.
- A TechDocs bucket backup/version marker.
- Test secrets in a secret manager.

Recover the portal into an isolated staging namespace and prove core features work.

### Step 1. Prepare the recovery manifest

- Record release ID, source commit, and image digest.
- Record config revision and secret references.
- Record database backup ID, PostgreSQL version, and database list.
- Record TechDocs bucket/version marker.
- Define the lab's recovery target and RPO/RTO.

### Step 2. Restore the database

- Create a new PostgreSQL database in staging.
- Prepare roles, grants, and extensions.
- Restore the logical dump using `pg_restore`.
- Inspect schemas, migration tables, and database access.

### Step 3. Restore TechDocs and config

- Restore the bucket/prefix or copy object versions into a test bucket.
- Inspect `index.html` and assets for a test entity.
- Deploy test ConfigMap and Secret.
- Verify config points to the staging database/bucket.

### Step 4. Deploy the known-good image

- Use the image digest from the recovery manifest.
- Deploy a single replica first.
- Watch startup and plugin migrations.
- Verify the right image, config, and database endpoint.

### Step 5. Verify functionality

- Sign in using a test user.
- Check Catalog entities, owners, and relations.
- Open TechDocs.
- Run a Search query.
- Inspect Software Templates and Scaffolder task history.
- Test the Runbooks plugin with test credentials.

### Step 6. Rehearse traffic cutover

- Run smoke tests and data validation.
- Confirm zero writers remain in the old environment.
- Open staging ingress.
- Scale replicas to the target count.
- Watch logs, metrics, and integration errors.
- Record actual RPO/RTO and action items.

### Completion criteria

- [ ] Recovery manifest identifies image digest, config revision, and backup IDs.
- [ ] Image pulls from registry with the exact digest.
- [ ] PostgreSQL restore succeeds with complete roles/extensions.
- [ ] Schema is compatible with the selected image.
- [ ] TechDocs bucket/prefix is readable.
- [ ] Secrets load from the secret manager, never from Git/logs.
- [ ] Catalog, Scaffolder, TechDocs, Search, and Runbooks smoke tests pass.
- [ ] No duplicate automation triggers after re-enabling schedulers/webhooks.
- [ ] Actual RPO/RTO recorded.
- [ ] Restore test includes evidence and action owners.

### Self-check questions

**1. Why is restoring only the Docker image insufficient?**

The image holds code/runtime, not PostgreSQL data, secrets, object storage, or external service state.

**2. When should `pg_dump` be used versus PITR?**

`pg_dump` fits logical backups/transfers and dump-time restores. PITR uses base backups and WAL to recover a cluster to a specific target time.

**3. Why must WAL be backed up continuously?**

PITR needs an unbroken WAL chain from the base backup to the target time; missing WAL prevents replaying to the desired point.

**4. Why pair database backups with TechDocs object versions?**

Both systems store state independently. Mismatched points can leave Catalog and published docs out of sync.

**5. Does Backstage automatically manage every schema migration?**

No. Individual plugins or modules own their migrations; check migration states during restores.

**6. Does `kubectl rollout undo` restore the database?**

No. It reverts the Pod template; databases, object storage, and external state require dedicated restore procedures.

**7. Why restore into an isolated environment first?**

To verify backups, schemas, secrets, and integrations before overwriting production or exposing traffic.

**8. When does the Search index need backups?**

When rebuilding from source exceeds RTO. If rebuilds are fast and data is derived state, regenerating avoids separate backups.

**9. What should be checked before re-enabling scheduled tasks?**

Pending/running tasks, idempotency, checkpoints, and external side effects to avoid duplicate processing after an outage.

**10. When should RTO measurement stop?**

Once agreed workflows operate and data is verified, not merely when Kubernetes reports Pod Ready.

## References

- [Backstage — Deploying to production](https://backstage.io/docs/next/golden-path/deployment/): images, PostgreSQL, authentication, deployment, observability, and scaling.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Deployment, Secret, Service, and image rollouts.
- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/): replicas sharing external databases, caches, and search services.
- [Backstage — Database Service](https://backstage.io/docs/next/backend-system/core-services/database/): database per plugin, Knex client, and migration examples.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): generated docs, external storage, and recommended deployment.
- [Backstage — TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): generating/publishing docs from pipelines.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): authoritative sources, entity ingestion, and Catalog database.
- [PostgreSQL — SQL Dump](https://www.postgresql.org/docs/current/backup-dump.htm): logical backups and restores.
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): restoring archives, options, and source trust warnings.
- [PostgreSQL — Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): base backups, WAL archiving, and point-in-time recovery.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout history and Pod template rollbacks.

## Conclusion

Recovering DEVOPS_BACKSTAGE requires aligning image digests, configurations, secret references, PostgreSQL data, and object storage via a recovery manifest. PostgreSQL logical dumps suit snapshot-based restores; base backups with WAL enable PITR when low RPO is required. TechDocs can live in external object storage, Catalog entities originate from repositories, and Search indexes can be rebuilt. Before opening traffic, confirm schema migrations are compatible with the image, verify portal features, and gate schedulers/webhooks to prevent duplicate side effects. Kubernetes rollbacks only revert Pod templates; they never replace restoring databases and external data.
