# Distinguishing Persistent Storage, Data Replication, and Recoverable Backups

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration mechanisms from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing workload deployment, updates, monitoring, and troubleshooting according to **desired state** and **safe operational** principles.

In the **Persistent Storage** chapter, a very dangerous misconception is treating these three statements as meaning the same thing:

1. **Data survives Pod replacement**: you have persistent storage.
2. **A node or disk fails, yet the system keeps serving**: you have fault tolerance, usually via data replication and failover mechanisms.
3. **A user accidentally deleted data yesterday, and today we can still restore the right version**: you have reliable backups and a verified recovery process.

These three goals are **related, but not interchangeable**. A `Bound` PVC is not necessarily replicated; a system with three replicas does not necessarily have backups; a snapshot marked Ready is not necessarily a backup that can be **independently recovered** if the entire storage backend fails.

After this lesson, you will be able to:

- Distinguish **persistence**, **replication/high availability**, and **backup/recovery** by goal, mechanism, failure scope, and verification method.
- Explain the roles of `Pod`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV), `StorageClass`, CSI driver, StatefulSet, and the underlying storage system.
- Understand why Kubernetes **reconciling a Pod** does not mean Kubernetes automatically reverts application data.
- Distinguish **Pod** replicas, **storage backend** replicas, **application-layer** replicas, and independent recoverable copies.
- Analyze hardware failures, zone outages, wrong writes/accidental deletions, ransomware encryption, schema errors, and PVC/PV deletion risks.
- Explain **RPO**, **RTO**, failure domains, consistency, snapshots, point-in-time recovery (PITR), retention, and immutable/offsite backups.
- Design periodic restore tests: provisioning new volumes, restoring a prior point, verifying contents and the application, and measuring recovery time.
- Practice safely with synthetic data in a lab namespace: observing data survive Pod recreation, exporting a copy outside the source PVC, simulating an erroneous overwrite, and restoring **to a different PVC**.

> **Operational warning:** Deleting a PVC can delete the backend volume if the PV has `persistentVolumeReclaimPolicy: Delete`. Do not delete, patch, force-detach, alter `claimRef`, or remove finalizers on production PVs/PVCs to try this lesson. This lab uses synthetic data only, an approved StorageClass, and dedicated resources that you own. A single copy on a laptop or a second PVC **does not meet production backup standards** without independent protection, encryption, retention, and restore testing.

## 1. Three Different Questions About the Same Data

Suppose an order-management application runs in Kubernetes and stores its data in a PVC.

### 1.1. Question A: If the Pod Is Deleted, Does the Data Remain?

```text
T0  Pod orders-0 writes /data/orders.db to PVC
T1  Pod is replaced due to rollout or node maintenance
T2  New Pod mounts the same PVC/PV
T3  Existing data remains accessible if backend and filesystem are healthy
```

This is **persistent storage (persistence)**. It decouples data lifespan from the container/Pod lifecycle. It does not guarantee the disk has multiple copies or that accidental deletions can be undone.

### 1.2. Question B: If One Component Fails, Is Another Copy Serving?

```text
Data replica A ── sync/replication ──> Data replica B
    node/disk A fails                      B is used for failover
```

This is **data replication** and/or part of a **high availability (HA)** architecture. Its primary purpose is reducing downtime or data loss when a component/failure domain fails, according to the designed consistency level and failover mechanism.

If a user issues a valid but unintended `DELETE FROM orders` statement, that change can be **replicated to B very quickly**. Replication does not let you roll back to yesterday's data.

### 1.3. Question C: Is Yesterday's Valid Data from 10:00 AM Still Recoverable?

```text
Current data source ── scheduled/PITR backups ──> Time-indexed recovery copies
       accidentally deleted today                   select point prior to deletion
                                                    restore + verify
```

This is **backup and recovery**. The goal is having a **protected copy or chain of copies** independent enough to recreate data at a required valid point in time, and actually **tested for recovery**.

Copying a file once, seeing a snapshot in the `Ready` state, or having an object named `backup-2026` is **not enough** to claim "we have recoverable backups."

### 1.4. Core Comparison Table

| Criterion | Persistent Storage | Data Replication | Recoverable Backup |
|---|---|---|---|
| Primary goal | Preserve data across Pod/container replacement | Tolerate faults and maintain availability, minimize loss on component failure | Recover valid data from a chosen point in time |
| Typical unit | PVC/PV, backend volume | Multiple volumes/replicas/nodes/zones or database replicas | Backup objects/files, snapshots + logs, independent copies |
| When a Pod is deleted | Volume can still be reattached | Replicas can keep serving | Backup copy does not depend on the current Pod |
| When a disk fails | Backend-dependent; data may be lost | Can survive if replica sits in another failure domain | Recoverable if independent backup remains usable |
| When a user deletes records by mistake | Change is persisted durably | Deletion is usually replicated too | Can roll back before the deletion if a point was retained |
| When ransomware encrypts data | Encrypted data is persisted to the volume | Encrypted data may be replicated | Requires clean copies protected from alteration/deletion and a restore runbook |
| When the cluster is deleted | PVC/PV and backend may be affected | Replicas in the same cluster may be lost together | Requires backups outside that failure domain/account as designed |
| Definitive check | Replace the Pod and read data back | Simulate replica failure and observe failover/consistency | Actually restore to a new environment and verify data |
| Dangerous fallacy | "Persistent = backed up" | "3 replicas = 3 backups" | "Backup job exited 0 = recoverable" |

**A production system holding important data typically needs all three**, with distinct RPO/RTO targets and protection controls.

## 2. Kubernetes Reconciles Desired State, Not Application Data History

Kubernetes excels at driving **orchestration resources** toward desired state:

- Deployment controllers create replacement Pods when replicas are missing.
- StatefulSets manage Pod identity and volume claims as configured.
- The scheduler chooses suitable nodes.
- CSI components provision, attach, and mount volumes.
- Services/EndpointSlices route traffic to eligible backend Pods.

However, these controllers do not automatically know that:

- A database table was just dropped by mistake.
- A schema migration destroyed data.
- A batch job wrote corrupted records to every replica.
- A filesystem was encrypted using compromised credentials.
- Data at 09:55 was valid whereas data at 10:02 is corrupted.

```mermaid
flowchart TD
    A["Desired state: StatefulSet replicas=3"]
    B["Kubernetes controllers\nrecreate Pod/attach PVC"]
    C["Pod A / PVC A"]
    D["Pod B / PVC B"]
    E["Pod C / PVC C"]
    F["App/DB manages\nreplication and consistency"]
    G["Backup system + restore drills\nstore point-in-time copies"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F -. "verified backups" .-> G
```

Three separate PVCs can enable three stateful Pods to run stably. **They do not automatically form three consistent data replicas.** That requires an actual replication protocol or backend storage replication.

### 2.1. Pod Replicas Are Not Data Replicas

A Deployment has:

```yaml
spec:
  replicas: 3
```

That only asks for three Pods. If they use:

- **One shared RWO PVC**: Multi-Attach errors can occur across nodes; even if mounted on one node, multiple writers can corrupt data.
- **Three separate PVCs**: three volumes hold separate data and do not synchronize automatically.
- **One RWX PVC**: multiple Pods can access the same filesystem, yet that is **a single logical dataset**, not proof of backups.
- **A database cluster**: actual replica count and consistency depend on database configuration, leader election, quorum, and log durability.

Never use the `READY` count of a Deployment or StatefulSet as a measure of valid data copies.

### 2.2. PV/PVC Specify a Volume, Not Protection Quality

A PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: orders
spec:
  storageClassName: approved-ssd
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
```

only describes the **capacity request and storage class**. It does not tell you:

- Whether the backend maintains 2, 3, or 0 replicas.
- Whether replicas span multiple availability zones.
- Whether replication is **synchronous** or **asynchronous**.
- Whether immutable backups, offsite backups, or object lock exist.
- When the latest backup ran and whether restore succeeds.
- In a backend outage, how much data is lost (actual RPO) and how long recovery takes (actual RTO).

Those guarantees come from **backend/CSI driver capabilities, organizational policy, and application operations**, and must be verified via platform documentation and drill results.

## 3. Persistence: Data Outlives the Pod, Yet You Must Understand PVC Lifecycle

### 3.1. From Pod to Volume

A Pod manifest typically mounts a PVC:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-demo
  namespace: orders
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
```

Kubernetes locates PVC `orders/orders-data`, binds it to a matching PV, and CSI/kubelet coordinate mounting the volume into the Pod.

If the Pod is deleted and recreated:

```text
Old Pod ──> PVC orders-data ──> PV pvc-... ──> backend volume
   X
New Pod ──> PVC orders-data ──> same PV ─────> same data if backend is healthy
```

This is the core mechanism for persistence. However, the new Pod can still stay `Pending` or `ContainerCreating` if storage topology, access mode, driver, detach/attach, or permissions do not align.

### 3.2. Deleting a Pod, PVC, PV, and Backend Volume Are Not the Same

| Action | Typical Outcome | Risk |
|---|---|---|
| Delete container/Pod | Pod/container is recreated by controller; PVC can remain bound | Attach/mount delay; consistency error if app did not flush |
| Delete Deployment | Pods disappear; standalone PVCs usually remain | Uninstall/prune tools may be configured to also remove claims |
| Scale down StatefulSet | Selected Pods are deleted; PVC retention depends on policy/API | If auto-deletion on scale-down is configured, data may be reclaimed |
| Delete PVC | Binding ends; PV follows reclaim policy | **Can delete backend volume and data** |
| Delete PV | Changes volume representation and reclaim/finalizer handling | Can leave an orphaned volume or alter cleanup |
| Delete disk in cloud console | Backend data can be lost even while Kubernetes objects exist | Mount failure, data loss |
| Delete namespace | Deletes namespaced resources, **including PVCs** | Can trigger mass `Delete` reclaim actions |

When a PV has `persistentVolumeReclaimPolicy: Delete`, deleting the PVC can cause the provisioner to delete the backend volume too. With `Retain`, the backend remains for handling, yet **is not automatically backed up**.

### 3.3. Reading the Real Reclaim Policy on a PV

```bash
kubectl get pvc -n YOUR_NAMESPACE
kubectl describe pvc YOUR_CLAIM -n YOUR_NAMESPACE

# After identifying PVC.spec.volumeName:
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

`StorageClass.reclaimPolicy` is the template source for dynamic PV creation; **the actual `PV.spec.persistentVolumeReclaimPolicy`** is what you must confirm before cleanup. Do not infer it from the StorageClass name or from another claim's PV.

**Never remove `kubernetes.io/pvc-protection` or CSI finalizers to force-delete resources** while a Pod is still using them or the driver/backend is cleaning up data. Editing metadata to make the Kubernetes object disappear does not prove the backend was safely reclaimed.

### 3.4. Persistence Can Be Strong or Weak Depending on Storage Type

| Backend | Persistence Across Pod Replacement | Fault Tolerance |
|---|---|---|
| Local PV on a single node/disk | Survives if the Pod is recreated on that same node | Node/disk failure can make the volume unusable |
| Zonal network block disk | Can detach/attach to another node within the supported zone | Does not survive full zone loss on its own |
| Multi-zone replicated storage | Can tolerate zone failure per design | Depends on replication/quorum/failover and platform SLA |
| Shared network filesystem | Allows one or multiple Pods to mount per access mode | Must verify storage server HA architecture and backups |
| Object storage as backup target | Serves backup/restore if properly designed | Does not replace a POSIX PVC; needs versioning/immutability and testing |

StorageClass names like `premium`, `fast`, or `replicated` are not proof. You must know the **actual failure domain** and backend behavior.

## 4. Replication: Copying Live Data for Fault Tolerance

Replication maintains multiple copies of live, actively updated data to sustain availability and/or minimize data loss when a component fails.

### 4.1. Storage-Layer vs. Application-Layer Replication

**Storage-level replication** is coordinated by the backend/driver:

```text
One PV / one logical volume
        |
        +--> physical copy 1 on node/disk A
        +--> physical copy 2 on node/disk B
        +--> physical copy 3 on node/disk C
```

Kubernetes may see only **one PV**; the three physical copies are a storage-platform detail. It does not automatically create three PVCs for the application.

**Application-level replication** is coordinated by the database/application:

```text
Leader DB Pod + dedicated PVC
      |
      +-- WAL/log replication --> follower 1 + dedicated PVC
      +-- WAL/log replication --> follower 2 + dedicated PVC
```

Here, each Pod typically has its **own PVC**, while the database protocol governs which records are acknowledged, committed, replicated, and eligible for failover.

### 4.2. Synchronous vs. Asynchronous Replication

| Mechanism | Meaning | Advantages | Trade-offs / Risks |
|---|---|---|---|
| **Synchronous** | Writes are usually acknowledged only after replica/quorum conditions are met | Reduces loss of acknowledged writes within the designed fault model | Higher latency and network/quorum dependency; outages can block writes |
| **Asynchronous** | Primary can acknowledge before replicas receive the write | Lower latency, suited across distant regions | Replicas can **lag** and lose recent writes upon failover |
| **Semi-synchronous / quorum variants** | Requires acknowledgment from a subset of replicas or policy combination | Balances availability and consistency | Product-specific details matter; never guaranteed by mechanism name alone |

**Do not treat "synchronous" as `RPO=0` for every disaster.** Real guarantees depend on where writes are acknowledged, replica durability, `fsync`, quorum, network partitions, split-brain prevention, and the exact failure model.

### 4.3. Quorum and Split-Brain

A replicated system must prevent two independent writers from both believing they are leader during a network partition.

```mermaid
flowchart TB
    W["Client writes"]
    L["Leader / primary"]
    R1["Replica 1"]
    R2["Replica 2"]
    Q["Quorum / fencing / leader election\ndependent on data system"]
    W --> L
    L --> R1
    L --> R2
    Q -. "governs write authority" .-> L
