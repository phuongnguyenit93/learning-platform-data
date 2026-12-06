# Evaluating Rollback Conditions and Data Recovery Limits

When a release causes errors, operations teams typically want to revert the application to a previously stable version. For Kubernetes workloads, a Deployment rollback can restore the Pod template to an earlier revision. However, database state, written files, emitted messages, caches, and external services do not automatically revert alongside the application image.

Therefore, two separate questions must be evaluated: **can we revert the application code** and **to what state can modified data be recovered**. Application rollback is usually fast and low-risk if the old version remains compatible with the current schema and data. Data recovery can take time, lose valid transactions created after the restore point, or require business reconciliation. A safe release plan must define rollback conditions, data recovery points, RPO/RTO, and handling of irreversible changes upfront.

## Application Rollback Does Not Equal Data Rollback

Application rollback returns the workload to a prior application artifact and configuration—such as an old image digest or saved Deployment revision. The goal is restoring request-handling behavior.

Data recovery restores a database, volume, or storage system to a defined data state. This may use backups, snapshots, transaction logs, or native database recovery mechanisms. Data recovery can affect valid transactions recorded after the recovery point.

| Action | Component Changed | What Does Not Automatically Revert |
|---|---|---|
| `kubectl rollout undo` on Deployment | Deployment Pod template to prior revision. | Database schema, written rows, published messages, PVC files, changes in external services. |
| Redeploying an old image digest | Application code and runtime artifact. | Data written by the new version or executed migrations. |
| Disabling a feature flag | Code path toggled inside the application. | Side effects that occurred while the flag was on, such as transactions, emails, or sent messages. |
| Restoring a database backup | Database to backup timestamp state or per restore procedure. | Transactions after the backup point without logs to replay; data in external systems. |
| Point-in-time recovery (PITR) | Database to target timestamp using backups and transaction logs. | Side effects outside the database, delivered messages, payments, or sent emails. |

A release can succeed at rolling back the application yet the old version still fails because the schema was altered incompatibly. Conversely, the database may remain intact while the new application has a logic bug and only needs its image rolled back. Identify the affected layer before choosing an action.

```mermaid
flowchart TD
    A[Detect error after release] --> B[Isolate error and blast radius]
    B --> C{Code/config error only?}
    C -->|Yes| D{Old version compatible with current data?}
    D -->|Yes| E[Roll back application]
    D -->|No| F[Disable feature flag or forward fix]
    C -->|No, data corrupted/lost| G[Evaluate backups, snapshots, and transaction logs]
    G --> H{Suitable recovery point?}
    H -->|Yes| I[Restore into isolated environment and verify]
    H -->|No| J[Reconcile and recover from remaining data sources]
    I --> K[Decide data migration or cutover]
    E --> L[Verify app, data, and SLOs]
    F --> L
    K --> L
    J --> L
```

## Conditions to Verify Before Rolling Back

Rollback is safe when the old artifact remains accessible, configuration is compatible, and current data remains within what the old version understands. Evaluate these conditions beforehand:

1. **Old artifact available:** required image digests, charts/packages, and configs still exist, are pullable, and were verified.
2. **Schema compatibility:** the old version can read and write the current schema; new columns, indexes, constraints, and data types do not break old queries.
3. **Data compatibility:** the new version has not written formats or values the old version cannot parse, or a compatibility adapter exists.
4. **Protocol compatibility:** messages, events, cache entries, and inter-service APIs remain compatible when one component reverts.
5. **Controllable side effects:** transactions, notifications, files, and background tasks already triggered will not duplicate or misinterpret state after rollback.
6. **Configuration and credentials:** Secrets, ConfigMaps, feature flags, permissions, and endpoints needed by the old version remain valid.
7. **Workload readiness:** old replicas can start, mount PVCs, and reach readiness within target times.
8. **Data plan:** if data was affected, backup/PITR, restore point, acceptable data loss window, and reconciliation methods are identified.

Do not start a rollback solely because a rollout reports errors. First distinguish whether the root cause is the image, configuration, dependencies, migration, data, or infrastructure. If the cause is an upstream dependency outage, reverting the application may not fix anything.

## Determining Which Changes Are Reversible

Not every change has an equivalent undo operation. Some changes revert by redeploying an artifact; some need a reverse migration; others can only be fixed moving forward.

