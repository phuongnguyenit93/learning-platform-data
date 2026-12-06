# Backing Up Volumes Together with Consistent Application Data

## 1. Goal: Recover the Application, Not Just the Disk

In Kubernetes, Pods can be replaced at any moment; data that needs to outlive the Pod lifecycle is typically placed in a **PersistentVolumeClaim (PVC)** and stored on a PersistentVolume (PV) provisioned by the storage system. However, copying data from a volume while an application is actively writing does not guarantee a restorable copy.

For example, an order-processing app stores primary data in PostgreSQL on one PVC, attachments on a second PVC, and configuration in ConfigMaps/Secrets. Taking only a snapshot of the attachment PVC can capture partially written files, or newer files whose referencing transactions do not exist in the database backup. Even when individual snapshots are valid, the **overall application state** can still be inconsistent.

This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, covering Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, aiming at desired-state workload operations and safe practices. Within the **Backup and Recovery** chapter, this topic dives into coordinating **volumes**, **applications**, and **recovery testing**, rather than merely saving manifests or snapshotting disks.

After this lesson, you will be able to:

- Explain differences among **crash-consistent**, **filesystem-consistent**, and **application-consistent** copies.
- Choose appropriate protection methods for regular files, databases, and multi-PVC applications.
- Use Kubernetes `VolumeSnapshot` via CSI and understand its limitations.
- Design workflows for write-pausing/syncing, snapshotting, resuming writes, storing independent copies, and verifying them.
- Restore a PVC to a test environment, verifying both raw data and application-level correctness.
- Set RPO/RTO and establish acceptance criteria for backup tasks.

## 2. Three Consistency Levels to Distinguish

| Level | Conceptual Guarantee | Examples | Limitations |
| --- | --- | --- | --- |
| **Crash-consistent** | Data matches the moment power is suddenly lost, per backend snapshot semantics | Snapshotting a block volume while a Pod keeps writing | May require filesystem journal recovery and database WAL redo; multiple volumes can skew in time |
| **Filesystem-consistent** | Filesystem data flushed/frozen properly before capture | Flush and `fsfreeze` on supported filesystems | Does not guarantee transactions or cross-service consistency |
| **Application-consistent** | App or database confirms the copy holds valid recoverable state with coordinated transactions/logs/metadata | PostgreSQL native backup with valid WALs; quiesce app before snapshot | Depends on procedures, app architecture, and post-restore verification |

**Crash-consistent does not mean corrupted data.** Database engines can self-recover from WAL/journals after a crash, but only when the copy holds complete data and logs under engine/tool-supported conditions. Never use crash recovery capability as proof that any arbitrary snapshot is safe enough.

**Filesystem-consistent is not automatically application-consistent.** Writing data pages and logs to disk may follow orderings only the database engine understands. Across multiple volumes, freezing one filesystem also fails to yield an atomic point in time for the whole application.

A proper requirement specifies **target consistency level**, **data scope**, **RPO/RTO**, and retry behavior, rather than just stating "backup succeeded".

### RPO, RTO, and Copy Retention

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured from the incident back to a recoverable point. If RPO is 15 minutes, a 24-hour snapshot cadence cannot satisfy it alone.
- **RTO (Recovery Time Objective):** target time to restore service operation, covering resource creation, data recovery, traffic shift, and application checks.
- **Retention:** how many recovery points to keep, for how long, and where. Retention policies must weigh audit needs, regulatory data deletion, and ransomware resilience.
- **Failure domain:** whether backup storage is independent of the cluster, storage backend, admin credentials, and outage zone.

Illustrative examples:

| Workload | Target RPO | Target RTO | Viable Approach |
| --- | --- | --- | --- |
| Rarely changing internal files | 24 hours | 4 hours | Periodic backup to independent object storage, scheduled test restores |
| Orders database | 15 minutes | 1 hour | Database-confirmed base backup + continuous WAL/binlog + PITR workflow |
| Multi-volume distributed service | 5 minutes | 2 hours | Cluster-consistent app backup mechanism or proven group snapshot feature |

