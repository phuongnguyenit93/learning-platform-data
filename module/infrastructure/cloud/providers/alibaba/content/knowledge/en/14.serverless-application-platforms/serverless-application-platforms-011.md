# EDAS and Choosing an Enterprise Application Management Platform on Alibaba Cloud

## 1. Context and Objectives

An e-commerce company operates **shop-api**, **order-service**, **inventory-service**, **payment-adapter**, and data workers. These services may be built in **Spring Boot, Spring Cloud, or Apache Dubbo**, packaged as **JAR/WAR** or container images, running on **ECS** or **ACK**. As service counts grow, developers must solve challenges beyond writing code: shipping new releases, managing environment configs, service discovery, traffic balancing, preventing cascading failures, distributed tracing, access control, and rollbacks.

**Enterprise Distributed Application Service (EDAS)** is a **Platform as a Service (PaaS)** managing application lifecycles and microservice governance on Alibaba Cloud infrastructure. EDAS streamlines running an enterprise application portfolio, yet **is not a server type or serverless runtime replacing every compute product**.

This lesson, **"EDAS and Choosing an Enterprise Application Management Platform,"** sits in **Serverless and Application Platforms** within **CLOUD_PROVIDERS_ALIBABA**. The goal is applying module knowledge—accounts, RAM, VPC, ECS, OSS, RDS, containers, serverless, eventing, monitoring, and cost—to make evidence-based architectural choices.

After this lesson, learners can:

1. Explain where **EDAS** fits in Alibaba Cloud's ecosystem and separate **application-management PaaS** from **IaaS/Kubernetes/serverless compute**.
2. Compare **EDAS on ECS**, **EDAS on ACK**, **Serverless App Engine (SAE)**, **direct ACK**, **self-managed ECS**, **Function Compute**, and **Microservices Engine (MSE)**.
3. Select suitable environments for **Spring Cloud, Dubbo, HSF**, and polyglot apps based on real needs.
4. Design architectures spanning **microservice namespaces, runtime clusters, RAM roles, VPC, RDS, OSS, ACR, and ARMS/SLS**.
5. Describe JAR/WAR or image deployment flows, canary releases, rollbacks, scaling instances, and service monitoring.
6. Understand EDAS pricing **per application instance** alongside underlying ECS/ACK/cloud resource charges.
7. Recognize centralized-config risks—specifically that **legacy ACM has been taken offline and workloads must migrate to MSE Nacos**.
8. Build a platform selection matrix for enterprise scenarios weighing SLOs, security, operability, lock-in, and total cost.
9. Run a monitored sandbox trial with rollback and cleanup without touching production systems.

## 2. What Is EDAS and Which Problems Does It Solve?

EDAS provides an application management plane covering **deployment, configuration, scaling, traffic governance, service governance, logs, metrics, release history, and troubleshooting**. Applications still execute on compute provisioned by ECS or Kubernetes/ACK under the chosen model.

~~~mermaid
flowchart TB
    TEAM["Developer / DevOps / Platform team"] --> EDAS["EDAS application management PaaS"]
    EDAS --> RELEASE["Deploy, canary, rollback, scale"]
    EDAS --> GOV["Service governance\nrouting, throttling, graceful shutdown"]
    EDAS --> OBS["Application view, ARMS / SLS / events"]
    RELEASE --> ECS["ECS cluster: JAR/WAR\nJava services"]
    RELEASE --> ACK["ACK cluster: JAR/WAR/image\nJava + polyglot"]
    ECS --> DB["RDS / Redis / OSS"]
    ACK --> DB
    GOV --> REG["Service registry / MSE Nacos\nwhen configured"]
~~~

EDAS replaces ad-hoc scripts that SSH into VMs, copy JARs, restart processes, hunt logs, or hand-edit individual Kubernetes Deployments. Microservice governance adds service discovery, phased rollouts across instance groups, traffic shaping, and controlled degradation.

### 2.1. What Does EDAS Not Replace?

| Component | How much EDAS helps | Still requires user decisions |
|---|---|---|
| ECS VM / ACK cluster | Selects, imports, and manages apps running atop them | Compute sizing, region/zone, node lifecycle, infrastructure billing |
| VPC/vSwitch/Security Group | Integrates with resource networking | CIDRs, routes, inbound/outbound rules, NAT, isolation |
| RDS/Redis/OSS | Apps consume these services | Schemas, credentials, backups, latency, permissions |
| ACR registry | Used for image deployments on ACK | Image provenance, pull credentials, digests, scans |
| CI/CD | Offers APIs/console/plugins/integration flows | Build/test/security gates/rollback policies |
| Service discovery and config | Provides or integrates governance mechanisms | Namespace planning, registry/config services, versioning |
| Observability | Integrates ARMS, SLS, event center | SLOs, tracing, log retention, alerts, incident response |
| Cluster security | Provides application-level management roles | Least-privilege RAM, Kubernetes RBAC, secret/key management |

**Core point:** **EDAS is not "serverless compute" merely because it sits in the Serverless chapter.** If EDAS apps run on ECS, you still pay for and manage ECS machines; if on ACK, you still must understand clusters, Pods, and underlying nodes. **SAE** is the platform that abstracts runtime and autoscaling to a serverless application tier.

### 2.2. Core EDAS Capabilities

- **Application lifecycle:** create, deploy, update, restart, scale, roll back, and delete applications.
- **Microservice governance:** service discovery, querying, service authentication, traffic routing, canary/phased releases, throttling, degradation, outlier ejection, and graceful shutdown per supported frameworks/tiers.
- **Environment isolation:** microservice namespaces separating dev, staging, production, or app groups.
- **Operational visibility:** application overviews, change records, events, logs, metrics, and distributed tracing via integrations.
- **Deployment environments:** ECS clusters, ACK Kubernetes clusters, and properly registered/imported Kubernetes/hybrid environments.
- **Java-centric productivity:** supports Spring Cloud, Dubbo, and High-speed Service Framework (HSF); on ACK, also supports Node.js, Go, and Python via containers/service mesh.

**Not every feature is free or uniform across all frameworks**: capabilities depend on edition, Java agents/service meshes, cluster types, SDK versions, integrated service states, and active ARMS/MSE plans.

## 3. Terms to Distinguish Before Choosing

| Term | Meaning | Example |
|---|---|---|
| **Application** | Application unit managed by EDAS | order-service |
| **Application instance** | Running instance of an app | 1 ECS running the app, or 1 Pod in ACK |
| **Microservice namespace** | Logical environment/service-governance isolation scope in EDAS | shop-prod, shop-staging |
| **EDAS ECS cluster** | Group of ECS instances serving EDAS runtime | VM cluster for Java JARs |
| **EDAS Kubernetes cluster** | ACK/K8s cluster imported into EDAS | ACK prod cluster |
| **Kubernetes namespace** | Resource partition inside K8s | commerce-prod |
| **Service registry** | Store where providers register endpoints and consumers discover them | MSE Nacos, compatible framework registries |
| **Application configuration** | Environment params/feature flags/service settings | JDBC URLs, timeouts, retry limits |
| **Release strategy** | How a new version replaces an old one | Canary, phased, at-a-time |
| **ARMS** | Application Real-Time Monitoring Service | Traces, latency, errors, alerts |
| **MSE** | Microservices Engine, Nacos, and governance components | Registry/config, API Gateway when selected |
| **SAE** | Serverless App Engine, app hosting without managing clusters | Auto-scaling Spring Cloud APIs |

### 3.1. EDAS Namespace vs. Kubernetes Namespace

Despite similar names, their purposes and APIs differ:

- **EDAS microservice namespace** isolates service governance, discovery, and config management within EDAS.
- **Kubernetes namespace** separates K8s resources like Pods, Secrets, Services, and ConfigMaps inside an ACK cluster.
- **ACR namespace** groups container image repositories with separate access permissions.

An EDAS app can sit in microservice namespace **prod**, run inside ACK Kubernetes namespace **commerce-prod**, and pull images from ACR namespace **shop**. **Never assume** the three namespaces must match names or grant each other RAM/Kubernetes permissions automatically.

### 3.2. ECS EDAS vs. Kubernetes EDAS

Per product documentation:

- On an **ECS cluster**, each ECS instance runs **one EDAS application instance**. This fits Java JAR/WAR apps and VM-oriented teams.
- On a **Kubernetes cluster**, each Pod is one **application instance** managed by EDAS; multiple Pods share one ECS node. K8s supports JAR/WAR or OCI images per runtime.
- On **Kubernetes**, EDAS supports polyglot apps via service mesh where supported, whereas the **ECS cluster model primarily targets Java microservices**.
- EDAS **Swarm clusters** have been phased out and are not for new adoption. Never start a new project on EDAS Docker Swarm.

Billing implication: with **30 EDAS Pods running across 5 ECS worker nodes**, the PaaS billable application instance count can be **30**, not 5. With **30 ECS instances running EDAS apps**, it is **30 application instances**, on top of VM costs.

## 4. Comparing EDAS, SAE, ACK, ECS, Function Compute, and MSE

This table compares **management/deployment platforms**, not raw hardware specs:

| Platform | Best-fit workloads | Compute management | Key trade-offs |
|---|---|---|---|
| **EDAS on ECS** | Legacy Java, Spring Cloud/Dubbo/HSF needing governance and releases | Team manages ECS capacity | Per-instance PaaS + VM costs; familiar JAR/WAR workflow |
| **EDAS on ACK** | Java/polyglot apps wanting EDAS governance on existing Kubernetes | Team manages or uses managed ACK/node pools | EDAS + ACK + node/Pod costs; two control planes to coordinate |
| **SAE (Serverless App Engine)** | Web/APIs/microservices wanting low infra ops and fast autoscaling | Cloud manages runtime | App instances/resource billing; check edition, min replicas, feature support |
| **Direct ACK Kubernetes** | Strong K8s teams using Helm/GitOps/operators/network policies | Team manages clusters/node pools or serverless compute | Maximum flexibility, higher platform responsibility |
| **Self-managed ECS** | VM-based apps, OS access, custom middleware | Team manages VM/OS, deploys, patches, monitoring | Full control, heavy O&M |
| **Function Compute** | Event-driven handlers, short/infrequent tasks | Cloud manages per function | Duration/concurrency/network limits; poor fit for long-lived monoliths |
| **MSE (Microservices Engine)** | Service registry/config/governance/API gateway | Managed middleware components | **Not an application hosting runtime** replacing EDAS/SAE/ACK |
| **Serverless container compute (ACS/ECI)** | Pod-based batch/burst, K8s without dedicated nodes | Cloud manages Pod runtime | Still needs orchestration/traffic/app lifecycle tooling |

### 4.1. When to Choose EDAS Over SAE?

**EDAS shines** when:

- Heavily invested in **Spring Cloud/Dubbo/HSF** and wanting unified governance across existing **ECS/ACK/hybrid** fleets.
- Enterprise standards mandate unified **canary, phased releases, change records, and service governance** across clusters.
- You want **direct control over ECS/ACK runtimes**, network topologies, node pools, middleware, and compute provisioning.
- You already have an infrastructure team wanting **stronger PaaS governance** without abandoning current runtimes.

**SAE shines** when:

- You want to deploy **JAR/WAR/images** **without managing ECS node pools or Kubernetes clusters**.
- Apps are stateless, traffic fluctuates widely, and CPU/QPS/latency/scheduled autoscaling fits well.
- The team is small and platform engineering overhead is high relative to app size.
- SAE's networking, runtime, sizing, scaling, and integration limits fit the app.

**Never assume EDAS and SAE cost the same.** EDAS charges management fees per application instance on top of underlying infrastructure; SAE bills per SAE's compute/runtime/edition model, not EDAS's instance fee.

### 4.2. EDAS vs. Self-Assembled MSE/Nacos on ACK

An architecture can combine **ACK + MSE Nacos + ARMS + GitOps** for similar capabilities, yet the platform team must wire lifecycles, RBAC, release strategies, monitoring, tracing, and incident workflows manually. **EDAS** delivers an integrated app-management experience, at the cost of coupling workflows to EDAS APIs/console/conventions.

Deciding question: does the EDAS license/instance cost beat the **engineering effort, integration risk, and operational overhead** of a DIY platform? Answer with concrete deploy, rollback, incident, and cost scenarios—not feature checklists alone.

## 5. Quick Selection Matrix by Enterprise Scenario

| Scenario | Starting option to evaluate | Why |
|---|---|---|
| 5 Spring Boot JAR services on ECS needing batched rollouts | **EDAS on ECS** | Replaces SSH/script deploys; Java microservice governance |
| 60 services on ACK with K8s-skilled team and GitOps | **Direct ACK** or **EDAS on ACK** | Weigh governance gains against control-plane overlap and instance fees |
| 3 Spring Cloud APIs spiking by hour, no K8s ops team | **SAE** | Managed runtime and autoscaling |
| Legacy HSF services migrating to cloud, not yet containerized | **EDAS on ECS** | Supports matching Java runtime |
| 1 webhook resizing OSS objects into thumbnails | **Function Compute** or **SAE/ECI Job** | Event-driven, avoids 24/7 VMs |
| Company needs Nacos across ECS/ACK/SAE apps | **MSE Nacos** paired with chosen runtime | Registry/config decoupled from hosting |
| Node.js/Python/Go containers needing governance and mesh | **ACK/EDAS K8s** if features match | Verify mesh, admission, and network costs |
| Monolith needing root/OS-specific host daemons | **Self-managed ECS** or **EDAS ECS** if runtime fits | Keeps host-level access |
| 1,000 short queue-driven batch Pods needing no discovery | **ACK Jobs/ACS/ECI** over EDAS per Pod | Avoids unneeded per-instance PaaS overhead |

**Note:** Every recommendation is a **starting hypothesis**; verify account/region, plan availability, framework/version compatibility, and security policies before committing.

## 6. EDAS Standard, Professional, and Platinum: Choosing the Right Edition

Per EDAS documentation updated March 2026, EDAS offers **Standard Edition**, **Professional Edition**, and **Platinum Edition**. There is no universal "free all-features EDAS Enterprise" tier.

| Aspect | Standard | Professional | Platinum |
|---|---|---|---|
| Positioning | Standard microservice management | Advanced microservice traffic/operations | Professional features + VIP support per package |
| Billing | **Pay-as-you-go or subscription** | **Subscription only** | **Subscription only** |
| Frameworks | Per framework support matrix | Deeper capabilities for Spring Cloud/Dubbo/HSF | Per edition/feature policy |
| Release/governance | Core edition capabilities | Fine-grained canary, traffic, and capacity controls | Verify exact entitlements |
| Product support | Per service tier | Per service tier | VIP support under terms |
| Replaces ECS/ACK compute? | **No** | **No** | **No** |
| When to pick | Sandboxes, simple apps, tight budgets | Multi-microservice production needing deep governance | Enterprises needing advanced contracts/support |

**Never assume which edition holds a specific feature** without checking current **Product series/Editions** docs. Several features integrate via **ARMS, AHAS, SchedulerX, MSE, or ASM**, carrying separate activation and billing terms.

### 6.1. Billed by Application Instance, Not Application Name

EDAS bills management fees by **application instance count**:

- **ECS EDAS:** one ECS instance running an app = one application instance; the ECS EDAS model runs one app per ECS instance.
- **Kubernetes EDAS:** one app Pod = one application instance; multiple Pods on one ECS node count as multiple application instances.
- **Pay-as-you-go Standard:** bills by the **peak concurrent instances running during the day**, not adding every restart as a new instance.
- **Subscription:** prepays for an application instance quota; overages can incur pay-as-you-go charges per contract terms.
- **Underlying infrastructure**—ECS, ACK, ALB/CLB, EIP, NAT, RDS, OSS, registries, logs, ARMS—is billed **separately**.

An application named **order-service** with **10 Pod replicas** is not "one app paying one fee." If HPA bursts from 10 to 100 Pods for a few hours, the **daily peak** hits 100 instances and bills the PaaS tier accordingly for that day.

### 6.2. Standard Pay-as-You-Go Pricing Example

March 2026 docs describe a promotional tier where the **first 5 application instances are free** in Standard pay-as-you-go, with excess billed at **0.31 USD/application instance/day** at doc time. **Promotions, rates, and terms change**, so never treat those numbers as a live quote at purchase time.

Using those illustrative rates for one day:

| Scenario | Daily peak replicas | Billable instances after promo | Estimated EDAS management fee |
|---|---:|---:|---:|
| Dev sandbox | 3 | 0 | 0 USD |
| Regular API | 8 | 3 | 0.93 USD/day |
| Flash sale | 50 | 45 | 13.95 USD/day |
| Flash sale lasting 20 min, then dropping to 8 | 50 | 45 | 13.95 USD/day |

This is an **EDAS management fee illustration only**, **not total system cost**. Running 50 Pods on ACK still incurs compute and supporting service fees. Scaling back down right after the peak cuts subsequent compute usage, yet **does not undo the daily peak application instance count already recorded** under this billing rule.

### 6.3. When Stop Differs from Delete

Per EDAS billing guides:

- A stopped ECS inside an ECS cluster **can still incur EDAS management fees if unexpired and not removed from the cluster**, even if ECS applies its own stop billing mode.
- A created ECS app with **zero ECS instances** may incur zero EDAS instance fees under policy terms.
- To **stop pay-as-you-go PaaS fees for an app**, docs instruct **deleting the application**; this differs from temporarily stopping it and requires a backup/rollback data plan.
- Deleting an EDAS app does not automatically remove supporting resources like ALB, RDS, VPC, OSS, snapshots, logs, or images.

**Never delete a production application just to test if the bill drops.** Inspect billing history, instance counts, rollback rights, and dependencies first.

## 7. Enterprise Reference Architecture Using EDAS

Suppose an e-commerce platform runs **shop-api**, **order-service**, **inventory-service**, and **notification-worker**:

~~~mermaid
flowchart TB
    USER["Mobile/Web clients"] --> SLB["ALB / CLB / Gateway HTTPS"]
    SLB --> SHOP["shop-api\nEDAS application"]
    SHOP --> ORDER["order-service\nEDAS application"]
    SHOP --> INV["inventory-service\nEDAS application"]
    ORDER --> RDS["RDS transactions"]
    INV --> RDS
    ORDER --> MQ["Message Queue / events"]
    MQ --> WORK["notification-worker"]
    WORK --> OSS["OSS documents"]
    SHOP --> CONFIG["MSE Nacos\nregistry + config"]
    ORDER --> CONFIG
    INV --> CONFIG
    EDAS["EDAS control plane\nrelease, scale, change records"] -.-> SHOP
    EDAS -.-> ORDER
    EDAS -.-> INV
    EDAS -.-> WORK
    OBS["ARMS + SLS + CloudMonitor"] -.-> SHOP
    OBS -.-> ORDER
    OBS -.-> INV
    OBS -.-> WORK
~~~

In this architecture:

1. **ACK/ECS is the data plane** running apps; EDAS manages lifecycles and governance.
2. **VPC** isolates internal traffic and regulates Security Groups/routes for RDS, MSE, OSS, ACR, and Load Balancers.
3. **MSE Nacos** handles registry/config as configured, not transactional business storage.
4. **RDS/OSS** store durable state; apps stay stateless so scaling instances drops no orders.
5. **Message Queues** decouple email/notification jobs from HTTP requests, enabling retries and idempotency.
6. **ARMS/SLS/CloudMonitor** supply telemetry, while ops teams still define SLOs, alerts, and incident workflows.
7. **RAM/STS** govern platform, deployment, secret access, and per-service cloud permissions.

### 7.1. Separating Environments

~~~mermaid
flowchart LR
    DEV["Git commit + CI"] --> TEST["EDAS namespace staging\nACK staging / ECS test"]
    TEST --> QA["Integration/security/performance tests"]
    QA --> PROMO["Approve release digest/version"]
    PROMO --> PROD["EDAS namespace production\nACK prod / ECS prod"]
    PROD --> OBS["ARMS/SLS release metrics"]
    OBS -->|Regressions| ROLLBACK["Rollback known-good version"]
~~~

Isolate **microservice namespaces, IAM permissions, and VPC/sensitive resources** per environment rather than just naming apps "prod." Prevent dev credentials from touching production RDS or editing EDAS prod apps. On ACK, also split **Kubernetes namespaces, ServiceAccounts, and ResourceQuotas**.

### 7.2. How Do EDAS and Service Mesh/MSE Differ?

- **EDAS**: application management plane for lifecycles, releases, troubleshooting, and microservice policies.
- **MSE Nacos**: service discovery and centralized configuration, usable by apps running outside EDAS too.
- **MSE Microservices Governance**: traffic/governance capabilities integrated by EDAS or other platforms per framework/plan.
- **ASM (Alibaba Cloud Service Mesh)**: Kubernetes service mesh managing traffic/services per supported versions.
- **ARMS**: application performance monitoring and tracing/diagnostics; not a deployment manager.

Distinguish **UI-integrated features** from **licensed SKUs**: seeing a Service Governance menu in EDAS does not guarantee every policy/trace capability is licensed or enabled.

## 8. Preparing EDAS: Identity, VPC, Runtime, and Applications

### 8.1. Preflight Checklist

| Area | What to confirm | Failure if missing |
|---|---|---|
| Account/billing | EDAS activated, edition/billing/instance quota | Cannot create apps or exceeds registered instance limit |
| RAM | EDAS service-linked roles, ACK/ECS import rights, ACR/MSE if needed | 403 errors or invisible resources |
| Region | EDAS/ACK/ECS, registry, and RDS placed consistently | Cluster import fails; high cross-region latency |
| VPC/vSwitch | CIDRs, routes, SGs, NAT/OSS endpoints, free IPs | Apps fail reaching RDS/Nacos/registries |
| ECS runtime | ECS instances, EDAS Agent, compatible OS/JDK | JAR/WAR deploy fails |
| ACK runtime | Running ACK cluster, kubeconfig/platform rights, node pools | Pods stuck Pending, unschedulable |
| Artifacts | JAR/WAR/image matching OS/Java/framework/version | CrashLoops or missing classes/runtimes |
| Service registry | MSE Nacos or chosen discovery service | Spring Cloud providers fail to register / consumers miss them |
| Config/Secrets | DB passwords, timeouts, environment settings | Boot errors or secret leaks |
| Monitoring | ARMS, SLS, event/alert policies | Blind to 5xx spikes during rollouts |
| DR/rollback | Prior artifacts, data backups, migration policies | Unable to revert to a stable version |

**Never grant account-wide RAM FullAccess just to get your first deploy green.** Use task-scoped roles, verify in sandbox, then tighten scopes by resource/namespace/region.

### 8.2. Activating EDAS and Permission Scope

Typical flow:

1. Sign in with an appropriately privileged Alibaba Cloud account and complete real-name verification if prompted.
2. Open the **EDAS product/purchase page** and pick edition/payment mode.
3. On first setup, complete **cloud resource access authorization** so EDAS receives its service role to manage linked cloud resources.
4. Create or inspect **microservice namespaces** such as **shop-staging**.
5. Confirm the deploying RAM user holds required EDAS/ACK/ACR permissions, avoiding the root account.
6. Check whether integrated **ARMS, MSE, SchedulerX** services require separate activation/purchasing.

Never "fix errors" by baking master credentials into container images or pasting AccessKeys into config files.

### 8.3. Separating Three Credential Types

| Credential | Purpose | Held by |
|---|---|---|
| RAM user/role for EDAS admin/CI | Call deploy APIs, manage apps | Authorized CI platform/DevOps |
| ACR registry credentials | Pull/push OCI images on ACK | CI or ACK image-pull identity/helper |
| Application secrets | Access RDS/Redis/OSS, third-party APIs | Workload identity/secret manager/runtime |

A green deploy **does not prove the app has valid RDS/OSS permissions**; the app can be Running yet fail readiness. Conversely, a Pod with valid OSS rights cannot even start if ACR policies/networking block image pulls.

## 9. Planning Frameworks and Versions Before Deploying

| Framework/app | EDAS on ECS | EDAS on ACK | Notes |
|---|---|---|---|
| **Spring Cloud** | Java JAR/WAR | JAR/WAR/image | Supports service discovery/config and microservice governance |
| **Apache Dubbo** | Java JAR/WAR | JAR/WAR/image | Verify registry, protocol, and Dubbo/JDK compatibility |
| **HSF (Alibaba framework)** | HSF WAR/FatJar/matching runtime | HSF EDAS-Container as supported | Bound to Ali-Tomcat/Pandora/runtime; canary differs from Spring |
| **Plain Spring Boot REST (non-microservice)** | Java JAR/WAR | JAR/WAR/image | May not need EDAS governance; compare SAE/ACK |
| **Node.js/Python/Go** | Not traditional ECS Java path | Container image + service mesh if supported | Verify mesh, agent limits, and fees |
| **Non-HTTP Batch/Jobs** | Possible on ECS runtime with workflow | ACK Jobs or suited platform | Often avoids per-Pod EDAS overhead |

EDAS documentation publishes explicit Java/Dubbo/HSF/Nacos compatibility matrices. For example, **OpenJDK 17 with older Dubbo** may fail if the framework or agent lacks support. **Never pick the newest JDK blindly** for legacy systems; check the matrix and run integration tests.

### 9.1. Keeping Apps Available When Containers Cycle

In Java/Spring Boot, consider:

~~~properties
# Spring Boot Actuator example, containing no secrets.
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

Align **graceful shutdown timeout** with EDAS/ACK/SLB lifecycle hooks and termination grace periods; if the app takes 30 seconds to drain yet the load balancer drops connections immediately, requests fail. With Dubbo, check deregistration timing, retries, and draining before replacing instances.

## 10. Deploying EDAS on ECS: Managed Lifecycle for Java JAR/WAR

Scenario: an enterprise runs **order-service.jar** on ECS VMs and does not want full Kubernetes adoption yet. EDAS manages Java service lifecycles across ECS clusters, while **you still pay for and operate the underlying ECS instances**.

### 10.1. Overall Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant DEV as Developer / CI
    participant EDAS as EDAS Console/API
    participant ECS as ECS cluster
    participant REG as Service Registry
    participant ARM as ARMS / SLS
    DEV->>DEV: Build & test JAR/WAR
    DEV->>EDAS: Deploy application version
    EDAS->>ECS: Deploy package, start runtime
    ECS->>REG: Register service (per framework)
    ECS->>ARM: Metrics, traces, application logs
    EDAS-->>DEV: Change record / deployment status
    DEV->>ECS: Smoke test via authorized endpoint
~~~

### 10.2. Console Deployment Steps

1. In **ECS Console**, provision test VMs in the right region/VPC/vSwitch and Security Group with compatible OS/JDK runtimes.
2. In **EDAS Console → Resource Management**, create or pick an environment **microservice namespace**.
3. Create an **ECS cluster** or choose an eligible one and import owned ECS instances.
4. Install/verify the **EDAS Agent** and runtime per docs, confirming network connectivity to EDAS management endpoints.
5. Build a tested JAR/WAR tagged with commit/build ID.
6. Go to **Application Management → Applications**, create an app picking **ECS cluster**, framework/runtime (**Java, Tomcat, HSF-specific**), cluster, and instances.
7. Supply the JAR/WAR or secure package URL; set ports, JVM options, env vars, health checks, and release options.
8. Deploy and watch **Application Overview, Instances, Change Records, and Logs**.
9. Verify health, service registration, RDS/OSS links, and load balancer routing.
10. Open production traffic only after smoke tests pass; record release version, instance inventory, and rollback target.

**Never assume ECS EDAS gives zero downtime automatically.** With a single instance, restarts/updates interrupt traffic. Use multiple instances, phased releases, health checks, and connection draining to prevent dropped requests.

### 10.3. JAR, WAR, and HSF Runtimes

- **Executable JAR:** typical for embedded Spring Boot servers or Java workers.
- **WAR:** when apps need an external servlet container/Tomcat.
- **HSF:** may require **WAR/FatJar, Ali-Tomcat/Pandora, or matching EDAS-Container runtimes**.
- **JDK 17/21:** verify compatibility matrices for Spring Cloud/Dubbo/HSF, Java agents, and containers.

Never rename a JAR to WAR expecting it to run in a different container. Package format, entrypoint, dependencies, and runtime version are part of release design.

## 11. Deploying EDAS on ACK: JAR/WAR or OCI Images

