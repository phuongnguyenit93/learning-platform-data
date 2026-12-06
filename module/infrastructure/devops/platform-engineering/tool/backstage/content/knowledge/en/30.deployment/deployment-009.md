# Deploying Updates and Verifying Data Compatibility

## 1. Lesson objective

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer portal. The portal runs on backend plugins, uses a database to store state and metadata, and connects to SCM, CI/CD, Kubernetes, authentication systems, and internal services. When releasing a new version, the Platform team must update the application while preserving data and maintaining request availability.

A successful deployment is not merely a new container reaching the `Running` state. The new version must read existing data, write data in a schema understood by running instances, handle current configuration, and continue communicating with dependent services. During a rolling update, multiple application versions can coexist temporarily. If they are incompatible with the same schema, updating can cause read/write errors, data loss, or force portal downtime.

After this lesson, learners can:

1. Create a release contract covering image, source revision, configuration, and schema.
2. Evaluate data compatibility between old and new application versions.
3. Choose rolling update, canary, blue-green, or recreate based on plugin characteristics.
4. Order migrations, backfills, and rollouts safely.
5. Configure startup, readiness, and liveness probes for Backstage.
6. Verify data, APIs, plugins, and workloads post-deployment.
7. Distinguish application rollback from schema/database rollback.
8. Establish rollout gates, monitoring, and recovery runbooks.

## 2. Where does Backstage deployment state live?

The Backstage backend is typically deployed as a stateless application, while persistent data is stored in an external service such as PostgreSQL. Multiple backend replicas can run behind a load balancer; replicas share the configured database and shared services. Hence, updating a Pod does not mean updating or replacing the database.

Components have distinct lifecycles:

| Component | Examples | What to verify when updating |
| --- | --- | --- |
| Application image | Frontend, backend, and plugin packages | Image has right digest and source revision |
| Database | PostgreSQL, plugin tables, migration ledger | Compatible schema, intact data |
| Search/index | Search engine or plugin-managed index | Index can rebuild or is version-compatible |
| File/object storage | TechDocs artifacts, file uploads if any | Storage persists across rollouts with right permissions |
| Configuration | `app-config`, environment, secret references | Keys remain valid, values match the new version |
| Authentication | OAuth/OIDC providers, signing keys | Callbacks, issuers, audiences, and secrets remain valid |
| Background tasks | Catalog processing, scheduled plugin tasks | No duplicate runs or dropped work |
| External integrations | SCM, CI/CD, Kubernetes, cloud APIs | Tokens, API contracts, rate limits, and permissions |

The Backstage app should be treated as a stateless workload with an external database. Never store unique business data on a container's ephemeral filesystem because Pods can be replaced at any moment. If a plugin must store files, use persistent storage or appropriate object storage.

### 2.1. Distinguishing application version and data version

A release typically has at least four identifiers:

- **Application version:** packaged code/plugin version.
- **Source revision:** Git commit that produced the artifact.
- **Image digest:** exact identifier of the deployed image.
- **Schema/data version:** migration state and data rules expected by the code.

A new image can run on an old schema if the code supports backward compatibility. Conversely, migrations may have executed while the new image is not yet deployed. Therefore, pipelines should track app versions and schema states separately.

### 2.2. Release contract

Before deploying, record at minimum:

| Field | Contents |
| --- | --- |
| Release ID | Pipeline release identifier |
| Image reference | Registry path with digest |
| Source revision | Full Git SHA |
| Application version | Version or build identifier |
| Required schema | Minimum migration/schema version |
| Supported schema | Range of schemas the app can read/write |
| Configuration revision | Config bundle or GitOps commit |
| Database backup | Backup/snapshot ID and timestamp |
| Rollout strategy | Rolling, canary, blue-green, or recreate |
| Rollback target | Image digest and schema compatibility conditions |

A release contract lets operators answer: which image is running, which schema it expects, what state the database is in, and whether reverting to the prior version is safe.

## 3. Data compatibility between old and new versions

When updating an application sharing a database, evaluate two directions of compatibility:

