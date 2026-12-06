# Distinguishing Cluster State from Application Business Data

In a container orchestration platform, the cluster and the application coexist while managing two different kinds of information. **Cluster state** describes infrastructure resources, deployment configuration, and operational state that the platform must maintain. **Application business data** is information the application creates or processes to serve users, such as orders, profiles, transactions, content, and activity history.

Distinguishing these two types of information is the foundation for designing storage, scaling, recovery, and data protection. Kubernetes can recreate Pods, adjust replica counts, or move workloads to other nodes to restore running state. Those actions do not automatically restore a deleted order, fix an invalid record, or guarantee transaction data was durably written. Workload orchestration and application data protection are related responsibilities with separate mechanisms.

## 1. Two Layers of State in an Orchestration System

Consider an e-commerce service running on Kubernetes. The cluster may manage the API Deployment, Services for request routing, ConfigMaps containing non-secret configuration, Secrets containing credentials, replica counts, and storage requests. Meanwhile, the API application handles customer data, shopping carts, orders, and payments in a database.

When an API Pod fails, the controller can create a replacement Pod. This restores workload state. The new Pod continues serving if it connects to the database holding the business data. If the application wrote orders only to the old Pod's ephemeral filesystem, creating a new Pod cannot automatically recover those orders.

| Aspect | Cluster State | Application Business Data |
| --- | --- | --- |
| Purpose | Describe and maintain how the cluster is configured, allocated, and operated | Store information the application needs to perform business logic |
| Examples | Deployment, Pod, Service, Node, ConfigMap, Secret, PVC | Orders, users, balances, profiles, uploaded files |
| Primary managing components | API server, etcd, scheduler, controllers, kubelet, and supporting components | Application, database, message broker, object storage, or data services |
| Lifecycle | Changes during deployment, scaling, scheduling, rollouts, or node failures | Changes when users or business processes create, update, or delete data |
| Recovery | Restore cluster config/resources and return workloads to desired state | Restore backups, transaction logs, or data replicas per data system policy |
| Typical risks | Resources not created, Pods unready, misconfiguration, node disconnects | Data loss, duplicate writes, data corruption, or inconsistency |

The two layers interact. For instance, cluster state determines where a database Pod runs and which volume attaches to it. Even so, the cluster reporting a database Pod as `Running` does not prove the database initialized properly, can accept writes, or holds all required data.

## 2. How Is Cluster State Stored and Observed?

### 2.1. Declarative Resources and Observed State

Kubernetes provides a declarative API. Operators create or update API objects to describe the desired state. For example, a Deployment declares the image to run, replica count, Pod selection labels, and Pod template configuration.

Objects typically have two key sections:

- `spec` describes the state or configuration requested by the user.
- `status` reflects the state observed and updated by components inside the cluster.

For instance, `spec.replicas: 3` expresses the desire for three Pod replicas. Status fields may report how many replicas are created, updated, or ready. When a Pod is deleted, the controller observes the discrepancy and creates another Pod to move toward the desired state.

Observed state may lag behind actual changes because controllers, kubelets, and other components need time to detect and report updates. Consequently, an object may be in a transitional state. A Pod's `Running` status also describes only Pod-level lifecycle state; check readiness, container conditions, and actual serving capability to evaluate the application.

### 2.2. Roles of the API Server and etcd

The API server is the primary entry point for the Kubernetes API. It authenticates and processes requests, enforces authorization checks, validates data against schemas, and provides an interface for components to read or mutate resources.

etcd is the distributed key-value store used by Kubernetes to store cluster state data, including API objects and their configurations. This is Kubernetes control data. etcd is not a default business database for applications. Do not store orders, customer profiles, or application transaction data by creating arbitrary Kubernetes objects.

Control plane components coordinate around the API:

- **Scheduler** watches unassigned Pods and picks suitable nodes based on resources, constraints, and scheduling policies.
- **Controllers** watch resources and adjust state to reduce drift between desired and actual state.
- **API server** receives and distributes state changes via the Kubernetes API.
- **etcd** stores the state data of cluster objects managed by the API server.

High-level control flow diagram:

```mermaid
flowchart TB
    U[Operator or CI/CD] -->|Declare resources| API[API server]
    API <--> ETCD[(etcd: cluster state)]
    API --> SCH[Scheduler]
    API <--> CTRL[Controllers]
    SCH -->|Bind Pod to node| API
    CTRL -->|Adjust resources| API
    API <--> K[Kubelet on worker node]
    K <--> CR[Container runtime]
    CR --> P[Containers and workloads]
    P -->|Read/write business data| DB[(Database or data service)]
```

