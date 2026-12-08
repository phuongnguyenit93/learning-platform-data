# Post-Migration Performance, Security, and Cost Testing on Alibaba Cloud

## 1. Lesson Objectives and Real-World Scenario

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build and operate systems on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost management. The **Migrating Systems to Alibaba Cloud** chapter does not end when VMs boot or apps return HTTP 200. Post-cutover, the system must undergo **evidence-based acceptance testing** to verify whether business, reliability, security, and economic targets are actually met.

This lesson directly addresses **Post-Migration Performance, Security, and Cost Testing**. All three test pillars must share **the same application scope, observation window, and comparable assumptions**. A deployment that runs faster yet exposes RDS to the Internet, or cuts compute costs while spiking API 5xx errors, is not a successful migration.

**Running Scenario:** the retail system `learning-shop` has migrated from its legacy environment to Alibaba Cloud:

- `order-service` (Spring Boot) runs on ECS Auto Scaling or ACK behind an Application Load Balancer (ALB).
- ApsaraDB RDS for MySQL stores orders, payment state, and the transactional outbox.
- OSS stores invoices and product images; CDN may distribute content.
- RAM/STS and KMS control identity, API access, and encryption.
- CloudMonitor, ARMS Application Monitoring, and Simple Log Service (SLS) provide observability.
- Expenses and Costs provides pricing, billing, Cost Analysis, budgets, and cost allocation.

### 1.1. Expected Learner Outcomes

After this lesson, learners can:

1. Establish a **pre-migration baseline** and post-migration acceptance criteria, avoiding apples-to-oranges comparisons.
2. Design **smoke, load, stress, spike, soak, and failover** tests plus data-correctness checks; choose load models by RPS or concurrent virtual users.
3. Use **Performance Testing Service (PTS)** alongside **ARMS, CloudMonitor, RDS diagnostics, and SLS** to measure p95/p99, throughput, error rates, and isolate bottlenecks.
4. Build a security testing matrix across **RAM, VPC/security groups, ALB/WAF, ECS/ACK, RDS, OSS, KMS, backups**, and pipeline execution permissions.
5. Combine **Security Center, Cloud Config, and ActionTrail** with scoped application testing instead of assuming "no alerts = secure."
6. Analyze **before/after costs** normalized by traffic, successful orders, region, and charges for networking, logs, databases, backups, and DR.
7. Establish **go/no-go gates**, canary checks, alerts, rollback paths, and a report proving migration success or remaining risks.

### 1.2. Defining "Migration Done"

Three levels to distinguish:

| Level | Evidence | What It Does Not Prove |
| --- | --- | --- |
| **Resource ready** | ECS/ACK/RDS/OSS exist; basic health checks pass | Peak-hour performance, least privilege, cost |
| **Application functional** | Core APIs, sample orders, and invoice retrieval work | Peak load, security flaws, failover consistency |
| **Production accepted** | SLO/performance gates, security review, cost baseline, backup/DR drills, and owner sign-off | Does not mean the system will never have incidents |

**Principle:** acceptance activities must record **who tested, when, in which environment, against which release/migration ID, with what measurements and evidence**.

## 2. Three-Pillar Acceptance Framework

```mermaid
flowchart TD
  Migration["Migration/cutover to Alibaba Cloud"] --> Freeze["Lock revision, account/region, baseline, and scope"]
  Freeze --> Perf["Performance: PTS + ARMS + CloudMonitor + RDS"]
  Freeze --> Sec["Security: RAM + VPC/WAF + Security Center + Cloud Config"]
  Freeze --> Cost["Cost: Billing Details + Cost Analysis + tags + forecasts"]
  Perf --> Gate{"Acceptance board: all gates pass?"}
  Sec --> Gate
  Cost --> Gate
  Gate -->|"Pass"| Accept["Go-live accepted + hypercare + ownership"]
  Gate -->|"Blocking error"| Contain["Pause cutover / controlled rollback / fix forward"]
  Gate -->|"Time-bound accepted risk"| Waiver["Waiver with owner, fix deadline, compensating controls"]
  Waiver --> Accept
```

A strong **acceptance contract** covers the following areas.

| Category | Mandatory Evidence | Example *Hypothetical* Criterion |
| --- | --- | --- |
| Performance | Throughput, p95/p99, error rate, saturation under representative load | Achieves ≥ 200 successful RPS, order API p95 ≤ 350 ms, app errors ≤ 0.5% |
| Availability/recovery | Multi-AZ health, backup/restore, RTO/RPO if in scope | Staging restore test and failover succeed |
| Security | Inventory, IAM, network exposure, encryption, vuln scans, audit | Zero **unremediated/unwaived** Critical/High findings |
| Data | Row counts/checkpoints, business transactions, object accessibility | Zero lost confirmed orders; idempotency works |
| Cost | Fully loaded forecast and actual bill, cost per business transaction | Cost per successful order within approved limit |
| Operations | Dashboards, alerts, on-call, runbooks, rollback plan | Owners confirm ability to reproduce and recover |
| Compliance | Residency, retention, logging, and policy controls | Zero violations of defined legal constraints |

**Thresholds in this table are learning numbers, not Alibaba Cloud SLAs.** Derive thresholds from pre-migration baselines, published SLOs, and business criticality. Never "adjust thresholds to pass" after seeing bad test results.

## 3. Building a Comparable Baseline

### 3.1. What Belongs in a Pre-Migration Baseline?

Without pre-cutover measurements, concluding "faster" or "cheaper" is guesswork. Capture the baseline from the old environment on **the same application version (or note differences)** over a window long enough to cover normal days, sales peaks, batches, and deployments.

| Group | Fields to Capture | Example Sources |
| --- | --- | --- |
| Traffic | Requests/s, transactions/s, API mix, user regions | Gateway, old ALB, access logs |
| Latency | p50, p95, p99, mean, timeouts, queue time | APM, distributed tracing |
| Errors | HTTP 4xx/5xx, business failures, retries, timeouts | Logs, API monitoring |
| Resources | CPU, RSS/heap, GC, I/O, network, connection counts | Host/JVM metrics |
| Database | QPS/TPS, slow SQL, deadlocks, CPU/IOPS, disk, replica lag | DB monitoring |
| Data | Per-table row counts, range checksums, object counts, schema version | SQL, storage inventory |
| Security | Public network exposure, accounts/roles, TLS, patches, backup status | CMDB, scanners |
| Cost | Compute, storage, network, DB, logs, licenses, ops | Invoices/TCO |
| Business | Successful orders, payment success rate, revenue events | Business analytics |

Before and after environments can differ in **user geography, data volume, payload sizes, promotions/campaigns, cache warm state, and code version**. Reports must document those differences rather than blending everything into one number.

### 3.2. Making Fair Comparisons

Align:

1. **Business mix**: ratio of catalog browsing, product search, order creation, and checkout matching production peaks.
2. **Data**: comparable RDS row counts, indexes, key distributions, OSS object sizes, and cache working sets.
3. **Load points**: e.g., both measured at 100/150/200 RPS, or identical concurrent users.
4. **Measurement scope**: client → DNS/ALB → application → RDS/OSS; measuring old at client and new inside the pod cannot be compared directly.
5. **Warm state**: report cold starts/warm caches, JDBC connection pools, and steady-state autoscaling separately.
6. **Time windows**: equal duration, matching day of week, or adjusted for seasonality.
7. **Error definitions**: distinguish "HTTP 200" from an actually committed business transaction.

### 3.3. Sample Baseline Report

