# Coordinating Regional Failover with Infrastructure and Data Teams

## Learning Objectives

After completing this lesson, learners will be able to:

- Determine when a single-region incident requires activating regional disaster recovery (DR) or failover based on service impact, failure domain, local recoverability, and approved criteria.
- Distinguish infrastructure failover, data failover, traffic shifting, and writer-ownership transfer; explain why these must be coordinated as a unified change.
- Read and apply RTO, RPO, replication lag, recovery point, capacity headroom, and dependency maps per service.
- Organize Incident Command across Infrastructure, Network/DNS, Platform, Database/Data, Application, Security/Identity, and Communications workstreams.
- Assess whether the source region remains partially active or lost; separate data-plane failures, control-plane failures, shared dependencies, and lost observability.
- Protect data integrity via fencing, writer leases, quorum, replication checks, write freezes, and anti-split-brain workflows.
- Pick appropriate strategies—active-active, active-passive, warm standby, pilot light, or backup restore—understanding trade-offs in consistency, cost, time, and complexity.
- Coordinate the recovery sequence across networking, identity, secrets, keys, compute, storage, databases, queues, caches, DNS/global traffic management, and applications.
- Shift traffic incrementally with canaries, guardrails, rollback/forward-recovery, and end-to-end validation.
- Execute safe failback after the source region stabilizes, syncing data, transferring writers with fencing, and avoiding premature return.
- Communicate accurately about impact, RTO/RPO, potential data loss, recovery scope, and pending authority decisions.
- Author runbooks, conduct tabletop/game-day drills, and run blameless postmortems with owned, deadlined, retested action items.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and response drills**. Regional failover is a multi-layer coordinated effort: Infrastructure can spin up compute/networking in the standby region, yet only the Data owner can confirm the recovery point, write authority, and consistency. Application/Service owners validate user journeys; the IC coordinates decisions and resources.

> **Principle:** Shifting traffic to a standby region does not mean data is ready for writes. A database replica may be running yet lagging; a DNS record may update while clients cache old addresses; a cloud control API may report operation complete before endpoints serve traffic. Failover is safe only when **write authority is uniquely established, recovery point is accepted by the Data owner, dependencies suffice, and traffic is verified with real transactions**.

## 1. What Is Regional Failover?

Regional failover moves a service or workload subset from an impaired region to another region under a DR plan. Depending on architecture, it may involve:

- Steering public and internal traffic to endpoints in the standby region.
- Transferring write authority for databases or distributed datastores.
- Activating pre-staged compute, Kubernetes clusters, storage, networking, and dependencies.
- Restoring queues, object stores, caches, search indexes, secrets, and identity.
- Updating DNS, global load balancers, anycast/BGP, or routing policies.
- Shifting scheduled jobs, consumers, schedulers, and background workers.
- Updating monitoring, alert routing, paging, and support ownership.
- Coordinating customer communications and service status.

Failover may apply to an entire platform, one business capability, a shard, a tenant, or a single workload. Scope must follow the dependency map and data layout—never assume "regional failover" automatically means moving every service.

### 1.1. Failover Differs from Related Operations

| Term | Meaning | Questions to Answer |
| --- | --- | --- |
| **Failover** | Switching operations to a standby component/region | Can the target region carry workloads and traffic? |
| **Traffic shift** | Redirecting part or all requests | Are target backends healthy and backed by valid data? |
| **Database promotion** | Promoting a replica to writer/primary | Is the old writer fenced, and what is the recovery point? |
| **Restore** | Recovering from backups/snapshots/logs | Up to what timestamp is data restored, and does it meet RPO? |
| **Failback** | Returning service to the source region once fixed | Have both sides converged and is writer ownership clear? |
| **Disaster declaration** | Authority authorizing DR procedures per policy | Who holds authority to declare and what is the decision scope? |
| **Degraded mode** | Continuing partial functionality with limits | Which features are off, and what writes are permitted? |

Never use these terms interchangeably on bridges or status updates. Saying "we failed over" must clarify whether traffic shifted, the writer promoted, or standby compute was merely initialized.

### 1.2. Regional Failure Domains

A region usually spans multiple Availability Zones (AZs), though exact isolation boundaries depend on provider and architecture. An incident might affect only:

- One AZ or one subnet.
- One managed service inside the region.
- Regional control plane while workloads/data planes still run.
- Network egress, DNS resolvers, identity, or KMS.
- Cross-region storage/replication paths.
- An entire region or subset of tenants/accounts.

Do not escalate to a regional disaster solely because one AZ or API fails. Conversely, a shared dependency can impair multiple regions simultaneously even while compute in the standby region stays up.

## 2. Activation Triggers and Decision Authority

### 2.1. No Single Threshold Fits Every System

Failover decisions weigh:

- User-facing impact and business criticality.
- Estimated recovery time in the source region.
- Service and data RTO/RPO.
- Reliability of telemetry and provider status.
- Readiness of the target region and shared dependencies.
- State of replication, quorum, backups, and writer fencing.
- Risk of making things worse by switching regions.
- Organizational DR policy and authority.

A brief control-API glitch rarely justifies failover. A broad data-plane outage with unknown recovery time when the target region is ready may justify early activation. The IC coordinates evidence and escalation; declaring disaster/failover must follow the organization's authority matrix.

### 2.2. Sample Triggers

| Trigger | Required Evidence | Initial Action |
| --- | --- | --- |
| Widespread public service outage | Synthetics/client SLIs from multiple vantage points | Open incident, identify failure domain |
| Multiple AZs in region down | Provider status, LB/compute/network telemetry | Assess regional impact |
| Primary database unrecoverable within RTO | DB health, replication state, provider ETA | Engage Data authority and DR approver |
| Regional control plane down while data plane serves | External SLIs healthy, management APIs broken | Assess recovery risk; do not auto-failover |
| Source region risks data loss or storage integrity | Data alarms, I/O/replication errors | Protect data, halt risky writes |
| Shared dependency hits both source and target | DNS/IAM/KMS/network/provider evidence | Verify whether target is genuinely independent |
| Projected recovery exceeds RTO | Incident timeline, recovery estimate | Prepare early failover decision |

### 2.3. Decision Authority

| Role | Typical Authority / Responsibility |
| --- | --- |
| Incident Commander (IC) | Coordination, severity, timeline, delegation, and update cadence |
| DR/Business authority | Declaring disaster or authorizing failover per policy |
| Infrastructure lead | Confirming target region capability and coordinating compute/network/platform |
| Data authority / DBA lead | Accepting recovery point, writer promotion, fencing, and data risk |
| Service owner | Confirming business impact, degraded mode, and service validation |
| Security authority | Decisions on security exceptions, identity/key exposure, and access changes |
| Change approver | Approving emergency changes per governance |
| Operator | Executing approved changes and reporting outcomes |
| Communications lead | Publishing verified status updates |
| Scribe | Logging decisions, owners, timestamps, evidence, and outcomes |

One person may fill multiple roles in smaller incidents, yet data decisions always require Data authority. The IC never substitutes for the DBA/Data owner to accept data loss or promote writers.

## 3. RTO, RPO, and Recovery Milestones

### 3.1. RTO

**Recovery Time Objective (RTO)** is the maximum acceptable duration to restore a service or capability post-disruption per organizational definition. Specify start and end points clearly:

- Does the clock start at service impact or incident declaration?
- Does it end at endpoint health check, successful business transaction, or SLO compliance?
- Does it include data and capacity verification time?
- Does RTO apply per service, per dependency, or end-to-end business process?

Never mark RTO met at "cluster up" if users still cannot complete transactions.

### 3.2. RPO

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured by time or policy. RPO must be tied to data class and business capability:

- Transactional databases may carry tighter RPOs than object uploads.
- Event streams/queues have distinct lag and retention bounds.
- Search indexes can rebuild from a source of truth.
- Caches can usually rebuild, yet session/auth caches may be sensitive.
- Audit/financial records may mandate zero loss or mandatory reconciliation.

RPO is not a guarantee that replicas always hold the latest writes. Under asynchronous replication, failover can lose commits not yet shipped to the target region.

### 3.3. Data Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| **Replication lag** | Time delay or unapplied data volume at replica |
| **Recovery point** | Latest confirmed recoverable data point |
| **RPO achieved** | Estimated data loss relative to policy |
| **Commit acknowledged** | Client received commit confirmation per system semantics |
| **Durability** | Guarantee that confirmed data persists |
| **Consistency** | Reads/writes obey the system's consistency model/constraints |
| **Quorum** | Members required for a decision/commit to succeed |
| **Fencing** | Mechanism preventing old writers/leaders from continuing writes |
| **Reconciliation** | Comparing and resolving data divergence once both sides operate again |

