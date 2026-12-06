# Orchestrating Controlled Data Initialization and Migrations

## Why does data initialization need a dedicated workflow?

A Kubernetes application may need to prepare data before serving requests: creating schemas and tables, adding indexes, initializing default configurations, seeding reference data, backfilling old data, or upgrading database structures for a new application version. These tasks are commonly referred to as initialization and migration.

They have a different lifecycle from API or worker processes. An API can run multiple replicas and be rolled out or restarted at any time. A migration typically needs to run per release version, in order, with concurrency control, and with exact visibility into whether it has finished. If every Pod runs migrations on startup, multiple replicas may apply the same change simultaneously, contend for locks, or prolong rollouts.

In Kubernetes, init containers, Jobs, release pipelines, or specialized migration tools can orchestrate these tasks. The choice depends on the scope of work:

- Per-Pod preparation, such as creating directories or downloading local configuration files: use an init container.
- Initializing or updating shared data once per release: use a Job or a migration step in the pipeline.
- Large, long-running, or checkpointed backfills: use a dedicated Job/workflow capable of resuming after interruption.
- Waiting for dependency readiness: use bounded application-level retries or an appropriate check step; do not turn waiting for the database into repeated migrations.

The goal is to ensure tasks run at the right time, remain observable, resume safely after failure, and stay compatible with application versions coexisting during a rollout.

## Distinguishing init containers from migration Jobs

Init containers run inside the same Pod as application containers. Regular init containers run sequentially; application containers only start after all init containers complete successfully. When a Pod is recreated, init containers can run again.

This makes init containers suitable for per-Pod preparation, but not as a "run exactly once across the entire Deployment" mechanism. If a Deployment has five replicas, each Pod may run the same init container. Whenever a Pod is replaced, that work can run again.

A Job is a workload controller designed for tasks that run to completion. A Job creates Pods to achieve a configured number of completions; the controller tracks success/failure and can create retry Pods. A Job with `completions: 1` and `parallelism: 1` fits a once-per-release migration, yet the application must still enforce idempotency and database locking because retries, network errors, or two concurrent releases can trigger the same task again.

| Criterion | Init container | Migration Job |
|---|---|---|
| Scope | Per Pod | A task tracked by a controller |
| Timing | Before application containers in the Pod | According to release schedule or workflow |
| When Pod/Deployment scales | May run for every new Pod | Does not re-run just because the API adds replicas |
| Retries | Kubelet retries the init container per Pod lifecycle | Job controller creates retry Pods per Job policy |
| Suitable for | Preparing filesystems, fetching small artifacts, bounded dependency checks | Schema migrations, shared seed data, one-off or batch tasks |
| Limitations | Creates no global barrier across Pods | Requires coordinating timing, privileges, locks, and cleanup |

For example, an init container can create `/work` on an `emptyDir` before the application runs. However, if an init container executes `ALTER TABLE` on a shared database, each replica could execute that statement simultaneously. For schema migrations, a Job awaited by the pipeline is typically much easier to control.

## Types of initialization and migration tasks

Not all data preparation tasks should be lumped into a single migration script.

| Task type | Example | Typically appropriate orchestration |
|---|---|---|
| Per-Pod preparation | Creating temporary directories, rendering config files, loading local models/caches | Init container |
| Schema bootstrap | Creating initial schemas, tables, constraints, and indexes | Migration Job or release pipeline |
| Schema migration | Adding columns, changing indexes, converting data types | Versioned, locked, compatibility-checked migration Job |
| Reference data seeding | Adding country codes, default statuses, or standard catalogs | Idempotent, versioned, or upsert-based Job |
| Tenant bootstrap | Creating initial schemas/records for a new tenant | Per-tenant Job or workflow with locks and completion state |
| Data backfill | Recomputing fields, migrating legacy data into new structures | Batched, checkpointed, rate-limited Job |
| Data repair/reconciliation | Reconciling data or fixing corrupted records | Dedicated task with dry-run, audit, and proper approval |
| Dependency wait | Waiting for database connections or broker readiness | Bounded retries in the app or a preflight step |

