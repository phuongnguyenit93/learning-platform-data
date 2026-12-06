# Distinguishing a Resilient Single Node from a High Availability Cluster

In the build and release pipeline, Sonatype Nexus Repository stores, caches, and distributes artifacts for tools such as Maven, npm, and Docker. Hosted, proxy, and group repositories can serve multiple development teams simultaneously. When Nexus goes down, pipelines may fail to download dependencies, fail to push new packages, or fail to pull images for deployment. Therefore, availability design must answer two questions: whether the service continues serving when a component fails, and if recovery is required, how long it takes and how much data might be lost.

Both a resilient single node and a high availability cluster reduce the impact of outages, but they solve the problem differently. A resilient single node relies on backups, restore procedures, or starting a replacement node after the primary node fails. A high availability (HA) cluster runs multiple Nexus nodes concurrently and routes requests to healthy nodes. Choosing the right model requires understanding the protection scope, shared dependencies, and RTO/RPO objectives.

## 1. Availability, Recoverability, and RTO/RPO Objectives

**Availability** describes the system's ability to receive and process requests during the required service window. **Recoverability** is the ability to return the system and its data to a usable state after an incident. **Fault tolerance** is the ability to continue providing service when a failure has occurred, typically through redundant components.

These three concepts are related, not interchangeable. Good backups enable data recovery after disk failure or accidental deletion, but while Nexus is stopped for restore, users still cannot access it. An HA cluster can continue serving when an application node fails, but it cannot automatically recover data deleted from the shared blob store.

Two metrics commonly used to define recovery requirements are:

- **RTO (Recovery Time Objective)**: the maximum downtime an organization tolerates. For example, a two-hour RTO means the service must be brought back online within two hours of an incident.
- **RPO (Recovery Point Objective)**: the maximum amount of data loss acceptable, typically expressed as the time interval between the incident and the most recent consistent backup or data replica. A one-hour RPO means the organization accepts the possibility of having to re-enter changes made during at most the most recent hour.

RTO and RPO are operational objectives, not guarantees automatically gained by adding another server. You must measure the time required to detect failures, provision infrastructure, restore the database, attach storage, start Nexus, and verify repositories. RPO depends on how the database and blob store are backed up or replicated, as well as the durability of in-flight transactions.

## 2. Resilient Single Node

### 2.1. Single Node with Backup and Restore

In the basic model, a single active Nexus instance handles all traffic. That instance uses a database to store metadata and configuration, and a blob store to store artifact content. When the server, operating system, Nexus process, or disk fails, the service can stop completely.

Backups create a recovery point for administrators to rebuild the service. This is the **single running node with cold backup** model. Backups can be stored on separate storage or in another location to reduce the risk of losing them alongside the primary server. This model suits services of moderate criticality that can tolerate downtime for recovery and operate under limited infrastructure budgets.

A Nexus backup must protect interrelated data components consistently:

1. **Database** containing repository metadata and configuration.
2. **Blob store** containing the actual artifact content.
3. **Node data and configuration**, including the node ID required for certain storage management and reporting functions.
4. **Deployment and application configuration** needed to rebuild the exact version, plugins, certificates, environment variables, and connection settings.

The database can contain references to blobs in storage. If the database is backed up at 10:00 but the blob store was backed up the previous day, upon restore, metadata may point to nonexistent blobs or storage may hold artifacts not yet recorded in the database. Therefore, Sonatype recommends scheduling database and repository data backups close together in time to minimize state divergence. For PostgreSQL, use an appropriate backup tool from PostgreSQL or your database service provider. For H2, follow the corresponding backup procedure; offline backups should be created while Nexus is stopped, or by using the provided H2 backup task.

A typical recovery procedure includes the following steps:

1. Identify the incident and select a verified backup that meets the RPO.
2. Provision a replacement server or environment with a compatible Nexus version and configuration.
3. Restore the database along with its matching blob store; restore the required node ID and configuration files.
4. Start Nexus, check logs, database connectivity, storage permissions, and repository status.
5. Test downloading and publishing sample artifacts across active formats such as Maven, npm, or Docker.
6. Verify consistency between the database and blob store. If the two were not backed up at the same point in time, execute the appropriate repair/reconciliation procedure per Sonatype's documentation.

A backup only has operational value when the restore procedure has been rehearsed. The existence of a backup file does not prove that the database can be opened, that the blob store still holds complete data, or that certificates and configurations work on a new server.