### 3.4. RTO/RPO Are Targets, Not Proof

A 30-minute RTO does not prove a system can fail over in 30 minutes. A 5-minute RPO does not prove current lag stays under 5 minutes. Measure via drills, metrics, and recovery evidence. If RPO cannot be determined mid-incident, mark `unknown` and engage Data authority—never claim compliance blindly.

## 4. DR Architectures and Strategy Selection

### 4.1. Backup and Restore

Target region does not run workloads continuously; during disaster, teams provision infrastructure and restore from backups/snapshots/logs.

- Lower standby cost.
- Longer RTO due to provisioning and restoration.
- RPO depends on backup frequency, log shipping, and integrity.
- Verify backup, key, catalog, and credential accessibility when the source region is down.

Suited to workloads tolerating longer RTOs or backup-policy recovery.

### 4.2. Pilot Light

Core foundational components live in the target region—networking, IAM integrations, key access, images/artifacts, database replication, or automation. Compute/application capacity scales up when needed.

- Faster startup than backup/restore.
- Verify minimal components are genuinely independent.
- Risk discovering missing images, secrets, or quotas too late.

### 4.3. Warm Standby

Target region runs a scaled-down live environment with replicated data and active health monitoring. On failover, scale capacity up and shift traffic.

- Usually lower RTO than pilot light.
- Verify headroom and quotas under load surge.
- Keep configs/secrets/schemas synced with source.

### 4.4. Hot Standby / Active-Passive

Target workloads run continuously and undergo regular checks, while one region serves as active writer/primary for critical data.

- Fast traffic switching.
- Risk concentrates in writer promotion, fencing, and consistency.
- Unintended dual writes across both regions cause split-brain.

### 4.5. Active-Active

Multiple regions serve traffic simultaneously and may accept writes depending on data model.

- Not all databases safely support multi-region writes.
- Must handle conflicts, ordering, idempotency, and per-shard/tenant ownership.
- Failover may be traffic rebalancing rather than promoting one primary.
- Losing one region can overload surviving capacity.

### 4.6. Selection Matrix

| Model | Relative RTO | Relative RPO | Key Challenges |
| --- | --- | --- | --- |
| Backup/restore | Higher | Backup/log dependent | Restore duration, backup access, data validation |
| Pilot light | Medium to high | Replication/backup dependent | Ordered provisioning and scaling |
| Warm standby | Medium to low | Replication dependent | Capacity, config drift, writer switch |
| Hot standby | Lower | Can be low if replication suits | Fencing, promotion, split-brain |
| Active-active | Very low for traffic | Data-design dependent | Conflict resolution, global capacity, consistency |

Never rank architectures solely on theoretical RTO/RPO. Cost, complexity, operational maturity, data semantics, and drillability matter just as much.

## 5. Dependency Map Before Switching Regions

### 5.1. Layers to Inventory

| Layer | Pre-Failover Questions |
| --- | --- |
| DNS / global traffic manager | Are control APIs, authoritative/serving paths, and TTLs independent? |
| Network | Are VPC/VNets, subnets, route tables, firewalls, NAT, egress, and private links ready? |
| Identity / IAM | Can workloads and operators authenticate in the target region? |
| KMS / secrets | Are keys and secrets accessible/unwrappable in the target region? |
| PKI / certificates | Are certs, trust chains, renewals, and mTLS identities valid? |
| Compute / Kubernetes | Are quotas, nodes, autoscalers, images, registries, and runtimes ready? |
| Storage | Do volume/object access, replication, and encryption keys work? |
| Database | What are replica lag, recovery point, writer ownership, and connection endpoints? |
| Queues / streaming | Partition ownership, consumer offsets, backlog, and duplicate handling? |
| Caches / sessions | Can caches rebuild? Do session affinity/TTLs impact users? |
| Search / analytics | Do indexes have a source of truth and rebuild capacity? |
| Observability | Do metrics/logs/traces, synthetics, alerting, and paging run independently? |
| Third-party | Do payment/email/identity/SaaS allowlists accept the new region's egress? |
| Operations | Runbooks, access, approvals, break-glass, contacts, and support contracts? |

### 5.2. Shared Dependencies Can Defeat DR

The target region may share:

- Global IAM/control APIs.
- DNS registrars or global DNS management.
- Account-level KMS root key services.
- Artifact or container image registries.
- Secret managers.
- CI/CD control planes.
- Monitoring, paging, or chat/incident bridges.
- Network backbones, transit gateways, identity federation.
- Third-party API allowlists pinned solely to source-region IPs.

If a shared dependency fails, "a second region" does not equal "an independent recovery path." Classify each dependency as regional, zonal, global/account-level, or external.

### 5.3. Independence Testing

For each critical dependency, record:

- Hosting location and failure domain.
- How authentication works when the source region is down.
- Endpoints/routes used from the target region.
- Owners and escalation contacts.
- Evidence from drills isolating the source region.
- Behavior if the dependency's own control plane fails.

## 6. Infrastructure Workstream: Tasks and Evidence

### 6.1. Network and Traffic

Infrastructure/Network team verifies:

- Target region holds accurate VPC/VNets, subnets, route tables, and firewall/security policies.
- NAT/egress, private endpoints, peering/transit, and IP allowlists.
- Load balancer/Gateway listeners, target registrations, and health checks.
- DNS zones/records, global LB policies, health probes, TTLs, and resolver behavior.
- TLS certificates, SNI, trust bundles, and cross-region mTLS.
- Network capacity, connection tracking, bandwidth, and cross-region links.
- Egress to third parties and return paths.

### 6.2. Compute and Platform

- Quotas/limits for VMs, CPUs, IPs, LBs, storage, GPUs, or managed services.
- Kubernetes nodes, autoscalers, admission policies, CNI/CSI, and ingress.
- Container images, packages/artifacts, bootstrap scripts, and version compatibility.
- Secrets, configs, certificates, service accounts, and workload identities.
- Node pools/instance types and headroom under traffic spikes.
- CronJobs, scheduled tasks, consumers, singleton workers, and leader elections.
- Observability agents and alert routing.

### 6.3. Infrastructure Readiness Checklist

| Item | Evidence |
| --- | --- |
| Network | Routes/ACLs and synthetic connectivity to dependencies |
| Compute | Nodes/instances Ready, quotas, and capacity |
| Platform | Cluster/API, CNI/CSI, ingress/gateway health |
| Images | Artifact digests/versions pullable |
| Identity | Workload tokens/roles and operator access |
| Secrets/keys | Retrievable/decryptable per policy |
| Certificates | Endpoints present valid certs; mTLS handshakes pass |
| LB/DNS | Target health, traffic policies, and resolver probes |
| Monitoring | Metrics, logs, traces, paging, and synthetics |
| External dependencies | Allowlists, callback URLs, and credentials working |

Infrastructure never independently declares data ready. "Cluster Ready" is only one piece of DR readiness.

## 7. Data Workstream: Tasks and Evidence

### 7.1. Database

Data/DB team verifies:

- Current primary/writer and replica status.
- Replication mode: synchronous, asynchronous, quorum-based, or log shipping.
- Lag in time and transaction/LSN/log position.
- Last durable/acknowledged commit and recovery point.
- Whether replication channels are actively applying, paused, errored, or diverged.
- Accessibility and restorability of backups, snapshots, WAL/binlogs/transaction logs.
- Encryption keys, KMS grants, credentials, and endpoints.
- Schema/version migration compatibility with target-region apps.
- Fencing tokens, writer leases, leader/quorum, and proof source cannot keep writing.

No single lag metric fits every engine. Data teams must apply the database/replication engine's true semantics.

### 7.2. Queues and Event Streams

Verify:

- Partition/consumer group ownership.
- Committed offsets/sequences and replication lag.
- Message retention covering outage duration.
- Duplicate delivery and at-least-once semantics.
- Idempotency keys and deduplication windows in target.
- Dead-letter queues, retry storms, and poison messages.
- Producer endpoints/metadata and consumer scaling.
- Key/partition ordering guarantees.

Starting target consumers while source consumers keep running risks duplicate processing. Enforce fencing or verify consumer ownership and offsets.

### 7.3. Object Storage, Caches, and Search

