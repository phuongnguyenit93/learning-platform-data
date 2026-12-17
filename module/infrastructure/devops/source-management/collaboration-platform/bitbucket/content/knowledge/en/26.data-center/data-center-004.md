# Choosing Single-Node or Cluster Deployment for Bitbucket Data Center

When deploying Bitbucket Data Center, teams must decide whether to run **one application node** or **multiple application nodes in a cluster**. A single node offers a compact architecture that is easier to operate and can be suitable when downtime is acceptable. A cluster supports **high availability (HA)** and increases throughput under heavy load, but brings a load balancer, shared database, shared home, search server, internode networking, and greater operational complexity.

This decision is not merely choosing a machine count. You must examine the entire system: **Git repositories, pull requests, code reviews, merge checks, build integrations, database, storage, search, networking, backups, and disaster recovery (DR)**. Adding application nodes solves only part of the bottlenecks and failure points; shared services can still bring the entire system down.

This lesson belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. The content applies to **self-managed Bitbucket Data Center** on organization-operated servers or cloud infrastructure. Architecture examples reference Atlassian Data Center **11.0** documentation and single-node **10.5** documentation; always verify hardware requirements, platforms, app compatibility, and instructions for the exact version deployed.

> **Scope:** Here, "single node" means one Bitbucket Data Center application node running unclustered. "Cluster" means multiple coordinating application nodes sharing common backing services. **Bitbucket Mesh is a separate distributed Git storage component** that can be added as needed; it is not another name for an application cluster. HA and DR are also distinct objectives.

**CI/CD note:** Bitbucket Data Center integrates with Bamboo, Jenkins, or other CI servers via Application Links, plugins, and REST APIs. Do not treat `bitbucket-pipelines.yml` or Cloud-hosted Pipelines runners as Data Center requirements; those belong to the Bitbucket Cloud product flow.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **single-node Data Center** and a **multi-node cluster**.
2. Identify the components of each architecture: application node, load balancer, database, shared home, search server, and Mesh.
3. Evaluate requirements based on concurrent users, Git traffic, availability targets, RTO/RPO, and operational capability.
4. Understand the benefits and limits of scaling up one node versus scaling out across multiple nodes.
5. Analyze remaining single points of failure in a cluster, especially load balancer, database, storage, search, and network.
6. Distinguish HA within a site/region from DR when an entire site or data is lost.
7. Understand networking and synchronization requirements among application nodes, including Hazelcast and NTP.
8. Explain shared home, local home, NFS, and the optional role of Bitbucket Mesh.
9. Plan sizing/load testing from real metrics instead of guessing node counts.
10. Estimate infrastructure costs and operational effort, looking beyond license fees alone.
11. Plan a migration from single-node to cluster, testing failover and recovery.
12. Make an evidence-backed architectural decision along with prerequisites before production.

## 2. Concepts to Distinguish

| Term | Meaning | Role in the decision |
| --- | --- | --- |
| **Single-node deployment** | One application node running Bitbucket Data Center, connected to the instance's database. | Compact model, no application-node failover. |
| **Application node** | A machine/VM running the Bitbucket Data Center web application. | Handles UI, Git-over-HTTP/SSH via appropriate network components, REST, and user requests. |
| **Cluster** | Multiple application nodes serving one Bitbucket instance together. | Failover at the application layer and higher concurrent throughput. |
| **Load balancer (LB)** | Distributes traffic to application nodes. | A required component in typical cluster topologies. |
| **External database** | External database read/written by Bitbucket. In a cluster, all application nodes share this database. | Metadata, state, and business data; requires dedicated sizing and HA. |
| **Shared home** | Shared directory for application nodes, typically mounted over NFS. | Stores repository data in traditional NFS architecture, configuration, attachments, and plugins. |
| **Local home** | Dedicated directory on each application node. | Logs, caches, and temporary files; does not replace shared home. |
| **Hazelcast** | Inter-node communication/cache coordination mechanism among application nodes. | Needs stable, low-latency networking and restricted node-only access. |
| **Remote search server** | Dedicated OpenSearch/search service for searching projects, repositories, and code. | Must be sized and designed for HA based on search requirements. |
| **Bitbucket Mesh** | Distributed Git storage system replicating repositories across multiple Mesh nodes. | Can increase Git scalability and reduce shared NFS as a point of failure for repository storage. |
| **HA** | Sustaining service when a component fails within the designed architecture scope. | Uptime and failover objective. |
| **DR** | Recovering after a disaster such as site loss, region loss, or severe data corruption. | Requires backups/replication, runbooks, and a recovery environment. |

**Do not conflate concepts:** having a cluster does not mean every component is HA; having backups does not mean instant failover; having multiple Mesh nodes does not automatically create multiple application nodes.

## 3. Single-Node Model (Single-Node Data Center)

Bitbucket Data Center can run on **a single application node**, similar to earlier Bitbucket Server installations but using a Data Center license. Atlassian notes this model fits when an organization **does not yet need cluster benefits such as high availability and performance at scale**.

### Architecture Diagram

```mermaid
flowchart TD
    U["Developer / Git client / REST client"] --> LB["DNS / reverse proxy / firewall per architecture"]
    LB --> A["One Bitbucket Data Center application node"]
    A --> DB[("Database")]
    A --> H[("Local home / repository data")]
    A --> S["Search component per version configuration"]
    A --> CI["External CI / build integration"]
```

