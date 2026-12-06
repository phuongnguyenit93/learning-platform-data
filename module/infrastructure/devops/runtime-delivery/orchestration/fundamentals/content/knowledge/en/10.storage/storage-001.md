# Distinguishing Container Writable Layers, Ephemeral Storage, and Persistent Volumes

A Kubernetes Pod can create files in a container's filesystem, use a temporary directory to exchange data between containers, or store data that needs to survive after the Pod is replaced. These three needs have different lifecycles. If important data is mistakenly written to the container's writable layer or `emptyDir`, the data may disappear when the container or Pod is recreated.

Kubernetes provides multiple storage mechanisms: container image layers and writable layers, node local ephemeral storage, volumes bound to the Pod lifecycle, and PersistentVolumes (PVs) managed through PersistentVolumeClaims (PVCs). Understanding the boundaries of each type helps you choose the right place to store caches, temporary files, logs, shared data, and business data.

## 1. Three Storage Layers to Distinguish

| Storage Layer | Examples | Data Lifecycle | Suitable For |
| --- | --- | --- | --- |
| Container writable layer | Files an application writes to the container filesystem outside any volume mount | Tied to a single container creation; lost when the container is recreated | Process-private temporary files, regenerable data |
| Pod/node ephemeral storage | `emptyDir` on node disk, container logs, writable layers | May survive container restarts within the same Pod; usually lost when the Pod is deleted from the node or recreated | Caches, scratch space, intermediate data, local logs |
| Persistent volume | PVC bound to a PV, CSI-provisioned volume | Can survive after the Pod is deleted; depends on the claim, reclaim policy, and storage system | Databases, business files, recoverable data |

Not every volume is persistent. `emptyDir`, ConfigMap, Secret, and certain temporary volumes have lifecycles tied to the Pod. The term "volume" simply refers to a way of exposing a data source into a container's filesystem; to make data survive across the Pod lifecycle, you must choose the appropriate volume type and storage policy.

## 2. Container Filesystem: Image Layers and Writable Layer

A container image is typically built from multiple filesystem layers. Image layers are used in read-only mode. When the runtime creates a container, it adds a separate **writable layer** so the process can create, modify, or delete files in the container's filesystem.

For example, if an image contains `/app/config.yaml` and a process writes `/tmp/result.json`, that change usually resides in the container's writable layer unless the path is mounted from a volume.

```mermaid
flowchart TB
    subgraph C[Filesystem of a container]
        W[Container writable layer]
        I3[Image layer 3 - read-only]
        I2[Image layer 2 - read-only]
        I1[Image layer 1 - read-only]
        W --- I3
        I3 --- I2
        I2 --- I1
    end
    V[Mounted volume] --> M[Mount path in container]
```

Image layers can be shared across multiple containers on a node depending on the runtime mechanism, but the writable layer belongs to each individual container. Another container in the same Pod does not automatically see files located in the first container's writable layer. To share files, containers need to mount the same volume.

### How Long Does the Writable Layer Last?

The writable layer is tied to the container instance. When a container exits and the kubelet asks the runtime to create a new container in the same Pod, the new container gets a fresh writable layer. The Pod may keep the same UID, IP, and volumes, but changes that existed only in the old writable layer are not retained.

When a Pod is deleted or recreated on another node, the old writable layer is not transferred to the new Pod either. Image layers may still remain in the node's cache, but the image cache is not a place to store application data.

### Do Not Use the Writable Layer to Store Data That Must Be Kept

The following data should not exist only in the writable layer:

- User-uploaded files that need to be downloaded again after a Pod restart.
- Database files, transaction logs, or business data.
- Generated reports that have not yet been transferred to another storage system.
- Files that need to be read by a sidecar container or another Pod.

The writable layer is suitable for process-private temporary files, files that can be regenerated from the image or another data source, and data that does not need to be shared. If an application needs to write persistent data, mount a PVC or push the data to an external storage service.

## 3. Ephemeral Storage: Temporary Data on the Node

