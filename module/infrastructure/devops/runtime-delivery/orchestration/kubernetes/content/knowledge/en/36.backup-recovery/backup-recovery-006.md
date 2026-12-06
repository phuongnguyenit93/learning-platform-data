# Limitations of Storage Snapshots for Consistency and Service Recovery

A PostgreSQL PersistentVolumeClaim (PVC) is snapshotted successfully, Kubernetes reports `readyToUse: true`, yet after provisioning a new volume from the snapshot, the database refuses to start or order data does not match invoice files in object storage. This is not necessarily a Kubernetes bug: **a storage snapshot only records the state of a storage scope at a point in time according to the backend's capabilities**. It does not automatically turn an entire distributed system into a consistent, service-recoverable backup.

This lesson belongs to the **Backup and Recovery** chapter in module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The focus is understanding boundaries between volume data, Kubernetes state, application transactions, and external dependencies; and building snapshot, recovery, and verification procedures grounded in **desired state, networking, storage, scheduling, RBAC, and safe operations**.

## 1. Learning Outcomes

After this lesson, you can:

- Explain `VolumeSnapshot`, `VolumeSnapshotClass`, `VolumeSnapshotContent`, and the roles of the CSI driver and snapshot controller.
- Distinguish **storage-level consistency**, **crash consistency**, **filesystem consistency**, **application/transaction consistency**, and **multi-volume/distributed consistency**.
- Recognize why `readyToUse: true` or creating a PVC from a snapshot does not yet prove application data is usable.
- Separate PVC data backups from Kubernetes metadata, etcd, Secrets, certificates, configs, and off-cluster system backups.
- Analyze limits on RPO, RTO, retention, recoverability across cluster/zone/region loss, encryption keys, and snapshot backend dependencies.
- Practice snapshot inspection and **isolated** restore workflows, verifying both data and service functionality before shifting traffic.

## 2. Which Layer Does a Snapshot Live At?

Kubernetes applications operate across multiple state layers:

```mermaid
flowchart TD
    APP["Application and business transactions"] --> DB["Database, WAL/binlog, cache, queue"]
    DB --> FS["Filesystem / block device inside Pod"]
    FS --> PVC["PVC -> PV -> CSI volume"]
    PVC --> SNAP["CSI / backend storage snapshot"]
    APP --> META["Deployment, StatefulSet, Service, Secret, RBAC, CRD"]
    APP --> EXT["External services: object storage, APIs, message brokers"]
    META --> API["Kubernetes API / etcd"]
    SNAP -. "covers only the captured volume scope" .-> PVC
```

When CSI snapshots a PVC, the protected data is primarily **volume contents**. It does not automatically capture API objects in `etcd`, does not back up container filesystems outside the volume, does not guarantee the application flushed in-memory data to disk, and does not capture state in systems outside that volume.

### 2.1. Frequently Confused Layers

| Layer | Examples | Usually Captured by PVC Snapshot? |
| --- | --- | --- |
| Blocks/files on selected PV | DB files, data directory, uploaded files on PVC | Yes, within backend/driver support and storage state at capture time. |
| Unflushed buffers | Dirty pages in RAM, uncommitted/unflushed transactions | **Not guaranteed**; bytes not yet written to storage may be absent from the snapshot. |
| DB consistency | Multi-table relations, WAL/binlog, checkpoints, distributed transactions | **Not guaranteed automatically**; requires coordinated database/backup workflows. |
| Second PVC of the same app | Log volume, another data volume | No, unless snapshotted separately or using a supported consistent group mechanism. |
| Kubernetes API metadata | Namespace, StatefulSet, Service, ConfigMap, RBAC, Secret, CRD | No; requires separate metadata backup/recovery plans. |
| Control plane configs and certs | etcd, PKI, installer manifests | Not protected simply by snapshotting application PVCs. |
| Off-cluster data | S3-compatible object store, SaaS, externally managed queues | No; requires separate data and synchronization plans. |
| Images and deployment dependencies | Container images, Helm charts, GitOps revisions, CSI/CNI versions | No; requires registries, artifacts/IaC, and compatible rebuild workflows. |

Similarly, **etcd snapshots** store Kubernetes API state and **CSI VolumeSnapshots** store volumes—two distinct mechanisms. Having both is still insufficient to guarantee service recovery if off-cluster data, credentials, encryption keys, or application artifacts are gone.

## 3. How Does CSI VolumeSnapshot Work?

### 3.1. Three Core Objects

Kubernetes uses extension API resources to request volume snapshots via **Container Storage Interface (CSI)**. Clusters require snapshot CRDs, the snapshot controller, and a snapshot-capable CSI driver; not every cluster or StorageClass provides this functionality.

| Object | Scope | Role |
| --- | --- | --- |
| `VolumeSnapshot` (`snapshot.storage.k8s.io/v1`) | Namespace | Requests a PVC snapshot or references an existing snapshot content; reports user status. |
| `VolumeSnapshotClass` | Cluster | Selects CSI driver and snapshot parameters; `deletionPolicy` defines backend snapshot handling upon deletion. |
| `VolumeSnapshotContent` | Cluster | Binds an API snapshot to the real snapshot on the CSI backend; holds driver, snapshot handle, and binding to `VolumeSnapshot`. |

