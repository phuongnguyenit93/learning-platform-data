# Identifying Data That Must Survive Workload Replacement

Pods and containers in Kubernetes undergo frequent lifecycle changes. Containers can be restarted, Pods can be deleted to roll out a new version, nodes can be drained or fail, and controllers can create replacement Pods to maintain replica counts. Therefore, data written inside a workload must be classified by its desired retention duration.

A temporary file used only during a single processing run can be stored in the container filesystem or **emptyDir**. Data that must survive a container restart but only within the Pod lifecycle can be placed in a Pod-scoped volume. Business data that must survive Pod replacement must be stored on a PersistentVolume, an external storage service, or a data system with equivalent durability mechanisms. Configuration and secrets also have their own lifecycle and are usually provided via ConfigMap or Secret rather than stored like business data.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, accurately identifying data lifecycles helps learners select the right storage type, design stateful workloads, avoid data loss during rollouts or self-healing, and build verifiable backup/restore processes.

## 1. Start with the Question: How Long Must the Data Survive?

Before choosing a volume, determine which data is acceptable to lose and which data must be retained. An application typically has several categories of data:

- **Single-run temporary data:** intermediate files, extracted archives, regenerable caches, sockets, or scratch files.
- **Data shared within a Pod lifecycle:** temporary files that need to be shared across containers in the same Pod—for example, an init container producing a file for the main container to consume.
- **Data that must survive a container restart:** state or files that a process needs to read again when the kubelet creates a new container in the same Pod.
- **Data that must survive Pod replacement:** business data, database files, uploads, or checkpoints that must be preserved when the old Pod is deleted and a new Pod is created.
- **Data that must survive node or zone failure:** data that must be stored on a storage backend accessible from another node or zone according to recovery objectives.
- **Long-term recovery copies:** backups or snapshots that can restore data after application bugs, accidental deletion, data corruption, or infrastructure failure.

The table below maps lifecycle requirements to storage choices:

| Data Type | Container Restart | Pod Replacement | Node Loss or Pod Rescheduled to Another Node | Common Choices |
|---|---|---|---|---|
| Scratch files, regenerable cache | May be lost | Lost | Lost | Writable layer or emptyDir |
| Files shared between containers in the same Pod | Preserved if Pod remains | Lost | Lost with the Pod | emptyDir |
| Files that must survive container restart but not Pod replacement | Preserved if volume stays attached to Pod | Lost if Pod-scoped volume is non-persistent | Depends on volume type | Pod volume or emptyDir |
| Business data that must survive Pod replacement | Should not rely on container filesystem | Must persist | Must consider topology and backend | PVC/PV or external storage service |
| Data needing recovery after accidental deletion/corruption | Must exist in backups | Must exist in backups | Must exist outside failed node/zone | Backups, snapshots, and restore procedures |

No single volume type automatically satisfies every objective. For example, a PVC can help data survive Pod replacement, but it does not automatically protect data from delete commands, application bugs writing bad data, or incidents that corrupt the backend.

## 2. Lifecycle of the Container Filesystem

Each container has its own filesystem, typically consisting of read-only image layers and a writable layer for runtime changes. Files written by an application to a path without a mounted volume usually reside in the container's writable layer.

When a container restarts inside the same Pod, the runtime creates a new container instance. The old instance's writable layer is not a place for persistent storage; files written only there can be lost. The Pod object may keep the same UID and Pod IP, but that does not turn the old container's filesystem into durable storage.

~~~mermaid
flowchart TD
    A["Pod exists"] --> B["Container instance A"]
    B --> C["Writes file to writable layer"]
    C --> D["Container exits or is restarted"]
    D --> E["Container instance B is created"]
    E --> F["New writable layer"]
    F --> G["Files only in old layer are gone"]
~~~

For example, an application writes uploaded files to **/app/uploads** without mounting a volume at that path. When the container restarts or the Pod is replaced, uploaded files may disappear. If uploaded files are user data that must be kept, the application must write to a PVC, object storage, or an appropriate data service.