- **Backward compatibility:** new code works with the old data schema.
- **Forward compatibility:** old code continues working with a schema already expanded by the new release.

In rolling updates, both conditions usually matter together because old and new Pods can access the same database concurrently.

### 3.1. Compatibility matrix

Suppose app v1 uses the `environment_name` column and app v2 wants to use `environment`:

| Application | Schema S1 (old) | Schema S2 (expanded) | Schema S3 (contracted) |
| --- | --- | --- | --- |
| App v1 | Supported | Supported if old column remains intact | Not supported if old column was dropped |
| App v2 | Supported only with fallback | Supported | Supported if code no longer reads old column |
| App v3 | Not required | Supported | Supported |

S2 contains both the old and new columns. This allows v1 to keep functioning while v2 rolls out. Only after zero v1 instances remain and the rollback window closes is the old column dropped to reach S3.

### 3.2. Changes that can break compatibility

| Schema/data change | Risk during concurrent deployment | Mitigation |
| --- | --- | --- |
| Dropping or renaming a column | Old code queries a missing column | Add new column, dual-read/write, contract in a later release |
| Adding `NOT NULL` column without default | Old code inserts missing the value fail | Add nullable/default, backfill, then tighten constraint |
| Changing data type | Old/new code may parse or write incorrectly | Add new column and migrate in stages |
| Changing enum/status meaning | Old code does not understand new values | Expand readers first, then allow writers to emit new values |
| Changing JSON structure | Old readers fail on new fields or shapes | Retain old fields, version payloads, or use tolerant readers |
| Changing uniqueness/constraints | Existing data may violate new constraints | Audit and clean duplicates before enforcing constraints |
| Deleting old data | App rollback may lose needed data | Delete only after retention window and consumer checks |

Do not inspect only schema DDL. Also check **data semantics**. For example, renaming status `pending` to `queued` may not fail a migration, yet an older frontend or plugin might treat the new value as invalid.

### 3.3. Expand–migrate–contract

This strategy breaks breaking changes into small releases:

~~~mermaid
flowchart LR
  A["S1: old schema + app v1"] --> B["Expand S2: add new nullable field"]
  B --> C["Deploy app v2: read old/new, dual-write"]
  C --> D["Backfill and verify old rows"]
  D --> E["Deploy app v3: read new field"]
  E --> F["Wait for v1 removal and rollback window"]
  F --> G["Contract S3: remove old field"]
~~~

**Expand:** add only structures old code can safely ignore, such as new tables, nullable columns, or indexes created in a database-appropriate way.

**Migrate:** deploy code that understands both old and new structures. If needed, dual-write temporarily; backfill historical rows in batches and reconcile results.

**Contract:** drop old columns, tables, or values only when no code or consumer uses them anymore. Account for rollback windows, background jobs, workers, reporting tools, and cached frontend versions.

Details of writing Knex migrations, transactions, locks, and backfills belong to plugin migration management. At deployment time, the priority is ensuring each release depends only on prepared schemas and all running versions can read/write consistently.

## 4. Preparing before an update

Never start a rollout merely because the image build succeeded. A release needs preflight checks to catch compatibility issues early.

### 4.1. Verifying artifacts and configuration

- Confirm the image reference uses the pipeline-issued digest.
- Cross-check Git SHA, release ID, and image labels.
- Validate the new config against the application version's schema.
- Confirm secret references exist and workloads have read access.
- Verify endpoints, callback URLs, issuers, audiences, and external integrations.
- Confirm plugin packages and backend/frontend assets belong to the intended release.
- Check resource requests/limits and cluster capacity for surge Pods.

Never edit a running Pod's config directly to push a rollout through. Update ConfigMaps/Secrets or GitOps sources via reviewed releases, then roll out cleanly. Never put secret values in images or logs.

### 4.2. Checking the database

Before migrating or deploying:

