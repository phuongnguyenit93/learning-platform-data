# Multi-Availability Zone Architecture for Java Applications on Alibaba Cloud

## 1. Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud using VPC, ECS, OSS, databases, containers, serverless, monitoring, and security policies. This lesson belongs to the **Reliability Design** chapter and focuses on maintaining availability when an **availability zone (AZ)** experiences an outage or scheduled maintenance.

After this lesson, learners will be able to:

1. Explain the differences between **region, availability zone, fault domain, high availability (HA)**, and **disaster recovery (DR)**.
2. Sketch a Java/Spring Boot architecture with replicas distributed across at least two AZs, complete with load balancing, health checks, and data protection.
3. Contrast **ECS + Auto Scaling + Application Load Balancer (ALB)** deployments with **Container Service for Kubernetes (ACK)**.
4. Select **ApsaraDB RDS multi-zone** and suitable state/cache/queue services, and articulate failover limits regarding downtime and data loss.
5. Design Java applications independent of any single host or AZ: stateless APIs, shared sessions, timeouts, bounded retries, transactions, and idempotent message processing.
6. Calculate surviving capacity after losing an AZ, define SLI/SLO metrics, and establish observability and drill procedures.
7. Execute a lab exercise draining traffic from one AZ in a controlled manner, verify surviving resources handle the load, and record actual RTO/RPO.

## 2. Regions, Zones, and Fault Boundaries

A **region** is the geographic location where Alibaba Cloud resources are deployed. An **availability zone** is an independent infrastructure domain within a region with separate power and networking, interconnected with other AZs in the same region over low-latency internal networks. A **vSwitch** inside a VPC belongs to **a single AZ**, whereas the VPC itself is a regional networking construct. <https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning>

| Concept | Scope | Illustration |
| --- | --- | --- |
| Region | Deployment geography; geographic and service boundary | Singapore `ap-southeast-1` |
| Availability zone | Physical failure domain within a region | Zone A, Zone B, or Zone C where supported |
| VPC | Virtual private network within a region | `learning-prod-vpc` |
| vSwitch | Subnet residing within one AZ | `vsw-app-a` in Zone A, `vsw-app-b` in Zone B |
| Fault domain | Set of resources likely to fail together from one cause | Host, rack, AZ, region, shared dependency |
| HA | Reducing disruption via redundancy and failover within a designed scope | API keeps serving when one AZ fails |
| DR | Recovering from major disasters against RTO/RPO targets | Failing over services to another region after a catastrophe |

An application running **three ECS instances all in Zone A** still has an AZ-level single point of failure. Likewise, two Kubernetes pods on the same node provide no node-level fault tolerance. Effective redundancy requires spreading resources across **independent fault domains** and verifying ingress, compute, storage, data, and dependencies.

### 2.1. Multi-AZ Is Not Multi-Region

- **Multi-AZ:** typically operates within **a single region**; mitigates single-zone outages or maintenance.
- **Multi-region:** protects against regional failures, but requires solving data synchronization, DNS/global traffic routing, independent configuration, dual-region operations, and higher cost.
- Two AZs in the same region remain vulnerable to **common-mode failures**, such as bad configurations, faulty application rollouts, expired secrets, IAM/DNS incidents, or a shared dependency.

**End-to-end reliability is bounded by the weakest link on the request path.** Two app replicas across two AZs offer little protection if both depend on a single-zone database without standby.

### 2.2. Three Target Metrics to Distinguish

| Objective | Measured by | Example question |
| --- | --- | --- |
| Availability | Proportion of valid requests completed within target window | When Zone A fails, can customers continue placing orders? |
| Recovery Time Objective (RTO) | Maximum acceptable time to recover after an incident | From AZ failure until stable service resumes, how long does it take? |
| Recovery Point Objective (RPO) | Maximum acceptable data loss | How many committed transactions prior to failover could be lost? |

RTO and RPO are **business objectives**, not automatically equal to individual cloud product SLA figures. They must be measured on the real application architecture.

## 3. Reference Architecture: Java API Across At Least Two AZs

Suppose a learning platform runs a Spring Boot app `learning-api`, using MySQL on ApsaraDB RDS, sessions/cache on Tair (Redis OSS-compatible), and user files in OSS.

~~~mermaid
flowchart TB
    U["Client / Mobile / Web"] --> D["DNS + HTTPS"]
    D --> LB["Application Load Balancer<br/>Deployed across Zone A and Zone B"]
    subgraph VPC["VPC within a region"]
        subgraph AZA["Availability Zone A"]
            N1["vSwitch App A"]
            A1["Spring Boot Replica A1"]
            A2["Spring Boot Replica A2"]
            N1 --> A1
            N1 --> A2
        end
        subgraph AZB["Availability Zone B"]
            N2["vSwitch App B"]
            B1["Spring Boot Replica B1"]
            B2["Spring Boot Replica B2"]
            N2 --> B1
            N2 --> B2
        end
        DB["ApsaraDB RDS Multi-Zone<br/>Primary + Standby"]
        CACHE["Tair/Redis with HA architecture<br/>and appropriate zone placement"]
    end
    LB --> A1
    LB --> A2
    LB --> B1
    LB --> B2
    A1 --> DB
    A2 --> DB
    B1 --> DB
    B2 --> DB
    A1 --> CACHE
    B1 --> CACHE
    A2 --> CACHE
    B2 --> CACHE
    A1 --> O["Shared OSS via API"]
    B1 --> O
    LB -. "Health and traffic" .-> MON["CloudMonitor / SLS / ARMS"]
    DB -. "Metrics and audit" .-> MON