*Numbers in the table are exercise assumptions. Real RPO/RTO must be agreed upon by data owners and ops teams; do not derive them from CSI technical capabilities.*

## 3. Understanding PVC, PV, and VolumeSnapshot Properly

Kubernetes provides the `VolumeSnapshot` object to request PVC snapshots via **Container Storage Interface (CSI)**. Typical components include:

- `PersistentVolumeClaim`: storage claim used by a Pod.
- `PersistentVolume`: provisioned volume bound to a PVC; for CSI PVs, includes driver and volume handle managed by the storage backend.
- `VolumeSnapshot`: requests a snapshot of a PVC within a namespace.
- `VolumeSnapshotClass`: snapshot class routing to a CSI driver and defining snapshot deletion policy.
- `VolumeSnapshotContent`: cluster-scoped object linking a snapshot request to the actual backend snapshot.
- CSI snapshot controller, CSI external-snapshotter, and CSI driver: coordinate snapshot lifecycle.

Not every CSI driver supports snapshots; having a StorageClass or running PVC **does not prove** snapshot CRDs/controllers are installed or that the backend supports application-needed consistency.

~~~mermaid
flowchart TD
    APP["Application / database"] --> PVC["Source PVC"]
    PVC --> PV["PV via CSI driver"]
    BACKUP["App backup workflow"] --> Q["Quiesce / native backup / checkpoint"]
    Q --> SNAP["VolumeSnapshot"]
    SNAP --> CONTENT["VolumeSnapshotContent"]
    CONTENT --> STORE["Snapshot in storage backend"]
    STORE --> COPY["Independent copy / backup repository"]
    COPY --> TEST["Test restore and verify"]
    BACKUP --> META["Manifests, metadata, logs/WAL, decryption keys"]
    META --> TEST
~~~

The diagram is a conceptual model: **an internal storage snapshot is not automatically an independent backup**. A snapshot may share hardware, access permissions, or failure zones with the source data. If a backend failure, accidental account deletion, or cluster loss destroys both source and snapshot, data protection goals remain unmet.

### Check Environment Before Acting

Run commands under the right Kubernetes context and granted read permissions:

~~~bash
kubectl config current-context
kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshotcontents.snapshot.storage.k8s.io
kubectl -n app-staging get pvc -o wide
kubectl -n app-staging get pods -o wide
~~~

The `app-staging` namespace is an example only; replace with the appropriate namespace. If Kubernetes errors saying `volumesnapshotclasses` is unrecognized, verify whether CSI snapshot CRDs/controllers are installed. If `Forbidden` appears, verify RBAC permissions; do not conclude snapshots do not exist.

Inspect the actual PVC's driver/StorageClass:

~~~bash
kubectl -n app-staging get pvc reports-data -o yaml
kubectl get pv PV_NAME -o yaml
kubectl get volumesnapshotclass -o yaml
~~~

Replace `PV_NAME` with the PV name reported in the PVC's `spec.volumeName`. Match the PV's `spec.csi.driver` with the VolumeSnapshotClass `driver`, along with compatibility guides, snapshot quotas, volume types/sizes, and provider backup policies.

**Note:** Do not download or share raw ConfigMaps/Secrets, credentials, or outputs containing sensitive data. Inventory records only need resource names, drivers, protection types, and required evidence.

## 4. Creating a VolumeSnapshot for a PVC

The example below assumes namespace `app-staging` has PVC `reports-data`, CSI snapshot APIs are ready, and VolumeSnapshotClass `csi-backup` is confirmed compatible by administrators. Class names, sizes, namespaces, and PVCs are **illustrative values** and must be replaced with real resources; **do not apply sample templates directly to production**.

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: reports-20261129
  namespace: app-staging
  labels:
    purpose: restore-test
