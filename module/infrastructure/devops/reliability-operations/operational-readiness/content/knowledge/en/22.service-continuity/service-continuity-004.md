# Preparing Failover with Authorized Activators

When a region, database primary, or production serving platform suffers a severe incident, failover can help restore the service in a different failure domain. However, failover is not simply turning on a standby machine or changing a traffic address. This action can alter where data is written, resource ownership, replication state, routing, and how dependent systems view the service. If two sites accept writes simultaneously, the replica lacks sufficient data, or the initiator lacks authority, failover can cause split brain, data loss, or wider incident propagation.

**Preparing failover with authorized activators** means defining transition conditions, recovery objectives, data state, execution sequence, evaluators, and individuals authorized to make the activation decision in advance. The operations team prepares technical evidence and plans; the authorized individual weighs impact, accepts residual risk, and decides when to switch over per policy. When an emergency requires activation under pre-approved criteria, the procedure must specify who is allowed to activate, permission boundaries, and how the decision is recorded.

Within the scope of **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, failover is part of service continuity capability and production handover. The module focuses on ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response; therefore, the standby plan requires owners, RTO/RPO, capacity, activation authority, readiness evidence, runbooks, communications, and testing. The Operational Readiness Review (ORR) must confirm that both the standby site and the decision-making process are ready before the service enters production.

## 1. What Does Failover Solve?

Failover shifts the serving role for a workload from an active component or failure domain to a standby component. Depending on architecture, the scope may be a process, node, database, availability zone, region, cluster, or entire site.

Common objectives:

- Restore serving capability when the primary failure domain no longer meets requirements.
- Preserve or recover data within the agreed RPO limit.
- Restore the service within the RTO limit.
- Isolate the failing component to prevent failure propagation.
- Sustain critical business workflows in normal or degraded mode.
- Establish a stable state for the team to continue investigating and recovering the primary site.

Failover may cause brief disruption, reduced capacity, or partial data loss within accepted limits. Those boundaries must be stated upfront in the continuity plan and accepted by authorized decision-makers.

### 1.1. Types of Failover

| Type | How It Works | What to Prepare |
|---|---|---|
| Process/instance | Another process or instance takes over the workload | Health checks, state, connection draining, and retries |
| Node/host | Workload moves to another node | Scheduler capacity, storage attachment, and disruption budgets |
| Zone | Workload shifts to another availability zone | Capacity, networking, quorum, storage, and per-zone dependencies |
| Database primary | A replica is promoted to primary | Replication lag, consistency, fencing, and single-writer authority |
| Cluster | Another cluster takes over the workload | Data replication, secrets, config, ingress, and service discovery |
| Regional | A standby region receives traffic | Regional capacity, data residency, DNS/global routing, and external dependencies |
| Site/DR | A site restores the production role | Complete compute, data, networking, identity, operations, and business validation |

Not every system supports automatic failover. For some workloads, recovery from backup and restore may be more appropriate. Distinguish failover to a synchronized copy from disaster recovery via backup or rebuild.

### 1.2. Failover Differs from Load Balancing

Load balancing distributes traffic across backends permitted to serve. Failover changes roles when a backend or failure domain is no longer eligible. A backend still answering health endpoints yet holding stale data or lacking valid write authority should not receive traffic merely because the load balancer sees it as reachable.

### 1.3. Failover Does Not Automatically Equal Complete Recovery

After traffic shifts to the standby site, verify service SLIs, workflows, data, backlogs, capacity, and dependencies. An API returning 200 does not prove pending transactions have been processed or data is consistent.

## 2. Defining Recovery Objectives Before Design

Failover is meaningful only when the team knows what must be recovered and within what limits.

### 2.1. RTO — Recovery Time Objective

RTO is the target time window to restore a service or business capability after a disruption, as defined by the organization. Clearly state the measurement start and end points.

For example, RTO may measure from when the incident is confirmed until critical operations meet serving criteria again, rather than measuring only until standby VMs boot. For asynchronous workflows, define whether RTO ends when the API accepts requests again or when backlogs and pending transactions are processed.

### 2.2. RPO — Recovery Point Objective

RPO is the maximum acceptable data loss, typically expressed as the time window of data that may be lost during recovery. With asynchronous replication, a replica may lag behind the primary; promoting the replica may lose unreplicated transactions.

RPO must match data types and business semantics. A cache can be regenerated; a payment ledger or order state has different requirements. Do not apply a single generic RPO if data stores differ in characteristics and criticality.