1. Confirm database endpoint, engine version, and connection capacity.
2. Compare migration history against the actual schema.
3. Identify which migrations must run before the new app.
4. Check whether existing data violates upcoming constraints.
5. Assess lock duration, table size, and replication lag.
6. Confirm the latest backup and verify restore testing per procedure.
7. Determine whether the old app version remains compatible with the post-migration schema.
8. Check connection pools so the database does not overload when replicas surge.

Backups are only useful if restorable. For releases with large data changes or destructive operations, test restoring in a suitable environment before production rollout.

### 4.3. Determining deployment order

A typical sequence:

1. Create a backup/snapshot per policy.
2. Run schema-expanding migrations via a controlled migration job, or startup migrations with an appropriate replica strategy.
3. Confirm migrations completed and old data remains readable.
4. Deploy the new application version.
5. Wait for readiness and rollout completion.
6. Run smoke tests and data integrity checks.
7. Start backfills or gradually enable new features if needed.
8. Monitor errors, latency, database load, and plugin metrics.
9. Contract the schema in a separate release once the compatibility window closes.

If migrations run during plugin startup, do not let multiple replicas start migrating simultaneously without a plan. Backstage's Helm chart recommends `Recreate` or `RollingUpdate` with `maxSurge: 0` to ensure only one Backstage Pod runs at a time when migrations execute on startup. Another option is running a dedicated migration job before rolling out the app.

## 5. Choosing a rollout strategy

No single strategy fits every plugin. Decide based on whether versions can coexist, where migrations run, and acceptable downtime.

| Strategy | How it works | Advantages | Conditions/risks |
| --- | --- | --- | --- |
| Rolling update | Gradually replaces old Pods with new Pods | Continuous updates without duplicating the entire environment | Old/new apps must share schema and API compatibility |
| Canary | Sends a small share of traffic to the new version | Detects errors with a small blast radius | Requires routing/metrics and side-effect controls |
| Blue-green | Runs a parallel new environment then switches traffic | Fast traffic cutover while keeping the old environment for recovery | Both environments hit the same DB; schema must stay compatible |
| Recreate | Stops old Pods before creating new Pods | Two app versions never run concurrently | Causes downtime during transition |

### 5.1. Rolling update

Kubernetes Deployments default to `RollingUpdate`, usually with `maxSurge: 25%` and `maxUnavailable: 25%` if unspecified. `maxSurge` caps extra Pods created during rollout; `maxUnavailable` caps Pods allowed to be unavailable.

Example with three replicas, allowing at most one extra Pod and zero unavailable Pods during updates:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: devops-backstage
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: devops-backstage
  template:
    metadata:
      labels:
        app: devops-backstage
    spec:
      containers:
        - name: backstage
          image: ghcr.io/my-business-shop/devops-backstage@sha256:REPLACE_WITH_RELEASE_DIGEST
          ports:
            - name: http
              containerPort: 7007
~~~

This is an illustrative Deployment skeleton; add ConfigMaps, Secrets, service accounts, resources, security contexts, and probes appropriate for your environment. Replace the digest placeholder with real pipeline output.

Rolling updates are safe only when:

- The schema supports both old and new code during the overlap window.
- Plugin background tasks do not produce duplicate or incompatible side effects.
- Frontend assets and backend APIs remain compatible across cache/rollout periods.
- Readiness probes admit traffic only to ready Pods.
- The database has connection capacity for temporary surge replicas.

If migrations run during each replica's startup, consider a dedicated migration job or an update strategy preventing concurrent migrations across Pods. A rolling update with `maxSurge: 1` starts a new Pod while old Pods still run; do not apply this blindly to migration-on-startup setups.

### 5.2. Canary deployment

Canary shifts a small fraction of traffic to the new version before a full rollout. Implemented via service meshes, ingress routing, or progressive delivery controllers.

Canary fits when:

- APIs and schemas are compatible with the old version.
- Metrics are segmented by version.
- Traffic or user cohorts can be scoped.
- Background jobs, Catalog processing, and schedulers do not run unintended duplicates.