With an existing **ACK cluster**, EDAS manages Kubernetes apps and adds release workflows, governance, change records, and monitoring views.

### 11.1. Control-Plane Relationship

~~~mermaid
flowchart LR
    CI["CI build/test"] --> A["JAR/WAR or OCI image"]
    A --> EDAS["EDAS lifecycle"]
    EDAS --> ACK["ACK cluster imported to EDAS"]
    ACK --> POD1["order-service Pod A"]
    ACK --> POD2["order-service Pod B"]
    ACR["ACR private repository"] --> POD1
    ACR --> POD2
    POD1 --> RDS["RDS"]
    POD2 --> RDS
    EDAS -. "ARMS/governance components" .-> ACK
~~~

**ACK** manages Kubernetes APIs, namespaces, nodes, scheduling, Ingress/Services/CSI; **EDAS** manages apps/releases via its own workflow. If Helm/GitOps simultaneously edits a Deployment managed by EDAS, **configuration drift and control-plane contention** occur. Designate a single **source of truth** per resource/field.

### 11.2. Importing an ACK Cluster into EDAS

1. Verify ACK is Running with valid region, Kubernetes version, node capacity, VPC, and RAM roles.
2. In **EDAS Console → Resource Management → Container Service Kubernetes Clusters**, click **Synchronize** then **Import** the target cluster.
3. Choose the **microservice namespace**, inspect prechecks, and enable service mesh only if genuinely needed.
4. Review installed components, permissions, and billing; never import shared production clusters without approval.
5. Wait until the cluster reports Running/Imported in EDAS.
6. Check ACK Console and add-ons to confirm zero cluster errors.

Per cluster-import docs, EDAS may install **`ack-ahas-sentinel-pilot`**, **`ack-arms-pilot`**, and **`ack-arms-prometheus`**. Check exact components installed for your version along with memory/CPU overhead, permissions, and ARMS/SLS billing. **Cluster import is not a read-only action.**

### 11.3. Creating a Java Application on ACK EDAS

1. Open **Application Management → Applications → Create Application** in the right region and microservice namespace.
2. Choose **Kubernetes Cluster**, the imported cluster, and the target Kubernetes namespace.
3. Select **Java/Tomcat/EDAS-Container (HSF)** runtime matching your framework/version.
4. Choose **JAR/WAR**: upload or provide a package URL; EDAS builds/manages runtime containers as supported.
5. Or choose **Container Image**: OCI image from **ACR**, entering registry/repository/tag or digest.
6. Set **Pods/replicas, CPU/memory, env vars, ports, probes, runtime args, time zone**, volumes, and scheduling.
7. Verify ACR pull credentials, VPC networking, IAM, service registry, and rollout settings.
8. Deploy; watch Pods in ACK alongside app/change records in EDAS.
9. Smoke-test RDS/OSS, service discovery, and frontend APIs; record image digest/package version.
10. Record rollback target and promote to production through approved pipelines.

**ACR Enterprise Edition** requires VPC connectivity and image-pull helpers like **`aliyun-acr-credential-helper`** or supported auth; CI pushing an image does not guarantee ACK has pull permissions.

### 11.4. Spring Boot Dockerfile Example

~~~dockerfile
# Verify source, digest, CVEs, and licenses before production use.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/order-service.jar app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In Maven builds, artifacts live under **`target/`** rather than **`build/libs/`**. Ensure images match JDK, OS/CPU architecture, file permissions, and health endpoints; **never put JDBC passwords or API keys in Dockerfiles or layers**.

### 11.5. Reference Kubernetes Manifest for Reading State, Not Co-Managing

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: commerce-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: order-service
          image: registry.example.com/shop/order-service:1.4.2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "1"
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
~~~

This is an **illustrative Kubernetes sample**, not YAML exported from EDAS. When EDAS owns application resources, apply edits through EDAS/API rather than letting GitOps and EDAS fight over the same Deployment.

## 12. Service Governance and Centralized Configuration Management

Even when microservices show **Running**, broken service discovery or failing downstreams still return 5xx to users. EDAS provides governance features per framework/tier, while **applications still need sound timeouts, idempotency, and transaction boundaries**.

### 12.1. Registry and Service Discovery

- **Spring Cloud** locates providers via a registry (e.g., MSE Nacos) instead of hardcoded IPs.
- **Apache Dubbo** uses its own registry/protocols; match versions and serialization formats.
- **HSF** uses dedicated agents/runtimes and EDAS-specific requirements; never treat HSF as just another name for Dubbo.
- Polyglot Kubernetes apps can use **Kubernetes Services** or a configured **service mesh**.
- **MSE Nacos** serves as a centralized registry/config service usable across EDAS, SAE, and standalone ACK.

Keep service names consistent across code, registry, and EDAS app names. Separate **staging/prod namespaces** or registry instances so a staging caller never accidentally hits a production provider sharing the same service name.

### 12.2. Spring Cloud Configuration Sample for MSE Nacos

The snippet below illustrates only the **structure** of Spring Cloud Alibaba in a compatible project. Exact keys (bootstrap/config import, discovery namespace, config refresh) vary by starter version:

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: "mse-nacos-endpoint.example.internal:8848"
        namespace: "staging-namespace-id"
      config:
        server-addr: "mse-nacos-endpoint.example.internal:8848"
        namespace: "staging-namespace-id"
        group: "DEFAULT_GROUP"
server:
  port: 8080
~~~

**Endpoints and namespaces are placeholders**, not real hostnames. Never hardcode credentials, service tokens, or passwords in source repos. On newer Spring Boot/Spring Cloud Alibaba versions, check **`spring.config.import`**, bootstrap compatibility, and authentication per version docs.

**Never add a second Nacos client** if HSF or EDAS runtime already uses another registry without a migration plan. Split-brain registries prevent clients from finding providers or route calls across environments.

### 12.3. Legacy ACM Has Been Taken Offline

EDAS docs on Application Configuration Management (ACM) state **ACM is offline** and recommend **migrating to MSE Nacos**. For legacy systems:

1. Inventory **Data IDs, Groups, namespaces, config versions, refresh behavior, and ACLs**.
2. Identify which services still hit legacy ACM endpoints/libraries vs. MSE Nacos.
3. Migrate configs to an MSE instance in the right region/VPC with proper permissions and secret protection.
4. Canary a few services to verify **discovery, config loading, hot reloads, and restart-required keys**.
5. Keep config rollback plans, not just JAR/image rollbacks.
6. Only decommission old connections and update docs once all consumers have switched.

Never build new labs around creating legacy ACM configs. Also, Nacos **is not a default secure secret store for all passwords**; sensitive credentials belong in Secrets Manager/KMS with dedicated permissions and log redaction.

### 12.4. Stopping Cascading Failures with Governance

| Mechanism | Risk reduced | Requirement |
|---|---|---|
| **Timeouts** | Stops threads/connections hanging indefinitely | Align timeouts with SLOs and downstreams |
| **Bounded retries** | Recovers transient errors | Cap attempts, exponential backoff, jitter |
| **Circuit breaker/degradation** | Stops hammering failing dependencies | Error thresholds, reset policies, fallbacks |
| **Throttling** | Shields backends and RDS under overload | Per-service/method limits, fairness |
| **Outlier ejection** | Evicts unhealthy provider instances | Health signals and reliable sample size |
| **Service authentication** | Blocks untrusted RPC callers | Identities, rules, cert/secret lifecycles |
| **Graceful shutdown** | Reduces dropped requests on deploys | Draining, deregistration, termination timeouts |
| **Canary traffic management** | Limits new-version blast radius | Verified routing, metrics, rollback |

**Do not assume governance handles business correctness automatically**: **`POST /orders`**, payments, and stock reservations still need **idempotency**, transactional outboxes, or compensating actions. Technical retries create duplicate orders if business contracts are not idempotent.

## 13. Release Strategies: Canary, Phased Releases, and Rollbacks

EDAS supports all-at-once updates, batched phased releases, or versioned canaries depending on application type and tier.

### 13.1. Choosing by Risk Level

| Strategy | Execution | Best fit | Risk |
|---|---|---|---|
| **At-a-time release** | Updates all instances at once | Sandboxes, demos | Entire service disrupted together |
| **Phased release** | Updates batch by batch with validation between batches | Multi-instance production | Needs spare capacity and clean traffic routing |
| **Canary release** | Subset runs new version, check metrics, then promote | High-risk microservice changes | Traffic may miss canary if topology bypasses rules |
| **Blue/green** | Run two environments, switch traffic | Major runtime changes, migrations | Double resource cost, DB schema compatibility |

### 13.2. Gated Canary Release Flow

~~~mermaid
flowchart TD
    BUILD["CI test + scan + release artifact"] --> PRE["Preflight: capacity, DB schema, SLO"]
    PRE --> CANARY["EDAS deploy canary subset"]
    CANARY --> HEALTH{"Error rate, p95, traces,\nconsumer compatibility OK?"}
    HEALTH -->|No| ROLL["Rollback canary\nand investigate"]
    HEALTH -->|Yes| APPROVE["Approve promotion"]
    APPROVE --> PHASE["Phased rollout to remaining instances"]
    PHASE --> CHECK{"Smoke test + SLO OK?"}
    CHECK -->|No| ROLL
    CHECK -->|Yes| DONE["Record version + monitor"]
~~~

**Important for EDAS 2026:**