Orchestration components:

- **Snapshot controller** watches `VolumeSnapshot` and `VolumeSnapshotContent`, managing bindings and status updates.
- **CSI external-snapshotter sidecar** works with the CSI driver to invoke snapshot/status operations on the storage backend.
- **CSI storage driver + backend** create, store, replicate, or restore snapshots according to provider capabilities.

```mermaid
flowchart LR
    U["Operator creates VolumeSnapshot"] --> VS["VolumeSnapshot"]
    VS --> CTRL["Snapshot controller"]
    CTRL --> VSC["VolumeSnapshotContent"]
    VSC --> SIDE["CSI external-snapshotter"]
    SIDE --> DRIVER["CSI driver / storage backend"]
    DRIVER --> STORE["Actual snapshot"]
    STORE -. "availability status" .-> VS
    VS --> REST["New PVC: dataSource=VolumeSnapshot"]
    REST --> PV["New PV from snapshot"]
```

When dynamic snapshotting succeeds, the backend may use copy-on-write, redirect-on-write, or another mechanism. Properties such as capture duration, billed capacity, atomicity, cross-zone support, encryption, and restore behavior **are defined by the CSI driver and storage provider**. The Kubernetes API does not enforce transactional database consistency.

### 3.2. What `readyToUse` Means and Does Not Mean

`VolumeSnapshot.status.readyToUse: true` indicates the driver reports the snapshot is **ready to serve as a source for provisioning a new volume** per snapshot protocol. Do not over-infer:

- It does not mean the database ran a checkpoint at the right moment or that the backup passed a `restore` test.
- It does not mean multiple PVCs were snapshotted at the exact same instant.
- It does not mean the snapshot was copied to an independent account/region to survive account deletion or backend outage.
- It does not mean namespaces, Secrets, applications, or the whole cluster are backed up.
- It does not mean restoring the PVC and starting workloads will meet desired RTO/SLO.

Conversely, `readyToUse: false` or an absent field may mean the snapshot is still processing, the driver hasn't completed, permissions are missing, or storage failed. Inspect `status.error`, Events, and snapshot controller/CSI logs before concluding.

### 3.3. Snapshots Do Not Automatically Become Independent Backups

Many storage snapshots reference source data or shared blocks within the same storage system. If both source volume and snapshot depend on the same pool/backend or management account, an outage in that failure domain can affect both. `VolumeSnapshotContent`'s `Retain` policy preserves backend resources as supported by the driver, but **does not replace** an independent, tested copy with separate permissions and retention.

To guard against cluster loss, operator error, ransomware, or regional outages, you generally need **independently restorable backups/copies**, versioning/object lock where suitable, separated permissions, and restore tests in another environment.

## 4. Five Consistency Levels: What Is the Snapshot Protecting?

A "successful" snapshot is only a technical signal. To know whether data is usable post-restore, define its **consistency contract**.

### 4.1. Storage-Level Consistency

The backend records blocks at a point or via its snapshot mechanism. With drivers/backends offering atomic volume-level snapshots, the capture can reflect a coherent block image at the cutover point. However, Kubernetes does not standardize atomic snapshot execution across every device. If the driver provides no such guarantee, do not label it "crash-consistent" merely because the API returned success.

### 4.2. Crash Consistency

A **crash-consistent** snapshot reflects data equivalent to a machine suddenly losing power at a point in time. This can be acceptable for filesystems or applications with **journals/WAL** and proper recovery mechanisms. However, un-fsynced writes may be lost, journals/WALs must replay, and recovery may fail if storage layout is inadequate.

For example: a database keeps its write-ahead log (WAL) on **the same volume** and has valid crash recovery. An atomic block snapshot can let the database recover on restart. Yet if WAL and data sit on **two PVCs snapshotted at skewed times**, the database may encounter incompatible log and data files.

### 4.3. Filesystem Consistency

Filesystem consistency means metadata/files are synchronized so the filesystem can mount or pass checks cleanly. Tools like `fsfreeze` can help pause filesystem writes during snapshotting, depending on filesystem, storage driver, and procedure. **Filesystem consistency does not mean application consistency**: the DB still holds caches and uncommitted transactions, while other services may keep writing.

If freeze operations lack coordination and time bounds, applications can block on I/O, time out, fail readiness, or suffer disruption. Freeze/unfreeze must be engineered and monitored with compatible backup tools; Kubernetes `VolumeSnapshot` does not provide a universal pre/post snapshot hook for all applications.

### 4.4. Application/Transaction Consistency

Application-consistent backups ensure data reflects a logically usable state for the application, for example:

- Waiting for critical transactions to finish or ensuring accurate replay/rollback capability.
- Using database-specific backup/checkpoint/flush APIs; ensuring required WALs/binlogs are preserved completely.
- Keeping version/schema and dependencies compatible with the data.
- For message queues or ordering systems, defining states across "DB committed", "event emitted", and "object written", plus skew handling.

