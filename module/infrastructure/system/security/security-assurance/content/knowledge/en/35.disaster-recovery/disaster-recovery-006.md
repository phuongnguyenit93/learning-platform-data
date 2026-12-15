# Failback: Safely Returning Services to Target Environments with Evidence

## 1. What Is Failback?

**Failback** is the process of transitioning a service's operations from the environment serving after a failover (or after a recovery event) back to a **target environment** that has been repaired, synchronized, and verified ready to take over. The target environment is usually the original primary site/region, though it may also be a new target environment due to architectural changes or business decisions.

The hard part of failback is not turning old servers back on. While running in the standby environment, users and systems may have generated **new transactions, state changes, issued tokens, written files, updated queues, and modified permissions**. Switching traffic back to the old environment without handling those changes can cause data loss, overwrite valid updates, serve stale results, double-process transactions, or break authorization.

In the **Disaster recovery** chapter of the **SECURITY_SECURITY_ASSURANCE** module, failback is an activity that must be assessed with **evidence**: risks, security requirements, security controls, recovery criteria, testing, auditing, and remediation results. A sound failback process proves that post-switchover the service is **accurate in data, complete in functionality, secure in access control, and observable**, within the scope of tested scenarios.

### Opening Example

A payment platform has primary region A and standby region B. Following an outage in A, operations failed over to B. Over the next 10 hours, customers completed 35,000 transactions in B. A is repaired and comes back online.

Simply pointing DNS back to A could leave A missing those 35,000 transactions; paid orders might show as unpaid. Allowing both A and B to accept writes without a properly designed multi-writer sync mechanism can create conflicting states. **Safe failback** requires establishing B as the authoritative data source, transferring committed updates from B back to A, checking consistency, preventing unauthorized dual writers, and only then shifting traffic.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish failover, failback, rollback, restore, switchover, and fail-forward.
2. Identify authoritative data sources post-failover and changes requiring reverse synchronization.
3. Design a failback plan with preconditions, data transfer steps, fencing, traffic cutover, security gates, and rollback.
4. Measure impacts on RTO, RPO, committed data, and permitted downtime.
5. Test split-brain, replication lag, retries, schema drift, access permissions, and mid-transition failures.
6. Retain sufficient evidence for an independent reviewer to evaluate what was proven and residual risks.

## 2. Terminology and Failback's Place in the DR Lifecycle

| Term | Purpose | Key Conditions to Watch |
| --- | --- | --- |
| **Failover** | Shift operations to a standby environment when the original serving location can no longer meet requirements | Standby must have adequate data, capacity, and privileges to run safely |
| **Failback** | Shift operations from the post-failover serving location back to a ready target environment | Requires reconciling changes made during standby operation and controlled cutover |
| **Planned switchover** | Proactively transfer serving roles on schedule while both sides remain operational | Can use techniques similar to failback, usually coordinated proactively |
| **Rollback** | Revert to a previous configuration version or pre-change state | Application rollback does not automatically reverse all data transactions safely |
| **Restore** | Recover data/systems from backups or logs | Restoring does not automatically make the target the authoritative source |
| **Fail-forward** | Stabilize long-term operations in the new site instead of returning to the old site | May be appropriate if the old site is no longer trusted or no longer needed |

A reference cycle:

```mermaid
flowchart LR
    A["Normal: A serving, B standby"] --> B["Incident at A"]
    B --> C["Failover: B serving"]
    C --> D["Repair and verify A"]
    D --> E["Sync and reconcile B to A"]
    E --> F["Failback: A serving"]
    F --> G["Monitor and maintain B as standby"]
    D --> H["Fail-forward decision: keep B as primary"]
```

**Failback is not always mandatory.** When the standby environment already meets long-term business requirements, or A retains unresolved risks, the organization may choose B as the new primary. That decision belongs to business/technical owners and risk-accountable parties per policy, weighing cost, security, resilience, and dependencies.

Key takeaway of failback: the currently serving environment **B** remains the source of truth while A is prepared. A does not automatically become primary just by booting back up.

## 3. Assessing Current State Before Planning

Despite sharing the name "failback," starting conditions can differ dramatically:

| Situation | Actual State | Impact on Plan |
| --- | --- | --- |
| A suffered total loss and restored from backup | A holds stale or incomplete data | Must sync/rebuild from authoritative source at B or transaction logs |
| A kept running but experienced network partition | Risk that A kept accepting writes via old paths | Verify fencing and detect split-brain |
| B accepted writes for hours | New transactions exist only at B | Design reverse replication and cutover to a valid recovery point |
| B ran read-only only | No new business data at B, though other state may differ | Simpler, yet still verify configs, sessions, and logs |
| A hit by ransomware or attacker compromise | Trustworthiness of A and related copies is unverified | Must clean/rebuild a trusted environment before switching |
| A's architecture changed while B served | Schemas, runtimes, policies, or keys differ | Requires migrations and bidirectional compatibility checks |

### 3.1. Starting-Point Inventory

A status inventory requires at least:

- **Where traffic flows:** actual endpoints, load balancers, DNS, CDNs, queue consumers, service mesh routes, and job schedulers.
- **Where writes land:** database leaders, object stores, key-value stores, event brokers, idempotency stores, user/role management systems.
- **Source of truth:** which site holds the latest committed updates, how to verify, and independent sources for reconciliation.
- **Security state:** trust level of A and B; IAM, KMS, certificates, secrets, auditing, and EDR; how far incident remediation has progressed.
- **Resources:** capacity at A, quota limits, provider availability, on-call staff, and communication channels.
- **Measurement baselines:** start timestamps, scenario RTO/RPO, maintenance windows, active incidents, and in-flight transaction volumes.
- **Limitations:** missing log sources, unverified components, incompatible versions, or accepted technical debt.