```

Without proper quorum/fencing, replication can even make recovery harder because copies diverge. Stable StatefulSet identities **do not replace** database leader election.

### 4.4. Replica Placement Must Truly Separate Failure Domains

Three Pods on the **same node** or three volumes on the **same physical device** provide zero node/disk fault tolerance. Likewise, three copies in the same zone cannot survive a zone outage.

In Kubernetes, you can use:

- Pod anti-affinity or `topologySpreadConstraints` to spread Pods.
- StorageClass `allowedTopologies`, `volumeBindingMode`, and backend replication settings.
- Careful planning of node pools, zones, regions, and network failure modes.
- Monitoring both Pod placement **and actual data placement** — not only `kubectl get pods -o wide`.

A Pod scheduled in zone B does not guarantee its backend volume is in zone B or that its data replicas are independent. **Storage architecture and scheduling must be verified together.**

### 4.5. Replicas Also Copy Mistakes Very Fast

```text
10:00  Database holds valid orders on A, B, C
10:01  Buggy script runs DELETE without WHERE on leader A
10:01  Deletion replicates to B and C
10:02  All replicas look "healthy", yet data is logically lost
```

Replication provides multiple copies **of the current state**; it does not preserve a clean historical point. The same holds true for:

- Application bugs writing bad data.
- Destructive schema migrations.
- Compromised admin accounts.
- Ransomware encrypting files that get synchronized.
- Corrupted event logic replayed across all replicas.

**This is why replication does not replace backups.**

## 5. Backup and Recovery: Protecting a Recoverable Point in Time

A sound backup strategy must answer a series of questions:

1. **What is backed up?** Application data, schemas, transaction logs, PV/PVC metadata, Kubernetes manifests, Secrets/configs, dependencies?
2. **When?** Which recovery points are retained — scheduled or continuous (PITR)?
3. **How consistent is it?** Can the copy cleanly open the database/application?
4. **Where is it stored?** Is it outside the source's failure domain, cluster, and account?
5. **Who can modify or delete it?** Are there immutable retention, encryption, key management, and accidental-deletion/ransomware protections?
6. **How is it restored?** Are there runbooks, permissions, images, drivers, Secrets, credentials, and target capacity?
7. **Has it been tested?** Are there restore drills validating both data and application, with measured RPO/RTO?

**Only once you can restore and verify should the backup chain be considered trustworthy.**

### 5.1. Physical/Volume Backups vs. Logical Backups

| Approach | Data Captured | Strengths | Considerations |
|---|---|---|---|
| File-level copy | Selected files/directories | Simple for immutable files or small apps | Files actively being written can lack consistency; misses metadata |
| Filesystem/volume snapshot | Volume state at a point in time | Fast to create; supports clone/rollback depending on driver | May only be crash-consistent; depends on storage backend/snapshot location |
| Application logical backup | Database dump/export via app API | More portable across compatible backends/versions; preserves schema | Needs transaction locks/permissions; restore can be slow |
| Physical DB backup | Physical DB files via DB tooling | Efficient for large datasets and PITR when paired with logs | Must follow DB engine rules; naive raw file copy is often unusable |
| Continuous log archiving / PITR | Base backup + transaction/WAL/binlog segments | Allows selecting a point close to the incident, improving RPO | Requires complete log chain, retention, timestamps, and restore drills |
| Kubernetes resource backup | Selected YAML/metadata/API objects | Restores configuration and desired state | **Does not automatically include PVC bytes**, external Secrets/IAM, or backend data |

No single tool fits every workload. Transactional databases typically need application-aware tooling; immutable filesystems or static assets can use suitable volume/file copies.

### 5.2. A Snapshot Is Not Automatically an Independent Backup

Example CSI `VolumeSnapshot`:

```text
PVC / PV / backend volume
        |
        +-- VolumeSnapshot -> snapshot object / snapshot handle on backend
```

Snapshots are useful for fast clones/rollbacks. Yet you must ask:

- Does the snapshot **actually contain or reference data independently** of the source volume?
- Does the snapshot reside **on the same storage backend/account/region**, or has it been exported?
- If the backend volume is deleted or the entire storage system fails, does the snapshot survive?
- Is the snapshot removed by `deletionPolicy: Delete` or kept by `Retain`?
- Is the snapshot application-consistent or only crash-consistent?
- Who holds permissions to delete both the volume and the snapshot?
- Does the driver support restoring to another cluster or region?

If a snapshot lives in the **same failure domain** or shares the same metadata/access keys, it may fail to meet DR objectives.

### 5.3. Crash-Consistent vs. Application-Consistent

**Crash-consistent** roughly matches the disk state after a sudden power loss and may require filesystem journal replay or database crash recovery. It does **not** mean every in-flight application transaction completed at the business level.

**Application-consistent** requires coordination with the application:

- Database flush/quiesce or transaction-aware online backup tools.
- Ensuring transaction logs can be replayed cleanly.
- Across multiple volumes, ensuring snapshots capture the **same logical point** or that recovery can reconcile them consistently.
- For message processing, accounting for offsets, checkpoints, idempotency, and external side effects.

For example, a financial transfer spanning two volumes: snapshotting volume A at 10:00:00 and volume B at 10:00:05 **does not guarantee** a consistent transactional state. Never assume consistency just because both snapshots report Ready.

### 5.4. Restore Is a Full Workflow, Not Just a File Copy

```mermaid
flowchart TD
    B["Backup artifact / snapshot / logs"]
    V["Verify checksums, permissions,\ndecryption keys, and completeness"]
    D["Provision new environment/volume\nwith right class/zone/permissions"]
    R["Restore data\nreplay logs if needed"]
    C["Integrity checks:\nschema, counts, checksums"]
    A["Start application\nsmoke tests + authorization"]
    T["Measure RPO/RTO\nsign off recovery"]
    B --> V --> D --> R --> C --> A --> T
```

Simply "recreating the Pod" is not enough. GitOps can recreate a Pod very quickly with zero data. Or the data may exist while missing encryption keys/IAM leaves the app unable to read it, schemas are incompatible, or the service fails to serve traffic.

## 6. RPO and RTO: Two Objectives You Must Quantify

### 6.1. Recovery Point Objective (RPO)

**RPO** is the **maximum acceptable data loss** expressed as a time interval.

Example:

```text
10:00  Last successful backup
10:15  Incident occurs
10:20  Incident detected

If only the 10:00 backup exists, restoring may lose changes
from 10:00 up to the incident time.
Data-loss window based on backup point: ~15 minutes.
```

If the business allows at most **5 minutes**, hourly backups fail that RPO. You may need log shipping/PITR or replication paired with backups, verifying that the recovery point is actually durable.

**Distinction:** RPO is a **design target**, not a guarantee automatically produced by `replicas: 3` or `StorageClass: replicated`. Actual RPO must be measured from the **latest recoverable point** verified after restore.

### 6.2. Recovery Time Objective (RTO)

**RTO** is the maximum allowable time to restore the service to an acceptable operational state after disruption.

Example:

```text
10:15  Service disrupted
10:20  Detected and runbook triggered
10:35  Recovery cluster/volume provisioned
10:50  Data restore finished
11:05  Validation complete, traffic restored

Total elapsed time from disruption to recovery: 50 minutes.
```

If the SLO/DR policy requires a **30-minute RTO**, the process above falls short. You must improve detection, automation, standby capacity, data transfer speed, key access, restore verification, and traffic cutover.

**RTO is not "how long the restore command runs"**: it encompasses detection, decision-making, environment preparation, data recovery, testing, and switching users back.

### 6.3. Example Strategy Selection Table

| System | Illustrative Target RPO | Illustrative Target RTO | Architecture Options to Evaluate |
|---|---|---|---|
| Rebuildable static content | 24 hours | 4 hours | Source of truth + artifact backups, automated deployment |
| CMS with hourly article updates | 1 hour | 2 hours | DB logical backups + file/object backups, restore drills |
| Orders database | 5 minutes | 30 minutes | HA replication + continuous log archiving/PITR + offsite backups |
| Highly sensitive financial system | Near 0 or contractual | Very short per SLO | Explicitly guaranteed quorum/replication, multi-failure-domain, immutable backups, layered controls |

These numbers are **illustrative thinking aids**, not default recommendations. RPO/RTO must come from business requirements, compliance, budget, and actual operating conditions.

### 6.4. Replication Lowers RTO, Yet Still Does Not Replace Backups

Automatic failover to a healthy replica usually restores service faster than restoring terabytes from backup. Yet if the root cause is logical corruption or ransomware that was replicated, failover will not bring valid data back.

Therefore, a design often layers controls:

```text
Active primary + replicated standby  --> fast recovery on host/zone failure
                |
                +--> periodic backups / PITR logs --> recover from logical errors
                                            |
                                            +--> offsite immutable copy
