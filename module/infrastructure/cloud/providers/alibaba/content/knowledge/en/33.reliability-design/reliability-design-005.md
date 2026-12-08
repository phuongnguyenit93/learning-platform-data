# DR Design for Network, Application, and Data Layers on Alibaba Cloud

## 1. Objectives and Scenario

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build, operate, and protect applications on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost control. In the **Reliability Design** chapter, the focus is maintaining continuity when a component, an Availability Zone (AZ), or an entire region suffers disruption.

The lesson **DR Design for Network, Application, and Data Layers** guides end-to-end **Disaster Recovery (DR)** design: users must reach a live entrypoint, standby-region applications must be ready, and data in that region must be **fresh enough, consistent, decryptable, and authorized to accept writes**. Simply having a data copy or a standby cluster does not constitute a working DR system.

After this lesson, learners will be able to:

1. Distinguish **High Availability (HA)**, **Disaster Recovery (DR)**, backups, multi-zone, and multi-region.
2. Define **failure domains**, RPO, RTO, minimum service levels, and failover/failback policies.
3. Design **network** DR using Global Traffic Manager (GTM) 3.0, ALB, VPC, CEN/VPC Peering, WAF, DNS, and health checks.
4. Design **application** DR for Java Spring Boot running on ECS/Auto Scaling or ACK/GitOps, addressing sessions, secrets, container images, and external dependencies.
5. Design **data** DR using RDS MySQL Multi-zone HA, DTS cross-region synchronization, RDS cross-region backups, OSS CRR/versioning, backup/PITR, and protection against logical errors.
6. Author **failover and failback** runbooks incorporating fencing, authoritative source selection, verification data, automation boundaries, and acceptance criteria.
7. Build realistic DR tests with RPO/RTO measurements, guardrails, alerting, and cost evaluation.

### 1.1. Running Scenario

An online retail system consists of:

- API `https://api.shop.example` and a **Spring Boot order-service** handling order creation and lookup.
- Application running on **ACK** or **ECS Auto Scaling** behind an **Application Load Balancer (ALB)**.
- Orders, payments, idempotency keys, and transactional outbox persisted in **ApsaraDB RDS MySQL**.
- Invoices/files stored in **Object Storage Service (OSS)**.
- External integrations: email, payment gateway, event/queue, and authentication system.

Normally, production runs in **Region A**, with **Region B** serving as standby. An incident may render Region A unable to receive traffic. Operations must shift users to Region B without creating duplicate orders, without allowing both regions to write to separate databases concurrently, without breaking links from orders to OSS invoices, and with the ability to return safely to Region A once stabilized.

**Scope:** reference architecture and instructional procedures. Region names, CIDRs, durations, replica counts, and resources in examples are hypothetical; verify service support, regions, quotas, and service plans before real deployment.

## 2. DR Fundamentals: How Does It Differ From HA?

**High Availability (HA)** minimizes disruption when a node, instance, or zone fails, typically favoring automated recovery within the same geographic region. **Disaster Recovery (DR)** restores business operations after major incidents: zone or regional outages, wide-area network disruptions, data-corrupting operator mistakes, or certain breaches/sabotage.

**Backups** let you select data from a point prior to an incident; **replication** maintains a relatively near-real-time copy, typically to shorten failover time. Asynchronous replication does not automatically protect against accidental deletions or ransomware because corrupted data replicates too. A snapshot is a point-in-time recovery artifact, not a running application at the standby site.

| Scenario | Multi-AZ HA | Cross-region DR | Backup/PITR |
| --- | --- | --- | --- |
| Single pod/ECS fails | Typically handled cleanly via redundancy | Regional cutover unnecessary | Not the primary defense |
| Single AZ lost | Handled if app and data span multiple AZs | Fallback path if HA falls short | Aids state recovery when needed |
| Entire region lost | Insufficient if all resources live there | **Primary defense** | Supplies recovery points in another region |
| SQL/app deletes wrong data | Logical error may replicate to standby | Cross-region replica may receive the error too | **Required** to select a pre-incident recovery point |
| Cloud credentials compromised | Insufficient | May also be compromised under shared permissions | Requires protected backups, IAM/KMS isolation, immutable retention |
| WAN between A and B severed | Intra-region HA can keep serving | Risks lag, network partition, split-brain | Preserves existing recovery points |

### 2.1. Failure Domains

A **failure domain** is the scope that can fail together from one root cause: process, VM, rack, AZ, region, account, interconnect, DNS, CI/CD, or KMS key. Never treat replicas across two Availability Zones as independent against full-region loss.

```text
Level 1: Process/Pod        -> restarts, readiness, graceful shutdown
Level 2: ECS/Host/Node      -> redundancy, Auto Scaling, node pools
Level 3: Availability Zone  -> multi-AZ ALB, app replicas, RDS HA
Level 4: Region             -> multi-region application + cross-region data
Level 5: Account/Identity   -> separated privileges, backup isolation, key governance
Level 6: Logical corruption -> versioning, retained backups, PITR, reconciliation
```

A cross-region architecture can still harbor a **single point of failure** if both regions rely on a single CI registry, a single Secrets Manager/KMS key unavailable in Region B, a stale database endpoint, an auth API existing only in Region A, or DNS lacking health checks.

## 3. RPO, RTO, SLO, and Recovery Budgets

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time. For example, target **RPO ≤ 5 minutes** for orders means the DR site must recover state sufficiently close to the outage; this is **not** a default DTS guarantee.
- **RTO (Recovery Time Objective):** maximum acceptable time from disruption until business operations resume at a defined level. For example, **RTO ≤ 60 minutes** must encompass detection, decision, data writer promotion, app startup, DNS/traffic shift, and post-checks.
- **SLO (Service Level Objective):** availability/latency/error targets during normal operation and post-DR; DR may operate in an approved **degraded mode** rather than enabling every feature.
- **Actual recovery point:** measured from the last transaction **committed at source and verified at destination** relative to failure time—never take "replication enabled" as proof.
- **Actual recovery time:** measured from impact onset until the business meets agreed criteria, not merely from when an operator clicks failover.

**Illustrative** RTO budget, not an Alibaba Cloud SLA:

| Phase | Budget |
| --- | ---: |
| Detect and diagnose incident | 10 min |
| Approve/fence write source, verify data | 10 min |
| Promote DB writer and configure dependencies | 15 min |
| Bring up app/ALB/GTM in B and steer traffic | 10 min |
| Business validation, monitoring, sign-off | 15 min |
| **Total target** | **60 min** |

If DNS resolvers cache stale records longer than TTL, replication lags badly, or multi-terabyte DB restores are required, actual RTO can blow past budget. Measure via drills rather than assuming targets are met automatically.

### 3.1. Prioritizing Services

| Function | Priority | Operable under limited DR? |
| --- | --- | --- |
| Browse catalog/products | High | Can use caches/OSS replicas if staleness is acceptable |
| Login/order lookup | High | Only when identity and DB read source are consistent with valid permissions |
| Create order / payment | Very high but high data risk | Enable only once **a single data writer** is ready; otherwise stay temporarily **read-only** |
| Issue invoices | Medium | Can be delayed with auditing; never generate duplicate invoices |
| Email/notifications | Lower | Queue and retry later while preserving idempotency |
| Reporting/BI | Reducible | Defer heavy batch jobs to preserve DR RDS capacity |

Do not apply identical RPO/RTO across every dataset; guaranteeing **zero duplicate orders** often outweighs keeping analytics dashboards real-time.

## 4. Selecting a Model: Multi-AZ, Pilot Light, Warm Standby, or Active-Active

### 4.1. Four Common Models