- Object versioning/replication, delete markers, and consistency semantics.
- Replication backlogs and object checksums/integrity.
- Target encryption keys and policies.
- Cache warm-up, session state, and TTLs.
- Search index versions, watermarks, and rebuild sources.
- Backup catalogs and restore access when the source control plane is unreachable.

### 7.4. Data Readiness Checklist

| Item | Evidence |
| --- | --- |
| Writer ownership | Single valid writer; source fenced or proven unable to write |
| Recovery point | LSN/position/timestamp accepted by Data authority |
| RPO | Grounded estimate of potential data loss |
| Replication | Lag, apply state, errors, and consistency |
| Backups | Restore points, checksums, key access, and test evidence |
| Queues | Offsets, consumer ownership, duplicate/retry plans |
| Object data | Replication status, versions/checksums, and key access |
| Schema | App compatibility, migration state, and rollback/forward plan |
| Reconciliation | Process to detect and resolve divergence post-recovery |

## 8. Protecting Data: Fencing, Quorum, and Split-Brain

### 8.1. What Is Split-Brain?

Split-brain happens when two nodes/regions both believe they are primary/writer or accept writes for the same logical dataset. Concurrent writes diverge data, lose updates, create duplicates, or violate business invariants.

Never promote a replica solely because the source region stops answering. A network partition can isolate operators from the source while other clients still send writes to it.

### 8.2. Fencing

Fencing prevents an old writer from continuing writes after ownership moves. Mechanisms vary by system:

- Monotonically increasing fencing tokens/epochs.
- Quorum-based leases/consensus.
- Storage-level reservations or generation checks.
- Verified network isolation.
- Controlled credential/role revocation.
- Provider/engine force-failover mechanisms with strict semantics.

Stopping one VM or blocking one network path is not always enough if alternate writers, paths, or control paths remain unverified. Data owners must know where fencing is actually enforced.

### 8.3. Quorum and Majority

Some systems require quorum to elect leaders or commit writes. Losing a region can leave surviving members short of majority; forcing promotion can break consistency or cause split-brain. Never alter quorum/voter membership mid-incident without deep protocol and policy knowledge.

### 8.4. Read-Only and Write Freezes

When writer ownership or recovery points cannot be verified, consider:

- Halting writes at ingress/application.
- Switching capabilities to read-only if read data stays trustworthy.
- Queueing writes in locations with clear durability and idempotency.
- Pausing background workers to avoid side effects.
- Returning degraded notices rather than accepting transactions prone to loss.

This is a business/data-owner decision, explicitly stating disabled features, temporary data holding locations, and post-recovery processing.

## 9. Failover Coordination Workflow: From Detection to Decision

### 9.1. Phase 1 — Open Incident and Build Situational Awareness

IC records:

- Incident ID, severity, start time, and timezone.
- Affected regions/AZs/services/tenants and user journeys.
- Primary/backup ACKs, Incident Commander, technical lead, and scribe.
- Independent telemetry sources and each source's limits.
- Provider status/tickets, recent changes, and failure domains.
- Target RTO/RPO for critical capabilities.
- Source and target region status.

### 9.2. Phase 2 — Split Workstreams

| Workstream | Output Question |
| --- | --- |
| Infrastructure/Platform | Can the target region run workloads and receive traffic? |
| Network/DNS | Can traffic shift and return under control? |
| Database/Data | Are recovery point, writer ownership, and fencing safe? |
| Application | Are configs, dependencies, schemas, and business flows compatible? |
| Security/Identity | Are operator/workload identities, keys, secrets, certs, and policies right? |
| Observability | Can we measure target region and customer outcomes? |
| Communications | What are verified impact, decisions, RTO/RPO, and next updates? |

Each workstream has an owner, deputy, deliverables, and reporting checkpoint. The IC does not wait for final root cause to ready the target region, yet must block writes until Data authority confirms readiness.

### 9.3. Phase 3 — Go/No-Go Failover Decision

Minimum decision packet:

1. User impact and failure domain.
2. Source region recoverability, provider ETA, and uncertainty.
3. Target RTO/RPO and whether projections exceed them.
4. Target readiness: networking, compute, identity, secrets, keys, capacity, observability.
5. Data readiness: replication, recovery point, lag, backups, fencing, schema.
6. Shared dependencies at risk of simultaneous failure.
7. Blast radius and failover side effects.
8. Approvers/authority, operators, and change record.
9. Stop conditions, rollback/forward-recovery, and communications.
10. Failback plan or interim target operating plan.

### 9.4. Phase 4 — Explicit Decision Record

Sample decision log:

| Field | Sample Value |
| --- | --- |
| Decision ID | DR-DEC-014 |
| Scope | Checkout API + transactional DB, Region A → Region B |
| Rationale | Source data endpoints unavailable; target replica lag 42 seconds |
| RPO | Policy 5 minutes; Data authority accepts recovery point with 42s unreplicated data at risk |
| Writer fencing | Source writer fenced via verified DB/provider mechanism |
| Approval | DR authority + Data authority + Security if needed |
| Operator | One designated DBA; one Infrastructure operator for traffic |
| Guardrails | 1% canary, business transactions, DB error/lag, and duplicate monitoring |
| Stop conditions | Writer ambiguity, integrity errors, target capacity breach, or canary SLI drop |
| Next review | IC-designated checkpoint with timezone |

This is a hypothetical example—never copy these RPO/lag/approval numbers as defaults.

## 10. Technical Sequence of Regional Failover

Exact sequence depends on architecture. The steps below form a coordination framework; Data and Infrastructure owners adapt to system semantics.

~~~mermaid
flowchart TD
    A["Detect regional impact"] --> B["IC opens incident and assigns workstreams"]
    B --> C["Assess source, target and shared dependencies"]
    C --> D{"Failover approved?"}
    D -- "No" --> E["Mitigate in source / degraded mode / keep assessing"]
    D -- "Yes" --> F["Protect source writes and fence old writer"]
    F --> G["Data owner validates recovery point and promotes target"]
    G --> H["Infrastructure validates network, compute, identity and capacity"]
    H --> I["Application smoke tests and dependency checks"]
    I --> J["Canary traffic shift with guardrails"]
    J --> K{"SLI, data and capacity healthy?"}
    K -- "No" --> L["Stop shift; follow approved rollback or forward recovery"]
    K -- "Yes" --> M["Expand traffic in controlled stages"]
    M --> N["Verify transactions, queues, observability and customer flows"]
    N --> O["Declare mitigated / recovered per policy"]
    O --> P["Operate in target and plan failback separately"]
~~~

### 10.1. Before Shifting Traffic

- Confirm source writer is fenced or ownership guarantees zero source writes.
- Data authority logs recovery point and actual RPO exposure.
- Target database is promoted or opened in proper read/write mode.
- Network routes/firewalls, LB targets, ingress, certificates, and DNS are ready.
- Workload identities, secrets, KMS, and external allowlists work.
- App versions/configs/schemas match target data.
- Queue consumers/background jobs have explicit ownership.
- Synthetics and target monitoring are verified.
- Customer communications are drafted.

### 10.2. Staged Traffic Shifting

One typical progression:

1. Internal synthetics or test tenants.
2. Operator-controlled smoke tests using idempotent test data.
3. Small canary cohort or traffic weight if supported by global traffic manager.
4. Watch error rates, latency, saturation, DB writes, queue lag, and duplicates.
5. Expand in stages per policy.
6. Halt immediately if stop conditions trigger.
7. After 100% cutover, keep observing across the runbook's stabilization window.

No universal canary percentage fits all; pick based on traffic-steering granularity, sample size, business risk, and tenant isolation.

### 10.3. DNS and Caching

Updating DNS does not switch clients immediately:

- Resolver caches retain old records until TTL expires.
- OSes/runtimes/browsers may cache longer per implementation.
- Existing TCP/HTTP2/WebSocket connections continue hitting the old region.
- Mobile clients and third-party resolvers vary in behavior.
- DNSSEC, delegation, and authoritative health introduce separate failure modes.
- Negative caching can linger `NXDOMAIN`/`SERVFAIL` even after records are fixed.

Check authoritative answers, recursive resolvers, and client vantage points. Short TTLs must be set ahead of incidents; lowering TTL mid-incident does not expire existing cached records.

### 10.4. Global Load Balancers, Anycast, and BGP

With global traffic managers, CDNs, anycast, or BGP, steering relies on health policies, route advertisements, or weights. Ensure:

- Health checks verify deep functionality, not merely TCP open.
- Check route propagation and traffic distribution.
- Account for asymmetric routing, egress IPs, firewall allowlists, and return paths.
- Avoid broad BGP/route edits without network authority.
- Verify real client cohorts rather than relying solely on control portals.

