# Binding Each Replica to Its Corresponding Durable Data

A stateful application often runs multiple replicas, where each replica needs to recognize the data it owns. For example, a database cluster has members `db-0`, `db-1`, and `db-2`; each member requires a dedicated storage area so that it can restart or be recreated and still find its previous data.

In Kubernetes, `StatefulSet` combines stable Pod identity with `volumeClaimTemplates` to create a separate PersistentVolumeClaim (PVC) for each ordinal. The PVC binds to a PersistentVolume (PV), and the Pod mounts the corresponding volume into the container. When a Pod is replaced, StatefulSet can create a new Pod with the same ordinal and reuse the PVC bound to that ordinal.

This binding preserves data across the Pod lifecycle. It does not automatically replicate data across replicas, elect a leader, or guarantee database consistency. The application must still manage its own replication, quorum, recovery, and data integrity.

## 1. Stable Identity and Dedicated Data per Replica

With a Deployment, Pods are typically interchangeable. A new Pod may receive a different name and placement; stateless applications do not need to recognize a specific replica. With StatefulSet, each Pod has a stable ordinal starting from `0`:

| StatefulSet | Pod | PVC created from claim template `data` | Role of the binding |
| --- | --- | --- | --- |
| `db` | `db-0` | `data-db-0` | Data of member ordinal 0 |
| `db` | `db-1` | `data-db-1` | Data of member ordinal 1 |
| `db` | `db-2` | `data-db-2` | Data of member ordinal 2 |

PVC names follow the pattern `<claim-template>-<statefulset-name>-<ordinal>`. Each PVC binds to a PV according to its StorageClass and matching conditions. Thus, you can trace the relationship from a Pod's ordinal to the claim and volume holding that member's data.

```mermaid
flowchart TD
    STS[StatefulSet db] --> P0[Pod db-0]
    STS --> P1[Pod db-1]
    STS --> P2[Pod db-2]
    P0 --> C0[PVC data-db-0]
    P1 --> C1[PVC data-db-1]
    P2 --> C2[PVC data-db-2]
    C0 --> V0[PV / Volume 0]
    C1 --> V1[PV / Volume 1]
    C2 --> V2[PV / Volume 2]
```

This is a one-claim-per-ordinal relationship in the example. PVCs and PVs have independent lifecycles; the Pod references the claim, and the claim binds to the volume. Pods do not store data directly inside the StatefulSet object.

### Three Identity Layers to Distinguish

- **Pod name and ordinal:** identifies the logical position of a member in the StatefulSet, e.g., `db-1`.
- **Pod UID:** identifies a specific Pod creation. When `db-1` is deleted and recreated, the name/ordinal can stay the same while the UID changes.
- **PVC/PV identity:** the PVC has a name tied to the claim template, StatefulSet, and ordinal; the PV represents the bound storage resource. The backend volume holds data according to the storage system's policy.

Therefore, a new Pod can have a different UID while still mounting PVC `data-db-1`. This is the basis for an application to reclaim ordinal 1's data after the Pod is replaced.

## 2. StatefulSet and volumeClaimTemplates

`volumeClaimTemplates` declares the PVC template that StatefulSet uses to create a claim for each Pod. Each entry in the list contains claim metadata and storage requirements such as access mode, capacity, and StorageClass.

When a StatefulSet has three replicas and a claim template named `data`, the controller creates the corresponding claims `data-db-0`, `data-db-1`, and `data-db-2`. Each Pod receives a volume named `data` in its Pod spec; Kubernetes connects that volume to the PVC created for the matching ordinal.

### StatefulSet Example with Dedicated Data per Replica

The example below includes a headless Service for discovery and a StatefulSet with three replicas. Each Pod receives a 20 GiB PVC from StorageClass `fast-ssd`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
  labels:
    app: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: peer
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-headless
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
        - name: database
          image: example.com/data/database:1.0
          ports:
            - name: peer
              containerPort: 5432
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
            storage: 20Gi
