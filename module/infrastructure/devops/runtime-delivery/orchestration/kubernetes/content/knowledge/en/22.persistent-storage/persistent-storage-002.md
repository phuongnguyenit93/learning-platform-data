# Differences Between Static Provisioning and Dynamic Provisioning via CSI

You deploy an order-processing application on Kubernetes. The Pod writes data to `/data`, and is later replaced when the Deployment updates or a node fails. If the data only lives in the container's writable layer or an `emptyDir`, it can disappear along with the Pod. When data lifecycle must be independent of the Pod, Kubernetes provides **PersistentVolume (PV)**, **PersistentVolumeClaim (PVC)**, and **StorageClass**, integrating with storage systems via the **Container Storage Interface (CSI)**.

There are two paths to fulfill a PVC request:

- **Static provisioning:** an administrator or infrastructure system **already created the volume in the backend** and created a **PV** representing that volume. A compatible PVC binds to the pre-existing PV.
- **Dynamic provisioning:** a user creates a **PVC** specifying a **StorageClass**. The CSI provisioner coordinates with the CSI driver to **create a new volume on demand**, creates the corresponding PV, and binds the PVC.

The difference is **not** "static uses PV, dynamic only uses PVC": **both use PVs and PVCs** in the standard persistent model. The difference lies in **who creates the backend volume, when it is created, its parameters, and data cleanup responsibility**.

This lesson belongs to the **Persistent Storage** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, aligned with orchestrating Kubernetes from Pods/Deployments/Services to networking, storage, scheduling, RBAC, and autoscaling; deploying, updating, monitoring, and troubleshooting according to **desired state and safe operations** principles.

**By the end of this lesson, you will be able to:**

- Explain the path **Pod → PVC → PV → CSI → backend storage**.
- Distinguish a **pre-provisioned CSI PV** from **CSI dynamic provisioning via StorageClass**.
- Author static PV/PVC manifests with `csi.driver`, `volumeHandle`, and appropriate binding class.
- Read StorageClass `provisioner`, `parameters`, `volumeBindingMode`, `reclaimPolicy`, and `allowVolumeExpansion`.
- Understand PV/PVC matching across capacity, accessModes, volumeMode, class, selector, claimRef, and topology.
- Analyze `Immediate` versus `WaitForFirstConsumer` when storage is constrained by node/zone.
- Predict the consequences of deleting a Pod/PVC/PV and the difference between `Retain` and `Delete` reclaim policies.
- Investigate PVC Pending, ProvisioningFailed, Multi-Attach, mount errors, quota exhaustion, and volume resizing.
- Practice safely with a small dynamic PVC in a dedicated namespace and verify **data persists when the Pod is recreated**.

> **Rule:** A PVC declares **demand**, a PV represents a **specific volume**, a StorageClass describes **provisioning policy**, and the CSI driver is the bridge to the **backend**. A persistent volume does not automatically imply backups, replication, or application-level data consistency.

## 1. Components and responsibility boundaries

~~~mermaid
flowchart TB
    APP["Application: /data"] --> POD["Pod: volumeMount"]
    POD --> CLAIM["PVC: request, accessModes, class"]
    CLAIM --> PV["PV: capacity, CSI handle, reclaim"]
    PV --> CSI["CSI node/controller operations"]
    CSI --> BACKEND["Storage backend: block/file/cloud/NAS"]
    SC["StorageClass"] -.->|"Dynamic provisioning"| PROV["CSI external-provisioner"]
    PROV -.->|"Create PV for new volume"| PV
    SCHED["Scheduler"] -.->|"Node/zone, WFFC"| PROV
~~~

| Object | API Scope | Typically created by | Role |
| --- | --- | --- | --- |
| **PVC** | Namespaced | App/platform team | Requests storage capacity, accessModes, volumeMode, StorageClass |
| **PV** | Cluster-scoped | Admin (static) or provisioner (dynamic) | Represents a specific volume with a backend identity |
| **StorageClass** | Cluster-scoped | Storage/platform admin | Defines how new volumes are created, binding/reclaim/expansion |
| **CSIDriver** | Cluster-scoped | CSI installer, storage platform | Advertises certain capabilities of the CSI driver |
| **CSI controller/node components** | Infrastructure component | Storage/platform admin | Create/delete, attach, stage/publish, expand if supported |
| **Pod** | Namespaced | Controller/app | Mounts the PVC and performs I/O |

### 1.1. Mounting at the right path is required for persistent data

~~~yaml
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: data-claim
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: data
        mountPath: /data
~~~

`/data` is mounted from the PVC; application data written to another path such as `/var/tmp` in the container is not automatically protected by the PVC. `emptyDir` lives only for the Pod's lifecycle, unlike a persistent volume managed independently. A **PVC belongs to a namespace**, and the Pod must reference a PVC in the **same namespace**; the app generally does not need to know the PV's `volumeHandle` or cloud credentials.

### 1.2. CSI does not mean dynamic-only

CSI is an interface for storage drivers, **not a single provisioning mode**. A CSI driver can:

1. Adopt an **existing volume** when a static PV contains `spec.csi.volumeHandle`.
2. **Create a new volume** when external-provisioner processes a PVC via a StorageClass and invokes CSI `CreateVolume`.
3. Perform attach/mount/detach, resize, and snapshots if the driver/backend supports those capabilities.

Therefore, saying "static is legacy/in-tree, dynamic is CSI" is incorrect. CSI supports both static and dynamic provisioning when the driver provides the necessary capabilities.

## 2. Static vs. dynamic: practical comparison table

| Criterion | Static provisioning | Dynamic provisioning via CSI |
| --- | --- | --- |
| When is the backend volume created? | **Before** PV/PVC binding | **When** a PVC requests it and conditions are met |
| Who creates the PV? | Admin/infrastructure system | CSI external-provisioner |
| Is a StorageClass required? | **No**; PV/PVC can be classless | **Yes** in the standard dynamic model |
| Uses CSI? | Yes, with the CSI handle of an existing volume | Yes, with a StorageClass selecting a CSI driver |
| Topology | Admin describes and ensures volume/node/zone match | Scheduler/provisioner coordinate depending on binding mode |
| Capacity/performance | Already provisioned at the backend | Follows PVC request and driver-specific parameters |
| Self-service | Admin must prepare and manage inventory | Usually automated once StorageClass/driver are ready |
| Reclaim | PV policy chosen by admin, commonly Retain | New PVs inherit reclaim policy from StorageClass, often Delete by default |
| Risks | Wrong volumeHandle, accidental data reuse, topology mismatch | Quota/cost, wrong class selection, deleting claim destroys backend if Delete |
| Use cases | Adopting existing volumes, migration/recovery, pre-allocated storage | General workloads, CI/staging, StatefulSet replicas |

~~~text
STATIC:
Admin creates backend volume → creates CSI PV pointing to that volume
    → App creates matching PVC → PV/PVC Bound → Pod mounts volume