| Model | What lives in Region B? | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Backup/restore (cold)** | IaC, backups, keys, and build procedures | Lower cost | Long RTO; bound by resource restore times |
| **Pilot light** | Core foundational components, data backups/replicas; minimal compute | Balances cost and startup speed | Requires scale-out, capacity checks, and image availability |
| **Warm standby (active-passive)** | App and data in B run at reduced capacity; A is primary writer | Typically better RTO; simple single-writer control | Pays for standby resources; requires continuous sync |
| **Hot standby / active-active** | Substantial capacity in both A and B ready to serve traffic | Potentially low RTO | High cost; complex data consistency and split-brain risks |

**Default recommendation for transactional example:** **active-passive warm standby**: A handles normal writes while B maintains apps, artifacts, and near-current data, **enabling writes only after fencing A and confirming B as the source of truth**. Never portray **multi-region active-active with two independent writable MySQL instances** as simple; that requires explicit conflict-resolution architectures or distributed databases with matching consistency guarantees.

### 4.2. Multi-AZ HA Is the Foundation Before Cross-Region Investment

A production region typically includes:

- **Internet-facing ALB** configured with zones/vSwitches per edition and support.
- **ACK worker nodes** or **ECS Auto Scaling** spanning at least two AZs.
- **RDS MySQL High-availability/Multi-zone** per edition with primary/secondary in distinct zones; app automatically reconnects on primary/secondary switchovers.
- Compatible security groups, private subnets, NAT/egress, and workload resources.

Multi-zone does not eliminate all outages because routing, shared regional services, and logical database errors can still impact the entire region.

## 5. Two-Region DR Reference Diagram

### 5.1. Overall Architecture

```mermaid
flowchart TB
  User["Clients / Mobile / Partners"] --> DNS["Global Traffic Manager 3.0<br/>DNS health-based routing"]
  DNS -. "DNS answer: Region A" .-> ALBA["ALB + WAF in Region A"]
  DNS -. "DNS answer post-failover: Region B" .-> ALBB["ALB + WAF in Region B"]

  subgraph A["Region A — PRIMARY"]
    ALBA --> APPA["ACK/ECS order-service<br/>Multi-AZ"]
    APPA --> DB_A[("RDS MySQL primary + local HA")]
    APPA --> OSS_A[("OSS invoice bucket")]
    APPA --> EXT_A["Queue / identity / payment integration"]
  end

  subgraph B["Region B — WARM STANDBY"]
    ALBB --> APPB["ACK/ECS order-service<br/>Multi-AZ, DR mode"]
    APPB --> DB_B[("RDS MySQL DR destination")]
    APPB --> OSS_B[("OSS replicated bucket")]
    APPB --> EXT_B["DR-compatible dependencies"]
  end

  DB_A -->|"DTS async sync (if supported)"| DB_B
  OSS_A -->|"OSS CRR async"| OSS_B
  DB_A -->|"Data+log backup → cross-region backup"| BK["Retained recovery points"]
  BK -. "Restore when needed" .-> DB_B
  Images["Git + IaC / Container Registry replication"] -. "Same approved release" .-> APPA
  Images -. "Same approved release" .-> APPB
```

**Accurate interpretation:**

- **GTM 3.0 is a DNS service**, returning appropriate endpoints after health checks and policy evaluation; **it does not proxy HTTP requests**. Clients connect directly to the resolved region's ALB.
- **ALB/WAF deployments and configurations are per-region**; never assume WAF in Region A protects Region B's ALB.
- **RDS Multi-zone** handles AZ failures **within a region**, while the DR-region RDS (or DTS task) serves the **cross-region** strategy.
- **OSS CRR** replicates objects asynchronously; configure deletion rules, versioning, and replication permissions explicitly.
- **Cross-region backups** provide a recovery path when replicas are unusable or logically corrupted; backups are not active readers/writers serving live requests.
- **Region B** must hold independent networking, certificates, IAM, keys, registry images, secrets, DNS, and outbound connectivity to run when A is gone.

This diagram illustrates service relationships only; it does not represent guaranteed synchronous integration or fixed latency across all setups.

### 5.2. Standard Timeline Flow

```text
Normal operation:
  DNS/GTM -> ALB-A -> APP-A -> RDS-A (writable)
                              -> OSS-A
                              -> events/third parties
  A -> DTS -> RDS-B (standby; app writes blocked)
  A -> CRR -> OSS-B
  App-B deployed + tested, receiving no write traffic

Region A incident:
  Detect -> Incident Commander -> FENCE WRITES A
  -> compare DTS/CRR lag, select authoritative state
  -> promote RDS-B / open writer-B per product workflow
  -> enable DR app readiness / run independent checks
  -> GTM shifts endpoint to ALB-B
  -> smoke tests, canary traffic, verify business invariants
```

In some topologies, **fencing** A cleanly upon lost contact is impossible because A may still serve isolated clients. Design explicit **network partition** policies: prevent dual writable primaries via application/gateway/database write guards, traffic draining, and safety gates before promoting B. When unsure, pause the write path until operations confirms it is safe.

## 6. Network Layer: Global Traffic Manager, ALB, and Internet Flows

### 6.1. GTM 3.0 vs. ALB

| Component | Role in DR | What it does not do automatically |
| --- | --- | --- |
| **GTM 3.0** | DNS-level routing by health/priority/weight, primary/backup address pools | Does not proxy HTTP, hold sessions, or promote RDS |
| **ALB** | Intra-region HTTP(S) load balancing, backend health checks, TLS listeners | Does not create cross-region ALBs or replicate data |
| **WAF 3.0** | HTTP(S) ingress protection per onboarding model | Does not protect the standby endpoint unless onboarded |
| **Cloud DNS** | Domain/record management; GTM returns endpoints per policy | DNS updates do not force all clients to flush caches immediately |
| **Cloud Enterprise Network / VPC peering** | Private connectivity across VPCs/regions where needed | Does not update security groups/routes or replace replication logic |

Per GTM 3.0 documentation updated in 2026, the service provides ICMP/TCP/HTTP(S) health checks and routing policies including sequential, weighted, proximity, and round-robin. For warm standby with a single DB writer, favor **primary-backup routing** over splitting writes 50/50 across regions.

**Never treat GTM as a request-inspection gateway.** Between users and ALB, you still need TLS, WAF, appropriate Anti-DDoS, rate limits, and application authorization. When pairing CDN/ESA with GTM, design DNS chaining and origin health explicitly rather than assuming proxy chains.

### 6.2. Endpoint Configuration Procedure

1. Provision **ALB-A** and **ALB-B**, each with HTTPS listeners/certificates matching `api.shop.example`, backend server groups, and health checks.
2. Validate each region independently via test domains or matching `Host` headers without prematurely changing production DNS.
3. Configure GTM 3.0 **Access Domain**, **Address Pools** (Primary-A and Backup-B), **endpoints**, and health-check templates per console/region.
4. Choose a **sequential/primary-backup policy** favoring A. Keep B behind **manual activation** or health-gated availability for write APIs: never let GTM route transactions to B before RDS-B is authorized to write.
5. Bind the production domain per GTM procedures and verify supported CNAME/A records.
6. Test a **manual switch** in staging, query DNS answers across multiple resolvers, and confirm ALB-B receives real traffic.
7. Maintain a **manual failback** policy for stateful apps even if GTM supports automatic primary restoration on recovery.

### 6.3. Health Checks Must Look Beyond 200 OK

`/actuator/health/liveness` returning 200 proves only that the process is alive. Under DR, checkout traffic depends on **which database is the valid writer**, TLS status, authentication, and queue dependencies. Minimum layered design:

| Health check type | What it verifies | Usage |
| --- | --- | --- |
| **Liveness** | Is the process running? | Kubelet/host restarts; avoid calling heavy dependencies |
| **Readiness** | Can this region accept normal requests? | ALB/Service routing; checks essential dependencies |
| **DR write-ready** | Region holds writer token/lease, DB is writable, consistency gates pass | Block **write traffic** until satisfied |
| **Synthetic business transaction** | Login, idempotent dummy order creation, read-back, cleanup | Post-failover verification and user-facing RTO measurement |

Health checks suffer from **false positives** (returning 200 when DB fails) or **false negatives** (brief secondary blip marking a recoverable region down). Avoid returning 500 on health probes simply because an auxiliary service like email slows down if the app degrades gracefully. Also avoid running heavy DB queries every few seconds inside probes.

**Crucially:** while B acts as a read-only/unpromoted warm standby, B's health endpoint may report **readable** yet **not writable**. GTM policies must pair readiness signals with data-writer orchestration; checking bare HTTP 200 in B risks DNS automatically shifting write traffic onto a read-only database.

### 6.4. DNS TTL Is Not a Guaranteed Failover Time

Total time for users to switch regions depends on:

- GTM health check detection time (intervals and thresholds).
- Policy/endpoint availability update propagation.
- DNS TTL, resolver/ISP/client caches, and long-lived connections.
- Actual readiness of ALB-B/API-B and promoted database.
- Retry/reconnect behavior of mobile apps and partner SDKs.

2026 GTM FAQs note detection and record publication timings while emphasizing **Internet-wide DNS propagation timing cannot be guaranteed** due to ISP caching. Short TTLs **cannot force every client to drop cached IPs immediately**.

### 6.5. TLS, WAF, Source IPs, and DNS

- Issue/sync TLS certificates on both ALB-A and ALB-B and maintain renewal in the standby region.
- Configure WAF 3.0 on **both endpoints** consistently using your chosen cloud-native ALB or CNAME onboarding mode; do not mix modes without testing behavior.
- Align security policies, rate limits, webhook allowlists, forwarded headers/proxy trust, and access logging.
- Lock down DNS zones, accounts, and IAM changes; require review, auditing, and rollback plans for DNS edits.
- Partners enforcing static IP allowlists must receive standby endpoints/IPs or use private integrations; otherwise traffic will be blocked even after GTM cuts over.

## 7. Private Networking: VPC, CEN/Peering, Routes, and Egress

### 7.1. Two Regions Do Not Automatically Have Private Connectivity

VPCs are isolated by default, even within the same Alibaba Cloud account. If APP-B must reach private services in A during transition periods, evaluate:

- **VPC Peering Connection**: suits connecting a small number of VPCs with cross-region support where applicable; requires bidirectional routes and bandwidth configuration.
- **Cloud Enterprise Network (CEN)**: suits enterprise multi-VPC/multi-region networks; regional Transit Routers interconnect via inter-region links with route tables, bandwidth, and QoS.
- **VPN/Express Connect**: for linking on-premises/IDCs or external private networks.

For cross-region VPC peering and routed networks, **source and destination CIDRs must not overlap**, e.g.:

```text
Region A VPC-A: 10.20.0.0/16
  AZ-A1 app:   10.20.10.0/24
  AZ-A2 app:   10.20.11.0/24
  DB access:   RDS private endpoint

Region B VPC-B: 10.30.0.0/16
  AZ-B1 app:   10.30.10.0/24
  AZ-B2 app:   10.30.11.0/24
  DB access:   RDS-B private endpoint
```

These are **illustrative CIDRs**; verify zero overlap with corporate VPCs, IDCs, and partner networks.

### 7.2. Never Turn Cross-Region Links Into a Fatal Dependency

Common architectural flaw: deploying APP-B in B while B **queries RDS-A across CEN on every request**. When Region A fails, APP-B fails too even though ALB-B is up. True warm standby requires **essential data and dependencies locally in B**, or an approved degraded mode.

Verify:

1. APP-B connects to RDS-B's real private endpoint with valid CA certificates and DB credentials.
2. OSS-B, ACR/container images, and Secrets Manager/KMS have keys and permissions allowing B to operate without reaching A.
3. NAT Gateways, egress firewalls, service endpoints, and payment provider allowlists are provisioned in B.
4. Inter-VPC links carry replication/management traffic as needed, never making live checkout depend on A↔B connectivity.
5. Security groups, Network ACLs, routes, PrivateZone/internal DNS, and observability endpoints exist in B too, not solely in A.

### 7.3. Minimum Network Matrix

| Source | Destination | Protocol | Policy |
| --- | --- | --- | --- |
| Internet | GTM-resolved ALB-A/B | HTTPS 443 | Valid endpoints only |
| Regional ALB | Corresponding APP | Backend HTTP/TLS port | Allow via security group including health checks |
| APP-A | RDS-A | MySQL TLS 3306 | Allow from authorized workload sources |
| APP-B | RDS-B | MySQL TLS 3306 | Allow following DR role checks |
| DTS service | Source/destination DBs | Per DTS endpoint & engine | Least-privilege network rules per console |
| OSS replication role | Bucket A→B | OSS API | Scoped to specific buckets and keys |
| APP-B | RDS-A | Should not be a critical dependency | Never make every request in B depend on A |
| Administrator | Ops/cluster APIs | VPN/Bastion/scoped role | Never expose SSH/Kubernetes APIs publicly |
| APP/worker | Payment provider | HTTPS 443 | Contractual allowlists/egress |
| Any Internet source | RDS/Redis/actuator management | DB/admin ports | Deny |

This matrix expresses **logical policy**; implement rules in SGs, vSwitch NACLs, Cloud Firewall, NAT Firewall, endpoint policies, and appropriate accounts/regions. Never paste unverified health-checker IP ranges into production security groups.

## 8. Application Layer on ECS and ACK: Multi-AZ, Multi-Region

### 8.1. ECS and Auto Scaling

For Spring Boot running on ECS:

- Maintain **launch templates** or golden images with immutable versions, runtimes, Cloud Assistant, logging/monitoring, security hardening, and bootstrap logic.
- Configure **ECS Auto Scaling** with vSwitches across multiple AZs; check the **Distribution Balancing** policy, as the default **Priority** policy favors ordered AZs and does not guarantee even distribution.
- Attach Auto Scaling groups to appropriate ALB backend server groups; test scale-out when one AZ runs out of capacity.
- Store sessions/caches in shared services or use stateless tokens per your security model—never keep checkout state solely on local disks.
- Implement retries, timeouts, and pool recovery for RDS Multi-zone primary switchovers.
- Provision images/launch templates, vSwitches, quotas, and instance capacity in Region B; ECS instances in A do not automatically migrate across regions during disasters.

**Avoid relying solely on Spot Instances for critical DR capacity** without on-demand/dedicated fallbacks; during a regional disaster, surging demand can exhaust capacity in Zone B.

### 8.2. ACK and ACK One GitOps

For Kubernetes:

- Deploy **at least two worker AZs** per regional ACK cluster where supported.
- Apply `topologySpreadConstraints`, `PodDisruptionBudget`, readiness/liveness probes, and resource requests/limits.
- Provision a **separate ACK cluster in Region B**; never expect a regional cluster to self-heal into another region.
- Use **ACK One GitOps / Argo CD** to deploy reviewed manifests across clusters, managing image digests, namespaces, service accounts, and per-region configurations for A and B.
- Size HPA, Cluster Autoscaler, node pools, and quotas in B for **post-failover demand**, not standby idle load.
- Decouple data-plane failover from the GitOps controller: an unavailable controller in A must not stop B from serving. Maintain a plan to restore/redeploy controllers and Git credentials in B.

