# Volume Attachment, Mounting, and Impact When Moving Pods to Another Node

A Deployment uses a PersistentVolumeClaim (PVC) to store data. Initially the Pod runs on **node-a**, writes files to **/data**, and serves traffic normally. When node-a goes down for maintenance, the controller creates a replacement Pod on **node-b**. The PVC still shows **Bound**, yet the new Pod stays in **ContainerCreating** with **FailedAttachVolume**, **FailedMount**, or **Multi-Attach error** events. In another case, the new Pod is scheduled into an availability zone incompatible with the volume and remains **Pending** right at the scheduling step.

These behaviors are not contradictory: **PVC bound to PV**, **volume attached to node**, **volume staged/mounted on node**, **filesystem exposed into container**, and **application able to read/write data cleanly** are distinct stages. Each stage has its own controllers, success criteria, and risks.

This lesson belongs to the **Persistent Storage** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. It connects storage with Pods, Deployments, Services, networking, scheduling, RBAC, and autoscaling, focusing on deploying, updating, monitoring, and troubleshooting workloads under **desired state** and safe operations principles.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **PersistentVolume (PV)**, **PersistentVolumeClaim (PVC)**, **StorageClass**, **CSI driver**, **VolumeAttachment**, and **volumeMounts**.
- Explain the sequence **PVC binding/provisioning → scheduling → attach → stage → publish/mount → container usage**, along with CSI variations.
- Describe the roles of the **attach/detach controller**, **external-attacher**, and **kubelet** in the volume lifecycle.
- Know when a driver performs node-level attach operations and when a volume can mount **without a VolumeAttachment**.
- Explain **ReadWriteOnce (RWO)**, **ReadWriteOncePod (RWOP)**, **ReadWriteMany (RWX)**, **ReadOnlyMany (ROX)**, and how access modes differ from application permissions.
- Predict outcomes when a Pod moves to another node in the **same zone**, **another zone**, when the **old node becomes unresponsive**, or when the **PVC uses a local PV**.
- Understand **WaitForFirstConsumer**, **Immediate**, PV **nodeAffinity**, CSI topology, and StorageClass limits during Pod scheduling.
- Recognize why a **Deployment RollingUpdate with an RWO PVC** can trigger Multi-Attach and why StatefulSets usually suit per-replica data better.
- Separate **Pending/FailedScheduling**, **FailedAttachVolume**, **FailedMount**, **MountVolume.SetUp failed**, permission errors, filesystem errors, and application read/write errors.
- Perform a safe lab: write a file on a PVC, delete the test Pod, create a Pod reading the data back, inspect node and mount evidence without force-detaching or deleting real PVs.
- Build runbooks for node maintenance, failover, cleanup, backups, and safe recovery when attach/detach hangs.
- Understand the limits of persistent storage: **a surviving PV does not automatically provide replication, backups, transaction consistency, or HA**.

## 2. Six concepts you must distinguish

~~~mermaid
flowchart LR
    SC["StorageClass"] --> PVC["PVC"]
    PVC --> PV["PV / CSI volume"]
    POD["Pod needing PVC"] --> SCH["Scheduler picks node"]
    PV --> ATT["Attach volume to node if driver requires"]
    SCH --> ATT
    ATT --> STG["Node stage / filesystem preparation"]
    STG --> PUB["Node publish / bind mount into Pod"]
    PUB --> C["Container mountPath"]
    C --> APP["Application reads/writes"]
~~~

| Term | Meaning | Operational question |
| --- | --- | --- |
| **PersistentVolumeClaim** | Requests a volume by capacity, access modes, StorageClass, and optional selector | Is the claim **Bound** yet? |
| **PersistentVolume** | Represents a storage resource with driver details, capacity, `nodeAffinity`, reclaim policy | Is the PV compatible with the new node/zone? |
| **Volume binding** | Pairs a PVC with a PV or dynamically provisions a PV | Does a PV matching requirements and topology exist? |
| **Volume attachment** | Prepares a device/volume for a node if the driver requires it | Is the volume allowed to attach to the new node yet? |
| **Volume staging / mounting** | Driver/kubelet prepares the filesystem and exposes it at the Pod's mount path | Are there mount, filesystem, or permission errors? |
| **Application I/O** | Process opens files, writes, flushes, locks, recovers | Does the app write durably and recover consistently? |

### 2.1. PVC Bound is not yet Pod Running

~~~text
PVC: Bound
PV:  Bound (paired with PVC)
Pod: ContainerCreating
Event: FailedAttachVolume
~~~

This is a real and common state: **the PVC was already paired with a PV beforehand**, yet the PV cannot attach or mount onto the node where the new Pod was just scheduled.

A **`Bound` PVC** also does not guarantee:

- Network/storage connectivity remains healthy between the node and backend.
- The disk has already detached from the old node.
- The filesystem is free of corruption.
- Linux UID/GID has permission to access the mounted directory.
- The application recovered data consistently.
- Free space remains on the filesystem.
- Another copy of the data exists if the storage backend fails.

### 2.2. Persistent does not mean local or replicated

**Persistent** describes data lifetime tied to a storage resource, not whether a volume can move across every node or replicates across zones.

For example:

- Cloud block disks normally attach only within an **eligible zone** and per provider access/capability rules.
- Shared filesystem systems can serve multiple nodes over the network.
- A **Local PersistentVolume** is tied to one physical node; data does not automatically follow if a Pod is recreated on another node.
- A distributed CSI driver may provide internal replication, yet you must verify its actual replication policy and failure domains rather than guessing from the StorageClass name.

**Do not choose RWO/RWX and assume topology or durability.** Access mode, CSI driver implementation, backend architecture, and StorageClass must all be evaluated together.

## 3. Objects inside a Pod using a PVC

Example PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: example-csi
~~~

In the Pod:

~~~yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
  containers:
    - name: app
      image: example.invalid/orders-api:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/orders
          readOnly: false
~~~

- **claimName** is the PVC name in the **same namespace as the Pod**.
- **volumes[].name** is strictly an internal volume name inside the Pod, not necessarily matching the PVC/PV.
- **volumeMounts[].name** links the container mount to `volumes[].name`.
- **mountPath** is the path inside the **container's** filesystem, not a cloud disk device address.
- **readOnly: false** expresses read-write mount intent, though actual access still depends on PVC/PV/CSI/OS.
- **storageClassName: example-csi** is a placeholder; replace it with a platform-approved StorageClass rather than copying it directly to any cluster.

### 3.1. What does a StorageClass specify?

A CSI StorageClass normally defines the provisioner/driver, backend parameters, `reclaimPolicy`, `volumeBindingMode`, `allowVolumeExpansion`, and sometimes `allowedTopologies`.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: csi.example.invalid
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
~~~

**This is an illustrative template, not a StorageClass to install for testing**: the provisioner in the example does not exist. StorageClasses are normally managed by the platform team. Never create a new StorageClass or edit real reclaim policies/provisioners in production just to work around a Pending Pod.

### 3.2. PV with nodeAffinity

A PV can restrict nodes or zones:

~~~yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

When a Pod references a PVC bound to this PV, the scheduler must evaluate the **PV's topology** alongside other constraints. If `node-b` sits in **zone-b**, a volume usable only in `zone-a` cannot align with `node-b`.

This example is a **`PV.spec` snippet**, incomplete for creating a full PV; normally the provisioner/CSI sets topology. **Never manually edit PV `nodeAffinity` to force scheduling** when the backend cannot attach across zones; changing labels does not move physical data.

## 4. Sequence from PVC to container mount

Steps occur via desired-state reconciliation across multiple controllers rather than one atomic transaction.

~~~mermaid
sequenceDiagram
    participant U as Deployer
    participant API as API Server
    participant PV as PV/PVC & provisioner
    participant S as Scheduler
    participant AD as AttachDetach + CSI attacher
    participant K as Kubelet + CSI node plugin
    participant B as Storage backend
    participant P as Container

    U->>API: PVC and Pod spec
    API->>PV: PVC needs binding/provisioning
    PV->>B: CreateVolume if needed
    B-->>PV: CSI volume identity/topology
    PV->>API: PV + PVC Bound
    API->>S: Pod needs volume
    S->>S: Check nodes, CSI topology, resources
    S->>API: Bind Pod to eligible node
    API->>AD: Volume needs attach if driver requires
    AD->>B: ControllerPublishVolume via CSI attacher
    B-->>AD: Node attachment ready
    AD->>API: VolumeAttachment status attached
    API->>K: Pod waiting for mount on node
    K->>B: NodeStageVolume if supported
    K->>B: NodePublishVolume for Pod
    K->>P: Container sees mountPath
    P->>P: Application reads/writes
~~~

This diagram illustrates a **typical attachable CSI flow**; not every driver uses every callback line for line. In particular, **not all CSI drivers require `ControllerPublishVolume`/`VolumeAttachment` or `NodeStageVolume`**.

### 4.1. Phase A: provisioning and binding

- If the PVC uses a static PV, the PV controller binds it to a matching PV.
- If the PVC uses dynamic provisioning, external-provisioner calls **CSI `CreateVolume`** and creates the PV.
- A PVC can stay Pending if no matching storage class, capacity, topology, or provisioning permission exists.
- Once the PVC is Bound, PV/CSI volume identity exists, yet attaching to the Pod's node **may not have happened yet**.

### 4.2. Phase B: scheduling

The scheduler evaluates multiple constraints: resource requests, taints/tolerations, `nodeAffinity`, topology spread, Pod affinity/anti-affinity, PV `nodeAffinity`, volume binding, and related storage plugins.

