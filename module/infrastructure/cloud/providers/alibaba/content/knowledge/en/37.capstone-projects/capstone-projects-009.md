# Defining SLOs and Rehearsing Recovery from an Availability Zone Failure

When an e-commerce application runs on Alibaba Cloud, deploying multiple ECS instances or Kubernetes pods does not automatically guarantee the service survives if an **availability zone (AZ)** becomes isolated. An ALB might span multiple zones while all backends sit in one zone; RDS might use High-availability Edition yet place primary and secondary in the same zone; OSS might use locally redundant storage; or surviving pods might lack capacity to handle full traffic. When an outage hits, "having redundant infrastructure" and "customers can still place orders" are two very different claims.

In the **Capstone Projects** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners apply knowledge of accounts/RAM, VPC, ECS, OSS, databases, ACK, traffic distribution, monitoring, security, change management, and cost control to design, deploy, and **rehearse AZ fault tolerance** for a sample application. The deliverables are not just an HA diagram, but also **measurable SLIs/SLOs, error budgets, runbooks, fault scenarios, verification data, and observed RTO/RPO reports**.

**Scope:** placed inside **a single Alibaba Cloud region with at least two AZs** supporting the chosen services and instance types. Losing one AZ differs from losing an entire region: multi-AZ does not replace cross-region disaster recovery (DR), periodic backups, or data restore drills.

> **Core principle:** identify user journeys to protect → choose SLIs and SLO targets → architect without single-AZ points of failure → rehearse via safely bounded fault injection → measure service loss, data correctness, recovery, and cost → improve and re-rehearse.

## 1. Problem Statement and Deliverables

### 1.1. Business Story

An enterprise operates `shop-platform` in Spring Boot:

- `shop-web`/`order-api` receives HTTP requests through an **Application Load Balancer (ALB)**.
- `order-api` runs on **Container Service for Kubernetes (ACK)**, connecting to **ApsaraDB RDS for MySQL** to read and create orders.
- Product images and test invoices reside in **Object Storage Service (OSS)**.
- A background worker processes order events, running on ACK or a supported event service.
- **CloudMonitor**, **ARMS Application Monitoring**, **Simple Log Service (SLS)**, and—if **Alibaba Cloud Service Mesh (ASM)** is deployed—**SLO** monitoring provide telemetry.
- RAM/STS/KMS and VPC security groups guard access paths; CI/CD or IaC manages rollouts.

The application must keep **checkout and order lookup** working meaningfully when the AZ hosting part of the pods or the RDS primary fails. To measure safely, the project uses **synthetic** transactions and mock payment providers—never connecting real payment processors.

### 1.2. Illustrative Technical Targets

| Target | Hypothetical Capstone Value | How to Measure and Prove |
| --- | --- | --- |
| Availability SLO | 99.9% of valid requests succeed over rolling 30 days | Request success SLI at ingress/transaction layer |
| Latency SLO | 99% of checkout requests finish under 1,200 ms over rolling 30 days | End-to-end histograms/traces; exclude test traffic per policy |
| RTO after single-AZ failure | ≤ 10 minutes from fault trigger to stable user-journey recovery | UTC fault timestamp, synthetic probes, and observation window |
| Transactional data RPO | ≤ 5 minutes per lab business policy; prefer zero lost acked transactions | Reconciliation of order IDs, commit outcomes, recovery points |
| Zero duplicate side effects | 0 duplicate orders / 0 double-processed mock payments | Idempotency keys, unique constraints, event logs |
| Post-failure capacity | Surviving AZs serve at least 100% of **approved lab load** | Load test measuring request rate, latency, error rate, headroom |
| Cost | Stay within sandbox budget; do not leave failed/test resources running | Billing/Expenses and Costs, instance/node metrics |

These numbers are **not SLAs, RTOs, or RPOs guaranteed by Alibaba Cloud**. The team must negotiate targets fitting the product owner and test scale. Specifically, a **5-minute RPO** cannot be **assumed solely from using Multi-zone RDS**: RDS High-availability Edition uses semi-synchronous or asynchronous replication and can degrade to async, so actual data and settings must be verified.

### 1.3. Mandatory Deliverables

1. Architecture diagram, region/AZ inventory, data flows, fault domains, and permission boundaries.
2. Formal SLI/SLO specification: formulas, request classification, data sources, windows, owners, alerts, and error budgets.
3. Reviewed IaC or manifests for ALB, ACK topology spread/node pools, multi-AZ RDS, OSS redundancy, backups, RAM, and observability.
4. Preflight report: spare capacity, app/DB/OSS health, readiness, backups, and recovery procedures.
5. Rehearsal plan: simulated fault, scope, approvals, stop conditions, rollback, and execution schedule.
6. UTC timeline evidence logs: fault start, alert firing, response actions, recovery, request IDs, and metric snapshots.
7. Post-drill report: SLIs, error-budget consumption, observed RTO/RPO, transaction correctness counts, costs, and corrective actions.
8. Reusable runbooks for single-AZ outages and a production-protection checklist.

## 2. From SLA to SLI, SLO, Error Budgets, and RTO/RPO

These terms are often conflated. Define each precisely upfront.

| Term | Practical Definition | Example |
| --- | --- | --- |
| **SLI** (Service Level Indicator) | An observable measurement of service quality. | Ratio of valid checkout requests that succeed. |
| **SLO** (Service Level Objective) | Target for an SLI over a defined window. | Checkout availability ≥ 99.9% over rolling 30 days. |
| **SLA** (Service Level Agreement) | Contractual commitment with agreed remedies/terms. | Service availability commitment; distinct from internal SLOs. |
| **Error budget** | Share/count of requests "allowed to fail" before breaching the SLO. | At 99.9%, budget is 0.1% of eligible requests. |
| **Burn rate** | Speed of budget consumption relative to the sustainable average rate. | A 1% error rate against a 0.1% budget yields burn rate ≈ 10×. |
| **RTO** (Recovery Time Objective) | Maximum acceptable time to **restore service** after an incident. | ≤ 10 minutes for the lab exercise. |
| **RPO** (Recovery Point Objective) | Tolerable data loss measured by **age of the recovery point**. | ≤ 5 minutes in lab; must be measured from data. |
| **MTTD / MTTA / MTTR** | Time to detect, acknowledge, and recover per org definitions. | Alert at 09:02, ack at 09:03, recovered at 09:06. |

**SLOs are statistical targets over a window; RTO/RPO are per-incident recovery targets.** A system can meet its monthly SLO yet breach RTO on a major outage, or meet RTO while burning excessive error budget through repeated brief glitches.

### 2.1. Defining the Availability SLI

For synchronous HTTP APIs, use **eligible requests received at ingress** as the denominator. For example:

\[
\operatorname{AvailabilitySLI} =
\frac{N_{\mathrm{good}}}
     {N_{\mathrm{eligible}}} \times 100\%
\]

Where:
- `N_eligible`: valid requests hitting measured endpoints (e.g., `POST /orders` and `GET /orders/{id}`), excluding test/healthcheck traffic per explicit rules.
- `N_good`: requests yielding a valid business outcome. A fake `200` returned without saving the order is **not** counted as good.
- `5xx`, system-overload `429`, upstream timeouts, and failed checkouts count as **bad**, barring explicitly approved exceptions.
- Client-side `4xx` validation errors typically do **not** indicate system unavailability; however, `403` spikes from bad IAM rollouts or `404`s for existing orders warrant business-correctness investigation.
- Client disconnects, proxy errors, and requests dropped before reaching the app may be missing from app metrics; supplement with ALB/gateway metrics and external synthetic probes.

To avoid misleadingly rosy dashboards, classify every status/code/route into `good`, `bad`, or `excluded` before writing queries. When `N_eligible=0` in a window, report **NO DATA / insufficient samples** rather than claiming 100%.

### 2.2. Defining the Latency SLI

You can define an SLI as "percentage of eligible requests completing within 1,200 ms":

\[
\operatorname{LatencySLI} =
\frac{N_{\mathrm{eligible, success, \le 1200ms}}}
     {N_{\mathrm{eligible}}} \times 100\%
\]

Set SLO `LatencySLI ≥ 99%` over 30 days. Including failures in the denominator means **both failed and slow requests** burn the latency budget. Another option measures latency over successful requests only alongside a separate availability SLO; both carry trade-offs. **Choose one consistently and state it clearly**, never mixing a success-only p99 with an end-to-end good ratio.

Avoid relying on **mean latency** as the sole SLI, since a few multi-second stalls ruin user experience without moving the mean much. Track p50/p95/p99, timeouts, and sampling coverage too.

