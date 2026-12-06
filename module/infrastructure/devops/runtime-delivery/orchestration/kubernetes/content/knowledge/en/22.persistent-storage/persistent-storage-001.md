# Relationship Between PersistentVolume, PersistentVolumeClaim, and StorageClass

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners explore Kubernetes orchestration mechanisms from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Workload deployment, updates, monitoring, and troubleshooting must follow **desired state** and **safe operations** principles.

In the **Persistent Storage** chapter, we focus on the three most important objects of the Kubernetes volume provisioning model:

- **PersistentVolume (PV)**: a provisioned storage resource or representation of a volume available for use in the cluster.
- **PersistentVolumeClaim (PVC)**: a storage request from a workload, declaring the required capacity and properties.
- **StorageClass (SC)**: describes a **storage class/tier** and how volumes are dynamically provisioned, along with related policies.

After this lesson, you will be able to:

1. Accurately describe the **Pod → PVC → PV → storage backend** relationship and the role of StorageClass.
2. Distinguish **static provisioning** from **dynamic provisioning**, and understand the role of the CSI driver/external provisioner.
3. Explain how a PVC is bound to a PV based on capacity, access modes, volume mode, StorageClass, and other constraints.
4. Interpret `Pending`, `Bound`, `Released`, and `Available` states of PVs/PVCs in the appropriate context.
5. Distinguish `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod`, and avoid treating an access mode as a UNIX permission or data security policy.
6. Understand `reclaimPolicy`, `volumeBindingMode`, `allowVolumeExpansion`, topology, and the difference between deleting a Pod, PVC, or PV versus deleting actual data.
7. Practice creating a PVC and Pod on a **platform-approved** StorageClass, writing data, recreating the Pod, and observing that the data persists.
8. Analyze PVC Pending issues, attach/mount failures, Multi-Attach, insufficient capacity, wrong StorageClass, and the risk of accidental volume deletion.

> **Safety Principle:** This lab uses only one dedicated namespace and **one new volume containing no real data** on an authorized lab cluster. Do not modify or delete existing PVCs, PVs, StorageClasses, or volumes belonging to production. For a StorageClass with `reclaimPolicy: Delete`, **deleting a PVC can delete the storage backend and unrecoverable data**. Do not perform cleanup operations before confirming the reclaim policy and data owner.

## 1. Why is persistent storage needed?

A container can write files to its filesystem. However, when a container is recreated, a Pod is replaced, or an image changes, the container's writable layer **is not a reliable persistent data store**.

Kubernetes has several different volume types:

| Type | Typical purpose | Survives Pod deletion? |
| --- | --- | --- |
| Container writable filesystem | Temporary files, short-lived cache | **Not guaranteed**, tied to container lifecycle |
| `emptyDir` | Share files between containers in the **same Pod**, scratch/cache | Usually **no**: contents are lost when the Pod is removed from the node |
| `configMap` / `secret` volume | Provide configuration or sensitive data | Object source independent of Pod, **not an application data disk** |
| `persistentVolumeClaim` volume | Application data that needs to survive Pod replacement | **Possible**, depending on PV/backend and claim lifecycle |
| `hostPath` | Access host paths for special cases | Tied to the node, carries security risks; **not a default production PV option** |

For example, consider a database writing transaction logs to the container filesystem. If a Deployment rollout replaces the old Pod without suitable storage, data can be lost. The standard design is for the application to mount a volume via a PVC so data exists **independently of the Pod's lifetime**.

**However, "persistent" does not mean "immortal":** data can still be lost if the volume is deleted by the reclaim policy, the backend fails, an operator overwrites it, the application corrupts the data, or there is no backup. PV/PVC help manage storage lifecycle; they **do not replace backups, replication, snapshots, and a disaster recovery plan**.

### 1.1. Overview diagram

```mermaid
flowchart LR
    POD["Pod\nmount /data"]
    PVC["PVC data-claim\nnamespace app"]
    PV["PV pvc-abc...\ncluster-scoped"]
    BACK["Storage backend\nCSI block/file/network volume"]
    SC["StorageClass fast-ssd\nprovisioner + parameters"]
    CSI["CSI controller/node components\nprovision, attach, mount"]
    POD -->|"volumes.persistentVolumeClaim.claimName"| PVC
    PVC -->|"Bound: volumeName"| PV
    PV -->|"CSI volume handle / driver"| BACK
    PVC -. "storageClassName" .-> SC
    SC -->|"dynamic provisioning"| CSI
    CSI --> BACK
```

**Read the diagram carefully:** A Pod typically references a **PVC**, not a PV directly in its manifest. A PVC binds to **one PV**, and the PV represents the backend resource. A StorageClass is not a mounted volume; it provides the provisioning policy/method and certain settings for the storage tier.

## 2. PersistentVolume (PV): cluster-level storage resource

A PV is a **cluster-scoped** Kubernetes resource. It represents a volume with declared characteristics, such as:

- `spec.capacity.storage`: advertised capacity.
- `spec.accessModes`: access modes supported/advertised by the PV.
- `spec.volumeMode`: `Filesystem` or `Block`.
- `spec.storageClassName`: associated storage class.
- `spec.persistentVolumeReclaimPolicy`: policy after the claim is released.
- `spec.csi` or other volume source configuration: driver and actual volume identifier.
- `spec.nodeAffinity`: location constraints for PVs requiring specific topology/nodes.

### 2.1. Static PV example — for structural explanation only

```yaml
# STRUCTURAL ILLUSTRATION: do not apply without a real storage server.
apiVersion: v1
kind: PersistentVolume
metadata:
  name: shared-data-pv
spec:
  capacity:
    storage: 10Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  storageClassName: shared-nfs
  nfs:
    server: 192.0.2.50
    path: /exports/shared-data
```

Explanation:

- `shared-data-pv` is the PV name **cluster-wide**; it has no `metadata.namespace`.
- `10Gi` is the advertised capacity; the actual backend must have corresponding storage capability.
- `ReadWriteMany` is an access mode that the backend/driver must support.
- `Retain` means that after the claim is deleted, Kubernetes **does not automatically delete the backend data** under that reclaim policy.
- `shared-nfs` is the class name used to match with PVCs; Kubernetes does not install an NFS server for you.
- `192.0.2.50` belongs to the documentation address range, not an active NFS server.

**Do not apply this NFS PV just to test:** Kubernetes does not create an NFS server, configure exports, or verify backups for you. You need a real NFS system, network security, proper mount/UID/GID permissions, and accurate PV parameters. Many production deployments should use a platform-supported **CSI driver** rather than legacy/static volume source configurations copied from a tutorial.

### 2.2. A PV is a declarative object, not the data itself

View PVs:

```bash
kubectl get pv
kubectl describe pv PV_NAME
kubectl get pv PV_NAME -o yaml
```

Kubernetes stores metadata about the volume and binding; the actual data resides on the storage backend. Deleting a PV object does not necessarily mean the backend was deleted in every scenario, and conversely a backend can fail even while the PV object still reports `Bound`.

That is why three layers must be distinguished:

1. **Kubernetes PV/PVC API state**.
2. **CSI controller/kubelet attach/mount state**.
3. **Storage backend data state**, including snapshots, replication, integrity, permissions, and backups.

A `kubectl get pv` command only shows the first layer.

## 3. PersistentVolumeClaim (PVC): application storage request

A PVC is a **namespaced** resource. Application developers declare their requirements without necessarily knowing backend volume IDs, NFS paths, or cloud APIs.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-claim
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
  storageClassName: fast-ssd
