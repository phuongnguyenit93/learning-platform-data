# Failure Domain and Single Point of Failure Analysis

> **Chapter:** Reliability Design  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Designing and operating applications on Alibaba Cloud across RAM, VPC, ECS, OSS, RDS, ACK, load balancing, serverless, and integrated services; ensuring scalability, observability, security, and cost control.
>
> **Running Example:** A Java/Spring Boot order placement system running on Container Service for Kubernetes (ACK), receiving traffic via DNS and Application Load Balancer (ALB), using ApsaraDB RDS for order storage, OSS for invoices, and a queue for event processing.

## 1. Why Does Increasing Replicas Not Guarantee Higher Reliability?

Suppose a team deploys three `checkout-api` Pods and declares the application has high availability. However, all three Pods run on the same ECS node, in the same availability zone (AZ), and share a single RDS database. When that node, AZ, or database fails, **all Pods can lose serving capability simultaneously**. This is a common mistake: counting replicas without checking whether components share a **failure domain**.

Another system spans multiple AZs but shares a single non-refreshable STS credential, a disabled KMS key, a misconfigured NetworkPolicy, or a bad GitOps commit deployed simultaneously everywhere. These causes still impact multiple replicas regardless of their placement across different hosts and AZs.

Questions to ask:

1. Which components can fail together from **a single cause**?
2. Which component failure completely breaks a user-facing function?
3. Does one component's failure cascade into other components?
4. Does the remaining portion have sufficient **capacity** to serve after losing a failure domain?
5. Have failover and recovery mechanisms been **drilled with evidence**?

This lesson helps analyze **failure domains**, **single points of failure (SPOF)**, correlated failures, and how to isolate blast radius, enabling appropriate design choices with Alibaba Cloud products.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Distinguish failure domain, fault isolation, SPOF, common-mode failure, and blast radius.
- Draw dependency graphs from both the request-serving path and recovery path perspectives.
- Identify minimal cut sets and build an architectural risk register.
- Perform basic availability calculations under explicit independence assumptions.
- Design multi-AZ setups on ECS/ACK, ALB, and RDS; select appropriate OSS redundancy.
- Identify logical SPOFs in RAM, KMS, DNS, NAT, CI/CD, queues, and third-party dependencies.
- Separate HA, backup, replication, and disaster recovery (DR).
- Design N-1 capacity, health checks, circuit breakers, timeouts, and graceful degradation.
- Conduct safe game days and measure results against SLI/SLO, RTO/RPO.
- Balance reliability, latency, cost, and compliance constraints.

## 2. Foundational Concepts

| Term | Explanation | Example |
|---|---|---|
| **Failure domain** | A set of resources that can be simultaneously impacted by a shared cause of failure | Pods on a single node or resources within a single AZ |
| **SPOF** | A single point of failure whose loss completely disables an essential function | A single database that every checkout request must write to |
| **Common-mode failure** | Multiple replicas failing due to the exact same root cause | A bad configuration rolled out to all Pods simultaneously |
| **Blast radius** | Scope of users or services affected by an incident | One node, one AZ, one region, or all tenants |
| **Fault isolation** | Preventing a failure in one domain from impacting another domain | Spreading across nodes/AZs and isolating namespaces/resources |
| **Fault containment** | Limiting how far failures propagate | Timeouts, rate limits, bulkheads, circuit breakers |
| **Redundancy** | Having alternative components for compute or data | Multiple ECS nodes / RDS standby / OSS ZRS |
| **Failover** | Switching operations over to a healthy component | RDS primary-secondary switchover |
| **Graceful degradation** | Continuing to provide partial correct functionality when a dependency fails | Order placement works even if confirmation emails are delayed |
| **Quorum** | Minimum number of agreeing components required to continue | A system requiring 2 out of 3 nodes |
| **HA** | Design that minimizes disruption during failures | Multi-zone workloads and database failover |
| **DR** | Recovery after a large-scale disaster | Recovering to a completely different region |
| **RPO/RTO** | Target data loss tolerance and recovery time objective | Maximum 5 minutes of data and 30 minutes of outage |
| **SLI/SLO** | Service quality indicators and objectives | 99.9% of valid order operations succeed |

An architecture that tolerates the loss of **one Pod** does not automatically tolerate the loss of **one node**. An architecture that tolerates the loss of **one AZ** does not guarantee tolerance for **an entire region**. Fault tolerance must always be stated in terms of **specific failure scenarios**.

## 3. Failure Domain Layers on Alibaba Cloud

### 3.1. Physical and Logical Fault Domains

~~~mermaid
flowchart TD
    REGION["Alibaba Cloud Region"] --> AZA["Availability Zone A"]
    REGION --> AZB["Availability Zone B"]
    AZA --> N1["ECS host / ACK node A1"]
    AZA --> N2["ACK node A2"]
    AZB --> N3["ACK node B1"]
    AZB --> N4["ACK node B2"]
    N1 --> P1["checkout Pod A"]
    N3 --> P2["checkout Pod B"]
    REGION --> COMMON["Shared logical dependencies"]
    COMMON --> IAM["RAM / KMS / DNS"]
    COMMON --> DB["RDS / ACR / config"]
~~~

Layers typically requiring evaluation:

1. **Process/Pod:** JVM crash, OOM, thread starvation, misconfiguration.
2. **VM/node/physical host:** ECS instance, underlying host, and local networking.
3. **Rack/switch/storage path:** multiple VMs may share underlying hardware or network paths.
4. **Availability Zone:** independent infrastructure zone within a region, designed to isolate AZ-level failures.
5. **Region:** multiple AZs in the same region still share certain regional risks.
6. **Account/IAM/control plane:** permission, quota, API, or administrative operation issues can span multiple AZs/regions.
7. **Software/data/configuration:** bad release, migration error, revoked key, or replicated data deletion.
8. **Third party:** DNS registrar, IdP, payment provider, connectivity carrier.

Per Alibaba Cloud documentation, AZs within a region are connected via internal networking but designed for fault isolation; **AZ support varies by product**. One cannot assume every service supports the same AZs just because ECS does. [ECS Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones).

### 3.2. Multi-host, Multi-zone, and Multi-region