```yaml
# Internal acceptance template; NOT an Alibaba Cloud configuration format.
migration_id: MIG-2026-ALIBABA-009
system: learning-shop
baseline:
  environment: legacy-production
  app_revision: order-service-v1
  window_utc: 2026-11-01T00:00:00Z/2026-11-08T00:00:00Z
target:
  account: "prod-account-placeholder"
  region: "selected-region-id"
  app_revision: order-service-v1
  topology: "ALB + ACK/ECS + RDS MySQL + OSS"
load_model:
  mode: RPS
  successful_rps_target: 200
  duration_minutes: 60
  business_mix:
    browse: 60
    search: 25
    cart: 10
    create_order: 5
gates:
  order_api_p95_ms: 350
  app_error_rate_pct: 0.5
  data_loss: "No confirmed order may disappear"
  unapproved_critical_security_findings: 0
owners:
  performance: "SRE team"
  security: "Security team"
  data: "DBA team"
  finance: "FinOps team"
```

Dates, versions, SLOs, and owners in this YAML are **mock data** illustrating transparency. Sign off on these fields prior to testing rather than letting scripts rewrite thresholds when results fail.

## 4. Post-Cutover Testing Matrix

Not every test belongs in production. Separate environments:

| Test Type | Where to Run | Objective | Risks to Control |
| --- | --- | --- | --- |
| Smoke & synthetic business tests | Production with valid bounded test data | Confirm core journeys work | Fake charges/orders and event side effects |
| Performance baseline | Production-equivalent staging; prod with approval | Compare per-API speed | Unrepresentative if dataset is tiny |
| Load test | Dedicated/perf environment; prod when approved | Sustain target load stably | Saturating DB, queues, WAF/rate limits |
| Stress/capacity limit | Isolated staging | Find saturation point and recovery | Causing outages if run in prod |
| Spike test | Staging or prod with guardrails | Burst absorption capability | Slow scaling, cold starts, connection storms |
| Soak/endurance | Staging/long perf window | Catch memory leaks, GC, connection leaks | Multi-hour cost and log volume |
| Failover/chaos | Planned staging/DR drills | Recover from AZ/instance/dependency loss | Split-brain or data loss if mishandled in prod |
| Security scanning/DAST | Authorized staging; safe bounded prod scans | Uncover misconfigs and flaws | Intrusive scans, false positives, heavy logs/traffic |
| Restore/data consistency | Restore into isolated resources | Prove data integrity and RTO/RPO | Overwriting prod DB if mis-targeted |
| Cost review | Post-migration actual bills + forecasts | Unit economics, billing anomalies | Billing data delay |

Each test requires a **test owner, start/end time, allowed target IDs, data-safety policy, stop conditions, expected load, and rollback**. Never allow ad-hoc performance tests against a live site out of scope.

## 5. Performance Testing: Choosing the Right Load Model

### 5.1. Three Layers Measured Simultaneously

**Application-level:** request throughput, p95/p99 latency, app errors, thread pools/GC, and queue backlogs.

**Platform-level:** ECS/ACK/SAE/FC instances, CPU/memory, network, ALB target health, scaling time, RDS CPU/IOPS/slow SQL, OSS latency.

**Business-level:** persisted order counts, payment idempotency, checkout completion time, silent wrong results returning HTTP 200.

A test achieving 200 RPS with 0 HTTP errors that **skips DB persistence or async processing** fails to prove production checkout readiness.

### 5.2. Load Test Types to Distinguish

| Test | Load Profile | What to Inspect |
| --- | --- | --- |
| **Baseline** | Single API at low and moderate load | Per-request cost, per-endpoint latency |
| **Mixed load** | Multi-API business model in real proportions | App capacity under realistic workload |
| **Stress** | Ramp load past capacity | Breaking point, backpressure, DB protection, graceful errors |
| **Spike** | Sudden jump from baseline to peak | Autoscaler reaction, cold starts, queueing |
| **Soak** | Steady load for many hours | Heap/GC, memory leaks, connection leaks, disk/log growth |
| **Failover** | Kill pods, drain ECS/ALB targets, simulate AZ loss | Error budget and recovery behavior |
| **Data-heavy** | Near-production table/OSS sizes, realistic key skew | Slow SQL, N+1 queries, throughput across payload sizes |

Run **from lowest risk to highest risk** and abort if error budgets are breached. PTS 3.0 docs recommend mixed transaction load/stability tests at real business ratios while defining thresholds beforehand.

## 6. Using Performance Testing Service (PTS)

### 6.1. RPS Mode vs. VU/Concurrency Mode

Per PTS 3.0 guidelines (updated 03/2026):

- **RPS mode** is an **open workload** model: the generator attempts to send requests at the target rate regardless of response time. Fits Internet APIs where user arrivals do not slow down when the backend slows down.
- **VU mode** is a **closed workload** model: fixes virtual user count; each user waits for responses/think time before the next step. If the system slows down, request rate **drops automatically**, inadvertently masking overload.
- PTS supports session chaining, parameterized data, and ramp-up; ensure test flows honor real business funnels.

Hypothetical example for **200 RPS** peak traffic:

| API | Share | Test RPS | Business Invariant |
| --- | ---: | ---: | --- |
| `GET /products` | 60% | 120 | Accurate SKU data; no stale cache outside policy |
| `GET /search` | 25% | 50 | Accurate/complete results, zero 500s |
| `POST /cart` | 10% | 20 | Accurate cart updates, no unintended duplicate writes |
| `POST /orders` | 5% | 10 | Unique order/idempotency key, committed to RDS |
| **Total** | **100%** | **200** | Tested at realistic funnel ratios |

These APIs/ratios are **lesson-created**, not a PTS preset. When testing **multi-step checkout sessions**, never fire `POST /orders` randomly without valid auth/carts; use PTS business sessions, token/session variables, and matching test data.

### 6.2. Workflow to Create a PTS Scenario

1. Confirm the **authorized environment** endpoint and boundaries: ALB/CNAME domain, WAF policies, rate limits, and data types.
2. Build the PTS scenario with APIs/business sessions, test auth accounts, parameterized inputs, and correlation IDs.
3. Pick **RPS mode** for fixed arrival rates; **VU mode** for fixed sequential user concurrency.
4. Configure ramp-up such as 50 → 100 → 150 → 200 RPS, giving each step warm-up and measurement windows.
5. Set **stop conditions**: high errors/timeouts, unsafe CPU/IOPS, exhausted RDS connections, unrecovering queue growth.
6. Run **one user / one flow** first to validate scripts and test data; block side effects to real external systems if APIs send emails/invoices.
7. Run the main test; save PTS report ID, start/end UTC, version, p95/p99/TPS outputs, error breakdowns, and server metrics.
8. Compare against baseline at equal load; analyze bottlenecks before raising limits.

**Safety:** PTS generates disruptive traffic. Run it only against infrastructure you own or have permission to test within an approved window; prefer staging and synthetic data.

### 6.3. Example Test Plan (Not a PTS YAML Import)

```yaml
# Test plan description for engineers, NOT a PTS config file.
plan: post-migration-checkout
environment: staging
mode: RPS
stages:
  - {name: warmup, target_rps: 50, duration_min: 10}
  - {name: baseline, target_rps: 100, duration_min: 15}
  - {name: normal_peak, target_rps: 200, duration_min: 30}
  - {name: cooldown, target_rps: 50, duration_min: 5}
stop_conditions:
  app_5xx_pct: 2
  db_free_connections_min: 20
  disk_free_pct_min: 15
  unexpected_real_payment: true
record:
  - p95_latency_by_api
  - p99_latency_by_api
  - successful_business_transactions
  - ALB_target_health
  - RDS_CPU_IOPS_and_lock_wait
  - JVM_heap_GC_and_connection_pool
```

Stop condition numbers are **illustrative and need tuning**. RDS connection/disk thresholds depend on engine, instance class, workload, and admin sign-off—never apply defaults blindly.

### 6.4. Calculating Concurrency and Load Model Caveats

From Little's Law, at rough steady state:

```text
Average concurrency ≈ Arrival rate (requests/s) × Mean response time (s)

Example:
  200 requests/s × 0.2 s/request = 40 in-flight requests
```

