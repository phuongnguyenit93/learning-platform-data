# Distinguishing Static Provisioning, Dynamic Provisioning, and Storage Service Tiers

## Why Do Workloads Need a Storage Provisioning Mechanism?

Containers can be recreated during application updates, Pod replacements, or node failures. Data written to a container's filesystem generally does not have a lifecycle independent of the container. For workloads that must preserve data across multiple restarts, Kubernetes needs a mechanism that separates an application's storage requirements from how infrastructure creates and manages disks or filesystems.

Kubernetes uses **PersistentVolume (PV)** to represent a storage resource that can be consumed by Pods and **PersistentVolumeClaim (PVC)** for an application to request capacity along with access characteristics. **StorageClass** describes a storage service tier and how resources in that tier are provisioned. These three objects form two common provisioning models:

- **Static provisioning:** an administrator or infrastructure system creates the storage resource in advance, then declares a PV so workloads can request it via a PVC.
- **Dynamic provisioning:** a workload creates a PVC referencing a StorageClass; a provisioner integrated with the storage backend automatically creates a matching volume and PV.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand the differences between these two provisioning models, the role of StorageClass, and the PV/PVC lifecycle to select appropriate storage based on workload needs, cluster capabilities, and operational requirements.

## What Roles Do PV, PVC, and StorageClass Play?

The three objects solve three parts of the storage problem:

- **PersistentVolume (PV)** is a cluster-scoped storage resource. A PV describes capacity, access modes, volume mode, reclaim policy, and connection details to a backend such as a CSI volume.
- **PersistentVolumeClaim (PVC)** is a storage request within a namespace. A PVC describes required capacity, access modes, volume mode, and desired StorageClass. Pods reference the PVC to use the volume.
- **StorageClass** is a cluster-scoped resource describing a storage tier, including provisioner, backend parameters, reclaim policy, binding mode, and volume expansion capability.

Their relationship can be visualized as follows:

~~~mermaid
flowchart TD
    App[Pod / workload] --> Claim[PersistentVolumeClaim]
    Claim -->|Bound to| PV[PersistentVolume]
    PV --> Backend[(Storage backend)]
    Class[StorageClass] -.->|Dynamic provisioning policy| Provisioner[CSI provisioner]
    Provisioner -->|Creates volume and PV| Backend
    Provisioner --> PV
~~~

A PVC acts as a contract between the application and the platform: the application requests capacity and access patterns, while the platform team decides where the actual resource comes from. The application generally does not need to know physical disk names, storage system addresses, or provider-specific details.

The scopes of these objects also differ:

| Object | Scope | Typically Managed By |
| --- | --- | --- |
| StorageClass | Cluster-scoped | Platform team or cluster administrators |
| PersistentVolume | Cluster-scoped | Platform team, provisioners, or storage controllers |
| PersistentVolumeClaim | Namespaced | Workload owners |
| Pod | Namespaced | Application deployment teams |

Kubernetes does not create physical storage capacity merely by creating a PV or PVC. The backend must exist or have a provisioner/CSI driver capable of creating and attaching volumes. If the backend, driver, or access permissions are not ready, the PVC or Pod may remain in a waiting state.

## Static Provisioning: Preparing Volumes Before Workloads Request Them

With static provisioning, an administrator or storage system creates a volume in advance. Afterward, a PV is declared to represent that volume in Kubernetes. Application teams create a matching PVC to claim the existing volume.

General workflow:

1. An administrator creates or identifies a volume on the storage backend.
2. The administrator declares a PV with capacity, access modes, volume mode, StorageClass, and volume identification details.
3. The application team creates a PVC with matching requirements.
4. Kubernetes finds an eligible PV and binds the PV to the PVC.
5. A Pod references the PVC; the kubelet and CSI node plugin prepare and mount the volume into the container.
6. When the PVC is deleted, the PV's reclaim policy determines how the storage resource is handled.

Static provisioning is appropriate when volumes are prepared via a separate workflow, must attach to pre-existing data, require tight control over backend placement or configuration, or run in environments without an automatic provisioner.