#### Example Manifest: Spreading Pods Across Cluster Zones

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 4
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: order-service
      containers:
        - name: order-service
          # Replace image and digest with real artifacts from the region-appropriate ACR.
          image: registry.example.invalid/shop/order-service:REPLACE_ME
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 15
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-service-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-service
```

**This YAML illustrates architectural structure**, and cannot deploy verbatim due to placeholder images and unprovisioned dependencies. `topologySpreadConstraints` takes effect only when nodes carry zone labels and have sufficient capacity, replicas, and quotas. `PodDisruptionBudget` primarily restricts **voluntary evictions** and **cannot guarantee survival** during full AZ/region outages; multiple Pods alone also do not keep RDS/OSS alive.

### 8.3. Container Registry and Artifact Replication

If Pods in B pull images from a **Container Registry (ACR)** hosted only in A, DR can stall on scale-out. Alibaba Cloud ACR supports **cross-region instance image replication** subject to edition, region, and plan rules.

- Replicate images by **identical digest** into a registry reachable in Region B—never rely on matching mutable tags alone.
- Verify image pull secrets, certificates, namespaces, registry VPC endpoints, and pull permissions in B.
- Sync SBOMs, image signatures, and policies if pipelines enforce supply-chain controls.
- Alert whenever a release is promoted in A while its digest has **not yet arrived** in B.
- For ECS JAR deployments, similarly mirror artifacts or maintain launch-ready images/templates in B.

### 8.4. Per-Region Spring Boot Configuration

**Configuration structure example** (no credentials embedded):

```yaml
# application-dr.yml (illustrative; endpoints and credentials injected at deploy)
spring:
  datasource:
    url: ${ORDER_DB_JDBC_URL}
    username: ${ORDER_DB_USER}
    password: ${ORDER_DB_PASSWORD}
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Load these variables from the **target region's** secret/config management—never commit passwords to Git. On failover, updating `ORDER_DB_JDBC_URL` is not enough: verify DB writability, CA certificates, pool reconnection, schema migration versions, feature flags, service discovery, and webhook callbacks.

An independent Region B should consume **versioned, tested configuration**, never relying on operators hand-editing files copied from ECS-A.

### 8.5. Application State and Event Queues

Frequently overlooked risks:

- **HTTP sessions:** stored on node A vanish on cutover; prefer stateless tokens or DR-aware session stores.
- **Cache/Redis/Tair:** never assume caches are authoritative state; B can warm caches on startup, yet avoid stale caches masking fresh writes.
- **Queued jobs:** tasks sending emails, deducting stock, capturing payments, or retrying webhooks may replay on failover; enforce idempotency keys and deduplication.
- **Cron jobs:** if both APP-A and APP-B run scheduled billing tasks concurrently, duplicate orders/charges occur; use leader election/leases/fencing or enable crons solely in the writer region.
- **Function Compute/serverless:** functions, triggers, event subscriptions, permissions, and DLQs are regional; deploy identically in B and test event sources.
- **Webhook callbacks:** payment/identity providers may enforce domain/IP allowlists; register Region B or front it with a contractually stable domain.

## 9. Data Layer: Designing RDS MySQL for HA and DR

### 9.1. RDS Multi-Zone HA Handles Intra-Region Outages

ApsaraDB RDS for MySQL offers editions supporting primary/secondary across multiple AZs. When the primary fails, RDS automatically switches to the secondary per edition mechanics. Applications must still **retry/reconnect** since existing connections close on switchover.

Do not conflate:

- **RDS HA standby:** dedicated primarily to failover, not automatically an application read replica.
- **RDS read-only instance:** serves read scaling with lag and separate routing; not automatically a DR write standby.
- **Cross-region DTS destination:** a database in another region receiving synced data that must be **manually promoted/redirected per procedure**.
- **Cross-region backup:** backup files copied to another region; requires **restoration** to produce a usable database rather than providing a ready writer.

### 9.2. Using DTS for Cross-Region Synchronization

**Data Transmission Service (DTS)** synchronizes data across supported links and engines. Between Region A RDS MySQL and Region B RDS MySQL:

1. Provision RDS-B and DTS network connectivity per engine/region compatibility.
2. Run DTS **full data synchronization** followed by **incremental synchronization** from source A to destination B.
3. Verify database names, account privileges, charsets/collations, unique keys, binlog formats/retention, DDL support, and syncable objects per DTS docs.
4. Monitor **replication delay, task health, unresolved errors**, and watermarks; never treat `Running` task status as proof of zero data loss.
5. Block **normal application writes to DB-B** during active-passive operation to avoid conflicts while DTS writes to B.
6. On failover, stop/fence writes on A, assess the last synced position, execute promotion/cutover per DTS/RDS procedures, and repoint app endpoints to B.
7. When A recovers, never blindly re-enable DTS A→B; establish reverse sync from B→A after preparing resync and resolving any diverged transactions.

Capabilities vary across RDS→RDS, self-managed→RDS, and RDS→self-managed links. Check **supported database/task types, regions, network paths, and privileges** when configuring.

### 9.3. Async DTS Has No Fixed RPO Guarantee

Example:

```text
14:02:00  order-100 COMMITTED on RDS-A
14:02:03  order-100 present on RDS-B
14:02:10  order-101 COMMITTED on RDS-A
14:02:11  Region A completely lost
14:02:11  last verified watermark in B = order-100

Data for order-101 may not be synced yet.
Actual data loss cannot be inferred simply from "DTS Running".
```

To measure lag continuously, write **heartbeat/watermark records** into DB-A along the normal write path and read them from DB-B with timestamps/sequences. Measure delay and always check actual state at failover. High-value flows can degrade to **read-only** until unsynced orders reconcile.

### 9.4. RDS Cross-Region Backups and PITR Are a Separate Path

RDS MySQL supports **cross-region backups** per region, edition, and specific conditions. Alibaba Cloud docs updated 2026-09-16 specify:

- **Disabled by default**; destination region and retention must be configured.
- Cross-region backups **copy from the default backup policy** rather than running an independent full-backup schedule.
- Cross-region log backup has separate options; logs may begin copying only from when enabled.
- For cloud-disk instances, restores have restrictions **restoring into a new instance in the target region**.
- Supported restore options and targets vary by engine, storage type, and TDE.

Backups restore state prior to accidental table drops or build DB-B without DTS, yet **restore times** can be long and rely on backup+log chains. Never call cross-region backups live replication or a ready writer.

**Protection against logical errors:** even when DTS syncs fast, a privileged `DELETE FROM orders` on A typically syncs straight to B. Recovering pre-DELETE state requires **data+log backups/PITR with adequate retention**, restoring into an isolated instance, and reconciling subsequent transactions.

### 9.5. When Is Active-Active Database Needed?

Consider it only when business requirements mandate concurrent multi-region writes backed by explicit **consistency, conflict resolution, idempotency, ID generation, distributed transactions, or consensus**. Two standard RDS MySQL instances linked by one-way DTS **do not become multi-primary**. Writing to both simultaneously risks primary key collisions, dropped events, corrupted totals, and double charging.

**Default for orders:** single-writer active-passive with authorized writer orchestration and fencing; when safety cannot be guaranteed, choose **read-only/degraded mode** over dual-region writes.

## 10. OSS CRR, Versioning, and Independent Backups

### 10.1. OSS CRR Protects Cross-Region Object Access

**OSS Cross-Region Replication (CRR)** replicates object creations, updates, and deletions **asynchronously** from bucket A to bucket B under same-account or cross-account policies. Configuration requires:

- Source/destination buckets in valid regions with a replication **RAM role**.
- Deciding whether to **replicate historical data** or new objects only.
- Choosing **copy deletion** behavior when the source lacks versioning.
- With versioning: deciding whether **delete markers** and **permanent version deletions** replicate.
- Checking storage classes, destination encryption keys, and SSE-KMS replication settings.
- Monitoring replication status/progress and lag; near-real-time never guarantees completion within seconds.

### 10.2. Watch Out for Deletions and Bad Overwrites

| Scenario | If CRR replicates deletions | If delete replication is off |
| --- | --- | --- |
| Accidental object delete in A | May delete/hide object in B | B may retain a copy |
| Overwrite object with bad data | **Can replicate bad data** | Bad data can still replicate because it is an update |
| Ransomware writes ciphertext in A | B may receive the ciphertext too | Disabling deletes **does not stop** overwrites |
| Permanent historical version delete | If permanent-delete replication is enabled, B loses versions too | B may keep destination versions |
| Region A outage | Destination holds synced objects | Must identify watermark and unsynced objects |

Therefore, for invoices and audit records, enable **OSS Versioning** and **backups with independent retention** to recover clean points in time. CRR provides fast DR read access, **not a replacement for backup/PITR**.

### 10.3. Invoice Availability Post-Failover

If RDS-B holds row `invoice_id=123` before `invoices/123.pdf` finishes replicating, API-B could return 404. Handle this via:

- Tracking `invoice_status=PENDING/READY` in the DB, serving downloads only once B confirms availability.
- Using a retry queue and **idempotent** worker to regenerate invoices from recovered transaction data where permitted.
- Verifying replication watermarks before opening object reads in B for critical workflows.
- Distinguishing **true 404s** from **replication lag** so users never see invoices "permanently vanish."

Never redirect all B requests back to bucket A during a disaster—doing so keeps site B tethered to the failed region.

### 10.4. KMS and Backups in Both Regions

- OSS objects encrypted with SSE-KMS need matching regional key policies; ciphertext backups without accessible keys cannot be restored.
- RDS backups/disks/TDE and encrypted ECS snapshots depend on per-service keys.
- To guard against account compromise, consider separation of duties, cross-account backup copies, and immutable retention where supported.
- Test actual **restores**, not just replication statuses; DR principals must be able to read and verify restored contents.

## 11. Consistency Across Databases, Object Storage, and Events

A distributed system can sync each product individually yet arrive at an **inconsistent cross-service state**. For example, DB-B has an invoice confirmation event before OSS-B has the file, or a payment webhook processed in A never delivered its notification to B.

### 11.1. Transactional Outbox Pattern

On RDS-A, write the order and outbox row inside the same transaction:

```sql
BEGIN;
INSERT INTO orders(id, customer_id, status)
VALUES (:order_id, :customer_id, 'PENDING');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload_json);
COMMIT;
```

A worker reads the outbox, publishes events to the queue, and marks them dispatched safely. On failover:

- If RDS-B **received the commit**, both order and outbox event persist together.
- Worker B may re-send an event already sent by A before being marked; consumers must be **idempotent** on `event_id`.
- If the commit never reached B, the order may fall inside the RPO window; reconcile with gateways/payment providers before telling users an order never existed.
- External payment charges can succeed even when A's DB commit missed B. Never re-charge solely because B lacks the order record.

**Saga/compensation** fits workflows spanning payments, inventory, invoicing, and notifications. Persist **idempotency keys**, business states, and build post-DR reconciliation tools.

### 11.2. Single Writer and Fencing

**Fencing** means **preventing the old writer from continuing writes** once a new writer is elected. Updating DNS alone is insufficient because:

- Clients hold cached ALB-A IPs or active TCP connections.
- Batch jobs/crons in A may keep writing.
- Unstopped DTS or app A can inject conflicting writes when connectivity flickers.
- Network partitions can fool operator B into thinking A is dead while A still serves a subset of clients.

Design controls: pause write traffic routes, revoke old app writer credentials/network paths, scale down old writer workers, promote DB-B per runbook, and enforce leases/epochs/fencing tokens where supported. **Never rely solely on an environment variable `PRIMARY_REGION=B`** when both sites could hold stale values and write concurrently.

### 11.3. Defining the Source of Truth and Acceptable Data Loss

During failover, record:

| Asset | Signals to inspect |
| --- | --- |
| RDS | DTS task status, last synchronized position, schema version, missing transactions |
| OSS | CRR progress and latest replicated objects/versions |
| Queue/event | Last consumed offset/ack, DLQ, duplicate window |
| Payment | External transaction IDs, idempotency keys, gateway statuses |
| Config/secrets | Synced revisions/rotations and KMS keys in B |
| App | Image digest, feature flags, DB role, acceptance tests |

Do not collapse all "latest timestamps" into one single RPO if sources sync at different speeds. Define a **consistency budget**: specify which transactions must wait or reconcile before re-enabling writes.

## 12. Failover Runbook: Region A → Region B

### 12.1. Pre-Disaster Prerequisites

A runbook works only if prepared beforehand:

1. VPC-B, vSwitches, SGs, DNS, ALB-B, WAF-B, certificates, and network egress.
2. ECS/ACK-B or manifests/launch templates on matching releases, with reachable artifacts/images.
3. RDS-B populated via appropriate sync/backup policies and authorized DB users/secrets.
4. OSS-B CRR/versioning/backups, KMS keys, and read/write permissions.
5. GTM primary/backup policies, endpoint health checks, and manual override/failback procedures.
6. Observability (ARMS/CloudMonitor/SLS/ActionTrail) in B operating independently of A.
7. Fencing rules and complete inventory of writers: APIs, crons, workers, event functions, admin scripts.
8. On-call roster, incident commander, approvers, contact lists, and communication channels outside Region A.
9. Business-approved RPO/RTO matrix and temporary read-only fallback plan.
10. Prior drills using synthetic data to validate exact permissions needed at every step.

### 12.2. Gated Execution Sequence

```mermaid
flowchart TD
  Detect["GTM/ARMS/CloudMonitor alert"] --> Declare{"Incident warrants DR?"}
  Declare -->|Not yet| Triage["Triage / keep intra-region HA"]
  Declare -->|Yes| Freeze["Incident commander: freeze changes"]
  Freeze --> Fence["FENCE old writers in A / block write paths"]
  Fence --> Data["Verify DTS/CRR/backups & last known good"]
  Data --> Risk{"Data freshness + consistency within budget?"}
  Risk -->|No| Degraded["Read-only / recovery + reconciliation"]
  Risk -->|Yes| Promote["Promote RDS-B / grant write-B"]
  Degraded --> Promote
  Promote --> AppReady["Bring up order-service B / dependency checks"]
  AppReady --> Health{"Write-ready + synthetic checkout pass?"}
  Health -->|No| Hold["Hold traffic, remediate, prevent dual-write"]
  Health -->|Yes| Switch["GTM route → ALB-B"]
  Switch --> Observe["Monitor traffic / errors / data / RTO"]
  Observe --> Accept["Declare DR service restored"]
```

**Step 0 — Declare incident and assign roles.** Distinguish single-AZ faults (handled by HA) from genuine regional failures. If caused by a bad deploy or logical data corruption, **Region B replicas likely carry the same fault**—never cut over blindly.

**Step 1 — Freeze releases and protect data.** Halt DDL/backfills, CI/CD auto-promotions, and side-effecting jobs. Record T0 (UTC), health states, API error budgets, and data status.

