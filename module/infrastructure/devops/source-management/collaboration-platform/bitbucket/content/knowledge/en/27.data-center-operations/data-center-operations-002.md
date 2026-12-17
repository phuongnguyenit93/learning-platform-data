# Designing High-Availability Clusters and Checking Shared Dependencies

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **High Availability (HA)**, failover, and **Disaster Recovery (DR)**; define RTO, RPO, and the failure scope to protect against.
2. Diagram a Bitbucket Data Center architecture comprising application nodes, load balancer, database, shared home, search server, and optional Bitbucket Mesh.
3. Distinguish **local home**, **shared home**, and **Mesh node home**; understand where each type of data is stored and which components are shared dependencies.
4. Design an Active/Active application cluster, load balancing, sticky sessions, health checks, network segmentation, time synchronization, and version control.
5. Verify HA for the database, NFS/shared storage, OpenSearch, DNS/TLS, LDAP/SSO, and integrated services.
6. Evaluate Bitbucket Mesh as a distributed, replicated Git storage layer; understand replication factor, minimum node count, and multi-availability-zone conditions.
7. Establish monitoring, alerting, backup/restore, and failover drills aligned with RTO/RPO targets.
8. Build a failure testing matrix, operational runbooks, and post-incident service reopening criteria.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. Bitbucket Data Center serves Git collaboration across multiple development teams. When users clone, fetch, push, open pull requests, or review code, the system accesses multiple components: application nodes, database, repository storage, search service, internal network, and authentication systems. Adding application nodes alone is insufficient for HA if the database or shared storage remains a single point of failure.

> **Version scope:** Examples and component names in this lesson reference Bitbucket Data Center **11.0** documentation, released by Atlassian on December 8, 2026. Some older versions use the name Elasticsearch instead of OpenSearch, or have different platform limits. Before deploying, always cross-check Supported Platforms, upgrade notes, and documentation for your exact running version.

## 1. HA, Failover, and DR Are Related but Distinct Concepts

### 1.1. High Availability

**High Availability (HA)** is a design that reduces downtime when a component or node fails while the system overall remains operational. For example:

- An application node stops; the load balancer routes requests to another node.
- A Mesh node loses connectivity; repositories still have replicas on remaining nodes.
- The primary database fails; the database HA configuration fails over to a synchronized standby/replica.
- A search node stops; the search cluster or load balancer continues serving queries.

HA typically aims for **automatic recovery or minimal manual intervention**, though the level of automation depends on each component. HA does not mean every operation always succeeds during failover; some in-flight requests may need to retry.

### 1.2. Failover

**Failover** is the action of shifting workload from a failing component to a redundant component. Failover can occur:

- Within the same data center: shifting requests to another application node.
- Across Mesh nodes: serving repositories from another replica.
- Within a database cluster: promoting a standby according to the database vendor's mechanism.
- To a DR site: switching endpoints/DNS/load balancers so users access the standby system.

Failover is safe only when the redundant component holds appropriate data and configuration. A new endpoint with lagging database or repository data is not a complete failover.

### 1.3. Disaster Recovery

**Disaster Recovery (DR)** is the plan to restore service at an alternate location or environment when the primary site can no longer continue operating, such as total data center loss, widespread power failure, storage corruption, or regional network outage.

A cluster of multiple application nodes in the same data center provides node fault tolerance, but **does not automatically protect against losing the entire data center**. DR requires data copies in an independent location, site-switchover procedures, and periodic drills.

### 1.4. RTO and RPO

Two objectives must be agreed upon by the business owner and platform team:

| Term | Meaning | Question to Answer |
| --- | --- | --- |
| **RTO — Recovery Time Objective** | Maximum acceptable time to restore service after an incident | How soon must Bitbucket be operational again? |
| **RPO — Recovery Point Objective** | Maximum acceptable data loss, measured as a time interval | How many minutes/hours of the latest changes can be lost at most? |
| **RCO — Recovery Cost Objective** | Acceptable cost for the recovery solution | How much can be invested in standby, replication, and operations? |

Hypothetical internal target example:

```text
RTO = 60 minutes
RPO = 5 minutes
RCO = approved infrastructure and on-call operations budget
```

This is only an example. RTO/RPO cannot be deduced from the number of application nodes; they must be measured across backups, replication lag, database failover, DNS/LB cutover, and post-recovery verification time.

### 1.5. Failure Scope Matrix

| Incident | Can in-site HA handle it? | Might DR be required? |
| --- | --- | --- |
| One application node stops | Yes, if other nodes are healthy and shared dependencies remain operational | Not necessarily |
| Single load balancer stops | Only if an HA LB pair/managed service exists | If the entire ingress layer/site is lost |
| One Mesh node stops | Yes, if repositories have valid replicas on other nodes | If the entire Mesh cluster or site is lost |
| Database primary stops | Yes, if database HA is configured and failover works | If the entire database cluster/site is lost |
| NFS/shared home lost | No, if it remains a single shared dependency | May require storage failover or DR |
| OpenSearch stops | Search is impacted; Git operations may still work depending on configuration | Not necessarily |
| Entire data center lost | No | Yes |

## 2. Bitbucket Data Center Reference Architecture

### 2.1. Core Components

A typical Bitbucket Data Center deployment includes:

- **Load balancer:** receives HTTP/HTTPS and SSH traffic, distributing requests to application nodes.
- **Application nodes:** multiple Bitbucket Data Center instances at the same version concurrently processing requests.
- **Database:** an external database shared by all application nodes.
- **Shared home:** a shared filesystem for cluster configuration and shared data.
- **Remote search server:** an OpenSearch service in the Bitbucket Data Center 11.0 architecture.
- **Bitbucket Mesh (optional):** a distributed, replicated Git storage cluster reducing reliance on NFS for Git repository data.

```mermaid
flowchart TB
    U["Developer / Git client / Browser"] --> LB["Load balancer<br/>HTTPS + SSH"]
    LB --> A1["Bitbucket app node 1"]
    LB --> A2["Bitbucket app node 2"]
    LB --> A3["Bitbucket app node 3"]
    A1 <--> DB[("Shared external database")]
    A2 <--> DB
    A3 <--> DB
    A1 <--> SH["Shared home<br/>config, plugins, attachments,<br/>other shared data"]
    A2 <--> SH
    A3 <--> SH
    A1 <--> S["Remote OpenSearch"]
    A2 <--> S
    A3 <--> S
    A1 <--> M1["Mesh node 1"]
    A2 <--> M2["Mesh node 2"]
    A3 <--> M3["Mesh node 3"]
    M1 <--> M2
    M2 <--> M3
    M1 <--> M3
```

The diagram illustrates a configuration with Mesh. If Mesh is not used yet or not all repositories have been migrated to Mesh, Git repository data may still reside in shared home/NFS. When designing, you must know **which repositories reside on which storage**; never assume enabling Mesh means all data has left shared home.

### 2.2. Active/Active Application Nodes

In a cluster, all application nodes are active and process requests. The load balancer distributes requests to healthy nodes. Bitbucket uses Hazelcast for certain coordination functions and cache invalidation across nodes.

When a node is removed from the cluster:

- New requests are routed to other nodes.
- User sessions may need to be re-established or continued according to affinity mechanisms.
- In-flight requests may fail and clients may need to retry.
- A recovering node must synchronize cluster state and pass health checks before receiving traffic again.

Increasing the number of application nodes increases concurrent request capacity, but does not automatically increase the fault tolerance of the database, NFS, OpenSearch, or Mesh.

### 2.3. Local Home, Shared Home, and Mesh Node Home

The three home directory types serve distinct purposes:

| Location | Scope | Typical Data |
| --- | --- | --- |
| **Local home** | Private to each Bitbucket application node | Logs, caches, temporary files |
| **Shared home** | Shared by all application nodes via the same mount path | Configuration, plugins, attachments, avatars, and shared data; in legacy setups also contains Git repositories |
| **Mesh node home** | Private to each Mesh node, not shared with application nodes or other Mesh nodes | Repository data and Mesh logs/state for that node |

In the traditional NFS model, shared home also stores Git repositories. In the Mesh model, Git repositories are moved to Mesh nodes; shared home is still required for other data. Do not mount the same Mesh node home onto multiple Mesh nodes.

### 2.4. Why Shared Dependencies Determine HA

Suppose there are three application nodes, yet all three depend on:

- A single NFS server.
- A primary database with no standby.
- A single load balancer.
- A single OpenSearch server.

When any one of these single services stops, multiple application nodes still have running processes but cannot fully complete requests. This is a **single point of failure (SPOF)** at the dependency layer.

Therefore, HA design must audit every dependency, including network paths, DNS, TLS certificates, service discovery, authentication, and backups.

## 3. Designing the Application Cluster

### 3.1. Consistency Across Nodes

Application nodes must satisfy these conditions:

- Identical Bitbucket Data Center version.
- Identical OS, Java, and application server versions per supported platforms.
- Equivalent JVM configuration and resources to prevent a slow node from becoming a bottleneck.
- Identical timezone and clocks synchronized via NTP or an equivalent service.
- Access to the same shared home path and required dependencies.
- Ability to communicate with other nodes over the cluster network.

Do not upgrade a single node independently in a production cluster and leave others on an older version, unless executing an Atlassian-supported rolling upgrade procedure.

### 3.2. Sizing and Capacity When Losing One Node

Do not size a cluster solely on average load. You must account for load when one node is removed from the pool:

1. Measure CPU, memory, heap, garbage collection, Git operations, concurrent HTTP requests, and SSH sessions during peak hours.
2. Determine the minimum number of remaining nodes required to handle traffic when one node stops.
3. Reserve headroom for heavy clone/fetch bursts, code indexing, backups, and CI activity.
4. Check database connection pools and NFS/Mesh throughput when traffic shifts to remaining nodes.
5. Test autoscaling or node-addition procedures in a staging environment.

For example, if three application nodes run near 80% CPU each during peak hours, losing one node pushes the remaining two nodes to much higher utilization. The cluster has node-count redundancy, yet may lack sufficient capacity to serve normal load.