| Change Type | Reversibility | Key Risks |
|---|---|---|
| Changing Deployment image | Usually can revert to old digest if artifact exists and data is compatible. | Old version incompatible with new schema or protocol. |
| Changing config or feature flag | Usually can reset to prior values. | Side effects already occurred while new config/flag was active. |
| Adding nullable column or new table | Usually tolerated when reverting old app. | Old app may not know the new column; migration remains in schema. |
| Renaming or dropping active column | Hard to revert if old code needs that column. | Data loss or failing old queries. |
| Transforming data in place | Depends on reverse transformation and post-migration data. | Lossy transformation or no exact inverse operation. |
| Emitting external messages/events | Usually cannot recall messages already processed by consumers. | Old consumers cannot read new schema or side effects already occurred. |
| Sending emails, payments, or calling third-party APIs | Cannot erase external events via image rollback. | Requires compensating transactions, reconciliation, or contacting target systems. |
| Deleting or overwriting PVC/object storage files | Recoverable only if valid copies remain. | Loss of prior version or data generated after backup. |

Having a reverse SQL statement in a migration does not mean data can be fully restored. For example, converting a `DECIMAL` column to an integer with rounding loses fractional precision; renaming a column may be structurally reversible, yet new values written to the new column will be missing from the old column unless the app dual-wrote.

## Using Expand-and-Contract to Preserve Compatibility

One way to reduce risk is phasing schema changes so old and new versions can run together for a period. This pattern is commonly called **expand-and-contract**.

### Phase 1: Expand

Add new structures without removing or altering old structures currently used by the active application. For example, add a nullable `display_name` column while keeping `full_name`.

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
```

Adding a column has minimal impact on old code when the database supports appropriate online operations. Still, check locks, runtime, table size, indexes, and DDL mechanics of the specific database engine.

### Phase 2: Deploy Code Compatible with Both Structures

The new version can read the new value with fallback to the old column; on writes, it can update both columns during the transition period. The old version keeps working because the old column has not been dropped.

Conceptual logic example:

```text
read:
  value = display_name if present
          otherwise full_name

write:
  update full_name
  update display_name
```

Dual-write must handle failure of either operation, transaction boundaries, and retries. If consistency between the two values cannot be guaranteed, use a single authoritative source and a controlled sync workflow.

### Phase 3: Backfill and Verify

Migrate old data into the new structure in batches with checkpoints, rate limits, and safe re-runnability. After backfill, reconcile row counts, null values, checksums, or business invariants. Do not drop the old column just because the backfill job finished; confirm all consumers have switched to the new structure.

### Phase 4: Contract

Once no version or consumer depends on the old structure, schedule stopping writes and dropping the old column in a separate release. This step can make rollback harder. Keep backups, verify the compatibility window has closed, and prepare a forward-recovery plan if the contract migration fails.

Expand-and-contract preserves a compatibility window; it does not make every migration reversible. Separate the contract step from the initial code release to allow time for observation and decision-making.

## Message, Event, and Cache Compatibility

Code rollbacks can also fail across service boundaries. A new producer may emit events with required fields or new enums that old consumers cannot parse. A new consumer may write cache entries in formats the old version cannot read.

Before rolling back, verify:

- Do new events/messages preserve old fields and schema compatibility rules?
- Do old consumers ignore unknown fields or reject the message?
- Are messages created by the new version sitting in queues?
- Have processed messages triggered side effects that cannot be safely replayed?
- Did cache keys/versions change; can the old version read new cache entries?
- Can caches be invalidated or isolated via dedicated namespaces/versions without causing a cache stampede?

A safe rollout approach adds optional fields first, deploys consumers understanding both old and new schemas, and only then lets producers send new fields. When rolling back consumers, producers must stay compatible with old consumers throughout the rollback window.

For message queues, use a schema registry or event versioning conventions, idempotent consumers, and dead-letter queues. Do not purge messages solely to roll back an application; evaluate replayability and reconciliation needs.

## Distinguishing Rollback, Roll Forward, and Feature Flags

Rollback is not always the best recovery path. Three common options exist:

| Option | When Appropriate | Conditions |
|---|---|---|
| Rollback | Bug is in new code/config and old version is compatible with current state. | Old artifact available; schema, data, and protocols compatible. |
| Roll forward | Migration or data entered a state unsupported by old code; bug can be patched quickly. | Safe fix exists and can deploy within acceptable time. |
| Disable feature flag | Bug is isolated to a newly flag-gated capability. | Flag can turn off safely with no extra side-effect cleanup needed. |

Feature flags turn off a code path rapidly without swapping images. However, disabling a flag does not undo data already written or actions already sent to external systems. Flags also require owners, cleanup deadlines, and testing in both enabled and disabled states.

If new code already wrote an incompatible schema, rolling forward with a patch can be safer than attempting a database restore. Choose based on actual data state and recovery time, not just a desire to revert version numbers.

## What Does Kubernetes Rollback Restore?

A Deployment stores revisions of its Pod template. When a new Pod template is deployed, the Deployment controller creates a new ReplicaSet; revision history allows inspecting and reverting to prior templates within the retained history window.

Common commands:

```bash
# Check rollout status
kubectl rollout status deployment/catalog-api -n production

