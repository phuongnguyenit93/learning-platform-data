# Bitbucket Data Center Architecture and Self-Managed Responsibilities

## 1. Objectives and Context

**Bitbucket Data Center** is the self-managed Bitbucket deployment option operated by an organization on its own infrastructure or a cloud environment it manages. The platform team is responsible for providing the Git application, repository storage, database, search, network, security, backup, recovery, monitoring, and upgrades. Developers work with **projects and repositories**, branches, pull requests (PRs), code reviews, and CI/CD workflows configured by the organization.

When an organization has many users, large repositories, or high availability requirements, a single Bitbucket machine can become a single point of failure and a resource bottleneck. Data Center supports deploying **multiple active application nodes simultaneously**, combined with a load balancer and shared data services. For Git systems with heavy workloads, **Bitbucket Mesh** can separate Git storage and processing onto a dedicated group of nodes.

This lesson belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. The content connects knowledge about organizing collaborative development on Bitbucket: Git repositories, permissions, branches, pull requests, code review, merge checks, webhooks, runners, and security. **Workspace is a Bitbucket Cloud term; in Bitbucket Data Center, organizations typically manage projects and repositories.** With Data Center, you must distinguish features built into the self-managed product from services available only on Bitbucket Cloud; CI/CD is typically integrated via external systems such as Bamboo, Jenkins, or other build platforms depending on the version and configuration.

After this lesson, you will be able to:

1. Explain the differences between Bitbucket Cloud, legacy Bitbucket Server, and Bitbucket Data Center.
2. Read an architecture diagram containing application nodes, a load balancer, a database, shared home, Mesh, and a search server.
3. Distinguish data stored in **local home**, **shared home**, the database, and Mesh node homes.
4. Describe HTTP/HTTPS, Git over SSH/HTTP, REST API, cluster communication, and search flows.
5. Understand the roles of Hazelcast, session affinity, NFS/shared storage, OpenSearch, and an external database.
6. Distinguish **high availability (HA)**, **disaster recovery (DR)**, backup, and failover.
7. Design consistent backups, tested restores, and DR based on RPO/RTO.
8. Identify responsibilities across platform/SRE, DBA, storage/network, security, application admin, and developers.
9. Plan capacity, monitoring, patching, app compatibility, and upgrades.
10. Build a safe operations checklist and practice analyzing a simulated incident.

> **Document scope and point in time:** This lesson focuses on self-managed Bitbucket **Data Center**, referenced against current Atlassian documentation as of **December 2026**. Node names, projects, repositories, databases, hosts, and metrics in examples are hypothetical. Support for operating systems, Java, databases, OpenSearch, Mesh, and storage changes with each release; always check the **Supported platforms** page for your exact version before deploying. Do not apply Data Center instructions verbatim to Bitbucket Cloud or older Bitbucket Data Center versions.

## 2. What Deployment Model Is Bitbucket Data Center?

### 2.1. Cloud, Server, and Data Center

| Model | Who operates the infrastructure? | Key characteristics |
| --- | --- | --- |
| **Bitbucket Cloud** | Atlassian operates the service; customers manage workspaces, permissions, repositories, and usage settings. | SaaS service; you do not deploy application nodes, databases, or shared home yourself. |
| **Bitbucket Server** | The organization installs and operates a single instance under the legacy Server model. | The Server product has reached end of support; do not choose a legacy Server release for new deployments. |
| **Bitbucket Data Center** | The organization operates Bitbucket and its supporting infrastructure components itself. | Can run as a single node or a multi-node cluster; suited for requirements around infrastructure control, data residency, and self-managed integrations. |

**Data Center does not automatically require multiple application nodes on day one.** Atlassian provides installation instructions for a single Data Center node for organizations that do not yet need HA/DR; when availability and scalability are needed, a cluster can be deployed. Multi-node clustering is a capability of Data Center.

### 2.2. What Data Center Shifts to Organizational Responsibility

When self-managing, the organization is responsible for:

- **Infrastructure:** physical servers/VMs/containers, CPU/RAM, network, DNS, load balancer, storage, and database.
- **Data:** repository objects, PR metadata, comments, users, groups, permissions, attachments, configuration, and encrypted secrets.
- **Availability:** cluster health, database failover, shared storage resilience, search service, and DR.
- **Security:** TLS, firewalls, identity integration, SSH, access controls, secrets, patching, auditing, and vulnerability response.
- **Operations:** monitoring, logs, alerting, capacity planning, backup, restore, upgrades, and support procedures.
- **Ecosystem:** compatibility of Marketplace apps, CI/CD integrations, webhook receivers, mail, identity providers, and external services.
- **Product planning:** licensing, supported platforms, upgrade paths, and Cloud/Hybrid strategy where appropriate.

Deployment methods documented by Atlassian include installation on dedicated servers/VMs, Kubernetes via **official Helm charts**, AWS Quick Start, and Azure reference templates. Support boundaries must be distinguished: Atlassian supports issues belonging to the Bitbucket product and its templates/charts under product terms, but does not operate or automatically support every aspect of the organization's Kubernetes platform, cloud account, network, or storage.

Atlassian provides software, documentation, updates, and support under the product subscription/terms. That **does not mean Atlassian operates your database, NFS, load balancer, runners, or backups**.

### 2.3. Single Node vs. Multi-Node Cluster

| Criterion | Single application node | Multi-node cluster |
| --- | --- | --- |
| Application component | One Bitbucket instance. | Multiple instances on the same version handling requests concurrently. |
| Application point of failure | The application node is the primary point of failure. | The load balancer can route traffic to healthy remaining nodes. |
| Capacity | Scaled by increasing machine resources within a single node's limits. | Application nodes can be added to increase concurrent processing capacity. |
| Data | Still requires an external database and suitable home for production. | Nodes share a database and shared home; Mesh can manage Git repositories. |
| Operations | Fewer components. | Requires managing cluster membership, Hazelcast, session affinity, shared services, and rollouts. |

**A cluster does not automatically eliminate all points of failure.** If the database, shared filesystem, load balancer, or search service has only a single instance, those components can still degrade or halt service when they fail. HA must be designed across **the entire dependency chain**, not just by adding application nodes.

## 3. Overall Architecture

### 3.1. Reference Diagram

~~~mermaid
flowchart TB
    USERS["Developer / Git client / Browser / CI"]
    DNS["DNS + TLS endpoint"]
    LB["Load balancer<br/>HTTP(S) + SSH/TCP<br/>session affinity"]
    subgraph APP["Bitbucket Data Center application cluster"]
      A1["Application node 1"]
      A2["Application node 2"]
      A3["Application node N"]
      HZ["Cluster communication<br/>Hazelcast"]
    end
    DB[("External database<br/>users, PRs, permissions,<br/>comments, metadata")]
    SH[("Shared home / NFS<br/>configuration, plugins,<br/>attachments and remaining data")]
    subgraph MESH["Optional Bitbucket Mesh tier"]
      M1["Mesh node 1"]
      M2["Mesh node 2"]
      M3["Mesh node N"]
    end
    SEARCH["Remote OpenSearch<br/>code / repository search index"]
    IDP["Identity provider / LDAP / SSO"]
    CI["External CI/CD<br/>Bamboo / Jenkins / other"]
    OBS["Monitoring / logs / alerting"]
    BACKUP["Backup / snapshot / DR site"]

    USERS --> DNS --> LB
    LB --> A1
    LB --> A2
    LB --> A3
    A1 <--> HZ
    A2 <--> HZ
    A3 <--> HZ
    A1 <--> DB
    A2 <--> DB
    A3 <--> DB
    A1 <--> SH
    A2 <--> SH
    A3 <--> SH
    A1 <--> M1
    A2 <--> M2
    A3 <--> M3
    M1 <--> M2
    M2 <--> M3
    A1 --> SEARCH
    A2 --> SEARCH
    A3 --> SEARCH
    A1 <--> IDP
    A2 <--> IDP
    A3 <--> IDP
    A1 <--> CI
    A2 <--> CI
    A3 <--> CI
    APP --> OBS
    DB --> BACKUP
    SH --> BACKUP
    MESH --> BACKUP