```

Each layer addresses a different class of risk.

## 7. Failure Domains: Are "Multiple Copies" Truly Independent?

A failure domain is the blast radius affected by a **single fault**: a disk, host, rack, availability zone, region, storage account, cluster, cloud account, or key-management system.

### 7.1. Examples of Shared Faults

| Shared Between Two Copies | Shared Fault That Can Destroy Both |
|---|---|
| Same physical disk | Disk failure |
| Same node | Node power loss / OS corruption |
| Same rack / power / network | Rack / ToR / power outage |
| Same availability zone | Zone outage |
| Same backend storage cluster | Storage metadata/control plane or backend outage |
| Same Kubernetes namespace | `kubectl delete namespace`, buggy pruning automation |
| Same IAM/credentials with delete rights | Compromised account deletes both source and backups |
| Same region | Region outage, widespread infrastructure/compliance failure |
| Same encryption key with no backup | Key loss or revocation renders all copies unreadable |

Do not merely count copies. **Map fault boundaries** across every layer, including administration and credentials.

### 7.2. 3-2-1 Is a Guiding Principle, Not Magic

A common backup rule of thumb is **3-2-1**:

- Keep at least **3 copies** of data, including the live copy.
- Store on at least **2 independent media/storage types** per proper design.
- Keep at least **1 copy offsite** or outside the source failure domain.

For ransomware defense, many organizations add an **immutable/air-gapped copy** and regular verification. Variants like 3-2-1-1-0 emphasize an unalterable/undeletable copy and **zero errors on restore tests**.

**Crucial point:** Counting one PV plus two physical replicas **inside the same storage cluster/account** as "three backups" violates independence. A file copy placed in a second PVC in the same cluster can likewise be wiped out simultaneously by the same automation.

### 7.3. Encryption and Immutability

A backup is only useful when:

1. Data is encrypted at rest and in transit as required.
2. Decryption keys and access permissions remain recoverable in a disaster.
3. Application runtime accounts **do not have permission to delete all backups**.
4. Retention policies and object lock/immutability are enforced, verified, and paired with break-glass procedures.
5. Audit logs and alerts fire when backup jobs fail or someone attempts to shorten retention.

**Immutable** does not mean slapping a label `immutable=true` onto a Kubernetes resource. It requires protection enforced by the backup storage system itself, covering retention modification rights, versioning, or legal holds as needed.

## 8. CSI VolumeSnapshot: Useful Tool with Important Limits

Kubernetes provides the CSI snapshot API group, commonly using:

- `VolumeSnapshot`: namespaced request to snapshot a PVC.
- `VolumeSnapshotClass`: cluster-scoped driver configuration and snapshot policy.
- `VolumeSnapshotContent`: cluster-scoped resource representing the snapshot content/backend handle.

These resources depend on **snapshot CRDs, the CSI snapshot controller/sidecars, driver support, and platform policy**; never assume every cluster has them installed.

### 8.1. Snapshot Creation Example — Conditional on Platform Support

```yaml
# CONDITIONAL ILLUSTRATION: do not apply without verifying driver and class.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-snapshot-2026
  namespace: orders
spec:
  volumeSnapshotClassName: APPROVED_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: orders-data
```

**You must replace** `APPROVED_SNAPSHOT_CLASS` with an approved class; the source PVC must exist and the driver must support snapshots. Never snapshot a production PVC without owner, quota, cost, and consistency approval.

Inspection:

```bash
kubectl api-resources | grep -i volumesnapshot
kubectl get volumesnapshotclasses
kubectl get volumesnapshots -n orders
kubectl describe volumesnapshot orders-snapshot-2026 -n orders
```

If the API kind is not installed, commands will report that the resource type does not exist. **That is not a reason to install cluster-wide CRDs/controllers yourself** just to complete a lab.

### 8.2. What Does `ReadyToUse` Mean?

A status like `status.readyToUse: true` indicates the snapshot is ready for use according to the API/driver; it does **not** prove:

- The database restores cleanly.
- All tables/transactions are consistent.
- It can be restored in another region.
- An un-deletable offsite copy exists.
- Certificates/Secrets/schemas/configs were backed up alongside it.
- The snapshot survives deletion of the backend storage account.

**Only an actual restore test answers those questions.**

### 8.3. Restoring from a Snapshot into a New PVC

**Conditional** example when the driver supports provisioning a PVC from a `VolumeSnapshot`:

```yaml
# ILLUSTRATION ONLY, do not apply to production without checking capacity and permissions.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data-restore-test
  namespace: orders
spec:
  storageClassName: APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  dataSource:
    name: orders-snapshot-2026
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

This creates a **new claim**. Never "restore" by overwriting a production PVC directly while the database is running. After provisioning, you still must mount it into a test Pod, verify the data/application, and account for the new volume's cost.

### 8.4. Snapshots May Not Be Independently Protected

On some backends, snapshots use copy-on-write or metadata pointing to the original volume blocks; on others, data is copied differently. These details affect:

- Survivability if the source is deleted.
- Storage retention and cost.
- Export/offsite capability.
- Restore RTO.
- Failure domain.

Read your **CSI driver and storage backend guarantees** rather than inferring behavior simply from the presence of a `VolumeSnapshot` resource.

### 8.5. Snapshot Deletion Policy Also Has Consequences

`VolumeSnapshotClass.deletionPolicy` can be `Delete` or `Retain` per the API. It is distinct from `PV.reclaimPolicy` and may have a different lifecycle scope.

Before cleaning up a `VolumeSnapshot` or `VolumeSnapshotContent`:

1. Verify whether retention still requires keeping the data.
2. Check both the class and content `deletionPolicy`.
3. Verify the snapshot is not actively being used for a restore or clone.
4. Do not remove snapshot finalizers arbitrarily.
5. If backend storage needs releasing, coordinate with the backend owner.

## 9. Backing Up Kubernetes Objects Alone Does Not Back Up PVC Data

A GitOps/Helm file containing:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgres
spec:
  replicas: 3