~~~

The diagram shows a **logical target**, leaving out instance/edition specifics, network details, and security controls. Real connections to RDS/Tair/OSS must be verified against private/public endpoints, RAM/ACLs, allowlists, TLS, and routes. Never assume all drawn services are automatically multi-AZ across all editions.

### 3.1. Normal Request Flow

1. Client calls the application's public hostname over HTTPS.
2. DNS resolves to ALB; ALB distributes requests across backends confirmed healthy via health checks.
3. A Spring Boot instance in AZ A or AZ B processes the request.
4. The application accesses RDS/Tair/OSS via stable endpoints and scoped permissions.
5. Metrics, traces, and logs are collected to evaluate success rates per AZ.

### 3.2. When Zone A Loses Serving Capability

1. Backends in Zone A may stop responding; ALB health checks mark them unhealthy after a configured threshold.
2. ALB continues routing new requests to healthy backends in Zone B per its balancing behavior and policy.
3. Zone B must possess **sufficient capacity** for the remaining traffic; if overloaded, errors still occur despite surviving replicas in Zone B.
4. If the RDS primary also resided in Zone A, RDS HA can fail over to a standby in another AZ, dropping existing TCP/JDBC connections.
5. The application re-establishes connections, retries safe operations appropriately, and prevents duplicate transaction processing.
6. Operations measures actual recovery duration and impact rather than merely inspecting ECS/ALB status indicators.

## 4. Network Design and Multi-Zone ALB

### 4.1. VPC, vSwitches, and Security Groups

Baseline steps:

1. Choose a region with **at least two AZs supporting required features and quotas** for ALB, ECS/ACK, RDS, and dependencies.
2. Create a VPC, e.g. CIDR `10.40.0.0/16`, with at least two vSwitches in **two distinct AZs**:
   - `vsw-app-a`: `10.40.10.0/24`, Zone A.
   - `vsw-app-b`: `10.40.20.0/24`, Zone B.
3. Create separate subnets/vSwitches for application and data tiers when network isolation is required; remember each vSwitch spans only one AZ.
4. Never expose Spring Boot port 8080 directly to the open Internet; restrict ingress to ALB and approved sources.
5. Enable network logging/monitoring and control egress paths to critical dependencies.

Example allowed-traffic matrix:

| Source | Destination | Protocol | Control |
| --- | --- | --- | --- |
| Client | ALB listener | HTTPS/443 | TLS, WAF if applicable, ACL |
| ALB | Spring Boot ECS or ACK pod | HTTP/8080 or internal HTTPS | Security group/NetworkPolicy, health checks |
| Spring Boot | RDS private endpoint | TCP/3306 (e.g., MySQL) | RDS allowlist/security group, least-privilege credentials |
| Spring Boot | Tair/Redis endpoint | TCP/TLS per config | ACL and auth, private network |
| Spring Boot | OSS/API gateway | HTTPS/443 | RAM role and permitted endpoints |
| CI/CD | ECS/ACK/SAE control plane | Authorized APIs | RAM, kube RBAC, per-environment approvals |

Availability must never be bought by opening security groups to all sources.

### 4.2. Configuring Multi-Zone ALB

Per Alibaba Cloud documentation, **ALB supports multi-zone deployment** and recommends at least two AZs in multi-zone regions for HA. When provisioning ALB, select vSwitches matching those AZs, reserve IP space, and configure server groups with application backends spread across multiple AZs. <https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances>

Design checklist:

- Public ALB for Internet APIs; internal ALB for internal services.
- HTTPS listeners with securely managed certificates and domain/path routing rules.
- Server groups containing ECS instances or pod/service targets matching your ACK integration.
- Health checks targeting `/actuator/health/readiness` or an equivalent endpoint.
- Intervals, timeouts, and healthy/unhealthy thresholds tuned to real startup and recovery times.
- Deregistration/connection draining configured so in-flight requests can finish when removing a backend.
- Monitoring for healthy backend counts per AZ, HTTP 5xx, latency, and active connections.

**Do not confuse ALB AZ count with backend AZ count.** A two-zone ALB with all ECS instances in one AZ is still a single-zone application architecture. Conversely, two-zone ECS behind an improperly networked ALB fails to deliver end-to-end HA.

### 4.3. Single-Zone Network Dependencies

Inspect NAT Gateways, VPN Gateways, private endpoints, DNS, firewalls, and proxies. A shared egress path traversing a single appliance or vSwitch can cut off replicas in the surviving AZ from dependencies even while those replicas remain `Running`.

