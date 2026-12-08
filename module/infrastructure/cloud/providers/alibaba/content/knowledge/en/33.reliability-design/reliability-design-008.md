# Capacity Headroom and Planning for Traffic Spikes on Alibaba Cloud

## 1. Objectives and Real-World Scenario

An application can run calmly at 50% CPU on an ordinary day yet collapse within minutes when a promotion starts, an external dependency stalls, or an availability zone (AZ) goes down. Adding replicas after saturation hits is often too late: Pods need startup time, new ACK nodes take time to provision, RDS enforces connection caps, and queues may already hold deep backlogs. **Capacity headroom** is the spare capacity reserved to absorb fluctuations before scaling mechanisms finish reacting.

Within the **Reliability Design** chapter of `CLOUD_PROVIDERS_ALIBABA`, this lesson covers headroom calculation, scaling readiness, and spike handling across Alibaba Cloud: VPC, ALB, ECS, ACK, ApsaraDB RDS, OSS, caching, queues, serverless, RAM, CloudMonitor, ARMS, and SLS. The goal is not merely "surviving more requests," but **preserving SLOs, controlling costs, and bounding blast radius when components fail**.

After this lesson, learners will be able to:

1. Distinguish capacity, utilization, headroom, burst capacity, failure reserve, and scale-out speed.
2. Compute reserve replicas/nodes from SLO-bounded load tests rather than average CPU alone.
3. Plan across three scenarios: steady state, spikes/flash sales, and AZ or dependency loss.
4. Coordinate Kubernetes HPA with ACK node scaling, and pick scheduled/predictive pre-scaling for known events.
5. Design ECS Auto Scaling while checking ALB, RDS, cache, queue, network, quota, and credential limits.
6. Build backpressure, rate limiting, load shedding, and controlled degradation while capacity catches up.
7. Validate headroom via load tests, spike tests, chaos/failure drills, observability, and cost analysis.

**Running scenario:** the `commerce` system runs Spring Boot `order-api` on ACK behind ALB, using RDS MySQL as system of record, Tair/Redis for caching, OSS for invoices, and a queue for async work. At 20:00 UTC a flash sale launches, expected to jump traffic from **600 RPS** to **1,500 RPS** in tens of seconds. All figures, SLOs, and configs below are **lab assumptions**, not Alibaba Cloud default guarantees.

## 2. What Does Capacity Headroom Actually Mean?

**Capacity** must always be tied to a quality target: handling 3,000 req/s at 10-second p95 latency does not mean a system has 3,000 RPS capacity under a 400 ms SLO.

Key terms:

| Term | Meaning | Example |
| --- | --- | --- |
| **SLO-constrained capacity** | Maximum throughput achieved within target latency/error bounds | 120 RPS/pod at p95 < 400 ms |
| **Current demand** | Live load, measured in RPS, jobs/s, GB/s, or concurrency | 600 RPS |
| **Utilization** | Fraction of a resource consumed, e.g. CPU or IOPS | 65% CPU / 80% DB IOPS |
| **Absolute headroom** | Difference between safe serving capacity and current demand | 180 RPS |
| **Relative headroom** | Spare margin relative to safe capacity or demand (always state denominator) | 180/780 = 23.1% of capacity |
| **Warm capacity** | Ready or near-ready Pods/nodes/instances able to take traffic immediately | Ready Pods with spare throughput |
| **Cold capacity** | Provisionable capacity requiring scale-out wait time | New ECS instances or ACK nodes |
| **Failure reserve** | Spare margin kept to meet SLOs after losing a node/AZ/dependency | Sustaining 1,500 RPS after losing one AZ |
| **Quota/inventory headroom** | Ability to actually provision resources within regional quotas and stock | ECS IPs, instance types, node quotas |

**Keep units consistent.** Request-based formulas don't map directly to image processing jobs, AI batches, or OSS uploads: different workloads vary sharply in CPU, memory, I/O, and connection hold times. Separate workload classes or apply **weighted work units** when costs differ widely.

### 2.1. Core Formulas

Let `C_safe` be safe SLO-compliant throughput and `D` be current demand:

```text
absolute_headroom = C_safe - D
headroom_as_fraction_of_capacity = (C_safe - D) / C_safe
headroom_as_fraction_of_demand   = (C_safe - D) / D    (D > 0)
```

These two percentages use **different denominators**. For `C_safe = 780 RPS` and `D = 600 RPS`, headroom is 180 RPS—**23.1% of safe capacity** or **30% of current demand**. Never report "30% headroom" without stating which denominator is used.

Given a resource utilization target such as CPU at `u_target = 0.65`, preliminary resource sizing estimates:

```text
replicas_required ≈ ceil(peak_demand / (measured_capacity_per_pod * safety_factor))
```

**Safety factor** reflects the share of benchmarked capacity used safely—not necessarily HPA's CPU target. If a Pod's throughput at 100% CPU violates SLO, 100% is not safe capacity. For clarity, examples below assume benchmarks measure `120 RPS/pod` at a reference load and the team plans to utilize 65% of it. Always verify the real throughput–CPU–latency curve first.

### 2.2. Headroom Is Not Just CPU

```mermaid
flowchart LR
    U[Traffic spike] --> ALB[ALB / gateway]
    ALB --> APP[ACK / ECS - order-api]
    APP --> DB[(RDS: CPU, IOPS, connections)]
    APP --> CACHE[(Tair: memory, throughput)]
    APP --> MQ[(Queue: backlog, consumers)]
    APP --> OSS[(OSS: request/network limits)]
    APP --> EXT[Payment / third-party API]
    M[ARMS / CloudMonitor / SLS] -. measures SLO & saturation .-> ALB
    M -. measures SLO & saturation .-> APP
    M -. measures SLO & saturation .-> DB
    M -. measures SLO & saturation .-> CACHE
```

End-to-end throughput is capped by **the tightest bottleneck**, not the sum of service capacities. Scaling from 10 to 30 Pods while RDS tops out at 900 queries/s drives timeouts higher without increasing completed orders.

## 3. From SLOs and Workloads to Capacity Plans