Different databases have different standard methods. PostgreSQL has base backups/WAL and point-in-time recovery; MySQL/MariaDB have engine-consistent backups and binlogs; distributed systems have specialized snapshot/backup protocols. Never assume calling `fsfreeze` or `kubectl exec ... checkpoint` is a supported backup workflow for every database.

### 4.5. Multi-Volume and Distributed Consistency

If a service writes to multiple PVCs, individual PVC storage snapshots **do not happen at the exact same time by default**. If the service spans multiple Pods/nodes or external queues/object stores, the gap widens further.

Some storage providers support **consistency groups** or group snapshot features, though support, API maturity, and semantics depend on the driver/platform. Verify specifically that the mechanism **guarantees atomic consistency across the requested volume set**; never treat creating sequential `VolumeSnapshot` objects as a group snapshot.

| Protection Level | Prerequisite | What May Still Be Missing |
| --- | --- | --- |
| PVC snapshot created | Functional CRD/controller/driver/storage backend. | Logical consistency, copies outside failure domain. |
| Block-level atomic snapshot | Backend/driver commits to a unified point-in-time image. | App buffers, consistent transactions. |
| Crash-consistent database | Right storage snapshot semantics, DB journaling/WAL and working recovery. | Off-volume transactions; restore test not yet passed. |
| Application-consistent database | Proper database backup/checkpoint/flush/WAL workflow. | Cross-system/cross-DB consistency or aligned timestamps. |
| Service recovery | Data + config + Secrets + images + network + dependencies + restore procedure + tests. | Ability to meet RPO/RTO if unmeasured in drills. |

## 5. Practical Example: order-service, Database, and Object Storage

An order-processing system consists of:

- `orders-api` Deployment, 3 Pods, using ConfigMap and Secret for connectivity.
- PostgreSQL StatefulSet, data directory on PVC `pgdata-orders-0`.
- PDF invoice objects stored on off-cluster object storage.
- Once an order is paid, the app updates the DB and publishes an event to a queue for the email service.

At 10:00 the system writes `order#42 = PAID` to the DB; at 10:00:02 it uploads the invoice file; at 10:00:04 it emits the event. A PVC snapshot around 10:00:01 can only reflect the DB portion per storage semantics; it does **not** simultaneously back up the PDF file and queue state. Restoring the DB to 10:00:01 while object store/queue sit at 10:05 can cause:

- Invoice files existing with no matching DB record, or vice versa.
- Events/emails already sent before the incident, while the restored DB shows unsent.
- Old transactions retried and creating duplicate charges if workflows lack idempotency keys.
- Application deployed with a new schema version against a restored older database schema.

This is why a clear **recovery boundary** is required: consistent timestamps per system, log/replay mechanisms, outbox/idempotency, recovery ordering, and post-incident data reconciliation. A technically sound PVC snapshot may only be **one component** of the plan.

## 6. RPO/RTO Targets and Limits to Plan Ahead For

**RPO (Recovery Point Objective)** is the maximum data loss measured in time. **RTO (Recovery Time Objective)** is the maximum time to restore service functionality to committed levels.

Suppose a system snapshots the database every 6 hours without WAL/PITR or additional independent backups:

- If the newest valid snapshot is nearly 6 hours old at incident time, **actual RPO can approach 6 hours**, or worse if the latest snapshot failed or won't restore.
- If provisioning volumes takes 20 minutes, DB startup/replay takes 15 minutes, restoring metadata/secrets takes 30 minutes, business testing takes 10 minutes, and DNS/traffic takes 20 minutes, RTO is already **95 minutes**, excluding detection or unexpected setbacks.
- `readyToUse=true` within seconds does not represent **service recovery time**.

| Factor | Impact on RPO | Impact on RTO |
| --- | --- | --- |
| Snapshot frequency | Gap between available data points. | Number of copies and selecting the restore point. |
| WAL/binlog/PITR | Can cut data loss between base backups. | Requires replaying logs and confirming exact stop points. |
| Independent/cross-region copy | Protects when same-backend snapshots vanish. | Large data transfer times or provisioning in another region. |
| Volume size and throughput | Does not directly make data fresher. | Impacts provisioning, copy, mount, and replay times. |
| CSI/StorageClass/zone | Snapshots may only restore within supported zones/storage. | Pods can stay Pending due to topology/volume attachment. |
| Kubernetes metadata and Secrets | Missing configs can lose recovery context. | Slows rebuilding Deployments, RBAC, Services, certs, webhooks. |
| Dependent services | Different systems may sit at different data timestamps. | Restoring and reconciling multiple systems before opening traffic. |
| Restore drills | Catches broken backups early to avoid excessive data loss. | Measures durations and identifies slow manual steps. |

Writing a goal like "hourly snapshots so RPO is guaranteed 1 hour" is insufficient. You need monitoring of backup success, proper retention, unbroken log/PITR chains, clock skew tracking, and proof that **restores actually succeed**.

