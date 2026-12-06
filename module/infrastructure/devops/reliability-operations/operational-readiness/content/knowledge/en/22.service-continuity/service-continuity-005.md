# Assessing Load and Data Capacity of the Standby Environment

A disaster recovery (DR) environment may exist, have monitoring enabled, and synchronize data daily yet still fail to absorb the service when production suffers an incident. Compute quotas may be insufficient, database replicas may lag, DNS or firewalls may block traffic, secrets may be expired, licenses may apply only to primary, or multiple systems failing over together may overload shared dependencies. In such cases, a DR plan exists on paper yet recovery objectives fail.

**Assessing the load and data capacity of the standby environment** is the process of proving that DR can run defined workloads at an acceptable service level, process required data volumes, and maintain integrity within RTO/RPO limits. Assessment must examine the entire path: compute, networking, storage, databases, messaging, identity, DNS, secrets, observability, providers, and operations personnel.

In the DevOps Reliability Operations module, this is part of service continuity and the Operational Readiness Review (ORR). Teams must identify which load must be restored, what capacity is genuinely available during a disaster, what data may be lost or require reconciliation, the switchover order, and evidence from exercises. A DR environment is considered ready only when capacity and data have been verified through representative tests, with clear owners and defined limits.

## 1. Defining Recovery Objectives Before Measuring Capacity

DR cannot be evaluated without knowing what level the service must recover to. Each service or business capability may have different requirements for downtime, tolerable data loss, and minimum functionality to maintain.

### Concepts to Align On

- **RTO (Recovery Time Objective):** target time to restore a service or function to a defined level after an incident.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a data time interval.
- **MTPD/MAO (Maximum Tolerable Period of Disruption / Maximum Acceptable Outage):** maximum disruption duration the business can endure before consequences exceed tolerance.
- **Recovery tier:** recovery level describing the investment and readiness state of the standby environment.
- **Minimum viable service:** minimum set of functions that must operate for the business to continue safely.
- **Recovery capacity:** capacity DR can actually provide in a defined scenario, after accounting for quotas, contention, and unavailable resources.
- **Failover:** shifting workloads or traffic from the primary environment to the standby environment.
- **Failback:** moving the service back to primary or a designated environment after recovery and data synchronization.

RTO is not merely machine boot or pod startup time. It typically includes detection, decision, approval authority, primary fencing, workload startup or scaling, data verification, traffic shifting, and business journey validation. RPO does not automatically equal the replication interval; you must measure the data point that can actually be recovered after writes stop.

### Mapping Objectives to Business Journeys

A single service can have multiple functional tiers:

| Capability | Minimum Recovery Level | RTO/RPO to Define |
|---|---|---|
| Login and authentication | Valid users can access | RTO, identity data, and sessions to preserve |
| Order creation | Record new orders and consistent state | RTO, RPO of orders and outbox |
| Payment | Never record wrong or duplicate transactions | RTO, RPO, and provider reconciliation |
| Lookup | Read recent data within bounds | RTO and freshness |
| Reporting | Can be deferred or rerun | RTO per batch window, RPO per source |
| Notifications | Can be queued and sent later | RTO, retention, and duplicate handling |

Do not assign one generic RTO/RPO across all data if capabilities differ in criticality. For example, losing a few minutes of cache data may be acceptable, whereas losing transaction ledgers or payment states may not.

## 2. Defining Recovery Tiers and DR Modes

Recovery tier describes the readiness level of the DR environment. Tier names vary across organizations; explicitly state resource status, activation time, data state, and capacity rather than just writing “hot” or “warm”.

### Common Models

| Model | Standby Environment State | Strengths | Risks to Assess |
|---|---|---|---|
| Backup and restore / cold | Resources mostly not running; need provisioning and restore | Low cost | Restore and provisioning times may exceed RTO |
| Pilot light | Core components or minimal data plane ready | Foundation for faster startup than cold | Application tier, quotas, and networking still need activation |
| Warm standby | Partial workload running at low capacity; data replicated | Can scale up in relatively short time | Scale-up time, quotas, and data lag must be tested |
| Hot standby | Workloads and data nearly ready; traffic can switch fast | Lower RTO | Cost, synchronization, and split-brain risk |
| Active-active | Multiple sites serve traffic concurrently | Can tolerate site loss and distribute load | Consistency, conflict resolution, routing, and operational complexity |

A hot standby environment may still lack sufficient capacity if it only runs partial replicas. Active-active also does not eliminate the need for DR: both sites can be affected simultaneously by logic bugs, credentials, control planes, or shared dependencies.