Never assume a gateway or managed service follows the exact same failure model as ECS: verify **each service's multi-AZ capabilities** and actual packet paths rather than guessing from product names.

## 5. Option A: ECS + Auto Scaling + ALB

### 5.1. Creating a Multi-AZ ECS Scaling Group

In Alibaba Cloud **Auto Scaling**, when creating an **ECS scaling group**:

1. Select the VPC and at least two vSwitches in distinct AZs.
2. Choose a tested launch template/scaling configuration containing the app image or safe bootstrap script.
3. Choose an appropriate cross-zone distribution policy; verify instance type stock availability in each AZ.
4. Set `minSize`, `desiredCapacity`, and `maxSize` based on **capacity when one zone is lost**.
5. Integrate with the backend load balancer so new instances receive traffic only after the application is ready.
6. Configure scale-out on traffic/CPU/latency and enable scale-in protection or lifecycle hooks/draining where supported.

Alibaba Cloud recommends selecting multi-AZ vSwitches for scaling groups to reduce single-AZ stockout risks and enable cross-zone distribution policies. <https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group>

**Auto Scaling alone is insufficient:** if Zone A fails, launching new ECS instances in B can be slow due to VM provisioning, bootstrapping, image pulls, and dependency connections. Maintain **pre-warmed capacity** for the transition window, or explicitly accept an RTO grounded in measured timings.

### 5.2. Boot and Readiness for Java

A new ECS instance passes through:

~~~mermaid
flowchart LR
    N["Auto Scaling creates ECS"] --> I["Bootstrap JDK, config, secrets"]
    I --> J["Spring Boot startup"]
    J --> H["Readiness + dependency checks"]
    H --> Q{"Healthy?"}
    Q -->|Yes| T["ALB begins routing requests"]
    Q -->|No| R["Keep out of traffic / replace instance<br/>per health policy"]
~~~

Spring Boot startup can take tens of seconds for JVM warmup, config loading, database pools, or migrations. Never expose a reverse proxy returning HTTP 200 before the Java process is actually ready.

Avoid having **every new ECS instance run schema migrations concurrently**. When using Flyway/Liquibase, coordinate migrations through the pipeline and ensure backward compatibility. A deployment succeeds only when old and new versions can coexist during rollouts.

### 5.3. What to Bake Into Custom Images or Bootstrap

- Tested JDK/runtime and observability agents.
- Immutable Java artifact with checksum/commit version.
- Systemd service or container runtime startup/restart policies.
- Log and metrics shipping to SLS/CloudMonitor/ARMS.
- Secret retrieval via KMS Secrets Manager or approved secure mechanisms; never bake passwords into images.
- Health endpoints, readiness timeouts, and graceful shutdown rules.
- Least-privilege OS service account.

For a stateless service, replacing a faulty ECS instance from a tested image is usually cleaner than manual on-host fixes. Still, plan for quotas, IPs, licenses, runtime config, and warm-up times.

## 6. Option B: ACK Distributing Nodes and Pods Across AZs

### 6.1. Control Plane HA vs. Data Plane HA

**ACK managed clusters** use an Alibaba Cloud-managed control plane whose architecture varies by edition and region. ACK docs describe multi-replica control plane components across AZs in multi-zone regions. However, this **does not automatically distribute your workloads**: application teams must still configure multi-AZ node pools and Pod spreading. <https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration>

- Node pools spanning vSwitches in AZ A and AZ B; consider **Distribution Balancing** where supported.
- Nodes automatically carry the `topology.kubernetes.io/zone` label.
- Workloads use multiple replicas with `topologySpreadConstraints` or pod anti-affinity.
- `PodDisruptionBudget` reduces risk during planned maintenance drains.
- Adequate CPU/memory quotas, IP/pod CIDRs, container registry connectivity, and surviving-AZ capacity.
- Rollout strategies paired with readiness, liveness, and graceful termination.

### 6.2. Spring Boot Manifest for Pod Distribution

Example Deployment with four replicas and an internal Service (assuming namespace `learning-prod` exists and Pods have ACR pull permissions):

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning-prod
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-api
      containers:
        - name: learning-api
          image: registry.example.aliyuncs.com/team/learning-api:release-sha
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning-prod
spec:
  selector:
    app: learning-api
  type: ClusterIP
  ports:
    - port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-api-pdb
  namespace: learning-prod
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-api
~~~

**Interpreting these policies accurately:**

- `replicas: 4` is a desired target and does not guarantee 2 Pods per AZ if the scheduler lacks nodes, quotas, or IPs.
- `topologySpreadConstraints` with `ScheduleAnyway` prefers even distribution, yet may skew if one zone loses capacity. Using `DoNotSchedule` can leave Pods Pending when constraints cannot be met; choose based on failover requirements and how the scheduler evaluates eligible domains.
- PDB `minAvailable: 3` governs **voluntary disruptions** via the eviction API such as node drains; it **cannot prevent** sudden Pod losses when an AZ goes down. If two Pods in AZ A vanish, available Pods drop to 2 while HPA/scheduler work to recover.
- `maxUnavailable: 1` controls Deployment rolling updates, distinct from PDB enforcement.
- Probes require **Spring Boot Actuator** enabled at those paths. Startup probes prevent premature restarts during JVM warm-up; liveness should not tightly depend on RDS lest brief DB blips trigger mass Pod restarts.