~~~

This is a **conceptual diagram**, not the only topology or a complete network port diagram. Mesh is a Git storage tier that can be deployed when needed; if Mesh is not used, Git repositories are stored on shared home using an NFS model. When Mesh is used, shared home still holds other data/configuration, and only migrated repositories reside in Mesh.

### 3.2. Network Design Principles

- Only the **load balancer/reverse proxy entry point** needs a public URL for users (if the organization allows Internet access).
- Application nodes, the database, shared filesystem, Mesh, and the search server should reside on private networks.
- Allow only cluster nodes to connect to the Hazelcast port on Bitbucket nodes; **5701 is the default port cited in documentation**, not a reason to expose this port to the Internet.
- The load balancer needs to handle HTTP(S) for web/API and TCP for Git over SSH; session affinity keeps user sessions on the same node.
- Internal components need high-bandwidth, low-latency networking; cluster nodes are typically placed in the same data center or same cloud region.
- Synchronize clocks across nodes using NTP or an equivalent mechanism; configure a consistent timezone.

## 4. Application Nodes and Load Balancer

### 4.1. What Does an Application Node Do?

Each Bitbucket application node runs **the same Bitbucket Data Center version**. Nodes can be physical machines or VMs connected over high-speed LAN. When deploying multiple nodes:

1. The load balancer receives requests from browsers/Git clients.
2. The load balancer selects a healthy node.
3. The node processes the request and accesses the database, shared home, Mesh, or search service as needed.
4. Nodes exchange cluster state and cache invalidation over Hazelcast.
5. When a node is removed from the pool, the remaining nodes continue serving requests if sufficient capacity is available.

Nodes should have similar specifications for consistent performance and behavior. Ensure identical versions, platform support, Java/runtime, and clock synchronization as required by the running release.

### 4.2. Local Home and Shared Home

Each application node has its own **local home**; the cluster additionally has a **shared home** mounted at the same path on every node.

Only the **`shared`** directory inside Bitbucket home is mounted as shared storage. The home root, logs, caches, temporary files, and other runtime directories remain local to their respective nodes; do not share-mount a node's entire home across the remaining nodes.

| Local home per node | Shared home across cluster |
| --- | --- |
| Node logs | Shared configuration |
| Caches and temporary data | Data directory and repositories not yet migrated to Mesh |
| Temporary files | Attachments and avatars |
| Data serving only that node's runtime | Plugins and other shared data |

**Do not place shared home in a node-local directory.** If nodes do not see the same shared home or have mismatched mounts/permissions, data can become inconsistent or nodes may fail to start or operate properly.

### 4.3. Load Balancer

Bitbucket Data Center does not bundle a load balancer. The organization chooses and operates this component, such as HAProxy or a cloud provider load balancer, according to a supported architecture.

The load balancer needs to:

- Have high-speed LAN connectivity to application nodes.
- Support **HTTP mode** for web/API and **TCP mode** for Git over SSH.
- Support **session affinity (sticky sessions)** using the `BITBUCKETSESSIONID` cookie or an equivalent mechanism supported by the documentation/version.
- Have lightweight, stable health checks to detect unhealthy nodes.
- Allow draining active connections before removing a node from the pool.
- Handle TLS termination and URL/proxy headers properly so Bitbucket generates accurate redirects/callbacks.

Common default ports in installation documentation:

| Flow | Load balancer port | Application node port | Mode |
| --- | --- | --- | --- |
| HTTP web/API | 80 | 7990 | HTTP |
| HTTPS web/API | 443 | 7990 | HTTP behind LB if TLS terminates at LB |
| Git over SSH | 7999 | 7999 | TCP |

These are **reference default ports**, not firewall rules for every instance; check `bitbucket.properties`, SSH configuration, and your actual topology.

Atlassian documents the `/status` endpoint for node health checks. The Bitbucket Data Center 11.0 installation guide specifies periodic HTTP GET health checks to `/status`; a healthy node returns **200 OK**, while responses other than 200 (such as 500 Internal Server Error) cause the load balancer to stop sending traffic to that node. Use the exact base URL/context path and verify behavior for your running version; do not hardcode a JSON body unless required by your version's documentation.

### 4.4. Do Not Treat One Health Check as Overall Health

An HTTP 200 status from an application node does not guarantee that the database, NFS, Mesh, or OpenSearch are healthy. Combine:

- Node health endpoint and cluster membership status.
- Database connection pool/latency.
- Shared home mount, read/write latency, and capacity.
- Mesh node availability/replication health if used.
- Search service health and index freshness.
- Controlled synthetic Git clone/fetch/push checks.
- Scheduled pipeline/PR workflow tests.

## 5. Database, Shared Home, Mesh, and Search

### 5.1. External Database

Production Bitbucket Data Center uses a **supported external database**. The bundled H2 database is for evaluation only; **HSQLDB is not supported**. Do not use either of these databases in production.

The database stores information such as:

- Users, groups, permissions, and membership.
- Pull requests, comments, approvals, tasks, and metadata.
- Project/repository configuration and operational metadata.
- Data related to integrations, apps, and history per product features.

Git repository objects are stored separately in shared home or Mesh; not all repository contents reside in the database. **The database and Git storage must be backed up/replicated consistently** so that upon restore, PRs, comments, permissions, and repository state match.

The database is shared by all application nodes. **Atlassian does not support arbitrary clustered database models for Bitbucket Data Center**; when HA is required, choose a primary/standby failover model configured as supported by Atlassian and the database vendor, maintaining a single writer endpoint at a time. Supported platforms 11.0 lists **Amazon Aurora PostgreSQL-compatible with one writer and zero or more read replicas**; this is a specific documented configuration, not blanket permission for arbitrary active/active multi-writer databases.

You must:

- Choose the exact engine/version from the release's **Supported platforms**.
- Calculate connection capacity based on application node count and pool settings.
- Monitor query latency, locks/deadlocks, replication lag, disk, and backups.
- Enable HA/failover using a single-writer configuration supported by Bitbucket and the DB vendor; verify replication lag and promote/rollback procedures.
- Avoid deploying unsupported database clusters or drivers.

According to the 11.0 installation documentation, Bitbucket can use up to **80 database connections per application node by default**. This parameter should be verified in your actual installation; the DBA must calculate total connection demand across nodes, apps/plugins, and pool settings, and adjust the database connection limit accordingly.