DYNAMIC:
Platform installs CSI + StorageClass → App creates PVC
    → Provisioner calls CreateVolume → PV is created automatically
    → PV/PVC Bound → Pod mounts volume
~~~

**Bound does not mean the Pod has successfully mounted the volume.** Mounting can still depend on attach limits, the CSI node agent, filesystem, node topology, and file read/write permissions.

## 3. Static provisioning: PV representing an existing volume

### 3.1. Preparing the backend before declaring a PV

The storage owner must verify that the volume exists, belongs to the right account/project/region/zone, has the appropriate capacity and protocol, and is not improperly used by another workload. Record:

- Actual installed **CSI driver name** and its support for static volumes.
- Exact **volumeHandle** provided by the driver/backend; never guess it from the PV name.
- Filesystem or raw block, accessModes, topology/attach, encryption, and permissions.
- Reclaim policy, ownership, backups, and cleanup after PVC deletion.

Referencing the wrong `volumeHandle` or reformatting a volume containing existing data can cause **unrecoverable data loss**. Therefore, the PV example below is **for documentation only, not a file to apply directly**.

### 3.2. Static PV using CSI

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: static-csi-pv-demo
spec:
  capacity:
    storage: 10Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: REPLACE_WITH_INSTALLED_CSI_DRIVER_NAME
    volumeHandle: REPLACE_WITH_PRECREATED_VOLUME_ID
    fsType: ext4
~~~

Explanation:

- `capacity.storage: 10Gi` participates in PVC matching and must match the actual volume.
- `volumeMode: Filesystem` uses a filesystem; `fsType: ext4` is only valid when the OS/driver/backend supports it. Never format a volume with pre-existing data.
- `accessModes: ReadWriteOnce` expresses per-node read-write volume capability, **not guaranteeing a single Pod**.
- `persistentVolumeReclaimPolicy: Retain` keeps the backend when the PVC is deleted so an admin can decide on reclamation.
- `storageClassName: ""` is **classless**; pairs with a PVC using an explicit empty string.
- `csi.driver` and `csi.volumeHandle` identify the **pre-provisioned volume** for the driver, without asking CSI to create a new volume.

Some drivers require `volumeAttributes`, secret references, `nodeAffinity`, or other filesystem details; **there is no single static CSI PV manifest that works across every vendor**.

### 3.3. Matching PVC for the static PV

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: static-data
  namespace: storage-static-lab
spec:
  storageClassName: ""
  volumeName: static-csi-pv-demo
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
~~~

`volumeName` requests binding to a specific PV. Constraints such as **StorageClass, accessModes, volumeMode, and size** must still be compatible; `volumeName` does not bypass them and cannot turn a non-existent PV into a backend volume. The PVC can stay `Pending` if the PV is bound to another claim, reserved via another `claimRef`, or has mismatched attributes.

In a classless pair:

~~~text
PV:  storageClassName: ""
PVC: storageClassName: ""
~~~

**Why an explicit empty string?** If the PVC **omits** `storageClassName`, the cluster's default StorageClass may be assigned to the PVC, preventing the claim from matching the classless PV as intended. The empty string `""` explicitly requests not using the dynamic default StorageClass.

### 3.4. Static PVs can still use a StorageClass name

A pre-created PV by an admin can declare `storageClassName: premium-csi` and match PVCs of the same class. The distinguishing factor remains that the backend volume/PV **already existed beforehand**. Do not see a non-empty `storageClassName` and assume the PV is dynamic.

### 3.5. `claimRef` and stale data

A PV can hold `spec.claimRef` identifying the claim's namespace/name/UID. For a `Retain` PV, when the PVC is deleted the PV typically enters `Released` while keeping `claimRef` to prevent another claim from automatically binding to the previous owner's data. Do not clear `claimRef` for a "quick reuse" without a **data sanitization/ownership review**. Reassigning a volume to another tenant is not just a YAML edit.

### 3.6. Local PV is not the same as dynamic CSI

A StorageClass with `provisioner: kubernetes.io/no-provisioner` is typically used with **static local PVs**, often combined with `volumeBindingMode: WaitForFirstConsumer` and `PV.spec.nodeAffinity`. A local PV does not automatically move data to another node if a node fails; distinguish this from cloud/network-backed CSI storage. `hostPath` should not be chosen as a persistent storage model for multi-node production.

## 4. Dynamic provisioning: StorageClass and CSI provisioner

### 4.1. Illustrative StorageClass

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: app-csi-example
provisioner: REPLACE_WITH_INSTALLED_CSI_DRIVER_NAME
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters: {}
# Replace the empty map with parameters per your actual CSI driver if needed.
# Never guess cloud/storage parameter keys or values.
~~~

**DO NOT apply verbatim** because the driver name is a placeholder. `provisioner` must match a CSI driver installed in the cluster; `parameters` are vendor-dependent. There is no universal `type: ssd` or `encrypted: true` parameter that works across all CSI drivers.

| StorageClass field | Meaning | Common mistakes |
| --- | --- | --- |
| `provisioner` | CSI provisioner/driver identifier | Choosing a non-existent name leaves PVCs unprovisioned |
| `parameters` | Backend options: tier, encryption, topology, etc., per driver | Copying parameters from another cloud/region |
| `reclaimPolicy` | Policy used to initialize dynamic PVs | Defaults commonly to `Delete`, which can delete the disk on PVC deletion |
| `volumeBindingMode` | Timing of binding/provisioning | `Immediate` or `WaitForFirstConsumer` |
| `allowVolumeExpansion` | Allows size increase requests | Still requires driver/FS support |
| `mountOptions` | Mount flags for created PVs | Unsupported flags can cause mount failures |
| `allowedTopologies` | Eligible topology scope | Does not replace node placement or application affinity |

Do not modify or delete a StorageClass used by other workloads to run experiments. Some fields are immutable depending on the API; changing a StorageClass also does not retroactively update already-created PVs.

### 4.2. PVC requesting dynamic volume provisioning

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: storage-dynamic-lab
spec:
  storageClassName: REPLACE_WITH_EXISTING_STORAGECLASS_NAME
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

General sequence:

1. The API server stores the PVC and records the requested class.
2. Binding/provisioning controllers evaluate matching available PVs and class policies.
3. When permitted, the CSI external-provisioner calls CSI `CreateVolume` with capacity, parameters, and topology.
4. The backend creates the volume and returns the volume ID/attributes; the provisioner creates a new PV pointing to the CSI `volumeHandle`.
5. The PV and PVC enter `Bound`; the consuming Pod is scheduled to a compatible node and the driver handles attach/mount.

**If a matching static PV already exists**, a PVC with the same StorageClass may bind to that PV instead of creating a new volume. Dynamic provisioning is a capability of the class, not a guarantee that every PVC of that class triggers `CreateVolume`.

### 4.3. CSI sidecars and responsibilities