### 3.3. Cluster Discovery and Hazelcast

Bitbucket nodes use Hazelcast for cluster coordination. The default Hazelcast port is **5701**. Network rules:

- Allow only approved application nodes to communicate on the Hazelcast port.
- Use firewalls and network segmentation to prevent client/public traffic from reaching the cluster port.
- Do not expose the Hazelcast port through an internet-facing load balancer.
- If using multicast discovery, the network must permit appropriate multicast/UDP traffic; otherwise, configure the node/IP list per documentation.
- Check firewalls, routing, DNS, and packet loss between nodes whenever cluster membership changes abnormally.

Hazelcast is the cluster's internal channel. Do not treat a node's ability to serve web URLs as proof that it has properly joined the cluster.

### 3.4. Time Synchronization and Timezone

Clock skew across nodes can cause issues in cluster coordination, log correlation, token expiry, and certificates.

Checklist:

- Same timezone across all application nodes.
- NTP/chrony/Windows Time or an equivalent synchronization service stably configured.
- Verify clock offset across nodes via monitoring, not just by checking service config.
- Synchronize time across the database, Mesh, OpenSearch, load balancer, and related systems.
- Alert when clock offset exceeds internal thresholds.

### 3.5. Protecting Application Nodes

- Run Bitbucket under a dedicated service account.
- Do not install unrelated workloads on application nodes.
- Manage secrets/certificates using processes with clear ownership and rotation.
- Restrict inbound traffic to nodes; users access via the load balancer.
- Protect configuration files, shared home, and logs from unauthorized access.
- Apply uniform hardening policies, endpoint protection, and patch levels across nodes.

## 4. Load Balancer and Traffic Ingress

### 4.1. Two Traffic Types to Support

The load balancer must support:

| Protocol | Purpose | Mode |
| --- | --- | --- |
| HTTP/HTTPS | Web UI, REST API, Git over HTTPS | HTTP mode / reverse proxy |
| SSH | Git clone/fetch/push over SSH | TCP mode |

Do not configure HTTP-only if the organization allows Git over SSH. SSH traffic must not be handled like regular HTTP requests.

### 4.2. Session Affinity (Sticky Sessions)

A Bitbucket cluster uses session affinity so a user continues to be served by the same node while their session remains valid. The load balancer must:

- Support sticky sessions.
- Maintain consistent affinity across requests within a session.
- Remove failed nodes from the pool based on health checks.
- Stop distributing traffic to nodes that are starting, stopping, or in error.
- Provide a mechanism to drain connections before node maintenance.

Sticky sessions do not replace fault tolerance. If the node holding a session stops, the client may need to log in again or retry the operation.

### 4.3. TLS Termination and Proxy Headers

A common configuration terminates HTTPS at the load balancer, then uses internal HTTP to application nodes over a trusted network. If using this model:

- Encrypt TLS on the public/client → load balancer path.
- Restrict the network so only the load balancer can access Bitbucket's internal HTTP port.
- Configure base URL/proxy settings properly so Bitbucket generates correct HTTPS URLs.
- Forward headers such as host/proto/client IP per supported proxy configuration.
- Do not trust forwarded headers from internet clients unless the load balancer strips/rewrites them.
- Manage certificate expiry, chains, hostname/SANs, and rotation.

If policy requires end-to-end TLS, configure TLS on the load balancer → Bitbucket nodes leg as well and verify certificate trust. Choose the model suited to your threat model and version documentation.

### 4.4. Health Check Endpoint

Bitbucket exposes a status endpoint:

```text
GET /status
```

When the application is operating normally, the endpoint returns HTTP 200 with payload:

```json
{"state":"RUNNING"}
```

Important states:

| HTTP | State | Meaning |
| ---: | --- | --- |
| 200 | RUNNING | Node is running normally |
| 500 | ERROR | Application is in an error state |
| 503 | STARTING | Application is starting up |
| 503 | STOPPING | Application is shutting down |
| 200 | FIRST_RUN | Application just started for the first time, setup incomplete |
| 404 | No valid status response | Web application may have failed to deploy/start |

The load balancer health check should use this lightweight endpoint, not a heavy page or repository clone operation probed too frequently.

Example manual check from the internal network:

```bash
curl -i http://bitbucket-node-1.internal:7990/status
```

Substitute hostname and port according to actual configuration. Do not expose internal administration or status endpoints to the internet without proper justification and controls.

### 4.5. Avoiding Removing a Node on a Single Slow Probe

Atlassian recommends waiting for **two consecutive failed health checks** before removing a node and giving existing connections a drain period, such as around 30 seconds, before removing it from the pool. This is a configuration suggestion, not a mandatory threshold for every system.

If the probe is too sensitive:

- A brief GC pause can cause a node to be unnecessarily ejected.
- Traffic piles onto the remaining nodes.
- Repeated adding/removing can cause cluster flapping.

If the probe is too lenient:

- A failing node continues receiving traffic.
- Users see 5xx errors, request timeouts, or failed Git operations.

Select timeout, interval, failure threshold, and drain period after testing in staging.

## 5. Database as a Critical Shared Dependency

### 5.1. Why the Database Is Indispensable

All application nodes connect to one shared database. The database stores administrative and collaboration data such as:

- Users, groups, and access permissions.
- Project/repository metadata.
- Pull requests, comments, reviewers, and review state.
- Branch permissions, merge checks, and configuration.
- Certain application integration and operational data.

Git repositories hold objects/refs, while the database holds extensive metadata linked to repositories. Backing up only Git repositories without backing up the database will not fully restore pull request state, permissions, and user details.

### 5.2. Use a Supported External Database

Production Bitbucket Data Center must connect to an **external database** listed in the supported platforms for the exact version. Do not use the bundled H2/HSQLDB for production Data Center.

Example platforms listed in Bitbucket Data Center 11.0 documentation:

| Database | Supported Versions in 11.0 |
| --- | --- |
| PostgreSQL | 16–18 |
| Microsoft SQL Server | 2019, 2022; 11.0 release notes add SQL Server 2025 |
| Oracle | 19c, 23ai |
| Azure Database for PostgreSQL Flexible Server | Single primary node |
| Amazon Aurora PostgreSQL-compatible | 16–17 per Atlassian-supported configurations |

The list above is an example from 11.0 documentation, not a guarantee of support for every variant/managed service. Check supported platforms and database connection guides before installing or upgrading.

**MySQL is not supported by Atlassian for Bitbucket Data Center** due to deadlock risks under high load. Do not select MySQL for a new cluster simply because another application in the organization uses it.

### 5.3. Database HA

The application cluster does not automatically provide HA for the database. HA must be configured at the database layer using supported technology:

- Primary/standby or multi-AZ managed database.
- Replication health and lag monitoring.
- Controlled promote/failover mechanism.
- An endpoint or DNS/service name so the application connects to the current primary.
- Backups and point-in-time recovery.
- Connection pool limits sized appropriately for the total number of application nodes.

Atlassian specifies concrete HA database configurations such as Amazon RDS Multi-AZ and Amazon Aurora PostgreSQL-compatible in a **single writer** model with a standby/reader eligible for promotion. The installation guide also warns against using an arbitrary database cluster; do not assume every active-active or multi-primary configuration is supported. On-premises, use only primary/standby topologies supported by both the database vendor and Atlassian for your running Bitbucket version.

### 5.4. Checking the Database Dependency

| Check | Required Evidence |
| --- | --- |
| Connectivity from every app node | Each node can connect to the configured DB endpoint/port |
| DNS and routing | Hostname resolves properly; does not rely on a fragile static IP |
| Authentication | Service account has required privileges; secret is not expired |
| Connection pool | No pool exhaustion, does not exceed DB max connections |
| Replication | Standby/replica is healthy and lag is within threshold |
| Failover | Can promote per runbook; application reconnects |
| Backup | Has snapshots/dumps and point-in-time recovery per policy |
| Restore | Tested restore in a staging environment |

Bitbucket can use up to **80 database connections per application node** under the default configuration stated in the installation documentation. Calculate total connections based on node count, pool settings, and other clients; ensure database `max_connections`/connection limits have adequate headroom.

Do not treat an open TCP port as proof that the database is ready. Verification must confirm login, schema, basic queries, connection pools, and reconnect capability.

### 5.5. Database Failover Must Be Tested Like a Service Change

A controlled drill:

1. Execute in staging using test data.
2. Record the current primary, standby, replication lag, and endpoint.
3. Simulate primary failure following the database vendor's procedure.
4. Confirm the standby is promoted cleanly and the endpoint updates.
5. Check Bitbucket nodes reconnecting; monitor DB pool, application logs, and request failures.
6. Perform verification actions: read a repository, create a branch, open a test PR, and add a comment.
7. Verify database consistency, not just HTTP status.
8. Record actual failover duration and any affected data.

Never arbitrarily kill a production database to test HA. Failover tests require a change window, owner, rollback plan, and observers.

## 6. Shared Home and NFS: An Often Underestimated Dependency

### 6.1. What Data Does Shared Home Store?

In a cluster, all application nodes mount the same shared home at the same relative path under Bitbucket home. Shared home typically contains:

- Configuration files.
- Installed plugins/apps.
- Attachments, avatars, and shared data.
- Encryption keys and secured configuration.
- In traditional repository storage architectures, Git repository data also resides here.

Each application node's local home contains logs, caches, and temporary files. Do not place data that must be shared across nodes into a single node's local home.

### 6.2. Shared Filesystem Requirements While Git Repositories Remain on NFS

If Bitbucket Mesh is not yet used or not all Git repositories have been migrated to Mesh, Atlassian requires a shared filesystem with these characteristics:

- High-performance, I/O-optimized storage.
- Dedicated file server, avoiding unrelated workloads.
- Located in the same physical data center as the application nodes.
- Connected via high-speed LAN; Atlassian cites 10GbE or Fibre Channel as reference examples.
- All nodes access via a single consistent NFS mount point.
- NFS lock service enabled.
- Per current documentation, NFSv3 is the supported version in this model due to known performance issues.