For example, the **Supported platforms 11.0** page updated in December 2026 lists PostgreSQL 16–18, Microsoft SQL Server 2019/2022, Oracle 19c/23ai, Azure PostgreSQL Flexible Server (one primary), and Amazon Aurora PostgreSQL-compatible 16–17 (one writer, zero or more readers). The 11.0 release notes also announce support for Microsoft SQL Server 2025; because the two Atlassian pages may be updated at different times, check version-specific notes and confirm current compatibility before choosing. MySQL is not supported for Bitbucket Data Center per the installation documentation. These are examples for **a specific version**, not a permanent list.

### 5.2. Shared Home and Storage Performance

Shared home is a critical cluster dependency. When Mesh is not used or not all repositories have been migrated, the shared file system holds Git repositories along with shared data. Because multiple nodes access the same data, shared storage requires:

- High, consistent I/O performance.
- Low latency and high throughput between application nodes and storage.
- Consistent NFS mounts/paths/ownership/permissions.
- Sufficient capacity, inodes, and growth headroom.
- Appropriate backup/snapshots to preserve repository integrity.
- HA for the storage endpoint and a recovery plan if storage is lost.

**NFS and Mesh have different requirements depending on migration status.** If Mesh is not used or not all Git repositories are migrated, the 11.0 documentation requires a dedicated shared filesystem, same data center, high-speed LAN connectivity, a single NFS mount point, and an NFS lock service. If Mesh is used and all Git repositories are migrated, the Supported platforms 11.0 page lists NFSv3/NFSv4 on a dedicated Linux server; the installation guide also describes cloud options such as Amazon EFS, FSx for NetApp ONTAP NFS, FSx for OpenZFS, or FSx for Lustre under specific conditions. These lists are tied to specific docs/versions; check Supported platforms and requirements before choosing a storage service. Do not apply an old NFS guide across all newer architectures.

### 5.3. What Is Bitbucket Mesh?

**Bitbucket Mesh** is a distributed, replicated, horizontally scalable Git storage system. Mesh brings Git processing closer to local storage, reducing reliance on NFS latency for small Git operations such as reading refs/objects.

When using Mesh:

- Repositories are managed by Mesh nodes rather than residing entirely on shared NFS.
- Repository replicas are distributed across multiple Mesh nodes.
- Replicas can serve read/write operations per Mesh architecture.
- When a Mesh node is lost, remaining replicas can continue serving repositories if replication and capacity are properly configured.
- A returning node can synchronize/repair replicas per Mesh mechanisms.
- Mesh requires high-speed CPU, RAM, disk IOPS, filesystem, and networking; do not merely add node count while neglecting per-node resource quality.

Mesh is **not an application node** and does not replace the database. Application nodes still serve web/API/PR traffic; Mesh focuses on Git repository storage and processing.

### 5.4. When to Consider Mesh?

| Signal | Consideration |
| --- | --- |
| High NFS latency during clone/fetch/push or refs/object operations. | Measure storage first, then evaluate Mesh. |
| Rapidly growing Git traffic making the shared filesystem a bottleneck. | Consider scaling the Git storage/processing tier independently. |
| Need for higher fault tolerance at the repository storage layer. | Evaluate Mesh replication and topology. |
| Small instance, low load, shared storage performs well. | Adding Mesh may not be necessary if cost/operations outweigh benefits. |

Before enabling Mesh, evaluate supported versions, network latency, storage/backup, replication topology, migration plan, and operational readiness. If only migrating some repositories, you must track which repositories remain on shared home and which reside on Mesh.

### 5.5. Remote OpenSearch

Bitbucket Data Center requires a **remote search server** for code search and project/repository search. Bitbucket Data Center 11.0 documentation specifies remote **OpenSearch**; do not assume a legacy search server or any arbitrary Elasticsearch version is supported. Check the supported search server version for your release.

A Bitbucket cluster maintains **a single remote connection to the search service**; the search service can be a single node or a cluster behind a load balancer. Bitbucket connects to OpenSearch over REST API; secure the endpoint with TLS/authentication and network rules per OpenSearch guidance. Search indexes are built from repository/database data and can be rebuilt when needed.

If the search server is unavailable or indexes are out of sync:

- Search functionality may be affected or results may be incomplete.
- Git clone/fetch/push and other core functions can continue operating depending on the health of remaining components.
- Rebuilding search indexes can take time, especially on large instances.

The search index does not replace repository/database backups; it is derived data that can be regenerated from primary sources.

## 6. Request and Data Flows in the System

### 6.1. Browser and REST API

~~~text
Browser / REST client
  -> DNS / HTTPS endpoint
  -> Load balancer / reverse proxy
  -> Bitbucket application node
  -> Database / shared home / Mesh / OpenSearch
  -> Response via load balancer back to client
~~~

Browser and REST API traffic typically passes through the HTTP(S) listener. When deployed behind a reverse proxy, Bitbucket needs the correct base URL/proxy name/port/context path to generate valid redirects and links.

### 6.2. Git over SSH and Git over HTTP(S)

~~~text
Git client
  -> SSH/TCP or HTTPS
  -> Load balancer
  -> Bitbucket application node
  -> Mesh or shared Git storage
  -> Git response / packfile back to client
~~~

Git over SSH requires proper TCP forwarding; HTTPS Git uses the web/HTTP path. **SSH Git transport is not the same as Hazelcast internode communication** and should not open the same ports to all network sources.

### 6.3. PR, Webhook, and CI/CD

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant BB as Bitbucket DC
    participant Hook as Webhook receiver
    participant CI as Bamboo/Jenkins/CI
    participant Reviewer as Reviewer
    Dev->>BB: Push branch
    BB-->>Hook: PR/push event
    BB-->>CI: Trigger/poll/build integration
    Dev->>BB: Create pull request
    BB-->>Hook: Pull request event
    Hook->>CI: Request validation job (if configured)
    CI-->>BB: Build status / result
    Reviewer->>BB: Review and approve
    BB->>BB: Apply merge checks and branch policy
~~~

Bitbucket Data Center is a Git collaboration server; **Bitbucket Pipelines is a Bitbucket Cloud CI/CD service**. In Data Center, teams commonly connect Bamboo, Jenkins, or external CI/CD systems via Application Links, plugins, REST APIs, and webhooks. Some integrations/capabilities depend on version and app compatibility. Do not copy Cloud Pipelines YAML into Data Center expecting Data Center to natively run the same service.

### 6.4. Cluster Communication

Application nodes exchange membership/cache invalidation and cluster information via Hazelcast. Per Atlassian documentation, the default Hazelcast port is **5701**. Only authorized cluster nodes may connect; firewalls and network segmentation must block unrelated clients or hosts from reaching this port.

## 7. High Availability: How Does the Cluster Handle Node Failures?

### 7.1. HA Within the Same Deployment Site

HA is the ability to maintain an acceptable level of service when a component fails. In Bitbucket Data Center:

- Application nodes run active/active; the load balancer stops routing requests to unhealthy nodes.
- The database needs a supported HA/failover model with a single-writer endpoint; do not use an active/active clustered database.
- The load balancer needs redundancy or managed HA.
- The shared filesystem needs HA, or Mesh replaces the repository storage portion per architecture.
- Mesh needs enough replicas/nodes to tolerate failures per its replication policy.
- The search server can be clustered behind a load balancer if search availability is critical.
- DNS, identity provider, SMTP, CI, and critical integrations also need redundancy plans.

