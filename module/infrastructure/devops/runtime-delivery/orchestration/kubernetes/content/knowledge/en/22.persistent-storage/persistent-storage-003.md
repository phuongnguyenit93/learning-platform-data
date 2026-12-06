# Access Modes ReadWriteOnce, ReadOnlyMany, ReadWriteMany, and ReadWriteOncePod

> **Chapter:** Persistent Storage  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Scope:** Meaning of PersistentVolume/PersistentVolumeClaim access modes, node vs. Pod limits, CSI/storage backend capabilities, volume attach/mount, choosing modes for stateful workloads, safe practice, and troubleshooting.

In Kubernetes, **Pods have shorter lifespans than business data**: Pods are replaced when a Deployment updates, a node fails, the scheduler moves workloads, or a StatefulSet recreates a member. To keep data alive after a Pod terminates, applications typically use a **PersistentVolumeClaim (PVC)** to request storage, and the system binds that request to a **PersistentVolume (PV)** through storage provisioning mechanisms such as CSI drivers or pre-managed PVs.

However, two questions must be kept separate:

1. **Where does the data live and how long is it kept?** Determined by volume type, StorageClass, reclaim/retention policies, backups, and the storage backend.
2. **How many nodes or Pods can mount the volume, read, or write?** This is governed by **access modes** together with the actual capabilities of the driver/storage backend.

Kubernetes defines four access mode names to understand:

- `ReadWriteOnce` (**RWO**): a volume can be mounted **read-write by a single node at a time**. **Multiple Pods on that same node can still share the RWO volume.**
- `ReadOnlyMany` (**ROX**): a volume can be mounted **read-only by many nodes**.
- `ReadWriteMany` (**RWX**): a volume can be mounted **read-write by many nodes**.
- `ReadWriteOncePod` (**RWOP**): a volume can only be mounted by **one Pod** across the entire cluster at a time, subject to CSI and component/version support.

**Key takeaway:** `ReadWriteOnce` **does not mean** "a single Pod." If you need to prevent two Pods from sharing a PVC across multiple nodes or even on the **same node**, evaluate `ReadWriteOncePod`, CSI support, along with application leader election/locking and data safety design.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `PV`, `PVC`, `StorageClass`, `CSI driver`, and `volumeMount`, and specify the right access mode at the request layer.
2. Read the RWO/ROX/RWX/RWOP matrix and explain how **node scope** differs from **Pod scope**.
3. Explain why access mode is a **binding/mounting constraint** and does not replace file locking, transactions, authorization, or backups.
4. Compare ROX with `volumeMounts[].readOnly: true`, and understand why RWX does not guarantee concurrent write consistency.
5. Write PVC requests with the proper access mode and Pods/Deployments/StatefulSets consuming bound PVCs.
6. Identify CSI requirements and limitations of RWOP; understand its effects on rolling updates, multi-attach, scheduling, and Pod termination.
7. Choose access modes by scenario: single database writer, shared read-only content, uploads written by multiple replicas, batch/jobs, or StatefulSets with one PVC per replica.
8. Inspect StorageClass, PVC/PV, `VolumeAttachment`, Pod Events, node/zone affinity, and `Multi-Attach` messages.
9. Practice RWO in a lab namespace, safely test two Pods on the same node, and optionally explore RWOP where supported by the cluster/driver.
10. Apply a checklist to prevent data loss, avoid accidental PVC/PV deletion, and safely handle Pods stuck attaching volumes.

## 1. Diagram of PV, PVC, StorageClass, and Pod roles

### 1.1. From capacity request to container filesystem

~~~mermaid
flowchart TD
    P["Pod: volumes[].persistentVolumeClaim"] --> PVC["PVC\nstorage: 1Gi\naccessModes: RWO"]
    PVC --> SC["StorageClass\nprovisioner / binding mode"]
    SC --> CSI["CSI driver / external provisioner"]
    CSI --> VOL["Storage backend\nblock disk / shared filesystem"]
    VOL --> PV["PersistentVolume\ncapacity, accessModes, node affinity"]
    PV --> PVC
    PVC --> M["Mount into container\nvolumeMount.mountPath"]
~~~

In the standard model:

1. Administrators provide a **StorageClass** or static PVs, determining how storage is created/bound.
2. Workloads declare a **PVC** requesting capacity, `accessModes`, `volumeMode`, and StorageClass.
3. The provisioner controller may create a **PV** and corresponding backend volume (dynamic provisioning), or the PVC binds to an existing PV.
4. The Pod declares a reference to the PVC; the scheduler and CSI/kubelet orchestrate attach/mount onto the node and into the container.
5. The application reads/writes via `mountPath`.

**Do not infer from PV/PVC that data is backed up.** Access mode describes access capability, not a guarantee of durability, backup, or consistency.

### 1.2. Which resources are namespaced?

| Resource | Kubernetes Scope | Purpose |
| --- | --- | --- |
| `PersistentVolume` | **Cluster-scoped** | Represents a backend volume, capacity, access modes, reclaim policy, node affinity |
| `PersistentVolumeClaim` | **Namespaced** | Workload requests a volume and binds to a PV |
| `StorageClass` | **Cluster-scoped** | Specifies provisioner, storage parameters, volumeBindingMode, reclaimPolicy |
| `CSIDriver` | **Cluster-scoped** | Metadata on CSI driver capabilities/characteristics |
| `VolumeAttachment` | **Cluster-scoped** | Tracks volume attachment to a node for attachable volumes |
| `Pod`, `Deployment`, `StatefulSet` | **Namespaced** | References a PVC in the same namespace via the standard Pod volume model |

A Pod in namespace `orders` can normally only reference a PVC `name` in that same `orders` namespace. Standard API specs do not provide an arbitrary `persistentVolumeClaim.namespace` field to mount cross-namespace PVCs.

### 1.3. Core fields of a PVC

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  # Specify an approved StorageClass name if known:
  # storageClassName: lab-csi
~~~

**Notes:**

- `accessModes` on a PVC describes how you request the volume to be used.
- `resources.requests.storage` is the requested capacity, **not an automatic quota across every filesystem** with identical semantics.
- If `storageClassName` is omitted, dynamic provisioning may apply the **default StorageClass** per cluster policy; do not assume a cluster has a default.
- If you want **no StorageClass** in order to bind static PVs, `storageClassName: ""` differs from omitting the field. Do not apply it randomly to fix a Pending PVC.
- `volumeMode` defaults to `Filesystem` if omitted; `Block` for raw block devices is a separate case requiring safe handling for real needs.

### 1.4. How does a Pod reference a PVC?

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app
  namespace: storage-lab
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
        claimName: app-data
~~~

`volumes[].persistentVolumeClaim.claimName` is the PVC name, not the PV name, StorageClass, or CSI volume handle. The Pod does not directly dictate how the backend volume is provisioned.

**This example only illustrates syntax**; it lacks resource requests, security context, namespace ownership, and lab cleanup, so do not use it verbatim in production.

## 2. Table of four access modes: node limits vs. Pod limits

### 2.1. Primary comparison table

| Mode | Full Name | Allowed mount scope/type | Multiple Pods on **same node**? | Multiple **nodes** simultaneously? | Common use case |
| --- | --- | --- | --- | --- | --- |
| **RWO** | `ReadWriteOnce` | Read-write on **one node** at a time | **Possible**, not inherently Pod-exclusive | Not in standard RWO read-write mode | Single-node app disk, StatefulSet PVCs |
| **ROX** | `ReadOnlyMany` | Read-only from **many nodes** | Can read concurrently | Yes, read-only only | Reference datasets, published static read-only content |
| **RWX** | `ReadWriteMany` | Read-write from **many nodes** | Possible | Yes | Shared filesystem for multiple replicas/workers |
| **RWOP** | `ReadWriteOncePod` | One **Pod** using the volume cluster-wide | **Blocks a second Pod** on the same PVC, even on the same node | Not concurrently by two Pods | Workloads requiring strictly one Pod to mount the PVC |

**The table describes API semantics and requested capabilities.** A specific volume only works if **both the storage backend and CSI/driver support that mode**. Kubernetes does not turn a cloud block disk into a shared NFS share merely by changing YAML to RWX.

### 2.2. Using "Once" accurately

In `ReadWriteOnce`, "Once" refers to the **number of nodes that can mount read-write**, **not the number of Pods**. One node can run two Pods referencing the same RWO PVC. If the driver/backend allows, both Pods can write simultaneously and cause races or corruption.

In `ReadWriteOncePod`, "OncePod" refers to **a single Pod** using the volume at a time in the cluster; this mode closely matches "only one Pod may mount the PVC."

### 2.3. ROX and RWX differ in write access

`ReadOnlyMany` does not mean "many Pods, though one Pod can still write." It represents the ability to mount the volume **read-only across multiple nodes**.

`ReadWriteMany` allows multiple nodes to mount **read-write**. That is an **access capability**, not a data synchronization mechanism: if two processes modify the same file, you still need locking, transactions, or application-level coordination.

### 2.4. Visual comparison of the four cases

~~~text
RWO:
  Node A: Pod 1 ─┐
                 ├── PVC RWO / volume (can be shared on Node A)
          Pod 2 ─┘
  Node B: Pod 3 ─X── cannot RW-mount the same volume on another node

ROX:
  Node A: Pod A (read-only) ─┐
                            ├── PVC ROX
  Node B: Pod B (read-only) ─┘

RWX:
  Node A: Pod A (read-write) ─┐
                             ├── PVC RWX (shared storage)
  Node B: Pod B (read-write) ─┘

RWOP:
  Node A: Pod A ─────────────── PVC RWOP
  Node A: Pod B ─X             (second Pod cannot use it)
  Node B: Pod C ─X             (another node cannot either)
~~~

The `X` arrows in the diagram show the **intended access limit of the mode**; exact reactions by the scheduler, attach/mount controller, and driver vary. Do not rely on the diagram instead of testing your actual CSI driver.

## 3. How AccessModes work during PVC/PV binding and mounting

### 3.1. PVC requests; PV or provisioner must satisfy

PVC:

~~~yaml
spec:
  accessModes: [ReadWriteMany]
  resources:
    requests:
      storage: 20Gi
~~~

Requests a volume supporting RWX. If the default StorageClass only provisions RWO disks, the PVC may stay **Pending** or provisioning will fail. **Do not change the mode to RWO just to make the PVC Bound** if the application genuinely requires multi-node writes.