The container filesystem is suitable for:

- Binaries and libraries baked into the image.
- Regenerable temporary files.
- Local caches that are not the primary data source.
- Log files when the log collection system uses another mechanism; typically, logs should be written to stdout/stderr for the runtime and logging platform to collect.

The writable layer should not be used to store database files, uploaded files, or business state that must be preserved.

## 3. emptyDir: Temporary Data in the Pod Lifecycle

emptyDir is a volume created when a Pod is assigned to a node. Containers in the same Pod can mount the same volume to share files. The volume exists for the Pod lifecycle and is preserved across container restarts, but it is deleted when the Pod is removed from the node or the Pod lifecycle ends.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "mkdir -p /work && echo ready > /work/state.txt"]
      volumeMounts:
        - name: workdir
          mountPath: /work
  containers:
    - name: worker
      image: example/report-worker:1.0
      volumeMounts:
        - name: workdir
          mountPath: /work
  volumes:
    - name: workdir
      emptyDir: {}
~~~

In the example, the init container creates **state.txt** before the worker container starts. Both see the file via the **workdir** volume. If the worker container restarts while the Pod still exists, the file remains in emptyDir. If the Pod is deleted and the controller creates a new Pod, the new Pod's emptyDir is a brand-new volume and the old file is gone.

### 3.1. When to Use emptyDir?

- Creating intermediate files between an init container and the main container.
- Keeping a regenerable cache for the lifetime of the Pod.
- Storing temporary content while processing requests or batches.
- Sharing temporary data between a sidecar and the main container in the same Pod.

Do not use emptyDir for data that must survive Pod replacement, node loss, or rescheduling the workload to another node.

### 3.2. Memory-Backed emptyDir

You can use **medium: Memory** to create a tmpfs-backed emptyDir:

~~~yaml
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
~~~

This approach is useful for temporary files requiring fast access, but the data consumes RAM and counts toward the Pod/container memory usage as managed by Kubernetes and cgroups. If sizeLimit is not set, the amount of data can be constrained by available memory resources and other Pod/node limits. Using memory-backed emptyDir for large files can increase the risk of OOM or MemoryPressure.

## 4. Pod Volumes and Different Storage Types

A Pod has a `volumes` field to declare storage sources, while each container uses `volumeMounts` to attach a volume to a path in the container filesystem. One volume can be mounted into multiple containers within the same Pod.

Some common volume types:

| Volume Type | Lifecycle and Characteristics | Use Cases |
|---|---|---|
| emptyDir | Tied to Pod lifecycle; deleted when Pod terminates on the node. | Temporary files, cache, file exchange within a Pod. |
| configMap | Provides configuration from a ConfigMap; not business data storage. | Configuration files, application parameters. |
| secret | Provides sensitive data from a Secret; requires proper access control and encryption. | Credentials, certificates, tokens. |
| hostPath | Accesses a path on the node filesystem; tied to a specific node. | Certain infrastructure agents or workloads with special requirements. |
| PVC/PV | Uses storage managed independently of container/Pod lifecycle according to backend and policy. | Databases, uploaded files, and data that must survive Pod replacement. |
| CSI ephemeral volume | Volume provided by a CSI driver for the Pod lifecycle. | Temporary storage or specialized integration supported by the driver. |

hostPath is not a default choice for data that must be durable. If the Pod is created on another node, the path may not exist or may contain different contents. Using hostPath also introduces security constraints and node dependencies; it requires a clear justification and strict access control.

ConfigMaps and Secrets can be mounted as files or injected into environment variables, but they are configuration sources. Changing a ConfigMap/Secret does not mean the application automatically reloads it. Environment variables are read only when the container starts; volume mounts can be updated via Kubernetes mechanisms, but the application must be able to reread them. Do not store user data or database state in ConfigMaps/Secrets.