A "data initialization" operation can produce business side effects. For example, seeding sample data in a test environment might delete or overwrite data if the script does not distinguish environments. Production tasks must explicitly define data scope, execution conditions, and allowed modification privileges.

## Coordinating order between migrations and application rollouts

Kubernetes reconciles multiple resources independently. Submitting a Deployment and a Job in the same `kubectl apply` call creates no guarantee that the Job will finish before the Deployment starts new Pods. The API server accepts the objects; controllers process them asynchronously.

For migrations required before a new application version, the pipeline or GitOps workflow must enforce an explicit barrier:

1. Verify the target release, cluster, namespace, and database.
2. Check current schema version, access permissions, capacity, and backup/restore status as required.
3. Create the migration Job named for the release or migration version.
4. Wait for the Job to reach the `Complete` condition within a defined timeout.
5. If the Job fails or times out, halt the rollout and collect logs/events.
6. Deploy the new Pod template only after the migration meets gate criteria.
7. Monitor the rollout, readiness, and application metrics.
8. Run backfills or post-migration steps separately if they are long-running or do not need to block the rollout.

```mermaid
flowchart TD
    A[Release created] --> B[Database and schema preflight]
    B --> C[Create migration Job]
    C --> D{Job Complete?}
    D -->|No, error or timeout| E[Halt rollout and investigate]
    D -->|Yes| F[Deploy new application version]
    F --> G[Monitor Deployment and readiness]
    G --> H{SLIs and functionality healthy?}
    H -->|No| I[Roll back app or forward-fix per plan]
    H -->|Yes| J[Backfill / post-checks if remaining]
    J --> K[Record schema version and release]
```

Crucially, migrations and rollouts can have different failure policies. If the migration does not complete, the pipeline should stop before running code that depends on the new schema. If the migration has already committed but the application rollout fails, do not blindly run a reverse migration; you must know whether the new schema is compatible with the old version.

## Why should migrations not run inside every starting container?

Suppose a Deployment has six replicas and each API container runs `migrate up` before starting the server. During a rollout, Kubernetes may create surge Pods. Multiple containers will connect to the database simultaneously and inspect unapplied migrations at the same time.

The risks include:

- Two processes read unapplied migrations together and attempt to apply them concurrently.
- DDL locks force one process to wait on another, extending startup time.
- Every Pod restart runs unnecessary checks or operations.
- When the database suffers a transient error, all new Pods start slowly and the rollout can stall.
- A long migration consumes startup time and causes health probes to fail.
- Old and new Pods run simultaneously during a rolling update and may expect different schemas at the same time.
- Migration errors are buried in application startup logs rather than tracked as a distinct release task.

If a migration library has strong locking and tracking, concurrent invocations from multiple processes can be serialized. Still, that does not make migrations an appropriate responsibility for each replica. A separate task provides cleaner control over privileges, timeouts, logs, retries, release gates, and history.

Init containers remain useful for Pod-local prerequisites. If checking a dependency before running the application, use a lightweight check with a timeout and backoff; do not put full schema migrations into every replica's init container.

## Designing a controlled migration Job

A migration Job should have one completion, one active Pod at a time, an overall timeout, and bounded retries. For example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-r42
  namespace: production
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/component: migration
    app.kubernetes.io/version: "2.4.0"
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 900
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/component: migration
    spec:
      restartPolicy: Never
      serviceAccountName: orders-migration
      containers:
        - name: migrate
          image: registry.example.com/orders-api:2.4.0
          command: ["/app/orders-api"]
          args: ["migrate", "up"]
          env:
            - name: DB_HOST
              value: orders-db.production.svc.cluster.local
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: password
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Image names, ServiceAccounts, Secrets, and values are examples. The Job uses the same release image to guarantee the migration binary matches the expected schema version. Migration credentials should be separated from regular runtime credentials; migrations may require elevated DDL privileges, while the API only needs business read/write permissions.