A Pod with an already-Bound PVC can still hit **`FailedScheduling`** if the volume is incompatible with nodes that have available compute capacity. In that case, do not look for mount errors inside containers because **the Pod has not even been assigned a node for kubelet to mount onto**.

### 4.3. Phase C: controller-side attachment (when applicable)

For CSI volumes requiring attach:

1. The Kubernetes **attach/detach controller** determines that the volume needs to attach to the node.
2. A **`VolumeAttachment`** is created/updated representing the attach request for that CSI volume.
3. The driver's **CSI external-attacher** observes the request and calls **`ControllerPublishVolume`**.
4. The storage controller/backend executes the attach operation to the node via its own mechanism.
5. The outcome is recorded in **`VolumeAttachment.status.attached`** or an attach error.

This step can take time due to cloud APIs, network backends, multi-attach restrictions, or the volume still being busy on an old node.

### 4.4. Phase D: node-side staging and publishing

Once the node can access the volume, **kubelet and the CSI node plugin** execute:

- **`NodeStageVolume`:** prepares the volume at a node-level staging path if supported by the driver.
- **`NodePublishVolume`:** exposes the volume at the path used by the Pod/container.
- For filesystem volumes, the driver/runtime handles filesystem mounting, formatting if appropriate, permissions, and mount options.
- For **raw block volumes**, node publish follows device semantics rather than filesystem mounting.

The application sees **`mountPath`** only after these required steps finish.

### 4.5. Detaching when a Pod terminates

When a Pod stops using a volume per controller observation:

- Kubelet stops/unpublishes the Pod-specific mount when possible.
- The driver unstages from the node once no longer needed.
- The attach/detach loop executes **`ControllerUnpublishVolume`/detach** if required by the backend.
- The `VolumeAttachment` status/object is updated or deleted by the controller.

**Detachment is not always instantaneous**, especially if the old node lost connectivity or the storage provider still holds an old attachment record. That directly affects how soon a new Pod on another node can mount the PVC.

## 5. A CSI driver may not use VolumeAttachment

A common mistake is thinking: "Every Pod with a PVC must have a `VolumeAttachment`."

In CSI, a driver can declare that it **does not require controller-side attach**. Many shared network filesystems and similar drivers let nodes mount directly using volume info without a `ControllerPublishVolume` workflow.

~~~text
Type A — attachable volume:
  PVC -> PV -> VolumeAttachment -> ControllerPublish -> NodeStage/Publish

Type B — driver not requiring attach:
  PVC -> PV -> NodeStage/Publish (or direct NodePublish)
~~~

To investigate, inspect the `CSIDriver` object and driver docs rather than declaring a missing `VolumeAttachment` an error:

~~~bash
kubectl get csidrivers.storage.k8s.io
kubectl get volumeattachments.storage.k8s.io
~~~

These cluster-scoped commands may be restricted by RBAC; ask the platform team to verify if needed. A **CSI driver without attach** works normally without `VolumeAttachment` objects.

### 5.1. Check the PV's driver

~~~bash
kubectl -n storage-lab get pvc orders-data -o wide
kubectl get pv <pv-name> -o yaml
kubectl get csidriver <csi-driver-name> -o yaml
~~~

Relevant fields include **`PV.spec.csi.driver`**, `volumeHandle`, `nodeAffinity`, access modes, `storageClassName`, and **`CSIDriver.spec.attachRequired`** if present.

Never share **`volumeHandle`**, secrets, or sensitive node/storage backend details publicly. For migrated in-tree drivers or specialized storage, API fields and diagnostics can vary; consult your cluster's implementation docs.

## 6. Access modes: RWO, RWOP, ROX, and RWX

**`PVC.spec.accessModes`** declares the access capabilities that the PV/driver must support. It is not a UNIX permission grant for container users and **does not replace application locking**.

| Access mode | Full name | Key meaning |
| --- | --- | --- |
| **ReadWriteOnce (RWO)** | Read-write by one node at a time | Can be used by multiple Pods **on the same node**, if storage/driver/OS allow |
| **ReadWriteOncePod (RWOP)** | Read-write by one Pod at a time | Pod-level exclusivity; applies to CSI with compatible versions/support |
| **ReadOnlyMany (ROX)** | Read-only by many nodes | Multi-node read-only mount capability per storage provider |
| **ReadWriteMany (RWX)** | Read-write by many nodes | Allows multi-node read/write mounts, **does not guarantee concurrent-writer consistency** |

### 6.1. RWO does not mean strictly one Pod

Example:

~~~text
Node A
  Pod writer-a  -> RWO PVC "data"
  Pod reader-b  -> same RWO PVC "data"

Node B
  Pod writer-c  -> same RWO PVC "data"
~~~

Depending on the driver, both Pods on **Node A** can mount the RWO volume. Since the volume is already attached to Node A under single-node attach semantics, `writer-c` on Node B can hit a **`Multi-Attach error`**.

This causes confusion during a Deployment RollingUpdate: two Pods landing on the same node can accidentally write to the same filesystem even though the PVC says **`ReadWriteOnce`**.

**RWO is not a distributed lock for a single writer process.** If an app/database requires strictly one writer, prevent two concurrent writer processes using StatefulSet/replica ownership, RWOP where suitable, and application-level fencing/locking.

### 6.2. ReadWriteOncePod restricts at the Pod level

**`ReadWriteOncePod`** aims to ensure only one Pod can use the PVC in that mode cluster-wide. It is worth considering for workloads requiring strictly one Pod accessing data on a **CSI driver** meeting version/support requirements.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: exclusive-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 1Gi
  storageClassName: your-supported-csi
~~~

**Do not assume** every CSI driver/sidecar and Kubernetes version supports RWOP completely. Verify cluster, driver, versions, and provision/bind behavior. This is a **PVC** declaration, and you cannot casually edit an already-Bound RWO PVC into RWOP; switching access modes typically requires migration/a new volume.

Even with RWOP, applications still need crash recovery, `fsync`, data integrity, and error handling; RWOP does not make a single-replica database HA.

### 6.3. RWX does not mean self-consistent data

With an RWX volume, Pods across multiple nodes can mount read-write if the backend allows:

~~~text
Node A: Pod A -> /data (RWX)
Node B: Pod B -> /data (RWX)
Node C: Pod C -> /data (RWX)
~~~

However, if two processes write the same file without coordination, race conditions, overwrites, stale caches, or locking issues can happen. **RWX describes access capability**, not database transaction isolation.

For Java apps handling shared uploads, verify atomic renames, filesystem locking, file visibility, POSIX semantics, latency, and concurrency on the actual NFS/Ceph/CSI backend. For databases, use only storage architectures explicitly supported by that database.

### 6.4. Volume mount readOnly differs from access mode

A Pod can declare:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /data
    readOnly: true
~~~

This requests a read-only mount inside that container, without altering **`PVC.accessModes`** or removing RW capabilities on the PV elsewhere. Conversely, declaring RWO does not guarantee processes can write if file ownership/permissions disallow it.

**Three distinct layers:** backend access capabilities (`accessModes`), mount flags (`readOnly`/`volumeMounts`), and filesystem/app permissions (UID/GID/ACL/locks).

## 7. Multi-Attach and single-node limits

A classic scenario:

~~~text
PV: cloud block disk allowing single-node writer only
PVC: data-claim, accessModes: ReadWriteOnce

T0: Pod-old runs on node-a, volume attached to node-a
T1: Pod-old enters Terminating; kubelet/node hasn't finished unmount/detach
T2: Pod-new is scheduled on node-b
T3: Controller/CSI attempts to attach to node-b
T4: Storage backend still reports attachment on node-a
    -> Multi-Attach error / FailedAttachVolume
T5: After clean detach from node-a, attach to node-b retries
T6: Mount completes, Pod-new starts
~~~

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant O as Old Pod / node-a
    participant S as Storage backend
    participant C as AttachDetach + CSI
    participant N as New Pod / node-b

    O->>S: Actively using RWO disk
    N->>C: Needs volume on node-b
    C->>S: Request attach to node-b
    S-->>C: Reject: already attached to node-a
    C-->>N: FailedAttachVolume / Multi-Attach
    O->>S: Unmount + detach after stopping I/O
    C->>S: Retry attach to node-b
    S-->>C: Attach succeeded
    C-->>N: Node mounts and starts container
~~~

**You will not always see the exact same Multi-Attach error string**, and Event names vary by controller/provider. Still, the underlying issue is **attach contention** or an incomplete detach.

### 7.1. Why isn't detach instantaneous?

- The old Pod is still running with open files or an active filesystem.
- The app hasn't finished flushing writes, or `preStop`/grace period hasn't elapsed.
- Kubelet is unmounting, waiting on filesystem I/O or CSI `NodeUnpublish`.
- The storage backend still holds an un-reclaimed attachment.
- The attach/detach controller hasn't observed the updated state yet.
- CSI external-attacher fails calling the cloud/storage API due to network/quota/throttling errors.
- Old node is **`NotReady`** or disconnected, so kubelet cannot confirm unmount.
- Finalizers protect `VolumeAttachment`/PV from premature removal before detach completes.

Delays can range from seconds to many minutes or longer depending on the driver/outage. **There is no single fixed timeout across all Kubernetes storage classes.**

### 7.2. Multi-Attach error does not necessarily mean the volume lost data

A block disk refusing to attach to `node-b` while still attached to `node-a` may be **protecting data integrity**, preventing two independent nodes from simultaneously writing to a non-multi-writer filesystem.

Do not treat "bypassing attach limits" as a quick fix. Even if storage allows force-detach or multi-attach at the provider level, doing so can corrupt the filesystem if the old node is still writing.

### 7.3. Force-deleting a Pod does not mean the old node stopped I/O

