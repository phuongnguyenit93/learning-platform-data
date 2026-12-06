# Distinguishing State in Memory, on Disk, and in External Data Services

A stateful application often keeps data in multiple places at the same time. A process may store sessions or cache in RAM, write temporary files and working data to the filesystem, and persist business data in a database or a separate storage service. These locations have different lifecycles and durability guarantees.

When a container restarts, a Pod is replaced, or a node fails, data in RAM can be lost immediately; files in the container's writable layer can also be lost when the container is recreated; data on a PersistentVolume can survive across new Pod creations; and data in a database or independent data service typically has a lifecycle separate from the application. Without distinguishing these layers, operations teams can easily mistake "the container restarted" for "the data is still intact," or assume that attaching a volume is enough to guarantee data safety.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners explore workload lifecycles, storage, and self-healing on Kubernetes. This lesson distinguishes state in memory, state on disk, and state managed by data services external to the application process, enabling you to choose the right storage location, design recovery, and diagnose incidents.

## 1. What Is State?

**State** is the data an application needs to retain in order to continue operating or serve future requests. State may include:

- Login sessions, shopping carts, or working session information.
- Caches of query results or computed data.
- Uploaded files, exported reports, or in-progress processing data.
- Order records, transactions, accounts, and business history.
- Queued messages, consumption offsets, or task checkpoints.
- Configuration and metadata that must persist across restarts.

Not all state has the same requirements. Caches can be regenerated from another source; sessions can be stored in a database or shared cache; transactional data typically requires high durability and consistency; and temporary files may only need to exist for a single processing run.

When designing, ask three questions:

1. Can the data be lost without business impact?
2. Which events must the data survive: process restart, container restart, Pod replacement, node loss, or entire zone loss?
3. Which component is the source of truth and responsible for recovery?

## 2. Three Common Locations for Storing State

| Location | Examples | Typical Lifecycle | Main Risks |
|---|---|---|---|
| In memory (RAM) | Process variables, local cache, in-heap sessions | Tied to the process or execution environment | Lost when the process/container stops or the Pod/node is replaced |
| On filesystem/disk | Writable layer, emptyDir, volume, PersistentVolume | Depends on the filesystem or volume type | Some types exist only for the container/Pod; even durable volumes can fail or be lost |
| In a separate data service | Database, object storage, message broker, shared cache | Managed according to the data service's lifecycle | Network failures, service outage, consistency errors, access permissions, or incomplete backups |

In this lesson, "external data service" means a service outside the application process. That service may be deployed within the same Kubernetes cluster or provided outside the cluster. What matters is that the application accesses it over a protocol/API and the data lifecycle is managed independently of the application container's lifecycle.

## 3. State in Memory: Fast but Tied to the Process

RAM is commonly used to store:

- Variables and data structures currently being processed by the process.
- Local caches to reduce the number of database reads.
- Temporary in-memory sessions or tokens.
- Internal queues and intermediate results.
- Buffers when reading/writing files or transferring data over the network.

Reading/writing RAM is fast and convenient, but this data typically does not survive after the process exits. When a container restarts, the new process starts with a fresh memory space. If a Pod is recreated on another node, state in the old Pod's RAM does not automatically transfer to the new Pod.

### Local Cache Example

An API Pod stores frequently accessed product information in memory:

1. The first request reads the product from the database.
2. The application puts the result into the RAM cache.
3. Subsequent requests read from the cache to reduce latency.
4. When the Pod restarts, the local cache is lost.
5. The next request reads from the database again and populates a new cache.

This behavior is acceptable if the cache is purely a regenerable copy. However, if the application only stores a new order in RAM and returns success before writing the data to durable storage, a restart can lose the order.

### Multiple Replicas Do Not Automatically Share RAM

Two Pods of the same Deployment have two separate memory spaces:

- Pod A's cache does not automatically appear in Pod B.
- A session stored in Pod A's RAM may not exist when the next request reaches Pod B.
- A counter variable in each Pod's RAM is not a system-wide counter.

