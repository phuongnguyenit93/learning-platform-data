# Preparing Rollback Versions, Backups, and Data Protection Plans

A release is only ready when the deployment team knows how to recover if the new version causes failures. Keeping an old image or running `kubectl rollout undo` can revert application code to the previous version, but it does not automatically restore altered data, overwritten configuration, or already-processed messages. Therefore, rollback preparation must cover the application version, configuration, data schemas, backups, and a post-recovery verification procedure.

This lesson belongs to the **Deployment Preparation** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It focuses on defining rollback conditions, retaining necessary components of the previous release, designing backups suited to each data type, and practicing recovery on Kubernetes or cloud platforms. The goal is for operators to choose between application rollback, data restore, or roll forward based on evidence.

## 1. Distinguishing Rollback, Restore, and Roll Forward

These three actions address different scenarios:

| Action | Meaning | Example | Limitation to Remember |
| --- | --- | --- | --- |
| **Application rollback** | Revert code, image, or deployment configuration to a known-stable version | Revert Deployment from `checkout-api:v42` back to `checkout-api:v41` | Does not automatically reverse executed transactions or migrations |
| **Data restore** | Recover data from a backup, snapshot, or transaction log at a specific point in time | Restore database to before a migration corrupted data | May lose transactions occurring after the restore point; requires assessing consistency and write-pause duration |
| **Roll forward** | Release a new fix to resolve the issue while keeping current data | Deploy `v43` fixing a bug reading a new column | Requires controlled change management and verifying current data remains valid |

Not every incident calls for a database restore. If the bug lies strictly in application code and the schema remains compatible, an application rollback usually has far less impact. If data was written incorrectly or deleted, swapping images alone will not restore the data. If the old version cannot read the new schema, rolling back code can widen the failure; in that case, you need a roll forward or a verified data recovery plan.

Answer three questions before choosing an action: which component failed, what data changed, and can the target revert version safely read and write the current data?

## 2. Setting Recovery Objectives: RTO and RPO

Backup planning should start from the loss a service can tolerate, rather than picking a backup schedule out of habit.

- **RTO (Recovery Time Objective)** is the target maximum duration to restore a service after an incident. A 30-minute RTO means the recovery workflow must bring the service back to operation within that target timeframe.
- **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as a time interval. A 5-minute RPO means the recovery point must be no older than 5 minutes prior to the incident, within the assumptions of the plan.

For example, a content lookup API might tolerate an RPO of several hours, whereas an order-recording system typically requires a very low RPO and a recovery workflow with transaction reconciliation. Realistic targets must be agreed upon with the service owner and business requirements; no single RTO/RPO fits every system.

| Planning Question | What Must Be Defined | Design Impact |
| --- | --- | --- |
| When must the service operate again? | RTO by severity level | Choice of backups, replicas, standby, or recovery method |
| How much data can be lost? | RPO and protected transaction types | Backup frequency, log shipping, or point-in-time recovery (PITR) |
| What must be recovered? | Databases, objects, files, volumes, queues, configurations, and secrets | Defines backup scope and recovery ordering |
| Who decides and executes? | Service owner, on-call, data-operation approver | Documents responsibilities, access rights, and comms channels |
| How do we know recovery succeeded? | Technical and business checks | Defines reconciliation queries, smoke tests, and traffic reopening criteria |

RTO and RPO are objectives that must be measured through drills. Backup creation time is not recovery time; a snapshot may take moments to create, while provisioning infrastructure, loading data, running migrations, and validating business logic can take far longer.

## 3. Retaining All Components Needed to Redeploy

To revert to a previous release, the operations team must be able to reproduce the exact combination that ran previously. Saving only a tag name like `latest` or `stable` is insufficient because tags can be repointed to another image.

For each release, retain a traceable record including:

- Immutable image or artifact, preferably identified by digest rather than a mutable tag alone.
- Kubernetes manifests, Helm charts, and configuration values used; record the chart version and deployment parameters.
- References to the active ConfigMap, Secret, or secret manager version. Never put raw secret values into logs or release records.
- Schema version, applied migrations, feature flags, and relevant API contracts.
- Versions of critical supporting components such as workers, scheduled jobs, gateways, or queue consumers.
- Release timestamp, commit/build ID, operator, and post-release check results.

For example, a release record might point to `checkout-api@sha256:...`, Helm chart `checkout-4.8.2`, configuration bundle `checkout-config-41`, and migration `2026_11_add_delivery_address`. When rolling back, operators know the exact image and configuration to restore, as well as how far the current schema has progressed.

Old artifacts must remain stored in the registry and accessible during an incident. Retention and cleanup policies for images, charts, and configurations must account for the permitted rollback window. Practice redeploying saved artifacts in a recovery environment to catch deleted images, expired secrets, or manifests no longer supported by the current cluster early.