| Component | Function | Required in every driver? |
| --- | --- | --- |
| CSI controller | Backend operations such as Create/DeleteVolume | Depends on capabilities |
| **External-provisioner** | Watches claims and orchestrates CSI volume creation/deletion | Required for standard dynamic CSI |
| External-attacher | VolumeAttachment / attach-detach if required by driver | Not if controller attach is unneeded |
| CSI node component | NodeStage/NodePublish or volume publishing per driver | Required so volumes are usable on nodes |
| External-resizer | Handles expansion via CSI when supported | Not for drivers without resize support |
| Snapshot controller + external-snapshotter | VolumeSnapshot lifecycle | Not required for basic PVCs |
| Node driver registrar | Registers the CSI driver with kubelet in node plugin deployments | Depends on deployment architecture |

~~~mermaid
sequenceDiagram
    participant U as Application
    participant A as Kubernetes API
    participant P as CSI external-provisioner
    participant D as CSI driver/backend
    participant S as Scheduler
    participant N as Kubelet/CSI node
    U->>A: Create PVC selecting StorageClass
    A-->>P: Claim needs provisioning
    Note over P,S: Immediate or wait for Pod consumer per WFFC
    P->>D: CreateVolume(capacity, parameters, topology)
    D-->>P: volume ID
    P->>A: Create CSI PV and bind PVC
    U->>A: Create Pod using PVC
    S->>A: Select suitable node
    N->>D: Attach if required by driver
    N->>N: NodeStage/NodePublish/mount per driver
~~~

The diagram illustrates the logical flow, **not the strict order for WFFC**: with WFFC, the Pod and scheduler participate **before** `CreateVolume`. Some CSI calls are optional, and real CSI deployments use different Kubernetes controllers/sidecars to coordinate. Bound does not guarantee the app can read or write.

## 5. PV/PVC binding: compatibility conditions

One PV typically binds to **one PVC at a time**. However, **multiple Pods** can mount the **same PVC** if accessModes, the backend, and node conditions allow. Do not infer from 1 PV ↔ 1 PVC that only 1 Pod can ever see a PV.

| Criterion | PV | PVC | Failure when mismatched |
| --- | --- | --- | --- |
| Capacity | `spec.capacity.storage` | `resources.requests.storage` | PV smaller than requested |
| Access modes | `accessModes` | `accessModes` | PV does not satisfy requested modes |
| StorageClass | `storageClassName` | `storageClassName` | Different classes |
| Volume mode | Filesystem or Block | Filesystem or Block | Mismatch or unsupported by driver |
| Selector | PV labels | PVC `selector` | No PV with matching labels |
| Binding target | PV `claimRef` | PVC `volumeName` | PV reserved for another claim or incompatible |
| Topology | PV `nodeAffinity`, driver topology | Pod constraints | PV Bound but no eligible node to mount |
| Backend | CSI driver/volume exists | Consumer Pod | PVC Bound but attach/mount fails |

### 5.1. A PV larger than the claim is not split across multiple claims

A PVC requesting **5Gi** can bind to a **10Gi** PV if other properties match. The excess capacity does not split off into a new PV for another PVC. It remains a one-to-one binding.

### 5.2. PVC selector and dynamic provisioning

`PVC.spec.selector` searches for PVs with matching labels. In traditional Kubernetes dynamic provisioning, a PVC with a **non-empty selector is not dynamically provisioned**. Therefore, do not add a selector to "pick SSD"; to request a tier, select a **StorageClass with parameters** published by the platform.

### 5.3. volumeName does not bypass technical requirements

`PVC.spec.volumeName` names a specific target PV and is typically used for static binding. It does not bypass class/volumeMode/access modes/capacity mismatches, nor does it create a missing backend volume.

## 6. storageClassName: omitting the field differs from `""`

| PVC declaration | Meaning | Consequence |
| --- | --- | --- |
| Omit `storageClassName` | Let admission/defaulting choose the default StorageClass if available | Default class may be added |
| `storageClassName: ""` | Select no class, do not use the default dynamic class | Suitable for static classless PVs |
| `storageClassName: approved-csi` | Select a specific class | Binds matching-class PV or triggers dynamic provisioning |
| `storageClassName: wrong-class` | Select a non-existent/incompatible class | May stay Pending or fail to provision |

**Retroactive defaulting:** on supported Kubernetes versions, a PVC that **omitted the field** when no default class existed can later be assigned the default class once one appears. A PVC with explicit `storageClassName: ""` should not be reassigned via that mechanism. This makes the explicit empty string especially important when preparing static PVs.

If a cluster temporarily has multiple default StorageClasses during a migration, admission follows version-specific default selection rules, though platforms should avoid prolonged ambiguity. Inspect with:

~~~bash
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl get pvc -A
~~~

Do not alter the default class of a shared cluster just to test a claim. For labs, specify the class **explicitly**.

## 7. Immediate and WaitForFirstConsumer

### 7.1. Immediate

~~~yaml
volumeBindingMode: Immediate
~~~

Provisioning/binding can occur **as soon as the PVC is created**, without waiting for a consumer Pod. Suitable for backends without node/zone constraints or with simple topology. On zonal cloud volumes, provisioning before knowing where the Pod will be scheduled can create a **PV in zone A while the Pod is constrained to zone B**, leaving the Pod Pending.

### 7.2. WaitForFirstConsumer (WFFC)

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

WFFC delays provisioning/binding until a consumer Pod exists. The scheduler evaluates CPU/memory, affinity, taints, and topology alongside volume constraints to select an eligible node, after which the provisioner can create the volume in the corresponding topology.

~~~mermaid
flowchart TD
    PVC["PVC Pending with WFFC"] --> POD["Pod uses claim"]
    POD --> SCH["Scheduler picks node/topology"]
    SCH --> PROV["Provisioner creates volume in matching zone"]
    PROV --> PV["PV/PVC Bound"]
    PV --> MOUNT["Pod mounts volume"]
~~~

**A PVC Pending before a Pod appears can be normal behavior**, not automatically a CSI failure. If the Pod cannot be scheduled due to node resources, taints, or affinity, provisioning may not start yet.

### 7.3. Avoid setting `spec.nodeName` with WFFC

Specifying `spec.nodeName` directly can bypass the scheduler, preventing WFFC from triggering properly. If you need to target a node in a test cluster, use `nodeSelector` or `nodeAffinity` so the scheduler still participates:

~~~yaml
# Illustrative PodSpec snippet: the node must actually carry the matching label.
spec:
  nodeSelector:
    kubernetes.io/hostname: approved-node-name
~~~

WFFC does not guarantee sufficient storage capacity or quota, and the driver must still support the appropriate topology. With **static PVs**, WFFC helps match/schedule against PV `nodeAffinity`, but it does not create new volumes or "fix" a PV already placed in the wrong zone.

## 8. AccessModes, volumeMode, and node topology