The diagram illustrates logical connections. In a non-clustered deployment, exact topology for database, search, and storage depends on the supported version and configuration; do not substitute this diagram for the **Supported platforms** page.

### Characteristics

- One application node handles user and Git requests.
- The instance database and data are configured per single-node guidance.
- No second application node exists to take over traffic if the primary node fails.
- Can scale up by increasing CPU, RAM, storage speed, and improving the database within supported limits.
- Backups, monitoring, patching, restores, and maintenance are more centralized due to fewer components.
- If the application node host or OS goes down, users generally lose access until the node is restored or moved to another host per runbook.

### When Single-Node Makes Sense

- Development, test, staging, or proof-of-concept environments.
- Small teams, low traffic, and acceptable maintenance windows.
- Organizations wanting Data Center license features without yet needing cluster-specific benefits.
- Still need Data Center-only features such as SAML SSO, Smart Mirroring, or rate limiting per license/version.
- Infrastructure and operations teams are not yet ready to manage LBs, shared storage, database HA, and cluster networking.
- Tested backups/restores exist, and a longer RTO compared to HA is acceptable.

### What Single-Node Does Not Provide

- No automatic application-node failover.
- No load distribution across multiple application nodes.
- Application node maintenance or upgrades typically affect all users.
- A larger single node remains **a single point of failure**.
- A reverse proxy or backup does not turn an application into a cluster.

## 4. Multi-Node Application Cluster Model

A Bitbucket Data Center cluster consists of **multiple application nodes running the same Bitbucket version**, a load balancer, a shared database, shared home, and a search service. All nodes can process requests; users are typically kept on the same node via session affinity until their session ends or the node is removed from the cluster.

### Reference Architecture Diagram

```mermaid
flowchart TB
    U["Developers / Git clients / REST clients"] --> LB["Load balancer<br/>HTTP + TCP / SSH<br/>session affinity"]
    LB --> N1["Application node 1"]
    LB --> N2["Application node 2"]
    LB --> N3["Application node 3"]
    N1 <-->|"Cluster communication / Hazelcast"| N2
    N2 <-->|"Cluster communication / Hazelcast"| N3
    N1 <-->|"Cluster communication / Hazelcast"| N3
    N1 --> DB[("Shared external database")]
    N2 --> DB
    N3 --> DB
    N1 --> SH[("Shared home / NFS")]
    N2 --> SH
    N3 --> SH
    N1 --> OS["Remote OpenSearch"]
    N2 --> OS
    N3 --> OS
    CI["External CI / webhooks"] --> LB
```

### Core Components

1. **Application nodes:** run the same Bitbucket Data Center version with equivalent specs and synchronized clocks.
2. **Load balancer:** routes HTTP(S) and SSH traffic to healthy nodes; supports sticky sessions.
3. **External database:** all nodes share a supported database.
4. **Shared home:** mounted at the same shared path on all nodes; stores repository data in traditional architecture, configuration, and shared data.
5. **Remote search:** one remote connection from the Bitbucket cluster to the search server; the search server can be standalone or clustered behind a load balancer.
6. **Cluster network:** nodes communicate over low-latency LAN; default Hazelcast port is **5701**, requiring firewall/network segmentation.
7. **Monitoring:** health checks allow the load balancer to detect running, starting, stopping, or failed nodes.

### What Does a Cluster Provide?

- When an application node fails, the load balancer can remove it and remaining nodes keep serving traffic.
- Concurrent request capacity can grow by adding application nodes.
- Rolling upgrades are possible for **bug-fix updates within the same feature release** using Atlassian-supported procedures, reducing or avoiding downtime under suitable conditions.
- Node counts can scale based on load metrics and capacity planning.
- Nodes and apps stay synchronized through cluster mechanisms; users never select nodes manually.

A cluster does not guarantee uninterrupted service in every scenario. Losing the database, shared storage, load balancer, search service, or internode network can still degrade or halt the service.

## 5. Comparing Single-Node and Cluster

| Criterion | Single-node | Cluster |
| --- | --- | --- |
| **Application nodes** | One node | Multiple active nodes concurrently |
| **HA at application layer** | No node failover | Can keep serving when one node fails |
| **Concurrency capacity** | Bounded by one node | Scalable by adding nodes |
| **Architecture** | Fewer components | LB, cluster network, shared DB, shared home, search |
| **Database** | Instance database | Database shared across all nodes |
| **Storage** | Home/storage per single-node topology | Shared home or Git storage architecture with Mesh |
| **Application maintenance** | Usually affects entire site | Rolling upgrades possible for supported cases |
| **Single points of failure** | Application node is a SPOF; DB/storage must also be considered | Reduces application SPOF; shared services still require HA design |
| **Operational complexity** | Lower | Significantly higher |
| **Infrastructure cost** | Fewer machines/services | Additional LB, nodes, DB/storage/search HA, network, and monitoring |
| **DR** | Backup/restore or separate standby | Still requires DR plan; cluster does not replace an offsite copy |
| **Use case** | Small teams, low load, acceptable downtime | Critical service, heavy load, uptime and scaling requirements |

### How to Read the Table

- If the biggest risk is **one application node failing**, a cluster addresses it at the application layer.
- If the biggest risk is **losing the entire site or database**, adding application nodes alone is insufficient.
- If the issue is **slow Git clone/fetch/push due to repository storage**, measure NFS/Git I/O and evaluate Mesh or storage before only adding application nodes.
- If the system is small and downtime is acceptable, a cluster adds cost and configuration surface without proportional benefit.