## 4. Designing Migrations So Old and New Versions Coexist Safely

In Rolling Update, Blue-Green, and Canary deployments, two application versions may run simultaneously for a period. They commonly share the same database, cache, or message broker. Therefore, migrations must preserve compatibility throughout the release and rollback window.

A common approach is **expand → migrate → contract**:

1. **Expand:** Add new structures in a backward-compatible way. For example, add a `delivery_address` column while keeping `shipping_address`.
2. **Migrate:** Deploy an application capable of reading both old and new data, writing according to an agreed transition rule, then backfill data and verify consistency.
3. **Contract:** Drop old columns or APIs only after no versions or consumers depend on them and the rollback window has closed. Typically perform this in a separate release.

```text
Schema A
  |
  v
Schema A + B  <---- old application continues working
  |
  v
Backfill and verify data
  |
  v
New application uses only B
  |
  v
Rollback window closed, confirm no old consumers remain
  |
  v
Schema B (remove A in a controlled change)
```

Never assume that a migration with a `down` script can be reversed safely. A `DROP COLUMN`, lossy data normalization, or incompatible format change may be impossible to undo via a reverse migration alone. Before destructive changes, ensure appropriate backups exist, verify restore capability, and establish who holds authority to proceed.

Beyond relational databases, verify other data contracts:

- **Message queues:** Can old consumers read messages emitted by new producers? Manage schema versions, retries, dead-letter queues, and idempotent handling.
- **Caches:** Do changes to cache keys or value structures cause old versions to misread entries? Use versioned namespaces or a controlled cache refresh strategy.
- **Objects/files:** Do changes to filenames, paths, or file formats preserve readability for the previous version?
- **APIs and events:** Are deployed consumers compatible with added fields, removed fields, or new enum values?
- **Sessions and connections:** Can the old version handle sessions or tokens issued by the new version?

## 5. Choosing Backup Methods by Data Type

No single backup command protects every component of a system. Each data type has distinct consistency characteristics and recovery workflows.

| Component | Common Method | What to Verify |
| --- | --- | --- |
| Relational database | Native full/incremental backups, transaction logs, and PITR if supported by the DBMS | Can it restore to the exact target point while preserving constraints and transactions? |
| NoSQL database | DBMS-native consistent backup tools, snapshots, or controlled exports | Does it preserve indexes, metadata, replicas/shards, and required write ordering? |
| Persistent Volume | Snapshots via CSI or volume-aware backup tools | Is the snapshot consistent with active app/DB writes? Does the driver support restore? |
| Object storage | Versioning, replication, and independent backups as required | Can overwritten/deleted objects and required metadata be recovered? |
| Files and configs | Versioned in configuration management or encrypted backups | Can access permissions and exact versions be reproduced? |
| Queues/event logs | Sufficient retention, replication, or event archiving as required | Can events be replayed safely without losing or duplicating processing? |
| Kubernetes resources | Store manifests/charts in version control; cluster backup tools when needed | Can resources, CRDs, permissions, references, and dependencies be restored? |

For databases, consistent backups must follow DBMS vendor guidance. Copying data files while a process is actively writing can yield invalid copies unless supported snapshot/backup mechanisms are used. In distributed systems, establish consistency boundaries across databases, objects, and queues; restoring components to mismatched points in time can break business integrity.

**Snapshots are not automatically independent backups.** Snapshots on the same storage backend or cloud account can be lost to storage failures, accidental deletion, or security incidents affecting the source. For critical data, consider independent copies in separate accounts, regions, or fault domains based on recovery needs and cost.

### Volume Backups on Kubernetes

Kubernetes can use CSI `VolumeSnapshot` to request a snapshot of a PersistentVolumeClaim when supported by the storage driver. This capability depends on the CSI driver, snapshot controller/CRDs, volume type, and platform configuration. Not every cluster or storage class supports the same behavior.