### 3.1. Collecting a Workload Profile

Before counting VMs or Pods, inventory:

| Data to collect | Purpose | Source |
| --- | --- | --- |
| Average, p95, p99, and short-burst RPS/TPS | Quantify load and ramp rates | ALB/gateway, ARMS |
| p50/p95/p99 latency, 4xx/5xx, timeouts | Define safe serving thresholds | ARMS, SLS, synthetic checks |
| CPU, memory, GC pauses, thread/connection pools | Track Java and Pod saturation | Micrometer/JVM metrics, ACK |
| Ready/Pending replicas, startup & scale timings | Measure immediately usable capacity | Kubernetes events, HPA, node scaling |
| RDS CPU/IOPS/throughput, active/max connections, slow SQL | Quantify data-tier constraints | RDS metrics, CloudMonitor |
| Cache hit ratios, evictions, connection counts | Spot cache bottlenecks | Tair/Redis monitoring |
| Queue ingress/egress rates, backlog, oldest message age | Measure burst absorption and business lag | Queue metrics |
| vSwitch IPs, ECS quotas/inventory, node pool bounds | Confirm real scalability | ACK/ECS, quotas, VPC |
| Marketing/flash-sale calendar and historical spikes | Plan pre-warming | Business calendars and historical metrics |

Include a **realistic request mix**: cart reads, order writes, payments, invoice uploads, cache hits/misses, and slow requests. Benchmarking `/health` proves nothing about RDS-backed order placement.

### 3.2. Sample System SLOs

Illustrative targets:

- During the flash sale window, **HTTP 5xx under 1%** on order creation.
- Order-creation API p95 **under 400 ms** when backends respond synchronously.
- At least **99% of transactions reach a deterministic outcome** (success or valid business rejection) instead of hanging indefinitely.
- For async tasks, **oldest message age under 2 minutes**, draining back to baseline within an agreed post-peak window.

These are hypothetical SLOs. Distinguish error rates per **HTTP attempt** from **unique business transactions** when clients retry. An intentional load-shedding HTTP 429 is not an HTTP 500, yet still represents an unserved user request that belongs in customer-experience accounting.

## 4. Quantitative Example: How Many Pods for 1,500 RPS?

Suppose staging benchmarks matching production show one `order-api` Pod sustains **120 RPS at accepted benchmark bounds**. To leave margin, planning uses **65%** of that mark before triggering further scale:

```text
conservative_capacity_per_pod = 120 × 0.65 = 78 RPS

normal_demand = 600 RPS
peak_demand   = 1,500 RPS

pods_for_normal = ceil(600 / 78)   = 8 pods
pods_for_peak   = ceil(1500 / 78) = 20 pods
```

With 10 Ready Pods, planned safe capacity is `10 × 78 = 780 RPS`. At 600 RPS demand, the 180 RPS headroom absorbs only the start of a spike—far short of 1,500 RPS. Thus **HPA must reach 20 Pods before existing headroom runs out**.

**Warning:** `120 × 0.65` is an illustrative sizing rule. If 120 RPS/pod was already measured as **SLO-constrained capacity** at low CPU, multiplying by 0.65 may over-provision. Conversely, if 120 RPS already breaches p95 SLO, 78 may still be unsafe. Base real decisions on **throughput–latency–resource curves**, never arbitrary multipliers replacing load tests.

### 4.1. Reserving Capacity for Single-AZ Loss

Suppose `order-api` spans **3 AZs** evenly and must **keep serving 1,500 RPS immediately upon losing an entire AZ** without waiting for new nodes. With 30 Pods split **10 Pods/AZ**, losing one AZ leaves **20 Pods**:

```text
surviving_pods = 30 - 10 = 20
conservative_capacity_after_AZ_loss = 20 × 78 = 1,560 RPS
peak_demand = 1,500 RPS
remaining_headroom = 60 RPS
```

This 30-Pod plan assumes **even distribution** and sufficient surviving ALB, IP, networking, RDS, and cache capacity for 1,500 RPS. If 17 of the 30 Pods landed in one AZ, losing that AZ leaves only 13 Pods—failing the plan. Enforce topology spread, pod anti-affinity, or node placement and **verify actual Pod locations**.

To avoid paying for 30 standing Pods, a cheaper option holds 20 Pods and relies on node scaling to recover lost capacity over several minutes. That accepts a **degraded service window** valid only if RTO/SLO permit—never label it "zero capacity loss on AZ failure."

### 4.2. Regional Inventory and Quota Headroom

Paper plans work only when resources can actually provision:

- Node pool `min/max` bounds accommodate peak plus failure reserve.
- vSwitches hold sufficient IPs, ENI/Pod IPs, and CNI headroom.
- Selected ECS instance types have healthy multi-zone stock rather than relying on one scarce family.
- Account/region holds enough ECS, EIP/NAT, and related service quotas.
- HPA, node scaling, and cluster control plane operate reliably at target scale.
- ACR permits concurrent pulls across scaling nodes without bottlenecking.

## 5. More Critical Than Replica Count: Reaction Time

**End-to-end scale-out time** chains multiple stages:

```mermaid
sequenceDiagram
    participant Traffic as Traffic spike
    participant Metric as Metrics / HPA
    participant Sched as Kubernetes Scheduler
    participant Node as ACK Node Scaling / ECS
    participant Pod as Spring Boot Pod
    participant LB as Service / ALB
    Traffic->>Metric: RPS/CPU climbs
    Metric->>Sched: HPA raises desired replicas
    Sched->>Node: Pod Pending if nodes lack room
    Node-->>Sched: New node Ready post-provisioning
    Sched->>Pod: Schedule + pull image
    Pod->>Pod: JVM startup, cache warm, readiness
    Pod-->>LB: Endpoint Ready
    LB-->>Traffic: Begins serving requests
```

Let `T_detect` be metric lag, `T_HPA` replica scaling delay, `T_node` node provisioning time when needed, `T_pod` image pull/JVM startup, and `T_route` endpoint/ALB registration:

```text
T_scale_ready ≈ T_detect + T_HPA + T_node + T_pod + T_route
```

