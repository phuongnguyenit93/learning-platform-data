# Multi-Region Active-Passive and Active-Active on Alibaba Cloud

## 1. The Multi-Region Reliability Problem

An application running on **Alibaba Cloud** may span multiple ECS instances, multiple Pods in ACK, load balancers, and High Availability databases, yet still suffer a severe outage if the entire serving **region** becomes unreachable. Spreading workloads across two **zones** in the same region reduces single-zone risk; it is **not** a redundancy design for regional outages.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications covering accounts, RAM, VPC, ECS, OSS, RDS, containers, serverless, event integration, monitoring, and cost control. The **Reliability Design** chapter focuses on sustaining operations when a component or failure domain loses availability. This lesson examines two common models:

- **Active-passive:** a primary region serves most or all traffic; a standby region is prepared to take over when required.
- **Active-active:** two or more regions simultaneously serve production traffic, typically using geographic routing, weighted routing, or business partitioning.

Learning objectives:

1. Distinguish multi-zone, multi-region, High Availability, and Disaster Recovery.
2. Choose between active-passive and active-active based on **RPO, RTO, SLO, consistency, cost, and data requirements**.
3. Design traffic paths through DNS/Global Traffic Manager or suitable orchestration, WAF/CDN, and per-region load balancers.
4. Build RDS, OSS, messaging/event, and session strategies matching the chosen topology.
5. Prevent **split-brain**, duplicate writes, data conflicts, and unintended business side effects.
6. Write failover/failback runbooks, establish observability, run drills, and evaluate real costs.

All numeric examples, thresholds, domain names, and configurations are **illustrative for instruction**, not official Alibaba Cloud SLAs, quotas, or pricing. Support for cross-region replication, health checks, traffic steering, database types, and networking features varies by region, edition, version, and plan.

## 2. Foundational Concepts

### 2.1. Regions, Zones, and Fault Domains

- **Region:** geographic area where cloud services are deployed; typically an independent boundary for many resources and APIs.
- **Zone:** deployment domain within a region; multiple zones improve local fault tolerance where services and architectures support it.
- **Failure domain:** scope of components that can fail together from a common cause such as power, network, control plane, IAM, DNS, encryption keys, or a configuration change.
- **Multi-zone High Availability:** using distinct zones to reduce single-zone outage impact; does not protect against full region loss.
- **Multi-region Disaster Recovery:** maintaining a plan to restore services or shift traffic to another region when the primary region cannot serve.

Having two regions does not mean every dependency is independent. If both share one DNS provider, one CI/CD system, central identity, or an external payment API, those shared components remain **single points of failure**.

### 2.2. RPO, RTO, SLA, and SLO

| Metric | Question | How to evaluate |
| --- | --- | --- |
| **RPO** — Recovery Point Objective | How much data loss is tolerable at most? | Gap between durably committed data and the available recovery point |
| **RTO** — Recovery Time Objective | How quickly must the service resume operating? | Time to detect, decide, shift traffic, recover data, and validate |
| **SLO** — Service Level Objective | What is the target service quality? | Availability, latency, error rate across user journeys |
| **SLA** — Service Level Agreement | What is the contractual service commitment? | Published terms and scope of commitment |
| **Error budget** | How much SLO violation is permitted? | Remaining error allowance over the SLO window |

For instance, an ordering business requires **RPO ≤ 5 minutes** and **RTO ≤ 30 minutes** under a region outage scenario. These targets are not automatically met just by replicating the application; you must separately verify RDS sync speed, traffic switch duration, payment correctness, and dependencies.

### 2.3. Three Common Topologies

| Topology | Serving regions | Data writes | Primary advantage | Trade-offs |
| --- | --- | --- | --- | --- |
| Active-passive, cold | A active; B holds minimal infra/recovery plan | Primarily in A | Low standby cost | RTO can be lengthy |
| Active-passive, warm/hot | A active; B holds partially/fully provisioned standby | One primary writer; B receives sync | Faster failover and easier single-writer control | Standby resource cost; requires safe promotion |
| Active-active | A and B both serve | Shared single writer, partitioned writers, or controlled multi-writer | Spreads load and removes single-entry dependency | Consistency, data, cost, and error-handling complexity |

**Active-active at the application tier does not mandate active-active at the database tier.** Two regions can serve reads locally while routing all writes to one primary writer. Conversely, allowing concurrent writes in two databases demands explicit synchronization and conflict-resolution models.

## 3. Reference Architecture on Alibaba Cloud

Suppose an e-commerce application uses:

- Frontend and APIs on **ACK or ECS**, with independent clusters/groups in each region.
- **ALB/CLB/NLB** or supported entrypoints per region.
- **ApsaraDB RDS MySQL** for orders, payments, and inventory.
- **OSS** for product images and invoices.
- Message queues or event services for asynchronous workflows.
- DNS/traffic steering, WAF protection, monitoring, and secret management.

Logical diagram:

~~~mermaid
flowchart TB
    U["Web / Mobile / API clients"] --> G["DNS / Global Traffic Steering"]
    G --> W1["WAF / public entry A"]
    G --> W2["WAF / public entry B"]
    subgraph A["Region A"]
        W1 --> LB1["ALB A"]
        LB1 --> APP1["ACK / ECS A"]
        APP1 --> DB1["RDS A"]
        APP1 --> O1["OSS A"]
    end
    subgraph B["Region B"]
        W2 --> LB2["ALB B"]
        LB2 --> APP2["ACK / ECS B"]
        APP2 --> DB2["RDS B"]
        APP2 --> O2["OSS B"]
    end
    DB1 -. "Data sync / DR per service capability" .-> DB2
    O1 -. "Cross-region replication if configured" .-> O2
    APP1 -.-> M["Health, logs, metrics, tracing"]
    APP2 -.-> M
~~~