### 6.3. Verifying Pod Zone Placement

~~~bash
# Example run with a kubeconfig scoped only to the lab cluster/namespace.
kubectl -n learning-prod get pods -l app=learning-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n learning-prod get pdb learning-api-pdb
kubectl -n learning-prod rollout status deployment/learning-api --timeout=5m
~~~

Cross-check each Pod's node against its zone label. If every Pod sits in Zone A, you still have an AZ single point of failure despite the manifest constraints. Inspect node pool vSwitches, autoscaler settings, resource requests, taints, and node affinities.

### 6.4. HPA, Cluster Autoscaler, and Capacity Shortfalls

Horizontal Pod Autoscaler (HPA) scales replicas under load; cluster autoscaler provisions nodes when resources run low. However, both take **reaction time** and remain constrained by quotas, ECS inventory, and IP availability. Designs must account for:

- Requests/sec each Pod sustains at target latency.
- How many Pods survive losing one AZ.
- How fast HPA scales up and whether nodes exist to schedule onto.
- Remaining Pod IPs available in each AZ.
- Whether ALB/Ingress traffic actually routes to healthy Pods in the surviving AZ.

If the goal is **uninterrupted** service upon AZ loss, the surviving AZ must carry sufficient headroom upfront rather than banking entirely on future scale-out.

## 7. Data Tier: RDS, Tair, OSS, and Messaging

### 7.1. RDS Multi-Zone

In **ApsaraDB RDS MySQL High-availability Edition**, a common setup uses **primary + secondary**; the secondary serves as a standby rather than an application read replica. When the primary fails, RDS can fail over automatically; placing primary and secondary in **two distinct AZs** tolerates single-zone outages. <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition>

Key points:

- **RDS Basic Edition** has no equivalent standby; never use Basic when AZ-level DB HA is required.
- Evaluate **RDS High-availability** or **Cluster Edition** based on engine, needs, and regional availability.
- Primary and standby can share an AZ or span AZs depending on configuration; explicitly choose **multi-zone deployment**.
- Failover **can drop active connections**. Applications must reconnect via the managed endpoint rather than pinning primary node IPs.
- Replication may be semi-synchronous or asynchronous depending on engine, configuration, and state; never claim RPO is always zero.
- Backup/PITR and multi-zone HA address different risks: HA handles infrastructure failure, whereas backups recover from accidental deletes or data corruption.

RDS documentation explains the distinction between **intra-region multi-zone** and **cross-region DR**, along with post-switchover reconnect requirements. <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery>

### 7.2. JDBC Connections During RDS Failover

When RDS switches between primary and secondary, existing JDBC connections in the pool break. HikariCP must evict broken connections and establish new ones. Applications must never:

- Hold a `java.sql.Connection` or open transaction indefinitely in a singleton.
- Pin a previously resolved DNS IP address instead of using the RDS endpoint.
- Retry infinitely while RDS is still recovering.
- Retry non-idempotent writes without knowing whether the prior transaction committed.

A transaction can return a client-side error **after** committing on the server; this is why retries must be restricted to idempotent operations or backed by status reconciliation.

### 7.3. Multi-Zone Redis/Tair and Sessions

If an app holds sessions in local ECS memory, shifting requests to another ECS instance drops user state. Alternatives:

- Prefer **stateless HTTP**, tokens, or session references in a shared store with proper permissions and TTLs.
- Where server-side sessions are needed, use **Spring Session** backed by Tair/Redis or an equivalent HA cross-zone service per edition.
- Never rely on **ALB sticky sessions** as the sole HA mechanism; stickiness breaks when hosts or zones die.
- Caches can lose data; apps must distinguish cache misses from origin errors and enforce fallback/backpressure.
- For Redis/Tair, verify primary/replica topology, AZ placement, failover behavior, and RPO/RTO rather than assuming all cache tiers are multi-AZ.

### 7.4. OSS, MQ, and Background Jobs

- **OSS:** well suited for shared artifacts/objects instead of local ECS disks. Still, design bucket permissions, lifecycle, retries, and verify API reachability when an AZ fails.
- **Message Queue:** producers assign traceable message IDs; multi-AZ consumers process **idempotently** to avoid duplicate side effects on retries/redeliveries.
- **Scheduled jobs:** running Spring Boot crons across every replica triggers duplicate executions. Use distributed schedulers, leader election/locks, or a dedicated coordinator.
- **Transactions and events:** consider the transactional outbox pattern when DB mutations and event publishing must not diverge on intermediate failures.

## 8. Java/Spring Boot Configuration for Zone-Failover Resilience

### 8.1. Readiness, Liveness, and Graceful Shutdown