Kubernetes refers to local storage with a temporary lifecycle as **ephemeral storage**. Under common node configurations, consumers of local ephemeral storage include:

- The container's writable layer.
- Logs written by containers to stdout/stderr and stored locally on the node.
- `emptyDir` volumes using the node's filesystem.

This data typically consumes the node's disk space. It has no guarantee of surviving after a Pod is replaced or a node is lost. Local ephemeral storage must be distinguished from persistent volumes provisioned by an external storage system.

### emptyDir

`emptyDir` is a temporary volume created when a Pod is assigned to a node. The volume exists for as long as the Pod remains on that node and is shared among containers in the Pod if they mount it together. Data in an `emptyDir` persists across a container restart within the Pod, but is deleted when the Pod is removed from the node.

For example, a data-processing container writes intermediate files to `/work`; a sidecar reads the same directory to send results to object storage:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  restartPolicy: OnFailure
  containers:
    - name: generator
      image: example.com/reports/generator:1.0
      volumeMounts:
        - name: work
          mountPath: /work
    - name: uploader
      image: example.com/reports/uploader:1.0
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 2Gi
```

Both containers see the same contents at `/work`. If `generator` exits with an error and is restarted by the kubelet under `OnFailure`, the data already written to `emptyDir` remains available for the new run or for `uploader` to use. When the `report-worker` Pod finishes and is deleted, this volume is reclaimed as well.

`sizeLimit` sets a capacity limit for `emptyDir`; actual usable capacity still depends on the node's filesystem and resources. You should not treat `emptyDir` as an independent disk with guaranteed capacity.

### Memory-Backed emptyDir (tmpfs)

You can specify `emptyDir.medium: Memory` to use tmpfs:

```yaml
volumes:
  - name: shared-memory
    emptyDir:
      medium: Memory
      sizeLimit: 512Mi
```

This volume stores data in memory rather than on persistent disk. Its contents still have a lifecycle tied to the Pod, and the space consumed counts toward the memory usage of the container writing the data. If `sizeLimit` is not set, usage may be bounded by the memory limits applied to the Pod/node according to configuration. Use tmpfs for temporary data requiring high speed, but account for it in your RAM budget and avoid unexpectedly writing large amounts of data.

### Other Ephemeral Volumes

| Type | Purpose | Lifecycle |
| --- | --- | --- |
| `configMap` | Provides configuration from a ConfigMap | Updated via the projection mechanism; not an application data store |
| `secret` | Provides sensitive data to containers | Managed by Kubernetes; not a replacement for business data storage |
| `projected` | Combines multiple sources such as Secret, ConfigMap, and service account tokens into one directory | Follows the lifecycle and update mechanism of each source |
| `emptyDir` | Temporary data shared within a Pod | Deleted when the Pod leaves the node |
| CSI ephemeral volume | Temporary volume created by a CSI driver on Pod demand | Lifecycle tied to the Pod as supported by the driver |

Configuration volumes can be mounted as files, but they are not PersistentVolumes. They serve to inject configuration or credentials into a container, not to store files created by the application over the long term.

## 4. Managing Ephemeral Storage Capacity

Nodes have finite disk capacity. If a container writes too many logs, its writable layer grows rapidly, or `emptyDir` is left unbounded, the node may enter a `DiskPressure` state. The kubelet may evict Pods under its eviction policy to protect the node.

Kubernetes lets you specify requests and limits for `ephemeral-storage` just like other resources:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: batch-api
  template:
    metadata:
      labels:
        app: batch-api
    spec:
      containers:
        - name: api
          image: example.com/batch/api:1.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
              ephemeral-storage: 1Gi
            limits:
              cpu: "1"
              memory: 512Mi
              ephemeral-storage: 3Gi
```

`requests.ephemeral-storage` is used by the scheduler to evaluate whether a Pod can be placed on a node. `limits.ephemeral-storage` limits the amount of local ephemeral storage a container is allowed to consume according to kubelet enforcement mechanisms. When the limit is exceeded, the kubelet may evict the Pod. This is not a quota for PVCs and does not limit the capacity of persistent network volumes.