- Per EDAS **Kubernetes canary** guides, promoting remaining batches after canary **requires manual approval**; never assume EDAS auto-pushes to 100% solely because metrics look green.
- **Dubbo** supports canary per documented conditions.
- **HSF** is listed in Kubernetes canary docs as **unsupported** for that feature; use phased or alternative strategies.
- **Spring Cloud** is supported with caveats: apps relying on **`Deployment.Metadata.Name/Uid`** may misbehave during canary and must be checked.
- With **Ingress/SLB traffic**, an SLB forwarding directly to an application **does not necessarily honor EDAS governance canary rules**. Client/server splits or supported routing layers may be required.

Never call a deploy a canary just because one new Pod exists; **prove the new version receives the intended traffic share** via traces/metrics/version headers in testing.

### 13.3. Pre-Canary Checklist

1. At least **two healthy instances** or enough spare capacity to survive instance replacement.
2. Known-good artifact/digest, rollback procedure, and designated approver.
3. Database schema migrations backward-compatible across both versions during rollout.
4. Client/server protocols, JSON fields, Dubbo serialization, and feature flags compatible.
5. Load balancer/Ingress/MSE routing rules aligned with topology.
6. ARMS/SLS traces able to separate canary vs. stable versions.
7. Explicit SLO thresholds for p95 latency, 5xx, business conversion, and auto/manual rollback triggers.
8. Verified OSS uploads/downloads, RDS connections, and job queues under both versions.

### 13.4. Rollback Does Not Undo Database Changes

If a new version writes incompatible schemas or data formats, rolling back the JAR/image in EDAS **will not fix** the data. Follow **expand–migrate–contract**, decouple additive columns from breaking drops, and test rollbacks against realistic staging data.

Also ensure older images stay retained in ACR, registry/configs stay compatible, and scheduled jobs do not duplicate work on restarts.

## 14. Observability: ARMS, SLS, Event Center, and On-Call Ownership

EDAS integrates observability tools, yet tools only pay off when paired with **clear targets, metrics, and responses**.

### 14.1. Four Monitoring Layers

| Layer | Metrics/logs | Decision |
|---|---|---|
| **User experience** | HTTP 5xx, p95/p99, success rate, login/checkout success | Whether to roll back |
| **Application** | JVM heap, GC pauses, thread pools, exceptions, Pod restarts | Resource shortage vs. code bug |
| **Microservices** | RPC latency, timeouts, registration, error edges | Which dependency failed |
| **Infrastructure** | ECS CPU/RAM/disk, ACK Pod Pending/Ready, ALB targets, VPC/DNS | Whether cluster/network is root cause |
| **Cost** | Peak EDAS instances, ECS/ACK hours, ARMS/SLS usage | Budget tracking and optimization |

### 14.2. Tracing a Checkout Request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as shop-api
    participant ORD as order-service
    participant INV as inventory-service
    participant DB as RDS
    C->>API: POST /checkout traceId=X
    API->>ORD: createOrder traceId=X
    ORD->>INV: reserveStock traceId=X
    INV->>DB: UPDATE inventory
    DB-->>INV: commit or error
    INV-->>ORD: result
    ORD-->>API: order status
    API-->>C: HTTP response
~~~

**ARMS** delivers APM/tracing depending on enabled agents and frameworks; **SLS** stores application/container and platform logs as configured. Include **trace ID, request ID, service name, release version, anonymized tenant ID**, status code, and latency in structured logs. Never log raw auth tokens, AccessKeys, card numbers, or unnecessary PII.

### 14.3. Suggested SLOs and Alerts

- **Availability SLO:** e.g., 99.9% successful checkout requests as measured internally.
- **Latency SLO:** p95 checkout under 600 ms under benchmarked load.
- **Error budget:** 5xx rate caps over 5–30 minute windows for release alerting.
- **Deployment SLO:** canary must be healthy and pass smoke tests before promotion.
- **Governance alerts:** abnormal circuit-breaker trips or retry-rate spikes.
- **Infra alerts:** unready instances/Pods, RDS connection pool nearing saturation, growing queue backlogs.

All figures are illustrative, **not Alibaba Cloud SLAs**. A single "CPU > 80%" alert misses p95 latency or checkout failures caused by RDS or service discovery stalls.

### 14.4. Layered Incident Runbook

1. Confirm affected **release/version/region/EDAS application/namespace**.
2. Check change records for recent deploys, config updates, or scaling events coinciding with errors.
3. Inspect EDAS app instances: ACK Pod readiness/Events, or ECS agent/runtime health.
4. Trace in ARMS to find failing spans/endpoints, plus SLS logs and RDS/Nacos/OSS health.
5. Distinguish **discovery, traffic governance, app code, network, and resource exhaustion**.
6. If caused by a new release, roll back to the known-good version via EDAS release workflows; if caused by registry/MSE, restore registry/config first.
7. Verify real user journeys, 5xx, and latency post-rollback instead of declaring victory just because Pods show Running.
8. Write a postmortem and add guardrails against recurrence.

## 15. Automation and CI/CD: What Part Does EDAS Handle?

EDAS provides Console/API/integration tools, yet **EDAS does not replace CI pipelines that test, scan, and build artifacts**.

Reasonable release pipeline:

~~~mermaid
flowchart LR
    COMMIT["Git commit"] --> BUILD["Build Java / container"]
    BUILD --> TEST["Unit / integration tests"]
    TEST --> SCAN["SAST, SBOM, image scan"]
    SCAN --> ART["JAR/WAR/ACR artifact + digest"]
    ART --> STAGE["EDAS staging deploy"]
    STAGE --> SMOKE["Smoke + performance tests"]
    SMOKE --> APPROVE["Change approval"]
    APPROVE --> PROD["EDAS production canary/phased"]
    PROD --> MON["ARMS/SLS SLO checks"]
    MON -->|Regression| ROLL["EDAS rollback"]
~~~

### 15.1. Responsibilities per Component

| Component | Responsibility |
|---|---|
| CI runner | Build/test/scan artifacts, archive provenance |
| ACR/Artifact store | Hold immutable release artifacts and digests/versions |
| EDAS API/Console | Deployments, release strategies, app scaling, change records |
| ACK/ECS runtime | Run application instances, networking, storage |
| MSE Nacos | Registry/config where chosen |
| ARMS/SLS | Observability and alerting per entitlement |
| Operator/on-call | Approve/reject, roll back, own incidents |
| Billing governance | Track peak instances, ancillary charges, budgets |

### 15.2. Preventing Conflicting or Cross-Environment Deploys

- Log **pipeline run ID, artifact digest, EDAS app ID, environment, and change ticket**.
- Serialize deploys per app/environment using locks.
- Scope RAM deploy identities strictly to authorized environments/apps.
- Validate region and microservice namespace before calling EDAS APIs.
- Never use the **`latest`** tag to identify production releases.
- Require **manual approval** before promoting canary/phased rollouts into production.
- Automate smoke/ARMS checks and notifications; never treat a 200 API response as proof production is healthy.
- Never blindly retry a deploy command after an HTTP timeout; check **change records** first to see if the prior call went through.

### 15.3. API Scripts and IaC

CI can call EDAS APIs where supported to create apps, deploy versions, read change records, and scale instances. **Never invent API/CLI names or parameters from memory**: check exact EDAS OpenAPI docs for your API version, SDK, and RAM/STS signing.

For underlying infrastructure, use Terraform/ROS for ECS/ACK/VPC/ALB/RDS per provider support, without assuming they manage every EDAS-internal field. Maintain an **ownership matrix** so UI edits and IaC never overwrite each other.

## 16. Production Operations: High Availability, Data Integrity, and Security

**EDAS manages applications; it does not automatically guarantee end-to-end system SLOs.** Outcomes depend on replica counts, networking, storage, databases, traffic patterns, and runbooks.

### 16.1. Resilience Planning

| Risk | Mitigation |
|---|---|
| ECS VM crash or ACK node failure | Multiple app instances/replicas, auto-replacement, headroom |
| Zone outage | Spread across zones where runtime supports; ALB health and HA data layer |
| MSE/Nacos registry unavailability | Multi-AZ/HA per service tier, sensible client caching/retries |
| RDS connection exhaustion | Connection pool caps, backpressure, timeouts, capacity |
| OSS 403/latency errors | Scoped RAM roles, endpoints, bounded retries |
| Image pull failure | Private ACR pull identity, VPC endpoints, known-good digests |
| Slow API/Java startup | Readiness/startup checks, JVM tuning, warm-up |
| Bad deployment | Canary/phased rollouts, manual approvals, rollbacks |
| Bad config change | Versioned configs, staged rollouts, config rollbacks |
| Cross-region DR | Artifact replication, networking, RDS/OSS replication, DNS failover drills |

### 16.2. Stateless vs. Stateful Components

Keep **application instances as stateless as possible**: store sessions in Redis/session stores or tokens, uploads in OSS, and transactions in RDS. When EDAS scales instances up/down, users lose no sessions or in-progress files when an ECS VM or Pod disappears.

**Never equate stateless with "no idempotency needed."** Order APIs still need unique transaction IDs, clean retry semantics, and atomic RDS writes.

### 16.3. RAM Permissions and Environment Isolation

- **Platform admin:** activates EDAS, imports clusters, manages billing/instances per role.
- **CI deploy role:** modifies apps only in approved staging/prod scopes; no account-wide wildcard deletes.
- **Developer:** inspects test logs/metrics without reading production secrets.
- **Workload role:** reads exact OSS prefixes, queues, or cloud APIs needed; never inherits EDAS admin rights.
- **Security team:** reviews audits/scans/exceptions and enforces pre-release policies.
- **Kubernetes RBAC** and **EDAS microservice namespace permissions** must both be governed; locking down one layer does not restrict the other.