**40 in-flight requests does not mean 40 vCPUs or 40 pods.** Requests may spend most of their time waiting on RDS/OSS; thread counts, virtual threads, connection pools, and CPU time per request must be measured separately. As response times rise in RPS mode, PTS may spin up extra VUs to hold the target rate, compounding load—hence set stop thresholds.

### 6.5. What to Inspect in PTS Reports

Never conclude from average latency alone. Capture:

- Requested RPS vs. **achieved RPS**, successful RPS, business TPS.
- **Per-API** p50/p95/p99 response times and end-to-end user journey latency.
- HTTP 4xx/5xx, timeouts, validation/business errors, retry rates.
- CPU, memory, GC, RDS QPS/slow queries, ALB backend errors.
- Autoscale reaction time, peak replicas/nodes, and scale-in timing.
- Redacted top error samples.
- Environment fingerprint: region, instance class, JVM version, schema/indexes, app image digest.

If the tool sends 200 RPS while the backend succeeds on only 150 RPS, report **150 successful RPS** and the failure types—never report "passed 200 RPS."

## 7. Performance Observability with ARMS, CloudMonitor, SLS, and RDS

### 7.1. Role of Each Layer

| Tool | Primary Telemetry | Used to Find |
| --- | --- | --- |
| **ARMS Application Monitoring** | Request counts, p90/p99 latency, error counts, traces, slow transactions, JVM/GC | Delays in controllers, HTTP clients, SQL, or dependencies |
| **CloudMonitor** | CPU, memory/IO, network, load balancers, RDS, and infrastructure | Saturation on ECS/ALB/DB/storage |
| **SLS** | Structured logs, access logs, exceptions, queries/reports | Errors by `releaseId`/`traceId`, 4xx/5xx, audit |
| **PTS reports** | Load-generator throughput/latency/errors | Whether load was generated and transactions completed |
| **RDS diagnostics / slow SQL** | Query latency, locks, CPU/IOPS, connections | Missing indexes, lock contention, pool starvation |
| **ACK metrics (if used)** | Pod restarts, OOMs, HPA/node scaling, allocatable resources | Pod health, quotas, scheduler/autoscaler |
| **Business dashboards** | Completed orders, payment success, invoice availability | HTTP 200 without actual business outcome |

Per ARMS docs updated 08/2026, Application Overview shows request counts, error counts, mean/p90/p99 latency, and instance-level insights once agents/probes are integrated. **Install the ARMS agent or OpenTelemetry instrumentation before expecting traces**; missing telemetry does not mean zero errors.

### 7.2. Controlled Spring Boot Instrumentation

To expose Kubernetes readiness/liveness, configure Spring Boot Actuator:

```yaml
# Illustrative application.yml; protect /actuator via network/RBAC.
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
spring:
  datasource:
    url: ${SHOP_DB_JDBC_URL}
    username: ${SHOP_DB_USER}
    password: ${SHOP_DB_PASSWORD}
  lifecycle:
    timeout-per-shutdown-phase: 30s
server:
  shutdown: graceful
```

**Never expose** `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, or debug endpoints publicly for measurement convenience. Passing Actuator readiness does not replace synthetic checkout; it proves partial app health, not committed transactions or valid invoices.

With ARMS Java Agent/SDK, propagate **trace IDs** across HTTP → JDBC → OSS/queues with bounded sampling to limit telemetry fees and overhead. If viewers lack access to trace payloads or PII appears, mask/redact appropriately.

### 7.3. Post-Migration Troubleshooting Along the Request Path

```mermaid
flowchart LR
  PTS["PTS / Synthetic traffic"] --> ALB["ALB / WAF"]
  ALB --> APP["Spring Boot / ACK/ECS"]
  APP --> RDS[("RDS MySQL")]
  APP --> OSS[("OSS objects")]
  APP --> MQ["Event/queue"]
  APP -. "traces" .-> ARMS["ARMS"]
  ALB -. "metrics" .-> CMS["CloudMonitor"]
  RDS -. "SQL/IOPS/locks" .-> CMS
  APP -. "logs" .-> SLS["SLS"]
```

Suppose p95 rises from 180 ms to 420 ms post-migration. Check in order:

1. Did the PTS generator send the exact same mix, RPS, and geography?
2. Did ALB see higher 502/504 rates or backend connection errors?
3. Do ARMS traces show increased time in `orderService.create()` or **JDBC spans**?
4. Did RDS CPU/IOPS or slow SQL/lock waits spike? Were indexes dropped during schema migration?
5. Is the app suffering CPU throttling, GC pauses, exhausted RDS connections, or wrong JVM memory limits?
6. Did network RTT between app and RDS grow due to **cross-region/VPC routing** or public NAT traversal?
7. Are retry/backoff loops causing each request to call the DB multiple times?

Never "buy more ECS" before pinpointing the bottleneck. If RDS locks are the bottleneck, adding more pods can make things worse.

## 8. Compute, Container, and Autoscaling Performance

### 8.1. ECS / Auto Scaling

Verify instance family, vCPU/memory, burstable CPU credits (if used), disk throughput/IOPS, ENI bandwidth, and AZ placement. If the new app has fewer CPUs than before, account for that change in benchmark comparisons.

Run:

- **Steady tests** to measure per-ECS throughput.
- **Scale-out tests** to time minutes from alarm/metric trigger to a healthy new backend.
- **Instance failure tests** to verify ALB drains unhealthy targets and retries stay safe.
- **Scale-in tests** to verify graceful shutdown and session/connection draining.

Auto Scaling **cannot guarantee instant instance creation** if account quotas or AZ capacity run short; hold headroom for peaks and single-AZ loss.

### 8.2. ACK / Container Workloads

For Java on ACK:

- Compare `requests`/`limits` against real CPU/memory and JVM heap/native memory.
- Watch `OOMKilled`, container restart counts, CPU throttling, pod evictions, and node memory pressure.
- Check HPA target metrics, node autoscaler lag, image pull times, and PodDisruptionBudgets.
- Spread replicas across AZs via topology spread/anti-affinity aligned with real capacity.
- Align ALB backend/Ingress readiness so new pods do not take traffic before warm-up completes.
- Audit scheduling and namespace `ResourceQuota`, especially after consolidating multiple services into one cluster.

Note: HPA adding pods **does not automatically add worker nodes** if the node pool hits limits, nor does it prove RDS has spare connection capacity.

### 8.3. SAE, FC, or Serverless Containers

If the app was replatformed:

- **SAE**: measure app instances, startup times, min/max scaling, RDS connection counts, and PaaS ingress.
- **Function Compute**: measure cold starts, active/idle durations, concurrency, retries, OSS/EventBridge triggers, and runtime limits.
- **ECI/ACS**: measure pod creation/pending/image pull times, billable pod seconds, and provisioned/rounded disk/CPU/memory.
- Set **cost–performance** criteria, e.g., cost per 1,000 successful orders under cap while meeting p95—never pick the cheapest option if latency breaks.

Products use distinct billing models; never apply one vCPU-hour unit price across every runtime.

## 9. Testing RDS, Data, OSS, and Networking Post-Migration

### 9.1. Right Data First, Benchmark Second

For DB migrations using DTS or another tool:

1. Identify the **cutover timestamp** and final sync checkpoint/watermark.
2. Compare critical tables by row counts, range totals/checksums, schema versions/indexes, and primary keys.
3. Verify business invariants like `paid_orders ≤ placed_orders`, payment totals matching states, and zero lost outbox events.
4. Check identities/sequences, timezones/collations/charsets, `AUTO_INCREMENT`, triggers, stored procedures, and privileges.
5. Confirm the app no longer writes to the old source post-cutover; prevent **split-brain**.
6. Test retries/idempotency when requests drop at the migration boundary.

**Read-only lab SQL example** (tables/fields are hypothetical):

```sql
-- Assumes schema shopdb and table orders with id, status, total_amount.
SELECT COUNT(*) AS order_count
FROM shopdb.orders;

SELECT status,
       COUNT(*) AS count_by_status,
       SUM(total_amount) AS amount_by_status
