# VolumeClaimTemplate and Per-Pod Persistent Data

A Deployment creating three Pods may replace them with differently named Pods during updates or node failures. For stateless applications, that rarely matters; however, databases, queues, or stateful services need to know **which data each replica owns**, and whether that data survives container or Pod replacement. This is the problem **StatefulSet** helps solve when combined with **`volumeClaimTemplates`**, PersistentVolumeClaims (PVCs), PersistentVolumes (PVs), and CSI/storage backends.

This lesson belongs to the **StatefulSet** chapter within the Kubernetes operations module spanning Pods, Deployments, Services, networking, storage, scheduling, and troubleshooting. The goal is not merely getting Pods running, but ensuring desired workload state converges **without accidentally deleting, misusing, or overwriting persistent data**.

After this lesson, you will be able to:

- Distinguish **stable Pod identity**, **dedicated per-Pod PVCs**, PVs, and where data is actually stored.
- Understand how Kubernetes creates PVCs from `volumeClaimTemplates` using **template name + StatefulSet name + ordinal**.
- Grasp the impact of Pod deletion, rescheduling, rolling updates, scale-down/up, and StatefulSet deletion on PVCs.
- Distinguish StatefulSet's `persistentVolumeClaimRetentionPolicy` from PV/StorageClass `persistentVolumeReclaimPolicy`.
- Explain constraints around `StorageClass`, access modes, CSI, topology, attach/mount, backups, and access permissions.
- Practice with `kubectl` writing data on two Pods, deleting and recreating a Pod, scaling down/up, and verifying data remains at the right ordinal.
- Diagnose `Pending` PVCs, `Pending`/`ContainerCreating` Pods, attach/mount errors, and operations carrying data-loss risk.

> **Guiding principle:** StatefulSet helps maintain **Pod identity and volume mapping**; it does not automatically provide database replication, backups, or zero-data-loss guarantees. Actual data durability also depends on the CSI driver, storage backend, retention policies, operator actions, and application architecture.

## 1. Why Does StatefulSet Need a Separate Volume per Pod?

Suppose an application has three replicas, each maintaining its own state file:

~~~text
store-0  →  replica 0's data
store-1  →  replica 1's data
store-2  →  replica 2's data
~~~

If all three Pods share a single write path when the application is not designed for concurrent sharing, file lock contention, corruption, or mutual state overwrites can occur. If only `emptyDir` is used, data survives container restarts within a Pod's lifetime, but disappears when **the Pod is deleted and replaced**.

StatefulSet provides two useful properties:

1. **Stable identity:** Pods typically take names `<statefulset-name>-<ordinal>`, such as `store-0`, `store-1`, `store-2`. Ordinals start at 0 by default; some versions support configuring a different starting ordinal.
2. **Stable storage:** `volumeClaimTemplates` can create **a dedicated PVC for each Pod**, and a recreated Pod of the same ordinal typically continues referencing the same PVC as long as the PVC exists.

Crucially, **Pod name can stay the same while Pod UID changes** after deletion and recreation. The PVC exists as an **independent object** in the namespace and is referenced again via its deterministic name. The actual data resides on the volume backend, not inside Pod metadata.

### Quick Comparison of Storage Types

| Storage provisioning method | When a container in the same Pod restarts | When the Pod is deleted and a new Pod is created | Suitable for long-term data? |
| --- | --- | --- | --- |
| Writing in the container's writable layer | Should not be relied upon across container restarts | No | **No** |
| `emptyDir` | Usually preserved across container restarts, as it is bound to the Pod | **Lost** when the Pod is deleted | Not for data requiring persistence |
| `hostPath` | May remain on the old node | Tied to node/path; non-portable and carries security risks | Avoid as a general stateful solution |
| PVC bound to a PV | Data persists across container restarts if storage works properly | Can reattach to another Pod subject to access mode, topology, and lifecycle policies | **Possibly**, if backend and data protection processes are adequate |
| `volumeClaimTemplates` in StatefulSet | Preserves volume via the corresponding PVC | Per-ordinal PVC is normally reused if not deleted | **Standard pattern** for giving each Pod its own persistent volume |

**A PVC is not a brand-new disk created on every restart.** Kubernetes creates and reconciles claim resources; the storage backend and CSI driver perform the steps required to provision, attach, and mount the volume.

## 2. Architecture: StatefulSet → Pod Ordinal → PVC → PV → Storage Backend

Typical flow with one template named `data` and two replicas:

~~~mermaid
flowchart TD
    STS["StatefulSet: store; replicas=2"] --> POD0["Pod: store-0"]
    STS --> POD1["Pod: store-1"]
    T["volumeClaimTemplates: data"] --> PVC0["PVC: data-store-0"]
    T --> PVC1["PVC: data-store-1"]
    POD0 -->|"Mount /data"| PVC0
    POD1 -->|"Mount /data"| PVC1
    PVC0 --> PV0["PV A"]
    PVC1 --> PV1["PV B"]
    PV0 --> BACK["CSI driver + storage backend"]
    PV1 --> BACK
~~~

For each Pod ordinal and each claim template, the StatefulSet controller ensures a PVC exists according to the **naming convention**:

~~~text
<claimTemplateName>-<statefulSetName>-<ordinal>
~~~

Example:

| Component | Ordinal 0 | Ordinal 1 |
| --- | --- | --- |
| StatefulSet | `store` | `store` |
| Pod | `store-0` | `store-1` |
| Claim template name | `data` | `data` |
| PVC created from template | `data-store-0` | `data-store-1` |
| Container mount path | `/data` | `/data` |
| PV/backend | Dedicated matching volume | Dedicated matching volume |

If **two** claim templates named `data` and `logs` are declared, a two-replica StatefulSet can create **four PVCs**: `data-store-0`, `logs-store-0`, `data-store-1`, and `logs-store-1`. The claim count scales by **number of templates times number of ordinals** once created.