Reconcile the inventory against the live control plane and telemetry rather than relying solely on potentially outdated architecture diagrams.

## 4. Recovery Objectives Related to Failback

**RTO** (Recovery Time Objective) is the target time to restore a business capability to an acceptable level after disruption. **RPO** (Recovery Point Objective) expresses the acceptable data divergence boundary during recovery. These targets should originate from the BIA, service criticality, and business approvals.

An initial failover may have met its RTO. When subsequently transitioning from B back to A, teams still need to set a **planned failback downtime target** (cutover outage budget) and a **transition data-loss target**. Do not automatically reuse or interpret the original outage's RTO as a commitment for every failback operation.

| Metric | Question During Failback |
| --- | --- |
| **Data RPO** | Are any updates committed at B missing at A post-cutover? |
| **Cutover downtime budget** | How long can users tolerate paused writes/access during final sync? |
| **Business recovery objective** | What minimum functionality and transaction capacity must work at A before declaring completion? |
| **Data integrity objective** | Are ledgers, transaction sessions, data relations, and event ordering consistent? |
| **Security acceptance criteria** | Do IAM, encryption, auditing, network policies, and tenant isolation operate at parity or higher safety? |
| **Rollback window** | Under what conditions can we revert to B, and how must new writes at A be handled? |

### 4.1. Example of Substantive RPO

A payment system requires **zero loss of committed transactions**. If 35,000 successful payments occurred at B over 10 hours, A missing even a single customer-acknowledged transaction violates that rule, even if RPO measured in "minutes" looks small.

For recalculable analytics reports, accepting 15 minutes of data lag may be reasonable if the BIA permits. Yet a **single blanket RPO** cannot substitute for correctness guarantees per data type. Classify data before testing.

### 4.2. Downtime Differs from Lost Data

A plan might pause writes for 5 minutes to guarantee zero lost transactions, or use replication and near-continuous cutover. Both approaches carry distinct complexity and risk trade-offs. Never automatically pick "zero downtime" if it causes dual concurrent writes without a designed, tested, and accepted consistency model.

## 5. Authoritative Data Sources and Split-Brain Prevention Principles

While B is serving, B or a **designated independent business source** must serve as the reference for valid updates. Once A boots back up, it may hold data valid **in the past**, yet stale compared to new transactions at B.

### 5.1. What Is Split-Brain?

**Split-brain** occurs when two components simultaneously believe they hold exclusive write/control authority, creating conflicting decisions or data. For instance, A returns from a network partition and reactivates its old leader while B continues processing transactions.

```mermaid
flowchart TB
    U["Clients / jobs / integrations"] --> R["Routing + write authority"]
    R --> B["B: active writer, epoch 42"]
    R -. "Writes blocked" .-> A["A: standby, old epoch"]
    B --> S["Controlled replication B → A"]
    S --> A
    F["Verified quorum / fencing / lease"] --> R
```

The diagram illustrates a **single-writer architecture with fencing**. The `epoch` number is illustrative only; real implementations need durable mechanisms from the database/consensus/control plane. Storing `is_primary=true` only in memory or running a DNS script does not prevent split-brain during partitions.

### 5.2. Preventive Measures

1. **Single-writer invariant:** at any moment, only the authoritative writer can confirm commits within the protected scope, unless the system has a dedicated multi-writer model.
2. **Fencing:** disable write paths or access rights of the old leader before granting new writer authority; this may use fencing tokens/epochs, storage leases, quorum, or native mechanisms.
3. **Leader election/quorum:** only a node winning authority via a verified protocol performs consistency-critical operations.
4. **Storage-level checks:** write targets must validate issued tokens/epochs or permissions; blocking requests only at a load balancer may fail to stop background jobs, cron, or old workers.
5. **Traffic ownership:** clients, API gateways, service meshes, queue consumers, schedulers, and integrations must follow the same authoritative-source decision.
6. **Partition testing:** test A unexpectedly reappearing mid-failback, losing connectivity to coordinators, or clients holding stale connections to verify no dual writers emerge.

Do not treat bidirectional replication as an automatic split-brain fix. When the same object is modified in both A and B, "last write wins" can silently drop valid transactions; clock skew or unclear event ordering worsens the issue. A business-aligned consistency/conflict model is required.

## 6. Mapping State Requiring Reverse Synchronization

A failback that syncs only the primary database easily misses state residing elsewhere:

| State Type | Examples Generated While B Is Active | Failback Requirement |
| --- | --- | --- |
| **Transactional database** | Orders, ledgers, user privileges | Sync valid commits and reconcile consistently |
| **Event log / outbox** | Undispatched `payment_confirmed` events | Preserve ordering, idempotency, and processed checkpoints |
| **Queues/streams** | Pending messages, consumer offsets, dead-letter queues | Distinguish processed, in-flight, and replayable messages |
| **Idempotency store** | Tokens preventing duplicate transaction writes | Migrate or reconstruct per application contract |
| **Object storage** | New documents, uploaded files, artifacts | Check versions, checksums, metadata, and permissions |
| **Session/identity state** | Sessions/tokens, revocation lists, role changes | Avoid reopening revoked sessions or stale permissions |
| **Configuration/feature flags** | New policies, endpoint configs, certificates | Approved config management and drift checks |
| **Secrets/KMS** | Key rotations, key versions, encryption contexts | Ensure data decrypts and permissions do not broaden |
| **Scheduler/worker state** | Executed jobs, billing schedules, sent notifications | Avoid re-running completed work |
| **Caches/search indexes** | Warm caches, search results, analytics | Determine rebuild vs. sync; invalidate stale data |
| **Audit/security telemetry** | Data access logs, IAM, changes during B | Preserve timelines, retention, and forensic evidence |

