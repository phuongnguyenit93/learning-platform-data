# Managing Volume Attachment, Detachment, and Transitions When Workloads Move Nodes

## Why Do Volumes Need a Separate Lifecycle?

Pods can be replaced during rollouts, self-healing, scaling, or node maintenance. A new Pod may be scheduled onto a different node. If the workload uses persistent data, Kubernetes must coordinate detaching the volume from the old node and attaching it to the new node before the container uses it.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, storage is part of the workload lifecycle. Operators need to understand the relationship between PersistentVolumeClaims (PVCs), PersistentVolumes (PVs), the scheduler, CSI drivers, the kubelet, and the container runtime. These components coordinate so data persists across the Pod lifecycle while preventing a volume from being used simultaneously by multiple nodes beyond the storage backend's capabilities.

Three operations are commonly confused:

- **Attach:** connecting a device or volume to a node at the storage infrastructure layer. For some CSI drivers, this operation is handled by the controller.
- **Mount:** exposing a filesystem or device to a path on the node and then into the path visible inside the container.
- **Detach:** disconnecting a volume from a node after Pods have stopped using it and unmount operations have completed.

Not all storage types have a separate attach step. A block volume typically requires attach before mount; a network filesystem may only need mounting from the node. Exact details depend on the volume type and CSI driver.

## 1. Distinguishing PVC, PV, and Pod Volumes

Kubernetes separates an application's storage request from the underlying storage resource:

| Object | Role |
|---|---|
| PersistentVolume (PV) | Represents a storage resource with a lifecycle independent of Pods |
| PersistentVolumeClaim (PVC) | Workload's request for capacity, access modes, and optionally a StorageClass |
| StorageClass | Describes how to dynamically provision volumes, the provisioner, and storage parameters |
| Pod volume | References a PVC or another volume type in the Pod specification |
| volumeMount | Attaches a volume to a path inside a container |

A PVC is created in a namespace and can be referenced by Pods in the same namespace. When a PVC binds to a PV, the claim-to-volume relationship is recorded in the API. A Pod using that PVC does not directly select the underlying storage device; it declares the claim name and mount path.

Example:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: demo
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: app
  template:
    metadata:
      labels:
        app: app
    spec:
      containers:
        - name: app
          image: example/app:v1
          volumeMounts:
            - name: data
              mountPath: /var/lib/app
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: app-data
~~~

The PVC requests 20 Gi from StorageClass `fast-block`. Once the claim is bound, the Pod references the claim and sees the volume contents at `/var/lib/app`. If the Pod is replaced, the PVC and PV remain according to the storage policy; the new Pod can reuse the claim after the volume is prepared on the target node.

`volumeMounts.mountPath` is the path inside the container. This path is distinct from where the device or filesystem is mounted on the host node. The kubelet and CSI driver manage paths on the node; the application only accesses the path inside the container.

## 2. Access Modes Determine How a Volume Can Be Used

Access modes describe the access capabilities supported by a PV and requested by a PVC. Distinguish between the ability to mount and whether an application can safely write concurrently.

| Access Mode | General Meaning |
|---|---|
| ReadWriteOnce (RWO) | Volume can be mounted read-write by one node at a time |
| ReadOnlyMany (ROX) | Volume can be mounted read-only by multiple nodes |
| ReadWriteMany (RWX) | Volume can be mounted read-write by multiple nodes |
| ReadWriteOncePod (RWOP) | Volume is mounted read-write by a single Pod in the cluster |

RWO is often misunderstood as allowing only one Pod to use it. In reality, RWO restricts at one node; multiple Pods on the same node can share the volume if the driver and filesystem allow. RWOP is a stricter access mode limiting to a single Pod and requires support from the CSI driver and a compatible Kubernetes version.

Not every storage backend supports every access mode. For example, a block volume attached to one node usually supports RWO; a distributed filesystem or NFS may support RWX. Verify the actual capabilities of the CSI driver and storage backend.

Access modes are used to match PV/PVC capabilities and enforce mount constraints; they are not a distributed lock or uniform ACL across all backends. If multiple Pods write to the same data, the application still needs locks, transactions, or appropriate coordination mechanisms. RWX allows multiple nodes to mount a volume, but does not automatically resolve application-level write conflicts. RWOP applies only to CSI volumes and requires driver and Kubernetes version support.

## 3. Storage Topology Affects Node Selection

