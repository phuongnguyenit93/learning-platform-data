# Volume Snapshots, Clones, and Required Add-on Components

A Kubernetes application storing data in a **PersistentVolumeClaim (PVC)** can preserve data across Pod replacements, yet that alone does not create **point-in-time copies**, **recovery points**, or **independent copies for testing**. When you need recovery after operational mistakes, test environments seeded from sample data, migrations, or faster volume provisioning, two common mechanisms are **CSI Volume Snapshots** and **PVC Volume Cloning**.

These two mechanisms differ in API, lifecycle, and purpose. A **Snapshot** captures a logical point-in-time state managed by the storage system and can serve as the source for a new PVC. A **Clone** uses an existing PVC directly as the source to provision another PVC. Both **work only when the CSI driver, controllers, and related components actually support them**; simply having Kubernetes, PVCs, or StorageClasses does not make these features ready.

Within the **Persistent Storage** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, this lesson connects storage with Pods, StatefulSets, scheduling, networking, RBAC, autoscaling, monitoring, and workload troubleshooting under **desired state and safe operations** principles. The focus is knowing **when to snapshot, when to clone, what must be installed, how to verify outcomes, and data consistency limitations**.

**After this lesson, you will be able to:**

- Distinguish **PVC/PV, VolumeSnapshot, VolumeSnapshotContent, VolumeSnapshotClass**, and the corresponding CSI components.
- Explain why **snapshot CRDs, snapshot-controller, CSI external-snapshotter sidecar, and driver support** are distinct prerequisites.
- Take a snapshot from a PVC, monitor `readyToUse`, and provision a new PVC from that snapshot.
- Clone a PVC to another PVC via `spec.dataSource` and understand namespace, StorageClass, volume mode, size, and access permission constraints.
- Distinguish **crash-consistent**, **application-consistent**, storage-native snapshots, failure-domain-isolated backups, and real restore plans.
- Handle `deletionPolicy: Delete/Retain`, snapshot/clone permissions, encryption, and risks of duplicating sensitive data.
- Practice the **source PVC → snapshot → restored PVC** and **source PVC → cloned PVC** workflows in a lab namespace when the cluster has CSI support.
- Read Events, status, and controller logs to diagnose provisioning/snapshot/restore/clone failures without touching production storage backends.

## 1. Distinguishing PV/PVC, snapshots, clones, and backups

### 1.1. PVC/PV is where applications consume live storage

A **PersistentVolumeClaim** expresses a workload's storage requirement, such as 10Gi capacity, access mode, and StorageClass. The PVC binds to a matching PersistentVolume, often dynamically provisioned by a CSI provisioner.

```text
StatefulSet / Pod
      │ mounts
      ▼
PVC data-orders-0
      │ bound
      ▼
PV pvc-...
      │ volumeHandle / CSI
      ▼
Storage backend (disk, network storage, block/filesystem...)
```

Replacing a Pod **does not necessarily** lose PVC data, yet whether an app keeps working on a new node still depends on storage type, AccessModes, CSI attach/mount, topology, and backend health. PVCs/PVs manage **live working data**, not versioned data history.

### 1.2. A Snapshot is a point-in-time state of a volume

A volume snapshot is taken from an existing PVC via a supporting CSI driver and can represent a **point-in-time copy** managed by the storage backend.

```text
Source PVC ──────→ VolumeSnapshot
                         │
                         ▼
                 VolumeSnapshotContent
                         │ CSI snapshotHandle
                         ▼
                 Snapshot on storage backend
                         │
                         ▼
                 Restored PVC (new)
```

**A snapshot is not a folder you can mount directly like a PVC.** In the standard Kubernetes CSI model, to consume data from a snapshot, you **create a new PVC** whose `dataSource` points to the `VolumeSnapshot`, and then mount that PVC into a Pod.

### 1.3. A Clone is a new PVC from an existing PVC

```text
Source PVC (Bound) ── CSI clone ──> Cloned PVC (Bound)
                                          │
                                          ▼
                                      Test Pod
```

Cloning does not require creating a separate `VolumeSnapshot` object first. The CSI provisioner/driver provisions a new volume directly from the **source PVC** per backend capabilities.

### 1.4. Backups do not equal snapshots

| Mechanism | Common purpose | Key limitations |
| --- | --- | --- |
| Active PVC/PV | Live application data | Stores no history; does not protect against accidental data deletion |
| CSI VolumeSnapshot | Short-term recovery point, backend copy-on-write/storage-native | Often shares the **same failure domain**; depends on controller/driver/backend |
| PVC clone | New volume for testing, environment branching, migration | Does not store history or guarantee physical independence on all backends |
| Backup | Managed data copy for RPO/RTO recovery, often stored remotely/off-system | Requires dedicated tooling, retention, encryption, restore drills, and governance |
| Application dump/export | Logical application copy, e.g., database dump | Speed/consistency/schema depend on app; must be stored durably |

**A fast snapshot is not automatically a safe backup.** If snapshots reside on the same storage system as the source volume, a storage backend outage can take down both. Snapshots may share underlying blocks or depend on backend metadata; always read the provider's guarantees.

## 2. CSI snapshot architecture and add-on components

Kubernetes uses the **Container Storage Interface (CSI)** to orchestrate storage through drivers. Snapshotting is an add-on set of resources and controllers; **having a CSI driver that mounts PVCs does not mean snapshots are ready**.

```mermaid
flowchart TD
    U["User / GitOps"] --> VS["VolumeSnapshot (namespaced)"]
    VS --> SC["Snapshot controller + CRDs"]
    SC --> VSC["VolumeSnapshotContent (cluster-scoped)"]
    VSC --> ES["CSI external-snapshotter sidecar"]
    ES --> DRIVER["CSI driver (CreateSnapshot/DeleteSnapshot)"]
    DRIVER --> STORE["Storage backend / physical snapshot"]
    CL["VolumeSnapshotClass (cluster-scoped)"] -. "driver + deletion policy" .-> SC
    REST["New PVC from VolumeSnapshot"] --> PROV["CSI external-provisioner"]
    PROV --> DRIVER
    STORE -. "Source data for restore" .-> DRIVER
```

This diagram shows **logical responsibilities**. Real deployments may use controllers managed by cloud providers or CSI distributions packaged differently; identify which components your cluster provider installs and operates.

### 2.1. Required components and roles

| Component | Scope/location | Role |
| --- | --- | --- |
| `VolumeSnapshot` CRD/object | **Namespaced** | User request to snapshot a PVC or bind an existing snapshot content |
| `VolumeSnapshotContent` CRD/object | **Cluster-scoped** | Links the Snapshot object to the real CSI/storage backend snapshot |
| `VolumeSnapshotClass` CRD/object | **Cluster-scoped** | Selects the CSI driver, class parameters, and `deletionPolicy` |
| Snapshot controller | Add-on control-plane component | Watches and manages binding/lifecycle of VolumeSnapshot/Content |
| CSI `external-snapshotter` sidecar | Paired with CSI controller deployment | Calls CSI RPCs to create/delete/inspect snapshots through the driver |
| CSI driver | Vendor/open-source driver | Creates snapshots/clones, manages backend, supports restore |
| CSI `external-provisioner` | Sidecar provisioning PVCs/PVs | Provisions new PVCs, including restored or cloned PVCs when supported |
| StorageClass | Cluster-scoped | Specifies the CSI provisioner and parameters for new volumes |
| PV/PVC | PV cluster-scoped, PVC namespaced | Source for snapshot/clone and target for restore/clone |
| Validation/admission and RBAC | Platform | Validates schemas, enforces permissions/policies, blocks unauthorized actions |