The manifest below illustrates a snapshot. `volumeSnapshotClassName` must be replaced with an actual class in the cluster, and the PVC must exist in the same namespace as the VolumeSnapshot:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: checkout-data-before-release
  namespace: checkout
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: checkout-data
```

Check the request and snapshot status:

```bash
kubectl get volumesnapshot -n checkout
kubectl describe volumesnapshot checkout-data-before-release -n checkout
```

A ready snapshot status only indicates that the storage provider accepted the snapshot operation. It does not prove the database can open that data or the application recovers cleanly. For active databases, use the database's consistent backup mechanism or coordinate quiesce/freeze per vendor documentation before snapshotting. Always test creating a new PVC from the snapshot and verify the data in an isolated environment.

Kubernetes backup tools like Velero can back up cluster resources and—depending on configuration, plugins, and provider—persistent volumes. Verify exactly which resources, namespaces, CRDs, volumes, and secrets are included in backups. Manifest backups do not replace native database backups; volume backups alone do not guarantee full service recovery.

## 6. Protecting Backups Against Loss and Unauthorized Access

Backups often hold sensitive data and broad access scope. If production operations accounts can delete every backup, a misconfiguration or compromised account could destroy both live data and its copies.

A protection policy should address these layers:

- **Encryption:** Encrypt in transit and at rest; manage keys separately, restrict decryption rights, and maintain a key rotation workflow.
- **Least privilege:** Application accounts do not need backup-deletion rights. Separate create, read, restore, and delete permissions; audit sensitive actions.
- **Immutable copies:** Use object lock, immutable backups, or write-once retention protections for approved periods where supported by the platform.
- **Fault-domain isolation:** Consider separate accounts, projects, subscriptions, or regions to limit blast radius from source-environment incidents.
- **Retention:** Define retention windows based on business, legal, cost, and recovery needs; automate expiration cleanup per policy.
- **Credential protection:** Never write passwords, tokens, or secrets into logs, filenames, or runbooks. Ensure decryption keys also have a controlled emergency access procedure.
- **Monitoring:** Alert on failed backups, abnormal sizes, overdue jobs, retention policy changes, or bulk deletions.

Retention policies must account for latent defect detection time. If data corruption goes unnoticed for days, the most recent backup may already contain corrupted data. Multiple recovery tiers (short-term, long-term) and PITR help select a point prior to corruption, depending on platform capabilities.

## 7. Restore Testing: Proving Backups Actually Work

A job reporting `Completed` only proves the tool finished its defined execution. Operators must run test restores to confirm backups are usable, access permissions remain valid, and data meets application expectations.

A restore test workflow may include:

1. Select a representative backup and record its timestamp, source, scope, tool version, and backup ID.
2. Provision an isolated environment, restrict connections to production, and grant least-privilege permissions.
3. Restore databases/volumes/objects in the exact dependency order documented in the runbook.
4. Check integrity: open the database, verify schemas, indexes, constraints, row counts, and key reconciliation queries.
5. Start an application version compatible with the restored data; run smoke tests across critical read/write flows.
6. Measure elapsed time from restore start to service readiness; compare the restored data point against RPO.
7. Log errors, timings, and manual steps, and update the runbook so the procedure is repeatable.

Never connect a test-restore environment to production emailers, payment gateways, webhooks, or queues without controls. Live data can trigger unintended external side effects. Use mock endpoints, sandboxes, or outbound blocks designed into the test setup.

Drill frequency depends on service criticality and rate of system change. After changing database engines, storage classes, encryption keys, backup tools, or data structures, re-test the affected restore paths. An untested backup is only an assumption of recoverability.

## 8. Building Rollback and Data Recovery Runbooks

A runbook must be clear enough for on-call staff to execute under incident stress. Every step must specify start preconditions, responsible owner, commands/tools, verification signals, and stop points if results deviate from expectations.

### Before Release

- Confirm current and previous releases have matching immutable artifacts, manifests, and configurations.
- Check the latest backup's status, data scope, timestamp, retention, and recent restore test results.
- Review the migration plan; identify which changes are backward-compatible, which are destructive, and when contraction is permitted.
- Verify emergency access to the registry, secret manager, backup store, and cluster.
- Document release stop thresholds, decision maker, rollback operator, and internal notification channels.
- Select recovery methods for databases, queues, objects, and volumes; estimate expected RTO/RPO.

### When Failures Are Detected

1. **Limit blast radius:** Halt traffic/canary increases, pause the rollout, or toggle relevant feature flags off if safe.
2. **Preserve evidence:** Record release ID, timestamps, errors, metrics, logs, traces, and data changes that occurred.
3. **Assess scope:** Determine whether the fault lies in code, configuration, infrastructure, schema, or data; check background tasks and consumers.
4. **Choose action:** Roll back the application if the old version is compatible; roll forward if current data/schema is unsafe for the old version; restore data when corruption/loss occurred and a clean restore point is identified.
5. **Control writes:** If restoring, decide how to pause writes, preserve new transactions, and reconcile data generated after the backup point.
6. **Verify:** Check health, live requests, data, queues, connectivity, and business flows before reopening traffic.
7. **Document:** Record the decision, approver, recovery duration, any potential data loss, and post-incident follow-ups.

Restoring a production database is a high-impact operation. The runbook must state approval criteria and how newly arrived valid data will be preserved. Never run a restore command solely because a dashboard turns red without understanding the restore point and consequences for valid transactions.

## 9. Hands-On Lab: Rollback and Backup Verification on Kubernetes

**Scenario:** `checkout-api` is running release `v41`. The team prepares to release `v42`, containing application changes and a backward-compatible database column addition. The lab environment includes a Deployment, Service, database, and configured backup workflow.

### Part A — Record the Current Release

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api
```