```

describes desired state **at the object level** only; it contains zero database data.

Similarly, `kubectl get pv,pvc -o yaml` exports configuration/metadata, **not volume bytes**. An etcd backup preserves Kubernetes API objects within its scope, **not storage backend PV data**.

### 9.1. You Must Protect the Full "Recovery Dependency Set"

A stateful service may require:

| Component | Why Needed During Restore? |
|---|---|
| Application data | Primary records/files to recover |
| Schema and migration history | So the right app version can read the restored data |
| Transaction logs / WAL | Recover to an exact point or minimize RPO |
| Kubernetes manifests | Recreate Deployments/StatefulSets, PVCs, Services, RBAC per desired state |
| Secrets / credentials | Connect to DB, decrypt data, access registries/backups |
| KMS encryption keys | Encrypted backups are useless without keys |
| CSI driver / StorageClass | Provision volumes capable of mounting recovered data |
| Network / DNS / Ingress | Let users actually reach the service |
| External dependencies | IAM, object buckets, message brokers, identity providers |
| Backup index / manifest | Track which base backup pairs with which logs and recovery points |

Never copy plaintext Secrets into logs or chat as a backup step. Use approved secret management/encryption, RBAC, and DR procedures.

### 9.2. Cluster Backup Tools Are Part of the Solution, Not the Final Guarantee

Ecosystems may use Kubernetes resource and volume backup tools like Velero, storage/platform-native solutions, or database-native backups. However:

- Verify **versions, plugins, CSI snapshot support, backup repository, and restore scope**.
- A backup containing all manifests without PV data still fails to restore the application.
- A volume snapshot containing data without DB credentials/KMS keys can still be unusable.
- Single-namespace backup differs from full-cluster backup, and both differ from multi-region DR.
- A tool reporting **Completed** never replaces a restore drill.

Do not assume every cluster has a backup controller installed or permissions to write to an offsite bucket.

## 10. Recovery Must Handle Consistency, Ordering, and Dependencies

### 10.1. Restoring a Database While Writers Are Active Can Be Very Dangerous

Never restore an old dataset onto a PVC actively written by a database leader without following the DB engine's procedure. Risks include:

- Open/locked files and mismatched WAL/checkpoints.
- Losing transactions newer than the backup point.
- Replicas overwriting or replicating stale/corrupted state unexpectedly.
- Clients continuing to send traffic mid-restore.
- Schema/app version mismatch with the backup timestamp.

A safe workflow is typically: **isolate traffic -> confirm restore point -> quiesce/fence writers -> restore to a new environment or controlled target -> validate -> switch traffic -> keep a rollback path**.

### 10.2. Not Every Application Has Only One Volume

Consider a system with:

```text
PostgreSQL data PVC
PostgreSQL WAL archive
Object storage uploads
Message queue consumer offsets
Kubernetes ConfigMaps/Secrets
```

If you restore only the data PVC while object uploads remain at the latest state, database rows may point to missing or mismatched files. If you roll the database back while message consumer offsets stay in the future, events needing replay may be skipped.

Define a **recovery boundary** and cross-system consistency plan covering event replay/idempotency, audit trails, and external reconciliation.

### 10.3. Illustrative DR Runbook Sequence

```text
1. Contain the incident; halt writers/traffic modifying data.
2. Select recovery point based on RPO and when corruption occurred.
3. Verify backup chain, logs, checksums, and decryption keys.
4. Provision required cluster/namespace/StorageClass/CSI/network/Secrets.
5. Restore into a new volume/DB instance.
6. Replay logs/PITR to a point prior to the fault if supported.
7. Verify schema, table counts, consistency, checksums, and business invariants.
8. Run controlled smoke tests, checking authorization and dependencies.
9. Switch Service/DNS/traffic per change management procedure.
10. Measure actual RPO/RTO, report findings, and feed improvements into the runbook.
```

A DR plan that merely says "restore PVC from snapshot" usually **misses pre- and post-restore data-protection steps**.

## 11. Lab: From a Persistent PVC to a Restorable Copy

This lab uses **synthetic plain-text data**, an approved StorageClass, two new PVCs, and an exported file on the workstation running `kubectl`. The exercise is designed so you **verify restore yourself** rather than merely seeing a backup object.

### 11.1. What the Lab Proves — and What It Does Not

The lab **can prove**:

- A PVC retains data after a Pod is deleted and recreated.
- A file copy from a **point in time** can be preserved separately from the source PVC.
- When source data is erroneously overwritten, the older copy can restore into **a new PVC**.
- The restore result can be verified by content and checksum.

The lab **does not prove**:

- A laptop is a protected offsite/immutable backup system.
- Copying a live file is equivalent to backing up an active database.
- Two PVCs in the same cluster represent two independent failure domains.
- Production application RPO/RTO or survivability across a region outage.
- That a snapshot/backup controller is installed and monitored.

**Prerequisites:** Creating two new 1Gi PVCs may incur cost; run only on an authorized lab cluster. Never use PVs/PVCs containing real data.

### 11.2. Preflight: Choose an Approved StorageClass and Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace storage-dr-lab
```

Confirm the StorageClass:

- Is platform-approved for labs.
- CSI/backend can provision **two 1Gi volumes**.
- Supports `ReadWriteOnce` and `Filesystem` on Pod nodes.
- Has sufficient quota/capacity and a known `reclaimPolicy`.
- If `WaitForFirstConsumer`, understand PVCs may stay `Pending` until a Pod consumes them.
- Node can pull `busybox:1.36` on Linux.

Only if `storage-dr-lab` **is not used by someone else** and you are authorized:

```bash
kubectl create namespace storage-dr-lab
```

If the namespace already exists or belongs to another team, use a unique namespace of your own and update it across all manifests/commands; **never delete someone else's namespace**.

### 11.3. Create Two New PVCs

Create `dr-lab-pvcs.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: source-data
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: restored-data
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**You must replace both** `REPLACE_WITH_APPROVED_STORAGE_CLASS` entries with a real StorageClass name. If the default class is approved, you may omit `storageClassName` altogether; **do not set `storageClassName: ""`**, as that carries different semantics.

Apply in the lab namespace:

```bash
kubectl apply --dry-run=server -f dr-lab-pvcs.yaml
kubectl apply -f dr-lab-pvcs.yaml
kubectl get pvc -n storage-dr-lab
kubectl describe pvc source-data -n storage-dr-lab
```

With `WaitForFirstConsumer`, `Pending` at this stage can be normal; proceed to create the **source Pod** so the scheduler chooses a topology. If a PVC is Pending due to quota, missing provisioner, class, or access mode, fix the underlying issue before continuing.

### 11.4. Create the Source Pod Mounting PVC `source-data`

Create `dr-lab-source-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: data-writer
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
    role: data-writer
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: source
          mountPath: /data
  volumes:
    - name: source
      persistentVolumeClaim:
        claimName: source-data
```

This is a standalone Pod, with no Deployment to recreate it when deleted. It **does not** use `privileged`, `hostNetwork`, `hostPath`, or a ServiceAccount token.

```bash
kubectl apply --dry-run=server -f dr-lab-source-pod.yaml
kubectl apply -f dr-lab-source-pod.yaml

kubectl wait --for=condition=Ready pod/data-writer \
  -n storage-dr-lab --timeout=180s

kubectl get pods,pvc -n storage-dr-lab -o wide
```

If the Pod stays `Pending`/`ContainerCreating`, check `kubectl describe pod data-writer -n storage-dr-lab`, PVC Events, CSI mount/attach, and node topology; **do not delete the PV or PVC to retry**.

### 11.5. Write Synthetic Data and Record Checksum

```bash
kubectl exec -n storage-dr-lab data-writer -- \
  sh -c 'printf "order=demo-001\nstate=committed\n" > /data/record.txt'

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt

kubectl exec -n storage-dr-lab data-writer -- \
  sha256sum /data/record.txt
```

Expected content:

```text
order=demo-001
state=committed
```

Record the file's SHA-256 hash **in the lab**. This is non-sensitive synthetic data; for real backups, checksums/hashes and file lists must be managed alongside the backup manifest and access controls.

### 11.6. Verify Persistence: Delete the Pod While Keeping the PVC

```bash
# Delete only the lab source Pod, DO NOT delete the PVC.
kubectl delete pod data-writer -n storage-dr-lab --wait=true

kubectl get pvc source-data -n storage-dr-lab

# Recreate the Pod using the same PVC.
kubectl apply -f dr-lab-source-pod.yaml
kubectl wait --for=condition=Ready pod/data-writer \
  -n storage-dr-lab --timeout=180s

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt
```

`state=committed` is expected to remain. **This demonstrates persistence across Pod replacement within the test scope**, not that the volume is replicated or backed up.

With RWO, after the old Pod terminates, a new Pod scheduled onto a different node may wait for CSI detach/attach; never force-detach a volume that may still have an active writer.

### 11.7. Create a Copy Outside the Source PVC

In the lab, no application is continuously writing; the file after Step 11.5 **is quiesced**. Export the file from the Pod to the **host running `kubectl`**:

```bash
# Run in a dedicated lab directory; never export real production data to a laptop.
kubectl cp -n storage-dr-lab \
  data-writer:/data/record.txt ./dr-demo-record.txt