```

The image, port, data path, and StorageClass in the example are illustrative values. In real deployments, use the database's actual image and configuration, and specify probes, CPU/memory resources, credentials, security policies, and a StorageClass provided by the cluster.

The components coordinate as follows:

1. The StatefulSet controller creates Pods with ordinals `db-0`, `db-1`, `db-2`.
2. For each ordinal, the controller creates a PVC from template `data`.
3. The PersistentVolume controller and CSI provisioner find a matching PV or dynamically provision a new volume per the StorageClass.
4. The PVC binds to the PV. The corresponding Pod references the PVC, and the scheduler selects a node matching resource requirements and volume topology.
5. Kubelet and the CSI node plugin perform attach/mount according to the driver's capabilities; the container sees the volume at `/var/lib/database`.

In this configuration, `db-0` uses claim `data-db-0`, `db-1` uses `data-db-1`, and `db-2` uses `data-db-2`. There is no single PVC shared by all three Pods.

## 3. Why Is a Headless Service Needed?

StatefulSet requires `serviceName` to point to a Service managing stable network identity for the Pods. A headless Service (`clusterIP: None`) is typically used so DNS can publish individual Pod addresses instead of a single representative ClusterIP.

For example, Pod `db-0` in namespace `data` can be identified by names like:

```text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
db-2.db-headless.data.svc.cluster.local
```

These DNS names combined with ordinals help members locate each other when the application requires peer discovery. The Service does not decide which data belongs to which Pod; data binding is accomplished through per-ordinal PVCs.

Some systems need to discover members before they are ready. In those cases, `publishNotReadyAddresses` can be considered, though clients must know how to handle members that have not finished initializing. Do not publish unready endpoints if the application treats every endpoint as ready to receive requests.

## 4. Which Events Does Data Survive?

The core idea of this model is that the PVC is not tied to a single Pod creation. PVCs are kept by name and ordinal, so StatefulSet can reuse the claim when the Pod is recreated.

| Event | Pod identity | PVC/PV | Data |
| --- | --- | --- | --- |
| Container in Pod restarts | Pod UID unchanged | Claim and volume remain mounted | Data on volume intact; container writable layer recreated |
| Pod deleted and recreated with same ordinal | New Pod UID, Pod name usually unchanged | Per-ordinal PVC reused if still present | New Pod can remount previous data |
| Pod rescheduled to another node | New Pod still carries old ordinal | CSI/backend must detach/attach or remount volume per topology | Data remains if backend supports access from the new node and no data is lost |
| StatefulSet scales up replicas | Gets new ordinal | New PVC created for new ordinal | New member starts with dedicated volume; application must initialize or sync data |
| StatefulSet scales down replicas | Highest-ordinal Pod usually deleted first under default policy | PVC usually retained by default | Data remains for reuse if scaled back up |
| Pod deleted while PVC is manually deleted | Pod can be recreated | Old claim gone; new claim may be created | Data depends on reclaim policy and PV/backend state; do not assume it survives |

```mermaid
sequenceDiagram
    participant C as StatefulSet controller
    participant A as API server
    participant S as Scheduler
    participant K as Kubelet / CSI
    participant V as Persistent volume
    C->>A: Create Pod db-1 and PVC data-db-1
    A->>V: Bind PVC to PV
    S->>A: Assign db-1 to suitable node
    K->>V: Attach / mount volume
    Note over K,V: Container reads and writes data
    C->>A: Old Pod db-1 is deleted
    Note over V: PVC/PV is retained
    C->>A: Create new Pod db-1
    S->>A: Schedule new Pod
    K->>V: Remount PVC data-db-1
    Note over K,V: New member resumes from saved data