### 2.3. RTO/RPO Must Be Measurable

| Component | Question to Answer |
|---|---|
| Detection | How long does it take to detect and confirm the primary failure domain can no longer serve? |
| Decision | Who holds decision authority and how long does it take to reach a decision? |
| Fencing | How long does it take to prevent the old system from continuing to accept writes? |
| Promotion | How long does it take to bring the standby replica/site into the serving role? |
| Routing | How long does it take for traffic and clients to switch to the new endpoint? |
| Validation | How long does it take to verify SLIs and workflows are functioning? |
| Backlog/data | How long is needed to process backlogged data or work? |

Overall RTO may be governed by the slowest step or sequential steps. Measure durations in exercises and real incidents to confirm targets are feasible.

## 3. Identifying Authorized Activators

Failover can change where data is written, disrupt traffic, or accept some data loss. Therefore, activation authority must be defined in advance and bound to roles, conditions, and scope.

### 3.1. Roles to Distinguish

| Role | Responsibility |
|---|---|
| Service Owner | Accountable for the service, SLI/SLOs, dependencies, and continuity plan |
| Incident Commander (IC) | Coordinates the incident, aggregates evidence, and makes recommendations |
| Technical Lead/DR Lead | Evaluates technical feasibility, data state, fencing, and switchover order |
| Data/Database Owner | Confirms replication, consistency, RPO, and data risk |
| Authorized Activator | Person/role authorized to approve or trigger failover per policy |
| Change/Business Approver | Accepts business impact or major changes when required by policy |
| Operators/On-call | Executes the runbook within assigned scope and reports evidence |
| Communications Lead | Notifies stakeholders, customers, or partners per procedure |

In minor incidents, one person may hold multiple roles if policy permits. For database, region, or site failovers with major impact, separate the technical evaluator from the risk acceptor/activator per separation of duties.

### 3.2. Activation Authority Matrix

An illustrative matrix:

| Situation | Evaluator | Authorized to Activate |
|---|---|---|
| Automatic instance/node failover within policy | Platform/on-call | Automation per approved policy; on-call monitors |
| Database primary failover | DBA/Data Owner and Technical Lead | Designated database/service authority |
| Zone failover | Platform/Network/Data owners | Authorized Activator per continuity policy |
| Regional failover | IC, Service Owner, Data Owner, and DR Lead | Authorized business/technology individual or committee per policy |
| Site-level disaster recovery | Incident leadership and domain owners | Designated Disaster Recovery Authority |

Exact titles and permissions depend on the organization. Documentation must list lookupable role/group names, backup mechanisms when primary individuals are unavailable, and how authority is verified at incident time.

### 3.3. Pre-Delegated Activation Conditions

Do not leave teams arguing over activation authority in the middle of an incident. Continuity policy may permit on-call engineers to activate when objective conditions are met, for example:

- The primary failure domain cannot serve for a duration exceeding the threshold.
- Standby site health/readiness and data checks pass.
- Projected RPO falls within accepted limits.
- Fencing or mechanisms preventing concurrent writes are complete.
- No evidence indicates switching will create greater risk.
- The on-call belongs to the delegated role and logs the activation event.

If conditions are incomplete or risk exceeds policy, escalate to the Authorized Activator. Emergency activation authority must be explicitly specified, audited, and reviewed post-incident.

### 3.4. Do Not Equate the IC with the Approver

The IC coordinates and may recommend failover, but does not automatically hold authority to alter data authority or accept data loss. The continuity plan must specify what the IC may decide, what requires the Authorized Activator, and how to proceed if authorized individuals cannot be reached.

## 4. Building Evidence-Based Activation Conditions

Do not trigger failover based solely on a single firing alert. Combine health, impact, dependencies, data state, and standby site readiness.

### 4.1. Confirming the Primary Failure Domain

Verify:

- Service SLIs and synthetic checks by region/zone.
- Error rates, latency, timeouts, and traffic acceptance.
- Health of compute, storage, networking, DNS, and identity.
- Database primary/replica state and write capability.
- Provider/dependency status.
- Telemetry freshness and independent verification sources.
- Blast radius and likelihood of recovery at the primary site.

Distinguish application bugs from site-wide failures. If only one operation fails due to an external provider, switching an entire region may not help and can introduce additional risk.

### 4.2. Defining Failover Conditions

An activation condition should include:

- Concrete trigger and sustained duration.
- Failure domain scope.
- SLI/impact thresholds.
- Minimum required evidence.
- Conditions the standby site must satisfy.
- RPO/consistency gates.
- Authorized decision-maker.
- Stop conditions if preconditions change.

### 4.3. Distinguishing Failover, Failback, and Unnecessary Failover

| Decision | When to Consider |
|---|---|
| Failover | Primary site cannot serve and standby site meets criteria |
| Stay/mitigate in place | Impact is manageable at primary site or standby is not yet safe |
| Degraded mode | Only part of capabilities failed; functions can be reduced to preserve critical flows |
| Failback | Primary site is repaired, tested, and qualified to resume the role |
| Abort/cancel | Failover preconditions no longer hold or risk exceeds policy |

Never switch over just to “see if it works”. Failover testing must happen during an exercise with agreed scope, schedule, participants, and stop conditions.

## 5. Assessing Standby Site Readiness

The standby site is ready only when it can run real workloads within RTO/RPO and policy limits.

### 5.1. Compute and Capacity

- Sufficient CPU, memory, storage IOPS, and network throughput for expected load.
- Autoscaling, quotas, and capacity reservations verified.
- Scheduler/cluster can place workloads in the standby failure domain.
- Headroom exists for traffic peaks and recovery backlogs.
- No dependencies on nodes, control planes, or registries in the failed primary site.

Do not assess capacity solely by VM/pod counts. Measure representative workloads, startup bursts, cache warm-up, connection storms, and downstream load when traffic shifts en masse.

### 5.2. Networking, Routing, and DNS

- Network paths, firewalls/security groups, and routes configured.
- Ingress/egress, NAT, private connectivity, and service discovery operational.
- DNS/global traffic manager can switch endpoints per policy.
- TTLs, caches, and client behavior factored into transition time.
- Certificates, TLS, WAF, rate limits, and allowlists aligned.
- Network dependencies do not share a failure domain with the primary site.

### 5.3. Identity, Secrets, and Access

- Workload identities and service accounts operate in the standby site.
- Secrets, certificates, and keys are accessible per policy.
- IAM, KMS/HSM, or identity providers do not rely solely on the primary site.
- On-call can execute runbooks from a standby administrative environment.
- Break-glass access is time-bounded, audited, and owned.

Never copy secrets manually into files or incident channels. Use approved secrets management and replication/rotation mechanisms.

### 5.4. Data and Dependencies

- Replicas or backups have measurable state, freshness, and integrity.
- Replication lag aligns with RPO.
- Storage mounts, encryption keys, and schema versions are compatible.
- Databases, brokers, caches, search, and object storage have access paths in the new site.
- External providers allow the new source IP, region, or identity.
- Data residency, retention, and geographic policies are satisfied.
- Backup/restore and reconciliation procedures have been tested.

### 5.5. Operations and Observability

- Dashboards, metrics, logs, traces, and alerts remain operational after switchover.
- Alert routing reaches the right on-call and Authorized Activator.
- Runbooks contain links, access permissions, and standby site parameters.
- Incident bridges, contact trees, and vendor support are reachable.
- Deployment/config tooling can operate when the primary site is unavailable.
- Monitoring distinguishes active from standby sites.

## 6. Controlling Data and Replication Before Promotion

This is one of the highest-risk steps in stateful failover.

### 6.1. Checking Replication Lag

Record:

- Replication mode: synchronous, semi-synchronous, or asynchronous.
- Last applied/committed log sequence or watermark.
- Replication lag in time and bytes/records.
- Transactions in-flight or not yet replicated.
- Replica health, replay status, and error state.
- Projected RPO at activation time.

A replica that had low lag during an earlier check may have fallen behind right before promotion. Collect evidence close to decision time and record timestamps.

### 6.2. Evaluating Actual RPO

Compare the latest committed data point on the primary with the applied/committed point on the replica. If the final point cannot be determined or telemetry is missing, status is unknown; never assume RPO equals 0.

If projected RPO exceeds limits:

- Identify transactions/windows at risk of loss.
- Consult the Data Owner and risk-accepting authority.
- Consider waiting for replication catch-up if the primary remains safe.
- Consider degraded mode or restoring from another source.
- Document the decision and post-switchover reconciliation plan.

Do not conceal potential data loss behind a “failover succeeded” announcement.

### 6.3. Preventing Split Brain and Dual Writers

