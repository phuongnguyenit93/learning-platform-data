# Public Cloud, Hybrid Cloud, and Multicloud Deployment Models on Alibaba Cloud

## 1. Context and Objectives

When building applications on Alibaba Cloud, the first decision is not merely choosing ECS, ACK, or a database. The architecture team must also determine **where applications and data will run, which environments need to connect, who operates each part, and how the system recovers when a component fails**. That is the cloud deployment model decision.

Within the **CLOUD_PROVIDERS_ALIBABA** module, three models must be distinguished:

- **Public cloud:** using resources and services operated by a public cloud provider; for example, deploying applications, networking, and data on Alibaba Cloud.
- **Hybrid cloud:** combining private infrastructure (an enterprise data center or private cloud) with a public cloud and establishing connectivity, governance, and data exchange mechanisms across environments.
- **Multicloud:** using services from two or more public cloud providers, such as Alibaba Cloud and another provider, for different parts of or the same system.

After this lesson, learners can distinguish the three models; choose an approach matching latency, data, scalability, operational, and cost requirements; sketch architectures with core Alibaba Cloud services; and plan tests for connectivity, security, and fault tolerance.

## 2. Understanding the Foundational Concepts Correctly

### 2.1. Deployment Model Differs from Service Model

The **deployment model** answers which environments resources live in and how those environments link together. The **service model** answers up to which layer the provider manages.

| Perspective | Key Question | Alibaba Cloud Example |
| --- | --- | --- |
| Public / hybrid / multicloud | In which environments and providers does the system run? | A VPC on Alibaba Cloud; a VPC connected to a data center; Alibaba Cloud combined with another cloud |
| IaaS | Who manages virtual machines, OS, and applications? | Elastic Compute Service (ECS) |
| Managed container / app platform | Who manages deployment infrastructure and orchestration? | Container Service for Kubernetes (ACK), Serverless App Engine (SAE) |
| Managed database service | Who manages foundational database operations? | ApsaraDB RDS, PolarDB depending on selection |
| Serverless | Under what model is processing code triggered and scaled? | Function Compute |

A **public cloud** system can still use IaaS VMs, managed services, or serverless. Similarly, **hybrid** and **multicloud** describe how environments are combined without mandating a specific application runtime technology.

### 2.2. Region, Zone, and System Boundaries

Alibaba Cloud organizes many resources by **region** (geographic area) and **zone** (availability domain within a region). Distributing components across multiple zones reduces risk during a single-zone outage, yet **multi-zone does not mean multicloud**; both remain under the same provider. Spanning multiple regions is not multicloud either.

Easily confused concepts:

- **Private cloud** is a cloud environment dedicated under a specific ownership, control, or deployment model; **on-premises** is infrastructure located at an enterprise's physical facility. The two concepts may overlap yet are not strictly identical.
- **Hybrid cloud** emphasizes connectivity and coordination between a private environment and public cloud.
- **Multicloud** emphasizes multiple public cloud providers. An architecture with both a private data center and Alibaba Cloud plus another cloud can be **simultaneously hybrid and multicloud**.
- Resources inside a **public cloud** can still be isolated using VPCs, private networks, and access controls. The label public cloud **does not mean every ECS instance or database must have a public IP**.

## 3. The Public Cloud Model

### 3.1. How It Works

In this model, the enterprise runs workloads primarily on Alibaba Cloud, consumes services on demand, and pays according to each resource's applicable billing model. The provider operates the underlying infrastructure; the customer remains responsible for properly configuring networking, identity, data, OS, and applications within their managed scope.

A typical Java/Spring Boot web application includes:

1. Users access a domain over HTTPS.
2. A load balancer distributes traffic to services running on ECS, ACK, or an appropriate app platform.
3. The application accesses a managed database via private network addressing.
4. Static files and objects are stored in Object Storage Service (OSS) with proper access permissions.
5. Logs, operational metrics, and alerts are centralized for monitoring.