A volume may exist only or attach only within a region, a zone, or a subset of nodes. The scheduler must evaluate this constraint alongside CPU/memory requests, node affinity, taints, and other placement conditions.

Topology information may appear in:

- **PV nodeAffinity:** restricts which nodes can access the PV, commonly seen with local PVs or volumes tied to a specific zone.
- **StorageClass allowedTopologies:** restricts the topologies where the provisioner is permitted to create volumes.
- **CSINode:** advertises information about CSI drivers on a node and related constraints.
- **Node labels:** region, zone, or topology labels provided by the cluster.

Example of a PV tied to a single zone:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: data-volume
spec:
  capacity:
    storage: 20Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-block
  csi:
    driver: example.csi.storage.io
    volumeHandle: volume-12345
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

The CSI driver name and volumeHandle in the example are illustrative only. When a PV has `nodeAffinity` to `zone-a`, a Pod using a claim bound to that PV can only be scheduled onto nodes matching that topology. If all nodes in `zone-a` are unavailable, the Pod may remain Pending even if other zones have spare resources.

### Immediate and WaitForFirstConsumer

StorageClass has a `volumeBindingMode` field determining when a volume is bound or provisioned:

- **Immediate:** the volume is bound or provisioned immediately when the PVC is created. With topology-aware storage, the volume may be created in a zone before the scheduler knows where the Pod will run.
- **WaitForFirstConsumer:** delays binding/provisioning until a Pod uses the claim. The scheduler can coordinate Pod requirements with storage topology to select a compatible placement.

Example:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-block
provisioner: example.csi.storage.io
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: premium
~~~

Provisioner and parameters must be replaced with the CSI driver configuration in your environment. WaitForFirstConsumer is especially useful for zonal volumes or local storage. It does not allow volumes to move freely across zones; it ensures topology is chosen properly at creation/binding time.

## 4. CSI and the Components Involved in Attach/Mount

Container Storage Interface (CSI) is the standard communication interface for Kubernetes and storage components to integrate with drivers. A CSI deployment typically includes controller-side components and node-side components.

| Component | Responsibility |
|---|---|
| Kubernetes attach/detach controller | Tracks Pods and volumes needing attachment on nodes; creates or deletes corresponding attach requests |
| external-attacher | Watches VolumeAttachments and calls CSI controller RPCs to attach/detach volumes |
| CSI controller plugin | Performs control-plane storage operations, such as ControllerPublishVolume and ControllerUnpublishVolume |
| kubelet | Manages Pod lifecycle and volume mounts on the node |
| CSI node plugin | Performs node-side operations such as NodeStageVolume, NodePublishVolume, NodeUnpublishVolume, and NodeUnstageVolume |
| Storage backend | Provides the actual device or filesystem and stores data persistently |

Not every CSI driver requires controller attach. The `attachRequired` field on `CSIDriver` indicates whether volumes require an attach/detach workflow. For drivers that do not require attach, the kubelet can execute node-side mount steps without needing a `VolumeAttachment` for that operation.

### VolumeAttachment

For volumes requiring attach, Kubernetes uses the `VolumeAttachment` object to represent a request to attach a volume to a node. This object is typically created by the attach/detach controller and processed by `external-attacher`. The `attached` status indicates whether the attach operation was confirmed by the driver.

You can inspect them with:

~~~bash
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments
kubectl describe volumeattachment <volume-attachment-name>
~~~

`VolumeAttachment` is a cluster-scoped object, not namespaced. It is useful when diagnosing attach failures, but should not be deleted manually just to make a Pod proceed. Removing the object from the API does not guarantee the storage backend has safely detached the volume.

## 5. Flow from PVC to Filesystem in a Container

For a CSI driver supporting attach and staging, preparing a volume generally follows these steps:

1. **PVC is bound:** the claim is linked to a PV or the provisioner dynamically creates a volume.
2. **Pod is scheduled:** the scheduler picks a node satisfying resources, affinity, and volume topology.
3. **Attach:** the attach/detach controller creates a `VolumeAttachment`; `external-attacher` calls the CSI driver's `ControllerPublishVolume` to attach the volume to the node.
4. **Stage:** the kubelet calls the node plugin's `NodeStageVolume` if the driver supports staging, typically preparing the device or filesystem at a shared path on the node.
5. **Publish:** the kubelet calls `NodePublishVolume` to expose the volume at the specific path used by the Pod.
6. **Container mount:** the container runtime sets up the mount so the application sees the volume at `volumeMount.mountPath`.