## 5. PersistentVolume and PersistentVolumeClaim

Kubernetes separates storage requests from storage backend details:

- **PersistentVolume (PV):** represents a storage resource whose lifecycle is independent of a Pod.
- **PersistentVolumeClaim (PVC):** a workload's request for capacity, access modes, and optionally a StorageClass.
- **StorageClass:** describes a storage tier or provisioning policy, usually tied to a provisioner/CSI driver.

~~~mermaid
flowchart TD
    A["Pod template references PVC"] --> B["PersistentVolumeClaim"]
    B --> C{"Matching PV exists?"}
    C -->|"Yes"| D["Bind PVC to PV"]
    C -->|"No and dynamic provisioner available"| E["StorageClass / CSI provisioner"]
    E --> F["Create backend storage and PV"]
    F --> D
    D --> G["Kubelet / CSI node plugin mounts volume"]
    G --> H["Container reads and writes data"]
~~~

A PVC can be pre-created and bound to an existing PV, or a dynamic provisioner can create a PV based on a StorageClass. When a Pod references a bound PVC, the kubelet and CSI driver perform attach/mount operations depending on the storage type and node.

Example of a PVC requesting 20Gi of storage:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 20Gi
~~~

A Pod or workload references the PVC by claim name:

~~~yaml
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: catalog-data
~~~

A PVC does not directly hold data. It is a request and a link to a PV/storage backend. Data is stored on the storage system that the PV represents.

### 5.1. Dynamic Provisioning and StorageClass

StorageClass enables a cluster to automatically provision storage when a matching PVC is created. Key properties include:

- The provisioner or CSI driver that creates the volume.
- `parameters` describing disk type, tier, or backend features.
- `reclaimPolicy` defining how the PV is handled after the PVC is deleted.
- `volumeBindingMode` affecting binding timing and interaction with topology.
- `allowVolumeExpansion` determining whether capacity can be expanded through the PVC, depending on the driver.

For example, a StorageClass can use **WaitForFirstConsumer** to delay binding/provisioning until the scheduler knows which topology the Pod will run in. This helps choose storage matching the Pod's zone/node. If a volume is already constrained to one zone, a new Pod may not be able to run in another zone if the backend does not support cross-zone access.

### 5.2. PVCs Can Survive Pod Replacement

When a Pod is deleted, the PVC usually remains because a PVC is an object independent of the Pod. A new Pod can reference the same claim and remount the data. This process may take time because the volume must be detached from the old node and attached/mounted on the new node.

Reattachment also depends on:

- Access modes and CSI driver capabilities.
- Whether the storage backend is reachable from the new node.
- PV topology, zone, and node affinity.
- Whether the old node has released the volume.
- Whether the backend is in a degraded or recovering state.

PVCs help decouple data from Pods, but they do not guarantee every Pod replacement will be instantaneous or that a volume can move to any arbitrary node.

## 6. Access Modes and Concurrent Access

A PVC declares access modes to describe how the volume can be mounted. Common modes include:

| Access Mode | General Meaning | Notes |
|---|---|---|
| ReadWriteOnce (RWO) | Can be mounted read-write by a single node. | Does not mean only one Pod; multiple Pods on the same node may share it depending on backend. |
| ReadOnlyMany (ROX) | Can be mounted read-only by multiple nodes. | Backend and driver must support it. |
| ReadWriteMany (RWX) | Can be mounted read-write by multiple nodes. | Requires a filesystem/backend supporting sharing and concurrent access handling. |
| ReadWriteOncePod (RWOP) | Restricts the volume to read-write by a single Pod. | Requires CSI driver support; useful when single-Pod attachment is needed. |

Access mode is a matching and mount condition enforced by the storage system/Kubernetes. It does not replace locks, transactions, or synchronization mechanisms inside the application. RWX only allows multiple nodes to mount according to backend capabilities; it does not by itself prevent two processes writing the same file from conflicting.