This **linearized planning model** simplifies overlapping parallel steps, retries, and jitter. Measure from spike onset until **new Pods actually serve requests cleanly**, not merely until HPA updates `desiredReplicas` or ECS instances appear.

If load jumps from 600 to 1,500 RPS in 20 seconds while scaling from 10 to 20 Ready Pods takes 4 minutes, **cold capacity cannot save the first 3–4 minutes**. You need warm headroom, scheduled pre-scaling, buffering queues, or controlled load shedding.

### 5.1. Time-Based Buffer Headroom

For bursts absorbed by a queue, estimate buffer duration:

```text
backlog_growth_rate = arrival_rate - processing_rate   (when positive)
time_until_queue_limit ≈ free_queue_capacity / backlog_growth_rate
```

With room for 18,000 queued tasks, 1,000 jobs/s arriving, and consumers draining 700 jobs/s, backlog grows 300 jobs/s—filling 18,000 slots in roughly **60 seconds**. If consumers take 3 minutes to scale, the queue overflows; apply backpressure earlier.

An unbounded queue or timeout hides saturation behind **unbounded latency**. Headroom must factor in **user-tolerable delay**, not just raw queue depth.

## 6. Two Autoscaling Layers on ACK: Workload and Compute

Alibaba Cloud ACK distinguishes:

1. **Workload scaling:** adjusting Pod counts or resources via Kubernetes HPA or related controllers.
2. **Compute resource scaling:** adjusting node counts or adding compute via node auto scaling or node instant scaling.

HPA adding replicas does not guarantee nodes exist to run them. Node scaling provisions capacity for `Pending` Pods, bounded by node pools, quotas, inventory, and boot times. ACK offers distinct node scaling mechanisms depending on cluster version; official docs state **node auto scaling and node instant scaling must not run concurrently in the same cluster**.

### 6.1. Deployment With Resource Requests and Probes

Illustrative manifest for lab namespace `commerce` (requires namespace, ACR images, and network/secret config before use):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 10
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v1
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-api
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              memory: 1Gi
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
```

`registry.example.invalid` is a placeholder; substitute an authorized ACR repo and digest. Enable Actuator endpoints per your Spring Boot version and security config. `topologySpreadConstraints` with `ScheduleAnyway` only **prefers** spreading and cannot guarantee 3-AZ balance during failure drills. Hard guarantees require evaluating `DoNotSchedule`, per-zone capacity, active node zones, and scheduling behavior during AZ outages—since hard rules can leave Pods `Pending` under scarcity.

### 6.2. `autoscaling/v2` CPU-Based HPA

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 10
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
```

**Common misconception:** `averageUtilization: 65` targets **CPU usage relative to Pod `requests.cpu`**, not 65% of `limits.cpu` or 65% of host vCPUs. Set realistic `requests.cpu`: too low triggers premature scaling, while too high delays scaling or blocks scheduling.

In principle, HPA scales proportionally:

```text
desiredReplicas ≈ ceil(currentReplicas × currentCPUUtilization / targetCPUUtilization)
```

With 10 replicas at 91% of requested CPU against a 65% target → `ceil(10 × 91/65) = 14`, prior to applying policies, tolerance bands, missing-metric exclusions, cooldowns, and caps. Kubernetes HPA evaluation has nuances beyond a single formula, and `maxReplicas: 30` is a **ceiling**, not a promise ACK can provision 30 Pods.

Under `behavior`, `scaleUp` governs maximum step size per window—it cannot make VM/JVM startup instantaneous. `scaleDown.stabilizationWindowSeconds: 300` dampens premature scale-in right after bursts, though unusual workloads may still oscillate; tune with real traffic.

### 6.3. Prerequisites for Effective HPA

- Metrics API or custom/external metrics stack works cleanly; `kubectl top` and HPA status report values.
- Meaningful `requests.cpu` set; readiness/startup behaviors don't skew metrics.
- Workloads actually **scale horizontally with replicas**; if bottlenecks sit in DB locks or external APIs, more Pods hurt.
- `minReplicas` covers **warm headroom**, while `maxReplicas` fits RDS, quota, and cost limits.
- When pairing scheduled scaling (e.g., CronHPA) with HPA, verify controller compatibility and **ownership of `replicas`** so two controllers don't fight and oscillate.
- For I/O-bound services, CPU can stay low while latency explodes; consider **custom metrics** (RPS/pod, concurrency, queue age, in-flight count) where supported.

### 6.4. Node Scaling Does Not Cure All `Pending` Pods

ACK node auto/instant scaling adds nodes when Pods cannot schedule, yet Pods still stay `Pending` due to:

| Cause | Remediation |
| --- | --- |
| `requests` exceed `allocatable` on all node pool types | Pick larger instance types or tune requests after benchmarking |
| Node pool `max nodes` reached | Review bounds/quotas and raise intentionally |
| Exhausted IP/ENI/vSwitch addresses | Expand CIDRs/IP plans and check CNI settings |
| Mismatched taints/tolerations/node affinities | Fix scheduling rules under review |
| ECS instance type out of stock in an AZ | Configure diverse instance types/zones in node pools |
| Image pull error or `CrashLoopBackOff` | Node scaling cannot fix broken images or app crashes |
| Unbound PVC or zone-locked storage | Check storage topology, CSI, and PV/PVC bindings |

ACK docs also note node **allocatable** resources are lower than advertised vCPU/RAM because kubelet, OS, CNI, and system daemons reserve capacity. Never divide 16 GiB by 768 MiB assuming 100% goes to app Pods.

### 6.5. `minReplicas` and Failure-Mode Headroom Planning

Setting `minReplicas: 10` preserves baseline warm capacity on normal days, **but does not guarantee 10 available Pods when a node or AZ drops**. Node pools, scheduling rules, and PDBs must be planned alongside replica counts, AZ counts, and app limits. PDBs govern voluntary disruptions; they cannot preserve capacity during involuntary AZ or node failures.

## 7. Pre-Scaling Ahead of Scheduled Events

**Reactive autoscaling** waits for load to rise before adding resources. For a known 20:00 flash sale, **pre-warm**:

1. Use historical spikes or staging benchmarks to determine `target warm replicas`, node capacity, and DB capacity.
2. Start pre-scaling early enough to cover `T_scale_ready` plus buffer so every Pod is Ready before launch.
3. Raise `minReplicas` or desired capacity via a governed change, prepping node pools, caches, and JVM warmup safely.
4. Verify ALB healthy targets, throughput, RDS connections, Tair hit ratios, and real headroom.
5. Keep reactive HPA active during the event up to `maxReplicas` and quotas if demand exceeds forecasts.
6. Scale down gradually afterward; never cut aggressively while queues hold backlogs, connections stay busy, or batch jobs run.

ACK supports scheduled workload scaling like CronHPA in supported setups. When combining CronHPA and HPA, verify compatibility and replica control ownership; alternatively, **temporarily bump `minReplicas` via Git/IaC and revert afterward** with approvals and audit trails.

**Never treat scheduled pre-scaling as a replacement for forecast verification.** Events slip, users arrive early, or sales run long—reactive metrics and manual runbooks remain essential.

## 8. ECS Auto Scaling for Non-ACK Workloads

Spring Boot apps running directly on ECS behind ALB rely on an **Auto Scaling group** managing instance lifecycles via `min/max`, launch templates/configs, VPC/vSwitches, and scaling rules. CloudMonitor alarms trigger event-based scaling, while scheduled rules handle known peaks.

```mermaid
flowchart LR
    C[CloudMonitor alarm / Schedule] --> AS[Auto Scaling Group]
    AS --> ECS[New ECS instances]
    ECS --> BOOT[Cloud-init / app startup]
    BOOT --> HEALTH[Health check Ready]
    HEALTH --> ALB[ALB Server Group]
    USER[Client] --> ALB
```

Conceptual steps:

1. Bind the scaling group to the right **VPC and multiple vSwitches/AZs** if surviving AZ loss is required.
2. Specify instance configs with tested images, RAM roles, security groups, bootstrap scripts, and networking.
3. Set `minimum/maximum` bounds and attach scheduled or event-triggered scaling rules.
4. Integrate with ALB server groups so new instances serve only after passing health checks.
5. Measure end-to-end startup from scaling trigger until real traffic arrives, including cloud-init and JVM warmup.
6. Design lifecycle hooks, connection draining, and safe scale-in.

**Watch cooldown rules:** per Alibaba Cloud Auto Scaling guides, default/configured cooldowns primarily throttle **event-triggered scaling tasks** following a scaling activity; scheduled, manual, or certain other actions may bypass cooldown. Never assume cooldown blocks all group mutations—verify rules for your product version.

A successful ECS scale-out still fails to serve if cloud-init breaks, image pulls stall, RDS refuses connections, or ALB health checks fail. Always track **healthy backends**, not merely `instance count`.

## 9. Limits That Adding Pods Cannot Solve

### 9.1. ALB/Ingress and Networking

ALB distributes traffic yet does not offer **infinite** bandwidth or requests. Check limits for your edition, zones, LCUs/billing mode, rule/connection/TLS handshake rates, backend health, quotas, WAF/rate limits, and the ALB → ACK network path.

As Pods scale, confirm Services/Ingresses update healthy endpoints and enough IPs exist. A burst of fresh TCP/TLS handshakes behaves very differently from requests over keep-alive connections—match benchmarks to real traffic patterns.

Monitor:

- Active/new connections, request rates, and response codes at ALB.
- Gateway vs. app latency, health checks, and backend availability.
- Payload sizes, TLS handshakes, keep-alive reuse, WebSockets, and long-lived requests.
- VPC/vSwitch IPs, NAT gateway/SNAT capacity, bandwidth, and external DNS dependencies.
- WAF/rate-limit rules potentially blocking valid traffic; separate policy 429/4xx from system 5xx.

### 9.2. ApsaraDB RDS: Connection Pools Scale Faster Than DB Capacity

RDS docs emphasize caps on **CPU, RAM, IOPS, storage throughput, and max connections**. With 10 Pods at HikariCP `maximumPoolSize = 20`, `order-api` alone can open:

```text
10 pods × 20 connections/pod = 200 connections
30 pods × 20 connections/pod = 600 connections
```

If RDS has a safe operating budget of **400 total connections** across all services and maintenance, scaling to 30 Pods is *unsafe*. Allocate connection budgets per app, reserve headroom for other consumers, and load test.

Lowering pool size to 8 in a lab:

```text
30 pods × 8 connections/pod = 240 connections
remaining of hypothetical 400 = 160 connections for other consumers/headroom
```

Yet 8 connections/pod can queue application threads waiting on pools and cut throughput. Measure concurrency, query duration, and pool queueing rather than treating 8 as a universal rule.