The arrow between the two RDS instances represents **a conceptual data-sync flow**—it does not mean two RDS instances automatically become multi-master. Cross-region synchronization may require **Data Transmission Service (DTS)**, database replication mechanisms, or product-specific DR features; verify support for your actual engine, edition, region, topology, and data objects.

### 3.1. Resources to Prepare Independently Per Region

| Layer | Region A | Region B | Must verify |
| --- | --- | --- | --- |
| Network | VPC, multi-zone vSwitches, routes, NAT/endpoints | Independent VPC and vSwitches | Non-overlapping CIDRs if interconnected, bandwidth, routing |
| Compute | ECS/ACK, autoscaling, images | ECS/ACK sized for DR plan capacity | Quotas, instance classes, bootstrap times |
| Ingress | ALB/Ingress, TLS, WAF policies | ALB/Ingress, TLS, WAF policies | Health checks, hosts/certificates, origin protection |
| Database | Primary RDS writer or partition writer | Replica/recovery target or partition B writer | Replication lag, schema, permissions, promotion |
| Object | OSS A | OSS B | Replication direction, versioning, object consistency |
| Secrets/keys | RAM, KMS, secret references | Keys and permissions usable in B | Never rely on keys unusable when A fails |
| Observability | Dashboards, alerts, tracing, logs | Dashboards, alerts, tracing, logs | Visibility into B even when A disconnects |
| Delivery | Artifact digests and manifests | Compatible artifact digests and manifests | CI/CD and GitOps do not run solely in A |

Never simply copy a Terraform file and assume two regions are equivalent. Differences in availability, image IDs, ECS classes, quotas, KMS, and database engines/editions must be explicitly declared.

## 4. Active-Passive: One Primary Region, One Standby Region

### 4.1. How It Works

In active-passive, **Region A** is active: serving requests, writing to the database, and emitting events. **Region B** is standby: holding infrastructure, data copies, and readiness to take over when needed. Typical flow:

~~~mermaid
flowchart LR
    C["Clients"] --> T["DNS / traffic policy"]
    T --> A["Region A\nActive"]
    A --> D["Writer DB A"]
    D -. "Replication / backups" .-> B["Recovery DB B"]
    B --> S["Region B\nStandby app"]
    T -. "Failover after checks" .-> S
~~~

Having **application compute ready in Region B** is not enough to fail over: the database must be at an acceptable recovery point, load balancers must be healthy, DNS must have a failover path, account quotas must suffice, and the app must not call services that exist only in A.

### 4.2. Cold, Warm, and Hot Standby

| Model | Resources in B prior to incident | RTO typically dominated by | Cost |
| --- | --- | --- | --- |
| **Cold standby** | Backups, IaC, artifacts, minimal config | Provisioning RDS/ECS/ACK, restoring, booting, validating, then switching traffic | Lower cost, slower recovery |
| **Warm standby** | Appropriate RDS standby/replica, minimal compute, ready ingress | Promoting DB, scaling compute, testing, and traffic switch | Moderate |
| **Hot standby** | Compute and standby data nearly ready to serve | Failover decision, promotion/fencing, traffic switch | Higher cost, potentially short RTO |

There is no universal SLA defining cold/warm/hot across products. Claiming a 15-minute RTO requires measuring each phase directly; seeing resources running in B does not prove the entire procedure is fast.

### 4.3. Single-Writer and Preventing Split-Brain

When A and B lose connectivity, B may mistakenly assume A has failed. If B is promoted to writer while A keeps accepting writes, the system develops **two diverging data stores** (*split-brain*). This is critical for orders, inventory, and payments.

Before allowing B to accept writes:

1. Confirm the outage via multiple signals rather than a single ping or health check.
2. **Fence** writer A: sever write paths, revoke permissions, isolate traffic, or apply supported controls guaranteeing A stops writing.
3. Identify the **last replicated data point** in B and actual RPO.
4. Promote/restore database B via product-supported procedures.
5. Enable writes in B **only after** confirming A is no longer a valid writer.
6. Switch traffic, monitor business invariants, and retain evidence for failback.

Writer role coordination can use **epochs/fencing tokens/leases backed by reliable consensus**. Never build a lock out of an in-memory variable across two applications: during a network partition, both sides can believe they are active.

### 4.4. Active-Passive With a Read Replica Is Not Automatically DR

Read replicas offload queries and serve read traffic, yet:

- A same-region replica does not help if the entire region goes down.
- An asynchronous replica may lag, creating a larger RPO than expected.
- A replica may not automatically promote or support all write operations.
- Replication of DDL, users/privileges, backups, and encryption varies by engine/edition.
- Logical errors such as erroneous DELETE/UPDATE statements can replicate to the standby.

Maintain **independent backups/PITR** alongside replication, and test promotion/restoration in the actual standby region.

## 5. Active-Active: Two Regions Serving Traffic Simultaneously

### 5.1. Variations of Active-Active

**Compute-level active-active:** both regions run web/API tiers receiving requests. Variants include:

1. **Read locally, write centrally:** reads hit local regional data while all writes route to one central writer.
2. **Partition ownership:** each tenant or order group has a pinned writer region; other regions read replicas or route writes back to the owner.
3. **True multi-writer:** both regions write to the same dataset via database/application mechanisms with explicit conflict resolution and consistency models.

These three options differ dramatically in risk. Never call two independent RDS MySQL instances configured with bidirectional sync "safe active-active" without proving conflict resolution, transaction ordering, and business invariants hold.

### 5.2. Example Tenant-Based Writer Partitioning

Suppose a SaaS app assigns customers across two partitions:

| Tenant | Write-handling region | Primary read region | Path when owner region fails |
| --- | --- | --- | --- |
| T-001 to T-500 | A | A | Per tenant failover policy A → B with fencing and recovery |
| T-501 to T-900 | B | B | Per tenant failover policy B → A with fencing and recovery |