For example, two replicas writing to the same configuration file or database file on an RWX volume can corrupt data if the application is not designed for multi-writer access. If a workload needs a single database writer, use an appropriate database architecture, leader election, or a storage access mode/claim designed for that model.

ReadWriteOnce must also be understood accurately: it means read-write on one node, not one Pod. If you need a single-Pod constraint, consider RWOP and verify CSI driver support.

## 7. StatefulSet and Stable Storage Identity

Deployments suit many stateless applications where replicas are interchangeable. For workloads requiring stable identity and dedicated storage per replica, StatefulSet is generally more appropriate.

StatefulSet provides:

- Stable ordinal-based Pod names, such as db-0, db-1.
- Ordered creation, updates, and deletion according to the StatefulSet policy.
- Stable network identity, typically combined with a headless Service.
- Dedicated PVCs created from `volumeClaimTemplates` for each ordinal.

Example StatefulSet with one volume claim per replica:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 2
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: database
          image: example/ledger-db:1.0
          ports:
            - name: db
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 50Gi
~~~

This StatefulSet can create corresponding claims such as **data-ledger-0** and **data-ledger-1**. When Pod **ledger-0** is replaced, the new Pod has the same ordinal/name but a new UID and can remount PVC **data-ledger-0**. Dedicated PVCs help preserve each replica's data across the Pod lifecycle.

StatefulSet does not automatically turn an application into a safe distributed database. The application still needs replication protocols, quorum, leader election, backups, failover, and appropriate data recovery procedures. StatefulSet manages Pod/PVC identity and lifecycle; data consistency is handled by the application and storage system.

When scaling a StatefulSet down, created PVCs may remain depending on the retention policy. When deleting a StatefulSet, PVCs should also not be assumed to be automatically deleted or automatically kept in every configuration. Check the StatefulSet's **persistentVolumeClaimRetentionPolicy** and the PV's reclaim policy before deleting or scaling.

## 8. Reclaim Policy: What Happens When a PVC Is Deleted?

When a PVC is deleted, the PV can be handled according to its reclaim policy:

| Reclaim Policy | General Behavior | Risks to Know |
|---|---|---|
| Retain | The PV transitions to Released state and the storage resource can be kept for administrator handling. | Requires a reclaim procedure or creating a new claim; the old PV does not automatically return to Available. |
| Delete | Both the PV and the storage backend are deleted by the provisioner according to driver capabilities. | Data can be permanently deleted if no backup/snapshot exists. |

Reclaim policy applies after the PVC is deleted, not when a Pod is deleted. Deleting a Pod while keeping the PVC generally does not release the PV. With dynamic provisioning, the reclaim policy can be inherited from the StorageClass; always check the actual policy on the PV.

Before deleting a PVC, verify:

1. Is the PVC currently used by a Pod or StatefulSet?
2. Which PV is bound to the PVC?
3. Is the reclaim policy Retain or Delete?
4. Does the backend have verified snapshots/backups?
5. Is there a requirement to retain data for investigation or recovery?

Do not use PVC deletion as a way to "restart storage" without understanding the reclaim policy. An operation that looks like resource cleanup can wipe out the backend data.

## 9. Classifying Data and Choosing Where to Store It

A real-world application should classify data by regenerability, retention period, and consistency requirements.

| Data Category | Examples | Suitable Storage Location | What Must Be Guaranteed |
|---|---|---|---|
| Regenerable cache | Query result cache, temporary thumbnails | Memory cache or emptyDir | Can be lost and regenerated; not the primary data source. |
| Pod-scoped temporary files | Intermediate files, job workspace | emptyDir | Only needs to exist for the Pod lifecycle. |
| Configuration | Feature flags, endpoints, parameters | ConfigMap or configuration system | Clear versioning/reloading; do not store secrets in ConfigMaps. |
| Secrets | Passwords, API tokens, certificates | Secret or integrated secret manager | RBAC, encryption at rest, rotation, and restricted read access. |
| User files | Uploads, documents, images | Object storage or PVC depending on workload | Durability, authorization, backups, and Pod-independent retrieval. |
| Database state | Data files, WAL, indexes | PVC/PV or database service | Durability, fsync, consistency, backups, and recovery. |
| Batch checkpoints | Processing progress, checkpoints | PVC or database/object storage | Atomic checkpoint writes and safe resumption. |
| Logs and audits | Application logs, audit events | stdout/stderr and centralized logging system | Retention, searchability, loss prevention, and retention policies. |