### Three Distinct Roles

- **PVC** is a storage resource request from the workload, typically specifying capacity, access mode, StorageClass, and volume mode. PVCs are namespaced.
- **PV** is a cluster-scoped resource describing an already provisioned or pre-existing volume. A PV typically binds to one PVC through binding.
- **CSI driver / storage backend** handles the technical operations of provisioning, attach/detach, stage/publish, mounting, or equivalents depending on volume type.

`volumeClaimTemplates` **does not guarantee storage will be provisioned**: the StorageClass, CSI provisioner, backend permissions, topology, and storage capacity must all support it. A Pod whose PVC is `Pending` will not run even if the StatefulSet configuration is syntactically valid.

## 3. Complete Manifest: Headless Service and `volumeClaimTemplates`

This example creates a StatefulSet named `store` with two Pods. Each Pod uses its own 1 GiB PVC mounted at `/data`. Replace `REPLACE_WITH_STORAGE_CLASS_NAME` with an appropriate StorageClass **before applying**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: store-headless
  namespace: sts-volume-lab
  labels:
    app: volume-demo
spec:
  clusterIP: None
  selector:
    app: volume-demo
  ports:
    - name: peer
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: store
  namespace: sts-volume-lab
  labels:
    app: volume-demo
spec:
  serviceName: store-headless
  replicas: 2
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: volume-demo
  template:
    metadata:
      labels:
        app: volume-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: writer
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - sh
            - -c
            - 'while true; do sleep 3600; done'
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: "REPLACE_WITH_STORAGE_CLASS_NAME"
        resources:
          requests:
            storage: 1Gi
~~~

This is a **lab** manifest, not a production database configuration. The container simply sleeps so we can run file read/write commands via `kubectl exec`; it **does not listen on port 8080**. The Headless Service in this example illustrates network identity, not a callable HTTP application endpoint. Real systems require application containers, probes, security settings, backups, and replica coordination suited to the stateful software.

### Key Fields to Understand

| Field | Purpose |
| --- | --- |
| `kind: StatefulSet` | Creates a workload with stable Pod identity |
| `spec.serviceName` | Points to the governing Service, typically a Headless Service for DNS identity |
| `spec.replicas: 2` | Desires two Pod ordinals |
| `podManagementPolicy: OrderedReady` | Ordered Pod creation mode waiting on corresponding conditions |
| `spec.selector.matchLabels` | Selects Pods managed by the StatefulSet; must match Pod template labels |
| `spec.template.spec.containers[].volumeMounts` | Mounts the volume named `data` at `/data` inside the container |
| `spec.volumeClaimTemplates[].metadata.name` | Template name, used in PVC naming and `volumeMounts[].name` |
| `accessModes: [ReadWriteOnce]` | Requests an access mode supported by the backend/CSI |
| `storageClassName` | Specifies the StorageClass/provisioner and provisioning policy |
| `resources.requests.storage` | Storage capacity requested **per PVC**, not total capacity across the whole StatefulSet |

Do not manually declare `spec.volumes` to reference the claim template in the Pod template; StatefulSet automatically populates the corresponding volume for the Pod from the ordinal's PVC. If another volume named `data` exists in the Pod template, behavior may not match intent; avoid duplicate names.

### Why Is a Headless Service Needed?

StatefulSet commonly pairs with a Service having `clusterIP: None` for stable network identity:

~~~text
store-0.store-headless.sts-volume-lab.svc.cluster.local
store-1.store-headless.sts-volume-lab.svc.cluster.local
~~~

Actual DNS also depends on the cluster domain (not everywhere uses `cluster.local`), endpoint/Pod readiness, CoreDNS configuration, and the Service. Per-Pod DNS helps distributed system members recognize replicas, but **does not synchronize data across PVCs**. Some systems need peer discovery before Pods become Ready; in those cases, carefully design DNS/readiness mechanisms, potentially using `publishNotReadyAddresses` if appropriate for the application.

## 4. Stable Pod Identity and PVC Reuse Mechanism

StatefulSet maintains a logical relationship:

~~~text
Ordinal 0 → Pod store-0 → PVC data-store-0 → PV/backend volume A
Ordinal 1 → Pod store-1 → PVC data-store-1 → PV/backend volume B
~~~

If `store-0` is deleted while StatefulSet still desires two replicas:

1. The controller observes ordinal 0 is missing.
2. A new Pod `store-0` is created when orchestration conditions are met.
3. The new Pod retains the **same name** but gets a **new UID**.
4. StatefulSet reuses the **existing PVC `data-store-0`**.
5. Kubelet/CSI on the selected node mounts the corresponding volume; files on the backend remain if storage is intact and mounting succeeds.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant API as Kubernetes API
    participant ST as StatefulSet controller
    participant K as Kubelet / CSI
    participant V as PV / backend
    O->>API: DELETE Pod store-0
    API-->>ST: Pod store-0 is gone
    ST->>API: Create new Pod store-0 (different UID)
    API-->>K: Pod store-0 scheduled
    K->>V: Attach/mount PVC data-store-0
    V-->>K: Existing data via PVC/PV
    K-->>API: New Pod running and status reported
~~~

The diagram represents the conceptual flow. Attach/detach steps vary by CSI driver, and the new Pod may have to wait for the old Pod to stop using the volume or for the node to release the attachment.

**Identity stability does not mean a Pod is migrated intact from node A to node B.** A new Pod is created with a new UID; data is reattached via the PVC/backend. On local or zonal storage systems, a volume may only be available on a specific node/zone, so rescheduling elsewhere will not always succeed.

## 5. Three Lifecycle Patterns: Container Restart, Pod Replacement, StatefulSet Scaling