| Distribution | Better-tolerated failures | Remaining latent failures |
|---|---|---|
| Two Pods on the same node | Single Pod/process crash | Node, AZ, region, shared config |
| Two nodes on different hosts in the same AZ | Single host/node failure | Loss of AZ, network zone, shared DB |
| Nodes across two AZs in the same region | Loss of one AZ if capacity is sufficient | Loss of region, IAM, DNS, shared config |
| Multiple regions | Loss of one region with proper DR/cutover | Shared logic bugs, operator error, replicated bad data |
| Multiple accounts/regions | Certain isolated IAM/account failures | Shared IdP/CI/CD/PKI, shared operations organization |

**Multi-AZ does not automatically mean multi-region.** **Multi-region does not automatically mean active-active.** A primary and standby region can experience a long RTO if resources, replication, and traffic steering procedures are not prepared in advance.

### 3.3. Failure Domains Are Not Just Hardware

A single person holding permission to recover a KMS key or update a DNS record can also be an operational SPOF. A pipeline deploying the same buggy image across all three AZs can create a **common-mode failure**. A feature relying on a shared payment provider can impact all customers even when cloud infrastructure is completely healthy.

Therefore, analysis must include **people, processes, configuration, data, permissions, and off-cloud providers**.

## 4. Start From User Journeys and Quality Objectives

Do not hunt for SPOFs by counting resources first; define critical functions first:

| Journey | Success condition | Impact when lost |
|---|---|---|
| Checkout | Place valid order, persist durably, and confirm accurately | Revenue and transactions |
| Login | Authenticate account and establish session | Unable to access application |
| Browse catalog | Serve product data within acceptable latency | Degraded experience; cache can be used |
| Download invoice | Only authorized users download the right invoice | Data and compliance impact |
| Send notifications | Events processed within deadline | Can be delayed if business permits |
| Admin operations | On-call operators can observe and intervene | Increases MTTR during incidents |

For example, the checkout SLO is **99.9% of valid operations succeed over 30 days**. Map the path every request traverses, explicitly marking dependencies as **mandatory** or **degradable**.

**A single RDS instance can be a SPOF for checkout**, whereas email notification may not be a SPOF if delivery is decoupled via a transactional outbox and does not block order confirmation. Whether something is a SPOF always depends on the definition of **the function being protected**.

## 5. Drawing Dependency Graphs From Two Perspectives

### 5.1. Serving Graph

~~~mermaid
flowchart LR
    USER["Client"] --> DNS["DNS"]
    DNS --> ALB["WAF / ALB"]
    ALB --> API["ACK checkout-api"]
    API --> INV["inventory-api"]
    API --> DB[("RDS orders")]
    API --> OSS[("OSS invoices")]
    API --> Q["Event queue"]
    API --> AUTH["RAM / KMS / IdP"]
~~~

For each node, document:

- How many replicas exist and in which hosts/AZs/regions are they placed?
- If the node fails, is there an alternative serving path?
- Are replicas genuinely independent or do they share an upstream dependency?
- During failover, how long does it take and is data lost?
- Does a single surviving replica have enough throughput/connection capacity?
- Is the failure detected by SLIs and does it have an assigned owner?

### 5.2. Recovery Graph

~~~mermaid
flowchart LR
    INCIDENT["Node/AZ outage"] --> SCALE["ACK autoscaling / scheduler"]
    SCALE --> NETWORK["VPC / IP / subnet / routes"]
    SCALE --> IMAGE["ACR image digest"]
    SCALE --> SECRETS["RAM / STS / KMS"]
    SCALE --> CONFIG["GitOps / Helm / Config"]
    IMAGE --> READY["New Pods Ready"]
    SECRETS --> READY
    CONFIG --> READY
    NETWORK --> READY
    READY --> ALB["ALB health checks"]
    ALB --> REC["User journey recovered"]
~~~

An ACR repository **is not necessarily on the request path of running Pods**, yet it is a dependency whenever new nodes must pull images. If the registry becomes unreachable, scale-out or recovery can fail even while current traffic is not yet broken.

Similarly, GitOps, RAM, KMS, DNS, and backups may not be invoked on every request, yet they still dictate RTO.

## 6. Using Fault Trees to Uncover SPOFs

### 6.1. Top Event: Unable to Place an Order

~~~mermaid
flowchart TD
    T["Checkout failed"] --> OR{"Any branch causes failure?"}
    OR --> NET["Cannot reach API"]
    OR --> APP["API cannot process"]
    OR --> DATA["Cannot commit order"]
    NET --> DNS["DNS misconfigured"]
    NET --> ROUTE["ALB / Ingress failed"]
    APP --> POD["No Ready Pods remaining"]
    APP --> AUTH["Auth/secret dependency failed"]
    DATA --> RDS["RDS unavailable"]
    DATA --> PERM["DB permissions revoked"]
~~~

Fault trees represent **OR/AND** relationships between failures. If a single condition suffices to disable a function, it is potentially a SPOF; if two independent simultaneous failures are required, that represents meaningful redundancy.

### 6.2. Minimal Cut Sets

A **cut set** is a set of failures that together suffice to cause the top event; a **minimal cut set** is a set where removing any single failure renders it no longer sufficient to cause the top event.

Illustrative cases:

- System with a single mandatory RDS instance: **{RDS unavailable}** is a single-element cut set.
- Two independent Pods, each sufficient for load: **{Pod A down, Pod B down}** is a two-element cut set.
- Two Pods on the same node: **{node down}** collapses back into a single-element cut set.
- Two AZs running the same bad config simultaneously: **{bad config rollout}** can be a single-element cut set.

Do not evaluate redundancy by "having two replicas," but by **the minimal cut sets that remain** and the probability of correlated failures.

### 6.3. Failure Cause Inventory

| Top event | Single cause | Impact | Control |
|---|---|---|---|
| Cannot reach checkout | Misconfigured DNS record | All clients | IaC review, staged DNS changes, synthetic checks |
| No compute capacity | All Pods lost on same node | Entire service | Multi-node/multi-AZ scheduling |
| Cannot write order | Single RDS primary fails | Transactions | HA RDS multi-zone, app reconnect |
| Cannot download invoice | OSS LRS bucket loses AZ | Invoice feature | OSS ZRS where appropriate |
| Cannot decrypt secret | KMS key disabled | Multiple services | Permission/key governance, recovery plan |
| Scale-out fails | ACR/pull network unreachable | RTO/elasticity | Registry access, image retention |
| Multiple zones fail together | Bad release/config rollout | Most users | Canary/phased rollout |

