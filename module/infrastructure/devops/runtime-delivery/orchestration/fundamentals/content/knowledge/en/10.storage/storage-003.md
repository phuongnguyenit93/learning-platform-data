# Decoupling Application Storage Needs from Storage Infrastructure Provisioning

## 1. Why Decouple Application Needs from Infrastructure?

An application that needs to store persistent data usually only knows how much capacity it needs, whether it reads or writes, whether it uses one Pod or multiple Pods, and how long the data must persist. The application should not have to know which cloud provider's SSD backs the volume, which zone it lives in, what protocol attaches it, or which system the infrastructure team uses to manage it.

Kubernetes separates these two sets of responsibilities through abstraction layers:

- **PersistentVolumeClaim (PVC):** a workload's storage request. A PVC describes capacity, access modes, volume mode, and optionally a StorageClass.
- **PersistentVolume (PV):** a storage resource represented in Kubernetes to fulfill a claim. A PV contains details about the actual volume, capacity, access modes, reclaim policy, and topology if applicable.
- **StorageClass:** describes a class of storage service and how to provision corresponding volumes. A StorageClass connects a PVC's request to a provisioner/driver and infrastructure parameters.
- **Container Storage Interface (CSI):** a standard interface enabling Kubernetes to coordinate with external storage drivers to create, delete, attach, mount, and manage volumes according to backend capabilities.

Applications reference PVCs in Pods. The platform team can change the StorageClass or CSI driver to use another kind of infrastructure without modifying mount paths in the application, provided requirements for capacity, access modes, volume mode, performance, and topology continue to be met.

Responsibility model:

```mermaid
flowchart TB
    APP[Application in Pod] -->|mounts at /var/lib/app| PODVOL[Pod volume reference]
    PODVOL --> PVC[PersistentVolumeClaim<br/>Workload requirement]
    PVC --> BIND[Binding / Provisioning]
    BIND <--> PV[PersistentVolume<br/>Storage resource in Kubernetes]
    PVC -. selects policy .-> SC[StorageClass<br/>Policy and service tier]
    SC --> CSI[CSI provisioner / driver]
    CSI --> INFRA[Storage infrastructure<br/>SSD, network disk, NAS, cloud volume]
    PV --> INFRA
```

This separation of layers allows workloads to express needs via the Kubernetes API while the platform decides how to fulfill them. It is a management boundary, not a promise that every StorageClass has identical performance or behavior.

## 2. PVC: Applications Declare What They Need

A PVC is a namespaced object. A Pod can only reference a PVC within the same namespace. A PVC typically declares three main requirements:

- **Capacity:** via `resources.requests.storage`.
- **Access modes:** how the workload needs to read/write the volume, such as ReadWriteOnce or ReadWriteMany.
- **Volume mode:** whether the volume is exposed as a filesystem or a raw block device.

A PVC can also specify a StorageClass to select a storage service. Example:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 20Gi
```

This PVC requests 20 GiB, filesystem mode, ReadWriteOnce access, and the StorageClass named `fast-ssd`. The application has not specified which physical disk holds the volume, which provider backs it, or which cloud API to call.

When a Pod needs to use the claim, declare the volume and mount path:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  containers:
    - name: api
      image: example/orders-api:1.4.0
      volumeMounts:
        - name: orders-data
          mountPath: /var/lib/orders
  volumes:
    - name: orders-data
      persistentVolumeClaim:
        claimName: orders-data
```

The application reads/writes at `/var/lib/orders` like a normal filesystem directory. Kubernetes connects this mount path to the PVC, then to the PV and the provisioned volume. When the Pod is deleted and another Pod referencing the same PVC is created, the data persists according to the lifecycle of the volume and backend.

A PVC is a storage request, not a copy of the data and not a directory on a node. If the claim is not yet bound or the volume has not mounted successfully, the Pod may not be able to start.

### Distinguishing Persistent Data from Temporary Data

Not all container data needs a PVC:

- **Container writable layer:** data written to the container's own filesystem; should not be used to store data that must survive container or Pod replacement.
- **`emptyDir`:** a temporary volume created for a Pod, shareable across containers in the same Pod. Data survives container restarts, but is deleted when the Pod is removed from the node.
- **ConfigMap, Secret, and projected volumes:** provide configuration or sensitive data to a Pod; they do not replace a persistently writable application data store.
- **PVC:** references a persistent storage volume whose lifecycle is independent of a specific Pod, subject to reclaim policies and backend policies.

For example, a cache can be placed in `emptyDir` if the application can regenerate it; order data or a database requires a PVC and a separate backup strategy. Choosing the wrong volume type can cause data to vanish on Pod replacement or increase storage costs unnecessarily.

## 3. PV: Representing a Provisioned Storage Resource

A PV is a cluster-scoped object that does not belong to a specific namespace. A PV describes a volume that can be consumed by a compatible PVC. Common fields include:

| Attribute | Meaning |
|---|---|
| `capacity.storage` | Advertised volume capacity |
| `accessModes` | Supported volume access modes |
| `volumeMode` | Filesystem or Block |
| `storageClassName` | StorageClass to which the PV belongs |
| `persistentVolumeReclaimPolicy` | How the PV is handled after the claim is released |
| `claimRef` | The PVC currently bound to the PV |
| `nodeAffinity` | Node/topology constraints governing where the volume can be accessed |
| `csi` or other volume type | Details of the storage source and corresponding driver |

PVs can be created in two ways:

- **Static provisioning:** an administrator or infrastructure system creates a PV in advance pointing to an existing volume. A PVC then matches an eligible PV.
- **Dynamic provisioning:** a PVC requests a StorageClass; a provisioner creates a new volume and Kubernetes creates the corresponding PV to bind with the claim.

Example of a static PV using CSI (illustrative; driver name and volume handle depend on environment):

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: orders-data-pv
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: csi.example.com
    volumeHandle: volume-7f31a2
    fsType: ext4