Session affinity can be used to increase the likelihood that requests return to the same Pod, but affinity does not turn RAM into durable storage. When the Pod is replaced, the session is still lost. For state that needs to be shared across replicas, consider a database, distributed cache, or shared session service.

### When Is RAM an Appropriate Storage Location?

- Regenerable caches.
- Buffers and intermediate data needed only during processing.
- Temporary computation results.
- Sessions that can be lost or are already persisted elsewhere.
- Locks or internal state meaningful only within a single process.

Local RAM should not be used as the source of truth for business information that must survive restarts or be shared across multiple replicas.

## 4. State on the Filesystem: Know Exactly Which Lifecycle the Filesystem Belongs To

A container sees a filesystem composed of image layers and writable layers. Not every file written inside a container has the same level of durability.

### Container Writable Layer

Container images are typically built from read-only layers. When a container runs, the runtime provides a writable layer for the container. Files the application writes to paths without a mounted volume typically reside in this writable layer.

When a process inside a container restarts while the container itself remains, the writable layer may still remain. However, when the container is deleted and recreated, the new writable layer may start fresh from the image; data written in the old layer is not guaranteed to be preserved. A Pod may also be replaced during a rollout or self-healing.

Therefore, the writable layer is suitable for temporary files of a single run, not for storing data that must be retained across the container lifecycle.

### emptyDir: Exists for the Pod Lifecycle

An emptyDir volume is created when a Pod is assigned to a node and exists for the lifetime of that Pod. If a container in the Pod restarts, data in emptyDir can still remain. When the Pod is deleted from the node, emptyDir is also deleted.

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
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

The `/work` directory is mounted from emptyDir. The container can restart and continue seeing files in the volume as long as the Pod still exists. If the Pod is deleted and recreated, a new emptyDir volume is created; old files are not retained.

emptyDir is suitable for:

- Intermediate files shared between containers in the same Pod.
- Temporary caches scoped to the Pod lifecycle.
- Extracted files or processing data for a single run.
- Sharing data between a sidecar and an application container.

If emptyDir is declared with `medium: Memory`, the volume is stored in RAM (tmpfs) and the used capacity counts toward the container/Pod's memory usage according to Kubernetes mechanisms. Do not use this option for large data without accounting for the memory budget.

### PersistentVolume and PersistentVolumeClaim

Kubernetes uses PersistentVolume (PV) to represent storage resources and PersistentVolumeClaim (PVC) for workloads to request capacity, access modes, and required characteristics. A PVC can bind to an existing PV or trigger dynamic provisioning via a StorageClass.

PVC example:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
~~~

A Pod can mount the claim:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-db
spec:
  containers:
    - name: database
      image: example/database:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/database
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
~~~

If the Pod is deleted and recreated, the PVC continues to exist independently and can be remounted by the new Pod if the storage backend, topology, access mode, and volume state allow it. This is an important difference compared to emptyDir.

### A Durable PV Does Not Mean Immortal Data

PersistentVolumes help decouple data lifecycle from Pod lifecycle, but risks remain:

- The storage backend or physical disk can fail.
- A volume may only be attachable in a single node or a single zone.
- The reclaim policy configuration determines whether the PV/data is retained or deleted after the PVC is deleted.
- Snapshots may not be application-consistent without coordinating quiesce or backup logic.
- Operators may accidentally delete a PVC/PV or overwrite data.
- An application bug can write corrupt data onto a durable volume.

To protect data, you need backups, appropriate snapshots, deletion access controls, and restore testing. Replication at the storage or database layer also does not replace independent backups.

### Access Modes Are Not Application Concurrency Policies

Some common access modes:

| Access mode | General meaning |
|---|---|
| ReadWriteOnce (RWO) | The volume can be mounted read-write by a single node; multiple Pods on the same node may share it depending on the driver and deployment |
| ReadOnlyMany (ROX) | The volume can be mounted read-only by multiple nodes if supported by the driver |
| ReadWriteMany (RWX) | The volume can be mounted read-write by multiple nodes if supported by the driver |
| ReadWriteOncePod (RWOP) | The volume can only be mounted read-write by a single Pod at a time, when the CSI driver supports this requirement |

Access modes describe the mounting capabilities supported by Kubernetes/storage drivers; they do not automatically guarantee safe concurrent writes by applications. If multiple processes modify the same file or database on a shared filesystem, the application still needs locking, transactions, and appropriate consistency mechanisms.

### Local PersistentVolume

Local PVs use storage devices attached directly to a node. This type can deliver good performance, but the data is tied to a specific node. Local PVs have node affinity, so if the node is lost or the device becomes unreachable, the Pod cannot simply mount that volume on an arbitrary node.

Local PVs are suitable when the application has application-level replication and recovery mechanisms, or accepts node constraints. Local disks should not be treated as shared storage that can move freely.

## 5. State in Separate Data Services

Instead of keeping business data inside Pods, an application can send data to a separately managed service:

- **Relational database:** stores records, transactions, and data relationships.
- **NoSQL database:** stores documents, key-value pairs, or distributed data according to the system's model.
- **Object storage:** stores files, images, data exports, and large objects.
- **Message broker/queue:** holds pending messages, offsets, or delivery states according to the broker's mechanisms.
- **Distributed cache:** shares cache across multiple replicas; durability depends on cache configuration.

The service may reside inside or outside the cluster. For example, PostgreSQL can run in a StatefulSet using PVCs; a managed database service can run outside the cluster while being accessed by Pods over a private network. In both cases, data has a lifecycle separate from the API containers.

### Stateless Applications Combined with Stateful Data

A common architecture:

- API Pods process requests and can be replaced at any time.
- A database stores authoritative business data.
- A distributed cache stores copies of frequently read data.
- Object storage holds uploaded files.
- A message broker coordinates asynchronous work.

When an API Pod restarts, new requests can go to another Pod. The new Pod reconnects to the database, cache, and broker to continue processing. This allows APIs to scale independently of data.

### In-Cluster Databases vs. External Databases

| Criterion | In-cluster database | Managed/external database |
|---|---|---|
| Infrastructure operations | The cluster team is responsible for Pods, volumes, backups, upgrades, and recovery | The provider typically manages part of the database infrastructure |
| Connectivity | Internal Service/DNS, PVC, or storage network | Private endpoint, VPC peering, VPN, or controlled public endpoint |
| Control | Flexible with configuration and versions, but requires operational capability | Less low-level control, dependent on service features |
| Availability | Must design replication, failover, and storage | May have built-in HA/backups depending on the service tier |
| Cost | Nodes, storage, operational staff, and redundancy | Service fees, storage, I/O, network, and add-on features |

Neither option is always better. You must weigh data requirements, operational capability, network latency, cost, backups, HA, and recovery capabilities.

### ExternalName Is Not a Data Service

An ExternalName Service only creates a DNS alias to an external hostname. It does not proxy requests, store data, or provide HA or backups for the target service. The application still has to handle authentication, TLS, timeouts, retries, and egress policies.

## 6. Source of Truth and Caching

In a multi-layered architecture, you must clearly identify the **source of truth**. If the database is the authoritative source, the cache only holds regenerable copies. You should not allow two places to be updated independently without conflict resolution rules.

Product update example:

1. The API receives an update request.
2. The API writes a transaction to the database.
3. After the transaction succeeds, the application updates or invalidates the cache.
4. Subsequent requests read the new data according to the cache policy.

If the application updates the cache first but the database fails, users may see data that was not durably saved. If the database succeeds but the cache is not invalidated, clients may see stale data for a period of time.

Some common strategies:

- **Cache-aside:** the application reads the cache first; on a cache miss, it reads the database and populates the cache.
- **Write-through:** writes to the cache and data source in a synchronous workflow defined by the system.
- **Write-behind:** writes to the cache first and updates the data source later; requires accepting and controlling the risk of data loss if the cache fails.
- **Invalidation:** deletes or marks stale cache entries when the data source changes.

Each strategy has trade-offs in latency, consistency, and complexity. For transactional data, ensure the database or authoritative data source is updated properly before reporting success to the client.

## 7. StatefulSet, PVC, and Stable Workload Identity

Deployment is suitable for many stateless applications because Pods can be replaced without needing to preserve an individual identity or dedicated volume for each replica. For applications requiring stable identity and dedicated volumes, Kubernetes provides StatefulSet.

StatefulSet typically provides:

- Stable ordinal-based Pod names, e.g., `database-0`, `database-1`.
- Ordered Pod creation/deletion according to StatefulSet policy.
- Stable network identity when combined with a Headless Service.
- A dedicated PersistentVolumeClaim per Pod via `volumeClaimTemplates`.

Condensed example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: db
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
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
          image: example/database:1.0
          ports:
            - name: db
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
        resources:
          requests:
            storage: 20Gi
        storageClassName: fast-ssd
~~~

Each ordinal has a corresponding PVC, such as `data-database-0` and `data-database-1`. When Pod `database-0` is recreated, StatefulSet can reattach the claim for that ordinal if the storage remains available.

### StatefulSet Does Not Automatically Create a Database Cluster

StatefulSet manages Pod identity and lifecycle, but does not automatically:

- Configure database-level replication.
- Elect a primary/leader or handle quorum.
- Synchronize data across replicas.
- Resolve split-brain.
- Create consistent backups or verify restores.
- Guarantee that the application writes data in the correct order.

Those functions require an appropriate database, operator, or operational procedure. Having two database Pods with two separate PVCs does not automatically form an HA database.

### Headless Service and Pod Names

With a Headless Service, DNS can provide records for individual StatefulSet Pods, such as:

~~~text
database-0.database.<namespace>.svc.cluster.local
database-1.database.<namespace>.svc.cluster.local
~~~

The full name depends on the namespace and cluster domain. Stable identity helps the application or database cluster recognize each member across Pod restarts.

## 8. Which Events Does Data Survive?

The following table helps distinguish the lifecycles of storage locations:

| Event | Process RAM | Container writable layer | emptyDir | PVC/PV | Separate data service |
|---|---|---|---|---|---|
| Process crashes and restarts in the same container | Lost | Usually preserved | Preserved | Preserved | Preserved if service is unaffected |
| Container is recreated in the same Pod | Lost | Old writable layer not guaranteed | Preserved | Preserved | Preserved |
| Pod is deleted and recreated | Lost | Lost with the old container | Lost | Claim can be reattached | Preserved |
| Pod is moved to another node | Lost | Lost with the old container | Lost | Depends on whether storage can attach on the new node and topology | Preserved |
| Node is lost | Lost | Lost or unreachable with the node | Lost | Depends on backend; node-bound local PV may be unreachable | Preserved if independent and still available |
| Accidental data deletion in database/volume | Not applicable | Not applicable | Not applicable | Data may be deleted/overwritten | Data may be deleted/overwritten |

"Can be reattached" does not mean "guaranteed to reattach immediately." Mounting depends on the driver, attachment state, access mode, topology, node health, and storage policies. Similarly, a separate data service can still lose data without proper replication, backups, and recovery procedures.

## 9. Backup, Replication, and Data Recovery

These three concepts are often conflated:

- **Replication:** maintains multiple copies to increase availability or distribute reads/writes. Logic bugs or accidental deletions can be replicated across copies.
- **Snapshot:** captures storage state at a point in time. Snapshots may require application coordination to ensure consistency across multiple volumes or active transactions.
- **Backup:** creates an independently restorable copy according to a retention policy. Backups must be protected against corruption, accidental deletion, and access from the source system.