| Action | Pod Name / UID | Ordinal PVC | Data |
| --- | --- | --- | --- |
| Container crashes and kubelet restarts it within Pod | Same Pod UID | PVC stays mounted in Pod | Usually preserved if volume/backend is healthy |
| Delete only Pod `store-0` | New Pod normally keeps name `store-0`, new UID | `data-store-0` is reused if still present | Preserved per data on the volume |
| Rolling update changing Pod template | Same-ordinal Pod replaced in controlled order, new UID | Ordinal PVC normally reused | Not a data migration; application must be compatible |
| Scale from 2 down to 1 (default) | `store-1` is deleted | PVC `data-store-1` **is kept** under default policy | Not deleted merely by scaling down |
| Scale from 1 back to 2 (old PVC remains) | New `store-1` | Reattaches `data-store-1` | Old data from ordinal 1 may reappear |
| Delete StatefulSet (default policy) | Pods managed by StatefulSet are normally deleted via cascade | PVCs are kept by default | Backend depends on PV/StorageClass and subsequent actions |
| Delete PVC | PVC object removed after protection/cleanup steps | Claim no longer exists | PV/backend may be deleted or kept depending on `reclaimPolicy` |
| Delete namespace containing PVCs | Deletes all namespaced resources including PVCs | Claims deleted | May lose backend data if reclaim is `Delete` |

The "preserved" rows assume PVCs are not acted on by an administrator, GitOps, operator, or another retention policy. Never treat data existing on the backend as immune to corruption: applications can still write invalid data or delete files.

### `OrderedReady` and `Parallel`

With `podManagementPolicy: OrderedReady` (default), StatefulSet generally creates Pods in ascending ordinal order and waits for the prior Pod to become Ready before continuing; on scale-down, it handles higher ordinals first. This helps when applications depend on member ordering.

`podManagementPolicy: Parallel` allows creating/deleting Pods with less ordering dependency, useful when replicas can start independently. However, `Parallel` **does not turn PVCs into shared volumes** and does not remove StorageClass/CSI constraints. Rolling updates also have their own ordering mechanisms and rules; do not equate `podManagementPolicy` with `updateStrategy`.

## 6. Kept or Deleted PVCs? Two Easily Confused Policies

One of the most severe operational mistakes with StatefulSet is confusing **StatefulSet PVC retention** with **PV reclaim**.

### 6.1. StatefulSet: `persistentVolumeClaimRetentionPolicy`

In supported Kubernetes versions, StatefulSet can declare:

~~~yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
~~~

These two fields control what happens to PVCs **created from `volumeClaimTemplates`**:

- `whenDeleted`: behavior for PVCs when the **StatefulSet is deleted**.
- `whenScaled`: behavior for PVCs of removed ordinals when the **StatefulSet scales down**.

Common values are `Retain` and `Delete`. The default is **`Retain` for both**, and if an older cluster does not support these fields, check that version's actual semantics. Do not copy this policy into a cluster whose API does not support it without checking first.

| `whenDeleted` | `whenScaled` | Delete StatefulSet | Scale down |
| --- | --- | --- | --- |
| Retain | Retain | Keep PVCs from claim templates | Keep PVCs of deleted ordinals |
| Delete | Retain | Delete covered PVCs after appropriate cleanup | Keep PVCs on scale-down |
| Retain | Delete | Keep PVCs when StatefulSet is deleted | Delete PVCs of scaled-down ordinals per controller |
| Delete | Delete | Delete PVCs per policy when StatefulSet is deleted | Delete PVCs per policy on scale-down |

Kubernetes implements the `Delete` policy through **owner references** and controller/garbage collection. On scale-down, the controller sets appropriate owner references on the PVCs of Pods being removed so those PVCs are garbage-collected after the associated Pods terminate. Force-deleting Pods or controller interruptions can complicate processing: do not view this table as a promise of instantaneous, strictly sequential deletion in every failure scenario.

**Important warning:** with `whenScaled: Delete`, reducing replicas can **delete data belonging to removed replicas** if the PV/backend uses reclaim `Delete`. Autoscalers, GitOps, or operators modifying `replicas` can inadvertently trigger this. Only choose `Delete` if verified data protection and recovery processes are in place.

### 6.2. StorageClass/PV: `persistentVolumeReclaimPolicy`

Once a **PVC is deleted**, the corresponding PV moves to handling according to the PV's `persistentVolumeReclaimPolicy`. Options to know:

- **`Delete`:** the system attempts to delete the PV and backend volume resource per provisioner/CSI mechanics. Many dynamically provisioned StorageClasses default to `Delete` unless configured otherwise.
- **`Retain`:** the PV and backend data are kept for administrator handling, though the PV typically enters `Released` state and is not automatically available to a new PVC just for having the same name.

~~~mermaid
flowchart TD
    STS["StatefulSet: scale/delete"] --> RP{"PVC retention policy"}
    RP -->|"Retain"| PVC["PVC still exists"]
    RP -->|"Delete"| DELPVC["Request PVC deletion"]
    DELPVC --> PV{"PV reclaimPolicy"}
    PV -->|"Delete"| D["Provisioner/CSI attempts to delete backend volume"]
    PV -->|"Retain"| R["PV Released; backend kept for manual administration"]
    PVC --> USE["Same-ordinal Pod can reuse PVC"]
~~~

**Two independent policies:** StatefulSet retention determines **whether to keep or delete the claim**, whereas PV reclaim determines **how to handle the volume once the claim is deleted**. Do not equate `whenDeleted: Retain` with `reclaimPolicy: Retain`.

### 6.3. Retain Is Not Backup

Even while a StatefulSet and its PVCs exist, an application can delete files, write bad state, or suffer corruption. If the cluster loses the entire storage backend, a PVC is merely metadata pointing to an unavailable volume. Therefore, you need a backup/snapshot strategy, application consistency checks, and **restore drills**, rather than just enabling `Retain`.