Forcibly deleting a Pod API object makes Kubernetes **stop displaying the old Pod**, yet **the process on a disconnected node can keep running** for some time depending on conditions.

Especially for databases/single-writers:

- Force-deleting a Pod is not proof **the disk was unmounted**.
- Do not assume safety just because the ReplicaSet/StatefulSet spawned a replacement Pod.
- Verify **fencing**, confirm the old node lost write access, or confirm with the storage backend before forcing attachment elsewhere.
- Only perform force-detach via a storage/platform-approved runbook verifying the old node ceased I/O.

**Never teach force-deleting Pods or stripping `VolumeAttachment` finalizers as a default troubleshooting step.**

## 8. Scheduling and topology when a Pod moves nodes

The Kubernetes scheduler evaluates more than free CPU/memory. With PVCs, storage location can constrain node selection.

### 8.1. VolumeBindingMode: Immediate

With a StorageClass:

~~~yaml
volumeBindingMode: Immediate
~~~

Dynamic provisioning or binding occurs **before the scheduler knows which node the Pod will run on**. A PV/volume created in `zone-a` restricts future Pods to nodes with compatible `zone-a` topology.

This is not inherently a bug; it suits storage uniformly accessible across all nodes or fixed-topology clusters. For zonal disks, however, **provisioning before knowing Pod placement** complicates scheduling.

### 8.2. VolumeBindingMode: WaitForFirstConsumer

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

With dynamic provisioning, this mode delays binding/provisioning until a Pod using the PVC is evaluated by the scheduler, aligning storage topology with the chosen node/zone.

Key points:

- It helps pick a **compatible initial topology** matching the Pod and its constraints.
- It **does not let a PVC already Bound in `zone-a` automatically move to `zone-b`** whenever a Pod moves.
- If the Pod specifies conflicting hard `nodeSelector`, `nodeAffinity`, or `topologySpreadConstraints`, the Pod can still stay Pending.
- Never set **`spec.nodeName`** directly on a Pod using a `WaitForFirstConsumer` PVC to "pin the node"; doing so bypasses the scheduler and can stall PVC binding. When targeting a node in labs, use **`nodeSelector`/`nodeAffinity`** so the scheduler remains active.
- Supported provisioning zones depend on the CSI driver, StorageClass, and `allowedTopologies`.

### 8.3. allowedTopologies does not move already-created disks

A StorageClass can restrict provisioning regions:

~~~yaml
allowedTopologies:
  - matchLabelExpressions:
      - key: topology.kubernetes.io/zone
        values:
          - zone-a
          - zone-b
~~~

This illustrates **provisioning configuration**, not a command to migrate data across zones. A PV already provisioned in `zone-a` does not automatically become a `zone-b` volume if you edit the StorageClass.

**To move a block volume to another zone**, you usually need snapshots/backups/restores, replication, or provider-supported storage migration. Distinguish that clearly from **moving a Pod**.

### 8.4. Three node-move scenarios

| Scenario | Possible outcome | Reason |
| --- | --- | --- |
| `node-a` → `node-b` **same zone**, disk supports node-to-node attach | Can detach, reattach/mount, and read existing data | Compatible topology; must still wait for detach |
| `node-a` (`zone-a`) → `node-c` (`zone-b`), **zonal block PV** | Can stay Pending due to PV `nodeAffinity` or fail attach | Volume is unavailable in `zone-b` |
| `node-a` → `node-b` anywhere with **RWX shared filesystem** | Can mount on both nodes per storage/network capabilities | Multiple nodes can access backend, though routing/permissions must match |

**Being in the same zone does not guarantee mounting will succeed.** Drivers can restrict instance types, network segments, attach counts, custom topology keys, or hit backend errors.

### 8.5. Local PersistentVolume

A **local PV** stores data on a drive inside `node-a` and normally holds `nodeAffinity` pointing to that node:

~~~yaml
spec:
  local:
    path: /mnt/disks/local-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - node-a
~~~

Even though the PVC says "persistent," if `node-a` is permanently lost, **a new Pod cannot pull data from `node-a`'s local drive over to `node-b`**. The scheduler honors `nodeAffinity`; the workload stays Pending until `node-a` returns or data is restored elsewhere.

Never delete the PV, recreate the path, or fake hostname labels expecting local disk contents to materialize on a new node.

### 8.6. topologySpreadConstraints/anti-affinity can conflict with PV

Suppose a Deployment enforces hard Pod spread across two zones, yet all Pods reference the same **RWO PVC attachable only in `zone-a`**:

~~~text
Scheduler:
  Topology spread demands new Pod in zone-b
  PV nodeAffinity allows only zone-a
  => No node satisfies all hard constraints simultaneously
~~~

The fix is not dropping PV `nodeAffinity` or forcing attachment. Re-evaluate whether data architecture supports cross-zone sharing, per-replica PVCs, storage types, and HA goals.

## 9. Pod rescheduling and data consistency

A Pod can be replaced due to:

- Node drain/maintenance.
- Node failure/`NotReady`.
- Deployment rollout or scale-down/up.
- StatefulSet reconciliation after Pod deletion.
- Scheduler placement changes when a new Pod spawns.
- Pod eviction from resource pressure.

**The scheduler never "live-migrates a running process" to another node.** A brand-new Pod is created and scheduled; the volume must be accessed again through the new node's attach/mount workflow.

### 9.1. Does data stay intact after Pod replacement?

If the new Pod mounts the **exact same PVC/PV** and the storage backend remains intact and consistent, previously written files remain accessible. Still verify:

1. Does the new Pod reference the **exact PVC name** in the same namespace?
2. Is the PVC still **Bound to the same PV**, or was it deleted/recreated as a blank volume?
3. Do the PV/backend still hold data, or did `reclaimPolicy` delete the backend when the PVC was deleted?
4. Were the files actually flushed/synced to storage?
5. Does the filesystem need journal recovery/`fsck`?
6. Does the application schema/version match the existing data?

A PVC is only a binding claim, **not a backup**.

### 9.2. SIGTERM, flush, and graceful shutdown

When a controller terminates a Pod normally, processes receive **SIGTERM** and get a grace period before being killed. A Java application should:

- Stop accepting new write requests or drop readiness per drain procedures.
- Complete or roll back active transactions.
- Flush buffers and close file streams and database connections.
- Stop background writer threads.
- Persist a clean checkpoint/state on storage where designed.
- Exit before the grace period expires.

~~~text
Pod Terminating
  -> app stops new writes
  -> flush/commit & close
  -> kubelet unmounts
  -> detach from old node
  -> attach/mount on new node
  -> new app validates/recovers data
~~~

This sequence is the operational ideal, though a **node crash** bypasses clean shutdown. Applications must handle crash recovery, and storage must provide appropriate durability semantics.

### 9.3. App-level locks and single-writer guarantees

A **LOCK** file written by an app is not a distributed fencing token; after a node failure, lock files can go stale. Database/JVM applications need explicit recovery strategies:

- With SQLite/embedded DBs on block volumes, enforce single-writer processes and compatible storage.
- With PostgreSQL/MySQL, use a supported operator/StatefulSet/replication architecture, not a two-replica Deployment mounting one RWO disk.
- If cross-zone HA is required, design replication/consensus/backups at the right layer; one zonal PVC cannot provide that alone.

### 9.4. Readiness after mount does not mean app recovery finished

Even after mounting succeeds, an application may need to:

- Replay journals.
- Validate schemas.
- Load indexes/checkpoints.
- Inspect transaction logs.
- Sync with peer replicas.
- Verify read/write permissions and free space.

**`readinessProbe` must reflect genuine serving readiness**, not merely that the container started or `/data` exists.

## 10. Deployment RollingUpdate and StatefulSet with PVCs

### 10.1. Shared RWO PVC during a Deployment RollingUpdate

Suppose:

~~~yaml
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

The Deployment can create the **new Pod before stopping the old Pod**, because `maxSurge=1`. When both Pods reference the **same RWO PVC**:

- A new Pod on a **different node** can hit Multi-Attach.
- A new Pod on the **same node** can mount RWO concurrently, letting both processes write to the same data directory and corrupt data.
- Rollouts can deadlock because the new Pod never becomes Ready, preventing the old Pod from terminating while attach cannot move.
- Raising timeouts will not resolve conflicting data ownership.

Design a **rollout strategy suited for a single writer** rather than assuming readiness or RWO blocks concurrent writers.

### 10.2. When does Recreate make sense?

For a singleton workload that must stop completely before a new Pod mounts/starts, **`Deployment.strategy.type: Recreate`** can suit better than `RollingUpdate`:

~~~yaml
spec:
  replicas: 1
  strategy:
    type: Recreate
~~~

When the Pod template changes, the controller stops old Pods before creating new ones under `Recreate`, reducing overlap across **Deployment template-update rollouts**. You must still plan for **node failures, forced Pod deletions, detach delays, and controller lifecycle edge cases**.

**`Recreate` does not provide zero downtime.** It prioritizes avoiding concurrent writers over uninterrupted traffic. For databases, consider operators/StatefulSets and proper replication.

### 10.3. StatefulSet and volumeClaimTemplates

StatefulSets assign stable Pod identities, normally attaching a dedicated PVC per ordinal:

~~~text
StatefulSet orders-db (replicas=3)
  orders-db-0 -> PVC data-orders-db-0 -> PV-0
  orders-db-1 -> PVC data-orders-db-1 -> PV-1
  orders-db-2 -> PVC data-orders-db-2 -> PV-2
~~~

When **`orders-db-1`** is recreated on another node, it continues referencing **`PVC data-orders-db-1`** per configured lifecycle/retention rules. One replica never accidentally grabs another replica's PVC.