**Note on webhooks:** a snapshot validation webhook may be installed to enforce extra rules; packaging and availability depend on distribution version. **Do not confuse it with snapshot-controller or assume every cluster runs a webhook Pod with the same name.**

### 2.2. Not built into a fresh Kubernetes cluster by default

`VolumeSnapshot`, `VolumeSnapshotContent`, and `VolumeSnapshotClass` belong to API group `snapshot.storage.k8s.io`, which is **not present by default on every Kubernetes cluster**.

Check with read-only commands:

```bash
kubectl api-resources --api-group=snapshot.storage.k8s.io
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get storageclasses.storage.k8s.io
```

If the first command shows no snapshot resources, **do not apply a `VolumeSnapshot` manifest expecting the API to understand it**. Have the platform team confirm CRDs, controllers, drivers, and versions. Never install CRDs or snapshot-controller onto production just to run a lab.

### 2.3. Snapshot support and clone support are two separate capabilities

The CSI specification defines distinct RPCs/capabilities such as `CreateSnapshot`/`DeleteSnapshot`, `CreateVolume` with a volume content source, and controller capabilities. A driver can support:

- PVC provisioning **without snapshots**.
- Snapshots without **PVC cloning**.
- Cloning only within specific topologies or volume modes.
- Snapshots subject to backend, quota, region, or StorageClass limits.

**Seeing `StorageClass provisioner: driver.example.com` is not proof the driver implements snapshots or clones.** Check the capability matrix for your exact CSI driver version and verify in a sandbox.

## 3. Three resources of CSI VolumeSnapshot

### 3.1. `VolumeSnapshot`: request in the application namespace

Example:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-before-upgrade
  namespace: orders
spec:
  volumeSnapshotClassName: approved-snapshot-class
  source:
    persistentVolumeClaimName: orders-data
```

Meaning:

- `metadata.namespace: orders`: snapshot object created in namespace `orders`.
- `source.persistentVolumeClaimName: orders-data`: source PVC in the **same namespace**.
- `volumeSnapshotClassName`: selects a class whose CSI driver matches the source volume.
- `VolumeSnapshot` has no `spec.storageClassName`; StorageClass belongs to PVCs/PVs.

Names are illustrative; **do not apply if the objects/classes do not exist**. This is a **dynamic snapshot** of an existing PVC.

### 3.2. `VolumeSnapshotClass`: platform policy

Structural example:

```yaml
# Illustrative only; CSI driver name must match an installed driver.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: approved-snapshot-class
driver: csi.example.com
deletionPolicy: Delete
parameters: {}
```

`VolumeSnapshotClass` is **cluster-scoped** and normally managed by the platform/storage team. `driver` must match the CSI driver backing the source PV; `parameters` (if any) are driver-specific.

Two critical deletion choices:

| `deletionPolicy` | Expected behavior when VolumeSnapshot is deleted | Operational risk/requirement |
| --- | --- | --- |
| `Delete` | Snapshot controller/sidecar coordinates deleting `VolumeSnapshotContent` and the managed backend snapshot per policy | **Recovery point data can be lost**; confirm retention before deleting |
| `Retain` | Keeps `VolumeSnapshotContent`/backend snapshot when `VolumeSnapshot` is deleted per lifecycle | Can **accumulate charges and sensitive data**, requiring ownership and manual cleanup |

**`VolumeSnapshotContent`'s `deletionPolicy`** governs the lifecycle of the backend snapshot. It is **different** from a PV's `persistentVolumeReclaimPolicy`. A `Retain` class is not a full backup strategy, and `Delete` must not be used under unmanaged retention policies.

### 3.3. `VolumeSnapshotContent`: binding snapshots to the backend

The snapshot controller normally creates and binds a `VolumeSnapshotContent` when reconciling a dynamic `VolumeSnapshot`.

```yaml
# Illustrative static snapshot concept; DO NOT apply.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotContent
metadata:
  name: existing-snapshot-content
spec:
  deletionPolicy: Retain
  driver: csi.example.com
  source:
    snapshotHandle: EXISTING_BACKEND_SNAPSHOT_HANDLE
  volumeSnapshotRef:
    name: existing-point
    namespace: orders
```

This illustrates a **static/pre-provisioned snapshot**: a backend snapshot already exists with a known handle managed by the CSI driver. Never invent `snapshotHandle`, as it identifies a real snapshot on the storage backend and may even be considered sensitive metadata in some infrastructures.

With **dynamic snapshots**, regular applications **should never manually create or edit `VolumeSnapshotContent`** to "fix binding." It is cluster-scoped and requires platform privileges; wrong edits can destroy data or cross-link snapshots between tenants.

### 3.4. Two snapshot provisioning styles

| Style | User declares | Content source |
| --- | --- | --- |
| **Dynamic provisioning** | `VolumeSnapshot` naming `persistentVolumeClaimName` and class | CSI driver creates backend snapshot; controller binds Content |
| **Static provisioning** | `VolumeSnapshot`/`VolumeSnapshotContent` linking an existing backend snapshot | Real CSI snapshot handle prepared properly by the platform |

For learning and application GitOps, **dynamic snapshots from PVCs you own** are easier to govern. Static provisioning demands elevated privileges and backend knowledge; never manipulate it casually.

## 4. Snapshot creation flow and reading status

### 4.1. Main processing path

```mermaid
sequenceDiagram
    participant U as User / CI
    participant A as API server
    participant C as Snapshot controller
    participant S as CSI snapshotter sidecar
    participant D as CSI driver / backend
    U->>A: Create VolumeSnapshot (source PVC)
    A-->>C: Watch VolumeSnapshot
    C->>A: Create/bind VolumeSnapshotContent
    S->>D: CreateSnapshot(volumeHandle, params)
    D-->>S: Snapshot ID / status
    S->>A: Update VolumeSnapshotContent status
    C->>A: Update VolumeSnapshot status, readyToUse
    U->>A: Read status, Events, and Content binding