**HA is not DR.** A cluster can tolerate an application node failure within the same data center, but does not protect against total site loss, ransomware destroying shared storage, accidental data deletion, or propagating database corruption.

### 7.2. Single Points of Failure to Look For

| Component | Risk if single instance | Mitigation |
| --- | --- | --- |
| Load balancer | No access endpoint remains if it fails. | HA pair/managed load balancer, health checks, config backups. |
| Database | Entire cluster cannot read/write metadata. | DB HA/replication and tested failover. |
| Shared home | Multiple nodes simultaneously lose data access. | Storage HA, snapshots, restore, and DR. |
| Mesh node/replica set | Repositories may lose availability if replicas are insufficient. | Design replica placement/capacity, monitor replication. |
| OpenSearch | Search degraded/unavailable. | Cluster/search service HA if required; rebuild plan. |
| Identity provider | Users cannot authenticate. | IdP HA and controlled break-glass accounts. |
| DNS/network | Clients cannot resolve endpoints or nodes cannot communicate. | DNS/network redundancy, change controls. |

### 7.3. Node Failover and Headroom Capacity

When an application node is removed from the load balancer, remaining nodes must have enough CPU/RAM/connection capacity to absorb the extra load. Therefore, cluster sizing must not rely on total nominal capacity and must calculate **N-1 capacity** for losing one node.

When a node recovers:

1. Confirm the application starts and passes health checks.
2. Verify the node joins the cluster, sync times, and shared service connections.
3. Inspect logs/JMX/metrics before returning it to the pool.
4. Re-enable traffic following the drain/enable procedure.
5. Monitor latency/error rates after node recovery.

Do not automatically return a repeatedly failing node to the pool simply because the process is running; understand the root cause and verify data/dependency health.

## 8. Disaster Recovery, RPO/RTO, and Backups

### 8.1. How Is HA Different from DR?

| Concept | Question to answer | Example |
| --- | --- | --- |
| **HA** | If a node or component fails in the same site, does the service keep running? | Load balancer shifts requests from a failed application node to another node. |
| **DR** | If the entire site/region is lost, can it be recovered at another location? | Cold standby in another region with replicated data. |
| **Backup** | Is there an independent data copy to recover from accidental deletion, corruption, or ransomware? | Consistent snapshot stored offsite/immutable. |
| **Failover** | When and how is workload shifted from primary to standby? | Promote DB replica, start standby Bitbucket, switch DNS/LB. |

Three common DR objectives:

- **RPO (Recovery Point Objective):** Maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** Maximum time for the service to return to a defined operational level.
- **RCO (Recovery Cost Objective):** Acceptable cost for the recovery solution.

For example, a 15-minute RPO and 2-hour RTO are **hypothetical enterprise targets**, not default Bitbucket Data Center guarantees. You must verify replication lag and run real drills to confirm whether targets are met.

### 8.2. Data That Must Be Backed Up Consistently

Atlassian identifies the critical data sources:

1. **Bitbucket home/shared home:** repository data (if not yet on Mesh), attachments, plugins, configuration, and shared data.
2. **Database:** PRs, comments, users, groups, permissions, and metadata.
3. **Mesh node homes:** repository data and Mesh logs when Mesh manages Git repositories.
4. **Encryption/configuration material:** keys and configuration data needed to decrypt secrets.

Important locations in shared home per documentation:

~~~text
${BITBUCKET_HOME}/shared/keys
${BITBUCKET_HOME}/shared/secured
${BITBUCKET_HOME}/shared/secrets-config.yaml
~~~

Losing these key/configuration files can prevent Bitbucket from decrypting required secrets after restore. Do not back up only the repositories folder and assume the entire state is protected.

### 8.3. Snapshots Must Be Consistent Between Filesystem and Database

If the database snapshot is taken at time T1 while the shared home snapshot is taken at T2 during repository/PR changes, the restored copy may contain mismatched data, causing errors or data loss.

Atlassian documents these strategies:

| Option | Characteristics | Conditions/trade-offs |
| --- | --- | --- |
| **Zero Downtime Backup** | Uses consistent database snapshots and block-level filesystem snapshots to minimize/eliminate backup downtime. | Requires compatible snapshot tools from database and filesystem; snapshot timing must be coordinated. |
| **DIY Backup** | Uses vendor snapshot/copy tools, locking Bitbucket briefly to take consistent snapshots. | Minor downtime; requires validating exact procedure and data. |
| **Stop and snapshot** | Stops all application nodes, snapshots shared home and database. | Simpler but longer downtime; must ensure all nodes are stopped. |

**Do not use arbitrary rsync to copy live changing Git repositories to DR.** A repository can change mid-transfer, producing an inconsistent copy. Atlassian recommends replication technology supporting atomic snapshot-level replication to preserve Git repository integrity.

### 8.4. Frequency and Restore Testing

Atlassian recommends at minimum:

- Back up **at least daily**.
- Retain backups for **at least one month**.
- Store backups at an **offsite location**.
- Regularly restore into a **staging environment** to verify backups are usable.

This is a baseline recommendation; organizations may need higher frequency/retention depending on data, regulations, and RPO. A green backup job does not prove a copy can start Bitbucket; only a **restore test** validates usability.

### 8.5. Cold Standby DR

One model Atlassian describes is **cold standby**:

- Standby Bitbucket application nodes and Mesh nodes do not run continuously.
- The standby shared file server and database replica can remain running to receive replication.
- The search server can be synced or rebuilt at failover depending on design.
- When the primary site suffers a disaster, the team executes failover per a rehearsed runbook.

DR needs to replicate:

- Shared home with snapshot consistency.
- Database with replication sufficient to meet RPO.
- Each corresponding Mesh node home if Mesh is used.

Search indexes can be regenerated from database and repository contents; therefore, replicating the full index may not be necessary if the organization accepts rebuild time.

### 8.6. High-Level Failover Runbook

~~~text
1. Incident commander declares disaster/failover per approved criteria.
2. Prevent primary and standby from writing simultaneously (split-brain prevention).
3. Confirm database and filesystem/Mesh replicas reached a consistency checkpoint.
4. Promote standby database per DBA runbook.
5. Start standby Bitbucket nodes and Mesh in proper dependency order.
6. Verify cluster, storage, authentication, repository read/write, and search.
7. Switch DNS/load balancer to standby endpoint.
8. Verify Git clone/fetch/push, PR metadata, permissions, CI/webhooks.
9. Record actual RPO, actual RTO, any lost/divergent data, and next steps.
10. Do not re-enable primary for writes until a clear failback plan is ready.
~~~

Failback to primary is another data change, not merely flipping DNS back. It requires reverse synchronization, backing up standby state, verifying database/Mesh homes, and selecting a cutover window.

## 9. Security in the Self-Managed Model

### 9.1. Network Segmentation

Design network zones by function:

| Zone | Components | Rules |
| --- | --- | --- |
| **User edge** | DNS, WAF/reverse proxy/load balancer. | Public entrypoint per policy; TLS and rate controls. |
| **Application** | Bitbucket application nodes. | Accept traffic only from load balancer and authorized services. |
| **Cluster** | Hazelcast/internode communication. | Cluster nodes only; never expose to Internet. |
| **Data** | Database, shared storage, Mesh. | Only app/Mesh/backup hosts on required ports and identities. |
| **Search** | OpenSearch. | Only Bitbucket cluster and authorized admin/monitoring hosts. |
| **Management** | SSH/admin/monitoring/backup. | Bastion, MFA/privileged access, auditing. |