### 6.4. Deleting a Namespace Differs from Deleting a StatefulSet

A namespace containing PVCs has its own lifecycle. When an entire namespace is deleted, Kubernetes cleans up **all namespaced resources**, including PVCs that were retained after StatefulSet deletion; at that point, the reclaim policy can delete backend volumes. Thus:

~~~bash
# DANGEROUS COMMAND: never run on a real namespace without checking data.
# kubectl delete namespace production
~~~

Do not cite "StatefulSet defaults to Retain" to conclude that **deleting a namespace preserves data**. Before deleting any namespace or Helm release, verify ownership graphs, PVCs, PVs, and backup plans.

## 7. StorageClass, CSI, Access Mode, and Topology

### 7.1. Choose a StorageClass Before Deployment

Before applying `volumeClaimTemplates`, inspect actual StorageClasses:

~~~bash
kubectl get storageclasses
kubectl get storageclasses \
  -o custom-columns='NAME:.metadata.name,PROVISIONER:.provisioner,BINDING:.volumeBindingMode,ALLOW_EXPANSION:.allowVolumeExpansion,RECLAIM:.reclaimPolicy'
~~~

| Property | Significance for StatefulSet |
| --- | --- |
| `provisioner` | Driver/provisioner that supplies volumes; must be running and authorized against the backend |
| `volumeBindingMode` | `Immediate` or `WaitForFirstConsumer`, affecting binding/topology timing |
| `reclaimPolicy` | Default policy applied to PVs provisioned from this StorageClass |
| `allowVolumeExpansion` | Enables PVC expansion requests when backend/CSI supports it |
| `parameters` | Backend settings, performance, encryption, volume type, etc., driver-specific |
| `allowedTopologies` | Restricts zones/nodes capable of supplying volumes, if configured |

If `storageClassName` is omitted, the PVC may use the cluster's default StorageClass depending on system behavior. Setting `storageClassName: ""` generally opts **out** of dynamic provisioning via the default StorageClass; a matching static PV is then needed. In labs, specify **an explicit StorageClass** to avoid differing outcomes across clusters.

### 7.2. `Immediate` and `WaitForFirstConsumer`

With `volumeBindingMode: Immediate`, the provisioner may create/bind a volume as soon as the PVC is created, before the scheduler selects a node for the Pod. If the backend only supports one zone, the volume might not match the node where the Pod should be scheduled.

With `WaitForFirstConsumer`, Kubernetes defers provisioning/binding until a **consumer Pod** exists with enough scheduling context to pick topology. This is **by design**; not every `Pending` PVC is an error.

~~~text
StatefulSet creates PVC data-store-0
      ↓
StorageClass = WaitForFirstConsumer
      ↓
Scheduler evaluates Pod store-0 and topology
      ↓
CSI provisions/binds a volume matching the chosen node
      ↓
Kubelet/CSI mounts volume → Pod runs
~~~

If you inspect the PVC **before the consumer Pod is created/scheduled**, seeing it not yet `Bound` can be normal. If the Pod waits too long, check `kubectl describe pvc`, Pod events, CSI details, and node/topology constraints.

### 7.3. `ReadWriteOnce`, `ReadWriteOncePod`, and `ReadWriteMany`

| Access mode | Operational meaning | Notes |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by **one node** at a time per supported semantics | **Does not** guarantee only one Pod; multiple Pods on the same node can sometimes share a volume |
| `ReadWriteOncePod` (RWOP) | When supported by the driver and cluster, restricts read-write use to **one Pod** across the cluster | Depends on compatible CSI and version/sidecars; suitable when multiple Pods must be blocked |
| `ReadWriteMany` (RWX) | Can be mounted read-write from multiple nodes when backend supports it | Does not mean applications synchronize files or avoid race conditions |
| `ReadOnlyMany` (ROX) | Can be mounted read-only on multiple nodes if supported | Unsuitable for replicas needing to write their own data |

In the StatefulSet model, **each Pod receives its own PVC** even if the access mode permits broader sharing. RWO is usually sufficient for per-replica disks, though you must handle cases where an old Pod has not detached yet and a new Pod is waiting to attach on another node. If strict single-Pod-writer enforcement is needed, check driver RWOP support; do not assume RWO provides application-level locking.

### 7.4. Topology and Pod Mobility Constraints

A PV may be a disk tied to an **availability zone** or a local volume with node affinity. When the old node dies:

- The controller may try to recreate `store-0`.
- The scheduler cannot pick a node in a zone lacking access to the volume.
- CSI may need to wait for detach before attaching to a new node.
- If storage is purely local to the old node, data does not automatically move to another node.

This explains why StatefulSet + PVC **does not automatically equal high availability**. Database HA also demands cross-replica replication, leader election/quorum mechanisms, recovery, and topology-compatible storage.

## 8. PVC Size, Capacity Expansion, and Template Immutability

`volumeClaimTemplates` is a **blueprint for created PVCs**, not a "PVC group" whose every field you can mutate in bulk.

### 8.1. Can You Modify the Template Directly?

Do not assume `kubectl apply` editing `volumeClaimTemplates[].spec.resources.requests.storage` will automatically expand PVCs of a running StatefulSet. For StatefulSet, updatable fields of `spec` are restricted, and **`volumeClaimTemplates` generally cannot be modified directly** on an existing StatefulSet via normal update operations.

When storage expansion is needed, follow the StorageClass/CSI-supported workflow—typically updating **the storage request on each existing PVC** if `allowVolumeExpansion: true` and the driver supports it.

~~~bash
# Read-only inspection; changes no data:
kubectl -n <NAMESPACE> get pvc
kubectl -n <NAMESPACE> get pvc <PVC_NAME> -o yaml
kubectl get storageclass <STORAGE_CLASS_NAME> -o yaml
~~~