Split brain occurs when two sites both believe they are primary or accept write authority. Consequences can include divergent data that cannot be safely merged.

Common controls needed:

- Fencing tokens/epochs or authoritative lease mechanisms.
- Quorum/consensus to determine the leader.
- STONITH or old node/site isolation mechanisms where appropriate.
- Network/storage fencing to prevent the old writer from continuing commits.
- Promotion only after confirming the old writer is fenced or unable to write.
- A single clear authority for the primary role.

Do not rely solely on failing to ping the primary site. A network partition can leave the primary running yet unable to reach the coordinating team. Before promotion, there must be a mechanism eliminating the old writer's ability to continue writing.

### 6.4. Checking Consistency After Promotion

After the replica becomes primary:

- Confirm the new role/epoch and that only one writer exists.
- Verify schema/version and transaction log state.
- Run consistency checks appropriate for the workload.
- Check foreign keys, ledger invariants, or business constraints.
- Verify consumer offsets, outbox/inbox, and idempotency records.
- Reconcile with external providers if transactions have unknown status.

Do not open full traffic if critical invariants fail where policy requires pre-traffic verification.

## 7. Activation Decision Process

Decisions must be based on impact, primary site state, standby readiness, data risk, and authority.

### 7.1. Decision Gate Questions

1. Can the primary site still serve safely or recover within RTO?
2. Is the failure domain confirmed, or is it merely a telemetry/network issue?
3. What is the scope of affected users and workflows?
4. Does the standby site have sufficient compute, networking, identity, data, and dependencies?
5. What are replication lag and actual RPO?
6. Can the old writer/site be reliably fenced?
7. Are there legal, data residency, or provider routing restrictions?
8. Who holds activation authority and are policy approvals in place?
9. What is the expected post-failover impact and what are stop/abort conditions?
10. Are there ways to verify success and a plan if switchover fails?

### 7.2. Illustrative Decision Matrix

| Primary Site | Standby Site | Data/Fencing | Course of Action |
|---|---|---|---|
| Healthy/degraded within RTO | Ready | Met | Mitigate in place or stay on primary; failover not yet needed |
| Unable to serve | Ready | RPO met, fencing met | Propose/activate per authority policy |
| Unable to serve | Ready | RPO exceeded | Require Data Owner and Authorized Activator risk acceptance or alternate plan |
| Unable to serve | Not ready | Irrelevant | Do not promote blindly; evaluate degraded mode, restore, or other emergency options |
| Unknown due to partition | Appears ready | Old writer unfenced | Halt promotion until fencing/quorum evidence exists |
| Primary recovers during prep | Ready | Not yet promoted | Re-evaluate; may abort per policy |

This matrix is a discussion guide, not a substitute for organizational policy. Thresholds and authorities must be approved prior to production.

### 7.3. Recording the Activation Decision

A decision record should include:

- Incident/change ID and timestamp.
- Primary and standby sites/failure domains.
- SLI/impact evidence and time range.
- Data replication point, estimated RPO, and limitations.
- Fencing/quorum evidence.
- Standby site readiness checklist.
- Proposer, approver/activator, and authority basis.
- Accepted risks and expected impact.
- Execution sequence, owners, and stop conditions.
- Communication channels and next update time.

If decided under emergency delegation, note the delegated policy clause/role and conduct the required post-incident review.

## 8. Reference Failover Sequence

Exact sequence depends on the platform. Runbooks must state dependencies and completion criteria for each step.

```mermaid
flowchart TD
    A[Detect and declare incident] --> B[Confirm impact and primary failure domain]
    B --> C[Assess standby readiness and capacity]
    C --> D[Check replication, RPO and data integrity]
    D --> E[Present evidence to authorized activator]
    E --> F{Activation authorized?}
    F -->|No| G[Mitigate, wait or choose alternate recovery]
    F -->|Yes| H[Fence old writer / establish authority]
    H --> I[Promote standby data/service]
    I --> J[Validate primary role and consistency]
    J --> K[Switch traffic and dependencies]
    K --> L[Run smoke tests and monitor SLI]
    L --> M{Recovery criteria met?}
    M -->|No| N[Stop expansion, mitigate or execute approved recovery]
    M -->|Yes| O[Declare service restored and monitor]
    O --> P[Plan failback separately]
```

### 8.1. Phase 1 — Detection and Confirmation