### Static Provisioning PV and PVC Example

The following example uses a hypothetical CSI driver named **csi.example.com** and an existing backend volume identified by **vol-001**. The driver name and volumeHandle are illustrative values only and must be replaced with details for your actual CSI driver.

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: catalog-data-static
  labels:
    purpose: catalog-data
spec:
  capacity:
    storage: 100Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: csi.example.com
    volumeHandle: vol-001
    fsType: ext4
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  selector:
    matchLabels:
      purpose: catalog-data
  resources:
    requests:
      storage: 80Gi
~~~

In this example:

- The PV represents an existing 100 GiB volume on the backend.
- The PVC requests 80 GiB with the same access mode and volume mode.
- The selector on the PVC restricts binding to PVs labeled `purpose=catalog-data`, preventing accidental binding to another static PV that happens to have sufficient capacity.
- Both specify an empty `storageClassName` to explicitly indicate no StorageClass is selected and dynamic provisioning is not requested.
- Kubernetes can bind the PVC to the PV if all other conditions also match.
- The `Retain` reclaim policy preserves the storage resource when the PVC is released for manual administrator handling.

A PVC does not need to request the exact capacity of the PV. A PV with capacity equal to or greater than the request can match, provided all other requirements are satisfied. In this example, a 100 GiB PV can satisfy an 80 GiB PVC.

An actual static CSI PV may require additional driver-specific details, such as volume attributes, secret references, or topology. Do not copy illustrative manifests directly into production without checking CSI driver documentation and real volume attributes.

### How Does Kubernetes Bind a PV to a PVC?

The binding process checks multiple attributes, not just capacity. Kubernetes evaluates conditions such as:

- The PVC capacity request does not exceed the PV capacity.
- Access modes and volume mode match.
- The StorageClass of the PVC and PV are compatible.
- The PVC's selector, if present, matches labels on the PV.
- Topology constraints and volume conditions allow usage at the workload's location.

Once bound, the PV/PVC relationship is one-to-one: a single PV cannot be bound to multiple PVCs simultaneously. A PVC may stay in **Pending** if no matching PV is found yet. Upon successful binding, both the PVC and PV transition to **Bound**.

You can observe this with:

~~~bash
kubectl get pv
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop
kubectl describe pv catalog-data-static
~~~

If a PVC is Pending, inspect events, class, capacity, access mode, volume mode, selector, and PV status. A PV can be in the Available state and still not match a waiting PVC.

## Dynamic Provisioning: Creating Volumes When a PVC Is Requested

Dynamic provisioning lets application teams request storage without requiring administrators to pre-create every PV. A PVC references a StorageClass; the StorageClass's provisioner calls the storage backend to create a new volume and provides the corresponding PV.

The workflow typically proceeds as follows:

1. The application team creates a PVC and specifies a StorageClass.
2. Kubernetes identifies the provisioner and parameters in the StorageClass.
3. The CSI external-provisioner or equivalent integration component requests the storage backend to create a volume.
4. Once the backend creates the volume, the provisioner creates a PV representing that volume.
5. The PV is bound to the PVC.
6. A Pod references the PVC; CSI controller/node plugins coordinate attaching and mounting the volume as needed.

Dynamic provisioning fits clusters with integrated CSI drivers and storage backends, environments where workloads frequently create or delete PVCs, or platform teams offering self-service storage tiers with consistent policies.

### StorageClass for Dynamic Provisioning

The following StorageClass example describes a high-performance SSD tier. The provisioner and parameters are hypothetical values; actual names and parameters depend on the CSI driver.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
parameters:
  tier: performance
  media: ssd
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
~~~

Notable fields:

- **provisioner:** name of the CSI provisioner or provisioning plugin responsible for creating volumes.
- **parameters:** driver-specific parameters used to choose backend type, performance tier, encryption, or other features.
- **reclaimPolicy:** defines how the volume is handled when the PVC is released; StorageClasses commonly set Delete or Retain.
- **allowVolumeExpansion:** allows requesting PVC capacity expansion if supported by the driver and backend.
- **volumeBindingMode:** determines when the volume is bound or provisioned. WaitForFirstConsumer delays the operation until a Pod consumes the PVC so the scheduler can jointly evaluate Pod and storage topology.