Example expanding **one PVC** from 1 GiB to 2 GiB (apply only after checking support matrix and backups):

~~~bash
kubectl -n <NAMESPACE> patch pvc <PVC_NAME> --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
~~~

Kubernetes/CSI may process volume and filesystem expansion across multiple steps; Pods may need extra steps depending on the backend. Monitor `PVC.status.capacity`, conditions, events, and actual filesystem size inside the container.

**Warning:** Expanding existing PVCs does not automatically update the immutable `volumeClaimTemplates`. If the StatefulSet later scales up to a new ordinal, the new PVC may still receive **capacity from the old template**. Design a migration or uniform capacity management process so replicas do not end up with mismatched quotas. Shrinking PVCs is generally **not supported** by lowering requests.

### 8.2. Changing StorageClass or Storage Architecture

Changing a `storageClassName` string in a template does not move data from an old disk to a new disk. A bound PVC is tightly coupled to its PV/backend; migration usually requires:

1. Taking consistent snapshots/backups and confirming actual restore capability.
2. Provisioning new volumes/PVCs with the target StorageClass.
3. Migrating data via an application-appropriate method (replication, dump/restore, quiesced filesystem copy).
4. Verifying data integrity and permissions.
5. Cutting the workload over to the new configuration with a rollback plan.

Changing the StatefulSet name, claim template name, or ordinals can also alter **the requested PVC names**. Do not attempt "renaming the StatefulSet and applying" assuming it will automatically attach the old PVCs.

## 9. Does StatefulSet Rolling Update Preserve PVCs?

StatefulSet can update its Pod template, such as image or environment variables, while preserving ordinal storage mappings. Under default `updateStrategy: RollingUpdate`, the controller typically replaces Pods **in descending ordinal order** and waits for an updated Pod to reach Ready before moving to the next Pod (update/partition options and version behavior may affect details).

~~~text
Before update:
  store-0 (image A) → PVC data-store-0
  store-1 (image A) → PVC data-store-1

During update:
  store-1 (image B, new Pod UID) → old PVC data-store-1
  store-0 (image A)              → old PVC data-store-0

After update:
  store-0 (image B) → old PVC data-store-0
  store-1 (image B) → old PVC data-store-1
~~~

Changing the image **does not automatically migrate data schemas**, perform safe migrations for the application, or guarantee two versions can read the same data format. Verify data-format compatibility, protocol compatibility, replication, and rollback plans.

### Related Strategies

- **RollingUpdate:** controller actively replaces Pods according to StatefulSet rules.
- **OnDelete:** controller does not automatically replace Pods merely because the Pod template changed; when an operator deletes the appropriate Pod, a new Pod can be created from the current template. Requires a clear runbook.
- **Partitioned rolling update:** restricts which ordinals are automatically updated for staged/canary rollouts. Consult version-specific docs to understand the exact ordinal range updated.

With `OrderedReady`, a new Pod failing readiness can stall the rollout. StatefulSet may require **manual intervention** to recover from a broken Pod template; do not assume simply reverting the template will automatically replace all Pods like a Deployment does. Protecting data takes priority over forcing progress by mass-deleting Pods.

## 10. Hands-On Lab: Proving Two Pods Have Two Separate Datasets

This lab focuses on **file read/write and PVC lifecycle**. Run only on a test cluster with sufficient permissions and a **StorageClass supporting dynamic provisioning** or pre-prepared backend. Use a dedicated namespace `sts-volume-lab`.

### 10.1. Cluster and StorageClass Preflight

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get csidrivers
~~~

Pick a StorageClass capable of provisioning volumes for the running nodes, supporting `ReadWriteOnce`, and having adequate capacity. Check `reclaimPolicy` since we will clean up the lab namespace at the end; in multi-StorageClass environments, do not pick an untested class at random.

Create the namespace:

~~~bash
kubectl create namespace sts-volume-lab
~~~

Save the manifest from section 3 as `stateful-volume-lab.yaml`, **replacing `REPLACE_WITH_STORAGE_CLASS_NAME` with the actual name**. If no suitable StorageClass/CSI exists, mark the storage step **BLOCKED**; do not force `hostPath` or ephemeral volumes just to make the lab appear to pass.

### 10.2. Create the StatefulSet and Verify PVC Names

~~~bash
kubectl apply -f stateful-volume-lab.yaml
kubectl -n sts-volume-lab get statefulset,service,pods
kubectl -n sts-volume-lab get pvc
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
~~~

Expected state after convergence:

~~~text
Pod: store-0   PVC: data-store-0   → Bound
Pod: store-1   PVC: data-store-1   → Bound
StatefulSet: store                → READY 2/2
~~~

With `OrderedReady`, if `store-0` is not yet Ready, Pod `store-1` may not be created yet; thus PVC `data-store-1` may also not appear immediately. With a `WaitForFirstConsumer` StorageClass, watching PVCs transition from Pending to Bound alongside scheduling is a normal part of the process.

Read actual details:

~~~bash
kubectl -n sts-volume-lab get pvc \
  -o custom-columns='NAME:.metadata.name,STATUS:.status.phase,VOLUME:.spec.volumeName,CLASS:.spec.storageClassName,REQUEST:.spec.resources.requests.storage'

kubectl get pv
kubectl -n sts-volume-lab get pods -o wide
kubectl -n sts-volume-lab describe statefulset store
~~~

With dynamic provisioning, each PVC typically binds to a corresponding PV. PV names may be provisioner-generated strings and **do not need to match PVC names**.

### 10.3. Write Distinct Files on Each Pod

Write different values to the same path on both Pods:

~~~bash
kubectl -n sts-volume-lab exec store-0 -- sh -c 'echo replica-zero > /data/identity.txt; sync'
kubectl -n sts-volume-lab exec store-1 -- sh -c 'echo replica-one > /data/identity.txt; sync'
~~~