# View revision history
kubectl rollout history deployment/catalog-api -n production

# Inspect changes in a revision
kubectl rollout history deployment/catalog-api \
  -n production --revision=4

# Revert to previous revision
kubectl rollout undo deployment/catalog-api -n production

# Revert to a specific revision
kubectl rollout undo deployment/catalog-api \
  -n production --to-revision=4
```

Deployment rollback updates the Pod template so the controller recreates Pods from the chosen revision. It does not restore databases, PVCs, message queues, or external resources. If configuration is referenced via mutable ConfigMaps/Secrets, check which names the revision references and whether current object contents remain compatible; `rollout undo` does not restore previous contents of ConfigMaps/Secrets.

`revisionHistoryLimit` determines how many old ReplicaSets are kept for rollback. If history was pruned, the target revision may no longer exist. Image artifacts must also remain in the registry and be pullable. Therefore, retain images by digest and set registry retention long enough to cover the rollback window.

## Image Digests and Configuration Must Be Reproducible

Tags like `latest` or overwritable tags make it uncertain whether an old revision still points to the same image contents. For rollback-capable releases, use immutable release tags and/or image digests.

Example:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

The digest in the example is a placeholder. Pipelines must record the actual digest of the tested artifact. Alongside the image, store matching manifests/charts, configuration values, feature flags, and dependency versions to reproduce the prior release state.

Do not delete old images immediately after a successful release. Registry retention should span error detection time, approval time, and recovery time. Verify node pull permissions and registry credentials remain valid.

## Data Recovery: Backups, Snapshots, and PITR

When data is corrupted or must return to an earlier point, multiple techniques exist, differing in consistency, granularity, and recovery speed.

| Method | Recovery Point | Advantages | Limitations |
|---|---|---|---|
| Logical backup | Export timestamp or exported object scope. | Can restore specific databases/schemas/tables depending on tool. | Restore can be slow for large datasets; depends on schema and version. |
| Physical/base backup | Database data file state at backup time. | Suits large datasets and native database recovery tools. | Requires compatible version, config, and accompanying transaction logs. |
| Volume snapshot | Volume state at snapshot time. | Creates fast volume copies depending on backend. | May only be crash-consistent; multi-volume snapshots need point-in-time coordination. |
| Point-in-time recovery | Target timestamp within backup and continuous log range. | Can replay transaction logs up to just before the error. | Requires complete backup chain and WAL/binlog; restore process is more complex. |

A volume snapshot is not automatically an application-consistent backup. A database may be writing concurrently to data files, WAL, and metadata. Use database-integrated backup/snapshot mechanisms or proper quiesce/freeze procedures. With multiple volumes, ensure they are captured consistently as a group or via database-supported workflows.

Replication does not replace backups. Accidental table drops, bad writes, or ransomware replicate to replicas too. Backups must be isolated from the primary cluster with retention, access controls, and tested restores.

## RPO and RTO Bound Recovery Choices

Two targets to define before picking a recovery point:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, usually expressed as a time span of data.
- **RTO (Recovery Time Objective):** maximum tolerable time to return the service to agreed operation.

For example, an RPO of 5 minutes means the organization tolerates losing at most roughly 5 minutes of data as defined. An RTO of 30 minutes means the service must recover within 30 minutes. These are design and testing targets, not automatic guarantees from Kubernetes or storage providers.

With only hourly snapshots, effective RPO can approach an hour or more depending on timing between snapshot and failure. With base backups plus continuous transaction logs, PITR shrinks the data-loss window, provided logs are intact and replayable. RTO depends on data size, restore throughput, database recovery time, verification, and cutover.

Before choosing a method, determine:

1. The last timestamp when data was known to be valid.
2. Whether continuous transaction logs exist from the backup to the target timestamp.
3. Recovery scope: entire database, single table, single tenant, single PVC, or single service.
4. Whether recovery can run in an isolated environment for verification before replacing production.
5. Whether data created after the restore point must be retained or reconciled.
6. Whether committed RPO/RTO targets can be met.

## Restores Can Lose Valid Data Created After the Recovery Point

Suppose a database is restored to 10:00 because a migration at 10:15 corrupted data. Valid transactions between 10:00 and 10:15 may disappear from the restore. If the service kept writing after 10:15, those transactions can also be lost when cutting over to the restored instance.

Before restoring production:

- Block or restrict writes to stop data from mutating further during recovery.
- Choose the recovery point based on when corruption started, not just when it was detected.
- Preserve the current dataset for forensics and extracting valid transactions if needed.
- Restore into a separate volume/database, run consistency checks, and verify business logic.
- Decide how to handle post-recovery-point transactions: replay, reconcile, re-enter, or accept loss per RPO.
- Cut over only after explicit decisions on data handling and write-freeze timing.

Never restore directly over a production volume just to test. Using a separate copy validates recoverability and preserves evidence if results are wrong.

## External Transactions Require Compensation Mechanisms

Database rollback cannot unsend emails, reverse processed payments, recall delivered webhooks, or undo message consumer processing. These actions are side effects in external systems.

Some architectures use **sagas** or *compensating transactions* to handle this. For example, if an order flow reserved inventory and charged payment yet failed at the final step, the system issues a refund and releases inventory. This is a new business action rather than erasing history.

For safe recovery:

- Record operation IDs or idempotency keys per action.
- Use transactional outbox/inbox or equivalent patterns to avoid decoupling database writes from event publishing.
- Design idempotent consumers so message replay avoids duplicate side effects.
- Maintain reconciliation reports between internal databases and payment/partner systems.
- Define compensation workflows, approval permissions, and audit logging.

Do not assume replaying backups or message queues automatically reconstructs exact state across all external services. Establish which system is the authoritative source of truth for each transaction.

## Restoring Volumes in Kubernetes

With storage supporting CSI snapshots, you can take a `VolumeSnapshot` and use it as the source for a new PVC. This restores block/file volume contents from the snapshot; the database still requires proper recovery before serving traffic.

Example new PVC from snapshot:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-restore
  namespace: recovery
spec:
  storageClassName: fast-block
  dataSource:
    name: database-before-release
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

This example assumes the `VolumeSnapshot` already exists in the `recovery` namespace, the CSI snapshot controller/driver is installed, and the StorageClass supports restore. StorageClass name, capacity, and access modes must match the backend. Not every CSI driver supports all snapshot or clone types.

When restoring for a StatefulSet, verify how the new PVC maps to ordinals, member identity, and database bootstrap procedures. Never attach the same data volume to two independent writers. When building a recovery test environment, use separate namespaces, PVCs, and Services to avoid colliding with production endpoints.

## Decision Workflow: Rollback vs. Data Recovery

Decisions can follow this sequence:

1. **Scope the failure:** code, configuration, dependencies, schema, data, or external side effects.
2. **Stop amplification:** turn off feature flags, halt rollouts, restrict writes, or shed traffic if needed.
3. **Assess compatibility:** check the old version against current schemas, events, caches, and data.
4. **Choose remediation:** code rollback, roll forward, toggle feature flag, rebuild replicas, or restore data.
5. **Select recovery point:** pick backup/snapshot/PITR and estimate data loss against RPO.
6. **Test isolated recovery:** restore into a separate environment; verify consistency and business rules.
7. **Plan cutover:** define write-freeze window, handling of post-point transactions, and endpoint switchover.
8. **Verify post-recovery:** check data, schema, replication, requests, and SLO metrics.
9. **Monitor and reconcile:** check duplicate/missing transactions, message backlogs, and external side effects.
10. **Document:** record revision, digest, recovery point, actual duration, decisions, and verification evidence.

### Reference Decision Matrix

| Situation | Preferred Direction | What Not to Do Immediately |
|---|---|---|
| New code buggy, schema unchanged, old version compatible | Application rollback. | Unnecessary database restore. |
| New feature buggy and independently flag-gated | Disable flag, then evaluate rollback. | Assuming the flag undoes already-executed side effects. |
| Schema added backward-compatible structures | Code rollback may be safe after checking consumers. | Dropping new columns/tables merely to make schema look identical. |
| Schema dropped/altered structures needed by old code | Roll forward or recover schema/data per tested plan. | Deploying old code immediately without checking queries. |
| Data written incorrectly while backup/PITR is intact | Isolate, restore, and reconcile before cutover. | Restoring over production without accounting for post-point transactions. |
| New messages/events processed by external services | Roll forward or use compensation/reconciliation. | Expecting image rollback to undo side effects. |
| Dependency/infrastructure outage independent of release | Fix dependency and shed load; roll back only if release also has bugs. | Rolling back multiple workloads repeatedly while the shared root cause remains. |

## Kubernetes Application Rollback Runbook

Before rolling back, record current state and confirm the target revision:

```bash
# View current rollout
kubectl rollout status deployment/catalog-api -n production