FROM shopdb.orders
GROUP BY status;

-- Inspect index metadata rather than scanning millions of rows unnecessarily.
SELECT INDEX_NAME, COLUMN_NAME, SEQ_IN_INDEX
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'shopdb'
  AND TABLE_NAME = 'orders'
ORDER BY INDEX_NAME, SEQ_IN_INDEX;
```

`COUNT(*)`/`GROUP BY` on huge tables still adds I/O load; run off-peak or by PK partitions and compare data **at the same logical point**. Never compare source at 10:00 with a live destination at 10:05 and claim "data drift."

### 9.2. Measuring DB Under Realistic Load

Track:

- RDS CPU, memory, storage IOPS/latency, free disk, and network.
- Connection utilization: `max_connections`, pool active/idle/wait, refused connections.
- Slow SQL/Top SQL, missing indexes, execution plans, full table scans.
- Lock waits, deadlocks, long-running transactions, binlog/replica lag.
- Backup windows and PITR capability post-cutover.
- RDS Multi-zone failover/reconnection when HA is in scope.

A common cause of performance regressions: the app moved to ECS/ACK in Region B while still querying a **database in Region A**, adding RTT to every SQL call. Fix network topology or data placement before adding CPU.

### 9.3. OSS and Unstructured Data

After moving files from the legacy filesystem to OSS:

- Compare object counts, sizes, checksums/hashes (per API and multipart rules), metadata, content types, encoding, and read rights.
- Test **403 vs. 404**, expired signed URLs, CORS, bucket policies, server-side encryption, and range downloads.
- Measure GET/PUT/HEAD latency, small/large object throughput, and multipart upload performance.
- If using CDN, compare cache-hit/cache-miss, geographic latency, and TTL effectiveness.
- Check whether Archive/Cold Archive/Deep Cold Archive objects require restore before reading; do not expect Standard latency for them.
- If using OSS CRR, monitor replication lag and delete propagation; the latest replica **does not replace historical backups**.

### 9.4. Network Paths and Ingress Protection

Measure at minimum these paths:

```text
Client/HCMC ----TLS----> ALB/region target ----> Spring Boot ----> RDS
                                             └----> OSS