### 6.1. Snapshot + Change Data Capture (CDC)

A common strategy is:

1. Take a baseline snapshot from the authoritative source at B and record a consistent milestone.
2. Transfer/restore the snapshot to A using appropriate tooling.
3. Use database logs or CDC to stream subsequent updates post-snapshot from B to A.
4. Monitor replication lag, schema discrepancies, rejected rows, and unapplicable changes.
5. At cutover, establish a write barrier, wait for A to catch up to a verifiable commit watermark, then transfer roles.

Not all databases support direct reverse replication or CDC with identical semantics. Study the mechanisms **of the specific system in use**, schema compatibility, and snapshot consistency criteria; never write custom row-by-row copy scripts assuming concurrent updates will not be missed.

### 6.2. Backups, Replication, and Reconciliation Serve Different Roles

- **Backup/restore:** rebuilds saved state; useful when A is damaged but can lag behind live data at B.
- **Replication/CDC:** moves updates between stores; requires measuring lag, preserving order, and checking validity.
- **Reconciliation:** compares state against independent sources or business invariants; catches missing/duplicate transactions and inconsistencies.
- **Business replay:** reconstructs outcomes from trusted events and idempotency rules; requires complete events that are safe to re-execute.

Equal row counts alone **do not prove** identical data: one missing record and one duplicate record yield the same total. Use business keys, scoped checksums, commit watermarks, ledger sums, partner reconciliation, and anomaly tests.

## 7. Three Common Failback Strategies

### 7.1. Planned Cutover with Brief Write Pause

**Suitable when:** the service allows a short maintenance window, data requires a single writer, and teams can coordinate final sync.

1. B continues serving normally; A is built cleanly and receives replication.
2. Verify A in read-only mode with limited business tests.
3. Announce maintenance / pause new writes at B; drain requests and workers.
4. Confirm every transaction before the write barrier has a clear committed/aborted state.
5. Wait for A to reach the final watermark and reconcile data.
6. Fence B from write authority; promote A via native tooling.
7. Shift traffic and run canaries; open writes under control.
8. Monitor, resolve errors, and decide when B returns to standby state.

Advantage: easier to prove single-writer safety. Drawback: causes a write pause, which must be measured from the user's perspective.

### 7.2. Near-Zero Interruption Cutover

**Suitable when:** systems are designed and tested to sustain transaction flow during transition. May require dual-reads, queue buffering, service-level idempotency, fast log replication, and atomic leader handoff via datastore mechanics.

Switching traffic in seconds succeeds only when **data sources and write authority** also transfer consistently. Do not cobble together arbitrary dual-writes just to claim "zero downtime"; write ordering, conflict resolution, retries, and network faults can create data risks exceeding planned maintenance downtime.

### 7.3. Rebuild/Reseed Then Failback

**Suitable when:** A was compromised, data was corrupted, configs are untrusted, or versions drifted substantially.

Build A from trusted images/IaC/baselines, verify roots of trust and secrets, restore/reseed data from an approved source, then sync updates. If B also experienced security exposure, investigate to find a **clean point**; never copy malware and weak policies from B back to A.

| Selection Criterion | Planned Pause | Near-Zero | Rebuild/Reseed |
| --- | --- | --- | --- |
| Tolerance for write pause | Yes | Very limited | Depends on cutover phase |
| Data complexity | Often easier to control | High: handoff, consistency, retries | High in restoration and clean-source proof |
| Common risks | Prolonged pause due to replication lag | Split-brain, lost/duplicate writes | Restoring wrong state or configs |
| Key evidence | Fence + watermark + reconciliation | Atomic authority switch + transaction tests | Provenance, restore validation, security checks |

Strategies can combine: rebuild A, sync B→A, then perform a planned cutover with a brief pause.

## 8. Conditions Required Before Authorizing Failback

Use **gates** rather than gut feelings that "A looks fine." Each gate's owner must sign off and retain evidence.

| Gate | Mandatory Question | Evidence |
| --- | --- | --- |
| **G1 — Root cause** | Has the outage root cause at A been fixed, or what residual risk is accepted? | Incident findings, remediation, authorized decision |
| **G2 — Trust** | Is A's infrastructure trustworthy, free of malware/compromised configs? | Build provenance, image scans, IAM diffs, appropriate forensic conclusions |
| **G3 — Capacity** | Does A have sufficient capacity for current load and bursts? | Load/performance tests, quotas, autoscaling checks |
| **G4 — Data authority** | Are the valid commit source and synchronization state clearly identified? | Replication topology, commit watermarks, source inventory |
| **G5 — Data integrity** | Are there zero lost/duplicate committed records beyond approved limits? | Object/transaction-level reconciliation, exception lists |
| **G6 — Write fencing** | Can A/B enforce a single authoritative writer? | Lease/epoch logs, partition tests, ACLs, and job gating |
| **G7 — Security** | Do authentication, authorization, encryption, keys, auditing, and tenant isolation still work? | Security regression tests, audit queries, policy snapshots |
| **G8 — Operations** | Are runbooks, owners, rollback/fail-forward paths, and out-of-band comms ready? | Change records, dry runs, on-call, rollback rehearsals |
| **G9 — Observability** | Can transaction success, lag, queues, data, and attack indicators be observed? | Dashboards, synthetic tests, log health |
| **G10 — Approval** | Do business/incident/security owners accept timing and residual risks? | Decision records and per-gate statuses |

