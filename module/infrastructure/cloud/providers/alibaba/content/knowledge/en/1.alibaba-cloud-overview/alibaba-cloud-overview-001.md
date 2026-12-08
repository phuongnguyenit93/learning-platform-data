# Role of Alibaba Cloud in Application Architecture

## 1. The Big Picture

A modern application is more than just source code. For users to access it reliably, an application also needs compute to run services, networking, storage, databases, access control, deployment mechanisms, monitoring, backups, and incident response procedures. **Alibaba Cloud** provides cloud computing services to build and operate those components.

Within the scope of **CLOUD_PROVIDERS_ALIBABA**, the goal is to understand how to organize applications on Alibaba Cloud, from accounts, Resource Access Management (RAM), Virtual Private Cloud (VPC), Elastic Compute Service (ECS), Object Storage Service (OSS), and databases to containers, serverless, events, security, scalability, observability, and cost control. This lesson focuses on the foundational question: **Where does Alibaba Cloud sit in application architecture, what problems does it solve, and which decisions still belong to the development team?**

After this lesson, learners can:

- Distinguish application responsibilities from infrastructure capabilities and services provided by Alibaba Cloud.
- Map an architectural requirement such as load balancing, data storage, asynchronous processing, or incident recovery to the appropriate service group.
- Sketch the path of a request from users to the application, database, and observability system.
- Explain the trade-offs between ECS, containers, and serverless; and between scalability, availability, security, and cost.
- Propose a starter architecture that can be deployed, measured, and evolved according to real-world needs.

### 1.1. From Business Requirements to Technical Components

Suppose an online store needs to provide product APIs, a shopping cart, order placement, and image uploads. Business requirements typically translate into technical needs as follows:

| Application Requirement | Architectural Need | Example Capability on Alibaba Cloud |
|---|---|---|
Customers access the website/API | Routing, domain name, TLS, traffic balancing | DNS, Application Load Balancer (ALB), CDN/WAF when appropriate |
Run the backend continuously | Compute capacity and deployment | ECS, Container Service for Kubernetes (ACK), Serverless App Engine (SAE) |
Store orders with transactional consistency | Relational database and backup | ApsaraDB RDS or an appropriate database service |
Store uploaded images and files | Scalable object storage | OSS |
Reduce load from frequent queries | Caching | Tair or a compatible cache service |
Send notifications after order placement | Messaging, event-driven processing | Message Queue for Apache RocketMQ, Message Service (MNS), EventBridge |
Authorize users and services | Identity, access policies, credentials | RAM, RAM roles, Security Token Service (STS) when needed |
Track errors and performance | Metrics, logs, traces, alerts | CloudMonitor, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS) |
Recover from failures | Redundancy, backup, recovery procedures | Multi-availability-zone design, HA/backup features of the chosen service |

This is a **capability map**, not a mandatory shopping list of services. Each service should only appear when there is a requirement that proves its benefit.

## 2. Architectural Role of Alibaba Cloud

### 2.1. Infrastructure Layer for Applications

In a self-managed data center, the engineering team must prepare servers, networking, disks, power, and system software. On Alibaba Cloud, they can provision resources on demand via the management console, APIs, or Infrastructure as Code (IaC). For example:

- **Region** is the geographic area where resources are deployed; its location affects latency, data residency requirements, and disaster recovery scope.
- **Zone (Availability Zone)** is an isolated infrastructure domain within a region; using multiple zones can reduce the impact of a single-zone failure if the entire dependency chain is designed appropriately.
- **VPC** defines a private network space; **vSwitch** partitions the network per zone, supporting resource placement and connectivity policies.
- **ECS** provides virtual machines to run the operating system, runtime, application, and tools chosen by the operations team.
- **Cloud Disk** provides block storage attached to compute resources; **OSS** stores objects such as images, documents, and exported reports.

Alibaba Cloud helps provision and manage the underlying infrastructure platform; the team building the application still decides the service structure, data policies, release workflows, authorization model, and reliability targets.

### 2.2. Platform Layers and Managed Services