spec:
  volumeSnapshotClassName: csi-backup
  source:
    persistentVolumeClaimName: reports-data
~~~

After saving as `snapshot.yaml`, request the snapshot:

~~~bash
kubectl apply -f snapshot.yaml
kubectl -n app-staging get volumesnapshot reports-20261129
kubectl -n app-staging describe volumesnapshot reports-20261129
kubectl -n app-staging get volumesnapshot reports-20261129 \
  -o jsonpath='{.status.readyToUse}{"\n"}'
~~~

`status.readyToUse: true` indicates the backend/controller reports the snapshot can be used to provision a new volume. It **does not certify application consistency**, does not prove an independent backup repository received the data, and does not replace restore testing.

Also inspect `status.boundVolumeSnapshotContentName`, VolumeSnapshot events, and VolumeSnapshotContent status when investigating. On some platforms, snapshots finish asynchronously; do not assume `kubectl apply` exiting 0 means data backup is complete.

### Deletion Policy and Durability

`deletionPolicy` on `VolumeSnapshotClass` or `VolumeSnapshotContent` can be `Delete` or `Retain` depending on config. With `Retain`, deleting a VolumeSnapshot can leave the backend snapshot behind for admins to handle; this is not a full backup retention policy. Check cleanup, recovery, and billing workflows at the storage provider. Do not delete test resources without knowing snapshot policies and dependencies.

## 5. How to Make Application Data Consistent

Creating snapshots in section 4 only addresses the storage mechanism. For business recovery, ops must coordinate with the application **before, during, and after capture time**.

### Case A: Regular File Directories

For example, an application writes reports to a PVC without a database engine and supports write pausing.

1. Instruct the app to stop accepting **new writes** while allowing in-flight operations to finish. If running multiple replicas, apply the write barrier across **all potential writers**, not just one Pod.
2. Flush application-level buffers; confirm related metadata/indexes are completely written.
3. Where architecture/storage permits and approved, sync or freeze the filesystem in a controlled way. `fsfreeze` requires compatible filesystem types and OS privileges, often run from the host or a privileged container; do not treat it as a universal `kubectl` operation.
4. Request the snapshot. Resume writes only after the backend confirms reaching a **fixed capture point** per driver/provider docs; if exact semantics are unknown, verify in staging and design safe timeouts.
5. Always **clear freeze/maintenance state** even if snapshot creation fails; verify the app resumes writing.
6. Transfer or back up data to an independent store, save manifests and appropriate checksums/metadata, then test restore.

Example orchestration logic with error-recovery handling:

~~~text
acquire_backup_lock()
try:
    pause_new_writes_for_all_writers()
    wait_for_inflight_operations()
    flush_application_buffers()
    quiesce_filesystem_if_supported()

    request_snapshot()
    wait_for_backend_capture_checkpoint_with_timeout()
finally:
    unfreeze_filesystem_if_frozen()
    resume_writes_for_all_writers()
    release_backup_lock()

wait_until_snapshot_ready_to_use()
export_snapshot_to_independent_backup_repository()
verify_backup_artifact_and_metadata()
schedule_restore_test()
~~~

This is **pseudocode**, not an executable script. Calls like `pause`, `quiesce`, and `capture_checkpoint` conditions depend on application interfaces and CSI backends. Never leave production frozen indefinitely because a snapshot controller is slow or unreachable.

### Case B: Active Databases

For databases, prefer **database-supported backup mechanisms** because engines understand transactions, checkpoints, and logs:

| System | Common Approach | What to Verify |
| --- | --- | --- |
| PostgreSQL | `pg_basebackup`/dedicated backup tools with WAL archiving; or `pg_dump` for logical backup needs | Complete base backup and WAL, timeline, restore points, roles/extensions, replica usability |
| MySQL/InnoDB | Version-supported physical hot backup tools; or logical dump with `--single-transaction` for transactional tables | Binlog/PITR, concurrent DDL, table engines, metadata, privileges, and consistency points |
| MongoDB | Backup tools supporting replica sets/sharding and oplogs | Timestamps, cross-shard consistency, oplog integrity, and versions |
| Other stateful services | Official backup tools/operators for the system | Cluster metadata, quorum, checkpoints, restore order, buffers, and replication |