For an `emptyDir` volume, you can declare a separate `sizeLimit`. You must account for writable layers, logs, and `emptyDir` volumes together in total node disk capacity. Log rotation, temporary file cleanup, and cache size bounds help prevent exhausting disk space.

### DiskPressure and Eviction

The kubelet monitors signals such as filesystem space, inodes, and ephemeral storage usage. When eviction thresholds are exceeded, the node may transition to the `DiskPressure` condition and the kubelet may evict Pods. An evicted Pod enters a terminated state; the Deployment or StatefulSet controller may create a replacement Pod, but the old Pod's local temporary files are not carried over to the new Pod.

The kubelet prioritizes eviction based on whether usage exceeds requests, Pod priority, relative usage compared to requests, and configured eviction thresholds. QoS class relates to how a Pod is protected for resources, but it does not replace these eviction criteria. Therefore, sensible requests/limits and temporary data cleanup are part of workload design, not just storage optimization.

## 5. Pod Volumes: Decoupling Data from Containers

A volume is a storage source declared at the Pod level and mounted into one or more containers. Each container can mount the volume at its own path, either read-only or read-write depending on the volume type and configuration.

Key point: a volume exists independently of the lifecycle of individual containers within the same Pod. When a container restarts, the volume remains attached to the Pod. However, the volume's lifecycle depends on the volume type:

- `emptyDir` is deleted when the Pod is removed from the node.
- ConfigMap/Secret reflects a configuration source managed by Kubernetes.
- PVC references a PersistentVolume and can survive after the Pod is deleted.
- `hostPath` points to the node's filesystem; the data is tied to that node and does not automatically move to another node.

### hostPath

`hostPath` mounts a path from the node's filesystem into a Pod. It can be useful for agents that need to read node logs or node data, but it carries security and workload portability risks.

If a Pod is replaced on another node, the same path may contain different data or not exist at all. `hostPath` is not a substitute for a PVC for data that must persist independently of a node. Use it only when there is a clear reason, restrict the path and mount permissions, and prefer read-only if the workload only needs to read.

## 6. PersistentVolume and PersistentVolumeClaim

Kubernetes decouples an application's storage requirements from the implementation details of the storage system using two objects:

- **PersistentVolume (PV):** represents a storage resource in the cluster. A PV can be created manually or dynamically provisioned through a StorageClass and CSI driver.
- **PersistentVolumeClaim (PVC):** a workload's request for storage in a namespace, describing desired capacity, access modes, and StorageClass.

When a PVC is created, Kubernetes finds a matching PV or asks the provisioner to create a new PV. Once the claim is bound, a Pod references the PVC and mounts the volume into a container.

```mermaid
flowchart TD
    A[Application declares PVC] --> B[StorageClass / Provisioner]
    B --> C[CSI driver provisions volume]
    C --> D[PersistentVolume]
    D --> E[PVC is bound to PV]
    E --> F[Pod references PVC]
    F --> G[Kubelet / CSI node plugin mounts volume]
    G --> H[Container reads and writes data]
```

PV and PVC separate requesting data from how the storage system performs attach/mount operations. When a Pod is deleted, the PVC usually remains; if a new Pod reuses that PVC and the volume can be attached to the new node, the data can continue to be used.

### PVC and Pod Example

Create a 20 GiB claim:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
```

Pod using the claim:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-data
spec:
  containers:
    - name: app
      image: example.com/apps/data-writer:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/app
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: app-data
```

`fast-ssd` is an example StorageClass name; the cluster must have the corresponding StorageClass and CSI provisioner. If the claim cannot be bound or the volume cannot be attached/mounted, the Pod may remain `Pending` or encounter mount errors. Inspect the PVC, PV, StorageClass, and events.

## 7. StorageClass and Dynamic Provisioning