```

Successful remounting also depends on the storage backend, CSI driver, access mode, topology, and old node health. If the old node merely lost connectivity while still capable of writing, the system must handle safe detach/fencing before attaching the volume to the new Pod.

## 5. StatefulSet Does Not Automatically Replicate Data

Each PVC in `volumeClaimTemplates` is dedicated storage for a single ordinal. StatefulSet ensures Pod identity and per-Pod claim binding; it does not copy data between PVCs.

For instance, if `db-0` writes a record into `data-db-0`, that record does not automatically appear in `data-db-1` or `data-db-2`. Copying may be performed by the database via a replication protocol, log shipping, or a dedicated synchronization mechanism.

| Component | Responsibility |
| --- | --- |
| StatefulSet | Maintains Pods with stable ordinals and creates claims per ordinal |
| PVC/PV and CSI | Links Pods to volumes and executes provisioning, attach, and mount |
| Headless Service/DNS | Provides network identity so members can locate each other |
| Database or stateful app | Replication, leader election, quorum, recovery, transaction consistency |
| Backup/snapshot system | Creates restore points and protects data from logic errors or storage failures |

If data needs to be replicated across multiple members, configure the database or application to do so. Three separate PVCs do not mean three identical copies of data.

## 6. Choosing an Appropriate StorageClass and Topology

The StorageClass determines the provisioner and type of storage provisioned. Each claim in a StatefulSet is provisioned independently, so volumes can be placed in different zones depending on provisioner policies and the topology chosen by the scheduler.

### Immediate vs. WaitForFirstConsumer

- **`Immediate`:** the PVC can be provisioned/bound immediately upon creation. With zone-bound storage, the volume might be provisioned in a zone unsuitable for the node where the Pod needs to run.
- **`WaitForFirstConsumer`:** delays provisioning/binding until a Pod uses the claim. The scheduler can coordinate resource and topology requirements to choose a node before the provisioner creates a matching volume.

Example StorageClass for a topology-aware CSI driver:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Retain
```

`csi.example.com` is a placeholder. A real StorageClass must use the provisioner and parameters supplied by the platform. `WaitForFirstConsumer` helps choose topology when provisioning new volumes; it does not move volumes already created in another zone.

### Volume Topology Constraints

Some block volumes can only attach within a single zone. When a PV is created, Kubernetes can store the PV's node affinity/topology. Pods using that PVC must be scheduled onto a node satisfying the volume's constraints.

This can create the following situation:

- `db-0` has a volume in `zone-a`, so the Pod must run on a suitable node in `zone-a`.
- `db-1` has a volume in `zone-b`, so the Pod must run in `zone-b`.
- If `zone-a` is completely lost, `db-0` cannot automatically move its volume to `zone-b` if the backend does not support cross-zone movement or replication/failover.

Therefore, Pod topology and storage topology must be designed together. For a distributed database, each replica can reside in a different zone, but each replica's dedicated volume must also be recoverable according to the backend and database design.

## 7. Access Modes and Volume Usage Permissions

Access modes in a PVC describe how a volume can be mounted. Some common modes:

| Access mode | General meaning | Notes when used with StatefulSet |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mounted read-write from one node at a time | Commonly used for per-Pod block volumes; multiple Pods on the same node can still share it depending on driver |
| `ReadWriteOncePod` (RWOP) | Mounted read-write by a single Pod in the cluster | Can help prevent multiple Pods from mounting the claim; requires appropriate CSI support |
| `ReadWriteMany` (RWX) | Mounted read-write from multiple nodes | Used when the app truly needs a shared filesystem and the backend supports multiple writers |
| `ReadOnlyMany` (ROX) | Mounted read-only from multiple nodes | Suitable for shared read-only data |

For databases, the common pattern is one dedicated PVC per member, with each Pod writing to its own data area. Do not mount the same database data directory read-write into multiple independent processes just because the backend supports RWX; the filesystem or database may not be safe when multiple instances write simultaneously.

RWO is also not a distributed lock. It restricts mounting at the node level and does not replace mechanisms ensuring a single database member has write authority. For network partition incidents, fencing or application/storage ownership mechanisms are needed to prevent two processes from writing concurrently.

## 8. Scale Up and Scale Down

### Scale Up

When increasing `replicas` from three to four, StatefulSet creates a new Pod `db-3` and PVC `data-db-3`. This PVC is provisioned according to the StorageClass. The initial volume may be empty; the database needs a procedure to join the cluster and synchronize data from existing members.

Scaling up does not automatically clone the contents of `data-db-2` to `data-db-3`. If the application needs to bootstrap from a snapshot or streaming replication, that mechanism belongs to the database or a dedicated initialization workflow.

### Scale Down

Under the default `OrderedReady` Pod management policy, StatefulSet typically terminates the highest-ordinal Pod first. When reducing from four replicas to three, Pod `db-3` is deleted. PVC `data-db-3` is retained by default to protect data.

If scaled back up, StatefulSet can reuse the same-named claim for ordinal `3`. The application must check whether the old data is still fit to rejoin the cluster or needs reinitialization. Do not assume stored data remains synchronized with the current cluster state after being scaled down for a long period.

### PVC Retention Policy

StatefulSet can configure `persistentVolumeClaimRetentionPolicy` on supported Kubernetes versions. Two fields control when claims are kept or deleted:

| Field | Scope |
| --- | --- |
| `whenDeleted` | Behavior for PVCs when the StatefulSet is deleted |
| `whenScaled` | Behavior for the PVC tied to the removed ordinal when scaling down |

Values are `Retain` or `Delete`; the default is `Retain`. Example retaining PVCs in both cases:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

If set to `Delete`, the controller can delete the corresponding StatefulSet PVCs when the condition is triggered. Afterward, the PV's reclaim policy determines how the backend storage resource is handled. `Delete` at the PVC retention layer and `Delete` in the PV reclaim policy are two distinct decisions; understand both before applying.

Do not select `Delete` just to save space if data needs recovery or might be reused upon scaling back up. Clear backups, deletion procedures, and data verification must be in place.

## 9. Pod Replacement and Safe Data Recovery

When a Pod fails, StatefulSet can create a replacement Pod with the same ordinal. The recovery process should be viewed in two parts:

1. Kubernetes recreates the Pod identity and connects the corresponding claim.
2. The application reads data from the volume, checks internal state, replays logs, and rejoins the cluster according to the application's protocol.

For example, `db-1` is deleted due to a container error. A new Pod `db-1` is created with a different UID and remounts `data-db-1`. The database starts, reads the WAL or journal, recovers incomplete transactions, and connects to peers. The PVC preserves data files; the database ensures those files are restored to a consistent state.

### Disconnected Old Node

If the old node is merely network-partitioned, the database container may still be running and writing to the volume. The control plane might create a replacement Pod after marking the node unready, while the volume is not necessarily safely detached yet. Letting the new Pod mount the same volume while the old Pod is still writing can cause data corruption or split-brain.

Before forcing a detach or failover, determine:

- Has the old node shut down, or has it only lost communication with the control plane?
- Does the storage backend confirm the volume is no longer being written from the old node?
- Has the database transferred leadership or removed the old member from quorum?
- Is fencing in place to prevent the old process from continuing to write?

StatefulSet and PVC do not resolve these questions automatically. Recovery must coordinate with the database, CSI driver, and storage system.

## 10. Backups, Snapshots, and Recovery

PVCs preserve data across Pod lifecycles, but they do not replace backups. Data can still be deleted due to application bugs, administrative mistakes, ransomware, filesystem corruption, or storage backend failures.

Common mechanisms:

- **Application/database-layer backups:** use dump tools, log backups, or consistent snapshot mechanisms supported by the database.
- **Volume snapshots:** CSI snapshots create volume restore points if supported by the driver. For databases under active writes, ensure snapshots are consistent per application requirements.
- **Replication:** the database maintains copies of data across members. Replication increases availability but can also replicate deletions or logic errors; it does not replace independent backups.
- **Restore drills:** periodically restore to a test environment, verifying data and recovery times (RTO/RPO).

With a multi-replica StatefulSet, decide whether to back up individual PVCs or use a cluster-wide database backup mechanism. Taking separate snapshots of individual volumes at different times may not produce a consistent copy across members.

## 11. Operating and Inspecting the Pod-PVC-PV Binding

When a member fails to start or cannot see old data, verify each link in the chain rather than inspecting only the Pod:

```bash
# View StatefulSet and Pods by ordinal
kubectl get statefulset db
kubectl get pods -l app=database -o wide

# View claims by ordinal
kubectl get pvc
kubectl describe pvc data-db-1

# View bound PVs and topology
kubectl get pv
kubectl describe pv <pv-name>

# View which claim the Pod mounts and events
kubectl describe pod db-1
kubectl get events --sort-by=.metadata.creationTimestamp

# View application logs after mounting the volume
kubectl logs db-1 -c database
```