Illustrative Spring Boot config:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 1500
```

Optimal values depend on Spring Boot/HikariCP versions and transaction profiles. Overly short connection timeouts spike errors on brief DB blips; overly long ones stall HTTP workers. Derive timeouts from end-to-end budgets and verify in staging.

Some RDS engines/editions support manual upgrades or resource autoscaling; current docs cover **automatic performance scaling for RDS MySQL** and automatic storage expansion on eligible engines. **Never assume every RDS engine scales compute instantaneously** or that scaling fixes slow SQL, lock contention, or hot rows. Check engine, edition, billing, region, quotas, and resize impact.

### 9.3. Caches, Queues, OSS, and External Services

| Dependency | Burst bottleneck | Risk mitigation |
| --- | --- | --- |
| Tair/Redis | Cache miss storms, hot keys, throughput/connection caps | Cache warming, TTL jitter, bounded concurrent refills, sharding where supported |
| MNS/Kafka/queues | Rising backlogs, slow consumers, high message age | Scale workers on queue lag, idempotency, DLQs, load caps |
| OSS | High object/request rates, network and key constraints | Client pooling, backoff retries, benchmark object sizes and traffic |
| Payment/external APIs | Rate limits, high latency, open circuits | Timeouts, circuit breakers, retry budgets, degradation, async flows |
| RDS | Connections/IOPS/CPU/lock contention | SQL tuning, pool budgets, eligible read scaling, admission control |
| ECS/ACK compute | Node supply/IPs/quotas/GC/memory | Node headroom, node scaling, pre-warming, right-sized requests |

Cache miss storms often strike when popular keys expire simultaneously, hammering RDS with unanticipated queries even while Pod CPU stays low. Watch **amplification factors**: one API request may fan out into multiple SQL queries, Redis ops, and RPCs—doubling RPS doesn't always merely double dependency load.

## 10. Load Shedding, Rate Limiting, and Graceful Degradation

Headroom is finite. When spikes surpass forecasts, the system must **shed or defer lower-priority work** rather than letting all requests time out, choking the DB, and triggering retry storms.

### 10.1. Common Controls

| Mechanism | Goal | Notes |
| --- | --- | --- |
| **Rate limiting** | Cap RPS by API, tenant, or client | Return `429 Too Many Requests` with suitable `Retry-After` |
| **Admission control** | Cap concurrent active requests | Size to real resources; avoid unbounded queues |
| **Bulkheads** | Partition thread/connection pools by function | Shield core flows from noisy neighbors |
| **Timeout budgets** | Abort hung requests before pinning workers | Compute from end-to-end deadlines |
| **Circuit breakers** | Stop calling failing or persistently slow dependencies | Prevent retry storms and verify recovery probes |
| **Exponential backoff + jitter** | Space retries and break synchronization | Cap total retries and deadlines |
| **Queues/buffers** | Absorb bursts for non-immediate tasks | Track backlog age, durability, and idempotency |
| **Feature degradation** | Drop recommendations, analytics, extras | Preserve checkout and order creation |

If RDS saturates, drop recommendation computations while continuing order confirmations. If synchronous order writes exceed capacity, return clean errors/rate limits for excess demand—or return `202 Accepted` for deferred processing **only when** backed by durable queues and idempotency, never before persisting the request.

### 10.2. Retry Storms Inflate Load

Suppose 1,000 req/s arrive and failed requests immediately retry up to 3 times. Under bad conditions, the system absorbs up to **4,000 attempts/s** for the same 1,000 business intents. While real numbers depend on per-attempt success and policies, retrying without backoff on an already overloaded app makes outages worse.

Enforce **retry budgets**, exponential backoff with jitter, matching HTTP statuses, and idempotency keys on critical writes. Never plan to "just autoscale out of errors" against an overloaded dependency.

### 10.3. Per-Tenant Capacity Partitioning

In SaaS, one bursting tenant can degrade every other tenant. Use per-tenant quotas/rate limits, bulkheads, dedicated queues, or isolated node pools/services when needed. Enforce fairness by service tier and SLO. Emit `tenant_id` metric labels only when cardinality and billing are controlled; for high tenant counts, aggregate by tier/cohort and rely on access-controlled logs for drill-downs.

## 11. Planning for Three Reliability Scenarios

### Scenario A — Normal Operations and Gradual Growth

- Normal demand: 600 RPS, operating within benchmarked safe utilization.
- HPA maintains at least 10 Ready Pods with spare node-pool headroom.
- On slow climbs to 750 RPS, HPA scales smoothly inside existing headroom.
- Track scale-out time, Ready Pods, ALB 5xx/p95, RDS pools, and Pod/node spend.

**Criteria:** no material error-rate climb and no prolonged `Pending` Pods.

### Scenario B — Scheduled Flash Sale

- Forecast peak: 1,500 RPS starting at 20:00 UTC.
- From the illustrative 78 RPS/pod benchmark, at least 20 Ready Pods are required to serve peak within chosen headroom.
- Scheduled pre-scale completes ahead of launch, confirming nodes, IPs, and warm caches.
- Reactive HPA ceiling covers forecast variance without breaching DB connections or quotas; apply rate limiting if breached.
- Watch the first 15–30 minutes against SLOs and adjust from live evidence.

**Criteria:** Ready Pods verified prior to spike, latency/errors within bounds, queue backlogs clear within target.

### Scenario C — Losing an AZ During Peak

- One of three AZs loses nodes/networking, leaving two serving AZs.
- To sustain peak SLO with zero degradation, a 30-Pod layout (10/AZ) retains 20 Pods (~1,560 RPS under assumptions).
- If running only 20 standing Pods, losing an AZ leaves a gap until node scaling catches up; confirm explicitly whether that temporary gap is business-approved.
- Verify RDS, caches, ALB, and dependencies have **no single-AZ bottleneck** and traffic shifts cleanly to healthy AZs.
- Test recovery once the AZ returns: rebalance Pods, prevent scale-in/scale-out thrashing, and verify queues and consistency.

**Criteria:** meets defined RTO/RPO/SLO targets; if degraded mode is permitted, document exact surviving capacity and features.

## 12. Designing Load Tests, Spike Tests, and Failure Drills

A single claim like "the app survived 2,000 RPS" is insufficient. Test load transitions and autoscaler behavior across phases:

| Test | Purpose | What to observe |
| --- | --- | --- |
| **Baseline** | Confirm steady performance at 600 RPS | Latency, 5xx, CPU/RAM, DB connections |
| **Step load** | Ramp 600 → 900 → 1,200 → 1,500 RPS in steps | SLO/capacity at each tier |
| **Spike test** | Jump 600 → 1,500 RPS in 20 seconds | Pre-scale headroom and errors in initial minutes |
| **Soak test** | Sustain high load for 1–2+ hours | Memory leaks, GC, DB saturation, queue growth |
| **Recovery test** | Drop rapidly from peak to baseline | Scale-in, draining, post-load stability |
| **Node failure test** | Remove one lab node from pool | Replicas/Service continue serving cleanly |
| **AZ failure simulation** | Simulate zone unavailability in controlled lab | Failure reserve, traffic shift, quotas/placement |
| **Dependency overload** | Cap test DB/cache capacity or inject latency | Backpressure, circuit breakers, load shedding |

Run load/chaos tests only in **authorized staging/lab environments**, or in production strictly with change approval, traffic guardrails, and abort plans. Never disrupt nodes serving real users without authorization.

### 12.1. Meaningful Load-Test Scenarios

- Mirror real endpoint mixes: catalog reads, order creation, order lookups, and async triggers.
- Use synthetic data, test tokens, and idempotent test IDs.
- Exercise cache hits, cache misses, slow RDS queries, and backend timeouts.
- Control **arrival rate** rather than just concurrent virtual users; slow responses throttle closed-loop virtual users and hide real RPS demand.
- Scale load generators themselves if they bottleneck.
- Verify initial preconditions before every run: replica counts, warm caches, DB size, node stock, and background jobs.

When using k6, JMeter, Locust, or approved tools, prefer **ramping arrival rates** and time-series exports to reveal the gap before autoscaling catches up. Never brag about high throughput if most requests timed out or retried.

### 12.2. Observing HPA and Node Scaling in ACK

**Read-only** lab inspection commands:

```bash
kubectl -n commerce get hpa order-api
kubectl -n commerce describe hpa order-api
kubectl -n commerce get deployment order-api
kubectl -n commerce get pods -l app=order-api -o wide
kubectl -n commerce get events --sort-by=.lastTimestamp
kubectl top pods -n commerce
kubectl get nodes -o wide
```

`kubectl top` requires a working metrics pipeline and permissions. For ACK node scaling, also inspect node pool scaling activities in the console or cluster tooling; never treat `desiredReplicas` as proof Pods are serving live traffic.

### 12.3. Baseline vs. Post-Optimization Table

| Metric | Baseline | Post-change | Assessment |
| --- | --- | --- | --- |
| RPS / request mix | Measured | Measured | Identical test conditions? |
| HTTP 5xx / timeouts | Measured | Measured | Meets SLO? |
| p95/p99 latency | Measured | Measured | Stable as load climbs? |
| Pod Ready / Pending | Measured | Measured | Any scheduling bottleneck? |
| Scale detection → Ready | Measured seconds | Measured seconds | Sufficient warm headroom? |
| Node allocatable/CPU/RAM | Measured | Measured | Genuine spare capacity? |
| RDS pool/IOPS/slow queries | Measured | Measured | Dependency constraints hit? |
| Queue oldest age/backlog | Measured | Measured | Recovers post-spike? |
| ALB healthy targets/connections | Measured | Measured | Stable routing? |
| Hourly cost & cost/1M reqs | Estimated/measured | Estimated/measured | Economically viable? |

## 13. Observability and Capacity Alerting

**CloudMonitor, ARMS, and SLS** supply critical telemetry; combine infrastructure metrics with request-level and dependency telemetry.

### 13.1. Dashboard and Alert Indicators

| Signal | Detects | Notes |
| --- | --- | --- |
| RPS, traffic ramp rate | Load rising faster than scaling speed | Compare ramp rate to `T_scale_ready` |
| HTTP 5xx, p95/p99 | Breached SLOs | Require baselines, sample minimums, and clear request definitions |
| CPU utilization & throttling | Compute shortage or bad request/limit settings | HPA CPU is % of `requests`, not limits |
| Memory/GC/OOM/restarts | Pod instability | Memory rarely scales strictly linearly with traffic |
| HPA desired/current, Pending Pods | Autoscaler unable to hit target replicas | Inspect scheduling events and min/max bounds |
| Node allocatable, IP/ENI headroom | Cluster-level capacity exhaustion | Never rely solely on gross node vCPUs |
| RDS connections, CPU/IOPS, slow SQL | Data-tier saturation | Set guardrails well below max DB connections |
| Redis hit ratio, latency | Cache stampedes / hot keys | Slice by operation and key group |
| Queue backlog age, enqueue/dequeue | Filling buffers or slow recovery | Message age often matters more than raw count |
| ALB new/active connections, 5xx | Ingress or backend-path saturation | Separate gateway 5xx from app 5xx |
| ECS Auto Scaling activities | Scale-out blocked by quotas or stock | Inspect failure reasons promptly |

**Leading indicators** warn before users hurt (climbing queue age, Pending Pods, DB pools nearing limits). **Lagging indicators** report damage already occurring (5xx, high latency). Monitor both: CPU alone misses DB lockups, while 5xx alerts fire too late.

### 13.2. Avoiding Alert Fatigue

Do not page every time CPU crosses 70%. Trigger actionable alerts on:

- RPS ramp rates outpacing warm capacity over short windows.
- HPA pinned at `maxReplicas` alongside rising errors or latency.
- Pods stuck `Pending` past a reasonable threshold with failing node scaling.
- RDS pools near safe ceiling **while** p95 query time rises.
- Oldest queue age exceeding SLO even if queue count looks small.
- Rapid SLO burn rate requiring incident declaration or load shedding.

Calibrate thresholds and windows via load tests; never attach unbounded dynamic labels like `request_id` to metrics.

## 14. Operational Plan Before, During, and After Spikes

### 14.1. Pre-Event: 1–7 Days and 1–2 Hours Out

1. **Lock targets:** peak RPS, request mix, SLOs, order volume, and tolerable degradation.
2. **Benchmark capacity:** run matching staging load/spike tests; record throughput–latency curves and scale timings.
3. **Verify quotas:** ECS stock, ACK node pool bounds, VPC IPs, ALB, RDS `max_connections`, RAM permissions.
4. **Finalize scaling plan:** min/max Pods, warm node pools, scheduled pre-scaling, DB pool caps, rate limits, queue budgets.
5. **Prep rollback/degradation:** flags to shed non-essential features, load-shedding thresholds, comms templates.
6. **Confirm dependencies:** RDS/Tair/OSS/payment quotas, scale limits, cache warming, background jobs.
7. **Assign roles:** Incident/Event Commander, app/platform/DBA leads, comms lead, Scribe.
8. **Pre-warm:** scale replicas/nodes per plan; verify Ready state, p95, 5xx, and synthetic transactions prior to peak.

### 14.2. During the Spike: Observe and Decide

```mermaid
flowchart TD
    A[Traffic climbs] --> B{SLOs holding?}
    B -->|Yes| C[Monitor RPS, headroom, and dependencies]
    B -->|No| D{Where is the bottleneck?}
    D -->|Pod CPU/replicas| E[HPA / node capacity / pre-warm]
    D -->|RDS/cache/queue| F[Cap concurrency, cache, DB, backpressure]
    D -->|ALB/network| G[Check routing, connections, quotas]
    E --> H[Re-measure error rate, p95, Ready Pods]
    F --> H
    G --> H
    H --> B