Only the **shared home** directory is mounted in common; remaining local home directories must reside on storage local to each application node.

An NFS server is a dependency capable of affecting all application nodes simultaneously. If NFS stops or latency spikes, Git operations can slow down or fail even while application processes remain running.

### 6.3. Once All Git Repositories Have Migrated to Mesh

Once **all** Git repositories have been migrated to Bitbucket Mesh, shared home is still needed for non-repository data. Supported platforms 11.0 lists additional filesystem options for shared home in this state, including:

- NFSv3 or NFSv4 on a dedicated Linux server.
- Amazon EFS.
- Amazon FSx for NetApp ONTAP NFS.
- Amazon FSx for OpenZFS.
- Amazon FSx for Lustre.

The critical condition is that **all** Git repositories must have been migrated off shared home. If repositories still remain on NFS, do not apply these filesystem options merely because Mesh is installed.

### 6.4. Access Permissions and Mount Consistency

Application nodes need access to shared home with compatible permissions and identity:

- Create an appropriate service account on the file server.
- Ensure owner/permissions of the shared directory are consistent.
- Service user UID/GID must match across the NFS server and application nodes.
- Use the identical mount path on every application node.
- Verify NFS mounts after reboot; prevent a node from starting Bitbucket before shared home is mounted.
- Monitor NFS lock service, inode usage, free space, latency, throughput, and IOPS.

Example check commands on Linux:

```bash
findmnt -T /var/atlassian/application-data/bitbucket/shared
df -h /var/atlassian/application-data/bitbucket/shared
df -i /var/atlassian/application-data/bitbucket/shared
mount | grep bitbucket
```

Replace the example path with the actual shared home. These commands only verify mounts/space/inodes; additionally verify read/write permissions as the service user in an appropriate environment.

### 6.5. Checking the Shared Home Dependency

| Check | Question |
| --- | --- |
| Mount | Do all application nodes have the exact same mount point and filesystem? |
| Read/write | Can the service account read/write required data? |
| Ownership | Are UID/GID/permissions consistent? |
| NFS locks | Is the lock service active without abnormal stale locks? |
| Latency | Does NFS response time spike during heavy clone/fetch/PR activity? |
| Capacity | Is there enough space and inodes for growth? |
| Failover | Does the file server/storage have redundant paths or standby by design? |
| Restore | Can snapshots be restored and read properly by Bitbucket afterwards? |

Do not work around a failed NFS mount by creating a local directory with the same name. A node could boot with an empty local directory and create an inconsistent data state.

## 7. Bitbucket Mesh: Distributed and Replicated Git Storage Layer

### 7.1. What Problem Does Mesh Solve?

In the legacy model, Git repositories reside on a shared NFS filesystem. Operations accessing refs and loose objects can be sensitive to NFS latency. **Bitbucket Mesh** moves Git processing closer to local storage and distributes repository data across multiple Mesh nodes.

Key characteristics:

- Distributed and horizontally scalable Git repository storage.
- Repositories are replicated across multiple Mesh nodes.
- Replicas can serve both read and write traffic.
- When a Mesh node loses connectivity, repositories can continue being served from remaining replicas provided replication and node health allow.
- A returning node can automatically repair/rebalance replicas per Mesh mechanisms.

Mesh reduces NFS's role in storing Git repositories; it does not replace the database, shared home for remaining data, load balancer, or OpenSearch.

### 7.2. Node Count and Replication Factor

To begin migrating Git repositories to Mesh, documentation requires connecting at least **three Mesh nodes** to Bitbucket Data Center. The default replication factor for repositories is **3**.

A Mesh node requires:

- Its own home directory, not shared with application nodes or other Mesh nodes.
- Sufficient CPU, memory, disk I/O, and network for Git workloads.
- NTP/time synchronization.
- Fast, low-latency connectivity between Mesh nodes.
- Git version and platform within the compatibility matrix.
- gRPC connectivity from Bitbucket application nodes.

Never share a Mesh node home. If two Mesh nodes write to the same home directory, each node's data and state can conflict.

### 7.3. Networking and gRPC

Bitbucket Data Center communicates with Mesh over gRPC. For example, Mesh startup logs may show port **7777**, though the port can be customized in Mesh configuration.

Protection rules:

- Allow only registered application nodes and Mesh nodes to access the proper service ports.
- Do not expose the gRPC port to the public internet.
- If the network is not fully trusted, configure TLS for gRPC per documentation.
- Manage certificate chains, private keys, and expiry.
- Monitor latency, packet loss, retransmits, and connection errors between application ↔ Mesh and Mesh ↔ Mesh.

### 7.4. Availability Zones for Mesh

Mesh supports distributing repository replicas across multiple availability zones. A repository with replication factor 3 can be stored across three Mesh nodes; when nodes are assigned to different zones, data remains available when one zone experiences an outage.

Points to note per Atlassian documentation:

- RTT between Mesh nodes and application nodes should be under **5 ms** when using availability-zone-aware configurations.
- More than the minimum of three Mesh nodes are required to apply the AZ model per guidance.
- Distributing application nodes across multiple availability zones is only supported after all Git repositories have migrated to Mesh; added latency to Mesh/database can impact performance.
- Replication/rebalancing when adding nodes or changing zones runs in the background and takes time.
- Zones are assigned upon node registration; changing them may require removing the node from the cluster and re-registering it.
- The first node added to a zone may receive substantial repository data to satisfy the replication factor; sufficient disk capacity is required.

Multi-AZ does not automatically equal full regional DR. You must simultaneously evaluate latency, cross-zone costs, database placement, shared home, OpenSearch, and network paths.

### 7.5. When Has Mesh Not Yet Eliminated Shared Storage?

| State | Git Repository Data | Is Shared Home Still Needed? |
| --- | --- | --- |
| Mesh not installed | NFS/shared home | Yes |
| Mesh nodes exist, repositories not migrated yet | May still reside on NFS | Yes, and must still meet NFS requirements for repository data |
| Some repositories migrated | Split between Mesh and shared home | Yes; NFS must still support remaining repositories |
| All repositories migrated | Mesh nodes | Yes, for plugins/config/attachments and other shared data |

### 7.6. Adding or Removing a Mesh Node

Before adding a node:

1. Check version compatibility and platform requirements.
2. Provision a dedicated home directory and storage.
3. Confirm disk capacity, CPU, memory, and network.
4. Synchronize time.
5. Configure gRPC/TLS and firewalls.
6. Register the node in Administration → Git → Bitbucket Mesh.
7. Wait for the node to become healthy and replication/rebalancing to finish.

Before removing a node:

- Do not remove a node holding the sole replica of a repository.
- Ensure remaining nodes have sufficient disk to absorb the data.
- Documentation requires having more than three Mesh nodes to remove a node; if replacing, add the new node first.
- Wait for the deleting/rebalancing state to complete.
- Verify repository replicas and Git operations after the node is gone.

Do not manually delete the Mesh home directory as a substitute for removing the node in Bitbucket.

## 8. Search Server and Integrated Services

### 8.1. Remote OpenSearch

Bitbucket Data Center 11.0 uses **remote OpenSearch** for code search. OpenSearch can be:

- A standalone search server.
- A search cluster behind a load balancer.

Bitbucket has only **one remote connection endpoint** to the search service for the entire cluster. If OpenSearch deploys multiple nodes, a search-side load balancer or endpoint handles traffic distribution.

Code search is valuable for finding projects, repositories, and code content, but it is not a core part of Git transport. If the search server stops, search experience is affected; clone/fetch/push can still operate if other dependencies are healthy.

### 8.2. HA and Search Index Recovery

To improve availability:

- Deploy OpenSearch in a supported cluster/managed service architecture.
- Place the search endpoint behind a load balancer or stable endpoint.
- Monitor cluster health, shard allocation, disk watermarks, heap, and indexing backlog.
- Check TLS/authentication between Bitbucket and OpenSearch.
- Configure timeouts/retries per recommendations and test behavior when a search node fails.

Search indexes can be rebuilt from data in the home directory and database. Therefore, per Bitbucket backup documentation, backing up the OpenSearch data directory as a primary data source is not strictly required. However, rebuild duration can be lengthy and impact code search.

### 8.3. External Directories, LDAP/AD, and SSO

Bitbucket can integrate with LDAP/Active Directory or identity/SSO systems. This is a dependency of login flows and user/group management:

- If the directory service goes down, new users may fail to log in or groups may fail to sync.
- Existing user sessions may remain valid while the session lasts; do not mistake that for a healthy directory.
- Group membership/permission changes may not update on time.
- Directory TLS certificates, DNS, service accounts, and bind credentials must be monitored.

Testing:

1. Log in with an authorized test account.
2. Verify group membership and repository permissions.
3. Simulate directory unavailability in staging.
4. Observe new login behavior, existing sessions, and group sync.
5. Restore the directory and confirm synchronization resumes.

Do not disable authentication or switch to a local admin account in production just to test failover.

### 8.4. SMTP, Jira, and External Integrations

Other integrations may not halt Git transport, yet still disrupt team workflows:

| Dependency | On Failure | What to Check |
| --- | --- | --- |
| SMTP/mail relay | Notification emails fail to send | DNS, TLS, authentication, queues, and retries |
| Jira/application links | Issue links, development panel, or ticket links fail | Base URL, OAuth/app links, DNS, and certificates |
| Webhook receivers | Events are not processed | DNS, TLS, delivery status, retries, and receiver health |
| LDAP/AD/SSO | Login or group sync impacted | Bind account, TLS, DNS, and directory availability |
| Proxy/CDN/WAF | Requests blocked or headers malformed | Proxy rules, trusted headers, timeouts, and TLS |
| Secret store | Services cannot retrieve required secrets | Credentials, policies, network, and key availability |

Identify which dependencies sit on the critical request path and which affect secondary features only. The goal is knowing the **degradation scope** and prioritizing recovery sensibly.