Not all data needs a PVC. Object storage is often suitable for large files or data accessed by multiple replicas; a database service may be better suited for transactional data. Choose storage based on how the application reads/writes, consistency, throughput, latency, scalability, and recovery objectives.

## 10. Backups, Snapshots, and Recovery

Persistent storage protects data across certain Pod lifecycles, but it does not replace backups. If an application accidentally deletes data, writes corrupted data, or suffers an attack, the fault can be written straight down to the persistent volume immediately.

Distinguish between:

- **Replication:** maintains live copies to improve availability; logic errors or accidental deletions can propagate to replicas.
- **Snapshot:** captures a volume's state at a point in time according to storage driver capabilities; not every snapshot is application-consistent.
- **Backup:** a copy intended for recovery, which typically needs to be stored independently from the source system.
- **Restore:** the process of bringing data back into a usable environment and verifying correctness.

For databases, a snapshot taken while processes are actively writing may only be crash-consistent. To achieve application-consistency, you need freeze/quiesce mechanisms, checkpoints, backup APIs, or appropriate database-native procedures. For multiple volumes with data relationships, you need snapshot groups or coordinated backups so all volumes reflect the same consistent point in time.

A backup/restore workflow may include:

1. Defining RPO (maximum acceptable data loss) and RTO (target recovery time).
2. Choosing an appropriate backup method: database-native, CSI snapshot, volume backup, or object storage replication.
3. Storing backups in an independent failure domain with encryption and separate access controls.
4. Recording necessary metadata: timestamp, application, PVC/PV, schema version, and key management details.
5. Testing restores periodically in an isolated environment.
6. Verifying data, consistency, and the application's ability to start after restore.
7. Measuring actual recovery time and updating runbooks.

A fast snapshot does not mean a restore will succeed. Only after testing a restore and verifying the application do you have proof that your data protection workflow works.

## 11. Example: Separating Temporary Data from Data That Must Survive Pod Replacement

An invoice processing application has three types of data:

- PDF files currently being rendered: can be regenerated if a job fails.
- Customer-uploaded files: must survive rollouts and Pod replacements.
- Database storing invoice state: must have durability and backups.

The design can separate them as follows:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      containers:
        - name: api
          image: example/invoice-api:2.1
          volumeMounts:
            - name: scratch
              mountPath: /tmp/render
            - name: uploads
              mountPath: /srv/uploads
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 1Gi
        - name: uploads
          persistentVolumeClaim:
            claimName: invoice-uploads
~~~

The **invoice-uploads** PVC is created separately and has a lifecycle managed independently of Pods. The emptyDir scratch volume is used only for temporary rendering files. The database can be an independent service or a stateful workload with its own PVCs and backups.

With two replicas mounting the same claim, examine the access mode and backend capabilities. If using RWO, two Pods can mount it read-write together only when consistent with single-node rules and the driver; you should not assume RWO supports two Pods on two different nodes. If both replicas need to write uploads from multiple nodes, you need a backend supporting RWX or object storage. Even with RWX, the application must still handle filename collisions, concurrent writes, atomic renames, and file permissions.

If uploads are stored only on an RWO PVC attached to one node, rollouts may slow down when a new Pod needs the volume while the old Pod has not yet released its attachment. Storage design must match the rollout strategy and replica count, not just storage capacity.