A data protection strategy should define:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed in time.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore service.
- Backup frequency and retention period.
- Full, incremental, transaction log backups, or point-in-time recovery if supported by the system.
- Backup storage location isolated from the workload and source storage.
- Encryption, access permissions, and deletion controls.
- Periodic restore procedures to verify backups are usable.

An untested backup is just an assumption. Test both data restoration and the application's ability to start up and reconnect after a restore.

## 10. Consistency and Transactions When an Application Has Multiple State Layers

A single request may modify a database, cache, and message broker. Not every system has a single transaction spanning all these services.

For example, when creating an order:

1. The API writes the order to the database.
2. The API publishes a message for a worker to process payment or send a notification.
3. The cache is updated or invalidated.

If the database commits successfully but the API crashes before sending the message, the order exists but downstream tasks may never run. One approach is the transactional outbox: write both the business data and the event to be published within the same database transaction; a worker reads the outbox and sends the message, then marks it as processed.

Consumers should be idempotent because messages may be redelivered. Use event IDs, idempotency keys, or unique constraints to avoid duplicate side effects. For multi-service workflows, define retries, timeouts, dead-letter queues, and compensating actions.

When using a cache, determine the acceptable staleness window between the database and the cache. For data requiring immediate read-after-write consistency, read from the authoritative source or use an appropriate synchronous cache update strategy. For less sensitive data, eventual consistency may be acceptable.

## 11. Choosing a Storage Location by State Type

| Data Type | Typically Suitable Storage | Reason |
|---|---|---|
| Regenerable cache | RAM or distributed cache | Prioritizes speed; cache loss can be repopulated |
| Sessions shared across replicas | Database or distributed session store | Does not depend on a single Pod's RAM |
| Temporary files in a single run | Writable layer or emptyDir | Data has a short lifecycle |
| Files that must survive Pod replacement | PVC/PV or object storage | Decouples data from Pod lifecycle |
| Transactional data | Database with appropriate backup/HA | Requires transactions, durability, and consistency |
| Large files or uploaded content | Object storage | Suitable for object storage and API access |
| Messages for asynchronous processing | Message broker/queue with appropriate durability | Manages delivery, retries, and consumer state |
| Local data of a database running on Kubernetes | PVC/PV with appropriate database/operator | Preserves data directory across Pod lifecycle |

There is no rule that every file must live on a PVC or all state must go into a database. Choose based on durability, latency, sharing, consistency, cost, and operational capability requirements.

## 12. Data Security and Connection Information

State often contains sensitive information. When storing on volumes or external services, determine:

- Does the data need encryption at rest, and where are the keys managed?
- Do application connections to the database use TLS and verify certificates?
- Through which Secret or secret manager are credentials provisioned?
- Do the Pod's ServiceAccount and RBAC follow least privilege?
- Do NetworkPolicies or firewalls restrict connection sources to the database?
- Are backups encrypted with separate access controls?
- Are audit logs enabled for read, write, delete, and restore operations?

Do not hardcode passwords or access keys directly in images, Git repositories, or public manifests. Kubernetes Secrets need to be protected by RBAC, cluster encryption at rest, and proper rotation procedures; the Secret object itself does not replace a full secret manager or security policy.

## 13. Diagnosing Lost State or Inaccessible Data

When an application reports lost data after a restart, first determine where the state resided and which event occurred.

### Lost In-Memory Cache or Session

Check:

- Did the container restart, or does the Pod have a new UID?
- Are sessions stored in local RAM?
- Could requests be routed to another replica?
- Does the cache have a mechanism to repopulate from the authoritative source?

If sessions must survive restarts, move state to a shared store or durable storage mechanism. Session affinity is only a routing option, not a durability mechanism.

### Files Disappear After Container Restart

Check whether files were written to the writable layer or a volume mount. If files are outside `mountPath`, data can be lost when the container is recreated. If files are in emptyDir, determine whether the Pod was deleted or only the container restarted.