## 9. DNS, TLS, NTP, and Network Segmentation

### 9.1. DNS

DNS affects user URLs, load balancers, database endpoints, OpenSearch, Mesh, LDAP, and SMTP. Check:

- Bitbucket base URL resolves to the correct load balancer.
- Application nodes can resolve all dependency hostnames.
- DNS TTL fits failover procedures and cache behavior.
- Frequently changing IPs are not hardcoded in configuration.
- Internal DNS resolvers have HA and monitoring.
- Reverse lookup works if integrated systems require it.

If DNS failover is used to switch to a DR site, factor in TTL, resolver caching, and client refresh times.

### 9.2. TLS Certificates

Expired certificates or untrusted chains can break HTTPS, LDAPS, SMTP TLS, OpenSearch, or Mesh gRPC connections. Track:

- Expiry dates with advance alerts.
- Subject Alternative Names matching actual hostnames.
- Complete certificate/intermediate chains.
- Java/application truststores and integrated services.
- Rotation procedures so nodes do not unexpectedly serve mismatched certificates.
- Secure storage and backup of private keys.

After rotating certificates, verify connectivity from each application node to the dependency, not just from an administrator laptop.

### 9.3. Network Paths and Firewalls

The matrix below illustrates **communication direction**, not a fixed port list for every installation:

| Source | Destination | Purpose | Controls |
| --- | --- | --- | --- |
| Users/Git clients | Load balancer | HTTPS and SSH | Public ingress, TLS, WAF/rate limits per policy |
| Load balancer | Application nodes | HTTP(S) and SSH/TCP forwarding | Only LB allowed to reach app listeners |
| Application nodes | Application nodes | Hazelcast cluster communication | Default 5701; cluster nodes only |
| Application nodes | Database | SQL connection | Only app nodes and DB endpoints |
| Application nodes | Shared home | NFS | App nodes only, proper mount/lock policies |
| Application nodes | OpenSearch endpoint | Search requests | Single remote endpoint from Bitbucket cluster |
| Application nodes | Mesh nodes | gRPC | Configured port; e.g., startup log 7777 |
| Mesh nodes | Mesh nodes | Replication/cluster communication | Internal network, low latency |
| Application/Mesh nodes | DNS/NTP | Name resolution/time sync | Managed resolvers and time sources |
| Application nodes | LDAP/SMTP/Jira/secret store | Integrations | Open only necessary endpoints, TLS/auth |

Do not open all ports across every subnet. Use allowlists by source/destination/service, log denied traffic, and review firewall changes under change management.

### 9.4. Network Isolation

Atlassian recommends high-speed, low-latency networking between cluster nodes. Separate network adapters/VLANs can be used for inter-server communication so user traffic does not congest cluster or Mesh traffic.

In staging, measure:

- Round-trip latency and jitter between application nodes.
- Latency from application to database, shared home, OpenSearch, and Mesh.
- Packet loss, retransmits, and connection resets.
- Throughput during large clone/fetch/push operations.
- DNS lookup time and TLS handshake time.

A successful ping alone does not prove the application can use the database, NFS, or gRPC; test the actual protocol and service.

## 10. Layered Monitoring and Health Checks

### 10.1. Do Not Monitor Only the User URL

A successful request to the login page does not prove the database, shared home, Mesh, OpenSearch, and integrations are healthy. Monitoring design should cover:

- **Synthetic checks:** access URL, log in with a test account, read a sample repository, clone/fetch/push to a test repo on schedule.
- **Application:** `/status`, HTTP 5xx, response time, thread pools, JVM heap, garbage collection, CPU, memory, and disk.
- **Cluster:** node membership, Hazelcast connectivity, time drift, and count of nodes receiving traffic.
- **Database:** availability, connection count, pool wait, query latency, replication lag, storage, and failover events.
- **Shared home:** mount state, NFS latency, locks, IOPS, throughput, free space, and inodes.
- **Mesh:** node health, replica count, replication/rebalance state, disk, gRPC errors, and Git request latency.
- **OpenSearch:** cluster health, shard allocation, disk watermarks, heap, indexing backlog, and search latency.
- **Network:** packet loss, retransmits, DNS latency, TLS handshakes, connection resets, and route changes.
- **External services:** LDAP/SSO, SMTP, Jira links, webhook receivers, and secret store.

### 10.2. Load Balancer Health Checks

For each application node, track:

| Metric | What to Monitor | Response |
| --- | --- | --- |
| `/status` | RUNNING/ERROR/STARTING/STOPPING | Place only RUNNING nodes in the pool |
| HTTP 5xx | Rate and trend per node | Compare cluster-wide errors vs. single-node errors |
| Response time | p95/p99 by endpoint | Distinguish app, DB, NFS, and network latency |
| Active connections | Request/session count | Detect unbalanced or overloaded nodes |
| JVM/GC | Heap, pause time, allocation pressure | Identify nodes suffering long pauses or memory pressure |
| Cluster membership | Number of joined nodes | Investigate nodes repeatedly leaving/rejoining |

Do not remove a node over a single slow probe. Use failure thresholds, connection draining, and trend-based alerts as covered in the load balancer section.

### 10.3. Database Metrics and Logs

Monitor:

- Primary/standby role and role transition timestamps.
- Replication lag and WAL/log shipping backlog.
- Connections in use, max connections, and pool wait time.
- Slow queries, lock waits, deadlocks, and transaction failures.
- Disk usage, IOPS, latency, and backup completion.
- Database errors in application logs.

If all three application nodes simultaneously report database timeouts, investigate the database/network before restarting all application nodes.

### 10.4. Shared Home/NFS Metrics

Monitor:

- Mount availability on each application node.
- NFS operation latency, retransmits, and timeouts.
- File lock errors, stale handles, and permission denied errors.
- Read/write throughput and queue depth.
- Capacity, inodes, and growth rate.
- NFS server CPU, memory, network, and disk health.

An NFS mount still visible in `findmnt` but unresponsive to I/O can still hang application threads. Synthetic file read/writes and NFS telemetry help catch this state.

### 10.5. Mesh Metrics

Monitor:

- Number of registered/enabled/healthy Mesh nodes.
- Repository replication factor and replica placement.
- Node disk usage, inodes, and I/O latency.
- gRPC connection failures and certificate errors.
- Repository repair/rebalance jobs.
- Git clone/fetch/push success rates and latency.

If a Mesh node is disabled or disconnected, identify which repositories are affected and how many replicas remain before removing nodes or changing placement.

### 10.6. OpenSearch Metrics

Monitor:

- Cluster health and shard status.
- Disk watermarks and heap pressure.
- Search query latency and error rate.
- Indexing backlog, indexing failures, and rebuild progress.
- Connectivity from Bitbucket to the remote endpoint.

If code search breaks while Git clone/push still works, isolate the issue to OpenSearch rather than restarting the entire application cluster.

### 10.7. Dependency-Based Dashboard

A useful dashboard shows:

| Group | Status | Key Signals |
| --- | --- | --- |
| Application cluster | Healthy / Degraded / Down | Active nodes, `/status`, 5xx, latency |
| Load balancer | Healthy / Degraded / Down | Backend count, listeners, TLS, connection errors |
| Database | Healthy / Degraded / Down | Primary, replication lag, connections, query latency |
| Shared home | Healthy / Degraded / Down | NFS mounts, I/O latency, capacity |
| Mesh | Healthy / Degraded / Down | Registered nodes, replicas, gRPC, storage |
| OpenSearch | Healthy / Degraded / Down | Cluster health, shards, indexing, search latency |
| Identity/integrations | Healthy / Degraded / Down | LDAP/SSO, SMTP, Jira, webhooks |

Define thresholds against real baselines. Do not take a generic CPU or latency number off the internet as an SLA for every repository/workload.

## 11. Consistent Backups and Data Recovery

### 11.1. Three Mandatory Data Sources

A complete backup must consistently capture:

1. **Shared home** on the filesystem: repository data if still stored on NFS, plugins, attachments, configuration, and shared files.
2. **Database:** pull requests, comments, users, groups, permissions, and metadata.
3. **Each Mesh node home** if using Mesh to manage Git repositories.

Additionally, back up encryption keys and secured configuration in shared home:

```text
BITBUCKET_HOME/shared/keys
BITBUCKET_HOME/shared/secured
BITBUCKET_HOME/shared/secrets-config.yaml
```

Losing these files can prevent Bitbucket from decrypting stored secrets and from starting/operating properly after a restore.

### 11.2. Backups Must Be Point-in-Time Synchronized

The database and repository-holding filesystem must reflect a compatible state. If the database snapshot is taken at T1 while the shared home snapshot is taken at T2 while repositories/PRs are changing, restoring may surface inconsistencies between Git repositories and metadata.

Common strategies:

| Strategy | Characteristics | Prerequisites |
| --- | --- | --- |
| **Zero Downtime Backup** | Snapshots filesystem and database at virtually the same point in time without locking Bitbucket throughout | Shared home uses block-level atomic snapshots; database supports atomic snapshots or PITR at the same point in time |
| **DIY Backup** | Locks/freezes Bitbucket briefly to take a consistent snapshot | Vendor-specific filesystem/database snapshot scripts |
| **Offline snapshot** | Stops all Bitbucket nodes, then snapshots shared home and database | Maintenance window available |

Zero Downtime Backup requires the shared home filesystem to support atomic block-level snapshots and the database to be snapshotted or recovered to the same timestamp. Ordinary file-copy commands cannot be treated as consistent backups.

### 11.3. Do Not Use `rsync` to Replicate Active Git Repositories

Atlassian warns that methods like **rsync** do not guarantee integrity when repositories can change during copying. A repository may be written mid-transfer, leaving the copy with files from different states.

For DR replication:

- Use filesystem atomic snapshots or replication technology guaranteeing snapshot consistency.
- Database replication/PITR must meet RPO.
- If using Mesh, each Mesh node home also requires an equivalent replication/snapshot mechanism.
- Verify backups are restorable, not merely that the copy job reported success.

### 11.4. Frequency and Retention