```

The example PV represents an existing volume managed by a CSI driver. `volumeHandle` is an identifier understood by the driver; it is not a path used by the application. An empty StorageClass indicates this PV does not belong to a named StorageClass. A PVC wishing to bind to a classless PV must explicitly declare `storageClassName: ""`.

In production, never manually create a PV with a fake volume handle or reuse a volume that is actively being written to by another workload. Pointing to the wrong volume can cause data corruption or unauthorized access.

## 4. StorageClass: Selecting Storage Services and Provisioning Policies

StorageClass is a cluster-scoped object. It specifies which provisioner creates volumes and can carry driver-specific parameters. Consequently, a PVC only needs to reference a StorageClass name instead of embedding cloud provider details in the Pod.

Illustrative example:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
parameters:
  media: premium-ssd
  performance-tier: high
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

Meaning of the fields:

- `provisioner`: name of the provisioner/CSI driver responsible for provisioning volumes.
- `parameters`: driver-defined parameters, such as disk type, performance tier, encryption, or filesystem. These values are not portable across all drivers.
- `reclaimPolicy`: reclaim policy for PVs created from this StorageClass.
- `allowVolumeExpansion`: allows requesting PVC capacity expansion if supported by the driver and filesystem.
- `volumeBindingMode`: controls when volume binding/provisioning occurs relative to Pod scheduling.

A cluster can provide multiple StorageClasses, for example:

| StorageClass | Purpose | Characteristics to Verify |
|---|---|---|
| `fast-ssd` | Databases or latency-sensitive workloads | IOPS, throughput, latency, capacity limits, and zones |
| `standard-hdd` | Infrequently accessed data or batch jobs | Cost, sequential throughput, latency, and scalability |
| `shared-nfs` | Multiple Pods needing read/write access to the same filesystem | RWX, locking, shared throughput, and NAS availability |
| `encrypted-block` | Data requiring volume-layer encryption | Key management, encryption scope, and rotation procedures |

A class name is merely a selection label; exact performance or features cannot be inferred from the name alone. You must consult platform policies and CSI driver specifications. PVCs using the same StorageClass name in two different clusters can still be backed by different backends and parameters.

If a PVC omits `storageClassName`, the cluster may assign a default StorageClass if configured. If `storageClassName: ""` is declared, the PVC requests a PV not belonging to any named StorageClass and opts out of dynamic provisioning via the default class. These two cases have distinct meanings.

## 5. Static Provisioning and Dynamic Provisioning

### Static Provisioning

An administrator prepares a volume on the backend, then creates a PV representing that volume. A matching PVC binds to the PV. This approach is useful when:

- The volume already exists and holds data that must be preserved.
- Infrastructure requires manual provisioning or approval.
- A workload must attach to a specific pre-existing volume.
- The cluster uses specialized devices or storage without a dynamic provisioner.

The drawback is that administrators must track PV lifecycles, capacity, and claim-to-volume relationships. With a large number of workloads, creating PVs manually increases operational overhead.

### Dynamic Provisioning

When a PVC requests a StorageClass, a provisioner can automatically create the backend volume and corresponding PV. General flow:

1. A workload creates a PVC with capacity, access modes, and a StorageClass.
2. Kubernetes searches for a matching PV or triggers the dynamic provisioner via the StorageClass.
3. The CSI controller calls the backend API to create the volume.
4. The provisioner publishes a PV representing the new volume.
5. The PV and PVC are bound.
6. When a Pod is scheduled, the kubelet and CSI node plugin perform the required operations so the volume can be mounted or published on the node.

Dynamic provisioning allows application teams to self-declare requirements under established policies while the platform team controls drivers, service tiers, and permitted parameters.

Dynamic provisioning flow diagram:

```mermaid
sequenceDiagram
    participant App as Workload
    participant API as Kubernetes API
    participant Prov as External provisioner / CSI controller
    participant Backend as Storage backend
    participant Node as Kubelet / CSI node plugin
    App->>API: Create PVC with StorageClass
    API-->>Prov: Notify claim needing provisioning
    Prov->>Backend: CreateVolume
    Backend-->>Prov: Volume ID
    Prov->>API: Create PV and bind PVC
    API-->>App: PVC Bound
    App->>API: Create Pod referencing PVC
    API-->>Node: Pod assigned to node
    Node->>Backend: Attach/Stage/Publish per driver
    Backend-->>Node: Volume ready
    Node-->>App: Container sees mount path
