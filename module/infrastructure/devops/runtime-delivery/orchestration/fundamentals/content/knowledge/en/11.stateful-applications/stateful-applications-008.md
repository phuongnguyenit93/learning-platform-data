# Separating Responsibilities Between the Platform and Operators or Data Management Systems

## Why Separate Responsibilities?

Stateful applications such as PostgreSQL, MySQL, Redis, Kafka, or object storage systems require more mechanisms than creating Pods and keeping containers running. They require durable data storage, replica coordination, node failure handling, version control, backups, and consistent recovery. These tasks span multiple layers.

Kubernetes provides the platform for Pod scheduling, volume provisioning, networking, and maintaining objects in desired state. An **Operator** or data management system adds domain expertise for a specific data system—such as creating replicas, electing a primary, synchronizing data, taking backups, and recovering. Data teams and application owners also remain responsible for schemas, data access permissions, retention policies, and business correctness.

When boundaries are unclear, the platform team may be expected to troubleshoot replication errors or restore databases despite not managing data logic; conversely, data teams may assume StatefulSet or PVC automatically keeps data safe. Both assumptions leave operational gaps.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners must distinguish the responsibilities of the Kubernetes platform, Kubernetes Operators, data management systems, and application-owning teams. Groups coordinate through clear operational contracts so stateful workloads are deployed, monitored, and recovered properly.

## Four Responsibility Layers to Identify

Responsibilities can be divided into four related layers with distinct objectives:

1. **Kubernetes platform:** provides the cluster, compute, networking, storage, identity, authorization, and general orchestration mechanisms.
2. **Specialized Operator or controller:** translates high-level declarations of a data system into deployment and management actions informed by that system's domain logic.
3. **Data management system:** provides data management capabilities such as replication, backup, restore, point-in-time recovery, consistency checks, or data lifecycle management.
4. **Data and application owners:** define which data is critical, who may access it, how schemas evolve, how long data must be retained, and acceptable data loss/downtime limits.

These layers may sit within one organization or be delivered by different teams, products, and vendors. An operator product may integrate backups, monitoring, and failover; that does not remove the need to define who sets policies, who verifies outcomes, and who is accountable when recovery fails.

| Layer | Core Question | Example Tasks |
| --- | --- | --- |
| Kubernetes platform | Does the workload have safe, capable infrastructure to run on? | Clusters, nodes, CNI, CSI, StorageClass, RBAC, quotas, cluster upgrades |
| Specialized Operator | By what rules should a database cluster be created and maintained? | Creating replicas, configuring databases, failover, upgrades across supported versions |
| Data management system | How is data protected, recovered, and lifecycle-managed? | Backups, restores, PITR, backup verification, retention, catalog |
| Data/application owners | What does the data mean and what service levels must be met? | Schemas, migrations, business authorization, RPO/RTO, application testing |

## What Is the Kubernetes Platform Responsible For?

The platform team provides the environment that data systems can consume. Responsibilities typically include:

### Cluster and Compute Capacity

- Provisioning and operating the control plane, worker nodes, runtimes, and supported Kubernetes versions.
- Managing CPU and memory capacity, node pools, availability zones, and node scaling mechanisms.
- Configuring scheduling, topology, taints, tolerations, and policies placing workloads onto suitable nodes.
- Managing node lifecycles, OS patching, Kubernetes upgrades, and maintenance procedures.
- Publishing resource limits, quotas, and procedures to request additional capacity.

The platform can ensure Pods are scheduled when eligible and cluster capacity remains. The platform cannot determine whether a database replica holds sufficiently recent data to become primary or whether a committed transaction can be recovered.

### Networking and Connectivity

- Providing CNI, Pod addressing, inter-node routing, and NetworkPolicy enforcement capability.
- Providing internal DNS, Services, and endpoint publishing mechanisms per cluster architecture.
- Managing ingress, load balancers, firewalls, or network integrations within platform scope.
- Establishing limits, policies, and observability for shared network traffic.