## 6. Choosing by Business Need and Criticality

### 6.1. Availability

Ask:

- How long can teams go without Bitbucket if an application node fails?
- Must pull requests, code reviews, merges, and Git operations remain available continuously?
- Can maintenance be scheduled after hours?
- Are there internal SLAs or contractual uptime commitments?
- When a node fails, who receives alerts and how quickly can they respond?

If a few hours of downtime are acceptable and a reliable restore runbook exists, single-node may fit. If losing repository access halts releases or blocks multiple teams, evaluate a cluster plus HA for dependencies.

### 6.2. Load and Throughput

Do not count only licensed user accounts. Measure:

- **Concurrent** users browsing UI, PRs, diffs, and code.
- Concurrent Git clones/fetches/pushes, repository sizes, and packfiles.
- Open PR counts, review activity, merge checks, and REST API requests.
- Webhook frequency, external CI build status updates, and automation.
- Search/indexing workload.
- Git repository sizes, refs/object counts, and data growth rate.
- CPU, RAM, JVM garbage collection, disk latency, and database connections.

If a node still has spare CPU/RAM while NFS or the database is already slow, adding application nodes can increase pressure on shared dependencies. Identify the bottleneck before scaling out.

### 6.3. Recovery Objectives

| Objective | Question | Architectural implication |
| --- | --- | --- |
| **RTO** | After a failure, how soon must Bitbucket be usable again? | Fast node failover vs. slower backup restore? |
| **RPO** | What is the maximum acceptable data loss? | Snapshots, replication, backups, and transaction recovery. |
| **Maintenance window** | Is service downtime allowed for upgrades? | Single-node usually requires downtime; clusters allow rolling upgrades where supported. |
| **Site failure** | What if the entire data center/region is lost? | DR site, cross-region backups, replication, and runbooks. |

**HA and DR do not replace each other.** A cluster protects against certain component failures within the same deployment; DR handles total loss of the deployment or site.

## 7. When Should You Choose Single-Node?

Single-node fits when most of the following hold:

- No mandatory HA requirement yet.
- Concurrent users and Git workload fit comfortably within one machine's capacity.
- Maintenance downtime and restore times are acceptable to the business.
- Operations staff can manage backups, restores, monitoring, and patching for one instance.
- Infrastructure for clustered DB/storage/networking is not yet ready.
- Scaling up is viable before needing to scale out.
- Cluster cost/complexity exceeds expected uptime and capacity gains.

### Example

An internal development group of a few dozen engineers, primarily using Git and PRs during business hours. The organization can schedule weekend maintenance, takes daily backups, and has rehearsed restores. If load testing proves one node handles peak load comfortably, single-node can be a sensible starting point.

"A few dozen engineers" is merely an illustrative scenario, **not an official user limit published by Atlassian**. Decisions must rest on actual load profiles.

### What a Single-Node Setup Still Needs

- Dedicated machine/VM meeting Supported platforms for the exact version.
- CPU/RAM/storage sized for Git operations and user concurrency.
- Supported database with backups, monitoring, and recovery plans.
- Disk space for repositories, attachments, logs, and growth.
- Off-host backups and restore testing.
- Reverse proxy/firewall/TLS per security architecture.
- Monitoring for application, JVM, OS, database, and storage.
- Upgrade, rollback, and downtime notification procedures.

Single-node without clustering does not mean skipping backups, DB HA, or monitoring if the business requires them. It simply means the **application layer** lacks node failover.

## 8. When Should You Choose a Cluster?

A cluster fits when one or more of these major conditions apply:

- Bitbucket is mission-critical; an application node failure must not cut off team access.
- Concurrent load or Git activity exceeds reasonable single-node scale-up limits.
- Multiple product teams, PRs, and automation operate continuously.
- Request distribution and horizontal capacity scaling are needed.
- Low-downtime application maintenance via supported rolling upgrades is needed.
- The organization has capable teams for DB, storage, networking, load balancing, and monitoring.
- Budget and processes exist to test failover, backup, restore, and DR.

### Example

An enterprise with multiple product teams, hundreds or thousands of licensed users, heavy automation, and high Git traffic. Bitbucket serves reviews and releases across time zones; an application node outage disrupts many groups. A cluster may fit, provided the database, storage, load balancer, and search are also engineered so HA is meaningful.

User counts in examples merely illustrate scale; never use them as rigid official thresholds mandating a cluster.

## 9. Components That Determine Cluster Availability

### 9.1. Application Nodes

- All nodes must run **the identical Bitbucket Data Center version**.
- Each node is a dedicated physical machine or VM for Bitbucket.
- Specs (CPU/RAM) should match for predictable performance.
- Clocks must be synchronized via NTP with matching timezones.
- Internode networking must offer high bandwidth and low latency.
- Only authorized cluster nodes may access the default Hazelcast port **5701**; enforce via firewall/network segmentation.
- Logs, caches, and temporary files reside in each node's local home; never share local home across nodes.

Do not expose the Hazelcast port to the Internet or general user networks. Cluster membership and cache communication must be protected inside a trusted network.

### 9.2. Load Balancer

A load balancer is not bundled inside Bitbucket Data Center; the organization chooses and operates a suitable solution.

Requirements described by Atlassian:

- Supports **HTTP mode** for web traffic.
- Supports **TCP mode** for SSH traffic.
- Supports **session affinity/sticky sessions**.
- Connects to application nodes over fast, low-latency LAN.
- Health checks remove unhealthy nodes from the backend pool.
- TLS termination and proxy configuration align with security architecture.

The load balancer itself is a SPOF if run as a single instance. If HA is the goal, deploy the LB in vendor-supported HA pairs, monitor health, and test VIP/DNS failover.

### 9.3. External Shared Database

In a cluster, all application nodes read/write the same supported database. Never use internal HSQL/H2 databases for a production Data Center cluster.

Evaluate:

- Whether the database version is in Supported platforms for the Bitbucket version.
- CPU, RAM, IOPS, storage growth, and connection limits.
- Aggregate connection pools across **all application nodes**, not just one node.
- Backup/restore, transaction logs, and replication.
- Database HA/failover on a platform supported by Atlassian.
- Network latency from every application node to the database.

If the database is a single machine, it can still take down the entire cluster. An application cluster does not automatically give the database HA.

### 9.4. Shared Home and Storage

Traditional cluster architecture requires a **high-performance shared file system** such as SAN/NAS/file server mounted at the identical path across all application nodes.

In the traditional NFS model:

- Shared home stores repository data, attachments, avatars, configuration, and plugins per version structure.
- Each node's local home holds logs, caches, and temporary files.
- All nodes view shared home via the exact same mount point.
- Storage must offer strong I/O, stable networking, and capacity planning.
- Backups and HA are needed for storage; a single NFS/file server can be a SPOF.

Atlassian specifies **NFSv3** as a supported option for traditional shared home. If **all Git repositories have been migrated to Bitbucket Mesh**, installation docs allow considering NFSv4 for shared home; verify exact version and conditions in Supported platforms.

### 9.5. Remote Search Server

Bitbucket Data Center uses a remote search server for project, repository, and code search. Per Atlassian architecture, the Bitbucket cluster maintains **a single remote connection** to the search service; the search server can be standalone or clustered behind a load balancer.

If the search server has only one instance, search may be disrupted when that instance fails. Atlassian notes **core Bitbucket can continue operating normally**; search is what degrades. Indexes are built from database and repository content and can be rebuilt, though on large datasets rebuilding leaves search results incomplete for a period. Determine whether search falls under business SLAs and design search clustering/monitoring accordingly.

### 9.6. Cluster Communication and Hazelcast

Hazelcast synchronizes state/caches across application nodes. You must:

- Ensure nodes communicate over configured network paths and ports.
- Restrict cluster port access to valid nodes only.
- Keep clocks synchronized.
- Avoid spanning nodes across high-latency links such as transcontinental clusters.
- Monitor node discovery, membership, connection errors, and cache invalidation.

If internode networking is unstable, the cluster can experience coordination failures even while individual machines remain up. Networking is not a minor detail; it is an integral part of cluster architecture.

## 10. Bitbucket Mesh: Option for Git Storage and Scale

**Bitbucket Mesh** is a distributed Git storage system built to increase performance, scalability, and resilience for repository storage. Mesh brings Git processing closer to local disk and replicates repositories across multiple Mesh nodes.

### When to Consider Mesh?

- Git repository storage on NFS becomes a bottleneck.
- Clone/fetch/push and Git operations with heavy small-file I/O suffer from NFS latency.
- Horizontal scaling of Git storage/processing capacity is needed.
- You want to eliminate shared NFS as a single point of failure for repository data.
- Operational readiness exists for Mesh nodes, storage, networking, and replication.

### How Does Mesh Differ from an Application Cluster?

| Aspect | Application cluster | Bitbucket Mesh |
| --- | --- | --- |
| What runs? | Bitbucket web/application nodes. | Git repository storage/processing service. |
| Goal | HA and scaling for Bitbucket application requests. | HA, scaling, and performance for Git repository storage. |
| Primary state | Application sessions, app processing, and shared service connections. | Repository replicas and Git operations. |
| Interchangeable? | No. | No. |
| Usable independently? | An application cluster does not require Mesh in every case. | Mesh can be used with a single Bitbucket application node given a Data Center license and supported configuration. |

### Mesh Node Count

Atlassian describes deploying Mesh with **a minimum of three Mesh nodes** to satisfy replication factor/quorum, tolerating one Mesh node loss while maintaining write quorum per design. Do not apply this number to application nodes: this is a Mesh-specific requirement.

### What Needs Preparation

- Each Mesh node has its own home/storage; never share one Mesh home.
- Synchronize clocks and ensure high-speed, low-latency networking among Mesh nodes and application nodes.
- Size CPU/RAM/disk for repository count, Git workload, and page cache capacity.
- Monitor replication, health, and repository migration status.
- Plan repository migration from shared home to Mesh per Atlassian guidance.
- Back up and rehearse restoring both Git data and related configuration.

Mesh does not replace the database, load balancer, application cluster, or backups. It addresses one slice of the problem: **Git repository storage**.

## 11. HA and DR: Avoiding Confused Goals