Atlassian recommends at a minimum:

- Back up at least daily.
- Retain backups for at least one month.
- Store backups in an offsite location.
- Regularly test restores in staging to verify backups are genuinely usable.

Organizations with tighter RPOs must increase snapshot/replication frequency per requirements and database/storage capabilities.

### 11.5. Does OpenSearch Need to Be Backed Up?

OpenSearch indexes are built from repository content and database metadata. According to Atlassian documentation, indexes can be rebuilt from those data sources, so they are not a mandatory core data source for restoring Bitbucket overall.

However, rebuilding indexes across large repositories can take time. Options include:

- Not replicating indexes; accepting degraded code search during rebuild.
- Backing up/restoring indexes at a lower frequency.
- Snapshotting more frequently if search recovery time is a business requirement.

This decision affects search functionality recovery time; it does not change backup requirements for shared home/database/Mesh.

### 11.6. Verifying Backups

Every restore drill must verify:

- Bitbucket starts successfully.
- Database schema/data are intact with no connection errors.
- Repositories can be browsed/cloned/fetched.
- Pull requests, comments, users, groups, and permissions exist.
- Attachments, avatars, plugins, and essential configuration work.
- Encryption keys/secrets decrypt properly.
- Mesh nodes connect and repository replicas are healthy.
- Search indexes work or rebuild as planned.
- Application links, webhooks, and SMTP point to test targets, not sending unintended events to production.

## 12. Disaster Recovery Across Two Sites

### 12.1. Choosing a Standby Model

A commonly used DR approach is **cold standby**:

- The primary site serves users.
- The standby site is pre-provisioned, but Bitbucket application/Mesh processes are not running.
- Shared home, the database, and each Mesh home are replicated to standby.
- When primary is lost, operators stop/fence writes from primary, promote standby data, and start standby.

Cold standby reduces operating costs, though RTO may be longer due to manual steps. Warm/hot standby can reduce RTO, but is more complex and requires verifying the model is supported by Atlassian for the running version.

### 12.2. Components That Must Be Replicated

| Component | DR Requirement | Notes |
| --- | --- | --- |
| Shared home | Atomic snapshot-level replication to standby | Includes config, plugins, attachments, keys/secrets, and non-Mesh data |
| Database | Replication/PITR to standby | Must meet RPO and have a promotion procedure |
| Mesh node homes | Replicate each Mesh node's home directory | Preserves integrity of Git repository data |
| OpenSearch | Optional snapshot/replication | Indexes can be rebuilt; not a core data source |
| Application nodes | Pre-provisioned at matching version/config or deployed per runbook | Standby must not run concurrently with primary in cold standby |
| Load balancer/DNS | Prepare endpoints/cutover | Requires modification permissions and appropriate TTL |
| Certificates/secrets | Backed up and usable at standby | Ensure hostnames, trust chains, and key permissions |

DR succeeds only if all three primary data sources—shared home, database, and Mesh node homes (if using Mesh)—can be restored to a compatible state.

### 12.3. Replicating the Filesystem Properly

Bitbucket requires replication technology that preserves the integrity of Git repositories on disk. Block-level/atomic snapshots are appropriate because every file in the snapshot reflects the exact same point in time.

**Do not use `rsync` to copy actively written repositories directly** as a DR strategy. Repositories can mutate mid-transfer, rendering the copy inconsistent.

Schedule snapshots/replication according to RPO. For example, if target RPO is 5 minutes, both interval and replication completion time must meet that target under real load; setting a 5-minute cron job alone does not prove a 5-minute RPO.

### 12.4. Database Replication and RPO

Database vendors provide different replication methods. When selecting:

- Measure replication lag and alert when exceeding RPO.
- Identify sync/async replication and the risk of losing recent transactions.
- Test promoting the standby to a writable primary.
- Prevent the old primary from continuing writes after standby promotion.
- Verify standby endpoints/JDBC URLs.
- Perform data verification after failover.

Do not assume a standby database being online proves it holds all latest transactions.

### 12.5. Standby Configuration Must Not Accidentally Connect to Production

In cold standby, do not start Bitbucket/Mesh at the DR site before executing a failover or a fully isolated drill. The shared home replicated from primary may contain `bitbucket.properties` pointing to:

- Primary database.
- Primary search server.
- Primary cluster Hazelcast members.
- Mesh nodes at the primary site.
- Production mail server, Jira, and webhook receivers.

Before starting standby, update necessary endpoints/config to point to standby targets. Per Bitbucket's DR runbook, set `disaster.recovery=true` in standby `bitbucket.properties` alongside appropriate JDBC URL, search endpoint, and Hazelcast member list. Never allow standby to accidentally write to the production database or storage.

### 12.6. High-Level Failover Workflow

```mermaid
flowchart TD
    A["Declare disaster<br/>incident commander"] --> B["Fence primary<br/>block all new writes"]
    B --> C["Pause replication<br/>lock replication point"]
    C --> D["Promote standby database"]
    D --> E["Promote shared home<br/>and Mesh homes"]
    E --> F["Update standby config<br/>DB, Search, Mesh, cluster"]
    F --> G["Start Mesh nodes"]
    G --> H["Start one Bitbucket app node"]
    H --> I["Integrity / health checks"]
    I --> J{"Core validation PASS?"}
    J -- "No" --> K["Keep site isolated<br/>investigate or restore"]
    J -- "Yes" --> L["Start remaining app nodes"]
    L --> M["Cut over LB / DNS"]
    M --> N["Smoke tests and announce<br/>service recovery"]
```

This is a high-level sequence. Promote/snapshot commands depend on database and filesystem vendors. Use runbooks tested for your exact environment.

### 12.7. Verification Steps Before Opening Traffic

1. Primary is fenced; it can no longer accept writes.
2. Standby database is promoted and writable.
3. Shared home and Mesh homes are promoted from the finalized snapshot/replication point.
4. Standby Mesh nodes are started and endpoints are updated properly.
5. `bitbucket.properties` points to standby DB, OpenSearch, Mesh, and Hazelcast members.
6. Start one application node and inspect logs.
7. Run integrity checks per Bitbucket Data Center guidance.
8. Verify repository browse/clone/fetch/push on a test repository.
9. Verify PRs, comments, users, groups, permissions, and attachments.
10. Start remaining application nodes and verify cluster membership.
11. Cut over load balancer/DNS/proxy to the standby site.
12. Monitor error rates, latency, Mesh replicas, database connections, and webhook/email integrations.

In `bitbucket.properties`, the DR runbook requires at minimum verifying properties appropriate for standby:

```properties
disaster.recovery=true
jdbc.url=<STANDBY_DATABASE_URL>
plugin.search.config.baseurl=<STANDBY_OPENSEARCH_URL>
hazelcast.network.tcpip.members=<STANDBY_CLUSTER_NODE_ADDRESSES>
```

This is an illustrative template, not configuration values to copy verbatim. Update URLs/IPs to match actual standby; if using Mesh, update Mesh node URLs in the database/administrative procedure per DR instructions before opening traffic.

### 12.8. Failback to Primary

Do not simply power the primary back on after DR has accepted writes. While standby operated, data may have changed. Two common approaches:

- Schedule a maintenance window, take full backups of standby shared home/database/Mesh homes, and restore them onto primary.
- Reverse replication direction so standby becomes the new source and the old primary becomes standby; cut back only after synchronization completes.

Before failback:

- Designate the authoritative data source.
- Confirm both sites are never accepting writes concurrently.
- Synchronize the database, shared home, and every Mesh home.
- Update application links, DNS, certificates, mail, and search endpoints.
- Test on the site receiving traffic before switching users over.

## 13. Dependency-Specific Incident Runbooks

### 13.1. Application Node Failure

1. Check `/status`, application logs, and cluster membership.
2. Inspect CPU, memory, JVM heap, GC pauses, and disk.
3. Confirm the load balancer has stopped sending traffic to the node.
4. Check Hazelcast connectivity and networking.
5. Restart the node per procedure once the cause is understood.
6. Wait for the node to join the cluster and pass health checks.
7. Return the node to the pool and monitor error rates.

Do not restart all nodes simultaneously if only one node failed; doing so can eliminate all application capacity.

### 13.2. Load Balancer Failure

1. Check HTTP/HTTPS and TCP/SSH listeners.
2. Determine active/standby LB or managed service health.
3. Fail over VIP/DNS per the LB runbook.
4. Check sticky sessions and backend health.
5. Verify TLS certificates/headers/base URL.
6. Smoke test web UI, REST API, Git over HTTPS, and Git over SSH.

### 13.3. Database Failure

1. Check primary status, replication lag, and database logs.
2. Determine whether the cause is DB, network, DNS, credentials, or connection pool.
3. If failover is required, perform promotion per database vendor and incident commander.
4. Confirm the new endpoint/JDBC connection.
5. Monitor application reconnects and database connection pools.
6. Verify repository/PR operations once the DB stabilizes.

Do not restore an older database backup simply to work around a transient connection failure; restoring can lose recent metadata.

### 13.4. Shared Home/NFS Failure

1. Identify which nodes lost the mount or hit I/O timeouts.
2. Check the NFS server, network path, lock service, capacity, and permissions.
3. Avoid mass-restarting application nodes while the filesystem remains unreachable.
4. If storage failover exists, switch over per vendor runbook.
5. Verify shared home is mounted at the exact path on every node.
6. Run read/write checks as the service account and verify health checks.
7. Verify repositories/attachments/config before reopening traffic.

Do not create a local directory to replace a missing NFS mount.

### 13.5. Mesh Node Failure

1. Check node state, disk, home directory, gRPC logs, and network.
2. Check replication factor and replica placement of affected repositories.
3. Do not remove the node if remaining nodes cannot hold the data/replicas.
4. If replacing the node, provision a new node and register it per procedure.
5. Wait for replication/rebalance to complete.
6. Verify clone/fetch/push on repositories hosted via Mesh.

### 13.6. OpenSearch Failure