Reference Spring Boot configuration with Actuator and HikariCP:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
  datasource:
    # Use the managed private RDS endpoint; never hardcode a primary IP.
    url: jdbc:mysql://rds-endpoint.example:3306/learning?connectTimeout=3000&socketTimeout=15000
    username: learning_app
    # supply password via KMS Secrets Manager / approved secret injection
    hikari:
      maximum-pool-size: 15
      minimum-idle: 3
      connection-timeout: 3000
      validation-timeout: 1500
      max-lifetime: 1800000
  application:
    name: learning-api

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

**This is an illustrative configuration**; check compatibility across Spring Boot, MySQL Connector/J, your RDS instance, and dependencies. Never copy timeout or pool settings into production without load testing. Specifically:

- MySQL JDBC `connectTimeout` and `socketTimeout` are in milliseconds; Hikari parameters have their own units and bounds.
- `maximum-pool-size` must align with **maximum replica count**, RDS connection quotas, and background jobs.
- `max-lifetime` should be tuned relative to database/network idle timeouts, not used to force rapid failover.
- Health probes should reflect traffic-serving readiness; tying liveness directly to RDS can restart all Pods together during a DB blip, slowing recovery.

### 8.2. Calculating Total Connection Pools

Suppose production scales out to at most 12 Pods, each configured with a max pool of 15 connections:

~~~text
Max app DB connections ~= 12 pods x 15 connections = 180
~~~

This excludes batch jobs, admin/migration tools, and monitoring connections. If RDS `max_connections` is low, scaling the API can trigger a connection storm that overwhelms the DB. Size based on **max replicas during failover**, reserve headroom for admin/health connections, and check limits for your database edition.

### 8.3. Timeouts, Retries, and Circuit Breakers

A Java request typically traverses multiple timeout layers:

| Layer | Role |
| --- | --- |
| Client HTTP/ALB | Caps total wait time for a response |
| JVM HTTP client | Connect timeout, response/read timeout |
| JDBC driver | Connect timeout, socket timeout |
| HikariCP | Connection acquisition wait and validation timeout |
| Database | Query/transaction timeout |
| Distributed call | Retry budget, backoff, circuit breaker |

Never configure independent timeouts such that cumulative retries exceed the client's deadline. If a client waits at most 2 seconds while a downstream call uses a 30-second timeout and 3 retries, threads and pools remain tied up far too long, causing cascading stalls.

**Bounded retries:** retry only transient errors and **idempotent** operations using exponential backoff and jitter. For order-creation or payment POSTs, enforce **idempotency keys** or transactions/outboxes before retrying. If an initial transaction's commit state is unknown, query business state first.

**Circuit breakers/bulkheads:** cap concurrent requests waiting on a failing dependency; return controlled errors or meaningful fallbacks rather than exhausting every thread and connection pool. Never use circuit breakers to "mask" inconsistent write failures.

### 8.4. Idempotency Code Example for Order Creation

Minimalist illustration:

~~~java
// Business PSEUDOCODE illustrating the concept; not a complete class.
@Transactional
public OrderReceipt createOrder(CreateOrderCommand command, String requestId) {
    // requestId is client-generated and bound to customer/order.
    OrderReceipt previous = orderRepository.findReceiptByRequestId(requestId);
    if (previous != null) {
        return previous;
    }

    // The database requires a UNIQUE constraint on requestId;
    // an application-level existence check alone fails under concurrent requests.
    Order order = orderRepository.insertWithUniqueRequestId(command, requestId);
    outboxRepository.enqueue("ORDER_CREATED", order.getId(), requestId);
    return OrderReceipt.from(order);
}
~~~

When two concurrent requests carry the same `requestId`, the database UNIQUE constraint blocks duplicate writes; the service layer handles the conflict and returns the completed result. Transactional outbox ensures the event writes atomically with the order, while consumers stay idempotent across duplicate deliveries.

**Never assume** an open JDBC transaction survives a zone change: network drops leave commit status *unknown* from the client's viewpoint. The idempotency pattern prevents retries from creating duplicate orders.

## 9. Capacity Planning: The Surviving Zone Must Absorb the Load

### 9.1. Mental Model

Let `L` be peak target traffic, and `C_A`, `C_B` be sustainable replica throughput in AZ A and AZ B at the target SLO. To survive losing *either* AZ without waiting to scale:

~~~text
If Zone A fails: C_B >= L
If Zone B fails: C_A >= L
~~~

With two zones, this usually requires **each zone to handle nearly the full peak load** (plus policy headroom), not half of normal traffic. This changes only if feature degradation, request shedding, or fast scaling within an accepted RTO are explicitly approved.

For example, peak load is 1,000 req/s and one Spring Boot replica sustains 250 req/s at target p95. Running two replicas total (one per AZ) fails when one AZ drops. Four replicas **per AZ** is the mathematical minimum before headroom in this example; with 25% headroom, add replicas per load-test results. Validate via load testing rather than extrapolating throughput from nominal CPU cores.

### 9.2. Associated Costs

Multi-AZ introduces costs across several dimensions:

- **ECS** replicas or ACK nodes maintained across multiple zones.
- RDS/Tair storage and replication tiers per edition.
- Cross-zone network traffic and potential service-specific transfer fees.
- ALB, Auto Scaling, NAT/egress, and monitoring.
- Backups/retention and failover drills.

**Cost vs. SLO trade-off:** relying on scale-out after a zone fails lowers idle replica spend at the expense of higher RTO and quota/stockout risk. Critical production workloads typically require **warm capacity** in each AZ.

### 9.3. Balancing Locality and Performance

Latency optimization might favor co-locating requests in the same AZ as caches/DBs, yet forcing all traffic into the primary DB's AZ creates a single point of failure and skewed load. Validate routing/placement choices against:

- Inter-AZ latency and latency to DB/cache.
- Session policies and data locality.
- Network transfer charges.
- Failure targets when a zone drops and scale-out headroom in the surviving zone.

## 10. Observability and Measuring End-to-End Reliability

### 10.1. SLI/SLO

A service may define its availability SLI as:

~~~text
Availability SLI =
    (valid requests returning success within target latency)
    / (total valid requests received)
~~~

Standardize what defines "success" and which requests are excluded; excluding too many user errors inflates SLIs without reflecting real experience.

For instance, a 99.95% SLO over a 30-day window corresponds to an **error budget of roughly 21 minutes 36 seconds** of complete unavailability (illustrative, assuming 100% failure during that window). This is not an Alibaba Cloud product SLA for a given architecture.

### 10.2. Minimum Dashboard

| Layer | Metrics | Purpose |
| --- | --- | --- |
| ALB | Request rate, 5xx, healthy backends, latency, by server group | Detect traffic shifts and AZ incidents |
| ECS/ACK | Ready replicas, node/pod count per AZ, restarts, CPU/memory | Confirm sufficient surviving workload post-failover |
| Spring Boot | HTTP error rate, p95, JVM GC, thread pools, queues | Measure Java application impact |
| JDBC/RDS | Connection timeouts/failures, active/idle pool, failover events | Spot broken connections after RDS switchover |
| Tair/Redis | Connection errors, cache hits, failover, command latency | Measure session/cache impact |
| OSS/MQ | Error rate, retries, queue backlog, oldest message age | Identify impacted dependencies |
| Release/Config | Deployed version per AZ, deploy changes, secret versions | Distinguish AZ failures from bad deployments |

On Alibaba Cloud, combine **CloudMonitor**, **Simple Log Service**, **ARMS**, and service-level events/metrics across ALB, ECS, ACK, and RDS/Tair. Note that service-health metrics do not replace end-to-end synthetic probes from independent networks.

### 10.3. Actionable Alerts

- Ready replicas in AZ B drop while AZ A is already unhealthy.
- 5xx error rate spikes or p95 breaches SLO continuously.
- RDS failover accompanied by reconnect storms or JDBC pool exhaustion.
- Tair errors trigger sudden cache-miss spikes overloading the DB.
- HPA hits `maxReplicas` or node pools run out of IPs/quotas.
- ALB targets report healthy while synthetic transactions fail.
- Workloads concentrate in a single AZ after a scaling or rollout event.

During an incident, inspect **actual request data and live traffic paths** first, then correlate ECS/ALB/RDS/ACK events and recent CI/CD changes.

## 11. Failover, Rollback, and Recovery Planning

### 11.1. Automated Platform Mechanisms vs. Application Responsibilities

| Scenario | What cloud services typically do | What app/ops teams must do |
| --- | --- | --- |
| ECS dies | ALB stops routing after health checks; Auto Scaling replaces ECS per policy | Maintain surviving capacity, startup/readiness, no local-only data |
| ECS zone fails | ALB shifts traffic to healthy backends in the surviving zone | Ensure multi-zone backends, retries, and capacity |
| ACK node fails | Scheduler/controller recreates Pods on healthy nodes | Multi-AZ node pools, spread constraints, quotas/IPs, PDBs |
| RDS primary fails | RDS HA promotes secondary if edition supports it | JDBC reconnects, transactions/idempotency, measure RTO |
| Redis/Tair fails | HA switchover per edition | Reconnects, session fallback, DB protection on cache miss |
| Faulty app deploy | Multi-AZ does not fix it if all AZs run the buggy version | Release rollbacks, canaries, progressive delivery |
| Accidental data delete | HA can immediately replicate the deletion | Backups/PITR and data recovery procedures |
| Full region outage | Intra-region multi-AZ is insufficient | Multi-region DR plan and traffic steering |

### 11.2. Zone Incident Procedure

1. Confirm scope: single ECS, single AZ, entire region, or shared dependency.
2. Check ALB healthy backends per AZ and request SLIs; keep traffic away from impaired targets.
3. Verify surviving AZ capacity; if short, apply rate limiting, feature shedding, or runbook scaling.
4. Monitor RDS/Tair failover and connection pools; inspect ambiguous-outcome transactions to prevent duplicates.
5. Freeze non-urgent rollouts, migrations, and network changes.
6. Record incident timeline: detection, ALB traffic shift, DB recovery, SLO restoration, data reconciliation items.
7. As the impaired AZ recovers, reintroduce capacity gradually after health/smoke checks rather than restoring 100% traffic immediately.
8. Review root cause, error budget burn, cost, capacity, and runbook updates.