However, a StatefulSet **does not replicate data across PVCs automatically**; the application or operator must handle replication, leader election, backups, and recovery.

### 10.4. VolumeClaim retention is a separate policy

PVCs created by StatefulSet `volumeClaimTemplates` follow retention semantics governed by policy and Kubernetes version; the standard default retains PVCs when Pods are deleted/recreated to preserve data.

Never assume scaling down or deleting a StatefulSet **always deletes PVCs**, or **always keeps PVCs** under every configuration. Check **`persistentVolumeClaimRetentionPolicy`** if used, alongside PVC/PV/`reclaimPolicy` lifecycles, before cleaning up.

### 10.5. Never share one PVC across all replicas without design

A 4-replica Deployment with one RWX PVC can be valid for shared files if the app handles concurrent writes. A 4-replica Deployment sharing one RWO PVC risks Multi-Attach or same-node concurrent writes. A StatefulSet with one PVC per ordinal is usually much cleaner for stateful replicas.

**Choose the controller and access mode based on data semantics, not just target replica counts.**

## 11. Lab: write data to a PVC, then recreate a replacement Pod

This lab uses two Pods **sequentially** (never concurrently), referencing the same **RWO** PVC:

~~~mermaid
flowchart LR
    W["Pod storage-writer"] --> PVC["PVC lab-data"]
    PVC --> PV["PV provisioned by StorageClass"]
    W --> FILE["Write /data/checkpoint.txt"]
    FILE --> DEL["Controlled deletion of writer Pod"]
    DEL --> R["Pod storage-reader using same PVC"]
    PV --> R
    R --> VERIFY["Read file contents back"]
~~~

This exercise demonstrates:

1. Data persists on the PVC backend, not merely in the container's ephemeral filesystem.
2. A new Pod can read the file when mounting the **exact same claim**, provided volume/driver/topology/permissions match.
3. The old and new Pods may run on different nodes, though **moving nodes** is not guaranteed solely by recreating a Pod.
4. `PVC Bound` and `Pod Running` are separate states; observe Events and mounts.
5. Keeping or deleting the PVC afterward is a **data decision**, not harmless cleanup.

### 11.1. Lab prerequisites

- **Test cluster and dedicated lab namespace.** Never use production StorageClasses or others' data volumes.
- A **platform-approved StorageClass** for dynamic PVCs supporting **`ReadWriteOnce`** and filesystem volumes, with **1Gi** test capacity.
- If using the default StorageClass, verify beforehand that the default is **approved for labs** and does not create high-cost or special-retention volumes.
- Account permissions to create a Namespace (if needed), PVCs, and Pods; read PVC, Pod Events, and PV metadata per RBAC.
- **`busybox:1.36`** image pullable, with a Ready/schedulable Linux node.
- Write only **non-sensitive test text**; never use credentials, tokens, or real databases.
- The lab does not force cross-node movement. Testing cross-node is a separate advanced step only when storage topology permits and a target node is verified.
- No permission required to modify PVs, VolumeAttachments, CSI controllers, Node taints, or cloud disk attachments.

**Safety:** the example uses `runAsUser=10001` and `fsGroup=20001` to avoid running as root. The StorageClass/CSI driver must support permissions allowing non-root processes to write to the mount. Otherwise the lab may hit `Permission denied`; investigate driver/`fsGroup` policies instead of `chmod 0777` in production.

### 11.2. Step 1 — Check context, StorageClass, and node topology

~~~bash
kubectl config current-context
kubectl get storageclasses.storage.k8s.io
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl auth can-i create namespaces
~~~

Confirm:

- Which StorageClass is approved for the lab?
- Is there a default StorageClass, or must `storageClassName` be explicit?
- Is the class `volumeBindingMode` **`Immediate`** or **`WaitForFirstConsumer`**?
- Does the provisioner/driver support RWO and `fsGroup` per workload needs?
- Which nodes/zones can attach volumes per provider documentation?

Inspect a specific StorageClass:

~~~bash
kubectl get storageclass <approved-storage-class-name> -o yaml
~~~

**Never pick an arbitrary StorageClass with unknown cost or reclaim behavior.** If no suitable StorageClass exists, study the YAML walkthrough without applying; never install a cluster-wide CSI driver yourself.

### 11.3. Step 2 — Create a dedicated namespace

~~~bash
kubectl create namespace storage-lab

kubectl auth can-i create persistentvolumeclaims -n storage-lab
kubectl auth can-i create pods -n storage-lab
kubectl auth can-i get events -n storage-lab
kubectl auth can-i get persistentvolumeclaims -n storage-lab
~~~

If **`storage-lab`** already contains others' resources, do not overwrite colliding names. If you cannot create namespaces, use your assigned lab namespace and update `metadata.namespace` and all `-n` flags consistently.

### 11.4. Step 3 — Save `pvc-lab.yaml`

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lab-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

**The manifest above omits `storageClassName`**, so it relies on the cluster's default StorageClass mechanism. **Apply as-is only if you confirmed the default StorageClass is approved for lab use and supports RWO.**

If there is no default or an approved class must be named explicitly, add under `spec`:

~~~yaml
storageClassName: approved-storage-class-name
~~~

and **replace `approved-storage-class-name` with the real class name**. That is a **`PVC.spec` snippet**, not a standalone file to apply.

Run:

~~~bash
kubectl apply --dry-run=server -f pvc-lab.yaml
kubectl apply -f pvc-lab.yaml
kubectl -n storage-lab get pvc lab-data -o wide
kubectl -n storage-lab describe pvc lab-data
~~~

**With `WaitForFirstConsumer`, the PVC may stay Pending until a Pod uses it.** That is not necessarily an error; the dynamic provisioner may wait for the scheduler to choose topology in the next step.

### 11.5. Step 4 — Save `writer.yaml`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-writer
  namespace: storage-lab
  labels:
    lab: pvc-move
    role: writer
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 30
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lab-data
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'marker=persisted-across-pods\nsource=storage-writer\n' > /data/checkpoint.txt
          echo 'Writer created checkpoint; contents are non-sensitive'
          while true; do sleep 30; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: false
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -r /data/checkpoint.txt
        periodSeconds: 5
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

The **`printf`** line creates only a test marker. It **overwrites `/data/checkpoint.txt` if the file already exists**, so run this only on the **brand-new `lab-data` PVC confirmed to hold no important data**. Never reuse this writer manifest against a production PVC.

**No ServiceAccount token** or API permissions are needed inside the container. The container receives the volume at `mountPath` **`/data`**, not a node `hostPath`.

### 11.6. Step 5 — Run writer and observe attach/mount

~~~bash
kubectl apply --dry-run=server -f writer.yaml
kubectl apply -f writer.yaml

kubectl -n storage-lab get pod storage-writer -o wide
kubectl -n storage-lab wait \
  --for=condition=Ready pod/storage-writer --timeout=180s

kubectl -n storage-lab logs pod/storage-writer --tail=20
kubectl -n storage-lab describe pod storage-writer
kubectl -n storage-lab get pvc lab-data -o wide
~~~

Record the node name and PV name:

~~~bash
kubectl -n storage-lab get pod storage-writer \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n storage-lab get pvc lab-data \
  -o jsonpath='{.spec.volumeName}{"\n"}'
~~~

If the driver requires attachment and you have read permission:

~~~bash
kubectl get volumeattachments.storage.k8s.io
~~~

`VolumeAttachment` **will not necessarily appear** for every driver. Never manually create a `VolumeAttachment` to "help kubelet" without understanding the controllers.

### 11.7. Step 6 — Verify the file on the PVC

~~~bash
kubectl -n storage-lab exec storage-writer -c writer -- \
  cat /data/checkpoint.txt

kubectl -n storage-lab exec storage-writer -c writer -- \
  df -h /data

kubectl -n storage-lab exec storage-writer -c writer -- \
  /bin/sh -c 'test -w /data && echo data-writable'
~~~

Expected:

~~~text
marker=persisted-across-pods
source=storage-writer
~~~

**`df -h`** shows filesystem details as seen inside the container; it does not prove storage provider replication or backups. To inspect mount details you can check `mount`/`/proc/mounts` if tools exist, without altering the filesystem from inside the container.

If writer hits **Permission denied**:

- Check Pod `securityContext` and CSI `fsGroup` policy.
- Confirm the PVC/PV mounted read-write and the filesystem supports the desired ownership.
- Ask the platform team to inspect the driver/backend.
- **Never run sweeping `chmod`/`chown` across production PVCs.**

### 11.8. Step 7 — Controlled deletion of writer

Once you have read the marker:

~~~bash
kubectl -n storage-lab delete pod storage-writer --wait=true

kubectl -n storage-lab wait \
  --for=delete pod/storage-writer --timeout=180s
~~~

This is a **standalone lab Pod**, not a Pod managed by a Deployment that keeps recreating it. **Never use `--force --grace-period=0`**; the goal is to let kubelet stop the container, unmount, and detach normally.

**Deleting the Pod API object does not guarantee every detach already finished the moment `wait` returns.** In a healthy cluster, controllers/CSI continue reconciling. If the new Pod waits to attach, inspect Events and allow normal reconciliation before intervening.

Confirm the PVC still exists:

~~~bash
kubectl -n storage-lab get pvc lab-data
~~~

The PVC is not automatically deleted just because the writer Pod was deleted.

### 11.9. Step 8 — Save `reader.yaml`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-reader
  namespace: storage-lab
  labels:
    lab: pvc-move
    role: reader
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lab-data
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          test -r /data/checkpoint.txt
          grep -q 'marker=persisted-across-pods' /data/checkpoint.txt
          echo 'Reader confirmed marker from prior Pod'
          while true; do sleep 30; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -r /data/checkpoint.txt
        periodSeconds: 5
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