## 11. Database Promotion and Recovery Points

### 11.1. Pre-Promotion

Data authority must confirm:

- Where primary/source remains reachable and whether it might still accept writes.
- Which replica holds the best recovery point and apply state.
- Replication lag / last received / last applied positions.
- Whether recently acknowledged commits risk loss.
- Whether replication channels show gaps or corruption.
- Whether backups/logs suffice if replicas are unusable.
- Proof fencing is enforced.
- Engine quorum/leader/lease semantics.
- Whether apps can connect to the new writer endpoint.

### 11.2. Asynchronous Replication

In asynchronous replication, source commits may acknowledge before targets receive/apply them. On sudden source loss:

- Targets may miss the latest transactions.
- Replication lag may be reported in time, bytes, or log positions.
- Real data loss depends on write rate and network/replica state.
- A dashboard lag number may be stale or fail to reflect the last committed transaction.

Never claim RPO compliance from a single lag graph. Check log positions/commit metadata and engine semantics.

### 11.3. Synchronous Replication and Quorum

Synchronous replication reduces lost commits yet depends on topology, quorum, acknowledgment semantics, and failure behavior. Some configs require durable replica writes; others acknowledge log receipt or engine-specific quorum. Read the actual database guarantees rather than assuming from the word "sync."

### 11.4. Promotion, Fencing, and Endpoints

Post-promotion:

- Verify target is the sole writer.
- Ensure old source cannot write or remains isolated.
- Point endpoints/service discovery to the new writer.
- Clear/refresh connection pools and client DNS caches per runbook.
- Keep schema/DDL/migration state aligned.
- Manage replication back toward the old source; never auto-enable reverse replication before inspecting state.
- Run idempotent transaction smoke tests and verify commits.

### 11.5. When No Trustworthy Recovery Point Exists

If replicas fail or recovery points are unclear:

- Never pretend RPO is met.
- Engage Data authority and Business authority.
- Assess backup/log restore feasibility and duration.
- Consider read-only/degraded mode.
- State potential data loss and unverified scope transparently.
- Log decisions and approvals before opening writes on the target.

## 12. Queues, Events, and Background Workers During Failover

### 12.1. Ownership and Duplicate Processing

Queue/event systems commonly guarantee at-least-once delivery. Running consumers simultaneously in source and target processes messages twice. Require:

- Fencing consumer groups or confirming source consumers stopped.
- Pinpointing committed offsets/sequences/partition owners.
- Ensuring idempotency keys and dedupe stores are ready in target.
- Checking visibility timeouts, retry policies, and dead-letter queues.
- Never resetting offsets merely to "turn queues green."
- Preserving per-key/partition ordering where business logic requires it.

### 12.2. Background Jobs and Singleton Tasks

Jobs like billing, settlement, report generation, emails, schedulers, leader workers, or cleanup need explicit ownership. Shifting app traffic while leaving old schedulers running triggers duplicate side effects.

### 12.3. Replay and Reconciliation

Before replaying backlogs:

- Identify transactions committed in DB whose queue messages were never ACKed.
- Enforce idempotency and deduplication.
- Inspect consumer lag, oldest message age, and DLQs.
- Test on a small cohort first.
- Have Data owners verify counts and business invariants.
- Watch downstream rate limits/capacity.

## 13. Capacity and Overload in the Target Region

Standby regions often run scaled down. Receiving 100% traffic can trigger:

- Exhausted CPU/memory, connection pools, and DB IOPS.
- Depleted egress, NAT ports, bandwidth, LB quotas, and IP pools.
- Autoscaler failures due to quotas, image pulls, or control API limits.
- Rate limits on shared KMS, identity, or third-party APIs.
- Cache cold-starts spiking DB/origin load.
- Retry storms multiplying initial traffic load.

### 13.1. Capacity Gate

| Component | Checks |
| --- | --- |
| Compute | N+1/N-1, node counts, CPU/memory, quotas, autoscaling |
| Database | Connections, IOPS, storage, CPU, replica apply, locks/transactions |
| Network | Bandwidth, NAT/conntrack, egress, firewall and LB limits |
| Queues | Partition counts, consumer capacity, retention, and backlog |
| Caches | Warm-up, hit rates, evictions, origin load |
| Third-party | Rate limits, IP allowlists, callback endpoints |
| Observability | Ingest capacity, alert routing, log volume |
| Cost guardrails | Burst capacity and DR spend authority |

### 13.2. Load Shedding and Degraded Mode

If target lacks full capacity, Service owners may:

- Prioritize critical user journeys.
- Disable non-critical background jobs.
- Limit expensive reports/searches/exports.
- Queue/backpressure with clear durability.
- Cap request rates or concurrency.
- Use read-only mode if write safety is unverified.
- Defer non-essential batch jobs.

Every degraded mode must be communicated clearly with an owner assigned to restore full features post-incident.

## 14. Security, Identity, Secrets, and Keys

Regional failover alters source IPs, workload identities, network paths, and key locality. Verify:

- Operator access and break-glass work independently of the source region.
- IAM roles/policies and workload identities are configured in target.
- KMS keys are usable in target and policies grant the right principals.
- Secret managers/replication hold current secret versions and audits.
- TLS certificates, trust bundles, mTLS identities, and DNS names match.
- Third-party IP allowlists/callback URLs are updated.
- Security monitoring and audit logs remain accessible.
- Never broaden privileges or disable security controls just to force traffic through.

If keys or identities are compromised, never carry suspect credentials into the standby region without Security authority review.

## 15. When the Source Region Control Plane Also Fails

A regional incident can break management APIs while workloads stay running. Distinguish:

- Data plane still serving yet unable to scale/repair.
- Control plane down blocking LB/DNS/DB changes.
- Regional service status not reflecting tenant-specific resources.
- Cloud global control plane working while regional endpoints fail, or vice versa.
- API timeouts occurring after operations already succeeded.

### 15.1. Handling Rules

- Check provider operation IDs and audits/statuses before retrying.
- Avoid creating duplicate resources from client timeouts.
- Verify target region has independent control paths and quotas.
- Keep approved break-glass ready.
- Avoid ad-hoc off-runbook commands merely because consoles are unreachable.
- Maintain incident bridges, runbooks, and status channels outside the failure domain.

## 16. Roles and Communication Between Infrastructure and Data

### 16.1. Two Groups with Distinct Outputs

**Infrastructure** proves the target region can run the service:

- Networking, compute, platform, storage plumbing, IAM integration, key/secret access.
- Traffic steering, DNS/LBs, certificates, and capacity.
- Monitoring/paging and external connectivity.

**Data** proves the target region can serve accurate data:

- Recovery point, replication lag, consistency, and data integrity.
- Writer ownership, fencing, quorum, and promotion.
- Queue offsets, duplicates/replay, and schema compatibility.
- Backups/restores, reconciliation, and data validation.

Both groups operate under an explicit contract: Infrastructure never opens write traffic before Data confirms the writer; Data never promotes until Infrastructure verifies target networking/identity/storage meet preconditions.

### 16.2. Workstream Read-Back

At every checkpoint, owners report:

- Status: READY / NOT READY / UNKNOWN / BLOCKED.
- Evidence and measurement timestamp.
- Scope: region, AZ, service, tenant, shard.
- Risks and missing preconditions.
- Approving authority.
- Next update timestamp.

Never accept "it's done" without evidence and owner confirmation.

### 16.3. Sample Decision Gates

| Gate | Infrastructure | Data | IC / Authority |
| --- | --- | --- | --- |
| G1: target reachable | Network/compute/identity path | Replica reachable | IC records |
| G2: data safe to promote | Target storage/network ready | Recovery point, fencing, quorum | Data authority approves |
| G3: application ready | LB/ingress/certs/capacity | Writer endpoint, schema, queues | Service owner approves |
| G4: traffic canary | Traffic policy/monitoring | Transaction correctness | IC/change authority approves |
| G5: expand traffic | Capacity and dependency headroom | Lag/backlog/consistency steady | IC continues or stops |
| G6: recovery declared | Platform/observability healthy | Data validated | Authority/IC per policy |

## 17. Checkpoint-Based Failover Runbook

### 17.1. Pre-Failover