```

Actual CSI operation names and ordering depend on the volume type and driver. For some backends, attach is unnecessary; for network volumes, the node plugin may mount directly. The diagram illustrates primary responsibilities rather than an exact trace for every implementation.

## 6. Binding: Which PV Is Matched to a PVC?

Kubernetes binds a PVC to a suitable PV. A bound PV serves only that claim at a time; a PVC binds to a single PV. Matching evaluates attributes such as:

- PV capacity must satisfy at least the capacity requested by the PVC.
- PV access modes must be compatible with the PVC request.
- Volume mode must be compatible.
- StorageClass must match, except for explicitly declared classless cases.
- PVC selector (if specified) must match labels on the PV.
- When scheduling a Pod using the claim, the scheduler also checks PV node affinity/topology to choose a node that can access the volume.

Common states:

| PVC Phase | Meaning |
|---|---|
| `Pending` | No suitable PV found yet or waiting for dynamic provisioning/binding |
| `Bound` | Matched and bound to a PV |
| `Lost` | The bound volume/PV has been lost or no longer meets expected state |

PVs have phases such as `Available`, `Bound`, `Released`, and `Failed`. `Released` means the previous claim was released, but the volume is not yet ready to bind to another claim. With the `Retain` reclaim policy, a PV generally needs administrator handling and preparation before reuse.

A PVC in `Pending` is not necessarily an error. If the StorageClass uses `WaitForFirstConsumer`, the claim waits until the scheduler knows where the Pod will run so it can provision a volume in the right topology. Conversely, if the class uses `Immediate`, the volume can be provisioned/bound as soon as the PVC is created, before any consumer Pod exists.

## 7. Volume Topology and WaitForFirstConsumer

Many types of block storage are tied to a specific zone or set of nodes. For example, a volume created in `zone-a` might only attach to nodes in that zone. If a Pod is forced to run in `zone-b`, the workload will be unable to use the volume.

A StorageClass can select:

- `Immediate`: provision/bind the volume as soon as the PVC is created.
- `WaitForFirstConsumer`: delay provisioning/binding until a Pod uses the PVC; the scheduler can jointly evaluate Pod resources and storage topology.

Example:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

With `WaitForFirstConsumer`, when a Pod references the PVC, the scheduler identifies a suitable node. The provisioner can then create the volume in a topology compatible with that node. This mechanism helps avoid creating a volume in a zone that has no eligible nodes for the Pod.

However, `WaitForFirstConsumer` cannot resolve every conflict. If node affinity, taints, resource requests, or topology spread constraints have no valid solution, the Pod remains Pending. If a workload needs to run across multiple zones while using single-zone block volumes, the design should consider StatefulSet replicas, per-replica volumes, or appropriate distributed storage.

When inspecting volume topology, examine node labels, PV node affinity, StorageClass binding mode, Pod/PVC events, and topology information advertised by the CSI driver.

## 8. Access Modes and Volume Modes

### Access Modes

Access modes describe how a volume can be mounted/claimed based on backend capabilities:

| Access Mode | General Meaning |
|---|---|
| `ReadWriteOnce` (RWO) | Can be mounted read-write by one node. Multiple Pods on the same node can use the volume if the backend and mount method allow. |
| `ReadOnlyMany` (ROX) | Can be mounted read-only by multiple nodes. |
| `ReadWriteMany` (RWX) | Can be mounted read-write by multiple nodes. |
| `ReadWriteOncePod` (RWOP) | Restricts the volume to read-write by a single Pod cluster-wide; requires appropriate CSI support. |

RWO does not mean only one Pod can access it. If multiple Pods on the same node use a claim, the backend may allow it because RWO restricts at the node level. RWX also does not automatically resolve concurrent write conflicts; the application still needs locking, transactions, or appropriate consistency mechanisms.

Access mode is a declaration and matching condition for claims and volumes; it does not replace operating system permissions, file permissions, database locks, or backend security policies. Actual capabilities depend on the driver and storage type.

### Volume Modes

- `Filesystem`: the volume is presented as a filesystem and mounted into a path inside the container. This is the default mode.
- `Block`: the volume is presented as a raw block device. The application must understand how to read/write a block device and is responsible for managing the appropriate data format.

Example PVC using block mode:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: raw-disk
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  storageClassName: block-ssd
  resources:
    requests:
      storage: 50Gi
```

A Pod consuming a block volume declares `volumeDevices` instead of `volumeMounts`:

```yaml
containers:
  - name: database
    image: example/database:3.2
    volumeDevices:
      - name: data
        devicePath: /dev/database-disk
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: raw-disk
```

Choosing the wrong volume mode or access mode can prevent the PVC from binding or cause the driver to reject mounting. Verify that the driver and backend support the combination required by the workload.

## 9. Data Lifecycle: Pod, PVC, PV, and Backend

An important principle is that Pod lifecycle is not identical to data lifecycle:

- Deleting a Pod generally does not delete the PVC referenced by the Pod.
- A new Pod can reference the same PVC to continue using the data.
- Deleting a PVC releases the claim; the PV transitions to a state governed by its reclaim policy.
- Reclaim policy determines how the PV is handled after the PVC is released.
- Backend storage may remain or be deleted depending on the provisioner, reclaim policy, and driver rules.

Two common reclaim policies:

| Policy | Behavior |
|---|---|
| `Delete` | When the PVC is deleted and the PV is released, the provisioner may delete both the PV and the corresponding backend volume. |
| `Retain` | Keeps the storage resource and data for manual administrator handling before reuse. |

For example, a StorageClass using `Delete` might suit temporary volumes tied to an application lifecycle, but it is very dangerous if operators accidentally delete a PVC containing production data. For critical data, choose reclaim policies, backups, and controlled deletion procedures carefully.

Do not treat `Retain` as a backup. It only preserves the volume after the claim is released; it does not protect against filesystem corruption, deleting data inside the volume, ransomware, or backend failures.

### StatefulSet and Dedicated Volumes per Replica

For workloads with stable identity that need dedicated volumes, StatefulSet supports `volumeClaimTemplates`. Kubernetes creates a separate PVC for each Pod ordinal:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
  replicas: 3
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
          image: example/database:3.2
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 100Gi
```

Kubernetes creates separate claims, such as `data-database-0`, `data-database-1`, and `data-database-2`. When an ordinal Pod is recreated, the StatefulSet can reattach the corresponding claim. Scaling a StatefulSet down does not by default delete PVCs created from `volumeClaimTemplates`; inspect the PVC retention policy and data retention procedures for your Kubernetes version and configuration.

## 10. Volume Expansion, Snapshots, and Backups

### Expanding a PVC

If the StorageClass permits expansion and the CSI driver/backend supports it, a PVC can be grown by updating `resources.requests.storage`. Kubernetes does not support shrinking PVCs through standard resize workflows.

Example increasing from 20Gi to 40Gi:

```yaml
spec:
  resources:
    requests:
      storage: 40Gi
```

After updating, the CSI controller can expand the backend volume. The filesystem may also need to be resized by the kubelet/driver when the volume is attached/mounted. Resize status depends on the backend, filesystem, and driver; monitor PVC conditions and events. Do not assume the increased capacity is ready merely because the manifest was updated.

### Snapshots

Kubernetes supports a snapshot API via CSI VolumeSnapshots when the cluster has the required snapshot components installed and the CSI driver supports the feature. Snapshots can create point-in-time copies of a volume and provision new PVCs from a snapshot if supported by the driver.

A snapshot is not by default a complete backup:

- Snapshots may reside on the same backend or in the same failure domain as the source volume.
- A crash-consistent snapshot is not necessarily equivalent to an application-consistent one.
- Databases may require quiescing, flushing, or dedicated backup mechanisms.
- Retention periods, encryption, access permissions, and restore capability must be verified.

Backups require independent copies aligned with RPO/RTO targets and regular restore testing. PVCs/PVs only describe how storage is attached; they do not automatically establish a backup strategy.

## 11. CSI: Boundary Between Kubernetes and Storage Providers

CSI allows Kubernetes to work with many types of storage systems through drivers. A CSI deployment typically has two groups of components:

- **CSI controller plugin:** performs volume management operations on the control plane side or against the backend, such as create, delete, attach/detach, snapshot, or resize.
- **CSI node plugin:** runs on worker nodes and performs operations needed to stage/publish volumes into the Pod environment.

Auxiliary components such as external-provisioner, external-attacher, external-resizer, and snapshot-controller/sidecars coordinate with the CSI driver to perform their respective functions. Not all drivers support every feature.

When a Pod cannot mount a volume, the error can occur at several layers:

1. The PVC is not bound to a PV.
2. The provisioner cannot create the volume due to quotas, credentials, or backend API errors.
3. Controller attach fails because the volume is attached elsewhere or the node is incompatible.
4. The CSI node plugin cannot mount the filesystem or device.
5. Permissions, filesystem, or security context prevent the container from accessing the path.

Do not inspect only Pod status. Cross-check PVC, PV, StorageClass, events, CSI controller logs, CSI node plugin logs, and backend status.

## 12. Security and Access Control for Data

Decoupling PVCs from infrastructure does not automatically secure data. Access controls must be designed across multiple layers:

- **Kubernetes RBAC:** control who can create, read, edit, or delete PVCs, PVs, StorageClasses, and Secrets containing credentials.
- **Namespaces and quotas:** limit how much storage workloads can request and which StorageClasses are permitted via admission policies.
- **Filesystem permissions:** configure UID/GID, `runAsUser`, `fsGroup`, and directory permissions suited to the application and CSI driver.
- **Backend access control:** restrict who or which nodes can attach/mount volumes.
- **Encryption:** encrypt data at rest and in transit if supported by the backend/driver; manage keys and rotation.
- **Backup/restore access:** restrict permissions to read snapshots and restore volumes, separated from application runtime permissions.

Do not grant PV or StorageClass administrative permissions to every application team if they only need to create PVCs. Application teams usually need permission to declare claims within a namespace; the platform team controls StorageClasses, CSI drivers, and backend policies.

## 13. Process for Selecting a Storage Class for a Workload

Before creating a PVC, determine application requirements:

1. **Data nature:** temporary data, regenerable cache, persistent data, or long-term archival data?
2. **Capacity and growth:** initial capacity, growth rate, maximum limits, and resize needs.
3. **Access patterns:** read-heavy, write-heavy, sequential/random access, IOPS, and throughput.
4. **Access topology:** single node, multiple Pods on one node, or multiple nodes; filesystem or block device?
5. **Availability and topology:** is the volume zone/node dependent? Does the workload need multi-zone distribution?
6. **Data protection:** reclaim policy, snapshots, backups, encryption, retention, and restore procedures.
7. **Cost and operations:** cost per capacity/IOPS, snapshot fees, quotas, attach limits, and support responsibilities.

Then select an appropriate StorageClass according to platform policy, create the PVC, and reference the claim in the Pod. Verify binding, topology, mounting, access permissions, and actual performance using a representative workload.

## 14. Diagnosing When a PVC or Pod Cannot Use Storage

Common commands:

```bash
# View claims in a namespace
kubectl get pvc -n production