Reader only reads **`/data`**. It does not need to modify files to prove data survived across two Pod lifetimes.

### 11.10. Step 9 — Run reader and verify data

~~~bash
kubectl apply --dry-run=server -f reader.yaml
kubectl apply -f reader.yaml

kubectl -n storage-lab get pod storage-reader -o wide
kubectl -n storage-lab wait \
  --for=condition=Ready pod/storage-reader --timeout=180s

kubectl -n storage-lab logs pod/storage-reader --tail=20
kubectl -n storage-lab exec storage-reader -c reader -- \
  cat /data/checkpoint.txt
~~~

Expected:

~~~text
marker=persisted-across-pods
source=storage-writer
~~~

Record the new node:

~~~bash
kubectl -n storage-lab get pod storage-reader \
  -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

If reader landed on the **same node as writer**, the lab still proved **persistence across Pod replacement**, though **not cross-node attachment**. If it landed on a different node, inspect PV `nodeAffinity` and the storage backend to see why movement succeeded.

If reader stays Pending/ContainerCreating, **do not delete and recreate the PVC**; doing so can destroy the data under test. Read Pod Events, PVC/PV, and attach status per the troubleshooting guide.

## 12. Optional lab: trying a different node without modifying infrastructure

Apply only when:

- **At least two Ready, schedulable Linux nodes** match the PV's topology.
- The storage provider/CSI driver **allows attaching the volume to the target node**.
- Writer was deleted cleanly and no other app uses the volume.
- This is **strictly a lab namespace/storage**; never test by cordoning/draining production nodes.
- **PV `nodeAffinity`** and StorageClass topology are confirmed.

### 12.1. Pick a target node based on evidence

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl -n storage-lab get pvc lab-data -o wide
kubectl get pv <pv-name> -o yaml
~~~

Suppose writer ran on **`node-a` `zone-a`**, and **`node-b` `zone-a`** is eligible. Create a new reader with an added **`nodeSelector`**:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/hostname: node-b
~~~

This is a **`Pod.spec` snippet**. Replace **`node-b`** with a real hostname label and add it to **`reader.yaml` before creating the new Pod**. If reader already exists, do not edit immutable fields on a scheduled Pod; delete only the lab reader after recording results and recreate it from the updated file.

**Never use `spec.nodeName` to bypass the scheduler**, especially with `WaitForFirstConsumer` and volume topology.

### 12.2. Outcomes to anticipate

| Outcome | Interpretation |
| --- | --- |
| Reader runs on `node-b`, marker intact | Driver/volume can shift attach/mount within that topology |
| Reader Pending, `volume node affinity conflict` Event | `node-b` violates PV topology |
| Reader ContainerCreating, Multi-Attach | Volume still attached on `node-a` or backend blocks concurrent attach |
| Reader `FailedMount` | Node/plugin/filesystem/permission issue |
| Reader Running yet marker missing | Wrong PVC/PV, data wasn't saved as expected, or wrong mount; investigate |
| Reader runs yet `Permission denied` | Insufficient filesystem/mount permissions |

**Do not simulate node failures by shutting down nodes, force-deleting Pods, deleting `VolumeAttachment` objects, or force-detaching disks in this practice.** Fault injection on storage requires controlled test plans and fencing managed by platform/storage teams.

### 12.3. Proving cross-node does not mean cross-zone

If `node-a` and `node-b` share `zone-a`, moving a volume between those two nodes **does not prove** the volume can attach in `zone-b`.

Similarly, an RWX network volume enabling multi-node access **does not prove** losing an entire zone spares the storage backend. Verify disaster recovery, replication, and failure domains at the actual storage layer.

## 13. Controlled cleanup and ReclaimPolicy

**Distinguish deleting Pods from deleting PVCs:**

~~~text
Delete Pod -> application stops using volume; PVC/PV usually remain.
Delete PVC -> PV enters reclaim workflow; backend data MAY be deleted.
~~~

### 13.1. Clean up lab Pods

~~~bash
kubectl -n storage-lab delete pod storage-reader --ignore-not-found --wait=true
kubectl -n storage-lab delete pod storage-writer --ignore-not-found --wait=true

kubectl -n storage-lab get pvc lab-data -o wide
~~~

The PVC remains because we intentionally **have not deleted lab data yet**.

### 13.2. Check PV reclaimPolicy before deleting PVC

~~~bash
kubectl -n storage-lab get pvc lab-data \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pv <pv-name> \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
~~~

Typical policies:

| Reclaim policy | When PVC is deleted | Operational risk |
| --- | --- | --- |
| **Delete** | Provisioner/controller may delete the storage backend resource | **Data loss** on managed disks |
| **Retain** | PV/backend are usually preserved for manual admin handling | Ongoing costs/storage and manual recovery/cleanup needed |
| Custom policy | Depends on driver/platform and configuration | Verify documentation and live behavior |

**Never assume a deleted `Delete` PVC leaves snapshots or backups behind.** Storage snapshots, backups, and replication are separate systems.

### 13.3. Delete the PVC only if accepting total loss of lab data

After confirming **`lab-data`** holds only the dummy marker and you are authorized to release volume/costs:

~~~bash
# Run ONLY on the lab PVC confirmed to hold no data worth keeping:
kubectl -n storage-lab delete pvc lab-data
~~~

Depending on `reclaimPolicy`, this **may delete the cloud disk or storage resource**. If unsure, **stop at step 13.1** and ask the storage owner to confirm. Never delete production PVCs/PVCs or wipe an entire namespace holding others' data.

Delete namespace **`storage-lab`** only if you created it yourself, checked its contents, and **handled PVC/PV data per policy**. Deleting a namespace triggers PVC deletion; never use namespace deletion as an "ask no questions" data wipe.

## 14. What the lab lets you observe vs. what it does NOT prove

| Successful observation | What is proven | What is **NOT** proven |
| --- | --- | --- |
| PVC Bound | A PV was matched/provisioned | Disk is attached/mounted on the right node |
| Writer Running and wrote marker | App can write to the mount path | Data is backed up or replicated |
| Reader read back marker | Data survived Pod replacement on the same PVC | Cross-zone failover works |
| Reader on different node from writer, same zone | Attach/mount shifted between two test nodes | Every node/provider supports this |
| CSI `VolumeAttachment` `attached=true` | Controller reported attach succeeded | Filesystem mount and app permissions are right |
| Pod Ready | `readinessProbe` currently passes | All transaction data is crash-safe |
| Filesystem `df` shows 1Gi | Filesystem/capacity is mounted | Quota suffices for all data or SLO is met |
| Clean writer deletion | Pod deleted per controlled workflow | Storage backend always detaches instantaneously |

Never extrapolate lab findings directly into production database endorsements. Evaluate **durability, filesystem semantics, consistency, backup/restore, and failure recovery** for each specific data class.

## 15. Diagnosing Pod Pending, FailedAttachVolume, and FailedMount

When a Pod using a PVC fails to start, first pinpoint **which stage is blocked**.

~~~mermaid
flowchart TD
    A["Pod not serving"] --> B{"Does Pod have spec.nodeName?"}
    B -->|No| S["FailedScheduling: CPU, taint, PV nodeAffinity, binding"]
    B -->|Yes| C{"PVC Bound?"}
    C -->|No| P["Provisioning/binding/StorageClass/capacity"]
    C -->|Yes| D{"Does driver require attach?"}
    D -->|Yes| E{"VolumeAttachment / backend attach succeeded?"}
    E -->|No| F["FailedAttachVolume / Multi-Attach"]
    E -->|Yes| G["Node stage/publish mount"]
    D -->|No| G
    G --> H{"Container sees mountPath?"}
    H -->|No| M["FailedMount, CSI node plugin, filesystem"]
    H -->|Yes| I{"App can read/write?"}
    I -->|No| J["UID/GID, fsGroup, RO mount, ENOSPC, I/O error"]
    I -->|Yes| K["Readiness, data, and business logic"]
~~~

This diagram shows **diagnostic order**, not a promise every Event names the exact CSI callback. Drivers can phrase errors differently in Pod Events or controller logs.

### 15.1. Step 1 — Inspect Pods and Events in the namespace

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Distinguish:

| Stage | Common signals | Layer to inspect |
| --- | --- | --- |
| **Scheduler hasn't assigned node** | Pending; **`FailedScheduling`**, `volume node affinity conflict` | Scheduler/PV topology |
| **PVC unbound** | PVC Pending; provisioner events | PVC, StorageClass, CSI provisioning |
| **Attach incomplete** | ContainerCreating; **`FailedAttachVolume`**, `Multi-Attach` | Attach/detach, external-attacher, backend |
| **Node mount incomplete** | ContainerCreating; **`FailedMount`**, `MountVolume.SetUp failed` | Kubelet, CSI node plugin, filesystem |
| **Mounted, app can't read/write** | Container Running then crashing/not Ready, `Permission denied`, `ENOSPC` | Process, filesystem permissions/capacity |
| **App running yet data wrong** | App 4xx/5xx, schema errors | PVC identity, DB recovery, schema/version |

**`FailedScheduling`** and **`FailedMount`** can occur at different points across a restart; read the chronological Event timeline rather than guessing root cause from the last line.

### 15.2. Step 2 — Check the actual claim and PV in use

~~~bash
kubectl -n production get pvc -o wide
kubectl -n production describe pvc <claim-name>
kubectl -n production get pvc <claim-name> \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pv <pv-name> -o yaml
kubectl get storageclass <storage-class-name> -o yaml
~~~

