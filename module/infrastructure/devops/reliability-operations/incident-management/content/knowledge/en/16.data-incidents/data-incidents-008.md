# Choosing Failover with Consistency Awareness and Split-Brain Risk Management

Failover can restore service when a primary loses availability, yet it is also one of the highest-consequence data decisions in distributed systems operations. A healthy-looking replica is not guaranteed to hold every acknowledged transaction; an unresponsive primary has not necessarily stopped writing; and two partitioned regions can each believe they hold write authority. Promoting an incomplete candidate or failing to fence an old writer can turn an outage into **lost transactions, data divergence, and split-brain**.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to help responders evaluate consistency and durability prior to failover, distinguish failover from switchover, recognize network partitions and split-brain, select candidates from evidence, enforce write authority, coordinate Incident Command, reconcile uncertain transactions, execute safe failback/rejoin, communicate clearly, and refine runbooks.

> **Core Principle:** Transfer write authority only when the team has evidence that the **selected candidate can safely continue as source**, the **old writer is fenced or proven unable to write**, and **risks regarding ACKed commits and RPO are understood and accepted under proper authority**. "Cannot ping primary," "replica lag is small," or "DNS pointed to the new node" are insufficient evidence.

Timestamps, severity labels, LSNs, and configurations here are training examples—not SLAs, failover commands, or active policies. Promoting nodes, changing leaders, fencing, repairing data, failing back, and recovering must follow organization-approved procedures, accountable owners, and verification plans. PostgreSQL examples illustrate read-only observation; real semantics differ by engine, version, topology, and provider.

## 1. Failover, Switchover, and Recovery Are Different Decisions

### 1.1. Definitions

| Term | Goal | Typical Conditions |
|---|---|---|
| **Failover** | Shift serving to another node/region when current primary fails or cannot continue | Emergency; primary may be unreachable or in unknown state |
| **Planned switchover** | Planned role transfer with time for coordination and draining | Old source remains controllable; can sync, fence, and verify |
| **Restart / primary recovery** | Restore the existing node after process or infrastructure faults | May be safer than switching roles if data and storage remain trustworthy |
| **Read-only / degraded mode** | Keep partial service up while blocking unsafe writes | Insufficient evidence to pick a new writer or need to protect consistency |
| **Rejoin / failback** | Return old node as replica or transfer authority back to initial topology | Lineage verified, divergence resolved, and fencing enforced per policy |

Failover is not restoring from backup; switchover is not emergency failover; failback is not merely flipping DNS back. Each has distinct **authority, consistency, and data reconciliation gates**.

### 1.2. Three Questions to Separate

1. **Availability:** which node can serve users right now?
2. **Consistency/durability:** which writes does that node hold, which does it lack, and can it accept new writes safely?
3. **Authority:** can the system prove only one writer is allowed to commit?

A node can be process-ready yet lack write authority; a candidate can have the freshest data yet lack quorum to claim leadership; a primary can still be writing while the responders' network path to it is broken.

## 2. Identifying System of Record and Topology Before Picking a Node

### 2.1. Mapping Writes, Logs, and Authority Controls

```mermaid
flowchart TD
    C["Client / API"] --> R["Routing / Proxy"]
    R --> P["Primary writer"]
    P --> WAL["WAL / commit log"]
    WAL --> S1["Standby A"]
    WAL --> S2["Standby B"]
    P --> M["Control plane / consensus / lease"]
    M --> P
    M --> S1
    M --> S2
    O["Operator / Incident Command"] --> M
```

Also map real components: DNS, load balancers, proxies, service discovery, schedulers, background workers, CDC, replication slots, backups/PITR, external side effects, and clients caching endpoints. **A database cluster is never just a primary and replicas**; write access may persist via jobs, proxies, or other regions.

### 2.2. Defining the System of Record

The system of record must be defined by **data contracts and authority mechanisms**, not node names or highest LSN numbers. Know:

- Which node currently holds the lease/epoch/quorum and commit authority?
- How durably are ACKed transactions persisted on that source?
- Is there an independent ledger or event source for reconciliation?
- Do replicas filter tables, transform data, or follow a different data contract?
- Are there unintended local writes to replicas, caches, or secondary regions?
- Post-failover, which node becomes the system of record and who announces it?

If the system of record cannot be determined, log **source of truth unknown** and escalate to database/platform owners. Never crown whichever node "looks newest" as the source of truth.

### 2.3. Mandatory Inventory

| Component | Details to Record |
|---|---|
| Current primary | Node/region, DB role, version, timeline/epoch, last known contact |
| Standbys / candidates | Node/region, receive/flush/replay positions, health, read routes |
| Control plane | Quorum members, lease/leader state, fencing mechanism, last decision |
| Client routing | DNS TTLs, proxy pools, cached endpoints, region pinning |
| Other writers | Jobs, schedulers, CDC sinks, service credentials, manual operators |
| Data recovery | WAL/archives, backups, snapshots, restore points, retention |
| Dependencies | Queues, caches, search, payment partners, downstream reports |
| Owners | IC, DBA, platform, network, data, business, security |

Building this inventory into system runbooks keeps responders from improvising under pressure.

## 3. Consistency and Replication: "Newest" Depends on What You Mean

### 3.1. Synchronous vs. Asynchronous