Read them back:

~~~bash
kubectl -n sts-volume-lab exec store-0 -- cat /data/identity.txt
kubectl -n sts-volume-lab exec store-1 -- cat /data/identity.txt
kubectl -n sts-volume-lab exec store-0 -- hostname
kubectl -n sts-volume-lab exec store-1 -- hostname
~~~

Expected:

~~~text
store-0 /data/identity.txt → replica-zero
store-1 /data/identity.txt → replica-one
~~~

This demonstrates that the two Pods have **separate storage spaces** via per-ordinal PVCs. It does not prove data is replicated across replicas or that the storage backend can recover from failure.

### 10.4. Delete Pod `store-0` and Read Data Back

Before deleting, record the UID:

~~~bash
kubectl -n sts-volume-lab get pod store-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n sts-volume-lab get pvc data-store-0
~~~

Delete only that Pod inside the lab namespace:

~~~bash
kubectl -n sts-volume-lab delete pod store-0 --wait=true
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
kubectl -n sts-volume-lab get pod store-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n sts-volume-lab exec store-0 -- cat /data/identity.txt
~~~

Expected: the new Pod again has name `store-0`, **its UID changed**, yet it still reads `replica-zero` because PVC `data-store-0` remained intact and was remounted.

If the Pod does not return to Ready, **do not delete the PVC to "start over."** Inspect PV/PVC state, CSI attach/detach, node affinity, access modes, events, and critical data before performing any destructive action.

### 10.5. Scale Down Then Scale Up

Under the default **Retain** PVC policy:

~~~bash
kubectl -n sts-volume-lab scale statefulset/store --replicas=1
kubectl -n sts-volume-lab wait --for=delete pod/store-1 --timeout=180s
kubectl -n sts-volume-lab get pvc data-store-0 data-store-1
~~~

After scaling down, `store-1` is deleted, yet **PVC `data-store-1` remains**. Verify explicitly; never treat a Pod disappearing as proof data was deleted.

Scale back up:

~~~bash
kubectl -n sts-volume-lab scale statefulset/store --replicas=2
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
kubectl -n sts-volume-lab exec store-1 -- cat /data/identity.txt
kubectl -n sts-volume-lab get pvc data-store-1
~~~

Expected: `store-1` reuses `data-store-1` and reads `replica-one`. This evidence is especially important because some users mistake `scale down` for cleaning up PVCs too. This holds under the **default Retain policy**; if the cluster/StatefulSet configured `whenScaled: Delete`, the result will differ, and **you should never run this test on important data**.

### 10.6. Inspect Storage Backend, Reclaim, and Retention Before Cleanup

~~~bash
kubectl -n sts-volume-lab get statefulset store -o yaml
kubectl -n sts-volume-lab get pvc -o wide
kubectl -n sts-volume-lab get pvc data-store-0 -o yaml
kubectl get pv
~~~

On the bound PV, check `spec.persistentVolumeReclaimPolicy`. With `Delete`, deleting a PVC can trigger **deletion of the backend volume**. With `Retain`, the volume may remain on the backend and require manual cleanup to avoid resource/cost leaks.

Only when all data is strictly disposable test data **that does not need to be kept**:

~~~bash
kubectl delete namespace sts-volume-lab
~~~

**Warning:** this command deletes PVCs in the lab namespace; whether PVs/backends are kept or deleted depends on reclaim policy. Never run something similar on a team, staging, or production namespace without approval and backups.

## 11. Investigating Provisioning, Scheduling, and Mount Errors

When a StatefulSet fails to create enough Pods or Pods do not become Ready, trace along the chain:

~~~text
StatefulSet desired replicas
    ↓
Pod ordinal and PVC from volumeClaimTemplates
    ↓
StorageClass / dynamic provisioner / PV binding
    ↓
Scheduler picks node matching topology
    ↓
CSI attach / mount / permissions
    ↓
Container runs, reads/writes data, and reaches readiness
~~~

Safe read-only commands:

~~~bash
kubectl -n <NAMESPACE> get statefulset <NAME> -o yaml
kubectl -n <NAMESPACE> get pods,pvc -o wide
kubectl get pv
kubectl get storageclass
kubectl get csidrivers
kubectl get csinodes
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

| Symptom | Suspects to inspect | Evidence-based resolution |
| --- | --- | --- |
| PVC `Pending`, no PV | Wrong StorageClass, missing default class/provisioner, quota/backend capacity | `describe pvc`, check `StorageClass.provisioner` and CSI controller logs |
| PVC `Pending` with `WaitForFirstConsumer` | Waiting for consumer Pod/scheduler topology | Check whether Pod was created, node/affinity/topology, and Events |
| `store-1` missing even though `replicas=2` | `OrderedReady` waiting on `store-0` Ready; first PVC or Pod failing | Investigate lower ordinal before assuming controller skipped it |
| Pod `Pending` and `FailedScheduling` | Volume node affinity conflict, zone, capacity, taints, resources | Inspect Pod events, PV `nodeAffinity`, and matching nodes/zones |
| Pod `ContainerCreating` for a long time | CSI attach/mount, volume still used on old node, CNI, or image | Distinguish `FailedMount`, `FailedAttachVolume`, sandbox, and image events |
| `Multi-Attach error` | Backend/RWO limits attach, old Pod not detached, rescheduled to another node | Inspect old Pod/node, CSI controller, and `VolumeAttachment`; do not force detach blindly |
| Pod running but `Permission denied` on `/data` | UID/GID, filesystem permissions, `fsGroup`, SELinux, or mount options | Compare `securityContext`, CSI support, and filesystem permissions |
| Pod recreated but files "missing" | Different PVC name/UID, claim deleted, app writes outside `mountPath`, storage backend changed | Inspect `volumeMounts`, claim name, PV binding, policy, and actual data |
| Scaling down made PVC vanish | `whenScaled: Delete` or PVC cleanup automation | Check `persistentVolumeClaimRetentionPolicy`, Events, and audit logs before further scaling |
| StatefulSet deleted yet PV/PVC remain | Retention/reclaim policy preserves them or GC not finished yet | Distinguish claim retention from PV reclaim; check `deletionTimestamp`/finalizers |
| StorageClass disallows resize | `allowVolumeExpansion`, unsupported driver, PV/backend constraint | Use migration/backup instead of modifying immutable template fields against the API |
| Image updated on replica but data schema fails | Application version incompatible with format on old PVC | Halt rollout, check migration/restore plan, do not delete PVC |