### 2.3. Error Budget Calculation Example

Suppose over rolling 30 days there are **1,200,000 eligible requests**:

\[
B_{\mathrm{bad}} = 1.200.000 \times (1-0{,}999)=1.200
\]

The system allows at most **1,200 bad requests** in the window to meet a 99.9% availability SLO. If 800 bad requests have already occurred:

\[
B_{\mathrm{remaining}} = 1.200 - 800 = 400
\]

If an AZ incident causes 500 more failed requests, total bad hits 1,300, breaching the monthly SLO even if recovery took only minutes.

**Time conversion:** assuming continuous uniform traffic, 0.1% of 30 days equals **43.2 minutes**. This is merely a *time-based downtime budget* approximation and **must not replace** request-based budgets under variable traffic: 2 minutes of errors during a flash sale can burn more budget than 20 minutes overnight.

### 2.4. Burn Rate and Multi-Window Alerting

For a 99.9% target, the allowed error ratio is `0.001`. If a 5-minute window experiences a 2% error rate, the burn rate is:

\[
\mathrm{BurnRate} = \frac{0{,}02}{0{,}001} = 20
\]

That means error budget is burning at **20× the sustainable average rate** if sustained. Use **long + short alert windows** to avoid paging on brief noise while catching major incidents quickly.

Illustrative example (not an ASM default):

| Tier | Minimum Condition | Action |
| --- | --- | --- |
| Page on-call | Burn rate > 14× over both 1 hour **and** 5 minutes with sufficient requests. | Severity escalation per impact; inspect ALB/ACK/RDS immediately. |
| Priority ticket | Burn rate > 6× over both 6 hours **and** 30 minutes. | Investigate sustained error increase; prepare remediation. |
| Latency alert | Latency SLI degrading, p99 spiking, synthetic checkout failing. | Check dependencies and capacity in surviving AZ. |
| No data | Metrics vanish while synthetic probes or ALB show traffic. | Restore telemetry; never assume the system is healthy. |

Tune thresholds to traffic, error budgets, and SLI definitions. If ASM is deployed, you can use **Alibaba Cloud Service Mesh** SLOs; otherwise implement with **ARMS, CloudMonitor, SLS**, or app metrics. Never configure an ASM SLO page when the cluster **does not run ASM** and claim full monitoring coverage.

### 2.5. AZ Testing and RTO/RPO

Conventions before measuring:

- `T_fault`: timestamp when fault injection actually impacts the target component.
- `T_detect`: timestamp when monitoring alerts detect the issue.
- `T_ack`: timestamp when on-call acknowledges.
- `T_service_recovered`: timestamp when the **real user journey** stays healthy across a defined observation window (e.g., three consecutive 60-second windows or 5 minutes per policy).
- `T_restore_point`: latest verified recoverable data timestamp.

\[
\mathrm{MeasuredRTO} =
T_{\mathrm{service\_recovered}} - T_{\mathrm{fault}}
\]

\[
\mathrm{MeasuredRPO} =
T_{\mathrm{incident}} - T_{\mathrm{restore\_point}}
\]

For primary/secondary failover **without backup restores**, verify **the integrity of every transaction acknowledged before and during the fault**, never assuming `RPO=0` just because RDS shows `Running` after failover. If committed data or recovery points cannot be verified, report RPO as **unverified** rather than writing `0`.

## 3. Multi-AZ Reference Architecture on Alibaba Cloud

~~~mermaid
flowchart TD
  C[Client / synthetic probe] --> D[DNS / ALB domain]
  D --> A[Multi-zone ALB]
  subgraph V["One Region / VPC"]
    subgraph AZA["Availability Zone A"]
      A1[ACK node pool A]
      P1[order-api replicas A]
      A1 --> P1
      R1[(RDS primary or secondary)]
    end
    subgraph AZB["Availability Zone B"]
      B1[ACK node pool B]
      P2[order-api replicas B]
      B1 --> P2
      R2[(RDS secondary or primary)]
    end
    subgraph SHARED["Regional managed services"]
      O[(OSS ZRS where supported)]
      T[CloudMonitor / ARMS / SLS]
    end
  end
  A --> P1
  A --> P2
  P1 --> R1
  P2 --> R1
  R1 <-. replication / failover .-> R2
  P1 --> O
  P2 --> O
  T -. health, SLI, events .-> A
  T -. logs / tracing .-> P1
  T -. logs / tracing .-> P2
~~~

The diagram illustrates **placement flexibility**, not that the RDS primary must stay in AZ A forever. Applications **connect via the supported RDS endpoint**, never a hardcoded primary IP. During switchovers, the endpoint can stay unchanged while existing TCP connections break, requiring the app to **reconnect safely**.

### 3.1. Single-Point-of-Failure Avoidance Matrix

| Component | Multi-AZ Requirement | Measurable Verification |
| --- | --- | --- |
| **Region/VPC** | At least two independent AZs with vSwitches/CIDRs/available IPs; routes/SGs cover all vSwitches. | Region/AZ inventory, available vSwitch IPs, VPC routes. |
| **ALB** | Deployed in **at least two AZs** in a supported region; healthy backends across multiple AZs. | ALB zone config, server groups, health checks, access logs. |
| **ACK/ECS** | Node pools span multiple AZs; placement/scheduling spreads pods. | Node `topology.kubernetes.io/zone` labels, pod placement. |
| **Kubernetes workload** | ≥ 2 replicas, sufficient surviving-zone capacity, valid readiness/liveness/startup probes. | Ready Pods, EndpointSlices, topology spread, PDBs. |
| **RDS MySQL** | High-availability/Cluster Edition **multi-zone deployment** with primary/secondary in different AZs. | RDS edition, topology, switchover logs, DB health. |
| **OSS** | Bucket uses **ZRS** in supported regions/storage classes for AZ fault protection; LRS is insufficient. | OSS redundancy type, upload/read/checksum checks. |
| **State/session** | Session/idempotency state never lives solely inside one pod or single-AZ local disk. | Restart pods and verify user session/data consistency. |
| **Observability** | Metrics/logs survive from healthy zone; external synthetic probes run outside cluster. | SLI sources, no-data alerts, log retention/permissions. |
| **Backup/DR** | Data, keys, and roles can be restored after incidents; separate plan for **region loss**. | Backup status, restore drills, IAM/KMS and DR tests. |

### 3.2. Limits to Know Before Promising HA

**ALB:** multi-zone deployment handles one zone failing, yet cannot conjure healthy backends in the other zone. ALB may shift routing paths and backend health checks, while long-lived clients or DNS caches can still see brief disruptions. Never write "multi-AZ ALB means HTTP never fails."

**ACK:** having 6 pods does not prove spread. The scheduler can pack all six onto two nodes in one AZ without constraints, capacity, and proper labels. PDBs govern **voluntary evictions** (like drains), not sudden hardware loss when an AZ actually goes dark.

**RDS:** Basic Edition lacks standby failover. RDS High-availability Edition provides primary/secondary, yet can still be deployed **single-zone**. Multi-zone separates primary and secondary across two AZs, yet switchovers interrupt connections and async replication means you cannot guarantee RPO 0 for every commit.

**OSS:** **ZRS** protects data across multiple AZs within a region where supported, not across entire regions; backups, versioning, and cross-region strategies are still needed for broader risks. OSS ZRS costs more than LRS depending on product/storage class.

**SLS and telemetry:** logging/metrics also have regional storage semantics and limits. Do not assume logs stay available after an AZ failure if Logstores/ingestion lack redundancy; maintain independent synthetic checks and compliant audit retention.

## 4. Application Design: When One AZ Fails, the Surviving AZ Must Serve

### 4.1. Distributing Node Pools and Pods on ACK

Before running workloads:

1. Pick a region with at least two AZs supporting your required **ECS instance types** and vSwitches.
2. Verify vSwitches in each AZ, IP subnets, NAT/SG/routes, and RDS/OSS connectivity—do not just tick zones in the UI without checking network paths.
3. Configure ACK node pools spanning multiple vSwitches/AZs with **Distribution Balancing** where fitting, or separate per-AZ node pools for clear capacity/drill control.
4. Ensure each AZ has enough nodes, resource requests/limits, and scale-out headroom. Never infer serving capacity from `kubectl get nodes` without checking CPU, memory, Disk I/O, and app throughput.
5. Apply Kubernetes `topologySpreadConstraints` and/or preferred pod anti-affinity to avoid single-AZ clustering; verify actual pod placement, not just YAML.
6. Configure readiness/startup probes so traffic hits backends only once ready to serve within SLO.
7. For **stateful** workloads, evaluate storage classes, PVC access modes, and zone affinity. Never treat `hostPath` or single-AZ local disks as sole transactional storage.