Routers must look up **tenant ownership** from controlled metadata. Every ownership change carries a version/epoch; requests arriving in another region forward to the authoritative writer instead of writing directly to a local replica.

Benefit: lowers normal-case write contention and enables multi-region traffic distribution. Trade-off: cross-tenant queries, global reporting, cross-partition transactions, and ownership failovers grow complex.

### 5.3. When Is Multi-Writer Truly Necessary?

Multi-writer fits when business semantics and data platforms explicitly support it:

- Data tolerates **eventual consistency** or proven commutative/convergent merge rules.
- Stable event identifiers, causal ordering/version vectors, or conflict-resolution mechanisms exist.
- Conflicts are inspected and resolved via business rules rather than arbitrary "last write wins."
- Lag bounds and behavior under network partitions have been tested.
- The database or app uses a **vendor-documented and tested** multi-region multi-writer topology.

Conversely, for **monetary balances, unique inventory, credit limits, or resource ownership**, two uncoordinated writers lacking consensus easily violate invariants. Prefer single-writer per object or partition owner, combined with sagas/outboxes for cross-service workflows.

### 5.4. CAP and Choices Under Network Partitions

During a network partition, distributed data systems must explicitly choose between **strict consistency** and **continuing to accept writes**. You cannot demand that "every region always accepts writes and always reads the latest data like a single database" without trading off latency, availability, or transaction types.

Examples:

- Shopping carts may accept local edits and merge later under business rules, tolerating minor conflicts.
- Product pricing can use versioning and an owner model for consistent publishing.
- Payments and inventory usually demand strict write boundaries; when a valid writer cannot be confirmed, **rejecting writes or queuing requests** is safer than sacrificing correctness.

### 5.5. Active-Active Does Not Reduce All Latency

Local app servers trim initial network hops, yet if **every write still hits RDS in region A**, requests arriving at B incur a cross-region round trip. Dependencies that can raise p95 include:

- Centralized authentication or session stores.
- Remote databases or Redis instances.
- Payment services, queues, KMS, or OSS residing in a single region.
- Cross-region network latency, jitter, and bandwidth limits.

Measure **end-to-end latency**, not merely RTT from clients to the nearest ALB.

## 6. Multi-Region Data: The Hardest Challenge

### 6.1. Synchronous vs. Asynchronous Replication

| Mechanism | Characteristics | RPO/latency impact |
| --- | --- | --- |
| Synchronous/strongly coordinated write | Waits for required acknowledgments before reporting write success | Reduces data loss risk at the cost of higher latency and link dependency |
| Asynchronous replication | Writer responds before replicating to B | Lower writer latency; un-replicated writes can be lost on failover |
| Backup + PITR | Reconstructs recovery point from snapshots and transaction logs | RPO/RTO depend on schedule, log retention, and restore speed |
| Eventual consistency + reconciliation | Sides may diverge temporarily before converging | Requires business-level conflict handling and idempotency |

Never equate "normal lag under 2 seconds" with a **2-second RPO guarantee**. During link degradation, replication lag can spike sharply; check **commits actually confirmed at the standby**, data integrity, and promotion readiness.

### 6.2. RDS and Data Transmission Service (DTS)

With **ApsaraDB RDS**, teams can evaluate backups, cross-region backup/replication, and sync/migration using **Data Transmission Service (DTS)** or compatible database tools. Selection must verify:

1. Source/destination compatibility: engine, version, edition, instance class, and supported regions.
2. Whether **data migration**, **data synchronization**, or **change tracking** is used.
3. Initial full-load conditions, checkpoints, DDL/schema changes, and log-read privileges.
4. Replication latency, error handling, resumability, and data validation.
5. Writer cutover procedures and reverse-sync setup for failback.
6. Sensitive data handling, encryption in transit, firewall/RAM rules, and data transfer fees.

**DTS does not provide distributed transactions or multi-master conflict resolution by default.** Bidirectional sync requires explicit write rules, object boundaries, and conflict handling; otherwise, restrict writes to a single writer per dataset.

### 6.3. Evaluating Data Lag

Suppose:

~~~text
latest_committed_in_A = 10:05:40 UTC
latest_confirmed_in_B = 10:05:34 UTC
observed_replication_lag = 6 seconds
~~~

This is only a point-in-time snapshot. If A disappears at 10:05:42, writes not yet received by B must either be reconstructed from other sources or accepted as lost per policy. To assess true RPO, compare **commits/sequences/checkpoints** safely applied at B rather than comparing wall clocks between hosts.

Across multi-table transactions or multiple services, an average lag metric does not guarantee a **consistent business cut point**.

### 6.4. Database Transactions and External Side Effects

A single order may write to RDS, emit a message, charge a payment gateway, and upload an invoice to OSS. These steps rarely sit inside one shared ACID transaction.

To reduce failover risk:

- Persist order state and a **transactional outbox** in the same DB transaction where appropriate.
- Assign stable **event_id/idempotency_key** values so consumers safely reprocess retries.
- Use reliable transaction keys for payments/fulfillment and reconcile with providers before retrying.
- Maintain a single source of truth per event and recovery watermark; never assume a queued message implies a committed DB write.
- Design business reconciliation for transactions committed in A that did not reach B before failure.

Even when both RDS instances match up to a timestamp, an external payment gateway may have captured funds **after** that point. Post-failover systems must never re-charge solely based on stale order state.

### 6.5. OSS Cross-Region Replication (CRR)

**OSS Cross-Region Replication** replicates objects per configuration and service scope, keeping object data available in the DR region. Verify:

- Source/destination buckets, accounts, regions, and permission policies.
- Replication mode, job status, included objects, metadata/ACL/version handling, and specific restrictions.
- Sync lag and fallback behavior when an object has not yet arrived.
- Versioning, lifecycle rules, delete markers/operations, retention, and regulatory rules.
- Target-region KMS encryption keys and usability if the source region goes down.