## 7. Checking Whether the Cluster Supports VolumeSnapshot

The following commands only **read state**. `shop` is an example namespace; replace with your real namespace:

```bash
# API resources required to use CSI VolumeSnapshot
kubectl get crd volumesnapshots.snapshot.storage.k8s.io
kubectl get crd volumesnapshotcontents.snapshot.storage.k8s.io
kubectl get crd volumesnapshotclasses.snapshot.storage.k8s.io

kubectl get storageclass
kubectl get volumesnapshotclass
kubectl get pvc -n shop
kubectl get pods -n shop -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

If CRDs do not exist, `kubectl get volumesnapshotclass`/`volumesnapshot` may report unrecognized resources; this shows the cluster **has not installed snapshot APIs**, not that PVC data was lost.

Next, verify the StorageClass and PV link to a snapshot-supporting CSI driver:

```bash
kubectl get storageclass STORAGE_CLASS -o yaml
kubectl get pvc PVC_NAME -n shop -o yaml
kubectl get pv PV_NAME -o yaml
kubectl get volumesnapshotclass SNAPSHOT_CLASS -o yaml
```

Replace `STORAGE_CLASS`, `PVC_NAME`, `PV_NAME`, and `SNAPSHOT_CLASS` with real names. Confirm:

- Does `StorageClass.provisioner` and `PV.spec.csi.driver` (if CSI PV) match `VolumeSnapshotClass.driver`?
- Does the CSI driver support snapshotting and **restoring from snapshots** for the volume type, zone, encryption, and current driver version?
- Are snapshot controllers/sidecars running with read/write permissions for required resources?
- What retention, quotas, storage costs, backup locations, and deletion policies apply?
- Does alternate infrastructure support importing/exporting/restoring snapshots, or only restores within the same account/pool/zone?

Do not rely solely on a StorageClass name containing "snapshot" to conclude the driver supports it. Actual behavior depends on the CSI driver.

## 8. VolumeSnapshot Example: Create and Observe

Suppose namespace `shop` has PVC `orders-data` backed by a snapshot-capable CSI driver. The illustrative config below uses **placeholders** `example.csi.driver` and class names; verify actual drivers/classes before use. The example focuses solely on the API and does not guarantee application consistency.

### 8.1. VolumeSnapshotClass: Prepared by Storage Administrators

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: orders-snapshot-class
driver: example.csi.driver
deletionPolicy: Retain
```

`VolumeSnapshotClass` is cluster-scoped. `driver` must match the PV's CSI driver. `deletionPolicy: Retain` aims to keep backend snapshots when snapshot/content objects are deleted per CSI semantics; it **does not** copy snapshots to independent storage. With `Delete`, deleting related resources can delete the backend snapshot per policy; verify backend behavior and actual permissions.

Do not create a new VolumeSnapshotClass with a dummy driver on a live cluster. Use an administered, verified class.

### 8.2. VolumeSnapshot: Choosing the Right PVC

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-data-snap-001
  namespace: shop
spec:
  volumeSnapshotClassName: orders-snapshot-class
  source:
    persistentVolumeClaimName: orders-data
```

For dynamic snapshots, `VolumeSnapshot` requests data from PVC `orders-data` in the **same namespace** as the VolumeSnapshot. Prior to execution, the app workflow must decide whether quiescing, backup/checkpoints, or pausing writes is needed. For databases, never rely on this manifest alone as a guarantee of a "consistent backup".

Once the snapshot is created via GitOps/operational procedures, observe:

```bash
kubectl get volumesnapshot -n shop
kubectl describe volumesnapshot orders-data-snap-001 -n shop
kubectl get volumesnapshot orders-data-snap-001 -n shop -o yaml
kubectl get volumesnapshotcontent
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Check `status.readyToUse`, `status.restoreSize` (if present), `status.boundVolumeSnapshotContentName`, and `status.error`. If snapshotting fails, trace from Events to the CSI snapshot controller/sidecar and storage backend; controller Pod/namespace names depend on installation method rather than one fixed default.

### 8.3. Common Statuses

| Observation | Possible Interpretation | Investigation Direction |
| --- | --- | --- |
| Unrecognized `VolumeSnapshot` resource | Missing CRDs or API permissions. | CRDs, snapshot controller, RBAC. |
| VolumeSnapshot not `readyToUse` | Backend snapshot still pending or failed. | `status.error`, Events, controller/CSI logs, quotas/permissions. |
| `boundVolumeSnapshotContentName` exists yet still failing | Bound to content, but backend failed creating/reading snapshot. | VolumeSnapshotContent, snapshot handle, driver, status. |
| `readyToUse=true` yet restored PVC stays Pending | Snapshot ready for restore, but provisioning/StorageClass/topology/quota errors exist. | PVC Events, provisioner, PV/CSI, encryption/zones. |
| PVC Bound yet database won't start | Possible consistency, WAL, version, permission, filesystem, or config error. | DB recovery logs, checksums, data directory, ensure application consistency. |
| Restore works yet business data is wrong | Snapshot at point mismatched with transactions or external dependencies. | Transactions/WAL/PITR, reconcile external objects and events. |