**Never store AccessKey Secrets** in Git, JAR resources, Docker images, plaintext config centers, or logs. Use RAM roles, STS, Secrets Manager/KMS, and environment network ACLs as supported.

### 16.4. Networking and TLS

An architecture typically requires these paths:

~~~mermaid
flowchart LR
    WEB["HTTPS Client"] --> LB["ALB / CLB"]
    LB --> API["EDAS application instances"]
    API --> NACOS["Private MSE Nacos"]
    API --> RDS["Private RDS"]
    API --> OSS["OSS endpoint"]
    API -. "logs/traces" .-> SLS["ARMS / SLS"]
    CI["CI build runner"] -->|"deploy APIs"| EDAS["EDAS management API"]
    EDAS -. "control" .-> API
~~~

Never open **`0.0.0.0/0`** on RPC ports or registries just to work around discovery bugs. Across ECS/ACK VPCs, check Security Groups, NetworkPolicies, NAT/outbound Internet, PrivateZone DNS, and certificate trust. Enforce TLS/mTLS and service auth per runtime/framework policies; never confuse **client-to-ALB HTTPS** with **microservice-to-microservice mTLS**.

## 17. Total Cost of Ownership: EDAS Fees + Infrastructure + Operations

EDAS management fees are **one line item**, not the whole application bill:

\[
C_{\mathrm{total}}=
C_{\mathrm{EDAS}}+
C_{\mathrm{compute}}+
C_{\mathrm{network/LB}}+
C_{\mathrm{data}}+
C_{\mathrm{monitoring}}+
C_{\mathrm{registry/config}}+
C_{\mathrm{operations}}
\]

Where:

- **EDAS:** subscription capacity/licenses or pay-as-you-go by daily peak application instances.
- **Compute:** ECS VMs or ACK/ECI/ACS underlying Pod resources.
- **Network/LB:** ALB/CLB, NAT, EIP, cross-region transfer, DNS.
- **Data:** RDS, Redis, OSS, NAS/cloud disks, backups.
- **Monitoring:** ARMS, SLS, CloudMonitor, retention, tracing sampling.
- **Registry/config:** ACR, MSE Nacos/governance components, optional licenses.
- **Operations:** platform/on-call engineering hours, incident recovery, compliance, CI/CD tooling.

### 17.1. Hypothetical TCO Example for `shop-api`

Suppose three options run the same workload meeting **p95 < 500 ms, 99.9% success, 2 instances minimum**. All figures below are **purely hypothetical**, not Alibaba Cloud rates.

| Monthly item | EDAS + ECS | EDAS + ACK | SAE |
|---|---:|---:|---:|
| Compute | 400 USD | 360 USD | 300 USD |
| Application platform | 100 USD | 120 USD | Reflected in hypothetical SAE model |
| Cluster management | 0 USD | 80 USD | 0 USD |
| Networking/shared dependencies | 140 USD | 140 USD | 140 USD |
| Monitoring/config | 60 USD | 60 USD | 60 USD |
| **Hypothetical cloud total** | **700 USD** | **760 USD** | **500 USD** |
| O&M staffing / key criteria | Less K8s, still VMs | Both K8s and EDAS to govern | Minimal node O&M; bound by SAE limits |

Never use this hypothetical table to conclude **SAE is always cheaper**. If an enterprise already has underutilized ACK nodes, marginal compute for a small service can be low; conversely, lacking Kubernetes staff makes ACK/EDAS operations costly.

To compare fairly:

1. Benchmark the **identical image/code, dataset, and request rate**.
2. Count **daily peak EDAS instances**, not average instances.
3. Measure actual ECS/ACK hours, requests/limits, node packing, and downtime.
4. Add **load balancers, NAT, RDS, OSS, ACR, ARMS/MSE**, and transfer.
5. Factor in **ops/incident engineering time**, migration costs, and compliance.
6. Test scaling at peak load, not just steady baselines.

### 17.2. Scale-Out Risks and EDAS Billing

Scenario: an app normally runs 10 Pods, HPA bursts to 80 Pods during a 30-minute flash sale, then scales back to 10.

- **Kubernetes compute bill** reflects CPU/node/pod usage over duration.
- **EDAS Standard pay-as-you-go bill** reflects **daily peak application instances** per docs, so the 80-Pod spike sets the day's PaaS billing peak.
- **MSE/ARMS/SLB and logs** rise with traffic and requests.
- **RDS connection storms** from 70 new Pods can cause outages without pool caps.

Set **`maxReplicas`**, rate limits, capacity guards, and budget alerts, pre-warming bounded Pod pools when needed. Scaling down quickly after peaks saves compute for the rest of the day, yet **cannot erase the day's recorded peak instance count** in EDAS billing.

### 17.3. When Is EDAS a Sound Investment?

Look beyond per-instance PaaS pricing. EDAS pays off when it:

- Cuts deployment failures and mean time to recovery (MTTR).
- Standardizes releases/rollbacks across many apps and environments.
- Eliminates custom glue code for service governance, routing, and observability.
- Lets legacy Java teams adopt cloud-native practices incrementally without jumping straight into raw K8s.
- Enforces consistent auditing, permissions, and control planes per policy.

For a standalone web app running **one Docker image** with simple autoscaling and no governance requirements, EDAS's cost and complexity may **not be worthwhile** compared to SAE or direct ACK.

## 18. Platform Decision Process Using Weights and Hard Gates

Before scoring candidates, screen against **hard exclusion gates**:

- Supports required **frameworks/JDKs/runtimes/OS/devices**?
- Runs in required **regions, VPCs, tenancy, and data residency**?
- Meets minimum **SLAs/SLOs, RTO/RPO, and audit** rules?
- Supports least-privilege IAM/Secrets without overbroad roles?
- Sufficient quotas, capacity, licensing, and team skills to operate?
- Valid **rollback/migration** paths for DB schemas and dependencies?

Only then score the 4–6 feasible options:

| Criterion | Suggested weight | Evidence gathering |
|---|---:|---|
| Availability/SLOs and recovery time | 25% | Load tests, failure drills, canary rollbacks |
| Monthly total cost (cloud + O&M) | 25% | Billing estimates, usage, staffing |
| Deployment speed/release governance | 20% | Deploying a version, rollback, change audits |
| Microservice governance | 15% | Traffic splitting, circuit breaking, auth, Nacos demos |
| Security/compliance | 10% | IAM scoping, secrets, auditing, data handling |
| Portability/lock-in | 5% | Redeploying images/JARs across ACK/SAE/ECS |

**Score = sum(weight × normalized score)**, never letting high points override a failed hard gate (such as unsupported HSF runtime or broken production IAM isolation).

### 18.1. Shortlist Comparison

| Question | EDAS on ECS | EDAS on ACK | SAE | Direct ACK |
|---|---|---|---|---|
| Team knows Linux/VMs, new to K8s | Easy adoption | Must learn ACK | Fairly smooth | Must learn K8s |
| Many Java microservices needing governance | Fits well | Fits well | Fits if features suffice | Must integrate MSE/mesh manually |
| Standardized Kubernetes/GitOps already exists | Underutilized | Works if ownership aligned | No direct K8s control | Fits well |
| Rapidly fluctuating traffic | ECS scaling slower | HPA + node pools | Managed autoscale | HPA + node pools/ECI |
| Needs root access / host daemons | Full ECS control | Available on ECS nodes if allowed | Restricted | ACK ECS nodes fit |
| Minimize server/cluster O&M | Still manages VMs | Still manages ACK | Strong advantage | Team manages K8s |
| Pod-peak billing exposure | ECS count + EDAS | Pod count + EDAS | Per SAE SKU/model | Zero EDAS PaaS fee |

Evaluate **from actual workloads**, never hype or serverless buzzwords. Migrating legacy HSF to cloud may justify EDAS on ECS to lower risk; minimizing K8s ops on simple apps favors SAE.

## 19. Migration Planning and Avoiding Lock-In

### 19.1. From ECS Scripts to EDAS ECS

1. Inventory VMs, JDK/Tomcat versions, deploy mechanics, ports, configs, cron jobs, and local disk state.
2. Standardize JAR/WAR builds, health checks, startup/shutdown, logging, and app versioning.
3. Spin up an EDAS staging cluster with test VMs and install the EDAS Agent per docs.
4. Wire registry/configs and launch the app in EDAS **without live traffic first**.
5. Verify service discovery, RDS/OSS links, throughput, logging, and costs.
6. Canary/phased cutover on authorized traffic, group by group.
7. Retire old SSH scripts while keeping rollback paths to known-good artifacts/VMs.
8. Train on-call teams and update RAM/monitoring permissions.

### 19.2. From EDAS ECS to EDAS ACK

1. Package apps as container images or EDAS-supported JAR/WAR managed runtimes.
2. Externalize configs, secrets, and state from VMs; drop `hostPath` or local file dependencies.
3. Standardize **readiness/liveness/startup probes**, CPU/memory limits, and graceful termination.
4. Push images to **private ACR** and verify ACK image-pull identities/VPC links.
5. Provision/import an ACK staging cluster; verify add-ons and EDAS permissions.
6. Deploy matching versions and run integration tests/DR drills.
7. Shift traffic via phased/blue-green cutovers while monitoring traces and DB metrics.
8. Retire ECS clusters only after data migrations, rollback windows, and billing reconcile.

### 19.3. From EDAS to SAE or Direct ACK

**EDAS → SAE:** verify framework/runtime support, registry/config, gateways, scaling semantics, IAM, logging/tracing, and SAE pricing. There is no universal "Export EDAS app → Import SAE" button. You leave direct ACK management behind and adapt release, discovery, and network workflows.