| Mechanism | Commit Acknowledgment | Risk on Sudden Primary Loss |
|---|---|---|
| **Asynchronous replication** | Primary can ACK before standbys receive/flush/replay WAL | Candidate may lack ACKed commits; RPO can exceed 0 |
| **Synchronous replication** | Commits wait for configured standby/quorum confirmation | Must know whether waiting on **remote write, flush, or apply**, standby count, and degraded behavior if standbys drop |
| **Quorum-based replication** | A quorum of members confirms per protocol | Must understand quorum, membership, epochs, and partitions; not all nodes hold identical data |
| **Logical / CDC** | Consumers apply events per own checkpoints | Advancing offsets do not prove sink completeness/accuracy; schemas/filters/retries can cause drift |

Never say "sync means zero data loss" without checking the **actual active commit config at commit time**, active sync standbys, commit modes, and failure behaviors. Synchronous policies often include fallback/degrade modes when standbys drop.

### 3.2. Receive, Write, Flush, and Replay

In PostgreSQL streaming replication, WAL positions mean different things:

- **Sent:** how far the primary has transmitted.
- **Write:** how far the standby reports writing WAL.
- **Flush:** how far WAL is durably flushed to disk.
- **Replay:** how far WAL is applied so read queries can observe the changes.

A candidate with up-to-date receive/flush yet lagging replay may still fail read-after-write guarantees. Conversely, an old last-replayed transaction timestamp does not prove lag if the primary had zero new commits.

### 3.3. LSNs Are Comparable Only Within Valid Lineage

An LSN (Log Sequence Number) marks a log position within one WAL history. After promotion creates a new timeline, **raw LSNs are no longer a global axis** across branches. Inspect timeline histories, ancestor relationships, and engine semantics.

Never pick a candidate solely because its LSN looks larger than another node's; once branches fork, determine **which transactions sit on which branch** and which source is approved as authoritative.

### 3.4. Application-Contract Consistency

- **Strong / read-after-write:** users must see writes just ACKed.
- **Monotonic reads:** users never regress to older versions than previously seen.
- **Eventual consistency:** copies may lag yet converge once pipelines settle.
- **Causal consistency:** dependent changes appear in causal order.
- **Business consistency:** balances, orders, inventory, and permissions satisfy invariants.

A replica with tiny lag can still violate read-your-writes for critical flows. A warehouse lagging 15 minutes may fit its data contract. **Failover candidates must satisfy the semantics of the journeys they will serve**, not merely replication metrics.

## 4. RPO, RTO, and At-Risk Transaction Sets

### 4.1. Proper Definitions

- **RPO (Recovery Point Objective):** maximum time-window of data loss the organization accepts in a recovery scenario. This is a target, not an achieved guarantee.
- **RTO (Recovery Time Objective):** target time to restore acceptable service operation with defined correctness.
- **Observed replication lag:** progress delta at a point in time, not automatically equal to actual RPO.
- **Potential data-loss window:** interval potentially holding old-source ACKed commits missing on the candidate.
- **Confirmed lost transactions:** transactions proven absent from source/candidates and unrecoverable from valid evidence.

### 4.2. Transaction Timeline Example

| Time | Event | Meaning |
|---|---|---|
| 10:00:00 | Primary commits transaction T101 and ACKs client | Client believes transaction succeeded |
| 10:00:01 | Standby A receives WAL up to just before T101 | A has not received T101's commit |
| 10:00:02 | Primary loses connectivity to one region | Unclear if primary stopped writing |
| 10:00:05 | Team considers promoting A | Risk T101 is absent on candidate |
| 10:00:10 | App retries T101 due to unclear prior response | Risks duplicate if idempotency is missing |
| Post-promote | Candidate becomes new write source | Requires reconciling T101, retries, and side effects |

This illustrates an **uncertain commit**. On client timeout, the DB may have committed while the response dropped. Never conclude failure solely from a client error—check transaction IDs, idempotency keys, audits, WAL/CDC, and partner status.

### 4.3. Never Use One Lag Number to Decide RPO

A candidate trailing by 2 MB might miss one huge ACKed payment, whereas a 10 GB gap might be an index rebuild. Byte gaps cannot substitute for:

- Source commit semantics;
- Durability strength of ACKs;
- WAL generation rate and time window;
- Transaction contents inside the missing span;
- Recoverability from WAL archives, backups, or independent sources;
- Business owner risk acceptance per policy.

**Target RPO** and **incident-observed RPO** must be recorded separately.

## 5. Network Partitions and Split-Brain: Failover's Most Dangerous Failure Mode

### 5.1. Partitioned Does Not Mean Dead

A network partition can cause:

- Operators to lose connectivity to the primary;
- One region to miss heartbeats;
- Some client proxies to fail reaching the primary;
- The primary to keep accepting connections from other clients;
- The control plane to lack quorum for electing a new leader.

If responders promote a replica while the old primary keeps taking writes, **two writers run concurrently**—this is split-brain.

### 5.2. Dual-Branch Write Illustration

```mermaid
flowchart TD
    C1["Region A clients"] --> P1["Old primary"]
    C2["Region B clients"] --> P2["Newly promoted primary"]
    P1 --> D1["Data branch A"]
    P2 --> D2["Data branch B"]
    N["Network partition"] -.x.-> P1
    N -.x.-> P2
    D1 -. "Branches do not auto-converge" .-> D2
```