A StorageClass describes how a provisioner creates a volume—for example disk type, performance, encryption, topology, or reclaim policy. When a PVC specifies `storageClassName`, Kubernetes uses the corresponding provisioner to provision a volume if no matching static PV is available.

| Component | Role |
| --- | --- |
| StorageClass | Defines a storage tier and parameters for the provisioner |
| CSI controller plugin | Performs volume management operations such as create, delete, and attach depending on the driver |
| CSI node plugin | Performs node-level operations such as stage, publish, or unpublish volume |
| PersistentVolume | Represents the provisioned volume and binding state in Kubernetes |
| PersistentVolumeClaim | Application storage request |

### Immediate and WaitForFirstConsumer

The `volumeBindingMode` field affects when a volume is provisioned or bound:

- **`Immediate`:** provisions/binds the volume as soon as the PVC is created. This is simple, but it may create the volume in a topology incompatible with the Pod's eventual node if storage has zone constraints.
- **`WaitForFirstConsumer`:** delays provisioning/binding until a Pod uses the claim. The scheduler can coordinate node placement with volume topology to choose a compatible location.

Example StorageClass:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
```

The provisioner name is a placeholder; use an actual CSI driver. `reclaimPolicy: Delete` means the backend volume may be deleted when the PV is released according to the reclaim workflow. For critical data, understand the storage backend's policy and back up data before using a delete policy.

## 8. Access Modes and Volume Attachment Capabilities

A PVC declares access modes to describe how the volume needs to be mounted. Common modes include:

| Access Mode | General Meaning |
| --- | --- |
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by a single node at a time; multiple Pods on the same node may still share it depending on the driver |
| `ReadOnlyMany` (ROX) | Volume can be mounted read-only by multiple nodes |
| `ReadWriteMany` (RWX) | Volume can be mounted read-write by multiple nodes |
| `ReadWriteOncePod` (RWOP) | Volume is mounted read-write by a single Pod across the cluster; requires appropriate CSI support |

Access modes describe supported binding/mount capabilities and conditions; they are not always a write-locking mechanism at the filesystem or database layer. In particular, RWO does not mean only one Pod can access the volume. If you need to prevent multiple concurrent writers, use an appropriate access mode, locking mechanism, and application architecture suited to the storage backend.

Not every CSI driver supports every access mode. Check the driver's support matrix before designing workloads that need to mount a volume concurrently across multiple nodes.

## 9. Data Lifecycle When Containers and Pods Change

| Event | Writable Layer | `emptyDir` | PVC/PV |
| --- | --- | --- | --- |
| Container in Pod restarts | Lost when a new container is created | Preserved in the current Pod | Preserved while the volume remains attached to the Pod |
| A container in Pod is replaced | The new container gets a fresh layer | New container can remount the same volume | New container can remount the same PVC |
| Pod is deleted from node | Reclaimed with the container | Deleted | PVC/PV usually persist according to storage policy |
| Pod is recreated on another node | Old layer is not moved to the new node | Old `emptyDir` is not moved to the new Pod | Volume can be reattached if backend, topology, and driver allow |
| Complete node loss | Local data may be lost | Local data may be lost | Depends on which storage backend holds the volume and its recovery capabilities |

```mermaid
flowchart TD
    A[Container running in Pod] --> B{Container restarts?}
    B -->|Yes| C[New writable layer]
    B -->|No| D{Pod deleted?}
    C --> E[emptyDir and PVC remain attached to Pod]
    E --> D
    D -->|Yes| F[emptyDir and writable layer reclaimed]
    D -->|No| G[Pod continues using volume]
    F --> H{PVC still exists?}
    H -->|Yes| I[New Pod can remount PVC]
    H -->|No| J[No claim left to reuse volume this way]