~~~mermaid
flowchart TB
    U[Users] --> DNS[DNS and HTTPS]
    DNS --> LB[Load Balancer]
    subgraph VPC["Alibaba Cloud - VPC"]
        LB --> APP1[Application - Zone A]
        LB --> APP2[Application - Zone B]
        APP1 --> DB[(RDS / PolarDB)]
        APP2 --> DB
    end
    APP1 --> OSS[(OSS)]
    APP2 --> OSS
    APP1 -. Logs / metrics .-> OBS[CloudMonitor / Simple Log Service]
    APP2 -. Logs / metrics .-> OBS
~~~

*This is a logical diagram. Actual multi-zone support, private endpoints, TLS, and availability levels depend on each product, region, and service tier.*

### 3.2. Related Service Groups on Alibaba Cloud

| Need | Representative Services or Mechanisms | Design Points to Watch |
| --- | --- | --- |
| Private networking | Virtual Private Cloud (VPC), vSwitch, route tables, security groups | Segment networks by function; set restrictive default policies |
| Application servers | ECS, Auto Scaling | Patch updates, image configuration, health checks, and scaling |
| Containers / app platform | ACK, SAE | Runtime versions, workload authorization, multi-replica deployment |
| Traffic routing | Appropriate Server Load Balancer services | TLS, health checks, public or internal entry paths |
| Relational data | ApsaraDB RDS, PolarDB | Backups, recovery, availability, private connectivity, and access control |
| Object storage | OSS | Bucket policies, encryption, data lifecycle, least-privilege access |
| Identity and keys | Resource Access Management (RAM), Key Management Service (KMS) | Roles, keys, rotation, and separation of operational duties |
| Observability | CloudMonitor, Simple Log Service | Collection, retention, alerting, and log access permissions |

### 3.3. When Is It Suitable?

Public cloud typically fits when launching new products, needing traffic-driven scaling, wanting faster infrastructure provisioning, or lacking constraints requiring core systems to stay in a private data center. For instance, an e-learning platform can run APIs on ACK, use RDS for business data, and use OSS for learning materials.

Trade-offs to weigh include provider lock-in, security misconfigurations, regional service limits, outbound data transfer costs, and difficulty migrating away from proprietary APIs/services. Good design must reflect actual requirements; **moving everything to the cloud does not automatically yield a secure or fault-tolerant system**.

## 4. The Hybrid Cloud Model

### 4.1. How It Works

Hybrid cloud fits when an enterprise has on-premises systems that must continue running while wanting Alibaba Cloud's scalability and services. For instance, core transactional data remains in the enterprise data center, while the learning portal, APIs, or batch processing run on Alibaba Cloud.

A core requirement is **controlled connectivity** between the two network domains:

- **VPN Gateway**: establishes appropriate VPN connections between the enterprise network and a VPC over underlying network infrastructure. Security, redundancy, and bandwidth must be designed per requirements.
- **Express Connect**: dedicated or partner-mediated connectivity options subject to product terms and locations, typically evaluated when stable, high-capacity links are needed.
- **Cloud Enterprise Network (CEN)** and related routing components: organize connectivity across multiple networks/VPCs within supported product models.

Product names only describe capability groups; never assume a connection has sufficient redundancy, low latency, or end-to-end encryption without checking configurations and service contracts.

~~~mermaid
flowchart LR
    subgraph DC["Enterprise Data Center"]
        LEGACY[Legacy Business System]
        DB0[(Internal DB)]
        EDGE[Edge Device / VPN]
        LEGACY --> DB0
        LEGACY --> EDGE
    end
    EDGE <-->|"VPN / Express Connect"| GATE[Cloud Connection Point]
    subgraph ALI["Alibaba Cloud - VPC"]
        GATE --> APP[Spring Boot API]
        APP --> CACHE[Cache / Supporting Services]
        APP --> OSS[(OSS)]
    end
    APP -. Required business calls .-> LEGACY
~~~

*The application flow back to the legacy system is a logical example. During implementation, define bidirectional routing, TLS termination points, authentication mechanisms, and return paths.*

### 4.2. Key Technical Decisions

**Addressing and routing.** Plan non-overlapping CIDR ranges between the enterprise network and VPC; verify route tables, return paths, NAT when genuinely needed, MTU limits, and intermediate devices. Overlapping IP ranges can allow a tunnel to establish while applications still fail to reach services.