Monitor error rates, latency, database connections, plugin task failures, and business outcomes. For Backstage, test core flows such as Catalog entity lookups, Software Template tasks, TechDocs pages, and authentication.

Never send 5% canary traffic while all scheduled tasks run on both versions simultaneously. Isolate schedulers/workers or use proper leader/locking mechanisms to avoid executing the same job twice.

### 5.3. Blue-green deployment

Blue-green maintains two environments:

- **Blue:** version currently serving traffic.
- **Green:** new version deployed and verified before switching traffic.

Sequence:

1. Prepare a schema compatible with both blue and green.
2. Deploy green using the new image digest.
3. Run smoke tests over an internal endpoint or test route.
4. Verify database reads/writes, auth, and plugin integrations.
5. Switch traffic to green.
6. Monitor post-cutover.
7. Retain blue during the allowed rollback window.
8. Tear down blue once the retention period passes and rollback is no longer needed.

Blue-green does not automatically solve data compatibility. If green writes data blue cannot understand, shifting traffic back to blue can still fail even though blue Pods remain running.

### 5.4. Recreate deployment

Recreate terminates old Pods before creating new Pods. This introduces downtime, yet guarantees two application versions never run together.

Choose Recreate when:

- A plugin does not support two concurrent versions.
- Migrations are safe only with no old app instances touching the database.
- A configuration or runtime change cannot overlap.
- The organization accepts a maintenance window.

Recreate does not replace backups, migration verification, or data compatibility reviews. The database persists across Pod replacements; data must remain decoupled from container lifecycles.

## 6. Backstage health probes and readiness

Kubernetes uses probes to decide when a container has started, can accept traffic, and needs restarting. Three probe types serve distinct roles:

| Probe | Question | On failure |
| --- | --- | --- |
| Startup | Has the application finished starting up? | Kubelet restarts the container if threshold exceeded |
| Readiness | Can the Pod handle requests right now? | Pod is removed from traffic endpoints |
| Liveness | Is the process alive and able to continue running? | Kubelet restarts the container if threshold exceeded |

In Backstage's new backend system starting in version 1.29, the Root Health Service exposes:

- `/.backstage/health/v1/readiness`: backend is ready to serve requests.
- `/.backstage/health/v1/liveness`: process/backend is alive.

In older backends or customized apps, endpoints may differ. Verify the endpoints actually present in your Backstage version before configuring probes. Do not assume `/healthcheck` or a Helm chart default path exists in every app.

Example configuration:

~~~yaml
containers:
  - name: backstage
    image: ghcr.io/my-business-shop/devops-backstage@sha256:REPLACE_WITH_RELEASE_DIGEST
    ports:
      - name: http
        containerPort: 7007
    startupProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      periodSeconds: 10
      failureThreshold: 30
      timeoutSeconds: 2
    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: http
      periodSeconds: 5
      failureThreshold: 3
      timeoutSeconds: 2
    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      periodSeconds: 10
      failureThreshold: 3
      timeoutSeconds: 2
~~~

Values here are starting points to tune for actual startup times and load. `startupProbe` gives the application enough time to start before liveness/readiness take over. Readiness should reflect request-serving ability; liveness should catch wedged or non-progressing processes.

Never tie liveness directly to all external services like SCM, search, or the database if a transient outage would cause all Pods to restart in a loop. That creates restart storms and amplifies load on struggling dependencies. Readiness can check mandatory dependencies if the app cannot serve requests without them; optional integrations should be monitored independently.

### 6.1. Graceful termination

When Kubernetes replaces a Pod, the old process needs time to stop accepting traffic and finish active requests:

- Set `terminationGracePeriodSeconds` large enough for in-flight requests/jobs to finish.
- Ensure the app handles `SIGTERM` and closes HTTP servers, connection pools, and workers.
- Do not start new work during shutdown.
- Verify readiness/endpoint removal when the Pod terminates.
- Avoid drain windows shorter than the longest permitted request.

For background tasks, distinguish tasks that can safely retry from those needing checkpoints. A Pod terminated mid-execution must not leave half-finished data without a recovery path.