| Access mode | Meaning | What must not be assumed |
| --- | --- | --- |
| **ReadWriteOnce (RWO)** | Volume can be mounted read-write by **one node** at a time per mode | Does not restrict to one Pod; multiple Pods on the same node can share a PVC |
| **ReadOnlyMany (ROX)** | Can be mounted read-only from multiple nodes if storage supports it | Does not make backend data immutable |
| **ReadWriteMany (RWX)** | Can be mounted read-write from multiple nodes if storage supports it | Does not provide application locking or transaction consistency |
| **ReadWriteOncePod (RWOP)** | Mounted read-write by at most one Pod when supported by CSI/cluster | Not supported by every storage driver |

### 8.1. Filesystem and Block

`volumeMode: Filesystem` is for mounting a filesystem via `volumeMounts.mountPath`. `volumeMode: Block` is for raw block devices and typically uses `volumeDevices.devicePath`. Never casually change the mode of a volume containing data: format or raw write operations can cause data loss.

### 8.2. Permissions are not access modes

A `Bound` PV/PVC and RWO do not guarantee the process can write to `/data`. UID/GID, `fsGroup`, SELinux, filesystem ownership, mount flags, and the CSI driver can still cause `Permission denied`.

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  fsGroup: 10001
~~~

This example must be adapted to your image and CSI implementation. `fsGroup` support and ownership updates can depend on `CSIDriver.spec.fsGroupPolicy`; never use `chmod -R 777` on production data as a default fix.

### 8.3. RWO and Multi-Attach

~~~text
Old Pod on node A  ── attached ── Cloud block volume RWO
New Pod on node B  ── wants attach ── Multi-Attach / waiting for detach
~~~

Storage can limit how many nodes can attach simultaneously. If the old app or node A is still writing, force-deleting the Pod to force node B to attach can cause **split-brain/data corruption**. Investigate attach/detach, node status, and follow storage backend fencing/runbooks.

## 9. ReclaimPolicy: deleting a Pod is not the same as deleting data

### 9.1. Separate lifecycles

~~~text
Delete Pod:
  PVC/PV usually remain; a new Pod can reuse the PVC.

Delete PVC:
  PV is released per lifecycle; reclaim policy decides cleanup.

Delete PV:
  Backend behavior depends on CSI/provisioner/finalizers/reclaim.

Delete backend volume:
  Data can be permanently lost without a backup.
~~~

### 9.2. Retain

~~~yaml
persistentVolumeReclaimPolicy: Retain
~~~

When the PVC is deleted, a `Retain` PV typically enters `Released`; the backend volume is **preserved** for an admin to inspect, retain, reclaim, or migrate. The old `claimRef` may remain and prevent other claims from taking over the data. **Retain is not backup or replication**: backend failures or manual deletion can still destroy data.

### 9.3. Delete

~~~yaml
persistentVolumeReclaimPolicy: Delete
~~~

When the PVC is deleted, the controller/provisioner can delete the PV and call CSI `DeleteVolume` to delete the backend. Dynamic PVs usually inherit this policy from the default StorageClass unless configured otherwise. Deleting a namespace also deletes PVCs inside that namespace and **can result in deleting real disks**.

| Scenario | Pod | PVC | PV/backend |
| --- | --- | --- | --- |
| Pod restart or recreate | Process/Pod replaced | Unchanged | Usually preserved |
| Scale Deployment to 0 | Pods deleted | Usually remains | Usually preserved |
| Delete PVC with Retain PV | Pods using PVC may need to stop | Deleted after protection | PV Released, backend remains |
| Delete PVC with Delete PV | Pods using PVC must terminate | Deleted | PV/backend can be deleted automatically |
| Delete namespace | Deletes all namespaced Pods/PVCs | Deleted | Depending on reclaim policies, volumes can be deleted |

### 9.4. StorageClass policy vs. PV policy

`StorageClass.reclaimPolicy` is a template applied when **new dynamic PVs** are created; `PV.spec.persistentVolumeReclaimPolicy` is the policy of the **specific PV**. Editing the StorageClass does not automatically update existing PVs. For static PVs, admins should explicitly set `Retain`/`Delete` after evaluating data ownership.

### 9.5. Finalizers are not a data-recovery tool

`pvc-protection`/`pv-protection` and CSI provisioner finalizers can delay deletion to protect in-use resources or ensure backend cleanup. A `Terminating` PVC/PV may be waiting for a Pod to stop using it or for the driver to complete cleanup. **Do not manually strip finalizers** to "rescue" a stuck deletion without understanding the consequences; this can create orphaned resources or cleanup inconsistencies.

## 10. Resizing, snapshots, encryption, and backups

### 10.1. Expanding a PVC requires a compatible driver and class

A StorageClass allowing volume expansion:

~~~yaml
allowVolumeExpansion: true
~~~

If the CSI driver/backend supports it, users can increase the capacity of a Bound PVC:

~~~bash
# Illustrative syntax only; do not run on a real PVC without verification.
kubectl -n <NAMESPACE> patch pvc <PVC_NAME> \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
~~~

Expansion can involve resizing the backend volume, CSI controller expansion, and filesystem resizing when a Pod mounts it or per driver semantics. It may take time or enter a pending state. **Do not expect the PVC API to shrink a volume by lowering `requests.storage`**; Kubernetes does not provide generic volume shrinking this way.

Resizing carries risks: hitting cloud quotas, exceeding backend size limits, increasing storage bills, filesystems lacking online resize support, or Pods requiring a remount. Check `PVC.status.capacity`, conditions, Events, driver docs, and backups before acting.

### 10.2. Snapshots are not an automatic consequence of dynamic provisioning

CSI VolumeSnapshots typically require `VolumeSnapshot`, `VolumeSnapshotClass`, and `VolumeSnapshotContent` CRDs along with a snapshot controller and CSI snapshotter. Not every cluster has snapshot components installed, and creating a PVC/PV **does not automatically trigger backups or snapshots**.

Even when a snapshot succeeds, verify consistency:

- **Crash-consistent** snapshots may suffice for some filesystems/workloads, but do not guarantee transaction/application consistency.
- Snapshots may depend on the same storage backend and failure domain.
- Snapshots carry their own costs, retention rules, and restore workflows.
- A copy in the same region/account does not replace an independent backup in another failure domain for critical data.

For databases, use engine-specific flush/checkpoint/quiesce mechanisms or dedicated backup tools, paired with **restore drills**.

### 10.3. Encryption and Secret ownership

CSI StorageClass parameters or backend policies can enable encryption at rest; storage networking may require TLS/IPsec/mTLS depending on protocol and infrastructure. Having a CSI driver does not guarantee every PV/PVC is encrypted.

Never put plaintext storage API credentials or encryption keys in a StorageClass/PV manifest just to make a lab run. Some CSI drivers use Kubernetes Secret references or workload/cloud identities with dedicated RBAC, rotation, and secret managers. Protect `volumeHandle`, storage topology, and flow logs per internal policy.