Common indicators:

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Pod `Pending`, PVC `Pending` | No matching PV, StorageClass/provisioner error, or waiting for consumer | Check PVC events, StorageClass, and CSI controller |
| Pod `Pending`, PVC `Bound` | Node does not satisfy PV topology, insufficient resources, or mismatched affinity/taint | Check PV node affinity, Pod events, and node labels |
| `FailedAttachVolume` or `Multi-Attach error` | Volume still attached to another node, attach/detach incomplete, or backend error | Check VolumeAttachment, old node, CSI controller, and storage backend |
| New Pod runs but old data missing | Wrong PVC, claim deleted/recreated, wrong mount path, or data not restored | Check Pod volume spec, PVC UID, PV, and container mount path |
| `db-1` wrongly mounts `db-0`'s data | Configured with shared PVC or wrong volumeMount/claim mapping | Check `volumeClaimTemplates`, claim names, and Pod spec |
| Scale up creates new Pod but database fails to join cluster | Application discovery, credentials, replication, or bootstrap error | Check DNS, peer configuration, and database logs |
| PVC disappears after scaling down or deleting StatefulSet | Retention policy set to `Delete` or PVC manually deleted | Check `persistentVolumeClaimRetentionPolicy`, PVC events, and PV reclaim policy |

When inspecting data, confirm the exact claim and PV being used by the Pod. Having the same Pod name as before does not prove data was preserved; inspect the PVC UID, PV binding, and backend volume.

## 12. Common Misconceptions

- **StatefulSet creates one shared PVC for all replicas:** incorrect. Each ordinal receives its own PVC from `volumeClaimTemplates`.
- **Same Pod name means the old UID and process remain:** incorrect. A recreated Pod gets a new UID, though it can reuse the per-ordinal PVC.
- **Dedicated PVCs per replica automatically provide replication:** incorrect. PVCs isolate storage areas; the database or application must copy data.
- **Deleting a Pod deletes the PVC:** incorrect under default behavior. The PVC is typically retained for reuse by the new Pod of the same ordinal.
- **Scale down always deletes the removed ordinal's data:** incorrect. By default, PVCs are usually kept; retention policies can alter behavior on supported versions.
- **RWO guarantees only one Pod can access the volume:** inaccurate. RWO typically restricts read-write at the node level; RWOP restricts at the Pod level when supported by the driver.
- **An existing PVC means the volume can always attach on any node:** incorrect. Topology, access mode, backend, and attach/detach state can constrain placement.
- **StatefulSet automatically handles database failover:** incorrect. It manages Pods and claims; failover, quorum, and write authority belong to the application/database.
- **Snapshots of individual PVCs at arbitrary times always produce a consistent cluster backup:** incorrect. Coordination with the database or an application-consistent backup mechanism is required.

## Self-Check

**Scenario 1:** StatefulSet `db` has three replicas and claim template `data`. List the names of the three Pods and three corresponding PVCs.

**Scenario 2:** Pod `db-1` is deleted and StatefulSet creates a new Pod with the same name. Why can the new Pod continue using previous data even though the Pod UID changed?

**Scenario 3:** A StatefulSet is scaled down from four replicas to three. What typically happens to ordinal `3`'s PVC, and what determines whether that claim is deleted?

**Scenario 4:** Pod `db-2` is `Pending` with a `Bound` PVC, yet the volume only exists in `zone-a` while nodes with available resources are in `zone-b`. Why cannot the Pod run yet?

**Scenario 5:** Three Pods have three separate PVCs, yet data on `db-0` does not appear on `db-1`. Is this a StatefulSet bug? Which component must perform replication?

Suggested answers:

1. Pods: `db-0`, `db-1`, `db-2`; PVCs: `data-db-0`, `data-db-1`, `data-db-2`.
2. The PVC is bound to the StatefulSet and ordinal, not to the Pod UID. The new Pod has a different UID but can remount claim `data-db-1` if the claim and volume still exist and the storage backend allows attachment.
3. Pod `db-3` is typically deleted first; PVC `data-db-3` is retained by default. `persistentVolumeClaimRetentionPolicy.whenScaled` can be set to `Delete` on supported versions; the PV's reclaim policy determines backend volume handling after the claim is deleted.
4. The PV has topology constraints and can only attach in `zone-a`. The scheduler must satisfy both node and volume conditions simultaneously; nodes in `zone-b` are ineligible despite having free CPU and memory.
5. Not necessarily a StatefulSet bug. StatefulSet creates identities and separate claims; the database or application must configure replication to synchronize data across members.

When designing stateful applications, identify which data belongs to each ordinal, create dedicated PVCs per replica using `volumeClaimTemplates`, and verify claim lifecycles, topology, and retention policies. StatefulSet helps a member reclaim its storage area after Pod replacement; the application and storage system remain responsible for ensuring data is synchronized, consistent, and recoverable.