Deployment example for a **stateless application** targeting 6 replicas across two AZs. Adapt images, resources, namespaces, hosts, probes, and labels to your lab infrastructure:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop-lab
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: order-api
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
          image: registry.example.invalid/shop/order-api:v1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "lab"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1024Mi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: shop-lab
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: order-api
~~~

**Key design notes:**

- `whenUnsatisfiable: ScheduleAnyway` is **soft spreading**: it prefers balanced placement while still letting the scheduler place pods into the surviving zone if one zone fails. It **does not guarantee** an initial 3–3 split if one AZ lacks capacity. Measure **actual placement and fix headroom gaps**; if strict spreading is required, weigh `DoNotSchedule` alongside failover plans so pods don't get stuck Pending when an AZ vanishes.
- `minAvailable: 3` protects against excessive **voluntary evictions** without making an AZ indestructible. PDBs do not stop **involuntary disruptions** like node crashes or power loss. Test PDB values against replica counts, rolling updates, and zone loss.
- Readiness removes unready pods from routing; liveness should avoid tight coupling to external RDS so a database failover does not restart every pod simultaneously.
- `maxUnavailable: 1` governs rolling rollouts, **not** how many pods vanish during an AZ outage. Topology and capacity determine outage impact.
- `registry.example.invalid` is an **unreachable placeholder**. Substitute a scanned/signed lab image before applying; this sample embeds no secrets.
- Enable the corresponding Spring Boot Actuator health endpoints; adjust paths per Spring Boot version and verify accurate 200/503 responses.

**With Kubernetes Service + ALB Ingress:** configure according to your ACK ALB Ingress Controller so backend server groups track multi-AZ pod/node health. Having two AZs enabled on the ALB alone does not prove endpoints are spread across both AZs.

### 4.2. Capacity Budget Table When Losing a Zone

Suppose lab peak traffic is **120 requests/s**, and each healthy pod is benchmarked at **25 req/s** within SLO when RDS is healthy:

| Scenario | Ready Pods | Rough Capacity | Conclusion |
| --- | ---: | ---: | --- |
| Two AZs, 3 pods/AZ | 6 | 6 × 25 = 150 req/s | Comfortable 30 req/s headroom. |
| Lose AZ A, 3 pods left in AZ B | 3 | 3 × 25 = 75 req/s | **Insufficient** for 120 req/s before scaling. |
| Lose AZ A, AZ B pre-warmed with 5 Ready pods | 5 | 5 × 25 = 125 req/s | Barely enough in theory; very tight headroom—measure p99/DB. |
| Lose AZ A, 3 pods scale via HPA/node autoscaler to 6 | 6 after warm-up | 150 req/s post-scale | RTO depends on detection, scheduling, node boot, image pull, and readiness. |

All numbers are **hypothetical**; `25 req/s` per pod holds only for that tested request shape, concurrency, and SLO, not universally for Spring Boot. RDS itself might bottleneck below 120 req/s even with enough ACK pods.

**Architectural decision:** if the business requires **zero capacity interruption on AZ loss**, pre-provision **warm capacity in surviving zones** (N+1 model) or agree on acceptable load shedding. If a 5–10 minute RTO is acceptable, autoscaling can replenish capacity provided metrics, alerts, and readiness gating are verified.

### 4.3. Multi-Zone RDS MySQL and Data Correctness

Select RDS for MySQL **High-availability Edition** (primary + secondary) or **Cluster Edition** with **multi-zone deployment**, verifying primary and secondary sit in separate AZs. If using Basic Edition or **single-zone** HA, never claim AZ fault tolerance.

Verify:

- The database endpoint used by the app; **never hardcode a primary host IP**.
- Actual replication mode (`semi-sync` vs. `async`), DB version, and failover behavior.
- Connection pool (HikariCP), socket/read timeouts, transaction timeouts, max connections, and retry logic.
- Backup/PITR health, RDS switchover logs, and CloudMonitor DB metrics.
- New nodes/app replicas open new DB pools; total connections can spike during scale-out.

**During RDS switchover**, open connections break; apps must reconnect and handle indeterminate transactions cleanly. **Never retry writes solely on socket timeout**—the commit may have succeeded. For `POST /orders`, persist idempotency keys, expose queryable status, and reconcile before creating a second order.

**RPO is not automatically 0.** RDS High-availability docs note semi-synchronous replication can fall back to asynchronous mode during standby/network anomalies; under async replication, losing the primary can lose recent commits. Reconcile all order IDs acknowledged as successful across the fault window.

### 4.4. OSS ZRS, Caching, and State Storage

Before rehearsal day:

- Confirm the bucket uses **ZRS** in a supported region/storage class; an LRS bucket can become inaccessible if its AZ fails. Never assume OSS buckets have multi-zone redundancy by default.
- Test SDK uploads/reads from pods in both AZs, verifying sizes, checksums, RAM permissions, and bucket policies.
- Use proper object keys, versions, and ETags; for multipart uploads, **ETag is not always MD5 or SHA-256**.
- If the app uses Redis for sessions/caches, provision an HA edition or design safe reconnects/cache rebuilds; a single-pod single-AZ Redis is a SPOF even with six app replicas.
- Never store idempotency stores, queue offsets, payment states, or tokens solely in pod memory.
- Keep lab data synthetic; never enable `public-read` or turn off encryption just to "make tests pass."

### 4.5. ALB, DNS, and Health Checks

- Verify the ALB actually spans at least two AZs, each with a vSwitch containing enough IPs and healthy backends in the surviving zone.
- Configure health checks with appropriate paths/liveness; unhealthy thresholds and intervals drive part of failover delay.
- Record **ALB status codes**, healthy backend counts, latencies, 5xx/502/503/504, and timeouts; ALB 502/503 errors may not appear in app logs.
- Client DNS CNAMEs to ALB still experience DNS caching and connection reuse; never promise instantaneous DNS cutover.
- Monitor both **app readiness** and **ALB health**; a Ready pod blocked by wrong SG/port rules still fails user traffic.
- During a real AZ outage, ALB's multi-AZ data plane handles routing; **draining one lab node does not exercise full ALB zone-level failover**.

## 5. Setting Up SLI Telemetry and Alerting

### 5.1. Data Sources and Access Permissions

| Source | Required Metrics / Records | Pre-Drill Work |
| --- | --- | --- |
| **ALB** | Inbound requests, 5xx/4xx, response latency, target group health, zone signals if available. | Enable access logs/monitoring; verify IAM/retention and metric delay. |
| **ACK / Kubernetes** | Node `Ready`, pod `Ready`, restarts, `Pending`, zone placement, events, EndpointSlices. | Configure metrics; verify node labels and read-only on-call access. |
| **ARMS** | Latency/errors, throughput, traces to RDS/OSS, dependency timings. | Ensure sufficient instrumentation and trace sampling for root cause. |
| **CloudMonitor** | RDS status, switchovers, CPU/connections, ALB/ECS/ACK metrics, service events. | Test alert routing and retention; verify backup dashboard source. |
| **SLS** | App logs, ALB logs, health probes, correlation IDs, event trails. | Index search fields, mask PII/secrets, add no-data alerts. |
| **ASM SLO** (if used) | Availability/latency SLIs, error budgets/burn rates, SLO windows. | Use only when the cluster actually runs ASM and its telemetry. |
| **Synthetic probes** | External HTTP probing safe read and checkout paths. | Target real endpoint, set intervals/timeouts, run from independent observer. |
| **Business database** | Order IDs, idempotency keys, outcome records, mock totals/checksums. | Prepare approved read-only audit queries. |

**Never rely solely on ARMS traces** for SLI counts because traces may be sampled. Availability SLIs need **comprehensive request counters** at ingress or server level with missing-data detection. If SLS ingestion stops during an AZ outage, zero logged errors does not mean zero actual errors.

### 5.2. Sample Metric Schema and PromQL

A team can instrument Spring Boot/ingress to expose a **custom counter** (not a built-in Alibaba Cloud metric):

~~~text
shop_checkout_requests_total{
  env="lab",
  region="ap-southeast-1",
  route="/orders",
  result="good|bad|excluded"
}
~~~

Here `good|bad|excluded` illustrates **allowed label values**, not a literal label containing `|`. Count each request once under exactly one outcome. Sample PromQL query:

~~~promql
sum(rate(shop_checkout_requests_total{env="lab",result="good"}[5m]))
/
clamp_min(
  sum(rate(shop_checkout_requests_total{env="lab",result=~"good|bad"}[5m])),
  1e-9
)
~~~

This query **illustrates division only**. In production, handle zero denominators explicitly: SLO tools should report **NO DATA**, never silently output 0% or 100%. At low traffic, 5-minute windows are noisy; combine longer windows, minimum sample counts, and synthetic traffic.

If tracking fast requests with a separate counter like `shop_checkout_under_1200ms_total`, ensure its sample space and labels match the denominator counter exactly. Never divide an app-layer percentile against an unaligned `ALB request count`.

### 5.3. Illustrative SLO Policy

~~~yaml
# Internal SLO CONTRACT example, NOT a directly applyable API format.
service: shop-platform
owner: shop-sre
environment: lab
region: ap-southeast-1
objectives:
  availability:
    eligible: "checkout, order-read; exclude synthetic only in business SLO"
    good: "valid business result without system timeout/429/5xx"
    target: 0.999
    rolling_window_days: 30
  latency:
    definition: "eligible requests completed successfully within 1200ms"
    target: 0.99
    rolling_window_days: 30
recovery:
  failure_scope: "one availability zone"
  rto_minutes: 10
  rpo_minutes: 5
alerts:
  multi_window_burn_rate: true
  synthetic_external_probe: true
  missing_metric_signal: true
  oncall: shop-sre-oncall
approval: "lab-owner-and-data-owner"
~~~

When using ASM SLOs, map conditions to SLI types **actually supported by ASM**, such as 429/5xx availability and latency thresholds. Business-correctness assertions (e.g., "order persisted properly") still require external metrics/checks.

### 5.4. Alerting Policy for Drills

**Paging signals:** sustained synthetic checkout failures, rising error-budget burn rate, ALB 5xx spikes, RDS switchover with connection drops, ACK node/pod loss in a zone, or insufficient Healthy backends. **Ticketing signals:** uneven zone placement, depleted node-pool spare capacity, unexpected replication mode, growing backlogs, or missing recent backups.

Every alert needs:
- `service`, `env`, `region`, `affected_zone` (when known), `severity`, `owner`, `runbook_url`;
- evaluation window, minimum samples, SLO impact, and routing to primary/secondary on-call;
- explicit **resolved** criteria and **no-data** handling;
- scoped, TTL-bounded silences for **lab drills**—never mute production alerts during exercises.

**Alerts do not replace verification:** an alert firing proves only the notification pipe works, not that ALB/RDS failover or business correctness works.

## 6. Preflight: Mandatory Safety Gates Before Drilling

Before injecting faults in the lab, prepare and archive **evidence**:

1. **Scope approval:** account/region/ACK namespace/node pool/RDS instance IDs, drill window, owner, budget, and business/data owners. Production and shared staging remain **out of scope** unless governed by a separate process.
2. **Isolation check:** use a **dedicated lab node pool or cluster** not shared with other services; fault injection must never impact real users.
3. **Data protection:** back up RDS/OSS and verify restores or safe read-only queries; use synthetic order IDs. Keep pipeline/IaC/RAM recovery steps ready.
4. **Capacity headroom:** surviving AZs must hold enough vCPU, memory, IPs, ECS quotas, and RDS connections; pre-warm if RTO cannot wait for node provisioning.
5. **Routing:** multi-AZ ALB healthy, VPC/vSwitch/SGs and DNS verified, Spring Boot readiness functioning.
6. **SLO/observability:** baseline SLI meets target in the lab window, synthetic probes running, SLS/ARMS/CloudMonitor current, alerts reaching channels.
7. **Runbooks and permissions:** only operators with proper RAM/K8s RBAC execute steps; record Change ID, rollback steps, and support contacts.
8. **Stop conditions:** abort immediately if production traffic or shared resources are touched, backups fail, RDS data diverges, telemetry vanishes, or spend/429s exceed budgets.
9. **T0 and clocks:** standardize all logs to UTC (or include timezone) with a common clock source; avoid comparing unsynchronized laptop clocks.
10. **Cleanup:** designate who runs `uncordon`, restores replicas/quotas/alerts, removes lab resources, and verifies post-drill billing.

**If any gate is NO-GO, do not inject faults.** Run logic simulations or tabletop reviews instead of risking data loss or shared environments.

## 7. Fault-Injection Scenario: Losing Workload Capacity in One AZ

**Objective:** prove that when all **lab workload nodes in AZ A** stop accepting pods, the service continues operating in AZ B, errors are detected, and serving capacity recovers within RTO.

**Test limitation warning:** running `cordon`/`drain` on AZ A nodes is a **workload/node-level simulation**, **not an actual availability zone outage**. It does **not** test full-AZ power loss, zone-level DNS/ALB forwarding failures, ECS control-plane loss, RDS primary failover, VPC cross-zone routing failures, or OSS ZRS internals. Test those components in **separate** scenarios and document exact test coverage honestly.

### 7.1. P0 — Baseline Verification

**Read-only** commands using the approved lab context and namespace:

~~~bash
# Run only with lab kubeconfig/context; verify context first.
kubectl config current-context

# Show node placement by availability zone.
kubectl get nodes -L topology.kubernetes.io/zone

# Pods, Ready counts, and node placement in the lab namespace.
kubectl -n shop-lab get pods -l app=order-api -o wide
kubectl -n shop-lab get deploy order-api
kubectl -n shop-lab get pdb order-api-pdb
kubectl -n shop-lab get endpointslices \
  -l kubernetes.io/service-name=order-api

# Inspect deployment status and events.
kubectl -n shop-lab describe deploy order-api
kubectl -n shop-lab get events --sort-by=.lastTimestamp
~~~

**Pre-fault goals:** six Ready pods spread across target AZs; traffic balanced; ALB backends healthy; RDS endpoint, backups, OSS reads/writes, and SLI metrics active; lab stress test confirming surviving-zone capacity.

Beyond pod state, measure **logical requests** and business orders: create 100 test order IDs with idempotency keys, record `expected_ids` and timestamps, and run low-rate synthetic `POST /orders` and `GET /orders/{id}` probes. Never generate real financial transactions.

### 7.2. P1 — Simulating Loss of One AZ in the Lab

**Execute only with written approval** after confirming exact node names belonging to the **dedicated lab node pool**. Example targeting a single dedicated placeholder node `NODE_LAB_A_1`:

~~~bash
# STATE-CHANGING OPERATION: apply only to APPROVED LAB nodes.
# Example command; substitute exact node name and inspect all running pods first.
kubectl cordon NODE_LAB_A_1
kubectl drain NODE_LAB_A_1 --ignore-daemonsets --timeout=180s
~~~

**Never blindly add** `--force`, `--delete-emptydir-data`, or wildcard node names just to "force a drain." If PDBs, local storage, or other workloads block the drain, **stop**, record evidence, and review the design rather than bypassing guardrails. Never run against shared nodes or production namespaces.

If AZ A has **multiple dedicated nodes** hosting lab workloads, drain them **explicitly one by one from an approved list**, watching live metrics and PDBs between steps. Never loop automatically over every node matching an AZ A label without verifying ownership.

Real outages occur too abruptly for PDBs to intervene. Because `drain` is a controlled voluntary eviction, measured downtime **is not an upper bound** on abrupt AZ loss. Chaos tools simulating sudden node loss or network partitions may be run in a **dedicated sandbox** under separate blast-radius controls, quotas, and approvals; this lesson omits destructive wide-area network commands.

### 7.3. P2 — Observing Degradation

Once P1 starts:

1. Record `T_fault`, exact `kubectl` timestamps, change ID, and affected nodes.
2. Watch Kubernetes events: pods terminating/evicted, `Pending`, replacement pods scheduling onto AZ B or another pool, and transitions to `Ready`.
3. Watch ALB healthy backend counts, 502/503/504 codes, and traffic distribution (where metrics exist), cross-checked with external synthetic probes.
4. Monitor ARMS traces, request success/latency, RDS connections, CPU, DB locks/slow SQL, and OSS errors—never watch Pod `Ready` status alone.
5. If HPA/node autoscaler adds pods in AZ B, measure **node provisioning → image pull → pod startup → readiness** against RTO.
6. Count failed/timed-out/429 requests and compute error budget burned during the fault.
7. Continuously verify order IDs and idempotency keys to catch transactions that committed despite lost HTTP responses.
8. If metrics drop out, rely on backup synthetic/ALB logs and mark **observability degraded** rather than reporting 0% errors.