## 7. Basic Availability Formulas and Assumptions

### 7.1. Series Components

If three components are all **mandatory** and failure events can be assumed independent:

\[
A_{\text{system}}=A_1A_2A_3
\]

With each component achieving **99.9%**:

\[
0.999^3 \approx 0.997003
\]

That is **99.7003%**. The more mandatory dependencies on the request path, the lower the end-to-end availability can drop.

### 7.2. Two Parallel Replicas

If two independent instances each have availability \(A\), **one instance has sufficient capacity**, and failover works:

\[
A_{\text{parallel}} = 1-(1-A)^2
\]

With \(A=0.99\), the result is **99.99%**. However, if both Pods share an AZ, an AZ failure breaks both together, invalidating the independence assumption.

### 7.3. Two-of-Three Quorum

With three independent nodes requiring at least two healthy nodes:

\[
A_{2/3}=3A^2(1-A)+A^3 = 3A^2-2A^3
\]

With \(A=0.99\), the result is **99.9702%**. Real-world quorum is further affected by network partitions, consensus, leader election, data state, and geographic distribution.

### 7.4. MTBF/MTTR

In a simple repairable-component model:

\[
A\approx \frac{MTBF}{MTBF+MTTR}
\]

**MTBF** is mean time between failures, and **MTTR** is mean time to repair/restore under the chosen definition. Reducing failure frequency improves reliability; reducing detection and recovery time reduces downtime.

**Warning:** these formulas are conditional mathematical illustrations, **not meant to derive real-world SLAs** when failures across AZs/regions, configuration, and accounts are correlated. Failover takes time, and surviving replicas can become overloaded.

## 8. Architectures With Many Replicas That Still Have Single Points of Failure

Suppose:

~~~mermaid
flowchart LR
    U["Client"] --> ALB["AZ-A-only ALB"]
    ALB --> N["1 ACK node"]
    N --> P1["Pod 1"]
    N --> P2["Pod 2"]
    N --> P3["Pod 3"]
    P1 --> R[("RDS Basic")]
    P2 --> R
    P3 --> R
    P1 --> O[("OSS LRS")]
~~~

SPOFs or risks:

1. All three Pods share one node → losing the node takes down the entire API.
2. Node and ALB are both in AZ A → losing AZ A takes down the entire serving path.
3. RDS Basic lacks HA standby unlike RDS High-availability Edition.
4. OSS LRS protects against certain hardware faults, which is insufficient if an entire AZ goes down.
5. A single bad GitOps config can break all three Pods.
6. Queue/email/purchase dependencies must still be classified as mandatory or optional.
7. No plan exists when an entire region or account experiences an incident.

**Do not conclude every single logical ALB instance is a SPOF.** ALB is a managed service with a multi-zone architecture; you must inspect instance settings, server groups, health checks, and backends. Likewise, a single RDS endpoint may front an HA cluster; you must verify the edition and placement.

## 9. Multi-AZ Design to Survive an AZ Loss

Improvements may include:

- ALB configured across two or more AZs depending on regional availability.
- ACK node pools placed in vSwitches belonging to distinct AZs with balanced distribution capability.
- `checkout-api` replicas spread by hostname and zone.
- Spare capacity so one surviving AZ can handle full load when the other AZ fails.
- RDS High-availability/Cluster Edition with primary/standby placed across appropriate AZs.
- OSS ZRS in supported regions/storage classes if AZ loss survival is required.
- Messaging and cache with their own HA/capacity, rather than assuming they match ECS capabilities.
- Secret/IAM/DNS/GitOps/ACR with recovery paths and controlled change processes.
- Backup/PITR and a separate DR region for failures HA cannot solve.

~~~mermaid
flowchart TD
    U["Users"] --> ALB["ALB multi-zone"]
    ALB --> A["AZ A: ACK nodes / checkout Pods"]
    ALB --> B["AZ B: ACK nodes / checkout Pods"]
    A --> DB["RDS multi-zone HA"]
    B --> DB
    A --> OSS["OSS ZRS in region"]
    B --> OSS
    A --> Q["Durable queue + outbox"]
    B --> Q
    DB --> BACKUP["PITR/Backup + DR plan"]
~~~

A system **fails to achieve AZ-loss tolerance** if one AZ still uniquely depends on a component located in the lost AZ, or if the surviving AZ lacks networking/capacity/permissions.

## 10. ECS: Host-Level Isolation and Deployment Sets

Alibaba Cloud ECS provides **deployment sets** to control placement of instances across physical hosts/racks/switches using high availability or low latency strategies, depending on supported instance families and zones.

- Spreading across hosts/racks reduces shared hardware failure risk within an AZ.
- Spreading across AZs reduces the risk of losing an entire AZ.
- Stricter placement constraints can make it harder to provision sufficient capacity in specific AZs or instance families.
- Instance types that do not support a deployment set strategy must have an alternative plan.

[ECS deployment sets documentation](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43).

### 10.1. ECS Checklist

| Question | Why it matters |
|---|---|
| How many instances exist and in which AZs? | Reveals the actual failure domain |
| Are instances on the same host/rack? | Detects shared hardware failure risk |
| Can Auto Scaling launch instances in the surviving AZ? | Ensures recovery capacity |
| Are Security Groups/roles correct for new instances? | Prevents instances launching without being able to serve |
| Do images/snapshots/IaC and data backups exist? | Reduces rebuild time |
| Do local disks hold critical state? | Prevents data loss when a host dies |
| Do ALB health checks remove unhealthy instances? | Reduces errors reaching users |

## 11. ACK: Distributing Pods Across Failure Domains

### 11.1. Deployment Replicas Are Not a Topology Guarantee

`replicas: 3` expresses a desired count of three running Pods; it **does not guarantee** they run across three AZs or three nodes. ACK supports multi-zone node pools and node topology labels; combining these with scheduler topology spread constraints improves distribution.