1. Open incident, ACK responder, and establish IC.
2. Identify user impact, failure domain, and provider status.
3. Log RTO/RPO by capability.
4. Engage Infrastructure, Data, Application, Security, and Communications.
5. Check whether source region still accepts writes/traffic.
6. Check target region, shared dependencies, and capacity.
7. Gather replication lag/recovery point and engage Data authority.
8. Prepare decision packet, approvals, and change record.
9. Prepare customer updates and degraded modes.
10. Define stop conditions and rollback/forward-recovery paths.

### 17.2. During Execution

1. Authority declares failover per policy.
2. Source writes frozen/fenced via verified mechanism.
3. Data owner verifies recovery point and approves promotion.
4. DBA/operator promotes target per engine runbook.
5. Infrastructure confirms networking, identity, keys, secrets, compute, ingress, and LBs.
6. Application owner verifies configs/schemas/dependencies.
7. Queue/scheduler/worker ownership transfers under control.
8. Internal synthetics and business smoke tests execute.
9. Canary traffic shifts while watching guardrails.
10. Expand in stages and log decision milestones.

### 17.3. Post-Failover

1. Verify public and internal user journeys.
2. Verify single writer, replication, commits, and data invariants.
3. Check queue backlogs, retries, DLQs, and duplicates.
4. Check capacity, latency, error rates, and dependencies.
5. Check monitoring, paging, logs/traces, and support ownership.
6. Send status update detailing restored scope and actual RPO.
7. Record degraded features and their owners.
8. Protect the source region against automatically resuming writes.
9. Plan interim operations and separate failback.
10. Complete shift handover with read-back/ACK.

## 18. Failback: Returning to the Source Region

Failback is a separate incident/change carrying equal or higher risk than failover. Never fail back automatically the instant a provider marks the source region healthy.

### 18.1. Pre-Failback Preconditions

- Source-region root cause fixed or reliably contained.
- Source infrastructure, networking, identity, keys, secrets, and capacity verified.
- Data replication from target back to source caught up or accepted by Data authority.
- Schemas/versions compatible.
- Queue offsets and background worker ownership planned.
- No stale writer or stale state left in source.
- Maintenance/change window and approvals secured.
- Rollback/forward-recovery plan ready if failback breaks.

### 18.2. Failback Sequence

1. Keep target as active writer/source of truth.
2. Recover source region in a non-writable standby state.
3. Establish replication from target to source per engine-supported procedures.
4. Verify lag, consistency, and recovery point.
5. Fence target writer per protocol before promoting source.
6. Data authority confirms source may accept writes.
7. Shift endpoints/traffic incrementally.
8. Run canary, transaction, queue, and capacity validation.
9. Expand traffic while monitoring both regions.
10. Decommission/clean up temporary target resources only with owner and approval.

### 18.3. When to Defer Failback?

- Source region remains unstable.
- Data divergence unresolved.
- Reverse replication unstable.
- Target handles traffic/capacity smoothly and business does not demand rushing back.
- Cost/risk of switching back outweighs benefits.
- Insufficient staffing/authority to coordinate safely.

A service may run temporarily in the target region longer than planned if security, cost, compliance, and capacity are authorized. Mark this explicitly as **DR operating mode** with an owner and review date.

## 19. Rollback, Stop Conditions, and Forward Recovery

### 19.1. Stop Conditions

Halt traffic expansion if:

- Writer ownership turns ambiguous or source may still be writing.
- Recovery point exceeds RPO without authority approval.
- Transaction/data correctness fails.
- mTLS/identity/authorization fails.
- Target capacity or dependency headroom runs short.
- Error rate/latency breaches guardrails.
- Queue duplicates/replay cause bad side effects.
- Observability cannot assess system state.
- Provider/control operations enter unknown states.

### 19.2. Rollback Is Not Always Simple

Once the target accepts writes, shifting traffic back to source is not a trivial rollback—the source is now stale. Returning requires reverse replication, fencing, and re-promotion. When returning safely is impossible, use **forward recovery** in the target region: fix faults where the current source of truth lives.

### 19.3. Change Record

Every change logs:

- Hypothesis, evidence, and goal.
- Scope, service, region, tenant, and blast radius.
- Approver, one operator, and observer.
- Baseline, canary, and stop conditions.
- Rollback/forward-recovery plan.
- Post-change outcome and next checkpoint.

## 20. End-to-End Recovery Verification

### 20.1. Do Not Stop at Health Checks

Health checks often test only a process/port. Recovery requires verifying:

| Layer | Evidence |
| --- | --- |
| DNS/traffic | Resolver answers, routing, client cohorts, and traffic split |
| TLS/security | Certificates, SNI, trust, mTLS, IAM, tokens |
| Application | Logins, checkouts, APIs, business transactions |
| Database | Writer, commits, consistency, replication, and integrity |
| Queues | Consumer ownership, offsets, backlog, DLQ, duplicates |
| Storage | Reads/writes, checksums, encryption keys, objects/versions |
| Capacity | CPU/memory, DB connections, IOPS, egress, quotas |
| Observability | Metrics/logs/traces, synthetics, paging, alert ACKs |
| Operations | Runbooks, access, provider tickets, support owners |
| Business | Critical journeys, customer cohorts, reconciliation |

### 20.2. Status Milestones

- **Prepared:** target readied, not yet taking production traffic.
- **Failover in progress:** ownership/traffic switch underway.
- **Mitigated:** impact dropped per criteria; degraded features or RPO work may persist.
- **Recovered:** critical user journeys, data integrity, and operational controls meet policy.
- **Fully restored:** redundancy, replication, monitoring, capacity, and intended topology restored; failback may be a separate change.
- **DR operating mode:** target runs instead of source long-term, with authority, owner, and review date.

Never claim "fully restored" solely because traffic moved to target.

## 21. Observability and Independent Evidence in Regional Incidents

When the source region fails, monitoring hosted inside it often fails alongside. Maintain:

- Synthetics from multiple regions/providers/networks.
- Client-side telemetry by cohort.
- Cloud provider regional/global status.
- LB/global traffic metrics.
- Database replication telemetry in target.
- Independent DNS probes and authoritative/recursive measurements.
- Node/host telemetry forwarded out of the failure domain.
- Paging/bridges outside the source region.
- Audit logs stamped in UTC with trusted time sources.

If telemetry is missing, log `unknown/unobservable`—never "healthy." Check timestamps and clock skew before correlating cross-region logs.

## 22. Case Study A: Source Region Loses Data Plane, Warm Standby Target

**Hypothetical scenario:** An API and transactional DB serve from Region A. A network/storage fault breaks most requests in A. Region B runs warm standby with an asynchronous replica. This is a training example, not a real system.

### 22.1. Timeline

| Time ICT | Evidence | Decisions / Interpretation |
| --- | --- | --- |
| **09:00** | External synthetics in A spike timeouts; B healthy | Confirm user impact and initial target health |
| **09:04** | LB in A loses many healthy targets | Broad data-plane impact |
| **09:08** | Provider reports regional network degradation, no ETA | IC opens Infrastructure/Data workstreams |
| **09:12** | Target DB replica B lags 70s; RPO policy is 5m | Hold promotion; Data checks log position and commits |
| **09:18** | Source A retains active writer connections | Must fence to prevent dual writers |
| **09:24** | DR authority approves conditional failover; Data authority accepts recovery point and logs exposure | Decision recorded |
| **09:30** | Source writer fenced; Data verifies target replica | Promotion cleared |
| **09:36** | Target B promoted as sole writer | Internal data path tested |
| **09:42** | B ingress/certs/egress/identity pass smoke tests | Infrastructure READY |
| **09:48** | 1% canary traffic shifted to B | Watch SLIs and transactions |
| **10:00** | Error rate/latency stable, queue lag ticks up within guardrails | Expand in batches |
| **10:15** | Critical journeys pass; Data reconciliation continues | Mitigated/recovered per policy, not yet fully restored |

### 22.2. Coordination

- IC coordinates, DR authority approves, Data authority accepts recovery point.
- Infrastructure shifts traffic only after Data confirms writer/fencing.
- Application validates schemas/configs/dependencies.
- Communications transparently shares replication-lag exposure risk and actual state.
- Scribe logs every gate and operator.

### 22.3. Lessons Learned

- Target health does not prove latest data replicated.
- Lingering source writer connections are why fencing is mandatory.
- Traffic shifts follow promotion rather than running amid writer ambiguity.
- RPO exposure must be explicit and authority-approved.
- Queues and data reconciliation often continue after user journeys recover.

## 23. Case Study B: Source Control Plane Fails While Data Plane Still Serves

**Hypothetical scenario:** Region A management APIs go unreachable. Existing workloads, databases, and LBs keep serving; HPA and repair/scaling are blocked. Region B can run yet does not yet need traffic.