With static PVs, the PV must satisfy capacity, access modes, volumeMode, StorageClass, selector/claimRef, and other binding rules. A PV advertising multiple supported modes does not mean a Pod can arbitrarily switch the mode of a Bound PVC without migration.

### 3.2. PV supported access modes vs. PVC requested access modes

Illustrative static PV example (**for reading, do not apply directly**):

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: shared-volume-sample
spec:
  capacity:
    storage: 20Gi
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  volumeMode: Filesystem
  # Missing real backend volume configuration (CSI/nfs/...):
  # This is not a complete valid PV for kubectl apply.
~~~

PVC request:

~~~yaml
spec:
  accessModes:
    - ReadWriteMany
~~~

Kubernetes must find a PV matching the **requested mode**. If the backend only supports RWO, merely changing `spec.accessModes` in the PVC/PV YAML will not give the backend RWX capability.

### 3.3. A PV can advertise multiple modes, but not use all simultaneously

Some PVs/drivers declare multiple supported modes; these are **capabilities**, not permission for Pods to access the same volume in every mode simultaneously. A volume is mounted under an appropriate access mode at a given time per design semantics, and the driver/backend enforces it.

**Do not use a PV listing both RWO and ROX to conclude** that you can run an RWO writer on Node A while simultaneously running ROX readers on Node B against the same volume. "One writer, many readers" models require specific driver/filesystem capabilities and synchronization protocols, not simply listing multiple modes.

### 3.4. AccessModes are not a Linux file-permission switch

Access modes handle **binding and mount requests/capabilities**. They do not replace:

- UID/GID permissions, `fsGroup`, and file ownership.
- ACLs, SELinux/AppArmor, and security contexts.
- Filesystem mount flags such as per-mount read-only.
- Application-level permissions and database authentication.
- Distributed filesystem locking/consistency rules.

**Important:** per Kubernetes documentation, access modes do not automatically enforce write protection once storage is mounted in all scenarios; specifically `ReadWriteOncePod` is designed to enforce single-Pod exclusivity cluster-wide. Never treat RWO/ROX/RWX as an absolute runtime file-locking or authorization control.

### 3.5. Distinguishing `accessModes: [ReadOnlyMany]` from `volumeMounts.readOnly`

A PVC requesting ROX:

~~~yaml
spec:
  accessModes:
    - ReadOnlyMany
~~~

A Pod declaring a read-only mount:

~~~yaml
volumeMounts:
  - name: dataset
    mountPath: /dataset
    readOnly: true
~~~

These two fields **are not the same**:

- `PVC.spec.accessModes` requests **how the volume can be used by nodes/Pods** during bind/mount.
- `volumeMounts[].readOnly: true` mounts the volume into that specific container as **read-only**.

You can set `readOnly: true` on a mount of an RWO/RWX PVC when you want to prevent that container from writing through that mount. However, setting `readOnly` on one container **does not turn an RWO PVC into multi-node ROX** and does not protect against other writers.

**Safe practice:** for data that must be read without modification, combine backend ROX support with `volumeMounts.readOnly: true` on the container. Do not rely solely on container-level `readOnly` as a system-wide data immutability guarantee.

## 4. ReadWriteOnce: one node can have multiple Pods writing

### 4.1. Meaning of RWO

`ReadWriteOnce` is common for block storage attached to a single node, such as many cloud disks via CSI. Concept:

~~~text
Pod A (Node worker-1) → PVC data-rwo → backend volume
Pod B (Node worker-1) → same PVC     → same volume (can mount)

Pod C (Node worker-2) → same PVC     → attach/mount may be blocked
~~~

**There is no "RWO allows only one Pod" guarantee in standard semantics.** On the same node, multiple Pods can reference the same RWO PVC. A driver or admission policy might add restrictions, but RWO **does not provide Pod-level exclusivity**.

### 4.2. Why is this dangerous for databases?

Suppose a database engine does not support two instances opening and modifying the same data directory simultaneously. If two Pods both mount an RWO PVC at `/var/lib/database` and start together:

- Both processes may write metadata, transaction logs, or data pages.
- Filesystem/engine locking might stop it, but you should not **assume** that is sufficient.
- Races or overwrites can cause startup failures, file corruption, or inconsistent business state.
- Two Pods on the same node **do not turn a single database into a database cluster**.

For "strictly one writer," consider `ReadWriteOncePod` on a supporting CSI driver, combined with application design (locks/leader election/fencing as needed). RWOP limits **who mounts the PVC**, and does not solve split-brain, replication, or transactions on its own.

### 4.3. Multi-Attach when a Pod moves nodes

A Deployment has a shared RWO PVC; the scheduler places the old Pod on `worker-a` and the new Pod on `worker-b`. With a single-attach block volume, you may see:

~~~text
Warning  FailedAttachVolume / Multi-Attach error
Volume is already attached to a different node
~~~

This is **illustrative output**; exact messages depend on the CSI/cloud provider.

The cause is not necessarily a broken PVC:

1. The old Pod is still using the volume on the previous node.
2. The old node became unreachable and has not safely detached/fenced yet.
3. The new Pod was scheduled on another node before the prior detach completed.
4. The backend only allows single-node read-write attach, per RWO design.
5. The CSI external-attacher or controller/node agent encountered an error.

### 4.4. Do not scale a Deployment to test "multi-writer"

This is a **warning pattern — do not deploy to a real database**:

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: database-rwo
~~~

Three replicas sharing one PVC can:

- Get scheduled on the same node and both mount RWO, risking concurrent writes.
- Spread across nodes and stay Pending due to Multi-Attach.
- Behave differently depending on topology/backend.

**Deployment replicas=3 + one RWO PVC does not create an HA database.** For multi-member databases, give each instance its own PVC and use proper replication/clustering/operators.

### 4.5. RWO does not permanently lock a volume to a node

RWO limits simultaneous read-write mounting per node; it **does not permanently pin the volume to one node**. Once the workload stops using it on the old node and the driver safely detaches/cleans up, the volume can attach to another node **if storage topology allows**.

However:

- A zonal disk in zone A does not automatically appear on a node in zone B.
- A `NodeNotReady`/unreachable node can delay safe detachment.
- Forcing volume detachment while the old writer is not fenced can cause corruption.
- Failover must respect the storage driver and data safety guarantees.

Never "fix" Multi-Attach by **force-detaching or deleting `VolumeAttachment` objects** in production without a runbook, authorization, and confirmation that the old writer has completely stopped.

### 4.6. When to use RWO?

Suitable when:

- The application truly has a **single writer process** or one Pod using the PVC by design, and topology permits.
- Each StatefulSet replica owns a **dedicated PVC**.
- An RWO storage backend suits the workload better than a shared filesystem.
- A controller or application enforces writer lifecycle when required.

RWO should not be treated as the solution for:

- One volume shared concurrently by replicas across multiple nodes.
- Leader election, distributed locking, or quorum.
- HA databases achieved merely by increasing Deployment replicas.

## 5. ReadOnlyMany: multiple nodes can read, not for concurrent writes

### 5.1. Meaning of ROX

`ReadOnlyMany` indicates a volume can be mounted **read-only by multiple nodes**. Scenario:

~~~text
Volume "reference-catalog" (ROX)
    ├── Node A: Pod search-a reads /ref/catalog.db
    ├── Node B: Pod search-b reads /ref/catalog.db
    └── Node C: Pod search-c reads /ref/catalog.db

No writer mounts the same ROX under the intended access mode.
~~~

Example use cases:

- Large reference datasets served to many replicas with infrequent updates.
- Released static files or machine learning models for read-only workers.
- Verified snapshots published to multiple Pods.
- Batch reader datasets that do not modify files.

### 5.2. Where does ROX data come from?

The dataset still requires a publishing pipeline:

1. Build/update at an **authorized write source**, such as a build pipeline or separate volume.
2. Validate, checksum, and scan the data.
3. Publish an immutable snapshot/artifact to a backend supporting shared read-only access.
4. Provision/mount ROX for readers via the CSI driver.
5. When releasing a new version, roll out readers or switch data references consistently.

**Do not turn the same volume into "one RWO writer plus many ROX readers across nodes"** just by declaring multiple access modes. Read-after-write behavior, caching/snapshots, and concurrent mounting depend on the backend.

### 5.3. ROX vs. ConfigMap and image layers

| Option | Best suited when |
| --- | --- |
| **ConfigMap** | Small text configuration managed via Kubernetes API |
| **Container image** | Application static assets/versions built and released with the image |
| **Object storage** | Large datasets, many clients, accessed via object APIs |
| **ROX PVC** | Applications requiring a read-only POSIX filesystem mount across multiple nodes |

An ROX PVC is not always optimal for every dataset and might not be supported by dynamic provisioners. Verify StorageClass/CSI capabilities.

### 5.4. ROX claim example

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reference-dataset
  namespace: example
spec:
  accessModes:
    - ReadOnlyMany
  resources:
    requests:
      storage: 10Gi
  storageClassName: approved-rox-class
~~~

`approved-rox-class` is an **illustrative placeholder**; do not apply if the cluster lacks that class. Reader Pods should also set `volumeMounts.readOnly: true` and restrictive file permissions. ROX driver support may depend on volume or snapshot type.

### 5.5. ROX is not user authorization

Even when a volume is read-only:

- Sensitive data can be **read without authorization** if a Pod is allowed to mount it.
- RBAC/admission controls who can create Pods referencing the PVC in the namespace.
- File permissions, encryption at rest, key policies, and network controls remain essential.
- Read-only does not prove data cannot be altered from **outside** the mounted Pod.

ROX addresses **mount mode**, not business-level authorization and auditing.

## 6. ReadWriteMany: multiple nodes writing, but consistency must be managed

### 6.1. Meaning of RWX

`ReadWriteMany` allows multiple nodes to mount the same volume **read-write** when the storage backend provides a compatible shared filesystem/protocol.

~~~mermaid
flowchart TD
    RWX["PVC RWX: shared-data"]
    RWX --> A["Node A: frontend-a\nwrite /shared/uploads"]
    RWX --> B["Node B: frontend-b\nwrite /shared/uploads"]
    RWX --> C["Node C: worker-c\nread/write /shared/uploads"]
~~~

The backend is usually a **shared filesystem** such as NFS, cloud file shares, or CephFS depending on driver/configuration, rather than a standard RWO block disk.

### 6.2. What RWX guarantees and does not guarantee

RWX refers to the ability to **mount read-write from multiple nodes**. It **does not automatically guarantee**:

- ACID transactions.
- Record-level or object-level write locking.
- Versioning when two clients overwrite the same file.
- Atomic append/rename across all backends/protocols.
- Instantaneous cache coherence identical to processes on a single local machine.
- Fault tolerance if the filesystem server or network fails.

Two Pods can still overwrite `/shared/report.csv`. Locking, atomicity, caching, and `fsync` durability depend on the filesystem, protocol, and application.

### 6.3. RWX example for uploads

A website with three replicas and a thumbnail worker:

~~~text
website Pod A  ──write──┐
website Pod B  ──write──┤
worker Pod C   ──read───┤── PVC RWX /shared/uploads
website Pod D  ──read───┘
~~~

This design can work if the backend supports it and the app avoids conflicts:

1. Generate **unique** paths/filenames per upload (e.g., UUIDs).
2. Write to temp + rename if the backend provides the required semantics.
3. Align permissions, `fsGroup`, ACLs, and UID/GIDs.
4. Implement retries/idempotency to avoid overwriting on repeated requests.
5. Monitor IOPS, throughput, latency, lock contention, and capacity.
6. Design consistent backups/snapshots and data lifecycles.

In many architectures, **object storage** is more suitable than an RWX filesystem for large uploads because of versioning, lifecycle rules, and CDN integration; do not pick RWX merely because you have multiple replicas.

### 6.4. RWX does not create database replication

A StatefulSet can use a shared RWX PVC if an application truly needs it, but that **does not create replicated state**. Three Postgres Pods pointing to **one RWX data directory** risk severe corruption; each member normally needs its own data directory/PVC plus proper replication and leader election protocols.

**RWX is a filesystem capability**, not replication between database processes.

### 6.5. RWX PVC example if supported by class

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-assets
  namespace: example
spec:
  accessModes:
    - ReadWriteMany
  resources:
    requests:
      storage: 20Gi
  storageClassName: approved-shared-filesystem
~~~

You cannot tell whether a StorageClass supports RWX solely from names like `standard` or `premium`. Driver docs and actual provisioning tests are what count. If the cluster has no RWX backend, the PVC may stay Pending; **do not stand up an ad-hoc NFS server on a production share** just to finish a lab.

### 6.6. Operational risks of RWX

| Symptom | Possibility | Investigation path |
| --- | --- | --- |
| Pod Pending, RWX PVC Pending | Provisioner lacks RWX support; quota/capacity | PVC Events, StorageClass, CSI driver |
| Mount `permission denied` | UID/GID, `root_squash`, ACL/export, SELinux | File owner/mode, CSI mount options, share policy |
| Multiple Pods write inconsistent files | Races, cache semantics, missing locks | App locking, backend consistency |
| Pod hangs on I/O | Network share, stale mount, backend unavailable | CSI/node logs, storage/network metrics |
| Replicas scale up and latency spikes | Share throughput/IOPS/metadata bottleneck | Storage metrics, workload patterns |
| Works on node A, fails on node B | Firewall, mount target/zone, routing, ACL | Node placement, storage endpoint, policy |

Do not run `chmod -R 777` on a shared volume to fix permissions: it can break access controls and expose data.

## 7. ReadWriteOncePod: exclusive constraint per Pod

### 7.1. Distinct objective

`ReadWriteOncePod` is designed for scenarios requiring **only a single Pod to mount and use the volume** across the entire cluster at a time. It prevents the common RWO pitfall where two Pods on the **same node** share one PVC.

~~~text
PVC RWOP "db-data"
    ├── Pod writer-1 on Node A  → allowed to use
    ├── Pod writer-2 on Node A  → cannot use simultaneously
    └── Pod writer-3 on Node B  → cannot use simultaneously
~~~

The difference is not multi-node RWX or ROX support, but **Pod exclusivity** on the volume.

### 7.2. Support requirements

`ReadWriteOncePod` reached **stable in Kubernetes v1.29** and **only supports CSI volumes**. On the target cluster, related CSI sidecars such as external-provisioner, external-attacher, and external-resizer must meet minimum version requirements per Kubernetes/CSI driver documentation.

**Do not assume "Kubernetes v1.29+ means every StorageClass supports RWOP automatically."** Verify:

- Kubernetes version and enabled capabilities.
- The backend volume is provisioned via a **CSI driver** supporting the mode.
- CSI provisioner/controller and sidecars meet required versions/capabilities.
- StorageClass, `CSIDriver`, and cluster management policies permit RWOP.
- Pod scheduler/lifecycle and controllers consume the PVC as expected.

Without support, an RWOP claim may stay Pending, fail provisioning, or fail Pod mounting. **Do not modify drivers, install new controllers, or toggle cluster-wide flags just for a lab.**

### 7.3. Illustrative RWOP PVC

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: db-data
  namespace: example
spec:
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 5Gi
  storageClassName: approved-rwop-csi
~~~

`approved-rwop-csi` is a placeholder. If no approved class/driver exists, use this example for **analysis only**; do not apply it to the default class and assume RWOP is valid.

### 7.4. RWOP and rolling updates

With a **Deployment using a single RWOP PVC**, a rolling update strategy that starts a new Pod before the old Pod terminates can leave the new Pod **Pending** because the PVC is still used by the old Pod:

~~~text
Old Pod writer-v1 → PVC RWOP, still Running
New Pod writer-v2 → same PVC RWOP, created by controller

→ New Pod cannot use the volume until the old Pod truly stops using it.
~~~

Update strategies must match the application, capacity, and downtime tolerances. `Recreate` on a Deployment or a controlled stop-then-start workflow can make sense for a singleton, yet **still does not guarantee data safety** if the app has not flushed, the database has not stopped cleanly, or a node is network-partitioned.

### 7.5. RWOP in StatefulSets

A StatefulSet with `volumeClaimTemplates` normally gives each ordinal its own PVC:

~~~text
StatefulSet db:
  db-0 → data-db-0 (dedicated PVC)
  db-1 → data-db-1 (dedicated PVC)
  db-2 → data-db-2 (dedicated PVC)
~~~

If those PVCs use RWOP on a supporting CSI driver, each PVC can be used by only one Pod at a time. This helps prevent two Pods from simultaneously mounting the **same ordinal's PVC**.

**Do not confuse "one RWOP PVC per replica" with "only one Pod in the entire cluster."** Three ordinals have three separate PVCs, so three Pods can still run concurrently using **three different volumes**.

### 7.6. RWOP is not leader election

RWOP enforces single-Pod mounting, but does not replace:

- Fencing when an old node is unreachable or a writer loses API connectivity.
- Transaction log recovery and database consistency checks.
- Distributed locks/leases or leader election among multiple members.
- Replication, backups, PITR, and disaster recovery.
- Authentication, authorization, and data access controls.

For example, two database members each with their own RWOP PVC **still need** a replication protocol and leader election. RWOP only ensures each individual PVC is not mounted by two Pods.

### 7.7. Is RWOP right for every workload?

No. If multiple replicas need a shared volume, RWOP blocks the concurrency the app expects. If a Pod mounts multiple PVCs, each volume retains its own access mode, though topology and driver limits still apply. Choose RWOP when **single-Pod mounting is a justified requirement**, not as a default "safety switch" for every filesystem.

## 8. Scheduling, attach, mount, and storage topology

### 8.1. Path from Bound PVC to Running Pod

~~~mermaid
flowchart TD
    PVC["PVC created with accessModes"] --> BIND{"Matching PV bound?"}
    BIND -->|No| PROV["Provisioner / PV matching / Events"]
    BIND -->|Yes| SCH["Scheduler picks node by resources and volume topology"]
    SCH --> ATT["Attach volume if required by driver/backend"]
    ATT --> MNT["CSI NodeStage/NodePublish or equivalent mount"]
    MNT --> APP["Kubelet starts container, mountPath ready"]
    APP --> RDY["Readiness/liveness and application"]
~~~

Not every volume has a separate attach step; many shared filesystems mount differently from block disks. `VolumeAttachment` objects also only appear when the driver/workflow requires attach. **Do not take a missing `VolumeAttachment` as proof of a CNI/CSI failure.**

### 8.2. StorageClass and `volumeBindingMode`

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zone-aware-csi
provisioner: csi.example.invalid
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Delete
~~~

This is **only an illustrative skeleton**; do not apply it because `csi.example.invalid` is not a real provisioner.

Two common binding modes:

| Binding mode | Mechanism | When it matters |
| --- | --- | --- |
| `Immediate` | Provisions/binds volume early when PVC is created | May choose topology before knowing which node/zone the Pod will run in |
| `WaitForFirstConsumer` | Defers binding/provisioning until a consumer Pod exists so scheduling constraints are evaluated | Essential for zonal storage, node affinity, and topology-aware provisioning |

`WaitForFirstConsumer` does not make a volume accessible from every zone; it helps **pick a volume compatible with scheduling** when a consumer exists. If Pod constraints conflict, the Pod/PVC will still stay Pending.

### 8.3. PV node affinity and local PVs

A PV can be restricted to specific nodes/zones via `spec.nodeAffinity`. In particular, a local PV is tied to a specific node; if that node fails, the data does not magically convert into network storage. RWO on zonal cloud disks is also subject to zone limits.

~~~text
Pod requires Node B
Bound PV is only valid in Zone A
Node B belongs to Zone B

→ scheduler cannot place the Pod on Node B with that PV
~~~

Events may report `volume node affinity conflict` or a similar reason. **Do not fix this by faking node zone labels**; evaluate node placement, volume migration, replication, or valid data recovery instead.

### 8.4. Access modes do not override taints and resource requests

Even with an RWX PVC, the scheduler must still satisfy:

- CPU/memory requests and node allocatable capacity.
- Node selectors/required node affinity.
- Taints/tolerations, topology spread, and Pod anti-affinity.
- PVC/PV topology and StorageClass binding mode.
- Volume attach or mount limits per node.
- Cluster admission and Pod Security policies.

RWX allows a volume to be shared across nodes **when storage supports it**, not bypassing scheduling constraints.

### 8.5. `ReadWriteOncePod` contention does not always manifest as Multi-Attach

Two Pods requesting the same RWOP PVC can leave the second Pod **Pending during scheduling or mounting** with a message indicating the PVC is already in use by another Pod. The string `Multi-Attach` will not necessarily appear, because exclusivity enforcement can occur at a different layer than disk attach.

Therefore, when reading Events, record the **actual reason and message** rather than searching only for the keyword "Multi-Attach."

### 8.6. When a PVC is Pending, inspect the source first

~~~bash
kubectl -n storage-mode-lab get pvc -o wide
kubectl -n storage-mode-lab describe pvc PVC_NAME
kubectl get storageclasses
kubectl get persistentvolumes
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
~~~