StorageClass is a cluster-scoped resource. Administrators can offer multiple tiers such as **standard**, **fast-ssd**, **archive**, or **shared-rwx**. Tier names are conventions; actual characteristics must be defined by provisioner configuration and organizational service agreements.

### PVC Requesting Dynamic Provisioning

When a PVC specifies the **fast-ssd** StorageClass, the corresponding provisioner can create a volume using that class's parameters:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data
  namespace: analytics
spec:
  storageClassName: fast-ssd
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 200Gi
~~~

The PVC requests 200 GiB. If the provisioner, backend, and quota allow, a volume is created and a corresponding PV is bound. If the driver is down, parameters are invalid, or the backend is out of capacity, the PVC may remain Pending and events will provide diagnostic clues.

If the cluster has a default StorageClass and the PVC omits `storageClassName`, Kubernetes can assign the default class to the PVC. If you want to request a static PV without using a StorageClass, explicitly set **storageClassName: ""**. Distinguish an omitted field from an empty string: omitting it may use the default class, whereas an empty string specifies no class.

## StorageClass as a Storage Service Tier

StorageClass lets platform teams package storage characteristics into named choices. Applications select a tier based on requirements, while the platform maps that tier to the appropriate backend, CSI driver, and policies.

Example service catalog:

| Storage Tier | Potential Capabilities Provided | Suitable Workloads |
| --- | --- | --- |
| standard | General-purpose capacity, balanced cost | Internal services, data with low IOPS requirements |
| fast-ssd | SSD, low latency, higher IOPS | Transactional databases, I/O-intensive workloads |
| archive | Large capacity, cost-optimized, slower access | Long-term archival data or infrequently accessed data |
| shared-rwx | Backend supporting read-write mounts from multiple nodes | Shared content, applications needing a shared filesystem |

These are service design examples, not built-in StorageClasses created by Kubernetes. The platform team must clearly publish minimum/maximum capacity, expected performance, supported access modes, topology, cost, scalability, encryption, backups, and recovery procedures for each tier.

StorageClass does not automatically guarantee data is backed up, does not create application-level replication, and does not replace a disaster recovery plan. Those properties must be provided by the storage backend, CSI driver, backup service, or workload data architecture.

### Choosing a Default StorageClass

A cluster can mark one StorageClass as default via an annotation:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: csi.example.com
parameters:
  tier: general
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
~~~

When a PVC does not specify `storageClassName`, the default class can be assigned automatically. Selecting the default class requires care: if the default class is expensive or uses a `Delete` reclaim policy, workloads omitting a class may unintentionally create unsuitable resources.

You can inspect storage classes with:

~~~bash
kubectl get storageclass
kubectl describe storageclass fast-ssd
kubectl get storageclass -o yaml
~~~

Clearly document which class is default, which classes are reserved for special workloads, and who is authorized to create or modify StorageClasses.

## Immediate and WaitForFirstConsumer: Volume Binding Timing

StorageClass has a **volumeBindingMode** field to control when a PV is bound or a volume is provisioned.

- **Immediate:** the PV is bound or a dynamic volume is provisioned immediately when the PVC is created, before knowing which node the Pod will run on.
- **WaitForFirstConsumer:** binding or provisioning is delayed until a Pod uses the PVC. The scheduler can jointly select a node and storage compatible with topology.

Immediate is simple and fits backends independent of node topology or where volumes can be mounted from any eligible node. For storage tied to a specific zone or topology, immediate provisioning may create a volume in a zone that has no suitable nodes for the Pod. In that case, the Pod may fail to schedule.

WaitForFirstConsumer allows the scheduler to evaluate constraints such as node affinity, resources, taints/tolerations, and storage topology before choosing placement. This mode is commonly useful for zonal block storage. The PVC may remain Pending until a referencing Pod is created; this can be expected behavior rather than an error.