### 23.1. Assessment

- Synthetics/client SLIs in A remain healthy.
- LB/backend metrics and DB transactions stay healthy.
- Control APIs, autoscaler, and provisioning fail.
- Capacity headroom in A is gradually tightening.
- Region B readiness and data replication are verified independently.
- Provider gives no firm ETA.

### 23.2. Decision

Do not fail over solely for a control-plane outage. The IC and authority assess recovery risk, headroom, and whether a second fault would drop the data plane. Keep B warm/ready while holding traffic in A unless policy triggers fire or authority decides otherwise. If failing over later, still verify writer/fencing and recovery point.

### 23.3. Lessons Learned

A regional control-plane outage may warrant incident management and DR readiness without immediate traffic failover. Switching regions while the data plane stays healthy can add unnecessary DNS, replication, and capacity risk.

## 24. Case Study C: Traffic Failover Succeeds Yet Data Is Unsafe

**Hypothetical scenario:** Traffic moved to Region B when A stopped answering. Source A actually kept several app workers writing to its database. B was promoted without verified fencing. Later, the network partition healed and both sides accepted writes.

### 24.1. Signals

- Same business key holds two conflicting versions.
- Audit logs show two writers/epochs overlapping in time.
- Replication channel throws conflicts or divergence.
- Queue consumers ran in both A and B.
- Customers observe inconsistent results.

### 24.2. Response

1. IC engages Data/Security authorities immediately and halts traffic expansion.
2. Data owner identifies writers, epochs, divergence timestamp, and data scope.
3. Fence one side via verified protocol; never pick the "newer" record by wall-clock timestamp alone.
4. Preserve evidence, backups/snapshots, and transaction logs.
5. Determine source of truth via business invariants and commit semantics.
6. Build a tested, approved reconciliation plan.
7. Check queue/consumer duplicates and idempotency.
8. Re-open writes only with one valid writer and Data authority sign-off.
9. Communicate accurately about potentially corrupt/lost data scope.
10. Focus postmortem on fencing/decision gates and drill gaps.

### 24.3. Lessons Learned

Traffic availability cannot compensate for broken data integrity. Fencing must be verified before promotion; never treat a network partition as proof the old writer stopped.

## 25. Stakeholder Communications and Updates

### 25.1. Required Content

- Incident ID, timestamp, and timezone.
- Affected services, regions, user journeys, and cohorts.
- Verified facts, unknowns, and confidence levels.
- Target RTO/RPO and recovery point if approved by Data authority for disclosure.
- Failover/failback decisions and authorities.
- Status of traffic, data, capacity, and degraded features.
- Ongoing actions, owners, and next update time.

### 25.2. Pre-Failover Update Template

> **[INC-EXAMPLE-830 | Regional service disruption | 09:20 ICT]** A subset of transactions in Region A is failing due to network/storage issues. Standby infrastructure in Region B is currently under readiness verification by Infrastructure and Data teams. The database replica in B shows replication lag requiring validation; write authority and production traffic have not yet moved. The Incident Commander is coordinating DR and Data authorities to decide based on RTO/RPO and data integrity. Next update on the announced schedule.

### 25.3. Post-Failover Update Template

> **[INC-EXAMPLE-830 | Regional failover | 10:05 ICT]** Partial service traffic has shifted to Region B after the Data team confirmed a single active writer and an authority-approved recovery point. Key validation transactions are succeeding; teams continue monitoring latency, queue backlog, capacity, and data reconciliation. Certain background functions remain in degraded mode. We have not yet declared fully restored and will update after the next verification cycle.

Never release RPO exposure numbers, data loss figures, or ETAs externally before owners/authorities confirm them.

## 26. Handover and Shift Management

Regional failovers often span multiple shifts. Handovers must cover:

- Current IC, backup, incoming IC, and ACK.
- Source/target regions, traffic split, and writer owner.
- Recovery point, RPO exposure, replication lag, and fencing status.
- Queue ownership, consumer offsets, and background jobs.
- Capacity, dependency limits, third-party allowlists.
- Open changes, operation IDs, stop conditions, and rollback/forward plans.
- Provider tickets, authority decisions, and next update time.
- Monitoring coverage, new alerts, and escalation paths.
- Customer communications and undisclosed items.
- Open work, owners, deadlines, and read-back.

The incoming shift must read back critical risks—especially writer ownership, source fencing, and recovery point.

## 27. Sample Runbook: Regional Failover

~~~markdown
# Regional failover runbook — <service>

## 1. Incident Context
- Incident ID / severity / start time (UTC):
- Source region / target region:
- Affected user journeys / tenants / regions:
- IC / backup / technical lead / scribe:
- DR authority / Data authority / Security approver:
- RTO / RPO by capability:
- Provider status / support ticket:

## 2. Source Region
- Data plane status:
- Control plane status:
- Current writer/leader and source fencing:
- Can source still accept writes?
- Recovery estimate and confidence:
- Observability limitations:

## 3. Target Infrastructure
- Network / routes / firewalls / egress:
- Compute / clusters / quotas / capacity:
- LB / ingress / DNS / traffic manager:
- IAM / KMS / secrets / certificates:
- Images / configs / schemas / external allowlists:
- Monitoring / paging / synthetics:

## 4. Target Data
- Database engine / replicas / replication mode:
- Last received/applied position:
- Replication lag and last acknowledged commit:
- Recovery point and estimated RPO exposure:
- Quorum / writer lease / fencing evidence:
- Queue offsets / consumer ownership / DLQs:
- Object replication / checksums / backups:
- Data authority approval:

## 5. Decision
- Failover approved? By whom and when:
- Scope (service, tenant, shard, capability):
- Decision ID / change ID:
- Operator and observer:
- Stop conditions:
- Customer update and next checkpoint:

## 6. Execution
- Source writes fenced:
- Target promoted / single writer verified:
- Infrastructure READY:
- Application and dependency smoke tests:
- Internal synthetics:
- Canary traffic stage and outcome:
- Expansion approval:
- Queue/scheduler ownership transferred:

## 7. Recovery and Handover
- Business transactions and data integrity:
- Traffic distribution / latency / errors:
- Capacity / backlog / dependencies:
- Mitigated / recovered / fully restored / DR operating mode:
- Remaining data reconciliation:
- Failback owner and prerequisites:
- Open risks / owners / due dates:
- Next IC read-back and ACK:

## 8. Postmortem
- Timeline, evidence, and decision log:
- RTO/RPO achieved:
- Fencing/replication/traffic lessons:
- Runbook/drill improvements:
- Action owners, due dates, and retests:
~~~

## 28. Failover Pseudo-Policy

~~~yaml
# PSEUDO-POLICY — learning illustration, not deployable config.
service_id: payments-api-production

disaster_recovery:
  source_region: region-a
  target_region: region-b
  activation:
    require_incident_commander: true
    require_dr_authority: true
    require_data_authority_for_writer_change: true
    evaluate_user_impact_and_recovery_estimate: true
  objectives:
    rto_by_capability_required: true
    rpo_by_data_class_required: true
    actual_recovery_point_must_be_recorded: true

infrastructure_gate:
  network_and_egress_verified: true
  compute_quota_and_headroom_verified: true
  iam_kms_secrets_and_certificates_verified: true
  ingress_lb_dns_and_external_allowlists_verified: true
  observability_and_paging_verified: true

data_gate:
  replication_state_and_lag_verified: true
  recovery_point_accepted_by_data_authority: true
  old_writer_fenced_before_promotion: true
  single_writer_or_valid_multiwriter_protocol_verified: true
  queue_offsets_and_consumer_ownership_verified: true
  backup_and_reconciliation_plan_available: true

traffic:
  internal_smoke_test_required: true
  canary_before_expansion: true
  stop_on_data_integrity_or_writer_ambiguity: true
  verify_business_transactions: true

failback:
  separate_approval_required: true
  source_health_and_data_sync_required: true
  target_writer_fenced_before_source_promotion: true
  staged_traffic_shift_required: true

communications:
  report_confirmed_impact_and_unknowns: true
  disclose_rpo_exposure_only_after_authority_approval: true
  maintain_update_cadence_and_handover: true
~~~

## 29. Regional Failover Drill Matrix