Common causes:

- StorageClass does not exist or there is no default.
- Provisioner/CSI controller is unhealthy.
- RWX/ROX/RWOP mode is unsupported by the backend.
- Capacity/quota/volume count limits exceeded.
- `WaitForFirstConsumer` is waiting for a Pod using the PVC — **not an error if no Pod exists yet**.
- Pod constraints and volume topology have no intersection.

Do not force-change `storageClassName` or `accessModes` on a Bound PVC without planning; many PVC fields are **immutable**, and switching modes may require a proper migration.

## 9. Choosing an access mode based on actual needs

### 9.1. Decision matrix

| Workload | Actual need | Mode to consider | Limitations |
| --- | --- | --- | --- |
| Singleton database with one writer Pod | Only one Pod uses the data PVC | **RWOP** if CSI supports it; or RWO with safe exclusivity orchestration | RWOP does not replace recovery/fencing/backups |
| Multi-member database StatefulSet | Each member has its own data | **RWO/RWOP per dedicated PVC** | Replication and leader election belong to the database |
| Multi-replica website reading shared models/files | Many nodes read the same dataset | **ROX**, or RWX backend mounted readOnly if design fits | Requires dataset update and permission governance |
| Multiple frontends uploading to the same directory | Many nodes write files concurrently | **RWX** if shared filesystem fits | Locking, consistency, and bottlenecks must be solved |
| Temporary batch worker exporting output elsewhere | Each job has scratch data | `emptyDir` or dedicated RWO/RWOP PVC as needed | No need for persistent shared storage if stateless |
| Log collector across every node | Agent runs on each node | Depends on design: restricted hostPath or remote log pipeline | Do not use RWX as a default log collection solution |
| Small static config | No PVC needed | **ConfigMap/Secret** based on sensitivity | Do not confuse config with persistent data |
| Large versioned file dataset | Many readers | ROX/snapshots/object storage | Backend support and cache/read consistency |
| Stateless API service (no local filesystem state) | Stateless replicas | No PVC needed | State should live in an external DB/object store |

### 9.2. Decision flowchart

~~~mermaid
flowchart TD
    A["Does the app need data stored beyond Pod lifecycle?"] -->|No| E["emptyDir / image / ConfigMap / Secret as appropriate"]
    A -->|Yes| B{"Do multiple Pods across multiple nodes need the same volume simultaneously?"}
    B -->|Yes| C{"Do they need concurrent writes?"}
    C -->|No| ROX["ROX if driver supports it or other read-only design"]
    C -->|Yes| RWX["RWX shared filesystem + app write coordination"]
    B -->|No| D{"Must strictly one Pod mount the PVC?"}
    D -->|Yes| RWOP["RWOP on supporting CSI + lifecycle/fencing"]
    D -->|No| RWO["RWO usually fits single-node read-write"]
    RWX --> VERIFY["Verify CSI/StorageClass, topology, backups, permissions"]
    ROX --> VERIFY
    RWOP --> VERIFY
    RWO --> VERIFY
~~~

**The question "do we need strictly one Pod?" differs from "are we running one replica right now?"** A Deployment with `replicas: 1` can still spawn a new Pod during a rolling update before the old Pod terminates. If the PVC holds sensitive writable data, analyze the full lifecycle rather than just the desired replica count.

### 9.3. When is a PVC not needed?

For a stateless web API with regenerable caches, a read-only container filesystem, and state stored in an external managed DB/object store, adding a PVC does not make the application more reliable. Instead, it can:

- Tie rollouts to attach/mount latency.
- Introduce topology constraints and pin workloads to a zone.
- Generate storage costs and cleanup overhead.
- Increase the risk of data loss or mounting the wrong volume.

Sometimes the best design choice is **not mounting a persistent volume at all**, keeping durable state in dedicated services and using Kubernetes to orchestrate stateless workloads.

## 10. Safe lab: observing an RWO PVC shared by two Pods on the same node

### 10.1. Objectives and boundaries

You will:

1. Create a **dedicated namespace** `storage-mode-lab`.
2. Create a **1Gi RWO PVC** via an approved StorageClass, then a Pod `rwo-writer` that writes an identifier file.
3. Create Pod `rwo-peer` on the **same node** using required Pod affinity, sharing the same PVC and writing to a **different file**.
4. Verify both Pods can see both files on a single volume, **if CSI/backend supports this scenario**.
5. Delete the lab Pods and PVC in the proper order without touching real data volumes.

**Do not use this lab to claim multi-writer database safety.** The two Pods only create two test files with **different names**, not writing to a shared operational data directory. The lab does not force cross-node Multi-Attach and **does not modify production nodes, taints, StorageClasses, or PVs**.

Prerequisites:

- Authorized lab cluster and a dedicated `storage-mode-lab` namespace for you.
- Permissions to create the namespace (if absent), PVCs, and Pods in the namespace; read-only access to StorageClasses/PVs.
- A StorageClass supporting **RWO filesystem volumes** capable of provisioning a temporary PVC within quota; do not assume every class supports it.
- CSI/filesystem supports non-root Pods, `fsGroup`, or an appropriate mount permission model. If the driver rejects non-root mounts, stop and consult the platform team — **never chmod/chown production PVs directly**.
- Image `busybox:1.36` allowed by the registry and admission policies.
- Small amount of CPU/RAM available for two Pods on the same schedulable node. Required podAffinity can stay Pending if topology/affinity policies block it; in that case, stop and inspect Events.

### 10.2. Inspect the cluster before provisioning a volume

**Read-only** commands:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get csidrivers
kubectl get namespace storage-mode-lab

# Select an approved RWO StorageClass name.
kubectl describe storageclass RWO_CLASS_NAME
~~~

Replace `RWO_CLASS_NAME` with the real class name. **Do not infer RWX/ROX/RWOP support from the class name alone**, and do not alter the cluster's default StorageClass for a lab.

If authorized to create the namespace and it does not exist:

~~~bash
kubectl create namespace storage-mode-lab
~~~

If the namespace already exists and does not belong to you, **do not use it if it contains someone else's workloads/resources**; request your own namespace per organizational policy and update the manifests.

### 10.3. First manifest: RWO PVC + writer Pod

Save as `rwo-base.yaml` and replace `approved-rwo-class` with an **authorized** StorageClass before applying:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rwo-scratch
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: approved-rwo-class
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: rwo-writer
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
    role: writer
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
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
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'source=rwo-writer\n' > /data/writer.txt
          echo "Wrote /data/writer.txt"
          while true; do sleep 60; done
      volumeMounts:
        - name: scratch
          mountPath: /data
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
  volumes:
    - name: scratch
      persistentVolumeClaim:
        claimName: rwo-scratch
~~~

**Analysis:**

- The PVC requests `ReadWriteOnce`, not RWOP.
- `volumeMode: Filesystem` mounts at `/data`; no raw block device is used.
- `storageClassName` is a placeholder and **must be replaced**; do not apply verbatim.
- The Pod runs **non-root**, with no ServiceAccount token, no hostPath, and not privileged.
- `fsGroup` helps make the mount writable if the CSI driver supports it; **not all NFS/CSI backends automatically adjust permissions**.
- Test file `writer.txt` contains no sensitive data; nothing outside the lab PVC filesystem is modified.

### 10.4. Create the PVC and writer Pod

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# Use only the manifest updated with the real StorageClass.
kubectl apply -f rwo-base.yaml

kubectl -n storage-mode-lab get pvc rwo-scratch
kubectl -n storage-mode-lab get pod rwo-writer -o wide
kubectl -n storage-mode-lab describe pvc rwo-scratch
kubectl -n storage-mode-lab describe pod rwo-writer
~~~

If the StorageClass uses `volumeBindingMode: WaitForFirstConsumer`, the PVC may stay Pending until the scheduler evaluates a Pod referencing it. Once the Pod is scheduled and CSI provisions successfully, the PVC becomes `Bound`.

Once the Pod is Running:

~~~bash
kubectl -n storage-mode-lab wait pod/rwo-writer \
  --for=condition=Ready --timeout=180s

kubectl -n storage-mode-lab exec rwo-writer -c writer -- \
  cat /data/writer.txt
kubectl -n storage-mode-lab get pod rwo-writer -o wide
kubectl -n storage-mode-lab get pvc rwo-scratch -o wide
~~~

Illustrative output:

~~~text
source=rwo-writer

NAME          READY   STATUS    NODE
rwo-writer    1/1     Running   worker-lab-a
~~~

If the Pod is not Ready:

- PVC Pending: check StorageClass, quota, provisioner, and volume topology.
- `FailedMount` or permission denied: inspect Pod Events and driver/fsGroup behavior.
- `ImagePullBackOff`: registry/credential/image issue; do not touch the unrelated PVC.
- `Pending`/`FailedScheduling`: check resource requests, node conditions, taints, and volume topology.

### 10.5. Second manifest: peer Pod required on the same node

