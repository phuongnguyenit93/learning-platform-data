# Evaluating Access Modes, Sharing Capabilities, and Volume Attachment Limits

When multiple Pods need to read or write persistent data, selecting the right PersistentVolume (PV), PersistentVolumeClaim (PVC), and access mode directly impacts scheduling, availability, and data consistency. A volume may permit read-write attachment on only one node, allow multiple nodes to read/write concurrently, or restrict access to a single Pod. These differences shape how Deployments and StatefulSets are designed and how workloads behave when Pods move to different nodes.

In Kubernetes, `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod` describe how a volume is requested to be used. They must align with the capabilities of the storage backend and CSI driver. Choosing an access mode based solely on replica count can lead to multi-attach errors, `Pending` Pods, mount failures, or multiple processes writing data in ways the application cannot control.

## Distinguishing Access Mode and Volume Mode

`accessModes` describes how a volume can be accessed across nodes or Pods. `volumeMode` describes whether data is exposed as a filesystem or a raw block device. These two properties answer different questions.

| Property | Question | Common Values |
|---|---|---|
| `accessModes` | With what read/write semantics and node/Pod scope can the volume be mounted? | `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, `ReadWriteOncePod`. |
| `volumeMode` | Is the volume exposed into the container as a filesystem or a block device? | `Filesystem`, `Block`. |

If `volumeMode` is omitted, Kubernetes defaults to `Filesystem`. With `Filesystem`, the volume is typically mounted into a directory inside the container via `volumeMounts`. With `Block`, a raw block device is exposed into the container via `volumeDevices`; the application is responsible for interacting with that device and managing the appropriate data format.

Example of a PVC requesting a filesystem and read/write access from a single node:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-block
```

The PVC requests a 20 GiB volume using a filesystem and `ReadWriteOnce` access mode. The `fast-block` StorageClass must exist and its backing provisioner must support that request. Successful creation of the PVC does not mean the volume has already been provisioned or mounted.

## The Four Primary Access Modes

Kubernetes defines the following access modes:

| Access Mode | Meaning | Common Pattern |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read/write by a single node. Multiple Pods on that same node can still access the volume. | Block disk attached to one node for running a database or stateful workload. |
| `ReadOnlyMany` (ROX) | Volume can be mounted read-only by multiple nodes. | Distributing reference data or static content to multiple nodes. |
| `ReadWriteMany` (RWX) | Volume can be mounted read/write by multiple nodes. | Shared filesystem for multiple replicas needing concurrent access to data. |
| `ReadWriteOncePod` (RWOP) | Volume can be mounted by only a single Pod at a time across the entire cluster. | Workloads requiring volume usage restricted strictly to one Pod. |

### ReadWriteOnce Does Not Mean Single Pod

RWO is often misunderstood as allowing only one Pod to use the volume. Its scope is **one node**. If multiple Pods run on the same node and use the same RWO PVC, they can access the volume simultaneously. If Pods are on different nodes, the storage driver may refuse concurrent read/write attachment and a Pod may encounter a multi-attach error or fail to mount.

Consequently, RWO suits workloads with a single writer node, but it does not by itself ensure only a single process is writing. If multiple Pods on the same node write to a shared filesystem, the application must still manage synchronization and data locking.

### ReadWriteOncePod Restricts to a Single Pod

RWOP is stricter than RWO: only one Pod can use the volume at a time, even if the Pods are on the same node. This mode is useful when protecting a volume from two Pods attaching and writing simultaneously during a rollout or Pod replacement.

RWOP requires volumes provisioned via CSI and must be supported by both the CSI driver and related components. Before selecting it, verify your Kubernetes version and driver compatibility matrix. Do not assume all built-in volume types support RWOP.

### ReadOnlyMany and ReadWriteMany

ROX allows multiple nodes to mount a volume in read-only mode. It fits scenarios where multiple replicas share data that does not change at runtime. If a Pod needs to read from an ROX volume, you can also set `readOnly: true` in `volumeMounts` to express that intent explicitly on the Pod side.

RWX allows multiple nodes to mount a volume read/write concurrently. Backends commonly supporting this model include NFS, CephFS, and certain cloud file storage services. However, RWX support depends on the backend, CSI driver, configuration, and filesystem. Not all block storage supports concurrent writes from multiple nodes.

RWX also does not automatically provide business-level locking or prevent applications from overwriting each other's data. Multiple replicas can see the same filesystem, so the application must use synchronization, file locking, transactions, or coordination protocols suited to the data type.