Not every workload requires operating virtual machines yourself. For example, a team can use RDS to reduce database administration workload or use a managed container service to focus on the application. The level of control and operational responsibility varies by deployment model.

| How the Application Runs | What the Development Team Typically Controls | When to Consider | Main Trade-off |
|---|---|---|---|
**ECS** | OS, runtime, processes, patches, deployment configuration | Legacy applications, deep customization requirements, specialized software | High control, but heavy self-operation |
**ACK (Kubernetes)** | Images, manifests, workloads, application resources and policies | Multiple containerized services, need for the Kubernetes ecosystem | High flexibility, but more complex architecture/operations |
**SAE** | Application code, configuration, runtime resources, release strategy | Web/API services wanting to reduce container infrastructure management overhead | Less low-level platform control |
**Function Compute** | Functions, event triggers, execution configuration | Event-driven tasks, short-lived processing, or variable traffic | Subject to service execution limits, invocation model, and billing model |

A single system can combine multiple models: main APIs running on SAE/ACK, image transformation tasks running on Function Compute, and specialized batch jobs running on ECS. Choose technology based on workload characteristics and team capability, not on how new a product is.

### 2.3. Cross-Cutting Capability Layers

Application architecture also involves cross-cutting concerns:

1. **Identity and permissions:** who can create resources, deploy applications, read data, and call service APIs.
2. **Connectivity:** the path from the Internet to the application, from the application to the database, and from the system to external services.
3. **Observability:** knowing what is happening, where, who is affected, and why.
4. **Continuity:** risk distribution, backups, recovery, and failure testing.
5. **Cost governance:** right-sizing provisioning, measuring usage, detecting idle resources, and enforcing budget constraints.

If you only succeed in deploying the backend while ignoring these layers, the system only satisfies functional requirements and is not yet assured of operating safely with real users.

## 3. Reference Architecture for a Web/API Application

The following diagram illustrates a reference option for an e-commerce system. Components such as CDN, WAF, cache, queue, and observability tools are included when corresponding needs exist. The diagram does not imply that all services must reside in the same subnet or serve as a substitute for actual network configuration.

```mermaid
flowchart TB
    U["Web / Mobile Users"]
    EDGE["DNS, CDN, WAF (when needed)"]
    LB["ALB - HTTP/HTTPS Entry Point"]
    U --> EDGE --> LB

    subgraph REGION["An Alibaba Cloud Region"]
        subgraph VPC["Application VPC"]
            subgraph ZA["Zone A"]
                APP_A["Application - Replica A"]
            end
            subgraph ZB["Zone B"]
                APP_B["Application - Replica B"]
            end
            DB[("RDS - Transactional Data")]
            CACHE[("Cache - when needed")]
            MQ["Queue / Events"]
            WORKER["Background Worker"]
        end
        OSS[("OSS - Images and Files")]
        OBS["Metrics / Logs / Traces"]
    end

    LB --> APP_A
    LB --> APP_B
    APP_A --> DB
    APP_B --> DB
    APP_A -. "fast lookup" .-> CACHE
    APP_B -. "fast lookup" .-> CACHE
    APP_A --> MQ
    APP_B --> MQ
    MQ --> WORKER
    APP_A --> OSS
    APP_B --> OSS
    APP_A -. "telemetry" .-> OBS
    APP_B -. "telemetry" .-> OBS
    WORKER -. "telemetry" .-> OBS
```

**Explanation of the main flow:**

1. Users send requests via a domain name. The edge layer can distribute static content via CDN, apply WAF to web traffic, and forward dynamic requests to ALB.
2. ALB routes requests to healthy application replicas according to load-balancing rules. Health detection requires configuring health checks and deploying enough replicas.
3. The application executes business logic, reads/writes RDS, and uses cache only when there is a strategy for expiration, refresh, and stale data handling.
4. Product images, invoice files, or data exports can be stored on OSS. The backend generates appropriate access permissions, such as time-limited signed URLs, instead of unintentionally opening public read access.
5. Tasks that do not need to finish within the HTTP request (for example, sending emails, generating thumbnails) are sent via a messaging/event mechanism to workers.
6. Components send metrics, logs, and traces to observability tools; alerting is based on signs of service impact.