The platform enables Pods to communicate per policy. The operator or data system must know which ports, protocols, and flows must be permitted among primaries, replicas, clients, backup agents, and monitoring. The existence of a Service does not mean the database is ready to serve queries.

### Storage and Volume Attachment Capability

- Operating CSI drivers and integrating storage backends.
- Providing StorageClasses documenting capacity, performance, topology, access modes, expansion capability, and reclaim policies.
- Managing storage quotas, backend capacity, and space alerts.
- Ensuring volume attach, detach, mount, and expansion workflows function within published service limits.
- Exposing infrastructure snapshot or backup features if provided by the platform.

PVs and PVCs connect workloads to volumes. They do not understand database page structures, automatically sync WAL/binlog, confirm transactions are durably written across replicas, or automatically create application-consistent backups. Volume-level snapshots may require coordination with the database to ensure consistency.

### Identity, Security, and Access Control

- Managing authentication and authorization for Kubernetes API access.
- Providing namespaces, RBAC, ServiceAccounts, quotas, and admission policies.
- Managing node security, runtime security, image policies, and cluster protections.
- Providing Secret storage mechanisms or integrating an organizational secret manager.
- Defining network policies, encryption, and tenant boundaries at the platform level.

Data teams still define database users, schema/table permissions, database-level credential rotation, and application authentication methods. RBAC permitting a ServiceAccount to read a Secret or create a Pod does not mean the database account has appropriate data query permissions.

### Observability and Platform Operations Support

The platform monitors control plane, node, runtime, CNI, CSI, and shared service health. The platform team provides cluster logs, metrics, events, alerts, and incident intake processes. Operators or data systems must export specialized metrics and logs so data teams can track replication lag, failover counts, backup status, database capacity, and query errors.

## What Is an Operator Responsible For?

In Kubernetes, an **Operator** is a software design pattern combining Custom Resource Definitions (CRDs) with a controller to automate managing a specialized application or system. An Operator is not just a human on-call engineer. Human operators may use an operator to deploy and manage systems; a Kubernetes Operator is a program running inside the cluster that reads declarations and performs reconciliation.

For example, instead of requiring app teams to manually craft individual Pods, PVCs, and database configurations, an operator can expose a high-level resource such as `DatabaseCluster`. Users declare replica counts, version, capacity, and backup policy; the specialized controller translates that request into Kubernetes resources and appropriate database actions.

~~~mermaid
flowchart TD
    User[Data team / GitOps] --> CR[Custom Resource: DatabaseCluster]
    CR --> API[Kubernetes API server]
    API --> OP[Database Operator]
    OP --> Reconcile[Reconciliation loop]
    Reconcile --> STS[StatefulSet / Pod]
    Reconcile --> PVC[PVC / Service / Config]
    Reconcile --> DB[Database-specific operations]
    STS --> Pod[Database Pods]
    PVC --> Storage[(Storage backend)]
    DB --> Pod
    OP --> Status[CR status / Conditions]
    Status --> API
~~~

CRD names, specification fields, and operator behavior depend on the specific product. One operator may manage PostgreSQL while another manages Kafka; do not assume every operator shares the same capabilities or upgrade paths.

### Tasks Typically Belonging to a Specialized Operator

Depending on the product, an operator may:

- Create and maintain database components according to the declared topology.
- Manage StatefulSets, Pods, Services, PVCs, ConfigMaps, Secrets, or related resources.
- Initialize databases, configure replicas, and track member status.
- Orchestrate failovers or switchovers using mechanisms supported by the database.
- Manage certain configuration changes, version upgrades, or rolling restarts.
- Integrate backups, restores, snapshots, or point-in-time recovery if supported by the operator.
- Emit conditions, events, and metrics describing data cluster status.