**DNS and service discovery.** Specify which services use internal names, public names, private DNS, or conditional forwarding. Prevent internal service names from accidentally resolving to public endpoints. Test both name resolution directions and both connection directions if business logic requires them.

**Security and identity.** Apply security groups, ACLs, and firewalls per least privilege; authenticate users and workloads across environments, encrypt data in transit as required, and manage secrets properly. Never treat a private link as an excuse to skip application authentication.

**Data and consistency.** Clearly designate the primary write location. For latency-sensitive actions, querying a database across the hybrid link on every request increases latency and introduces failure points. Use business APIs, controlled synchronization, or asynchronous processing instead of relying on chatty remote queries.

**Availability.** The hybrid link becomes a critical dependency. Design redundant paths, health checks, alerts, application degradation behavior when the link drops, and recovery procedures. Two links only provide real redundancy if they do not share a critical single point of failure.

### 4.3. Example: Incremental Modernization

A training system keeps student databases and billing in its data center, while lesson-delivery services must scale during enrollment periods. The engineering team can:

1. Keep sensitive data and billing on-premises in the initial phase.
2. Move lesson-delivery APIs, frontend, and static content to Alibaba Cloud.
3. Establish a VPN or suitable link, restricting cloud apps to calling only authorized internal APIs.
4. Measure latency and error rates of cross-environment calls; add caching, queues, or bounded retries where appropriate.
5. Migrate features gradually once data synchronization, recovery, and rollback plans are tested.

The benefit is limiting simultaneous change scope; the challenge is operating an additional network, identity, and data boundary.

## 5. The Multicloud Model

### 5.1. How It Works

In multicloud, an enterprise uses Alibaba Cloud alongside at least one other public cloud provider. Two patterns are common:

- **Workload splitting:** for example, customer-facing apps run on Alibaba Cloud while data analytics run on another cloud. Systems exchange data via controlled APIs or pipelines.
- **Redundancy or serving the same product across clouds:** deploying corresponding components across multiple platforms with traffic steering, data sync, and recovery strategies.

Using two providers does not automatically deliver high availability: if both applications depend on a single database, the shared point of failure remains intact.

~~~mermaid
flowchart TB
    CLIENT[Users / Clients] --> ROUTE[DNS / Health-Checked Traffic Routing]
    ROUTE --> ALB[Alibaba Cloud: Load Balancer]
    ROUTE --> OLB[Cloud B: App Entry Point]
    subgraph A["Alibaba Cloud"]
        ALB --> AAPP[Stateless API / Services]
        AAPP --> ADB[(Primary Data)]
    end
    subgraph B["Provider B"]
        OLB --> BAPP[Standby API / Services]
        BAPP --> BDATA[(Replica / Recovery Data)]
    end
    ADB -. "Verified Sync / Backup" .-> BDATA
~~~

*This diagram illustrates a redundancy option. Synchronization technology, replication lag, data compatibility, and role-switch capability must be verified per tool, database engine, and provider. DNS steering does not guarantee all open connections switch instantaneously.*

### 5.2. Layers to Design to Avoid Hidden Dependencies

| Layer | Design Questions |
| --- | --- |
| Application | Can it be packaged with the same version and configured per environment? Does it store local sessions or files that create affinity? |
| Infrastructure | Can IaC recreate each environment? How are differing network, load balancer, and identity concepts mapped? |
| Identity and secrets | Is there unified user identity? How are workload permissions, secrets, encryption keys, and audits managed in each cloud? |
| Data | Where is the primary data source? Is sync done via CDC, events, snapshots, or another method? Are duplicates and event ordering handled? |
| Connectivity | Does traffic cross the Internet, VPN, or dedicated links? What are the latency, bandwidth, TLS, and egress cost implications? |
| Observability | Are logs, traces, metrics, and alerts correlated across both providers? |
| Recovery | Who decides failover/failback? Is there a procedure to handle writes occurring during cutover? |

Containers and Kubernetes help standardize **application packaging**, yet do not guarantee full portability of databases, IAM, networking, object storage, or managed services. A multicloud architecture should deliberately choose what to standardize and which provider-specific services are acceptable to use.

### 5.3. Active-Passive and Active-Active