~~~mermaid
flowchart TD
    PVC[PVC is bound to PV] --> S[Scheduler picks node per Pod and volume topology]
    S --> VA[VolumeAttachment if driver requires attach]
    VA --> CA[CSI ControllerPublishVolume]
    CA --> ST[NodeStageVolume if driver supports it]
    ST --> PU[NodePublishVolume]
    PU --> M[Volume appears in container]
    M --> APP[Application reads and writes data]
~~~

Exact steps depend on the CSI driver. Some drivers omit staging or do not require attach; some backends use network filesystems and only require mount. Kubernetes and the CSI driver orchestrate these RPCs, while operators typically observe them via Pod events, `VolumeAttachment`, and CSI component logs.

## 6. What Happens When a Workload Moves to Another Node?

Suppose a Pod uses a PVC on node A. The Pod is replaced, and the new Pod needs to run on node B. If the volume supports reattachment between the two nodes, the general flow is:

1. The old Pod is marked for termination.
2. The scheduler can pick node B for the new Pod based on resources, access mode, and PV topology while node A cleans up the volume.
3. The kubelet on node A stops containers and unmounts the volume from the Pod's mount path.
4. If the driver uses staging, the kubelet unmounts the volume from the staging path on node A.
5. The attach/detach controller and `external-attacher` complete detachment from node A.
6. Once the volume is released, it is attached to node B if required by the driver.
7. The kubelet and CSI node plugin on node B stage/publish the volume.
8. Containers in the new Pod begin using the data at the mount path.

~~~mermaid
sequenceDiagram
    participant A as Node A / Kubelet
    participant C as CSI Controller
    participant B as Node B / Kubelet
    participant V as Storage Backend
    A->>A: Stop old Pod and NodeUnpublish
    A->>A: NodeUnstage if driver supports it
    A->>C: Request detach from node A
    C->>V: ControllerUnpublishVolume
    V-->>C: Confirm detached
    C-->>B: Volume can attach to node B
    B->>C: Request volume attach
    C->>V: ControllerPublishVolume
    V-->>C: Confirm attached
    B->>B: NodeStage and NodePublish
    B->>B: Container uses volume
~~~

Moving nodes does not mean data is copied from node A to node B. If the backend supports reattachment, the same persistent volume is attached sequentially to the new node. If using a local PV tied to a physical disk on one node, the volume cannot automatically move to another node; the scheduler must keep the Pod on the compatible node, or the workload needs its own data replication mechanism.

Unmount, detach, and attach operations can take time and happen asynchronously with scheduling. The new Pod may already be assigned to node B while remaining in Pending or ContainerCreating as the volume is still attached to node A; attach will wait or retry via controller/driver mechanisms. This is a transitional state to monitor, not necessarily a data error.

## 7. Unmount, Unstage, and Detach When a Pod Stops

When a Pod stops using a volume, node-side teardown usually occurs in reverse order of publish:

- **NodeUnpublishVolume:** removes the volume from the Pod-specific path.
- **NodeUnstageVolume:** removes the volume from the node's staging path if the driver uses staging.
- **ControllerUnpublishVolume:** detaches the volume from the node at the storage controller layer if required by the driver.

The kubelet must finish unmounting before the volume is detached from the node. If a node suddenly loses connectivity, the kubelet may be unable to send teardown confirmations. The controller or storage backend may still see the volume attached to the old node.

For an RWO block volume, the backend usually disallows concurrent read-write attachment to another node before the old attachment is released. In that case, the new Pod may receive a `Multi-Attach error` event or stay in `ContainerCreating`/`Pending` while the system waits for detachment.

### Why Should You Not Force Detach Immediately?

If the old node only lost network connectivity temporarily while still running, the volume may still be mounted and the old application may still be writing data. Forcing detachment and attaching the same volume to a new node can create two writers or corrupt the filesystem.

Before force detaching, verify the old node has been fenced—for example, powered off via infrastructure, confirmed to be issuing no more I/O, or fenced using an official storage platform fencing mechanism. Then follow the recovery procedure of the CSI driver and storage provider. Manually deleting `VolumeAttachment` does not replace fencing and is not a safe fix for Multi-Attach.

## 8. Access Modes and Behavior During Node Transitions

Access modes directly affect how a volume can be used by a Pod on a new node:

| Scenario | What to Keep in Mind |
|---|---|
| RWO: Pod moves from node A to node B | Must detach from node A before attaching read-write to node B if the backend supports only one node |
| RWO: multiple Pods on the same node | May be permitted since RWO restricts by node, though the application and filesystem must still support sharing |
| RWOP: old Pod terminates, new Pod uses claim | Only the new Pod can use it after the old Pod's volume usage rights are released |
| RWX: Pods across multiple nodes | Backend must support multi-node read-write mounts and appropriate sharing semantics |
| ROX: multiple nodes reading | Nodes can mount read-only if supported by driver/backend |
| Local PV | Pod is constrained to the node containing the data; no detach/attach exists to move to another node |

Do not assume from an access mode that a volume can always transition instantaneously. Backend behavior, CSI driver, old node state, topology, and attach limits can all affect transition time.

## 9. StatefulSet and Per-Replica Volume Lifecycles

StatefulSets typically use `volumeClaimTemplates` to create a separate PVC for each ordinal. For example, replica `database-0` has its own claim, and `database-1` has another. When a Pod is recreated with the same ordinal, the StatefulSet can reuse the corresponding claim, keeping data persistent across the Pod lifecycle.

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: data
spec:
  serviceName: database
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
        - name: db
          image: example/database:v1
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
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
~~~

This example assumes a headless Service named `database` has already been created in the `data` namespace. StatefulSet provides stable identity and ordinal-bound claims, but it does not automatically replicate data across replicas. If Pod `database-0` changes nodes, `database-0`'s claim remains the same claim; the volume must be detached/attached or remounted according to backend capabilities. If node topology is incompatible, the Pod may remain Pending.

With stateless Deployments, multiple replicas usually should not share the same PVC. If multiple replicas reference a single RWO claim and are scheduled onto different nodes, `Multi-Attach` can occur. For per-replica data, StatefulSet and `volumeClaimTemplates` are generally more appropriate. For multi-node shared data, a backend supporting RWX and application-level concurrency management are required.

## 10. Limits Affecting Attach/Detach

Even when Pods and PVs are valid, volume attachment operations can still be delayed by:

- **Node attach limits:** cloud providers or CSI drivers cap how many volumes can attach to a single node.
- **Topology:** the volume supports only certain zones or nodes.
- **Volume still attached on old node:** kubelet has not unmounted or controller has not finished detaching.
- **CSI controller or node plugin errors:** sidecars or plugins down, RPC timeouts, or invalid credentials.
- **Busy storage backend:** slow attach/detach operations due to provider APIs or storage array load.
- **Unbound PVC/PV:** the claim has not been provisioned a volume or StorageClass/provisioner failed.
- **Filesystem or device errors:** the node cannot mount, filesystem requires fsck, or the device does not appear.

A Pod may show `ContainerCreating` while volume mounting is still incomplete. Pod events usually list specific errors such as `attach volume failed`, `mount failed`, `Multi-Attach`, or timeouts. Do not rely solely on Pod status; inspect the PVC, PV, `VolumeAttachment`, and CSI plugins too.

## 11. Diagnosing Volume Lifecycles

Start by identifying the claim, volume, old Pod, and new Pod:

~~~bash
# View Pods and the nodes they run on
kubectl get pods -n <namespace> -o wide

# View PVC and binding status
kubectl get pvc -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>

# View PV, reclaim policy, and node affinity
kubectl get pv
kubectl describe pv <pv-name>

# View cluster-scoped attach requests
kubectl get volumeattachments
kubectl describe volumeattachment <volume-attachment-name>

# View CSI drivers and node info
kubectl get csidrivers
kubectl get csinodes

# View Pod events
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# View CSI Pods across the cluster
kubectl get pods -A -o wide
~~~

Common indicators:

| Indicator | Possible Cause | Where to Check |
|---|---|---|
| PVC Pending | No matching PV or provisioner not working | StorageClass, provisioner, quotas, topology, and PVC events |
| Pod Pending with `volume node affinity conflict` | Chosen node is outside the PV's topology | PV `nodeAffinity`, node labels, zones, and scheduling constraints |
| `Multi-Attach error` | RWO volume is still attached to another node | Old Pod, `VolumeAttachment`, old node status, and backend attachment |
| `FailedAttachVolume` | `ControllerPublishVolume` or provider attach operation failed | `VolumeAttachment` events, `external-attacher` logs, and backend status |
| `FailedMount` | `NodeStage`/`NodePublish` or filesystem mount failed | CSI node plugin, kubelet events, device path, filesystem, and mount options |
| Pod stuck in `ContainerCreating` | Attach/mount incomplete or CSI node plugin error | Pod events, `VolumeAttachment`, CSI controller/node Pods |
| Detach not completing | Old node unresponsive or unmount still pending | Node conditions, kubelet logs, backend attachment, and fencing workflow |
| Volume attaches but data is unexpected | Wrong PVC, wrong filesystem, or app did not flush data | Claim-to-PV binding, `volumeHandle`, mount path, and app logs |

When investigating, distinguish between control-plane errors (`VolumeAttachment`/CSI controller), node-side errors (kubelet/CSI node plugin), and backend errors. An attach error is not necessarily a filesystem error; a mount error is not necessarily a scheduling error.

## 12. Practice: Moving a Pod with an RWO Volume to Another Node

A safe practice exercise can use a test workload and non-critical data:

1. Create a PVC with an appropriate StorageClass and access mode.
2. Create a single-replica Pod or Deployment using that claim.
3. Observe which node the Pod is scheduled onto and verify the volume mounts inside the container.
4. Inspect the PV, PVC, and `VolumeAttachment` if the driver requires attach.
5. Delete the test Pod gracefully or perform a controlled rollout.
6. Observe the old Pod terminating, the mount endpoint being removed, and the old attachment being released.
7. Let the controller create a new Pod; verify the scheduler chooses a compatible node and the volume reattaches/remounts.
8. Read back test data to confirm data persisted across Pod replacement.

Do not intentionally power off nodes or delete `VolumeAttachment` objects in production just to reproduce Multi-Attach. To test node disconnect scenarios, use a lab cluster, disposable data, and an approved recovery procedure.

## 13. Operational Safety Principles

- **Do not confuse Pod replacement with data migration.** The new Pod reuses the persistent volume if supported by the backend; data is not automatically copied to a brand-new volume.
- **Do not force detach while the old node may still write.** Verify fencing before forcing removal of a single-writer volume.
- **Do not delete `VolumeAttachment` to mask errors.** First verify the true state on the storage backend and CSI controller.
- **Choose access modes based on how the app uses data.** RWO, RWX, and RWOP have distinct meanings; the backend must support the requested mode.
- **Plan topology from the start.** Storage zones, local PVs, node affinity, and StorageClasses can constrain Pod placement.
- **Monitor attach limits.** A node can have free CPU and memory while having no remaining slots to attach additional volumes.
- **Test recovery procedures.** Know detach/attach timings, how disconnected nodes are handled, and backend data consistency guarantees.
- **Protect data with backups and replication.** PVs preserve data across Pod lifecycles, but do not replace backups, snapshots, or application-layer replication.

## 14. Check Your Understanding

1. How do attach and mount differ? **Attach connects a volume to a node at the storage layer; mount exposes the filesystem/device to a path on the node and inside the container.**
2. Does replacing a Pod from node A to node B automatically copy data? **No. If supported by the backend, the same volume is detached from A and attached/mounted on B.**
3. Does RWO mean only one Pod can use the volume? **No. RWO restricts to one node at a time; multiple Pods on the same node can use it if the driver and application allow.**
4. Why can a new Pod encounter Multi-Attach after an old Pod is deleted? **The old attachment has not been released or the old node has not unmounted yet; the backend does not yet allow read-write attachment on the new node.**
5. What problem does WaitForFirstConsumer solve? **It delays binding/provisioning so the scheduler can coordinate volume topology with the node running the Pod.**
6. Can a local PV automatically move to another node? **No. A local PV is tied to the node holding the data; the Pod must remain on that node or use another data replication mechanism.**
7. When is force detach dangerous? **When the old node can still access the volume and write data; fencing is required first to prevent two writers and filesystem corruption.**

Volume lifecycle is a coordination between claims, PVs, the scheduler, CSI controllers, the kubelet, and the storage backend. When a workload changes nodes, Kubernetes must unmount from the old Pod, release any attachment, and then attach and mount the volume on a suitable new node. Topology and access modes govern where a volume can run; the CSI driver implements attach/mount operations; the application must still protect data consistency. Accurately diagnosing each layer and confirming the old node has stopped writing before force detaching are essential to keeping data safe.