Save `rwo-peer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rwo-peer
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
    role: peer
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: storage-mode-lab
              role: writer
          topologyKey: kubernetes.io/hostname
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: peer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/writer.txt
          printf 'source=rwo-peer\n' > /data/peer.txt
          echo "Wrote /data/peer.txt"
          while true; do sleep 60; done
      volumeMounts:
        - name: scratch
          mountPath: /data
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
  volumes:
    - name: scratch
      persistentVolumeClaim:
        claimName: rwo-scratch
~~~

`requiredDuringSchedulingIgnoredDuringExecution` here finds the **node running the writer Pod** using the label selector and `topologyKey: kubernetes.io/hostname`. It **does not hardcode `nodeName`** and does not alter node labels. The writer Pod must already be scheduled/Ready before creating the peer.

**Use only a disposable lab PVC**; never allow two processes to write to the same database data directory. If the driver rejects sharing on the same node or another cluster policy blocks it, record that implementation result; **do not force-mount**.

### 10.6. Test two Pods sharing the PVC

~~~bash
kubectl apply -f rwo-peer.yaml
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab describe pod rwo-peer

kubectl -n storage-mode-lab wait pod/rwo-peer \
  --for=condition=Ready --timeout=180s

# Read the peer-written file from the writer Pod:
kubectl -n storage-mode-lab exec rwo-writer -c writer -- \
  cat /data/peer.txt

# Read the writer-written file from the peer Pod:
kubectl -n storage-mode-lab exec rwo-peer -c peer -- \
  cat /data/writer.txt
~~~

If both Pods are Running, show the same `NODE` column, and read both files on **one RWO PVC**, you have demonstrated on this lab cluster that **RWO does not restrict to a single Pod**.

**If the peer remains Pending**, do not jump to thinking RWO allows only one Pod. Check:

- Does `podAffinity` match the writer labels and `topologyKey`?
- Does the node have other CPU/memory/taints/volume limit constraints?
- Does the CSI driver enforce an extra volume-level policy or hit a mount error?
- Did Pod Security/admission block init or mounting?
- Are there CNI/namespace/quota issues?

**Do not equate one specific driver's failure with the API definition of RWO.**

### 10.7. Clean up RWO in a safe order

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# First, delete only the two lab Pods.
kubectl -n storage-mode-lab delete pod rwo-peer rwo-writer \
  --ignore-not-found

# Only after verifying no Pods are using the PVC:
kubectl -n storage-mode-lab get pods
kubectl -n storage-mode-lab get pvc rwo-scratch

# Now the lab PVC can be deleted.
kubectl -n storage-mode-lab delete pvc rwo-scratch \
  --ignore-not-found

# Verify state after cleanup.
kubectl -n storage-mode-lab get pvc
~~~

**Data warning:** deleting a PVC can delete the backend volume if the PV reclaim policy is `Delete`; `Retain` can leave behind the volume and ongoing costs. Perform this only because this PVC was created for the lab and contains dummy files. Never delete real PVCs/PVs to "clear an attach," and never use `--force --grace-period=0` without understanding writer workloads and fencing.

## 11. Optional lab: RWOP allows only one Pod to use a PVC

**This section is strictly optional** and should only be performed when the platform team confirms the lab cluster/CSI/StorageClass supports `ReadWriteOncePod`. Otherwise, read the manifests and answer the questions; **do not alter cluster settings**. You can run it independently of Section 10 in `storage-mode-lab` after cleaning up RWO, or in a separate authorized namespace.

### 11.1. Difference to verify

With the RWO PVC in the previous section, two Pods on the same node **could** share the volume. With an RWOP PVC, **a second Pod cannot simultaneously use the PVC**, even if it requests a read-only mount or is scheduled onto the same node.

~~~text
T0: rwop-owner Running, mounting PVC rwop-scratch
T1: create rwop-contender, also requesting PVC rwop-scratch
T2: contender Pending / cannot mount because PVC is already used by a Pod
T3: owner stops and safely releases the volume
T4: contender can proceed to schedule/mount once conditions are satisfied
~~~

Timing, Pod Events, and detach/mount order **depend on the driver and controllers**; no exact duration or message wording is guaranteed.

### 11.2. Check driver and class first

~~~bash
kubectl config current-context
kubectl version
kubectl get storageclasses
kubectl get csidrivers

# Use only a class confirmed for RWOP and authorized to provision temporary volumes:
kubectl describe storageclass RWOP_SUPPORTED_CSI_CLASS
~~~

Do not guess support from RWO support. If the cluster is too old, the driver is non-CSI, or the provisioner/sidecars lack support, **skip the hands-on part**. RWOP reached stable in Kubernetes v1.29, but depends on specific storage components.

### 11.3. RWOP PVC + owner Pod manifest

Save as `rwop-base.yaml`, replacing `approved-rwop-class` with the real class name:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rwop-scratch
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
spec:
  accessModes:
    - ReadWriteOncePod
  volumeMode: Filesystem
  storageClassName: approved-rwop-class
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: rwop-owner
  namespace: storage-mode-lab
  labels:
    app: rwop-lab
    role: owner
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: owner
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'owner=rwop-owner\n' > /data/owner.txt
          echo "RWOP volume mounted by owner"
          while true; do sleep 60; done
      volumeMounts:
        - name: data
          mountPath: /data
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
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: rwop-scratch
~~~

The owner Pod writes a dummy file once and keeps running. Never create databases or real valuable files here.

### 11.4. Create owner first and verify the PVC is in use

~~~bash
kubectl apply -f rwop-base.yaml
kubectl -n storage-mode-lab get pvc rwop-scratch
kubectl -n storage-mode-lab get pod rwop-owner -o wide

kubectl -n storage-mode-lab wait pod/rwop-owner \
  --for=condition=Ready --timeout=180s

kubectl -n storage-mode-lab exec rwop-owner -c owner -- \
  cat /data/owner.txt
~~~

If owner stays Pending, **do not create contender yet**. Inspect `describe pvc`/`describe pod` to check whether the driver lacks RWOP support, quota/topology is missing, or another error occurred. You need a successful baseline to draw accurate conclusions about exclusivity.

### 11.5. Contender Pod manifest: same PVC, mounted read-only

Save `rwop-contender.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rwop-contender
  namespace: storage-mode-lab
  labels:
    app: rwop-lab
    role: contender
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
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
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/owner.txt
          while true; do sleep 60; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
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
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: rwop-scratch
~~~

**Intentional detail:** contender specifies `volumeMounts.readOnly: true`, yet still wants to **use the same RWOP PVC**. Pod-level exclusivity still applies; mounting read-only **does not allow a second Pod to share an RWOP PVC**.

### 11.6. Observe contention and orderly handoff

~~~bash
kubectl apply -f rwop-contender.yaml
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab describe pod rwop-contender
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
~~~

**Expected when RWOP is enforced while owner holds the PVC:** contender cannot run completely/mount the volume. It may stay Pending, show `FailedScheduling`, or report another reason indicating the PVC is currently in use, depending on CSI/scheduler.

To demonstrate the handoff order inside the **lab namespace**:

~~~bash
# Delete only the lab owner; do not touch Pods/volumes outside this lab.
kubectl -n storage-mode-lab delete pod rwop-owner
kubectl -n storage-mode-lab get pods -o wide

# Wait for the system to release mount/attach safely.
kubectl -n storage-mode-lab describe pod rwop-contender
kubectl -n storage-mode-lab wait pod/rwop-contender \
  --for=condition=Ready --timeout=240s

# Once contender is Running, it can read the file from the previous Pod's PVC.
kubectl -n storage-mode-lab exec rwop-contender -c reader -- \
  cat /data/owner.txt
~~~

**If contender stays Pending after owner is deleted**, do not force-delete `VolumeAttachment` or modify CSI directly. Inspect Pods/Events, deletion timestamps, node reachability, mount cleanup, and driver logs through the platform team. If owner is stuck `Terminating` or a node is unreachable, follow proper **fencing and detach runbooks** instead of risking multiple writers.

### 11.7. Clean up the right RWOP objects

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# Delete only the test Pods.
kubectl -n storage-mode-lab delete pod rwop-contender rwop-owner \
  --ignore-not-found

# Delete the PVC only after no Pods remain using it.
kubectl -n storage-mode-lab get pods
kubectl -n storage-mode-lab delete pvc rwop-scratch \
  --ignore-not-found

kubectl -n storage-mode-lab get pvc
~~~

PVC/PV cleanup depends on `persistentVolumeReclaimPolicy`. With `Delete`, lab data/backend disk may be deleted unrecoverably; with `Retain`, storage resources and costs may remain. **Never run these delete commands on production PVCs or PVCs you do not own.**

### 11.8. When no RWOP class exists: alternative analysis exercise

No need to apply:

~~~yaml
spec:
  accessModes:
    - ReadWriteOncePod
  storageClassName: approved-rwop-class
~~~

Answer:

1. If Pod A already mounts it, can Pod B on the **same node** use it simultaneously?
2. Does `volumeMounts.readOnly: true` on Pod B bypass the per-Pod limit?
3. If Pod A suffers a node failure and cannot detach/fence, should you force-attach so Pod B can start?

**Answers:** (1) No, per RWOP design; (2) No; (3) No, not until you confirm the old writer has stopped and follow a safe storage recovery procedure.

## 12. Diagnostic runbook when PVC/PV/Pod access modes behave unexpectedly

When a Pod is `Pending`, `ContainerCreating`, or `FailedMount`, do not immediately assume the access mode is wrong. Determine whether the Pod has been scheduled, whether the PVC is Bound, whether volume topology/driver fit, and whether the error occurs at attach or mount.

### 12.1. Decision workflow

~~~mermaid
flowchart TD
    A["Pod cannot use PVC"] --> B{"PVC Bound?"}
    B -->|No| C["PVC Events, StorageClass, PV matching, CSI provisioner, quota"]
    B -->|Yes| D{"Does Pod have spec.nodeName?"}
    D -->|No| E["Scheduler events, volume node affinity, resources, RWOP contention"]
    D -->|Yes| F{"FailedAttachVolume / Multi-Attach?"}
    F -->|Yes| G["Check old Pod/node, attachment, CSI, and fencing"]
    F -->|No| H{"FailedMount / mount timeout?"}
    H -->|Yes| I["Filesystem, permissions, CSI node driver, network storage, mount options"]
    H -->|No| J{"Container Running but app I/O error?"}
    J -->|Yes| K["App path, readOnly flag, disk full, permissions, locking, storage health"]
    J -->|No| L["Check Pod logs, readiness, and workload controller"]
~~~

### 12.2. Verify the right context and PVC

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab get pvc -o wide
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
kubectl get storageclasses
~~~

For a specific PVC:

~~~bash
kubectl -n storage-mode-lab describe pvc PVC_NAME
kubectl -n storage-mode-lab get pvc PVC_NAME -o yaml
~~~

Inspect:

~~~text
PVC.spec.accessModes
PVC.spec.storageClassName
PVC.spec.resources.requests.storage
PVC.spec.volumeMode
PVC.spec.volumeName
PVC.status.phase
PVC.status.accessModes
Events (provisioning, binding, failures)
~~~

**Do not publish PVC/CSI volume handles from production clusters if infrastructure identifiers must be protected.** You do not need to read Secrets or data inside the volume to diagnose access modes.

### 12.3. Inspect the PV once the PVC is Bound

If `PVC.spec.volumeName` names a specific PV:

~~~bash
kubectl get pv PV_NAME
kubectl describe pv PV_NAME
kubectl get pv PV_NAME -o yaml
~~~

Check:

- Do `spec.accessModes` and `spec.volumeMode` satisfy the PVC request?
- What is `spec.storageClassName`?
- Which PVC/namespace/UID does `spec.claimRef` point to?
- Is `spec.persistentVolumeReclaimPolicy` set to `Delete` or `Retain`?
- Which zone/node does `spec.nodeAffinity` restrict?
- Which CSI source does the PV use, and is it an approved driver?
- Is the volume Bound/Released/Failed or in another special state?