### 11.1. Rely on Events and Conditions, Not One Word "Pending"

A `Pending` PVC under `WaitForFirstConsumer` can be normal; however, a `Pending` Pod due to `FailedScheduling` and `volume node affinity conflict` is a topology issue. Under `OrderedReady`, an unready first Pod prevents subsequent Pods from appearing. This can make it feel like StatefulSet "only deploys one replica," while the root cause lies in the earlier ordinal Pod.

### 11.2. Reading CSI Driver and Volume-Level Information

`kubectl get csidrivers` and `kubectl get csinodes` show part of the registered driver/capability info. For attach/mount failures, read the logs of the appropriate **CSI controller** and **CSI node plugin** for your distribution. Do not guess CSI DaemonSet/namespace names across different plugins.

For backend permission errors, check cloud IAM/node identity, CSI driver Secrets, storage-system permissions, and mount options. Pod Kubernetes API permissions do not automatically grant access to backend volumes.

### 11.3. Never Force-Delete a Pod While Its Volume Is Actively Written

An old Pod on a disconnected node may still have a process writing to the volume even though the control plane receives no heartbeats. If you force-delete to create a new Pod on another node while the backend lacks proper fencing/single-writer enforcement, split-brain and data corruption can occur. Only proceed per the application, storage driver, and infrastructure runbooks after verifying node state, volume attachments, and fencing capability.

## 12. Backup, Restore, Consistency, and Data Security

### 12.1. StatefulSet Does Not Replicate Data Across PVCs

Three Pods with three separate PVCs do not mean three identical copies of data. Kubernetes does not copy files from `data-store-0` to `data-store-1`. If an application needs HA, it must implement its own mechanism: primary/replica, quorum, log replication, consensus, or a properly operated distributed database.

### 12.2. Snapshots Do Not Guarantee Application-Level Consistency

CSI `VolumeSnapshot` can support capturing volume state when the driver/backend and associated CRDs/controllers are installed. However:

- Volume-level snapshots generally guarantee only the semantics provided by the backend/driver; an actively writing database may require checkpointing/quiescing or dedicated backup mechanisms for application consistency.
- Snapshots of **multiple PVCs** in a database cluster do not automatically form an atomic cross-replica consistent snapshot.
- Snapshots stored on the same backend may not protect against total backend failure, permission errors, or accidental deletion of the snapshots themselves.
- You must perform **test restores** into a separate namespace/cluster and verify the application can read the data.

Data policies must specify RPO/RTO, encryption at rest/in transit, retention, off-site copies, restore drill procedures, and clear ownership.

### 12.3. `securityContext` and Filesystem Permissions

Non-root applications may hit `Permission denied` when mounting a PVC due to mismatched file ownership/GID on the backend. Depending on the CSI driver and filesystem, consider `securityContext` fields such as `runAsUser`, `runAsGroup`, and `fsGroup`. However, how `fsGroup` applies depends on the driver, `CSIDriver.fsGroupPolicy`, mount options, and specific volume mechanisms.

Do not solve this by running `chmod -R 777` across an entire production volume. That creates privilege exposure and can be slow on large filesystems. Prefer setting proper ownership, groups, `securityContext`, and CSI configuration per the application model.

### 12.4. Do Not Expose Data While Debugging

Commands like `kubectl exec`, `kubectl cp`, logs, and snapshot operations can expose database files, tokens, or personal data. Enforce least-privilege RBAC for `pods/exec`, `pods/log`, PVCs, and Secrets; restrict cloud/storage backend permissions and avoid printing volume contents into public logs.

## 13. Operational Scenarios: Requirements, Decisions, and Risks

### Scenario A: Pod `store-0` Is Deleted and Recreated

**Decision:** do not provision a new PVC if `data-store-0` still exists and can be mounted; StatefulSet reuses the old claim.  
**Verification:** Pod UID changes, PVC name and PV binding remain unchanged, file contents remain intact.  
**Risk:** old Pod has not detached yet, node/zone cannot reach volume, or application boots against an incompatible data format.

### Scenario B: Scale from 3 Down to 1 During Low Traffic

**Decision:** inspect `whenScaled` first. If the goal is merely a temporary replica reduction with plans to scale back up, `Retain` is safer for preserving data.  
**Verification:** whether ordinal 1 and 2 PVCs remain, PV reclaim policy, and existing backups.  
**Risk:** `whenScaled: Delete` can delete volumes upon scaling down; the application may require removing members from the cluster cleanly before scaling.

### Scenario C: Expand Storage Across All Replicas

**Decision:** verify `allowVolumeExpansion`, CSI support, and actual utilization; plan per-PVC expansion.  
**Verification:** all PVCs request and actually receive the new capacity, filesystems expand, and future Pod replacements/scale-ups get the right capacity.  
**Risk:** editing the template directly is usually unsupported; expanding existing PVCs does not automatically raise the template size for new ordinals.

### Scenario D: Delete an Application After Decommissioning an Environment