```

This manifest is an example; it **only works** if namespace `app` exists, StorageClass `fast-ssd` is configured (or a matching static PV exists), and the provisioning mechanism can satisfy the request.

### 3.1. Key fields to read on a PVC

| Field | Meaning | Common misconceptions |
| --- | --- | --- |
| `metadata.name` | Claim name within the namespace | Not the PV name or backend disk name |
| `metadata.namespace` | Scope of the claim | Pods in another namespace cannot mount this PVC using only `claimName` |
| `accessModes` | Requested volume access pattern | Not UNIX permissions 0644/0755 and does not replace RBAC |
| `resources.requests.storage` | Minimum requested capacity | Not current filesystem space usage |
| `storageClassName` | Selects a storage class or matches a PV of that class | Does not prove the class is installed/working |
| `volumeMode` | `Filesystem` or `Block` | Must be compatible with the PV and how the Pod uses it |
| `volumeName` | Specifies a PV name when pre-binding is needed | Wrong name/class/capacity can leave the PVC Pending |
| `selector` | Selects PVs with matching labels in certain static provisioning cases | Typically not used with simple dynamic provisioning |
| `dataSource` / `dataSourceRef` | Used in cases creating from a supported snapshot/clone/source | Requires corresponding CSI driver, API, and permissions |

### 3.2. Requested capacity is `storage`, not `memory`

```yaml
resources:
  requests:
    storage: 5Gi
```

Do not confuse this with container resources:

```yaml
resources:
  requests:
    memory: 512Mi
    cpu: 250m
```

Container memory is handled by the scheduler/kubelet as compute resources; PVC capacity is managed through volume binding/provisioning. A Pod with a 5Gi storage volume **does not mean the Pod receives an extra 5Gi of RAM**.

### 3.3. One PVC typically binds to exactly one PV

The standard binding relationship is **1 PVC ↔ 1 PV**:

```text
PVC app/data-claim  -- Bound --> PV pvc-1234...
PVC app/log-claim   -- Bound --> PV pvc-5678...
```

A PV already bound to one PVC does not automatically bind to a second PVC just because it has remaining capacity. For example, a 100Gi PV bound to a 10Gi claim **does not leave 90Gi available to be claimed by another PVC** under normal binding mechanics.

**Multiple Pods can share one PVC** if the access mode and backend allow it; that is **different** from multiple PVCs binding to the same PV. Do not take `ReadWriteMany` as proof that you can create multiple independent PVCs pointing to the same PV via automatic binding.

## 4. StorageClass (SC): describing storage tier and provisioning policy

A StorageClass is a **cluster-scoped** resource, typically managed by the platform team. It can specify:

- `provisioner`: CSI driver/external provisioner or corresponding implementation.
- `parameters`: backend parameters, such as disk type, tier, filesystem, or encryption policy.
- `reclaimPolicy`: default reclaim policy for **dynamic PVs created from the class**.
- `volumeBindingMode`: whether to provision/bind the volume immediately or wait for the first consuming Pod.
- `allowVolumeExpansion`: whether volume size increase requests are permitted when the driver supports it.
- `mountOptions` and `allowedTopologies` if needed.

### 4.1. Illustrative StorageClass example

```yaml
# DO NOT APPLY: provisioner and parameters are examples only;
# values must come from the platform's real CSI driver.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.net
parameters:
  storageTier: ssd
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

In the manifest above:

1. `provisioner: csi.example.net` is **not** a real CSI driver installed on your cluster. Kubernetes does not automatically install a driver with this name.
2. `storageTier: ssd` only illustrates how parameters are passed. Key/value names are **driver-specific**.
3. `reclaimPolicy: Delete` can cause the backend volume to be deleted when the PVC/PV completes its reclaim lifecycle. It is not suitable for every type of data.
4. `WaitForFirstConsumer` defers placement decisions until the scheduler evaluates a Pod using the PVC.
5. `allowVolumeExpansion: true` permits expansion requests under policy; driver/backend support for the actual operation is still required.

**Storage tier does not guarantee performance.** A name like `fast-ssd` is chosen by operators and carries no inherent IOPS/throughput or availability SLA. You must read the storage backend documentation, check quotas and topology, and benchmark real workloads.

### 4.2. StorageClass is not a shared volume

If three PVCs all specify `storageClassName: fast-ssd`:

```text
PVC A --SC fast-ssd--> PV A --> backend volume A
PVC B --SC fast-ssd--> PV B --> backend volume B
PVC C --SC fast-ssd--> PV C --> backend volume C
```

With typical dynamic provisioning, each PVC creates a **separate** PV/backend volume. Three claims using the same class do not automatically share files or data. To share data, you need an appropriate backend/access mode and claim design.

### 4.3. Default StorageClass

A cluster can have a **default StorageClass**, typically marked with an annotation:

```yaml
metadata:
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
```

Check with:

```bash
kubectl get storageclass
kubectl get storageclass -o yaml
```

A PVC that does not specify `storageClassName` can be assigned the default StorageClass via admission; in certain cases where a PVC lacks a class, Kubernetes also has a mechanism to retroactively assign the default once a default class appears. Inspect the **actual PVC after admission** rather than inferring from the source file.

Distinguish:

```yaml
# Field omitted: may be assigned the default StorageClass.
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
```

from:

```yaml
# Explicit empty string value: do not use the default StorageClass.
spec:
  storageClassName: ""
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
```

`storageClassName: ""` is typically used when you want to bind to a PV **not belonging to any StorageClass** and want to avoid default dynamic provisioning. This is an intentional choice; do not add it to every PVC and then wonder why dynamic provisioning does not run.

### 4.4. Who manages StorageClasses?

StorageClasses are cluster-scoped and affect cost, data security, encryption, topology, reclaim policy, and disk creation capabilities. In a multi-tenant system:

- **Platform/storage team** typically manages StorageClasses and CSI drivers.
- **Application team** selects an approved class, appropriate size, and access mode.
- **Security/compliance** evaluates encryption, key management, retention, and deletion.
- **FinOps/operations** monitors orphaned volumes, quotas, capacity, and cost.

Do not create a "super-fast" StorageClass using parameters copied from a blog and apply it to a production cluster without understanding the CSI driver.

## 5. Static provisioning and dynamic provisioning

### 5.1. Static provisioning: PV exists beforehand

Flow:

```mermaid
flowchart LR
    Admin["Admin prepares backend volume\nand creates PV"]
    PV["PV Available"]
    PVC["PVC requests\nmatching class/capacity/accessMode"]
    Bind["PV controller binds"]
    Pod["Pod mounts PVC"]
    Admin --> PV
    PV --> Bind
    PVC --> Bind
    Bind --> Pod
```

An operator creates a PV representing an existing volume. When a PVC with compatible requirements appears, the system can select the PV and bind them.

Commonly used when:

- An existing volume/dataset must be brought into Kubernetes.
- Data lifecycle needs to be managed separately from the application.
- The storage backend does not support suitable dynamic provisioning.
- Explicit control over volume identity, topology, or retention is required.

Drawbacks: requires manual backend/capacity provisioning and inventory management, involves more steps, and is prone to mismatches.

### 5.2. Dynamic provisioning: PVC triggers PV/backend creation

Typical flow:

```mermaid
flowchart TD
    PVC["PVC requests 5Gi\nstorageClassName: fast-ssd"]
    SC["StorageClass\nCSI provisioner, parameters"]
    CSI["CSI external-provisioner\nand CSI driver"]
    B["Storage backend\ncreates volume"]
    PV["Kubernetes PV is created\nand bound to PVC"]
    POD["Pod uses PVC"]
    PVC --> SC --> CSI --> B
    CSI --> PV
    PV -->|"Bind"| PVC
    POD -->|"claimName"| PVC
```

In a standard dynamic provisioning flow:

1. The user creates a PVC.
2. Kubernetes identifies the claim's StorageClass/provisioner.
3. The external provisioner/CSI driver coordinates creation of the backend volume.
4. A PV is created with the volume details and normally bound to that PVC.
5. A Pod references the PVC; kubelet/CSI node plugin coordinates mounting or exposing the block device to the container.

Steps can occur in a different order when `volumeBindingMode: WaitForFirstConsumer`, because node/topology selection is deferred.

### 5.3. Comparison