**Active-passive**: the primary cloud serves live traffic; the standby cloud maintains the applications, data, or provisioning capability needed to take over during an outage. This is generally easier to keep transactionally consistent, yet requires checking data freshness, spin-up time, and cutover workflows.

**Active-active**: multiple clouds serve production traffic concurrently. This raises complexity sharply, especially with multi-site writes. Engineering must solve data consistency, write conflicts, session routing, idempotency, and network partitions. Do not claim a system is active-active merely because two Kubernetes clusters are running.

In particular, an application may be active-active at the **read/stateless tier** while still relying on one **primary database**. In that case, writes and overall fault tolerance remain bounded by the data tier design.

## 6. Comparing and Choosing a Model

| Criterion | Public Cloud | Hybrid Cloud | Multicloud |
| --- | --- | --- | --- |
| Operating environment | Centered on one public cloud provider | Private infrastructure + public cloud | Two or more public cloud providers |
| Initial complexity | Typically lower than the other two | Higher due to linking and operating two environments | High due to differing tooling, IAM, APIs, and data |
| On-premises legacy systems | Usually requires migration or separate integration | Fits phased modernization | Does not directly address on-prem needs unless combined with hybrid |
| Avoiding provider lock-in | Requires intentionally designing exit paths | Depends on chosen services and links | Can diversify dependency, though operations are more complex |
| Latency | Good when components are colocated; still depends on users and region | Sensitive to the cloud–on-prem link | Sensitive to cross-cloud traffic and sync |
| Fault tolerance | Can be built multi-zone/multi-region | Must handle failures in both apps and connectivity | Can diversify failure domains, though not automatically |
| Easily overlooked costs | Egress, idle resources, logs, backups | Dedicated links, dual-site ops, data transfer | Cross-cloud egress, data replication, operating two platforms |
| Typical use cases | New services, web/APIs, elastic workloads | Phased migration, integrating internal systems | Leveraging multi-cloud capabilities, explicit redundancy mandates |

This table is a **qualitative assessment**. Actual costs and reliability depend on architecture, region, service agreements, usage volume, and test results.

### 6.1. Decision-Making Process

Start from measurable requirements rather than picking multicloud just to put multiple provider logos on a diagram:

1. **Data constraints:** which systems must stay on-premises? How do storage, processing, backup, and cross-border transfer rules apply?
2. **Application profile:** stateless or stateful, traffic growth rate, batch vs. real-time, legacy system dependencies?
3. **Recovery targets:** what are the RTO (Recovery Time Objective) and RPO (maximum acceptable data loss)? Which failures must be tolerated: instance, zone, region, link, or entire provider?
4. **Team capability:** across how many environments can the team operate networking, CI/CD, IAM, databases, observability, and incident response?
5. **Total cost of ownership:** account for compute/storage, connectivity, egress, licenses, operations, replica storage, backups, recovery drills, and switching costs.

When **no constraint forces keeping on-premises infrastructure** and one provider satisfies technical requirements, public cloud is usually the sensible starting point. When **core systems cannot yet move**, consider hybrid. Choose multicloud only when there is a **concrete benefit or mandate**—such as market reach, specialized service capabilities, or a recovery strategy—backed by matching operational capacity.

### 6.2. Three Scenarios and Illustrative Choices

**Scenario A — New e-learning platform.** The development team needs fast API releases, lecture file storage, and scaling during concurrent student traffic. There is no internal database that must be kept. Choose **public cloud on Alibaba Cloud**, deploy APIs and database in a VPC, consider multiple zones per availability targets, secure OSS, and monitor costs.

**Scenario B — Modernizing an enterprise training system.** Student identities and internal transactions reside in a data center; the learning portal must scale in the cloud. Choose **hybrid**, expose authenticated internal APIs, separate CIDRs, and define behavior when the cloud–on-prem link drops.

**Scenario C — Provider-level redundancy requirement.** A service has an approved mandate to recover on a second cloud with a team controlling data and cutover procedures. Choose **multicloud active-passive** with reproducible application deployments, verified replication/recovery mechanisms, runbooks, and periodic drills. If expected RPO/RTO cannot be met, revise the requirements or design instead of assuming two clouds suffice automatically.