**Immediate abort criteria:** impact leaks into production/shared infra; app duplicates or drops data; RDS CPU/connections hit guardrails; total synthetic checkout failure crosses abort limits; runaway spend/quota exhaustion; or on-call loses observability.

### 7.4. P3 — Recovery and Reverting the Fault

Once AZ B serves user journeys reliably or if aborting:

~~~bash
# Revert LAB node state only after verifying cluster health.
kubectl uncordon NODE_LAB_A_1

# Verify controller recovery and placement after uncordon.
kubectl -n shop-lab rollout status deployment/order-api --timeout=300s
kubectl -n shop-lab get pods -l app=order-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone
~~~

**`uncordon` does not automatically rebalance pods 3–3.** The scheduler does not evict healthy Ready pods in AZ B back to AZ A simply because an old node became schedulable. Rebalancing requires a controlled rollout/drain respecting PDBs, capacity, and approvals—**never bulk-delete pods manually**.

Post-fault verification:

- Confirm HTTP synthetic success, ALB health, and RDS/OSS health across the defined stabilization window.
- Reconcile transactions acknowledged during the window and resolve any unknown-outcome requests.
- Confirm namespaces/node pools retain no stray taints, cordons, or stuck jobs, and any drill alert silences have expired.
- Record `T_service_recovered`, compute RTO, and compare against the 10-minute objective.
- Confirm traffic during recovery is representative; low error rates caused by clients giving up do not prove peak resilience.

## 8. RDS Switchover Scenario: Testing the Data Path Separately

**Do not run simultaneously** with your first pod eviction drill. Once baseline behavior is stable, rehearse a **manual primary/secondary switchover** on a **lab RDS MySQL** instance running a supported High-availability/Cluster Edition. Only a DBA or authorized operator executes this via the official console/API—never kill the primary host manually or inject raw network faults against a managed database.

### 8.1. Pre-Switchover

1. Confirm RDS is **multi-zone** with primary and standby/secondary in separate AZs, verifying engine, version, billing, and instance ID.
2. Confirm backups/PITR are active and the database holds zero real valuable data.
3. Seed 100 synthetic orders/transaction IDs and prepare post-failover count, keyset, and checksum queries.
4. Confirm the app connects via the **RDS endpoint** (never a primary IP), with Hikari timeouts, retry budgets, reconnect handling, and idempotency keys on writes.
5. Open RDS Service Availability, switchover logs, CloudMonitor, Hikari metrics, and ARMS traces.
6. Set `T_fault` to when the switchover event actually begins; scheduled time is only a reference.

### 8.2. During Switchover

- DBA triggers **Primary/Secondary Switchover** as supported by Alibaba Cloud for that instance type, logging the timestamp and request ID.
- The app may experience connection resets or SQL timeouts during cutover.
- Monitor failed checkouts, reconnection recovery, RDS status, and switchover logs.
- Never "fix" errors by disabling TLS, increasing connection pools 10×, or replaying potentially committed `INSERT`s blindly.
- If failover affects multiple services unexpectedly, follow the incident commander's runbook rather than pushing the drill forward for metrics.

### 8.3. Completion and Evidence Limits

RDS docs note the endpoint stays the same after switchover while existing connections **are closed**, so verify the app reconnects cleanly and retries safely. **A short documented switchover window does not guarantee the entire user journey interrupts for only those few seconds**; connection pools, DNS caches, ORMs, in-flight transactions, and clients can lengthen recovery.

Reconcile every **acknowledged order ID**, synthetic totals, foreign-key integrity, and query outputs. If replication was async or degraded, never claim `RPO=0` based solely on switchover status.

**Manual switchover** tests the DB primary/secondary path, not **simultaneous full-AZ loss** across ALB, VPC, ACK pods, and RDS. Document clearly what was covered, what remained untested, and why.

## 9. OSS and Supporting Dependency Scenarios

### 9.1. Verifying OSS ZRS Without Breaking a Real AZ

In the lab:

1. Verify the OSS bucket **Redundancy Type = ZRS** (or equivalent metadata published for your region/storage class).
2. Use two pods in different AZs to upload and read the same test file, verifying app-computed checksums and access policies.
3. Simulate one pod/AZ workload stopping, then confirm reads/writes from the surviving AZ succeed.
4. Simulate OSS client timeouts/5xx using a **controlled mock/stub** and observe retries, backoff, and idempotency.
5. Never attempt to break an OSS AZ directly: OSS is a managed service, and node drains cannot "turn off an OSS zone."

**What this proves:** proper redundancy configuration and live data paths from the surviving AZ; it **does not prove** internal OSS failover executed. Provider-level AZ redundancy is evaluated via service design and official docs, never by misrepresenting a node test as proof of storage infrastructure fault tolerance.

### 9.2. Sessions, Queues, and Consumer Ownership

If `order-api` stores session/idempotency state solely in pod memory, an AZ A outage logs users out or loses idempotency tracking. Use external HA session state where needed or stateless JWTs with proper revocation/security, never copying JWT secrets carelessly.

For message queues:

- Distinguish producer published, broker accepted, consumer processed, and side effect committed.
- Surviving-AZ consumers may receive redeliveries if an ACK drops before completing; rely on event IDs, idempotency keys, and durable deduplication.
- Enforce backpressure, retry budgets/DLQs, and business TTLs; never purge backlogs just to make dashboards look clean.
- An external broker, Redis, or MySQL sitting in a single AZ remains a SPOF even if the app runs on multi-AZ ACK. Verify HA topology for every external dependency individually.
- If using managed ApsaraMQ/RocketMQ or Redis, inspect exact edition/topology, zone distribution, and failover semantics in your account/region rather than assuming every edition is multi-AZ HA.

### 9.3. Network Fault-Injection Considerations

Another technique injects **network latency, packet loss, or dependency blocks** inside a lab namespace or node pool. Use only tooling strictly scoped to **target pods/namespaces/IPs** with TTLs and clean rollback; avoid editing VPC-wide Security Groups, route tables, or blocking shared RDS instances.

To contain blast radius, this lesson defaults to **dependency stubs** returning timeouts/503s on select requests to test circuit breakers, retry budgets, and error budgets. Never label stub tests "proving real AZ loss"—they test **application resilience to network/dependency failures**.

### 9.4. Coverage Matrix Across Tests

| Test | What It Proves | What It **Cannot** Conclude |
| --- | --- | --- |
| Cordon/drain AZ A nodes | Voluntary eviction; rescheduling to AZ B; app readiness, PDBs, capacity. | Power/network loss across an entire AZ; PDBs during hard node crash; real ALB zone failover. |
| Manual RDS switchover | App reconnection, transaction handling, RDS role swap, data verification. | Simultaneous loss of ALB, ACK, and network in the RDS primary's AZ. |
| OSS read/write while AZ A pods drained | Network path from AZ B, bucket policies, client retries/permissions. | Provider-internal OSS ZRS storage failover. |
| Mock network loss | Deadlines, circuit breakers, DB/OSS client resilience, retry budgets. | Real-world VPC/AZ outage restoration time. |
| Approved combined scenario | Multi-domain interaction within sandbox bounds. | **Region-wide** disaster recovery without a separate DR drill. |

Assign a **confidence level** to conclusions matching actual coverage. Never report "we proved production AZ disaster recovery" when you only ran `kubectl drain` on one lab node.

## 10. Measuring Actuals During and After Faults

### 10.1. Standard UTC Timeline

Example **simulated data** for a pod/node drill:

| UTC | Event | Evidence Source |
| --- | --- | --- |
| 09:00:00 | Fault injection begins on AZ A lab node | Change record / `kubectl` events |
| 09:00:25 | ALB healthy backend count drops | ALB monitoring |
| 09:00:40 | Synthetic probes record rising checkout 5xx | Probes and ingress logs |
| 09:00:55 | On-call receives alert | Alert receiver |
| 09:01:20 | Replacement pods scheduled in AZ B | ACK events |
| 09:02:50 | AZ B pods reach Ready and request p99 drops | ACK + ARMS |
| 09:04:10 | Checkout SLI meets condition across **3 consecutive windows** | Synthetics/ingress |
| 09:05:00 | `uncordon` executed and post-checks begin | Change ticket |
| 09:10:00 | Data reconciliation and cleanup finish | RDS/OSS IDs + runbook |

Using `MeasuredRTO = T_service_recovered − T_fault`, this simulation achieves **4 minutes 10 seconds**. Do not measure from on-call ack to pod `Ready`, which hides detection time and post-startup traffic recovery lag.