### 10.4. RWX does not automatically mean replication or safe multi-writer apps

A storage backend supporting `ReadWriteMany` allows multiple Pods across nodes to mount a shared filesystem; however, **application-level locking, distributed transactions, and crash recovery** remain the responsibility of the application and storage semantics. A single database file not designed for concurrent writers can still corrupt even when an RWX claim is Bound.

## 11. Safe dynamic lab: PVC → CSI volume → Pod → data persists across Pod recreation

By default, this lab **only tests dynamic provisioning** in a dedicated namespace. It **may create a real backend volume/disk** that incurs charges and is governed by `reclaimPolicy`. Run this only on an **authorized test cluster and cloud account/project** using a StorageClass approved by the platform owner; none of the commands attempt to create static volumes or format existing disks.

### 11.1. Read-only preflight

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get storageclasses -o wide
kubectl get csidrivers
~~~

Pick a real StorageClass name in the cluster and inspect it carefully:

~~~bash
kubectl get storageclass <APPROVED_STORAGECLASS_NAME> -o yaml
~~~

Verify these conditions:

1. `provisioner` is an authorized CSI driver/platform provisioner.
2. `volumeBindingMode` is `Immediate` or `WaitForFirstConsumer`.
3. `reclaimPolicy` is `Delete` or `Retain`, especially the consequence during namespace cleanup.
4. `allowVolumeExpansion`, topology, and parameters are compatible with the node pool.
5. Storage quotas, cloud costs, permissions for this volume type, and PVC count limits.

**Do not choose a StorageClass just because it is the default.** The default class may use expensive SSDs, encrypted volumes requiring keys/permissions, or create disks in a different zone than where your lab is allowed to run. If the cluster has no usable CSI dynamic class, **stop the dynamic lab here**; do not install a CSI driver or cluster operator yourself.

### 11.2. Create a test namespace

~~~bash
kubectl create namespace storage-dynamic-lab
kubectl get namespace storage-dynamic-lab
~~~

If the namespace already exists and belongs to another owner, do not overwrite or delete their data. Use a new namespace following organizational policy and update the namespace in the lab manifests.

### 11.3. Create a 1Gi PVC, specifying the StorageClass explicitly

Save as `dynamic-pvc.yaml` and **replace the placeholder**:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: storage-dynamic-lab
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGECLASS_NAME
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

~~~bash
kubectl apply -f dynamic-pvc.yaml
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl -n storage-dynamic-lab describe pvc data
~~~

**If the StorageClass uses Immediate**, the PVC may transition to `Bound` right after the backend creates the volume. **If it uses WaitForFirstConsumer**, the PVC staying `Pending` before a consumer Pod exists is normal; Events may note waiting for first consumer. Do not repeatedly delete and recreate the claim while it waits for the scheduler.

### 11.4. Create a Pod using the PVC

Save `writer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: writer
  namespace: storage-dynamic-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: data
~~~

~~~bash
kubectl apply -f writer.yaml
kubectl -n storage-dynamic-lab wait \
  --for=condition=Ready pod/writer --timeout=300s
kubectl -n storage-dynamic-lab get pods,pvc -o wide
~~~

With WFFC, once the Pod is created, the scheduler can choose a compatible node, then CSI provisions the volume, the PV is created, and the PVC becomes Bound. Some storage drivers take longer than the example timeout to attach/mount; if it times out, read Events and logs instead of immediately deleting the PVC or switching classes.

### 11.5. Inspect the automatically created PV

~~~bash
kubectl -n storage-dynamic-lab get pvc data -o yaml
kubectl -n storage-dynamic-lab describe pvc data

# For Bash/Unix shell:
PV_NAME=$(kubectl -n storage-dynamic-lab get pvc data \
  -o jsonpath='{.spec.volumeName}')
echo "$PV_NAME"
kubectl get pv "$PV_NAME" -o yaml
~~~

Observe:

- `PVC.status.phase=Bound`, `PVC.spec.volumeName` points to the PV created by the provisioner.
- `PV.spec.storageClassName` matches the selected class; `PV.spec.csi.driver` and `volumeHandle` identify the CSI volume.
- `PV.spec.claimRef` points to the bound PVC.
- `PV.spec.persistentVolumeReclaimPolicy` indicates how data will be affected when the PVC is deleted.
- `PV.spec.nodeAffinity` may reflect the topology the PV is constrained to.

**Do not copy real volumeHandles into public documents, production examples, or unauthorized tickets.** These IDs can expose internal topology or storage resources.

### 11.6. Write verification data

~~~bash
kubectl -n storage-dynamic-lab exec writer -- \
  sh -c 'printf "record=kept-across-pods\n" > /data/marker.txt && cat /data/marker.txt'
~~~

Expected:

~~~text
record=kept-across-pods
~~~

The file is written to `/data` mounted from the PVC, not to the container's writable layer.

### 11.7. Delete the Pod, keeping the PVC

~~~bash
kubectl -n storage-dynamic-lab delete pod writer --wait=true
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl get pv "$PV_NAME"
~~~

**Do not delete the PVC yet.** Expect the PVC/PV to remain `Bound` and the backend volume to stay intact. If the driver must detach before mounting on another node, the next step may take time.

### 11.8. Create a new Pod reattaching the same PVC

Save `reader.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader
  namespace: storage-dynamic-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: data
~~~

~~~bash
kubectl apply -f reader.yaml
kubectl -n storage-dynamic-lab wait \
  --for=condition=Ready pod/reader --timeout=300s
kubectl -n storage-dynamic-lab exec reader -- cat /data/marker.txt
~~~

Expect to still see `record=kept-across-pods` even though the `writer` Pod was deleted. This proves **PVC-mounted data survives Pod recreation**, not that the storage is backed up or survives full backend loss.

### 11.9. Observe scheduling and topology

~~~bash
kubectl -n storage-dynamic-lab get pods -o wide
kubectl -n storage-dynamic-lab describe pod reader
kubectl get pv "$PV_NAME" \
  -o jsonpath='{.spec.nodeAffinity}{"\n"}'
~~~

If `reader` runs on a different node and the volume is a cloud RWO block disk, the controller can detach from the old node and attach to the new node when permitted. If the driver/zone forbids attaching on the chosen node, the Pod may remain `Pending` or `ContainerCreating` with corresponding Events. Never manually edit PV `nodeAffinity` to force data into another zone.

### 11.10. Lab cleanup and reclaim consequences

Before deleting, **double-check**:

~~~bash
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl get pv "$PV_NAME" \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
~~~

If `Delete`, deleting the PVC (including via deleting the namespace) can delete the backend volume and lab files. If `Retain`, the backend volume may **remain and continue incurring charges** after the namespace is deleted, requiring a storage admin to clean it up per runbook to avoid orphaned resources.

**Only when the namespace was created solely for this lesson, the demo data is disposable, and the owner approves cost/cleanup**, run:

~~~bash
kubectl delete namespace storage-dynamic-lab
~~~