### 2.2. Single Node with Dynamic Failover

Another variant still has only **one active Nexus node at a time**, but the orchestration platform can start a replacement instance when the primary node or availability zone fails. For example, Kubernetes can create a replacement pod or activate a standby node, reattach persistent data, and return the endpoint to service.

Dynamic failover reduces manual server provisioning and startup steps. However, this remains an active-passive or single-active-node model with a replacement mechanism. The system needs time to detect the failure, create or start a new instance, attach storage, connect to the database, and pass health checks. During that interval, pipelines may still fail or have to retry. Outage duration is typically longer than in an active-active model.

This model is only effective when data is stored where the replacement instance can access it and state is properly protected. If the database or blob store resides only on the local disk of the failed node, starting a new pod does not make the data reappear. Persistent storage, backups, or an appropriate replication mechanism is required.

Sonatype's resiliency documentation describes both the single-node with backup pattern and the single-node with dynamic failover pattern. Dynamic failover patterns can be deployed with Community Edition in certain configurations, while some Sonatype-provided Helm charts are Pro-only. Always check version, platform, and license tier requirements before deploying.

## 3. High Availability Nexus Repository Cluster

### 3.1. Active-Active Architecture

In the HA model, at least two Nexus instances run simultaneously on separate servers. An application load balancer sits in front of the cluster, monitors node health, and distributes requests to healthy nodes. The nodes share an external PostgreSQL database and a shared blob store, ensuring that whichever node handles a request accesses the same metadata and artifact content.

The request flow can be visualized as follows:

~~~mermaid
flowchart TB
    CI["Maven / npm / Docker / CI pipelines"]
    LB["Application Load Balancer"]
    N1["Nexus node A"]
    N2["Nexus node B"]
    DB[("Shared external PostgreSQL")]
    BS[("Shared blob storage")]
    BK["Backup and DR storage"]

    CI --> LB
    LB --> N1
    LB --> N2
    N1 --> DB
    N2 --> DB
    N1 --> BS
    N2 --> BS
    DB -. "backup" .-> BK
    BS -. "backup / replication" .-> BK
~~~

When an application node fails, the load balancer detects that the node is unhealthy and stops routing new requests to it. The remaining node continues serving repositories. Users may still see some in-flight requests interrupted and clients needing to retry, but the entire service does not have to wait for the failed instance to be rebuilt before operating.

According to Sonatype documentation, the HA architecture requires a minimum of two nodes; each node must independently meet CPU and memory requirements, run the same Nexus version, and have identical configuration in `nexus.properties`. Nodes must be placed on separate servers so a single infrastructure failure does not take down multiple nodes simultaneously. A load balancer, external PostgreSQL, and a blob store accessible from all nodes are mandatory components of this architecture.

Nexus Repository HA is only available with a Nexus Repository Pro license under current product requirements. Operational capability is required for related infrastructure components such as the load balancer, PostgreSQL, Kubernetes, or cloud platform. Costs include not only the number of Nexus nodes, but also database, storage, networking, monitoring, backups, drills, and on-call operations staff.

### 3.2. What Does an HA Cluster Protect?

Active-active HA primarily reduces disruption when a **Nexus application node** or the host running it fails. Remaining nodes can take over requests provided they have sufficient capacity and shared dependencies remain operational.

For example, if node A stops unexpectedly while PostgreSQL and the blob store remain healthy, the load balancer shifts requests to node B. Because both nodes access the same metadata and artifacts, there is no need to restore the entire repository from backup just to handle node A's isolated failure. The failed node can be repaired or replaced and then rejoin the cluster following operational procedures.

This capability does not mean the cluster has no single points of failure. PostgreSQL is a shared service; if the database becomes unreachable, all Nexus nodes may lose the ability to process requests requiring metadata. The shared blob store is also a critical dependency; when storage disconnects or runs out of capacity, every node can be affected. If the load balancer goes down without redundancy, clients cannot reach the nodes even if the nodes are healthy.

Therefore, HA design must evaluate availability separately for each layer:

- **Access layer:** load balancer, DNS, TLS certificates, and network path to clients.
- **Application layer:** multiple Nexus nodes across separate hosts or failure domains, with enough capacity when one node is lost.
- **Metadata layer:** external PostgreSQL with backup, monitoring, and database-level failover mechanisms.
- **Content layer:** shared blob store with appropriate capacity, performance, durability, and recovery strategy.
- **Operational layer:** uniform configuration, secrets management, monitoring, alerting, runbooks, and failover testing.

As node count increases, cluster capacity does not scale linearly without bound. PostgreSQL, database connection limits, network bandwidth, and blob store performance can become bottlenecks before Nexus node CPU reaches its threshold. You must run realistic load tests and verify that remaining nodes can handle peak traffic when one node is removed from the cluster.

### 3.3. Region and Data Center Boundaries

Nexus Repository HA is designed for nodes within the same data center or region according to the Sonatype-supported model. Stretching a cluster across multiple regions can increase database latency and introduce data consistency risks. An active-active cluster within a single region also does not protect against an outage that takes out the entire region or data center.

To guard against site-level disasters, additional disaster recovery (DR) design is required: backing up the database and blob store to an independent location, replicating data under an appropriate policy, preparing a recovery environment at another site, and maintaining rehearsed failover/failback procedures. Depending on needs, organizations can combine HA at the primary site with a DR site or supported federation models. Two nodes in the same cluster should never be treated as two independent copies protecting against losing an entire data center.

## 4. Comparing the Models

| Criterion | Single node with backup | Single node with dynamic failover | Active-active HA cluster |
|---|---|---|---|
| Active nodes | One | One | Two or more |
| When an application node fails | Service stops until restore completes | Failure detected, then replacement node starts | Load balancer routes requests to healthy nodes |
| Recovery time | Depends on provisioning, restore, and verification time | Depends on failure detection, startup, and data attachment | Typically shorter for isolated application node failures |
| RPO | Depends on the most recent consistent backup | Depends on database/storage and data protection mechanisms | Depends on shared database and blob store |
| Key dependencies | Database, blob store, and configuration backups | Persistent storage or external data services, orchestration platform | Load balancer, external PostgreSQL, shared blob store, network |
| Cost and operations | Lower; requires solid restore procedures | Moderate; requires automation and failover testing | Higher; requires operating multiple infrastructure layers |
| Main limitation | Unavailable during restore | Still incurs an outage window during node replacement | Does not inherently protect against database, storage, load balancer, or full-site failure |

There is no single default RTO or RPO number that applies to every model. An HA cluster can recover request handling quickly when an application node fails, yet RPO still depends on how the database and storage commit, retain, and replicate data. Conversely, a single-node system with frequent backups and automated restore procedures can meet recovery objectives suitable for less critical workloads.

## 5. Example: Nexus Node Stopping Mid-Build

Suppose a development team uses Nexus to download Maven and npm dependencies while pushing Docker images after builds. The single Nexus node fails at 10:00. The most recent consistent backup was taken at 09:00. If the operations team takes two hours to provision a replacement host, restore the database and blob store, and verify repositories, then:

- The actual RTO in this scenario is roughly two hours.
- The RPO is approximately one hour; changes written after the backup timestamp may need to be recreated or resynchronized.
- Pipelines running while Nexus is down may fail when downloading dependencies, publishing packages, or pulling images.

If the same workload ran on a two-node HA cluster, the load balancer could stop sending requests to the failed node and route new requests to the remaining node. Artifacts already durably written to the shared database and blob store remain servable. However, requests in flight at the moment the node fails may fail; clients need bounded retries. If PostgreSQL or the blob store also fails, the application cluster cannot self-heal that failure.

This example illustrates the need to measure application-node downtime separately from recovery time when data or shared dependencies fail. Simply adding Nexus nodes will not eliminate every cause of outage.

## 6. Choosing a Model Based on Service Requirements

Before selecting an architecture, determine how many teams Nexus serves, concurrent pipeline count, artifact publish frequency, blob store size, how tightly release processes depend on it, and maximum tolerable downtime.

- **Internal service, few pipelines, can stop for recovery:** a single node with backups may suffice. Store backups in an independent location, define RPO, and rehearse restores.
- **Want automated node replacement without needing multiple active nodes:** consider dynamic failover. Verify that data is accessible to the replacement instance and restart time meets RTO.
- **Nexus is a shared service for multiple teams and release pipelines must keep running if one node fails:** consider active-active HA. Invest cohesively in the load balancer, PostgreSQL, blob store, networking, monitoring, and operations.
- **Need protection against losing an entire site or region:** add DR in an independent location. In-site HA does not replace DR.