If a gate fails, options include **delaying failback**, keeping B serving, keeping A read-only, or choosing fail-forward. If an exception must be granted, record the approver, scope, expiration, and compensating controls; never mark an unmet test as PASS.

## 9. State-Based Failback Runbook

A safe runbook requires **inputs, actions, stop conditions, checks, accountable owners, and evidence records** per step. Example state machine:

```mermaid
flowchart TD
    A["B serving; A under repair"] --> B["PREPARE: verify trust/capacity/dependencies"]
    B --> C["SYNC: B → A and reconcile"]
    C --> D{"Data, security, operations gates pass?"}
    D -- "No" --> X["HOLD: keep B serving; open finding"]
    D -- "Yes" --> E["QUIESCE: pause new writes and drain in-flight"]
    E --> F["FINAL SYNC: watermark + consistency checks"]
    F --> G{"Data point and fencing confirmed?"}
    G -- "No" --> X
    G -- "Yes" --> H["CUTOVER: grant A writer, shift routing"]
    H --> I["VERIFY: business and security canaries"]
    I --> J{"Meets acceptance criteria?"}
    J -- "Yes" --> K["STABILIZE: monitor, configure B as standby"]
    J -- "No" --> L["CONTAIN: block writes / evaluate rollback vs. fail-forward"]
    L --> X
```

Here the arrow from `CONTAIN` to `HOLD` represents **re-evaluation**, not an automatic command shifting all transactions back to B. Once A has accepted writes, rollback must handle new updates at A; simply flipping DNS can lose data. Dedicated procedures and feasibility checks at that moment are mandatory.

### 9.1. Preparation Phase

- Assess serving site B: load, stability, commit state, and log sources; if B is unstable, adjust strategy by risk.
- Freeze/approve unnecessary changes to schemas, IAM, networking, secrets, and deployments during the maintenance window.
- Inspect A: application versions, configs, schemas, trust, KMS, certificates, storage, backup/restore, and third-party connectivity.
- Sync clocks, define transaction watermarks or log positions, choose reconciliation sources, and standardize metrics.
- Prepare user notices, runbooks, incident/change IDs, command channels, and Go/No-Go decision-makers.

### 9.2. Sync and Pre-Cutover Testing Phase

- Transfer baseline snapshot or rebuild A as needed; grant only least-privilege access.
- Enable B→A replication/CDC using datastore-supported mechanics; measure unapplied changes and apply errors.
- Reconcile by data group (ledgers, outbox, role bindings, sessions/revocations, objects); isolate unresolved records.
- Test applications on A in a mode **producing zero unintended side effects**; never send real emails/charges during canaries.
- Test authorization, key decryption, log delivery, network segmentation, and denial of unauthorized access.

### 9.3. Cutover Phase

1. Incident/change lead confirms Go based on gates and current risk.
2. Pause new writes at gateways/apps and background workers; let in-flight transactions finish or record pending states in a reconcilable way.
3. Record `cutover_barrier` at B's latest authoritative commit point; wait for A to apply completely up to that point.
4. Enforce **fencing** on write authority at B and verify enforcement on the data write path, not just routing.
5. Promote A via the datastore's native protocol. Verify leader/epoch/quorum and valid write capability with controlled tests.
6. Shift traffic partially or fully per design (LBs, service meshes, DNS, workers, schedulers, ingress, partner callbacks).
7. Run synthetic business transactions and security canaries; monitor errors, latency, duplicates, authorization, and auditing.
8. Declare completion only when minimum functional criteria are met and authorized owners approve.

If using DNS, client TTLs and caches may still route traffic to B after record updates; systems must handle lingering requests decisively (safe redirects or write rejections at B) and monitor stragglers. Update integration and callback configs rather than assuming DNS is the only routing path.

### 9.4. Post-Cutover Stabilization Phase

- Maintain heightened observation for a window defined by BIA/risk policy.
- Reconcile transactions committed during and right after cutover, especially retries, events/outbox, and ambiguous transaction states.
- Confirm B has become standby per policy, receives replication in the **new direction**, and rejects unauthorized writes.
- Assess changes in audit logs, IAM, secrets, performance, and application flows.
- Resume paused jobs/features in order; lock in milestones for normal service and end of heightened monitoring.
- Document deviations, errors encountered, actual completion timestamps, and unresolved findings.

## 10. When Failback Fails: Rollback, Hold, and Fail-Forward

No failback plan is safe if it has only a "switch back" button. Decide upfront based on **which stage failed and whether a new writer has accepted commits**.

| Failure Stage | Example | Action to Consider |
| --- | --- | --- |
| Before quiesce | A fails security checks | Halt plan; B keeps serving |
| During sync | CDC fails to apply due to schema drift | Keep B as writer, resolve drift, re-run validation |
| After quiesce, before promote | A fails to catch up to watermark | If safe, reopen B per procedure; log actual outage |
| After promote, before business writes at A | Routing/canary failure | Consider reverting to B after proving A has no commits needing preservation |
| **After A accepted new commits** | Database A corrupts while B holds old state | Do not flip routing back to B before identifying/migrating new updates from A |
| Signs A remains compromised | IAM/EDR alerts unknown accounts | Isolate A, handle incident, and recover from trusted source |