Because an operator has specialized knowledge of the data system, it can execute steps generic Kubernetes controllers do not understand. For instance, a ReplicaSet knows how many Pods are needed, but does not know which database replica is in sync, which replica is eligible for promotion, or how to re-establish replication after a primary loss.

### An Operator Does Not Automatically Assume All Data Responsibilities

Verify an operator's supported scope before delegating responsibility:

- Does it manage replication and failover, or only create Pods?
- Does it support backups and restores, or only volume snapshots?
- Are backups application-consistent and capable of PITR?
- Does it verify backups and automatically recover on errors?
- Does it support upgrading from the current version to the target version, and rolling back?
- Does it alert on replication lag, disk exhaustion, or failed backups?
- Which operations require DBA approval or manual execution?

An operator can automate failover without guaranteeing zero data loss in every scenario. Outcomes still depend on replication mode, quorum, transaction acknowledgment timing, and failover policies. An operator may also merely orchestrate backup jobs; setting retention, storing copies in an independent region, and testing restores may belong to a backup system or data team.

## What Is the Data Management System Responsible For?

A data management system is the set of database engines, tools, services, and procedures maintaining accurate, available, and recoverable data. Its scope may include native database tools, backup managers, catalogs, replication managers, data governance, or managed database services.

Responsibilities typically include:

### Data Accuracy and Consistency

- Choosing appropriate data models, transactions, and consistency levels.
- Configuring synchronous or asynchronous replication based on latency targets and acceptable data loss.
- Tracking replication lag, log apply errors, and synchronization state.
- Controlling failover to avoid split-brain or two primaries accepting writes simultaneously.
- Verifying data integrity after incidents or recovery.

Kubernetes does not understand database transactions. A Pod being Running or Ready only reflects configured Pod conditions, and does not prove all replicas are synchronized or data is uncorrupted.

### Backups, Restores, and Disaster Recovery

- Defining backup schedules, backup types, retention, and copy storage locations.
- Protecting backup copies against accidental deletion, encryption gaps, and unauthorized access.
- Supporting full recovery, partial recovery, or point-in-time recovery if supported by the data system.
- Defining RPO (maximum acceptable data loss) and RTO (target recovery time).
- Running periodic restore tests and verifying data after restoration.

Volume snapshots, physical database backups, and logical backups have different characteristics. A crash-consistent snapshot may not equate to an application-consistent backup. Use backup methods supported by the database and vendor, and test restore workflows in an isolated environment.

### Schemas, Access, and Data Lifecycle

- Managing schemas, migrations, indexes, constraints, and compatibility across application versions.
- Managing users, roles, read/write permissions, and auditing at the database layer.
- Establishing retention, archiving, deletion, and compliance requirements.
- Optimizing queries, indexes, connection pools, and database configurations.
- Evaluating performance, storage growth, and partitioning or scaling plans.

These tasks usually belong to DBAs, data platform teams, or application owners. An operator can automate certain steps, yet it does not understand the business meaning of tables, retention requirements, or the impact of a schema migration.

## Responsibility Assignment Matrix

The matrix below illustrates one way to divide roles. Organizations must adapt it to actual team structures and service commitments.

| Activity | Kubernetes Platform | Operator / Data Controller | Data Management System / DBA | Application Owner |
| --- | --- | --- | --- | --- |
| Provision clusters and nodes | Primarily responsible | Consumes | Consulted | Communicates needs |
| CNI, DNS, Services, and NetworkPolicy | Provides shared mechanisms and policies | Declares required flows | Consulted | Confirms app flows |
| CSI, StorageClasses, and backend capacity | Responsible for infrastructure | Requests suitable volumes | Defines data characteristics | Estimates capacity |
| Create database Pods and topology | Provides cluster resources | Orchestrates via CRD | Confirms data topology | Declares needs |
| Replication and failover | Provides infrastructure conditions | Automates if supported | Defines policies, monitors, confirms | Verifies app behavior |
| Backup and restore | Provides storage, permissions, and infra per agreement | Integrates or orchestrates if supported | Defines, operates, and verifies | Validates business data |
| Schemas and migrations | Does not manage schema content | May provide hooks if supported | Designs and controls migrations | Coordinates app releases |
| Database permissions | Provides platform identity/Secrets | May create users if configured | Administers users, roles, and data permissions | Requests business permissions |
| Cluster and CSI monitoring | Primarily responsible | Exports specialized metrics/events | Monitors data health | Monitors app SLIs |
| RPO/RTO and service levels | Publishes platform capabilities | Publishes operator capabilities | Proposes and operates data targets | Confirms business targets |