## Access Modes Are Storage Requests and Signals, Not Application Authorization

Access modes are used when matching PVCs with PVs and expressing how a volume may be used within the storage system's capabilities. They do not replace filesystem permissions, Unix permissions, ACLs, RBAC, or application-layer data protection policies. In particular, access modes do not automatically enforce write protection after a volume is mounted; the backend and actual mount configuration must still ensure read-only enforcement when required for security.

Points to keep in mind:

- A PVC requests an access mode; the selected PV must satisfy that request.
- The StorageClass and provisioner must be able to provision a volume matching the requested mode.
- Access modes do not automatically encrypt data, lock files, or authenticate users inside a container.
- Do not treat `ReadOnlyMany` as complete write authorization control; if a container should only read, set `readOnly: true` on the volume mount and configure appropriate permissions on the backend/filesystem.
- `readOnly: true` in `volumeMounts` enforces that specific mount as read-only, even if the PVC/PV supports read/write.
- Declaring `ReadWriteMany` does not turn a single-node block device into a concurrently writable shared filesystem.

Therefore, consult the storage provider and CSI driver documentation to verify which modes are genuinely supported, along with filesystem, attach, and mount limits.

## How Are PVCs Matched to PVs?

When a PVC is created, Kubernetes looks for a matching PV or asks the StorageClass to dynamically provision a PV. Binding evaluates capacity, access modes, volume mode, StorageClass, and other constraints. For topology-aware volumes, node and zone placement can also influence provisioning or scheduling.

Example of a PV declaring RWO:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: database-pv
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-block
  csi:
    driver: csi.example.com
    volumeHandle: database-volume-001
```

`csi.example.com` and `volumeHandle` are illustrative values. In a real system, the volume must exist and the driver must be properly installed and configured. The `persistentVolumeReclaimPolicy` field specifies how the PV is handled after the PVC is deleted; it is independent of access mode. `Retain` does not make a volume shared, nor does it limit the number of Pods that can use it.

Once a PVC and PV are `Bound`, that only confirms binding succeeded. The volume can still fail during attach, stage, or mount when a Pod is scheduled onto a node.

## Attaching Volumes via CSI: From Attach to Mount

For storage backends requiring attachment, Kubernetes coordinates between the attach/detach controller, CSI controller plugin, kubelet, and CSI node plugin. The general flow is:

1. The scheduler selects a node for the Pod, accounting for volume and topology constraints.
2. The attach/detach controller determines which volume needs to be attached to the node. For CSI drivers supporting attach, the controller calls CSI `ControllerPublishVolume` to instruct the backend to attach the volume.
3. The kubelet on the node coordinates with the CSI node plugin to prepare the volume. The driver may run `NodeStageVolume` to stage the device or filesystem.
4. The CSI node plugin runs `NodePublishVolume` to expose the volume at the mount path used by the Pod.
5. The container runtime starts the container with the volume mounted at `mountPath`.
6. When the Pod leaves the node, Kubernetes and the driver execute unpublish, unstage, and detach according to the volume lifecycle.

```mermaid
flowchart TD
    A[PVC Bound to PV] --> B[Scheduler selects node for Pod]
    B --> C{CSI driver requires attach?}
    C -->|Yes| D[ControllerPublishVolume: attach backend]
    C -->|No| E[Kubelet prepares volume]
    D --> E
    E --> F[NodeStageVolume if used by driver]
    F --> G[NodePublishVolume: mount into Pod]
    G --> H[Container uses volume]
    H --> I[Pod leaves node or is deleted]
    I --> J[NodeUnpublish / NodeUnstage]
    J --> K[ControllerUnpublishVolume if attached]