The diagram shows two zones for the application tier to illustrate fault tolerance. **The availability of the overall system still depends on the actual configuration** of the database, queue, network, DNS, deployment zones, backups, and failover mechanisms. Placing two VMs in two zones does not automatically create a fully fault-tolerant system.

### 3.1. Distinguishing Synchronous and Asynchronous Paths

For product viewing requests, responses must be fast: client → backend → cache/database → client. For order placement requests, recording orders and payments involves business constraints; you should not arbitrarily split them into background tasks without designing consistency first.

A common pattern is:

```text
POST /orders
  -> Authenticate user, validate cart
  -> Write order and event to publish into DB (same transaction)
  -> Return order ID/status to user
  -> Separate process publishes event from outbox to queue
  -> Worker sends notification, updates index, generates reports
```

The **transactional outbox** pattern helps reduce the risk of “order saved but event not published” when the application fails between the two operations. Consumers still need to handle **idempotency** (reprocessing an event does not produce incorrect side effects) and appropriate retry/dead-letter mechanisms. Choose RocketMQ, MNS, or EventBridge according to messaging semantics, integration capabilities, and business requirements; they have different characteristics.

## 4. Choosing Services Based on Architectural Needs

### 4.1. Compute Capacity

The first questions are whether the workload runs continuously or on events, whether it has local state, how much OS control is needed, and whether the team has the capability to operate Kubernetes.

- **ECS:** easy to visualize for a Spring Boot application packaged as a JAR running as a system service or container on a VM. Requires managing patches, monitoring, scaling, and server lifecycle.
- **ACK:** reasonable when multiple microservices are standardized on containers and need orchestration mechanisms such as deployments, service discovery, rollouts, and policies. Requires managing clusters, networking, permissions, and container resources.
- **SAE:** suitable for running Java/web applications and releasing versions while reducing direct cluster management.
- **Function Compute:** suitable for events from OSS, HTTP, or messaging systems, such as generating image thumbnails. Execution time limits, startup behavior, connectivity, and usage-based costs must be evaluated.

**Principle:** start with the simplest operational model that meets SLOs, security, and product constraints; add Kubernetes or microservices only when there is a clear benefit.

### 4.2. Data and Storage

| Data Type | Characteristics to Consider | Selection Direction |
|---|---|---|
Orders, payments, transaction state | Relational, transactional, data constraints, recovery | RDS for the appropriate engine (e.g., MySQL) or an equivalent managed database |
Images, videos, documents, file backups | Objects, metadata, upload/download, storage lifecycle | OSS with bucket policies and lifecycle |
Repeatedly accessed, regenerable data | Low latency, TTL, cache hit rate, cache invalidation | Tair/cache |
Data volumes attached to VMs | Filesystem, block I/O, snapshots, machine attachment | Cloud Disk |
Events and background jobs | Message loss/duplication, ordering, retry, backpressure | Appropriate queue/event system |

Do not replace a transactional database with OSS. OSS stores objects; if you need to query records with transactions and relations, use a database. Likewise, do not treat a cache as the primary source of truth when it can expire or be evicted.

### 4.3. Connectivity and Network Segmentation

A starter network structure typically includes a VPC, vSwitches for application resources, grouped access rules, and outbound routes when needed. Deployment mindset:

- Expose only entry points that genuinely need Internet access (e.g., ALB or protected endpoints).
- Prefer private connectivity for the backend, database, and cache; restrict security groups by port, source, and function.
- Grant Internet egress only to components that need to call external services; control routing paths and NAT/egress costs.
- Identify which services reside inside a VPC, which have their own endpoints/APIs, and their corresponding authorization mechanisms; **do not assume every service is a machine inside a subnet**.
- Verify cross-zone/cross-region connectivity, routes, DNS, access policies, and timeouts with actual testing.

A database with a private endpoint still requires credentials and access control. Network segmentation is only one layer of defense.

## 5. Security and the Shared Responsibility Model