### 10.1. Point of No Simple Rollback

Before A accepts writes, reverting to B can be relatively straightforward if traffic and write barriers are controlled. **Once A confirms new transactions**, B is stale. Any return to B requires an A→B resync strategy or an alternate recovery mechanism capable of preserving committed updates.

Therefore, runbooks should define the **point of no simple rollback** and stop/approval thresholds at each phase. Before irreversible data actions, verify preconditions and valid contingencies.

### 10.2. Never Use Availability to Justify Wrong Data

If forced between "reopening payments on potentially wrong data" and "staying read-only until reconciled," the business owner may have to pause writes under approved security invariants. Exceeding target downtime must be logged as **FAIL or an exception per criteria**, never altering definitions to convert results into PASS.

## 11. Security in Failback: Trust, IAM, KMS, and Auditing

Failback can reactivate controls that previously failed or were exploited by attackers. Data correctness and security configuration must stand as independent requirements alongside server uptime.

### 11.1. Mandatory Security Gates to Consider

| Control | Risk | Verification |
| --- | --- | --- |
| **IAM/roles** | A uses stale privileges, resurrects revoked accounts | Diff roles/groups, check token/session revocations and cloud rights |
| **Secrets/KMS** | A lacks new keys or uses compromised keys | Verify key versions, rotation, authorized decrypt and unauthorized deny |
| **Network segmentation** | Unneeded connectivity opened during failback | Firewall/security group/IaC diffs, scan approved access paths |
| **Data classification** | Production data enters inadequately controlled zones | Region/tenant restrictions, encryption, retention, access audits |
| **Application security** | A reverts to vulnerable versions or weak configs | Artifact provenance, version parity, security regression |
| **Logging/detection** | Auditing lost during state transition | Canary events, last-seen checks, correlation, retention, alerts |
| **Identity continuity** | Old sessions/tokens revive after restore | Revocation state, token lifetimes, auth assurance, and logout/revocation tests |
| **Supply chain** | Restoring untrusted images, packages, or backups | Checksums/signatures from trusted sources, scans, and reviews |
| **Isolation** | Caches, sessions, or routing cross tenant boundaries | Cross-tenant negative tests and data scope checks |

### 11.2. If DR Originated from an Attack

Incidents caused by malware, unauthorized IAM changes, or key leaks **differ from** ordinary infrastructure outages. Environment A must be rebuilt from trusted sources, root causes patched, potentially compromised credentials revoked, and persistence mechanisms checked. Never treat "replication completed" as proof of cleanliness: replicas may merely mirror tampered data or malware.

When B is suspected affected, incident response must determine clean data/timestamps and secure channels. If trust cannot be confirmed, failback prerequisites are unmet; risk status and approvers must be recorded.

### 11.3. Auditing Failback Activities

A verifiable process must record:

- Who initiated and approved the change, why it occurred, Go/No-Go timestamps.
- Who altered write authority, routing configs, IAM, and replication; before/after states.
- Event IDs, tooling/runbook versions, data commit milestones, and reconciliation results.
- Alerts for lost log sources, privileged access, break-glass actions.
- Who signed off on security gates and business acceptance; exceptions and residual risks.
- Rollback, hold, or pivot steps; rationale and evidence.

Failback event logs should ship to a repository with proper access control and retention, accounting for the possibility that A or B was untrusted during the incident. Never record tokens/credentials or sensitive customer data in operational tickets.

## 12. End-to-End Example: Payment SaaS Returning to Region A

### 12.1. Context and Requirements

A multi-tenant SaaS platform has:

- **Region A:** primary environment prior to the outage.
- **Region B:** promoted to primary while region A was down.
- **Transactional database:** holds order/payment states, ledgers, and idempotency keys.
- **Queues/outbox:** emits events to notifications and payment provider reconciliation.
- **IAM/KMS:** identity, permissions, encryption, and auditing with some shared components.

Hypothetical internal BIA requires **zero loss of committed transactions**, permits **pausing new transaction creation for at most 10 minutes during planned cutover**, and mandates reconciliation with the payment provider. These are **lesson assumptions**, not universal standards. B has served 35,000 new transactions since failover.

### 12.2. Planned Failback Flow

```mermaid
sequenceDiagram
    participant IC as Incident/Change lead
    participant B as Region B - writer
    participant DB as Replication / DB control
    participant A as Region A - standby
    participant LB as Traffic control
    participant QA as Business + Security QA
    IC->>DB: Confirm source B and recovery baseline
    B->>DB: Snapshot / log changes
    DB->>A: Sync and catch up near present
    QA->>A: Check data, IAM, KMS, auditing, capacity
    QA-->>IC: Gates pass or report discrepancies
    IC->>B: Pause writes, drain in-flight
    B->>DB: Freeze at watermark W
    DB->>A: Apply up to W and reconcile
    IC->>DB: Fence B, promote A via native mechanism
    IC->>LB: Shift traffic back to A
    LB->>A: Canary and gradual traffic ramp
    QA->>A: Business + tenant isolation tests
    QA-->>IC: Sign off or recommend hold/rollback
```

The diagram illustrates intent and sequence; it does not replace datastore-specific consistency mechanisms or commands. Every step requires measurement milestones and stop conditions.

### 12.3. Verifying Ledger Consistency

Suppose B has 35,000 new transactions, yet **raw counts alone** are insufficient. A reconciliation table must verify:

| What Must Be Proven | Cross-Check Source |
| --- | --- |
| Every confirmed payment at B exists exactly once at A | Payment IDs, ledger entries, customer confirmations |
| No order has a wrong/reverted state | Order state machine, audit transition history |
| Retries/callbacks from payment provider create no duplicate charges | Idempotency keys, provider references, outbox deliveries |
| Role changes made while B was active migrated to A | IAM audits, identity/authorization state |
| Secret/key rotations applied validly | KMS key versions, secret store audits |
| Queue consumer offsets and DLQs cause no duplicate dispatches | Broker metrics, delivery IDs, business idempotency |
| Tenant accuracy and zero cross-scope leakage | Authorization negative tests, isolation test samples |

Pseudocode check evaluating the **confirmed ID set** to aid reconciliation (use consistent snapshots and real query tooling in practice):

```text
confirmed_B = set(payment_ids confirmed and durable at barrier W in B)
confirmed_A = set(payment_ids confirmed and durable at W in A)

missing_in_A = confirmed_B - confirmed_A
unexpected_in_A = confirmed_A - confirmed_B

ASSERT missing_in_A is empty
REVIEW unexpected_in_A using business reconciliation rules
ASSERT no duplicate ledger entries for each business payment key
ASSERT sums and states match independent provider references
ASSERT all required authz/key/audit changes are represented
```

Reconciliation must distinguish `pending`, `unknown`, `settled`, `refunded`, or equivalent business states. Never treat every mismatch identically as an error or automatically delete "unexpected" records without investigation.

### 12.4. Illustrative Timeline

| UTC Milestone | Action | Evidence to Record |
| --- | --- | --- |
| 08:00 | B keeps serving; A repair completed | Incident status, A trust/capacity verification |
| 08:15 | Start B→A sync, monitor lag | Snapshots/checkpoints, replication metrics |
| 09:00 | Preliminary reconciliation, security checks | Report by payment IDs, IAM/KMS/audit tests |
| 09:20 | Go decision, announce maintenance | Approval, change ID, communications |
| 09:25 | Pause writes at B, drain requests | In-flight counts, barrier preparation |
| 09:27 | Lock watermark W, final sync, fence B | Commit position, fencing proof |
| 09:29 | Promote A and shift traffic | Datastore leader/epoch, routing change audit |
| 09:32 | Business + security canaries pass | Transaction IDs, authorization tests, audit logs |
| 09:34 | Gradually ramp traffic, monitor | Error rates, latency, duplicate/missing checks |
| 10:00 | Confirm stability and standby topology | Business acceptance, B replica configuration |

Times above are illustrative only. **The pause from 09:25 to 09:34 is 9 minutes** in this scenario if full writes reopen at 09:34 with no other interruption. This can satisfy a 10-minute cutover downtime budget **if** measurements confirm the customer journey and all security gates pass. That **does not automatically prove** zero lost transactions; actual reconciliation results and absence of duplicates are required.

### 12.5. Distinguishing Technical Outcomes from Assurance Claims

**Insufficiently evidenced statement:** "Failback completed because traffic is back on A and dashboards are green."

**Verifiable structured statement:**

> In the failback exercise with designated ID and timestamp, the checkout service transitioned serving authority from region B to A. At barrier W, all confirmed payment IDs in the reconciliation set were found at A with zero duplicate ledger entries; transaction canaries and tenant isolation, IAM, KMS, and auditing checks passed. Write-pause duration was measured from rejecting new transactions until safely reopening. The test excluded simultaneous payment provider outage and did not verify split-brain under full network partition.

This is a **sample statement**, not a result from a real system. Reviewers need test-run IDs, measurement sources, raw records, scope, and signatures/approvals before accepting claims.

## 13. Runbook Template and Go/No-Go Criteria

A runbook can include action checklists to avoid skipping steps under pressure. Illustrative example:

```yaml
runbook_id: DR-FAILBACK-006
service: payment-checkout
environment: production
source_active_site: region-b
target_site: region-a
strategy: planned_write_pause_with_reverse_replication
roles:
  incident_or_change_lead: required
  database_owner: required
  service_business_owner: required
  security_reviewer: required
preconditions:
  - source_of_truth_confirmed
  - root_cause_and_trust_gate_reviewed
  - target_capacity_and_dependencies_verified
  - backup_and_recovery_path_available
  - reverse_replication_healthy
  - data_and_security_baseline_passed
cutover_gates:
  - stop_new_writes_and_drain_inflight
  - capture_source_commit_watermark
  - target_caught_up_to_watermark
  - source_writer_fenced
  - target_writer_promoted_by_supported_mechanism
  - traffic_and_workers_routed_to_target
verification:
  - customer_transaction_canary_passed
  - required_business_records_reconciled
  - tenant_isolation_and_authz_passed
  - kms_and_audit_logging_active
  - replication_reestablished_in_new_direction
stop_conditions:
  - unexpected_dual_writer
  - unresolved_transaction_data_mismatch
  - missing_security_audit
  - target_compromise_or_critical_capacity_failure
post_cutover:
  - heightened_monitoring
  - rollback_feasibility_reassessed_after_new_writes
  - handover_and_business_signoff
```

Field names and values above are **process specifications**, not executable configurations. In particular, `source_writer_fenced` must be **verified via real mechanisms**; checking a box alone creates no data fence.

### Sample Evidence per Gate