### Meaning of key fields

| Field | Effect |
|---|---|
| `completions: 1` | Requires one successful completion |
| `parallelism: 1` | Allows at most one Pod active in parallel under Job orchestration |
| `backoffLimit: 2` | Limits retries before the Job is considered failed per retry policy |
| `activeDeadlineSeconds: 900` | Caps total time the Job is allowed to run |
| `ttlSecondsAfterFinished: 86400` | Allows the TTL controller to clean up finished Jobs after the specified interval |
| `restartPolicy: Never` | When the container exits, the Pod does not restart the container in place; the Job controller can create a retry Pod |
| `serviceAccountName` | Selects the Pod's Kubernetes identity if access to in-cluster APIs or resources is needed |

`parallelism: 1` only limits concurrency within that Job's orchestration. It is not a distributed database lock and does not stop another Job or another release pipeline from running the same migration. A Job can also be retried after an error or unknown state. Therefore, migrations must be safe to re-run, with tracking and locking at the database or migration framework layer.

`activeDeadlineSeconds` caps the Job's overall active duration and takes precedence over the retry limit. When exceeded, the Job is marked failed. The value must be large enough for normal migrations without letting tasks hang indefinitely.

`ttlSecondsAfterFinished` helps clean up finished Jobs; if logs or audit records must be kept longer, ship logs and results to observability or release records before the Job is deleted. Do not rely on remaining Pods/Jobs as the sole migration history store.

### Waiting for Job completion before rollout

The pipeline can wait for Job status:

```bash
# Create the migration Job for a specific release
kubectl apply -f orders-db-migrate-r42.yaml

# Wait for the Job to reach Complete condition
kubectl wait --for=condition=complete \
  job/orders-db-migrate-r42 \
  -n production \
  --timeout=15m

# If successful, proceed with updating the Deployment
kubectl set image deployment/orders-api \
  api=registry.example.com/orders-api:2.4.0 \
  -n production

kubectl rollout status deployment/orders-api \
  -n production --timeout=10m
```

If `kubectl wait` times out or the Job reaches `Failed`, the pipeline must stop before the application update step. Then inspect `kubectl describe job`, Pod events, and container logs. Do not blindly re-run the same Job before knowing whether the migration partially committed.

Note: `kubectl wait --for=condition=complete` only waits for the `Complete` condition; if the Job transitions to `Failed` earlier, this command typically keeps waiting until timeout. Production pipelines should watch both `Complete` and `Failed` conditions (via a watcher or bounded polling) so failures are reported promptly rather than waiting out the entire timeout.

## Idempotency and migration tracking

An idempotent task can be executed again without altering the final result in unexpected ways. This property matters because Jobs retry, Pods can be replaced, and clients may not know whether a prior run finished.

For schema migrations, migration frameworks usually record applied versions in a metadata table, such as `schema_migrations`. Each migration has a unique version; the runner checks versions, applies changes, and records status according to framework rules.

Example simple tracking table:

```sql
CREATE TABLE schema_migrations (
    version       VARCHAR(128) PRIMARY KEY,
    applied_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    checksum      VARCHAR(128) NOT NULL
);
```

`version` prevents re-applying completed migrations; `checksum` detects if a migration file was modified after running. Do not edit old migration files already applied in production without a compatible amendment procedure; create a new migration so history stays reproducible.

For seed data, use stable business keys and upsert operations when appropriate:

```sql
INSERT INTO order_statuses (code, display_name)
VALUES ('PENDING', 'Pending processing')
ON CONFLICT (code)
DO UPDATE SET display_name = EXCLUDED.display_name;
```

Upserts are only appropriate if updating `display_name` is the desired behavior. Do not overwrite user-managed data with a seed script that re-runs on every release. Distinguish immutable system data from configuration data editable by administrators.