A responsible choice accounts for both outage cost and operational cost. An HA cluster introduces more components, adding requirements for synchronized upgrades, health monitoring, certificate management, and cross-layer incident response. If RTO allows recovery within a few hours, a single node with verified backups may deliver better efficiency. If one hour of Nexus downtime stalls multiple release teams, the cost of HA may be justified.

## 7. Testing and Operating to Maintain Availability

Architecture only expresses design intent. Actual recoverability must be proven through regular testing and operational metrics.

### 7.1. Recovery and Failover Testing

For the single-node model, rehearse recovery in an isolated environment: stand up Nexus from backup, restore the matched database and blob store pair, verify the node ID, check access permissions, and test artifact download and publish operations. Record the duration of each step to determine actual RTO and compare it against your target.

For an HA cluster, sequentially test stopping a node, disconnecting a node from the network, and rejoining a node to the cluster. Confirm that the load balancer marks the node unhealthy, new requests route to the remaining node, and read/write operations continue working. Test Maven, npm, and Docker clients to uncover timeout, retry, TLS, or endpoint issues. Never run disruptive tests in production without a plan, change window, and rollback procedure.

Beyond node failures, test dependencies: database failover, blob store disruption, load balancer failure, disk exhaustion, expired certificates, and recovery after accidental deletion. Validate backups via real restores, not merely by checking that backup jobs report success.

### 7.2. Monitoring and Alerting

Track the health of individual nodes and the entire request path. Essential signals include:

- Request success/failure rate, read and write latency, request timeouts, and authentication errors.
- CPU, JVM memory, garbage collection, disk I/O, disk space, and network metrics per node.
- Load balancer backend status and time to detect an unhealthy node.
- PostgreSQL latency, connection count, and failover status.
- Blob store access latency, remaining capacity, read/write errors, and replication status if applicable.
- Most recent backup timestamp, backup duration, restore test results, and replication lag to the DR site.

Set alert thresholds based on service baselines and SLOs. A node may still respond to health checks while high database latency or a nearly full blob store causes pipelines to fail. Therefore, you must observe nodes, the cluster, and dependent services together.

### 7.3. CI/CD Clients and Change Processes

Build tools should configure reasonable timeouts and bounded retries with exponential backoff to handle brief connection errors when the load balancer removes a failed node. Avoid unbounded rapid retries, which can amplify load on remaining nodes or the database. Caching dependencies on build machines reduces some re-downloads, but does not replace a shared repository or artifact backups.

In an HA cluster, nodes must maintain the same version and compatible configuration per Sonatype's guidance. Plan upgrades and manage secrets and certificates consistently. After changes to the database, storage, permissions, or cleanup policies, verify both read and write paths. A misconfiguration deployed simultaneously across all nodes can still bring down the entire cluster.

Every model needs a runbook specifying owners, how to scope failures, failover or restore steps, conditions for returning a node to service, data verification steps, and how to notify Nexus users. Update the runbook after every drill or real incident.

## 8. Misconceptions to Avoid

**Having two servers means you already have HA.** Two machines alone are not enough. If only one Nexus node is active and the other waits to be started after an outage, that is a single-node failover model. Active-active HA requires concurrently active nodes, a load balancer, and appropriately designed data dependencies.

**Backups mean zero-downtime service.** Backups enable data recovery after an incident, but do not keep endpoints live during a restore. Distinguish data protection goals from service continuity goals.

**The Nexus cluster protects the database and blob store automatically.** Nodes depend on a shared PostgreSQL database and shared blob store. Those two components require their own redundancy, backups, monitoring, and recovery plans.

**Single-region HA protects against all disasters.** A wide-scale outage can impact the load balancer, network, database, and storage of the entire cluster. DR in an independent failure domain is required.

**Having multiple nodes lets you skip testing.** Configuration mistakes, certificates, permissions, upgrades, or cleanup operations can affect every node. Failover and restore drills are part of routine operations.

## References

- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — backup/restore, dynamic failover, active-active patterns, and failure limitations.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — cluster architecture, load balancer, external PostgreSQL, and shared blob storage.
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — licensing, node requirements, versions, configuration, and deployment scope.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — database data, blob store, node ID, and backup point-in-time synchronization principles.