```

This diagram is a logical model; real controllers act **asynchronously**. PVC or backend volume states take time to converge, and snapshot creation may retry if the driver or storage is temporarily busy.

### 4.2. Status fields to inspect

```bash
kubectl -n orders get volumesnapshots.snapshot.storage.k8s.io
kubectl -n orders get volumesnapshot orders-before-upgrade -o yaml
kubectl -n orders describe volumesnapshot orders-before-upgrade
```

Inside `status`:

| Field | Meaning |
| --- | --- |
| `readyToUse` | Snapshot reported ready by controller/driver to serve as a restore source |
| `boundVolumeSnapshotContentName` | Name of the bound `VolumeSnapshotContent` |
| `creationTime` | Timestamp when the backend snapshot was created, if reported |
| `restoreSize` | Minimum size to account for when restoring a PVC |
| `error` | Snapshot error details from controller/driver if any |

Some fields may **be absent initially** during provisioning or depending on driver capabilities. Never assume a snapshot is broken just because `readyToUse` doesn't appear immediately after `kubectl apply`.

### 4.3. `readyToUse=True` is not proof that application data is sound

It proves the snapshot is **reported usable for restoration** at the storage layer. It **does not prove**:

- The database flushed all transactions to the volume.
- Data across multiple PVCs was captured at the **exact same logical instant**.
- The filesystem is uncorrupted or the app will start cleanly after restore.
- The snapshot was copied to an independent storage region and will survive primary backend failure.
- The data satisfies organizational security, encryption, and retention rules.

Simply seeing a `VolumeSnapshot` object succeed **is not a completed disaster recovery drill**. You must provision a restored PVC and verify real data and application startup.

## 5. Consistency: crash-consistent vs. application-consistent

This is the most critical consideration when snapshotting databases or multi-file workloads.

### 5.1. Storage/block snapshots do not understand application logic

A typical CSI snapshot captures a state equivalent to a sudden power loss or process crash, depending on the backend. That is **crash-consistency** or whatever provider-specific guarantee is documented.

Example database activity:

```text
12:00:00.100  App receives transaction
12:00:00.120  Writes to in-process buffer/cache
12:00:00.150  WAL/log may not be fsynced yet
12:00:00.170  Storage snapshot executes
12:00:00.200  App flushes data
```

A snapshot captured mid-flight may **omit data still sitting in memory**, even if the app acknowledged something internally. Recoverability depends on WAL, `fsync` semantics, filesystem behavior, and DB transactional guarantees.

**Never claim every snapshot is strictly crash-consistent**: real consistency guarantees vary by driver, filesystem, volume layout, and app write pattern. Always read CSI/storage backend documentation.

### 5.2. Application-consistent snapshots require coordination

A typical workflow:

1. Put the application into **quiesce** mode or pause required write operations.
2. Flush data, checkpoint, or invoke the database's backup API.
3. Confirm transaction/replication state is stable enough for snapshotting.
4. Trigger the snapshot or group snapshot per chosen strategy.
5. Confirm the backend snapshot reached the required point before resuming.
6. **Resume writes in a `finally`/rollback path**, ensuring the app never stays frozen indefinitely if snapshotting fails.
7. Restore the snapshot into a test environment and validate data and application startup.

For high-throughput transactional systems, databases often provide **online backup**, WAL archiving, incremental backups, or custom snapshot orchestration for consistency. Never blindly run `fsfreeze` or kill production databases from generic blog tips; follow runbooks approved by database and storage owners.

### 5.3. Multiple PVCs do not snapshot atomically on their own

A database may separate data, WAL, and metadata onto distinct PVCs. Creating three `VolumeSnapshot` objects sequentially **does not guarantee all three capture the exact same logical point in time**. For multi-volume application consistency:

- Use the database's native backup protocol.
- Use volume group snapshots only when **cluster, CRDs, CSI driver, and storage backend actually support** that feature.
- Or coordinate quiesce/flush/restore per application runbook.

**`VolumeGroupSnapshot` is an add-on capability**, never assumed available solely because `VolumeSnapshot` works.

### 5.4. Check more than whether files exist

A proper restore test for critical data should:

- Run integrity/checksum or database consistency checks.
- Boot the application in an isolated environment.
- Verify schema version, migration state, WAL replay, and sample business records.
- Measure elapsed time from restore request to healthy service (**actual RTO**).
- Compare the latest recoverable timestamp against the **RPO** goal.

A snapshot reporting `readyToUse=True` that fails to boot the database **does not meet recovery objectives**.

## 6. Restoring a snapshot: creating a new PVC from `VolumeSnapshot`

Restoration **restores into a new PVC**, never automatically overwriting a PVC currently mounted by a live application.

Example target PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-restore
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-sc
  resources:
    requests:
      storage: 10Gi
  dataSource:
    name: orders-before-upgrade
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

**Processing flow:**

1. The source `VolumeSnapshot` must exist in the right namespace and report ready when needed.
2. The CSI external-provisioner sees the new PVC with `dataSource` of kind `VolumeSnapshot`.
3. The driver/storage backend creates the target volume from the referenced snapshot.
4. The target PVC binds to the new PV.
5. A Pod mounts the target PVC and performs **content verification and application startup**.

### 6.1. Compatibility conditions to check

- The target PVC's `storageClassName` must use a **compatible provisioner/CSI driver** matching the snapshot backend. There is no standard mechanism to restore a driver A snapshot onto an arbitrary driver B volume.
- `resources.requests.storage` must **not be smaller than required for restore** (`restoreSize` or driver minimums) and must respect StorageClass size rules/increments.
- `volumeMode` (Filesystem/Block) and access modes must fit the driver and source; do not switch `volumeMode` casually without verified support.
- The target PVC must normally live in the **same namespace as the `VolumeSnapshot`** when using standard `dataSource`.
- If the StorageClass uses `WaitForFirstConsumer`, the target PVC may wait for a consumer Pod and scheduler topology selection before binding; a **Pending PVC isn't automatically an error**.
- Restored/cloned volumes **hold the exact same sensitive data** as the source. RBAC and admission must control who can read or start Pods against target PVCs.

### 6.2. Never mount the live PVC to "restore in place"

Safe practice:

```text
Source PVC (production) ── take snapshot ──> Snapshot S1
                                                │
                                                ▼
                                        New restored PVC
                                                │
                                                ▼
                                     Dedicated verification Pod
```

Do not run `kubectl edit pvc` trying to give an active Bound PVC a new `dataSource`; PVC fields are immutable and **restoration is not an arbitrary in-place overwrite**.

To bring restored data back into production, follow a cutover runbook: pause writers, verify consistency, switch StatefulSet/PVC references cleanly, account for AccessModes/attach/detach, DNS/Service, backups, and rollback. Many workflows require controlled data copy/migration or claim swapping rather than patching one PVC.

## 7. Cloning a PVC: creating a direct copy from a claim

PVC cloning uses an **existing PVC** as the `dataSource` of a new PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-test-clone
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-sc
  resources:
    requests:
      storage: 10Gi
  dataSource:
    kind: PersistentVolumeClaim
    name: orders-data
```

### 7.1. Prerequisites for standard PVC cloning

1. The source PVC **exists and is Bound**, backed by a volume whose CSI driver supports cloning.
2. Source and target PVCs reside in the **same namespace** under standard `dataSource` cloning.
3. Both volumes align on **StorageClass/CSI driver** and **`volumeMode`**, and the target PVC's size request is greater than or equal to the source PVC per cloning rules.
4. Both the driver and external-provisioner support CSI volume cloning; not every CSI driver does.
5. If the StorageClass uses topology/`WaitForFirstConsumer`, provisioning can wait for a consumer Pod.
6. Cloning duplicates storage bytes only; the application must handle duplicated database identities, node IDs, credentials, and state.

Do not assume clone permissions come from **RBAC `get pvc`**. Creating a target PVC via `dataSource` can duplicate sensitive data from the source PVC; this is an **indirect data-read risk** that must be governed by namespace isolation, PVC/Pod creation rights, and admission policies.

### 7.2. A clone is a new object, not continuous sync

Once created:

```text
Source PVC ── internal snapshot/clone chosen by CSI backend ──> Cloned PVC
     │                                                             │
     ├── writes after clone time                                   └── independent edits
     └── do not sync automatically to clone
```

Cloning is **not real-time replication**. Subsequent writes to the source PVC **do not propagate to the cloned PVC**, and writes to the clone do not alter the source in valid implementations. Still, the backend may use copy-on-write/shared blocks under the hood for speed/cost, so **logical independence does not automatically mean two physically failure-domain-isolated copies**.

### 7.3. Can you clone while the source is mounted?

Some CSI backends allow cloning from an actively mounted volume; others impose limits or special conditions. Even when permitted by the backend, **copied data can be application-inconsistent if writers are active**.

When cloning for database testing, coordinate quiescing/backups/checkpoints or clone from an approved point per runbook. Never assume "clone succeeded" means the cloned database boots safely or that sensitive data is anonymized.

## 8. Snapshot or clone? Selection matrix