- Confirm alerts and SLIs from appropriate telemetry sources.
- Check synthetic/user-facing signals.
- Determine failure domain, scope, and impact duration.
- Open incident, assign IC and workstreams.
- Collect required evidence before making changes if safe to do so.

### 8.2. Phase 2 — Readiness and Authority Assessment

- Check standby health, capacity, and dependencies.
- Verify RPO/replication and data consistency.
- Verify fencing/quorum and single-writer authority.
- Confirm runbooks, credentials, networking, and routing.
- Present the decision record to the Authorized Activator.
- Log the approval/activation event.

### 8.3. Phase 3 — Fence and Promote

- Prevent the old site/writer from continuing writes per fencing procedure.
- Verify fencing has taken effect.
- Promote the replica/site in the approved order.
- Check role/epoch/leader and replication state.
- Run consistency checks and record the new data point.

Do not promote and shift traffic simultaneously if the system requires confirming the new primary first. Never skip fencing just to meet RTO.

### 8.4. Phase 4 — Traffic Switch

- Switch routing, ingress, DNS, or global traffic policies per runbook.
- Verify TLS, certificates, WAF, allowlists, and client connectivity.
- Shift by cohort/region if architecture supports staged traffic.
- Monitor connection storms, cache warm-up, retries, and downstream capacity.
- Maintain rollback/stop points before opening full traffic.

### 8.5. Phase 5 — Verification and Recovery Declaration

- Run smoke tests for critical operations.
- Confirm availability, latency, error rates, and completion SLIs.
- Check write/read paths, transactions, and business invariants.
- Check backlogs, DLQs, replication, and dependencies.
- Monitor through an adequate observation window.
- Record data that may be lost, unknown, or require reconciliation.
- IC updates status; Authorized Activator/Service Owner confirms per policy.

## 9. Managing Traffic and Client Behavior

Traffic switching can take time due to DNS caching, connection pooling, retry policies, and client resolvers.

### 9.1. DNS/Global Routing

- Know configured TTLs and real client/resolver caching behavior.
- Inspect health probes used to select endpoints.
- Verify new records/routes and rollback capability.
- Do not assume all clients refresh DNS simultaneously.
- It may be necessary to keep old endpoints returning controlled responses or rejecting writes post-fencing.

### 9.2. Connection and Retry Storms

When traffic shifts all at once, new connections can create bursts on databases/providers. Need:

- Rate-limited connection ramp-up and worker concurrency.
- Exponential backoff/jitter for retries.
- Avoiding client retries of side-effect requests without idempotency.
- Monitoring pool saturation, queue age, and downstream quotas.
- Prioritizing critical traffic if capacity is constrained.

### 9.3. Sessions, Caches, and State Outside the Database

Identify which state is replicated or can be regenerated:

- Session/token state.
- Caches and cache invalidation.
- Object storage metadata.
- Message broker offsets and consumer state.
- Search indexes/projections.
- Scheduler leases and leader election.
- Secrets/config/feature flag state.

A service may boot in the new site yet fail to work properly if sessions, keys, or consumer offsets are unready.

## 10. Post-Failover: Backlogs, Reconciliation, and Degraded Operation

Failover may restore the request path before all background work completes.

### 10.1. Backlog Recovery

Check queue depth, oldest message age, consumer lag, scheduled jobs, and DLQs. Estimate drain time from sustainable throughput and arrival rate. Limit concurrency so the new site is not saturated.

### 10.2. Transactions in Unknown State

Requests may have timed out while the old primary or provider committed them. Before replaying:

- Cross-check idempotency keys and business references.
- Inspect providers/ledgers/outbox/inbox.
- Classify as success, failed, pending, unknown, duplicate, or inconsistent.
- Retry only when known safe or via approved compensation.

### 10.3. Degraded Mode

If the standby site has lower capacity, it may be necessary to:

- Pause non-critical batches or workloads.
- Throttle request rates/tenant tiers.
- Disable non-essential features.
- Reduce parallel processing levels.
- Prioritize operations with high SLO/business criticality.

Degraded mode requires an owner, notifications, and exit conditions. Do not let temporary limits become an unmanaged production state.

## 11. Failback to the Primary Site

Failback is a separate change, not an automatic reversal of failover. The primary site may be out of date, new data may have been created on the new site, and topology may need resynchronization.

### 11.1. Pre-Failback Conditions