## 12. Verifying Storage Before and After Pod Replacement

Before rolling out or deleting Pods, identify which data must be preserved and which volumes are mounted. After the new Pod is created, verify the claim and data contents according to an appropriate checklist.

Common commands:

~~~bash
# List Pods and PVCs in the namespace
kubectl get pods -n production -o wide
kubectl get pvc -n production

# Check which PV a PVC is bound to
kubectl describe pvc invoice-uploads -n production
kubectl get pv

# Check StorageClass and reclaim policy
kubectl get storageclass
kubectl describe pv <pv-name>

# Check volumes and mounts in a Pod
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o yaml

# Check StatefulSet and claims
kubectl get statefulset -n production
kubectl get pvc -n production -o wide
~~~

When inspecting a new Pod, confirm:

- The new Pod references the right PVC.
- The PVC remains Bound to the expected PV.
- The volume attached/mounted successfully on the new node.
- The application process has read/write permissions on the target path.
- Data that must be preserved is actually present and readable.
- The application safely recovers transactions or checkpoints after startup.

Do not simply check that a PVC is Bound and conclude the data is safe. Bound only confirms the claim is linked to a PV; it does not confirm that files are intact, readable by the application, restorable from backup, or consistent.

## 13. Common Misconceptions

- **"Container restarts do not lose data."** The Pod may keep its UID, but the container's writable layer is recreated; files stored only in the old layer can be lost.
- **"emptyDir is persistent storage."** emptyDir survives container restarts, but only for the Pod's lifecycle on the node.
- **"PVCs are deleted when Pods are deleted."** PVCs are independent objects; deleting a Pod generally does not delete the PVC unless other policies or actions affect the claim.
- **"A Bound PVC means the data is backed up."** Bound only indicates the claim is bound to a PV; backup and restore are separate processes.
- **"ReadWriteOnce means only one Pod."** RWO means read-write on one node; multiple Pods on the same node can share it depending on the backend. RWOP expresses a single-Pod restriction.
- **"ReadWriteMany guarantees multiple writers will not conflict."** RWX allows mounting from multiple nodes if the backend supports it; the application still needs locking and consistency mechanisms.
- **"StatefulSet automatically manages database consistency."** StatefulSet manages Pod identity and PVCs; replication, quorum, backups, and recovery belong to the application/database.
- **"PersistentVolumes can always move to another node."** Topology, zones, access modes, CSI drivers, and backends can restrict where a volume can be mounted.
- **"A snapshot is a full backup."** Snapshots may only be crash-consistent and remain in the same failure domain; independent backups and restore testing are required.
- **"Having free storage capacity means performance is sufficient."** IOPS, throughput, latency, attach limits, and network paths can also become bottlenecks.

## 14. Self-Check Questions

1. Why can files in the writable layer be lost during a container restart even when the Pod UID does not change?
2. How does emptyDir differ from a PVC in terms of lifecycle when a Pod is replaced?
3. When should object storage be used instead of a PVC for uploaded files?
4. How does RWO differ from RWOP, and why does RWO not mean only one Pod?
5. How does StatefulSet help manage replica identity and PVCs?
6. How do the Retain and Delete reclaim policies create different risks when deleting a PVC?
7. Why is a Bound PVC not sufficient proof that data is protected?
8. How does a crash-consistent snapshot differ from an application-consistent snapshot?
9. When two replicas mount the same RWX volume, what issues must the application handle?
10. When a new Pod is created on another node, what conditions must be checked so the volume can be remounted?

To identify data that must survive workload replacement, start from business requirements and retention periods, then select storage matching that lifecycle. Writable layers and emptyDir serve temporary data; PVC/PV decouple data from the Pod lifecycle; StatefulSets support workloads requiring stable identity and claims; backup/restore protects data against failures beyond the cluster's self-healing capabilities. When these boundaries are clearly understood, teams can roll out and replace Pods without accidentally turning business data into temporary data.