## 9. Restoring from a Snapshot into a New PVC

To minimize risking live data, **prefer provisioning a new recovery PVC** and testing in an isolated environment before deciding on cutover. Example:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data-restore-test
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: orders-csi
  resources:
    requests:
      storage: 100Gi
  dataSource:
    name: orders-data-snap-001
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

In this example, `orders-csi` is a placeholder StorageClass name, and `100Gi` is an assumed request size **no smaller than the source size required by the driver**. Before applying, verify `VolumeSnapshot.status.restoreSize`, access modes/volume modes, driver, zone, encryption config, and CSI provisioner constraints. Not every snapshot can restore into any StorageClass or zone.

After the PVC is created, monitor:

```bash
kubectl get pvc orders-data-restore-test -n shop -o wide
kubectl describe pvc orders-data-restore-test -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`Bound` shows the PVC is attached to a PV, **not** that data is healthy or the app is compatible. Attach the new PVC to an **isolated read/test Pod** with matching image, UID/GID, filesystem permissions, and DB configs. Never let production Pods and restored Pods **write simultaneously** to the same data directory/volume unless explicitly supported by the engine.

For StatefulSets, claims may be created from `volumeClaimTemplates` with names tied to Pod ordinals. Restoring to a new claim and switching a StatefulSet to use the new data requires proper PVC mapping/cutover procedures; **do not delete old PVCs and randomly rename claims** before verifying ownership, retentionPolicy, and downtime impact.

### 9.1. A Safe Restore Test Scenario

1. Identify snapshot timestamp, app/data version, expected consistency type, and required logs/WAL.
2. Set up an isolated test namespace or environment with minimum needed configs; do not open Ingress or connect to production queues uncontrolled.
3. Create a new PVC from the VolumeSnapshot, wait for Bound, check filesystem and startup logs. Ensure test Pods do not run background jobs affecting production data.
4. Run verifiable business checks: record counts, FK constraints, checksums, sample transactions, DB integrity checks, and key queries.
5. Check compatibility across app images, migrations/schemas, Secrets/TLS, and DNS/service dependencies; if using WAL/PITR, recover to an accepted timestamp and verify stop point.
6. Measure duration of each step: fetching snapshot, volume provision/restore, log replay, DB startup, API/network recovery, and traffic validation.
7. Only with sufficient evidence should you design an actual cutover with current-state backups, a maintenance window, and rollback plans if cutover fails.

Commands like `kubectl apply`, swapping StatefulSet PVCs, or shifting traffic **modify the cluster**; do not run them on production just to test textbook examples. Focus on observable, approved, and rollback-capable workflows for your managed system.

## 10. Database Consistency: Why Do WAL, Checkpoints, and PITR Matter?

### 10.1. Data Files and Logs Must Be Compatible

Databases typically maintain buffer pools, internal metadata, transaction logs/WAL/binlogs, and commit protocols. If storage captures a snapshot during active writes:

- Application-acknowledged changes not yet durable per DB guarantees may be absent from the snapshot.
- In-flight transactions may require rollback on restart.
- Partially written data pages need recovery via journal/WAL; success depends on DB design and snapshot atomicity.
- If WAL and data directory sit on **separate volumes**, skewed snapshots can break crash recovery boundaries.

Therefore, never make blanket claims like "having WAL makes online snapshots always safe". Read the database's backup/recovery docs, fsync/durability settings, and **test restores** on the exact storage/driver in use.

### 10.2. Base Backup + Continuous Logs and Point-in-Time Recovery

A common strategy:

```mermaid
flowchart LR
    BASE["Consistent base backup"] --> LOG["Continuous WAL / binlog archiving"]
    LOG --> POINT["Select recovery target"]
    POINT --> RESTORE["Restore + replay logs"]
    RESTORE --> VERIFY["DB integrity + application checks"]