| Criterion | Snapshot → restore PVC | Direct PVC clone |
| --- | --- | --- |
| API source | `VolumeSnapshot` object of the PVC | Source `PersistentVolumeClaim` |
| Intermediate object | Requires Snapshot/Content/Class | No user-created VolumeSnapshot object needed |
| Multiple restores from one fixed point | **Well suited**, while snapshot is retained and backend permits | Needs separate source/state management to preserve a static point |
| Pre-migration checkpoint | **Well suited** once consistency is checked | Can create a test copy, but keeps no rollback history on its own |
| Isolated copy for test environments | Yes, via restored PVC | **Well suited** for direct cloning |
| Usable as sole backup | **Should not be** | **No** |
| CSI components needed | CRDs, snapshot-controller, external-snapshotter, snapshot-capable driver, provisioner to restore | Clone-capable CSI driver/provisioner |
| Retention governance | SnapshotClass/Content `deletionPolicy`, backend snapshot | Target PVC/PV reclaim policy; no separate Snapshot object |
| App consistency | Requires app coordination if needed | Also requires coordination if source is actively written |
| Cost | Per backend incremental/snapshot/retention model | Per new volume, copy-on-write/capacity model |
| Data exposure risk | Creators of snapshots/restores can copy data | Creators of cloned PVCs can copy data |
| Failure domain | Often shares backend with source | Usually shares or depends on source backend |

**Decision hint:** to **retain multiple recovery points** with retention policies, use snapshots (paired with proper off-cluster backups). To spin up **one new volume from a live PVC** for testing or branching, use cloning when driver-supported. To **survive losing the storage backend or region**, neither suffices without an independent copy.

## 9. Infrastructure prerequisites to verify beforehand

### 9.1. Inventory volume provisioning capabilities

```bash
kubectl get storageclasses.storage.k8s.io
kubectl get storageclasses.storage.k8s.io -o yaml

# Read-only if granted cluster-level PV/node view
kubectl get persistentvolumes
kubectl get csidrivers.storage.k8s.io
```

Check specifically:

- Does the StorageClass provisioner actually support snapshots/clones?
- Is `volumeBindingMode` `Immediate` or `WaitForFirstConsumer`?
- Are there provider capacity or snapshot-count limits/quotas?
- Is the source PVC `Bound` with a compatible `volumeMode`?
- Does the driver support resizing, topology, and attach/mount on target node pools?
- Is the cluster running compatible versions of snapshot-controller/snapshotter sidecars?

Not all cluster-scoped resources are visible to namespace-scoped accounts. On `Forbidden`, request capability info from the platform team instead of escalating privileges yourself.

### 9.2. SnapshotClass must match the CSI driver

Common misconfiguration:

```text
Source PVC → StorageClass provisioner: csi.vendor-a.example
VolumeSnapshotClass.driver: csi.vendor-b.example
                         ↳ Does not match source driver
```

Never pick a SnapshotClass solely because its name includes "fast" or "default." Match the exact driver and backend parameters. If a cluster has **multiple default VolumeSnapshotClasses for the same driver**, omitting `volumeSnapshotClassName` can fail; specify the class **explicitly** where appropriate.

### 9.3. Storage topology can restrict restores and clones

A volume can be tied to a specific **zone, node pool, disk type, or storage array**. When creating a new volume from a snapshot/clone:

- The driver may require restoring in the source's region/zone.
- `WaitForFirstConsumer` makes the target PVC wait for a consumer Pod to pick topology.
- A snapshot in region/zone A may not restore directly into B unless cross-zone/region copying is supported.
- Even a Bound PVC can fail mounting due to attach limits or `ReadWriteOnce`.

Never "fix" errors by deleting `nodeAffinity`, editing cluster-scoped PVs, or swapping StorageClasses blindly in production.

### 9.4. `ReadWriteOnce` does not mean strictly one Pod cluster-wide

`ReadWriteOnce` normally means a volume can be mounted **read-write by one node** at a time per driver, not necessarily exclusive to one Pod. `ReadWriteOncePod` (when supported by CSI and cluster) expresses single-Pod exclusivity.

When testing clones/restores, use **dedicated target PVCs** and separate Pods instead of trying to mount the source PVC across multiple nodes simultaneously, which can trigger `Multi-Attach error`.

## 10. RBAC, sensitive data, and duplication risks

Snapshots and clones are not purely storage mechanics. They allow **duplicating data** onto a new Pod controlled by whoever creates the snapshot or clone.

### 10.1. Who can duplicate data?

Suppose a namespace holds a database PVC containing customer records. An account allowed to create PVCs, `VolumeSnapshots`, and Pods can spin up a copy of that volume and read its data, subject to CSI capabilities and cluster policy. **Never assume someone needs `get secrets` or access to the original database Pod to read volume contents.**

Principles:

1. Restrict **who can create/read/delete `VolumeSnapshots`** in namespaces holding sensitive data.
2. Restrict **who can create PVCs with `dataSource`** and **who can create Pods mounting PVCs**.
3. Enforce admission policies governing **`dataSource.kind`, `name`, StorageClass, namespace, and ownership labels**.
4. When snapshotting/cloning into test environments, **mask/anonymize data** and isolate IAM, networking, and Secrets.
5. Audit who created snapshots/clones, from which source, for what purpose, and retention limits.

### 10.2. Standard RBAC does not filter every field value

A Role granting `create persistentvolumeclaims` **does not restrict** a user to creating empty PVCs. Without additional admission or storage controls, they can specify `dataSource` within API bounds.

Example **read-only** snapshot observer Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: snapshot-observer
  namespace: orders