| Criterion | Static PV | Dynamic PV |
| --- | --- | --- |
| Who creates the initial backend? | Admin or external system | Provisioner/CSI driver on PVC request |
| When does the PV appear? | Can exist **before** the PVC | Typically created from the PVC request |
| Is a StorageClass required? | Optional depending on class matching | Typically **requires a class with a valid provisioner** |
| Consistency | Depends on manual pre-provisioning | Easy to automate by policy |
| Control over existing data | Explicit when specifying a particular PV | Requires driver import/clone/snapshot features to use existing data |
| Cleanup risk | Depends on reclaim policy and backend | Pay special attention to `Delete` default on many classes |

**Dynamic does not mean always faster or more durable.** It is a **provisioning method**, not an IOPS rating, resilience guarantee, or encryption level.

## 6. Under what conditions is a PVC bound to a PV?

When selecting a suitable PV (especially in static provisioning), Kubernetes matches the request's properties against available volumes:

1. **Capacity:** `PV.spec.capacity.storage` satisfies **at least** `PVC.spec.resources.requests.storage`.
2. **Access modes:** the PV supports the access modes requested by the PVC.
3. **Volume mode:** `Filesystem` and `Block` must match the request.
4. **StorageClass:** class names must match according to claim/PV semantics.
5. **Label selector:** if the PVC specifies a `selector`, the PV must have matching labels.
6. **Binding/reservation:** the PV is not already reserved for another incompatible claim.
7. **Topology/volume binding:** for topology-aware storage, the scheduler/driver must also pick a node and zone that can access the volume.

### 6.1. Larger capacity is not automatically split

```text
PV: 20Gi, ReadWriteOnce, class fast-ssd
PVC A: requests 5Gi, ReadWriteOnce, class fast-ssd

If A binds to the 20Gi PV:
  - A is bound to the **entire PV**.
  - No leftover 15Gi PV is automatically created for PVC B.
  - Filesystem usage and capacity reporting depend on the backend.
```

Do not plan capacity by calculating `20Gi - 5Gi = 15Gi` and assuming Kubernetes can automatically bind another claim to the "remainder."

### 6.2. Pre-binding with `volumeName`

When a PVC needs to use **a known PV**, you can declare:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: import-data
  namespace: app
spec:
  storageClassName: ""
  volumeName: existing-pv
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
```

This is an **illustrative example**; it is only valid in practice when a matching `existing-pv` exists and is not bound to a conflicting claim. Pre-binding can reserve/select a specific volume, but it does not bypass all class/capacity/access/volume mode checks, and topology can still block the Pod later.

Do not set `volumeName` to another team's PV to test. A PV containing real data must have an owner, backups, and dedicated import/reclaim procedures.

### 6.3. Reservation with `PV.spec.claimRef`

On the PV side, an operator can also use `claimRef` to reserve a PV for a specific PVC. When reusing a PV with reclaim policy `Retain`, `claimRef` may still hold information from the deleted claim; the PV does not automatically become Available for new claims.

**Do not arbitrarily clear `claimRef`** while the volume still contains data. Doing so can allow another claim to bind to the old dataset, causing privacy breaches or data overwrites. Reuse requires confirmation, backup/sanitization, and ownership procedures.

## 7. AccessModes: how a volume is used, not chmod

Access mode is an important Kubernetes attribute when selecting or provisioning a volume.

| Mode | Abbreviation | Meaning at Kubernetes level | Notes |
| --- | --- | --- | --- |
| `ReadWriteOnce` | RWO | Volume can be mounted **read-write by a single node** at a time | **Does not mean a single Pod**: multiple Pods on the same node can use it depending on driver/backend |
| `ReadOnlyMany` | ROX | Multiple nodes can mount the volume **read-only** | Backend/driver must support it; Pods must mount readOnly properly |
| `ReadWriteMany` | RWX | Multiple nodes can mount the volume **read-write** | Suitable for shared filesystems, but does not guarantee concurrency safety |
| `ReadWriteOncePod` | RWOP | Volume is restricted to **a single Pod** cluster-wide | Applies to CSI volumes and requires sufficient CSI component versions/features |

**RWO is "once per node," not "once per Pod."** If you need to ensure a PVC is used by only one Pod in Kubernetes, consider `ReadWriteOncePod` when supported by CSI/platform, rather than assuming RWO provides that boundary.

### 7.1. Typical errors from misunderstanding access modes

- Requesting `ReadWriteMany` from a class that only provisions RWO block disks: the PVC may stay `Pending` because no matching volume is available.
- Using an RWO PVC for multiple Pods across **multiple nodes**: can cause **Multi-Attach** or mount conflicts.
- Running two database writers simultaneously against an RWX filesystem: being able to mount **does not mean the database supports multi-writer**.
- Confusing `ReadOnlyMany` with Kubernetes checking every API update: access mode is not an access-control policy replacing POSIX ACL/UID/GID or application permissions.

### 7.2. Access mode does not guarantee support across all drivers

A StorageClass named `shared` does not automatically guarantee RWX. You must check:

- Backend type: block, network filesystem, distributed storage.
- CSI driver and supported access modes.
- Node OS, filesystem, and mount options.
- Scaling/attach strategy across multiple nodes or zones.
- Data integrity, locking, backup, and failure conditions.

`kubectl get storageclass` has no standard "accessModesSupported" field listing every driver's full capabilities. This information typically comes from the **platform's CSI/backend documentation** and actual testing.

### 7.3. Relationship with Deployment/StatefulSet

A **Deployment** sharing a single RWO PVC across multiple replicas can run into issues when replicas are scheduled on different nodes. If a workload is a stateful database with per-replica state, **StatefulSet + volumeClaimTemplates** is usually more appropriate: each ordinal gets its own PVC, with lifecycle/retention rules configured per version.

Do not set `replicas: 3` on a Deployment pointing to the same RWO claim and assume three Pods each have three separate disks.

## 8. VolumeMode: Filesystem and Block

### 8.1. Filesystem (common)

With `volumeMode: Filesystem`, a Pod typically mounts the volume at a path, such as `/data`.

```yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-claim
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
```

This is a **Pod spec snippet**. The system coordinates attach/mount/formatting according to the volume backend and CSI driver configuration; not all volumes support identical filesystems or mount options.

### 8.2. Raw Block

With `volumeMode: Block`, a Pod uses `volumeDevices` instead of `volumeMounts`:

```yaml
# ILLUSTRATIVE SNIPPET: use only with a Block PVC and an app supporting raw devices.
spec:
  volumes:
    - name: raw-disk
      persistentVolumeClaim:
        claimName: raw-disk-claim
  containers:
    - name: app
      image: your-approved-block-aware-image:version
      volumeDevices:
        - name: raw-disk
          devicePath: /dev/xvdb
```

Raw Block does not automatically create a filesystem or mount path. The application must understand block devices, permissions, and safe write rules; operations like creating a filesystem/`mkfs` **can destroy data**. Do not experiment with raw block on production volumes.

### 8.3. Do not swap `volumeMounts` and `volumeDevices`

A PVC with `volumeMode: Block` is not meant to be mounted as a `/data` folder using `volumeMounts`. Conversely, sharing a folder requires an appropriate Filesystem PVC. Check `PVC.spec.volumeMode` and `PV.spec.volumeMode` before troubleshooting mount failures.

## 9. Attaching a PVC to a Pod: namespaced reference

A Pod in namespace `app` using a PVC in the same namespace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: data-reader
  namespace: app
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          cat /data/marker.txt
      volumeMounts:
        - name: app-data
          mountPath: /data
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
  volumes:
    - name: app-data
      persistentVolumeClaim:
        claimName: data-claim
        readOnly: true
```

**Prerequisites:** PVC `app/data-claim` must exist, be Bound or capable of provisioning/binding, and support the mount mode. This example is not a manifest that works immediately on every cluster.

### 9.1. PVCs cannot be referenced directly across namespaces

A Pod in namespace `frontend` cannot simply set `claimName: data-claim` to use PVC `database/data-claim`. `claimName` is resolved within the **Pod's namespace**.

This helps manage namespaced lifecycles and permissions, but it **is not a complete storage security boundary**. If the same backend is exported/embedded into multiple volumes or applications share credentials, data isolation still depends on CSI/backend, IAM, encryption, and filesystem permissions.

### 9.2. File permissions inside the container