```

PVC snapshots can serve as part of base backups if the database workflow and backend **support** that capture method. Continuous logs stored independently reduce RPO, provided the log chain is complete, continuous, and matches the base backup. Missing a WAL/binlog segment or backup decryption key makes recovering to the target point impossible by default.

In replicated DBs, one option is backing up from a suitable replica. However, replica lag, failovers, and log consistency must still factor into RPO. Never assume a snapshot of a lagging replica reflects the primary's latest state.

### 10.3. Snapshotting Multiple Components Simultaneously

An app may need a data volume, a WAL volume, and a filesystem holding referenced files. Three architectural options exist depending on technology:

| Option | When Suitable | Limitations |
| --- | --- | --- |
| Co-locate data needed for crash recovery on one volume with verified atomic snapshots | Small/medium DBs or layouts supported by the DB with crash recovery journal/WAL. | Still requires crash recovery testing and off-volume dependencies. |
| Application quiesce + orchestrated snapshots | Able to pause writes safely with brief freeze windows. | Can affect traffic/timeouts; sequential multi-volume snapshots are not automatically atomic. |
| Consistency groups / native DB backups + log streaming | Multiple volumes or strict transaction consistency requirements. | Depends on provider/DB support; requires runbooks and cross-copy testing. |

If two distinct databases participate in one business transaction, even two individually "application-consistent" backups may be misaligned **across the distributed transaction boundary**. You need recovery protocols, event replay/compensation, outboxes, or reconciliation.

## 11. Snapshots Do Not Back Up Clusters and Recovery Metadata

When losing an entire cluster with only volume snapshots left, operators still must rebuild:

- Namespaces, Deployments/StatefulSets, Services, Ingresses/Gateways, NetworkPolicies, and labels/selectors.
- StorageClasses, CSI drivers/versions, PV/PVC mappings, topology zones, access modes, and restore controllers.
- Secrets, certificates, KMS keys, image registry credentials, ServiceAccounts, and RBAC; store sensitive backups encrypted with proper access controls.
- CRDs, custom resources, admission webhooks, and operators at compatible versions to interpret schemas/data.
- GitOps/Helm/IaC, image digests, configuration, migration scripts, and release history matching data schemas.
- DNS, TLS endpoints, external dependencies, queues/object storage, egress policies, and other traffic paths.

`kubectl get all` does **not** list every Kubernetes object kind; never use a single export of it as a full cluster backup. Conversely, **etcd snapshots** protect most API state inside etcd, but do not contain standard PVC byte data, do not automatically protect external system data, and do not replace installer PKI/config backups. Etcd restore is a high-impact control-plane operation requiring version/topology-matched runbooks.

### 11.1. In What Order to Restore?

A reference sequence when building a new environment:

1. Restore cluster foundation per installer/provider, node networking, storage drivers/CSI, and basic access controls.
2. Apply CRDs/operators/admission and system configs in dependency order, avoiding webhooks without endpoints blocking the API.
3. Restore Namespaces, configs, Secrets/certificates, StorageClasses, and PV/PVC bindings per backup tool capabilities.
4. Provision volumes from matching snapshots/backups; bring up databases/stateful dependencies and run recovery/consistency checks.
5. Restore Deployment/StatefulSet/service workloads and external integrations once the DB reaches the target recovery point.
6. Run business tests, TLS/DNS/network checks, and readiness probes; only then open traffic, monitor errors/latency, and reconcile data.

Exact order depends on backup tools, CSI plugins, database types, and dependency graphs. Some steps can be automated in GitOps/backup solutions, yet rollback, config, and actual consistency must still be verified.

## 12. Security, Retention, and Resilience Against Major Outages

### 12.1. Blast Radius: Does the Snapshot Live Alongside Original Data?

| Hypothetical Incident | Can Same-Backend Snapshot Help? | What Must Be Added? |
| --- | --- | --- |
| Accidental file deletion in PVC; prior snapshot valid | Possibly, if restorable and within retention. | File/volume restore tests, snapshot timing, and permissions. |
| Logical filesystem/DB corruption predating snapshot | May restore the corrupted data itself. | Keep multiple backup points, integrity checks, and PITR. |
| Node loss while backend storage survives | May not need snapshot restore; volume can reattach. | HA, storage topology, scheduling, and attach/recover timing. |
| Loss of source storage pool/account/zone | Snapshots in the same failure domain may be lost too. | Copy/back up to independent failure domain; test cross-region restore. |
| Snapshot deletion via compromised admin credentials | Standard snapshot retention may be insufficient. | Least privilege, immutable/offsite backups, separate accounts/permissions. |
| Loss of KMS key or decryption Secret | Snapshot bytes exist yet remain unreadable. | Security-policy-compliant key backup/escrow/lifecycle. |
| Deletion of Namespace/cluster metadata | Backend snapshots may survive, yet won't restore API objects. | Metadata/config backups, snapshot handle mappings, and restore tooling. |

### 12.2. Retention and deletionPolicy

`VolumeSnapshotClass.deletionPolicy` controls how backend snapshot resources are handled upon object cleanup per CSI semantics. `Retain` can leave backend snapshots behind even if `VolumeSnapshotContent` is deleted, leading to **orphaned resources, costs, and separate management**. `Delete` can remove backend snapshots during cleanup, destroying restore points. This is a data lifecycle decision requiring retention policies, ownership, backup inventories, and periodic audits.

A snapshot cannot replace multi-layer backup retention: multiple timestamps, offsite/immutable copies where needed, encryption at rest and in transit, separated create/delete permissions, and alerts on job failures.

## 13. Runbook for Snapshot Checks and Recovery Drills

### Phase A: Designing the Backup Contract

Before configuring schedules, application and platform teams must align on:

| Question | Example Required Answer |
| --- | --- |
| Which data must recover? | PostgreSQL DB, invoice objects, queue state, Kubernetes metadata. |
| What is the unit of consistency? | Single DB transaction, multiple PVCs, or full order + file + event bundle. |
| RPO/RTO per service? | 15-minute RPO, 2-hour RTO (only valid once verified). |
| How is consistency achieved? | Native DB backup + WAL/PITR, quiesce, or committed group snapshots. |
| Where does data live? | CSI PV, managed DB, object storage; do they share a failure domain? |
| Who owns backups/snapshots? | Specific RBAC/service accounts, on-call, key custodians, app team. |
| Which tools restore it? | CSI PVC restore + DB recovery workflow + GitOps metadata. |
| How is it verified? | Isolated restore, checksums, DB integrity, API smoke tests, event reconciliation. |

### Phase B: Preflight Before Capture

```bash
kubectl get pvc -n shop -o wide
kubectl get pods -n shop -o wide
kubectl get storageclass
kubectl get volumesnapshotclass
kubectl get volumesnapshot -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Beyond reading Kubernetes, verify DB backup jobs, log/WAL archiving, disk latency/capacity, volume topology, and app quiesce timestamps if required. Confirm snapshot class, driver, and retention policy. `kubectl` commands are only part of the evidence.