rules:
  - apiGroups: ["snapshot.storage.k8s.io"]
    resources: ["volumesnapshots"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["persistentvolumeclaims", "pods"]
    verbs: ["get", "list", "watch"]
```

This grants **no permission to create snapshots**; bind it to an approved identity via RoleBinding if needed. Reading `VolumeSnapshotContent` and `VolumeSnapshotClass` typically requires cluster-scoped RBAC; do not grant that to application pipelines unless required.

### 10.3. Encryption, Secrets, and auditing

- Snapshots/clones **copy all sensitive data** inside the filesystem/database, including credential files written into the PV by apps.
- If the source volume is encrypted, understand how the backend handles **encryption keys**, key rotation, and cross-environment restore permissions.
- Never log `snapshotHandle` or sensitive backend metadata publicly.
- Run restore tests in approved namespaces/clusters; never pull production data onto laptops or shared environments.
- Deleting a cloned PVC does not prove underlying blocks were physically sanitized; retention and sanitization depend on the storage backend.

**An API-valid snapshot can still violate data governance policies** if the creator lacks authorization to copy business data. Snapshot/clone governance must combine RBAC, admission, IAM/storage controls, and application security.

## 11. Retention, `Delete`/`Retain`, and costs

### 11.1. Three lifecycles to govern separately

```text
Source PVC/PV ── active working data source
     │
     └── VolumeSnapshot + VolumeSnapshotContent ── backend snapshot
                  │
                  └── Restored or cloned PVC/PV ── new data volume
```

Deletions impact each differently:

| Action | What you must NOT assume |
| --- | --- |
| Delete Pod using source PVC | Source PVC is not auto-deleted just because the Pod was deleted, unless another owner/lifecycle deletes it |
| Delete source PVC after snapshot is ready | Do not assume the backend snapshot is deleted too |
| Delete `VolumeSnapshot` with `deletionPolicy: Delete` | **May delete backend snapshot data**; confirm policy first |
| Delete `VolumeSnapshot` with `deletionPolicy: Retain` | Backend snapshot/Content remains; **costs and sensitive data do not vanish** |
| Delete cloned or restored PVC | Target volume has its own PV/reclaim lifecycle; does not delete the source snapshot |
| Delete namespace | Does not guarantee **cluster-scoped** resources and backend storage are wiped if retention keeps them |

### 11.2. When to choose `Retain`?

Choose `Retain` if your organization needs to keep backend snapshots even if a `VolumeSnapshot` object is accidentally deleted or must be handed off separately. To stay safe, maintain:

- Designated owners and tracking of snapshot/backend handles.
- Retention schedules, legal holds, and formal deletion policies.
- Quota/billing alerts and cleanup workflows for cluster-scoped `VolumeSnapshotContent`.
- Access controls over retained snapshots.
- Verified procedures to re-import snapshot handles via static provisioning if needed.

**Never set `Retain` "just in case" and then abandon the resources.** Unowned snapshots accumulate holding sensitive data and accruing costs.

### 11.3. Capacity and cost accounting

Not every snapshot is a full copy matching the PVC's size:

- Some backends use incremental/copy-on-write snapshots, billing only changed blocks.
- Others bill by logical/physical size, snapshot count, IOPS, throughput, replication, or retention age.
- Clones may allocate full copies or shared blocks depending on the vendor.
- Keeping many long-lived snapshots can pin old blocks and prevent space reclamation as the source mutates.

Never forecast costs purely as `snapshot count × PVC size` without checking the backend pricing model. Monitor snapshot count, age, delta size, storage tier, and actual retention.

## 12. Safe lab: snapshot → restore PVC and clone source PVC

**Objective:** create a source PVC with a dummy file, take a snapshot, restore a new PVC from the snapshot, and clone a PVC directly from the source. Then mount each target PVC into its own **read-only Pod** to confirm identical contents.

**Mandatory prerequisites before running the lab:**

- A **sandbox** cluster authorized to provision real storage; on cloud CSI, PVCs/snapshots/clones can incur costs.
- An approved **CSI StorageClass** supporting **dynamic provisioning and cloning**.
- A matching **VolumeSnapshotClass** aligned with the source driver, with the snapshot stack/CRDs/controller running.
- Permissions to create namespaces, PVCs, Pods, `VolumeSnapshots`, read Events/`VolumeSnapshot` status, and run `pods/exec`/logs in the lab namespace.
- Enough quota/capacity for at least **three small PVCs** (source, restored, clone) plus one snapshot.
- No sensitive data; sample file contains only `version=v1`.

**If any prerequisite is missing, never force the cluster by installing CRDs/drivers or escalating privileges.** Study the manifests read-only and discuss capabilities with your platform team.

### 12.1. Pick real StorageClass and SnapshotClass

```bash
kubectl config current-context
kubectl cluster-info

kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl api-resources --api-group=snapshot.storage.k8s.io
```

Inspect the platform-approved classes:

```bash
# Replace CSI_LAB_STORAGECLASS and CSI_LAB_SNAPSHOTCLASS with real names
kubectl get storageclass CSI_LAB_STORAGECLASS -o yaml
kubectl get volumesnapshotclass CSI_LAB_SNAPSHOTCLASS -o yaml
```

**Do not run these two commands verbatim**: uppercase tokens are placeholders. Verify:

- `StorageClass.provisioner` matches `VolumeSnapshotClass.driver`.
- Check whether `VolumeSnapshotClass.deletionPolicy` is `Delete` or `Retain` and who cleans up backend snapshots.
- Confirm the driver supports snapshots and clones in your sandbox.
- Check minimum PVC sizes accepted by the class; examples below use `1Gi` and may need adjustment per sandbox policy.

### 12.2. Create the lab namespace

```bash
kubectl create namespace storage-snapshot-lab
kubectl auth can-i create persistentvolumeclaims -n storage-snapshot-lab
kubectl auth can-i create volumesnapshots.snapshot.storage.k8s.io \
  -n storage-snapshot-lab
kubectl auth can-i create pods -n storage-snapshot-lab
kubectl auth can-i get volumesnapshots.snapshot.storage.k8s.io \
  -n storage-snapshot-lab
```

If this namespace already exists or belongs to another owner, use an approved dedicated namespace and update all manifests/commands consistently. **Never delete a shared namespace** just to clean up a lab.

### 12.3. Save `01-source-pvc.yaml`

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-source
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
```

**Before applying**, replace `CSI_LAB_STORAGECLASS` with the real StorageClass name and verify capacity support. If `volumeBindingMode: WaitForFirstConsumer`, the PVC **may stay Pending until a Pod uses it**; do not treat that as an error.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 01-source-pvc.yaml
kubectl -n storage-snapshot-lab apply -f 01-source-pvc.yaml
kubectl -n storage-snapshot-lab get pvc snapshot-source -o wide
```

### 12.4. Save `02-source-writer.yaml` to write a dummy file

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: source-writer
  labels:
    app: snapshot-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'version=v1\n' > /data/version.txt
          sync
          echo "Source data written"
          exec sleep 3600
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-source
```

Workflow:

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 02-source-writer.yaml
kubectl -n storage-snapshot-lab apply -f 02-source-writer.yaml
kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/source-writer --timeout=180s

kubectl -n storage-snapshot-lab get pvc snapshot-source -o wide
kubectl -n storage-snapshot-lab logs pod/source-writer -c writer
kubectl -n storage-snapshot-lab exec pod/source-writer -c writer -- \
  cat /data/version.txt
```

Expected output:

```text
version=v1
```

Running `sync` and halting writes keeps the lab simple, yet **is not an application-consistency guarantee for production databases**. On `Permission denied` or `FailedMount`, inspect CSI driver, `fsGroup`, modes/permissions, and Events; never switch to `hostPath` or enable `privileged`.

### 12.5. Create a snapshot from the source PVC

Save `03-snapshot.yaml`:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: snapshot-v1
spec:
  volumeSnapshotClassName: CSI_LAB_SNAPSHOTCLASS
  source:
    persistentVolumeClaimName: snapshot-source
```

Replace `CSI_LAB_SNAPSHOTCLASS` with the real SnapshotClass compatible with the source CSI driver before applying.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 03-snapshot.yaml
kubectl -n storage-snapshot-lab apply -f 03-snapshot.yaml

kubectl -n storage-snapshot-lab get volumesnapshots.snapshot.storage.k8s.io
kubectl -n storage-snapshot-lab describe volumesnapshot snapshot-v1

# Wait for readyToUse=true as reported by CRD/controller
kubectl -n storage-snapshot-lab wait \
  --for=jsonpath='{.status.readyToUse}'=true \
  volumesnapshot/snapshot-v1 --timeout=300s
```

Then read status fields:

```bash
kubectl -n storage-snapshot-lab get volumesnapshot snapshot-v1 \
  -o jsonpath='{.status.readyToUse}{"\n"}{.status.boundVolumeSnapshotContentName}{"\n"}{.status.restoreSize}{"\n"}'
```

**If the wait times out:** do not apply the restore PVC yet. Inspect `status.error`, Events, and ask the platform team to check snapshot-controller/CSI snapshotter logs. The snapshot may still be provisioning or failing on quotas, class mismatches, or backend timeouts.

### 12.6. Save `04-restore-clone-pvcs.yaml`

This file creates **two new PVCs**: one restored from the snapshot, one cloned directly from the source PVC.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-restored
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
  dataSource:
    apiGroup: snapshot.storage.k8s.io
    kind: VolumeSnapshot
    name: snapshot-v1
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-clone
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
  dataSource:
    kind: PersistentVolumeClaim
    name: snapshot-source
```

Before applying, replace **both** `CSI_LAB_STORAGECLASS` placeholders with the chosen class. If the snapshot's `restoreSize` or source PVC size exceeds `1Gi`, adjust the target PVCs' requests per driver rules; never shrink a data volume.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 04-restore-clone-pvcs.yaml
kubectl -n storage-snapshot-lab apply -f 04-restore-clone-pvcs.yaml

kubectl -n storage-snapshot-lab get pvc -o wide
kubectl -n storage-snapshot-lab get events \
  --sort-by=.metadata.creationTimestamp
```

If target PVCs stay Pending due to `WaitForFirstConsumer`, proceed to create the reader Pods in the next step so the scheduler picks topology. If they stay Pending due to `invalid dataSource`, `unsupported cloning`, quota, or backend error, resolve the capability gap instead of arbitrarily editing `dataSource`.

### 12.7. Save `05-verify-pods.yaml`

Two Pods strictly **reading** the restored and cloned volumes:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-reader
  labels:
    app: snapshot-lab-reader
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          cat /data/version.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-restored
        readOnly: true
---
apiVersion: v1
kind: Pod
metadata:
  name: clone-reader
  labels:
    app: snapshot-lab-reader
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          cat /data/version.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-clone
        readOnly: true
```

Run:

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 05-verify-pods.yaml
kubectl -n storage-snapshot-lab apply -f 05-verify-pods.yaml

kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/restore-reader --timeout=180s
kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/clone-reader --timeout=180s

kubectl -n storage-snapshot-lab get pvc,pods -o wide
kubectl -n storage-snapshot-lab logs pod/restore-reader -c reader
kubectl -n storage-snapshot-lab logs pod/clone-reader -c reader
```

Once both PVCs bind, CSI mounts succeed, and data copies cleanly, **each reader Pod's** logs should show:

```text
version=v1
```

This is the **expected output**, not captured output from a pre-run cluster. Both target PVCs must have names **different from the source PVC**; the two reader Pods are also separate Pods, so reading does not require concurrently mounting the source PVC across multiple nodes.

**Learning verification passes** when you collect evidence of:

1. `snapshot-v1.status.readyToUse=True`.
2. `snapshot-restored.status.phase=Bound` and `snapshot-clone.status.phase=Bound`.
3. Both reader Pods mount cleanly and read `version=v1` on their respective PVCs.
4. The SnapshotClass has a clear deletion policy and target PVCs provisioned on the intended CSI StorageClass.

For real business systems, step 3 **is not enough** to prove consistency/backup quality: full application-level integrity and restore tests are required.

### 12.8. Testing data mutation post-clone (optional, sandbox only)

Clones and restores are **separate volumes** from the source. You can verify mutating the clone does not alter the source by:

1. Deleting `clone-reader` to avoid mount/access mode conflicts.
2. Creating a **dedicated Pod** mounting `snapshot-clone` read-write per policy.
3. Changing `version.txt` on the clone to another dummy value.
4. Re-reading `snapshot-source` and `snapshot-restored` to confirm they stayed untouched.

Never perform this on sensitive data or production source volumes. Because target mutations and mounts depend on CSI, the standard lab stays **read-only** to prevent accidental sample data corruption.

### 12.9. Cleanup and checking retention

**Before deleting the snapshot**, verify `VolumeSnapshotClass.deletionPolicy`. If it is **`Retain`**, backend snapshots/`VolumeSnapshotContent` can persist and incur costs even after deleting the namespace. Coordinate retention cleanup with the platform team; **never delete the namespace assuming everything is wiped**.

Once confirmed the lab holds no data worth keeping and the class uses **`Delete`**, suggested cleanup order:

```bash
# Delete Pods first to release mounts
kubectl -n storage-snapshot-lab delete -f 05-verify-pods.yaml
kubectl -n storage-snapshot-lab delete -f 02-source-writer.yaml

# Delete target/restored/cloned PVCs
kubectl -n storage-snapshot-lab delete -f 04-restore-clone-pvcs.yaml

# Delete snapshot per VolumeSnapshotContent deletionPolicy
kubectl -n storage-snapshot-lab delete -f 03-snapshot.yaml

# Delete source PVC last
kubectl -n storage-snapshot-lab delete -f 01-source-pvc.yaml
```

Delete the namespace only if **you created it yourself** and verified remaining resources/costs:

```bash
kubectl -n storage-snapshot-lab get pvc,volumesnapshots.snapshot.storage.k8s.io
kubectl delete namespace storage-snapshot-lab
```

If the class uses `Retain`, cluster-scoped `VolumeSnapshotContent` exists, PVs/PVCs use `Retain`, or CSI controllers still hold finalizers, follow the platform runbook to verify and clean up. **Never strip finalizers or manually delete cluster-scoped PVs/`VolumeSnapshotContent`/backend snapshots** just because a `delete` command hasn't finished yet.

## 13. Designing a safe backup/snapshot pipeline

A pipeline can use snapshots as **checkpoints**, provided steps and ownership are explicit:

```mermaid
flowchart TD
    PLAN["Pick RPO/RTO, retention, data classification"] --> PRE["Precheck PVC, driver, quota, backend"]
    PRE --> APP["Quiesce / DB backup protocol"]
    APP --> SNAP["Create VolumeSnapshot and wait readyToUse"]
    SNAP --> RESUME["Always resume writes per runbook"]
    RESUME --> TEST["Provision test restored PVC"]
    TEST --> VERIFY{"Integrity + app smoke tests pass?"}
    VERIFY -- "No" --> INC["Alert failure, keep evidence, keep good copies"]
    VERIFY -- "Yes" --> COPY["Copy/back up to independent failure domain if needed"]
    COPY --> RET["Retention, encryption, auditing, cleanup"]
```

### 13.1. Choosing RPO/RTO and snapshot frequency

- **RPO (Recovery Point Objective)**: maximum tolerable time window of data loss (e.g., max 15 minutes); never assumed achieved merely by scheduling a 15-minute CronJob if snapshots fail or lack consistency.
- **RTO (Recovery Time Objective)**: maximum tolerable time to restore service, covering PVC provisioning, attach/mount, app recovery, DNS/Service, and business verification.
- **Retention**: how many checkpoints to keep, for how long, where they reside, and who can delete them.
- **Recovery domain**: losing a Pod, node, zone, storage backend, cluster, or region requires different recovery strategies.

A 1-minute snapshot has little value if the **storage backend hosting both source and snapshot** suffers total failure. Organizations need off-failure-domain backups and/or replication aligned with identified risks.

### 13.2. A CronJob does not automatically turn snapshots into data protection

A CronJob can call the API to create `VolumeSnapshots`, yet it must also:

- Run with scoped `ServiceAccount`/RBAC protecting data sources.
- Prevent overlapping uncoordinated snapshot runs.
- Wait for `readyToUse`, detect timeouts, and alert on errors.
- Coordinate application backup/flush hooks, guaranteeing writes resume even if the job fails.
- Cap snapshot retention to avoid backend pressure and cost spikes.
- Use idempotent naming and cleanup so it never deletes newly created snapshots or the last recovery point.

Never grant a CronJob `cluster-admin` or cluster-wide Secret access just to snapshot an application's PVC.

### 13.3. Application identity after restore/clone

Cloned data can carry:

- Database node IDs or cluster membership IDs.
- Leader/election state, replication offsets, or transaction logs.
- Production-only endpoint URLs, credentials, hostnames, and configs.
- Customer records that must be anonymized for test environments.

Never boot a **clone of a production database** on the same network without stripping identity and blocking egress, or it may connect back to the production cluster, corrupt data, or leak credentials. Restore tests need isolated namespaces/networks, dedicated NetworkPolicies/Secrets, and data masking.

## 14. Common errors and troubleshooting

| Symptom | Likely cause | Inspection and resolution |
| --- | --- | --- |
| API does not recognize `VolumeSnapshot` | Missing snapshot CRDs or wrong API version | `kubectl api-resources --api-group=...`, check with platform |
| `VolumeSnapshot` created yet `readyToUse` stays blank | Snapshot controller/sidecar/CSI backend hasn't processed; quota/driver error | `describe volumesnapshot`, `status.error`, controller logs via platform |
| SnapshotClass not found error | Wrong `volumeSnapshotClassName` or class not installed | `get volumesnapshotclasses`, verify capability |
| `SnapshotClass.driver` doesn't match PVC | StorageClass provisioner differs from snapshot CSI driver | Cross-check StorageClass/PV driver/SnapshotClass |
| Snapshot times out under heavy PVC writes | Slow backend, quota, heavy workload I/O, or CSI limit | Monitor backend, apply app quiescing per runbook |
| Snapshot ready yet restored DB fails | Insufficient crash consistency, missing WAL, multi-PVC skew | App-consistent backups, integrity testing |
| Restored PVC stays Pending | Snapshot not ready, driver unsupported, wrong size/class/`volumeMode`, `WaitForFirstConsumer` | `describe pvc`, Events, snapshot status, topology |
| Cloned PVC stays Pending/`unsupported dataSource` | CSI driver/external-provisioner lacks cloning, source PVC unbound | Check capability/version/source PVC |
| `DataSource` accepted by API yet no PV created | API validation differs from backend provisioning | Inspect PVC Events, CSI external-provisioner, driver logs |
| Restored PVC request smaller than `restoreSize` | Below snapshot/driver minimum | Raise target PVC request before Bound |
| Restore Pod `FailedMount` | CSI node plugin, attachment, node/zone affinity | Pod Events, PV topology, driver health |
| `Multi-Attach error` | Source/target PVC attached on another node incompatible with access mode | Stop shared Pod, check AccessModes and attachments |
| Clone succeeds yet writes affect production | App used copied production credentials/endpoints or rejoined original cluster | Isolate identity/network/Secrets, audit app config |
| Deleted `VolumeSnapshot` yet backend snapshot remains | `deletionPolicy: Retain`, controller/cleanup failure | `VolumeSnapshotContent`/backend inventory, retention runbook |
| Backend snapshot vanished when object deleted | `Delete` policy without independent backup | Review deletion policies, retention, and audits |
| Quotas/storage bill spike after many snapshots | Incremental chains, cloned volumes, retained contents | Audit snapshot age/size, lifecycles, and billing |
| SnapshotClass valid yet won't restore cross-region | Backend topology lacks cross-region restore | Design explicit backup/copy to target region |
| Snapshot ready yet direct PVC clone fails | Snapshot and clone are separate CSI capabilities | Test each capability separately; never infer clone from snapshot |
| PVC creator can read sensitive cloned data | Over-broad `create pvc dataSource`/Pod permissions; missing admission | Audit RBAC, data ownership, admission, and audit logs |
| Deleted namespace yet `VolumeSnapshotContent` stays | Cluster-scoped Content, `Retain` policy, or finalizer | Platform inventories resources and backend before cleanup |

### 14.1. Layered inspection commands

```bash
# Lab namespace
kubectl -n storage-snapshot-lab get pvc -o wide
kubectl -n storage-snapshot-lab get volumesnapshots.snapshot.storage.k8s.io
kubectl -n storage-snapshot-lab describe volumesnapshot snapshot-v1
kubectl -n storage-snapshot-lab describe pvc snapshot-restored
kubectl -n storage-snapshot-lab describe pvc snapshot-clone
kubectl -n storage-snapshot-lab get events \
  --sort-by=.metadata.creationTimestamp

# Cluster-scoped, only when granted read permissions
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshotcontents.snapshot.storage.k8s.io
kubectl get storageclasses
```

Never read `VolumeSnapshotContent` details or backend handles of other tenants without authorization. On `Forbidden`, **escalate to the proper owner** rather than requesting `cluster-admin`.

### 14.2. Distinguish four failure layers

1. **API/CRD/admission:** resource rejected, invalid schema, RBAC denied.
2. **Snapshot controller/CSI sidecar:** object saved yet fails to reconcile/bind or invoke CSI snapshot cleanly.
3. **Storage backend/provisioning:** snapshot/clone/restore lacks quota, capability, topology, or keys/credentials.
4. **Pod/application:** volume Bound yet mount fails, permissions mismatch, data inconsistent, or app fails to start.

Never run `kubectl rollout restart` on a Deployment to fix a missing CSI snapshot controller; likewise, never edit a SnapshotClass when the real failure is database crash consistency.

### 14.3. Three concrete scenarios

**Scenario A — Source PVC Bound, `VolumeSnapshot` created yet `readyToUse` stays False.** Check `status.error`, Events, and confirm `VolumeSnapshotClass.driver` matches the source PV's CSI driver. If the class name is right, ask platform to inspect snapshot-controller, CSI snapshotter, and the backend. Do not spawn dozens of duplicate snapshots to "retry" before identifying the fault.

**Scenario B — Snapshot ready, restored PVC Bound, yet database reports corruption on boot.** Likely an **application consistency** failure: WAL, checkpointing, multi-PVC skew, or unflushed writes. Do not blame CSI solely because the storage-level snapshot reported ready. Use DB-native backup protocols, restore tests, and consistency checks.

**Scenario C — QA team clones production PVC and the clone connects back to the production database.** Copied data carries state, connection strings, and credentials. Isolate networking, swap Secrets, reset member identities, and mask data before starting. If sensitive data was copied into an unauthorized space, trigger organizational incident/data governance procedures.

## 15. Checklist before adopting snapshots/clones in production

1. **Clarify objective:** snapshot checkpoint, restore, clone testing, or backup/DR; avoid calling every copy a "backup."
2. **Verify CRDs:** `VolumeSnapshot`/`VolumeSnapshotContent`/`VolumeSnapshotClass` present at matching API versions.
3. **Verify controllers:** snapshot-controller, CSI external-snapshotter, external-provisioner, and CSI driver supported by platform.
4. **Select right class:** `VolumeSnapshotClass.driver` matches source PVC's CSI driver; target StorageClass is compatible.
5. **Confirm driver capabilities:** snapshot, restore, clone, expansion, filesystem/block mode, and topology are distinct checks.
6. **Define application consistency:** DB quiesce/WAL/checkpointing, multi-PVC/group snapshots per actual support.
7. **Verify restores:** new PVC Bound, data/app boots cleanly, integrity checks pass, and actual RTO/RPO recorded.
8. **Scope permissions:** control who creates snapshots, clones, PVCs, Pods, and who reads target data.
9. **Enforce data classification:** mask/anonymize production data for test copies; protect snapshot handles/metadata.
10. **Encryption and keys:** CSI/backend KMS, rotation/revocation, cross-environment restore permissions, and auditing.
11. **Design retention:** `Delete`/`Retain`, PV reclaim policy, ownership, costs, legal holds, and cluster-scoped Content cleanup.
12. **Monitor capacity/quotas:** snapshot count, age, size/delta blocks, new volumes, and backend storage bills.
13. **Account for topology and scheduling:** zones, node pools, `WaitForFirstConsumer`, AccessModes, and attach/mount.
14. **Never edit Bound PVCs casually:** restore into a new PVC, test, and cut over via application procedures.
15. **Never treat snapshots as standalone DR:** evaluate failure domains, off-cluster backups, and backend-loss recovery paths.
16. **Deploy via controlled GitOps/pipelines:** pre/post checks, idempotency, deadlines, and backoff retries.
17. **Avoid faulty auto-cleanup:** never delete the final recovery point or purge snapshots before `readyToUse` confirms.
18. **Protect infrastructure permissions:** prevent apps from arbitrarily editing `VolumeSnapshotContent`/SnapshotClasses or storage drivers.
19. **Observe by layer:** API/CRD → controller/CSI → PV/PVC/binding → Pod mount → application integrity.
20. **Run periodic drills:** restore representative data, check schemas, network isolation, TLS/Secrets, and recovery duration.

## 16. Decision-making scenario exercises

### Scenario 1 — Need a checkpoint before a schema upgrade

A StatefulSet database is preparing an upgrade with potentially incompatible schema changes. The team wants a rollback point.

**Question:** Is taking a `VolumeSnapshot` while the DB continuously writes sufficient?

**Guidance:** Not by default. Use the DB's backup protocol or proper quiesce/checkpointing, take the snapshot, wait for ready, test restoring into an isolated environment, and verify recovery. Only then run the migration with a rollback/rollforward plan. Once a schema mutates, logic rollbacks aren't achieved purely by switching traffic.

### Scenario 2 — Cloning production data for performance testing

The QA team wants to clone a PVC holding customer data into a test namespace.

**Question:** Is QA's `create pvc` RBAC permission enough for security compliance?

**Guidance:** No. You need data owner approval, clone capability/namespace compliance, data anonymization, isolated IAM/Secrets/networking, short retention, and auditing. Standard `dataSource` does not grant cross-namespace cloning permissions; never work around it by opening cluster-wide storage privileges.

### Scenario 3 — Retained snapshots and rising storage bills

A team deletes all `VolumeSnapshots` in their namespace, yet the backend still bills for numerous snapshots.

**Question:** Kubernetes bug or lifecycle policy?

**Guidance:** Inspect `deletionPolicy: Retain`, cluster-scoped `VolumeSnapshotContent`, backend inventory, and retention policies. Likely working as designed. The platform must track cleanup and ownership rather than deleting unidentified snapshots blindly.

### Scenario 4 — Cloned PVC Pending on a StorageClass

The source PVC is Bound and the driver creates snapshots cleanly, yet the cloned PVC reports `unsupported cloning` in Events.

**Question:** Can you infer clone support from snapshot support?

**Guidance:** No. Snapshot and clone are separate capabilities. Check CSI driver/external-provisioner versions, source PVC Bound state, StorageClass, volume mode, namespace, and Events. If cloning is unsupported, restore from a snapshot if supported or copy via approved app-level workflows.

### Scenario 5 — Total backend outage

The storage array holding the source volume and all its snapshots fails completely.

**Question:** Why did "snapshots every 5 minutes" still fail RPO/RTO?

**Guidance:** Snapshots sharing a failure domain can be lost alongside the source. You need verified backups/replication in an independent region/system, encryption, and restore drills; RPO/RTO must be measured against actually recoverable copies.

## 17. Self-check questions

1. Why doesn't a Bound PVC/PV automatically provide history to roll back application data?
2. How do `VolumeSnapshot`, `VolumeSnapshotContent`, and `VolumeSnapshotClass` differ in scope and responsibility?
3. Does a CSI driver provisioning PVCs cleanly guarantee support for `VolumeSnapshots` and cloning?
4. Do snapshot CRDs exist by default on every Kubernetes cluster?
5. What are the distinct roles of `snapshot-controller` and the CSI `external-snapshotter` sidecar?
6. Which namespace does `VolumeSnapshot.spec.source.persistentVolumeClaimName` resolve in?
7. Why doesn't `VolumeSnapshot.status.readyToUse=True` prove a database can restore cleanly?
8. When restoring from a snapshot, what do `spec.dataSource.kind` and `apiGroup` specify on the target PVC?
9. Why shouldn't you edit a Bound PVC to "overwrite it with a snapshot"?
10. What resource type does standard PVC cloning use as its source? Does it require an intermediate `VolumeSnapshot`?
11. Why must a cloned volume not be treated as a continuously synchronized replica of the source?
12. When source and target PVCs are in different namespaces, does standard `dataSource` allow cloning?
13. When a StorageClass uses `WaitForFirstConsumer`, is a target PVC staying Pending right after apply always an error?
14. How do `deletionPolicy: Delete` and `Retain` affect backend snapshots?
15. Does deleting a namespace guarantee `Retain` backend snapshots stop incurring charges?
16. What relationship must `VolumeSnapshotClass.driver` have with the source PVC's driver?
17. Does snapshotting multiple PVCs one by one guarantee an application-consistent checkpoint for a database?
18. Why can't RPO/RTO be confirmed merely by deploying a CronJob that takes snapshots?
19. If snapshots and source volumes sit on the same storage backend, what risk remains unaddressed?
20. Why can `create persistentvolumeclaims` permission be sensitive when PVCs can specify `dataSource`?
21. What dangerous data or identities can cloning a database into a test environment carry over?
22. What is the difference between `VolumeSnapshotClass.deletionPolicy` and `PersistentVolume.reclaimPolicy`?
23. When a snapshot is ready yet the restored PVC fails to become Bound, which layers should you inspect?
24. What should a thorough restore test verify beyond checking that files exist on the filesystem?

**Answer hints:** (1) PVCs manage live active volumes, not point-in-time history. (2) Snapshot is a namespaced request; Content is cluster-scoped linking the backend; Class is cluster-scoped selecting driver/policy. (3) No. (4) No; CRDs and controllers must be installed. (5) Controller manages object binding/lifecycle; sidecar calls CSI driver/backend. (6) Same namespace as the Snapshot. (7) It signals storage-level readiness only, not application consistency. (8) `kind: VolumeSnapshot`, `apiGroup: snapshot.storage.k8s.io`. (9) Bound PVCs have immutable fields, and restores should target a new PVC with a controlled cutover. (10) Source PVC; no separate VolumeSnapshot object needed. (11) Clone is a point-in-time logical copy, not continuous replication. (12) No, same namespace in standard usage. (13) No; may be waiting for consumer/topology. (14) `Delete` deletes backend snapshot per policy; `Retain` keeps Content/backend snapshot. (15) No. (16) Must match the actual compatible driver. (17) No; requires group snapshots/app orchestration where supported. (18) CronJobs do not guarantee snapshot success, consistency, or restore duration. (19) Backend/failure-domain outage destroys both source and snapshots. (20) Allows duplicating data from source PVCs/snapshots if admission/authorization is absent. (21) Credentials, cluster IDs, DB member state, customer PII. (22) One governs snapshots, the other governs PV/PVC volumes. (23) CRD/status, external-provisioner/CSI, class/size/mode, quotas/topology, Events. (24) App/DB integrity, schemas, permissions, network isolation, RPO/RTO, sample business validation.

**Key Takeaways:** **Snapshots, clones, and backups solve three related yet distinct problems.** `VolumeSnapshot` captures a point-in-time state from a PVC via **`VolumeSnapshotClass`/Content, `snapshot-controller`, CSI snapshotter, and driver**; restored PVCs specify `dataSource.kind: VolumeSnapshot`. **PVC cloning** uses a **source PVC** as `dataSource` and requires a clone-capable driver/provisioner. Even when a backend reports `readyToUse` or `PVC Bound`, always verify **application consistency, data access permissions, `Delete`/`Retain` retention, topology, failure domains, and restore compliance with RPO/RTO**. Test in a sandbox namespace, read controller statuses, verify data in the new PVC, and never rely on storage snapshots on the same backend as your sole backup strategy.