For example, PostgreSQL can create a valid base backup and continuously archive WAL segments to restore to a specific point in time (PITR). Capturing a raw PVC while PostgreSQL runs without matching WALs or without understanding engine recovery will not provide equivalent guarantees. If using physical snapshots, follow proper backup mode/WAL procedures or consistent snapshot mechanisms supported by the PostgreSQL version and backup tool.

With `pg_dump`, logical database-level snapshot consistency does not mean backing up the whole PostgreSQL cluster: globals like roles/tablespaces, environment-dependent extensions, multiple databases, external files, and app configs must be inventoried and protected separately.

**Rule:** Native backup tools must match exact database versions, topologies (primary/replica/shard), and recovery policies. Always test restores. Do not assume CSI snapshots suffice to protect a database simply because the filesystem mounts post-restore.

### Case C: Applications Spanning Multiple PVCs or Services

Suppose a system uses three PVCs:

- `db-data` holding the database.
- `media-data` holding files referenced by the database.
- `search-index` holding search indexes.

Three separate VolumeSnapshot requests can capture **three different timestamps**. Thus, it cannot be called an application-consistent snapshot. Choose one of these approaches:

1. Use application-level native backup tools, exporting checkpoints or manifests pointing to the same logical point alongside recovery logs.
2. Place a write barrier across related components, then take consistent backups; still verify multi-volume capture semantics of the storage backend.
3. If the CSI/backend supports **consistency groups/group snapshots** on the running version, verify features, driver limits, and provider docs before relying on atomic capture.
4. If secondary data can be rebuilt (like search indexes), document which data requires backup, which will be rebuilt, and whether rebuild time/cost fits within RTO.

For distributed systems (Kafka, Elasticsearch, Cassandra, sharded/replicated systems), apps usually have specialized snapshot/backup mechanisms. A set of volume snapshots does not automatically create transactional or cluster-wide quorum consistency.

## 6. Linking Snapshots to Survivable Backups

Kubernetes resources and PV snapshots should be protected as a **versioned recovery bundle**, which may include:

| Data Group | What to Store and Link |
| --- | --- |
| PV data | Verified snapshots or copies/exports of volume data |
| Logical data | Database dumps/base backups, WAL/binlog/oplog, checkpoint markers |
| Kubernetes resources | Deployments/StatefulSets, Services, ConfigMaps, PVC/PV metadata, RBAC, Ingress, related CRDs/CRs, operator configs |
| Secrets/configs | Methods to recover Secrets, encryption keys, credentials, connection info; managed via secure stores rather than embedded in backup metadata |
| Copy identity | Cluster, namespace, app, UTC timestamp, image/chart version, StorageClass/CSI, backup job ID |
| Integrity | Checksums where applicable, upload status, encryption, access permissions, restore test results |

For tools like **Velero**, CSI snapshot or file-system backup features carry distinct semantics per version/config. Confirm **plugins, snapshot data movement, repositories, and storage destinations** before claiming snapshots have been moved off the original backend. For PostgreSQL or other databases, the backup repository must link base backups with corresponding logs.

### Storage and Security Policies

- Keep at least one copy in a **different failure domain** from source cluster/storage; for critical data, consider immutable copies and permission-separated backup accounts.
- Encrypt in transit and at rest; manage decryption keys so recovery works even after losing the primary cluster.
- Apply least privilege: snapshot creation permissions and **backup deletion** permissions should be separated when the operational model allows.
- Enforce clear retention policies, avoiding deleting backups that are the sole restore point. Inspect backend snapshot lifecycles and independent object storage separately.
- Log backups, errors, success rates, sizes, restore point counts, and RPO overdue alerts.
- Ensure objects outside PVCs (e.g., managed databases, object storage, message queues) have separate backup plans.