Spring Boot ----private endpoint----> SLS/ARMS/other cloud APIs
Container image pull ----> ACR / registry endpoint
Outbound third party ----> NAT/EIP/CDT
```

For each path, measure DNS lookup, TLS handshake, round-trip time, TCP connection reuse, transfer rate, packet loss, and timeouts. When using private endpoints, verify VPC routes/security groups cleanly rather than exposing DB/OSS to the Internet to "fix connectivity."

## 10. Post-Migration Security Testing Framework

### 10.1. Why Security Must Be Retested

Migration typically alters:

- Identity models: from local users/service accounts to **RAM users, roles, STS**.
- Network boundaries: VPC, vSwitch, SGs, NAT, ALB, EIP, WAF.
- Data protection: from old encryption to OSS SSE/RDS TDE/encrypted ECS disks and **KMS key policies**.
- Execution layers: ECS, containers, SAE, FC, CI/CD roles.
- Observability: logs, ActionTrail, security audits, and retention.
- Backup/DR: storage locations and principals permitted to delete or restore.

A setting that was safe pre-migration can become unsafe on the cloud. For example, an old database sat on a private LAN, whereas the new RDS had its public endpoint enabled; the app "connecting successfully" does not prove it is secure.

### 10.2. Threat Model and Layered Testing

| Layer | Threat Scenario | Verification / Evidence |
| --- | --- | --- |
| Identity & control plane | Leaked admin token, overly broad RAM permissions | Least privilege, MFA/STS, ActionTrail, break-glass |
| Internet ingress | Missing WAF rules, SQLi/XSS, open admin endpoints | WAF coverage, TLS, API authZ, bounded DAST |
| VPC networking | Public RDS/Redis/SSH, SG `0.0.0.0/0` | EIP/public exposure inventory, SG/route/NACL review |
| Host/containers | OS/image CVEs, privileged pods, root containers | Security Center, image scans, Pod Security |
| Data | Public OSS ACLs, unencrypted stores, broad DB grants | Bucket/RDS policies, KMS permissions, DB account audit |
| Secrets | Passwords in Git/logs/public ENVs | Secret scanning, rotation, runtime access controls |
| Supply chain | CI role with broad prod rights, unpinned images | Signed/digest images, build provenance, approvals |
| Backups | App principal can delete both backups and KMS keys | Restore drills, immutability/retention, separation of duties |
| Audit | Missing data-event logging, short SLS retention | ActionTrail trails/OSS data events, alerts, restore logs |

## 11. RAM, STS, Network Boundaries, and Least Privilege

### 11.1. Evidence-Based IAM Review

Verify:

1. **Root/primary accounts** are never used as credentials for apps, runners, or developers.
2. Human RAM users enforce MFA and role-based access; workloads use RAM roles/STS where supported.
3. **Dev/staging/prod** are isolated via accounts/resource groups/roles and policy boundaries.
4. ECS instance roles, ACK service accounts/RRSA, and function execution roles carry only needed API permissions.
5. RDS app users have DML only; **migration runner/DBA roles** hold DDL.
6. Terraform/ROS/GitOps pipeline roles do not hold production `AdministratorAccess` unnecessarily.
7. RAM policies avoid `Action:*` and `Resource:*` wildcards whenever API/resource scoping is possible.
8. Break-glass mechanisms require approval, emit audit logs, and revoke privileges afterward.

**Negative testing** is vital: test with a staging role trying to mutate production resources or read an out-of-scope OSS bucket; expected result is **`AccessDenied`**. Never perform real API deletes to test permissions; use policy simulation or safe dry runs where supported.

### 11.2. What to Check in VPC/SG/ALB/WAF

Example **network acceptance matrix**:

| Source | Destination | Port | Should Be Allowed? |
| --- | --- | --- | --- |
| Internet | ALB public HTTPS | 443 | Yes, per domain/WAF policy |
| Internet | ECS SSH 22 | 22 | Never public; use Bastion/VPN/Cloud Assistant |
| Internet | RDS MySQL | 3306 | No |
| ALB backend | Spring Boot pods/ECS | App port | Yes, required sources/targets only |
| Spring Boot | RDS private endpoint | 3306/TLS | Yes, matching VPC/allowlist |
| Spring Boot | OSS API | HTTPS 443 | Yes, via appropriate endpoint |
| CI/CD runner | Prod DB DDL | 3306 | Migrator role during approved window only |
| Public | Actuator debug/heapdump | App admin paths | No |
| ACK workloads | Kubernetes API | Control port | Per cluster RBAC and network policy |

Not all deployments use identical ports/endpoints; private DNS, service meshes, and backend TLS vary. Review full network and IAM configs **on the actual production account/region**, not just staging.

**WAF**: verify protected hostnames/ALB backends and rule sets in the new region, set monitor/block modes per rollout strategy, test for false positives using valid business traffic, and confirm detection on authorized test payloads. Never switch all of production from monitor to block without evaluating rule impact.

### 11.3. Conditional DAST

You may run OWASP ZAP/Burp or DAST scanners **within authorized staging scope**, rate-limited and free of real customer data. Focus on:

- Broken object level authorization (BOLA): User A cannot fetch User B's orders.
- Authentication/session handling, password resets, and token expiry.
- XSS, SQL injection, path traversal, and SSRF at approved safety levels.
- Security headers, TLS protocols/cert chains, and redirects.
- File upload/download restrictions, content types, signed URL expiry.
- Rate limits and brute-force protection without blocking legitimate users.

**Never run destructive fuzzing, password spraying, or DoS against production.** Security tests require plans, owners, backup/rollback, and kill switches.

## 12. Encryption, Data, and Recoverability

### 12.1. Encryption Controls

- **OSS:** confirm private buckets/objects, bucket policies, SSE-OSS/SSE-KMS encryption per policy, HTTPS-only, versioning/lifecycle, and access auditing as needed.
- **RDS:** confirm private endpoints/allowlists, client TLS, TDE/disk encryption if supported/required, DB auditing, and data/log backups.
- **ECS/ESSD:** check encrypted disks/snapshots, RAM roles, and KMS key policies.
- **KMS:** verify keys are Enabled, lifecycle rules, who holds `ScheduleDeletion`, and whether backup/DR regions can decrypt per policy.
- **Secrets:** ensure RDS passwords/OSS keys are not hardcoded in images/configs; enforce rotation/revocation and least privilege.
- **Data residency:** confirm data storage regions, backups, and cross-region replication satisfy legal rules.

An "Encryption enabled" checkbox is not enough: **restoring encrypted backups** requires active keys and decrypt permissions. OSS Standard/IA/Archive storage classes have distinct retrieval workflows.

### 12.2. Backup/PITR Restore Testing

Post-migration, test at minimum:

1. RDS data/log backups and PITR within the recovery window, if supported by engine/edition.
2. Restore into an **isolated new instance**; verify schemas, row counts, and app reads.
3. Restore an OSS object from prior version/backup after simulated deletion; verify checksums and ACLs.
4. Clone an ECS snapshot → new disk or instance; inspect guest filesystem integrity.
5. Verify IAM/secrets/KMS and VPC networking needed to run the app against restored data.
6. Record measured RPO/RTO and steps required to reconcile newer transactions.

Replicas or OSS CRR **do not replace historical backups**: accidental `DROP TABLE`, bad writes, or object deletions propagate to replicas/targets.

## 13. Security Center, Cloud Config, ActionTrail, and Auditing

### 13.1. Security Center

**Security Center** provides vulnerability management, baseline checks, and host/container scanning depending on **edition, license, and CSPM quotas**. Docs updated 09–10/2026 note baseline check coverage varies across editions.

Post-migration:

- Inventory ECS/servers onboarded with agents; never assume a host is clean if it was **never onboarded**.
- Run authorized vulnerability scans; prioritize Critical/High findings by **exploitability and exposure**.
- Run baseline checks on OS accounts, weak passwords, SSH, firewalls, databases/middleware.
- For containers, scan images/base OS, privileged/root flags, capabilities, mounted secrets, and pod specs using licensed tools.
- Open remediation tickets with owners, deadlines, compensating controls, and re-scan proof.

Never auto-apply all hardening fixes blindly in production: some changes break network paths or legacy apps; test in staging with rollback first.

### 13.2. Cloud Config

**Cloud Config** tracks supported resource configurations and evaluates compliance via rule templates, custom rules, or compliance packages. Example controls:

- Security groups never expose RDS/SSH publicly.
- OSS buckets are private/encrypted/HTTPS-only per policy.
- ECS disks are encrypted with proper backup/snapshot policies.
- RDS is not broadly public and enables required backups/TLS.
- RAM policies stay least-privilege; resources carry tags/owners.

Per 06/2026 docs, Cloud Config has periodic detection latency; short-lived changes may go unrecorded, so never use it as **the sole attack-detection mechanism**. A **Compliant** status also does not prove application code is free of SQL injection.

### 13.3. ActionTrail and Audit Data

Per ActionTrail docs updated 06/2026:

- Management events (e.g., create/modify/delete ECS, SG, RDS, RAM) retain **90 days** of query history by default.
- **Data events** such as OSS object access are **not collected by default**; to audit supported data events, configure dedicated trails delivering to SLS/OSS.
- For longer retention, configure event delivery to SLS/OSS with proper permissions and lifecycles.

Verify audit logs actually capture:

1. Who modified SG/WAF policies post-migration?
2. Who edited the application's RAM role?
3. Who created/deleted snapshots/backups?
4. Who read/deleted sensitive objects, if data events are enabled?
5. Do alerts fire if a KMS key is disabled or scheduled for deletion?

**Audit event retention and billing** belong in both security and cost plans. Never log plaintext customer PII or secrets "to make debugging easier."

## 14. Application and Supply-Chain Security Testing

### 14.1. Mandatory Spring Boot API Security Tests

| Check | Scenario | Expected Result |
| --- | --- | --- |
| Authorization | User A calls `GET /orders/{id-of-B}` | Appropriate 403/404, zero data leaked |
| Sessions/tokens | Expired token, tampered payload | Rejected; audit logs do not leak tokens |
| Input validation | Negative quantity, oversized strings, malformed JSON | Controlled 4xx, never 500 |
| Idempotency | Repeated `POST /orders` with same key | Single valid order, no double charge |
| Error handling | DB timeout/OSS 503 | Bounded retries, no leaked stack traces/secrets |
| Rate limiting | Burst above valid quota | 429/policy response without crashing DB |
| TLS | Expired cert, HTTP redirect, weak ciphers | Policy-compliant HTTPS, valid cert chain |
| Actuator | Access `/actuator/env` from Internet | Blocked |
| File objects | Signed URL expiry, CORS, authorization | Cannot read another owner's invoice |
| Outbound | SSRF test with sensitive internal URL | Egress/URL validation blocks per design |

Expected 403/404/429 responses are **contract successes**; never lump intentional 4xx rejections into application errors in load reports. Track **`error_rate_system`** and **`business_rejection_rate`** separately.

### 14.2. Containers / IaC / GitOps

When moving to ACK:

- Scan dependencies and container images in CI; pin base images/digests and maintain SBOMs as needed.
- Audit image registry auth and per-namespace pull permissions.
- Disallow privileged pods, `hostNetwork`/`hostPath`, or root users unless justified.
- Audit Kubernetes RBAC, service accounts, NetworkPolicies, ingresses, Secrets, and admission policies.
- Review manifests/Terraform/ROS before applying; use Cloud Config for resource drift checks.
- Block promotion if images carry unaddressed/unwaived critical vulnerabilities.
- Grant production CI/CD roles least privilege, requiring approval for network/security policy edits.

A production deployment that "succeeded" with unscanned images or long-lived CI admin keys fails the security gate.

### 14.3. Handling False Positives Properly

Cloud security tools may flag an intentionally open port or an unreachable dependency CVE. Triage process:

1. Verify asset and scope; never dismiss blindly as "probably a false positive."
2. Assess impact, exposure, exploitability, and business need.
3. Record evidence/exception owner, expiration date, compensating controls, and recheck date.
4. Tune policies/rules properly rather than merely muting alerts.
5. Re-scan to verify fixes or controlled risk acceptance.

## 15. Estimating and Measuring **Actual Cost** Post-Migration

### 15.1. Separate Three Perspectives

- **Compute-only:** ECS/ACK nodes, SAE instances, FC invocations/CU, ECI/ACS pod seconds.
- **Fully loaded cloud bill:** compute + ALB/NAT/EIP/CDT + RDS + OSS + NAS/disks/backups + ACR + SLS/ARMS + KMS/WAF + DR region.
- **Total Cost of Ownership (TCO):** fully loaded bill + operations, licenses, support, on-call, migration amortization, security ops, and DR drills.

Never compare **compute-only cloud** to **total data-center TCO** without stating scope. And never compare a promotional sale month post-migration against an ordinary pre-migration month and declare cloud inherently pricier.

### 15.2. Costs Normalized by Business Outcome

Illustrative comparison:

| Metric | Legacy (Before) | Alibaba Cloud (After) |
| --- | ---: | ---: |
| Fully loaded operational cost/month | $600 USD | $750 USD |
| Successful orders/month | 100,000 | 150,000 |
| Cost per successful order | **$0.0060 USD** | **$0.0050 USD** |
| Absolute total bill | Baseline | **+25%** |
| Unit cost per order | Baseline | **-16.7%** |

Calculation:

```text
Unit cost before = $600 / 100,000 = $0.0060 / successful order
Unit cost after  = $750 / 150,000 = $0.0050 / successful order