Execute via tabletop, staging, isolated sandboxes, or approved production change windows. Never intentionally take down a production region, kill replication, or trigger live split-brain to test. Every scenario needs scope, blast radius, stop conditions, rollback/forward-recovery, a coordinator, and evidence.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **RF01** | One AZ lost, region keeps serving | Avoid premature regional failover; evaluate N+1 |
| **RF02** | Regional data-plane outage | IC scopes impact and opens right workstreams |
| **RF03** | Regional control-plane outage, workloads still serve | Assess recovery risk and keep data path safe |
| **RF04** | Provider ETA exceeds RTO | Decision packet and DR authority engaged |
| **RF05** | Target region lacks compute quota | Caught pre-traffic shift; capacity plan applied |
| **RF06** | Target network routes/egress incomplete | Readiness gate blocks opening traffic |
| **RF07** | IAM/KMS is a shared dependency | Verify target independence and key access |
| **RF08** | DNS control API fails while serving holds | Use approved backup traffic steering |
| **RF09** | DNS TTL/cache slows client shift | Track resolver/client cohorts and persistent connections |
| **RF10** | Global LB health check too shallow | Run business synthetics before shifting |
| **RF11** | Target DB replica lag exceeds RPO | Data authority blocks promotion until accepted |
| **RF12** | Async replica misses unreplicated commits | Log RPO exposure and explicit decision |
| **RF13** | Sync replication loses quorum | Avoid blind promotion or naive quorum edits |
| **RF14** | Source retains writer after network partition | Fencing verified prior to target promotion |
| **RF15** | Both regions accept writes | Halt traffic expansion, preserve evidence, handle split-brain |
| **RF16** | Source recovers after target accepted writes | Do not auto-failback; retain target as source of truth |
| **RF17** | Queue consumers run in both regions | Fencing/offset ownership and idempotency verified |
| **RF18** | Retry storm post-failover | Backpressure, dedupe, and downstream protection |
| **RF19** | Duplicate background schedulers run | Singleton ownership transferred cleanly |
| **RF20** | Object replication lag and delete markers | Data owner evaluates versions/checksums and recovery |
| **RF21** | Search index stale while DB accurate | Rebuild/reindex from source of truth |
| **RF22** | Target cert/SNI mismatches hostname | TLS/mTLS verified before public traffic |
| **RF23** | Third-party allowlist pins old source IP | Egress/callback dependencies verified |
| **RF24** | Container image registry in source region lost | Target has artifacts/digests and supply-chain path |
| **RF25** | Secret manager unreachable from target | Workload identity/secret fallback verified |
| **RF26** | Monitoring/paging lives inside source region | Independent telemetry and bridges operate |
| **RF27** | Clock skew between regions | Tokens/certificates/log timelines verified |
| **RF28** | Warm standby target overloads at 100% traffic | Load shedding/capacity plan passes |
| **RF29** | DB promotion succeeds yet app schema incompatible | App/Data gate blocks opening traffic |
| **RF30** | Backup restore when replicas unusable | Restore point, checksums, keys, and RPO proven |
| **RF31** | Control API times out after succeeding | Operation ID/resource state checked before retry |
| **RF32** | Operators locked out when source region fails | Break-glass access works with approval and audit |
| **RF33** | Security compromise coincides with regional outage | Security authority and credential rotation coordinated |
| **RF34** | Failback attempted while source still unstable | Keep target; avoid premature return |
| **RF35** | Reverse replication shows lag/divergence | Data authority confirms recovery point prior to failback |
| **RF36** | Traffic shift spikes latency/5xx | Canary stop conditions and forward recovery execute |
| **RF37** | Clients hold connections to source post-DNS cutover | Existing connection behavior measured and handled |
| **RF38** | Multiple business capabilities share one DB | Dependency graph and recovery sequence clear |
| **RF39** | Incident spans multiple shifts | Handover of writer, RPO, traffic split, risks, and ACK |
| **RF40** | Concurrent Sev1 arrives during failover | Backup catches new alert; IC maintains coverage |
| **RF41** | Data reconciliation finds duplicate/lost events | Owner, evidence, and replay/idempotency plan clear |
| **RF42** | Target has capacity yet downstream rate limits are tight | Third-party/dependency capacity gate passes |
| **RF43** | RTO met while RPO missed | Status never hides data exposure; authority approves |
| **RF44** | Traffic shifted yet alerts still route to source | Paging/observability ownership moves cleanly |
| **RF45** | Postmortem and regional failover retest | Actions have owners, deadlines, and drill evidence |

### 29.1. Evidence to Preserve

- Scenario ID, service, regions, environment, and approvals.
- UTC timeline, incident roles, ACKs, and authority decisions.
- Source/target infrastructure readiness and failure domains.
- Target RTO/RPO, actual recovery point, replication lag, and RPO exposure.
- Fencing evidence, writer epoch/lease/quorum, and promotion outcome.
- DNS/LB/routes, traffic percentages, canary metrics, and stop conditions.
- Transaction correctness, queue offsets, duplicates, backlog, and reconciliation.
- Capacity, external dependencies, IAM/KMS/secrets, and observability.
- PASS/FAIL/BLOCKED, open risks, owners, due dates, and retests.

## 30. Metrics for Evaluating DR Capability

| Metric | Purpose | Limitations |
| --- | --- | --- |
| **RTO achieved by capability** | Measure recovery time per business journey | Requires explicit start/end definitions |
| **RPO achieved by data class** | Measure actual data loss | Needs recovery point and commit semantics |
| **Failover decision time** | Time to assemble decision packet/authority | Never incentivize rushing with missing data |
| **Target readiness coverage** | Measure dependency/capacity readiness | Green checklists need real evidence |
| **Replication lag at decision** | Measure exposure at promotion | Single metric can be stale or miss last commits |
| **Writer fencing verification** | Measure split-brain prevention | Must test against real semantics |
| **Traffic shift convergence** | Time until clients actually switch | DNS caches/open connections vary |
| **Business transaction success** | Verify real serving | Needs representative cohorts/regions |
| **Queue recovery time** | Measure backlog/consumer restoration | Look beyond raw queue depth |
| **Target capacity headroom** | Assess post-failover load survival | Must load-test at peak |
| **Failback completion and safety** | Measure controlled return | Failback is not always immediately necessary |
| **Independent observability coverage** | Measure visibility when source is down | Sources may share failure domain |
| **Decision log completeness** | Audit authority/operators/evidence | Records do not guarantee decisions were optimal |
| **Drill retest closure** | Confirm actions were validated | Closed tickets alone are not evidence |

### 30.1. Report Service and Data Recovery Separately

Never collapse everything into one availability figure. Report at minimum:

- **Service availability:** do user journeys work in target?
- **Data recovery:** recovery point, RPO exposure, integrity, and reconciliation?
- **Operational readiness:** capacity, security, monitoring, support, and failback?
- **DR state:** prepared, failover in progress, mitigated, recovered, fully restored, or DR operating mode?

## 31. Blameless Postmortem

### 31.1. Investigation Questions

1. Were failover triggers detected and triaged accurately?
2. Were provider ETAs and recovery confidence solid enough for decisions?
3. Did target region share any dependencies in the same failure domain?
4. Were RTO/RPO defined per business capability and data class?
5. Were replication lag/recovery points trustworthy and approved by Data authority?
6. How was the source writer fenced, and what proved it?
7. Did queue consumers, schedulers, and background jobs have clear ownership?
8. Did traffic shifting account for DNS caches, persistent connections, and third-party allowlists?
9. Did target capacity handle peak load, cache warm-up, and downstream limits?
10. Were identity, KMS, secrets, certificates, and observability independent?
11. Did any step retry unclear operations or introduce split-brain risk?
12. Was failback attempted too soon or without reverse replication?
13. Did customer communications accurately disclose RPO exposure and degraded features?
14. Did shift handovers preserve writer ownership, traffic splits, and open risks?
15. Which actions have owners, deadlines, and drill retests?

### 31.2. Sample Action Items

| Finding | Improvement | Verification |
| --- | --- | --- |
| Target lacked quota | Capacity reservations and quota alerts | RF05/28 |
| Replication lag disconnected from RPO | Per-data-class recovery-point dashboard | RF11/12 |
| Source writer unfenced | Fencing mechanism and promotion gate | RF14/15 |
| DNS changed yet clients kept hitting source | Multi-vantage synthetics and connection tracking | RF08/09/37 |
| Duplicate queue consumers | Ownership/offset runbooks and idempotency | RF17/19/41 |
| KMS/IAM tied to source region | Target independence test | RF07/32 |
| Monitoring shared source region | Independent external synthetics and paging | RF26/44 |
| Failback lost new data | Reverse replication + writer-transfer drill | RF16/34/35 |
| RTO met yet RPO missed | Data authority decision record and comms template | RF43 |
| No owner for DR operating mode | Review date, cost/security owners, and exit criteria | RF39 |