A bucket receiving YAML manifests without PVC contents is **not** a volume backup. Similarly, backing up PVs without keeping logs, Secret configs, CRDs, or application runtime conditions may be insufficient to restore the service.

## 7. Restoring from a VolumeSnapshot to a New PVC

When testing restores, always use a **new PVC** and an environment isolated from write permissions, traffic, and live connection accounts. Never mount a restored copy into the same active database, as it can cause data conflicts.

The example below illustrates restoring in the same namespace `app-staging` where snapshot `reports-20261129` was created in section 4. In standard CSI VolumeSnapshot workflows, the source snapshot and restored PVC reside in the **same namespace**; do not copy a production snapshot name into another namespace expecting cross-namespace references to work. To restore into another cluster/namespace, use provider-confirmed import/export mechanisms or backup tools.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data-restore-check
  namespace: app-staging
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-csi
  resources:
    requests:
      storage: 50Gi
  dataSource:
    name: reports-20261129
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
~~~

Save as `restore-pvc.yaml`, replace `fast-csi` with a compatible StorageClass and `50Gi` with a size **not smaller than** the source PVC/snapshot requirement per backend rules:

~~~bash
kubectl apply -f restore-pvc.yaml
kubectl -n app-staging get pvc reports-data-restore-check
kubectl -n app-staging describe pvc reports-data-restore-check
~~~

Once the PVC is `Bound`, create a **separate** test Pod or workload to mount the new PVC. Ensure access modes, node affinity/topology, mount options, filesystems, securityContext, and application versions are compatible. With `WaitForFirstConsumer` backends, the PVC may stay `Pending` until a Pod consuming the volume is scheduled; this is not necessarily a backup failure.

Example data-reading Pod in a test environment:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-inspector
  namespace: app-staging
spec:
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["sh", "-c", "ls -la /restore && sleep 3600"]
      volumeMounts:
        - name: restored
          mountPath: /restore
          readOnly: true
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: reports-data-restore-check
        readOnly: true
~~~

This manifest only illustrates reading the filesystem; it **does not prove application consistency**. For databases, check using database tools and workflows in an isolated environment; depending on backup type, WAL/redo replay or native restore procedures may be required. Maintain write safety throughout testing. If the Pod cannot start due to `ReadWriteOnce`, topology, permissions, or image policies, fix the test environment rather than concluding the snapshot is corrupted.

### Post-Restore Verification

A backup is considered **usable** when verified from raw data up to business logic:

1. New PVC provisions and mounts cleanly; filesystem reports no errors under compatible checks.
2. Checksums/manifests match backup time where referenced, with no unexpected missing files.
3. Database starts safely per restore guide, finishes WAL/binlog/redo, tables/indexes/schemas are valid, and test queries pass.
4. Application data relationships are accurate: record counts, linked attachments, order/transaction reconciliation, or business checkpoints.
5. Workloads run in the recovered environment with suitable Secrets, ConfigMaps, service accounts, RBAC, network policies, and ingress/DNS without **accidentally connecting to production**.
6. Record start–completion timestamps and recoverable data timestamps to calculate **actual RPO/RTO**, rather than taking snapshot creation time as restore time.

Measure **time to restore to a servable state**, not merely time until the PVC turns `Bound`.

## 8. End-to-End Operational Workflow

An approved workflow should have clear steps, owners, and rollback conditions.