## 7. Designing Cross-Cutting Concerns

### 7.1. Security Under Shared Responsibility

Regardless of model, define who owns each layer. On Alibaba Cloud, customers still manage RAM configuration, OSS bucket permissions, security groups, self-managed OS/app configs, and data protection; exact duties shift by service type.

Apply these practices:

- Separate user permissions, operational accounts, and workloads; avoid long-lived access keys when short-lived role mechanisms fit.
- Open only truly required ports and network sources; keep databases and admin interfaces on private access paths where feasible.
- Encrypt data in transit and at rest per requirements, and manage key and secret lifecycles.
- Centralize audit logs, config checks, and alerts; restrict read permissions on logs holding sensitive data.
- Re-examine responsibility boundaries whenever data, accounts, or APIs cross environments.

### 7.2. RTO, RPO Planning, and Recovery Testing

Suppose an application sets targets of **RPO 15 minutes** and **RTO 60 minutes** for losing the entire primary environment. These are only **exercise assumptions**, not guaranteed capabilities of any service. The design must prove:

- Data can be recovered to a point within the RPO.
- Infrastructure, applications, permissions, DNS, certificates, and external dependencies can operate within the RTO.
- A runbook defines who authorizes failover, step sequences, data validation criteria, and failback plans.
- Real fault drills are executed and recorded, rather than treating backup configuration alone as sufficient proof.

### 7.3. System-Wide Cost

One way to budget:

**Total cost = compute + storage + database + networking/connectivity + outbound data transfer + security/observability + backup/DR + operations/licensing.**

Public cloud can incur egress when sending data to the Internet or external environments. Hybrid adds link costs and on-premises operations. Multicloud can incur data transfer fees from the source cloud plus services, storage, and operations in the target cloud. Therefore, check pricing tables, traffic billing rules, and actual limits per product and region before finalizing a design.

## 8. Architecture Exercise: From Requirements to Diagram

### Prompt

An enterprise operates a Java/Spring Boot learning platform with these requirements:

- Student portal must scale on demand and serve HTTPS traffic.
- Internal transaction records currently live on servers at headquarters.
- The system needs to store lesson documents and monitor errors.
- Operations wants to evaluate a future standby option on a second cloud.

### Step 1 — Decompose Workloads

| Component | Data State | Planned Initial Location | Rationale |
| --- | --- | --- | --- |
| Web and lesson APIs | Mostly stateless | Alibaba Cloud | Easy to scale and run multiple replicas |
| Lecture files | Objects | OSS with dedicated policies | Decouples files from instance lifecycles |
| New application data | Stateful | RDS/PolarDB if appropriate | Needs backups, recovery, and DB authorization |
| Legacy internal transactions | Stateful | Data center | Not yet ready to migrate |
| Telemetry collection | Events/logs/metrics | Selected observability system | Cross-boundary tracking |

This is a **hybrid architecture** because a business dependency on the data center still exists. Later phases may add a second cloud, at which point the architecture will also exhibit multicloud characteristics.

### Step 2 — Network and Data Flow Planning

Use **illustrative**, non-overlapping CIDRs:

| Domain | Example CIDR | Function |
| --- | --- | --- |
| Data center | 10.10.0.0/16 | Legacy transaction systems |
| Alibaba Cloud VPC | 10.20.0.0/16 | Web/API, cache, and DB |
| Future standby cloud network | 10.30.0.0/16 | Used only if multicloud is implemented |

In practice, check partner ranges, other VPCs, container networks, and existing routes; checking just these three lines is insufficient. Map flows: users → public entry → API; API → database via private network; API → internal business APIs over the hybrid link. Every flow must specify principal, port, protocol, authentication mechanism, and logging rules.

### Step 3 — Build a Test Matrix

| Test | How to Execute | Pass Indicator |
| --- | --- | --- |
| Network isolation | Attempt connecting to DB from an unauthorized source | Connection blocked |
| Hybrid link | Call authorized internal API from cloud app and verify return path | Succeeds over intended route with audit trail |
| Link outage | Disconnect hybrid link in a test environment | Bounded timeout, alert fired, graceful degradation works as designed |
| Scaling | Generate load, measure p95 and errors within defined thresholds | Performance targets met |
| Recovery | Restore from backup or fail over to a test standby environment | Measured RTO/RPO meet targets |
| Observability | Trace one request across components | Related logs/traces/metrics and responsible owner are identifiable |
| Cost | Analyze resources by tag, egress traffic, and backups | Monthly estimate and alert thresholds exist |