Fields to verify:

- PVC **`status.phase`**: Pending/Bound/Lost.
- PVC **`spec.accessModes`**, **`resources.requests.storage`**, **`storageClassName`**.
- PV **`spec.claimRef`**: matches the expected PVC UID/namespace/name?
- PV **`spec.csi.driver/volumeHandle`** if CSI; redact sensitive metadata when sharing output.
- PV **`spec.nodeAffinity`**: allows the new Pod's node/zone?
- PV **`spec.persistentVolumeReclaimPolicy`** and deletion/finalizer state.
- StorageClass **`provisioner`**, **`volumeBindingMode`**, **`allowedTopologies`**.
- PVC **Events**: missing class, quota, capacity, provisioner timeout, or waiting for first consumer.

**If a PVC is Bound to an unexpected PV, never delete the claim to "rebind."** Deletion can trigger reclamation and destroy data. Investigate the desired-state source and preservation plan first.

### 15.3. Step 3 — Inspect attachment if required by driver

~~~bash
kubectl get volumeattachments.storage.k8s.io
kubectl get volumeattachment <attachment-name> -o yaml
kubectl get csidriver <driver-name> -o yaml
~~~

`VolumeAttachment` is **cluster-scoped**; application teams may lack read access. Inspect:

- **`spec.attacher`**: required CSI driver.
- **`spec.nodeName`**: node the volume needs to attach to.
- **`spec.source.persistentVolumeName`**: associated PV, when populated.
- **`status.attached`**: whether controller reports attached.
- **`status.attachError/detachError`**: error details if any.
- **`deletionTimestamp/finalizers`**: whether object is cleaning up or blocked.

A PV may be handled by a driver **without needing a `VolumeAttachment`**. Inspect **`CSIDriver.spec.attachRequired`** and provider docs before assuming a missing object is an error.

**Never manually delete `VolumeAttachment` objects or finalizers as a retry shortcut.** Finalizers can protect data from unsafe detachment.

### 15.4. Step 4 — Compare Pod placement against PV topology

~~~bash
kubectl -n production get pod <pod-name> \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get node <node-name> -o yaml
~~~

Check:

- Which zone/region does the Pod's selected node belong to?
- Does PV `nodeAffinity` restrict to a different zone/host?
- Do Pod `nodeSelector`/required `nodeAffinity` or taints/tolerations narrow eligible nodes?
- Do `TopologySpreadConstraints` demand a zone impossible for the PV?
- Does the node still have attach slots under driver/provider limits?
- Is the driver's CSI node plugin registered and healthy on this node?

A cluster spanning two zones does not mean **a zonal PVC lets Pods run in both zones**.

### 15.5. Step 5 — When mount succeeds yet the app fails

Once the container is Running, verify with approved debug access:

~~~bash
kubectl -n production logs <pod-name> -c <container-name> --tail=100

kubectl -n production exec <pod-name> -c <container-name> -- \
  df -h /var/lib/app
~~~

Depending on image/debug policy:

~~~bash
kubectl -n production exec <pod-name> -c <container-name> -- \
  /bin/sh -c 'test -d /var/lib/app && echo mount-path-present'
~~~

**The directory existing does not prove it is the PVC filesystem**: the container image itself can contain that directory. Inspect Pod spec/Events, mount details via permitted tools, and test I/O on **lab data**, never writing ad-hoc test files into production databases.

Common app errors:

- **`Permission denied`:** `fsGroup`/`runAsUser`, ownership, SELinux/AppArmor, mount flags.
- **`Read-only file system`:** readOnly mount, or PV/filesystem remounted RO after I/O errors.
- **`No space left on device`:** filesystem full or inode quota exhausted.
- **`Input/output error`:** backend, storage network, or filesystem failure.
- **Filesystem corruption/recovery:** follow driver/OS runbooks; never run `fsck` blindly on a mounted volume.
- **`File not found`:** wrong `mountPath`/`subPath`, wrong PVC, or data never flushed durably.

### 15.6. Step 6 — When the fault lies in the CSI driver or storage backend

Application teams normally do not need permissions to modify CSI controllers. Escalate to the platform/storage team with:

- Namespace, Pod/UID, `nodeName`, timestamps.
- PVC name/UID, PV name, StorageClass/driver.
- `VolumeAttachment` name/status if applicable and shareable.
- Pod/PVC Events, attach/mount errors, start time.
- Node zone and PV `nodeAffinity`.
- Evidence of whether the old Pod is Running/Terminating or old node `NotReady`.
- Whether data is **single-writer** and at risk of concurrent I/O.
- Environment name, impact scope, and rollback needs.

The platform team can inspect CSI controller/attacher/node-plugin logs, backend attachment states, cloud API throttling, volume limits, and backend health. **Never post credentials, snapshots with real data, or sensitive `volumeHandle` values in public channels.**

## 16. Specific failures and how to interpret them

### 16.1. Multi-Attach during rollouts

~~~text
Warning  FailedAttachVolume
  Multi-Attach error for volume ... Volume is already used by pod(s) ...
~~~

Exact wording varies by Kubernetes version and driver. Check:

1. Do the new and old Pods share the **same PVC/PV**?
2. Is the old Pod still Running/Terminating and holding the volume?
3. Are both Pods on the same node or different nodes?
4. Does the StorageClass/driver limit to single-node attach?
5. Did Deployment RollingUpdate **`maxSurge`** create overlap?
6. Is another StatefulSet/Job/Pod accidentally claiming the same PVC?

Fix by **ensuring proper data ownership and clean detachment**, never by deleting random Pods or editing `accessMode` on a Bound PVC.

### 16.2. Volume node affinity conflict

~~~text
0/N nodes are available: volume node affinity conflict ...
~~~

This is normally a **scheduling constraint**, such as a PV limited to `zone-a` while nodes matching the Pod sit in `zone-b`.

Compare:

- `PV.spec.nodeAffinity`.
- Node topology labels.
- Pod `nodeSelector`/required `nodeAffinity` and topology spread.
- Taints/tolerations and resource requests.
- StorageClass `allowedTopologies` / `volumeBindingMode` at provision time.

**Never alter Node zone labels to spoof physical location.** If the volume must switch zones, plan an approved storage migration/restore.

### 16.3. Attach timeout or cloud API error

~~~text
Warning FailedAttachVolume
  AttachVolume.Attach failed for volume ...
~~~

Possible causes:

- Cloud/storage API timeout or throttling.
- CSI external-attacher unhealthy or lacking permissions.
- Disk still attached to the old node.
- Driver/provider attach limit reached on target node.
- Backend under maintenance or volume in error state.
- Incompatible node identity or topology.

Check authorized status and logs; rely on controller retry/backoff per architecture rather than manually invoking cloud attach or force-detach without a runbook and verified fencing.

### 16.4. FailedMount after attach succeeds

~~~text
Warning FailedMount
  MountVolume.SetUp failed for volume ...
~~~

Attach succeeding finishes only one step. Mounting can still fail due to:

- CSI node plugin down on the new node.
- Unsupported filesystem type or mount options.
- Filesystem requiring recovery or hitting I/O errors.
- Block device/path not ready per driver.
- Issues with kubelet-managed mount target/host paths.
- Interrupted storage networking.
- Staging/formatting rejected due to volume state.

**Never reformat a disk** to fix a mount error on a data-bearing PV. Formatting can wipe the filesystem containing data you need to recover.

### 16.5. Reader reads stale data

Causes include:

- Old app failed to flush/commit before shutting down.
- Another process/Pod is still actively writing.
- App relied on in-memory caches or un-synced files.
- New Pod mounted a **different PVC** due to namespace/`claimName` configuration.
- Storage backend has different consistency semantics than assumed.
- App state/DB transaction has not recovered yet.

Verify **PV identity and application-level durability** rather than blaming the scheduler simply because the Pod moved nodes.

## 17. Node maintenance and safe failover

When a node must be drained or replaced, the question isn't just whether another Pod spawns, but **whether the volume can move safely and how long it takes**.

### 17.1. Before maintenance

- Identify all Pods using PVCs/PVs on that node.
- Classify RWO/RWOP/RWX and block/local/network storage.
- Verify PV zone/topology and candidate destination nodes.
- Check capacity, attach slots, and CSI node plugins on target nodes.
- Review `PodDisruptionBudget`, StatefulSet/Deployment strategy, and leader election.
- Verify restorable backups/snapshots and designated owners.
- Verify app graceful shutdown, SIGTERM handling, and crash recovery.
- Determine **fencing** requirements if a node could lose connectivity while still writing to disk.
- Estimate downtime cost, attach/detach delays, and app SLOs.

### 17.2. During approved drains

`kubectl drain` triggers voluntary evictions honoring PDBs and controllers, yet this lesson **does not ask you to drain real nodes**. For stateful workloads, draining requires a platform runbook ensuring apps stop cleanly and storage detaches.

**Never run `kubectl drain` on shared/production nodes to practice attach behavior.** Without a dedicated fault-injection environment, analyze manifests and Events from the lab instead.

### 17.3. Node suddenly loses connectivity

A dangerous situation:

~~~text
node-a: stops heartbeating to control plane
Old Pod: API shows Unknown/Terminating or already replaced
Storage: still reports volume attached to node-a
Old process: may still be running or state is unknown
New Pod on node-b: requests the same volume
~~~

This requires **confirming the old node actually ceased writing**. Storage/platform teams may need fencing or provider-supported node-loss procedures before allowing attachment on the new node.

Force-detaching while the old node can still write risks **split-brain/dual writers** and data corruption. Never solve this merely by changing PVC mode or deleting `VolumeAttachment` finalizers.

### 17.4. PDB does not guarantee volume attachment