~~~mermaid
flowchart TD
    A["Identify workload, RPO/RTO, data sources"] --> B["Check CSI, backend, permissions, backup location"]
    B --> C["Choose app-consistent / native backup mechanism"]
    C --> D["Create checkpoint / quiesce with timeout"]
    D --> E["Capture snapshot or consistent backup"]
    E --> F["Ensure unfreeze / resume writes"]
    F --> G["Verify snapshot and logs/metadata"]
    G --> H["Export or sync to independent store"]
    H --> I["Check integrity and retention"]
    I --> J["Test restore in isolated environment"]
    J --> K{"Meets RPO/RTO and business checks?"}
    K -->|Yes| L["Mark restore point usable"]
    K -->|No| M["Investigate, fix procedure, and retry"]
~~~

In Kubernetes, jobs can run via CronJobs, backup operators, or external automation. Choices depend on runtime, CSI permissions, self-healing, locking against overlapping runs, monitoring, and fault tolerance. A CronJob only proves a schedule triggered; check **backup + export + restore outcomes**. For StatefulSets/Deployments, do not arbitrarily scale replicas to 0 for backups if doing so violates availability or breaks cluster synchronization.

### Metrics Worth Having

| Metric | Interpretation |
| --- | --- |
| `last_successful_recovery_point` | Latest data timestamp protected and verified per policy |
| `backup_lag` | Distance from present to the newest usable recovery point |
| `backup_duration` | Time to create and export backup data; separate write-lock duration |
| `restore_duration` | Time to restore and bring the app into a testable serving state |
| `restore_test_success` | Results of filesystem, database, and business checks |
| `repository_integrity` | Status of hashes/checksums, objects, immutable copies, and related logs |

Alert not only on job failures; alert when **no sufficiently fresh recovery point exists** relative to RPO, when the repository is unreachable, or when restore tests fail.

## 9. Common Errors Coordinating Volumes and Applications

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Cannot create VolumeSnapshot | Missing Snapshot CRD/controller, RBAC, unsupported CSI driver, wrong VolumeSnapshotClass | Check resources, events, driver, and access permissions |
| `readyToUse` never becomes `true` | CSI/backend still processing, quota, storage error, misbound snapshot content | Inspect `describe`, events, and controller logs per granted permissions |
| Snapshot succeeded but database won't recover | Missing WAL/binlog, improper backup mode, multi-volume data/log skew | Use native backups, align checkpoints, and restore in staging |
| Restored PVC stays `Pending` | StorageClass lacks dataSource support, insufficient capacity/quota, topology, or `WaitForFirstConsumer` | Inspect `describe pvc`, scheduling, and storage backend |
| Files exist but business state is wrong | Files/PVC and DB captured at different times, unflushed caches, partial transactions | Add write barriers, application checkpoints, or group consistency |
| Backup exists yet lost with cluster | Snapshot lived only on source storage backend, never exported to independent store | Identify failure domain, backup data movement, and separated permissions |
| Volume restored yet service won't run | Missing Secret/CRD/operator, endpoint configs, image/version, RBAC | Add dependency inventory and test full application restore |
| Hanging backup job disrupts writes | Quiesce without timeout/finally, webhook/CSI failure | Design resume in cleanup branch, alerts, and intervention runbook |
| Backups exist yet RPO missed | Sparse schedule, broken log archiving, newest backup unusable | Monitor newest recovery point and test PITR |

### When to Stop and Investigate

- Unclear whether snapshots yield a **consistent point in time** per backend while apps write across multiple volumes.
- No mechanism to release quiesce/freeze state upon error.
- Restore capability depends on unbacked-up Secrets, encryption keys, or logs.
- New backups reside solely in the same storage failure domain with no independent copy matching protection goals.
- Application fails to boot after test restore, or business data mismatches checkpoints.
- Latest backup exceeds RPO or test restore duration exceeds RTO.

Mark status **failed**, open remediation actions, and retest; never mark success simply because the snapshot creation command returned `created`.

## 10. Practice Exercise: Protecting an Application with a PVC

Suppose a test reporting app in `app-staging` has PVC `reports-data` and requires periodic backups. The task is to prove you can create a **meaningful recovery point**, not just create a `VolumeSnapshot`.