### Specifying Tier Scope

Each service must state:

- Approved recovery tier.
- Components already running versus components needing provisioning.
- Which data is replicated, snapshotted, or restored.
- Capacity in steady state and post-activation.
- Time for scaling, restoring, DNS/routing, and validation.
- Dependencies shared with primary.
- Scenarios the tier cannot satisfy.
- Owner accepting residual risk.

## 3. Inventorying Workloads to Shift to DR

Capacity only makes sense when you know which workloads will run. Do not copy the entire production configuration and assume DR must run identically, nor arbitrarily cut replicas without understanding business impact.

### Workload Classification

- **Critical synchronous path:** APIs or services directly serving critical journeys.
- **Data plane:** databases, caches, object storage, search, and message brokers.
- **Asynchronous processing:** consumers, workers, scheduled tasks, and event processors.
- **Control plane:** deployment controllers, schedulers, configuration services, and identity.
- **Observability:** metrics, logs, traces, alert routing, and incident tooling.
- **Batch/maintenance:** backups, reconciliation, compaction, reports, and cleanup.
- **Support tooling:** admin consoles, bastions, automation, and recovery scripts.

For each workload, record owner, priority, dependencies, minimum replicas, CPU/memory, storage, networking, connection pools, throughput, startup time, health checks, and scaling conditions.

### Defining Recovery Order

Not all workloads start simultaneously. A reference sequence:

1. Networking, DNS, routing, identity, and security controls.
2. Storage, databases, and key management.
3. Messaging, caches, and shared platform services.
4. Critical application services.
5. Workers and consumers serving essential transactions.
6. User ingress, API gateways, and customer-facing routes.
7. Reporting, analytics, and batch workloads.
8. Non-critical tools and background maintenance.

Actual sequence must follow the dependency graph. For example, applications cannot recover if the secrets manager or certificate authority is unready. Identify dependencies that can recover in parallel versus mandatory prerequisites.

### Minimum Viable Service

If DR lacks capacity for full production peak, the service owner must define the minimum viable mode:

- Which functions must remain active.
- Which functions can be temporarily disabled or degraded.
- Which tenants or transaction classes are prioritized.
- Which rate limits or quotas apply.
- Which data must be durably recorded.
- How users are notified.
- Criteria to reopen restricted functions.

Degraded mode must be business- and data-safe. Never disable critical checks or allow inconsistent transactions merely to increase throughput.

## 4. Building a Capacity Model for DR

DR capacity must be calculated from post-failover demand and actually allocatable resources. CPU or node counts declared in IaC do not prove that cloud quotas, subnet IPs, licenses, or downstream dependencies can meet demand.

### Determining Demand

Inputs should include:

- Hourly/daily/seasonal peak traffic.
- Request rates and concurrency.
- Transaction mix and processing cost per type.
- Batch and scheduled workloads.
- Message arrival rates and backlogs to drain.
- Concurrent tenants or users.
- Growth forecasts between review cycles.
- Retry amplification when dependencies fail.
- Cold caches and connection warm-up post-failover.

Do not use average traffic alone. DR is often activated precisely during abnormal load or when multiple services fail over simultaneously.

### Calculating Usable Capacity

This can be modeled as:

\[
C_{\text{usable}} =
\min(C_{\text{compute}}, C_{\text{network}}, C_{\text{storage}},
C_{\text{database}}, C_{\text{quota}}, C_{\text{dependency}})
\]

where each component is normalized to equivalent workload or throughput capacity. Actual capacity is constrained by the weakest component, not nominal total resources.

A simple way to assess headroom:

\[
H = \frac{C_{\text{usable}} - D_{\text{required}}}
{C_{\text{usable}}} \times 100\%
\]

where \(D_{\text{required}}\) is the demand required in the DR scenario. Headroom must cover bursts, failover overhead, and growth. Acceptance thresholds should be set per workload rather than applying one generic percentage across all services.

### Calculation Example

Suppose the Order API must handle 2,400 requests/s in a DR scenario. One pod has been load-tested stably at 120 requests/s while meeting latency and error-rate targets. Theoretical minimum application capacity is:

\[
N_{\text{pods}} = \left\lceil \frac{2400}{120} \right\rceil = 20
\]

To maintain 25% headroom, capacity demand must be tested at least at 3,000 requests/s, corresponding to 25 pods per this benchmark. However, the number 25 only holds if nodes, CPU quotas, database connections, networking, ingress, and dependencies all keep up. If the DR cluster only has quota for 18 pods, the application lacks sufficient capacity even if the manifest allows 25 replicas.