- The incident root cause at the primary site has been resolved or isolated.
- Compute, networking, storage, identity, and dependencies have been checked.
- The primary site has synchronized data from the currently active site.
- Replication direction and lag are verified.
- Fencing/authority transition is planned.
- Capacity and routing are ready.
- Approvals and an appropriate maintenance/traffic window exist.
- Clear rollback/abort paths are defined.

### 11.2. Failback Sequence

1. Create a separate change/continuity plan.
2. Verify the primary site and dependencies.
3. Synchronize data from the currently active site back to the primary site.
4. Verify consistency and replication catch-up.
5. Select timing and freeze/limit writes if needed.
6. Obtain approval from the designated authority.
7. Fence the current writer and transfer authority per runbook.
8. Promote/activate the primary site.
9. Shift traffic by cohort and verify SLIs/workflows.
10. Keep the other site in controlled standby.
11. Monitor and update the continuity inventory.

Do not fail back just to return the system “to normal” while the current site is stable and the primary site lacks proof of safety.

## 12. Communication and Coordination During Activation

Failover involves multiple teams and can affect customers/partners. The continuity plan must specify:

- Who announces the activation decision and when.
- Incident bridge channels and backup channels if primary systems fail.
- Internal stakeholders, business owners, customer support, and vendors needing updates.
- Notification contents: scope, status, known data impact, actions, and next update time.
- Who is authorized to declare service restored or data reconciled.
- Handoff procedures between shifts.

Never state “zero data loss” before verifying RPO and reconciliation. Communications must distinguish confirmed data, at-risk data, and unknowns.

## 13. Failover Activation Runbook

Runbooks must contain executable steps, expected results, and stop conditions. Example structure:

### 13.1. Before Presenting Activation

1. Confirm incident severity and failure domain.
2. Record SLIs, synthetic checks, and blast radius.
3. Verify primary site status and feasibility of in-place recovery.
4. Check standby site against the readiness checklist.
5. Collect replication lag, last applied position, and RPO estimate.
6. Verify fencing/quorum and single-writer authority.
7. Check capacity, networking, identity, secrets, and external dependencies.
8. Prepare traffic switch plan and rollback/abort criteria.
9. Present the decision record to the Authorized Activator.

### 13.2. Once Activation Is Decided

1. Record the approval/activation event, actor, timestamp, and authority basis.
2. Freeze or restrict writes if required by policy.
3. Fence the old writer/site and verify it cannot write.
4. Promote the standby in dependency order.
5. Verify primary role, epoch, consistency, and data point.
6. Shift traffic per the routing plan.
7. Run smoke tests and business validation.
8. Monitor SLIs, capacity, queues, and error budgets.
9. Record actual/estimated RPO, unknown transactions, and reconciliation tasks.
10. Update incident status and notify stakeholders.

### 13.3. Stop Conditions

Halt switchover expansion and escalate if:

- Activation authority cannot be determined.
- Standby site fails readiness or capacity checks.
- Old writer cannot be fenced.
- Replication state/RPO is unclear and exceeds risk tolerance.
- Consistency checks fail.
- Routing points to the wrong endpoint or TLS/identity fails.
- SLIs/dependencies degrade sharply after opening traffic.
- Duplicates, data corruption, or invariant violations occur.

Do not push through critical gates on a “best effort” basis. Record exactly where execution stopped and who must decide next steps.

## 14. Metrics and Dashboards for Continuity/Failover

Monitor readiness before, during, and after switchover.

| Category | Metric/Indicator | Question |
|---|---|---|
| Primary health | Availability, latency, error rate, synthetic results | Can the primary site still serve? |
| Standby readiness | Health, capacity headroom, config drift, dependency status | Can the standby site take the workload? |
| Replication | Lag, last applied position, replication errors | What is the current RPO? |
| Authority/fencing | Leader epoch, lease, fencing status, writer count | Is there strictly one writer? |
| Routing | DNS/route propagation, endpoint health, traffic share | Where is traffic going? |
| Recovery | Elapsed RTO, smoke tests, SLI restoration | Have recovery criteria been met? |
| Data | Reconciliation mismatches, unknown transactions, duplicate counts | Are data and workflows consistent? |
| Backlog | Queue depth, oldest age, drain rate | How much backlogged work remains? |
| Capacity | CPU/memory/IOPS/network/pool/provider quotas | Can the new site handle the load? |
| Governance | Approval state, activation actor, decision timestamp | Was the decision properly authorized? |