**CRR does not create an atomic transaction between RDS and OSS.** For example, DB B may reference an invoice whose object has not yet replicated; applications need document states, retries, or safe regeneration. Never treat bucket B's existence as proof every object has synced.

### 6.6. Caches, Sessions, Queues, and Secrets

| Component | Recommendation |
| --- | --- |
| Session | Prefer appropriate tokens/identities or a session store with a cross-region plan; avoid Pod-local session memory |
| Redis/cache | Treat caches as regenerable where appropriate; set TTLs and guard against cache stampedes on switchover |
| Queue/event | Define retention, replay, checkpoints, and deduplication; do not assume queues auto-mirror in B |
| Search index | Maintain rebuild mechanisms from authoritative sources and track indexing lag |
| Secrets/KMS | Ensure keys, certificates, and permissions exist in B; avoid hard dependencies on keys unavailable if A fails |
| Feature flags/config | Keep states aligned across regions so one region doesn't enable flags incompatible with the schema |

## 7. Traffic Routing and Health Checks

### 7.1. DNS/GTM and Regional Cutover

Alibaba Cloud offers DNS management and **Global Traffic Manager (GTM)** or equivalent steering capabilities depending on product and plan. They monitor endpoints and return DNS answers or steer traffic per policy, yet **DNS failover should never be treated as instant or absolute**.

DNS resolvers and clients cache records despite low TTLs, and existing keep-alive or WebSocket connections do not jump automatically to new endpoints. Some resolvers also enforce minimum cache behaviors. Therefore:

1. Select an appropriate routing policy: primary/backup, weighted, or regional/latency-aware where supported.
2. Probe from multiple vantage points checking **real application behavior**, not just TCP handshakes.
3. Set TTLs purposefully and observe real shift delays rather than promising "every client switches within TTL."
4. Account for client retries, connection draining, session affinity, and residual traffic still hitting A post-failover.
5. Ensure region B endpoints accept the production domain, TLS, WAF rules, and headers.
6. Retain authorized **manual overrides** in case automated decisions misfire.

### 7.2. Multi-Layer Health Checks

| Layer | Checks | Strengths | Limitations |
| --- | --- | --- | --- |
| Network | TCP/TLS handshake to entrypoint | Catches basic connectivity loss | Backends may still be failing |
| HTTP liveness | Endpoint returns 200 and process is alive | Fast, low-dependency | Does not prove ordering flows work |
| Readiness | App can accept requests per policy | Helps LB pick backends | Tying too tightly to DB can mark all Pods NotReady |
| Synthetic transaction | Test login, catalog read, simulated order in controlled environment | Detects real business breakage | Consumes resources; must avoid real side effects |
| Data readiness | Writer role/permissions and lag within bounds | Prevents switching to bad data | Requires checkpoint/consistency checks |

**Never promote B to writer solely because GET `/health` returns 200.** A web server returning "OK" does not mean RDS B is writable, caught up, or integrated with payments.

### 7.3. Preventing Flapping

Switching between A and B every time a single health check fails causes **flapping**, creating worse disruption than the underlying issue. Design:

- Consecutive failure thresholds and reasonable confirmation windows.
- Hysteresis/cooldowns before triggering subsequent state transitions.
- Stricter criteria for **failback** than **failover**.
- Multi-source verification to minimize false alarms.
- Human owner sign-off when replication lag or data safety is uncertain.

**Automatic traffic failover does not make database write promotion automatically safe.** Without fencing and authoritative writer verification, keep database promotion controlled.

## 8. Realistic RPO and RTO: Estimation and Trade-Offs

### 8.1. Decomposing RTO

~~~text
Observed RTO =
    detect_time
  + triage_and_decision_time
  + data_promotion_or_restore_time
  + traffic_switch_time
  + business_validation_time
~~~

**Hypothetical** active-passive warm standby example:

| Phase | Minutes |
| --- | ---: |
| Detect and verify regional outage | 3 |
| Decide + fence writer A | 4 |
| Verify logs and promote RDS B | 6 |
| Update traffic steering + wait for client shift | 5 |
| Smoke-test ordering, sandbox payment, latency | 7 |
| **Total scenario-measured RTO** | **25** |

Against an **RTO ≤ 30 minutes** target, this passes on paper. Only live drills under realistic conditions confirm whether each step—especially connection draining and data verification—stays within budget.

### 8.2. Measuring RPO Against Real Data

RPO is meaningful only when tied to **committed business transactions**:

~~~text
last_durable_commit_before_failure = sequence 10520
last_applied_commit_in_recovery_B   = sequence 10512
missing_transactions_to_reconcile  = 8
~~~

An 8-transaction gap does not automatically equal 8 seconds. Inspect commit timestamps/sequences and determine whether missing transactions can be recovered from logs, events, or external providers.

Multi-service architectures often have **distinct RPOs for orders, payments, OSS invoices, and messaging**. Business RPO depends on cross-component sync and reconstruction, not solely one RDS lag number.

### 8.3. Design Trade-Offs

| Decision | Benefit | Cost/Risk |
| --- | --- | --- |
| Hot standby instead of cold | Lower RTO | Infrastructure in B runs continuously |
| More frequent data synchronization | Better potential RPO | Network/IO/cost overhead; lag can still spike during outages |
| Active-active compute | Utilizes both regions; lower read latency | Harder session, data, and policy management |
| Multi-writer | Lower write latency in select use cases | Complex consistency, conflicts, and fencing |
| Multi-zone within each region | Reduces single-zone outage risk | Higher intra-region infrastructure cost |
| Canary/traffic shifting | Lowers risk of big-bang traffic swings | Requires fine-grained health and telemetry |

Never chase availability by sacrificing financial correctness or data regulations. Returning HTTP 200 while creating duplicate orders and mischarging customers is not business reliability.

## 9. Active-Passive Failover Runbook