Benchmarks must be measured on configurations close to real DR. Never extrapolate DR capacity from larger machines or environments with warm caches.

### Accounting for Contention Across Services

If a DR site is shared by multiple services, capacity must be evaluated at the site level:

\[
D_{\text{site}} = \sum_{i=1}^{n} D_i
\]

Do not assume services fail over independently if a regional outage can push multiple services into DR at once. Identify:
- Which services share a failure domain.
- Aggregate load when all shift together.
- Ordering or priority when capacity is constrained.
- Resource reservations or dedicated quotas.
- Acceptable overcommit levels.
- Admission control mechanisms as the DR site nears limits.

## 5. Checking Compute and Workload Execution Platforms

Compute is one dimension of capacity, yet quotas, placement, startup, and scaling within RTO also matter.

### VM, Node, and Container Capacity

Verify:

- Number of VMs/nodes allocatable immediately.
- Instance types and CPU architectures.
- CPU/memory requests, limits, and overcommit.
- Node pools, autoscaling limits, and provisioning times.
- Container registries and image pull throughput.
- Pod density and IP address capacity.
- Availability zones and failure domains.
- Runtime, kernel, driver, and platform versions.
- Licenses or quotas by core/instance.
- Admission policies and security agents.

### Startup and Warm-Up

Workloads may need time to:

- Pull images.
- Mount volumes.
- Retrieve secrets and certificates.
- Initialize connection pools.
- Load caches or models.
- Run migrations or schema checks.
- Register with service discovery.
- Pass health checks.

Measure elapsed time from DR activation until the service actually serves traffic successfully. A pod in Running state is not yet ready to serve.

### CPU and Memory

Load tests must monitor:

- CPU utilization and throttling.
- Memory working set and OOMs.
- Garbage collection or runtime pauses.
- Thread pools and in-flight requests.
- Context switching and run queues.
- Internal application queues.

If DR nodes are smaller than primary, verify latency and throughput under target load. You cannot assume linear performance scaling by core count when workloads are bound by locks, I/O, or dependencies.

## 6. Checking Networking and Traffic Ingestion

A DR environment may run the application yet fail to receive traffic due to missing IPs, routes, firewalls, DNS, certificates, or load balancer capacity.

### Network Readiness

Verify:

- CIDR and subnet capacity.
- Available IP addresses for nodes, pods, endpoints, and load balancers.
- Route tables, peering, transit gateways, or private links.
- Firewalls/security groups and network policies.
- NAT gateways, egress bandwidth, and port exhaustion.
- DNS zones, records, TTLs, and resolvers.
- Public/private endpoints and certificates.
- WAF, API gateways, ingress controllers, and rate limits.
- VPN, partner connectivity, and allowlists.
- Network paths to databases, brokers, identity, and providers.

### Traffic Steering

Identify the traffic switching mechanism:

- DNS failover.
- Global load balancer.
- Anycast or traffic manager.
- CDN origin switch.
- BGP/route advertisement.
- Manual changes per runbook.

Measure propagation times and cache behavior. Low DNS TTLs do not guarantee all clients update immediately; some resolvers or clients cache longer. For persistent connections, know how clients reconnect.

### Testing Ingress and Egress

Do not just test accessing the home page. Verify real business paths:

- Client → gateway → application.
- Application → database.
- Application → payment/identity provider.
- Application → broker and object storage.
- Workload → telemetry.
- Operator → management endpoints per access policy.

Test both allow and deny rules to ensure DR does not inadvertently widen the network surface upon activation.

## 7. Assessing Storage, Databases, and Data Recoverability

Data ingestion capacity encompasses storage space, IOPS, throughput, latency, replication, consistency, encryption, and recoverability from corruption.

### Storage Capacity

Verify:

- Used capacity and growth rates.
- Free space and inodes.
- IOPS, throughput, and latency.
- Snapshot/backup sizes and restore times.
- Volume attachment limits.
- Encryption keys and key access.
- Retention and lifecycle policies.
- Replication modes and lag.
- Cross-zone/region data transfer quotas.

A volume with enough capacity yet insufficient IOPS can still prevent databases or applications from meeting latency targets.

### Database Readiness

For each database, record:

- Engine/version and topology.
- Primary/replica roles.
- Replication mode and replication lag.
- Commit/ack semantics.
- Connection limits and pool configuration.
- Storage throughput and IOPS.
- Backup/PITR availability.
- Restore duration.
- Schema migration compatibility.
- Encryption keys, credentials, and network paths.
- Read/write endpoints and failover behavior.