The cloud provider operates the infrastructure layers of a service; the customer is responsible for configuring and using the service properly. The division of responsibility shifts across ECS, managed databases, or serverless.

| Area | What Alibaba Cloud Provides/Manages Depending on Service | What the Application Team Must Decide and Verify |
|---|---|---|
Physical infrastructure and service platform | Data centers, underlying servers, platform components within service scope | Choose region, redundancy architecture, appropriate service tier |
Resource access | RAM, roles, policies, STS, and authentication mechanisms | Principle of least privilege; account lifecycle, approvals, auditing |
Network and perimeter protection | VPC, security groups, load balancers, WAF, and security services | Network segmentation, ingress/egress configuration, TLS, rule verification |
Data | Encryption, backup, and snapshot capabilities depending on service | Data classification, key management, retention, recovery, read/write permissions |
Application | Runtime and execution platform depending on model | Preventing auth/authz flaws, testing, dependency management, secret handling |

In a practical environment, apply at minimum:

1. Use personal identities and **RAM roles** for workloads when supported; avoid hard-coding AccessKeys in source code, images, or committed files. Use short-lived credentials when appropriate.
2. Grant permissions by required resources and actions: an image upload service does not need administrative permissions over all of OSS.
3. Enable HTTPS at entry points, protect APIs with application authentication/authorization, and minimize the attack surface.
4. Do not expose RDS, cache, or server management ports publicly without a carefully reviewed requirement.
5. Handle secrets through an appropriate secrets management mechanism; apply rotation and limit logging of sensitive contents.
6. Generate and inspect audit logs for administrative actions; configure alerts for permission changes or unusual access.

A common mistake is granting global OSS permissions to an application that only needs to write to the `product-images/` prefix. A minimal policy must specify the exact bucket, actions, and required path/resource; the concrete policy structure must be verified against the actual deployment service and account.

## 6. Availability, Scaling, and Incident Recovery

The cloud can provision resources elastically, but an application can only scale if its architecture supports it.

**Horizontal scaling:** for stateless APIs, run multiple replicas behind a load balancer. Sessions should be stored in a shared store or handled with an appropriate token design; do not rely on sessions held only in a single machine's RAM. Configure health checks, timeouts, graceful shutdown, and connection limits so scaling does not drop in-flight requests.

**Data scaling:** upgrading RDS specs may help early on, but poor queries, missing indexes, long-running transactions, or misconfigured connection pools still cause bottlenecks. Consider caching, read replicas, or separating query workloads after collecting measurements. Read replicas may exhibit replication lag; do not use them for flows that require reading newly written data immediately unless designed for it.

**Multi-zone redundancy:** place compute replicas across multiple zones and choose the database/service HA mode according to the required availability level. Verify that each zone has sufficient capacity to continue serving when one zone fails. Do not assume load balancers, databases, or every component have HA automatically just because they run on the cloud.

**Recovery and data loss:** define in advance:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, measured in time.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore functionality.

For example, `RPO ≤ 15 minutes` and `RTO ≤ 2 hours` are **hypothetical exercise targets**, not default commitments from Alibaba Cloud. You may only claim these targets are met when backup schedules, replication mechanisms, runbooks, and restore drills prove them.

For region-wide incidents, a multi-region design brings challenges around data replication, DNS/routing, secrets, write ordering, and cost; do not deploy it just to “meet a standard” when there is no business requirement.

## 7. Observability and Operations

In operations, the key question is not just “is the machine running?” but “can users place orders?”

| Signal | Example Metrics | Decisions Supported |
|---|---|---|
Traffic | Requests/second, transaction count, queue depth | Capacity forecasting, scaling |
Latency | Endpoint p50, p95, p99; DB query time | Finding bottlenecks, setting SLOs |
Errors | HTTP 5xx rate, timeouts, payment failures, retries | Incident detection and prioritization |
Resources | CPU, RAM, disk IOPS, DB connections, cache hit ratio | Right-sizing, cost optimization |
Background flows | Message age, retry count, failed message count | Identifying backlogs and handling duplicates |
Business | Order success rate, order processing time | Assessing user impact |