**EDAS → Direct ACK:** leverage existing OCI images, Kubernetes namespaces, Services/Ingresses, and GitOps. Replace EDAS-specific governance/config/agents with **MSE, ARMS, ASM, K8s controllers, or chosen tools** while preserving SLOs and audits.

**MSE Nacos portability:** apps built on standard Nacos APIs move across runtimes more smoothly than code coupled to bespoke scripts/vendor APIs, though auth, endpoints, versions, and client compatibility still require validation.

### 19.4. Data and Rollback Rules

- Use **expand–migrate–contract** on RDS schema changes so two app versions run concurrently.
- Never change **runtime, schema, and registry/config** all on the same day without a migration plan.
- Measure how much traffic still hits the old version; never rely on DNS TTL as an instant cutover guarantee.
- Enforce **idempotency** on queue consumers so parallel cutover workers never duplicate events.
- Retain artifact digests and config snapshots covering committed RTO/RPO windows.
- Capture test evidence, rollback triggers, and sign-offs before tearing down source environments.

## 20. EDAS and Microservices Troubleshooting Matrix

| Symptom | Possible cause | What to check |
|---|---|---|
| Cannot create EDAS app | EDAS unactivated, edition/instance quota, missing RAM rights | EDAS account, edition, quotas, authorization |
| ECS/ACK cluster missing | Wrong region/microservice namespace, un-synchronized/un-imported, missing RAM role | Resource Management, cluster status, permissions |
| EDAS ECS deploy fails | Agent stopped, wrong JDK/Tomcat/HSF runtime, broken package | EDAS Agent, instance logs, deployment records |
| ACK import fails | Cluster version/role, add-on conflict, network/quotas | Import prechecks, ACK cluster status, components |
| ACK Pod Pending | Out of node/vSwitch IPs, ResourceQuota, scheduling, PVC | `kubectl describe Pod/Events`, node/CSI status |
| ACK Pod ImagePullBackOff | Private ACR credentials, helper, VPC, image ref | Registry domain, IAM, Events, ACR metadata |
| Java app CrashLoopBackOff | Wrong main class, JVM flags, memory, missing secrets | App logs, container exit codes, memory/OOM |
| App Running yet 503 | Readiness fails, RDS/MSE unreachable, LB backend unhealthy | ARMS traces, probes, networking, RDS connections |
| Spring Cloud provider missing | Nacos namespace/registry endpoint, auth, service name | MSE service list, config, agent logs |
| Canary gets zero traffic | SLB/Ingress path bypasses rules, wrong governance, framework limits | Routing topology, version traces, EDAS canary limits |
| HSF canary unavailable | EDAS K8s canary does not support HSF | Switch to verified phased/blue-green |
| Timeouts during releases | Missing graceful shutdown/draining, retry bursts | EDAS change records, traces, request logs |
| Stale/wrong config loaded | Legacy ACM, wrong MSE namespace/group, unrefreshed | Config version, endpoint, MSE audit, restart policy |
| HPA scales up yet errors persist | RDS pool/ALB/unready Pods, image cold starts | Healthy instances, DB connections, readiness |
| EDAS bill high after traffic drops | Daily peak application instances | Billing, daily peaks, subscription overages |
| Charges remain after ECS stopped | EDAS ECS instance still in cluster; independent disk/EIP fees | EDAS inventory, ECS billing, resource retention |
| Missing logs | ARMS agent, SLS collection, region, license, retention | EDAS add-ons, SLS project/logstore, ARMS subscription |
| Rollback to old version fails | Deleted image/JAR, incompatible config/schema | Artifact registry, MSE config, RDS migration history |

### 20.1. Post-Deploy Incident Investigation Sequence

1. **Scope:** record EDAS app ID, region, microservice namespace, ECS/ACK cluster, runtime version, and failure start time.
2. **Check change records:** inspect recent deploys, scales, restarts, or config edits.
3. **Check runtime:** ECS Agent/Java process or Kubernetes Pods/Events/containers.
4. **Check artifacts:** JAR version/digest, ACR image pulls, JDK/memory, configs.
5. **Check registry/config:** MSE Nacos health, service registration, right namespace/group.
6. **Check request path:** ALB/Ingress/Gateway → app → downstream RPC → RDS/OSS.
7. **Check ARMS traces and SLS logs:** isolate code bugs, timeouts, and network errors.
8. **Evaluate rollback:** if caused by a release with compatible data schemas, revert to known-good artifact; if registry/network, fix the dependency.
9. **Re-verify:** readiness, healthy backends, smoke tests, p95 latency, 5xx rates.
10. **Write postmortem:** root cause, service impact, cost impact, preventive actions.

Avoid "firefighting" by blindly bumping all CPU/RAM or opening Security Groups to `0.0.0.0/0` before diagnosing—this wastes money and opens holes without fixing the root cause.

### 20.2. Read-Only Kubernetes Inspection Commands in ACK

~~~bash
# Run against the authorized Kubernetes context/namespace only.
kubectl config current-context
kubectl -n commerce-staging get deployments,pods,services -o wide
kubectl -n commerce-staging get events --sort-by=.lastTimestamp
kubectl -n commerce-staging describe pod <POD_NAME>
kubectl -n commerce-staging logs <POD_NAME> --tail=100
kubectl -n commerce-staging get deployment order-service -o yaml
~~~

These commands **inspect Kubernetes state only**, not deploy via EDAS. Where EDAS owns resources, avoid running **`kubectl set image/scale`** alongside EDAS APIs without explicit ownership rules.

## 21. Sandbox Lab: Choosing EDAS for a Java Application

**Scenario:** A Spring Boot **order-service** depends on a test RDS and a mock OSS endpoint. The team has access to a sandbox ECS or ACK cluster and wants to compare against SAE. **The learning objective is mastering the PaaS decision—creating paid infrastructure is optional.**

### 21.1. Safe Preconditions

- Authorized test account with budget caps; zero production credentials.
- Access to EDAS **Standard** or eligible tier, and an owned sandbox ECS/ACK cluster.
- Demo JAR/WAR or OCI image containing **no secrets**.
- Mock RDS/OSS data only; never process real payments or email real customers.
- Permitted log/metric viewing tools.
- If lacking accounts/quotas/budgets, complete as a **paper architecture exercise** without purchasing EDAS Professional/Platinum or spinning up ACK clusters unapproved.

### Part A — Building the EDAS, SAE, and ACK Decision Table

1. Record inputs: **framework/version, JDK, CPU/RAM, replicas, peak QPS, SLOs, storage, external dependencies**.
2. Evaluate three options: **EDAS ECS**, **EDAS ACK**, and **SAE** (or direct ACK if team already runs Kubernetes).
3. For each option, specify **IAM permissions, VPC routes, registry/config, health checks, deployment format**.
4. Score options against hard gates and Section 18 weights.
5. State disqualifying criteria, e.g., incompatible HSF runtime or team unpermitted to manage ACK.
6. Estimate **daily peak EDAS instances** plus separate compute costs.

**Deliverable:** reasoned decision matrix—do not force EDAS if evidence favors SAE/ACK.

### Part B — Deploying One Baseline Version

Pick **one** authorized EDAS sandbox environment:

1. Verify **EDAS activation, edition, microservice namespace**, cluster region, and quotas.
2. If on ECS, verify EDAS Agent, ECS permissions, and compatible JAR.
3. If on ACK, verify imported cluster and private ACR image-pull permissions if using OCI images.
4. Create app **order-service-lab**, version **1.0.0**, minimal budget-safe replicas (e.g., 1 in sandbox, noting it is not production HA).
5. Deploy via EDAS Console/API per version guide.
6. Inspect status, health endpoint, logs, service discovery, and test RDS/OSS links.
7. Record version, environment, cluster, compute specs, image digest/package checksum, and change record ID.

**Never print** AccessKeys, RDS passwords, registry credentials, or signed OSS URLs in submissions.

### Part C — Practicing Service Governance

1. Add **`inventory-service-lab`** or a mock downstream.
2. Have `order-service` call `inventory-service` via supported service discovery.
3. Inject simulated downstream 5xx errors or latency in the sandbox.
4. Compare behavior before and after configuring **timeouts, bounded retries, or circuit breakers** (where edition/features permit).
5. Measure error rates, response latency, and retry counts, confirming zero duplicate mock orders.
6. Capture ARMS trace/service names for test calls, or document how it would be instrumented if unlicensed.

**Pass criterion:** prove the policy changed traffic behavior; merely opening governance menus does not pass.

### Part D — Canary/Phased Release

1. Build version **1.1.0** adding a response header such as **`X-App-Version: 1.1.0`**, with unchanged data schema.
2. Prepare a release record and rollback criteria, retaining artifact 1.0.0.
3. If framework and edition support it, use **canary/phased release** on a subset of instances.
4. Verify live requests hit the new version at expected proportions/routes without raising ARMS errors/latency.
5. Execute **manual approval** before promoting remaining batches per workflow.
6. In the sandbox, simulate a harmless canary error and roll back to 1.0.0.
7. Document **HSF/SLB direct-traffic** caveats if canary is constrained; never force invalid canary configs.

If your lab has only one instance, meaningful traffic splitting cannot run live; model a **paper phased-release simulation** rather than buying extra instances.

### Part E — Cost and Cleanup