| Failure scenario | Single-node | Multi-app-node cluster only | Cluster with dependency HA and DR |
| --- | --- | --- | --- |
| One application node fails | Entire app down until recovered | LB shifts traffic to remaining nodes | LB removes node; remaining nodes keep serving |
| Load balancer fails | If dedicated LB, config-dependent | May still be a SPOF | LB pair/managed HA can fail over |
| Database fails | Service impacted | All app nodes impacted together | DB HA fails over per design |
| Shared storage fails | Repositories/data unreachable | Shared home may be a SPOF | Redundant storage or Mesh for Git data; remaining shared data still needs HA |
| Search server fails | Search impacted | Search may still be a SPOF | Search cluster/service HA per requirements |
| Loss of entire data center/region | Needs DR site/restore | Same-site cluster may also be lost | DR deployment and offsite data copies |
| Accidental data deletion | Needs backup/restore | Cluster may replicate deletion state | Immutable backups/point-in-time recovery per plan |

### An Example of Incomplete HA

An organization deploys three application nodes, but:

- Only one load balancer.
- Only one database instance.
- Only one NFS server.
- Only one search server.

If the NFS server fails, repository data becomes unreachable across all three application nodes. Therefore, application node count alone is not enough to claim "complete system HA."

### What Does DR Require?

- Backups of Git repositories and shared data.
- Database backups/transaction recovery aligned with RPO targets.
- Copies of configuration, keys/certificates, app compatibility records, and secret references.
- A DR environment or infrastructure provisioning workflow.
- Runbooks for DNS, load balancer, storage, database, and search failover.
- Periodic restore testing and measuring actual RTO.

## 12. Sizing and Load Measurement Before Deciding

Do not choose a cluster solely because licensed user counts are high. Measure **actual workload** and locate bottlenecks.

### Metrics to Collect

| Category | Metrics |
| --- | --- |
| **Users** | Active users, concurrent sessions, peak hours, geography. |
| **Git** | Clones/fetches/pushes per minute, repo sizes, pack generation, LFS usage if any. |
| **PR/review** | Open PR count, diff sizes, comments, approvals, merge frequency. |
| **API/integrations** | REST request rate, webhook volume, external CI build status updates. |
| **Application** | CPU, memory, JVM heap, garbage collection pauses, thread pools, response latency. |
| **Database** | CPU, memory, IOPS, query latency, connections, locks, and replication lag. |
| **Storage** | NFS latency/throughput, IOPS, disk capacity, inode usage, shared-home growth. |
| **Search** | Indexing lag, query latency, heap, shard/cluster health. |
| **Network** | Application-to-DB latency, app-to-shared-home throughput, Hazelcast traffic, and packet loss. |

### Scale-Up or Scale-Out First?

- If CPU/RAM on one node is constrained while storage/database are healthy, scaling up can be a first step.
- If a single node approaches sensible limits and request concurrency keeps rising, evaluate a cluster.
- If NFS latency is high, address storage or evaluate Mesh before adding application nodes.
- If DB connections/locks/queries are the bottleneck, tune the DB and connection capacity.
- If code search is slow, examine the search server/indexing rather than just adding app nodes.

### Load Tests Must Reflect Real Workload

Build test scenarios including:

1. Multiple concurrent Git clones/fetches/pushes on repositories of representative size.
2. Users opening PRs, reading diffs, reviewing, and commenting.
3. REST clients and webhooks generating background load.
4. Indexing/search tasks running under normal load.
5. Removing one node from the LB during testing to observe failover.
6. Measuring latency, error rates, and recovery time before/after adding nodes.

Never run a test consisting only of repeated HTTP GETs and conclude the Git service has adequate capacity.

## 13. Cost and Licensing

Atlassian licenses Data Center by **user tier in the cluster**, not by number of application nodes. Adding application nodes does not automatically increase the user tier just for adding machines; however, **this does not make clustering free**.

### Costs to Account For

- Application node compute, OS, storage, and networking.
- Load balancer and HA pair.
- Database service, replicas/standby, and backups.
- Shared home/NFS or Mesh nodes and disks.
- Remote search/OpenSearch and HA if needed.
- Monitoring, logging, secrets management, and security controls.
- Backup storage, DR environment, and drills.
- Operational skills, on-call rotation, patching, and capacity planning.
- Marketplace apps with separate licensing/compatibility.

### Single-Node Can Still Be Data Center

A single-node deployment can still run under a **Data Center license** and use Data Center-only features enabled by that license, without cluster HA/scale benefits. Do not confuse "single node" with "Cloud" or assume multiple nodes are required to be called Data Center.

Before purchasing or making long-term investments, verify **entitlements, supported versions, product lifecycle, and current commercial policies** with Atlassian. Terms and pricing can change over time.

## 14. Decision Matrix

Score each criterion from 1 to 5, where 1 is low and 5 is very high. This is an internal discussion tool, not an official Atlassian sizing formula.

| Criterion | Low score typically suggests | High score typically suggests |
| --- | --- | --- |
| Criticality of Bitbucket | Single-node may suffice | Consider cluster and HA dependencies |
| Downtime tolerance | Single-node may fit | Cluster/HA worth evaluating |
| Git concurrency | Scale up first | Measure and evaluate scale-out/Mesh |
| User/traffic growth | Predictable, modest load | Needs expandable capacity |
| Operational capability | Single-node is easier to manage | Requires DB/storage/network/on-call teams |
| Infrastructure budget | Fewer components | Sufficient for LB, DB, storage, search, and DR |
| RPO/RTO | Backup restore viable | Needs explicit HA/replication and DR |
| Maintenance requirements | Maintenance windows available | Rolling upgrades/failover valuable |