If exposing a Spring Boot health endpoint, test at the HTTP level from an **authorized network**:

~~~bash
curl --fail --silent --show-error --max-time 5 \
  https://app.example.com/actuator/health/readiness
~~~

This command is illustrative: the readiness endpoint must be enabled and properly configured, certificates must be valid, and access permissions must be restricted. **A single HTTP 200 does not prove an entire hybrid or multicloud system is secure and fault-tolerant.**

### Step 4 — Evaluating Expansion to Multicloud

Before adding a second cloud, answer with measured evidence:

1. Which failure modes in the current hybrid model are not yet addressed by multi-zone or multi-region setups on Alibaba Cloud?
2. Which **data** will the second cloud hold, by what mechanism is it replicated, and who owns conflict-resolution logic?
3. Can the application be rebuilt from source code, images, and IaC without manual steps tied to the old environment?
4. Can traffic be failed over and failed back within RTO/RPO targets? How are DNS caches, open sessions, webhooks, and in-flight jobs handled?
5. Do the incremental benefits justify the operational, data transfer, and recovery-drill costs?

## 9. Common Mistakes

**Confusing multi-zone with multicloud.** Two zones in one region improve fault tolerance for certain scenarios, yet still belong to one provider.

**Assuming a connected VPN means the application works.** The tunnel is only one piece; DNS, return routes, firewalls, certificates, authentication, and performance must be verified separately.

**Putting cross-cloud database queries in the main request path.** Network latency and interruptions can cascade into application failures. Evaluate transaction boundaries, primary write ownership, and asynchronous processing.

**Equating backups with disaster recovery.** An existing backup does not prove applications, permissions, and data can be restored within target objectives.

**Thinking Kubernetes eliminates provider lock-in.** Kubernetes helps package and manage workloads, yet storage classes, load balancers, IAM, databases, and other services still require environment-specific handling.

**Choosing multicloud before defining goals.** Two environments do not guarantee better security or lower cost. Define failure modes, RTO/RPO, data flows, and operators first.

## 10. Design Checklist and Review Questions

Before approving a deployment diagram, the team needs evidence for these items:

- [ ] Every workload has a deployment environment, owner, and rationale for placement.
- [ ] Geographic region, availability zones, data residency rules, and recovery plans are defined.
- [ ] CIDRs, routing, DNS, private/public endpoints, and firewall boundaries are verified.
- [ ] RAM/IAM permissions, secrets management, encryption, and activity auditing have clear ownership.
- [ ] Data read/write flow diagrams, primary data sources, and sync policies exist.
- [ ] RTO/RPO are defined per failure scenario and verified via drills.
- [ ] Operating, backup, and cross-environment data transfer costs are estimated.
- [ ] Deployment, rollback, incident response, and staffing procedures have been practiced.

**Self-assessment questions**

1. Why is an Alibaba Cloud system running across multiple zones still called public cloud rather than multicloud?
2. In a hybrid model, why must both outbound and return paths of connectivity, plus DNS, be tested?
3. If an application runs on two clouds yet both write to a single database, what shared risk remains?
4. Compare RTO and RPO; why does having backups not mean both targets are met?
5. For a new e-learning system with no private infrastructure, what conditions might make multicloud worth considering over single-provider public cloud?

**Answer hints:** (1) Zones are not different providers. (2) Return paths, name resolution, and network policies can fail even while the tunnel is up. (3) The database and its access network remain a single point of failure and potential bottleneck. (4) RPO measures acceptable data loss; RTO measures recovery duration—both must be tested. (5) Explicit mandates for provider-level outage resilience, specialized geographic/service capabilities, or business constraints backed by matching operations and data-sync plans.

Understanding these three deployment models lays the groundwork for learning how to design VPCs, ECS, OSS, databases, containers, serverless, security, observability, and cost optimization on Alibaba Cloud.