### Replication Lag and RPO

With asynchronous replication, DR replicas may not yet have received the latest transactions when primary fails. Measure replication lag in time and transaction/LSN/offset counts depending on the system.

If RPO is 5 minutes, evidence must show actual recovery points in test scenarios fall within that limit. Low average replication lag is insufficient if tail lag exceeds RPO or connectivity drops occur.

With synchronous replication, evaluate trade-offs around latency, quorum, and write availability when inter-site links fail. Sync replication does not eliminate all risk: logic bugs, accidental deletions, or corruption can replicate to DR.

### Data Acceptance Gate

Before allowing DR to accept writes or serve transactions, verify:

- Database recovery is complete.
- Replication state and recovery point are determined.
- Schema/version is compatible with the application.
- Transaction logs or sequences have no gaps beyond limits.
- Referential integrity and business invariants pass.
- Row counts or checksums/reconciliation pass for critical data.
- Outbox/inbox and message states are consistent.
- Encryption keys and secrets are accessible.
- Stale or lost data falls within RPO limits.
- Business owner accepts data state.

Do not check only whether the database process is “healthy”. Verify data can be safely used for business operations.

### Backups and Replication Complement Each Other

Replication gives DR a near-real-time copy, though it can also replicate accidental deletions or corruption. Backups/PITR provide the ability to roll back to a pre-error point if retention and restore tests hold. Define when to fail over to a replica, when to restore from backup, and who decides.

## 8. Checking Messaging, Caches, and Asynchronous Data

Asynchronous systems are often overlooked in DR tests. Applications may receive traffic while queues/topics, consumer offsets, or caches remain unready.

### Queues and Event Streams

Verify:

- Queues/topics exist in DR.
- Message replication or mirroring mode.
- Retention and storage capacity.
- Consumer group offsets.
- Ordering and partition mapping.
- DLQ/retry queues.
- Producer/consumer credentials.
- Throughput and quotas.
- Lag during failover.
- Replay procedures and idempotency.

If the broker does not replicate messages, know which messages may be lost and which sources can regenerate them. Do not automatically replay all events if consumer side effects are non-idempotent.

### Caches

Caches can be rebuilt or replicated. Determine:

- Whether the cache is a source of truth.
- Cold-start load and warm-up duration.
- Post-failover hit ratio.
- Connection limits and eviction policies.
- TTLs and stale data behavior.
- Cache stampede risk when multiple clients miss simultaneously.
- Mechanisms throttling database requests during warm-up.

If caches are empty after failover, databases can overload even when database capacity suffices for steady-state traffic.

### Scheduled Jobs and Workers

Not every job should run automatically in DR. Verify:
- Can schedulers become active simultaneously at both sites?
- Distributed locks or leader election.
- Are job execution records and checkpoints replicated?
- Catch-up policies and missed schedules.
- Idempotency and duplicate side effects.
- Worker concurrency and backlog drain.
- Startup order relative to databases and brokers.

## 9. Verifying Dependencies and Shared Services

DR applications rely on many services outside the workload itself. A dependency existing only in primary or lacking capacity can cause failover to fail.

### Dependency Inventory

Include:

- Identity providers, SSO, and MFA.
- DNS, certificate authorities, and secrets managers.
- KMS/HSM and encryption keys.
- Databases, caches, object storage.
- Message brokers, event buses, and schedulers.
- Payments, email, SMS, and external APIs.
- API gateways, WAF, CDN, and load balancers.
- Observability and incident management.
- License servers and vendor control planes.
- Backup catalogs and recovery tooling.

For each dependency, record owner, DR endpoint, authentication, quotas, network route, support coverage, recovery order, and fallbacks.

### Shared Dependencies and Correlated Failures

Some dependencies may reside outside the DR region yet still be shared. Determine:
- Do dependencies share a failure domain with primary?
- Is there capacity for the entire DR workload?
- Can identity or KMS be affected by a region outage?
- Can license servers or vendor control planes grant access when primary is lost?
- Do DNS/management planes operate independently?
- Are there circular dependencies preventing recovery from starting?

Detect circular dependencies—for example, needing the identity provider to access the secrets manager while the identity provider needs the database currently being recovered.

## 10. Calculating Serving Capacity When Multiple Services Fail Over

DR sites are often shared. A service may pass capacity tests individually yet lack capacity when other services switch over together.

### Capacity Reservations

Allocations can use:

- Dedicated capacity for critical services.
- Reserved quotas or node pools.
- Priority classes and resource quotas.
- Admission control by business criticality.
- Capping non-critical workloads.
- Load-shedding or batch-pausing playbooks.
- Capacity agreements with cloud/providers.