1. Verify application nodes can still reach the remote endpoint.
2. Check cluster health, shards, disk watermarks, and indexing backlog.
3. If OpenSearch is offline, announce that code search functionality is degraded.
4. Restore the search cluster or rebuild indexes per guidance.
5. Confirm full search results before closing the incident.

Do not restart the entire Bitbucket cluster simply because OpenSearch is rebuilding indexes.

### 13.7. LDAP/SSO/DNS/TLS Failure

- Check resolvers, routing, certificate chains, and expiry.
- Check service account/bind credentials and policies.
- Determine scope: new logins, group sync, Git operations, or all HTTP.
- Restore the dependency at the source.
- Verify user logins, group/permission membership, and application links.

Do not disable TLS validation or bypass authentication as an unapproved workaround.

## 14. Maintenance, Adding Nodes, and Cluster Upgrades

### 14.1. Adding an Application Node

Before provisioning:

1. Check capacity and the reason for adding a node.
2. Use configuration management or a standardized VM image.
3. Ensure matching OS, Java, Bitbucket version, timezone, and JVM settings.
4. Mount the exact shared home at the identical path.
5. Open required firewall rules for Hazelcast and dependencies.
6. Install Bitbucket with matching configuration and start the node.
7. Check Administration → Settings → Clustering to confirm the node has joined.
8. Inspect logs on the new node and existing nodes.
9. Place the node into the load balancer only after health checks pass.

Do not send traffic to a new node merely because the process started; confirm cluster membership and access to shared dependencies.

### 14.2. Removing or Maintaining an Application Node

1. Drain traffic from the load balancer.
2. Wait for existing requests/connections to complete per drain policy.
3. Confirm the cluster retains adequate capacity.
4. Stop the node per procedure.
5. Check cluster membership and health on remaining nodes.
6. Perform maintenance/patching on the node.
7. Start the node, confirm cluster join, and only then return it to the pool.

Do not shut down multiple nodes simultaneously when the cluster lacks capacity or during an active dependency incident.

### 14.3. Rolling Upgrades and Downtime

Bitbucket Data Center can support **zero-downtime upgrades for bug-fix updates within the same feature release** per relevant guidelines. Major/minor or platform release upgrades typically require a maintenance window and downtime.

Before any upgrade:

- Identify the upgrade path and read version-specific notes.
- Check supported platforms, Java, database, Git, and OpenSearch.
- Verify Marketplace apps and in-house apps compatibility.
- Run Support Tools/Log Analyzer to uncover pre-existing errors.
- Take a full backup of shared home, database, and Mesh homes if using Mesh.
- Test the upgrade on a staging clone.
- Prepare a rollback/restore plan and notify users.

### 14.4. Specific Notes for Bitbucket Data Center 11.0

Bitbucket Data Center 11.0 is a **platform release** with app compatibility changes:

- Requires Java 25.
- Release notes add Microsoft SQL Server 2025 to supported platforms.
- Java 21 is removed from supported platforms in 11.0.
- Apps relying on runtime plugin transformation must be converted to transformerless format.
- Apps using libraries no longer exported by Bitbucket may need to bundle dependencies.
- Incompatible apps may be disabled during upgrade.
- 11.0 adds repository import/export capabilities on Mesh clusters.

Do not upgrade production directly merely because the installer runs. Verify app compatibility and test critical integrations in staging first.

### 14.5. Major/Minor Upgrade Procedure

1. Announce the maintenance window and freeze relevant changes.
2. Take a full backup according to the chosen strategy.
3. Stop all application nodes per instructions.
4. Block traffic at the load balancer during the upgrade.
5. Install the new version into a new installation directory and point it to the existing home per instructions.
6. Apply reviewed customizations/configuration.
7. Start nodes one by one; do not start all simultaneously.
8. Verify cluster connectivity, DB, shared home, Mesh, and OpenSearch.
9. Test apps, authentication, Git operations, PRs, and pipelines.
10. Reopen traffic once smoke tests and owner sign-off pass.

Do not mix an application version upgrade with database migrations, storage migrations, and major network changes inside the same window without separate plans for each change.

## 15. Controlled HA and Failover Testing

### 15.1. Testing Principles

HA testing requires:

- A staging environment matching production topology closely.
- Designated owners and a change window.
- Background load representative of real workloads.
- Metrics/logs collected before, during, and after the test.
- Pass/fail criteria, blast-radius limits, and rollback plans.
- Never inject intentional faults into production without an approved resilience testing program.

### 15.2. Failure Test Matrix

| Component Tested | Scenario | Expected Result | Evidence |
| --- | --- | --- | --- |
| Application node | Stop one node | LB removes node; remaining nodes serve requests | `/status`, 5xx, cluster membership |
| Load balancer | Switch active to standby | URL and SSH endpoints continue operating | HTTPS, SSH clone/fetch |
| Database | Primary failover in staging | Bitbucket reconnects; metadata stays consistent | DB role, app logs, PR test |
| Shared home | Simulate storage path unavailable | Alert fires; node does not write to local fallback | NFS metrics, application logs |
| Mesh | Disable one node | Repositories keep replicas and continue read/write | Replica health, clone/push test |
| OpenSearch | Stop search endpoint | Code search degrades; Git transport keeps running | Search errors, Git operation tests |
| LDAP/SSO | Directory unavailable | Login/group sync impact scope is identified | Auth logs, test user |
| DNS/TLS | Use invalid test resolver/cert | Alerts and errors surface; TLS is not bypassed | DNS/TLS checks |
| DR site | Failover drill | Standby recovers within defined RTO/RPO | Timeline, data verification |

### 15.3. Testing Loss of an Application Node

1. Run clone/fetch/push tests against a sandbox repository.
2. Record active nodes, latency, and HTTP/Git success rates.
3. Drain/stop one node in staging.
4. Verify the LB sends no new requests to the stopped node.
5. Test user sessions, clone/fetch/push, and PR views.
6. Restart the node and wait for cluster join.
7. Verify the node receives traffic only after passing health checks.

### 15.4. Testing Mesh Replicas

1. Select a sandbox repository stored on Mesh.
2. Verify replication factor and replica placement prior to the test.
3. Disable one Mesh node per instructions.
4. Test clone/fetch/push and inspect logs.
5. Verify the repository still has sufficient replicas serving requests.
6. Enable/recover the node.
7. Wait for repair/rebalance to complete and verify replica state.

Do not delete home directories or power off multiple Mesh nodes simultaneously to test failover.

### 15.5. Testing Database Failover

1. Record primary/standby, replication lag, and connection pool baselines.
2. Execute failover per database vendor procedure in staging.
3. Inspect application reconnects and in-flight requests.
4. Create a test repository branch, open a PR, and add a comment.
5. Confirm data persists after reconnect.
6. Verify there is no split-brain or dual writable primaries.
7. Record outage duration and any transaction loss.

### 15.6. Testing DR

DR tests must isolate standby from production. Before starting standby:

- Pause replication as planned.
- Promote standby database.
- Promote shared home and each Mesh home.
- Update standby `bitbucket.properties` so nothing points to production.
- Set `disaster.recovery=true` and verify test-site JDBC/search/Hazelcast/Mesh endpoints.
- Switch search, Hazelcast, Mesh, and integration endpoints to standby.
- Prevent webhooks/emails/application links from firing real events to production systems if the test could cause side effects.

Atlassian warns that testing an unisolated standby can corrupt replication or write data into production. The integrity checker can also modify PR states and trigger side effects toward Jira/email. Therefore, an isolated environment and test data are essential.

### 15.7. Measuring Results Against RTO/RPO

Record timestamps:

| Milestone | Timestamp |
| --- | --- |
| Incident detected | T0 |
| Incident commander declares failover | T1 |
| Primary fenced | T2 |
| Standby database and storage promoted | T3 |
| Bitbucket app started and health checks pass | T4 |
| Smoke tests complete | T5 |
| Users reopened to traffic | T6 |

Calculate:

- **Actual RTO:** T6 − T0 (or agreed business milestone).
- **Actual RPO:** difference between the newest data timestamp on standby and the time of the incident.

If targets are exceeded, open action items for replication intervals, network, automation, backup/restore, and runbooks.

## 16. Case Study: Designing HA for a Multi-Project Development Team

### 16.1. Hypothetical Context

An enterprise has 1,200 developers using Bitbucket Data Center across multiple products. The system serves Git clone/fetch/push, pull requests, code reviews, Jira integrations, and CI runners.

Hypothetical business requirements:

```text
Target RTO: 60 minutes for site loss
Target RPO: 5 minutes for Git and metadata
In-site HA: tolerate one application node and one Mesh node failure
DR: standby at a second site
Search: may degrade during index rebuild
```

These targets are planning examples. System owners must validate them via capacity planning, replication testing, and business impact analysis.

### 16.2. Proposed Architecture

| Layer | Hypothetical Design | Rationale |
| --- | --- | --- |
| Load balancer | Active/standby LB pair supporting HTTPS and SSH/TCP | Avoids ingress SPOF |
| Application | 3 Active/Active Bitbucket application nodes | Losing one node leaves two |
| Database | External PostgreSQL HA primary/standby | Protects metadata and PR state |
| Shared home | Dedicated snapshot-capable NFS shared home | Stores config, plugins, attachments, keys/secrets |
| Mesh | 3 Mesh nodes, replication factor 3 | Distributes Git repositories and tolerates node loss |
| Search | Remote OpenSearch cluster behind a stable endpoint | Provides HA for code search |
| Network | Separate VLANs for app↔app, app↔Mesh, and storage | Reduces contention, limits blast radius |
| DR | Cold standby at second site, replicating DB/shared home/Mesh homes | Recovers from full site outage |

After migrating all Git repositories to Mesh, shared home still holds non-Git data. Therefore, NFS/shared home still needs HA and backups; Mesh does not eliminate this dependency.

### 16.3. Failure Scenario A — One Application Node Stops

**Observation:** Node 2 returns 503 and drops cluster heartbeat.

Response:

1. LB waits for two consecutive failed probes, then removes node 2.
2. Node 1 and node 3 continue accepting requests.
3. Monitoring alerts on reduced capacity and increased load on the remaining two nodes.
4. Operator inspects logs, JVM, host health, and Hazelcast.
5. Once fixed, node 2 restarts, joins the cluster, and passes health checks.
6. LB returns node 2 to the pool.

**Pass criteria:** Git operations continue, error rates remain acceptable, and the node recovers without disrupting the whole cluster.

### 16.4. Failure Scenario B — One Mesh Node Stops

**Observation:** Mesh node 3 loses network connectivity.

Response:

1. Check replica placement and replication factor of repositories.
2. Confirm repositories have replicas on Mesh nodes 1/2.
3. Run clone/fetch/push tests on a sandbox repository.
4. Restore network or provision a replacement node.
5. Wait for Mesh repair/rebalance.
6. Check replica health before closing the incident.

**Pass criteria:** Git repositories remain servable from other replicas; do not remove the node without sufficient disk/capacity for replicas.

### 16.5. Failure Scenario C — Database Primary Failover

**Observation:** Application nodes simultaneously log DB connection errors.

Response:

1. Database team confirms primary failure and checks standby replication lag.
2. Incident commander authorizes standby promotion.
3. Endpoint/connection routing updates via database mechanisms.
4. Bitbucket nodes reconnect; DB connection pools return to normal.
5. Operator creates a test PR, adds a comment, and verifies permissions.
6. Database team verifies consistency and checks for transaction loss.

**Pass criteria:** Bitbucket accesses the new DB primary, PR metadata functions, and no split-brain occurs.

### 16.6. Failure Scenario D — OpenSearch Unavailable

**Observation:** Code search errors occur, while Git clone/push still works.

Response:

1. Confirm application nodes still reach DB and shared home/Mesh.
2. Inspect OpenSearch cluster health, shards, disk, and TLS.
3. Announce that code search is degraded.
4. Restore OpenSearch or rebuild indexes.
5. Verify full search results before closing the incident.

**Pass criteria:** Core Git operations continue; search recovers once indexes stabilize.

### 16.7. Failure Scenario E — Full Primary Site Outage

**Observation:** Power and network outage at the primary data center.

Response:

1. Incident commander declares DR.
2. Fence primary so both sites cannot accept writes.
3. Lock the replication point and record actual RPO.
4. Promote standby database, shared home, and Mesh homes.
5. Update standby configuration and start Mesh.
6. Start one Bitbucket application node, run integrity checks and smoke tests.
7. Start remaining app nodes.
8. Cut over DNS/LB to the DR site.
9. Monitor Git operations, PRs, permissions, integrations, and webhooks.

**Pass criteria:** Users can access repositories and PRs; data is within RPO; recovery time is within RTO or has an incident-commander-approved deviation.

### 16.8. Lessons Learned

- Three application nodes do not replace HA for DB/NFS/LB.
- Mesh makes repository storage node-fault-tolerant, yet shared home remains.
- Search can recover after core Bitbucket because indexes are rebuildable.
- Backups must synchronize shared home, DB, and Mesh homes.
- DR tests must isolate standby to avoid accidentally writing to production.
- Every failover requires an owner, timestamps, evidence, and a post-incident review.

## 17. Hands-on Exercise: Auditing Shared Dependencies in Staging

**Environment:** A Bitbucket Data Center staging instance provided by the instructor/administrator. Learners only read configuration and run approved health checks. Do not stop production nodes, databases, NFS, or Mesh nodes in this lab.

### Part A — Diagram the Topology

1. Identify the number of application nodes and the load balancer endpoint.
2. Identify the database vendor/HA mode.
3. Identify the shared home path and filesystem type.
4. Determine whether Git repositories reside on NFS, Mesh, or a mix.
5. Identify the OpenSearch endpoint.
6. Identify LDAP/SSO, SMTP, Jira, webhooks, and secret store.
7. Draw a diagram of data flows and network zones.

### Part B — Inspect the Application Cluster

Run read-only checks:

```bash
curl -i https://bitbucket.example.internal/status
date -u
timedatectl status
```

Learners record:

- HTTP status and endpoint state.
- Which node received the request (if LB/logs expose it).
- Timezone and NTP sync of each node.
- Cluster membership from Administration → Settings → Clustering.
- Hazelcast connectivity per firewall/network policy.

Do not use these commands alone to infer all dependencies are healthy; this is only an initial check.

### Part C — Inspect Shared Home

On each application node, an administrator can run:

```bash
findmnt -T /var/atlassian/application-data/bitbucket/shared
df -h /var/atlassian/application-data/bitbucket/shared
df -i /var/atlassian/application-data/bitbucket/shared
```

Replace the path with the actual shared home. Learners record:

- Filesystem/mount options.
- NFS version and lock service status.
- Service account UID/GID/ownership.
- Free space/inodes.
- Latency and error metrics from NFS monitoring.

### Part D — Inspect Mesh (If Deployed)

1. Open Administration → Git → Bitbucket Mesh.
2. Record registered/enabled node counts.
3. Record version and health state.
4. Check replication factor/replica state.
5. Record network latency between app and Mesh.
6. Check gRPC TLS/certificate expiry.
7. Identify whether the sandbox repository resides on Mesh or NFS.

If staging does not use Mesh yet, describe how Mesh alters the architecture and the prerequisites before migrating.

### Part E — Inspect Database and Search

- Confirm the database version is in supported platforms.
- Check primary/standby status and replication lag in database monitoring.
- Inspect application logs for connection pool/timeouts.
- Check OpenSearch endpoint, cluster health, shards, and indexing backlog.
- Verify whether a search failure affects Git clone/push or only code search.

Do not run promote, restart, or delete indexes in the lab.

### Part F — Design a Failure Test

Choose one staging scenario:

- Stop one application node.
- Disable one Mesh node.
- Fail over the database primary per staging procedure.
- Simulate OpenSearch unavailable.

Write beforehand:

1. Test objective.
2. Impact scope.
3. Owner and observers.
4. Metrics/logs to collect.
5. Expected result.
6. Stop condition.
7. Rollback/recovery plan.
8. How to verify data and service after the test.

Execute only after staging owner approval. If lacking permissions or staging support, complete via diagram simulation.

### Part G — Design Backup/DR

Learners create a table:

| Data source | Backup method | Replication target | RPO | Restore evidence |
| --- | --- | --- | --- | --- |
| Shared home | Atomic snapshot/approved backup | Standby file server | `<TARGET>` | `<RESTORE TEST>` |
| Database | Snapshot/PITR/replication | Standby DB | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 1 home | Atomic snapshot replication | Standby Mesh 1 | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 2 home | Atomic snapshot replication | Standby Mesh 2 | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 3 home | Atomic snapshot replication | Standby Mesh 3 | `<TARGET>` | `<RESTORE TEST>` |
| OpenSearch | Optional snapshot/rebuild | Standby search | `<TARGET>` | `<REINDEX TEST>` |

Enter `N/A` if the system does not use Mesh or OpenSearch snapshots. Never write PASS without restore evidence.

### Part H — Lab Report

```text
LAB: Bitbucket Data Center HA dependency review
BITBUCKET_VERSION: <OBSERVED_VERSION>
APP_NODES: <COUNT_AND_STATUS>
LOAD_BALANCER: <TYPE_AND_HEALTH>
DATABASE: <VENDOR_VERSION_HA_MODE>
SHARED_HOME: <FILESYSTEM_NFS_VERSION_AND_HEALTH>
MESH: <NODE_COUNT_REPLICATION_STATE_OR_NA>
SEARCH: <OPENSEARCH_VERSION_AND_HEALTH>
IDENTITY: <LDAP_SSO_HEALTH>
NETWORK: <LATENCY_FIREWALL_DNS_NTP>
BACKUP: <SHARED_HOME_DB_MESH_KEYS_STATUS>
DR: <RTO_RPO_AND_LAST_RESTORE_TEST>
FAILURE_TEST: <SIMULATED_OR_APPROVED_TEST_RESULT>
OPEN_RISKS: <LIST>
ACTION_OWNERS: <ROLE_AND_DUE_DATE>
```

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| **Architecture** | Accurately diagrams app/LB/DB/shared home/OpenSearch/Mesh |
| **Shared dependencies** | Identifies SPOFs and failure domains |
| **Storage** | Distinguishes local home, shared home, and Mesh home |
| **Network** | Includes source/destination matrix and firewall scope |
| **Database** | Provides HA/replication evidence and failover plan |
| **Monitoring** | Covers metrics for app, DB, NFS, Mesh, and OpenSearch |
| **Backup** | Shared home, DB, Mesh homes, and keys protected consistently |
| **DR** | Clear RTO/RPO, replication, and failover runbook |
| **Testing** | Failure test includes expected result, stop condition, and rollback |
| **Safety** | Causes no production outage; every action has owner/approval |

## 18. HA Design and Operations Checklist

### 18.1. Before Promoting a Cluster to Production

- [ ] Defined RTO/RPO/RCO and failure scope to tolerate?
- [ ] Checked supported platforms for the exact Bitbucket version?
- [ ] Application nodes run matching versions and compatible configurations?
- [ ] HA load balancer in place supporting HTTP/HTTPS and SSH/TCP?
- [ ] Sticky sessions, health checks, and connection draining tested?
- [ ] Supported external database with HA/backups?
- [ ] Shared home uses suitable filesystem/NFS, single mount path, and lock service?
- [ ] Distinguished local home, shared home, and Mesh node home?
- [ ] If using Mesh, at least three nodes with suitable replication factor/placement?
- [ ] OpenSearch endpoint and HA/rebuild plan clear?
- [ ] DNS, NTP, TLS, firewall, and network segmentation verified?
- [ ] LDAP/SSO, SMTP, Jira, webhooks, and secret store have health/owners?
- [ ] Monitoring and alerting cover every dependency?
- [ ] Backups include shared home, database, Mesh homes, and encryption keys?
- [ ] Restore/DR rehearsed in an isolated environment?