**Decision:** confirm whether the environment needs data retained/recoverable; check `whenDeleted`, PV reclaim, backups, and namespace deletion policies.  
**Verification:** inventory PVCs/PVs/backend volumes and snapshots before deleting.  
**Risk:** deleting the namespace after a StatefulSet `Retain` deletion can still delete PVCs and backends if reclaim is `Delete`.

### Scenario E: Replica 1 Fails to Run on a New Node

**Decision:** investigate `FailedAttachVolume`, `Multi-Attach`, topology, and zones before force-deleting the old Pod.  
**Verification:** volume attachments, PV node affinity, CSI node/controller logs, and confirmation the old node stopped writing.  
**Risk:** double-writer, split-brain, or inconsistent mounts causing data corruption.

## 14. Self-Check Questions

**1. A StatefulSet named `store` has claim template `data` and `replicas=3`. What are the default PVC names?**  
`data-store-0`, `data-store-1`, and `data-store-2`. Each PVC serves the Pod of the matching ordinal.

**2. `store-0` is deleted and StatefulSet creates a new Pod. Does the new Pod have the same UID?**  
No. The new Pod can reuse the name `store-0` but receives a new UID; existing PVC `data-store-0` will be reused.

**3. Does scaling from two replicas down to one delete ordinal 1's PVC?**  
Under the default `whenScaled: Retain` policy, **no**. If `whenScaled: Delete` is configured on a supported version, the controller handles PVC deletion accordingly.

**4. With StatefulSet `whenDeleted: Retain`, does deleting the entire namespace guarantee volumes will not be lost?**  
No. Namespace deletion deletes namespaced PVCs; PVs/backends follow the reclaim policy, which may be `Delete`.

**5. Does `ReadWriteOnce` strictly guarantee only one Pod writes to a volume?**  
No. RWO is primarily a node-level read-write mount restriction, not single-Pod exclusivity. Consider RWOP if supported by CSI/cluster and required by the application.

**6. Why does a PVC remain Pending when its StorageClass uses `WaitForFirstConsumer`?**  
It may be waiting for a Pod to be assigned a node/topology by the scheduler. Read PVC events, Pod events, and provisioning details before concluding it is broken.

**7. Pod `store-1` does not appear while `replicas=2`. What should be checked first?**  
With `OrderedReady`, check whether `store-0` has been created and reached Ready; if not, the controller may not have moved to ordinal 1 yet.

**8. Can you edit `volumeClaimTemplates` from 1Gi to 10Gi to expand all running PVCs?**  
Do not assume so: the template is generally immutable on StatefulSet updates. Follow the StorageClass/CSI PVC expansion workflow and also manage the template size for future ordinals.

**9. Does a `Bound` PVC prove the Pod mounted the volume and can write files?**  
Not yet. Check Pod events, CSI attach/mount, container status, and test reading/writing under appropriate permissions.

**10. Does a StatefulSet with three PVCs automatically create three database replicas?**  
No. Each PVC is independent; replication/quorum is the responsibility of the database or application layer.

**11. When a PVC is deleted with PV `reclaimPolicy=Retain`, is the PV automatically usable by a new PVC with the same name?**  
Not automatically. The PV typically transitions to `Released` and retains its `claimRef`; reuse requires an explicit administrative process and data verification.

**12. Why should you not force-delete a stateful Pod on a disconnected node?**  
The old node may still be writing; a new Pod mounting the volume elsewhere can cause double-writers or split-brain if the backend/app lacks safe fencing.

## 15. Summary Cheat Sheet and References

| Item to remember | Rule or command |
| --- | --- |
| StatefulSet Pod name | `<statefulSetName>-<ordinal>` |
| PVC name from claim template | `<templateName>-<statefulSetName>-<ordinal>` |
| Claim template | `StatefulSet.spec.volumeClaimTemplates[]` |
| Mount claim in container | `spec.template.spec.containers[].volumeMounts[]` matching claim template name |
| Retention on StatefulSet deletion | `persistentVolumeClaimRetentionPolicy.whenDeleted` |
| Retention on scale-down | `persistentVolumeClaimRetentionPolicy.whenScaled` |
| Default retention | `Retain` / `Retain` |
| PV handling when PVC deleted | `PV.spec.persistentVolumeReclaimPolicy` |
| Selected StorageClass | `PVC.spec.storageClassName` |
| Topology-related bind mode | `StorageClass.volumeBindingMode` |
| Inspect StatefulSet and Pods | `kubectl get statefulset,pods -n <NAMESPACE>` |
| Inspect PVC and PV | `kubectl get pvc -n <NAMESPACE>` / `kubectl get pv` |
| Inspect provisioning/mount | `kubectl describe pvc` / `kubectl describe pod` |
| Inspect CSI | `kubectl get csidrivers,csinodes` |
| Test persistence | Write file, replace Pod/scale, then read back from same PVC |

Official documentation for verification against your Kubernetes version and driver:

- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity, `volumeClaimTemplates`, lifecycle, update strategies, and PVC retention.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC binding, access modes, reclaim, resizing, and volume management.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioning, `WaitForFirstConsumer`, and `reclaimPolicy`.
- [CSI Volume Drivers](https://kubernetes-csi.github.io/docs/) — CSI architecture, capabilities, snapshots, and sidecar components.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — `VolumeSnapshot` CRD/controller and snapshot operations.
- [StatefulSet Basics](https://kubernetes.io/docs/tutorials/stateful-application/basic-stateful-set/) — hands-on Pod identity and stable storage.

**Conclusion:** `volumeClaimTemplates` bridges **StatefulSet's stable ordinal identity** and **dedicated per-Pod PVCs**. It enables a replaced Pod to continue accessing its previous volume as long as the claim/backend remains valid, yet does not itself provide backups, replication, or cross-node/zone failover guarantees. Safe operations require understanding **PVC retention**, **PV reclaim**, **CSI/topology**, **readiness**, **backup/restore**, and the consequences of every scale or delete operation.