The diagram shows logical relationships at a high level. In a live system, components communicate via the API and multiple observation and update loops run concurrently. The business data path from workloads to databases is a separate flow from the cluster control flow.

### 2.3. What Belongs to Cluster State?

Cluster state typically includes the following groups of information:

| Group | Examples | Meaning |
| --- | --- | --- |
| Infrastructure and nodes | Nodes, node labels, taints, node conditions | Describes resources and health of machines participating in the cluster |
| Workloads | Pod, Deployment, ReplicaSet, StatefulSet, Job | Describes applications to run and workload lifecycles |
| Networking and discovery | Service, EndpointSlice, NetworkPolicy, Ingress or Gateway API resources | Describes how workloads are discovered and how traffic is controlled |
| Configuration and identity | ConfigMap, Secret, ServiceAccount, Role, RoleBinding | Provides configuration and access permissions for workloads or users |
| Storage | PersistentVolume, PersistentVolumeClaim, StorageClass | Describes storage requests and storage resources provisioned for workloads |
| Health and orchestration | Status, conditions, events, and rollout details | Indicates observed status, events, and control progress |

Some observability data such as metrics or logs may be stored in systems outside the cluster. They help diagnose operational state but are not necessarily authoritative state persisted in etcd. Distinguish authoritative sources of truth from observational records produced to support operations.

## 3. Business Data Belongs to the Application

### 3.1. Data Generated While Serving Business Logic

Business data is content the application must retain and query to perform its functions. Depending on the application, this data may include:

- Structured records in relational or NoSQL databases.
- Images, videos, documents, and large assets in object storage or shared filesystems.
- Events, messages, and pending tasks in message brokers or queues.
- Search indexes, caches, and derived data that can be rebuilt from other data sources.
- Transaction logs or audit logs required by organizational business and compliance policies.

Not all data produced by an application shares the same retention requirements. Caches can be regenerated; confirmed transaction data usually requires durability, integrity, and auditability. Storage design must clearly identify which data is the authoritative source of truth and which is a replica or temporary data.

### 3.2. Applications Access Data Through Appropriate Services

A workload typically accesses data via protocols or APIs of storage systems: database connections, object storage APIs, message brokers, or mounted volumes. Kubernetes provides connection configuration, identities, network paths, and storage resources; the application remains responsible for schemas, transactions, validation, error handling, and business rules.

For example, an API application can use Service DNS to locate a database inside the cluster, fetch credentials from a Secret, and read endpoints and bucket names from a ConfigMap. Those Kubernetes objects supply connection information. Customer records and orders still reside inside the database or data service used by the application.

### 3.3. ConfigMaps and Secrets Are Not Business Data Stores

ConfigMaps provide non-secret configuration, such as environment names, feature flags, or service endpoints. Secrets are designed to hold sensitive data such as passwords, tokens, or certificates. Both are Kubernetes resources and belong to cluster state.

A Secret does not automatically guarantee securely encrypted data in every cluster configuration. Encryption at rest, RBAC permissions, Pod read permissions, log controls, and secret rotation processes must all be configured appropriately. Nor is a Secret a place to store large lists of business records or user files.

If a configuration value changes, workloads may need to be restarted or support configuration reload to pick up the new value. Updating a ConfigMap or Secret is not the same as updating business records in a database.

## 4. Pods, Containers, and Volumes: How Long Does Data Last?

### 4.1. Container Filesystems Are Ephemeral

A container has its own writable filesystem layer. When a container is replaced, this temporary writable layer is generally not preserved for the new container. If an application writes important data to a path inside that writable layer, the data can be lost when the container is deleted or recreated.

A Pod is also a replaceable workload unit. When a Pod is deleted, rescheduled, or recreated by a controller, the new Pod may run on a different node with a fresh ephemeral filesystem. Therefore, never assume files written to a Pod's local filesystem will persist across Pod lifecycles.

### 4.2. Volumes and PersistentVolumes

Volumes provide data to containers through storage mechanisms attached to a Pod. Some volumes share the Pod's lifecycle; others use storage resources that exist independently of the Pod. In Kubernetes, a PersistentVolume (PV) represents a storage resource, while a PersistentVolumeClaim (PVC) represents a workload's request for capacity and access modes.