```

The continued existence of a PVC does not by itself guarantee data is protected against all failures. If the volume is local storage on a lost node, the data may be lost with the node. If the backend is a distributed storage system or cloud block/file storage, recoverability depends on the architecture, replication, snapshots, and provider policies.

## 10. Reclaim Policy, Claim Deletion, and Data Protection

When a PVC is released, the PV applies its reclaim policy:

- **`Retain`:** keeps the PV and backend data so an administrator can handle it manually or reuse it through a safe procedure.
- **`Delete`:** instructs the provisioner to delete the backend volume along with the PV resource when reclaim conditions are met.

A reclaim policy is not a backup replacement. Deleting a PVC can result in deleting the backend volume if the PV uses `Delete`. Before deleting a claim, scaling down a StatefulSet, or changing a StorageClass, verify what data the claim holds and what the actual reclaim policy is.

For a StatefulSet using `volumeClaimTemplates`, each ordinal typically has its own PVC. When scaling down or deleting a StatefulSet, PVCs are usually retained by default to protect data; retention behavior can be adjusted with `persistentVolumeClaimRetentionPolicy` on supported Kubernetes versions. Check the specific policy before deleting resources.

Snapshots, backups, and restores are separate processes. CSI snapshots can provide recovery points depending on driver capabilities, but application-consistent snapshots may require freezing or coordinating with the database. Test restores regularly instead of only verifying that backup jobs ran.

## 11. Choosing Where to Store Data Based on Requirements

| Data | Typical Suitable Choice | Reason |
| --- | --- | --- |
| Temporary files regenerable on container restart | Writable layer or `/tmp` in container | Simple, container-private; acceptable to lose when container is recreated |
| Intermediate files that must survive container restarts in the same Pod | `emptyDir` | Longer lifecycle than a container while still tied to the Pod |
| Cache shared between containers in a Pod | `emptyDir` | Containers mount the shared volume |
| Reloadable cache that must survive Pod replacement | PVC or external cache service depending on needs | Can be reattached or served by a dedicated cache service |
| Databases and business files | PVC/PV or external storage/database service | Decouples data from container and Pod lifecycles |
| Logs requiring centralized search | Ship to a logging backend | Independent of node local capacity and easy to query centrally |
| Configuration and credentials | ConfigMap, Secret, or external secret manager | Separates configuration from images and manages it via a dedicated source |
| Files on host needed by an agent | Restricted `hostPath` or node logging solution | Data resides on the node; requires accepting node coupling and security trade-offs |

Not all data needs a PVC. Storing regenerable caches on persistent volumes increases cost and complexity; conversely, storing a database in `emptyDir` or a writable layer can cause data loss when the Pod is replaced.

## 12. Diagnosing Storage Issues

When a Pod cannot write files, loses data after a restart, or gets evicted, identify which layer the file resides in and which lifecycle ended.

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| File disappears after container restart | File was in the container's writable layer | Check `volumeMounts`, mount path, and container logs before/after restart |
| File survives container restart but is lost after Pod replacement | Data was in `emptyDir` or Pod-local storage | Check `volumes`, Pod UID, and where the file is mounted |
| PVC is in `Pending` state | No matching PV, wrong StorageClass, or provisioner/CSI error | `kubectl describe pvc`; check StorageClass, events, and CSI controller |
| Pod is `Pending` due to volume topology | Volume is constrained to a zone/node or cannot attach yet | Check PVC/PV, `volumeBindingMode`, node topology, and Pod events |
| Pod has `FailedMount` or `FailedAttachVolume` | CSI node/controller plugin, permissions, or storage backend error | `kubectl describe pod`; inspect VolumeAttachment and CSI logs |
| Node has `DiskPressure` | Logs, writable layers, or `emptyDir` consuming too much disk | `kubectl describe node`; check ephemeral-storage and filesystem usage |
| Pod evicted due to ephemeral storage | Exceeded usage limit or node exceeded eviction threshold | Check Pod status/events, requests/limits, logs, and `emptyDir` usage |
| Multiple Pods cannot mount RWX | CSI driver or backend does not support the requested access mode | Check access mode, StorageClass, and CSI driver documentation |

Useful commands:

```bash
# View Pods, volumes, and events
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Check claims, volumes, and storage classes
kubectl get pvc -A
kubectl get pv
kubectl get storageclass
kubectl describe pvc <pvc-name>