Save the image digest, manifest/chart, referenced configuration, and migration version of `v41`. Confirm the `v41` artifact remains pullable from the registry and required secrets/configurations remain available.

### Part B — Create and Verify a Recovery Point

1. Run a database backup using the DBMS's native tool according to environment guidance.
2. If the application uses a PersistentVolume, create a CSI snapshot when supported by the driver and following consistency procedures.
3. Verify the backup job, identifier, timestamp, scope, and storage location.
4. Restore into an isolated environment; check schema, row counts, and sample read/write queries.
5. Record restore duration and recovery point timestamp to compare against RTO/RPO.

### Part C — Release and Roll Back the Application

Deploy `v42` using the chosen strategy. Monitor the rollout and test read/write flows. If the lab detects an application bug and confirms `v41` remains compatible with the current schema, revert to the previous revision:

```bash
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api
```

If targeting a specific revision, inspect `kubectl rollout history` first before using `--to-revision`. Never assume revision numbers match across environments.

Post-rollback, verify the running image, Service requests, error logs, latency, and order create/read operations. Confirm the database was not altered in a way that causes `v41` to misread data.

### Part D — Data Recovery Drill

In a test environment, insert a test record and simulate controlled data corruption. Execute a restore into an isolated database or namespace, then compare against expected data. Measure recovery duration, identify transactions occurring after the backup point, and document whether they are retained, replayed, or manually reconciled.

Never test deleting or overwriting production data. If the environment lacks configured database/CSI backups, record that portion as unverified; never treat creating a `VolumeSnapshot` YAML file as proof of a usable backup.

## 10. Incident Decision Table

| Observed Situation | Primary Action to Evaluate | Mandatory Checks Before Completing |
| --- | --- | --- |
| New code buggy, schema remains backward-compatible | Halt rollout and roll back application | Old version Ready, business requests succeed, new data remains readable |
| New configuration causes errors | Restore saved config version or roll forward fixed config | Secrets/config at right version, no sensitive leaks, app reloaded config |
| Migration added backward-compatible structures, but new code failed | Code rollback feasible if compatibility tests pass | Avoid dropping new structures prematurely; verify reads/writes from both versions |
| Migration deleted or irreversibly transformed data | Evaluate roll forward or controlled restore | Recovery point, post-backup transactions, RPO, reconciliation, and approval |
| Backup job failed or no restorable backup exists | Halt destructive changes and address backup risk | Create valid backup and test restore before continuing |
| Queue contains incompatible or duplicate-processed messages | Stop affected consumers/producers per runbook; run controlled replay | Message schemas, dead-letter queues, idempotency, and message counts |

Never choose restore just because it seems to reset the system to an "old state." If valid transactions occurred after the backup timestamp, restoring can wipe them out. Often the lower-risk path is preserving current data and deploying a compatible fix.

## 11. Backup and Rollback Record Template for a Release

| Item | Value to Record |
| --- | --- |
| Service / environment | Service name, cluster/project, namespace, and environment |
| Current / previous release | Build ID, image digest, chart/manifest, and release timestamp |
| Migrations | Migration list, status, compatibility, and any destructive changes |
| Data backups | Backup/snapshot ID, data type, timestamp, scope, and storage location |
| Recovery objectives | RTO, RPO, and approver |
| Latest restore test | Drill timestamp, completion duration, passed/failed checks |
| Rollback conditions | Trigger metrics/thresholds, target version, and accountable owner |
| Restore conditions | Restore point, write-pause method, new transaction handling, and reconciliation plan |
| Post-recovery results | Health, business requests, data integrity, queues, and traffic reopening timestamp |

Attach this record to the release or change record so on-call responders can locate it immediately during an incident. Never record secret values or credentials in the record.

## 12. Lab Completion Criteria

Learners complete the lesson when they can:

1. Distinguish application rollback, data restore, and roll forward; explain why swapping images does not undo data changes.
2. State appropriate RTO/RPO for the chosen scenario and explain how to measure them during a drill.
3. Retrieve the exact artifact, manifests, configuration, and migrations of the previous version.
4. Select backup methods for databases, volumes, and related data; state platform support prerequisites.
5. Run a test restore in an isolated environment and verify with both technical and business checks.
6. Perform an application rollback when data compatibility permits, or explain why roll forward/restore is needed otherwise.
7. Document results, verified limitations, actual RTO/RPO, and runbook steps requiring improvement.

A release is truly rollback-capable when operations still possesses the artifacts, configurations, access permissions, and compatible data required to recover. That capability is only proven once rollback and restore procedures have been rehearsed, timed, and verified against business outcomes.