A StorageClass describes a storage tier and may support dynamic provisioning. CSI (Container Storage Interface) enables Kubernetes to integrate with storage systems via drivers. Backends can be network disks, block storage, distributed filesystems, or provider-managed storage services.

When evaluating data durability, check:

- Where the storage backend actually resides and whether it depends on a specific node.
- Whether PVs/PVCs are retained when Pods or workloads are deleted.
- How the PV reclaim policy handles the storage resource once a claim is released.
- Whether snapshots, backups, and restore procedures are configured and tested.
- Which access modes, performance characteristics, and concurrent attachment limits the system supports.

The existence of a PVC does not automatically prove data is backed up. Persistent storage allows data to outlive containers or Pods per backend design, yet it remains vulnerable to hardware failure, accidental deletion, data corruption, application bugs, or storage-zone outages.

### 4.3. StatefulSet Does Not Replace Database Design

StatefulSet suits workloads needing stable Pod identities, ordered deployment, or per-Pod attached volumes. It is a stateful workload lifecycle orchestration mechanism. It does not automatically provide correct database replication, transactions, safe failover, or consistent backups.

When running databases in a cluster, architects still must address replication, quorum or leader election, data synchronization, split-brain handling, version upgrades, backups, and recovery. Operators or managed database services can automate parts of this work, but their guarantees and limitations must be clearly understood.

## 5. Relationship Between Cluster State and Business Data

The two types of information serve independent purposes yet connect through deployment and operations:

1. Cluster state describes a workload to run with a specific image, configuration, permissions, resources, and volumes.
2. The scheduler picks a suitable node; the kubelet and container runtime create the container execution environment.
3. Networking and Service discovery allow the workload to connect to databases or data services.
4. The workload uses provided configuration and identities to read and write business data.
5. Controllers continue observing the workload and adjusting replica counts or lifecycles toward desired state.

```mermaid
flowchart LR
    subgraph C[Cluster state]
        D[Deployment / StatefulSet]
        CM[ConfigMap / Secret]
        PVC[PVC / PV]
        SVC[Service / DNS]
    end
    subgraph W[Workload]
        POD[Pods and containers]
    end
    subgraph A[Application data]
        DB[(Database)]
        OBJ[(Object storage)]
        MQ[(Message broker)]
    end
    D --> POD
    CM --> POD
    PVC --> POD
    SVC --> POD
    POD -->|SQL or API| DB
    POD -->|Object API| OBJ
    POD -->|Publish / consume| MQ
```

Cluster state governs how workloads are created and connected. The application governs data semantics and how data is updated. Storage services are responsible for retaining data according to the guarantees they provide. A reliable system requires all three parts to work together properly.

## 6. Why Should These Two Data Types Never Be Confused?

### 6.1. Recreating a Pod Does Not Recover Data

Suppose an order-processing Pod writes data to `/app/data/orders.db` on the container's ephemeral filesystem. The Pod crashes and the Deployment creates a new Pod. The new Pod may reach `Running` and `Ready`, yet files from the old Pod do not automatically appear on the new Pod. The cluster recovered the workload as requested; business data is still lost unless stored durably.

### 6.2. Scaling Replicas Does Not Automatically Sync Data

When a Deployment scales from two to five replicas, Kubernetes creates additional Pods. If each Pod stores its own copy of data on a local filesystem, replicas can see different data. Scaling replicas expands stateless processing capacity when the application is designed for it; it does not automatically create a shared database or synchronize data files.

### 6.3. etcd Backups and Database Backups Serve Different Goals

etcd backups recover Kubernetes state data, such as API resources and cluster configuration stored there. They do not replace backups for business databases, object storage, or message brokers. Conversely, a database backup does not restore Deployments, Services, RBAC, or cluster configuration.

A disaster recovery plan typically must define separately:

- How to recover the control plane and cluster state, including etcd backups per platform guidance.
- How to recover database data, object storage, and other data systems.
- How to recover deployment configurations from version control or appropriate backups.
- The startup order of dependencies so the application can serve after recovery.
- RPO (Recovery Point Objective): maximum acceptable data loss, expressed as a time interval.
- RTO (Recovery Time Objective): target time to restore the service.

RPO and RTO may differ across APIs, databases, attachments, and reporting systems. These objectives should be agreed upon based on the criticality of each data type and business workflow.

## 7. Common Operational Scenarios