### Decision Rules

- If **downtime is acceptable**, load is modest, and restores are tested, single-node may be appropriate.
- If **application uptime** is a hard requirement, evaluate an application cluster.
- If HA covers the entire system, design LB, database, storage, search, and network accordingly.
- If Git storage is the bottleneck, evaluate Mesh.
- If regional outage recovery is needed, add DR; do not just add nodes in the same site.

Do not decide purely on a raw sum of scores. A single mandatory constraint like a 15-minute RTO can outweigh many low-scoring factors.

## 15. Roadmap to Migrate from Single-Node to Cluster

Atlassian recommends testing the cluster procedure in a **staging environment** before migrating production. Adding nodes requires preparing infrastructure and testing synchronization, not just installing Bitbucket on a second server.

### Phase 1 — Current State Assessment

- Record version, build number, license, and supported platforms.
- Measure peak load, Git operations, PR/review traffic, CPU/RAM, DB, and storage.
- Verify Marketplace apps have Data Center-compatible builds.
- Inventory repository data, attachments, plugins, config, and external integrations.
- Define RTO/RPO and maintenance windows.

### Phase 2 — Infrastructure Preparation

- Provision dedicated application nodes on matching version/OS/Java per Supported platforms.
- Provision a shared external database with capacity and backup/HA.
- Prepare shared home with suitable I/O performance, mounted at the identical path.
- Prepare remote search server and configure connectivity.
- Provision a load balancer supporting HTTP, TCP/SSH, and sticky sessions.
- Configure firewalls allowing only cluster nodes over Hazelcast and required ports.
- Synchronize NTP/timezones.

### Phase 3 — Configuration and Staging

- Follow the cluster installation guide for the exact version.
- Verify every node sees the identical shared home.
- Verify database connections, search connectivity, and cluster membership.
- Verify load balancer routing and session affinity.
- Test Git HTTPS/SSH, UI, REST, PRs, code reviews, and webhooks.
- Test failover by removing one application node from the LB.
- Inspect logs and health checks.

### Phase 4 — Cutover

- Freeze changes or execute the planned data sync workflow.
- Back up and verify single-node state prior to cutover.
- Switch DNS/LB within the change window.
- Monitor error rates, latency, Git traffic, DB, NFS, search, and node health.
- Have a clear rollback plan covering the old endpoint and any post-cutover data.

### Phase 5 — Stabilization and Optimization

- Compare before/after performance.
- Tune node counts against real load, avoiding over-provisioning.
- Set alerts for node down, database latency, storage I/O, search health, and cluster communication.
- Rehearse node failures and restores.
- If Git storage is a bottleneck, evaluate Mesh as a separate architectural change.

## 16. Operating a Cluster: Scaling, Failover, and Upgrades

### Adding/Removing Application Nodes

- Add nodes following Atlassian guidance and capacity plans.
- Use matching specs, identical version, and synchronized clocks.
- Add nodes to the LB only after health checks pass.
- Verify cluster membership, logs, and load distribution.
- When removing a node, drain traffic and allow in-flight requests to finish per LB settings.
- Monitor remaining capacity after losing a node.

If a cluster only barely meets capacity with all nodes active, losing one node can overload the others. Size for **N+1 capacity** or equivalent fault-tolerance targets.

### Rolling Upgrades

Clusters support rolling upgrades within Atlassian-permitted boundaries, especially bug-fix updates within the same feature release. Before every upgrade:

1. Read upgrade notes and supported platforms.
2. Verify app compatibility and database requirements.
3. Back up database, shared home, and configuration.
4. Check cluster health and spare capacity.
5. Follow the official rolling upgrade sequence.
6. Verify each node, logs, Git operations, and PRs.
7. Never assume every major/minor upgrade can run with zero downtime.

### Health Monitoring

| Component | Metrics/checks |
| --- | --- |
| Application node | `/status`, CPU, RAM, JVM, GC, thread pools, logs |
| Load balancer | Backend health, active sessions, HTTP/TCP errors |
| Database | Connections, query latency, locks, replication/backups |
| Shared home | NFS latency, IOPS, mount health, capacity |
| Hazelcast | Node membership, port connectivity, discovery |
| Search | Cluster health, indexing lag, query latency |
| Mesh (if used) | Node health, replication, repository availability |
| Network | Packet loss, latency, bandwidth, NTP drift |

In Atlassian documentation, the `/status` endpoint can be used for health checks; status `200` with `{"state":"RUNNING"}` indicates the application is running normally. Configure health checks per exact version and never rely on this endpoint as the sole check for Git, database, and search.

## 17. Incident Scenarios and Triage

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Single-node completely unreachable | Application host/process failure | OS, JVM, disk, logs, database connectivity; recover or restore per runbook. |
| One cluster node fails yet users retain access | LB removed failed node and remaining nodes serve | Inspect node logs, LB health, remaining capacity. |
| Entire cluster stops serving despite running app processes | Shared DB, shared home, LB, or network failure | Check shared dependencies before restarting every node. |
| Git clone/fetch slow while UI responds | NFS/storage or Git processing bottleneck | Measure storage latency, repository size, Mesh suitability. |
| PR/code search slow while Git works | Search server/indexing | Search health, indexing lag, heap, network. |
| Nodes repeatedly leave/rejoin cluster | Hazelcast network, clock drift, firewall, or resource pressure | Node membership, NTP, port 5701, packet loss, and logs. |
| Added nodes without throughput gain | DB/NFS/search bottleneck or uneven LB distribution | Profile full stack, check sticky sessions and backend pool. |
| One node receives disproportionate requests | Session affinity or LB policy | Check session distribution and connection persistence. |
| Failover completed but latency spikes | Insufficient remaining capacity | Load test at N-1 capacity, add nodes/resources or shed load. |
| Shared home mount lost | Storage/network/NFS | Check mounts on every node; avoid accidentally mounting a local folder. |
| Mesh node down | Replication/quorum/capacity | Mesh health, replicas, write quorum, and repair status. |
| Upgrade breaks Marketplace app | App incompatible with version | Check Data Center compatible app and vendor support. |