**Step 2 — Fence writers in A.** Block write traffic or revoke writer capabilities via prepared controls. If A is unreachable to confirm, follow approved **split-brain prevention** policy with authorized sign-off. Never allow A and B to write to separate RDS instances simultaneously.

**Step 3 — Inspect B's data.** Check DTS watermarks, RDS schema, OSS CRR status, queues/events, keys, and backups. Record estimated/observed data-loss windows and the external payment reconciliation plan.

**Step 4 — Promote DB writer.** Execute promotion/cutover per DTS/RDS procedures validated in staging. Run read/write SQL with **test data** on RDS-B, confirming private-endpoint connectivity, MySQL TLS, and clean connection handling.

**Step 5 — Open application-B.** Enable idempotent workers, check cron/leader election, readiness, registry digests, feature flags, secrets, and run cleanable synthetic transactions. Open business flows only once data and dependencies clear gates.

**Step 6 — Switch traffic.** Apply configured GTM/manual switchover policies. Check DNS resolution across multiple recursive resolvers alongside ALB-B traffic, WAF security, 4xx/5xx, and connection retries. Weighted ramping can be used if deployment and consistency models permit; under single-writer, never send write traffic to B before fencing A.

**Step 7 — Post-verification.** Reconcile orders, payment statuses, inventory, invoices, outboxes, queue lag, and live traffic. Record the timestamp when the service hits SLO/degraded SLO to compute RTO, and calculate RPO from commit/sync watermarks.

**Step 8 — Communicate and archive evidence.** Log the incident timeline, execution IDs, change tickets, DNS updates, and data items needing reconciliation. Never claim "0 data loss" without verification.

### 12.3. Go/No-Go Checklist Before Enabling Write Traffic

| Condition | Satisfied when |
| --- | --- |
| Single writer | Primary A is fenced or single-writer enforcement is guaranteed |
| RDS-B ready | Writable per policy, schema matches, query/synthetic transaction passes |
| Acceptable data loss | Observed RPO and unsynced transactions are accounted for/handled |
| OSS-B | Minimum required objects exist or an approved degraded flow handles gaps |
| App-B | Verified image digest, configs, secrets, health checks, and required capacity |
| External systems | Payment/identity/webhook/queue integrations work in B without double-processing |
| ALB/WAF/TLS | Port 443 valid, certs accurate, WAF rules and allowlists checked |
| GTM | Endpoint B ready and A properly drained from DNS |
| Monitoring | Team actively watching business errors, replication, latency, and security |
| Approval | Incident commander and data owner sign off per severity |

If data consistency checks fail, **do not enable order-creation APIs**. Serve read-only or maintenance responses per designed UX instead.

## 13. Failback Runbook: Region B → Region A

**Failback is harder than failover** because after serving traffic, B now holds new authoritative writes. Never let Region A coming back online trigger an automatic GTM snap-back and re-enable writer-A.

Safe sequence:

1. **Keep Region B as the authoritative writer** until cutover is explicitly scheduled.
2. Restore Region A's infrastructure and verify security, root-cause fix, keys/secrets, app versions, and dependencies.
3. **Sync data from B back to A** via DTS/restore/reconciliation in the **new direction**. Never assume the old A→B DTS task reverses automatically or merges diverged writes.
4. Confirm RDS-A aligns with B across schemas and post-failover transactions; verify OSS B→A object sync, events/queues, invoices, and external payment IDs.
5. Schedule a **maintenance/cutover window**; stop or fence writer-B via agreed controls and wait for final sync drain.
6. Promote A to writer **only after** B stops accepting writes. Run synthetic business checks in A.
7. Shift GTM traffic cleanly while tracking DNS/cache bleed; avoid dual writers from lingering DNS caches.
8. Re-establish A→B sync in the fresh direction after validation, returning B to warm standby.
9. Document RPO/RTO, root causes, IAM/route/DNS adjustments, and playbook updates.

**Warning:** if both A and B accepted writes during a split network event, analyze conflicts using transaction IDs, business idempotency keys, and external side effects. **Never run an ad-hoc script "merging both orders tables"** without formal consistency rules and authorization. You may need to halt writes, investigate, and repair records individually.

## 14. Monitoring and SLOs: What Gets Measured Gets Managed

### 14.1. Signals by Layer

| Layer | Alibaba Cloud tools/signals | Question to answer |
| --- | --- | --- |
| DNS/entry | GTM health status, DNS logs, multi-region synthetic probes | Are users still reaching the right endpoint? |
| ALB/WAF | ALB backend health, requests/5xx, WAF logs | Is Region B's ingress healthy and properly protected? |
| APP ECS/ACK | ARMS traces, CloudMonitor CPU/memory, pod health, HPA | Are apps receiving requests and serving accurately? |
| RDS | RDS CPU/IOPS, connections, errors/slow SQL, DTS delay | Is DB-B fresh, unlagged, and writable? |
| OSS | CRR progress, replication notifications, bucket access logs | Have required objects arrived in B? |
| Event/queue | Consumer lag, DLQ, retries/duplicates, outbox age | Are side effects firing cleanly without duplicates? |
| IAM/KMS | ActionTrail, RAM policy drift, decrypt failures | Does Region B have valid permissions and working keys? |
| DR operations | Runbook executions, alert acknowledgments, test restore logs | Are procedures owned and actually completing? |

### 14.2. Alerts Must Drive Action

- **GTM-A unhealthy** exceeding detection thresholds or failing across multiple probe vantage points simultaneously.
- **RDS DTS task error/lag** exceeding the RPO budget even while APP-A appears healthy.
- **OSS CRR replication backlog** rising; destination bucket missing objects beyond lag budget.
- **ALB-B shows 0 healthy targets** while configured as required warm standby.
- **Image released in A while ACR-B lacks the matching digest**.
- **RDS-B key/role permissions broken** or DR certificates/secrets nearing expiration.
- **Latest backup/PITR recovery point** stale, or failed backup/restore drills.
- **Kubernetes scheduled/batch jobs running concurrently in both A and B** for the same workflow.
- **GTM auto-failback** attempting to shift write traffic back to A while B remains writer.

Define alert owners, severities, escalation paths, false-positive controls, and cooldowns; if every alert triggered auto-failover, the system would **flap continuously** across regions whenever a dependency blipped.

## 15. Bounded Automation: What Should and Should Not Be Automated?

Use **CloudOps Orchestration Service (OOS)**, ACK One GitOps, EventBridge, CloudMonitor alarms, and pipelines to automate **safe, reversible steps**.

**Automate:**

- Scheduled readiness and synthetic transaction checks in Region B.
- Verification of IaC drift, image digests, health/metrics, and DNS/probe outputs.
- Collecting DTS/CRR status, KMS key health, backup recency, and alert bundles.
- Creating incident/OpsItems with evidence and paging on-call engineers.
- Scaling standby compute to pre-tested baselines and validating versions/capacity.
- Running DR smoke tests that **never create real financial transactions**.

**Require approval/manual gates** under single-writer models:

- Declaring primary A truly lost when telemetry is incomplete.
- Selecting the authoritative data writer and accepting RPO data loss.
- Promoting RDS-B and revoking write capabilities on A.
- Switching production DNS routing while APP-B lacks verified business readiness.
- Failing back while B holds new writes, or restoring databases impacting transactions.

Network partitions are treacherous because both regions can believe the other died. **Never auto-enable writes in B solely from an alarm timing out on A.** Fully automated cross-region writable failover requires databases and fencing/consensus protocols purpose-built for it.

## 16. Security, Compliance, and Cost of DR Architecture

### 16.1. Aligning Security Across Regions