Never instinctively trigger data deletion/restoration when an AZ loses connectivity. Restores can drop or duplicate transactions near the outage window; decide strictly based on the authoritative source and RPO.

## 12. Lab Exercise: Verifying Single-Availability-Zone Fault Tolerance

### 12.1. Lab Setup

Provision a VPC with vSwitches A/B across two region-supported AZs; an ALB with a server group and at least two ECS instances running the same Spring Boot demo, one per AZ. Where possible, add RDS MySQL High-availability Edition with multi-zone primary/standby; otherwise, use a mock endpoint or test data service and document the lab limitation.

The lab goal is to **simulate losing one AZ's backends by halting traffic to its ECS instances**, without causing real infrastructure failures. Never run experiments in production.

### 12.2. Baseline Checks

1. Verify each ECS instance's AZ and vSwitch, and confirm ALB multi-zone configuration.
2. Check security groups: app receives valid traffic only from ALB, and DB is not broadly exposed.
3. Hit `/version` and `/actuator/health/readiness` through the ALB URL, recording timestamps and instance versions.
4. Generate steady load using an approved load-test tool; record request rate, 5xx, p95, and healthy backend counts.
5. Confirm application sessions do not rely on local RAM; store any required state in a protected shared store.

### 12.3. Simulating Zone A Loss

1. Select the Zone A ECS instance in the server group and **stop/drain traffic distribution** via supported settings—do not shut down a real AZ.
2. Wait for health checks/draining to complete, then continue driving load via the ALB domain.
3. Verify new requests route solely to healthy backends in Zone B.
4. Record failed requests, p95, Zone B CPU/connection usage, and time from injection start until SLO stabilizes.
5. If Zone B overloads, mark **capacity FAIL** even though ALB still shows healthy backends; calculate required additional replicas.
6. Re-enable Zone A ECS in the server group smoothly, verify readiness/smoke tests, and observe traffic distribution.

### 12.4. Additional Database Failover Verification

If your lab includes RDS HA:

1. Run one read operation and one **idempotent** write operation against lab data.
2. Trigger the RDS-supported primary/standby switchover permitted in the lab rather than breaking the DB manually.
3. Measure JDBC interruption duration, connection acquisition errors, pool recovery time, and transaction state.
4. Confirm the app uses the **RDS endpoint** and requires no manual IP updates post-switchover.
5. Validate post-failover data consistency per lab criteria; flag any writes with ambiguous outcomes.

**Never test RDS failover in production or delete databases for practice.**

### 12.5. Acceptance Table

| Criterion | Evidence |
| --- | --- |
| Two genuinely distinct AZs | VPC, vSwitch AZs, ECS or node/pod placement |
| Multi-zone ALB with distributed healthy backends | ALB/server group configuration and health metrics |
| Identical app versions across zones | Commit SHA/artifact digest and `/version` |
| Host-independent sessions | Requests alternating across backends retain valid behavior |
| Simulated Zone A outage | Change/lab log, drain timestamp, healthy target counts |
| Service continuity | Success rate and p95 via public endpoint |
| Proven AZ B capacity | Load test and resource metrics during the drill window |
| RDS reconnect (if tested) | Failover event, pool metrics, query outcomes |
| Zone A restoration | Health checks and balanced traffic after reintroduction |
| Clear RTO/RPO reporting | Measured timeline and test methodology limitations |

**Draining backends from ALB simulates only part of an AZ failure**; it does not test lost routes, NAT, database nodes, DNS, or concurrent capacity exhaustion. Add deeper fault injection progressively as maturity and authorized environments allow.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing two ECS instances in the same AZ | One AZ outage downs the entire app tier | Spread ECS across two vSwitches/AZs |
| Multi-AZ ALB with a single-AZ server group | Backend remains a single point of failure | Distribute backends across AZs |
| ACK managed control-plane HA with single-node Pods | Node loss downs the entire workload | Multi-AZ node pools + spread constraints |
| HPA enabled without headroom in the surviving AZ | Overloads before scale-out finishes | Keep warm capacity or accept RTO and rate limits |
| Using RDS Basic Edition for critical data | No multi-zone standby | Select appropriate edition/HA deployment |
| Multi-zone RDS with apps holding JDBC connections forever | Failover prolongs errors | Timeouts, reconnects, validation, pool tuning |
| HTTP sessions stored in one instance's JVM | Sessions vanish on failover | Stateless or HA shared session store |
| Retrying POST without an idempotency key | Duplicate writes after timeouts | Unique key + transaction/lookup by request ID |
| Liveness checks DB and restarts Pods on DB hiccups | Cascading restarts delay recovery | Separate liveness from readiness |
| Excessive connections after autoscale | Exhausts RDS `max_connections` | Size total pools and cap max replicas |
| Treating PDB as protection against AZ outages | Sudden Pod deaths still leave fewer available | Provision sufficient replicas/zone capacity and drill |
| Rolling out buggy updates to all zones at once | Multi-AZ cannot save bad configuration | Canary, progressive delivery, rollback |
| Testing only via ping/localhost | Misses ALB, DNS, TLS, and business logic | Synthetic requests through the user path |
| Skipping backups because RDS HA is enabled | Accidental deletes replicate to standby | Maintain independent backup/PITR |
| Funneling dependencies through one NAT/gateway | Entire app loses outbound connectivity | Review network architecture and real fault domains |