A successful mount does not guarantee the user inside the container has write permission:

- Backend UID/GID and folder permissions may not match.
- Some volumes support `fsGroup` or ownership-changing mechanisms, while others handle them differently.
- NFS may have `root_squash`, ACLs, and UID/GID mapping.
- `readOnly` in a Pod volume mount differs from ROX/RWO access modes on the PV.

**Do not fix `Permission denied` with `privileged: true` or `chmod -R 777` on volumes with real data.** Verify ownership, securityContext, mount options, and CSI behavior according to your runbook.

## 10. VolumeBindingMode and topology-aware scheduling

A StorageClass typically specifies:

```yaml
volumeBindingMode: Immediate
```

or:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

### 10.1. Immediate

With `Immediate`, binding/provisioning typically occurs **when the PVC is created** (if conditions are met), before a Pod exists.

Advantage: the claim can become Bound early. Risk on zone/node-constrained storage: the volume may be created in a location where the Pod cannot later be scheduled because the Pod has different node affinity/topology constraints.

### 10.2. WaitForFirstConsumer

With `WaitForFirstConsumer`, Kubernetes waits for the first Pod using the PVC to appear and be evaluated by the scheduler, then determines volume binding/provisioning based on the topology of **the node where the Pod can run**.

```mermaid
flowchart TD
    A["PVC Pending\nStorageClass WaitForFirstConsumer"]
    B["Pod references PVC"]
    C["Scheduler evaluates CPU/RAM,\naffinity, taints, and storage topology"]
    D["Selects suitable node/zone"]
    E["CSI provisions/binds PV\nin matching topology"]
    F["Pod can attach/mount volume"]
    A --> B --> C --> D --> E --> F
```

Common point of confusion: **PVC Pending before a Pod exists can be normal behavior** with `WaitForFirstConsumer`, not automatically a driver error. If it remains Pending after a Pod is created, check Events and topology.

### 10.3. Do not use `spec.nodeName` to force scheduling with WaitForFirstConsumer

If a Pod directly declares:

```yaml
spec:
  nodeName: worker-a
```

the Pod can **bypass the normal scheduler**, preventing the deferred binding/provisioning process of `WaitForFirstConsumer` from running as expected; the PVC may stay Pending. When node constraints are needed, consider `nodeSelector` or node affinity so the scheduler still selects a valid node.

### 10.4. PV nodeAffinity and zone conflict

An existing PV can be restricted to a node or zone:

```yaml
# PV snippet with zone constraint
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

If a Pod must run in zone-b, the scheduler can report `volume node affinity conflict`. Do not fake node/zone labels to force a mount: you must redesign placement, select a suitable volume, or **safely migrate data** according to storage procedures.

## 11. PV/PVC lifecycle and reclaim policies

### 11.1. Phases to know

| Resource | Common phase | Basic meaning |
| --- | --- | --- |
| PVC | `Pending` | Not yet bound to a PV; may be waiting for provisioner/scheduler or hitting an error |
| PVC | `Bound` | Bound to a PV | Does not guarantee the Pod can mount it or that data is healthy |
| PVC | `Lost` | Claim has a critical issue with its corresponding PV | Requires detailed inspection; avoid uncontrolled writes |
| PV | `Available` | PV can be bound to a matching claim | Still subject to capacity, mode, class, and selector |
| PV | `Bound` | PV is bound to a PVC | One PV is not automatically shared across multiple PVCs |
| PV | `Released` | Old claim was deleted; volume awaits reclaim/reuse handling | **May still contain old data** |
| PV | `Failed` | System failed during reclaim or a related state transition | Needs driver/backend investigation |

States change **asynchronously**; a single `kubectl get pvc` right after applying is not enough to conclude success or failure.

### 11.2. ReclaimPolicy: Delete and Retain

`persistentVolumeReclaimPolicy` on the **PV** determines how the PV/backend is handled after the claim is deleted under Kubernetes mechanics:

| Policy | Operational meaning | Risk |
| --- | --- | --- |
| `Delete` | Typically deletes the PV object and instructs the storage provisioner to delete the backend volume | **Data loss** if a PVC is deleted unintentionally |
| `Retain` | Keeps the PV/backend data for an admin to process/reuse under policy | Incurs lingering cost; risks exposing old data if rebound improperly |
| `Recycle` | Historical policy, no longer suitable for modern governance | Do not build new designs around it |

**Very important:** `StorageClass.reclaimPolicy` is used to set the **initial value on dynamically provisioned PVs**. When a volume already exists, check the **actual `PV.spec.persistentVolumeReclaimPolicy`**; do not inspect the current StorageClass and infer backwards for an older PV.

### 11.3. Deleting a Pod differs from deleting a PVC

Suppose:

```text
Pod web-0 --> PVC app-data --> PV pvc-xyz --> disk volume-123
```

Different actions have very different effects:

1. **Deleting the Pod:** the Pod disappears, while the PVC/PV and backend volume typically remain; a controller may create another Pod.
2. **Deleting the Deployment:** standalone PVCs are usually not automatically deleted just because a Deployment is deleted; this depends on other tools or cleanup workflows.
3. **Deleting the PVC:** breaks the claim binding; may trigger `Delete` or keep it via `Retain`, depending on the PV/backend and protection state.
4. **Deleting the PV:** affects the cluster object and may interact with CSI/finalizers/reclaim mechanisms. Never treat this as a harmless operation.
5. **Deleting the storage backend disk from the cloud console:** Kubernetes may still show PV/PVC as Bound, yet Pod mounts fail or data is already gone.

**There is no universal rule that "deleting a Pod deletes data" or "deleting a PV never deletes data."** Always check the reclaim policy and CSI/backend behavior.

### 11.4. PVC/PV protection and finalizers

Kubernetes protects PVCs actively used by Pods and PVs currently bound using corresponding finalizers; CSI also uses finalizers related to backend deletion. Therefore:

- Deleting a PVC can leave the object in `Terminating` until no Pod is using it.
- Deleting a PV/volume may have to wait for the CSI controller to finish backend operations.
- **Do not forcibly remove finalizers** just to make an object disappear without understanding backend state: this can orphan volumes or break data cleanup guarantees.

If deletion hangs, inspect Pods using the PVC, VolumeAttachments/CSI logs per your permissions, finalizers, and storage backend health before modifying metadata.

### 11.5. Retain: reusing a volume does not mean the data is wiped

With `Retain`, a PV can transition to `Released` and still retain the old `claimRef`. Reclaiming/rebinding requires:

1. Confirming data ownership and reuse authorization.
2. Taking backups/snapshots or archiving per policy.
3. Checking that no Pod still mounts the volume.
4. Sanitizing data when switching tenants, or intentionally keeping data if performing recovery.
5. Updating PV/claim reservation **according to the runbook**, rather than randomly clearing `claimRef`.
6. Verifying data integrity and filesystem permissions after mounting.

Kubernetes does not automatically "wipe data clean" on a Retain PV before someone else can read it. This is a governance and security issue, not merely a YAML setting.

## 12. Expanding PVC capacity and its limitations

A StorageClass with:

```yaml
allowVolumeExpansion: true
```

can allow increasing a PVC's storage request when **the CSI driver/backend and other conditions support it**.

Example from 5Gi to 8Gi:

```bash
# ILLUSTRATION ONLY: this operation changes cost/capacity.
kubectl patch pvc data-claim -n app \
  --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"8Gi"}}}}'