# See why a PVC is not bound
kubectl describe pvc orders-data -n production

# View PVs and reclaim status
kubectl get pv
kubectl describe pv <pv-name>

# View StorageClasses
kubectl get storageclass
kubectl describe storageclass fast-ssd

# View the Pod referencing the claim and mount events
kubectl describe pod <pod-name> -n production

# View recent events in the namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

Common symptoms:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| PVC in Pending, no PV | No matching PV or dynamic provisioner not functioning | StorageClass, provisioner, quota, PVC events |
| PVC Pending with WaitForFirstConsumer | No consumer Pod yet for the scheduler to determine topology | Pod referencing claim, scheduler events, node topology |
| PVC Pending with Immediate | Volume provisioning/binding failed or class does not exist | StorageClass, CSI controller, backend API |
| Pod Pending even though PVC is Bound | Node lacks resources, affinity, or PV node affinity mismatch | Pod events, scheduler, PV nodeAffinity |
| Pod in ContainerCreating with FailedMount | Attach/mount, CSI node plugin, filesystem, or permission error | Pod events, kubelet and CSI node logs |
| Pod fails when writing data | Read-only mount, permissions, full filesystem, or backend error | Security context, df, filesystem, backend metrics |
| PVC is Lost or PV Released | Volume/PV no longer attached to the current claim | PV claimRef, reclaim policy, and backend state |
| Resize does not complete | Driver/backend or filesystem has not expanded | PVC conditions/events, CSI resizer, and node plugin |

When troubleshooting, do not delete a PVC or PV just to retry creation. First verify where the data lives, what the reclaim policy is, and whether the backend volume will be deleted when the claim is released.

## 15. Practical Scenario: Migrating a Workload to Another Storage Class