```

Not every CSI driver needs a separate attach step. A driver can advertise that attach is not required, in which case Kubernetes skips the corresponding attach/detach controller steps. Staging steps also depend on driver implementation. However, every workload still requires the volume to be prepared and published successfully before the container uses it.

`VolumeAttachment` is a cluster-scoped API object used in the attach workflow for volumes requiring controller attach. You can inspect this object to see which node Kubernetes is requesting to attach a volume to and the attachment status. It is not the filesystem mount inside the Pod itself.

## Attachment Limits and Multi-Attach Errors

Many block storage systems allow only one node to attach a volume in read/write mode at a time. When an old Pod has not finished detaching while a new Pod has already been scheduled onto another node, the controller may report a `Multi-Attach` error or the volume may still be in use on the old node.

Common scenario:

1. A database Pod is running on node A using an RWO PVC.
2. Node A loses connectivity or the Pod is replaced.
3. The Deployment/StatefulSet creates a new Pod and the scheduler picks node B.
4. The backend has not finished detaching the volume from node A.
5. The CSI driver rejects attaching the volume to node B, or attachment waits.

Kubernetes must enforce detach/attach ordering compatible with the driver and backend. Detaching can take time if a node is unresponsive, cloud APIs are slow, or the volume is still held open by a process on the old node. Never force-detach a volume that may still have an active writer, as this can cause filesystem corruption or data loss.

Beyond the single-node limit, storage providers may cap the total number of volumes attached per node. A Pod may fail to schedule or fail to mount once a node reaches its device limit. Check quotas per instance type, CSI limits, and the number of system volumes already attached.

## Topology and Volume Placement

Some volumes can only attach within a single zone or a specific set of nodes. For example, a block disk created in `zone-a` can typically attach only to nodes in that zone. Pods using this PVC must be scheduled onto compatible nodes.

A StorageClass can use `volumeBindingMode: WaitForFirstConsumer` to delay volume provisioning/binding until a Pod consumes it. The scheduler can then align node selection with volume topology, preventing disks from being created in a zone unsuitable for the workload.

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: premium
```

The provisioner and parameters in this example are placeholders for a CSI driver. `WaitForFirstConsumer` does not make a volume multi-zone; it only coordinates binding/provisioning timing with scheduling decisions. If a Pod has overly restrictive node affinity or topology constraints, provisioning may still fail to find a valid placement.

For static PVs or volumes with fixed topology, the PV may include `nodeAffinity` restricting which nodes can use it. Inspect PV topology and StorageClass settings before modifying node selectors or moving workloads to another zone.

## Selecting Access Modes by Workload Pattern

### Single-Writer Databases or Workloads

Single-instance databases usually use RWO PVCs backed by block storage. StatefulSet gives each replica its own PVC via `volumeClaimTemplates`, ensuring each Pod has stable volume and data lifecycles. When running a single writer, RWO is generally suitable if supported by the driver.

Example single-replica StatefulSet with an RWO claim template:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
  replicas: 1
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: postgres:16
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 50Gi
```

If the StatefulSet scales up replicas, each ordinal gets its own PVC. This is typically the proper design for database clusters where each instance manages its own data directory. Do not attach the same database data directory to multiple replicas and let processes write concurrently unless the database is explicitly designed for that model.

### Multiple Replicas Reading/Writing a Shared File Set

If multiple Pods across multiple nodes need shared access to a filesystem, choose a backend and CSI driver supporting RWX. Typical examples include NFS or shared file storage services. All replicas can mount the same PVC, though the application must handle concurrency and locking properly.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-content
  namespace: production
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: shared-filesystem
  resources:
    requests:
      storage: 100Gi
```

A Deployment can mount this claim across multiple replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: content-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: content-api
  template:
    metadata:
      labels:
        app: content-api
    spec:
      containers:
        - name: api
          image: registry.example.com/content/api:v1.0.0
          volumeMounts:
            - name: content
              mountPath: /srv/content
      volumes:
        - name: content
          persistentVolumeClaim:
            claimName: shared-content
```

`shared-filesystem` must be configured with a provisioner supporting RWX. An RWX PVC can be mounted by multiple Pods, but performance, cache consistency, file locking, POSIX permissions, and throughput limits depend on the backend. If the application needs transactions or complex data synchronization, a database or object storage may be more appropriate than sharing files directly.

### Distributing Read-Only Data

When multiple nodes need to read the same static data, ROX can be suitable if supported by the backend. A Pod can also mount a volume read-only using `readOnly: true`:

```yaml
volumeMounts:
  - name: reference-data
    mountPath: /opt/reference
    readOnly: true