```

**Do not run the command above on a PVC with real data without backups and change approval.**

### 12.1. Expansion does not always complete instantaneously

The process can involve:

1. The new PVC request is accepted by the API.
2. The controller/CSI backend expands the block volume.
3. The node/kubelet or driver expands the filesystem when conditions are met.
4. PVC status reflects actual capacity and relevant conditions.

In some cases, the backend is already larger, but the filesystem has not yet been fully resized or requires a mount/restart action depending on the driver. Read `PVC.status.capacity` and Events rather than trusting only `spec.resources.requests.storage`.

### 12.2. Shrinking a PVC is usually not supported directly

Do not assume you can shrink from 8Gi down to 5Gi just by patching. Shrinking a block device or filesystem can be complex or unsupported by the API/driver. To reduce costs, you usually must **create a new smaller volume, migrate data with verified backups**, and then decommission the old volume per runbook.

### 12.3. Capacity and quotas

A namespace can be subject to a `ResourceQuota` on PVC count or total requested storage per class. Cloud accounts and storage backends also have their own quotas, volume count limits, IOPS quotas, and capacity constraints.

A `Pending` PVC may be caused by **quotas** rather than missing PVs; if admission rejects creating the claim, the PVC object will not even exist. Inspect both Events and `kubectl apply` output.

## 13. CSI driver and orchestration responsibilities

The **Container Storage Interface (CSI)** allows storage providers to integrate with Kubernetes via controller and node components. Related operations include provisioning/deletion, attach/detach when needed, staging/publishing volumes to nodes, expansion, and snapshots/clones when supported by the driver.

```mermaid
flowchart LR
    A["PVC / Pod / PV"]
    AP["Kubernetes controllers\nscheduler + kubelet"]
    EC["CSI external controllers\nprovisioner, attacher, resizer..."]
    NC["CSI node plugin\nmount / publish volume"]
    B["Storage backend\ncloud disk / filesystem"]
    A --> AP
    AP --> EC --> B
    AP --> NC --> B
```

Not all CSI drivers require **attach** in the same way. Network filesystems or certain volume types can differ from single-node block disks. Capabilities such as snapshots, clones, online expansion, topology, access modes, and encryption are **driver/backend-specific**.

### 13.1. Distinguishing layers during troubleshooting

| Layer | Signal | Where to look for root cause |
| --- | --- | --- |
| API/admission | PVC creation rejected, quota, invalid schema | `kubectl apply`, ResourceQuota, Events |
| Binding/provisioning | PVC Pending, `ProvisioningFailed`, missing StorageClass | `describe pvc`, SC, CSI provisioner |
| Scheduling/topology | Pod Pending, `volume node affinity conflict` | `describe pod`, PV affinity, SC binding mode |
| Attach | Node selected for Pod but volume fails to attach, Multi-Attach | Pod Events, VolumeAttachment, CSI controller |
| Mount/filesystem | `FailedMount`, mount timeout, filesystem error | Pod Events, CSI node plugin, storage node |
| Permissions | `Permission denied` inside container | UID/GID, `fsGroup`, NFS ACL/backend |
| Application/data | Database corruption, I/O error, high latency | App logs/metrics, backend diagnostics, backup/replication |

**A Bound PVC does not prove the Pod has mounted the volume or that the application has read/write permissions.** Binding is only one step in the operational chain.

### 13.2. Checking driver/StorageClass within your permissions

```bash
kubectl get storageclass
kubectl describe storageclass STORAGE_CLASS_NAME
kubectl get csidrivers
kubectl get pvc -A
```

In a shared cluster, read metadata within your granted permissions; do not enumerate or inspect volume data from other namespaces unnecessarily. The CSI controller may run in a platform-managed namespace or system deployment; **do not restart CSI DaemonSets** to fix a Pending PVC without evidence.

## 14. Practice A — Inspecting PV/PVC/StorageClass relationships without modifying the cluster

This section is **read-only**. If your account lacks permissions to view cluster-scoped PVs/StorageClasses, ask the platform team for approved parameters rather than escalating privileges arbitrarily.

### 14.1. Confirm context and storage classes

```bash
kubectl config current-context
kubectl cluster-info
kubectl get storageclass
kubectl get storageclass -o wide
```

Observe:

- StorageClass names and which class, if any, is marked default.
- `PROVISIONER`: the actual CSI driver/provisioner.
- `RECLAIMPOLICY`: parameter on the StorageClass.
- `VOLUMEBINDINGMODE`: `Immediate` or `WaitForFirstConsumer`.
- `ALLOWVOLUMEEXPANSION`: whether enabled or not.

**Do not select a class just because it shows `(default)`.** Default classes can use expensive storage or `Delete` policies unsuitable for data that must be retained.

### 14.2. Read an authorized StorageClass

```bash
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
kubectl describe storageclass STORAGE_CLASS_NAME
```

Answer before creating a PVC:

1. Which driver/provisioner actually runs it?
2. Does the StorageClass require any topology or zone?
3. What reclaim policy are provisioned volumes given?
4. Are there team quota or cost limits?
5. Which of RWO/RWX/RWOP does the driver support?
6. Are auto-expansion, snapshots/backups, and encryption suitable?

### 14.3. Inspect existing PVs and PVCs in an authorized namespace

```bash
kubectl get pvc -n YOUR_NAMESPACE
kubectl get pvc -n YOUR_NAMESPACE -o wide
```

If you know a claim you are permitted to inspect:

```bash
kubectl describe pvc YOUR_CLAIM -n YOUR_NAMESPACE
kubectl get pvc YOUR_CLAIM -n YOUR_NAMESPACE -o yaml
```

The PVC has `spec.volumeName` indicating the bound or pre-bound PV. If you have permissions:

```bash
kubectl describe pv PV_NAME
```

Cross-check the fields:

| PVC | PV or StorageClass |
| --- | --- |
| `PVC.metadata.namespace/name` | `PV.spec.claimRef.namespace/name` |
| `PVC.spec.volumeName` | `PV.metadata.name` |
| `PVC.spec.storageClassName` | `PV.spec.storageClassName` and `SC.metadata.name` |
| `PVC.spec.resources.requests.storage` | `PV.spec.capacity.storage` |
| `PVC.spec.accessModes` | `PV.spec.accessModes` |
| `PVC.spec.volumeMode` | `PV.spec.volumeMode` |
| `PVC.status.phase=Bound` | `PV.status.phase=Bound` when consistent |
| — | `PV.spec.persistentVolumeReclaimPolicy` must be checked before cleanup |

This is how you **trace actual relationships** without accessing data files from another workload.

## 15. Practice B — New PVC, Pod writing data, and Pod recreated

This section involves **creating and deleting resources**; run it only on a lab cluster/namespace that you own. The goal is to demonstrate that data on a PVC can survive Pod lifecycles.

### 15.1. Prerequisites to confirm beforehand

- An **active CSI StorageClass** approved by the platform for creating small lab volumes.
- The StorageClass supports `ReadWriteOnce`, `Filesystem`, and at least `1Gi` capacity within your current quota.
- The cluster has suitable Linux nodes, can pull image `busybox:1.36`, and the CSI node plugin is healthy.
- **Reclaim policy and cost/data deletion consequences** are verified. The newly created volume will contain only a lab string, no real data.
- If the StorageClass uses `WaitForFirstConsumer`, understand that the PVC may remain Pending until a Pod is created.
- No NetworkPolicy or admission control prevents the lab Pod from starting, or the platform has provided compatible configuration.

Check the cluster and verify the namespace is unused:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace pv-pvc-lab
```

Only if namespace `pv-pvc-lab` **does not exist** and you are authorized:

```bash
kubectl create namespace pv-pvc-lab
```

If the name already belongs to another group, pick another unique lab name and replace **every** occurrence of `pv-pvc-lab` in the manifests and commands. **Do not reuse or delete another team's namespace.**

### 15.2. Create a new PVC using a real StorageClass

Create `pvc-lab.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lesson-data
  namespace: pv-pvc-lab
  labels:
    lesson: persistent-storage
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**You must replace** `REPLACE_WITH_APPROVED_STORAGE_CLASS` with a **real, approved** StorageClass name. Do not apply the placeholder as-is. Check the class with:

```bash
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
```

If the cluster uses an approved default StorageClass, you may **omit the entire `storageClassName` field** in the manifest to use the default. However, do not change it to `storageClassName: ""` — that has a different meaning.

Apply after editing:

```bash
kubectl apply --dry-run=server -f pvc-lab.yaml
kubectl apply -f pvc-lab.yaml