**`PodDisruptionBudget`** governs certain voluntary disruptions within Kubernetes; it cannot make a cloud disk multi-zone or eliminate detach latency.

A PDB can block a drain if availability budgets would be breached. Yet on an abrupt node death, a PDB cannot guarantee data survives or the volume attaches instantaneously elsewhere.

### 17.5. Real HA design

If an application must stay online through node or zone loss, design:

- Multiple replicas **syncing data at the application or storage layer**.
- Placement spanning failure domains.
- Leader election/consensus and fencing for single-writer data.
- Network endpoints/Service routing exclusively to Ready backends.
- Provider-supported, tested storage replication/failover.
- Defined backup/restore and RPO/RTO targets.

A single Pod using a zonal RWO PVC can recover after node replacement within the same zone, yet **cannot satisfy cross-zone HA on its own**.

## 18. Mount permissions, filesystems, and raw block volumes

### 18.1. fsGroup and ownership

Example:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
~~~

Drivers/filesystems may support updating ownership/permissions via `fsGroup` or delegating to the CSI driver; **not every volume automatically grants write access to UID 10001**. Large volumes can incur significant mount delays if kubelet recursively changes ownership.

Options like **`fsGroupChangePolicy`** and CSI **`VOLUME_MOUNT_GROUP`** affect how permissions are applied depending on platform/driver. Confirm CSI driver support and data procedures before changing permissions.

### 18.2. mountPath, subPath, and mount collisions

A Pod:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app
~~~

exposes the volume filesystem at **`/var/lib/app`** inside the container. If the container image already holds files at that path, the mount **masks** the underlying image files, which can make the app think files disappeared.

**Never mount volumes over directories holding critical image binaries/configs** without verifying how the app uses the path.

With **`subPath`**, only a specific subdirectory/file of the volume is mounted into the container path. It does not change attach constraints, and mis-specifying paths can cause permission or file-not-found errors. On shared RWX volumes, `subPath` does not replace coordination among writers.

### 18.3. Filesystem volumes vs. raw block volumes

Most labs use **`Filesystem` `volumeMode`**, presenting a directory via `volumeMounts`.

A PVC can instead specify:

~~~yaml
spec:
  volumeMode: Block
~~~

For raw block, the Pod uses **`volumeDevices`** and `devicePath`, not regular directory `mountPath`:

~~~yaml
containers:
  - name: app
    volumeDevices:
      - name: raw-data
        devicePath: /dev/xvdata
volumes:
  - name: raw-data
    persistentVolumeClaim:
      claimName: raw-block-claim
~~~

This snippet illustrates field structure only. **Never run filesystem tools like `mkfs` or `dd` against raw block devices** without storage owner approval; they can destroy data. Access modes and topology still apply to raw block.

### 18.4. Filesystem and mount options can cause distinct failures

Factors to verify:

- Filesystem type (`ext4`/`xfs`/other) supported by CSI driver and backend.
- Read-only mounts, mount options, and permissions.
- Filesystem crash-recovery state.
- Used space/inodes, not just initial requested capacity.
- Volume expansion and filesystem resize behavior.
- Storage network characteristics (NFS latency, multipath, node plugin health).
- SELinux/AppArmor/security contexts and container runtime.

**When real data is present, never format or repair filesystems directly on an attached/mounted volume** without a clear recovery plan and ownership.

## 19. Expansion, autoscaling, and storage limits

A Pod recreated on a new node can mount cleanly yet still fail writes because the **filesystem is full**. Moving nodes cannot fix capacity exhaustion.

### 19.1. PVC request size vs. real capacity

A PVC with:

~~~yaml
resources:
  requests:
    storage: 1Gi
~~~

does not mean the app **always has 1Gi free**. Used space, filesystem metadata, overhead, backend quotas, inode limits, and capacity-reporting semantics differ.

On a lab Pod or authorized environment:

~~~bash
kubectl -n storage-lab get pvc lab-data -o yaml
kubectl -n storage-lab exec storage-reader -c reader -- df -h /data
~~~

Compare **`PVC.status.capacity`**, real filesystem space, and backend storage metrics. When I/O fails with **`ENOSPC`**, raising CPU requests or shifting Pods to another node will not grow the volume.

### 19.2. Volume expansion

If the StorageClass/CSI driver supports **`allowVolumeExpansion`** and RBAC permits, you can expand PVC requested size per procedure.

However:

- Not every StorageClass supports resizing.
- Backends can enforce size, quota, or zone capacity caps.
- Filesystems may need a separate resize step or mount/restart per driver/version.
- Resizing can enter intermediate states with dedicated Events/errors.
- **Never use resizing as a cure for filesystem corruption.**
- Shrinking PVCs is normally unsupported similarly; never test shrinking on real data.

Before resizing in production, check snapshots/backups, quotas, billing, and CSI driver behavior. This lab **does not perform resizing**.

### 19.3. Node attach limits

Even when a node has free CPU/memory, the CSI driver or cloud provider may cap **how many volumes can attach simultaneously**. The scheduler considers volume limits reported by drivers/providers; during topology changes or stale updates, attach failures from hitting real limits can still surface.

If a Pod hits Pending/`FailedAttach` on a disk-heavy node, check:

- Attached volume count vs. provider/instance-type limit.
- CSI driver volume limits reported by scheduler/nodes.
- Multi-Attach or stale attachments from old Pods.
- Eligibility of another node **within valid topology**.

**HPA scaling replicas does not add attach slots.** Cluster Autoscaler may add nodes when configured, yet cannot invent a new zone for an already-bound PVC.

### 19.4. Scaling stateful workloads isn't just adding Pods

A 3-replica StatefulSet with three dedicated PVCs can require three new PVs and matching node capacity if scaled to five:

- `PVC-3` and `PVC-4` must provision cleanly.
- The storage backend must have sufficient quota/capacity.
- The scheduler needs nodes matching each PVC's topology.
- CSI provisioner, attacher, and node plugins must be healthy.
- The application must join new replicas into replication/consensus or shard membership.

**PV provisioning succeeding does not mean a stateful replica is data-synced and ready to serve.**

## 20. Backups, snapshots, and disaster recovery

### 20.1. VolumeAttachment does not protect against data loss

Attachment/mounting is an access mechanism, not a backup mechanism.

A PVC can remain Bound and mounted even when:

- A user deletes files.
- The app writes corrupted data.
- A database schema migration fails without rollback.
- Ransomware or a rogue process erases data.
- The storage backend suffers logical failure or loses an entire zone.
- Recent uncommitted data was lost during a node crash.

**Never define RPO/RTO targets based on `PVC Bound` or `ReadWriteOnce`.**

### 20.2. Snapshots are not complete backups on their own

**`VolumeSnapshot`** is an add-on API/CRD in the CSI snapshot ecosystem when installed and supported. It captures volume snapshots per backend semantics.

However:

- Not every CSI driver supports snapshots.
- Snapshots are not **`application-consistent`** by default for actively writing databases.
- Snapshots sitting in the same failure domain/storage account may not meet disaster recovery needs.
- Verify restorability, retention, encryption, access controls, and costs.
- For point-in-time recovery, coordinate DB WAL/backups/transaction logs separately.

Never assume a **created `VolumeSnapshot`** guarantees a tested, successful restore.

### 20.3. RPO, RTO, and failover

| Metric | Question | How does storage attach relate? |
| --- | --- | --- |
| **RPO** | Maximum acceptable data loss? | Depends on durability, replication, backups, flushing |
| **RTO** | How fast must service recover? | Includes failure detection, rescheduling, detach/attach, mount, app recovery |
| **Availability** | Does service survive node/zone loss? | Depends on volume topology and replica architecture |
| **Consistency** | Is data valid after crash/concurrent writers? | Depends on application, filesystem, fencing |
| **Recoverability** | Can you recover from logical corruption/accidental deletes? | Depends on backups/restores, not PV lifecycle alone |

If your RTO target is a few seconds while detaching/attaching a cloud block volume takes minutes, design replication/failover instead of just tweaking Deployment restarts.

### 20.4. Restores may require a new PVC

Restoring from a backup/snapshot often creates a **new volume/PV/PVC**. The application must switch **`claimName` or StatefulSet data bindings** via a planned procedure rather than overwriting the old PVC blindly without data/downtime analysis.

Never delete the old PVC until verifying the restored volume holds valid data, the app reads it cleanly, and the rollback window is settled.

## 21. Operational checklist when Pods using PVCs move nodes

### Before deployment

- [ ] Does the workload truly need a persistent volume, or just `emptyDir`/ephemeral cache?
- [ ] Are PVC name, namespace, StorageClass, and `accessModes` right?
- [ ] Does the volume use **Filesystem** or **Block**, and does the Pod use `volumeMounts`/`volumeDevices` to match?
- [ ] Do the backend/CSI driver support the desired access mode, topology, and attach behavior?
- [ ] Does the StorageClass use **Immediate** or **WaitForFirstConsumer** fitting scheduling needs?
- [ ] Do PV `nodeAffinity`/`allowedTopologies` constrain zones or nodes?
- [ ] Is it clear whether the driver needs **`VolumeAttachment`** or sets `attachRequired=false`?
- [ ] Are cloud attach slots, storage capacity, and node resources sufficient?
- [ ] Does `mountPath` avoid masking image files, and do UID/GID permissions match?
- [ ] Is a tested backup/restore plan ready before placing critical data on the volume?

### Before rolling updates or node maintenance