A matrix does not replace a service agreement. Some organizations assign a data platform team to operate databases end-to-end; others have application teams self-manage databases. What matters is having a clear final owner for every activity—especially backups, restores, failover, and data discrepancy resolution.

## Example: Deploying a PostgreSQL Cluster on Kubernetes

Suppose a commerce application needs PostgreSQL with one primary and two read replicas. The platform team provides a multi-zone cluster, CSI driver, suitable StorageClass, network policies, and a dedicated namespace. The data team selects a PostgreSQL operator supporting the required topology and database version.

The data team declares a conceptual custom resource:

~~~yaml
# Example illustrating desired structure.
# DatabaseCluster is not a built-in Kubernetes kind;
# actual schema depends on the installed operator.
apiVersion: database.example.com/v1
kind: DatabaseCluster
metadata:
  name: commerce-db
  namespace: commerce
spec:
  instances: 3
  databaseVersion: "16"
  storage:
    storageClass: fast-ssd
    size: 200Gi
  replication:
    mode: streaming
  backup:
    schedule: "0 2 * * *"
    retention: 14d
~~~

In this model:

1. The platform team ensures the namespace, CRD creation permissions, StorageClass, quotas, node capacity, and required network connectivity.
2. The operator receives `DatabaseCluster` and creates Kubernetes resources and database configuration per its schema.
3. The operator creates or manages Pods, Services, and PVCs; the CSI driver and backend supply volumes.
4. The database engine executes replication and processes transactions.
5. The backup system runs backups per configured policy, stores copies in the proper location, and reports results.
6. The DBA or data platform team monitors replication, backups, capacity, performance, and tests restores.
7. The application owner verifies connectivity, transaction correctness, and behavior during failover.

Do not read this illustrative manifest as a directly applicable API. Spec fields and behaviors depend on the specific operator. Some operators use `instances`, others use `replicas`, and backup policies may reside in a separate CRD or external system.

## Operational Scenarios Highlighting Responsibility Boundaries

### Node Failure

The platform detects an unhealthy node, remediates the node, and ensures the cluster has capacity for other workloads. Kubernetes may recreate Pods via controllers. The operator observes the change and executes actions aligned with database topology. The data system determines which replica qualifies for promotion, manages replication, and verifies data after failover. The application checks connectivity and safely retries transactions.

Pod recreation does not mean the database has restored the primary role or synchronized data. Check database state and verify from the application side.

### PVC Fails to Mount

The platform and storage teams inspect CSI, backend, topology, access permissions, and attach/mount state. The operator may report the database is waiting for a volume, but cannot repair storage backend failures without appropriate permissions and integration. The DBA determines which volume holds critical data and evaluates recovery options if the volume is damaged.

Do not delete a PVC to "retry" before checking its reclaim policy and data state. A deletion can cause the backend volume to be destroyed under a `Delete` policy.

### High Replication Lag

The platform team checks CPU, memory, network latency, disk throughput, and node or volume throttling. The operator provides replica status and can orchestrate supported actions. The DBA inspects WAL/binlog, replication configuration, long-running queries, locks, and database capacity. The application owner assesses impact on replica read queries and may shift some read traffic to the primary or reduce load.