### Execution Steps

1. **Survey:** inspect context, namespace, StorageClass, CSI driver, VolumeSnapshotClass, RBAC permissions, data type, and how the app writes to the volume. Confirm the environment is strictly staging or an authorized copy.
2. **Set criteria:** pick hypothetical RPO/RTO, scope of files/configs to keep, consistency level, and independent backup location.
3. **Create a consistent point:** the app should support write-pausing/flushing or use native backup tools. Record the checkpoint timestamp and auto-resume mechanism on error.
4. **Take snapshot:** apply the `VolumeSnapshot` manifest from section 4, inspect `readyToUse` and backend metadata; note this is the storage-layer result.
5. **Independent protection:** use provider-supported tools/exports to save data plus manifests/checkpoints into a different failure domain repository; confirm data actually transferred and restore permissions work.
6. **Restore:** create the new PVC from section 7; mount in a test Pod or restore database via native tooling in an isolated environment.
7. **Validate:** verify files/records/checkpoints, perform business read checks, log restore duration, and evaluate against RPO/RTO.
8. **Write report:** list backup ID, evidence captures, consistency point, target repo, needed logs/data, restore outcomes, errors, and resolutions.

### Test Record Template

| Attribute | Value to Fill In |
| --- | --- |
| Cluster / namespace / workload | Actual names and owner |
| PVC and CSI driver | PVC name, StorageClass, driver, capacity |
| Consistency level | Crash / filesystem / application; checkpoint method |
| Backup ID, UTC timestamp | Snapshot ID, job ID, application checkpoint |
| Source and independent copy location | CSI backend, repository, region, retention |
| Required logs and metadata | WAL/binlog, manifests, Secret/decryption key recovery plans |
| Target RPO/RTO | Agreed thresholds |
| Actual restore | Restored data timestamp, total duration, errors |
| Business verification | Queries, record counts, file links, hashes, smoke test outcomes |
| Conclusion | **PASS** when restore meets criteria; **FAIL/INCONCLUSIVE** if evidence is missing |

An exercise is only complete when **files/PVCs or databases are restored and verified via real business operations**. Merely creating a VolumeSnapshot resource completes only the storage-layer snapshot portion.

## 11. Self-Assessment Questions

1. What does a `VolumeSnapshot` with `readyToUse=true` prove, and what does it **not** prove?
2. When can a crash-consistent snapshot be used, and when is an application-consistent backup mandatory?
3. Why can snapshotting two PVCs with two separate commands break application consistency even when each individual volume restores cleanly?
4. For PostgreSQL needing point-in-time recovery, why is a single physical snapshot usually insufficient?
5. What happens if quiesce/freeze succeeds but the snapshot command fails due to a network error? How must the workflow handle the failure branch?
6. How do you distinguish an **in-backend snapshot** from an **independent backup** capable of surviving cluster loss?
7. Why do a `Bound` PVC and readable filesystem still fail to prove RTO and business consistency are met?

## 12. References

- [Kubernetes – Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): VolumeSnapshot, VolumeSnapshotClass, and VolumeSnapshotContent model.
- [Kubernetes – Persistent Volume Claim Data Source](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#volume-snapshot-and-restore-volume-from-snapshot-support): provisioning new PVCs from snapshots.
- [Kubernetes CSI Documentation](https://kubernetes-csi.github.io/docs/): CSI architecture and support requirements.
- [PostgreSQL – Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): physical backups, WAL, and PITR.
- Version-specific documentation for your active **CSI driver, cloud provider, backup operator, and database engine** is the authoritative implementation source. Feature versions, snapshot semantics, quotas, and export mechanisms vary by environment.

**Learning takeaway:** **Snapshots are a storage data-capture mechanism; reliable backups are the ability to restore application state within defined RPO/RTO.** Achieving this requires coordinating volume data with transactions/logs, storing recovery points independently, having error-handling procedures, and proving readiness through restore testing.