### 10.2. Impact on SLO and Error Budget

Suppose before the drill there were **800 bad requests** in a rolling 30-day window of 1,200,000 eligible requests, and the fault window added **250 bad requests**:

\[
B_{\mathrm{used}} = 800 + 250 = 1050
\]

\[
B_{\mathrm{remaining}} = 1200 - 1050 = 150
\]

The SLO **still meets 99.9%** at this snapshot, yet 87.5% of the budget (1,050/1,200) is spent. Another minor outage could breach the SLO; consider freezing risky deployments or prioritizing reliability fixes per error-budget policy.

In live reports, the rolling denominator shifts as old requests age out of the window. Never freeze `1,200,000` weekly if traffic fluctuates; recompute SLIs from live data sources.

### 10.3. RPO and Correctness Reconciliation

Example lab tracking:
- `orders_confirmed_before_fault`: list of 10,000 order IDs receiving **ack success**.
- `orders_confirmed_during_fault`: list of 100 order IDs returning success during the fault.
- `orders_ambiguous`: 12 requests that timed out with unknown commit status.
- `orders_recovered`: DB snapshot after the AZ stabilizes.

First query all **confirmed** order IDs and verify set equality and mock totals—not merely `COUNT(*)`. For the 12 ambiguous requests, look up by **idempotency key** to confirm commit status before allowing safe replays. If any confirmed order is missing from the recovered DB, record **data loss detected** and open an incident—never report `RPO=0`.

Also reconcile:
- OSS object IDs/checksums linked to confirmed orders;
- producer–consumer event IDs, outbox states, DLQs, and downstream side effects;
- RDS logs/primary switches, binlog/replication mode, and recoverable backup points;
- app traces/logs and idempotency stores to guarantee zero double-charges or duplicate invoices.

**Measured RPO** for backup restores derives from the restore point timestamp and verified restored records; for HA failovers, use **watermarks and committed-transaction evidence**. If tests cannot prove every acknowledged write survived, mark the result **`INCONCLUSIVE`** or **`FAILED`** per business rules—never round down to `0` minutes.

## 11. Runbook RB-AZ-OUTAGE: When an Availability Zone Degrades

**Trigger:** multiple nodes/pods in one zone simultaneously go `NotReady`/unreachable, ALB healthy backend count drops, RDS switches over, synthetic checkout 5xx rises, and SLO burn rate spikes. **Owners:** Incident Commander (IC), platform/ACK on-call, DBA, network on-call, and service owner.

**Severity:** based on user impact, not zone name. If checkout broadly fails or data loss is suspected, escalate immediately; if a single lab node drained while user journeys stayed within SLO, severity is lower.

### 11.1. First Minutes: Confirm Fault Zone and Protect Users

1. **Scope the incident:** account, region, AZ, affected services, start time, customer impact; check whether a recent deployment/change correlates or a provider issue is occurring.
2. **Corroborate across two independent sources:** ALB healthy backends/error rates and ACK node `Ready`/zone events, plus CloudMonitor/RDS status or external synthetic probes. Never declare "AZ down" from one app log alone.
3. **Freeze non-essential changes:** pause rollouts, node recycles, batch jobs, and load tests per owner; halt any active fault injection immediately if real production experiences issues.
4. **Shed load cleanly:** rate-limit batch work, curb aggressive retries, prioritize critical paths, and apply queue backpressure—never drop vital traffic purely to make error graphs look better.
5. **Inspect ALB backends and networking:** are healthy targets running in surviving AZs? Are there shared SG/VPC route/DNS/connection limits? Never delete listeners/ALBs to "force failover" without approval.
6. **Inspect RDS primary:** did a switchover occur? Is the endpoint reachable? Check pool reconnects, replication, and data integrity. Never trigger a second manual failover before understanding current state.
7. **Inspect app/ACK:** are pods stuck `Pending` due to hard topology constraints, exhausted vSwitch IPs, or ECS stockouts? Can the node autoscaler scale in the surviving AZ? Are PDBs/DaemonSets/probes blocking recovery?
8. **Communicate:** IC logs incident ID, SLI impact, RTO target, next update ETA, data risks, actions, and owners.

### 11.2. Cause-Specific Mitigation Plan

| Verified Cause | First Mitigation | Stop Condition |
| --- | --- | --- |
| Pods stranded in failing AZ | Add/start node capacity in surviving AZ; adjust scheduling via ACK controllers; inspect HPA/PDBs. | Out of IPs/ECS? Check VPC/ECS quotas and cost; never deploy to wrong account. |
| ALB has zero healthy backends | Check target registration, health probes, SGs, ports/paths, and readiness; route only to verified backends. | Requires disabling health checks or dangerously opening SGs. |
| RDS primary AZ unavailable | Monitor/verify automatic switchover, reconnects, query health, DB CPU/connections. | Replication diverged or uncertain transaction commits—involve DBA before resuming writes. |
| RDS healthy, connection pool storm | Bound connections/retries; apply backpressure/controlled scaling; monitor DB max connections. | Action worsens downtime or risks duplicate payments. |
| OSS LRS or OSS path unreachable | Verify bucket redundancy and endpoint/region; restore from supported backup/DR per RPO. | Lacks consistent data path; never mark images recovered without checksum match. |
| Missing telemetry | Fall back to synthetic/ALB logs; repair SLS/ARMS pipeline. | Lacks evidence to verify recovery; keep incident open. |
| Simultaneous multi-AZ failure | Expand incident to region/network/shared services; evaluate DR activation. | Never force region cutover without RPO/RTO, replication, and data-owner sign-off. |

Never promise "30-second failover to AZ B" for the full application without empirical test data. ALB, RDS, and ACK recover on **different timelines**; end-to-end RTO is bounded by the slowest path, user journey checks, detection time, and remaining headroom.

### 11.3. Conditions for Service Recovery and Incident Closure

Close the incident only when:
- Synthetic checks and request SLIs stay within target across the agreed stabilization window.
- Surviving-AZ healthy/ready pods handle real load with p95/p99 inside SLO.
- RDS endpoint works, pools are connected, replication/failover logs are reviewed, and writes reconcile without double commits.
- Required OSS objects/metadata are readable with matching checksums and intact ACLs.
- MQ consumers/backlogs sit within business bounds without runaway DLQ growth.
- SLS/ARMS/CloudMonitor telemetry and on-call alert routing are operational.
- Temporary drill overrides are reverted and extra temporary resources released (or tracked with owners/ETAs).

**Service recovery time (RTO)** and **incident resolution time** can differ: the service may be healthy while on-call finishes a monitoring window, data reconciliation, and cleanup. Never massage RTO by shifting `T_fault` forward to when an engineer joined the call.

### 11.4. Failback After the Failed AZ Recovers

Never immediately switch the RDS primary back or force pods to rebalance the instant a provider marks the AZ healthy. Follow these steps:

1. Wait for zone health and replication status to stabilize reliably.
2. Check capacity headroom and scheduler placement: are existing pods already spread adequately across fault domains?
3. If rebalancing is warranted, use **controlled** rolling updates/drains with PDBs, capacity checks, and health gating.
4. Evaluate whether an RDS switchover is even needed; avoid unnecessary manual failbacks.
5. Guard network/instance quotas to prevent startup stampedes, DB connection storms, and cost spikes.
6. Monitor across at least one representative traffic cycle, updating capacity plans and error budgets.

**Failback is a separate change** potentially requiring its own maintenance window, approvals, and rollback plan.

## 12. Operational Plan and Team Responsibilities

### 12.1. Abbreviated RACI Matrix

| Activity | Migration / Project Lead | SRE / ACK | DBA | Security / IAM | Product Owner |
| --- | --- | --- | --- | --- | --- |
| Define SLOs and accept user impact | C | R | C | C | **A** |
| Multi-AZ design, node capacity | C | **A/R** | C | C | I |
| Verify multi-zone RDS / RPO | C | C | **A/R** | C | I |
| Lab permissions and fault injection | A | R | R when DB involved | **R** | I |
| Start or abort game day | **A** | R | C | C | I |
| Monitor SLOs/alerts and RTO | C | **A/R** | R for DB | I | I |
| Sign off results and corrective actions | **R** | R | R | R | **A** |

`A` = Accountable, `R` = Responsible, `C` = Consulted, `I` = Informed. Every action touching DB/RAM/networking needs an **authorized owner**; this table does not supersede enterprise policy.