## 7. Running migrations alongside a release

Migrations alter schemas or transform data. Deployment workflows must define where and when migrations run.

### 7.1. Dedicated migration job

For multi-replica production, a dedicated migration job is usually easier to control:

~~~mermaid
flowchart TD
  A["Backup / preflight"] --> B["Run one migration job"]
  B --> C{"Migration succeeded?"}
  C -- "No" --> D["Stop rollout and investigate"]
  C -- "Yes" --> E["Verify schema and old-app compatibility"]
  E --> F["Roll out new Backstage image"]
  F --> G["Readiness + smoke tests"]
  G --> H["Backfill / verify data"]
  H --> I["Observe and close release"]
~~~

The migration job must use the exact tested migration artifact/release, have its own timeout and logs, and execute once against the target database. If the job fails, halt rolling out code dependent on the new schema.

### 7.2. Migrations during plugin startup

Some plugins invoke Knex migrations during initialization. In that case:

- Identify which plugins run migrations and whether migrations are idempotent.
- Check locking behavior of the migration framework.
- Avoid launching multiple concurrent startup migration processes unless the chart/plugin is built for it.
- Configure `Recreate` or `RollingUpdate` with `maxSurge: 0` per Backstage chart guidance when guaranteeing a single Pod at a time is needed.
- Watch startup durations and readiness timeouts.

Migration locks are an important safeguard, yet do not replace release coordination. Two app versions can still clash with a new schema even when only one process runs migrations.

### 7.3. Contract only after the compatibility window ends

Never drop old columns/tables in the very first release shifting code to a new schema. Contract only when:

1. No Pods, workers, or jobs run the old code.
2. No clients or reporting processes read the old structure.
3. Backfills are complete and data is reconciled.
4. No features require fallback.
5. The rollback window for the old app has passed.
6. Backup/restore policies satisfy retention rules.

If any of these conditions are unmet, keep the schema compatible and defer contraction.

## 8. Verifying data after deployment

After rollout, prove that both the application and data behave properly. Passing readiness only proves the backend satisfies health policies; it does not confirm business data migrated cleanly.

### 8.1. Verifying migration state

Inspect the migration ledger and schema state using an operations account with proper permissions. With Knex, migration history is typically stored in `knex_migrations`, though table names and schemas may be customized by plugins.

Verify:

- Required migrations have been applied.
- No unexpected pending migrations exist.
- No abnormal locks are held.
- Expected tables, columns, indexes, and constraints exist.
- No duplicate migrations or incomplete batches exist.

Never manually edit the migration ledger just to make status appear complete. If the ledger diverges from the actual schema, investigate and reconcile before proceeding.

### 8.2. Verifying data integrity

Select checks tailored to the specific change:

| Check | Example |
| --- | --- |
| Row count | Compare release/entity counts before and after migration |
| Nullability | Count rows still missing values in the new column |
| Mapping | Compare old and new column values after backfill |
| Uniqueness | Find duplicates before enabling a unique constraint |
| Referential integrity | Check foreign keys or owner/component relations |
| State transition | Verify new statuses map accurately from old statuses |
| Recent writes | Create and read back a test record via API |

Example query checking a newly backfilled column:

~~~sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(environment) AS rows_with_new_value,
  COUNT(*) FILTER (WHERE environment IS NULL) AS rows_missing_value
FROM release_history;
~~~

This uses PostgreSQL syntax. Adapt queries for your actual database engine and run only against tables/fields owned by the deployed plugin. Never export sensitive data into logs or reports.

If dual-writing, reconcile values across both columns on a representative dataset:

~~~sql
SELECT COUNT(*) AS mismatched_rows
FROM release_history
WHERE environment IS DISTINCT FROM environment_name;
~~~

Expected results depend on normalization rules. When transformations apply, compare after applying the mapping rather than expecting byte-for-byte equality.

### 8.3. Smoke testing Backstage flows

Once Pods are Ready, test critical flows using a test user or test service account:

1. Sign in via the authentication provider.
2. Open a known Catalog entity and check metadata, owner, and relations.
3. Search for a component and verify results.
4. Open TechDocs for a documented component.
5. Run a safe Software Template against a test repository.
6. Inspect task logs and publish outputs.
7. Verify CI/CD plugins read build/deploy statuses.
8. Verify Kubernetes plugins read permitted clusters/namespaces.
9. Verify internal plugins access existing data.
10. Confirm test writes can be read back and cleaned up.

Never run smoke tests that create production repositories, trigger production deployments, or delete production resources. Prepare controlled test fixtures and targets.

### 8.4. Before/after comparison

Capture a pre-rollout baseline and compare post-rollout:

- Catalog entity counts and processing errors.
- Scaffolder task successes/failures.
- HTTP 4xx/5xx rates and per-plugin latency.
- Database connection counts, query latency, and lock waits.
- Search indexing lag and query results.
- Running or pending background task counts.
- Authentication, permission, and external integration errors.

Backstage exposes metrics for Catalog processing and Scaffolder tasks; exact names vary by plugin/version. Compare identical time windows and watch for traffic shifts to avoid false conclusions.

## 9. Rollout commands and observation

The commands below illustrate observing a Kubernetes Deployment. If your organization uses Helm/GitOps, update manifests via reviewed managed sources and let controllers apply changes.

~~~sh
kubectl rollout status deployment/devops-backstage -n backstage
kubectl get pods -n backstage -l app=devops-backstage -o wide
kubectl describe deployment/devops-backstage -n backstage
kubectl logs -n backstage <pod-name> --since=15m
kubectl rollout history deployment/devops-backstage -n backstage
kubectl get pods -n backstage -l app=devops-backstage -o jsonpath='{range .items[*]}{.metadata.name}{": "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

If a rollout stalls:

1. Check for Pod `Pending`, `ImagePullBackOff`, or `CrashLoopBackOff`.
2. Inspect readiness/startup probes and container logs.
3. Verify ConfigMap/Secret references and permissions.
4. Check database connectivity, migration errors, and locks.
5. Inspect `Progressing` conditions, ReplicaSets, and Kubernetes events.
6. Determine whether new Pods are receiving traffic.
7. Halt the rollout or recover per the release runbook if data compatibility is affected.

`kubectl rollout undo` only reverts the Deployment to a previous revision. It does not undo database migrations, restore data written in a new format, or automatically revert external configuration.

## 10. Application rollback and data recovery

Rollbacks must be decided based on current schema and data state.

| Scenario | Resolution |
| --- | --- |
| New app fails, schema remains backward-compatible | Roll back app to old digest and keep expanded schema |
| Readiness fails before receiving traffic | Pause rollout, inspect config/dependencies; roll back app if needed |
| New app wrote data in new format | Roll back only if old app understands that format; otherwise forward-fix |
| Migration only added nullable column/table | Usually safe to keep new schema when rolling back app |
| Backfill completed | Retain new data if compatible; check mapping before changing app |
| Contract already dropped old column | Do not roll back to an app reading that column without restoring schema |
| Data written incorrectly or lost | Halt related writes, evaluate restore/repair, reconcile audits |

### 10.1. Roll back app first, schema later

During the expand phase, the new schema still retains old structures, so rolling back the app usually only requires switching the image back to a known digest. This is why contracting should never occur in the same release as the initial code switch.

If the schema was already contracted or new data is incompatible with the old app, rolling back the app can worsen the outage. In that case:

- Keep traffic on a version able to read the current schema if available.
- Prefer a forward-fix to restore compatibility.
- If a database restore is required, explicitly assess data lost after the backup point.
- Run down migrations only when you understand their data impact and have tested on a copy.

### 10.2. Roll-forward

Rolling forward releases a hotfix version or supplemental migration to bring the system back to a valid state. This is often safer once migrations have written new data or performed irreversible operations.

Every restore/repair action must record:

- Timestamp and release ID.
- Before/after image digests.
- Before/after schema states.
- Backup/snapshot used.
- Scope of affected data.
- Integrity check and smoke test results.