### 9.2. TLS, Reverse Proxy, and Git Transport

- Protect browser/API traffic with HTTPS/TLS.
- If TLS terminates at the reverse proxy/load balancer, configure proxy headers, base URL, and redirects accurately.
- Block direct access to application listeners from the Internet if access is only permitted through the proxy.
- Git over SSH is a separate transport path; manage SSH host keys, user keys, access keys, and firewalls.
- Do not assume HTTPS for the UI protects SSH Git transport or internode connections.
- Configure TLS/mTLS to database, search, storage, or other services as supported and required by policy.

### 9.3. Identity, Permissions, and Secrets

- Connect LDAP/Active Directory/SSO using supported configurations and assign an owner.
- Apply least privilege to global/project/repository permissions and admin roles.
- Protect personal HTTP access tokens, project/repository HTTP access tokens, SSH keys, and webhook secrets.
- Do not use personal accounts as long-lived service identities for CI or integrations.
- Store secrets in a secret manager or secured configuration; avoid committing them to repositories, logs, or artifacts.
- Back up encryption keys/configuration alongside the data needed for recovery.
- Maintain a controlled, monitored break-glass account and test the recovery procedure.

### 9.4. App and Plugin Compatibility

Marketplace apps extend functionality but can access data, run code, or alter workflows. Before installing/upgrading:

1. Confirm the app is compatible with the specific **Bitbucket Data Center version**.
2. Identify the vendor, permissions, data read/written, and external services.
3. Evaluate performance/HA, shared storage, database, and upgrade impacts.
4. Test in staging with representative data.
5. Record owner, license, version, support contact, and rollback method.

Do not assume Cloud Marketplace apps are compatible with Data Center; the Data Center-compatible build is required where available.

### 9.5. Patching, Vulnerabilities, and Auditing

Operations teams must monitor security advisories, release notes, and end-of-support announcements. Patch plans must cover:

- Bitbucket application version and dependencies/runtime.
- Operating system, Java, Git, and container/Helm images if used.
- Database engine/driver, OpenSearch, Mesh, and external components.
- Marketplace apps and custom plugins.
- Reverse proxy, load balancer, SSH, TLS certificates, and secrets.
- Runner/CI integrations and webhook receivers.

Bitbucket's audit log helps investigate certain administrative actions, but does not replace database, operating system, reverse proxy, CI, cloud IAM, Mesh, and storage logs. Design correlation IDs/time synchronization for cross-system investigation.

## 10. Capacity Planning and Performance

### 10.1. Measure Workload Before Choosing Node Count

Do not choose application node count solely by total user accounts. Gather:

- Concurrent active users and peak hours.
- Repository count, repo sizes, and refs/branches/tags counts.
- Clone/fetch/push frequency and packfile sizes.
- Git LFS traffic if used.
- PR counts, diff sizes, comments, code reviews, and REST API calls.
- CI polling/webhook volume and build agent counts.
- App/plugin workload, search indexing, and code search queries.
- Monthly/quarterly growth rates, data retention, and backup windows.

### 10.2. Add Application Nodes or Mesh?

| Measured bottleneck | Component to examine |
| --- | --- |
| Web/API, PR UI, REST, request concurrency | Application nodes, JVM, load balancer, session affinity. |
| Git object access, clone/fetch/push latency | Mesh, local disk IOPS, CPU/RAM, and network. |
| Database latency/locks/connections | DB sizing, query health, connection pool, replication. |
| NFS latency or throughput | Shared storage, NFS configuration, migration status to Mesh. |
| Slow search/index lag | OpenSearch nodes, shard/index health, CPU/RAM/disk. |
| Slow pipeline triggers/status callbacks | CI service, webhook receiver, API rate/latency. |

Adding application nodes does not necessarily solve Git storage, database, or search bottlenecks. Each tier must be measured independently.

### 10.3. Platform Support Is Part of the Capacity Plan

Bitbucket Data Center **11.0 was released on December 8, 2026** and is a platform release. The 11.0 **Supported platforms** page lists Java 25, specific database versions, and OpenSearch 2.x/3.x; release notes also state Java 21 was removed from the supported list. This is an example for that version, not a compatibility guarantee for other versions. Before provisioning resources or upgrading:

1. Finalize the target Bitbucket version.
2. Cross-check OS, Java, database, driver, Mesh, OpenSearch, Git client, and storage.
3. Verify app compatibility and plugin dependencies.
4. Check cloud service limits, network throughput, and IOPS.
5. Run load tests matching realistic profiles.

### 10.4. Spare Capacity

If a cluster has N application nodes, sizing must prove sufficient capacity remains when losing one node or while upgrading a node. Similarly, Mesh replication and DB failover must retain sufficient capacity when one node/replica is down. Do not size capacity just barely for normal state with zero headroom.

## 11. Monitoring, Logs, and Day-to-Day Operations

### 11.1. Layers to Monitor

| Layer | Metrics/health to track |
| --- | --- |
| **Load balancer** | Backend health, connection count, latency, 4xx/5xx, TLS expiry. |
| **Application node** | JVM heap/GC, CPU/RAM, thread pools, request latency, errors, node membership. |
| **Database** | Connections, query latency, locks/deadlocks, replication lag, disk, backups. |
| **Shared storage** | Mount state, IOPS, latency, throughput, inodes/disk, NFS errors. |
| **Mesh** | Node availability, replica health, disk/CPU/RAM, Git operation latency. |
| **OpenSearch** | Cluster health, indexing lag, disk/shards, query latency, rebuild status. |
| **Pipelines/CI** | Webhook delivery, queue delay, build status callbacks, credential expiry. |
| **Security** | Login failures, admin changes, access anomalies, app changes, vulnerability advisories. |
| **Backup/DR** | Last successful snapshot, replication lag, restore tests, RPO/RTO evidence. |

### 11.2. JMX and Application Metrics

Bitbucket Data Center supports JMX metrics to monitor JVM/application health. A JMX exporter with Prometheus or another APM can be used as configured. From Bitbucket 8 onward, Git operations are processed through a Mesh sidecar per documented architecture; therefore, complete monitoring requires observing **both the application process and the Mesh sidecar/process** where applicable.

JMX is a sensitive administration/monitoring interface. If enabling remote JMX:

- Enable authentication and protect the password file.
- Restrict network access to monitoring hosts.
- Use TLS where appropriate.
- Do not expose JMX ports to the Internet.
- Protect metrics endpoints because metadata can reveal infrastructure details.

### 11.3. Logs and Correlation

Collect logs centrally under controlled access from:

- Bitbucket application nodes.
- Mesh nodes.
- Reverse proxy/load balancer.
- Database and OpenSearch.
- OS/kernel, filesystem/NFS, and network.
- CI server/webhook receivers.
- Identity provider and privileged access.

Time synchronization is critical for timeline correlation. Do not ship logs containing access tokens, credentials, personal data, or source snippets to unapproved observability platforms.

### 11.4. Operational Runbooks

At minimum, maintain runbooks for:

1. Application node unhealthy/failing to join cluster.
2. Abnormal Hazelcast cluster membership/latency.
3. Load balancer losing backends or TLS certificate nearing expiry.
4. Database failover, connection pool exhaustion, or slow queries.
5. Shared home/NFS mount errors or storage nearing full.
6. Mesh node disconnected/unhealthy replicas.
7. OpenSearch down or index needing rebuild.
8. Webhook/CI integration failing to receive events.
9. Backup restore and DR failover/failback.
10. Upgrade/rollback and app compatibility issues.

## 12. Upgrades, Changes, and Compatibility

### 12.1. Before Upgrading

1. Identify current version and target version.
2. Review **Supported platforms**, end-of-support announcements, and version-specific upgrade notes.
3. Verify Java, Git, database, OpenSearch, Mesh, and operating system.
4. Verify Marketplace apps/custom plugins compatibility.
5. Run Support Tools/Log analyzer and resolve outstanding issues.
6. Back up database, shared home, Mesh homes, and encryption/configuration keys in full.
7. Perform a test restore of backups in staging.
8. Test the upgrade on staging with representative data/apps.
9. Define change window, owner, rollback criteria, and user communications.

### 12.2. Bounded Rolling Upgrades

Atlassian supports **zero-downtime rolling upgrades** for certain **bug-fix updates** on multi-node Data Center clusters. The process upgrades one node at a time while remaining nodes serve users, via upgrade mode under appropriate conditions.

**Do not apply rolling upgrades to all upgrade types.** Feature/platform/major upgrades may require downtime and migration steps. Follow the exact upgrade guide for the target version; do not infer from a bug-fix upgrade example that major version upgrades are also zero-downtime.

### 12.3. Marketplace Apps and Custom Integrations

Upgrading Bitbucket can affect API behavior, plugin compatibility, bundled libraries, Java/runtime, and integrations. For example, Bitbucket 11.0 is a platform release on Atlassian Data Center Platform 9, requiring Java 25 and changing how apps package dependencies; apps relying on runtime plugin transformation may be disabled on upgrade. You must:

- Inventory all apps and custom plugins.
- Check compatible versions in Atlassian Marketplace/vendor docs.
- Test PRs, clones, search, webhooks, CI, authentication, and custom REST integrations in staging.
- Remove or upgrade incompatible apps per the change plan.
- Keep backups and rollback plans for app/configuration state.

### 12.4. Architectural Changes

Changes such as migrating Git repositories to Mesh, switching NFS, changing databases, replacing reverse proxies, or migrating data centers require dedicated projects:

- Dependency map and data inventory.
- Before/after performance baselines.
- Data consistency and replication plans.
- Backup/restore/failback.
- Security review and network rules.
- Staging migration rehearsal.
- Maintenance window, owner, and rollback criteria.

Do not change multiple infrastructure layers in the same change if root causes cannot be isolated during an incident.

## 13. System Integrations in Data Center Environments

### 13.1. Identity and User Directories

Bitbucket Data Center can integrate with identity providers/directories using supported configurations. The organization must manage:

- User/group provisioning and deprovisioning.
- SSO/LDAP/AD connectivity, certificates, and failover.
- Admin privileges and break-glass access.
- Group synchronization, nested groups, and mapping.
- Auditing when users/groups/permissions change.

An identity provider outage can disrupt new logins even while the application cluster remains healthy; treat it as a separate dependency.

### 13.2. CI/CD and Build Agents

Bitbucket Data Center integrates with Bamboo, Jenkins, and other CI systems via plugins, Application Links, webhooks, or REST APIs. The platform team must control:

- Credentials/service identities used by CI.
- Network paths from CI to Bitbucket and artifact registries.
- Webhook signing/validation and retry/idempotency.
- Build status callbacks targeting the exact commit SHA.
- Runner/agent host isolation, patching, and cleanup.
- Secrets injection, log redaction, and permission boundaries.

**Do not confuse Bitbucket Cloud Pipelines with built-in Data Center CI.** If the organization uses an external CI service, that service has its own lifecycle, licensing, backups, and operational responsibilities.

### 13.3. Webhooks, REST API, and External Services

Webhook receivers can process PR events, push events, or build events. When operating them:

- Subscribe only to required events.
- Use HTTPS and secret/signature validation per documentation.
- Validate payloads, repositories, event types, and duplicate deliveries.
- Restrict API permissions for bot/receiver accounts.
- Log audit trails and never log credentials.
- Implement retry/backoff and dead-letter/reconciliation plans.

External integrations such as Jira, artifact registries, secret managers, email, security scanners, or code quality tools must be tracked in a service catalog with an owner and offboarding process.

## 14. Self-Managed Responsibility Matrix

| Team | Primary responsibilities | Evidence to retain |
| --- | --- | --- |
| **Platform/Infrastructure** | VMs/containers, OS, app nodes, load balancer, DNS, cluster network, storage connectivity. | Topology, config versions, capacity, change tickets, node health. |
| **Database team** | DB engine/version, HA, backup, restore, connection pool, replication, query health. | DB support matrix, backup/restore evidence, failover tests. |
| **Storage/Mesh team** | Shared home/NFS, Mesh nodes, disk, IOPS, replica health, snapshots. | Storage map, replica status, capacity and restore evidence. |
| **Security/IAM** | TLS, IdP, admin access, firewall, vulnerability response, secrets, audit. | Access reviews, security findings, certificates, incident reports. |
| **Bitbucket application admin** | Projects/repos, permissions, branch policies, apps, settings, upgrade compatibility. | App inventory, config exports, admin audit, and release notes. |
| **CI/CD owner** | Bamboo/Jenkins/other CI, webhooks, runners, build agents, secrets, and callbacks. | Pipeline logs, runner inventory, integration tests, credential rotation. |
| **SRE/Operations** | SLOs, monitoring, alerting, incident coordination, runbooks, DR exercises. | Dashboards, alerts, postmortems, RTO/RPO exercise results. |
| **Developer/team owner** | Repo ownership, PR workflow, code review, branch discipline, and release readiness. | CODEOWNERS/reviewer mapping, PR approvals, build status, and release records. |
| **Vendor/app owner** | Marketplace app support, licensing, compatibility, vendor incidents. | Vendor SLAs, app compatibility matrix, renewals, and exit plans. |

A smaller setup may have one person wearing multiple hats; what matters is that **every responsibility has an owner**, with no gaps where "everyone assumes another team handles it."

## 15. Licensing, Product Lifecycle, and Long-Term Planning

### 15.1. Atlassian Data Center Policy Update

Atlassian announced an end-of-life roadmap for many Data Center products on **March 28, 2029**. However, the official page explicitly states **Bitbucket Data Center and Bamboo Data Center are exceptions: these two products will not reach end of life at the 2029 milestone**. Existing Bitbucket/Bamboo Data Center customers can choose to renew into a **Bitbucket Hybrid License** when their current subscription ends, enabling use of Bitbucket Data Center, Bamboo Data Center, and Bitbucket Cloud; running Data Center environments are preserved without needing to migrate data just to change licenses. Eligibility and renewal terms should be verified with an Atlassian account representative. Organizations should:

1. Verify current subscriptions and existing-customer eligibility.
2. Discuss Hybrid License and actual terms with an Atlassian account representative.
3. Evaluate continuing self-managed repositories/build environments.
4. Consider Cloud to leverage new capabilities and Cloud/Data Center connectivity where appropriate.
5. Build a roadmap covering licensing, support, apps, integrations, compliance, and operational skills.