# View history
kubectl rollout history deployment/catalog-api -n production

# View Pods, images, and Ready state
kubectl get pods -n production -l app=catalog-api -o wide

# Check recent events
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Once rollback is decided and the old version is confirmed compatible:

```bash
# Revert to previous revision
kubectl rollout undo deployment/catalog-api -n production

# Monitor rollout
kubectl rollout status deployment/catalog-api -n production

# Verify image and replicas
kubectl get deployment catalog-api -n production -o wide
kubectl get pods -n production -l app=catalog-api -o wide
```

If selecting a specific revision, use `--to-revision`. Never roll back blindly without inspecting history, because the immediate previous revision may not be the desired stable release. After rollback, verify Service endpoints, readiness, error rates, latency, logs, and critical business flows.

`rollout undo` mutates cluster state. In production, execute it per organizational permissions and incident/release procedures. This lesson describes operational concepts and does not require executing commands against a live cluster.

## Data Recovery Runbook

A production restore workflow generally follows these stages:

1. Identify the database/volume and the timestamp when corruption began.
2. Pause write jobs, consumers, or sync streams that could mutate data.
3. Capture a copy preserving current state for forensics and extracting transactions to retain.
4. Select base backups, snapshots, and transaction logs matching RPO goals.
5. Restore into an isolated environment or new PVC.
6. Run database recovery/check tools and verify schema, row counts, constraints, checksums, or business invariants.
7. Identify transactions created after the restore point that require replay or reconciliation.
8. Verify application compatibility with the restored data.
9. Execute a controlled cutover ensuring only authorized writers are active.
10. Monitor errors, replication, queues, and transactions; complete reconciliation before closing the incident.