Never use `down` or `rollback --all` as a knee-jerk reaction in production.

## 11. Keeping frontend, backend, and configuration aligned

Backstage frontend and backend are usually built into the same release image, yet browsers may serve cached static assets while the backend has already updated. If API responses or config contracts break compatibility, users could load an old frontend against a new backend.

When releasing:

- Keep API contracts compatible across cache/rollout windows.
- Use asset hashing/versioning and appropriate cache policies.
- Avoid renaming API fields or enums still used by older frontends.
- If frontend/backend deploy separately, define a version compatibility matrix.
- Confirm public/frontend config contains no secrets and stays aligned with backend config.

Configuration is also part of the release. A database-compatible image can still fail to start if a config key was removed, a secret reference is wrong, or a callback URL changed before the provider updated.

## 12. Background tasks and multiple replicas

The Backstage backend can run Catalog processing, Scaffolder tasks, schedulers, and plugin workers. When rolling out multiple replicas, understand which tasks run per instance and which coordinate via database/locks.

Before scaling replicas or canarying:

- Verify tasks have proper locking/coordination mechanisms.
- Never let the same event execute twice if handlers are not idempotent.
- Ensure old and new tasks share compatible payloads/schemas during overlap.
- Verify running jobs can complete or resume after Pod termination.
- Monitor retries, queue depth, and dead-letter/error states if applicable.
- Never drop old task tables/states while prior-version workers still read them.

If changing payload or task state formats, use versioned payloads or multi-version readers before switching writers.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| New Pod Ready but APIs return data errors | Readiness checks only backend; migration/backfill incomplete | Run data integrity checks and check migration state |
| Old Pod errors after migration | Migration dropped/renamed old structures too early | Keep schema backward-compatible or forward-fix |
| Rolling update spawns multiple Pods running migrations | Migrations run at startup and `maxSurge` permits overlap | Use a dedicated migration job or compatible update strategy |
| New Pod in `CrashLoopBackOff` | Missing config key, DB connection error, or failed migration | Check startup logs, config, and DB |
| Readiness fails while liveness passes | Backend not ready or mandatory dependency unavailable | Inspect readiness details and dependencies |
| Liveness restarts repeatedly during DB outage | Liveness depends on database/external API | Decouple process health from dependency readiness |
| Rollout stalled | New Pod not Ready, image pull failure, or resource shortage | Check Deployment conditions, events, probes, and capacity |
| Catalog entity count drops | Processing errors, bad migration mapping, or filter change | Compare baseline, logs, and source data |
| Search returns stale results | Index not rebuilt or indexing lag | Watch indexing task and rebuild per runbook |
| Duplicate Scaffolder tasks | Two schedulers/workers processing or non-idempotent retry | Check locks, task state, and deduplication |
| App rollback still fails | Schema already contracted or data format changed | Evaluate forward-fix/restore instead of blind repeated rollbacks |
| Database overloaded during rollout | Surge replicas raise connections and query load | Reduce surge, tune pools, and roll out in batches |
| Smoke tests pass yet users hit errors | Tests miss auth, caching, plugins, or permission groups | Expand tests across key personas and plugins |

### Diagnostic workflow

1. Record release ID, image digest, Git SHA, and schema version.
2. Identify which Pods run old/new versions and which receive traffic.
3. Check Deployment conditions, readiness, liveness, and events.
4. Read backend logs by plugin and correlation ID.
5. Compare migration history against actual schema.
6. Check nullability/mapping/constraints and newly written data.
7. Determine whether an app rollback is compatible with the current schema.
8. Choose rollback, forward-fix, or restore per the runbook.
9. Re-run smoke tests and integrity checks before opening full traffic.

## 14. Hands-on exercise

**Scenario:** DEVOPS_BACKSTAGE runs three Backstage backend replicas behind a Kubernetes Service using external PostgreSQL. Release v1 stores release environments in column `environment_name`. Release v2 adds column `environment`, modifies a Catalog plugin, and updates SCM configuration. Currently the deployment uses default `RollingUpdate`.