Alerts should warn when standby is not ready, replication lag exceeds the RPO budget, fencing health is unknown, certificates/secrets approach expiry, capacity headroom is low, or runbooks/authority contacts are unreachable.

## 15. Testing and Exercising Failover

An untested continuity plan may only work on paper. Test commensurate with risk and approved scope.

### 15.1. Testing Formats

| Format | Scope | Objective |
|---|---|---|
| Document/tabletop review | People and processes | Confirm authority, decision gates, contacts, and sequence |
| Component test | One database/service/dependency | Check promotion, replication, or health |
| Controlled failover test | One workload/cohort in an appropriate environment | Measure timing and check traffic/data |
| Regional/site exercise | Major failure domain on an approved schedule | Confirm end-to-end continuity |
| Unannounced chaos test | Only with an approved program and guardrails | Test detection/response under unexpected conditions |

Never shut down production sites or simulate wide-area network outages unilaterally. Testing depth must respect safety guardrails and be approved by authorized individuals.

### 15.2. Scenarios to Exercise

- Complete primary site loss.
- Network partition leaving primary unreachable while potentially still writing.
- Replica lag exceeding RPO.
- Standby lacking capacity or quotas.
- Identity provider/secrets manager depending on the primary site.
- DNS/traffic manager failing to update properly.
- External provider rejecting the new source region.
- Failover succeeds yet queues/backlogs surge.
- Primary authorized individual unreachable.
- Activation aborted due to failing fencing or consistency gate.
- Failback after the primary site recovers.

### 15.3. Measuring Results

Record:

- Timestamps of detection, confirmation, decision, and activation.
- Timestamps of fencing, promotion, routing, and smoke tests.
- Actual RTO per definition.
- Actual/estimated RPO and measurement limits.
- Execution errors, approval delays, and contact delays.
- Pre/post SLIs and observation window.
- Data reconciliation and backlog drain time.
- Incomplete steps and action owners.

### 15.4. Testing Authorized Individuals

Exercises must prove designated individuals can:

- Receive necessary information through appropriate channels.
- Access evidence and readiness checklists.
- Understand RTO/RPO, data risks, and alternatives.
- Confirm activation authority or reject with rationale.
- Record decisions and executors.
- Designate alternates if unable to participate.

## 16. Sample Activation Decision Record

```yaml
failover_decision:
  incident_id: "INC-[identifier]"
  service: "[service name]"
  primary_failure_domain: "[region/zone/cluster/site]"
  standby_target: "[approved target]"
  assessed_at: "[UTC timestamp]"
  impact:
    critical_operations: ["[operation]"]
    affected_regions: ["[region]"]
    sli_state: "[IMPACTED/AT_RISK/UNKNOWN]"
  recovery_objectives:
    rto_target: "[approved duration]"
    rpo_target: "[approved duration or data point]"
  evidence:
    primary_health: "[dashboard/query reference]"
    standby_readiness: "[checklist reference]"
    replication_position: "[log sequence/watermark]"
    estimated_rpo: "[duration/data point + limitation]"
    fencing_status: "[evidence reference]"
    capacity_status: "[evidence reference]"
  decision:
    recommendation: "FAILOVER / WAIT / DEGRADED_MODE / ABORT"
    rationale: "[evidence-based reason]"
    accepted_risks: ["[known risk]"]
    authorized_by: "[authorized role]"
    authority_reference: "[policy/delegation reference]"
    decided_at: "[UTC timestamp]"
  execution:
    runbook_version: "[version]"
    executor: "[operator/team]"
    fencing_completed_at: null
    promotion_completed_at: null
    traffic_switch_completed_at: null
    recovery_verified_at: null
  follow_up:
    reconciliation_owner: "[team/role]"
    failback_review: "[planned/not planned]"
```

Fields are an illustrative template. Do not record secrets or sensitive data; use RBAC-protected links to evidence. Decision records must also preserve abort/wait decisions to explain why failover was not executed.

## 17. Sample Standby Readiness Checklist