```

`kubectl cp` requires a compatible `tar` binary inside the container; the BusyBox image used here normally includes the `tar` applet. If the environment disallows local copying or tools are restricted, use an approved export mechanism instead of requesting broader privileges.

Inspect the file locally on a POSIX terminal:

```bash
cat ./dr-demo-record.txt
sha256sum ./dr-demo-record.txt
```

On PowerShell, an equivalent hash check:

```powershell
Get-Content -LiteralPath .\dr-demo-record.txt
Get-FileHash -Algorithm SHA256 -LiteralPath .\dr-demo-record.txt
```

**Compare the SHA-256 hash against the container output.** If they differ, do not treat the export as valid. On Windows, line-ending conversion when opening/saving with an editor can alter the hash; avoid modifying the file after export.

**Limitation:** This is **a local file copy**, not an encrypted, immutable, offsite, automated backup repository with retention and monitoring. Never run `kubectl cp` against a live database and claim you have a consistent database backup.

### 11.8. Simulate a Logical Error **Only on Lab Source Data**

After **verifying the backup copy and checksum**, intentionally simulate an error by overwriting the synthetic source file:

```bash
# CORRUPTING SYNTHETIC LAB DATA ONLY — NEVER RUN ON REAL WORKLOADS.
kubectl exec -n storage-dr-lab data-writer -- \
  sh -c 'printf "order=demo-001\nstate=wrong-update\n" > /data/record.txt'

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt
```

At this stage:

- The **PVC is still `Bound`**, and the Pod is still `Running`.
- The bad change was durably persisted to the source.
- If a replication system were replicating these writes, the logical error would propagate to live replicas too.
- The export from Step 11.7 still contains **`state=committed`**, because it was captured before the overwrite.

**Key lesson:** "Data persisted durably" does not mean "data is correct." An older recovery point lets you recover after a bad operation, which persistence or replication alone cannot provide.

### 11.9. Create a Recovery Pod Mounting a **Different** PVC

Create `dr-lab-restore-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-reader
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
    role: restore-reader
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: restored
          mountPath: /restore
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: restored-data
```

Apply:

```bash
kubectl apply --dry-run=server -f dr-lab-restore-pod.yaml
kubectl apply -f dr-lab-restore-pod.yaml

kubectl wait --for=condition=Ready pod/restore-reader \
  -n storage-dr-lab --timeout=180s
kubectl get pods,pvc -n storage-dr-lab -o wide
```

`restored-data` uses a separate backend volume and binds to a **different PV**. Do not use `source-data` as the restore destination: doing so overwrites source data and defeats independent verification.

### 11.10. Restore the Export into the New PVC and Verify

```bash
kubectl cp -n storage-dr-lab \
  ./dr-demo-record.txt restore-reader:/restore/record.txt

kubectl exec -n storage-dr-lab restore-reader -- \
  cat /restore/record.txt

kubectl exec -n storage-dr-lab restore-reader -- \
  sha256sum /restore/record.txt
```

Expected restored output:

```text
order=demo-001
state=committed
```

Compare the restored file hash with the export hash and the **pre-corruption source hash**:

```text
SHA256(source before edit) == SHA256(export) == SHA256(restored)
SHA256(source after edit)  != SHA256(restored)
```

This is a simple data check. Real applications must additionally verify schemas, tables, transaction integrity, record counts, app-level checksums, access permissions, business invariants, and request-serving smoke tests.

### 11.11. Verify the Restored PVC Retains Data Across Pod Replacement

```bash
kubectl delete pod restore-reader -n storage-dr-lab --wait=true
kubectl apply -f dr-lab-restore-pod.yaml

kubectl wait --for=condition=Ready pod/restore-reader \
  -n storage-dr-lab --timeout=180s

kubectl exec -n storage-dr-lab restore-reader -- \
  cat /restore/record.txt
```

If the contents are still accurate, the recovered dataset has been materialized onto a new PVC and persists across Pod replacement. It still **does not** prove independence from full cluster loss or offsite backup compliance.

### 11.12. Inspect the Two PVC/PV Mappings and Reclaim Policies

```bash
kubectl get pvc -n storage-dr-lab -o wide

kubectl get pvc source-data -n storage-dr-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pvc restored-data -n storage-dr-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Substitute the two real PV names into:

```bash
kubectl get pv SOURCE_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'

kubectl get pv RESTORED_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

**Observation:** normally the two PVCs bind to two distinct PVs/backend volumes; they may still share the same backend/failure domain. Two separate claims alone **do not** constitute replication or offsite backups.

### 11.13. Lab Cleanup: Never Delete Data Without Verification

Only when you are **certain** both PVCs/volumes contain synthetic data you created, you have verified reclaim policies, and you are authorized to delete the volumes/cost:

```bash
kubectl delete pod data-writer -n storage-dr-lab --wait=true
kubectl delete pod restore-reader -n storage-dr-lab --wait=true