| Scenario | What Can the Cluster Do? | How Must Business Data Be Handled? |
| --- | --- | --- |
| Container crashes | Runtime or kubelet restarts the container per policy; controller may replace the Pod | Check in-flight transactions, idempotency, and record integrity |
| Pod is deleted | Controller creates a replacement Pod if workload is managed and conditions permit | Verify data resides in a database or durable volume, not an ephemeral filesystem |
| Node disconnects | Cluster updates node conditions and may reschedule replacement workloads after configured thresholds | Check volume detach/attach, data reachability, and concurrent write risks |
| New image rollout | Deployment replaces Pods according to rollout strategy | Check schema compatibility, migrations, application rollback, and ability to read older data |
| Scale from 2 to 5 replicas | Controller adjusts Pod count per config or autoscaler | Ensure replicas share an appropriate data source; review connection pools and database load |
| PVC deleted or backend fails | Claim/volume status changes; Pod may fail to mount volume | Run storage, snapshot, or backup recovery procedures; verify data consistency |
| Cluster requires backup restore | Recover control plane and cluster resources per procedure | Recover databases and data services separately per RPO/RTO; verify dependency order |

Certain cluster actions can indirectly impact data, such as deleting a PVC or rolling out an application with migrations. Therefore, permissions for destructive operations, reclaim policies, retention, and schema change procedures must be carefully controlled.

## 8. Designing Applications to Withstand Workload Lifecycles

### 8.1. Decoupling Business Processing from Local Pod State

Applications running across multiple replicas should favor statelessness at the request-handling tier. Shared state such as login sessions, shopping carts, or workflow progress should be stored in a database, cache, or appropriate service rather than held solely in one Pod's memory. If session affinity is used, understand that it does not replace durable storage and does not preserve state if a Pod is lost.

### 8.2. Handling Duplicate Requests and Transactions

When a Pod stops or a connection drops, clients may retry a request without knowing whether the previous attempt completed. For actions such as placing an order, charging money, or issuing tickets, applications must use transactions, unique constraints, idempotency keys, or equivalent mechanisms to prevent duplicate business execution.

The cluster can restart workloads, but it cannot decide on its own whether a request is allowed to write twice. That rule belongs to application and data store design.

### 8.3. Safe Schema Deployment and Migrations

Rollouts can result in old and new versions running concurrently for a period. If a new version alters a database schema in an immediately incompatible way, old Pods may fail when accessing data. A common pattern is to expand the schema first (expand), deploy application code compatible with both old and new schemas, backfill or migrate data if needed, and finally remove the old structure (contract).

Migrations require testing plans, restricted permissions, progress monitoring, and recovery plans. Rolling back an image does not automatically revert committed data changes.

### 8.4. Observing Workload Health Separately from Data Health

Readiness probes indicate whether a workload should receive traffic; liveness probes help detect hung processes needing restart; startup probes support slow-starting apps. These probes do not replace data integrity checks.

Applications should emit metrics and logs on query latency, error rates, database connection counts, queue backlogs, replication results, and backup status. A Pod can be `Ready` while the database is slow, replication lags, or queues grow rapidly. Monitor both service health and data layer health.

## 9. Authorization and Data Protection

RBAC controls who can view or modify Kubernetes resources. Permissions to read Secrets, edit PVCs, delete namespaces, or modify workloads can directly impact data access and durability. Grant least privilege by role and scope permissions to appropriate namespaces or scopes.

Kubernetes permissions do not replace permissions at the database or object storage layer. A ServiceAccount may be used by a workload to call the Kubernetes API, while permissions to read database tables or buckets must still be managed at the data service layer. Separating these two identity layers limits blast radius if one component is compromised.

Measures to consider together include:

- Encrypting data in transit and at rest according to backend capabilities.
- Managing Secrets, rotating credentials, and restricting read permissions.
- Applying backups with retention policies, restricting deletion permissions, and testing restores.
- Monitoring audit logs for resource modifications and sensitive data access.
- Separating development, staging, and production environments; avoiding unnecessary copies of production data.
- Defining clear owners for the cluster, applications, and each data service.

## 10. Diagnostic Workflow: Cluster Issue or Data Issue?

When users report missing data or unreachable applications, identify the failing layer before altering resources:

1. **Confirm the business symptom.** Is a record missing, a query slow, data stale, a request failing, or the entire service unreachable? Identify the timestamp and impact scope.
2. **Check workloads.** Inspect Pod phase, container state, restart count, readiness, events, and logs. An unready Pod can reduce serving endpoints.
3. **Check configuration and connectivity.** Verify ConfigMaps, Secrets, DNS, Services, NetworkPolicies, database endpoints, and credentials.
4. **Check storage.** Inspect PVCs/PVs, mount status, capacity, latency, backend errors, and read/write permissions.
5. **Check data services.** Inspect database status, replication, transactions, connection pools, backups, and query logs.
6. **Correlate change events.** Check rollouts, scaling, migrations, configuration updates, resource deletions, or node incidents near the failure time.
7. **Choose recovery at the right layer.** Fix workloads/configuration for cluster issues; run database or storage recovery procedures when data is affected. Before any operation that could overwrite or delete data, verify the backup source and impact scope.

Kubernetes commands that assist in observing cluster state:

```bash
kubectl get nodes
kubectl get pods -A -o wide
kubectl get deployments,services,pvc -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl logs <pod-name> -n <namespace> --all-containers=true
```

These commands help inspect resources and logs inside the cluster. They do not replace query tools, integrity checks, or database backup/restore utilities. Avoid printing Secrets or credentials to terminals and logs while troubleshooting.

## 11. End-to-End Example: Order Service

An order system may comprise a stateless API, a relational database, object storage for invoices, and a message broker for post-transaction notifications.

| Component | Resource or Service | Data / Responsibility |
| --- | --- | --- |
| API | Deployment, Pod, Service | Receives requests, validates business logic, and accesses data services |
| API config | ConfigMap, Secret, ServiceAccount | Endpoints, non-secret parameters, credentials, and workload identity |
| Database | Database service or StatefulSet with PVC | Orders, customers, payment status, and transactions |
| Invoice files | Object storage or file service | Invoice contents and related metadata |
| Background processing | Deployment or worker workload, message broker | Events to process, retries, and task status |
| Orchestration | Control plane, scheduler, controllers, kubelet | Maintains replica counts, placement, connectivity, and workload lifecycles |

When an API Pod fails, the cluster creates a new Pod and the Service routes traffic to ready endpoints. The new API reconnects to the database and resumes processing. If an order-creation request committed before the connection dropped, client retries may send the same request again; the application must implement idempotency to avoid creating duplicate orders. If the database fails, creating additional API Pods cannot restore database data or write availability. The database must be recovered through its own mechanism.

This example shows that cluster state keeps components running, while order correctness and durability depend on application and data system design.

## 12. Design and Operations Checklist

Before placing data-bearing workloads into a cluster, answer these questions:

- [ ] Have you clearly identified which resources are cluster state and which data is business data?
- [ ] Where is authoritative data stored—a database, object storage, or another system?
- [ ] Which data is temporary or regenerable, and which data must be retained long-term?
- [ ] Does the application rely on a Pod's local filesystem or memory?
- [ ] If using volumes, do you understand PV/PVC lifecycles, backends, access modes, and reclaim policies?
- [ ] Are separate backups configured for etcd and each data service?
- [ ] Have restores been tested and RPO/RTO measured?
- [ ] Does the application handle duplicate requests, transactions, and schema migrations safely?
- [ ] Do readiness/liveness/startup probes accurately reflect serving health?
- [ ] Are RBAC, database permissions, Secrets, and audit logs appropriately restricted?
- [ ] Do rollouts, scaling, node failures, and disaster recovery have clear owners?

## 13. Knowledge Self-Check

1. A Deployment requests three replicas and all three Pods are `Ready`. What does that prove about cluster state? What can still not be concluded about order data in the database?
2. Why can etcd backups not replace business database backups?
3. A Pod is deleted and recreated. Which types of data may be lost, and what mechanisms preserve data that must persist long-term?
4. Does increasing API replicas from two to six automatically scale database replicas or synchronize data across Pods? Explain.
5. A PVC still exists, yet the Pod cannot mount the volume. Which components at the cluster and storage layers should be checked?
6. A new rollout modified the database schema. Why might rolling back the image be insufficient to restore the application?
7. Propose an authorization setup so an API deployment team can update Deployments without arbitrarily deleting PVCs or reading every Secret.

Learners master this topic when they can explain where cluster state lives, where business data lives, how workloads access data, and the limits of self-healing. This provides the foundation for learning scheduling, discovery, storage, rollouts, autoscaling, authorization, and cluster troubleshooting.