### 12.2. Recommended Capstone Phases

| Phase | Work | Gate to Advance |
| --- | --- | --- |
| **G1 — Design** | SLIs/SLOs, RTO/RPO, fault map, architecture, budget, risk register. | Product/SRE/DBA agree on definitions. |
| **G2 — Build** | Provision ALB, multi-AZ ACK, multi-zone RDS, OSS ZRS, IAM/monitoring, smoke tests. | Healthy, accurate, full observability. |
| **G3 — Baseline** | Safe load test, headroom measurement, data checksums, on-call, error-budget dashboard. | Meets pre-fault SLO with zero NO DATA. |
| **G4 — Game day** | Lab AZ node-pool fault sim, separate RDS switchover, OSS dependency tests. | Stop conditions respected; UTC timeline captured. |
| **G5 — Verify** | Measure RTO/RPO/SLI, reconcile orders, check cost, evaluate criteria. | Sufficient evidence for `PASS`/`FAIL`/`INCONCLUSIVE`. |
| **G6 — Improve** | Postmortem, update IaC/runbooks, re-drill any `FAILED` areas. | Corrective actions have owners and verification methods. |

Learners on small budgets do not need to buy every enterprise SKU; unprovisioned quotas can be **modeled with stubs**, provided the report states clearly that **simulation ≠ live cloud-service verification**.

## 13. Results Template and Grading Rubric

### 13.1. Governance YAML Drill Report

~~~yaml
# Report template, NOT Alibaba Cloud API config or real results.
game_day:
  id: "CAPSTONE-AZ-LAB-01"
  module: "CLOUD_PROVIDERS_ALIBABA"
  environment: "isolated-lab"
  region: "ap-southeast-1"
  affected_zone: "<actual-zone-id>"
  approved_by: "<change-authority>"
  incident_commander: "<owner>"
  scope:
    - "ACK dedicated lab nodes in one zone"
    - "RDS switchover as a separate approved drill"
    - "OSS read/write from surviving zone"
  objectives:
    availability_slo: 0.999
    latency_slo: 0.99
    latency_threshold_ms: 1200
    rolling_window_days: 30
    rto_minutes: 10
    rpo_minutes: 5
  measurements:
    fault_start_utc: "<timestamp>"
    detected_utc: "<timestamp>"
    acknowledged_utc: "<timestamp>"
    service_recovered_utc: "<timestamp>"
    measured_rto_seconds: "<computed>"
    measured_rpo_seconds: "<verified-or-inconclusive>"
    eligible_requests: "<measured>"
    bad_requests: "<measured>"
    error_budget_consumed: "<computed>"
    peak_requests_per_second: "<measured>"
    surviving_zone_pods_ready: "<measured>"
    acknowledged_orders_missing: "<measured>"
    ambiguous_orders_reconciled: "<measured>"
    duplicate_business_effects: "<measured>"
  evidence:
    dashboards: ["<slo-dashboard>", "<alb-metrics>", "<rds-availability>"]
    logs: ["<sls-query>", "<ack-events>", "<change-id>"]
    data_validation: "<checksum-and-id-set-report>"
    cost: "<billing-and-resource-report>"
  assessment:
    design_review: "PENDING"
    preflight: "PENDING"
    rto: "INCONCLUSIVE"
    rpo: "INCONCLUSIVE"
    availability_slo: "INCONCLUSIVE"
    data_integrity: "INCONCLUSIVE"
    cleanup: "PENDING"
    final_status: "INCONCLUSIVE"
~~~

Never flip `final_status` to `PASS` simply because pods show Ready. Require **links to real evidence** and owner sign-off; use `PARTIAL` when one drill passes while RDS or coverage gaps remain.

### 13.2. 100-Point Rubric

| Criterion | Points | Evaluation |
| --- | ---: | --- |
| **SLI/SLO definition** | 15 | Accurate denominator, clear good/bad/excluded, error budget/burn rate, NO DATA rules. |
| **Multi-AZ architecture** | 20 | ALB, ACK placement/capacity, RDS edition/zones, OSS ZRS, and stateful dependencies free of obvious SPOFs. |
| **IaC / security** | 10 | RAM least privilege, SGs/VPC, secret hygiene, tags, reproducible manifests. |
| **Observability and alerting** | 15 | Ingress + app + DB + synthetics, alert routing, no-data signals, verified correlation IDs. |
| **Safe rehearsal** | 15 | Preflight, stop conditions, blast-radius containment, exact scope, fault/rollback logs. |
| **RTO/RPO and data integrity** | 15 | UTC timestamps, service-level RTO, order idempotency/reconciliation, no unproven `RPO=0`. |
| **Cost and improvement** | 10 | Baseline vs. failover cost, postmortem, owner/due dates, repeat drill plan. |
| **Total** | **100** | Every category requires evidence; missing evidence forces `INCONCLUSIVE`. |

Recommendation: require **≥ 80/100** and **zero severe data-integrity failures** to pass. A team scoring well on diagrams yet dropping or duplicating orders must **fail** regardless of points elsewhere.

### 13.3. Project Defense Cross-Examination Questions

1. Why does a two-AZ ALB not guarantee `order-api` survives an AZ loss if all pods run in one AZ?
2. With 6 pods, 120 req/s load, and 25 req/s per pod, why aren't the 3 remaining pods in the surviving AZ enough?
3. How do `DoNotSchedule` and `ScheduleAnyway` behave differently when an entire topology domain loses all nodes?
4. PDBs govern voluntary evictions—why don't they protect against sudden AZ power loss?
5. How does **single-zone** RDS HA Edition differ from **multi-zone**? What happens to the app during RDS switchover?
6. Why does an unchanged RDS endpoint not mean in-flight transactions committed safely?
7. Why can't an LRS OSS bucket replace ZRS for AZ fault tolerance?
8. Why doesn't a 99.9% request-based SLO equal exactly 43.2 minutes of downtime under uneven traffic?
9. How can you catch situations where synthetic probes show green while real users cannot create orders?
10. When must a report record `INCONCLUSIVE` instead of `PASS` or `RPO=0`?
11. If failover doubles pod counts in the surviving AZ, what RDS and cost risks follow?
12. If a service errors 3% of the time while returning fake HTTP 200s, how must the SLI prevent false reporting?

## 14. Cost, Security, Rollback, and Cleanup

### 14.1. Cost Trade-Offs of Multi-AZ

| Cost Source | Why It Occurs | How to Control |
| --- | --- | --- |
| ECS/ACK worker capacity | Maintaining pods/nodes across ≥ 2 AZs with pre-fault headroom. | Rightsizing, bounded HPA/node scaling; measure RTO before cutting warm capacity. |
| ALB and data transfer | ALB capacity, traffic, cross-AZ transfers. | Track LCUs/QPS, bandwidth, zone configs; never drop an AZ for tiny savings at the cost of SLO. |
| RDS High-availability/Cluster | Standby nodes, storage, backups, IOPS/capacity. | Size to peak + failover; pick edition by RPO/RTO rather than cheapest SKU. |
| OSS ZRS | Higher redundancy than LRS, storage class, requests. | Match redundancy/class to data value; apply controlled lifecycles/retention. |
| Telemetry | SLS ingestion/retention, ARMS traces, CloudMonitor. | Tune sampling while keeping sufficient SLI samples; enforce retention policies. |
| Drill/chaos | Test nodes, extra capacity, synthetic traffic, network, logs. | Sandbox budget caps, TTLs, cleanup, small synthetic payloads, post-test deletion. |

There is no universal rule like "HA adds 30% to the bill"; costs vary by region, instance types, backups, storage redundancy, zone count, and traffic. Measure **Expenses and Costs**, tags, ECS-hours, RDS bills, ALB, OSS, and logs to compute **cost per successful checkout** before and after drills.

### 14.2. Permission and Data Guardrails

- Apply RAM/STS least privilege for apps, monitoring, IaC, drill operators, and DBAs; never use root AccessKeys or `AdministratorAccess` for demos.
- Scope Kubernetes RBAC so fault injection touches only dedicated lab namespaces/node pools with change IDs and audits.
- Never leak credentials, sensitive internal IPs, user data, or payment tokens in logs or reports.
- Isolate backups and KMS keys from drill operators; never delete backups to trim test costs.
- When simulating AZ failures, **never** disrupt shared/managed components (RDS, multi-tenant ALBs, shared VPC routes, OSS) without separate workflows and approvals.
- Never silence production alerts during sandbox experiments; lab silences require strict scope and TTLs.
- Post-drill, purge test data per retention, revoke temporary credentials, stop test jobs/triggers, and verify no unexpected billed resources linger.