### 18.2. During Day-to-Day Operations

- [ ] `/status` on each application node reports RUNNING?
- [ ] Active cluster node count matches expected?
- [ ] Load balancer backend health and traffic distribution normal?
- [ ] Database primary/replication lag/connection pools within thresholds?
- [ ] Shared home/NFS mounts, locks, latency, capacity, and inodes stable?
- [ ] Mesh nodes and repository replicas healthy?
- [ ] OpenSearch cluster/shards/indexing backlog normal?
- [ ] NTP/time drift within threshold?
- [ ] TLS certificates have sufficient remaining validity for planned rotation?
- [ ] DNS and external integrations working?
- [ ] Backup jobs succeeding with recent restore evidence?
- [ ] Alerts, logs, and runbooks have accountable owners?

### 18.3. Before Executing Failover or Maintenance

- [ ] Incident/change owner and approver assigned?
- [ ] Scope, window, stop conditions, and rollback documented?
- [ ] Baseline metrics/logs captured prior to action?
- [ ] Verified standby/replicas are healthy with acceptable replication lag?
- [ ] Primary fenced before promoting standby?
- [ ] Confirmed exact startup order for database, shared home, Mesh, and application?
- [ ] Standby no longer points to production endpoints?
- [ ] Post-failover tests planned for Git, PRs, permissions, search, and integrations?
- [ ] DNS/LB cutover reversible?
- [ ] User communications and post-incident review planned?

## 19. Self-Check Questions

**1. What is High Availability (HA)?**  
A design that reduces downtime using redundancy, monitoring, and failover when a component/node fails.

**2. How does HA differ from Disaster Recovery (DR)?**  
HA typically tolerates faults within the same site; DR restores service at an alternate site/environment when the primary site cannot operate.

**3. What is RTO?**  
The maximum acceptable duration to restore service after an incident.

**4. What is RPO?**  
The maximum acceptable data loss, measured as the time interval between the latest protected data and the incident.

**5. Why are three application nodes not enough to create HA?**  
Because they can all depend on a single database, NFS, load balancer, or search server.

**6. What are the core components of a Bitbucket Data Center cluster?**  
Load balancer, application nodes, external database, shared home, remote search server, and optional Bitbucket Mesh.

**7. How does local home differ from shared home?**  
Local home is private to each application node and holds logs/cache/temp; shared home is mounted in common across the cluster and holds shared configuration/data.

**8. Can Mesh node home be shared across nodes?**  
No. Each Mesh node requires its own home directory, unshared with application nodes or other Mesh nodes.

**9. What is the default Hazelcast port?**  
`5701`; allow access only from approved cluster nodes via firewall/network segmentation.

**10. Why are NTP and matching timezones required?**  
For consistent cluster coordination, log correlation, token/certificate validity, and operations.

**11. Which traffic types must the load balancer support?**  
HTTP/HTTPS for web/API/Git over HTTPS and TCP mode for Git over SSH.

**12. What do sticky sessions do?**  
Keep requests of a session routed to the same application node while the session remains valid.

**13. What is Bitbucket's health check endpoint?**  
`/status`; the RUNNING state returns HTTP 200 with state `RUNNING`.

**14. Why should heavy endpoints not be used for frequent health checks?**  
Probes can add load and cause nodes to be marked unhealthy due to expensive operations.

**15. When does shared home still require NFS?**  
Shared home is always needed for shared data; while Git repositories remain in shared home, NFS must meet repository storage requirements. Once all repos migrate to Mesh, shared home still holds non-Git data.

**16. What NFS characteristics are required in the traditional Git repository model?**  
High-performance storage, dedicated file server, same data center, high-speed LAN, a single NFS mount point, and NFS lock service.

**17. Does Mesh completely replace shared home?**  
No. Mesh replaces where Git repositories are stored; shared home is still required for config, plugins, attachments, keys, and shared data.

**18. How many Mesh nodes are required before migrating repositories?**  
Documentation requires at least three connected Mesh nodes; the default replication factor is 3.

**19. Which protocol does Bitbucket Data Center use to talk to Mesh?**  
gRPC; the port is customizable, e.g., startup logs show 7777.

**20. Why must the gRPC port be restricted?**  
Because it is internal communication between Bitbucket and Mesh and must not be exposed to the public internet.

**21. Which search server does Bitbucket Data Center 11.0 use?**  
Remote OpenSearch; a single remote endpoint used by the Bitbucket cluster, which can be standalone or a cluster behind a load balancer.

**22. If OpenSearch stops, do Git clone/push necessarily stop?**  
Not necessarily. Code search is affected; core Git functionality can continue if DB, storage, and application remain healthy.

**23. Why must shared home, the database, and Mesh node homes be backed up?**  
These three sources hold repository data, configuration, plugins/attachments, pull request metadata, users/permissions, and Mesh repository data; they must be restored consistently.

**24. Which encryption files in shared home must be backed up?**  
`shared/keys`, `shared/secured`, and `shared/secrets-config.yaml` per backup documentation.

**25. What are the prerequisites for Zero Downtime Backup?**  
A shared home filesystem supporting atomic block-level snapshots and a database capable of atomic snapshots or PITR at the same point in time.

**26. Why should `rsync` not be used to replicate active repositories?**  
Repositories can change mid-copy, leaving the replica with files from inconsistent states and risking corruption.

**27. Must OpenSearch indexes be backed up like the database?**  
Not necessarily; indexes can be rebuilt from repository content and the database, though rebuilding can leave code search degraded for an extended period.

**28. Why must the DR standby be isolated during drills?**  
To avoid writing into production, corrupting replication, or sending webhook/email/Jira side effects to live systems.

**29. What must be done to the primary before promoting standby?**  
Fence the primary to ensure it accepts no further writes, then promote the standby database/storage to avoid split-brain.

**30. When can traffic be reopened after failover?**  
Once DB/storage/Mesh are promoted, configuration points to standby, integrity/health checks pass, Git/PR smoke tests succeed, and LB/DNS have cut over as planned.

**31. Why check app compatibility before upgrading to 11.0?**  
11.0 is a platform release requiring Java 25 and changing plugin packaging/runtime transformation; incompatible apps may be disabled or require updates.

**32. Can every major/minor release be rolling-upgraded with zero downtime?**  
No. Bitbucket guides note bug-fix updates within the same feature release can upgrade with zero downtime; major/minor upgrades require downtime per procedure.

**33. Why not start all application nodes simultaneously after an upgrade?**  
Atlassian recommends starting nodes one by one to avoid cluster startup errors and verify connectivity between nodes.

**34. If a Mesh node stops, what must be checked before removing it?**  
Replica placement, remaining Mesh node count, disk capacity, and repository availability; ensure data can be replicated to remaining nodes.

**35. When should Atlassian Support be contacted?**  
When facing product-specific issues unresolved via logs/runbooks, needing internal ref/data remediation, or experiencing integrity/availability incidents beyond internal operational capability.

**36. Does Bitbucket Data Center support any arbitrary clustered or multi-primary database?**  
No. The installation guide warns against arbitrary database clusters; apply only HA topologies explicitly documented by Atlassian such as RDS Multi-AZ or Aurora PostgreSQL single-writer, and verify supported platforms for your version.

**37. Why must database connections be calculated by application node count?**  
Bitbucket can use up to 80 connections per application node by default; total cluster pooling can exceed default database limits if unsized.

**38. Which DR flag must be configured on standby per the Bitbucket runbook?**  
`disaster.recovery=true` in `bitbucket.properties`, alongside the standby site's DB, search, Hazelcast, and Mesh endpoints.

## References

1. [Clustering with Bitbucket — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html) — Cluster structure, local/shared home, database, load balancer, Hazelcast, and search.
2. [Bitbucket Data Center requirements — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html) — Requirements for application nodes, database, shared filesystem, load balancer, and search.
3. [Install Bitbucket Data Center — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html) — Shared filesystem/NFS and infrastructure configuration.
4. [Supported platforms — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) — Supported Java, database, OS, and filesystems.
5. [Bitbucket Mesh — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html) — Distributed repository storage, replication, and resilience.
6. [Set up and configure Mesh nodes — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1128304356.html) — Mesh prerequisites, home directory, gRPC/TLS, and registration.
7. [Bitbucket Mesh availability zones — Atlassian Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-availability-zones-1456341865.html) — AZ guidance currently documented on the 10.5 page; re-verify support conditions when deploying newer versions.
8. [High availability for Bitbucket — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/high-availability-for-bitbucket-776640137.html) — HA principles, redundancy, and failover.
9. [Data recovery and backups — Atlassian Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — Backup consistency, shared home, database, Mesh homes, and encryption keys.
10. [Bitbucket zero downtime backup — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html) — Atomic snapshots and zero-downtime backup prerequisites.
11. [Disaster recovery guide for Bitbucket Data Center — Atlassian 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — Replication, cold standby, DR testing, failover, and failback.
12. [Bitbucket Data Center upgrade guide — Atlassian 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — Upgrade paths, downtime, backups, and cluster startup.
13. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) — Java 25, SQL Server 2025, platform changes, and Mesh import/export.
14. [Configuration properties — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html) — Database connection pool, maximum connections, and runtime properties.

## Summary

**Bitbucket Data Center HA must be designed across the entire dependency chain.** Active/Active application nodes and a load balancer protect only the application tier; the database, shared home/NFS, Mesh, OpenSearch, DNS, TLS, NTP, and identity services also require appropriate monitoring, redundancy, and recovery procedures. In a Mesh-enabled architecture, Git repositories are stored on Mesh nodes with replication, yet shared home remains required for shared data and encryption keys. Backups must consistently capture **shared home, database, and each Mesh node home**; never use `rsync` to copy actively written repositories. DR requires an offsite standby, atomic snapshots/replication, fencing the primary before promotion, and integrity verification prior to DNS/LB cutover. Finally, measure RTO/RPO through real drills, maintain the cluster using version-specific procedures, and reopen traffic only once the application, database, storage, Mesh, search, and integrations are verified.