| Item | Verification Question | Evidence |
|---|---|---|
| Ownership | Who owns the site and who is on call? | Owner/on-call reference |
| Compute | Is capacity sufficient for workloads and bursts? | Load/capacity tests |
| Networking | Are routes, firewalls, DNS, and ingress/egress ready? | Network tests |
| Identity | Do workload identities, IAM, and break-glass work? | Access tests/audits |
| Secrets | Are keys/certificates/configs available and right version? | Secret reference/rotation tests |
| Data | Are replicas/backups fresh enough and is integrity met? | Replication/restore reports |
| Fencing | Can the old writer be prevented from writing? | Fencing/epoch tests |
| Dependencies | Are providers/brokers/storage reachable? | Dependency checks |
| Observability | Do dashboards, logs, alerts, and routing work? | Synthetic/alert drills |
| Operations | Are runbooks, authority contacts, and bridges ready? | Exercise records |
| Business | Are critical workflows and data residency met? | Business validation |
| Recovery | Have RTO/RPO been measured in exercises? | Exercise reports |

## 18. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Not defining who activates | Delays or unauthorized activation | Clear authority matrix and delegation |
| Assuming IC has promotion authority | Decisions exceed authority | Separate coordination from activation authority |
| Relying on a single alert | Unnecessary failover or wrong failure domain | Cross-check SLIs, synthetic checks, and dependency evidence |
| Not checking replication lag | Data loss exceeding RPO | Capture data points close to decision time |
| Promoting before fencing | Split brain/dual writers | Fence and verify before promotion |
| Untested standby capacity | Immediate overload after traffic switch | Load tests and capacity headroom |
| Forgetting identity/secrets/networking | Service boots yet cannot function | Comprehensive standby readiness checklist |
| Shifting all traffic immediately | Retry/connection storms and large blast radius | Staged traffic and guardrails |
| Checking only HTTP 200 | Workflows/data may remain unrecovered | SLIs, business validation, reconciliation, and backlogs |
| Failing back too early | Repeat outages or loss of new data | Separate failback plan and readiness gates |
| Not exercising authority | Authorized individuals unavailable when needed | Tabletops with realistic activation decisions |
| Not documenting RPO risk | Stakeholders misunderstand data loss | Decision records explicitly stating data points and limitations |

## 19. ORR Checklist for Failover and Continuity

Reviewers must verify:

1. The service has a defined continuity plan and failure domains.
2. RTO/RPO are defined by service/workflow/data class and are measurable.
3. Authorized activators, alternates, and emergency delegation are clearly specified.
4. IC, Technical Lead, Data Owner, Operator, and Communications roles are assigned.
5. Trigger conditions, minimum evidence, decision gates, and stop conditions are approved.
6. The standby site has compute, networking, storage, identity, secrets, and dependency readiness.
7. Capacity has been tested with representative workloads/bursts.
8. Replication lag, last applied point, RPO, and data consistency have telemetry.
9. Fencing/quorum/leader authority prevent split brain and dual writers.
10. Traffic routing, DNS, certificates, client retries, and staged switching have been tested.
11. Dashboards, alerts, runbooks, incident bridges, and vendor contacts work from the standby site.
12. The activation decision workflow includes audit, approval, and evidence references.
13. Smoke tests, business validation, reconciliation, and backlog recovery are defined.
14. Failback has a separate plan, approvals, data sync, and stop conditions.
15. Tabletop/controlled exercises tested authorized individuals and measured actual RTO/RPO.
16. Action owners/deadlines exist for every gap along with the next exercise schedule.

Release-blocking gaps include: no Authorized Activator or delegation; unclear RTO/RPO; untested standby site; inability to fence the old writer; insufficient replication state to assess data loss; missing access/runbooks/observability; or no way to verify data and workflows post-switchover. Exceptions require an authorized risk acceptor, mitigations, and an expiration date.

## 20. Completion Criteria

The failover plan is production-ready when the team can answer and prove:

- Which failure domains trigger the plan and what evidence confirms them?
- Which RTO/RPO apply to which services, workflows, and data classes?
- Does the standby site have sufficient capacity, identity, networking, secrets, and dependencies?
- How are replication point and actual RPO determined?
- Who holds activation authority, who are the alternates, and when is emergency delegation used?
- How is the old writer fenced and single-writer authority guaranteed?
- What are the promotion, routing, validation, and stop conditions?
- How are data, backlogs, and unknown transactions reconciled?
- Who confirms service restored and data reconciled?
- How is failback approved and executed as a separate change?
- How does exercise evidence prove timing and human execution capability?

Safe failover requires both a qualified standby site and an evidence-based authorized decision. When authority, RTO/RPO, fencing, data readiness, traffic switching, recovery validation, and failback are all prepared and exercised, teams can switch over in emergencies while controlling data risk, blast radius, and operational accountability.