# Check node status and ephemeral capacity
kubectl describe node <node-name>

# Inspect disk usage from inside a container
kubectl exec <pod-name> -- df -h
kubectl exec <pod-name> -- du -sh /tmp /work /var/lib/app
```

`df` and `du` require actual paths present in the image. Minimal containers may not include these utilities; in that case, use an ephemeral debug container or node observability tools following your cluster's operational procedures.

## 13. Common Misconceptions

- **A container restart deletes all Pod volumes:** incorrect. The writable layer is recreated, but volumes such as `emptyDir` and PVCs remain attached to the Pod.
- **`emptyDir` is persistent storage because it survives container restarts:** incorrect. It is deleted when the Pod is removed from the node.
- **Every volume is persistent:** incorrect. Lifecycle depends on volume type; ConfigMap, Secret, and `emptyDir` are not persistent business data stores.
- **PVC is the data and PV is just another name for it:** incorrect. A PVC is an application request; a PV represents the storage resource bound to the claim.
- **Deleting a Pod automatically deletes the PVC:** incorrect in normal cases. PVCs are generally independent of Pods; StatefulSets also have their own retention mechanisms on supported versions.
- **`ReadWriteOnce` means only one Pod can mount it:** inaccurate. RWO typically restricts read-write mounting to a single node; multiple Pods on the same node may share it depending on the driver. RWOP restricts it to a single Pod.
- **As long as the PVC exists, data is guaranteed safe if a node is lost:** incorrect if the backend is local storage or a storage system without appropriate resilience.
- **Increasing the ephemeral-storage limit solves all DiskPressure errors:** incorrect if the node has no free space or logs/temporary files keep growing.
- **Backup and snapshot are the same thing:** not quite. A snapshot is a mechanism for creating a storage point-in-time state; a backup requires a protection workflow, retaining independent copies, and testing recovery appropriate to the application.

## Self-Check

**Scenario 1:** A container writes `/tmp/result.csv`, then restarts inside the same Pod. Why might the file disappear? If you need to keep the file across that restart without keeping it after the Pod is deleted, which volume type should you use?

**Scenario 2:** A Pod has two containers that need to share intermediate files. The files must survive when one container restarts, but can be lost when the Pod is recreated. Choose a volume and explain its lifecycle.

**Scenario 3:** A database running in a Deployment writes data to the writable layer. When the Pod is replaced on another node, what happens and how should the design be changed?

**Scenario 4:** A PVC is in `Pending` state even though the cluster has plenty of CPU and memory. Why cannot the scheduler resolve this automatically using free compute resources?

**Scenario 5:** A node transitions to `DiskPressure` and Pods are evicted. What types of data may have consumed local ephemeral storage, and how should they be bounded/monitored?

Suggested answers:

1. The file resided in the container's writable layer; the new container gets a fresh layer. Use `emptyDir` if it needs to survive container restarts without surviving Pod deletion.
2. Use `emptyDir` and mount it into both containers. The volume persists for the Pod's lifecycle, independent of individual container lifecycles.
3. Data in the writable layer is not transferred to the new Pod and is at risk of loss. Use a PVC/PV or an external database/storage service; design appropriate backup, restore, and access policies.
4. CPU and memory do not substitute for storage resources. A PVC needs a matching PV or a working provisioner; StorageClass, topology, access mode, and the CSI driver must all satisfy the requirements.
5. Writable layers, container logs, and `emptyDir` on the node disk can consume ephemeral storage. Declare requests/limits, `emptyDir.sizeLimit`, configure log rotation, clean up caches, and monitor DiskPressure.

When choosing where to store data, ask whether the data must survive a **container restart**, **Pod replacement**, or also **node failure**. The writable layer is tied only to the container; `emptyDir` is tied to the Pod; PVC/PV decouples data from the Pod, though ultimate durability still depends on the storage backend, reclaim policy, backups, and recoverability.