**Requirements:**

1. Write a release contract containing image digest, source revision, app version, schema version, config revision, and backup ID.
2. Determine whether app v1 can run against the schema after v2's migration.
3. Design an expand migration adding a nullable `environment` column.
4. Update app v2 to read with fallback and dual-write consistently.
5. Execute the migration via a dedicated job and verify migration history.
6. Backfill old rows in batches; compare values between the two columns.
7. Configure `RollingUpdate` with appropriate readiness/startup/liveness probes.
8. Verify health endpoints for the exact Backstage version in use.
9. Roll out a canary or subset of Pods and monitor error rates, latency, and DB load.
10. Run smoke tests for Catalog, TechDocs, Scaffolder, SCM integration, and authentication.
11. Reconcile entity counts, task states, and release records before/after.
12. Test rolling back app v2 to v1 while schema S2 still retains the old column.
13. Design the contract migration only after zero v1 instances remain and the rollback window ends.
14. Write runbooks for failed migrations, readiness failures, stalled rollouts, and data mismatches.

**Completion criteria:** at no point does app v1 hit a schema missing the old column; migrations run strictly under controlled processes; new Pods accept traffic only when Ready; data is reconciled post-rollout; app rollback does not require schema rollback during the expand phase.

## 15. Pre- and post-deployment checklist

### Before deployment

- [ ] Release contract includes image digest and source revision.
- [ ] Application version and required schema version are recorded separately.
- [ ] Backward/forward compatibility verified between app versions.
- [ ] Migrations and backfills have an explicit execution order.
- [ ] Backups/snapshots confirmed with a tested restore procedure.
- [ ] Config schemas, environment variables, and secret references validated.
- [ ] SCM, auth, Kubernetes, and cloud integrations verified.
- [ ] Rollout strategy matches the migration lifecycle.
- [ ] If migrations run on startup, concurrent Pod startup is controlled.
- [ ] Startup/readiness/liveness probes point to existing endpoints.
- [ ] Resource/connection capacity accommodates surge replicas.
- [ ] Rollback target and schema compatibility criteria are documented.

### After deployment

- [ ] Rollout status completed and all desired Pods are Ready.
- [ ] Pod `imageID` matches the released digest.
- [ ] No unexpected pending migrations or abnormal locks exist.
- [ ] Row count, nullability, mapping, and constraint checks pass.
- [ ] Catalog, Search, TechDocs, and Scaffolder operate properly.
- [ ] Authentication and permissions function across user groups.
- [ ] SCM/CI/CD/Kubernetes integrations operate properly.
- [ ] Background tasks are neither duplicating nor stalled.
- [ ] HTTP error rates, latency, and database load remain within thresholds.
- [ ] No data mismatches or unexpected processing error spikes exist.
- [ ] Release records and deployment records are updated.
- [ ] Contract migration is deferred until the compatibility window closes.

## 16. Key takeaways

Deploying Backstage updates involves coordinated changes across the application, schema, configuration, and dependencies. During rolling updates, old and new apps can access the database concurrently; therefore, the schema must stay compatible with both. Prepare schemas using expand–migrate–contract, execute migrations controllably, use readiness to gate traffic, and verify data via migration state, integrity checks, and plugin smoke tests. Deployment rollbacks only change images and do not restore databases. In DEVOPS_BACKSTAGE, release contracts, rollout gates, monitoring, and runbooks ensure each upgrade preserves Catalog data, TechDocs, Scaffolder, and integration states while keeping the portal available to developers.

## References

- [Backstage — Deploying Backstage to production](https://backstage.io/docs/next/golden-path/deployment/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage — Root Health Service](https://backstage.io/docs/next/backend-system/core-services/root-health/)
- [Backstage Helm Chart — Deployment strategy and probes](https://github.com/backstage/charts/blob/main/charts/backstage/values.yaml)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Managing Workloads](https://kubernetes.io/docs/concepts/workloads/management/)