| Gate | PASS Explanation | Concrete Evidence |
| --- | --- | --- |
| Replication | A applied up to watermark W with zero relevant unapplied changes | Replication positions, lag, apply-error metrics |
| Reconciliation | Zero missing committed transactions and zero invariant violations | Sample/ID protection lists, reconciliation report |
| Fencing | B cannot commit new transactions after writer handoff | Epoch/lease logs, write-rejection test at B |
| Traffic | Target shift ratio to A met; old paths hold no writers | LB/DNS/service mesh metrics, callback/job audits |
| Security | All in-scope security invariants passed | IAM negative tests, secret access, audit log IDs |
| Business | Minimum safe functionality usable | Synthetic transactions and business owner approval |
| Operations | Owners, rollback plans, and monitoring active | Change records, alert tests, review status |

## 14. Testing Failback: Include Both Happy and Failure Cases

An exercise checking only "webpage returns successfully" does not prove failback. Test data, write paths, network faults, IAM, and mid-plan aborts.

### 14.1. Assurance-Targeted Test Matrix

| Test ID | Scenario | Expectation | Evidence |
| --- | --- | --- | --- |
| **FB-01** | B generated new transactions post-failover; sync to A | All confirmed commits transferred/reconciled per policy | Watermarks, IDs, ledger diffs |
| **FB-02** | In-flight requests at pause moment | Verifiable commit/abort; retries create no duplicates | Traces, idempotency keys, provider references |
| **FB-03** | A rejoins network while B is still writer | A does not reclaim old write authority | Fencing/epoch logs, negative write tests |
| **FB-04** | Reverse replication lags or errors | Halt before cutover; B keeps serving or follows runbook | Lag/error alerts, decision records |
| **FB-05** | A/B schema incompatibility | Gate rejects; does not silently drop error records | Compatibility tests, apply-error samples |
| **FB-06** | A's IAM still holds privileges revoked on B | Unauthorized access denied post-transition | IAM diffs, authz negative tests |
| **FB-07** | Secrets rotated while B served | A uses valid key versions and does not resurrect old secrets | KMS/secret audits, decrypt/deny checks |
| **FB-08** | DNS cache keeps clients hitting B post-cutover | No unauthorized commits happen at B | Routing logs, rejected-write records |
| **FB-09** | A fails immediately after accepting new transactions | Do not flip traffic back to B before handling new commits | Hold/escalation logs, recovery design assessment |
| **FB-10** | Audit collector stops during cutover | Do not declare PASS; alert degradation and handle | Collector health, sample event IDs, incident records |
| **FB-11** | Data reconciliation finds missing IDs | Do not open writes at A as planned if objective violated | Mismatch report, Go/No-Go |
| **FB-12** | A restored and B transitioned to standby | New topology direction accurate, single writer only | Replica status, ACL/leader, smoke tests |
| **FB-13** | Cross-tenant access in standby mode | All wrong-tenant access blocked | Authorization tests with synthetic data |
| **FB-14** | Failback while dependent control plane/provider unrecovered | Do not claim completion while mandatory dependency unready | Dependency inventory, readiness checks |

Depending on service criticality, use simulations, production-equivalent staging, bounded chaos engineering, DR game days, and approved production exercises. Record **environment, versions, load, data, incident scope, and limitations**; staging results do not automatically prove survival under full-region production outage traffic.

### 14.2. Checking Invariants Rather Than Snapshots Alone

Useful invariants for transactional systems:

- Each confirmed business transaction has **one** authoritative ledger outcome.
- No record from tenant A appears in queries authorized only for tenant B.
- Revoked roles or tokens do not revive after restore/cutover.
- No two unauthorized writers commit concurrently during transition.
- Critical audit events end-to-end across cutover are captured within policy scope.
- Restored data decrypts with approved keys; old keys cannot be activated illicitly.
- Replayed messages are handled idempotently with evidence when messages are rejected.

If a system formally uses a multi-writer model, replace the "single writer" invariant with properly **designed consistency/conflict resolution rules**; do not force one strategy onto every database.

## 15. Measurement Quality and Security Assurance Evidence

In SECURITY_SECURITY_ASSURANCE, failback must link **requirement → control → test → result → approver → open findings**.

| Requirement | Control / Design | Measurement / Evidence | Findings Requiring Action |
| --- | --- | --- | --- |
| Zero loss of committed transactions | Reverse replication + barrier + reconciliation | Commit IDs/ledgers reconciled between B and A | Missing/duplicates must halt Go |
| Zero split-brain | Fencing/epoch/consensus | Leader logs + write attempts at B rejected | Dual writers are critical failures |
| Zero restored unauthorized privileges | IAM/secret sync + negative tests | Revocation audits and access denials at A | Stale privileges must block failback |
| No audit gaps during transition | Collector health + test events | End-to-end event IDs and ingest latency | Missing critical logs degrade assurance |
| Meet downtime limits | Cutover measured by user transactions | User-facing outage start/end; synthetic canaries | Exceeding budget requires finding/comms |
| Accurate business capability | Business validation + owner sign-off | Checkout, status, refund/reconcile tests | HTTP 200 with broken business logic fails |
| Stable topology handoff | Standby B and new-direction replication | Replica lag, ACLs, leader positions | Broken topology risks the next DR |
| Auditable and repeatable | Versioned runbooks, change records, logs | Timelines, config diffs, test reports, approvals | Missing evidence → inconclusive |

### 15.1. Metrics to Track