## 14. Pre-Production Design Checklist

- [ ] Region has sufficient AZs and supports required ALB, ECS/ACK, RDS, and Tair editions.
- [ ] VPC/vSwitches are split across AZs; neither backends nor dependencies have a single-AZ SPOF.
- [ ] ALB configures at least two AZs; healthy backends span those AZs.
- [ ] ECS Auto Scaling or ACK node pools genuinely distribute replicas across AZs.
- [ ] Capacity budget sustains single-AZ loss, verified by real traffic or load testing.
- [ ] Java/Spring Boot configures startup/readiness/liveness probes and graceful shutdown.
- [ ] Multi-zone DB uses the right edition, separated primary/standby zones, and backup/PITR.
- [ ] JDBC/clients enforce timeouts, reconnection, and retries strictly on safe operations.
- [ ] Sessions, file uploads, jobs, and MQ never depend on one instance's memory or disk.
- [ ] DNS, IAM/RAM, secrets, ingress/egress, and dependencies are reviewed for common-mode failures.
- [ ] Monitoring tracks SLIs/SLOs, healthy backends per AZ, DB connection errors, and capacity.
- [ ] Alerts, failover/rollback runbooks, and periodic drill schedules exist.
- [ ] Intra-region HA is explicitly distinguished from cross-region DR.

## 15. Self-Check Questions

1. A VPC spans multiple AZs—what about a vSwitch? How does that shape ECS/ACK design?
2. Are a multi-AZ ALB and two ECS instances in one AZ sufficient for HA? Why or why not?
3. When RDS HA fails over to standby, what must a Java application do with its JDBC connection pool?
4. Why should a liveness probe not depend completely on RDS?
5. With four Pods, does a Kubernetes PDB `minAvailable: 3` guarantee losing at most one Pod during an AZ outage?
6. Two AZs each handle half of normal load. Why is that insufficient for zero-disruption failover?
7. Under what scenario can retrying an order-creation request after a connection timeout create a duplicate order?
8. Why does multi-zone RDS not replace backup/PITR?
9. Does ACK control-plane HA automatically distribute application Pods across zones?
10. Which failure modes remain untested when a lab merely drains ALB backend traffic?
11. If an AZ fails without a 5xx spike, should you still inspect capacity and backlogs?
12. Does a multi-AZ system guarantee survival during a full region outage?

**Hints:** (1) VPC is regional, vSwitch belongs to a single AZ; distinct vSwitches are required. (2) No, the app tier remains bound to one zone. (3) Drop broken connections, reconnect to the RDS endpoint, handle transactions and bounded retries. (4) Shared DB hiccups can restart every Pod simultaneously. (5) No; PDB governs voluntary evictions only. (6) The surviving AZ lacks full capacity. (7) The transaction may have committed despite the client timing out; idempotency is required. (8) HA replicates deleted/bad data too. (9) No; data-plane placement must be configured. (10) Network, DB, DNS, gateways, quotas, real failover. (11) Yes, surviving resources may be near saturation. (12) No; multi-region DR is required.

## 16. References

The links below are official starting points; always check current region, edition, feature, quota, and console details before production rollout.

1. [Alibaba Cloud — What is ALB and multi-AZ HA](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): deployment model and zone fault tolerance.
2. [Alibaba Cloud — ALB supported regions and zones](https://www.alibabacloud.com/help/en/slb/application-load-balancer/supported-regions-and-zones): checking AZ availability per region.
3. [Alibaba Cloud — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): multi-AZ/vSwitch selection and IP planning.
4. [Alibaba Cloud — ACK cluster high availability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration): node pools, workload placement, and topology constraints.
5. [Alibaba Cloud — ACK network planning](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning): VPC, vSwitches, and multi-AZ.
6. [Alibaba Cloud — Create ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): multi-vSwitch setup and scaling policies.
7. [Alibaba Cloud — RDS MySQL High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary and multi-AZ failover.
8. [Alibaba Cloud — RDS instance disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): multi-zone vs. cross-region, plus reconnect requirements.
9. [Alibaba Cloud — RDS primary/secondary switchover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances): role switching and connection handling.
10. [Alibaba Cloud — Tair Standard HA architecture](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): primary/replica and failover.
11. [Kubernetes — Topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): scheduler Pod distribution across fault domains.
12. [Kubernetes — Pod disruption budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): protection scope for voluntary disruptions.
13. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): startup, readiness, liveness, and Actuator.
14. [Spring Boot — Graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): handling in-flight requests during app shutdown.
15. [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): timeouts and pool sizing.