Do not rely solely on autoscaling if provider quotas block scaling past limits or if the autoscaler/control plane depends on the failing site.

### Workload Prioritization

When capacity is constrained, predefine order:

1. Control and security services required to operate DR.
2. Data services and critical transaction paths.
3. User-facing critical APIs.
4. Messaging/workers serving critical transactions.
5. Supporting services.
6. Batch, analytics, and non-critical workloads.

Priorities must be approved by the business owner. Never automatically drop workers or batches if they are required to preserve transaction correctness.

### Load Shedding and Degraded Mode

Temporarily:
- Rate-limit requests by tenant or function.
- Disable non-essential features via feature flags.
- Defer reporting and batches.
- Reduce precision or frequency of non-critical data.
- Pause certain consumers that can catch up later.
- Enable read-only mode if the write path is unsafe.

Every degraded mode requires activation conditions, owners, notifications, tracking metrics, and exit criteria. Never weaken security controls, authorization, or data integrity to gain capacity.

## 11. Assessing Data Recoverability and Consistency

DR must answer what data is available, what may be lost, what requires reconciliation, and when writes can open.

### Data Classification by Criticality

| Data Group | Requirements to Define |
|---|---|
| Transactions/ledgers | RPO, consistency, reconciliation, and duplicate prevention |
| Customer/accounts | RPO, privacy, access, and referential integrity |
| Configurations | Versions, source of truth, and recovery methods |
| Sessions/caches | Acceptable to lose or must replicate; TTLs and reauthentication |
| Events/messages | Retention, offsets, replay, and idempotency |
| Analytics/reports | Which source can rebuild them and how long it takes |
| Audit/security logs | Retention, integrity, access, and independent accessibility |

### Recovery Point and Data Freshness

Record timestamps or sequence numbers of recovery points. Do not just say “replication healthy”. For each dataset, determine:
- Last durable write on primary.
- Last replicated/committed point on DR.
- Lag and measurement timestamp.
- Data window at risk of loss.
- Transactions or events in-flight.
- Post-recovery reconciliation plan.

### Avoiding Split-Brain

Split-brain occurs when primary and DR both accept writes without write-authority arbitration. Consequences can include conflicts, duplicates, or data loss.

Before promoting DR:
- Fence or isolate primary per procedure.
- Confirm primary no longer accepts writes.
- Check quorum/leases/epochs if supported by the platform.
- Designate a single writer endpoint.
- Verify routing and credentials.
- Record writer transition timestamp.
- Test client reconnection and stale DNS caches.

Never open writes on DR simply because primary stopped responding. Confirm primary is fenced or failover was authorized.

### Post-Failover Reconciliation

Once the service is running, it may be necessary to:
- Compare transaction IDs/sequences.
- Cross-check payment providers or external ledgers.
- Inspect outbox/inbox tables.
- Detect duplicate events.
- Rebuild materialized views or caches.
- Check referential integrity.
- Record data lost within RPO.
- Notify business owners and resolve unknown transactions.

## 12. Load Testing on the DR Environment

Capacity cannot be proven by configurations or theoretical math alone. Run load tests in a representative environment with workload mixes, data sizes, and dependencies close to production.

### Load Profiles

- **Steady state:** normal post-failover load.
- **Peak:** expected peak traffic during business windows.
- **Burst:** rapid traffic spikes as clients reconnect or retry.
- **Backlog drain:** serving new requests while draining backlogs.
- **Cold start:** empty caches, unwarmed connection pools, and freshly pulled images.
- **Dependency degradation:** a dependency running slowly or throughput-limited.
- **Multi-service failover:** multiple services switching into DR simultaneously.
- **Growth scenario:** forecasted demand through the next capacity review.

### Verifying Workload Mix

Aggregate request rates can hide heavy transaction types. Tests must simulate proportions of:
- Reads/writes.
- Complex transactions and queries.
- Payload sizes.
- Tenant distribution.
- APIs and background jobs.
- Cache hits/misses.
- Message arrivals and consumer processing.

Use controlled test data and never copy sensitive production data without proper justification, safeguards, and approvals.

### Pass Criteria

- Throughput meets defined demand.
- p95/p99 latency falls within target or approved degraded SLOs.
- Error rates and business failure rates remain within bounds.
- CPU/memory/IOPS/network retain headroom.
- Database connections and lock waits do not saturate.
- Queue age/consumer lag do not grow unboundedly.
- Autoscaling completes within required time.
- Dependency quotas are not exceeded.
- Data integrity and business reconciliation pass.
- Measured recovery time fits within RTO.