Once connectivity returns, both branches hold conflicting updates to the same entities. No generic "merge LSN" operation exists to pick winners automatically. You need an **authoritative source, transaction reconciliation, and data-owner-approved conflict resolution rules**.

### 5.3. Signs of Suspected Split-Brain

- Two nodes both report writable/leader or accept commits.
- Two epochs/leases/leader identities observed simultaneously.
- Clients in different regions read different values for the same entity/version.
- Audits record new transactions on both the old primary and the candidate.
- Two timelines diverge or replication topology loses a simple ancestry chain.
- DNS/proxy routing differs by region and caches expire asynchronously.
- Failover automation and manual actions ran concurrently.

A single sign might reflect stale telemetry; verify using **independent sources** and preserve logs on both sides.

### 5.4. Quorum and Fencing Must Be Understood Clearly

- **Quorum/consensus:** subset of members required by protocol to decide leadership/membership. Losing quorum typically sacrifices write availability to preserve consistency, depending on architecture.
- **Lease:** time-bounded leadership requiring safe clock semantics, renewal, and expiry.
- **Epoch/term/generation:** monotonically increasing leadership counter; old writers must be rejected at commit points.
- **Fencing token:** protected resources accept operations only from the newest valid epoch/token.
- **STONITH/power fencing:** infrastructure-level isolation or shutdown of the old node; execute only per runbook and authority.

**Flipping DNS or stopping one pod is not fencing.** An old process can still write via another route or valid credentials. Fencing must be enforced at the data-protection layer or via proven infrastructure controls.

## 6. When Is Failover Considered Safe to Evaluate?

### 6.1. Six Candidate Evaluation Gates

| Gate | Question | Expected Evidence |
|---|---|---|
| **G1 — Authority** | Who holds decision authority; does control plane hold valid quorum/lease/epoch? | Leader state, membership, approvals, decision log |
| **G2 — Old writer fenced** | Can the old primary still commit? | Enforced fencing, revoked/expired lease per semantics, or proven isolation |
| **G3 — Candidate lineage** | Is the candidate on valid lineage rather than a diverged branch? | Timeline/history, role, source, replication state |
| **G4 — Data durability** | Which ACKed commits could be missing? | WAL/LSNs/commit IDs, sync semantics, archives/backups, RPO analysis |
| **G5 — Capacity/dependencies** | Does the candidate have capacity, network, storage, credentials, proxies, and downstreams? | Read/write readiness, volume health, dependency map |
| **G6 — Recovery path** | If wrong, can we revert or reconcile? | Snapshots, logs, old-primary quarantine, plan, and owner |

If a critical gate is **unknown**, record unknown—never turn it into pass just because outage time is climbing. The IC may have to decide under uncertainty, explicitly documenting **trade-offs, authorized approvers, and accepted risks**.

### 6.2. Selection Matrix

| Condition | Direction to Consider | Avoid Inferring |
|---|---|---|
| Primary healthy, standby slightly lagging, drainable | Planned switchover with verification and sync | Emergency failover needed |
| Primary unreachable from one region; control plane unconfirmed | Check partitions, leader/lease, and other client paths | Primary is dead |
| Primary hardware failed; candidate synced per contract | Failover per approved procedure | Fencing checks unnecessary |
| Candidate lacks WAL/ACKed commits | Check other candidates, recover WAL, or approve RPO decision | Lag is tiny so promote right away |
| No reliable quorum/fencing | Hold degraded/read-only or escalate per design | Promote a node anyway for availability |
| Signs of dual writers | Trigger split-brain containment and preserve both branches | Just point all clients to the "new" node |
| Primary up yet storage failing | Plan controlled role transfer; preserve logs and data | Immediate restart/failover ignoring durability |

### 6.3. Availability Must Not Silently Override Consistency

In some architectures, **halting writes** upon quorum loss is intended behavior to prevent dual commits. Responders must know this beforehand—never force both sides writable just to clear 5xx alerts. If business owners accept a degraded mode, define **which operations stay allowed**, whether durable queuing applies, and how replays will run.

## 7. Pre-Failover Preparation: Preflight and Decision Log

### 7.1. Information to Gather

1. Incident ID, affected journeys, current/peak severity per policy.
2. Current primary, candidates, regions/AZs, node IDs, timelines/epochs.
3. Quorum, leases, fencing mechanism, and check results.
4. Receive/write/flush/replay LSNs or equivalent progress per candidate.
5. ACKed commits in the suspect window and ability to extract transaction IDs.
6. Replication mode (async/sync/quorum) and active settings at commit time.
7. WAL archives, backups/PITR, retention, and tested restorability.
8. Network partition scope, client routes, DNS TTLs, proxy sessions, cached endpoints.
9. Other writers: crons, batches, CDC sinks, background workers, operator credentials.
10. Candidate capacity: CPU, memory, disk, connection budget, IOPS, network, dependencies.
11. Plan to preserve the old primary for investigation/rejoin—never let it write casually.
12. Proposer, approver, operator, verifier, and escalation channels.

### 7.2. Decision Template