Deleting the namespace may trigger CSI deletion or leave behind volumes requiring manual cleanup; never assume a cloud disk has been reclaimed just because the namespace disappeared from the API. For real labs, verify the storage console, quotas, and billing after cleanup per platform policy.

## 12. Static provisioning: procedure for testing with an existing volume, without self-creating disks

This section is an **integration preparation runbook**, not automated apply commands. Perform it only if a storage admin has provided a dedicated volume, confirmed its data is non-critical, and authorized testing. **Never use a production volume containing live data for a lesson.**

### 12.1. Required inputs

| Input | Confirmed by | Why needed? |
| --- | --- | --- |
| Backend volume exists and exact ID | Storage admin | Avoid pointing to the wrong disk |
| CSI driver name/version and static support | Platform/CSI owner | PV `spec.csi` must match the driver |
| Capacity and filesystem/volumeMode | Storage admin | Avoid wrong mount or formatting |
| Topology, zone, attach mode | Storage admin | Schedule Pod on an eligible node |
| Reclaim policy `Retain` for lab | Data owner | Avoid auto-deleting pre-allocated volumes |
| PVC namespace/name and usage permission | App/team owner | Correct claim and tenant |
| Backup/cleanup ownership | Data owner | Clear recovery path and resource cleanup |

### 12.2. Start from the sample manifests, replacing all placeholders

Only after the details above are approved, you may use the sample PV and PVC in Sections 3.2–3.3, choosing classless or a specific class per design. Read status rather than guessing:

~~~bash
# Only after the admin has properly CREATED the static PV/PVC:
kubectl get pv static-csi-pv-demo -o yaml
kubectl -n <APPROVED_NAMESPACE> get pvc static-data -o yaml
kubectl -n <APPROVED_NAMESPACE> describe pvc static-data
~~~

Once both objects are `Bound`, the app can mount the PVC. Still check `PV.spec.nodeAffinity`, `PV.spec.csi.volumeHandle`, `PVC.spec.volumeName`, and volume state before writing. **Never write random test data onto a volume that still holds real data or reformat its filesystem.**

### 12.3. Why can static still fail even after creating the PV?

- The driver does not recognize `volumeHandle` or the volume is absent in the current account/zone.
- PV capacity/accessModes/volumeMode/storageClassName do not match the PVC.
- The PV is `Bound` or `Released` with a different `claimRef`.
- The volume is already attached to another node or storage disallows multiple writers.
- The Pod is scheduled to a node that does not satisfy PV `nodeAffinity`.
- The CSI node driver is unregistered, lacks mount permissions, or has a wrong filesystem.

Static provisioning does not eliminate these conditions; it merely **shifts volume creation and inventory responsibility to the admin** rather than having a provisioner create them per PVC.

## 13. Troubleshooting: PVC Pending, Pod Pending, attach/mount failures

### 13.1. Classify the state before fixing

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pvc -o wide
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl get pv
kubectl get storageclasses
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Distinguish:

1. **PVC Pending:** volume not yet bound, or WFFC intentionally waiting for a Pod/scheduler.
2. **PVC Bound + Pod Pending:** volume is claimed, but the scheduler may lack nodes matching affinity/CPU/memory/taints/topology.
3. **PVC Bound + Pod ContainerCreating:** may be attaching/mounting, pulling images, or setting up runtime; read Events.
4. **Pod Running but app cannot write:** filesystem/permissions, mount path, disk full, app process, access mode, or backend I/O errors.

### 13.2. Failure matrix

| Symptom | Common causes | Troubleshooting steps |
| --- | --- | --- |
| PVC Pending, `storageClassName` unexpectedly empty | Default class absent/unapplied; wrong static classless config | Read PVC after admission; distinguish omitted vs. explicit `""` |
| `ProvisioningFailed` | CSI driver not ready, wrong class, quota/API credentials, backend out of capacity | PVC Events, SC provisioner/parameters, CSI controller logs |
| PVC Pending under WFFC | No consumer Pod yet or scheduler hasn't selected a node | Create compatible consumer Pod; inspect `FailedScheduling` |
| PVC with selector not dynamically provisioning | `spec.selector` prevents dynamic provisioning | Use StorageClass for tier selection; remove selector unless pre-binding PV |
| Static PVC not binding to PV | Class/capacity/mode mismatch, PV Bound/claimRef | Compare PV/PVC fields; protect data ownership |
| PV Bound but Pod Pending | Volume nodeAffinity/zone, taints, requests, or access | `describe pod`, PV topology, scheduler Events |
| `Multi-Attach error` | RWO volume currently attached to another node | Identify old writer Pod; wait for detach/fencing per runbook |
| `FailedMount` or `MountVolume.SetUp failed` | CSI node agent, unsupported mount option, fsType, permissions | Pod Events, driver/node logs, mount flags |
| `volume not found` | Wrong CSI volumeHandle or backend deleted | Volume inventory, cloud/provider audit, backups |
| `Permission denied` on write | App UID/GID, fsGroup/SELinux, read-only mount | Container securityContext, driver policy, file ownership |
| Pod mounts fine, `/data` missing old data | Wrong PVC mounted, app writes to different path, different backend | Pod volumes/mountPath, PVC volumeName, PV volumeHandle |
| `Released` PV won't bind new claim | Retain + old claimRef | Data owner confirms sanitize/reclaim; don't strip claimRef casually |
| PVC stuck in Terminating | PVC protection, Pod still using it, CSI cleanup/finalizer | List Pods using it, CSI Events, controller health |
| Volume resize incomplete | Driver/SC unsupported, quota, pending filesystem step | PVC conditions, controller/resizer logs, docs |
| `WaitForFirstConsumer` stuck Pending with `spec.nodeName` | Scheduler bypassed | Use nodeSelector/affinity instead of nodeName |
| Cloud costs continue after lab cleanup | Retained PV/orphaned backend | Provider inventory, manual cleanup by proper owner |
| Data lost after deleting namespace | Delete PV triggered CSI DeleteVolume | Restore backup/snapshot if available; audit reclaim policies |
| Pod cannot move zones | Hard PV nodeAffinity/storage zone | Plan migration/restore; never fake labels to spoof zones |

### 13.3. Diagnose by events, never guess from Pod names

**PVC Pending due to WFFC:**

~~~text
Reason may contain WaitForFirstConsumer
PVC not yet Bound while no consumer Pod exists
→ Do not conclude the storage backend is broken.
~~~

**PVC Pending due to CSI:**

~~~text
ProvisioningFailed / external provisioner timeout
→ Check StorageClass provisioner, CSI controllers,
  storage quota, credentials, cloud/backend API, and topology.
~~~

**PVC Bound but Pod fails to start:**

~~~text
FailedAttachVolume / FailedMount / Multi-Attach
→ Read Pod events, CSI node/attacher logs, volume status, and node.
~~~