### Do Not Measure Peak Throughput Alone

Hold load long enough to observe memory leaks, storage growth, connection leaks, throttling, and retry accumulation. A test passing for 10 minutes yet failing after 2 hours does not prove DR has capacity for a long outage.

## 13. Testing RTO, RPO, and the Full Failover Path

RTO/RPO must be measured in an end-to-end exercise, not stitched together from isolated component numbers.

### RTO Timeline

Record milestones:
- T0: incident starts or is injected.
- T1: detection/alerting.
- T2: incident declared and DR decided.
- T3: primary fencing or isolation.
- T4: data recovery/replica promotion.
- T5: infrastructure and application readiness.
- T6: traffic shifted to DR.
- T7: business validation passes.
- T8: service reaches target operating level.

RTO must be measured per agreed definition—for example, from incident declared until minimum viable service recovers. Do not exclude approval times, DNS propagation, or data validation if they are mandatory steps in recovery.

### RPO Measurement

Generate test data with deterministic sequences or timestamps, then:
- Record the last write point on primary.
- Simulate site loss or replication link loss.
- Promote DR per runbook.
- Identify the last transaction/event present.
- Measure the lost or delayed data window.
- Compare against approved RPO.

Do not assume replication lag during normal conditions represents lag during link degradation.

### Scenarios to Exercise

- Loss of the entire primary region.
- Loss of an availability zone.
- Loss of replication networking.
- Database primary failover.
- Data corruption or accidental deletion.
- Identity/KMS/DNS dependency outage.
- Insufficient DR quotas or provider capacity shortfalls.
- Multiple services failing over simultaneously.
- Large consumer backlogs post-recovery.
- Failback to primary after running in DR.

Tests require scope, blast radius, stop conditions, approvers, rollback, and production protection plans.

## 14. Monitoring and Alerting for DR Readiness

DR readiness degrades over time. Replication lag, quotas, certificates, licenses, image retention, and dependencies can drift since the last exercise.

### Capacity Signals

- Available CPU/memory and node capacity.
- Pod/VM quotas and autoscaling max limits.
- Subnet/IP headroom.
- Storage free space, IOPS, and throughput.
- Database connection limits and replica capacity.
- Load balancer, NAT, and network bandwidth.
- Queue/broker throughput and storage.
- Provider quotas and license availability.

### Data Readiness Signals

- Replication lag per dataset.
- Last successful replication.
- Backup age and restore test age.
- Recovery point timestamps.
- Backup integrity/restore validation.
- Consumer lag and offset age.
- Object replication status.
- KMS key accessibility.
- Schema/version compatibility.

### Operational Signals

- DR service health and synthetic journeys.
- Image/manifest availability.
- Secret/certificate expiry.
- DNS/routing configuration drift.
- Runbook and automation versions.
- On-call access and break-glass readiness.
- Last successful failover exercise.
- Outstanding DR action items.

Alerts need owners and runbooks. For instance, replication lag exceeding the RPO budget should alert before an incident occurs; provider quotas nearing exhaustion require action prior to failover.

## 15. Failover and Failback Runbooks

Runbooks must translate technical conditions into executable decisions and actions. Each step needs preconditions, owners, expected results, timeouts, rollback, and evidence.

### Reference Failover Sequence

1. Open incident and assign incident commander.
2. Confirm failure scope and decide DR activation per authority.
3. Notify required teams and stakeholders.
4. Fence or isolate primary to avoid split-brain.
5. Check recovery point, replication lag, and RPO.
6. Verify networking, DNS, identity, KMS, secrets, and certificates in DR.
7. Start data services and promote the writer per procedure.
8. Start critical workloads in dependency order.
9. Scale capacity and apply workload priorities/degraded mode.
10. Switch traffic and verify routing.
11. Run synthetic and business validation.
12. Monitor latency, errors, saturation, queue age, and data integrity.
13. Announce status and maintain incident monitoring.
14. Record timestamps, decisions, and actual RTO/RPO.

### Failback

Failback is not simply switching DNS back to primary. Need:
- Repair and harden primary.
- Identify which site is the current source of truth.
- Reverse-sync data or migrate state in a controlled manner.
- Resolve transactions/events generated in DR.
- Verify replication direction and lag.
- Fence the old writer and switch the writer in a single sequence.
- Shift traffic incrementally if appropriate.
- Monitor errors and consistency.
- Keep DR recoverable.
- Close incident and update inventories/runbooks.