### Investigation Sequence

1. Scope the impact: one user, one node, one service, or the entire instance.
2. Record timestamp, request ID, node ID, and symptoms.
3. Check the load balancer and `/status` on each application node.
4. Check database and shared storage.
5. Check Hazelcast/cluster membership and networking.
6. Check search/Mesh if symptoms relate.
7. Review logs before restarting; preserve evidence for root-cause analysis.
8. Execute failover/restore per approved runbook.
9. Verify Git clone/push, PRs, reviews, webhooks, and external CI post-recovery.

Never restart all application nodes simultaneously before understanding the cause. Doing so can destroy log evidence or surge load on shared dependencies.

## 18. Security and App Compatibility Across Models

Both single-node and clustered deployments require the same security layers:

- Run Bitbucket under a dedicated service account.
- Restrict OS permissions and filesystem access.
- TLS for client traffic; secure internal traffic per threat model.
- Firewalls separating user traffic, DB, shared storage, search, and cluster communication.
- Allow only valid nodes to reach Hazelcast.
- Manage secrets, SSH keys, deploy keys, and tokens via secrets management.
- Enforce repository permissions, branch restrictions, merge checks, and PR approvals.
- Audit admin actions, app installations, and configuration changes.
- Encrypt backups and control read permissions and retention.
- Marketplace apps must have **Data Center compatible** builds for the running version.

In a cluster, the network surface is larger: additional nodes and internal services require protection. Never expose DB, NFS, OpenSearch, or Hazelcast directly to the Internet just to simplify connectivity.

## 19. Three Architecture Selection Scenarios

### Scenario A — Internal Team, Downtime Acceptable

- Low load, modest Git operations.
- Maintenance can occur after hours.
- Daily backups and restore tests exist.
- No operations team for database/storage clustering yet.

**Discussion recommendation:** Start with single-node Data Center, measure load, and set transition thresholds. Scale up only within supported limits; plan a cluster if uptime or load requirements change.

### Scenario B — Multiple Development Teams, Bitbucket Is Mission-Critical

- Continuous PR/review and Git traffic.
- An application node outage stops multiple teams.
- Operations staff and budget exist for LB, DB, shared storage, and search.
- Application-layer failover is required.

**Discussion recommendation:** Multi-node application cluster, HA LB, database HA, and storage HA; test node failures, N-1 capacity, and backup/DR.

### Scenario C — Cluster Exists Yet Git Traffic Is the Bottleneck

- UI/PRs are responsive while clones/fetches/pushes are slow.
- High NFS latency or random I/O.
- Adding application nodes does not improve throughput.

**Discussion recommendation:** Measure the Git storage path, evaluate Bitbucket Mesh, storage/networking, and repository distribution. Mesh is a separate storage change; it does not replace an application cluster or DB HA.

## 20. Practical Exercises

**Hypothetical context:** Company `acme-dev` has large repositories, 4 product teams, roughly 300 licensed users, and heavy automation. Daily review and release cycles run; the ops team knows Linux/DBs but has never operated a Bitbucket cluster.

### Part A — Choose a Model

Requirements:

- Internal availability target: 99.9%.
- RTO when an application node fails: 15 minutes.
- RPO for Git changes: 15 minutes.
- Git clones/fetches spike during peak hours.
- Load balancer and external database HA can be provisioned.
- Current shared storage has high latency.

Answer:

1. Can single-node meet application failover in 15 minutes without restoring?
2. Which parts of the requirement does an application cluster solve?
3. Which SPOFs remain if you only add three application nodes?
4. Under what conditions should Mesh be evaluated?
5. Which tests must pass before production?

### Part B — Classify SPOFs

Given topology:

```text
Load balancer: 1 instance
Application nodes: 3
Database: 1 primary, no standby
Shared NFS: 1 server
Search server: 1 instance
Mesh: not used
```

List remaining SPOF components and propose risk mitigations in priority order. Specify which changes need HA/replication, which only need backup/restore, and what verifications must run.

### Part C — Sizing by Bottleneck

A load test produces hypothetical results:

| Metric | Observation |
| --- | --- |
| Application CPU | Average 45%, peak 80% |
| JVM heap | Peak 75%, GC pauses rise under high load |
| Database query latency | Normal |
| NFS metadata latency | Spikes sharply during peak hours |
| Search latency | Stable |
| Git clone/fetch | Slow, especially repositories with many small objects |

Choose the priority action: add application nodes, increase CPU/RAM, improve NFS, or evaluate Mesh. Justify using the numbers and propose post-change verification tests.

### Part D — Cutover Design

Plan a migration from single-node to cluster covering:

- Backups and rollback point.
- Supported platforms and app compatibility.
- Database/shared home/search/LB.
- Node configuration, NTP, and Hazelcast.
- Git HTTPS/SSH, PR, review, webhook, and external CI tests.
- Single-node failover and N-1 capacity.
- Monitoring, RTO/RPO, and cutover approval.

### Part E — Self-Check Questions

1. Is single-node Data Center Cloud?
2. If an application node fails in single-node, does another node take traffic?
3. How many types of shared dependencies does a cluster have?
4. Why can three application nodes still go down simultaneously?
5. Which traffic modes must the load balancer support?
6. How does shared home differ from local home?
7. What is the documented default Hazelcast port?
8. Why must clocks be synchronized?
9. Must the search server always be clustered?
10. Which bottleneck does Bitbucket Mesh address?
11. Minimum how many Mesh nodes are guided for replication/quorum?
12. Does a cluster replace a DR site?
13. Is Data Center licensed per node or by user tier?
14. Why load test with one application node removed from the LB?
15. When should single-node be chosen?

**Hints:** (1) no, still a Data Center license; (2) no; (3) DB/shared home/search, plus LB depending on architecture; (4) shared dependencies can be SPOFs; (5) HTTP and TCP/SSH; (6) shared home holds shared data, local home holds logs/cache/temp; (7) 5701; (8) cluster communication and state can fail on clock drift; (9) no, can be standalone but evaluate SPOF; (10) Git storage/processing; (11) 3 Mesh nodes per replication/quorum; (12) no; (13) user count; (14) to verify N-1 capacity; (15) when load is modest and downtime is acceptable.

## 21. Pre-Production Decision Checklist

- [ ] Distinguished single-node, application cluster, and Bitbucket Mesh.
- [ ] Defined SLA, RTO, RPO, and maintenance windows.
- [ ] Measured concurrent users, Git operations, PR/review, and REST/webhook traffic.
- [ ] Checked Supported platforms for the exact version.
- [ ] Identified whether bottlenecks are application, database, storage, search, or network.
- [ ] If single-node, downtime and restore times are accepted by the business.
- [ ] If clustered, application nodes run identical versions with equivalent specs.
- [ ] Load balancer supports HTTP, TCP/SSH, and sticky sessions.
- [ ] Database uses a supported type/version sized for total connections.
- [ ] Shared home has a consistent mount point, storage performance, and suitable HA.
- [ ] Search server has monitoring and HA as required.
- [ ] Hazelcast/network allows only valid cluster nodes.
- [ ] NTP and timezones are synchronized.
- [ ] Mesh is evaluated when Git storage is the bottleneck, not as a substitute for an application cluster.
- [ ] Database, LB, storage, and search SPOFs are identified and mitigated per SLA.
- [ ] Backups, restore tests, and DR runbooks exist.
- [ ] Marketplace apps are compatible with the Data Center version.
- [ ] External CI, webhooks, SSH/HTTPS Git, and build status integrations are tested.
- [ ] Load tested under both normal and N-1 states.
- [ ] Owner, on-call, monitoring, and upgrade/rollback procedures exist.
- [ ] Architecture, infrastructure cost, and growth plan are approved.

## 22. Atlassian Reference Documentation

1. [Install Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): single-node or cluster installation guide, components, and prerequisites.
2. [Running Bitbucket Data Center on a single node](https://confluence.atlassian.com/bitbucketserver/running-bitbucket-data-center-on-a-single-node-996641203.html): benefits and limits of non-clustered Data Center.
3. [Clustering with Bitbucket — 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html): HA, failover, capacity, architecture, licensing, shared home, Hazelcast, DB, storage, and search.
4. [Bitbucket Data Center requirements — 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html): requirements for application nodes, LB, external database, shared file system, and network.
5. [Set up a Bitbucket Data Center cluster — 11.0](https://confluence.atlassian.com/bitbucketserver/set-up-a-bitbucket-data-center-cluster-996641208.html): cluster setup procedure and staging recommendations.
6. [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html): distributed Git storage, replication, performance, and resilience.
7. [Set up and configure Mesh nodes](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1128304356.html): prerequisites and Mesh deployment.
8. [Bitbucket Mesh whitepaper](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-whitepaper-1822591866.html): Mesh architecture and replication/quorum foundations.
9. [Supported platforms — 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): supported hardware, OS, Java, databases, and components.
10. [Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html): backups, replication, and recovery upon site loss.
11. [Adding and removing Data Center nodes](https://confluence.atlassian.com/bitbucketserver/adding-and-removing-data-center-nodes-776640178.html): scaling the cluster and node management.
12. [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html): reference sizing and workload profiles.
13. [Integrate your CI/CD pipeline — Data Center](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html): integrating Bitbucket Data Center with Bamboo, Jenkins, and other CI servers.

## Summary

Choose **single-node** when load fits comfortably on one machine, downtime is acceptable, and the organization has reliable backup/restore. Choose **cluster** when HA at the application layer, higher concurrent capacity, or lower-downtime maintenance is required; however, invest correspondingly in load balancing, a shared database, shared home, search, networking, and operations. When Git storage is the bottleneck, evaluate **Bitbucket Mesh** as a separate layer. Finally, distinguish HA from DR: multiple application nodes do not automatically protect against database, storage, or total data center loss. Sound decisions rest on **SLAs, load metrics, single points of failure, operational capability, cost, and failover/restore drill results**.