Exact reason strings depend on Kubernetes, drivers, and versions. Always read the **full message** and timestamps instead of pattern-matching a single keyword.

### 13.4. Do not modify CSI host state to "retry"

On managed/shared clusters, do not delete `VolumeAttachment` objects, PV finalizers, CSI DaemonSets, cloud disks, or node mount directories, and do not force-detach volumes without owner approval. These actions can corrupt data across multiple workloads and destroy controller state tracking. Prioritize reading the API, logs, and escalating to the storage team.

## 14. Comparison across StatefulSet, Deployment, Job, and rolling updates

### 14.1. Deployment using a single existing PVC

A Deployment can mount a single named PVC in its Pod template. However, as replicas increase:

- Multiple Pods will reference the same PVC.
- With RWO, multiple Pods can share it on the same node if the backend permits; across different nodes, Multi-Attach can occur.
- With RWX, the app must still support concurrent writes.
- Not every stateful workload should share **one PVC** across all replicas.

### 14.2. StatefulSet and volumeClaimTemplates

A StatefulSet can create a **separate PVC for each Pod ordinal** via `volumeClaimTemplates`:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
spec:
  serviceName: database-headless
  replicas: 2
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: app
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "sleep 3600"]
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: REPLACE_WITH_EXISTING_STORAGECLASS_NAME
        resources:
          requests:
            storage: 1Gi
~~~

**Do not apply as a standalone example**: it needs a headless Service, proper image/application, and a real cluster StorageClass. With a dynamic class, claims such as `data-database-0`/`data-database-1` can yield separate volumes. With static provisioning, an admin must prepare matching PVs for each created PVC.

When scaling down or deleting a StatefulSet, PVC retention depends on the StatefulSet's `persistentVolumeClaimRetentionPolicy` and resource management. **Do not assume PVCs will always be deleted or always be kept** when replica counts change; verify the StatefulSet's actual policy and PV `reclaimPolicy` to understand the consequences.

### 14.3. Job/backup workloads

A Job using a PVC may run once and finish as `Completed`, yet the PVC retains its own lifecycle. If a CronJob continuously spawns Jobs and PVCs, storage capacity and cost can grow unchecked. Clear TTL/retention policies are required, ensuring cleanup does not delete data needed for backups.

## 15. Designing safe and effective StorageClasses and CSI

| Decision | Questions to answer |
| --- | --- |
| Static or dynamic? | Does an existing volume with data need adoption, or should the app provision new ones? |
| Block or file backend? | Does the app need RWO block or RWX shared filesystem? |
| Zone/topology | Does the Pod have node/zone constraints? Is WFFC appropriate? |
| ReclaimPolicy | If the PVC is deleted, is deleting the backend permitted? |
| Default StorageClass | Is there a risk of users omitting the class and provisioning expensive disks? |
| Expansion | Do the backend, CSI, and filesystem support online resizing? |
| Data protection | Are backups, snapshots, restores, and DR owned and tested? |
| Security | What about encryption at rest/in transit, Secrets/RBAC, and access modes? |
| Quotas/cost | Namespace `requests.storage`/PVC count, cloud billing, and orphan cleanup? |
| Observability | Events, PVC Bound ratio, CSI errors, volume I/O/latency, and capacity? |

### 15.1. ResourceQuota can block a PVC even while nodes have spare CPU

A namespace `ResourceQuota` can limit total `requests.storage` and PVC count, including quotas scoped per StorageClass. A dynamic PVC can be rejected at API admission before CSI is ever invoked. **Do not confuse a quota admission error with `ProvisioningFailed`** from the storage backend.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: storage-dynamic-lab
spec:
  hard:
    requests.storage: 4Gi
    persistentvolumeclaims: "4"
~~~

This is a template for a lab namespace; do not apply it casually to shared namespaces. Quotas restrict claims at the API level and **do not mean backend volumes are snapshotted or data-at-rest is protected**.

### 15.2. Monitoring and alerting

Track long-Pending PVC rates (distinguishing WFFC vs. errors), `ProvisioningFailed` counts, CSI controller/node readiness, attach failures, volume usage, disk latency/IOPS, filesystem free space, and capacity by StorageClass/zone. For stateful workloads, correlate with app error rates, fsync latency, database replication lag, and backup success.

A `Bound` PVC only describes successful binding, **not an SLO for storage I/O**.

## 16. Case studies: what happens when choosing the wrong provisioning approach?

### Case A — Migrating an existing database disk using a static PV

An enterprise has a cloud disk containing data that must be brought into a new cluster. The admin verified backups, `volumeHandle`, filesystem, zone, and driver. Creating a new dynamic PVC of the same size would make CSI create an **empty disk** rather than automatically adopting the old data. The appropriate solution is **creating a static CSI PV pointing to the existing volume**, with PV `Retain`, exact PVC binding, and mounting the Pod per runbook.

**Never format the disk**, and never allow two database instances to write concurrently if the backend does not support it. To move across zones or providers, snapshot restore or backup/restore may be required instead of direct static attachment.

### Case B — PVC Pending after creation with WFFC

A developer creates a PVC on a WFFC StorageClass, waits a few minutes while it stays `Pending`, and concludes CSI is broken. In fact, no Pod references the claim yet. Once the Pod is created, the scheduler chooses a compatible node and the provisioner creates the volume.

**Lesson:** distinguish intentional Pending before the first consumer from `ProvisioningFailed`. If a Pod uses `spec.nodeName` and bypasses the scheduler, fix placement using `nodeSelector`/affinity.

### Case C — Deleting a test namespace destroys important data

A team uses a default StorageClass with reclaim `Delete`. A PVC created with simulated data becomes important data to keep. When deleting the namespace to "clean up the lab," the CSI driver receives a request to delete the backend volume. Without an independent backup, the data can be lost.

**Lesson:** before deleting a namespace or Helm release, inventory PVCs/PVs and reclaim policies; ensure `Retain`/backups/restores align with owners and lifecycle design.

### Case D — Multi-Attach during a rolling update

A Deployment has two replicas sharing one RWO PVC. Pod A runs on node X, and Pod B is scheduled onto node Y; the block volume only attaches read-write to one node, leaving Pod B in `ContainerCreating` with Multi-Attach.

**Lesson:** RWO has node-level semantics, not a data distribution mechanism; use StatefulSet per-replica claims, a proper RWX backend, or a single active writer.

### Case E — Dynamic PVC costs more than expected

An app team omits `storageClassName`, so admission assigns the default SC `premium-IOPS`. HPA does not create disks, but scaling a StatefulSet adds replicas, generating new PVCs and multiple volumes. Costs rise even though each claim only requests 1Gi.

**Lesson:** select StorageClasses explicitly, enforce policies/quotas, cost tags, and lifecycle cleanup, and measure IOPS/throughput rather than just capacity.

### Case F — Classless PVC fails to bind because it received the default SC