### 14.3. Game Day Rollback Runbook

1. **Halt fault injection:** do not expand disruption to a second node or zone.
2. **Restore lab nodes:** `uncordon`/remove taints strictly on the approved list and confirm `Ready`; never strip taints protecting production.
3. **Restore workload configs** from approved manifests/commits if HPA, PDB, topology spread, or routing was altered.
4. **Never force RDS failback:** let DBAs verify the new primary and transaction consistency before any DB changes.
5. **Restore observability:** verify SLS, ARMS/CloudMonitor, synthetic probes, and alert notifications work post-fault.
6. **Reconcile business data:** resolve ambiguous requests via idempotency keys and status queries—never blind-replay batches.
7. **Check costs and clean up:** stop synthetic load generators and release extra game-day lab instances once evidence is saved.
8. **Close change:** archive dashboard links/snapshots, UTC timeline, coverage scope, and follow-up tickets.

**Any step involving data loss or production must pause for separate approval.** Passing RTO does not excuse skipping RPO or security checks.

## 15. Postmortem and Post-Drill Improvements

A successful drill **exposes weaknesses before customers feel them**. Blameless postmortems focus on systemic fixes rather than blaming operators.

### 15.1. Report Structure

~~~text
Exercise ID: CAPSTONE-AZ-LAB-01
Scope: one dedicated ACK lab node pool, zone A
Observed fault: controlled node cordon/drain; not a real AZ outage
Start UTC: 2026-11-29 09:00:00
Detected UTC: 2026-11-29 09:00:40
Service restored UTC: 2026-11-29 09:04:10
Measured RTO: 4m10s
RTO objective: <= 10m  -> PASS (within lab scope)
Availability SLI: <measured percentage and denominator>
Error budget consumed: <measured requests and fraction>
RPO: <measured or INCONCLUSIVE after data reconciliation>
User impact: <failed/slow requests and retry outcomes>
What went well: synthetic alert routed and AZ B pods took traffic
Gaps: <pending pods, resource headroom, DB connections, missing telemetry>
Action items: <owner, due date, validation and repeat drill>
Coverage limitation: ALB zone/network failure and OSS ZRS internals untested
Approval: <SRE / DBA / product owner>
~~~

All numbers above are **simulated**. Replace with verified timestamps and metrics; record `UNKNOWN` or `INCONCLUSIVE` wherever verified data is missing.

### 15.2. Common Corrective Actions

| Drill Finding | Improvement | Verification |
| --- | --- | --- |
| All pods clustered in AZ A | Add topology spread, balanced node pools, and per-AZ capacity. | Pre/post placement snapshots; rerun lab drain. |
| AZ B pods Ready but lack throughput | Pre-warm capacity, bound autoscaler lag, tune CPU/DB, size failover headroom. | 100% peak load test in single AZ passes SLO. |
| Slow ALB health recovery | Fix health path, target registration, SGs, and readiness. | Access logs / target health; faster synthetic recovery. |
| App fails to reconnect after DB switch | Add bounded pool/driver retries, idempotency, reconnect tests. | Isolated RDS switchover + order reconciliation. |
| Some acknowledged orders lost | Review replication mode, write semantics, backups/RPO, data-owner risk. | Dataset checks comparing idempotency IDs and commit logs. |
| Retry storm during AZ loss | Single retry layer, backoff+jitter, budgets, circuit breakers/bulkheads. | Bounded attempts per logical request during faults. |
| Monitoring went dark | Add independent probes, fix log pipelines and no-data alerts. | Canary alerts and synthetic probes verified. |
| High cost after failback | Clean up excess node pools per policy and audit tags. | Billing/inventory free of unapproved resources. |

When re-testing after fixes, **keep load and fault shapes comparable** to verify real improvement while staying safe and within budget.

## 16. Final Pre-Submission Capstone Checklist

- [ ] SLOs specify availability/latency indicators, request scope, units, windows, targets, owners, and missing-data rules.
- [ ] Error budget and burn rates are computed from **real request counts**, not merely percentage-to-minutes conversions.
- [ ] RTO/RPO are defined with UTC timestamps and user-journey checks, never inferred from cloud SLAs.
- [ ] Multi-AZ ALB configured with healthy backends in expected AZs.
- [ ] Actual ACK node/pod placement verified alongside surviving-AZ capacity, quotas, and vSwitch IPs.
- [ ] TopologySpread, PDBs, and probes properly understood; PDBs are not claimed to stop sudden node crashes.
- [ ] RDS is not Basic or single-zone for HA goals; primary/secondary topology and replication mode verified.
- [ ] App uses the RDS endpoint with reconnects and idempotency for lost transaction responses.
- [ ] OSS bucket uses ZRS where required/supported; checksums, permissions, and backups checked.
- [ ] External sessions, queues, and background jobs are not single-AZ SPOFs.
- [ ] CloudMonitor/ARMS/SLS/synthetics provide dashboards, alert routing, no-data signals, and trace correlation.
- [ ] Lab fault injection affects only dedicated resources with approvals, stop conditions, and rollbacks.
- [ ] Report clearly distinguishes **node drain** from **real AZ outage**, RDS switchover, and OSS provider resilience.
- [ ] Measurements include UTC timeline, user-visible SLIs, request counts, p95/p99, burn rate, and RTO.
- [ ] Acknowledged/ambiguous order IDs, event IDs, and OSS keys reconciled—or RPO marked `INCONCLUSIVE`.
- [ ] Manual DB failovers/changes executed separately and never forced in production.
- [ ] Report contains RACI, risk register, budget, evidence, score, and corrective actions with owners/deadlines.
- [ ] Post-drill `uncordon`/lab cleanup completed, alerts restored, and bills verified.

## 17. Official References

Used to verify 2026 Alibaba Cloud behavior. Always re-check current **region/zone, edition, instance type, permissions, and documentation versions** before practicing:

1. [Alibaba Cloud ACK — Recommended configurations for cluster high availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration) (2026): multi-zone node pools, topology spread, PDBs, and health checks.
2. [Alibaba Cloud ACK — Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) (2026-09-17): HPA/compute scaling, node provisioning, and limits.
3. [Alibaba Cloud ACK — Enable rapid multi-zone auto scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-auto-scaling-for-cross-zone-deployment) (2026-09-14): multi-zone scaling limits, zone-specific node pools, and placeholders.
4. [Alibaba Cloud Service Mesh — DR for zone-level failures](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/use-asm-to-implement-disaster-recovery-to-deal-with-zone-level-failures) (2026): isolating workloads/nodes and routing during AZ degradation.
5. [Alibaba Cloud ASM — SLO overview](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/slo-overview-1694487233437) (2026-09-21): SLIs, error budgets, burn rates, and multi-window alerting.
6. [Alibaba Cloud ALB — High availability and disaster recovery features](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functional-characteristics) (2026): multi-AZ ALB deployment.
7. [Alibaba Cloud ALB — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) (10/2026): vSwitch IP planning, AZ selection, and health checks.
8. [Alibaba Cloud ALB — Supported regions and zones](https://www.alibabacloud.com/help/en/slb/application-load-balancer/supported-regions-and-zones) (2026-10-26): regional AZ availability.
9. [Alibaba Cloud RDS — Create an RDS for MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) (2026): HA/Cluster Edition and multi-zone deployment.
10. [Alibaba Cloud RDS — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition) (2026-10-27): primary/secondary, replication modes, auto failover, and consistency trade-offs.
11. [Alibaba Cloud RDS — Manage primary/secondary switchover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances) (2026-09-28): manual switchover, endpoints, and connections.
12. [Alibaba Cloud RDS — Disaster recovery solution for MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery) (2026): multi-zone failover and reconnection.
13. [Alibaba Cloud OSS — Storage redundancy types](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/) (2026-09-01): ZRS/LRS and zone loss vs. region loss.
14. [Alibaba Cloud OSS — Create a ZRS bucket](https://www.alibabacloud.com/help/en/oss/user-guide/zrs) (2026-10-08): redundancy setup and pricing.
15. [Alibaba Cloud SLS — Storage redundancy](https://www.alibabacloud.com/help/en/sls/storage-redundancy) (2026-08-26): log storage availability.
16. [Alibaba Cloud ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): auditing lab and production changes.
17. [Kubernetes documentation — Pod topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew` and `whenUnsatisfiable`.
18. [Kubernetes documentation — Disruptions and PodDisruptionBudget](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions and PDB boundaries.