### 9.1. Pre-Incident Preparation

- Scheduled backups, PITR, and replication active; lag and data completeness measured.
- Region B networking, images, certificates, permissions, and quotas verified.
- Named owners for **writer coordination**, traffic steering, databases, and business sign-off.
- Procedures to halt side effects: pausing workers, queues, scheduled jobs, and outbound webhooks.
- Communication channels and monitoring/logging accessible independently of Region A.
- Rollback/failback checklists, contact lists, and abort criteria.

### 9.2. Regional Cutover Steps

1. **Declare incident:** confirm user impact, scope of A's outage, start time, and severity.
2. **Freeze changes:** halt deployments and risky batch jobs; notify relevant teams.
3. **Prevent split-brain:** confirm writer A is no longer writing; execute approved fencing/write-disable actions.
4. **Determine recovery point:** record the last applied transaction/checkpoint in B and estimated RPO.
5. **Promote or restore DB B:** follow drilled RDS/replication procedures; verify connectivity, permissions, and schema.
6. **Bring up workload B:** scale nodes/Pods to target capacity, wait for readiness, verify secrets and dependencies.
7. **Validate business flows:** execute authorized smoke tests and order/payment/outbox invariants without triggering unintended real-money transactions.
8. **Shift traffic:** update DNS/GTM or entrypoint policies; monitor traffic split and draining of stale connections.
9. **Monitor:** track error rates, latency, data lag, queue backlogs, DB connections, and unreconciled transactions.
10. **Document incident:** record timelines, promotion decisions, potential data loss window, and reconciliation owners.

Never force a regional cutover solely on a failed health check if B lacks a trustworthy writer/data state; for sensitive operations, **temporary read-only mode** or pausing checkout may be safer for correctness.

### 9.3. Operational State Model

~~~mermaid
stateDiagram-v2
    [*] --> NormalA
    NormalA: A writer / B standby
    Suspected: Verify A failure
    Fenced: A writes blocked
    ActiveB: B writer / B traffic
    Reconcile: Reconcile data and side effects
    RestoreA: Rebuild A from verified B
    NormalA --> Suspected: Health + SLO failure
    Suspected --> NormalA: False alarm
    Suspected --> Fenced: Declare failover
    Fenced --> ActiveB: Promote B, verify
    ActiveB --> Reconcile: Restore service
    Reconcile --> RestoreA: Choose failback
    RestoreA --> NormalA: Controlled return if approved
~~~

This diagram is simplified; after failover, teams may keep B as long-term primary rather than immediately failing back to A.

### 9.4. Failback: More Than Flipping DNS Back

When A recovers, A's data may be **older** than B's or contain pre-outage transactions absent from B. Failback procedure:

1. Keep **B as the authoritative writer** while inspecting A; never let A resume writing automatically.
2. Identify transactions present in A that B missed and schedule business reconciliation.
3. Rebuild database A from B's authoritative state or supported reverse synchronization.
4. Verify schemas, data, replication/checkpoints, permissions, and apps in A.
5. Only when ready, schedule fencing B, promoting A, and shifting traffic under control.
6. Monitor continuously and avoid enabling ping-pong auto-switching immediately post-failover.

Some teams label failback a **planned switchover**. Keep **unplanned failover** (one side unreachable) clearly separate from **planned switchover** (both sides cooperating).

## 10. Active-Active: Incident Management and Business Consistency

### 10.1. Losing One Region While Both Serve

Suppose normal traffic splits 60% A / 40% B. If A fails, B must absorb the rest; B will starve if provisioned only for 40%.

To design fault tolerance:

- Benchmark B at **100% of required peak traffic**, including DB and queue dependencies.
- Maintain spare capacity, autoscaling headroom, ECS/vCPU quotas, vSwitch IPs, and bandwidth.
- Verify gateways, LBs, WAF rules, and DNS can handle the full load.
- Define **degraded modes** if full load cannot be served: disable non-essential features, switch to read-only, cut personalization, or queue requests.
- Separate automatic traffic failover from **transferring data write authority**.

### 10.2. Preventing Duplicate Writes and Conflicts

Suppose a user submits **POST /orders** to A, times out, and retries at B. If both regions accept the request, two orders or double charges can occur.

Coordinate via:

1. Stable **idempotency keys** issued by clients or gateways, scoped to user and operation.
2. **Unique constraints/business keys** enforced at the recognized writer.
3. Allowing only one region or data partition to own writes for an object at any point in time.
4. Outbox/event IDs for safe replay and consumer deduplication.
5. Reconciliation with payment providers rather than trusting replicated DB state alone.

Another conflict occurs when 1 unit of inventory remains and both A and B sell it from stale read copies. If overselling is disallowed, enforce **inventory reservations/ownership** or strict write boundaries rather than deducting stock across two regions on eventual consistency.

### 10.3. When a Partition Occurs

Establish clear per-operation policies:

| Operation | When a valid writer cannot be confirmed | Priority |
| --- | --- | --- |
| Browse catalog | Serve cached data within staleness bounds | Availability |
| Product search | Degrade/temporarily miss newest items | Availability and latency |
| Place order | Route to partition owner, or reject/queue if owner unknown | Zero duplicate orders |
| Deduct inventory | Only the authoritative writer may execute | Consistency |
| Charge payment | Never re-charge without checking provider status | Financial correctness |
| View invoice | Show syncing status if object pending | Controlled eventual consistency |

No single "every API always returns 200" policy works across an entire application.

## 11. Designing Multi-Region Observability

### 11.1. Golden Signals by Region and User Journey