- [ ] Confirmed whether volume is single-writer/RWO/RWOP or RWX?
- [ ] Verified no **two concurrent writers** share one data directory?
- [ ] Does Deployment strategy (`Recreate`/`RollingUpdate`) or StatefulSet fit the data characteristics?
- [ ] Are `PodDisruptionBudget`, readiness, `preStop`, SIGTERM, and graceful shutdown configured properly?
- [ ] Do candidate nodes exist **in compatible PV topology** with free attach slots?
- [ ] Is there a plan if the new Pod stays Pending due to PV `nodeAffinity` conflict?
- [ ] Evaluated detach delays, node failures, fencing, and split-brain risks?
- [ ] Avoided defaulting to force-deleting Pods or deleting `VolumeAttachment`/finalizers?
- [ ] Defined RTO/RPO and needed storage replication/backups?
- [ ] Prepared runbooks and approval contacts if backend storage becomes unreachable?

### During and after the Pod moves nodes

- [ ] Is the PVC still Bound to the **exact same PV**, not accidentally provisioned a fresh empty volume?
- [ ] Does the new Pod's `spec.nodeName` satisfy PV topology?
- [ ] If CSI requires attach, do `VolumeAttachment`/driver report attach succeeded?
- [ ] Did node stage/publish/mount complete without `FailedMount`?
- [ ] Does the container see the real mounted volume rather than an empty directory baked into the image?
- [ ] Does the app read/write per access mode, mount flags, and UID/GID?
- [ ] Did application data pass crash recovery and schema validation?
- [ ] Did ready endpoints and service traffic shift only after app readiness?
- [ ] Are old writers and stale attachments completely cleared?
- [ ] Are storage metrics, I/O latency, disk usage, and error rates stable?
- [ ] Recorded an audit trail of Pod node change, PV/`VolumeAttachment`, and recovery duration?

### Cleanup and retention

- [ ] Avoided confusing **deleting a Pod** with **deleting a PVC/PV**?
- [ ] Checked `persistentVolumeReclaimPolicy` (**`Delete`/`Retain`**) and consequences?
- [ ] Avoided deleting PVCs holding real data just to unstick a Pod?
- [ ] Avoided deleting `VolumeAttachment`/finalizers or formatting disks without confirming fencing/backups?
- [ ] Reviewed StatefulSet `volumeClaim` retention?
- [ ] Tested restores and assigned ownership for retained data after workload deletion?

## 22. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "PVC Bound means volume mounted cleanly" | Binding, attach, mount, and app I/O are separate stages |
| "Moving a Pod automatically brings the physical disk along" | Depends on CSI driver, backend, topology, and detach/attach |
| "Every PVC must have a VolumeAttachment object" | Not all drivers require controller attach |
| "VolumeAttachment attached=true means the Java app can read" | Node mount, file permissions, and app readiness still remain |
| "RWO allows only one Pod" | RWO limits by node; multiple Pods on the same node can share |
| "RWOP works on every driver" | Requires CSI/version/driver support |
| "RWX automatically creates transaction locks" | RWX does not replace concurrency control |
| "Changing accessMode from RWO to RWX makes a disk shared" | Backend/PV must support it; proper migration is required |
| "Same zone guarantees attach succeeds" | Quotas, backend limits, networking, and driver health still matter |
| "Cross-zone? Just edit PV nodeAffinity" | Labels do not move physical data |
| "WaitForFirstConsumer automatically migrates PVs when Pods move" | Helps initial topology choice; never moves an already-Bound volume |
| "Local PV is storage that moves between nodes" | Local data is tied to its physical node |
| "`maxSurge=1` is always safe for a 1-replica RWO Deployment" | Can create dual writers or Multi-Attach |
| "`Recreate` guarantees zero downtime and skips fencing" | Causes downtime; node failures still carry risk |
| "StatefulSet automatically replicates data across PVCs" | Each ordinal gets its own PVC; app/operator handles replication |
| "Deleting a Pod automatically deletes the PVC" | PVCs usually live independently of Pods |
| "Deleting a PVC only deletes a Kubernetes object" | `ReclaimPolicy: Delete` can delete the backend volume/data |
| "Force-deleting a Pod confirms the old process stopped" | API object vanishes while the old node can still perform I/O |
| "Deleting VolumeAttachment finalizers safely fixes attach" | Can bypass safety protections and corrupt data |
| "Multi-Attach error proves CSI is broken" | May be protecting single-writer data integrity |
| "Filesystem mount succeeded means data is consistent" | Requires app recovery, flushing, and transaction semantics |
| "App sees `/data`, so it must be the PVC" | Directory could be baked in the image; verify mounts |
| "Increasing CPU fixes `No space left on device`" | Storage capacity/inodes are separate limits |
| "VolumeSnapshot is always an application-consistent backup" | Needs driver support, quiescing, and restore tests |
| "PDB guarantees disks are ready on another node" | PDB only governs certain voluntary disruptions |
| "HPA adding Pods makes CSI provision more storage for the claim" | Claim binding, capacity, and attach limits still apply |
| "Removing zone labels lets volumes span zones" | Does not alter real backend reachability |
| "Mounting RWO `readOnly` switches the PVC to ROX" | Mount flags and access modes are different layers |
| "Pod Ready means the DB finished crash recovery" | Readiness probes must actually validate the app |
| "Recreating a PVC with the same name always attaches the old volume" | PVC UID/binding/backend can change, risking a blank volume |

## 23. Self-check questions

1. Distinguish **`PVC Bound`**, **`VolumeAttachment attached`**, **`NodePublish`/mount**, and **application I/O**.
2. Why can a Pod in `ContainerCreating` coexist with a `Bound` PVC?
3. What does CSI `external-provisioner` do compared to `external-attacher`?
4. Which steps do the attach/detach controller and kubelet each handle?
5. How do **`ControllerPublishVolume`**, **`NodeStageVolume`**, and **`NodePublishVolume`** differ?
6. Why can a CSI volume work cleanly without any `VolumeAttachment`?
7. Does **`ReadWriteOnce`** restrict per node or per Pod? Why does this matter during `RollingUpdate`?
8. What need does **`ReadWriteOncePod`** address, and what support conditions apply?
9. Does **`ReadWriteMany`** automatically synchronize concurrent writes between two JVMs?
10. When `mountPath` sets `readOnly: true`, does `PVC.accessModes` change to ROX?
11. Why can an RWO disk attached to `node-a` hit Multi-Attach when a new Pod lands on `node-b`?
12. How can a Multi-Attach error actually be protecting data?
13. Why doesn't force-deleting a Pod guarantee the old node stopped writing?
14. Why is **fencing** critical when an old node is `NotReady` yet storage still reports an attachment?
15. How do `volumeBindingMode` **`Immediate`** and **`WaitForFirstConsumer`** differ in topology selection timing?
16. Why shouldn't you set **`spec.nodeName`** to pin a node for a `WaitForFirstConsumer` PVC?
17. How does zonal PV `nodeAffinity` constrain Pod scheduling?
18. Does moving a Pod between two nodes in the same zone prove the disk works cross-zone?
19. Can a **local PV** automatically move its data to another node?
20. When `topologySpreadConstraints` demands `zone-b` while the PVC allows only `zone-a`, how does the scheduler respond?
21. Why can a Deployment with `replicas=1` and `maxSurge=1` still create two writers?
22. When does Deployment `Recreate` suit a single-writer app better than `RollingUpdate`?
23. How does StatefulSet `volumeClaimTemplates` preserve PVC identity per ordinal?
24. Does a StatefulSet automatically turn three PVCs into a replicated database?
25. In the lab, why must you delete writer before creating reader?
26. If reader reads back the checkpoint on the same node, what did the lab prove and what did it not prove?
27. If reader landed on a different node and still read the marker, which storage conditions held true in that test?
28. Why must **`PVC reclaimPolicy Delete`** be checked before cleanup?
29. When encountering **`volume node affinity conflict`**, which fields must be compared?
30. If `VolumeAttachment` shows `attached=true` yet the Pod hits `FailedMount`, which layer should you investigate?
31. Why isn't a filesystem permission error necessarily a PVC binding error?
32. When a volume hits **`No space left on device`**, how do you inspect filesystem usage and expansion support?
33. Why doesn't `fsGroup` guarantee every CSI volume automatically becomes writable by a non-root user?
34. With `volumeMode: Block`, does the Pod use `volumeMounts` or `volumeDevices`?
35. Why must you never format a data-bearing PV just to fix a mount error?
36. How do snapshots differ from application-consistent backups and restore tests?
37. How do RPO and RTO relate to detach/attach latency and data replication?
38. When a node loses connectivity, why must you prevent two instances from writing to the same volume?
39. Why does a Java app need graceful shutdown, flushing, and crash recovery when switching nodes?
40. Does HPA adding replicas eliminate node attach limits or PV zone constraints?
41. If the old Pod was deleted yet the new Pod stays waiting to attach, what evidence should you collect before escalating to the storage team?
42. When migrating from zonal disks to multi-zone storage, what data/backup/restore steps must be designed instead of merely editing YAML?

**Key Takeaways:** **`PVC Bound`, node volume attachment, node stage/mount, and application read/write are distinct stages** in Kubernetes persistent storage lifecycles. When a Pod is recreated on another node, continued access to data depends on the **CSI driver, access mode, PV topology, detaching from the old node, attaching/mounting on the new node, and application consistency**. **RWO does not mean a single Pod**, **RWX does not replace application locking**, and a zonal/local PV does not automatically move data across failure domains. Troubleshoot in order: **Events → PVC/PV → Pod node/topology → `VolumeAttachment` (if used) → mount/permissions → application recovery**; never delete PVCs, force-detach, or strip finalizers to clear errors without data-protection procedures. For production, align **graceful shutdown, fencing, backup/restore, capacity, observability, and desired state**.