1. Reconcile ECS instances/ACK Pods vs. **EDAS application instances**.
2. Estimate daily peak under Standard pay-as-you-go plus compute and supporting services.
3. Itemize whether ARMS/SLS/MSE/ALB/NAT/RDS/OSS incur separate fees.
4. Revert to the known-good version or stop the lab per procedure.
5. Delete only **lab-owned EDAS apps and compute resources** after checking dependencies/permissions; never delete shared ACK clusters, VPCs, MSE Nacos, or other teams' namespaces.
6. Check for lingering EIPs, SLBs, disks, ACR images, or retained logs.
7. Verify post-settlement billing to confirm all lab charges stopped.

**Pass criteria:** justified platform choice, verified baseline deploy with health/logs, governance test, canary/rollback plan, EDAS + infra cost sheet, and cleanup checklist.

## 22. Real-World Enterprise Selection Scenarios

### 22.1. Company A — Migrating Traditional Java Microservices

**Current state:** 15 Spring Cloud and Dubbo services on ECS VMs using inconsistent SSH scripts, causing config drift and rocky releases. Team lacks deep Kubernetes engineers.

**Evaluation path:** **EDAS on ECS** preserves familiar Linux/JAR runtimes while standardizing governance and monitored releases. Plan separately to migrate legacy registries/configs to MSE Nacos, standardize Java versions, add ARMS tracing, CI pipelines, and RAM scoping.

**When to reconsider?** If the team wants out of OS patching/VM management and workloads fit SAE, weigh **SAE** against EDAS ECS on cost and feature limits before locking in.

### 22.2. Company B — Standardized Kubernetes with GitOps

**Current state:** 70 Java/Go/Node.js services on ACK with Helm, GitOps, MSE Nacos, ARMS, and admission policies. Platform engineers already ship by digest and traffic policy.

**Evaluation path:** **Direct ACK** likely fits better without adding an EDAS control plane duplicating existing workflows. **EDAS on ACK** remains worth testing only if unified service governance, canary UX, and enterprise support add clear value without fighting GitOps ownership.

**Hard gate:** if importing the cluster alters existing components/roles or breaks current automation, do not import the production cluster.

### 22.3. Company C — Small SaaS App with Variable Traffic

**Current state:** 3 Spring Boot APIs, quiet overnight, peaking for 30–60 minutes daily, no full-time K8s ops staff.

**Evaluation path:** **SAE** provides managed runtimes, autoscaling, and minimal ops. Compare CPU/RAM sizing, min-replica costs, cold starts, ARMS/governance entitlements, and ALB/NAT/RDS bills against EDAS/ACK.

**Hard gate:** if the app requires host/kernel privileges or custom daemons, SAE will not fit; evaluate ECS/ACK.

### 22.4. Company D — HSF and Enterprise Contracts

**Current state:** Long-standing HSF estate across multiple business teams requiring strict auditing, access controls, and enterprise support, planning gradual migration to Dubbo/Spring Cloud.

**Evaluation path:** An eligible EDAS edition supports existing HSF runtimes, **yet never assume HSF supports Kubernetes canary like Dubbo**. Plan phased deployments, registry migration, OpenJDK compatibility checks, and domain-by-domain testing. Evaluate Professional/Platinum based on concrete support/contract terms rather than buying solely for the "enterprise" label.

## 23. Self-Assessment Questions

1. Is EDAS an application-management PaaS or a serverless runtime equivalent to SAE?
2. Why does EDAS on ECS still require managing ECS capacity, OSes, and networking?
3. How does EDAS on Kubernetes differ from EDAS on ECS in defining one application instance?
4. How do Spring Cloud/Dubbo/HSF deployment capabilities differ between ECS and ACK?
5. Does an EDAS microservice namespace mean the same thing as an ACK Kubernetes namespace or ACR namespace?
6. When should you choose EDAS over ACK + MSE + ARMS + GitOps alone?
7. When is SAE better than EDAS for a web API?
8. What problem does MSE Nacos solve, and why isn't MSE an app-hosting runtime?
9. What changed with legacy ACM, and where should centralized configs migrate?
10. Per EDAS Standard pay-as-you-go docs, how does an HPA burst to 100 Pods for 20 minutes affect that day's PaaS fee?
11. Why calculate **EDAS fees** and **ECS/ACK compute fees** as separate line items?
12. When importing an ACK cluster into EDAS, what add-ons, RAM impacts, and running apps must you watch?
13. How do Java JAR/WAR on ECS and container images on ACK differ?
14. Why can a canary miss expected traffic when SLB forwards straight to the app?
15. Per EDAS docs, what limitation does Kubernetes canary have with HSF?
16. When rolling back a JAR/image, does the database schema revert automatically?
17. When a microservice spikes 5xx errors, why shouldn't you blindly raise replicas?
18. Which metrics beyond CPU prove a canary succeeded?
19. Why can an app be Running yet return 503 to users?
20. Can EDAS Console and GitOps co-manage one Deployment simultaneously without rules?
21. What belongs in a release record for auditing and rollback?
22. When is building a custom platform on ACK more economical than EDAS?
23. Which permissions must be separated across CI deploy role, runtime role, and ACR pull identity?
24. After deleting a lab EDAS app, which cloud resources can keep accruing charges?

**Hints:** (1) EDAS is app PaaS, SAE is managed serverless hosting; (2) compute still runs on ECS; (3) ECS instance vs. K8s Pod; (4) framework/runtime/mesh and image support differ; (5) no; (6) when unified governance/release value outweighs cost; (7) want minimal O&M/elasticity without K8s control; (8) service registry/config, does not host app code; (9) ACM is offline, move to MSE Nacos; (10) daily peak application instances; (11) two distinct billing layers; (12) import can install agents/add-ons; (13) OS/agent vs. K8s runtime; (14) bypasses governance routing; (15) HSF unsupported in EDAS Kubernetes canary; (16) no; (17) bottleneck may be DB/registry/network; (18) latency, errors, traces, business metrics; (19) readiness/dependencies; (20) avoid without strict ownership split; (21) commit/digest/version, config, approver, rollback; (22) already have GitOps/MSE/ARMS/platform engineers; (23) least privilege; (24) ECS/ACK, RDS, ALB, NAT, disks, OSS, ACR, logs.

## 24. Official Alibaba Cloud Documentation

Public docs below were used to verify EDAS/SAE characteristics **per 2026 updates**. UIs, regions, editions, prices, and feature terms change; verify against your live account/tier before production deployment.

- [What is EDAS?](https://www.alibabacloud.com/help/en/edas/product-overview/what-is-edas) — PaaS definition, frameworks, and ECS/ACK/hybrid environments.
- [EDAS terms and concepts](https://www.alibabacloud.com/help/en/edas/product-overview/terms) — ECS clusters, Kubernetes clusters, microservice namespaces, Swarm phase-out.
- [EDAS editions](https://www.alibabacloud.com/help/en/edas/product-overview/editions) — Standard/Professional/Platinum and billing availability.
- [EDAS billing overview](https://www.alibabacloud.com/help/en/edas/product-overview/billing-overview-1) — per-application-instance billing, daily peak, separate infrastructure fees.
- [EDAS billable items](https://www.alibabacloud.com/help/en/edas/product-overview/what-are-the-billable-items-for-edas) — subscription quotas and pay-as-you-go overages.
- [EDAS workflow](https://www.alibabacloud.com/help/en/edas/getting-started/use-edas-to-create-applications) — cluster creation, import, app creation, monitoring.
- [Choose ECS or Kubernetes deployment environments](https://www.alibabacloud.com/help/en/edas/getting-started/select-an-environment-to-deploy-applications) — Java/polyglot differences.
- [EDAS ECS application management](https://www.alibabacloud.com/help/en/edas/user-guide/overview-10) — JAR/WAR deployments and lifecycles.
- [EDAS Kubernetes application types](https://www.alibabacloud.com/help/en/edas/user-guide/overview-16) — Java agent, polyglot service mesh, artifact methods.
- [Deploy Java JAR/WAR on EDAS ACK](https://www.alibabacloud.com/help/en/edas/user-guide/use-a-jar-or-war-package-to-deploy-an-application-in-an-ack-cluster) — ACK import and runtime/monitoring add-ons.
- [EDAS application O&M](https://www.alibabacloud.com/help/en/edas/user-guide/overview-7) — lifecycle, scaling, logs, events, traffic.
- [EDAS Kubernetes canary releases](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-implement-canary-releases-of-applications-in-kubernetes-clusters) — manual approvals, framework/Ingress limitations.
- [EDAS application configuration](https://www.alibabacloud.com/help/en/edas/user-guide/overview-1) — ACM offline, migrating to MSE Nacos.
- [EDAS cloud service integrations](https://www.alibabacloud.com/help/en/edas/user-guide/cloud-service-integration) — VPC, ACK, ARMS, SchedulerX.
- [EDAS application development](https://www.alibabacloud.com/help/en/edas/developer-reference/overview-of-application-development) — Spring Cloud, Dubbo, HSF, governance.
- [What is SAE?](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine) — managed serverless app hosting and autoscaling.
- [SAE hosting](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — deploying JAR/WAR/OCI images without managing K8s nodes.
- [SAE scenarios](https://www.alibabacloud.com/help/en/sae/product-overview/scenarios) — Spring Cloud/Dubbo, traffic peaks, CI/CD.

**Conclusion:** **EDAS fits enterprises needing a unified application operations and microservice governance plane across ECS/ACK/hybrid**, especially for existing Java estates. **SAE** usually fits better when heavily minimizing infrastructure operations to focus purely on apps, while **direct ACK** fits platform teams who already master Kubernetes/GitOps. Base final decisions on **SLOs, framework compatibility, data and security, release governance, operational ownership, EDAS per-instance fees plus infrastructure, and migration/rollback plans**.