Raw cost delta   = ($750 - $600) / $600 = +25%
Unit cost delta  = ($0.0050 - $0.0060) / $0.0060 ≈ -16.7%
```

**Numbers are hypothetical.** Higher total spending is not necessarily bad if order volume grows faster—though **gross margin per order, SLOs, and error rates** must also be weighed alongside unit cost.

If errors drop successful order counts post-migration, unit cost can surge even if the compute bill stays flat. Always combine financial and business data.

### 15.3. Cost Delta by Product Group

| Cost Group | Pre-Migration | Post-Migration (Example Sources) | Investigation Questions |
| --- | --- | --- | --- |
| Compute | Bare-metal/VM licenses or old cloud | ECS node-hours, SAE, FC CUs, ACK fees | Are node counts/sizing right? |
| Database | DB licenses/servers | RDS compute/storage/backups/read replicas | Which replicas were added for HA? |
| Storage | NAS/SAN/local disks | OSS storage/requests, ESSD/NAS snapshots | Any redundant copies/versions? |
| Networking | MPLS/load balancers | ALB LCUs, EIP, NAT, CDT, inter-region transfer | Any unnecessary hairpinning/egress? |
| Observability | App log servers/APM | SLS ingest/index/retention, ARMS traces | Did debug logging inflate log volume? |
| Security | Firewalls, endpoint protection | WAF, Security Center, KMS, Cloud Config usage | Right policies and editions? |
| DR/Backup | Offsite tapes/storage | RDS backups, OSS replication, second region | Were RPO/RTO actually tested? |
| CI/CD | Build servers/tools | ACR, runners, GitOps controllers | Are deploy/canary resources lingering? |

**Do not omit** prior trial credits or discounts; separate discounts, savings plans, subscription amortization, and resource plans so prepaid amounts are not confused with actual consumption.

### 15.4. From Forecast to Finalized Bill

Per **Expenses and Costs – Cost Analysis** updated 09/2026:

- Cost Analysis pulls settled billing data and has **latency**; it is not real-time.
- Filterable by account, product, region, tag, billing item, instance, and period.
- Unbilled charges within an open cycle may be excluded; current totals can shift upon finalization.
- Cost allocation tags appear only after being enabled and applied to newly generated bills.
- Budget forecasts are advisory; **Budget Management alerts are not hard spending caps**.

**Control cadence:**

1. **Pre-cutover:** 30-day TCO forecast, assumptions, and plans/discounts.
2. **T+1/T+2:** inspect available bills, peak usage, and billing anomalies, accounting for billing lag.
3. **T+7:** compare normalized cost per successful order across products/billing items.
4. **T+30:** conclude after at least one representative cycle, adjusting for seasonality and campaigns.
5. **Cycle close:** use finalized bills/exports for financial reconciliation and variance logging.

Never shut down production merely because a dashboard has not refreshed right after a config edit—verify real usage and permissions first.

### 15.5. Cost Allocation Tags

Example taxonomy:

```text
project       = learning-shop
environment   = prod | staging | dev
service       = order-service | invoice-generator
team          = commerce | platform
cost-center   = cc-ops-01
migration-id  = MIG-2026-ALIBABA-009
owner         = commerce-sre
lifecycle     = persistent | temporary
```

In Expenses and Costs, **activate tag keys as cost allocation tags**; per 09/2026 docs, bills issued **before enabling a key are not retroactively re-allocated**. Shared infrastructure (ALB, NAT, shared ACK clusters, RDS) needs clear split rules rather than tagging only app pods and calling that complete TCO.

### 15.6. Time-Based Forecasting and Normalization

```text
Estimated_monthly_cloud_cost =
  Σ_hour(node_count_h × price_per_node_hour)
+ Σ_hour(cluster/control_plane_charges_h)
+ Σ_hour(service_instance_resource_seconds_h × unit_price)
+ RDS + OSS + ALB + NAT + CDT
+ backups + observability + security + DR

Cost_per_successful_order =
  relevant_fully_loaded_operational_cost
  / count(orders successfully committed and confirmed)

Performance_per_cost =
  successful_transactions_per_second
  / total_incremental_compute_and_platform_cost_per_second
```

Record assumptions: region/zone, billing cycle, reserved/subscription rates, storage classes, traffic mix, price updates, taxes, and discounts; never double-count egress for the same traffic flow.

## 16. Billing Anomalies: Diagnosing by Resource Type

### 16.1. Compute

- **ACK/ECS:** HPA scales down pods while ECS nodes remain up, continuing node-hour charges.
- **SAE:** minimum instances run all month; not every Java microservice scales to zero.
- **FC:** invocation retries, provisioned/minimum instances, cold/warm activity, and rising log volume.
- **ECI/ACS:** billable pod runtime, Pending/image pull time, provisioned/rounded specs rather than actual CPU used.
- **Blue/green/canary:** two versions left running side by side longer than planned.
- **DR warm standby:** Region B resources bill continuously even with zero user traffic.

### 16.2. Network and Storage

- NAT Gateway and CDT egress rise from apps calling Internet APIs or pulling public images.
- ALB/NLB LCU charges climb due to connection/traffic patterns, not just request count.
- RDS cross-region sync/backup copies and OSS CRR incur storage and transfer fees.
- OSS versioning/lifecycles retaining many versions, plus uncleaned backups/snapshots.
- Over-aggressive SLS ingest/retention/indexing and ARMS trace sampling.
- RDS class upsized due to connection storms or SQL regressions post-cutover.

### 16.3. Cost RCA Sample

```text
Event: Cost rose from $600 forecast -> $900 actual (hypothetical)
Time: 48 hours post-migration
Major billable deltas:
  + ACK ECS worker nodes: $150
  + NAT outbound traffic: $90
  + SLS ingest: $60

Root causes:
  - HPA scaled down pods, yet Cluster Autoscaler kept 2 nodes due to PDBs
  - Images pulled from public registry over NAT on every deployment
  - Debug logging left enabled after soak test

Actions:
  - Tune PDBs/autoscaler within HA bounds; verify nodes actually scale in
  - Use private registry/VPC endpoints appropriately
  - Set retention and log levels; keep required audit logs
  - Observe 7 days, verifying actual bill drops rather than just resource counts