### Phase C: Creating Snapshots via Application Workflow

1. Record backup timestamp/ID, app/schema version, volume/PVC, and driver.
2. Perform **application-supported steps** to establish the consistency contract (e.g., native DB backup/WAL or quiesce), with timeouts and rollback if freezing fails.
3. Create the VolumeSnapshot or snapshot group via supported mechanisms; if multi-volume, ensure a common consistent point per technology guarantees.
4. Inspect `readyToUse`, errors/Events, backend records, and required backup checksums/manifests; mark usable only once appropriate checks pass.
5. Safely end quiescing and verify the service operates normally.
6. Copy data independently if required for RPO/DR; inspect snapshot retention, keys, and delete permissions.

### Phase D: Isolated Restore Test

1. Select a snapshot matching RPO targets; identify any WAL/binlogs needed to reach the target timestamp.
2. Spin up restore resources in a separate environment; prevent test Pods from hitting production queues/payments/emails.
3. Provision new PVCs from snapshots or import backups per driver; record time until volumes are `Bound`.
4. Restore the DB, run crash recovery/PITR, and run integrity checks per database guides.
5. Run API smoke tests and a business operation sequence, reconciling off-DB data.
6. Measure total RTO from detection to servable state, not just PVC Bound time; store evidence and improve the runbook.

### Phase E: Cutover Decision

Shift production traffic only with evidence that data/apps meet targets. Record when writes stopped on the old system, chosen recovery point, DNS/Service/Ingress/Gateway changes, and how double writers are prevented. Keep pause and fallback plans ready if validation fails.

## 14. Five Typical Investigation Scenarios

### Scenario 1: Snapshot `readyToUse=true`, Yet PostgreSQL Still Won't Start

**Symptoms:** Restored PVC is Bound; DB Pod is in `CrashLoopBackOff`, logs report missing WAL or incompatible data files.

**Investigation:** Did the snapshot guarantee block-level atomicity? Are data and WAL on the same volume or snapshotted atomically? Were fsync/backup settings valid? Do PostgreSQL version and UID/file permissions match? Are archived WAL segments needed for replay?

**Action:** Use PostgreSQL-supported backup/restore workflows, verify WALs and versions; never treat PVC Bound as proof of a valid backup. If logs require missing WALs, never force the DB to bypass recovery to open service.

### Scenario 2: An App Uses Two PVCs, and Both Individual Snapshots Succeed

**Symptoms:** Data PVC snapshotted at 12:00:00, log PVC snapshotted at 12:00:08. On restore, the database reports a recovery error.

**Analysis:** Data and log timestamps differ; Kubernetes does not provide consistency group guarantees from two independent VolumeSnapshot resources.

**Resolution:** Design a single consistent write-barrier/backup point, use native DB backups or backend-guaranteed group snapshots; test restoring the full set in proper order and DB logic.

### Scenario 3: Database Restored Cleanly, Yet Invoices Are Missing

**Symptoms:** DB reverted to 08:00 while object store stayed at 12:00. Some invoices exist without matching orders; some events fired yet aren't recorded in the DB.

**Analysis:** DB PVC snapshots do not cover object storage/queues. Business consistency boundaries, reconciliation, and idempotency/replay/compensation mechanisms are required.

**Resolution:** Establish data restore ordering, audit transactions after 08:00, reprocess events with deduplication keys, and test payment/invoicing flows before opening traffic.

### Scenario 4: Cluster Loses Storage Zone, Snapshots Vanish Too

**Symptoms:** PVC and snapshots sit on the same storage pool/account; an outage makes both inaccessible.

**Analysis:** Snapshots do not create independent copies across failure domains. `Retain` on SnapshotClass does not protect when the backend is lost.

**Resolution:** Use offsite backups/copies or provider cross-region support; practice rebuilding volumes in another region/cluster, checking permissions, encryption, and restore throughput.

### Scenario 5: PVC Snapshot Exists, Yet App Fails to Serve Post-Restore