Idempotency is more than "check if table exists." A migration might create a table successfully and fail before creating an index; a subsequent run needs to know what completed and how to resume. For non-transactional DDL or external operations, maintain checkpoints and sufficiently granular state to continue safely.

## Preventing two releases from running migrations concurrently

`parallelism: 1` does not prevent two different Jobs from targeting the same database. Two pipelines might simultaneously create `orders-db-migrate-r42` and `orders-db-migrate-r43`, or run from two release branches. Serialization is needed at both the release layer and the database layer.

Common measures:

- **Release concurrency lock:** the pipeline allows only one release targeting the same database to run migrations at a time.
- **Database advisory lock or migration lock:** the migration runner acquires a lock before reading/applying schema versions and releases it when finished.
- **Unique migration version:** the tracking table has a primary key on `version` to prevent duplicate entries.
- **Transactions:** if the database supports transactional DDL for the required operations, wrap changes and tracking in the same transaction.
- **Lock timeout:** do not wait indefinitely if another migration is running; report a clear status for the pipeline to handle.

Example PostgreSQL application-level advisory lock to serialize runners:

```sql
-- Illustrative example; runner must hold the same session/connection during migration
SELECT pg_advisory_lock(4815162342);

-- Check schema_migrations and apply missing migrations

SELECT pg_advisory_unlock(4815162342);
```

Advisory locks depend on database and session/connection semantics. If the connection drops, session-level locks are released; the runner must handle uncertainty about how far the migration committed. In production, use a migration library with built-in locking or carefully implement transactions/locks rather than simply pasting two SQL statements into a script.

## Expand-and-contract to preserve compatibility during rolling updates

During a rolling update, old and new Pods may run concurrently for a period. Consequently, the new schema must remain compatible with both versions during the transition window.

The **expand-and-contract** pattern splits breaking changes into phases:

1. **Expand:** add new columns/tables/indexes while old code continues working.
2. **Deploy compatible code:** roll out the new version able to read/write in a way compatible with both old and new schemas.
3. **Backfill:** migrate old data in batches, with checkpoints and verification.
4. **Switch reads/writes:** switch the application to the new structure once data is ready.
5. **Observe:** monitor errors, data discrepancies, and clients still using old fields.
6. **Contract:** in a later release, once no old code remains, drop old columns or constraints.

```mermaid
flowchart LR
    A[Old schema] --> B[Expand: add new structure]
    B --> C[Code compatible with both schemas]
    C --> D[Batched backfill]
    D --> E[Switch reads/writes to new structure]
    E --> F[Monitor and verify]
    F --> G[Contract in a later release]
```

Do not combine expanding, switching all code, and dropping old columns in the same release if old Pods remain running during the rolling update. Old Pods may query the just-dropped column or write data out of sync with the new code.

### Example: renaming a column

Suppose table `customers` has column `full_name` and needs to move to `display_name`:

- Release A: add `display_name`, keep `full_name`.
- Release B: application writes both columns or performs controlled dual-writes; backfill old rows.
- Release C: application reads `display_name`, keeping compatibility during an observation period.
- Release D: after confirming no old versions remain, stop writing `full_name`.
- Release E: drop `full_name` in a separate migration.

Dual-writes can cause drift if one column succeeds and the other fails. If using dual-writes, place them in the same transaction or add reconciliation. For major changes, a controlled mapping/trigger layer can be used during the transition.

## Large data backfills should not block the entire rollout

Schema migrations are usually short, whereas backfills can process millions or billions of rows. Running a backfill in a single long-lived Job can tie up connections, IOPS, and locks for hours; if the Job restarts, starting over from the beginning can be costly.

A safe backfill should:

- Partition work into bounded batches, e.g., by primary key or time range.
- Save a checkpoint after each committed batch.
- Be safe to re-run a batch without duplicate side effects.
- Throttle speed based on CPU, IOPS, lock wait, and database load.
- Expose metrics for progress, succeeded/failed records, and estimated remaining time.
- Support pause/resume and controlled stopping.
- Include reconciliation queries verifying old and new data match.