```

This is a **hypothetical reasoning example**, not real events or prices. Never apply cost-cutting tweaks that break a pod's AZ fault tolerance.

## 17. Post-Migration Go/No-Go Board and Decision Authority

### 17.1. Status Colors and Actions

| Status | Condition | Decision |
| --- | --- | --- |
| **Pass** | All blocking gates pass; zero unacceptable risks remain | Complete cutover, enter hypercare |
| **Pass with waiver** | Non-blocking issue with clear owner/compensating control/deadline | Conditional sign-off with tracking |
| **Hold** | Incomplete results, unstable metrics, billing data pending | Freeze traffic expansion; gather missing evidence |
| **Fail** | Data errors, critical security violation, p95/error breaches, un-restorable backup | Pause or roll back/fix forward per runbook |

Authorized leads across **SRE/Application, Security, DBA/Data, and FinOps** must each sign their domain. No single team can unilaterally declare success because "it runs in the cloud now."

### 17.2. Incident Response Trigger Matrix

| Condition | Hypothetical Example | Safe Action |
| --- | --- | --- |
| API 5xx spikes | > 2% for 5 min under real load | Halt traffic expansion, inspect ARMS/ALB/RDS, roll back compatible app |
| p95 breaches budget | > 350 ms at 200 RPS (locked baseline) | Investigate DB/network/GC; do not scale blindly |
| Data mismatch | Confirmed order missing on new RDS | **Block write path**, inspect source/target, reconcile |
| Public RDS exposure | 3306 open to Internet unapproved | Contain SG/endpoint without breaking app unnecessarily |
| Exploitable critical vuln | Host/image/app actively exposed | Block go-live or require executive risk acceptance |
| Backup restore fails | Missing KMS key/permissions | Withhold sign-off on data recovery |
| Billing forecast breaches cap | Fully loaded cost/order exceeds threshold | Run financial RCA; never kill production mechanically |
| Missing monitoring data | ARMS/SLS missing traces/alarms | Hold if performance/security gates cannot be proven |

**Rollback does not mean automatic database rollback.** Once new transactions hit RDS/OSS, flipping DNS back to the old environment can lose orders or create split-brain. Separate **application rollback** from **data cutback** with write fencing and reconciliation.

### 17.3. Controlled Rollback / Cutback Steps

1. Record incident timestamp, last good point, migration revision, and user data received.
2. Pause promotions/CI/CD/GitOps auto-sync from pushing further changes.
3. If the bug is app-only and schema remains compatible, canary-roll back images/manifests.
4. If traffic must return to the old system, **fence writers on the new system** and establish authoritative data; never run two writable databases simultaneously.
5. Sync/reconcile new transactions, events, and OSS object changes per tested runbook.
6. Verify API 5xx, successful orders, payment idempotency, and invoice integrity.
7. Log actual RTO/RPO, cost impact, and lessons learned; return to go/no-go after fixing.

## 18. 72-Hour, 7-Day, and 30-Day Hypercare

A single T0 load/snapshot check does not prove stability over a full operating cycle. **Hypercare** is an intensified monitoring phase with explicit accountability:

| Suggested Milestone | Primary Focus | Outcome |
| --- | --- | --- |
| **T0–2 hours** | Smoke tests, error spikes, DB connections, IAM/network gates | Safe cutover |
| **T0–24 hours** | Real peak traffic, logs/traces, first nightly batches, backups | No hidden immediate post-cutover bugs |
| **T+72 hours** | Daily patterns, autoscaling, queue backlogs, DAST/baseline remediation | Key issues assigned to owners |
| **T+7 days** | Normalized performance/cost comparison, security re-scans, restore drills | Evidence-backed initial acceptance |
| **T+30 days** | Full billing/traffic cycle, unit costs, DR/SLO review | Final post-migration summary report |

These durations are **learning suggestions**; systems with monthly batches or quarterly peaks require longer observation. Assign dedicated on-call, escalation paths, and budget for logs/traces during hypercare.

### 18.1. Sample Dashboard

```text
Migration SLO Dashboard
  Traffic:
    Total RPS, successful orders, payment success, geo latency
  Performance:
    p50/p95/p99 per endpoint, 4xx/5xx, timeouts, trace errors
  Platform:
    ECS/ACK/SAE/FC utilization, scaling time, ALB healthy targets
  Data:
    RDS CPU/IOPS/lag, locks, connection saturation, backup age
  Security:
    Security Center critical/high findings, Cloud Config compliance,
    ActionTrail alerts, WAF blocks vs false positives
  FinOps:
    Actual vs budget, monthly forecast, cost per successful order,
    NAT/CDT, OSS, RDS, SLS/ARMS breakdown
  Recovery:
    Last restore test result, measured RTO/RPO, on-call owner
```

A dashboard without owners, thresholds, and actions has low operational value. Every chart needs an **owner and either an alert or review cadence**.

## 19. Comprehensive Lab Exercise: Accepting `learning-shop`

### 19.1. Lab Preparation

Use **authorized staging/test resources under your control**, never real customer data:

- Migrated `order-service` Spring Boot running on 2 ECS instances or 2–4 ACK pods behind ALB.
- Staging RDS MySQL with dummy order data, matching schemas and indexes.
- Private OSS bucket containing dummy invoice files.
- ARMS agent/probe or OpenTelemetry instrumentation, CloudMonitor metrics, and SLS logs working.
- PTS authorized to send load to the staging endpoint; Security Center/Cloud Config/ActionTrail ready per edition.
- Simulated costs or an authorized billing view (no need to spend real money just to practice the calculations).

### 19.2. Task A – Baseline and Smoke Test

1. Record revision, image digest, account/region, and current resources.
2. Establish old baseline: throughput, p95/p99, error rate, CPU/RDS, and business transactions.
3. Place a dummy order via API, read it back, inspect the RDS row, and verify the test OSS file.
4. Test tokens of two separate accounts; User A cannot read User B's order.
5. Lock acceptance gates into the sample report, marking assumptions clearly.

**Evidence:** test IDs, UTC timestamps, PII-redacted API statuses/bodies, actually committed order counts.

### 19.3. Task B – PTS Performance Test

1. Build an RPS load test plan from Section 6 for `order-service` and supporting APIs.
2. Warm up, measure 50/100/150/200 RPS; **stop immediately** if errors or stop conditions trip.
3. Save PTS report, achieved vs. requested RPS, p95/p99, failed calls.
4. Correlate ARMS traces, JVM heap/GC, CloudMonitor ALB/ECS, and RDS metrics.
5. Identify the first bottleneck and propose **one** measurable change (index, pool, node sizing).
6. Repeat the test with the **exact same plan** to prove improvement, or revert the change if worse.

**Evidence:** before/after at identical RPS, data, and request mix, with secret-free logs.

### 19.4. Task C – Security Review

1. Check SG/ALB: RDS 3306 closed to Internet; app backend accepts requests only from allowed sources.
2. Try accessing `/actuator/env` from an unauthorized source; must be blocked.
3. Try accessing another user's order with a test account; API must return no data.
4. Check OSS bucket privacy, HTTPS, encryption policy, and signed URL expiry.
5. Security Center: record vulnerabilities/baseline risks per edition, owners, and remediation.
6. Cloud Config: enable suitable SG/RDS/OSS rules; log results and detection-latency limits.
7. ActionTrail: confirm management events and data-event configuration where in scope.
8. Test restoring a backup into an isolated environment and verify keys/permissions.
9. Summarize remediated, open, and time-bound waived Critical/High findings.

**Evidence:** console exports/screenshots or event IDs with timestamps, finding types, resource IDs, owners, and remediation proof (no secrets exposed).

### 19.5. Task D – Cost

Assume the following table:

| Item | Estimated Monthly Cost (USD) | Source |
| --- | ---: | --- |
| ECS/ACK compute + management | 220 | Node hours/cluster |
| RDS compute/storage | 170 | Instance/storage |
| ALB/NAT/CDT | 80 | LCU/data transfer |
| OSS/storage/requests | 30 | Class/requests |
| SLS/ARMS/monitoring | 50 | Ingest/traces |
| Backup/security/DR allocation | 50 | Retention/standby |
| **Assumed Total** | **600** | Illustrative fully loaded |

These are **hypothetical USD numbers untied to live pricing** for learning math. Assume **100,000 successful orders**:

```text
Fully loaded cost/order = $600 / 100,000 = $0.006
Forecast if volume grows to 150,000 orders
and total cost rises to $750:
  Cost/order = $750 / 150,000 = $0.005
  Unit cost delta = -16.7%