Postmortems focus on systemic conditions, dependencies, decision gates, and information available at decision time. Never blame individuals for missing an unmapped dependency if the organization lacked inventory or tooling to expose it.

## 32. Practice Exercise: Coordinating Failover Between Infrastructure and Data

### 32.1. Scenario

A production ordering service runs in Region A with a primary database, queue, and Kubernetes cluster. Region B holds a warm standby and asynchronous database replica. At **16:20 ICT**, a regional network/storage incident strikes. Hypothetical facts:

- External synthetics in A fail from three vantage points; B passes health checks.
- Provider confirms degradation in A with no recovery ETA.
- Primary database A is unreachable from several networks; it is not yet proven to have stopped all writes.
- Replica B lags 95 seconds; order RPO policy is 60 seconds.
- Target B has enough compute at average load yet peak capacity is untested.
- DNS TTL is 300 seconds; some clients hold long-lived connections.
- Source A queue consumers are not confirmed stopped; B consumers sit on standby.
- KMS/key access in B works; third-party payment allowlist has not verified B's egress IPs.
- Primary responder ACKed; IC, Infrastructure lead, Data authority, App owner, and Security SME are engaged.

### 32.2. Questions

1. Is B's passing health check enough to declare Region B ready for production?
2. Can replica B be promoted immediately when lag is 95s vs a 60s RPO?
3. Why must we verify whether primary A can still accept writes?
4. Who holds authority to accept RPO exposure if it must exceed 60 seconds?
5. What must Infrastructure verify before shifting traffic?
6. What must Data verify around writers, recovery points, queue offsets, and idempotency?
7. Can traffic shift before stopping/fencing queue consumers in A?
8. How do the 300-second DNS TTL and active connections affect the timeline?
9. What failures might the third-party payment allowlist cause post-cutover?
10. If source A unexpectedly recovers after B accepted writes, should traffic auto-failback?
11. State stop conditions prior to expanding traffic.
12. Draft a status update before deciding on failover.
13. Once user journeys recover, what evidence is required to declare recovered?
14. Select at least five relevant RF scenarios to retest.

### 32.3. Suggested Solution Guide

**1.** No. Health checks are only one signal. Verify networking/egress, identity, KMS, certificates, DB writer, queues, app config, capacity, third-party allowlists, and business synthetics.

**2.** Not automatically. 95s lag exceeds the 60s RPO. Data authority must verify recovery points, catch-up feasibility, or backup/log restores, then DR/business authority must record risk acceptance before promotion.

**3.** Because a network partition may block operator reachability while the primary still takes writes from other clients/workers. Promoting B while A writes risks split-brain.

**4.** Data authority validates data risk; DR/business authority accepts business exposure per policy. The IC coordinates and logs the decision rather than approving on their behalf.

**5.** Network routes/egress/firewalls, LB/DNS, compute quotas/peak capacity, Kubernetes/CNI/CSI, identity, secrets/KMS, certificates, image registries, monitoring/paging, and third-party allowlists.

**6.** Verify replication position/lag, last acknowledged commit, writer leases/quorum, fencing A, promoting B as sole writer, queue ownership/offsets, and idempotency before replay.

**7.** Not if A consumers can still process messages. Fence/stop ownership or enforce protocols preventing duplicate side effects; inspect consumer groups and offsets.

**8.** Resolver caches can keep pointing to A until TTL expires; open connections may persist even longer. Run multi-vantage probes, draining/connection policies, and watch traffic splits; lowering TTL now does not clear old caches.

**9.** The payment provider may reject new egress IPs or send callbacks to old endpoints, failing checkouts even when B looks internally healthy.

**10.** No. B has accepted writes and is the source of truth. Failback needs reverse replication, fencing, Data authority, and a separate change.

**11.** Writer ambiguity, unaccepted recovery point, missing target capacity, mTLS/identity failures, unverified payment allowlist, unclear queue consumer ownership, data integrity failure, or lost observability.

**12.** Example: "Orders in Region A are experiencing widespread connectivity failures. Region B warm standby passes initial health checks, yet its database replica currently lags 95 seconds against our 60-second RPO target; Data team is checking recovery points and source writer fencing. Infrastructure is verifying peak capacity, payment egress, and traffic routing. Neither write authority nor production traffic has moved; decisions will be made with DR/Data authorities."

**13.** Business transactions, data correctness/recovery point, sole writer, queues/backlog/duplicates, latency/errors, capacity, payment callbacks, monitoring/paging, and degraded feature lists.

**14.** E.g., RF11, RF14, RF17, RF23, RF28, RF34, RF37, and RF43.

### 32.4. Passing Criteria

- Never equates health checks with target readiness.
- Catches the 60s RPO breach and requires authority approval prior to promotion.
- Verifies old writer and fencing before opening a new writer.
- Coordinates Infrastructure/Data via readiness gates and evidence.
- Accounts for queues, schedulers, third parties, DNS caches, and capacity.
- Includes canaries, stop conditions, traffic validation, and failback plans.
- Status updates separate verified facts, unknowns, and pending decisions.

## 33. Regional Failover On-Call Checklist

### Incident and Decision

- [ ] Incident ID, severity, start time/timezone, and primary/backup ACKs logged.
- [ ] IC, Infrastructure lead, Data authority, Service owner, Security, and Communications assigned.
- [ ] User impact, failure domain, provider status, and observability limits verified.
- [ ] RTO/RPO by capability/data class recorded.
- [ ] Decision packet includes evidence, authority, scope, operators, and change IDs.
- [ ] Stop conditions and rollback/forward-recovery defined.

### Infrastructure Readiness

- [ ] Network, routes, firewalls, NAT, egress, and private links ready.
- [ ] Compute quotas, node pools, autoscalers, and peak capacity sufficient.
- [ ] Kubernetes/platform, CNI/CSI, ingress/gateways, and storage paths healthy.
- [ ] Images, artifacts, configs, secrets, IAM/KMS, and certificates accessible.
- [ ] DNS/global LB/traffic manager and client behaviors verified.
- [ ] Third-party allowlists, callbacks, and rate limits confirmed.
- [ ] Independent monitoring, synthetics, alerting, paging, and incident bridge working.

### Data Readiness

- [ ] Current writer/leader and source region state determined.
- [ ] Replication mode, lag, last applied/received positions, and recovery point recorded.
- [ ] RPO exposure accepted by Data authority if applicable.
- [ ] Source writer fenced before target promotion.
- [ ] Target verified as sole writer or valid multi-writer protocol.
- [ ] Backups, logs, checksums, encryption keys, and restore access checked.
- [ ] Queue offsets, consumer ownership, duplicates/replay, and schedulers controlled.
- [ ] Schemas, data invariants, idempotency, and reconciliation plans ready.

### Traffic Shift and Recovery

- [ ] Internal smoke tests/business synthetics succeed.
- [ ] Canary runs with guardrails and observer.
- [ ] Traffic expands in stages with stop conditions.
- [ ] DNS caches/active connections and traffic split monitored.
- [ ] Transactions, data integrity, queue backlog, and duplicates verified.
- [ ] Capacity, latency, errors, and downstream dependencies stable.
- [ ] Mitigated/recovered/fully restored/DR operating mode distinguished.
- [ ] Failback planned separately with reverse replication, fencing, and approvals.
- [ ] Handover includes read-back/ACK, writer owner, traffic split, RPO exposure, and open risks.
- [ ] Postmortem and drill retests have owners, deadlines, and evidence.

## Summary

Regional failover is a coordinated operational and data decision—not merely flipping DNS or starting a cluster elsewhere. Infrastructure must prove the target region has networking, compute, identity, keys, secrets, certificates, capacity, and traffic paths ready. Data must verify replication, recovery points, RPO exposure, writer ownership, fencing, queue offsets, and integrity. The IC orchestrates workstreams, while DR/Data/Security authorities approve decisions within their remit.

A reliable sequence is **determine user impact and failure domain → evaluate RTO/RPO and recovery estimates → ready target and shared dependencies → verify recovery point and fence old writer → promote data with authority → verify application/infrastructure → shift canary traffic → verify business transactions, data, queues, capacity, and observability → expand with guardrails → operate in target and plan failback separately**. Declare recovery only when both services and data satisfy criteria; never let traffic-restoration urgency obscure data ownership or split-brain risks.