Never fail back merely because primary is “online”. Prove primary has sufficient capacity and synchronized data before moving load.

## 16. Sample DR Capacity and Data Readiness Record

The template below illustrates an assessment record structure. Values must come from real environments and test evidence.

~~~yaml
dr_readiness:
  service: order-api
  owner: commerce-platform
  primary_region: region-a
  recovery_region: region-b
  recovery_tier: warm-standby

  objectives:
    rto_minutes: 60
    rpo_minutes: 5
    minimum_viable_service:
      - create_order
      - read_order
      - payment_status

  workload:
    peak_requests_per_second: 2400
    target_test_requests_per_second: 3000
    minimum_replicas: 20
    tested_replicas: 25
    worker_backlog_drain_target_minutes: 30

  capacity:
    compute_quota_verified: true
    node_capacity_verified: true
    subnet_ip_headroom_verified: true
    storage_iops_verified: true
    database_connections_verified: true
    network_throughput_verified: true
    provider_quota_verified: true
    shared_site_contention_tested: true

  data:
    replication_mode: asynchronous
    measured_replication_lag_seconds: 90
    recovery_point_verified: true
    integrity_check_passed: true
    business_reconciliation_passed: true
    backup_restore_tested: true
    split_brain_fencing_tested: true

  dependencies:
    dns_ready: true
    identity_ready: true
    kms_ready: true
    secrets_ready: true
    broker_ready: true
    external_provider_ready: true
    observability_ready: true

  tests:
    peak_load_test: "evidence-reference"
    cold_start_test: "evidence-reference"
    multi_service_failover: "evidence-reference"
    failover_exercise: "evidence-reference"
    failback_exercise: "evidence-reference"

  evidence:
    last_exercise: "YYYY-MM-DD"
    measured_rto_minutes: 48
    measured_rpo_minutes: 2
    owner_approval: "approval-reference"
    open_risks: []

  review:
    status: ready
    next_review: "YYYY-MM-DD"
~~~

Figures in this sample are illustrative and not production commitments. For instance, a measured replication lag of 90 seconds must be compared against defined RPO; if RPO is 5 minutes, this figure may sit within limits at measurement time, yet lag distributions, outage scenarios, and actual recovery points still require verification.

## 17. Example: Assessing DR for Order API

An e-commerce platform runs Order API in region-a with a warm standby in region-b. Approved targets are 60-minute RTO, 5-minute RPO for the order database, and minimum capacity to serve 2,400 requests/s.

### Capacity Assessment

Load tests show one pod stably handles 120 requests/s within p95 and error-rate targets. For headroom, the team tests at 3,000 requests/s and 25 pods. Results show the application retains headroom, yet the database connection pool starts hitting limits as payment status queries increase.

The team inspects the database replica, tunes pools within load-tested database limits, and ensures batch workers do not exhaust connections during failover. They verify node quotas, subnet IPs, NAT throughput, and load balancers before marking capacity as passed.

### Data Assessment

The database uses asynchronous replication. Under normal conditions, measured lag is roughly 90 seconds. The team runs a failover exercise using sequenced transactions, identifies the recovery point, and reconciles orders, outbox, and payment state. Data loss falls within approved RPO, though several payment statuses require reconciliation with the provider before reopening full features.

### Failover Test

The exercise records:
- Detection and incident declaration.
- Primary fencing.
- Database replica promotion.
- Application scaling.
- Opening network routes and shifting traffic.
- Running synthetic checkout and order lookups.
- Monitoring backlogs and payment reconciliation.

Measured RTO is 48 minutes, within the 60-minute target. The team still logs action items regarding DNS propagation time and connection warm-up. Readiness is accepted only when actions have owners, deadlines, and compensating controls matching criticality.

### Assessment Conclusion

DR can serve the defined workload in the test scenario, yet is marked ready only on condition that payment reconciliation completes and multi-service capacity tests pass. Service owners and business owners must approve degraded-mode limits and accept residual risk.

## 18. Common Mistakes

**Checking only that DR has servers or clusters.** Resource existence does not prove sufficient capacity. Load tests and quota verification are required.

**Using average traffic to size capacity.** Failover can coincide with peaks, bursts, and retries. Test peak, burst, and multi-service scenarios.

**Assuming autoscaling can always add resources.** Quotas, IPs, node pools, or provider capacity can block scaling. Verify real limits.

**Testing only one service in isolation.** Shared databases, networking, and platforms can overload when multiple services fail over together. Test site-level contention.

**Treating healthy replication as safe data.** Lag may exceed RPO or corruption may be replicated. Recovery points, integrity, and reconciliation are required.