- Separate **RAM/STS roles** per app and environment; tightly restrict who can mutate DNS/GTM and promote DBs.
- Manage **KMS** keys per region with strict lifecycle governance; never delete or disable keys protecting encrypted OSS objects, RDS backups, or ECS snapshots.
- Ensure **secret rotation** reaches B; never store secrets solely on ECS-A files or CI runners locked to A.
- Verify **WAF/ALB Security Policies**, TLS certificates, private links, SGs, and egress filters in B.
- Configure **ActionTrail/SLS auditing** for OOS, DTS, GTM, RAM, RDS, and bucket changes, protecting retention and delete permissions.
- **Data residency**: cross-region replication/backups may move user data across legal jurisdictions; verify applicable agreements and laws.
- **Cross-account DR** shrinks blast radius against account compromises at the expense of cross-account IAM/OSS/RAM, KMS permissions, and billing complexity.

**"Secure DR" testing** covers protection alongside recovery: exposing `/admin` publicly on B's endpoint due to rushed failover steps creates a brand-new security incident.

### 16.2. Costs and Trade-Offs

| Component | Primary costs | Risk if over-optimized |
| --- | --- | --- |
| GTM 3.0 | Instances, health checks, traffic management per edition/plan | Missing health-based routing or slow DNS RTO |
| ALB/WAF/Anti-DDoS in B | LCUs, bandwidth, WAF rules, requests per edition | Endpoint B lacks capacity or protection |
| ECS/ACK B | Standby compute, EIP/NAT, node pools, cluster control | Cannot scale once 100% traffic shifts to B |
| RDS-B + DTS | RDS storage/compute, DTS tasks, cross-region data transfer | Lag spikes; missing up-to-date writer |
| RDS cross-region backup | Backup storage, copy/restore, transfer | No out-of-region PITR or restores miss RTO |
| OSS CRR/versioning | Storage in B, API requests, replication traffic, RTC if enabled | Objects missing in B or history deleted |
| ACR image replication | Registry storage, cross-region sync/network | App-B fails to pull images during recovery |
| CEN/Peering/VPN | Cross-region bandwidth/processing, network egress | Replication chokes or management links drop |
| Audit/metrics/drills | SLS, ARMS, CloudMonitor, synthetic tests | Silent DR rot goes undetected until an actual outage |

**Avoid hardcoding fixed prices:** pricing varies by region, volume, edition, and billing model. Budget across at least three states: normal (A + warm B), failover (B at full capacity), and failback (temporary overlap in both A and B for resync/testing).

### 16.3. Cold vs. Warm vs. Hot When Budgeting

Two guiding questions:

1. **How long can the business tolerate an outage?** Hours/days may suit cold restore for non-transactional workloads. Fast checkout recovery warrants warm/hot standby.
2. **How much data loss is acceptable?** Very low RPO demands continuous replication and consistency controls. Yet replication alone **never protects against logical bugs**—backups remain essential.

For smaller teams, solid intra-region multi-AZ HA paired with tested cross-region backups/PITR often delivers far more reliability than a complex dual-region active-active setup lacking mature IAM, monitoring, and runbooks.

## 17. Lab Exercise: Designing DR for an Ordering Platform

### 17.1. Problem Statement

Design DR for an online store on Alibaba Cloud with **hypothetical** parameters:

- **Region A**: Spring Boot APP on ACK (4 replicas across 2 AZs), HTTPS ALB, RDS MySQL HA, OSS bucket `shop-invoices-a`.
- **Region B**: provisionable ACK/ECS warm standby, ALB, RDS MySQL, OSS `shop-invoices-b`, and DNS/GTM for `api.shop.example`.
- Target order RPO: **≤ 5 minutes**; target order-creation API RTO: **≤ 60 minutes**.
- Logical errors/accidental deletes must restore **pre-incident** data independently of replication lag.
- Zero **double charges** or **duplicate orders** across failover.
- Use synthetic test data only; never trigger failover in live production.

### 17.2. Part A — Diagrams and Failure Domains

Draw two diagrams:

1. **Normal:** GTM → ALB-A → APP-A → RDS-A/OSS-A, with DTS and CRR to B plus retained backups/PITR.
2. **DR mode:** GTM → ALB-B → APP-B → RDS-B/OSS-B, with B crons/workers validly enabled and A fenced from writes.

Label **regional** components: VPC, SGs, routes, ALB, WAF, keys, credentials, image registries, data sync, and external callbacks. Identify at least three remaining single points of failure.

### 17.3. Part B — RPO/RTO Table

| Flow | Target RPO | Target RTO | Measurement evidence |
| --- | --- | --- | --- |
| Create order | ≤ 5 minutes | ≤ 60 minutes | Commit watermark present in RDS-B; API transaction test |
| Read invoice | Owner-defined | Owner-defined | CRR object availability/GET + checksum |
| Send notification | Reprocessable with deduplication | Delay tolerable | Outbox/queue last ACK, idempotent delivery |
| Read catalog | Valid cache acceptable | Faster than create order | CDN/cache freshness + API |
| Restore deleted order | Pre-error recovery point | Per business runbook | PITR into isolated instance + reconciliation |

Target columns two and three are requirements only; learners must record **actual measured results** from timestamps and evidence rather than copying targets.

### 17.4. Part C — Network Scenario

1. Define GTM address pools A/B, primary-backup policy, and health-check types.
2. Explain why GTM **does not proxy** traffic and why TTL does not guarantee simultaneous client switching.
3. Design ALB/WAF/TLS in B alongside the SG/route/VPC matrix.
4. Simulate ALB-A unhealthy in staging or swap test endpoints; observe DNS answers and confirm ALB-B receives requests.
5. Verify **zero runtime calls** from APP-B back to RDS-A or bucket A.

### 17.5. Part D — Application Scenario

1. Deploy `order-service` v1 across two test clusters/platforms using identical image digests and region-specific DR configs.
2. Configure multi-AZ `topologySpreadConstraints`/health probes and confirm replicas span two zones.
3. Confirm ACR images pull cleanly in Region B while A is unreachable.
4. Validate DB credentials, KMS/secrets, service-to-service auth, and payment/webhook allowlists.
5. Design **read-only/degraded mode** when RDS-B is not yet promoted.
6. Write a cron/worker/queue checklist preventing duplicate side effects.

### 17.6. Part E — Data Scenario

1. Write RDS-A commit watermarks or synthetic orders with sequential IDs and timestamps.
2. Inspect the DTS task and matching rows in B; quantify the data-loss window if A fails before an order syncs.
3. Upload a synthetic object to OSS-A, observe CRR to B, test a **delete-marker** on a test bucket per configured policy, and recover via versioning/backup.
4. Author an RDS-B promotion and A fencing runbook (run **simulations or actions only in authorized labs**).
5. Simulate a logical error in the test DB, restore into an **isolated instance**, and reconcile data created after the restore point.
6. Document reconciliation steps for payment transaction IDs, outbox event IDs, and invoice object keys to prevent duplicates or gaps.

### 17.7. Part F — Drill and Post-Verification

Construct the timeline:

```text
T0:     Staging incident declared
T1:     Region-A/ALB-A outage confirmed
T2:     Writers in A fenced
T3:     DB-B/OSS-B watermarks locked
T4:     DB-B promoted / write-capable APP-B enabled
T5:     GTM endpoint switched; app B receives user traffic
T6:     Synthetic order/GET invoice pass; approver signs off
Observed RTO: T6 - T0
Observed RPO: T0 - timestamp of last verified recovered commit,
              explained per data source
```

**Note:** the RPO formula above illustrates taking a time delta. When T0 marks alert firing rather than true write cessation, pinpoint the exact failure timestamp; use source-of-truth logs/watermarks if sources use differing timestamps or skewed clocks.