Do not assume increasing CPU or adding Pods will resolve replication lag. The root cause may lie in I/O, networking, long transactions, or database limits.

### Backup Succeeds but Restore Fails

The platform checks access permissions, capacity, storage availability, and network paths to the backup repository. The operator or backup controller provides job logs and status. The data team inspects validity, catalogs, WAL/binlog, encryption keys, restore ordering, and version compatibility. The application owner verifies business data after restoration.

A job reporting `Completed` does not prove the system can recover within RPO/RTO. Only a tested and verified restore provides actual evidence of recoverability.

## Operational Contract Between Teams

To avoid gaps during incidents, platform and data teams should align on these details before moving workloads to production:

- **Capacity:** CPU, memory, IOPS, throughput, storage space, topology, and projected growth.
- **Storage:** StorageClass, access mode, reclaim policy, encryption, snapshots, backup location, and expansion limits.
- **Networking:** DNS, ports, protocols, traffic flows among replicas, clients, backups, and monitoring; corresponding NetworkPolicies.
- **Security:** ServiceAccounts, RBAC, Secret management, credential rotation, database roles, and auditing.
- **Availability:** replica counts, quorum, failover mechanisms, maintenance windows, and zone-loss behavior.
- **Data protection:** RPO, RTO, backup schedule, retention, independent copy locations, and restore drill schedule.
- **Observability:** cluster metrics, database metrics, replication lag, backup status, capacity, and alerting.
- **Ownership and response:** alert recipients, failover/restore approvers, incident leads, and escalation paths.

RPO/RTO targets must translate into verifiable designs. For instance, a 5-minute RPO requires backup and replication methods capable of meeting that data-loss limit in defined failure scenarios; a 30-minute RTO requires measuring detection, decision, restoration, and application verification times. These targets cannot be inferred solely from replica counts or running on Kubernetes.

## Common Misconceptions

| Misconception | Reality |
| --- | --- |
| StatefulSet guarantees database replication | StatefulSet manages Pod identity, ordering, and per-Pod PVCs; database replication requires an engine or specialized operator |
| A Bound PVC means data is backed up | Bound only indicates the claim is matched to a volume; backup and restore are separate processes |
| Pod Running means the database is healthy | Requires database-level health checks, replication status, and query processing capability |
| Operators always include full backups | Backup/restore capabilities vary by operator and configuration; verify actual features through testing |
| Kubernetes automatically fails over a database primary safely | Kubernetes recovers Pods via controllers; promotion and data consistency require database-aware logic |
| Volume snapshots are always consistent backups | Snapshots may be only crash-consistent; databases may need freeze/checkpoint coordination or native backups |
| The platform team owns all data | The platform owns infrastructure; data permissions and accuracy must be managed by data/application teams |

## Pre-Production Checklist for Stateful Workloads

1. Identify the database-owning team, infrastructure-owning team, and final accountable owner for each activity.
2. Confirm the operator supports the exact database version, topology, storage, and upgrade workflow required.
3. Verify StorageClass, access mode, reclaim policy, topology, and capacity limits.
4. Confirm network flows among clients, replicas, primary, backups, and monitoring.
5. Configure RBAC, ServiceAccounts, Secret management, and least-privilege database permissions.
6. Define replication, quorum, failover, and split-brain handling.
7. Set RPO/RTO, backup schedules, retention, and independent copy locations.
8. Conduct restore drills and verify data via both technical and business checks.
9. Integrate metrics, logs, events, and alerts from the cluster, operator, and database.
10. Practice scenarios for node failure, volume loss, replication lag, failed backups, and disaster recovery.

The Kubernetes platform provides the environment and general orchestration mechanisms. Operators translate high-level requests into specialized operations for data systems. Data management systems and application owners ensure replication, backups, restores, schemas, and data permissions satisfy business goals. Clearly defining these responsibilities keeps stateful workloads operating safely and ensures incidents reach the team equipped to resolve them.