> **INC-FAILOVER-EXAMPLE — Proposal to Switch Primary**
>
> **Impact:** Region A checkout writes failing since 10:00; Region B partially serving.
>
> **Old primary:** Unreachable from Region A; Region B status and actual write activity under verification.
>
> **Candidate:** Standby B, confirmed shared lineage; replay progress trails last observed source position; unknown whether ACKed transactions are missing.
>
> **Fencing:** Not yet proven complete.
>
> **Risk:** Promoting prior to fencing risks split-brain; promoting a candidate missing commits risks RPO breach.
>
> **Option:** Maintain authorized containment and finish verifying fencing/transaction sets; if forced to switch under uncertainty, IC/approver log explicit trade-offs and reconciliation plans.
>
> **Decision/execution:** Policy-authorized roles; scribe logs timestamps and evidence IDs.
>
> **Recovery gates:** Single writer, qualified candidate, transaction reconciliation, user journeys, and downstream consistency.

This template **contains no promote command**; production runbooks must reference specific, rehearsed, permissioned cluster tooling.

## 8. Controlled Failover Workflow

### 8.1. Overall Decision Flow

```mermaid
flowchart TD
    A["Primary unavailable / degraded"] --> B["IC defines impact and topology"]
    B --> C["Verify partition, quorum, lease, and leader"]
    C --> D{"Can old writer be proven fenced?"}
    D -->|"Not yet"| E["Containment/read-only, escalate, gather evidence"]
    E --> C
    D -->|"Yes"| F["Evaluate candidate lineage, replay, and RPO"]
    F --> G{"Candidate passes data and capacity gates?"}
    G -->|"No"| H["Pick another candidate or approved recovery plan"]
    H --> F
    G -->|"Yes / conditionally accepted"| I["Approver authorizes role switch per runbook"]
    I --> J["Update control plane/routes per procedure"]
    J --> K["Verify single writer and end-to-end read/write"]
    K --> L["Reconcile ACKed commits, retries, and downstreams"]
    L --> M{"Correctness + stability met?"}
    M -->|"No"| N["Keep incident open, contain, run data workstream"]
    N --> L
    M -->|"Yes"| O["Monitoring, handoff, and postmortem"]
```

This is not strictly sequential: during urgent outages, teams check items in parallel. Yet **write authority must be controlled before opening write traffic to the candidate**.

### 8.2. Eight High-Level Operational Steps

**Step 1 — Declare incident:** IC gathers owners, defines impact and certainty.

**Step 2 — Verify old source state:** check alternate network paths, DB role, leases, quorum, heartbeats, logs, and whether the primary still takes writes.

**Step 3 — Fence old writer:** use designed/authorized controls; verify enforcement at commit points. Never rely on DNS or a lone stop command.

**Step 4 — Evaluate candidates:** lineage/timeline, replication progress, ACKed commits, durability, storage, and capacity.

**Step 5 — Decide with logged trade-offs:** authorized IC/approver weigh RPO/RTO, data risks, and business outcomes.

**Step 6 — Switch roles per runbook:** act only on the right candidate, keep old primary isolated, update routing/endpoints safely.

**Step 7 — Verify post-promote:** single writer, new commits succeeding, read routes, idempotency, downstreams, replication, and audits.

**Step 8 — Reconcile and hand off:** handle uncertain commits, update stakeholders, assign owners and re-escalation triggers.

### 8.3. Why There Should Never Be "One Universal Failover Command"

Every platform has distinct semantics for promotion, fencing, consensus, recovery, sync modes, replication slots, proxies, and client routing. A command valid on one PostgreSQL cluster manager can break a managed DB or distributed SQL engine. **Runbooks must specify preconditions and postconditions**, not just commands.

## 9. Observing PostgreSQL State with Read-Only Queries

Examples below are **observational only**, requiring matching versions and monitoring privileges. Columns vary by PostgreSQL version or managed service. Outputs are snapshots that may be stale—never substitutes for cluster managers, quorum services, or audits.

### 9.1. Seeing Which Standbys Receive WAL from Primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

**Reading the output:**

- `sync_state` reflects synchronous replication config state, not the entire topology.
- `sent_lsn`, `write_lsn`, `flush_lsn`, and `replay_lsn` mark distinct progress stages.
- `replay_lag` may be NULL—never treat NULL as 0.
- Disconnected standbys may not appear.
- Confirm the query ran on the **authoritative primary**, not another node.

### 9.2. On Standby: Receive and Replay Progress

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

Last replayed commit timestamp is not an accurate lag clock when the primary is idle or clocks skew. Compare LSNs on the same valid timeline and check role history.

### 9.3. Observing the WAL Receiver

```sql
SELECT
    status,
    sender_host,
    latest_end_lsn,
    latest_end_time,
    last_msg_receipt_time
FROM pg_stat_wal_receiver;
```

Zero rows may mean the node doesn't use this receiver, the receiver is stopped, or configuration differs—never infer the whole cluster stopped.