An `orders` service uses a 20Gi PVC from StorageClass `standard`. The platform team wants to migrate the data to an SSD tier with higher IOPS. The application only references the `orders-data` claim and knows nothing about device names or provider APIs.

A controlled migration process may include:

1. Confirm existing data, used capacity, consistency requirements, and maintenance window.
2. Create a new PVC with StorageClass `fast-ssd` and appropriate capacity.
3. Provision the new volume and verify the PVC is `Bound`.
4. Copy the data using a job or appropriate backup/restore tool; for databases, use a procedure ensuring consistency.
5. Verify permissions, checksums, data integrity, and performance on the new volume.
6. Cut over the workload to the new claim via a rollout or tested failover procedure.
7. Monitor the application and keep the old volume under retention policy during the validation period.
8. Delete the old claim/volume only after data verification and approval under operational procedures.

Changing `storageClassName` on an already Bound PVC is not a general way to migrate a volume to another backend. StorageClass is used during provisioning/binding; migrating backends usually requires creating a new volume and migrating data. Exact methods depend on driver and application capabilities.

## 16. Operational Principles to Remember

- Applications declare needs via PVCs; the platform provides StorageClasses, PVs, and CSI drivers.
- Choose access modes, volume modes, and topology according to actual backend capabilities.
- Do not equate deleting a Pod with deleting data; track PVC, PV, and backend volume lifecycles separately.
- Know the reclaim policy before deleting a PVC, especially with `Delete`.
- Use `WaitForFirstConsumer` when volume topology needs to coordinate with scheduling decisions.
- Do not treat `ReadWriteOnce` as an application locking mechanism; design separate transactions/locking if multiple processes can write.
- Maintain backups and run restore drills; snapshots do not replace independent copies.
- Monitor capacity, IOPS, latency, attach limits, CSI errors, and mount times.
- Verify container access permissions after mount; a Bound PVC does not guarantee the application can read/write successfully.

## 17. Self-Check

1. Why do PVCs keep applications from directly declaring disk types or cloud provider APIs?
2. Distinguish PV and PVC in terms of scope and responsibility.
3. How does StorageClass participate in dynamic provisioning?
4. When should static provisioning be used instead of dynamic provisioning?
5. What problem does `WaitForFirstConsumer` solve when volumes have zone topology?
6. Does `ReadWriteOnce` mean only one Pod can use the volume? Distinguish it from `ReadWriteOncePod`.
7. If a Pod is deleted while the PVC still exists, is the data deleted as well? At what stage does reclaim policy take effect?
8. Why do snapshots not completely replace backups?
9. If a PVC is Bound but a Pod encounters `FailedMount`, which layers should be checked?
10. Why can you not simply change `storageClassName` on a Bound PVC to switch backends?

**Suggested Answers:**

1. PVCs express capacity, access modes, and volume mode; StorageClass/CSI determine how infrastructure provides the volume.
2. PV is a cluster-scoped storage resource; PVC is a namespaced workload request bound to a PV.
3. A PVC references a StorageClass; the provisioner/CSI driver uses the class configuration to create the backend volume and corresponding PV.
4. Static provisioning is suited when a volume already exists, its data must be preserved, or provisioning must be done manually.
5. It delays binding/provisioning until a Pod exists so the scheduler can consider compatible nodes and topology.
6. RWO restricts read-write mounting to one node, allowing multiple Pods on the same node to use it; RWOP restricts read-write access to one Pod across the cluster if supported by CSI.
7. Deleting a Pod normally does not delete the PVC. Reclaim policy applies when the PVC is released; `Delete` may remove the backend volume, whereas `Retain` keeps it for manual handling.
8. Snapshots may share the same failure domain, may only be crash-consistent, and require a restore workflow; backups require independent copies and restore testing.
9. Check PVC/PV, node topology, attach/detach, CSI controller/node plugins, kubelet, filesystem, and permissions.
10. StorageClass is evaluated during provisioning/binding. Migrating backends usually requires a new volume, data copy, and workload cutover.