**Do not manually edit `claimRef` or `nodeAffinity` on a production PV** to force-bind a volume holding data; another PVC could attach to data it does not own.

### 12.4. Inspect Pod scheduling and Events

~~~bash
kubectl -n storage-mode-lab describe pod POD_NAME
kubectl -n storage-mode-lab get pod POD_NAME -o yaml
~~~

Distinguish:

| Symptom | Common meaning |
| --- | --- |
| Pod Pending, no `spec.nodeName` | Not yet assigned a node by scheduler; check storage topology, RWOP contention, resources |
| PVC Pending with `WaitForFirstConsumer`, no Pod yet | Expected state until a consumer exists |
| `volume node affinity conflict` | PV/zone does not match any eligible node |
| `Multi-Attach error` | Volume already attached to another node or driver disallows concurrent attach |
| `FailedMount` | Cannot mount; could be filesystem, permissions, CSI node, network share |
| Long `ContainerCreating` | Kubelet setting up networking/volume/image; read Events |
| `Running` but app hits `Permission denied` | Mount likely succeeded, file/app permissions are mismatched |
| `Read-only file system` | Read-only mount, filesystem/backend RO remount, or RO container rootfs |
| `No space left on device` | Disk capacity, inodes, quota, or ephemeral storage exhausted |

Do not assume `ReadOnlyMany` is behind every "read-only file system" error; `volumeMounts.readOnly: true`, filesystem health, or backend safety remounts can also cause it.

### 12.5. When RWO reports Multi-Attach

Safe runbook:

1. Identify the PV/PVC/CSI volume handle and all Pods referencing the PVC in the namespace.
2. Check whether the **old Pod** is still Running/Terminating on another node.
3. Check whether the old node is Ready/NotReady/Unreachable and review its event history.
4. Inspect `VolumeAttachment` if the driver uses attach objects and you have read permission.
5. Verify whether the controller/CSI is waiting on detach/mount cleanup.
6. Wait for graceful shutdown and normal driver reconciliation when appropriate.
7. If the node remains failed, **hand off to the platform/storage owner** to execute backend-approved fencing/recovery.
8. Only start the new workload once **two simultaneous writers** are ruled out and data safety is ensured.

Reference read-only commands:

~~~bash
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide

# May require cluster-scoped RBAC; do not request broad permissions casually.
kubectl get volumeattachments
~~~

**Never use `kubectl delete volumeattachment`, cloud force-detach, or `kubectl delete pod --force` as a default step.** For databases, those commands risk data corruption if the old writer has not truly stopped.

### 12.6. When an RWX PVC is Pending

Steps:

- Check the StorageClass's real provisioner and backend docs to verify `ReadWriteMany` support.
- Check PVC Events: unsupported access mode, quota, permissions, provisioning timeout.
- Check StorageClass `volumeBindingMode`, topology/zone, and size.
- Check CSI controller/driver health within permissions; do not restart controllers blindly.
- If the backend lacks RWX support, **choose an appropriate backend** or revise application design rather than editing PV metadata to fake RWX.

### 12.7. When an ROX Pod cannot write

If the PVC is ROX or mounted readOnly, write failures **may be completely intentional**. Verify the intended workflow:

~~~text
Writer pipeline updates data at a separate source
               ↓
Publish immutable dataset/snapshot
               ↓
ROX PVC → read-only readers
~~~

If data truly needs modification, build a separate publish/version replacement workflow; **do not grant write permissions to readers** just to silence an application error.

### 12.8. When a second RWOP Pod is Pending

If the owner Pod is still mounting the RWOP PVC, the contender staying Pending may be **working as designed**. To fix this in a real workload:

- Check whether the app actually needs two Pods sharing a volume; if so, RWOP is the wrong mode.
- If a singleton is required, design rollouts to stop the old Pod and release the volume first.
- Check if the old Pod is stuck `Terminating`, check finalizers, mount cleanup, and node reachability.
- Do not force-detach if there is any risk the old writer is still running.
- With StatefulSets, verify each ordinal references its own PVC rather than accidentally pointing to the same claim.

### 12.9. Distinguish attachable volumes from usable data

A Pod can be Running with a mounted volume, yet the application still fails:

- Filesystem lacks the directory structure/schema the application expects.
- UID/GID lacks write permission; `fsGroup` was not applied as expected by the CSI driver.
- Volume is full or out of inodes/metadata.
- Database is performing crash recovery and is not ready yet.
- App uses the wrong `mountPath`/`subPath` or writes to the container filesystem instead of the volume.
- Shared filesystem has locking/caching semantics incompatible with the application.

**Do not look only at `PVC Bound` to declare the data path healthy.** Inspect app logs/metrics and run authorized dummy-file checks without altering business data.

## 13. Persistent data is more than just access mode

### 13.1. Reclaim policy and PVC deletion

PVs have `persistentVolumeReclaimPolicy`:

- `Delete`: when the PVC is deleted and conditions apply, the backend volume managed by a dynamic provisioner is normally deleted by the storage controller. Data may be **unrecoverable**.
- `Retain`: the PV/backend volume is kept for administrators to handle and reuse under control. It **is not a backup on its own** and may continue incurring charges.

Protection/finalizers and CSI cleanup also apply. Never treat deletion as instantaneous, or Retain as sufficient safety without snapshots/backups.

### 13.2. StatefulSet PVC retention

StatefulSets usually create a dedicated PVC per ordinal via `volumeClaimTemplates`; deleting or scaling a StatefulSet **does not automatically delete all PVCs** in every configuration. Kubernetes supports StatefulSet PVC retention policies via `persistentVolumeClaimRetentionPolicy` with `whenDeleted` and `whenScaled` behaviors on supported versions/features.

**Do not conflate these three things:**

1. **Access mode**: RWO/ROX/RWX/RWOP governs who can mount.
2. **PVC retention**: whether PVCs are kept when the StatefulSet is deleted or scaled down.
3. **PV reclaim policy**: how the PV/backend is handled once the PVC is deleted and the PV becomes Released.

For instance, an RWOP PVC can still be deleted per lifecycle policies when its owner deletes it; RWOP **does not make data immortal**.

### 13.3. Backups, snapshots, and restores

At minimum, ensure:

- Appropriate application data and metadata backups (database-consistent if it's a database).
- Storage policies, encryption, access controls, retention, and restore testing.
- Snapshots via CSI `VolumeSnapshot` if supported by backend/cluster, keeping in mind volume snapshots do not automatically guarantee transaction consistency for every app.
- Restores tested into a **different** namespace/volume in an authorized environment without overwriting production data.
- Alignment with RPO/RTO, cross-zone/cross-region recovery, and encryption key dependencies.

**Access mode is not a backup strategy.** RWO, RWX, and RWOP volumes can all lose data due to accidental deletion, app bugs, ransomware, or backend failures.

### 13.4. Volume expansion does not change access modes

`allowVolumeExpansion: true` on a StorageClass can allow PVC storage expansion requests when supported by driver/filesystem. However:

- Increasing `resources.requests.storage` does not turn RWO into RWX.
- Expansion may require node filesystem resizing or a Pod restart depending on the driver.
- Shrinking PVC capacity is typically unsupported directly.
- Expansion can stall on quotas, backend limits, or node conditions.

If an application transitions from a single writer to a shared filesystem, perform a **data migration**, not just resizing or patching `accessModes`.

### 13.5. Encryption and authorization

Storage may require:

- Encryption at rest via provider/KMS, key rotation, and key backups.
- Encryption in transit for NFS/network filesystems when required.
- Filesystem ownership/ACL/SELinux, Pod Security, and ServiceAccount/RBAC.
- NetworkPolicies restricting Pod access to storage endpoints where applicable.
- StorageClasses/policies separating data by environment/tenant.

**RWX mode does not let every Pod in the cluster mount the PVC**: principals still need permissions to create/patch Pods referencing the PVC in that namespace, plus admission/storage policies. Still, when multiple Pods are allowed to mount a shared volume, app/filesystem permissions must protect shared data.

### 13.6. Observing cost and performance

Monitor:

| Layer | Signals |
| --- | --- |
| PVC/PV | Bound/Pending, capacity, volumeMode, accessModes, reclaim |
| CSI controller | Provisioning/attach failures, retries, latency |
| CSI node/kubelet | Mount/unmount errors, stage/publish latency |
| Block backend | IOPS, throughput, queue depth, latency, capacity |
| Shared filesystem backend | Open files, lock contention, network latency, server load, throughput |
| Application | Read/write errors, fsync latency, transaction recovery, file permissions |
| Lifecycle | Orphaned PVCs/PVs, stale attachments, snapshot/backup success, restore drills |

Adding Deployment replicas can increase read/write I/O and turn storage into a bottleneck. Pod orchestration and autoscaling must account for **storage capacity and consistency**, not just CPU/memory.

## 14. Case study: from one shared RWO PVC to a proper multi-replica design

### 14.1. Background

The `orders-app` application initially runs a single replica. Its Deployment uses one PVC:

~~~yaml
spec:
  replicas: 1
  template:
    spec:
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
~~~

PVC `orders-data` uses `ReadWriteOnce` on a single-node read-write cloud disk. The app stores **uploads** and **business state files** in `/data`.

The team wants to scale to three replicas:

~~~text
Deployment orders-app: replicas 1 → 3
PVC orders-data: accessModes [ReadWriteOnce]
New Pods: may be scheduled across multiple nodes/zones
~~~

### 14.2. Possible outcomes

**Scenario A: multiple Pods on the same node**

~~~text
worker-a:
  orders-1 ──┐
  orders-2 ──┼── PVC orders-data (RWO)
  orders-3 ──┘
~~~

If CSI/backend permits, all three Pods mount it. The system may **appear to work**, yet processes modifying the same data directory or temp files can race and corrupt data.

**Scenario B: Pods placed on different nodes**

~~~text
worker-a: orders-1 → orders-data RWO, attached
worker-b: orders-2 → orders-data RWO, cannot attach
worker-c: orders-3 → orders-data RWO, cannot attach
~~~

The new Pods can stay Pending/ContainerCreating due to Multi-Attach, and the Deployment fails to reach Available replicas. HPA scaling replicas creates more Pending Pods and **does not fix the storage mode**.

### 14.3. Why changing accessModes to RWX isn't an instant fix

If the backend is a single-node RWO block disk, editing the PVC YAML to RWX:

- Does not turn the disk into a shared filesystem.
- Will likely be rejected because the PVC is already bound and that field is immutable.
- Does not solve application concurrency on the same data directory.
- Risks corrupting data if you force multi-node mounting on a raw disk.

**Separate the business requirements** rather than just hunting for a "broader" access mode.

### 14.4. Splitting data by category

| Data category | Characteristics | Better design |
| --- | --- | --- |
| Order/transaction state | ACID/replication/leader | Managed DB or StatefulSet/operator with dedicated PVC per member |
| Customer uploads/files | Multi-replica read/write, lifecycle/versioning | Object storage or RWX filesystem if POSIX is required |
| Regenerable cache | Need not survive Pod restarts | `emptyDir`/cache service |
| Small configuration | Versioned, no runtime writes | ConfigMap/Secret |

The system can **remove the PVC** from stateless `orders-app` once state moves to a database and object store; Deployment autoscaling and rolling updates will no longer be tied to a single RWO disk.

### 14.5. If a database must still run on Kubernetes

A sound pattern for a database StatefulSet:

~~~text
db-0 → PVC data-db-0 (RWO or RWOP depending on CSI/application)
db-1 → PVC data-db-1 (RWO or RWOP)
db-2 → PVC data-db-2 (RWO or RWOP)
~~~

Not three Pods pointing to **one RWX PVC**. Each replica's separate data is synchronized by the database/operator's protocol. Each Pod owns its PVC, paired with appropriate readiness, scheduling, and backups.

### 14.6. Safe transition plan

1. Inventory files, data ownership, consistency requirements, RPO/RTO, and consumers.
2. Take an approved backup/application-consistent snapshot of the current PVC.
3. Design the external DB/object store or RWX backend and verify CSI support.
4. Test migration/restore with dummy data or approved snapshots in a non-production environment.
5. Stop/pause write traffic during cutover if safe dual-write/CDC is unavailable.
6. Verify data, checksums, permissions, and application endpoints.
7. Switch the Deployment to the new storage via GitOps and roll out against health/SLOs.
8. Test HPA, Pod rescheduling, node failures, and rollback.
9. Delete the old PVC only after the retention window and owner approval when recovery is no longer needed.

**Never force-detach an actively written disk, never rsync a live running database without consistency mechanisms**, and never delete a production PVC to fix a rollout.

### 14.7. Lessons learned

The issue started with confusing **RWO = a single Pod**:

- Same node: RWO can allow **multiple Pods** to write, risking data corruption.
- Different nodes: RWO can cause **Multi-Attach**.
- RWX only makes sense when the backend supports it and the app has proper concurrency semantics.
- RWOP restricts **one Pod per PVC**, but does not create multi-replica HA.
- Architecture must reflect **data management**, not merely target replica counts.

## 15. Common misconceptions about access modes

**"`ReadWriteOnce` means strictly one Pod."** False. RWO specifies **one node** mounting read-write; multiple Pods on the same node can share it.

**"`ReadWriteOncePod` and `ReadWriteOnce` are two names for the same thing."** False. RWOP restricts to **one Pod** and has separate CSI/version requirements.

**"RWO never allows a volume to move between nodes."** False. It can safely detach and reattach to another node if the backend/topology allows.

**"RWX equals database replication."** False. RWX is multi-node read-write filesystem access; it does not provide leaders, quorum, or transactions.

**"ROX allows many readers while one writer still mounts the same volume on another node."** Do not assume this. Concurrent writer+readers models require explicit backend support and dedicated designs.

**"You can convert an RWO disk to RWX by editing a YAML field."** False. The backend/CSI must support shared RWX; migration is typically required.

**"`volumeMounts.readOnly: true` turns an RWO PVC into ROX."** False. It only makes that **container's mount** read-only, without granting multi-node capabilities.

**"RWOP stable since Kubernetes v1.29 means every CSI class supports it."** False. The driver, provisioner, sidecars, and storage capabilities must still support it.

**"RWOP guarantees a database can never split-brain."** False. Fencing, leader election, replication, and recovery remain essential.

**"A PV listing both RWO and RWX means both modes can be used simultaneously."** False. Advertised modes are capabilities, not concurrent multi-mode mounting combinations.

**"PVC Bound means the Pod will definitely run."** False. Scheduling, topology, attach/mount, permissions, images, and app readiness can still fail.

**"Having a StorageClass means all four modes are available."** False. Each CSI/provisioner/backend supports specific capabilities.

**"If a PVC is Pending, just delete and recreate it."** False. First inspect Events, `WaitForFirstConsumer`, quotas, CSI, and topology.

**"Multi-Attach always means the disk is broken."** False. It usually reflects single-node attach constraints or an incomplete safe detach.

**"Deleting a Pod with `--force` safely resolves Multi-Attach."** False. It risks dual writers; follow fencing/runbooks instead.

**"`ReadOnlyMany` automatically encrypts data."** False. Read-only access is unrelated to encryption.

**"Shared RWX is always faster than object storage."** False. It depends on I/O patterns, concurrency, caching, networking, cost, and latency.

**"StatefulSet keeping PVCs counts as a backup."** False. Retention does not verify backup consistency or restorability.

**"`allowVolumeExpansion` lets you change `accessModes`."** False. Expansion only applies to storage capacity.

**"RWX guarantees concurrent writes will never lose data."** False. Apps still need locking, idempotency, and consistency handling.

**"Having a PVC in a Pod means all container writes are persistent."** False. Data must be written under the `mountPath` backed by the PVC.

**"RWOP will never have a Pending Pod during rollouts."** False. A new Pod may wait for the old Pod to release the PVC due to exclusivity.

## 16. Self-check exercises

### Exercise 1 — Is RWO one node or one Pod?

PVC `logs-data` has `accessModes: [ReadWriteOnce]`. Both Pod A and Pod B run on Node X and mount this PVC. Does the Kubernetes API automatically block Pod B because Pod A already uses it?

**Answer hint:** No. RWO describes a **node-level** read-write limit, not single-Pod exclusivity. Drivers/backends may impose their own limits; if both mount it, the application must handle concurrency.

### Exercise 2 — RWO across different nodes

Pod A on Node A mounts an RWO PVC backed by a single-attach disk. Pod B on Node B also requests the same PVC. What failure can appear?

**Answer hint:** Pod B may remain Pending/ContainerCreating with `Multi-Attach` or `FailedAttachVolume` because the volume is attached to Node A. Do not force-detach until confirming the old writer has safely stopped.

### Exercise 3 — RWOP vs. RWO

Two Pods want to use the same PVC on the **very same node**. Which mode is designed to block the second Pod?

**Answer hint:** `ReadWriteOncePod` on a supporting CSI driver/cluster. RWO does not enforce Pod exclusivity.

### Exercise 4 — Does read-only bypass RWOP?

Pod A mounts an RWOP PVC read-write. Pod B sets `volumeMounts.readOnly: true` referencing the same PVC. Can Pod B run simultaneously?

**Answer hint:** No, per RWOP design. `readOnly` does not lift the **single-Pod** restriction on that PVC.

### Exercise 5 — ROX for model files

Three inference Pods across three nodes need to read the same ML model without updating files. Which mode should be considered?

**Answer hint:** `ReadOnlyMany` if supported by backend/CSI; distributing via container images or object storage can also be viable options. Readers should mount read-only.

### Exercise 6 — Does ROX have a hidden writer?

You have an ROX PVC and want one Pod to update files while two other Pods continue mounting ROX on other nodes. Does Kubernetes automatically support "one writer, many readers" purely via ROX?

**Answer hint:** No. ROX describes multi-node read-only mounts; a separate publish/snapshot workflow or specific backend feature must handle updates. Do not combine access modes to infer a concurrent writer.

### Exercise 7 — RWX and shared uploads

Three frontends across three nodes need to write uploaded files into the same directory. Which access mode fits the **mounting requirement**?

**Answer hint:** RWX on a supported shared filesystem. You must handle unique filenames, locking, consistency, and throughput; consider object storage as well.

### Exercise 8 — RWX and two PostgreSQL writers

Two PostgreSQL instances open the same data directory on an RWX PVC. Does RWX guarantee transaction isolation and replication?

**Answer hint:** No. Two processes can conflict and corrupt data. Give each database member its own data volume with proper replication/operators.

### Exercise 9 — Interpreting a Pending PVC

A PVC requests RWX, but the default StorageClass only provisions RWO disks. What should you do?

**Answer hint:** Identify an approved RWX shared filesystem StorageClass/CSI, redesign the architecture, or pick a supported backend. Never fake PV labels or pretend RWO is RWX.

### Exercise 10 — Default StorageClass

A PVC manifest omits `storageClassName`. Can you be sure it uses no StorageClass?

**Answer hint:** No. It may receive the cluster's default StorageClass. `storageClassName: ""` differs from omitting the field and is typically used to request no class in static PV binding scenarios.

### Exercise 11 — `WaitForFirstConsumer`

A PVC using a `WaitForFirstConsumer` StorageClass stays Pending before any Pod is created. Is that always an error?

**Answer hint:** No. Provisioning/binding can be deferred until a Pod exists to evaluate topology. Create a valid consumer and check Events/scheduler before assuming failure.

### Exercise 12 — Zone mismatch

A Bound PV has node affinity restricted to zone-a; the Pod must schedule in zone-b. Zone-b has plenty of CPU. Why is the Pod Pending?

**Answer hint:** Storage topology does not match node constraints. Choose an eligible node or migrate/replicate data; never fake zone labels.

### Exercise 13 — PVC Bound but FailedMount

A PVC is Bound, the Pod has a `nodeName`, and Events report `FailedMount` because the NFS backend is unreachable. Should you immediately switch RWO to RWX?

**Answer hint:** No. This points to routing, firewall, server, mount target, or permissions. Inspect CSI/node logs and network/storage backend rather than guessing mode changes from `FailedMount`.

### Exercise 14 — `readOnly: true`

An RWO PVC is mounted by a Pod with `volumeMounts.readOnly: true`. Does this field allow mounting the same PVC read-write on another node?

**Answer hint:** No. `readOnly` restricts the container mount only and does not convert RWO into multi-node ROX/RWX.

### Exercise 15 — VolumeMode

A PVC declares `volumeMode: Block`, while the Pod uses `volumeMounts` like a filesystem. What must be checked?

**Answer hint:** Raw block volumes use a separate mapping field (`volumeDevices`), not filesystem mounts. Understand the driver, formatting/mounting, data, and permissions; never test directly on disks holding real data.

### Exercise 16 — RWOP during rolling updates

A single-replica Deployment uses an RWOP PVC. Under `RollingUpdate`, the controller creates a new Pod while the old Pod is still running. Can the new Pod stay Pending?

**Answer hint:** Yes. RWOP prevents the new Pod from using the same PVC before the old Pod releases it. Design an appropriate update/lifecycle strategy such as controlled stop-then-start with proper data flushing.

### Exercise 17 — StatefulSet with three RWOP PVCs

A three-ordinal StatefulSet uses `volumeClaimTemplates` with RWOP. Can all three Pods run simultaneously?

**Answer hint:** Yes, if supported, because each Pod uses its **own PVC**. RWOP limits each PVC to one Pod, not the entire cluster to one Pod.

### Exercise 18 — PVC retention vs. reclaim

A StatefulSet scales down and its PVC retention policy keeps the PVCs. Does `PV.reclaimPolicy: Delete` immediately delete the backend disk?

**Answer hint:** Not solely from scaling down while the PVC still exists. Reclaim policy triggers when the PVC is deleted and the PV is Released per lifecycle. The two policies operate at different layers and do not replace backups.

### Exercise 19 — Delete and Retain

You delete a lab PVC backed by a PV with reclaim `Delete`. What can happen to the data?

**Answer hint:** The controller/provisioner may delete the backend volume and data. With `Retain`, the volume can be kept, though governance, security, and costs still apply. Never delete production PVCs without backups and approval.

### Exercise 20 — Backups

A database uses RWOP, and its PVC is preserved across Pod restarts. Is that enough for backup/DR?

**Answer hint:** No. RWOP only controls mounting; you still need consistent backups/PITR/snapshots, restore tests, key management, and RPO/RTO targets.

### Exercise 21 — RWX permissions

Two RWX Pods on two nodes see the same files, yet Pod B gets `Permission denied`. Should you apply `777` permissions across the entire share?

**Answer hint:** No. Check UID/GID, `fsGroup`, ACLs, NFS `root_squash`, CSI mount options, and ownership; follow least privilege per runbook.

### Exercise 22 — Unreachable node and force-detach

An old database Pod on an unreachable node might still be writing to disk while the new Pod hits Multi-Attach. Should you force-detach the volume and start the new Pod immediately to reduce downtime?

**Answer hint:** No, not without confirming **fencing**/that the old writer has stopped. Follow backend/application recovery procedures to prevent dual writers and data corruption.

### Exercise 23 — PV supporting multiple modes

A PV displays support for both RWO and ROX. Can you assume Node A can mount RW while Node B mounts RO at the same time?

**Answer hint:** No. Listed modes are capabilities, not simultaneous multi-mode access; check driver/backend semantics and provisioning models.

### Exercise 24 — HPA scales up while PVC stays unchanged

A Deployment shares one RWO PVC, and HPA scales from 1 to 10 Pods. Why won't scaling replicas necessarily increase throughput?

**Answer hint:** New Pods may stay Pending due to attach/topology limits, or co-located Pods on the same node may cause write contention/corruption; storage does not scale automatically with CPU. Separate state or use proper storage/replication backends.

### Exercise 25 — Can RWX work without CSI?

You hear "Kubernetes supports RWX" and want to create an RWX PVC on any cluster. What determines whether it works?

**Answer hint:** Whether the specific storage driver/provisioner and backend support RWX. Kubernetes defines the access mode API, but does not provide a shared filesystem itself.

### Exercise 26 — Data written to the wrong path

An application mounts a PVC at `/data` but writes files to `/tmp/report.csv` inside the container. The Pod is deleted and the file vanishes. Is the PVC broken?

**Answer hint:** Not necessarily. `/tmp` outside the PVC `mountPath` is container filesystem/ephemeral storage. Check application paths and volume mounts.

### Exercise 27 — Is RWOP enough for a singleton database?

A singleton DB uses RWOP so only one Pod mounts the volume. Can you completely omit leader election/fencing, graceful shutdown, and recovery?

**Answer hint:** No. RWOP reduces concurrent mounting risk, but application recovery, node-failure fencing, consistency, and backups remain essential.

### Exercise 28 — ROX, RBAC, and read access

A dataset containing secrets is mounted ROX across multiple Pods. Does read-only mean no Pod can exfiltrate the data?

**Answer hint:** No. Read-only blocks writes through the mount, yet still allows reads. Control who can create Pods referencing the PVC, enforce encryption, permissions, and auditing.

### Exercise 29 — When shouldn't a PVC be used?

A stateless API only needs a regenerable cache, while all state lives in a managed database. Does it need an RWX PVC just to run three replicas?

**Answer hint:** No. Use ephemeral storage like `emptyDir` if cache loss is acceptable, or drop local persistence; keep durable state in the dedicated service.

### Exercise 30 — Combined design choice

You are designing a system with: a 3-member database cluster, a 5-replica API frontend, a read-only ML model dataset across many nodes, and batch workers outputting files for multiple consumers. Which storage model fits each?

**Answer hint:** Database: separate RWO/RWOP PVC per member + replication; frontend: stateless or object store; model dataset: ROX/snapshot or container image/object store; batch output: RWX if a POSIX shared filesystem is required, or object storage with idempotency. Verify drivers, topology, consistency, and backups for every choice.

## 17. Operational checklist and summary

### 17.1. Before choosing an access mode

- [ ] Determine whether data **actually needs to survive Pod restarts**.
- [ ] Determine how many **Pods** and **nodes** need to mount **concurrently**.
- [ ] Know whether the workload needs read-only, exclusive write, or multi-writer access.
- [ ] Distinguish RWO's **one node** from RWOP's **one Pod**.
- [ ] Never use RWX to replace database replication or locking.
- [ ] Verify the StorageClass/CSI/backend supports the actual mode.
- [ ] Verify `volumeMode: Filesystem/Block` and its corresponding mount schema.
- [ ] Evaluate node/zone topology, capacity, quotas, snapshots, and encryption.
- [ ] Establish a backup/restore plan; do not treat PVC retention as a backup.
- [ ] Confirm owner/approval for the StorageClass and PVC/volume data.

### 17.2. Before declaring a PVC in a manifest

- [ ] `spec.accessModes` matches actual needs, not just the "broadest mode."
- [ ] `resources.requests.storage` matches realistic usage and quotas.
- [ ] `storageClassName` selects an approved class; understand defaults vs. empty string.
- [ ] `volumeMode` matches filesystem or block device usage.
- [ ] Pod references a **PVC in the same namespace** and mounts at the right path.
- [ ] `volumeMounts.readOnly` is set when containers only need read access.
- [ ] File permissions UID/GID/`fsGroup`/ACLs match CSI/backend capabilities.
- [ ] For StatefulSets, each ordinal uses its own PVC; never accidentally share a data directory.
- [ ] For singleton Deployment + RWOP, plan RollingUpdate/`Recreate`/graceful shutdown.
- [ ] Never commit Secrets or storage credentials inside manifests.

### 17.3. When a Pod is Pending or FailedMount

- [ ] Run `kubectl describe pvc` and read Events; check Bound vs. Pending.
- [ ] Run `kubectl describe pod` to separate FailedScheduling, FailedAttach, and FailedMount.
- [ ] Inspect `spec.nodeName`, PV `nodeAffinity`, and StorageClass binding mode.
- [ ] Inspect PVC/PV `accessModes` and driver capabilities.
- [ ] Check old Pods/nodes using the volume when investigating Multi-Attach.
- [ ] For RWOP, check if another Pod holds the PVC; do not force contender to run concurrently.
- [ ] For RWX, check network share, mount target, permissions, and backend health.
- [ ] Never delete PVs/PVCs, `VolumeAttachment`, or force-detach without a runbook and approval.
- [ ] If the Pod is Running but the app errors, inspect `mountPath`, file permissions, disk usage, and app logs.
- [ ] After fixing, verify the app **can actually read/write the right data**, not just that the PVC is Bound.

### 17.4. When scaling or updating a workload

- [ ] Determine whether new replicas share **one PVC** or get separate PVCs.
- [ ] Evaluate Pod placement across nodes/zones, volume attach limits, and latency.
- [ ] With RWO, never rely on assuming "one Pod" to prevent writer concurrency.
- [ ] With RWOP, never let a new Pod mount before the old owner safely releases it.
- [ ] With RWX, evaluate whether concurrent writes need locks or idempotency.
- [ ] With ROX, define dataset version release and cache invalidation workflows.
- [ ] Monitor PVCs/PVs, CSI metrics, backend IOPS/capacity, and application latency.
- [ ] Have migration/rollback/backup plans before changing storage architecture.
- [ ] Never manually edit PV `accessModes` to "fix the backend" when the driver lacks support.

### 17.5. Final quick-reference table

| Question | Short answer |
| --- | --- |
| **How many Pods can use RWO?** | Possibly **multiple Pods on the same node**; not Pod-exclusive |
| **What is ROX?** | **Multiple nodes reading**, no writer under read-only mode |
| **What is RWX?** | **Multiple nodes reading/writing**, but the app must handle concurrency |
| **What is RWOP?** | **One Pod using the PVC** cluster-wide when CSI supports it |
| **RWO + two nodes writing concurrently?** | Usually blocked; can hit Multi-Attach |
| **`readOnly: true` on volumeMount?** | Makes only the container mount read-only; does not change PVC access mode |
| **PVC Bound = Pod Running?** | No. Scheduling, attach, mount, permissions, and runtime still remain |
| **Which modes does a StorageClass support?** | Must check CSI/provisioner/backend; never guess from name |
| **Does RWOP replace fencing/backups?** | No. It only controls Pod mounting |
| **Does RWX replace database replication?** | No. Shared filesystems differ from replicated state |
| **Keeping a PVC = backup?** | No. Consistent snapshots/backups and restore tests are still needed |

**Conclusion:** PV/PVC access modes describe **how Kubernetes requests and arranges volume usage**, rather than directly determining overall durability, consistency, and data security. **RWO is per node**, **ROX allows multi-node reads**, **RWX allows multi-node reads/writes**, and **RWOP restricts a volume to one Pod** when supported by CSI. Specifically, **RWO does not guarantee a single Pod**, and **RWX does not automatically coordinate two writers**.

In Kubernetes operations, pick modes from **actual data requirements**, verify against **StorageClass/CSI/backend**, check **PVC/PV binding, scheduling, topology, attach/mount, and permissions**, and manage **backups/retention/reclaim**, fencing, and application semantics. During deployments, rolling updates, autoscaling, or troubleshooting stateful workloads, understanding these four access modes helps preserve the cluster's desired state while avoiding mis-mounted volumes, data corruption, and accidental storage deletion.