~~~mermaid
flowchart TD
    PVC[PVC is created] --> Mode{volumeBindingMode}
    Mode -->|Immediate| Create[Bind PV or provision volume immediately]
    Create --> Bound[PVC Bound]
    Bound --> Pod[Pod is scheduled]
    Mode -->|WaitForFirstConsumer| Wait[Wait for Pod using PVC]
    Wait --> Schedule[Scheduler evaluates node and topology]
    Schedule --> Provision[Bind or provision compatible volume]
    Provision --> Bound2[PVC Bound]
    Bound2 --> Run[Pod runs on compatible node]
~~~

When using WaitForFirstConsumer, do not look at a Pending PVC alone and conclude the provisioner is broken. Check whether a Pod has been created, along with scheduling events, topology, and CSI provisioner logs.

## CSI: Bridge Between Kubernetes and Storage Backends

Container Storage Interface (CSI) is the standard interface enabling Kubernetes to integrate with various storage systems. A CSI driver typically runs components in the cluster:

- **Controller plugin:** performs storage backend operations such as creating, deleting, attaching, or detaching volumes depending on driver capabilities.
- **Node plugin:** runs on nodes and performs operations needed to stage, publish, or unpublish volumes for Pods.
- **External provisioner:** watches PVCs and calls the CSI driver controller to create volumes when dynamic provisioning is used.
- Other sidecars may support attaching, resizing, snapshots, or additional features depending on the driver.

Not every CSI driver supports every feature. Volume creation, attach, expansion, snapshots, cloning, and access modes must be verified against the driver's documentation and storage backend.

You can observe CSI components in the cluster by finding the Pods and DaemonSets deployed by the platform, typically in a system namespace. Namespace names, labels, and deployment layouts vary across clusters.

## Reclaim Policy and Data Lifecycle

When a PVC is deleted, the PV can be released from the claim. **Reclaim policy** determines how Kubernetes or the provisioner handles the underlying volume.

Two common policies:

- **Delete:** when the PV is released, the provisioner may delete the corresponding backend volume. This is often the default for StorageClasses unless configured otherwise.
- **Retain:** keeps the volume after the PVC is deleted so administrators can inspect, back up, or reuse it via a manual procedure.

With Retain, the PV generally enters the Released state and retains its reference to the old claim. Administrators must handle the existing data and stale metadata before the PV can be reused. Do not delete data or backend volumes until the true owner and retention requirements are confirmed.

For example, production database data usually needs stricter retention and backup procedures than temporary cache volumes. Reclaim policy must match the purpose of the data, not merely the workload type.

Deleting a PVC does not mean data has been backed up. Retain is not a backup either: it preserves the volume on the backend, but does not protect against hardware failure, accidental deletion, or data corruption. Snapshots, independent backups, and restore testing aligned with RPO/RTO requirements are necessary.

## Volume Expansion and Usage Constraints

Some StorageClasses allow PVC expansion when supported by the backend and CSI driver. A PVC can be updated to increase `resources.requests.storage`; shrinking capacity is generally not supported via standard PVC expansion.

Example increasing a request from 200 GiB to 300 GiB:

~~~yaml
spec:
  resources:
    requests:
      storage: 300Gi
~~~

When expanding, verify:

- The StorageClass has `allowVolumeExpansion: true`.
- The CSI driver and backend support resizing.
- The filesystem may require an expansion step after the block volume increases in size.
- Both the PVC and the filesystem inside the Pod reflect the new capacity.
- The backend has sufficient capacity and quota.

Access mode must also be chosen based on how the workload uses data. ReadWriteOnce (RWO) usually allows read-write mounting from one node at a time; multiple Pods on the same node may still share the volume depending on the driver and setup. ReadWriteMany (RWX) allows multiple nodes to mount read-write if supported by the backend. ReadWriteOncePod (RWOP) restricts a volume to read-write by a single Pod at a time when supported by the CSI driver. Access modes do not automatically guarantee safe concurrent application writes; applications still need locking and data consistency mechanisms.