Example processing with keyset pagination:

```sql
SELECT id, legacy_value
FROM customer_records
WHERE id > :last_processed_id
ORDER BY id
LIMIT 500;
```

After updating a batch successfully, persist `last_processed_id` in the checkpoint within the same transaction or via a mechanism guaranteeing no gaps. Keyset pagination is generally more stable than offset pagination on large tables, though checkpoint selection must account for newly inserted rows, concurrent updates, and changing filter conditions.

Backfills should be separated into their own Job/workflow if they can run after compatible code is deployed. That allows rolling out the application first and migrating data gradually without holding the release gate open too long. If the new code cannot work until backfill completes, enforce an application-level readiness/feature gate and a clear state-transition process.

## Transactional vs. non-transactional migrations

Some databases allow many DDL statements inside transactions; some DDL operations or migration tools cannot roll back cleanly. Transactional capability depends on the database engine and the specific statement.

Before running a migration, know:

- Can the DDL run inside a transaction?
- If an error occurs midway, which changes have already committed?
- Does index creation lock the table or impact write traffic?
- Are online/concurrent operations supported?
- Can the migration be split into smaller steps?
- How can state be verified before and after execution?

For example, PostgreSQL supports `CREATE INDEX CONCURRENTLY` to reduce write lock duration compared to standard index creation, but this statement cannot run inside a transaction block. If it fails, it can leave behind an `INVALID` index that must be inspected and handled. Therefore, migrations must account for statement-specific behavior rather than assuming an entire SQL file rolls back atomically.

For non-transactional migrations, design each step to resume safely: check state before creating, verify objects afterward, save checkpoints, and handle partial states. Never automatically delete data or partially created objects before assessing impact.

## Access permissions and security for migration tasks

Migration Jobs typically require higher privileges than runtime applications. An API only needs `SELECT/INSERT/UPDATE` on certain tables, while migrations need to create tables, indexes, or alter schemas. Do not grant DDL accounts to every API replica merely because a startup script runs migrations.

Privilege design should separate:

- **Runtime credentials:** least privilege for the application to serve requests.
- **Migration credentials:** DDL and DML privileges required for migrations, granted only to the Job/pipeline and revoked or rotated per policy.
- **Bootstrap/admin credentials:** higher privileges for initial administrative setup; never mounted permanently into workloads.

Required practices:

- Retrieve credentials from Secrets or a secret manager; never embed passwords in images, public manifests, or logs.
- The Job's ServiceAccount should only have necessary Kubernetes API permissions; if the Job only connects to the database, disable automatic ServiceAccount token mounting.
- Restrict egress to the database and verify TLS.
- Use appropriate namespaces and NetworkPolicies.
- Log migration version, release ID, timestamp, result, and actor; never log credentials or sensitive data.
- Control who is authorized to create Jobs with migration images/commands and corresponding Secrets.

Permission to create Pods or Jobs in a namespace can indirectly allow using mounted Secrets. Therefore, RBAC and admission policies must restrict who can modify `serviceAccountName`, volumes, images, and commands on migration Jobs.

## Observing, alerting, and diagnosing migration Jobs

A migration is an operational workload and should be monitored like a release component:

- Job `Complete` vs. `Failed`.
- Retry counts and Pod termination reasons.
- Overall and per-step migration duration.
- Database lock wait, connection count, transaction duration, and replication lag.
- Schema version before and after.
- Backfilled record count, checkpoints, and error counts.
- Pod scheduling, image pulls, Secret mounts, and network connections.

Useful commands:

```bash
# View Job and completion status
kubectl get jobs -n production
kubectl describe job orders-db-migrate-r42 -n production

# View Pods created by the Job
kubectl get pods -n production \
  -l app.kubernetes.io/component=migration -o wide

# Read migration logs
kubectl logs job/orders-db-migrate-r42 -n production

# View namespace events
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Wait for Job completion
kubectl wait --for=condition=complete \
  job/orders-db-migrate-r42 -n production --timeout=15m
```

If a Job fails to complete, classify the error before retrying:

| Symptom | Possible cause | Remediation |
|---|---|---|
| Pod `Pending` | Insufficient resources, taints/affinity, quota, or no matching node | Check Pod events and capacity; do not create duplicate Jobs |
| `ImagePullBackOff` | Wrong image/tag/digest, registry, or credentials error | Verify artifact and `imagePullSecret` |
| `CreateContainerConfigError` | Missing Secret/ConfigMap or wrong key | Check config references and Secret read permissions |
| Container exits early | Wrong command, migration binary error, or missing DB config | Read logs and exit code |
| Connection timeout | DNS, NetworkPolicy, firewall, TLS, or unready database | Check network path and dependency health |
| Lock timeout | Another migration holds the lock or a transaction is stuck | Identify owner/transaction; avoid killing sessions arbitrarily |
| Job exceeds `activeDeadlineSeconds` | Migration took longer than expected or blocked on locks/I/O | Check progress and commit state before re-running |
| Job `Failed` after retries | Repeated error or `backoffLimit` reached | Check schema state and migration tracking before creating a new Job |

Do not immediately delete failed Jobs/Pods when logs and events are needed for investigation. If using TTL cleanup, ensure logs have been shipped to centralized observability before objects are deleted.

## Application rollback and data migration rollback are two different decisions

Rolling back a Deployment reverts the Pod template to an earlier revision, but does not automatically restore the database. A committed migration may have added columns, transformed data, or dropped fields. Running a reverse migration may be unsafe or unable to recover lost data.

For schema changes, prefer backward-compatible forward migrations and roll-forward fixes when errors occur. If an application rollback is needed, the expanded schema remains intact so the old version can keep running. Only contract/drop old data after confirming no old versions or consumers depend on it.

Before destructive migrations, evaluate backups, point-in-time recovery, RPO/RTO, and test restores. Backups are only useful when restore capability has been verified. For data that can be recomputed, consider backfill or reconciliation rather than restoring the entire database and losing newer transactions.

A rollback decision must answer:

- Is the old version compatible with the current schema?
- Which data did the migration alter or delete?
- Is it safer to roll forward with a corrective migration?
- If restoring a backup, how will transactions created after the backup point be handled?
- Can two application versions run concurrently during the transition?

## Common orchestration patterns

### Pattern 1: migrate first, roll out after

Suitable for backward-compatible schema changes that execute quickly and must complete before new code starts. The pipeline creates a Job, waits for `Complete`, and then updates the Deployment.

### Pattern 2: expand, compatible rollout, backfill, and contract later

Suitable for large changes or high data volumes. The migration expands the schema first; new code handles both formats; backfill runs separately; old structure removal happens in a future release.

### Pattern 3: init container for per-Pod preparation

Suitable for creating directories, rendering configs, or downloading local artifacts. Tasks must be safe to re-run and must not execute shared migrations with non-idempotent side effects.

### Pattern 4: checkpointed Job/workflow for long backfills

Suitable for batch jobs spanning hours or days. Requires checkpoints, pause/resume, rate limiting, progress metrics, and reconciliation procedures.

## End-to-end scenario: upgrading schema for an orders API

A new API version needs a `delivery_status` column in the `orders` table. The old version continues serving requests during the rolling update. If the migration adds the column and new code starts using it right away, old Pods continue working normally as long as the new column is optional and existing queries remain unchanged.

A safe workflow could be:

1. Release A runs a migration Job adding a nullable `delivery_status` column and an appropriate index.
2. Verify the schema version and index are ready.
3. Roll out an API version that can read the new column while remaining compatible with old data.
4. Run a batched backfill Job to populate `delivery_status` for old orders; persist checkpoints and emit metrics.
5. Reconcile remaining `NULL` records and verify business logic.
6. Roll out the version that relies solely on the new column once data meets requirements.
7. In a later release, add a `NOT NULL` constraint or remove legacy compatibility paths after confirming no old consumers remain.

If the rollout in step 3 fails, the Pod template can be rolled back to the old version because the schema still keeps the old state and the new column has not broken compatibility. There is no need to run a reverse migration to drop `delivery_status`. If the backfill fails, the Job can resume from its checkpoint after determining whether the last batch committed.

## Pre- and post-migration verification procedure

**Before running:**

1. Confirm the exact target database, cluster, namespace, and release ID.
2. Verify the current schema version and that the migration has not already been applied.
3. Review the DDL plan, lock behavior, expected duration, and traffic impact.
4. Check migration privileges, Secrets, networking, quotas, and resource requests.
5. Verify locking mechanisms so no other release runs concurrently.
6. Verify backup/restore readiness when risk warrants it.
7. Define timeouts, backoff, stop conditions, and the responsible owner.

**While running:**

1. Create the Job with an explicit image digest and release ID.
2. Monitor Job conditions, Pod logs, events, and database metrics.
3. Do not create a second Job simply because a pipeline wait command timed out; check the original Job and database state first.
4. On failure, stop per the runbook and determine whether the migration committed fully, partially, or never started.

**After running:**

1. Verify schema version and migration checksum.
2. Inspect altered tables, indexes, constraints, or data.
3. Reconcile row counts and business invariants if a backfill ran.
4. Proceed with rollout only after compatibility conditions are satisfied.
5. Monitor the application, query latency, lock wait, and replication lag.
6. Record release ID, image digest, migration version, timestamps, outcome, and logs.

## Common design mistakes

- **Running migrations in every replica:** creates multiple writers altering schemas concurrently and slows down startup.
- **Assuming Job `parallelism: 1` acts as a global lock:** two different Jobs can still run concurrently; locks are needed at the pipeline/database layers.
- **Assuming Job success means data is correct:** still verify schema versions, data, and business invariants.
- **Retrying migrations without checking state:** can duplicate side effects or run against a partially altered schema.
- **Bundling huge backfills into short migrations:** blocks release gates too long, burdens the database, and is hard to resume after errors.
- **Dropping columns in the same release as new code rollout:** old Pods may still need those columns.
- **Using DDL credentials for the API:** grants every replica privileges far beyond runtime needs.
- **Relying on `kubectl apply` order:** apply does not guarantee a Job finishes before a Deployment starts.
- **Cleaning up Jobs too early:** loses logs and events needed for debugging and auditing.
- **Treating application rollback as data rollback:** Pod templates and database state have separate lifecycles.

## Self-check questions

- Why are init containers unsuitable for running shared schema migrations across every replica?
- When should a Job be used instead of an init container?
- Which aspects of a Job do `completions`, `parallelism`, `backoffLimit`, and `activeDeadlineSeconds` control?
- Why does `parallelism: 1` not replace a database lock or release concurrency lock?
- What failures do migration tracking tables and checksums help prevent?
- When should transactional DDL be used, and when are checkpoints needed for partial migrations?
- How does expand-and-contract keep rolling updates compatible with the schema?
- Why should large data backfills be batched and checkpointed?
- Why does rolling back a Deployment not automatically undo committed migrations?
- After a Job finishes, what must be verified before rolling out the application?

Orchestrating controlled data initialization and migrations requires matching task scope, release ordering, execution privileges, re-run safety, and compatibility across application versions. Init containers handle per-Pod preparation; Jobs and pipelines provide control points for shared tasks; database locks, migration tracking, and idempotency guard against duplicate execution; expand-and-contract keeps schemas compatible during rolling updates. When these layers work together, application updates proceed without multiple replicas mutating shared data concurrently or turning a migration failure into a full-service outage.