**Do not apply Jira/Confluence Data Center's general EOL date to Bitbucket Data Center.** Nor should you assume this exception exempts the organization from managing subscriptions, security updates, app compatibility, and supported platforms.

### 15.2. Cloud, Data Center, or Hybrid?

| Consideration | Self-managed Data Center | Bitbucket Cloud | Hybrid |
| --- | --- | --- | --- |
| Infrastructure | Organization operates it. | Atlassian operates the service. | Combines both models per need. |
| Environment control | High, accompanied by operational responsibility. | Configured within Cloud service boundaries. | Can keep repositories/build environments requiring self-management. |
| HA/backup | Organization designs and tests. | Provided per Atlassian service and SLAs. | Each part has its own operational model. |
| Integrations | Self-managed apps/plugins and systems. | Cloud apps/connectors and SaaS services. | Must manage identity, data flow, and integration boundaries. |
| New capabilities | Depends on Data Center releases and app support. | Receives Cloud features per roadmap. | Can access Cloud features alongside self-managed deployments. |

This is an evaluation framework, not a conclusion that Cloud or Data Center is always better. Choose based on data residency, regulatory requirements, network, integrations, availability, total cost, support, and operational team capacity.

## 16. Practical Scenario: Losing One Application Node vs. Losing Storage

### 16.1. Context

A hypothetical organization operates:

~~~text
Bitbucket Data Center: 11.0 (example)
Application nodes: bb-app-01, bb-app-02, bb-app-03
Load balancer: bb-lb.internal.example
Database: PostgreSQL primary/standby (single writer)
Shared home: NFS storage
Mesh: enabled for selected repositories
Search: remote OpenSearch cluster
CI: Jenkins
~~~

### 16.2. Incident A — Application Node 02 Stops

**Symptoms:** bb-app-02 health check fails; the load balancer stops sending requests to that node; users can still access Bitbucket.

**Analysis:**

1. Verify remaining nodes are still in the cluster on the same version.
2. Verify DB, shared home, Mesh, and OpenSearch remain operational.
3. Check load balancer connection draining/health checks.
4. Check whether remaining capacity handles the load.
5. Inspect logs/JVM/GC/network on the failed node.

**Remediation:** Repair the node in isolation, verify local home/config/clock/cluster membership, and only then return it to the pool. Do not fail over to the DR site if the outage is isolated to one application node and HA is working properly.

### 16.3. Incident B — Shared Storage Disconnects

**Symptoms:** Multiple application nodes report filesystem errors; repositories not yet migrated to Mesh become inaccessible; some requests may fail even though app processes remain running.

**Analysis:**

1. Check the NFS server, mount state, network, and file locks.
2. Identify which repositories reside on shared home and which reside on Mesh.
3. Check that the DB is healthy, but do not conclude data integrity solely because the database is up.
4. Halt write operations if corruption risk exists per the runbook.
5. Verify snapshot/replica consistency before restoring.

**Remediation:** Restore storage per procedure, verify repository integrity and related services. Do not use rsync on actively written Git data to create temporary copies.

### 16.4. Incident C — Total Loss of Primary Site

**Symptoms:** Application nodes, database, or shared storage become unreachable due to a data center outage.

**Analysis:** This is a DR scenario. Same-site HA cannot resolve it. The incident commander activates cold standby per RTO/RPO, verifies consistency of DB/shared home/Mesh homes, starts standby, and switches endpoints.

### 16.5. Lessons Learned

| Incident | Handling layer | What not to do |
| --- | --- | --- |
| Loss of one app node | HA/load balancer. | Spin up the entire DR site unnecessarily. |
| Loss of shared storage | Storage HA/restore. | Assume DB backup alone is sufficient. |
| Loss of one Mesh node | Mesh replica health/capacity. | Manually delete or rebuild repositories before checking replicas. |
| Loss of search server | Search HA/index rebuild. | Restore search indexes instead of repositories/database. |
| Loss of entire site | DR failover. | Allow primary and standby to accept writes simultaneously. |

## 17. Lab Exercise: Designing a Bitbucket Data Center Lab

### 17.1. Objectives and Scope

Design a lab architecture for a hypothetical organization with:

~~~text
Project / business unit: engineering
Developers: 120
Repositories: 350
Source data: 2 TB (hypothetical)
CI: Jenkins
Database: supported external PostgreSQL
Availability target: 99.9% (hypothetical target)
RPO target: 15 minutes (hypothetical)
RTO target: 2 hours (hypothetical)
Deployment: Bitbucket Data Center
~~~

This is a **design exercise**, not requiring a production installation. Do not use internal secrets or real license keys. If an authorized sandbox environment is available, operate only within lab permissions and change windows.

### Part A — Draw the Architecture

1. Draw the load balancer/reverse proxy and DNS endpoint.
2. Choose initial application node count and explain why.
3. Choose an external database and describe HA/backup.
4. Choose a shared home filesystem.
5. Decide whether to use Mesh; explain where Git data resides.
6. Choose remote OpenSearch and an HA/rebuild strategy.
7. Draw network boundaries: user edge, application, cluster, data, management.
8. Mark potential single points of failure.

### Part B — Data Mapping

Complete the table:

| Data | Location | Backed up? | DR replication? | Owner |
| --- | --- | --- | --- | --- |
| Unmigrated Git repositories | Shared home | Yes | Yes | Storage/platform |
| Migrated Git repositories | Mesh node homes | Yes | Yes | Mesh/platform |
| PRs/comments/users/permissions | Database | Yes | Yes | DBA |
| Plugins/config/attachments | Shared home | Yes | Yes | Bitbucket admin |
| Encryption keys/config | Shared home secure paths | Yes, strictly protected | Yes | Security/platform |
| Search index | OpenSearch | Strategy-dependent; rebuildable | Optional | Search/platform |
| Node logs/cache/temp | Local home | Per log policy | Not primary source data | Operations |

### Part C — Set HA/DR Objectives

1. Distinguish same-site HA from cross-region DR site.
2. Define RPO/RTO based on business impact.
3. Propose DB replication, shared home snapshot replication, and Mesh home replication.
4. Choose a backup strategy (Zero Downtime Backup or DIY) suited to the filesystem/database.
5. Define failover/failback, who is authorized to declare disaster, and split-brain prevention.
6. Schedule restore tests and DR exercises.

### Part D — Security and Operational Ownership

1. List required ports/flows, especially HTTP(S), SSH/TCP, DB, NFS, Hazelcast, and OpenSearch.
2. Assign who manages TLS, IdP, secrets, admin access, and patching.
3. Set up monitoring for app, DB, NFS, Mesh, search, and CI.
4. Draft runbooks for app node failure, database failover, storage outage, and site disaster.
5. Define Marketplace app compatibility and upgrade gates.

### Part E — Simulated Testing

| Scenario | Question | Evidence to prove |
| --- | --- | --- |
| App node down | Does the LB remove the failed node? | Remaining nodes serve requests; alert fires. |
| DB failover | Does the DB replica have recent enough data? | Application reconnects and PR metadata is verified. |
| NFS unavailable | Are unmigrated repos impacted? | Recovery/consistency plan exists. |
| Mesh node down | Do remaining replicas serve the repo? | Git read/write per policy and replica repair. |
| OpenSearch down | Which features are affected? | Search degraded; core Git/PR behavior verified separately. |
| Primary site down | Does standby have sufficient data? | RPO/RTO measured via rehearsal. |