```

Learner tasks:

1. Allocate shared ALB/RDS/NAT costs to `order-service` and `invoice-generator` using a transparent rule.
2. Compare compute-only vs. fully loaded.
3. Build base/peak/DR scenarios with varying instance counts; estimate incremental costs.
4. Configure Cost Allocation Tags, budgets, and alerts if an authorized lab account is available.
5. Once Bill Details arrive, log estimate-to-actual variance and reasons; **never claim Cost Analysis is real-time**.

### 19.6. Task E – Go/No-Go and Simulated Postmortem

Assume these results (learning data):

| Gate | Expected | Simulated Result | Status |
| --- | --- | --- | --- |
| API successful RPS | ≥ 200 | 205 | Pass |
| `POST /orders` p95 | ≤ 350 ms | 415 ms | **Fail** |
| Error rate | ≤ 0.5% | 0.3% | Pass |
| RDS exposure | Not public | Private endpoint only | Pass |
| Critical security findings | 0 unremediated/unwaived | 1 untriaged Critical finding | **Fail/Hold** |
| Backup restore | Pass | Not yet executed | **Hold** |
| Cost/order | ≤ $0.006 USD (illustrative) | $0.005 USD | Pass |

**Right decision:** **do not declare migration finished** just because cost/order looks good and total RPS passed. Fix p95 latency, triage the finding, and run the restore test; then re-run acceptance. If an exploitable data exposure exists, apply containment and authorized rollback/fix-forward.

### 19.7. Grading Rubric

| Competency | Passing Evidence |
| --- | --- |
| Baseline | Same traffic mix and load; version/schema/data volume documented |
| PTS | Proper RPS/VU choice, load plan, achieved TPS, and stop conditions |
| Telemetry | Correlates at least PTS + ARMS + one infrastructure metric |
| RDS/OSS | Checks data, latency, permissions, and backups |
| Security | Distinguishes RAM/SG/OSS/KMS, scans, Cloud Config, and ActionTrail |
| Cost | Fully loaded forecast, actual-vs-estimate, unit economics |
| Governance | Owners, evidence, waivers, and escalation |
| Rollback | Recognizes app rollback differs from database cutback |
| Conclusion | Go/no-go based strictly on pre-test thresholds, no guesswork |
| Safety | Zero stress/scans against unauthorized resources |

### 19.8. Self-Check Questions

1. Why do HTTP 200 and ECS `Running` fail to prove a successful migration?
2. Can you compare pre-migration p95 measured at the client with post-migration p95 measured inside a pod?
3. In PTS, how do RPS mode and VU mode differ in response when latency rises?
4. Why must achieved RPS and successful business TPS be reported separately?
5. Where should stress tests run, and what stop conditions are needed?
6. In Spring Boot, why can scaling up pods increase RDS connection errors?
7. Distinguish CloudMonitor CPU metrics from ARMS JDBC spans when tracking down a p95 regression.
8. Why does Cloud Config `Compliant` not prove code is free of SQL injection?
9. Does ActionTrail collect OSS data events by default?
10. When Security Center shows zero vulnerabilities, which onboarding/licensing conditions must be checked?
11. Why can an OSS `403` indicate a bucket policy, KMS key, or signed URL error rather than a missing object?
12. When restoring RDS PITR to an earlier timestamp, how do you avoid losing valid orders created afterward?
13. Can `cost/order` prove efficiency even when the total bill increases? Under what conditions?
14. Why never compare compute-only on one platform against fully loaded costs on another?
15. Do Cost Allocation Tags enabled after a bill is issued retroactively allocate old bills?
16. Does a budget alert replace a hard spending quota?
17. Does scaling down HPA replicas immediately cut ECS node charges?
18. When is an application rollback enough vs. requiring data reconciliation/cutback?
19. Can an untriaged Critical finding pass Go-live, and who holds decision authority?
20. Why monitor at least one full billing cycle and traffic peak post-migration?

## 20. Common Mistakes

**Mistake 1 – Signing off once the app returns 200.** Ignores peak traffic, security boundaries, data integrity, and costs.

**Mistake 2 – Load-testing the new platform with a different plan than old traffic.** Differing API mixes, caches, data, and geography invalidate comparisons.

**Mistake 3 – Using fixed VUs for unbounded Internet traffic.** Slow backends shrink sent RPS, hiding problems; use RPS mode where appropriate.

**Mistake 4 – Looking only at average latency.** p95/p99, timeouts, and business failures expose poor user experience.

**Mistake 5 – Firing stress tests at production without approval.** Can cause real outages, surprise bills, and side effects. Always scope, guard, and set stops.

**Mistake 6 – Blaming ECS CPU when SQL p95 spikes.** Use traces + DB metrics to isolate root causes before scaling.

**Mistake 7 – Making RDS public as a quick fix for connection errors.** Unacceptable network exposure; fix VPC, SG, endpoints, and roles.

**Mistake 8 – Assuming zero Security Center/Cloud Config alerts means safe.** They require proper scope, licenses/agents/rules and do not replace app security testing.

**Mistake 9 – Assuming ActionTrail logs every data-plane event automatically.** Data events are off by default; configure trails explicitly to audit OSS reads/writes.

**Mistake 10 – Enabling encryption and deleting KMS keys.** Without decrypt keys/permissions, encrypted backups/data become unusable.

**Mistake 11 – Treating a replica as a backup.** Logic bugs/accidental drops replicate to the target; maintain independent PITR/retention.

**Mistake 12 – Comparing total bills of two months with different order volumes.** Use normalized cost per successful outcome, matching seasonality and fee scope.

**Mistake 13 – Summing only ECS/FC charges and skipping NAT/CDT/RDS/SLS/backups.** Fully loaded models must include supporting services.

**Mistake 14 – Treating Budget Management as a hard spending cap.** Billing and alerts lag; combine ownership, policies, and quotas.

**Mistake 15 – Setting requests/limits too low to save money.** OOMs/CPU throttling degrade SLOs and order completion, raising unit cost.

**Mistake 16 – Pointing DNS back to the old system without reconciling data.** Creates dual writers and loses post-cutover transactions.

**Mistake 17 – Issuing waivers without owners or deadlines.** Endless security or SLO exceptions hollow out the acceptance contract.

**Mistake 18 – Skipping hypercare.** Memory leaks, nightly batches, delayed bills, and security drift often surface days later.

## 21. Official Alibaba Cloud References

Verify latest product versions, editions, regions, console instructions, and pricing policies before implementation. Links below help confirm capabilities at deployment time:

1. [PTS 3.0 – Technical guide for performance testing](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/product-overview/technical-guide-for-performance-testing) – test environments, RPS/VU models, mixed business sessions, and metrics.
2. [PTS – RPS and virtual user load modes](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/user-guide/pressure-model) – open/closed loads and target selection.
3. [PTS – Product overview](https://www.alibabacloud.com/help/en/pts/performance-test-pts-3-0/product-overview/pts-3-0-overview) – stress testing capabilities, reports, and JMeter.
4. [ARMS Application Monitoring – Application Overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/new-application-overview) – request counts, errors, latency, instance metrics.
5. [ARMS – Application topology and analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-overview) – slow SQL, GC, app events, and dependencies.
6. [Security Center – Baseline check overview](https://www.alibabacloud.com/help/en/security-center/user-guide/baseline-check/) – OS, databases, middleware, and edition restrictions.
7. [Security Center – Manage vulnerabilities](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities) – vulnerability triage and remediation.
8. [Security Center – Security check](https://www.alibabacloud.com/help/en/security-center/use-the-security-check-feature) – host scans and edition requirements.
9. [Cloud Config – What is Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config) – configuration changes, compliance, and remediation.
10. [Cloud Config – Rule definition and triggers](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation) – rules and limitations.
11. [Cloud Config – Compliance packages](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview) – network/data security templates.
12. [ActionTrail – What is ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) – 90-day management events, data events/trails.
13. [Expenses and Costs – Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) – data lag, cost dimensions, and forecasts.
14. [Expenses and Costs – Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) – how to enable and when bills are allocated.
15. [Expenses and Costs – Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) – actual/forecast alerts, estimate-to-actual.
16. [Expenses and Costs – Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) – amortized charges, subscriptions, and when data finalizes.
17. [Expenses and Costs – Financial units/cost centers](https://www.alibabacloud.com/help/en/user-center/cost-center-1) – allocating shared costs across teams/projects.
18. [Resource Management – Use tags to allocate costs](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) – tagging and owner mapping.
19. [Spring Boot – Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) – probes and endpoint protection.
20. [Spring Boot – Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) – liveness/readiness when running in containers.

**Closing message:** **migrations are accepted by evidence, not feelings**. A sound system on Alibaba Cloud must serve business workflows properly at expected load, avoid expanding the attack surface beyond policy, remain recoverable, and demonstrate transparent costs relative to business outcomes. Design performance, security, and cost gates together; never trade off a failing gate against the other two.