```

This property applies to the container's mount. It helps prevent accidental writes from that workload, but it does not replace write-permission controls on other clients or on the storage backend.

## Constraints Beyond Access Mode

Access mode is not the only factor determining whether a volume can be used. Consider the following together:

| Constraint | Impact | How to Check |
|---|---|---|
| CSI driver does not support the mode | PVC cannot bind or provisioner rejects the request. | Driver documentation, StorageClass, and PVC events. |
| Node attach limit | Pod cannot attach another volume even if the node has free CPU/RAM. | `VolumeAttachment`, Pod events, and provider/driver limits. |
| Topology/zone | Volume cannot attach to a node in another zone. | PV `nodeAffinity`, StorageClass, node labels, and events. |
| Filesystem semantics | Multiple writers may encounter races, caching issues, or unexpected locking behavior. | Backend documentation, application testing, and lock mechanisms. |
| Capacity and performance | Volume may fill up or fail to achieve needed IOPS/throughput. | PVC/PV capacity, storage metrics, and backend alerts. |
| Filesystem permissions | Container cannot read/write even though the volume mounted. | UID/GID, mode bits, ACLs, `fsGroup`, and application logs. |
| Stale attachment state | New Pod waits for the volume to detach from the previous node. | Events, `VolumeAttachment`, node status, and CSI logs. |
| Incompatible VolumeMode | Application expects a filesystem while PVC provides block, or vice versa. | `volumeMode`, `volumeMounts`, and `volumeDevices`. |

With `Filesystem`, Kubernetes or the CSI driver can format a newly created device using a supported default filesystem. With `Block`, the container receives a raw device and must have an application that understands the block format. You cannot change how it is consumed simply by renaming `mountPath`.

## Diagnosing Attach and Mount Errors

When a Pod stays `Pending` or remains in `ContainerCreating` for a long time, check in order from claim to node:

```bash
# Inspect PVC and PV status
kubectl get pvc -n production
kubectl get pv

# Inspect PVC requests and events
kubectl describe pvc database-data -n production

# Inspect Pod, assigned node, and mount events
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production

# Inspect StorageClass and volume binding mode
kubectl get storageclass
kubectl describe storageclass fast-block

# Inspect VolumeAttachments if the driver uses attach
kubectl get volumeattachment
kubectl describe volumeattachment <attachment-name>
```

Common indicators:

- **PVC `Pending`:** check StorageClass, provisioner, access modes, requested capacity, quotas, and topology.
- **Pod has `FailedAttachVolume` or `Multi-Attach error` events:** check if the volume is still attached to another node, RWO/RWOP rules, old node status, and attach limits.
- **Pod has `FailedMount` event:** check CSI node plugin, filesystem, access permissions, device path, and kubelet/driver logs.
- **Pod is running but application reports permission denied:** check UID/GID, directory permissions, ACLs, and `fsGroup` if applicable.
- **Volume mounts but data is inconsistent:** check writer count, file locking, caching, and actual backend sharing capabilities.

Do not manually delete or edit `VolumeAttachment` objects, PVs, or backend data just to get a Pod running again. Before force-detaching or deleting a volume, confirm no writer remains on the old node and understand the storage provider's recovery policies. Improper actions can cause filesystem corruption or data loss.

## Process for Choosing an Access Mode

When designing a new workload, follow these steps:

1. Determine how many Pods need to access the same volume and whether they can run across multiple nodes.
2. Determine the actual number of writers: a single Pod, a single node, or multiple nodes writing concurrently.
3. Choose the appropriate access mode: RWO for a single node, RWOP for a single Pod, ROX for multiple read-only nodes, RWX for multiple read/write nodes.
4. Verify that the CSI driver and storage backend support that mode, filesystem, topology, and attach pattern.
5. Check node attach limits, quotas, capacity, and performance.
6. Test rollouts, rescheduling, node failures, detach/attach, and recovery before going to production.
7. Design filesystem permissions and application-layer data synchronization mechanisms.

Quick assessment questions:

- If a Pod is replaced on another node, can the volume detach and reattach within an acceptable timeframe?
- If two replicas mount the volume concurrently, does the backend support that model and does the application handle concurrency safely?
- If the volume must have only one writer, should RWOP be used to enforce the constraint at the Pod level?
- If multiple replicas only need to read data, can ROX or a read-only data distribution mechanism be used?
- If the volume is restricted by zone, do the scheduler and StorageClass coordinate to choose nodes in the right topology?

## Key Takeaways

RWO permits read/write from one node and can be used by multiple Pods on the same node; RWOP restricts usage to one Pod; ROX lets multiple nodes read; RWX lets multiple nodes read/write. Actual capabilities depend on the storage backend and CSI driver. Access modes do not replace filesystem permissions or application data synchronization mechanisms.

Successful PVC binding does not guarantee the volume can be attached and mounted. Account for topology, attach limits, detach state, filesystem/block mode, and access permissions. When troubleshooting errors, trace PVC, PV, Pod, events, and VolumeAttachments to pinpoint whether the issue lies in provisioning, attaching, staging, mounting, or how the application consumes the data.