Actual durations must be measured through drills. A backup may exist yet fail to restore due to missing encryption keys, credentials, transaction logs, incompatible images, or insufficient storage. A "backup job succeeded" metric alone does not prove RTO can be met.

## Testing Rollback Capability Before Releasing

Rollback should be rehearsed in staging or a representative environment covering both code and data:

- Deploy the new version against data with production-like structure and volume.
- Run migrations and critical write flows.
- Redeploy the old version and test reading/writing new data.
- Test old consumers against messages produced by the new producer.
- Test feature flags toggled off/on and resulting side effects.
- Practice restoring backups/snapshots into an isolated environment.
- Measure restore, recovery, verification, and cutover times against RTO.
- Check actual RPO by identifying the last recoverable transaction.
- Rehearse reconciling external transactions and handling duplicate messages.

Test records should capture artifact version, schema version, migration version, backup identifier, PITR timestamp, completion duration, and discovered limits. If rollback only works before new data is written, document that constraint explicitly in the release plan.

## Common Pitfalls

- Assuming `kubectl rollout undo` reverts databases and PVCs to pre-release state.
- Using overwritable image tags, making old artifacts unidentifiable.
- Dropping old schema structures in the same release that adds new structures.
- Running destructive migrations before the new version is verified.
- Restoring backups without accounting for valid transactions occurring after the backup timestamp.
- Taking inconsistent volume snapshots while the database writes across multiple related files.
- Treating replication as a replacement for independent backups.
- Retrying or replaying messages without idempotency, causing duplicate side effects.
- Rolling back consumers while producers still emit incompatible events.
- Checking only Pod Ready status without verifying data and business operations.
- Failing to rehearse restores and discovering missing logs or credentials during a real outage.

## Key Takeaways

Deployment rollback only restores the Pod template; it does not undo schemas, data, messages, or external side effects. Before reverting to an older version, verify artifacts, configuration, schemas, data, and protocols remain compatible. Expand-and-contract creates a window where old and new versions operate together; destructive or lossy migrations can make rollback unsafe.

When data is affected, select backups, snapshots, or PITR according to RPO/RTO, restore in isolation, verify, and then cut over. Plan upfront for valid transactions after the recovery point and external side effects requiring reconciliation or compensation. Test both code and data rollback before release, and document the criteria for choosing roll forward or data recovery over rollback.