# WARNING: if PV reclaimPolicy=Delete, this may delete backend volumes.
kubectl delete pvc source-data restored-data -n storage-dr-lab
```

If a PV uses `Retain`, the PV/backend volume may remain in `Released` state and incur charges; contact the storage owner for controlled reclamation. **Never remove finalizers or manually delete cloud disks** just to make lab status look clean.

Only when you created the namespace yourself and it holds no other resources:

```bash
kubectl delete namespace storage-dr-lab
```

`./dr-demo-record.txt` may remain on the host running `kubectl` after cleanup; since it contains **synthetic data**, delete it per lab policy **once you verify** you no longer need it. With real data, local exports must be secured, encrypted, retention-managed, and purged via proper procedures, never left outside an approved backup repository.

### 11.14. Summary of Lab Checks

| Test | Observation | What It Demonstrates |
|---|---|---|
| Write file to PVC, replace Pod | File remains | Persistence |
| Overwrite source file erroneously | Source changes, Pod/PVC still healthy | Persistence does not protect correctness |
| Export file before error | Older data point captured | A small recovery artifact, not a production backup |
| Create another restored PVC and copy file | Old version readable | Data recovery from a saved point |
| Compare SHA-256 | Restored matches saved export | Integrity of the demo file |
| Recreate restore Pod | Restored file remains | Persistence of the new PVC |
| Full cluster/region outage | **Not tested** | Do not infer DR/RTO/RPO |

## 12. Designing a True Production DR Drill

The marker lab above is just a technical illustration. For a real system, a meaningful restore drill must measure and record concrete evidence.

### 12.1. Pick Concrete Failure Scenarios

Do not vaguely "test backups." Define scenarios:

- **Accidental table drop** detected 40 minutes later.
- **Ransomware** encrypting volumes and attempting to delete backups.
- **Single-node loss**, zone outage, or full region outage.
- **Accidental Kubernetes namespace deletion**.
- **Storage account / CSI driver failure**.
- **Incompatible schema migration** requiring data rollback.
- **Lost KMS key** or IAM change blocking backup decryption.

For each scenario, ask **which copies survive**, who can access them, what the recovery point is, and how many steps are needed.

### 12.2. Verify Recovery Points and Backup Chains

A PITR system may require:

```text
Base backup at 00:00
WAL archive 00:00 -> 10:24 (continuous chain)
Logical incident occurs at 10:20:15
Target restore point 10:20:14 (before incident)
```

If a WAL segment or backup encryption key is missing, point-in-time recovery can fail. Check **backup chain completeness** and perform actual restores rather than merely counting files.

### 12.3. Test in an Isolated Environment

Never overwrite production to "prove backups work." Provision an isolated environment:

1. Dedicated namespace/cluster/test account.
2. Compatible StorageClass/CSI driver/driver version.
3. Scoped Secrets/KMS IAM for the restore target only.
4. Restore data into a new PVC/DB instance.
5. Run application health and data integrity tests.
6. Record duration and cost; report whether RPO/RTO targets were met.
7. Clean up the target per reclaim policies without touching source backups.

**Reading and restoring backups is sensitive access:** backups may contain PII, credentials, or business data. Drills require access governance, masking, and auditing.

### 12.4. Evidence to Retain

| Evidence | Example Content |
|---|---|
| Backup timestamp / ID | Backup ID, start/end timestamps, version |
| Storage location / failure domain | Bucket, region, account, immutability policy (without exposing secrets) |
| Restore target | New cluster/namespace/PVC, never production |
| Latest recoverable point | Verifiable timestamp / log sequence |
| Integrity | Checksums, table counts, DB recovery checks, business assertions |
| Runtime | Trigger time, restore start, completion, traffic/smoke tests |
| Assessment | Actual data loss/RPO and elapsed time/RTO vs. SLO |
| Security controls | Encryption, IAM, key availability, audit logs |
| Follow-up actions | Automation improvements, runbook fixes, added backup monitoring |

### 12.5. Backup Schedules and Automation Do Not Guarantee Protection

An hourly CronJob may generate backup artifacts, yet:

- The CronJob might be `suspend`-ed or miss runs.
- Jobs can fail due to quota, capacity, DNS/NetworkPolicy, credentials, or object storage issues.
- A `Succeeded` Job might still produce a backup that is **not application-consistent** if script logic is flawed.
- A new backup may not yet be replicated, verified, or made immutable.
- Misconfigured retention might purge needed recovery points.

Monitor **the age of the latest recoverable backup**, job errors, sizes, checksum checks, and restore drill outcomes. **Do not merely alert on "CronJob exists."**

## 13. Operational Scenarios and Choosing the Right Protection Layer

### 13.1. Pod Evicted, Database Data Remains

**Symptom:** Node resource pressure causes Pod eviction; PVC remains `Bound` and the new Pod mounts it cleanly.

**Layer that helped:** Persistence via PV/PVC.

**Cannot conclude yet:** Whether the database has backups or data replicas. If the volume lived on one node that truly fails, the data may be lost.

### 13.2. One Zone Fails, Database Keeps Serving

**Symptom:** Primary in zone A goes down, follower in zone B is elected leader, clients reconnect.

**Layer that helped:** Application-level replication/HA and failure-domain-aware placement.

**Check:** Whether the last write was lost, how split-brain was prevented, failover duration, and whether backups remain accessible while zone A is down.

### 13.3. Valid SQL Deletes Wrong Data

**Symptom:** Replication remains healthy, yet data is missing on both primary and replicas.

**Layer needed:** Backup/PITR for a timestamp before the query, audit logs, selective restore capability.

**What not to do:** Blindly fail over to a replica that already applied the deletion, or restore a volume directly onto a live primary with active writers.

### 13.4. Ransomware Uses Application Credentials to Encrypt Data

**Symptom:** Active replicas all hold identical encrypted data.

**Layer needed:** Immutable/offsite backups, IAM separation, encryption key protection, incident containment, and restore drills.

**What not to do:** Grant application accounts rights to delete all backups, or mistake storage replication for ransomware defense.

### 13.5. Accidental Namespace Deletion

**Symptom:** Deployment, Service, and PVC in the namespace are deleted; PVs with `Delete` may be reclaimed.

**Layer needed:** Data backups outside that failure domain/automation scope, GitOps manifests, access controls, deletion protection, and a restore runbook.

**What not to do:** Simply re-apply the namespace/StatefulSet and expect data to reappear in a brand-new PVC.

### 13.6. StorageClass Labeled `replicated`

**Symptom:** Cluster has a StorageClass named `replicated-fast`.

**Check:** Actual CSI provider, physical replica count, placement, failure domains, synchronous/quorum semantics, RPO/RTO, and backend snapshot policies.

**What not to do:** Infer from the class name that "we have three-copy backups" or "we survive a region loss with zero data loss."

### 13.7. Snapshot Ready, Yet Database Fails to Start After Restore

**Symptom:** `VolumeSnapshot` reports `ReadyToUse` and the new PVC is `Bound`, yet the database logs WAL or consistency errors.

**Likely causes:** Crash-consistent snapshot mismatched in-flight transactions, missing logs, multi-volume snapshots taken at different instants, or filesystem/DB version mismatch.

**Solution:** Design application-aware backups and drill with the matching engine/version, verifying log chains and transaction recovery; never alter PV metadata to force the DB to ignore corruption.

### 13.8. Backup Job Succeeded, Yet Key Was Deleted

**Symptom:** Encrypted backup objects exist, but restore cannot decrypt them.

**Layer needed:** KMS key backup/escrow/retention per policy, break-glass access, periodic restore tests.

**Lesson:** Data can be completely backed up and **still unrecoverable** when dependencies are lost.

## 14. Dangerous Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "A Pod with a PVC is backed up." | A PVC provides persistence only according to the volume/backend. |
| "`PVC Bound` means data survives a zone outage." | `Bound` is only binding; backend topology and replication determine resilience. |
| "Three Pod replicas equal three copies of data." | Pod replicas do not automatically replicate data. |
| "Three PVCs with the same StorageClass sync automatically." | They are typically three independent volumes. |
| "RWX means multiple database Pods can write safely." | RWX only allows mounting in that mode; it provides no transaction consistency. |
| "Synchronous replication always guarantees absolute RPO=0." | Depends on ack points, quorum, `fsync`, failure model, and split-brain controls. |
| "Replicas don't lose data on accidental table drops." | Logical deletions are usually replicated too. |
| "Snapshot Ready means verified backup." | Requires an actual restore and integrity checks. |
| "A snapshot on the same backend is an offsite backup." | It can share the same failure domain and deletion permissions. |
| "Backing up Kubernetes YAML includes PVC bytes." | API objects do not carry volume block contents. |
| "An etcd snapshot restores all PV data." | Etcd holds API state, not storage backend bytes. |
| "Copying live DB files is application-consistent." | Requires backup protocols, quiescing, or transaction logs. |
| "A backup in another namespace is independent." | It can still share the same cluster, account, and backend. |
| "Having a backup means immediate recovery." | Also requires drivers, keys, credentials, schemas, networking, and a runbook. |
| "A 5-minute RPO means restoring within 5 minutes." | RPO is data loss; RTO is recovery time. |
| "Backup Job `Succeeded` = restorable backup." | Artifacts must be verified and tested via restore drills. |
| "`ReclaimPolicy: Retain` replaces backups." | `Retain` keeps the current volume; it does not create historical recovery points. |
| "Deleting a PVC never deletes storage." | `Delete` can remove the backend volume too. |
| "More copies solve every failure." | Logical bugs, malware, and credential compromises propagate concurrently. |
| "Testing a copy by overwriting production is harmless." | It can destroy live data; test restores in isolation. |

## 15. Data Protection Design and Testing Checklist

### 15.1. Architecture and Ownership

- [ ] Identify **which datasets/applications** require persistence, replication, and backups.
- [ ] Document the data owner, platform/storage team, and recovery approver.
- [ ] Distinguish Pod/application/backend replicas from **point-in-time backups**.
- [ ] Map failure domains: disk/node/rack/zone/region/account/cluster/keys.
- [ ] Never use StorageClass names as proof of replication or SLA.
- [ ] Verify actual PV reclaim policy and PVC retention across workloads/controllers.
- [ ] Design fencing/quorum/failover whenever multiple data replicas exist.
- [ ] Maintain backups resilient to logical corruption, accidental deletion, and ransomware — not HA alone.

### 15.2. Backups and Recovery Points

- [ ] Quantify RPO tied to business needs, not merely "daily backup."
- [ ] Quantify RTO covering discovery, restore, validation, and cutover.
- [ ] Match backup strategy to database/filesystem/object store with application consistency.
- [ ] For PITR, keep complete base backups and log chains aligned with recovery points.
- [ ] Verify checksums, metadata/manifests, and decryption capability.
- [ ] Keep offsite/independent copies matching the required failure model.
- [ ] Enforce retention with immutability or tamper/deletion protections as needed.
- [ ] Separate backup-deletion permissions from application write permissions.
- [ ] Ensure backups cover both data **and recovery dependencies** (schemas, configs, keys, permissions).
- [ ] Never copy plaintext Secrets or customer data into unauthorized test environments.
- [ ] Check `VolumeSnapshotClass.deletionPolicy` and `PV.reclaimPolicy` independently.

### 15.3. Restore and Operations

- [ ] Run restore tests into a **new environment/PVC**, never overwriting production.
- [ ] Verify checksums/integrity, schemas, record counts, and business rules.
- [ ] Confirm the application starts cleanly, becomes Ready, and serves requests accurately.
- [ ] Measure **actual RPO/RTO** during drills against targets.
- [ ] Test designed node/zone/region failure modes.
- [ ] Validate CSI, StorageClass, database version, and encryption key compatibility.
- [ ] Maintain automation, runbooks, audit trails, and alerts for backup age and restore failures.
- [ ] Prepare rollback/cutover plans, writer freezing, and traffic controls.
- [ ] Review NetworkPolicy/DNS/Service/Ingress and external dependencies post-restore.
- [ ] Clean up lab resources according to reclaim policies without leaving orphaned volumes or backups.
- [ ] Review drill results periodically and update desired-state definitions.

## 16. Self-Check Questions

1. Why can a replacement Pod still see existing data in a PVC while data can still be lost if the backend disk fails?
2. What core operational question distinguishes persistence from replication?
3. Why can replication not replace backups during an accidental data deletion?
4. Does a Deployment with `replicas: 3` automatically create three data copies?
5. Do three PVCs attached to three Pods automatically sync with one another?
6. Does RWX allowing multiple Pods to mount equal safe multi-writer database access?
7. How do synchronous and asynchronous replication differ in latency and recent-write loss?
8. Why are quorum and fencing critical during a network partition?
9. What failure domains exist beyond nodes and availability zones?
10. Does a snapshot in the same storage account qualify as an offsite/immutable backup?
11. What roles do `VolumeSnapshot`, `VolumeSnapshotClass`, and `VolumeSnapshotContent` serve?
12. Does `ReadyToUse=true` prove a snapshot restores a database cleanly?
13. How do crash-consistent and application-consistent backups differ?
14. Why can snapshots of two volumes taken at different times fail to restore a consistent transaction?
15. How do RPO and RTO differ in units of measurement and meaning?
16. If the latest valid backup is 40 minutes before an incident while the RPO target is 5 minutes, is the target met?
17. Does a system with a 20-second failover guarantee `RPO=0`?
18. Why must database transaction logs be backed up to enable PITR?
19. Does backing up StatefulSet/PVC YAML include the bytes stored inside the PV?
20. Why does an etcd snapshot not replace backing up backend PV data?
21. How do `Delete` and `Retain` on a PV behave differently after deleting a PVC?
22. Does retaining a PV mean the dataset is backed up offsite?
23. Why can deleting a namespace erase PV data even though Kubernetes "manages desired state"?
24. Why can an encrypted backup become useless if its KMS key is lost?
25. Why should an application's credentials never have permission to delete immutable/offsite backups?
26. What makes a backup genuinely **recoverable** rather than merely "copied"?
27. In the lab, which step proves persistence and which step proves restore capability?
28. Why do a file copy on a laptop or a second PVC fall short of production DR requirements?
29. Why should you restore into a new PVC instead of overwriting the live source directly?
30. Which timestamps must a restore drill record to verify RTO?
31. Why is an HTTP 200 after restore insufficient proof that data is correct?
32. When a database has two healthy replicas that both contain accidentally deleted rows, what is the next line of protection?
33. What is the difference between "three physical copies on the backend" and "three point-in-time copies"?
34. Why is monitoring backup age / latest recoverable point better than merely alerting on whether a CronJob exists?
35. In a region-loss scenario, what dependencies besides the data copy must you verify?

**Answer hints:** (1) PVC/PV is independent of the Pod, yet the backend can fail; (2) surviving Pod lifecycles vs. tolerating component faults via multiple live copies; (3) logical deletions propagate to replicas; (4) no; (5) no; (6) no; (7) sync waits for policy-defined acknowledgments, async can lag; (8) prevents split-brain / multiple writers; (9) rack, region, cluster, account, keys, IAM; (10) not yet; (11) snapshot request, driver/policy configuration, and backend content handle; (12) no; (13) degree of application/transaction consistency; (14) cross-volume state skew; (15) data-loss window vs. service restoration duration; (16) no; (17) no, replication lag and durable acks still matter; (18) replay up to right before the incident; (19) no; (20) etcd holds API state, not volume bytes; (21) deleting backend vs. keeping for manual handling; (22) no; (23) PVC deletion can trigger `Delete`; (24) cannot decrypt; (25) one credential compromise can wipe both source and backup; (26) successfully restored and validated within the failure model; (27) recreating Pod on same claim, then restoring old copy into another claim; (28) lacks offsite isolation, immutability, retention, and DR drills; (29) avoids damaging source and allows independent verification; (30) incident/detection/provision/restore/validation/cutover; (31) records may still be wrong or missing; (32) backup/PITR; (33) live-state replicas vs. versioned recovery points; (34) a schedule alone does not prove successful backups; (35) CSI, networking, manifests, schemas, IAM, Secrets, KMS, DNS, and traffic cutover.

## Summary

**Persistent storage, data replication, and recoverable backups are three distinct layers of protection.** PVCs/PVs prevent data from being tied directly to Pod lifespans. Replication maintains multiple live data copies to tolerate faults and enable failover, yet it can **propagate logical mistakes or encrypted corruption just as fast**. Backups preserve **protected recovery points**, and only deliver full value once a restore into an appropriate target **succeeds and is verified**.

Kubernetes controllers reconcile **workload desired state**, not past valid points in data history. `StatefulSet replicas`, `StorageClass`, `PV Bound`, `VolumeSnapshot ReadyToUse`, and backup Job `Succeeded` are all useful signals, **but none is conclusive proof of DR readiness**. Protecting valuable data requires defining RPO/RTO, failure domains, application consistency, replication semantics, backup retention/immutability, key management, and tested restore runbooks.

A reliable workflow is: **build persistence properly -> design HA replication per risk -> store independent point-in-time backups -> drill restores into a new PVC/environment -> verify integrity and application health -> measure actual RPO/RTO -> improve continuously**. Only then does "data stored" become **provable recoverability** under safe Kubernetes operations.