```

Prefer reversible, measurable **impact-reduction** steps—never change multiple variables simultaneously. Log timestamps, owners, before/after configs, metrics, and rollback commands. If adding replicas worsens DB pressure, halt scaling and engage rate limits/bulkheads instead.

### 14.3. Post-Spike: Restore Headroom Without Premature Scale-In

1. Confirm queue backlogs/oldest ages normalize, retry storms end, and DB latency settles.
2. Verify queued business transactions completed or entered reconciliation.
3. Scale down replicas/nodes in stages while preserving readiness, PDBs, and long-running requests.
4. Reconcile actual spend against budget and tear down temporary warm capacity.
5. Review `T_scale_ready`, `maxReplicas` hits, Pending Pod durations, peak RPS, and any incidents.
6. Update benchmarks, topology, quotas/runbooks, and follow-up action items before the next event.

## 15. Cost: How Much Headroom Is Reasonable?

Warm capacity costs money even while idle. Yet cutting standing capacity to the bone lengthens recovery and drops transactions during spikes.

Example:

- 10 standing Ready Pods handle ~780 RPS in the illustrative model.
- Pre-warming 20 Pods ahead of an event raises provisioned compute, enabling 1,560 RPS immediately as the burst lands.
- Keeping 30 Pods across 3 AZs preserves ~1,560 RPS even if an AZ fails, at a noticeably higher standing baseline cost.

**Actual cost tracks node counts and billing modes, not linearly with Pod counts.** If nodes already sit idle, adding Pods may cost zero extra ECS spend; conversely, crossing allocatable bounds adds a whole new node for one Pod. Factor in ALB, RDS/Tair tiers, CloudMonitor/ARMS/SLS, networking/NAT, ACR transfer, snapshots/DR, and engineering operations.

Decision model:

```text
total_expected_cost =
  warm_capacity_cost
  + scaling_and_observability_cost
  + expected_loss_from_SLO_violation
  + operational_risk_cost