### 9.4. Inspecting Active Sessions/Transactions

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY transaction_age DESC NULLS LAST
LIMIT 50;
```

Session details can be sensitive. `idle in transaction` can hold locks/connections without running queries. Never kill PIDs solely for high transaction age; check owners and side effects first.

### 9.5. What SQL Cannot Prove

These PostgreSQL views cannot verify:

- Control-plane quorum, leases, or epochs;
- Whether the old writer is fenced at storage;
- Whether regional DNS/proxies all point to one endpoint;
- Whether every ACKed commit sits on the candidate;
- Whether background workers still hold write credentials;
- Whether data invariants and user journeys recovered.

Combine platform/cluster telemetry, audits, networking, client routing, and **business reconciliation**.

## 10. Clients, Proxies, and Routing After Role Switching

### 10.1. A DNS Flip Does Not Finish Failover

Post-promote, clients may retain:

- DNS caches honoring TTLs or custom resolvers;
- Connection pools holding open sessions to the old primary;
- Unrefreshed proxy/backend pools;
- Service discovery caches;
- Workers configured with static endpoints;
- Region pinning or alternate connection strings;
- Stale prepared statements or session states.

Check **all writers** and actual endpoints. Never reopen full traffic just because a DNS record updated.

### 10.2. Retries Can Turn Uncertain Commits into Duplicates

If a request committed on the old primary before its response dropped, the client may retry against the new primary. Without idempotency keys or deduplication, operations duplicate.

Before enabling broad retries:

1. Identify transaction IDs / idempotency keys in the disconnect window.
2. Check commit status in remaining evidentiary sources.
3. Check whether payment/partner/outbox side effects already ran.
4. Enforce retry policies with backoff, jitter, and caps.
5. Maintain one system of record per entity/transaction.
6. Reconcile outcomes after replay/retry.

Never tell customers "just keep retrying" for payments or order creation before verifying whether earlier attempts committed.

### 10.3. Read Paths Can Serve Stale Data Post-Failover

After promotion, other read replicas may not yet follow the new primary. Caches, search indexes, materialized views, or CDC projections may still reflect the old timeline. Check:

- Which read routes require read-your-writes;
- Which consumers need re-seeding or catch-up;
- Which version fences/commit markers apply;
- Cache invalidation and stale-read handling;
- Whether downstreams tolerate duplicate or late events.

**New primary ready** does not mean every read model is consistent.

## 11. Handling Two Data Branches When Split-Brain Is Suspected

### 11.1. Containment Before Reconciliation

When dual writers are suspected:

1. **Engage IC and database/platform/security owners** per severity/policy.
2. Inventory every writer, endpoint, credential, lease, and region capable of writing.
3. Enforce authorized fencing/containment to stop new commits on the invalid branch.
4. Preserve logs, WAL/CDC, snapshots, and transaction IDs from **both branches**.
5. Do not promote additional nodes or run one-way syncs before establishing a system of record.
6. Record the last time each branch could write alongside fencing evidence.
7. Reconcile entity keys, versions, transaction IDs, and side effects.
8. Select reconciliation approaches with data/business owners and dedicated approvals.

### 11.2. Never Default to "Last Write Wins"

Last-write-wins destroys data because:

- Regional clocks skew;
- Timestamps do not represent causal order;
- Two transactions updated an entity with distinct intents;
- One branch triggered external payment capture;
- An older update may carry fields missing from a newer one;
- Deletes and recreates collide on IDs/identities.

Merge rules must follow **business semantics**. Financial ledgers reconcile transaction/entry IDs and balances; inventory follows event sequences and reservation rules; user profiles may need owner-approved field-level merges. Never write generic merge scripts.

### 11.3. Four Data Sets During Reconciliation

| Set | Meaning | Handling |
|---|---|---|
| **Confirmed on authoritative branch** | Verified valid on the system of record | Preserve; never overwrite |
| **Only on old branch** | Present on old primary, unseen on new primary | Check ACKs, commits, business intent, and side effects |
| **Only on new branch** | Created on promoted candidate post-switch | Verify source; avoid blind deletion |
| **Conflict / unknown** | Same key with differing versions/values, or lacking evidence | Quarantine / owner review per policy; never auto-merge |

The **verified unaffected** set also requires coverage proof; never derive it as the complement of discovered mismatches when logs are incomplete.

## 12. Failback and Rejoining the Old Primary

### 12.1. An Old Primary Never Auto-Becomes Valid Again

Post-failover, the old node may:

- Hold transactions absent from the new primary;
- Sit on an old timeline/epoch;
- Retain valid credentials or client connections;
- Hold unsynced local writes;
- Have experienced schema/config edits while isolated;
- Retain unresolved filesystem or storage faults.

Simply turning it back on as writable can re-trigger split-brain. **Rejoining as a replica** and **failing back to primary** are two separate decisions.

### 12.2. Pre-Rejoin Gates

- Write authority on the old node identified and fenced.
- Snapshots, logs, and transaction evidence preserved.
- Data owner designated the authoritative branch and conflict resolution plan.
- Timeline-appropriate re-seed/recovery method approved by DBA/platform.
- New replica follows the right primary/epoch and catches up to the required consistency point.
- Clients, proxies, background jobs, and secrets cannot route writes to the old node.
- Replication, read routes, capacity, backups, and monitoring verified.

### 12.3. Planned Failback

Failback should normally be a **planned switchover** after the old node becomes a reliable replica, allowing draining, syncing, fencing, and verified role transfer. Never fail back merely to make topology "look pretty like before"; benefits must outweigh risks and downtime.

## 13. Incident Command: Authority, Roles, and Decisions

### 13.1. Role Matrix

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Severity/priority, impact, coordination, delegated approvals, update cadence |
| **Database/Replication Lead** | Candidate health, LSNs/timelines, sync modes, RPO, data integrity, reconciliation |
| **Platform/Consensus Owner** | Quorum, leases, epochs, fencing, leader election, control plane |
| **Network/Traffic Owner** | Partitions, DNS, proxies, routes, connection pools, client reachability |
| **Application Owner** | Retries/idempotency, in-flight transactions, client behavior, user journeys |
| **Data/Business Owner** | System of record, invariants, transaction ACKs, conflict resolution, business impact |
| **Security/Privacy Owner** | Wrong permissions, data exposure, credentials, security processes |
| **Communications Lead / Scribe** | Decision log, timeline, stakeholder updates, unknowns, handoffs |

CLI privileges do not grant authority to **promote, fence, or accept data loss**. Technical access, decision authority, and business-risk acceptance must stay separated.

### 13.2. Emergency Authorization

Some organizations allow emergency authority to fence writers or switch modes when normal approval latency would worsen harm. Use only when:

- Policy clearly specifies conditions and scope;
- Operator holds valid pre-granted privileges;
- Actions are verifiable and audited;
- Authorized owners/backups are notified;
- Post-incident review and privilege revocation occur.

If lacking proper emergency authority, escalate to secondary/manager-on-call. Never infer permission from machine login access.

### 13.3. Minimum Decision Log

Every critical decision must record:

- Confirmed facts, hypotheses, and evidentiary sources;
- Topology, candidate, timeline/epoch, and transaction window;
- Evaluated options and trade-offs across availability, RPO, and correctness;
- Proposer, approver, and operator;
- Fencing evidence and post-action writer state;
- Transaction IDs needing reconciliation;
- Next review time, stop conditions, and re-escalation triggers.

## 14. Eight Scenarios for Failover Decision Practice

### Scenario A — Primary Unresponsive from One Region Yet Active in Another

**Observation:** Region A cannot reach the primary; Region B still commits transactions; a Region A replica is promotable.

**Classification:** Likely a network partition, not a cluster-wide primary failure.

**Decision:** Verify leader/quorum and Region B write activity; never promote solely because Region A timed out. If forced to switch, fence the old writer and confirm write authority.

**Recovery:** Single writer, unified regional routes, zero duplicate or diverged transactions.

### Scenario B — Standby Has Small Lag Yet Lacks an ACKed Transaction

**Observation:** Candidate trails by just a few KB of WAL, yet that gap holds an ACKed payment commit.

**Classification:** Severe RPO risk despite tiny byte lag.

**Decision:** Check transaction IDs, sync/async semantics, archives, and independent sources; IC/approver accept trade-off if commit cannot be recovered.

**Recovery:** Payment verified/reconciled, balances and side effects accurate, RPO decision logged.

### Scenario C — Both Nodes Accept Writes After Network Partition

**Observation:** Old primary and promoted node both report writable; the same order ID holds two differing versions.

**Classification:** Split-brain with active data divergence.

**Decision:** Fence invalid branch per authority, preserve evidence from both branches, block auto-merging, and establish system of record via transaction/business semantics.

**Recovery:** Conflicts resolved with owner approval, single writer, downstreams reconciled.

### Scenario D — Control Plane Loses Quorum While One Node Can Still Write

**Observation:** One region maintains direct DB access while control plane lacks quorum to elect a new leader.

**Classification:** Authority/consensus uncertainty.

**Decision:** Do not force-promote candidates or allow dual writes. Enter designed safe mode, escalate to platform owners, and verify storage-level fencing.

**Recovery:** Valid quorum/leader state, proven fencing, user journeys reopened per policy.

### Scenario E — Primary Storage Fails Before Standby Finishes Replaying

**Observation:** Primary logs I/O errors; candidate is healthy yet replay trails last known source position.

**Classification:** Availability outage plus durability risk.

**Decision:** Preserve primary/backups/logs if reachable, check candidate lineage, RPO, and transaction IDs; never restart/fail over blindly.

**Recovery:** Candidate promoted under authorized decision; missing transactions reconciled, old primary isolated and properly rejoined.

### Scenario F — DNS Updated Yet Old Workers Keep Writing to Old Primary

**Observation:** New API pods hit the candidate, while cron workers with static connection strings still write to the old node.

**Classification:** Incomplete fencing/routing; split-brain hazard.

**Decision:** Inventory all writers/credentials/routes and enforce fencing at commit points or trusted infrastructure rather than relying on DNS.

**Recovery:** Audits confirm zero commits on old branch, workers routed properly, pending transactions resolved.

### Scenario G — Client Retries Post-Failover Create Duplicates

**Observation:** Requests timed out pre-switch; clients retried against the new primary, creating duplicate orders/payments.

**Classification:** Uncertain commit + idempotency failure.

**Decision:** Throttle retries per policy, reconcile transaction IDs / payment partners / outboxes, apply approved repairs—never delete duplicates without business owners.

**Recovery:** One valid outcome per business intent, matching money/orders/partners, protected retries.

### Scenario H — Premature Failback Creates a New Branch on Old Primary

**Observation:** Old node re-enabled for writes to relieve load after candidate took over; nodes sit on different timelines.

**Classification:** Unsafe rejoin/failback.

**Decision:** Stop further role shifts, fence old node, preserve logs, route it through approved re-seed/rejoin steps.

**Recovery:** Old node serves as a valid replica on the current lineage; failback happens only via planned switchover with sync gates.

## 15. Communication: State Consistency Risks and Unknowns Clearly

### 15.1. Phrasing

| Avoid Saying | Say Instead |
|---|---|
| "Primary is dead" when one region drops | "Some network paths cannot reach the primary; writer status from other regions is under verification" |
| "Replica healthy, tiny lag so zero loss" | "Candidate progress is close to last observed source; verifying ACKed commits and RPO prior to decision" |
| "Failover done, everything is safe" | "New primary is serving; verifying old-writer fencing, transaction consistency, and downstream alignment" |
| "DNS switched so split-brain is impossible" | "Routing updated; verifying workers, pools, and direct write paths" |
| "Retry all timed-out requests" | "Some requests may have committed; reconciling by transaction/idempotency key before retrying" |
| "Failback ended the incident" | "Old node rejoining per procedure; correctness and stability remain under verification" |

### 15.2. Incident Update Template

> **10:18 ICT — INC-FAILOVER-EXAMPLE — Mitigating**
>
> **Confirmed:** A subset of Region A clients cannot reach the primary. Candidate B's replication progress trails the last observed source point; insufficient proof that all ACKed transactions reside on the candidate.
>
> **Risks:** Independent writes across both regions risk split-brain; promoting early risks missing transactions.
>
> **Actions:** Platform owner verifying quorum/leases/fencing; DBA checking timelines and commit evidence; app owner blocking unsafe retries; data owner preparing reconciliation.
>
> **Decision:** Holding broad writes on candidate until authority/fencing gates verify or an authorized emergency decision logs explicit trade-offs.
>
> **Next update:** After determining writer status and at-risk transaction scope.

### 15.3. Customer Communications

State affected journeys, regions/scope, any degraded mode, whether users should avoid retrying sensitive actions per business-approved guidance, and next update time. Never claim zero data loss before completing reconciliation.

## 16. Incident Record Template and Runbook Gates

### 16.1. Illustrative YAML

Training example only—not a production schema or control config:

```yaml
incident_id: INC-FAILOVER-CONSISTENCY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating

impact:
  affected_journey: checkout
  affected_regions: [region-a]
  confirmed_user_impact: "Some requests failing to reach primary"
  data_loss_status: unknown
  peak_severity: "Per policy"

topology:
  old_primary: primary-a
  candidate: standby-b
  replication_mode: asynchronous
  old_primary_reachable_from_all_regions: unknown
  candidate_timeline: "Verifying"
  old_primary_epoch: "Verifying"
  candidate_epoch: "Verifying"

consistency:
  sent_lsn: "Evidence reference"
  write_lsn: "Evidence reference"
  flush_lsn: "Evidence reference"
  replay_lsn: "Evidence reference"
  acknowledged_transactions: "Reconciling"
  potential_missing_commits: unknown
  source_of_truth: "Not yet declared"

authority:
  quorum_state: unknown
  lease_state: unknown
  fencing_enforced: false
  old_writer_isolated: false
  promotion_authorized: false

decision:
  incident_commander: ic-oncall
  database_owner: db-oncall
  platform_owner: platform-oncall
  business_owner: payments-owner
  chosen_path: "Containment and authority verification"
  approval_reference: pending
  next_review: "After fencing and RPO evidence arrives"

recovery:
  single_writer_verified: pending
  acknowledged_commits_reconciled: pending
  retry_idempotency_verified: pending
  read_write_journeys_pass: pending
  downstream_consistency_pass: pending
  old_primary_rejoin_plan: pending