| Signal | Collection | Why it matters |
| --- | --- | --- |
| Availability | Multi-vantage synthetic checks, edge success rates | Avoids relying only on health probes inside the failed region |
| Latency | p50/p95/p99 by region, client, and route | Reveals slow cross-region dependencies |
| Errors | 5xx, timeouts, retries, payment failures | Reflects real user impact |
| Saturation | CPU/memory, Pending Pods, queue depth, DB pools | Answers whether B can absorb A's load |
| Replication lag | Commit/checkpoint lag, backlogs, sync errors | Tracks potential RPO |
| Traffic distribution | A/B request share, DNS/edge decisions | Confirms traffic steering is working |
| Data correctness | Duplicate payments/orders, reconciliation backlog | Catches business-logic bugs post-failover |

On Alibaba Cloud, combine **CloudMonitor**, **Simple Log Service (SLS)**, **Managed Service for Prometheus**, **ARMS**, and RDS/DTS metrics/health logs as deployed in your account. Do not assume metrics appear automatically: configure instrumentation, permissions, and cross-region observability visibility.

### 11.2. Tiered Alerting

**Illustrative teaching thresholds**, not fixed prescriptions:

| Alert | Conceptual condition | Action |
| --- | --- | --- |
| Region A synthetic failures | Sustained failures from multiple independent probes | Trigger incident verification; do not auto-promote DB |
| Replication lag breaches RPO budget | Lag or unapplied data grows over several minutes | Escalate monitoring and assess DR readiness |
| Standby B unavailable | Health fails, quotas lacking, or DB B unready | Block automatic failover if unsafe |
| Post-switch traffic skew | B fails to receive expected traffic share | Inspect DNS, caches, CDNs, client connections |
| B saturation | CPU/memory/DB pools exceed thresholds | Shed load and scale per plan |
| Data divergence | Ledger, outbox, or object mismatches | Pause risky jobs and run reconciliation |
| Failback drift | A/B schemas or checkpoints diverge | Block writer switchback |

If all alerts and logs are stored in Region A, an outage in A leaves operations **blind precisely when visibility is needed most**. Place observability access inside an appropriate fault scope while adhering to access controls and data residency rules.

### 11.3. Separating Liveness From Business Readiness

In ACK, readiness checks whether a Pod can serve traffic; liveness checks whether the process needs restarting. **Never tie liveness to every external dependency**, or a brief DB slowdown can trigger cluster-wide restart loops.

Region-level checks should include authorized **synthetic user journeys** that avoid creating real financial transactions. Assessing whether standby data is safe for write promotion requires dedicated mechanisms—never substitute Pod HTTP health checks.

## 12. Security, Compliance, and Cross-Region Networking

### 12.1. Isolating Identities and Permissions

- Scope **RAM roles/policies** by account, region, workload, and duty; avoid sharing long-lived AccessKeys in manifests.
- Restrict who may update GTM/traffic policies, promote DBs, delete backups, and modify DNS.
- Provision compatible **KMS/secrets** per region; verify key rotation, policies, and usability when A is unavailable.
- Protect artifacts, container registries, Terraform state, and GitOps repos so B can deploy/recover from trusted sources.
- Audit every writer-ownership and traffic-cutover action with request ID, UTC timestamp, and approver.

### 12.2. VPC Connectivity and Data Replication

RDS sync or service-to-service traffic can leverage Alibaba Cloud private networking, such as supported cross-region VPC links and **Cloud Enterprise Network (CEN)** where appropriate. Simply creating two VPCs does not automatically connect them:

1. Plan non-overlapping CIDRs when direct routing is used.
2. Verify routes, security groups, network ACLs, firewalls, and DNS resolution.
3. Size bandwidth, account for latency, cross-region transfer fees, and encryption policies.
4. Test replication behavior, resumption, and logging under slow or severed links.
5. Ensure replication traffic never inadvertently exposes databases to the public Internet.

### 12.3. Data and Regional Sovereignty

Certain datasets carry geographic storage or processing mandates. Never blindly replicate all personal data, ledgers, logs, or backups into another region without verifying **data residency, security, contractual, and legal obligations**.

Global active-active user bases often require partitioning data or enforcing compliant transfer policies rather than turning on blanket bidirectional replication.

## 13. Multi-Region Cost

The cost is never simply "double the ECS count." Total cost includes:

| Component | Active-passive | Active-active |
| --- | --- | --- |
| ECS/ACK | B sized per cold/warm/hot, possibly minimal | Both regions continuously serving plus failover headroom |
| RDS/DB | Backups, standby, and sync | Writers/replicas or complex data partitioning |
| OSS | Backups/CRR, storage in B | Object replicas or partitioned content |
| Network | Cross-region sync and failover traffic | Continuous cross-region calls/replication |
| Traffic steering | DNS/GTM and health checks | Weighted/geo DNS/GTM, failover, health checks |
| Observability | DR dashboards and drills | Multi-region dashboards and consistency checks |
| Security | IAM/KMS/backups in B | Policies, keys, and secrets managed in both |
| Operations | Failover/failback drills | Conflict resolution, deployments, and harder incident triage |

General estimation formula:

~~~text
Monthly_DR_Cost =
    compute_and_cluster_A
  + compute_and_cluster_B
  + database_and_backup_A_B
  + object_replication_and_storage
  + cross_region_network_traffic
  + global_traffic_and_security
  + observability_and_dr_drills
  + engineering_operations
~~~

Fixed prices are omitted here as rates vary by edition, region, volume, and billing term. Consult the **Alibaba Cloud Pricing Calculator**, contracts, and actual bills—especially checking egress/cross-region transfer, replication fees, standby capacity, and burst costs during drills.

### 13.1. Return on Investment Against Business Needs

If a business tolerates 4 hours of downtime and up to 1 hour of data loss, cold/warm standby likely makes more sense than active-active. When ultra-low RTO and distributed users matter, active-active compute may pay off, while financial transactions still keep dedicated writer/consistency controls.

Never choose active-active just because it sounds "advanced": an under-drilled active-active setup can prove less reliable than a well-controlled active-passive design.

## 14. Infrastructure as Code and Deployment Consistency