kubectl get pvc lesson-data -n pv-pvc-lab -o wide
kubectl describe pvc lesson-data -n pv-pvc-lab
```

Possible results:

- `Bound`: the dynamic provisioner created/bound a PV, or the claim bound to a matching static PV.
- `Pending`: can be normal when the class uses `WaitForFirstConsumer` and **no Pod exists yet**, or indicates another provisioning/quota/class error.

Read Events to tell the difference. Do not repeatedly delete and recreate the PVC if it is simply waiting on topology scheduling.

### 15.3. Create a Pod mounting the PVC and writing a marker

Create `pod-volume-lab.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-lab-pod
  namespace: pv-pvc-lab
  labels:
    lesson: persistent-storage
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          if [ ! -f /data/marker.txt ]; then
            printf 'persistent-volume-lab\n' > /data/marker.txt
          fi
          echo "Marker content:"
          cat /data/marker.txt
          exec sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lesson-data
```

Notes:

1. The Pod **does not reference the PV directly**; it only knows PVC `lesson-data`.
2. Both the Pod and claim are in the same namespace `pv-pvc-lab`.
3. The Pod creates `marker.txt` **only if the file does not already exist**, avoiding overwriting it upon recreation.
4. No `hostPath`, `privileged`, host network, or Kubernetes API permissions are used.
5. Only a single Pod uses the RWO PVC; do not test two concurrent writers.
6. The `sleep 3600` container may exit after an hour and restart per policy; PVC contents remain independent of the container lifecycle.

Apply:

```bash
kubectl apply --dry-run=server -f pod-volume-lab.yaml
kubectl apply -f pod-volume-lab.yaml
kubectl get pod volume-lab-pod -n pv-pvc-lab -o wide
kubectl describe pod volume-lab-pod -n pv-pvc-lab
```

If the PVC uses `WaitForFirstConsumer`, observe it transition from Pending to Bound after the scheduler processes the Pod:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab
kubectl get pv
kubectl get pod volume-lab-pod -n pv-pvc-lab -o wide
```

Wait for the Pod to become Ready (if conditions are met):

```bash
kubectl wait --for=condition=Ready pod/volume-lab-pod \
  -n pv-pvc-lab --timeout=180s
```

If not Ready, inspect `describe pod` and `describe pvc`. A Pod remaining in `ContainerCreating` may be due to attach/mount or image pull; do not assume the file has been written to the PVC.

### 15.4. Verify saved data

```bash
kubectl exec -n pv-pvc-lab volume-lab-pod -- \
  cat /data/marker.txt

kubectl get pvc lesson-data -n pv-pvc-lab -o yaml
```

Expected:

```text
persistent-volume-lab
```

Read `PVC.spec.volumeName` to find the corresponding PV:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

If you have PV permissions:

```bash
kubectl describe pv PV_NAME
```

Verify the PV `claimRef` against the lab PVC. Dynamically created PVs typically contain metadata/CSI volume handles managed by the provisioner; **do not copy volume handles into public docs or chats** if your organization treats them as internal infrastructure metadata.

### 15.5. Delete **only the Pod** and recreate it

This is the key step to see that **Pod lifecycle ≠ PVC lifecycle**.

```bash
# Delete only the lab Pod, DO NOT delete the PVC.
kubectl delete pod volume-lab-pod -n pv-pvc-lab \
  --wait=true

# The PVC must still exist in the namespace.
kubectl get pvc lesson-data -n pv-pvc-lab
```

Recreate from the same manifest:

```bash
kubectl apply -f pod-volume-lab.yaml
kubectl wait --for=condition=Ready pod/volume-lab-pod \
  -n pv-pvc-lab --timeout=180s

kubectl exec -n pv-pvc-lab volume-lab-pod -- \
  cat /data/marker.txt
```

Expect the file to still be present:

```text
persistent-volume-lab
```

If the new Pod is scheduled to another node and the backend is an RWO block disk, CSI must properly detach/attach; there may be a delay. `RWO` does not permit simultaneous read-write mounts on multiple nodes. Do not force-detach disks in production to speed up a lab.

### 15.6. What was and was not proven

| Observation | What is proven | What is **not** proven |
| --- | --- | --- |
| PVC becomes `Bound` | Kubernetes linked the PVC to a PV | Mount/read/write definitely works |
| Pod `Ready`, file read succeeds | Mount path and minimal I/O work | Backend survives disk/zone failure |
| Pod deleted, PVC still `Bound` | Claim exists independently of the Pod | Data survives if the PVC is deleted |
| New Pod reads the marker | Data survives Pod replacement in this test | Backups, snapshots, replication, or RPO/RTO meet requirements |

**This lab must not be treated as a disaster recovery test.** Reading a marker once on the same volume is not enough to prove recoverability if a backend or region fails.

### 15.7. Lab cleanup: check reclaim policy **before deleting the PVC**

Before cleaning up:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab -o wide
kubectl get pvc lesson-data -n pv-pvc-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Get the PV name from the output (replace `PV_NAME` with the actual value), then:

```bash
kubectl get pv PV_NAME \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl describe pv PV_NAME
```

**Only when** you are certain the volume is an empty/disposable lab volume and backend deletion is authorized, run:

```bash
kubectl delete pod volume-lab-pod -n pv-pvc-lab \
  --wait=true

# WARNING: if PV reclaimPolicy=Delete, this operation may
# delete the backend volume and lab data.
kubectl delete pvc lesson-data -n pv-pvc-lab
```

If the PV uses `Retain`, deleting the PVC may leave behind a **Released PV and an existing backend volume incurring costs**. Work with the platform/storage team to reclaim it properly — **do not manually delete PVs or finalizers just to "make things look clean."**

After confirming no resources or data need to be kept:

```bash
# Delete the namespace only if you created it yourself and it holds no other data.
kubectl delete namespace pv-pvc-lab
```

**Never delete a namespace before checking PVC/PV reclaim policies.** Deleting a namespace deletes all namespaced resources inside it, including any PVCs, and can trigger unexpected deletions.

## 16. Troubleshooting: claim Pending, Pod Pending, FailedAttach, and FailedMount

### 16.1. Basic inspection workflow