```

Never enter `false` just because evidence is missing; use `unknown`/`pending` to preserve accurate certainty. Real records require absolute timestamps, evidence IDs, approvers, and proper access controls.

### 16.2. Decision Gate Pseudocode

```text
impact = assess_user_and_business_harm()
topology = inspect_roles_membership_routes_and_timelines()

if primary_is_unreachable_from_one_path:
    verify_other_paths_and_control_plane()
    do_not_assume_primary_is_stopped()

if split_brain_is_possible:
    request_authorized_fencing()
    preserve_both_branches_and_transaction_evidence()

candidate = evaluate_candidate_lineage_replay_and_capacity()

if not old_writer_fenced:
    keep_writes_restricted_under_approved_policy()
elif candidate_has_unresolved_acknowledged_commit_risk:
    quantify_rpo_and_request_authorized_tradeoff()
else:
    obtain_promotion_approval()
    execute_platform_specific_runbook()

after_role_change:
    verify_single_writer_and_client_routes()
    reconcile_uncertain_commits_and_side_effects()
    verify_user_journeys_and_data_invariants()

record_decisions_peak_severity_unknowns_and_next_review()
```

This pseudocode runs no promotion, fencing, or DML. Actual steps must come from tested platform/DB runbooks.

## 17. Verifying Recovery Post-Failover

### 17.1. Required Gates

| Gate | Evidence | Insufficient |
|---|---|---|
| **G1 — Single writer** | Audits/control plane and fencing prove one valid writer | DNS points to one endpoint |
| **G2 — Candidate consistency** | Lineage, timeline, replication progress, and commit set assessed | Higher LSN than another node |
| **G3 — Durability/RPO** | ACKed commits reconciled, or gaps backed by approved business decision | Lag metric near 0 |
| **G4 — Client routing** | Apps, proxies, workers, jobs, regions route properly | New API pods Ready |
| **G5 — Idempotency/retries** | Uncertain requests created zero duplicates; payment/outbox/partner states match | Clients stopped timing out |
| **G6 — Data correctness** | Keys/versions/invariants, split-brain conflicts, and downstreams reconciled | Green DB health check |
| **G7 — Stability** | Capacity, replication, backups, monitoring, and user journeys stable over proper window | Just promoted and one query passed |
| **G8 — Old primary handling** | Old node isolated or rejoined on right lineage without stale write rights | Old node restarted |

### 17.2. Re-Escalation Triggers

- New commits detected on the old primary post-promotion;
- Quorum/lease/fencing loses reliability or epochs diverge;
- Candidate shows unexpected mismatches or missing ACKed transactions;
- Duplicate payments/orders or inconsistent side effects;
- Downstream replicas/CDC continue lagging or failing applies;
- Client regions still route to the old writer;
- Backups/PITR cannot recover as planned;
- Telemetry loses freshness or coverage needed to prove state.

Preserve **peak severity** and timeline per policy. Lower current impact only after data and user gates pass, never merely because failover automation returned success.

## 18. Drills and Blameless Postmortems

### 18.1. Six Tabletop Exercises

**Exercise A — Network Partition While Primary Still Writes.** One region disconnects while another keeps transacting. Determine leadership, quorum, fencing, and avoid split-brain promotion.

**Exercise B — Async Standby Lacks ACKed Commit.** Candidate trails by one critical payment transaction. Assess RPO, recovery sources, trade-off authority, and reconciliation.

**Exercise C — DNS Switched Yet Legacy Workers Still Connected.** APIs hit the new primary while crons write to the old node. Inventory writers, verify commit-point fencing, and prevent duplicates.

**Exercise D — Both Branches Hold Same Key with Different Values.** Preserve both branches, classify conflicts, and design business-semantic merge rules—never last-write-wins.

**Exercise E — Failover Automation Races Manual Action.** Control plane elects a leader while an operator promotes another node. Handle authority, decision logs, and race prevention.

**Exercise F — Premature Failback.** Old primary returns on a differing timeline. Design rejoin, re-seed, replication, and planned switchover gates.

Evaluate on **topology accuracy, consistency reasoning, fencing, RPO, decision authority, data preservation, and communication**.

### 18.2. Postmortem Questions

- Why was one broken network path mistaken for a dead primary?
- Were quorum/lease/epoch and fencing observable, tested, and documented?
- Were non-primary writers present: jobs, workers, credentials, proxies, or regions?
- Was RPO defined by ACKed commits or merely replication lag?
- Did candidate selection check timelines/lineage and business-critical transactions?
- Did client retries enforce idempotency and handle uncertain commits?
- Could DNS/proxy/session caches be verified post-switch?
- Had failback/rejoin been rehearsed or only written on paper?
- Who held authority to accept data loss and availability/consistency trade-offs?
- Did DBA, platform, network, app, and business teams share one timeline?
- Could monitoring catch dual writers and commits on an old branch?
- Were improvement items assigned owners, deadlines, and acceptance criteria?

Postmortem outputs should drive fencing tests, topology inventories, leader-state alerts, candidate lag/RPO dashboards, uncertain-commit reconciliation, idempotency coverage, client-routing drills, backup/PITR tests, and periodic tabletops. Never blame on-call responders when systems lacked fencing or clear policies.

## 19. Safe Failover Decision Checklist

- [ ] Identified **user impact, current/peak severity, and critical journeys**.
- [ ] Distinguished **emergency failover, planned switchover, primary restart/recovery, and failback**.
- [ ] Maintained **topology and inventory** of primary, candidates, quorum, leases, routes, writers, CDC, and backups.
- [ ] Verified whether the primary actually stopped writing or merely became unreachable from one path.
- [ ] Checked **quorum, leader identity, epoch/term/lease, and fencing enforcement**.
- [ ] Never treated DNS flips, pod stops, or ping timeouts as fencing evidence.
- [ ] Verified candidate **lineage/timeline**, receive/write/flush/replay, and capacity.
- [ ] Understood **sync/async/quorum commit semantics** active when transactions were ACKed.
- [ ] Identified **ACKed commits, uncertain commits, potential loss window, and RPO**.
- [ ] Never decided failover solely from byte gaps or a higher LSN.
- [ ] Established authorized **approver, operator, verifier, and decision log**.
- [ ] If split-brain suspected, preserved both branches and blocked invalid writers.
- [ ] Built complete rerouting plans for clients, proxies, DNS, jobs, and background workers.
- [ ] Enforced idempotency, retry limits, and reconciliation before retrying sensitive actions.
- [ ] Post-promote verified **single writer, read/write journeys, data invariants, and downstreams**.
- [ ] Reconciled ACKed transactions, payment/partner side effects, and business conflicts.
- [ ] Isolated old primary or rejoined on valid lineage without stale write access.
- [ ] Documented clear **RPO/RTO, residual risks, recovery gates, and re-escalation triggers**.
- [ ] Communications separate **confirmed, at-risk, and unknown** with next update times.
- [ ] Postmortem assigns owners/deadlines for fencing, monitoring, idempotency, rejoin, and drills.

**Remember:** Failover is safe only when the team knows **who holds write authority, which commits the candidate contains, whether the old writer is fenced, and which data needs reconciliation**. When a single writer cannot be proven, never let DNS or ad-hoc promotion pick the system of record. Preserve both branches, understand RPO and ACKed commits, transfer roles under authority, and verify users can read and write accurately before declaring recovery.