Typically nodes carry:

- **kubernetes.io/hostname** — distinguishes nodes.
- **topology.kubernetes.io/zone** — distinguishes availability zones.
- **topology.kubernetes.io/region** — distinguishes regions.

[ACK cluster HA documentation](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration).

### 11.2. Illustrative Deployment YAML

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.com/team/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

**Limitations of this example:**

1. The image digest and domain are placeholders and must be replaced with real artifacts.
2. Node pools must span two AZs with accurate node labels and adequate CPU/memory.
3. If only one AZ is eligible, `DoNotSchedule` can leave Pods Pending.
4. Across two AZs, four replicas may split 2–2. When one AZ is lost, two Pods remain, so **those two remaining Pods must have enough capacity** if the requirement is zero throughput drop.
5. Soft hostname spread does not guarantee each Pod sits on a separate node; hard isolation requires evaluating pod anti-affinity or `DoNotSchedule`.
6. Readiness/liveness probes only work if Spring Boot Actuator is installed and probes are enabled.
7. Readiness should verify request-serving capability; liveness should not restart every Pod just because the DB has a brief hiccup.
8. Resource requests/limits, quotas, and rolling update strategy must be tuned to actual load.

### 11.3. Pod Anti-Affinity

Pod anti-affinity expresses preferences or hard requirements not to co-locate identical Pods on the same node/zone. **requiredDuringSchedulingIgnoredDuringExecution** can leave Pods Pending when eligible nodes are scarce; **preferredDuringSchedulingIgnoredDuringExecution** does not guarantee strict separation.

Do not use hard zone anti-affinity with three replicas when only two eligible zones exist if all three Pods must be Ready: the third replica will not schedule.

### 11.4. PodDisruptionBudget

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: checkout
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
~~~

With four Pods, this PDB seeks at least three Pods available during **voluntary evictions** obeying the Eviction API, such as certain node drain operations. **PDB does not prevent power loss, AZ failures, or sudden node deaths.** When an AZ outage takes down two Pods, the PDB still cannot preserve three Pods.

If a PDB is overly strict, operations/drains/upgrades can be blocked indefinitely. Balance it against rollout strategy and sufficient capacity.

### 11.5. Autoscaling and Quota Limits

HPA/cluster autoscaler do not automatically solve every incident:

- Exhausted IPs in a vSwitch → Pods/ENIs cannot be allocated.
- Insufficient vCPU quota or instance types in the healthy AZ → new nodes cannot be provisioned.
- Inaccessible ACR registry → new images cannot be pulled.
- Exhausted RDS connection limit → adding Pods worsens failures.
- Broken metrics pipeline → HPA makes poor scaling decisions.
- Scale-out takes longer than RTO.

Surviving an AZ loss requires **measured headroom**, not merely an unverified autoscaling rule.

## 12. ALB: Multi-Zone, Health Checks, and Limitations

Alibaba Cloud Application Load Balancer supports multi-zone deployment. When a region supports multiple AZs, documentation recommends configuring at least two AZs to increase availability; vSwitches must correspond to the selected AZs. [ALB overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb).

An ALB review checklist:

1. Are two AZs actually enabled on the instance, or only one?
2. Are sufficient IPs reserved in each ALB vSwitch?
3. Do server groups have backends in healthy AZs?
4. Do health checks target the right port/path, timeouts, and thresholds?
5. Do Security Groups allow probes and traffic matching the topology?
6. Does session stickiness skew traffic onto specific backends?
7. When one AZ is lost, do surviving backends have enough RPS capacity?
8. Are 5xx/latency measured at ALB alongside checkout business SLIs?

### 12.1. Health Checks Do Not Replace Business Health

An application can return 200 on a health path while still failing to commit orders. Therefore, use both **readiness** and **business SLIs**.