| Metric | Proper Interpretation |
| --- | --- |
| **Reverse replication lag** | Gap between current commit at B and applied position at A; also monitor apply errors |
| **Unapplied change count/bytes** | Volume remaining to transfer; hitting 0 does not guarantee data integrity |
| **In-flight writes at barrier** | Active transactions whose commit/abort outcome is unresolved |
| **Effective cutover downtime** | Duration from when users can no longer complete core functions until safe restoration |
| **Data reconciliation mismatch** | Count/types of missing, duplicate, or state-mismatched records in the reconciliation set |
| **Authorization regression failures** | Unauthorized access permitted post-restore or revoked tokens accepted |
| **Data-source freshness** | Freshness of logs, IAM, KMS, payment/provider audits; missing sources hide defects |
| **Post-cutover transaction error rate** | Broken down by tenant, request type, provider, and time; avoid averages hiding failures |
| **New standby readiness** | B receives new-direction replication and is ready for the next failover |

Metrics require sources, measurement times, units, owners, approved thresholds, and breach responses. **Rising total request success does not prove consistency** if corrupted transactions return HTTP 200.

### 15.2. Sample Failback Report Outline

A report may include:

1. **Scope:** service, environment, source/target, incident/change ID, objectives, and failback trigger.
2. **Initial conditions:** topology, trust status, data/transactions during B's service, and dependencies.
3. **Plan and approvals:** strategy, schedule, owners, Go/No-Go gates, stop/rollback conditions.
4. **Execution evidence:** config changes, leader/epoch, watermarks, replication, routing, audit trail.
5. **Data verification:** reconciliation IDs, transaction invariants, error lists, and resolution.
6. **Security verification:** IAM, KMS, policies, tenant isolation, log sources, and remaining exceptions.
7. **Business outcomes:** actual downtime, minimum functionality, impacted customers/tenants.
8. **Limitations:** untested scenarios, unsimulated conditions, or missing data.
9. **Conclusion and follow-up:** PASS/FAIL/CONDITIONAL per approved criteria, owners, deadlines, risk acceptance decisions, and re-test dates.

### 15.3. Claims Must Match Evidence

| Statement | What Can Prove It | What Remains Unproven |
| --- | --- | --- |
| "A is online" | Host health and capacity monitors | Whether any data or transactions synced |
| "Reverse replication caught up" | Watermarks/source-target positions | Zero lost/duplicate transactions outside log scope |
| "Checkout canary succeeded" | Sample test transactions and logs | Every tenant/transaction type is accurate |
| "Dual writers blocked in test" | Fence events, write attempts from old node | All untested network partition scenarios |
| "Failback met criteria in drill" | Full report of gates, data, security, function, and limits | Future failbacks will always pass any outage |

A **scoped PASS** is far more credible than an unverifiable absolute claim.

## 16. Practical Exercise

You are an engineer in the security assurance program for a multi-tenant payment service. After an incident in region A, the team ran region B for 12 hours; B accumulated new payment IDs and IAM changes. A was restored from a pre-incident backup, but operations has not tested reverse replication. Both regions share a single DNS provider. While running in B, an admin token was revoked and encryption keys were rotated.

The business owner sets **hypothetical exercise requirements**: zero loss of committed transactions; maximum 10-minute planned cutover; post-failback service must permit valid payments, transaction status lookups, and block access to other tenants' data.

Design and explain:

1. **Authoritative sources:** where do databases, idempotency, outbox, IAM, and KMS hold the latest state? What remains unverified?
2. **Dependency map:** identify hard/soft dependencies and at least three common-mode failure risks or overlooked states.
3. **Failback strategy:** planned pause, near-zero, or rebuild; justify based on BIA and technical capability.
4. **Watermarks and fencing:** illustrate step sequencing so B stops accepting writes, A catches up, leadership transfers, and routing updates.
5. **RPO/integrity:** propose reconciliation checks for payment IDs, idempotency keys, and provider references; explain why row counts fall short.
6. **Security gates:** how to ensure token revocations at B persist on A, new keys decrypt validly, logging stays intact, and tenant isolation holds.
7. **Negative tests:** prove B cannot commit after fencing; test A experiencing network partition and A receiving duplicate callbacks.
8. **Rollback plan:** distinguish failures before A accepts writes from failures after A creates new commits.
9. **Evidence/assurance:** list artifacts, approvers, stop conditions, metrics, and conclusion limits; state when FAIL must be recorded even if RTO/cutover duration looks met.

### Reference Answer Outline

- Treat **B as the active source** until cutover is approved and B's final commit has a verified milestone.
- Reverse sync B→A for modified data using datastore-native consistency mechanics and test compatibility beforehand.
- After pausing writes at B: **drain → barrier → catch-up → reconcile → fence B → promote A → switch routing → business/security verify**.
- If missing committed payments are found or A accepts a revoked token, **do not declare PASS** even if HTTP canaries succeed.
- Once A creates new commits, rolling back to B must account for syncing new data; flipping DNS alone is no longer safe.

Exercise pass criteria: reviewers can trace the design from **risk and business objectives → data to protect → controls → operation sequence → testing → evidence → scoped conclusion**, and know precisely when to hold failback.

## 17. Key Takeaways

**Failback is a transfer of serving authority and authoritative data ownership**, carrying major risk around data modified post-failover. To execute safely, identify the source of truth, reverse-sync and reconcile, prevent split-brain via fencing/leader controls, protect IAM/KMS/auditing, verify real transactions, and prepare stop/recovery plans for discrepancies. Within **SECURITY_SECURITY_ASSURANCE**, failback quality is proven through **tests, logs, commit watermarks, reconciliation, security gates, accountable decisions, and documented evidence limits**, driving continuous disaster recovery improvement.