~~~bash
kubectl get pod <pod-name> -o yaml
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.spec.containers[*].volumeMounts}'
~~~

### PVC Pending or Volume Fails to Attach

~~~bash
kubectl get pvc -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>
kubectl get pv
kubectl describe pod <pod-name> -n <namespace>
kubectl get storageclass
~~~

Check the StorageClass, provisioner/CSI driver, access mode, capacity, topology, PV node affinity, and Events. For zone-bound volumes or local PVs, a Pod may not be able to run on a node outside the matching topology.

### Pod Running but Database Unreachable

Check:

- Does the database Service/DNS resolve properly?
- Are endpoints or service addresses ready?
- Do NetworkPolicies, firewalls, and routes allow the connection?
- Are credentials, TLS, certificates, and database permissions correct?
- Is the connection pool exhausted, or is the database rejecting connections?
- Is the database undergoing recovery, failover, or connection limits?

Do not resolve database connection errors by deleting the PVC or recreating database Pods before identifying the root cause; doing so can worsen the data situation.

### Data Corrupted or Lost After a Restore Operation

Determine the timestamp of the backup/snapshot, transaction logs, RPO, and scope of affected data. Verify whether the restore was applied to the right volume/database and point in time. If replication is enabled, determine whether the error has propagated to replicas.

## 14. Common Misconceptions

**"When a container restarts, all files are lost."** The writable layer can remain when the same container continues running; an emptyDir volume also remains as long as the Pod still exists. Distinguish container restarts from Pod replacements.

**"Files written to disk are always durable."** Files may reside in the writable layer or emptyDir with a short lifecycle. Knowing the file path alone is not enough; check where the volume is mounted from.

**"A PVC guarantees data will never be lost."** A PVC only requests storage as configured. Backend failures, deletions, application bugs, and storage incidents can still cause data loss or corruption. Backups and restore tests are still required.

**"ReadWriteOnce means only one Pod can use the volume."** RWO describes read-write mounting capability at the node level; multiple Pods on the same node can mount it simultaneously depending on the driver. RWOP is the access mode that restricts mounting to one Pod at a time when supported.

**"StatefulSet automatically creates an HA database."** StatefulSet manages Pod identity and volumes. Replication, quorum, failover, consistency, and backups still must be handled by the database or an operator.

**"Having multiple replicas means state is shared."** Each Pod's RAM is independent. Data that needs to be shared must live in a service or storage supporting shared access with appropriate semantics.

**"Replication replaces backups."** Replication can propagate accidental deletions or corrupt data too. Independent backups and restore tests remain essential.

**"ExternalName forwards traffic to an external database."** ExternalName only creates a DNS CNAME; it does not proxy, open network paths, or grant access.

## 15. Self-Check

1. An API Pod keeps sessions in RAM and has three replicas. Why might the next request fail to find the session even though the Deployment still has all replicas?
2. A container restarts inside the same Pod. How do the lifecycles of data in the writable layer and emptyDir differ?
3. A Pod is deleted and recreated. Why are files in emptyDir lost while data on a PVC can remain?
4. A database runs in a StatefulSet with two replicas and two PVCs. What mechanisms are still required for the two replicas to form a true HA database?
5. Why does ReadWriteOnce not necessarily mean only one Pod can mount the volume?
6. An application updates the database successfully but crashes before sending a message. How does a transactional outbox close this gap?
7. How do replication and backups differ when an operator accidentally deletes a record?
8. Choose appropriate storage locations for caches, sessions, uploaded files, and order data; explain the durability and sharing requirements for each type.

By distinguishing state in RAM, on the filesystem/volume, and in separate data services, learners can design workloads aligned with container and Pod lifecycles, select the right storage mechanisms, preserve data across failures, and identify where to inspect when an application loses state. This is the foundation for operating stateful applications safely and resiliently on Kubernetes.