## Choosing Static or Dynamic Provisioning?

| Criterion | Static Provisioning | Dynamic Provisioning |
| --- | --- | --- |
| When backend is created | Created before the PVC requests it | Created when a PVC references a StorageClass |
| Who prepares the volume | Administrators or infrastructure systems | Provisioner/CSI driver coordinating with backend |
| Level of self-service | Lower; requires coordination with the storage team | Higher; workloads request via PVC |
| Per-volume control | Can target an exact pre-existing volume | Based on StorageClass policies and parameters |
| Best suited for | Existing data, specialized environments, volumes provisioned via custom workflows | Workloads frequently creating PVCs, multi-tenant platforms, on-demand provisioning |
| Management focus | Matching PV/PVC accurately and tracking pre-provisioned resources | Drivers, StorageClasses, quotas, cost, and volume lifecycle |

The two approaches are not mutually exclusive. A cluster can use dynamic provisioning for most workloads and static provisioning for pre-existing data volumes or cases requiring manual control.

## Diagnosing Provisioning and Volume Attachment Errors

When a workload cannot use storage, identify which step failed: PVC failed to bind, provisioner failed to create the volume, volume failed to attach, or kubelet failed to mount the volume.

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| PVC Pending with Immediate | No matching PV or provisioner failed to provision | Check StorageClass, events, quotas, and CSI provisioner |
| PVC Pending with WaitForFirstConsumer | No Pod consuming the claim yet or scheduler cannot pick a node/topology | Check Pod, scheduling events, and topology |
| PVC not binding to static PV | Mismatched class, access mode, volume mode, capacity, or selector | Compare specs of the PVC and PV |
| Pod Pending or ContainerCreating with FailedAttachVolume | Backend or CSI controller failed to attach the volume | Check events, backend permissions, attachments, and controller logs |
| Pod with FailedMount | Node plugin, filesystem, secret, or mount configuration issue | Check kubelet, CSI node plugin, volume attributes, and events |
| PVC expansion does not complete | Driver/backend unsupported or resize failing | Check StorageClass, CSI controller, PVC conditions, and logs |
| Volume disappeared after deleting PVC | Delete reclaim policy removed the backend volume | Check policy, operation history, and backups |

Common commands:

~~~bash
# Inspect PVCs, PVs, and StorageClasses
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop
kubectl get pv
kubectl get storageclass

# Inspect Pods and attach/mount events
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Inspect volume details in a PV
kubectl describe pv <pv-name>
~~~

On self-managed clusters, continue by inspecting CSI controller and CSI node plugin logs. On managed clusters, some components may not be exposed to users; rely on events, metrics, and platform support tools.

Do not immediately delete and recreate a PVC when you see Pending. If the PVC is tied to critical data, deletion can trigger the reclaim policy and destroy the volume. Before modifying a claim, verify PV status, policy, backend volume, and backups.

## Principles for Designing Cluster Storage Services

- Decouple application storage requests from backend details using PVCs.
- Use static provisioning when volumes already exist or require per-resource control; use dynamic provisioning for self-service via StorageClasses.
- Design StorageClasses around actual capabilities and SLAs, clearly publishing performance, access modes, topology, cost, and backup guarantees.
- Choose Immediate or WaitForFirstConsumer based on topology and how the scheduler must coordinate with volumes.
- Choose reclaim policies based on data criticality and retention procedures.
- Verify which features the CSI driver supports before designing around resize, snapshots, clones, or RWX.
- Monitor storage quotas, backend capacity, provisioner health, attach, and mount operations.
- Maintain independent backups and test restores; do not treat PVs or PVCs as backups.
- Verify PV/PVC status before deleting claims or changing policies.

Static provisioning lets administrators prepare and publish existing volumes. Dynamic provisioning uses StorageClasses together with CSI provisioners to create volumes on PVC demand. StorageClasses act as a service tier catalog, while PVs/PVCs connect workload needs to backend resources. Understanding these mechanisms helps a cluster deliver predictable storage, manage data lifecycles, and operate stateful workloads more safely.