### 14.1. Using Two Provider Aliases

Terraform can declare multiple **Alibaba Cloud provider** configurations when deploying across regions. This conceptual snippet illustrates passing providers into child modules; **it does not create a complete DR system by itself**:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3"
    }
  }
}

provider "alicloud" {
  alias  = "region_a"
  region = "cn-hangzhou"
}

provider "alicloud" {
  alias  = "region_b"
  region = "cn-shanghai"
}

module "stack_a" {
  source = "../../modules/regional-stack"
  providers = {
    alicloud = alicloud.region_a
  }
  environment = "production"
  region_role = "primary"
}

module "stack_b" {
  source = "../../modules/regional-stack"
  providers = {
    alicloud = alicloud.region_b
  }
  environment = "production"
  region_role = "standby"
}
~~~

This example works only when `modules/regional-stack` is authored with matching inputs and free of conflicting provider aliases. Always verify instance types, zones, image IDs, KMS, quotas, and state—never assume two regions share identical IDs or capacities.

### 14.2. Identical Infrastructure Does Not Mean Data Can Be `terraform apply`d

IaC recreates networks, compute, and configs, yet **transactional data, logs, replication checkpoints, and external side effects** require separate data recovery processes. Use GitOps for ACK to keep app versions and manifests consistent across both regions, controlling image digests, DB schema migrations, and feature flags.

A safe rollout should:

1. Verify backward/forward schema compatibility before deploying across regions.
2. Canary against health and business SLOs.
3. Avoid modifying both regions simultaneously if one healthy region is needed for rollback.
4. Ensure standby can run the same schema or follows a dedicated upgrade runbook.
5. Track release versions/digests and sync states to aid recovery.

## 15. Lab Exercise: Comparing Active-Passive and Active-Active

### 15.1. Problem Statement

An online store on Alibaba Cloud has:

- Spring Boot web + API in ACK in **Region A**.
- RDS MySQL storing orders, OSS storing invoices/images, message queue processing shipping.
- Normal traffic: **600 req/s**, peak up to **1,200 req/s**.
- Illustrative targets: **99.9% monthly availability**, **RPO ≤ 5 minutes**, **RTO ≤ 30 minutes** for regional loss.
- Requirement: zero double charges and zero duplicate shipments for the same order.

Task: propose one active-passive topology and one active-active topology, comparing target attainment, consistency risks, and cost.

### 15.2. Option A — Warm Standby Active-Passive

Design:

1. Region A runs ACK/ALB, RDS writer, OSS, queues, and configured WAF.
2. Region B keeps ACK/ALB with ready app versions, minimal compute, a database recovery target, and OSS backup/replica per supported features.
3. RDS A → B replicates asynchronously with lag monitoring, paired with backup/PITR.
4. Traffic policy prefers A; B receives traffic only once data readiness is checked, DB promoted, and approval granted.
5. Post-failover, outbox and payment reconciliation execute before enabling side-effecting workers.

**Question:** if observed replication lag was 2 minutes before the incident, how much payment data could be lost? Answer: you cannot be sure from a single lag sample alone; you must inspect the last checkpoint B received and payment/provider histories. Meeting RPO ≤ 5 minutes requires measuring real data, especially if the link dropped prior to A failing.

### 15.3. Option B — Active-Active Compute, Single-Writer Per Order

Design:

1. Both A and B run ACK/ALB and serve traffic (e.g. 60/40 normally).
2. Read APIs serve from caches/read replicas within defined staleness bounds; all order writes route to the **designated writer**.
3. Tenant partitioning can reduce cross-region writes, requiring an ownership registry and fencing.
4. OSS enforces object routing, replication, or regeneration policies; sessions do not depend on a single region.
5. When A fails, B absorbs 100% traffic after capacity checks, yet transferring write ownership still demands active-passive data-consistency safeguards.

**Question:** does scaling B's app tier to 1,200 RPS achieve full active-active? No. If all writes still hit A, the system retains a **single data-writer failure domain**; writer failover remains unsolved.

### 15.4. Comparison Table

| Criterion | A: warm active-passive | B: active-active compute |
| --- | --- | --- |
| Normal-day traffic | Mainly A | A and B serve together |
| Utilization of B capacity | Standby | Continuously utilized |
| Traffic shifting | Triggered upon failover conditions | Weights can shift, yet data switching is still needed |
| Data writer | A, promoting B when safe | Single-writer/owner still requires explicit policy |
| RTO depends on | Detection, promotion, scaling B, DNS | B capacity, DB writer, routing, validation |
| Complexity | Moderate | High, especially sessions/consistency |
| Cost | Standby + replication | Multi-region operations and inter-region traffic |
| Key risks | Replication lag, premature promotion | Dual writers, conflicts, cross-region latency |

### 15.5. Designing Validation Tests

**Run tests solely in authorized lab/staging environments** using synthetic data or payment sandboxes:

| Test | Controlled simulation | Observed criteria |
| --- | --- | --- |
| ALB/app A unresponsive | Disable lab target or inject fault on test endpoint | Health checks, traffic policies, error rates |
| RDS replication lag | Generate test workload and inspect lag/alerts | RPO estimate, writer retention |
| Region A unavailable | Simulate via traffic policy/lab routing without breaking real infra | RTO, B capacity, data readiness |
| Sticky DNS cache | Client pins old DNS answer or keeps existing connections | Residual traffic still hitting A post-switch |
| Order retry mid-failover | Resend same idempotency key through B | Zero duplicate orders/payments |
| Outbox replay | Stop worker and recover checkpoint in lab | Zero duplicate shipments |
| Failback | Rebuild A from authoritative source then cut over under control | Zero dual writers, zero data divergence |

### 15.6. Measuring RTO/RPO in a Drill

Example active-passive drill:

~~~text
T0 = 14:00:00  Begin simulating Region A outage
T1 = 14:03:00  Incident confirmed
T2 = 14:07:00  Fencing of A completed
T3 = 14:13:00  Writer B verified
T4 = 14:18:00  Majority of client traffic lands on B
T5 = 14:25:00  Test ordering flow and reconciliation pass

Drill-observed RTO = T5 - T0 = 25 minutes
~~~

To measure RPO, emit a sequence of test transactions with consecutive sequence numbers, log committed timestamps/IDs, and compare A and B post-cutover. Record both lost transactions and those reconstructible from outboxes/providers—never judge solely from Pod log timestamps.

### 15.7. Handoff Evidence

| Item | Evidence |
| --- | --- |
| Topology | Per-region diagrams, fault domains, shared dependencies |
| Objectives | Business-aligned RPO/RTO/SLO and measurement windows |
| Traffic | GTM/DNS policies, health checks, failover thresholds |
| Database | Writer owner, replication checkpoints, backup/PITR, and failover plan |
| OSS/queue | Object/data sync, replay, idempotency, reconciliation |
| Split-brain | Fencing and dual-writer prevention guarantees |
| Capacity | Quotas, IPs, ECS/ACK, ALB/DB/queue at 100% required load in B |
| Security | RAM, KMS, TLS, WAF, and compliance in both regions |
| Drill | Measured RTO/RPO, issues uncovered, updated runbooks |
| Cost | Estimates for compute, data, cross-region transfer, backups, and observability |

## 16. Common Design Pitfalls

1. **Assuming multi-zone equals multi-region:** a full region outage still breaks the system.
2. **Confusing active-active apps with multi-writer databases:** two running API regions do not ensure safe concurrent data writes.
3. **Auto-promoting on a single health check:** invites split-brain if A merely lost connectivity to the probe.
4. **Skipping writer fencing:** leaves two active writers after cutover.
5. **Promising RPO from a single lag reading:** ignores checkpoints and per-transaction verification.
6. **Omitting backups/PITR:** accidental deletions replicate to the standby with no rollback path.
7. **Provisioning only 40% capacity in B:** B collapses when A drops and traffic hits 100%.
8. **Treating DNS TTL as a hard cutover timer:** caches and persistent connections linger.
9. **Forgetting secrets, certificates, and KMS in B:** decryption/apps fail despite ready compute.
10. **Ignoring vSwitch IPs, ECS quotas, and DB classes in B:** autoscaling stalls when needed most.
11. **Replicating OSS without checking object/metadata sync:** DB references files missing in the standby region.
12. **Storing sessions only in A:** logins vanish on shift to B without graceful recovery.
13. **Neglecting outbox and payment idempotency:** failovers trigger duplicate charges or shipments.
14. **Failing back by flipping DNS alone:** stale data in A causes overwrites or dual writers.
15. **Leaving shared dependencies in Region A:** CI, DNS, logs, registries, or admin access vanish alongside A.
16. **Skipping real failure drills:** paper RTOs ignore investigation, validation, and client shift delays.
17. **Overlooking data residency and cross-region fees:** non-compliant replication or runaway transfer bills.

## 17. Pre-Deployment Multi-Region Checklist

- [ ] Distinguished fault domains across zones, regions, DNS, identity, pipelines, and external dependencies.
- [ ] Defined SLO, RPO, and RTO per business journey and explicit failure scenario.
- [ ] Selected active-passive or active-active justified by latency, consistency, and cost.
- [ ] Documented traffic flows, health checks, failover criteria, and manual overrides.
- [ ] Sized B for failover traffic with sufficient ECS/ACK/ALB/DB, IPs, and quotas at peak.
- [ ] Verified RDS/data replication checkpoints, lag monitoring, and independent backup/PITR.
- [ ] Designed writer ownership and fencing/ownership mechanisms preventing split-brain.
- [ ] Verified OSS replication/backups, object references, and sync lag handling.
- [ ] Covered queues, sessions, caches, and external payments with idempotency/reconciliation.
- [ ] Confirmed apps, schemas, image digests, TLS, RAM, and KMS operate cleanly in the standby region.
- [ ] Deployed independent dashboards, multi-vantage synthetic checks, and lag/divergence alerts.
- [ ] Prepared failover/failback runbooks, approvers, side-effect stops, and rollbacks.
- [ ] Drilled outages, DNS caching, data lag, transaction retries, and regional failback.
- [ ] Assessed data residency, retention, encryption, and resource/cross-region transfer costs.
- [ ] Backed RPO/RTO claims with drill measurements rather than paper targets.

**Conclusion:** Active-passive and active-active both strengthen multi-region resilience on Alibaba Cloud, yet optimize for different priorities. **Active-passive** simplifies maintaining single-writer boundaries and controlling recovery; **active-active** harnesses multi-region capacity and brings services closer to users, at the cost of investing in data partitioning, consistency, and failure handling. Reliable designs don't just flip DNS—they **transfer write authority cleanly, recover data within RPO/RTO, preserve business invariants, and prove it through drills**.

## References

- [Alibaba Cloud — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones)
- [Alibaba Cloud — Container Service for Kubernetes](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud — Server Load Balancer](https://www.alibabacloud.com/help/en/slb/)
- [Alibaba Cloud — DNS / Global Traffic Manager](https://www.alibabacloud.com/help/en/dns/)
- [Alibaba Cloud — ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/)
- [Alibaba Cloud — Data Transmission Service](https://www.alibabacloud.com/help/en/dts/)
- [Alibaba Cloud — Object Storage Service](https://www.alibabacloud.com/help/en/oss/)
- [Alibaba Cloud — Cloud Enterprise Network](https://www.alibabacloud.com/help/en/cen/)
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)

These links serve as starting points for checking per-service capabilities. Verify synchronization/DR features, traffic steering, limits, and pricing against your **exact region, edition, date, and architecture** prior to production deployment.