**Symptoms:** Data volume mounts cleanly, but Pods fail on Secrets, Services have no ready endpoints, or CRDs/Operators are missing.

**Analysis:** Data recovery does not restore Kubernetes metadata, images, RBAC, CRDs, and dependencies. Even when the DB boots, external requests still depend on DNS/TLS/Ingress/Gateway.

**Resolution:** Restore configs from backups/GitOps, verify operators/CRDs/CSI, Secrets, and certificates; check rollouts, readiness, EndpointSlices, external connections, workloads, and smoke tests before declaring recovery complete.

## 15. Self-Assessment Exercises

### Exercise 1: Evaluating Consistency

A PostgreSQL setup uses PVC `pg-data` for data files and PVC `pg-wal` for WAL; independent snapshots of the two volumes are taken 15 seconds apart, both showing `readyToUse=true`.

**Question:** Can you declare application consistency achieved? What evidence must be added?

**Guided Answer:** Not yet. You must verify atomic group snapshot capability or a DB backup workflow creating one consistent point across data/WAL, log continuity, and an actual version-matched restore/recovery test. Two `readyToUse` flags only indicate each individual snapshot is ready per driver.

### Exercise 2: Computing Actual RPO and RTO

An app has snapshots every 4 hours; the newest valid one was at 08:00; an incident occurs at 11:30 with no WAL/PITR. Volume restore takes 40 minutes, DB recovery 20 minutes, checking/bringing up the API 25 minutes, and incident detection took 15 minutes.

**Question:** Using the 08:00 snapshot, what window of data is lost? What is the total recovery time in this scenario?

**Answer:** Changes from after 08:00 until 11:30 are at risk of loss, i.e., **3 hours 30 minutes**. Hypothetical actual RTO is **15 + 40 + 20 + 25 = 100 minutes**, excluding any extra unforeseen delays. A 4-hour snapshot schedule says nothing about a 100-minute RTO until measured and tested.

### Exercise 3: Restoring to a New Cluster

You have a CSI snapshot and an exported Deployment YAML. The old cluster was deleted. The new cluster has not installed a CSI driver and lost the volume decryption Secret.

**Question:** Why can't you provision a PVC from the snapshot immediately? What else must be prepared?

**Guided Answer:** You need snapshot CRDs/controller, matching CSI provisioner/driver, access to the snapshot backend, supported StorageClass/topology, and encryption keys. A standalone Deployment YAML lacks Namespace, Secrets, ConfigMaps, Services/RBAC, CRDs, and external dependencies; everything required by the service must be restored.

### Exercise 4: Choosing a Strategy Matching Targets

An ordering system has a 5-minute RPO, 45-minute RTO, a database continuously writing to a PVC, and an off-cluster object store. Two proposals exist:

- **A:** Snapshot the PVC every 24 hours, no restore testing.
- **B:** Native DB base backups + log archival/PITR, volume snapshots as supplementary restore points, independent object/metadata backups, and periodic restore drills.

**Guided Answer:** B is the better approach for meeting targets because it supports point-in-time recovery and protects multiple state layers. However, you must still **measure** restore speeds, ensure continuous logs, align DB and object/queue consistency, and maintain enough capacity to meet the 45-minute RTO. You cannot guarantee 45 minutes from solution names alone.

## 16. Checklist to Evaluate Whether Snapshots Truly Recover the Service

- [ ] Clearly identify which PVC, DB, object store/queue, and Kubernetes metadata hold data.
- [ ] Verify CSI driver/VolumeSnapshotClass, snapshot controller, StorageClass, and restore capability on the target environment.
- [ ] Understand the consistency level **promised by the backend**, rather than inferring from `readyToUse=true`.
- [ ] Ensure DB backup/WAL/PITR or quiesce workflows match transactions needing protection.
- [ ] For multiple PVCs, plan consistency groups or orchestration creating aligned recovery points; never just run sequential snapshots.
- [ ] Define RPO/RTO, snapshot frequency, log retention, storage throughput, and measured recovery times.
- [ ] Back up Kubernetes metadata, CRDs/operators, Secrets/PKI, images/configs, CSI/CNI, and external services.
- [ ] Maintain copies/backups outside the failure domain when defending against backend/region/account loss.
- [ ] Understand `deletionPolicy`, retention, delete permissions, encryption/KMS, quotas, and storage costs.
- [ ] Test restoring to new PVCs in an isolated environment without creating double writers or production side effects.
- [ ] Verify data integrity, DB recovery, schema versions, endpoints, readiness, and business requests.
- [ ] Keep drill records: backup timestamps, hashes/IDs, phase durations, errors, data deltas, and runbook updates.

**Remember:** Storage snapshots capture volume state per CSI/backend capabilities, yet **a successful snapshot does not mean application consistency, independent backup, or service recoverability**. Meeting RPO/RTO requires combining proper database backups, log archiving, metadata and off-volume dependency protection, isolated restore testing, and business validation prior to traffic cutover.