**CloudMonitor** is useful for resource metrics and alerting; **SLS** for centralizing and searching logs; **ARMS** can be used for application monitoring and trace analysis depending on integration. Applications should generate correlation/trace IDs across requests and events, write structured logs, and avoid exposing personal information or secrets.

Example of a Spring Boot application configuration that can retrieve database details from the deployment environment:

```yaml
# application.yml - example configuration principle, contains no real secrets
spring:
  datasource:
    url: ${JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Health/metric endpoints must have appropriate access restrictions. Exposing an endpoint does not automatically push metrics to an observability system; you must configure the corresponding library, collection mechanism, or agent. Enabling `prometheus` also depends on the dependencies and Spring Boot Actuator configuration in use.

A minimal operational workflow: controlled deployment → check health and service metrics → alert on SLOs → triage incidents using logs/traces → rollback or fix → conduct post-incident review and update runbooks.

## 8. Cost as an Architectural Dimension

The cloud model makes experimentation and scaling faster, while simultaneously creating many cost drivers. Application cost does not lie solely in server pricing:

| Cost Category | Example Drivers | Control Measures |
|---|---|---|
Compute | ECS, ACK nodes, SAE resources, function invocations | Size according to measured load, cap autoscaling |
Database/cache | Instances, storage capacity, backups, replicas | Configure appropriate capacity, retention, and throughput |
Network | Bandwidth/Internet egress, NAT, cross-zone/cross-region traffic per applicable pricing | Monitor actual traffic, optimize caching and data paths |
Storage | OSS capacity, requests, storage classes, data retrieval | Lifecycle rules, appropriate storage tiers, delete unneeded files |
Observability | Log ingestion, retention, per-service metrics/traces | Purposeful collection, defined retention periods |
Availability | Replicas, redundancy, DR environments | Tie cost to RTO/RPO and business impact |

In the early stages, a moderate-load system can run with a few well-managed components instead of multiple complex clusters. Only when measurements reveal bottlenecks should you decide to scale up, replicate, or split services. Set up tags/labels for environments and owning teams, budgets/cost alerts, and shutdown schedules for test resources where appropriate.

Do not use quoted prices or fixed limits in design documents without checking the **region, configuration, billing method, and pricing date**. Service costs and terms change over time.

## 9. Practical Scenario: Architecture for an E-Commerce Application

Assume the team has a Spring Boot modular monolith with product, account, and order APIs. Users upload product images; confirmation emails can arrive after an order is successfully recorded. Set an **illustrative** set of requirements:

- Promotional campaigns generate traffic several times higher than normal days, with a test target of **200 requests/second**.
- Product read APIs aim for **p95 under 500 ms** under a defined test scenario.
- Order data requires backups and a rehearsed recovery procedure.
- Budget is limited, the operations team is small, and minimizing self-managed components is preferred.

### 9.1. An Explainable Starter Design

1. Choose a region close to most users and compliant with data regulations; establish latency targets through actual measurement.
2. Create a VPC and vSwitches for the application tier; configure security groups to restrict access.
3. Run the backend on **SAE** or a group of **ECS** instances depending on operational experience. Start with a cleanly packaged, replicable application. Consider ACK when Kubernetes requirements genuinely arise.
4. Use **ALB** for HTTP APIs, TLS, and health checks; deploy replicas across multiple zones when SLOs/availability require it.
5. Store orders in **RDS**; enable backup/HA features appropriate to the service tier and verify restore. Use **OSS** for images, avoiding long-term image storage on instance local disks.
6. When email tasks slow down requests, add a queue or event service and worker for background processing, with retry/idempotency mechanisms.
7. Integrate CloudMonitor, centralized logging, tracing, and alerting; collect metrics before adding caching or complex components.

### 9.2. Suggested Deployment Workflow

```mermaid
flowchart LR
    C["Code Commit"] --> T["Tests + Dependency Scan"]
    T --> B["Build Artifact/Image"]
    B --> R["Push Artifact to Appropriate Registry"]
    R --> D["Versioned Deployment"]
    D --> H{"Health, metrics, smoke tests pass?"}
    H -- "Yes" --> P["Open Traffic / Monitor SLOs"]
    H -- "No" --> RB["Rollback, Investigate Logs/Traces"]