An admin creates a static PV with `storageClassName: ""`. A developer creates a PVC omitting `storageClassName`, and the cluster assigns `standard-csi`. The PVC stays Pending due to class mismatch even though the PV has matching capacity.

**Lesson:** for static classless PVs, set `storageClassName: ""` on the PVC and inspect the Pod/PVC after admission; do not treat omitted and empty string as equivalent.

## 17. Self-check questions

**1. Does static provisioning require a PVC?**  
In the standard PV/PVC model, yes. The admin creates a PV pointing to an existing volume; the app creates a PVC to bind, and the Pod mounts the PVC.

**2. Does dynamic provisioning create a PV?**  
Yes. The CSI provisioner typically creates the backend volume and a representative PV, then binds the PVC.

**3. Is CSI only used for dynamic volumes?**  
No. A static CSI PV can point to a pre-provisioned volume via `csi.volumeHandle`.

**4. What is StorageClass `provisioner` used for?**  
Specifies the provisioner/CSI driver responsible for fulfilling requests for new volumes under that class.

**5. Why should a static PV with `storageClassName: ""` be paired with a PVC using `storageClassName: ""`?**  
To prevent defaulting from assigning a dynamic StorageClass and causing a mismatch.

**6. Does a `Bound` PVC guarantee a Pod can mount it?**  
No. Attach, topology, CSI node agents, filesystems, securityContext, and backend health can still fail.

**7. Is a WFFC PVC staying Pending before a Pod exists definitely an error?**  
No. WFFC waits for a consumer Pod and the scheduler to pick topology before provisioning.

**8. Why can `spec.nodeName` prevent WFFC from provisioning?**  
Because it bypasses the scheduler, where node/topology selection and binding/provisioning orchestration occur.

**9. A PVC requesting 5Gi binds a 10Gi PV; can the spare 5Gi bind another PVC?**  
No. One-to-one binding between PV and PVC does not split a PV.

**10. Does `ReadWriteOnce` mean only a single Pod can mount it?**  
No. Its semantics are node-scoped, so multiple Pods on the same node can mount it when backend-supported; RWOP targets single-Pod exclusivity.

**11. Why can `spec.selector` prevent dynamic provisioning?**  
PVC selectors look for PVs with matching labels; traditional dynamic provisioning does not process non-empty PVC selectors.

**12. When deleting a Pod using a dynamic PVC, is data automatically lost?**  
Normally the PVC/PV remain and a new Pod can remount it; however, the application must actually write to the volume mount path.

**13. What is dangerous about deleting a PVC backed by a PV with `reclaimPolicy: Delete`?**  
The provisioner may request deletion of the backend volume, causing data loss if no copy exists.

**14. Is a `Retain` PV a backup?**  
No. The volume still resides on the old backend; hardware failures, bad writes, or zone loss can destroy data.

**15. Can a static `volumeHandle` be arbitrarily set to the PV name?**  
No. It must be the exact backend ID understood by the CSI driver to avoid pointing to the wrong disk.

**16. Is `allowVolumeExpansion: true` on the StorageClass sufficient for a PVC resize to succeed?**  
No. The CSI driver, backend, filesystem, and quotas must support it, and the resize workflow must complete.

**17. Does `Multi-Attach` prove CSI dynamically provisioned the disk incorrectly?**  
No. It usually relates to single-node attach constraints on RWO volumes or an incomplete prior detach.

**18. Why do StatefulSet `volumeClaimTemplates` give each Pod its own PVC?**  
So each Pod ordinal has its own claim and data, avoiding sharing one RWO claim across all replicas; data and retention still require management.

**19. Does a dynamic PVC with an empty selector, valid class, and ready driver always become Bound immediately?**  
No. WFFC, quotas, topology, backend capacity, credentials, or scheduling can delay or fail it.

**20. Why might deleting a namespace still incur cloud costs?**  
Retained PVs/backend volumes may remain, or failed CSI cleanups may leave orphans; audit cloud/storage inventory afterward.

## 18. Quick reference and documentation links

| Need | Field or command |
| --- | --- |
| View PVs | `kubectl get pv -o wide` |
| View PVCs | `kubectl -n <NAMESPACE> get pvc -o wide` |
| Inspect binding errors | `kubectl -n <NAMESPACE> describe pvc <PVC>` |
| CSI driver on PV | `PV.spec.csi.driver` |
| Static volume ID | `PV.spec.csi.volumeHandle` |
| Bind specific PV | `PVC.spec.volumeName` |
| Keep static classless | `storageClassName: ""` on both PV and PVC |
| Select dynamic class | `PVC.spec.storageClassName` |
| Provisioner and parameters | `StorageClass.provisioner/parameters` |
| Topology-aware provisioning | `StorageClass.volumeBindingMode: WaitForFirstConsumer` |
| Volume lifecycle | `PV.spec.persistentVolumeReclaimPolicy` |
| StorageClass reclaim default | `StorageClass.reclaimPolicy` for new dynamic PVs |
| PVC size | `PVC.spec.resources.requests.storage` |
| Access | `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod`... |
| Raw block vs. mount | `volumeMode: Block/Filesystem` |
| PV node restriction | `PV.spec.nodeAffinity` |
| CSI errors | PVC/Pod Events and CSI controller/node logs |
| Data protection | Backup/restore, VolumeSnapshot if installed/supported |
| Stateful claims | `StatefulSet.volumeClaimTemplates` |
| Storage cost | PV/PVC inventory, class/tier, quotas, cloud provider billing |

Official Kubernetes and CSI documentation to cross-check against your **actual cluster version, CSI driver, and cloud/backend**:

- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, lifecycle, binding, reclaim, volume modes, and expansion.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — provisioner, parameters, reclaimPolicy, and volumeBindingMode.
- [Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/) — CSI provisioners and on-demand PVC provisioning.
- [CSI Volume Types](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI PVs and CSI volume sources.
- [Container Storage Interface](https://github.com/container-storage-interface/spec) — CSI interfaces/capabilities.
- [CSI Developer Documentation](https://kubernetes-csi.github.io/docs/) — sidecars, deployment, and CSI-specific storage features.
- [Topology Awareness](https://kubernetes-csi.github.io/docs/topology.html) — volume topology and scheduling.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — snapshot API when supported.
- [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stable storage and volumeClaimTemplates.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace storage budgets.

**Conclusion:** Static and dynamic provisioning differ in **when and who creates the backend volume and PV**, not in whether PV/PVC objects exist. **Static** fits adopting or managing pre-existing volumes; **dynamic CSI** uses a StorageClass and CSI external-provisioner to create volumes automatically upon PVC request, especially for self-service workloads. Both must still address **binding, topology, accessModes, attach/mount, quotas, reclaim policies, data protection, and access control**. To operate Kubernetes safely, pick the right class and binding mode, inspect events and PV/PVCs after reconciliation, maintain real backups/restores, and **never delete PVCs/namespaces or force-detach/strip finalizers** before understanding the impact on backend data.