Do not intentionally shut down production databases, filesystems, or application nodes for this exercise. Diagrams, test environments, or tabletop exercises may be used; mark **EXPECTED ONLY** if not executed.

### Part F — Report Template

~~~text
Bitbucket version / supported platform matrix: ...
Deployment model: single node / cluster / Kubernetes / cloud template
Application nodes and N-1 capacity: ...
Load balancer / TLS / SSH traffic: ...
Database engine/version/HA owner: ...
Shared home filesystem / NFS version: ...
Mesh enabled / repositories migrated: ...
Remote search engine/version/HA: ...
Network segmentation / Hazelcast access: ...
CI/CD integration and service owners: ...
Backup strategy and protected data sources: ...
Encryption keys/configuration backed up: PASS / FAIL / NOT RUN
Restore test date/result: ...
DR design / RPO / RTO: ...
Monitoring/JMX/alerts: ...
Marketplace app compatibility: ...
Upgrade plan / rollback criteria: ...
Licensing / Hybrid strategy review: ...
Single points of failure: ...
Risks / owner / remediation due date: ...
Final decision: ready for lab / redesign required / blocked
~~~

### Part G — Completion Criteria

| Criterion | Passed when |
| --- | --- |
| **Architecture** | Correct application nodes, LB, database, shared home, Mesh, and search. |
| **Data mapping** | Accurately identifies data locations and components needing backup. |
| **Network** | Distinguishes user, Git, cluster, database, storage, and search traffic. |
| **HA/DR** | Does not confuse node failover with site disaster recovery. |
| **Backup** | Includes consistent snapshots, encryption keys, and restore tests. |
| **Security** | Network segmentation, TLS, secrets, and app compatibility have owners. |
| **Operations** | Includes monitoring, runbooks, upgrade plan, and RACI. |
| **Lifecycle** | Understands Bitbucket/Bamboo Data Center policy exceptions and Hybrid License. |
| **Evidence** | Distinguishes observed results from EXPECTED ONLY/NOT RUN. |

## 18. Self-Managed Pre-Production Checklist

- [ ] Lock in exact Bitbucket Data Center version and **Supported platforms**.
- [ ] Choose single node or cluster based on HA/capacity; do not use a cluster solely because of the Data Center name.
- [ ] If clustered, all application nodes run the same version with synchronized clocks/timezones.
- [ ] Load balancer supports HTTP(S), TCP SSH, sticky sessions, and health checks.
- [ ] Only required endpoints are public; app/database/storage/Mesh/search/Hazelcast reside on private networks.
- [ ] Hazelcast port is open only to authorized cluster nodes.
- [ ] Supported external database is sized for connections with HA/backups.
- [ ] Shared home is mounted at the same path/permissions with suitable I/O capacity.
- [ ] If using Mesh, maintain migration inventory, node capacity, replica health, and Mesh backup/DR.
- [ ] If not all repositories are migrated, shared home continues to be backed up as a Git data source.
- [ ] Remote OpenSearch matches a supported version, with monitoring and a rebuild procedure.
- [ ] Local home/shared home/database/Mesh home are distinguished in the data map.
- [ ] Encryption keys/configuration files are backed up with data.
- [ ] Filesystem and database snapshots are consistent; no arbitrary rsync on live Git data.
- [ ] Backups are stored offsite, retained per policy, and restore-tested periodically.
- [ ] RPO/RTO have owners and are rehearsed.
- [ ] TLS/reverse proxy/SSH/IdP/secrets are controlled.
- [ ] Marketplace apps/plugins are compatible with the exact version.
- [ ] CI/CD/webhooks/runners have service owners, secret policies, and auditing.
- [ ] Monitoring covers app, DB, NFS, Mesh, search, LB, CI, and security events.
- [ ] Upgrade plan includes staging tests, backups, rollback criteria, and a maintenance window.
- [ ] Incident runbooks exist for node failure, DB/storage/search outages, and DR.
- [ ] Clear RACI exists across platform, DBA, storage, security, app admin, CI, and SRE.
- [ ] Licensing/Hybrid strategy is reviewed against current contracts.

## 19. Key Takeaways

- **Bitbucket Data Center is a self-managed model**: the organization operates the application, database, storage, network, search, backups, security, monitoring, and upgrades.
- It can run as a **single application node** or a **multi-node cluster**; an active/active cluster supports HA and application scaling.
- Cluster architecture typically includes a **load balancer, application nodes, external database, shared home, and remote search**; Bitbucket Mesh can separate Git repository storage into a distributed/replicated tier.
- **Local home** stores logs/cache/temp; **shared home** keeps configuration/plugins/attachments and unmigrated repositories; **Mesh node homes** store migrated repositories; the database stores PRs/users/permissions/metadata.
- The load balancer needs HTTP(S), TCP SSH, and sticky sessions; application nodes need identical versions, synchronized clocks, and high-speed networking.
- **Hazelcast** handles cluster communication; default port 5701 must be restricted to authorized nodes only.
- Bitbucket Data Center requires supported external database and remote search server versions; search indexes can be rebuilt, whereas database/Git storage are primary data.
- **HA is not DR**: an app cluster does not automatically protect against total site loss or backup corruption. DR requires consistent replication of shared home, database, and Mesh homes if used.
- Backups must include encryption keys/configuration; restore tests are stronger evidence than a green backup job alone.
- Zero-downtime rolling upgrades apply only to certain bug-fix updates on multi-node clusters; major/feature upgrades require dedicated procedures.
- Bitbucket Data Center and Bamboo Data Center are exceptions in Atlassian's general EOL announcement: they **do not reach end of life in 2029**; existing customers have a Bitbucket Hybrid License path per Atlassian terms.
- Self-managed deployments succeed only when every component has clear **owners, monitoring, runbooks, backup/restore, and lifecycle plans**.

## Official References

- [Atlassian — Install Bitbucket Data Center (11.0)](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html)
- [Atlassian — Supported platforms (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Atlassian — Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html)
- [Atlassian — Clustering with Bitbucket](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html)
- [Atlassian — Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1216582989.html)
- [Atlassian — Set up and configure Mesh nodes](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1188783367.html)
- [Atlassian — Install and configure remote OpenSearch (11.0)](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-1115664379.html)
- [Atlassian — Data recovery and backups](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Atlassian — HTTP access tokens (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html)
- [Atlassian — Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html)
- [Atlassian — Upgrade Bitbucket Data Center (11.0)](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html)
- [Atlassian — Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html)
- [Atlassian — Upgrade Bitbucket without downtime (10.5)](https://confluence.atlassian.com/bitbucketserver/upgrade-bitbucket-without-downtime-1038780379.html)
- [Atlassian — Monitor application performance](https://confluence.atlassian.com/bitbucketserver/monitor-application-performance-1167692894.html)
- [Atlassian — Proxy and secure Bitbucket](https://confluence.atlassian.com/bitbucketserver/proxy-and-secure-bitbucket-1680279253.html)
- [Atlassian — High availability for Bitbucket](https://confluence.atlassian.com/bitbucketserver/high-availability-for-bitbucket-776640137.html)
- [Atlassian — Data Center End of Life and Bitbucket Hybrid License](https://www.atlassian.com/licensing/data-center-end-of-life)