```

Businesses must estimate "expected loss" from real data—no universal price sheet exists for downtime. Size warm headroom against **transaction value and error budgets**, not average CPU.

### 15.1. Time-Segmented Reserve

Often more economical than holding 30 Pods 24/7:

- Baseline days: 10–12 Ready Pods with modest warm node-pool spare room.
- Pre-event: pre-scale to 20 Ready Pods.
- If AZ-loss tolerance is required during a flash sale, step up to 30 multi-AZ Pods per risk appetite and budget.
- Post-event: scale down cleanly once backlogs and dependencies normalize.

Never copy this blindly as a universal template. Unpredictable spikes or strict 24/7 AZ-loss SLOs may demand higher standing headroom.

## 16. Lab Exercise: Building a Flash-Sale Capacity Plan

**Lab goal:** quantify headroom and scale-out latency for `order-api`, uncover bottlenecks outside ACK, plan for peak plus one failure mode, and evaluate costs/trade-offs.

### Part A — Baseline and Benchmark

1. Document the ACK lab environment, Pod/node specs, region/AZs, ALB, RDS, and cache using PII-free test data.
2. Define lab SLOs: 5xx < 1%, p95 < 400 ms; specify endpoints and request mix.
3. Drive load at 300, 600, 900, and 1,200 RPS via an approved generator within authorized lab ceilings.
4. At each step record: served RPS, p95/5xx, CPU/RAM/GC, connections, DB queries, queue age.
5. Identify per-Pod throughput right **before SLO breach** plus safety margin.

### Part B — Autoscaling Test

1. Configure HPA with reasonable `minReplicas` and `maxReplicas` in the lab; verify the Metrics API.
2. Reset to approved baseline replicas and run a bounded spike test; log spike start, HPA desired update, Pod Ready, node Ready, and served requests.
3. Inspect Pending Pods, node scaling events, ACR pull latency, readiness lag, and actual `T_scale_ready`.
4. Quantify demand **exceeding safe capacity before scaling finishes**, and determine whether extra warm Pods, queues, or rate limits are needed.
5. Repeat with scheduled pre-scaling before the identical spike profile to compare errors, latency, and cost.

### Part C — Dependency Tier Checks

- Calculate potential DB connections if HPA scales from 10 to 30 Pods at pool size 20 vs. 8.
- Measure connection ceilings and p95 queries against test RDS (never saturate production).
- Observe cache hit/miss behavior under load; test cache warming or TTL jitter in the lab.
- Measure backlog growth and job latency in a quota-bounded test queue.
- Test a load-shedding or rate-limiting rule and inspect HTTP status/UX behavior.

### Part D — Failure Scenario

Model losing one AZ and count surviving Pods from actual placement. Without a safely isolatable multi-AZ lab cluster, conduct a **tabletop simulation** instead of breaking real nodes/AZs. Identify remaining single-AZ dependencies, ACK node replacement latency, max surviving throughput, and degradation triggers.

### Part E — Results Report

```text
SERVICE_NAME:                 CLOUD_PROVIDERS_ALIBABA
Lesson:                       Capacity headroom and traffic spikes
Region/AZ / cluster:          <ACK/ECS, zones>
Workload / request mix:       <order-api endpoints>
SLO:                          <5xx, p95, queue age>
Normal RPS / peak RPS:        <... / ...>
Measured safe RPS per pod:    <...>
Warm pods / nodes:            <...>
Target peak pods/nodes:       <...>
Failure reserve:              <AZ loss or node loss>
Headroom in RPS and %:        <...; state denominator>
HPA min/max/metrics:          <...>
Time spike -> first new Ready:<... seconds>
Time spike -> full capacity:  <... seconds>
Pod/node Pending reasons:     <...>
RDS/Redis/queue bottlenecks:  <...>
ALB/network/quota checks:     <...>
Mitigation & backpressure:    <...>
Cost baseline / prewarm:      <estimate and billing mode>
Acceptance / residual risk:   <PASS/PARTIAL/FAIL, rationale>
Owner / review / next drill:  <...>
```

### Acceptance Criteria

- SLOs and per-Pod throughput are **measured**, never guessed from CPU or instance specs.
- Formulas and measurements cover headroom, peak replicas, and end-to-end scale-out time.
- HPA and node scaling are distinguished, with quotas, IPs, and Pending Pods verified.
- RDS/cache/queue tests identify **system-wide** bottlenecks beyond the app tier.
- Pre-scaling plans address spikes arriving faster than autoscalers.
- AZ/node failure targets are met—or gaps clearly documented if unachievable under current design.
- Safe load-shedding plans, cost estimates, and residual limits are documented.

## 17. Common Pitfalls

1. **Treating 50% CPU as 2× remaining throughput:** the bottleneck may sit in DB locks or I/O.
2. **Measuring Pod throughput while violating p95/SLO:** inflates safe capacity estimates.
3. **Setting `minReplicas` too low:** new Pods aren't Ready before spikes overwhelm existing ones.
4. **Assuming HPA always launches Pods:** nodes, IPs, quotas, or zone stock can block scheduling.
5. **Setting `maxReplicas` above RDS limits:** saturates DB pools/IOPS and spikes errors.
6. **Sizing off total node RAM instead of `allocatable`:** ignores kubelet, OS, and system daemon overhead.
7. **Relying on one AZ or one ECS instance type:** stockouts or zone faults block scaling.
8. **Letting multiple autoscalers fight over `replicas`:** causes oscillation and audit confusion.
9. **Monitoring only created instance counts:** ignores app readiness and healthy targets.
10. **Running only gentle ramp tests:** masks capacity gaps during the first 3 minutes of sudden bursts.
11. **Using unbounded queues:** runaway backlogs push completion times past SLOs.
12. **Retrying immediately on errors:** fuels retry storms and prolongs outages.
13. **Skipping HA/failure reserves:** handles peak while all AZs are up, collapses if one AZ drops.
14. **Scaling in prematurely right as traffic dips:** drops capacity while queues and long requests still drain.
15. **Forgetting to clean up pre-warmed capacity:** wastes spend on idle nodes/Pods post-event.
16. **Conflating raw RPS with business transactions:** retries inflate attempt counts while actual orders stall.

## 18. Self-Check Questions

1. How does capacity measured at 100% CPU differ from capacity measured at a 400 ms p95 SLO?
2. With 780 RPS safe capacity and 600 RPS demand, what is headroom as a fraction of capacity vs. demand?
3. At 78 safe RPS per Pod, how many Ready Pods are needed for a 1,500 RPS peak ignoring failure reserve?
4. With 30 Pods spread evenly across 3 AZs, how many survive losing one AZ, and what capacity remains in the example?
5. Why can HPA raise `desiredReplicas` while Pods stay `Pending`? Which layers must be checked?
6. Is HPA's 65% CPU target measured against `resources.requests.cpu` or `limits.cpu`?
7. If a spike hits in 20 seconds while `T_scale_ready` takes 4 minutes, what absorbs the initial window?
8. Why can scaling from 10 to 30 Pods exhaust RDS connections?
9. Does scheduled pre-scaling replace reactive HPA? How do you protect against early arrivals or extended sales?
10. Why does counting Pods across 3 AZs fail to prove survival on single-AZ loss by itself?
11. What limits can ALB, NAT, OSS, caches, queues, and payment APIs hit as RPS rises?
12. A queue has 18,000 free slots with arrivals exceeding processing by 300 tasks/s. How long until full?
13. When HTTP 5xx and p95 spike while CPU stays low, where should you look for bottlenecks?
14. What role do 429/503 load shedding and circuit breakers play when autoscaling lags?
15. How do you balance standing warm-capacity spend against expected SLO-violation losses?

## 19. References

The technical docs below help verify current behavior by cluster version, region, edition, and billing mode. RPS, CPU targets, Pod counts, and SLOs in this lesson are **hypothetical teaching values**, not Alibaba Cloud commitments.

- [Alibaba Cloud ACK — Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/): workload scaling and node scaling.
- [Alibaba Cloud ACK — Using HPA](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling): metrics, thresholds, and HPA management.
- [Alibaba Cloud ACK — Overview of node scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/): node auto scaling vs. node instant scaling and scopes.
- [Alibaba Cloud ACK — Node scaling FAQs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling): Pending Pods, allocatable resources, instance types, quotas.
- [Alibaba Cloud Auto Scaling — Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview): ECS scale-out/scale-in flows and statuses.
- [Alibaba Cloud Auto Scaling — Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period): scope of cooldowns for event-triggered scaling.
- [Alibaba Cloud Auto Scaling — Create ECS scaling groups](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): min/max, VPC/vSwitches, multi-AZ, and scaling configs.
- [Alibaba Cloud ALB — Auto Scaling backend servers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): integrating ALB with ECS Auto Scaling.
- [Alibaba Cloud RDS — Usage limits](https://www.alibabacloud.com/help/en/rds/product-overview/limits-1): CPU, memory, IOPS, storage, and connection caps.
- [Alibaba Cloud RDS — Scaling options](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance): specification changes and engine autoscaling terms.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): scaling algorithm and behaviors.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, scheduling, and allocatable capacity.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/), [ARMS](https://www.alibabacloud.com/help/en/arms/), and [SLS](https://www.alibabacloud.com/help/en/sls/): metrics/alerts, application traces, and logs.

**Key takeaway:** capacity headroom is more than spare CPU percentage. Spike-resilient design on Alibaba Cloud starts with **SLO-measured throughput**, calculates **warm capacity and scale-out latency**, checks **ACK/ECS/ALB/RDS/network/quota** bounds, distributes **AZ failure reserves**, pre-scales known events, and applies **backpressure/load shedding** when demand exceeds safe bounds. Only consider a plan verified once load tests and failure drills prove business correctness at acceptable cost.