**Equating replication interval with RPO.** RPO must measure actually recoverable data in failure scenarios.

**Opening writes in DR before fencing primary.** This can create split-brain and conflicts. Confirm single-writer authority.

**Testing only the application while ignoring dependencies.** DNS, KMS, identity, certificates, brokers, and external providers can block recovery.

**Overlooking cold caches and backlogs.** During failover, cache misses and retries can generate load exceeding steady state. Run warm-up and drain tests.

**Measuring only pod startup time.** RTO includes decision, data promotion, routing, and business validation. Measure end-to-end.

**Never rehearsing failback.** Returning to primary can cause data loss or new downtime. Test reverse synchronization and writer transitions.

**Not updating readiness after changes.** Traffic growth, schema changes, quotas, or dependencies can invalidate old test results. Trigger reviews.

## 19. Bringing Results into Operational Readiness Review

The ORR must confirm the DR environment can absorb workloads and data according to targets approved by business/service owners.

Questions to answer:

- Have RTO, RPO, MTPD, and minimum viable service been defined?
- Are recovery tier and workload scope clear?
- Do a dependency inventory and recovery order exist?
- Have compute, nodes, networking, IPs, storage, IOPS, databases, and quotas been verified?
- Has capacity been tested at peak, burst, cold start, and multi-service failover?
- Are approved headroom and load-shedding policies in place?
- Do replication lag and recovery points stay within RPO?
- Have integrity, schemas, sequences, outbox/inbox, and business reconciliation been checked?
- Are fencing and split-brain prevention mechanisms present?
- Are DNS, TLS, identity, KMS, secrets, brokers, and external dependencies ready?
- Can queues, consumers, schedulers, and backlogs recover safely?
- Have RTO/RPO been measured in an end-to-end failover exercise?
- Has failback been tested with clear source-of-truth transitions?
- Do dashboards, alerts, runbooks, and on-call access work in DR?
- Are residual risks, exceptions, owners, and review dates documented?

Three statuses can be used:

| Status | Conditions Related to DR Capacity and Data |
|---|---|
| **Ready** | Capacity and data recovery meet targets via representative tests; dependencies, failover/failback, monitoring, and ownership verified |
| **Ready with actions** | Gaps exist that do not block minimum viable service, mitigated by approved degraded modes/limits with owners and deadlines |
| **Not ready** | DR lacks capacity for essential workloads, misses RPO/RTO, data is unverified, or safe fencing/failover is impossible |

ORR must retain test reports, load profiles, measured RTO/RPO, recovery points, capacity/quota evidence, data reconciliation, decision logs, and residual risk approvals. Without empirical evidence, do not conclude DR is ready based solely on configuration.

## 20. Sustaining Readiness Over Time

DR readiness is not a static state. Load, data, dependencies, quotas, and technology all evolve.

### Review Triggers

- Traffic or tenant growth.
- Changes in workload mix or transaction sizes.
- Changes to database engines, schemas, or replication topology.
- Increases in retention or data volume.
- Changes to RTO/RPO or business criticality.
- Adding dependencies, regions, or external providers.
- Changes to networking, DNS, KMS, or identity.
- Changes to node types, quotas, licenses, or autoscaling.
- Changes to schedulers, queues, or worker behavior.
- Following actual failover, failback, or real incidents.
- After cloud/provider service limit changes.

### Review Cadence

Set cadence according to criticality and rate of change. Critical services may need more frequent capacity and replication checks than less critical ones. Any change increasing demand or altering the recovery path needs an impact assessment prior to release.

### Tracking Action Items

Each gap needs:
- Description and evidence.
- Risk if unaddressed.
- Owner.
- Deadline.
- Compensating controls.
- Closure criteria.
- Residual risk acceptor.
- Re-review date.

Do not leave an action like “increase DR capacity” open without concrete demand figures, quotas, and test targets.

## Conclusion

Assessing load and data capacity of the standby environment must prove DR can serve prioritized workloads within RTO/RPO limits and keep data consistent enough for the business to continue safely. Assessment covers compute, networking, storage, databases, messaging, dependencies, quotas, shared-site contention, cold starts, backlogs, and traffic shifting.

Configurations or replication status alone do not replace load tests and end-to-end failover exercises. Teams must measure real capacity, recovery points, integrity, RTO/RPO, split-brain controls, and failback, while documenting owners, runbooks, monitoring, and residual risks. Only when this evidence is reviewed and approved does ORR have grounds to confirm the standby environment can absorb load and data when primary fails.