Important behavior per ALB documentation: when all backends in a server group are marked unhealthy, ALB may **continue forwarding requests according to the scheduling algorithm (fail-open)** instead of rejecting everything. Do not assume all requests are automatically blocked when all backends fail health checks. [ALB Health Checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

## 13. RDS: Single Point of Failure on the Write Path

RDS is a managed service, but availability depends on **engine, edition, and topology**. For example, RDS MySQL:

- **Basic Edition** does not have high-availability standby like the HA edition.
- **High-availability Edition** has primary/secondary and can be single-zone or multi-zone.
- **Cluster Edition** uses a cluster model with separate read capabilities, depending on version/engine.
- Multi-zone primary/secondary provides better AZ fault tolerance than single-zone.
- During switchover, DB connections may be closed and applications must reconnect.

[RDS high availability documentation](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery), [RDS MySQL HA edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

### 13.1. RDS Review

| Design | Risk | Mitigation |
|---|---|---|
| Single RDS Basic instance | Instance/AZ failure impacts writes | HA edition and DR per BIA |
| HA in the same AZ | Survives host failure, not entire AZ outage | Primary/secondary in separate AZs |
| Having a read replica | Read-only replica is not automatically a write standby | Check topology/failover semantics |
| App pins primary IP | App fails to reconnect after failover | Use managed endpoint and connection handling |
| Excessive DB connections | Scaling Pods overwhelms the DB | Pool sizing, limits, monitoring |
| Single shared DB password leaked/revoked | Multiple services fail together | Secrets governance, scoped identity |
| Replication without backups | Logical errors replicate to standby | PITR, retention, restore drills |

### 13.2. Java Connection Handling

During RDS failover, use a connection pool with proper timeouts/validation, bounded retries for idempotent operations, and check transaction semantics. Do not blindly retry payments or order creation without an idempotency key.

Spring Boot YAML example, with environment values supplied securely:

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://db.example.internal:3306/orders
    username: app_user
    password: PLACEHOLDER_FROM_SECRET_MANAGER
    hikari:
      maximum-pool-size: 15
      connection-timeout: 3000
      validation-timeout: 1000
~~~

These strings are placeholders only. **Never store passwords in source code**; real deployments must load them from a secret store/identity and configure environments accurately. Pool sizes and timeouts must be tuned for the workload and RDS instance limits.

RDS HA reduces disruption from primary failure, **but does not replace backup/PITR**. An erroneous DELETE or broken migration can replicate straight to the secondary.

## 14. OSS: LRS, ZRS, and DR Region

For Object Storage Service:

- **LRS (Locally Redundant Storage):** data is replicated across devices within a single AZ; protects against device failures but does not guarantee access if that AZ is lost.
- **ZRS (Zone-Redundant Storage):** data is distributed across multiple AZs in supported regions; tolerates AZ outages better.
- **CRR (Cross-Region Replication):** replicates across regions for regional DR scenarios; incurs replication lag and does not replace backup history/versioning.

[OSS Storage Redundancy documentation](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/).

For example, checkout Pods and RDS may be multi-zone, while invoices sit in an OSS LRS bucket in AZ A's failure domain. If AZ A goes down, invoice download can still fail even though the application continues running in AZ B.

**Durability differs from availability:** data copies may remain intact while the service is temporarily inaccessible. Likewise, ZRS/CRR do not replace versioning and backups when data is accidentally overwritten or deleted.

## 15. VPC, NAT, DNS, and Network Paths

Subtle failure modes:

- Two vSwitches located in the same AZ.
- Multi-zone ALB pointing to backends running in a single AZ.
- vSwitch CIDR exhausting IPs when the autoscaler launches new Pods.
- A shared Security Group rule blocking all backends.
- A single egress proxy/NAT path lacking an appropriate redundancy plan.
- Misconfigured DNS records, domain registrar, or expired TLS certificates.
- A third-party IP allowlist permitting egress only from the primary AZ.

### 15.1. Inspecting Traffic Paths

~~~text
Client -> DNS -> ALB/WAF -> ACK service -> RDS/OSS/Queue
               |
               +-> health checks
ACK Pod -> RAM/STS/KMS -> credentials
ACK Pod -> DNS/NAT/private endpoints -> ACR/External APIs
~~~

Evaluate every hop for single-component, single-AZ, regional, and shared-configuration failures.

Managed NAT/ALB/DNS may have built-in HA; do not assume they are physical SPOFs solely from the number of logical resources. Examine **actual HA guarantees/models, route dependencies, and access models**.

### 15.2. DNS Failover Takes Real Time

DNS failover takes time due to TTL/caches/client behavior; it is never instantaneous upon updating a record. When switching regions, also verify that target region data is consistent and two writers cannot cause split-brain.

## 16. RAM, KMS, Control Plane, and Common-Mode Failures

Important logical SPOFs:

| Component | Scenario | Consequence |
|---|---|---|
| RAM role | Policy change strips OSS access from all Pods | Multiple AZs fail together |
| STS token | Credential refresh fails | App stops when credentials expire |
| KMS key | Key disabled or decrypt permission lost | Secrets and encrypted data become unusable |
| IdP | Token validation/issuer unreachable | Widespread login/auth failures |
| CI/CD | Bad image deployed to all AZs | Common-mode software failure |
| GitOps | Bad config synced across all namespaces | Entire system breaks |
| DNS/Certificate | Expired cert or wrong DNS | Clients cannot connect |
| ACR | Pull fails when new nodes launch | Degrades recovery/scaling capacity |
| Operations | Only one person knows how to restore | MTTR spikes when that person is unavailable |

Distinguish the **data plane** serving requests from the **control plane** creating/modifying resources. A control-plane outage might not immediately kill running Pods, yet it prevents the system from self-healing, scaling, or updating routes.

To reduce correlated risk:

- Follow least privilege for RAM roles and secrets.
- Use tested key/cert rotation procedures rather than unguarded global swaps.
- Separate deploy permissions from audit/config modification where appropriate.
- Use phased rollouts, canaries, code reviews, and IaC change sets.
- Maintain audited break-glass access with more than one trained operator.
- Test the recovery graph, not only the current traffic graph.

## 17. Queues and Asynchronous Dependencies

Queues can help **decouple components**, yet still carry their own fault domains:

- Does the queue service have HA matching the edition/failure scope being protected against?
- Does the producer require queue success before confirming an order?
- Are events persisted durably with TTL/retention and a DLQ?
- Are consumer replicas distributed across AZs?
- Could retries cause duplicate invoices or double payments?
- If the queue fails, can the app write to an outbox and replay later?
- Are queue age, backlog, and consumer error metrics monitored?

### 17.1. Transactional Outbox

~~~text
POST /orders
  -> DB transaction:
      insert orders
      insert outbox_events (eventId, orderId, type)
  -> commit
  -> return order confirmation

Worker:
  -> read unpublished outbox rows
  -> publish event with immutable eventId
  -> mark published
  -> consumer processes idempotently
~~~

This prevents checkout from blocking on the broker at commit time. However, it requires idempotency and reconciliation; it **does not automatically guarantee end-to-end exactly-once delivery** when workers retry.

## 18. Fault Containment in Java: Timeouts, Retries, and Circuit Breakers

### 18.1. Timeouts

If the inventory service slows down, never let unbounded checkout requests hold threads and connections. Configure connection, read, and request timeouts within an overall budget aligned to the SLO.

### 18.2. Bounded Retries

Use backoff + jitter and retry only operations safe to repeat. If the gateway, service, SDK, and DB driver each retry three times, one request can trigger a flood of downstream calls (**retry amplification**), turning a minor blip into a major outage.

### 18.3. Circuit Breakers and Bulkheads

A circuit breaker temporarily stops calling a failing dependency to relieve pressure. A bulkhead isolates thread pools/concurrency so inventory failures do not starve auth or catalog endpoints. When the dependency recovers, reopen traffic in a controlled manner.

Resilience4j example, which only takes effect when the application integrates the corresponding modules/decorators:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryClient:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
  retry:
    instances:
      inventoryClient:
        maxAttempts: 3
        waitDuration: 200ms
~~~

Thresholds are illustrative and must be calibrated to real traffic and error patterns. A circuit breaker **does not conjure a backup database**. If an order must commit to RDS, a fallback must never pretend success without persisting the data.

### 18.4. Readiness and Liveness

- Readiness determines whether a Pod should receive new traffic.
- Liveness determines whether a process is wedged and needs a restart.
- Startup probe protects slow-starting applications.
- Graceful shutdown prevents severing in-flight requests.

**Never tie liveness too directly to DB availability.** If the DB slows down for a few seconds, all Pods can restart simultaneously, worsening the outage.

## 19. N-1 Capacity After Losing an AZ

Multi-AZ is only meaningful if the surviving portion has sufficient capacity.

For example, total load is **1,000 requests/second**:

- Normally AZ A serves 500 RPS and AZ B serves 500 RPS.
- If each AZ can only sustain 650 RPS, losing AZ A leaves B short by 350 RPS.
- The system still has "healthy" Pods and ALB, yet returns 429/5xx due to overload.
- To sustain the full 1,000 RPS upon losing one AZ, AZ B must already hold that capacity or scale fast enough to meet the SLO.

With three evenly balanced AZs, losing one AZ shifts each surviving AZ from 1/3 of total load to 1/2 of total load—a **50% load increase over normal per-AZ traffic**, assuming uniform distribution.

Also check:

- Node vCPU/memory, Pod resource requests, and image pulls.
- vSwitch IP addresses, ENIs, and quotas.
- NAT/ALB network throughput.
- RDS max connections and DB throughput.
- Queue consumers, backlog, and storage write capacity.
- Autoscaling time relative to RTO and peak traffic.

**N-1 is an operational requirement**, not merely arithmetic on resource counts.

## 20. When to Fail Over Automatically vs. Manually?

Automatic failover is helpful when failure modes are well-defined, backups/replicas are consistent, capacity is sufficient, and split-brain safeguards exist.

Consider manual approval/verification when:

- Data corruption or ransomware could replicate to the standby.
- It is unclear which data source is authoritative.
- Cross-region failover could violate data residency rules.
- Payment transactions require reconciliation.
- Two regions could both accept writes.
- IAM/control plane is in an untrusted state.

**HA does not replace backup/PITR.** Replication can propagate an accidental deletion immediately; backups with retention and game days are required for logical failure modes.

## 21. Component-by-Component Single Point of Failure Analysis

| ID | Component | Failure domain | Scenario | Mitigation | Evidence |
|---|---|---|---|---|---|
| FD-01 | Checkout Pods | Node | All replicas on one node | Topology spread/anti-affinity | Pod placement |
| FD-02 | ACK nodes | AZ | Single-zone node pool only | Multi-zone node pools | Node topology |
| FD-03 | ALB | AZ/edge | Single-zone or backends concentrated in one AZ | Multi-zone ALB and backends | ALB/server group config |
| FD-04 | RDS | Instance/AZ | Basic or same-zone HA | HA multi-zone + reconnect | RDS config + failover test |
| FD-05 | OSS | AZ/region | LRS insufficient for AZ outage | ZRS, CRR/backup per BIA | Bucket redundancy |
| FD-06 | Queue | Shared service | Producer blocked when broker fails | Outbox, durable queue, DLQ | Replay test |
| FD-07 | ACR | Recovery | New Pods cannot pull images | Network + permissions + retention | Scale-out smoke test |
| FD-08 | RAM/KMS | Logic/account | Key/policy misconfigured | Governance, separation, rotation | Audit/test |
| FD-09 | Network/DNS | Route/config | Bad CNAME/SG/NAT | Phased change, synthetic checks | Routing test |
| FD-10 | Inventory API | Microservice | Failure exhausts checkout threads | Timeouts, circuit breaker | Latency injection |
| FD-11 | CI/CD | Global release | Bad image rolled out to all AZs | Canary/phased deployment | Rollback drill |
| FD-12 | External payment | Third party | Provider outage | Business fallback/manual flow | Provider failure simulation |
| FD-13 | Human operator | Process | Only one person holds DR access | Runbook, training, break-glass | Game day |
| FD-14 | Logs/metrics | Monitoring | AZ outage goes undetected | Multi-source alerts + no-data | Alert test |
| FD-15 | Business data | Logical | Accidental delete replicates everywhere | PITR/versioning/backup | Restore drill |

A risk register should also record owner, severity, affected user count, due dates, and retest results—never just "HA enabled."

## 22. Limiting the Blast Radius of Changes

Common causes that can break the entire system despite hardware spread:

- Deploying a buggy image to all AZs simultaneously.
- Running a migration that drops a column every running service still reads.
- Changing a RAM policy so all Pods lose permissions.
- Updating a NetworkPolicy so all health check traffic is blocked.
- Rotating a KMS key or certificate without preparing client compatibility.

Countermeasures:

1. **Canary deployment:** validate on a small cohort and watch SLIs before expanding.
2. **Phased AZ rollout:** never update all zones simultaneously.
3. **Blue/green or gradual traffic shifting:** maintain a verified path back.
4. **Feature flags with kill switches:** limit logical blast radius.
5. **IaC/ROS change review:** preview resource, permission, and network changes.
6. **Expand–migrate–contract** for database schemas so older images remain compatible.
7. **Rollback runbooks:** clearly distinguish what can be reverted vs. what needs separate data recovery.

A GitOps image rollback **does not automatically roll back** RDS migrations, queue state, or overwritten OSS files.

## 23. Observability by Failure Domain

| SLI/metric | What it detects |
|---|---|
| Checkout business success ratio | Are users still successfully placing orders? |
| 5xx/latency broken down by AZ/region | Is the failure localized or widespread? |
| ALB healthy targets | How many backends can still receive traffic? |
| Pod Ready/Pending by zone | Are replicas distributed and scheduling cleanly? |
| Node CPU/memory/ENI/IP pressure | Does the surviving AZ still have headroom? |
| RDS switchover/DB connection errors | Is the app surviving DB failover? |
| OSS object access errors/latency | Are documents still accessible? |
| Queue lag/DLQ/retry rate | Are events piling up? |
| ACR image pull errors | Can the cluster recover after node failures? |
| STS/KMS errors | Have credentials/keys become a common-mode failure? |
| DNS/TLS synthetic journeys | Can external clients actually get through? |
| Telemetry completeness | Are metrics missing from an AZ? |

**No data does not mean Healthy.** When an AZ fails, that AZ's own scrapers or log collectors may stop reporting. Dashboards must distinguish user errors, absence of traffic, and telemetry loss.

Alerting should focus on **user impact/SLO burn rate**, paired with infrastructure alerts for diagnosis. Avoid high-cardinality metric labels like `orderId`, `customerId`, or `traceId`; keep those IDs in logs and traces for detailed drill-downs.

## 24. Game Days to Verify Fault Tolerance

### 24.1. Safety Rules

Conduct fault injection only in **approved staging/lab environments** with synthetic traffic and non-sensitive data. Never intentionally break a real AZ, delete a production DB, disable an active KMS key, or attack third-party services.

Each test must define:

- Failure scenario and scope.
- Test load, expected SLI/SLO, RTO/RPO.
- Owner, communication channels, stop conditions, and rollback steps.
- Injection method and authorized target data/components.
- Start/end timestamps in UTC.
- Measured results and evidence.
- Findings, remediation, and retest.

### 24.2. Test Matrix

| Scenario | Lab test | What to verify |
|---|---|---|
| Single Pod crash | Delete a test Pod | Deployment self-heals, SLIs hold |
| Single node drain | Controlled drain of test node | Pods reschedule, PDB and capacity hold |
| Loss of one AZ's capacity | Isolate lab pool or equivalent scheduling | Surviving AZ meets serving targets |
| Slow Inventory API | Latency injection test | Timeouts/circuit breakers protect request pool |
| RDS failover | Approved switchover | Java reconnects, transactions remain consistent |
| ACR unreachable | Simulate pull failure | Existing Pods keep serving, scale-out failure alerts |
| Queue consumer down | Stop test worker | Outbox/DLQ retain events, replay is idempotent |
| Bad deployment | Faulty canary image in lab | Halts/reverts automatically per guardrails |
| Data restore | Restore lab RDS/OSS | RPO/RTO and data integrity match expectations |

### 24.3. Test Report

~~~yaml
experimentId: FD-CHECKOUT-EXAMPLE
environment: staging
service: checkout-api
scenario: single-node-unavailable
scope:
  zone: example-zone-a
  loadRps: 300
targets:
  recoveryMinutes: 3
  noConfirmedLostOrders: true
measurements:
  newPodReadySeconds: 80
  peakErrorRatioPercent: 0.2
  lostCommittedOrders: 0
result: PASS_FOR_TESTED_SCOPE_ONLY
owner: platform-team
notes: "Illustrative example, not an actual test result."
~~~

"A new Pod was recreated" is only **one** signal. You must verify business requests, lost/duplicate data, 5xx errors, latency, and recovery time.

## 25. Lab Exercise: Evolving Checkout From Single-AZ to Multi-AZ

**Hypothetical problem:** `checkout-api` has three Pods on one ACK node in AZ A; ALB uses only vSwitch A; RDS Basic, OSS LRS, one queue, and one ACR registry. Normal load is 1,000 RPS.

### Task A — Draw Graphs and Identify SPOFs

Draw the serving graph and recovery graph. List at least seven failure modes. For each mode record:

~~~text
Failure domain:
User journey impacted:
Single cause / correlated causes:
Blast radius:
Existing controls:
Target SLI/RTO/RPO:
Mitigation:
Owner:
Validation test:
~~~

### Task B — Propose the Architecture

- Multi-zone ALB with backend targets across AZ A/B.
- ACK node pools across two AZs, workload topology spread, and PDB.
- Multi-zone RDS HA if the BIA requires DB writes during an AZ outage.
- OSS ZRS in a supported region, with backup/versioning matched to data risk.
- Queue/outbox, timeouts, retries, idempotency, and workload isolation.
- RAM/KMS, DNS/NAT, ACR, GitOps, and capacity recovery paths.
- Per-region/AZ SLI/SLO monitoring and synthetic probes.

### Task C — Inspect Placement on ACK

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n checkout get pods -o wide
kubectl -n checkout get deployment checkout-api -o yaml
kubectl -n checkout get pdb
kubectl -n checkout get events --sort-by=.lastTimestamp
~~~

Run only against authorized clusters, and never export secrets or sensitive configuration into reports.

### Task D — Calculate Availability

Given two independent series components with availabilities of 99.9% and 99.95%:

\[
A=0.999 \times 0.9995 = 0.9985005
\]

Equivalent to **99.85005%** in the assumed model. Explain why adding Pod replicas cannot fix the availability of RDS or DNS.

### Task E — Calculate N-1 Capacity

Suppose two AZs each have a maximum capacity of 650 RPS and normally split load evenly at 500 RPS each. When AZ A is lost, B cannot serve 1,000 RPS—it is short by 350 RPS. Propose required capacity or acceptable degradation levels.

### Task F — Execute One Experiment

In staging, terminate one Pod or drain a test node and measure:

1. Failed request count and error ratio.
2. Time until replacement Pod is Ready.
3. Traffic balance and remaining node capacity.
4. DB/queue connectivity.
5. Zero lost or duplicated transactions.
6. Recovery time and PASS/FAIL criteria.

### Task G — Produce the Assessment Report

~~~yaml
assessment: failure-domain-checkout
environment: staging
service: checkout-api
findings:
  - id: FD-01
    failureDomain: node
    issue: all replicas on one node
    mitigation: topology-spread-across-nodes-and-zones
    owner: platform
  - id: FD-02
    failureDomain: database-az
    issue: no verified multi-zone write availability
    mitigation: evaluate-rds-ha-multi-zone-and-restore
    owner: dba
  - id: FD-03
    failureDomain: capacity
    issue: surviving-zone-only-650-rps-vs-1000-rps-required
    mitigation: increase-warm-capacity-or-approve-degraded-mode
    owner: sre
decision: NEEDS_REVIEW
notes: "Illustrative data."
~~~

**Acceptance criteria:** complete graphs, risks with owners and evidence, accurate understanding of SPOF/failure domains, availability calculation with explicit assumptions, sufficient N-1 capacity, architecture aligned with actual Alibaba Cloud capabilities, and one authorized game day.

## 26. Common Pitfalls

| Pitfall | Consequence | How to avoid |
|---|---|---|
| Calling three Pods on one node "HA" | A single node still takes everything down | Spread across hosts/AZs |
| Multi-zone ALB with single-zone backends | Backend AZ remains a SPOF | Inspect server group topology |
| Treating same-AZ RDS HA as cross-AZ | Still exposed to AZ failure | Verify primary/secondary zones |
| Treating multi-copy OSS as multi-region | LRS/ZRS do not automatically protect against region loss | Add CRR/DR when BIA requires |
| Treating a read replica as a writable standby | Write path remains unprotected | Distinguish RDS editions and failover |
| Having replicas without sufficient capacity | Traffic overload upon losing an AZ | Run N-1 load tests |
| Assuming PDB protects against AZ failure | Involuntary failures are not stopped by PDBs | Plan topology and capacity |
| Tying liveness directly to the DB | DB lag triggers a restart storm | Design probes properly |
| Retrying across too many layers | Amplifies downstream failures | Use retry budgets, backoff, circuit breakers |
| Deploying a bad release to all zones at once | Common-mode software outage | Use canary/phased rollouts |
| Using replication instead of backups | Accidental deletes replicate too | Use PITR/versioning/restore drills |
| Measuring RTO when DB restore finishes | Users still cannot use the app | Use end-to-end recovery criteria |
| One RAM role holding broad permissions | Single credential/policy breaks everything | Apply least privilege and scope separation |
| Dashboards stay green when an AZ drops metrics | Real outage goes unnoticed | Add no-data and synthetic monitoring |
| Only one person knows the DR runbook | Increases MTTR | Run game days and cross-train |

## 27. Pre-Release Checklist

| Area | Must prove |
|---|---|
| Business | User journeys, SLOs, BIA, and RTO/RPO have assigned owners |
| Inventory | Every dependency is mapped to its fault domains |
| ECS/ACK | Nodes/Pods are properly spread across AZs/hosts |
| Capacity | Surviving AZ meets target throughput after losing one AZ |
| ALB | Multi-zone setup, backend distribution, health checks |
| RDS | Appropriate HA edition/topology, reconnect handling, backup/PITR |
| OSS | LRS/ZRS/CRR chosen based on failure scenarios |
| Queue | Durable outbox/replay/idempotency |
| Network/DNS | Routing, egress, certificates, and failover paths |
| RAM/KMS | Permission/key lifecycle, break-glass recovery |
| CI/CD | Phased rollouts and rollbacks are drilled |
| Monitoring | Per-AZ/region SLIs, no-data alerts, synthetic checks |
| Security | Blast radius of permissions and data is bounded |
| DR | Region-loss scenario and isolated restore capability when needed |
| Testing | Lab game days with measured actual results |
| Cost | Redundancy aligns with approved risk/business value |
| Governance | Findings, risk owners, and retest dates tracked |

## 28. Self-Check Questions

1. How does a failure domain differ from a SPOF?
2. Can three Pods on one node survive a node failure?
3. Does multi-AZ protect against losing an entire region?
4. Why can a bad config break replicas located in different AZs simultaneously?
5. What does a single-element cut set signify?
6. With two independent 99% replicas where one suffices for load, what is parallel availability?
7. If a system has three mandatory 99.9% dependencies, what is its availability under the independence model?
8. Does a PDB apply to voluntary or involuntary disruptions?
9. When `DoNotSchedule` is set for zone spread but only one zone is eligible, what can happen?
10. Why does a multi-zone ALB not automatically guarantee multi-zone backends?
11. Under fail-open behavior, what does ALB do if every backend is unhealthy?
12. How does same-zone RDS HA differ from multi-zone RDS HA?
13. During an RDS switchover, what must the Java application handle?
14. Which failure domain does OSS ZRS protect against, and does it replace versioning?
15. Why is ACR a recovery dependency even while running Pods continue serving?
16. How can a disabled KMS key cause a system-wide outage?
17. How does a transactional outbox reduce the SPOF of an event broker?
18. Why is retry amplification dangerous?
19. Can a surviving AZ capped at 650 RPS absorb 1,000 RPS total when the other AZ dies?
20. When telemetry from one AZ disappears, what should dashboards reflect?
21. Why must cross-region auto-failover account for split-brain?
22. Do SLOs replace RPO/RTO?
23. Is having only one person authorized to restore an operational SPOF?
24. Does simply having backups without running a restore test prove recoverability?

## 29. Conclusion

**Failure domain analysis** uncovers components that can fail together from a single root cause. **SPOF analysis** uncovers single failure conditions that disable a critical user journey. Both must start from the user request path rather than merely counting instances in the console.

On Alibaba Cloud, a practical approach combines host/AZ placement on ECS/ACK, multi-zone ALB with backend health checks, appropriate RDS HA, OSS redundancy matched to failure scope, N-1 capacity, protection for IAM/KMS/DNS/ACR, and application design featuring timeouts, idempotency, and rollbacks. When requirements demand surviving region loss or logical data corruption, **DR/backup/PITR** must be added rather than relying solely on multi-zone HA.

A reliable architecture is one that has undergone **controlled failure drills** and possesses evidence that users continue to be served at the committed level.

## References

1. [Alibaba Cloud ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones): distinguishing regions, AZs, and fault isolation.
2. [Alibaba Cloud ECS — Deployment sets](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43): spreading across hosts, racks, and switches.
3. [Alibaba Cloud ACK — Cluster high-availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration): multi-zone nodes and topology labels.
4. [Alibaba Cloud ALB — Overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): multi-zone ALB.
5. [Alibaba Cloud ALB — Create/manage instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): zone and vSwitch planning.
6. [Alibaba Cloud ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend health and fail-open behavior.
7. [Alibaba Cloud RDS — High availability and DR](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery): RDS topologies.
8. [Alibaba Cloud RDS MySQL — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary and failover.
9. [Alibaba Cloud RDS MySQL — Disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): multi-zone vs. cross-region.
10. [Alibaba Cloud OSS — Storage redundancy](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/): LRS/ZRS.
11. [Alibaba Cloud OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning, backup, and cross-region replication.
12. [Kubernetes — Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): scheduler distribution.
13. [Kubernetes — PodDisruptionBudget](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): bounding voluntary disruptions.
14. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): objectives and user-experience metrics.
15. [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/): cascading faults and retry amplification.