```bash
kubectl config current-context
kubectl get pvc -n NAMESPACE -o wide
kubectl describe pvc CLAIM_NAME -n NAMESPACE
kubectl get pods -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get storageclass
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If you know the PV and have permissions:

```bash
kubectl get pv PV_NAME -o yaml
kubectl describe pv PV_NAME
```

Isolate failures by **stage**: admission → PVC binding/provisioning → scheduler → attach → mount → application I/O.

### 16.2. PVC Pending: not yet bound

| Symptom | Possibility | Next action |
| --- | --- | --- |
| `storageclass.storage.k8s.io ... not found` | PVC references a non-existent StorageClass | Verify the approved SC name |
| `no persistent volumes available for this claim` | No matching static PV, or dynamic provisioning did not run | Check class, capacity, access/volume modes, selectors |
| Event `waiting for first consumer` | `WaitForFirstConsumer` has no Pod evaluated by scheduler yet | Create/inspect Pod using the PVC and node constraints |
| `ProvisioningFailed` | CSI provisioner/backend rejected or errored | Check quotas, topology, driver, backend events per permissions |
| Needs RWX but class only supports RWO | Access mode/backend incompatibility | Choose a class/filesystem supporting RWX or redesign |
| Requests 1Ti on a tier lacking capacity | Backend out of capacity/quota | Adjust request reasonably or increase capacity with approval |
| PVC has `selector` but dynamic provisioning does not occur | Selectors typically target PVs with matching labels; dynamic provisioning does not run as expected depending on case | Review binding requirements; remove selector if unneeded |
| PVC lacks class and no default exists | No class/provisioner selected | Identify available class, static PV, or default policy |
| `storageClassName: ""` | Intentionally opts out of default SC | Confirm a matching classless PV exists |

**A Pending PVC is a state**, not proof of an error on its own. An Event like "waiting for first consumer" is an important clue that **creating the Pod** is the next step, not deleting the PVC.

### 16.3. Pod Pending: volume and scheduler

Example Event:

```text
Warning  FailedScheduling  0/3 nodes are available:
3 node(s) had volume node affinity conflict.
```

This is an **example**; exact wording varies by scheduler version and storage driver. If the PV is restricted to zone A while Pod node affinity requires zone B, no node satisfies both. Check:

- `PV.spec.nodeAffinity`.
- `SC.volumeBindingMode`, `allowedTopologies` if present.
- Pod `nodeSelector`, node affinity, tolerations, and CPU/memory requests.
- Actual node/zone labels.

Do not alter node labels "to make them match" without migrating data. Storage topology is a **physical constraint**, not mere metadata.

### 16.4. Multi-Attach

Example:

```text
Warning  FailedAttachVolume  Multi-Attach error for volume ...
```

Commonly occurs when:

- An RWO block disk PVC is attached to node A, while a new Pod requires a read-write mount on node B.
- The old Pod has not finished stopping/detaching, yet the rollout placed the new Pod on another node.
- The driver/backend enforces single-node attach limits by design.

Troubleshooting steps:

1. Check which Pods reference the claim and which nodes they are scheduled on.
2. Check whether the old Pod is `Terminating`/waiting to detach.
3. Inspect volume attachment events/controller per permissions.
4. Wait for safe detach/attach or fix rollout/stateful workload design.
5. If multiple nodes need concurrent writes, choose a **true RWX** backend/access mode or another data architecture.

**Never force-detach a volume still used by a writer**: this can cause corruption or data loss.

### 16.5. FailedMount or timeout

A Pod has `spec.nodeName` and a Bound PVC, yet remains in `ContainerCreating` with `FailedMount`:

- CSI node plugin is not running on the node.
- Device/volume attachment is incomplete.
- Driver, filesystem, mount options, or backend credentials failed.
- Node lacks connectivity to NFS/storage network.
- Data/filesystem is corrupted.

Only with proper permissions and runbook guidance should you inspect CSI node/controller logs, `VolumeAttachment`, and backend diagnostics. Do not restart kubelet, CSI DaemonSets, or delete finalizers in production on your own.

### 16.6. Permission denied after successful mount

If a container sees `/data` but cannot write:

```text
sh: can't create /data/file: Permission denied
```

this may be an issue with **POSIX permissions, UID/GID, `fsGroup`, SELinux/AppArmor, read-only mounts, or backend ACLs**. It is distinct from PVC Pending and `FailedAttachVolume`.

Check:

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

If permitted, inspect ownership/modes inside the container and CSI/backend policies. Avoid using root containers or `chmod 777` as a workaround; doing so can expose data to other processes.

### 16.7. PVC stuck in Terminating

A claim stuck in `Terminating` may still be used by a Pod or waiting on CSI cleanup. Before intervening:

1. Find Pods referencing the PVC in the namespace.
2. Verify whether an owner/controller keeps recreating the Pod.
3. Inspect the PV reclaim policy and finalizers.
4. Check CSI/backend, failed operations, and data protection.
5. Only perform metadata repairs when a runbook provides a procedure ensuring backend state safety.

Do not remove `kubernetes.io/pvc-protection` or CSI finalizers just to make the object disappear from `kubectl get`.

## 17. Misconceptions that easily cause data loss

| Misconception | Reality | Consequence if misunderstood |
| --- | --- | --- |
| "PV and PVC are the same object." | PV is cluster-scoped, PVC is namespaced, and they normally bind 1:1 | Editing/deleting the wrong object |
| "StorageClass is a mounted disk." | SC describes the tier/provisioning method; PV/backend is the volume | Flawed provisioning design |
| "PVCs using `fast-ssd` mean all Pods share a disk." | Different PVCs normally create separate PVs/backends | Data does not appear as expected |
| "If a Pod is lost, the PVC is always lost." | PVCs usually exist independently of Pod lifetime | Creating extra volumes or losing recovery path |
| "Deleting a PVC does not delete the disk." | `Delete` can delete the backend | **Data loss** |
| "A PV with `Retain` means the data is backed up." | Retain only keeps the volume for manual handling | No DR/backup |
| "`ReadWriteOnce` means only one Pod." | RWO primarily restricts to **one node** | Unwanted multi-writer or misunderstood attach |
| "`ReadWriteMany` guarantees multi-writer databases." | RWX is mount capability, not a concurrency protocol | Data corruption |
| "PVC Bound means the application can read and write." | Binding does not guarantee attach/mount/permissions | Incidents missed |
| "PVC Pending is immediately an error." | `WaitForFirstConsumer` may intentionally wait for a Pod | Unnecessary delete/recreate loops |
| "Using `spec.nodeName` helps WFFC volumes bind faster." | Bypassing the scheduler can prevent binding from running | Pod/PVC stuck |
| "A 100Gi PV bound to 10Gi leaves 90Gi for another claim." | Excess capacity is not split across other PVC bindings | Incorrect capacity planning |
| "Having `allowVolumeExpansion` allows shrinking size." | Expansion means growing; shrinking is not directly supported | Risk of data destruction |
| "Current StorageClass is `Retain`, so all old PVs are Retain." | Check the policy on the **actual PV** | Accidental data deletion |
| "Changing zone labels moves the disk to another zone." | Storage topology is a physical constraint | Mount/availability errors |
| "Deleting a PVC and reapplying it finds the old data." | A new dynamic claim can provision a **new, empty** volume | Lost data linkage |
| "`chmod -R 777` fixes all permission errors." | ACL/SELinux/root_squash/driver rules still apply | Data leakage |
| "Namespaces guarantee absolute volume data isolation." | Requires CSI/backend/IAM/encryption/ACLs | Incomplete threat model |

## 18. Safe operations: protecting data, cost, and desired state

### 18.1. Do not entrust data lifecycle to Pod cleanup commands

In GitOps or Helm, a PVC may be declared alongside an application, but how release uninstall/prune handles claims depends on the tool and configuration. Never assume:

- "Helm uninstall always keeps PVCs."
- "GitOps prune is always safe."
- "Deleting a StatefulSet always deletes all PVCs."
- "Setting `Retain` on a StorageClass today fixes all existing PVs."

Inspect **manifests**, `PV.reclaimPolicy`, PVC retention policies for StatefulSets, operator hooks/finalizers, and backup procedures. For StatefulSets, automatic PVC deletion policies on scale-down or StatefulSet deletion **depend on API/version/config**, so review them carefully before enabling.

### 18.2. Access control for managing PVs/SCs/CSIs

PVs and StorageClasses are cluster-scoped resources; users with broad permissions can affect storage across multiple tenants. A typical responsibility model:

- App developers can create PVCs in their namespace within approved quotas/classes.
- Platform team manages StorageClasses, CSI controllers, and driver settings.
- Storage owners manage risky PV imports, reclaims, and resizes.
- Security/compliance manages encryption, keys, data retention, and access reviews.

Do not grant cluster-admin just so an application team can create PVCs. Use appropriate RBAC, ResourceQuotas, and admission policies.

### 18.3. Perform independent backups/snapshots

Snapshots (when supported by CSI) are useful for local rollback/backups, but **snapshots are not automatically equivalent to backups isolated from failure domains**. When evaluating RPO/RTO, consider:

- Configuring VolumeSnapshotClass/driver support and proper permissions.
- Application consistency: flush, quiesce, database-aware backup, or freeze as required.
- Storing copies outside the same failure domain/region when DR requires it.
- Testing **restores** and verifying data; do not just check that the snapshot object is Ready.
- Enforcing snapshot protection policies, encryption, expiration, and delete permissions.

Never perform a destructive restore onto a production PVC with active writers just to test.

### 18.4. Monitor actual usage

A PVC with `requests.storage: 10Gi` does not mean the filesystem is using 10Gi. Metrics to monitor:

- Total/used/available filesystem capacity via kubelet/CSI metrics if available.
- Backend IOPS, throughput, latency, and queue depth.
- Volume attach/mount errors and CSI operation latency.
- Long-Pending PVCs, lingering Released PVs, and reclaim failures.
- Cost of unused volumes, disks, and snapshots.
- Data integrity/replication status when supported by the backend.

Do not wait for `DiskPressure` on a node to discover that a database PVC is full; local ephemeral storage and persistent volumes are separate scopes.

### 18.5. Rollback and StorageClass change plans

Changing an application's StorageClass **does not automatically migrate data from old PVCs** to another backend. Many PVC/StorageClass fields have update restrictions or do not trigger re-provisioning.

A migration procedure usually requires:

1. Creating a new volume/PVC using the new class.
2. Backing up/snapshotting/cloning or syncing data via an appropriate method.
3. Stopping/quiescing writers if consistency is required.
4. Switching the Pod template/claimName or StatefulSet via a supported workflow.
5. Verifying the application, data, and performance.
6. Keeping a rollback plan and a safe retention window for the old volume.
7. Deleting the old PVC/PV only after data owner confirmation.

Do not patch `storageClassName` on a Bound PVC and expect the backend volume disk tier to convert automatically.

## 19. Checklist before creating or deleting a PVC

- [ ] Verified context, namespace, workload owner, and data value.
- [ ] Distinguished **cluster-scoped PV**, **namespaced PVC**, and **cluster-scoped StorageClass**.
- [ ] Understand that Pods reference PVCs via `claimName`, not PVs directly in typical Pod specs.
- [ ] Distinguished static and dynamic provisioning, and identified the real CSI driver/provisioner.
- [ ] StorageClass is approved and has sufficient quota/capacity for the request.
- [ ] Confirmed default class if used; understand `storageClassName: ""` avoids the default.
- [ ] `requests.storage`, accessModes, and volumeMode match the actual backend.
- [ ] Do not treat RWO as exclusive to one Pod; consider RWOP when needed and supported by CSI.
- [ ] Do not assume RWX solves application synchronization or consistency.
- [ ] Evaluated `volumeBindingMode` and node/zone topology before creating Pods.
- [ ] Do not use `spec.nodeName` to bypass the scheduler when `WaitForFirstConsumer` is needed.
- [ ] Verified PVC/PV binding, `PV.spec.claimRef`, and `PVC.spec.volumeName`.
- [ ] Checked `PV.spec.persistentVolumeReclaimPolicy` **on the actual PV**, not just on the StorageClass.
- [ ] Have verified backups/snapshots/restore tests if data is important.
- [ ] Do not force-delete Pods using a volume or strip finalizers without verifying attach/detach state.
- [ ] Verified application mount/read/write permissions via UID/GID/ACL; avoid unjustified root access.
- [ ] For multi-replica workloads, checked attach limits, multi-node access, and StatefulSet/Deployment patterns.
- [ ] If expanding, confirmed `allowVolumeExpansion` and CSI support, and monitored both controller resize and filesystem resize.
- [ ] If changing class/volume, planned **data migration**, not just renaming the SC.
- [ ] Configured monitoring for capacity/latency, VolumeAttachment/CSI failures, and orphaned volume costs.
- [ ] Synced all changes to GitOps/Helm/Operator with a safe rollback plan.
- [ ] Restricted cleanup commands to lab/explicitly authorized resources; never delete production PVCs.

## 20. Self-check questions

1. In the chain Pod → PVC → PV → storage backend, which objects are namespaced and which are cluster-scoped?
2. Is a StorageClass a physical volume that a Pod mounts directly?
3. At which step does static provisioning differ from dynamic provisioning?
4. If a PVC requests 5Gi and binds to a 20Gi PV, can the remaining 15Gi be automatically used to bind a second PVC?
5. How does `storageClassName: ""` differ from omitting `storageClassName`?
6. Why can a `Pending` PVC be normal when a StorageClass uses `WaitForFirstConsumer`?
7. Why can setting `spec.nodeName` directly disrupt deferred binding?
8. Which attributes are matched when a PVC binds to a PV?
9. Is `ReadWriteOnce` a per-node or per-Pod limit?
10. When should you consider `ReadWriteOncePod`? What CSI conditions apply?
11. Why does `ReadWriteMany` not guarantee a database can safely run multiple writers?
12. How does `volumeMode: Filesystem` differ from `volumeMode: Block` in how a Pod uses the volume?
13. Can a PVC in namespace `frontend` be directly mounted by a Pod in namespace `payments` using `claimName`?
14. Why can a Pod that is deleted and recreated still see data on a PVC?
15. What happens when deleting a PVC whose PV has `persistentVolumeReclaimPolicy: Delete`?
16. With `Retain`, does a `Released` PV mean its data has been wiped clean?
17. Why must you check the reclaim policy on the actual PV rather than just the current SC?
18. Does a `Bound` PVC prove that a Pod has successfully attached/mounted it?
19. What usually causes a `Multi-Attach` error with an RWO block volume?
20. Why should you never force-detach a volume with an active writer?
21. Does `allowVolumeExpansion: true` mean you can always shrink a PVC's size?
22. When a PV is only usable in zone A but the Pod must run in zone B, how should you handle it?
23. Why might a StorageClass with the same name in two clusters have different performance or reclaim behavior?
24. What role does the CSI driver play in provisioning, attaching, and mounting?
25. Why is a filesystem reporting `Permission denied` not necessarily a binding error?
26. If a PVC stays `Terminating` for a long time, why shouldn't you manually delete its finalizers?
27. Is a snapshot always a complete backup outside the failure domain?
28. Why can't you change `storageClassName` on a Bound PVC to move data to a new disk tier?
29. What did the Pod recreation lab prove, and what did it not prove about disaster recovery?
30. Before running `kubectl delete namespace` on a namespace with PVCs, what is the most critical safety check?

**Answer hints:** (1) PVC/Pod are namespaced, PV/StorageClass are cluster-scoped; (2) no; (3) whether the PV/backend is pre-provisioned or provisioned on demand by a provisioner for the PVC; (4) no; (5) explicit empty avoids the default, whereas an omitted field can receive the default; (6) waiting for Pod/scheduler to select topology; (7) bypasses the scheduler so binding is not triggered properly; (8) capacity, mode, access modes, class, selector/binding/topology; (9) one node, not automatically one Pod; (10) when single-Pod access is needed and the CSI driver supports it; (11) filesystem concurrency differs from database protocols; (12) mounting a directory versus a raw block device; (13) no; (14) PVC/PV lifecycle is independent of Pod lifetime; (15) can delete the backend and data; (16) no; (17) SC only sets the initial default for dynamic PVs; (18) no; (19) volume is still attached to the old node while the Pod needs another node; (20) risk of corruption; (21) no; (22) adjust topology validly or migrate storage safely; (23) different provisioners/parameters; (24) integrates backend storage with Kubernetes; (25) may be filesystem permissions/ACLs; (26) may be protecting data/backend cleanup; (27) no; (28) requires migration/cloning/backup; (29) data survives Pod replacement, DR not verified; (30) inspect existing PVCs, PV reclaim policies, owners, and backups.

## Summary

**PersistentVolume, PersistentVolumeClaim, and StorageClass are three layers with distinct responsibilities.** A PV represents storage at the cluster level; a PVC is a namespaced request from an application and typically binds **one-to-one** with a PV; a StorageClass describes a storage tier and how volumes are provisioned, usually via CSI. Pods consume storage by mounting a **PVC in the same namespace**, without needing to know the exact backend volume ID.

With **static provisioning**, the PV/backend exists beforehand; with **dynamic provisioning**, the PVC triggers a provisioner to create a volume when conditions allow. Both depend on access modes, capacity, volume mode, class, topology, and binding policies. `WaitForFirstConsumer` helps coordinate storage topology with the scheduler; `PVC Bound` still does not prove a Pod can mount/read/write.

Operationally, the most critical lesson is **never equate Pod lifecycle with data lifecycle**. Deleting a Pod usually leaves the PVC intact, but **deleting a PVC backed by a PV with reclaim policy `Delete` can delete the backend data**. `Retain` keeps the data for manual administration, but is not a backup. Always inspect the actual PVC/PV/StorageClass, check CSI/scheduler/Events, test restores, monitor capacity, and follow approved cleanup procedures to achieve **truly reliable and safe** persistent storage.