```

IaC can describe VPCs, vSwitches, security groups, and managed resources through a code-like review process. The CI/CD pipeline handles building, testing, publishing, and deploying; the release mechanism needs rollback support. Configurations for dev, staging, and production should be separated in terms of permissions, data, and intended use.

### 9.3. Measure Before Tuning

Run load tests with datasets and traffic patterns close to reality. Record total requests/second, error rate, p95/p99, CPU/RAM, DB connections and query times, queue depth, and estimated cost. If p95 misses the target, analyze traces and slow queries before adding instances. If data reads cause high DB load, examine indexes, caching, and query limits. If order placement fails during retries, add idempotency at the API boundary and in workers.

## 10. Common Misconceptions

| Premature Assumption | Correct Understanding |
|---|---|
“Moving an app to the cloud gives you HA automatically.” | HA depends on multi-replica architecture, zones, each service's HA mode, and failover drills. |
“Adding more instances means the database can handle increased load too.” | Databases and downstream services remain shared resources; connection limits and query optimization are needed. |
“Putting data in a VPC makes it secure.” | Identity control, resource permissions, encryption, secrets, and auditing are still required. |
“Serverless requires no operations.” | You still must manage code, configuration, events, quotas, latency, logs, cost, and data. |
“Using as many managed services as possible is always better.” | Each service adds integration complexity, constraints, and cost; choose according to need. |
“OSS, Cloud Disk, and databases are interchangeable storage types.” | They serve object, block/filesystem, and queryable/transactional data respectively. |
“Autoscaling will handle every traffic spike.” | It depends on trigger metrics, startup time, quotas, downstream limits, and stateless design. |
“A successful backup means you have disaster recovery.” | You must test restoration and measure RPO/RTO in simulated scenarios. |

## 11. Design Exercise

**Prompt:** Design an Alibaba Cloud architecture for an ordering application with a Spring Boot API, product images, and confirmation email functionality. Initial traffic is expected to be moderate with short traffic spikes; a three-person team handles both development and operations.

**Deliverables:**

1. A diagram showing region/zones, VPC, Internet entry path, backend, database, object storage, and background job flow if needed.
2. A selection table comparing ECS, ACK, SAE, and Function Compute for each workload, along with rationale and operational responsibilities.
3. An outline of RAM permissions for the deployment pipeline and for image read/write workloads, stating how secrets are handled.
4. At least five metrics or alert signals directly tied to the ordering experience.
5. RPO/RTO assumptions, backup schedule, restore test scenario, and a list of single points of failure to address.
6. Estimates of the main cost *categories*, load test assumptions, and how budget alerts are configured.

**Self-evaluation criteria:** able to explain why each service is present; database is not publicly exposed; retries and connection drops are handled; a scaling plan exists; logs/metrics/traces are included; HA and recovery goals have a verification method. You do not need to use every Alibaba Cloud product to meet the requirements.

## 12. Review Questions

1. Which layers of an application architecture does Alibaba Cloud support? Which layers must the development team still actively design?
2. Why are two backend replicas in two zones not enough to guarantee that an ordering system stays available?
3. Distinguish the roles of ECS, ACK, SAE, and Function Compute with concrete workload examples.
4. When should you choose RDS, OSS, cache, and queue? What happens if these service types are misused?
5. What consistency risk exists when an API writes an order to the DB and immediately sends a message? Which part do transactional outbox and idempotency solve?
6. What are the components of cloud cost beyond servers, and how do you verify cost assumptions?
7. How do you prove p95, RPO, and RTO targets instead of merely writing them in documentation?

Alibaba Cloud serves as the platform providing resources and services to realize architectural decisions. A good design starts from business flows, risks, and measurable targets; only then does it map onto ECS, VPC, OSS, RDS, containers, serverless, event services, and the corresponding operational tools.