### 17.8. Evaluation Criteria

| Area | Pass when |
| --- | --- |
| HA vs. DR | Correctly distinguishes multi-AZ vs. multi-region and logical errors |
| Network layer | DNS-level GTM, ALB/WAF in both A/B, accurate readiness health checks |
| Private network | Clean VPC/CIDR/route/CEN/SG layout with zero runtime dependency on A while B serves |
| Application layer | Multi-AZ ECS/ACK, image replication, session/worker idempotency |
| Data | Distinct roles for RDS Multi-zone, DTS cross-region, OSS CRR, and backup/PITR |
| Write safety | Fencing, single authoritative writer, split-brain prevention |
| RPO/RTO | Uses watermarks, timestamps, and real measurements rather than "enabled" flags |
| Failback | Covers B→A sync and controlled cutover after B accepts writes |
| Logical error recovery | Uses historical restore points and reconciliation rather than replicas alone |
| Security | Complete RAM/KMS, WAF/TLS/secrets/certs in B |
| Operations | Alerts, incident owners, gates, checklists, and evidence |
| Cost | Compares cold/warm/hot plus network/data/standby costs |

### 17.9. Self-Check Questions

1. How do multi-AZ HA and multi-region DR differ by failure domain?
2. Does GTM 3.0 proxy HTTP requests? How does DNS TTL affect failover?
3. Why is having ALB-B and APP-B while keeping the DB in A an incomplete DR design?
4. How do an RDS Multi-zone standby and a DTS cross-region destination differ in failover and lag?
5. Does a DTS task in `Running` status guarantee near-zero RPO?
6. Why must writer A be fenced before promoting B?
7. What happens if some clients hold onto old IPs after GTM returns the new endpoint?
8. How can OSS CRR propagate deletions/overwrites, and how do versioning and backups complement it?
9. When DB-B holds an invoice record whose OSS-B object hasn't arrived yet, how should the API respond?
10. Why do schema migrations across A/B require versioning and compatibility gates?
11. Are container images sharing the same tag in A and B guaranteed identical? What should you check instead?
12. Does `PodDisruptionBudget` protect against losing an entire Availability Zone?
13. What risk arises if app-B runs invoice-generating crons before A is fenced?
14. During failback, why can't you simply turn the old A→B DTS sync back on?
15. How do cross-region RDS backups differ from DTS regarding RTO and logical corruption?
16. Which RPO/RTO values can be measured from DTS watermarks, DNS checks, and app smoke tests?
17. Why must KMS keys and TLS certificates already exist in B beforehand?
18. When is read-only DR mode safer than opening writes immediately?
19. What costs arise when running warm standby and shifting 100% traffic to B?
20. Does a DR drill reporting "DNS switched" suffice to prove business recovery?

## 18. Common Mistakes and How to Avoid Them

**Mistake 1 – "Multi-AZ is cross-region DR."** Multi-AZ handles intra-region zone failures; full region outages require resources and data in another region.

**Mistake 2 – "GTM returning ALB-B means the system has recovered."** GTM controls DNS only. Without a promoted RDS-B writer and healthy app-B, requests still fail or corrupt data.

**Mistake 3 – "With a 30-second TTL, every user fails over in 30 seconds."** Resolver/ISP/client caches and persistent connections introduce varying real-world delays.

**Mistake 4 – "DTS sync means zero lost transactions."** Asynchronous cross-region sync incurs lag; measure and accept actual RPO.

**Mistake 5 – "Enable automatic DNS failover first, decide on DB later."** Sending checkout/write traffic to B before a writer is ready causes 5xx errors or data inconsistencies. Gate routing behind data-readiness health checks and approvals.

**Mistake 6 – "Two RDS MySQL instances can both accept writes and merge later."** Without distributed consistency/conflict resolution, this breeds split-brain, duplicate orders/charges, and diverged state.

**Mistake 7 – "CRR/DB replicas replace backups."** Accidental deletes and corrupted data replicate; maintain independent backups/PITR and retention.

**Mistake 8 – "ACK cluster B can just pull images from registry A."** A Region A outage can break image pulls and scale-out in B; set up artifact replication and digest checks.

**Mistake 9 – "Having app-B is enough."** Secrets, KMS, TLS, identity, payment callbacks, queues, crons, and API allowlists must all function in B too.

**Mistake 10 – "Auto-switching GTM back when A recovers is convenient."** Once B has accepted writes, A is stale; failback requires reverse sync and controlled fencing.

**Mistake 11 – "Readiness just needs the process to return 200."** Write endpoints must distinguish DB writer readiness, identity, and critical dependencies.

**Mistake 12 – "No drills needed because backups/replicas exist."** Only restore drills and end-to-end failover tests prove networking, permissions, data, RTO/RPO, and user journeys work.

## 19. Official Alibaba Cloud References

Features, editions, regional availability, pricing, cross-region terms, and console flows evolve over time. Always verify docs for your exact account, region, engine, and edition before production deployment:

1. [GTM 3.0 – What is Global Traffic Manager?](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction): DNS-level traffic routing, health checks, and failover.
2. [GTM 3.0 – Primary/backup DR getting started](https://www.alibabacloud.com/help/en/dns/gtm3-domain-name-instance-configuration-process): address pools and primary/backup setup.
3. [GTM 3.0 – FAQ](https://www.alibabacloud.com/help/en/dns/gtm3-faq): GTM vs. SLB, TTL, and network-wide propagation.
4. [GTM 3.0 – Endpoint configuration](https://www.alibabacloud.com/help/en/dns/gtm3-address-configuration): automatic and manual failover modes.
5. [VPC – Connect VPCs](https://www.alibabacloud.com/help/en/vpc/cross-vpc-interconnection-overview/): peering vs. CEN.
6. [VPC – VPC peering connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection): non-overlapping CIDRs and bidirectional routes.
7. [CEN – What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen/): Transit Router and inter-region networking.
8. [Auto Scaling – Create ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): multi-AZ vSwitches and scaling policies.
9. [Auto Scaling – Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): Distribution Balancing vs. Priority.
10. [ACK One – GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): multi-cluster deployment and source of truth.
11. [ACK One – Multi-cluster zone DR](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/zone-disaster-recovery-based-on-multi-cluster-gateway): L7 failover (note: does not cover data DR).
12. [ACR – Cross-region image replication](https://www.alibabacloud.com/help/en/acr/user-guide/replicate-images-between-instances-in-the-same-account): edition/region conditions for image copying.
13. [RDS MySQL – Disaster recovery solutions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): Multi-zone HA vs. DTS cross-region DR.
14. [RDS MySQL – Data security and geo DR best practices](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/best-practices-for-data-security): cross-region synchronization and backups.
15. [DTS – Cross-region data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/cross-region-data-synchronization-configuration-scheme): networking conditions for cross-region links.
16. [DTS – Supported databases and task types](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): engine/link compatibility.
17. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance): features and restore limitations by storage/TDE/region.
18. [RDS MySQL – Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions): restoring into a target instance.
19. [OSS – Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/): async replication and latency.
20. [OSS – Same-account CRR configuration](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account): delete markers, historical data, and IAM roles.
21. [OSS – Cross-account CRR](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication): cross-account source/destination permissions.
22. [Cloud Backup – What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr): backup policies, recovery points, and vaults.

**Closing takeaway:** DR must be an **end-to-end tested capability**. A reliable system needs a live entrypoint (**network**), ready app code and dependencies (**application**), and data with consistent source of truth, backups, and decryption keys (**data**). Failover succeeds only when users safely complete business operations and teams measure real RPO/RTO; failback is safe only after data sync and split-brain prevention.
