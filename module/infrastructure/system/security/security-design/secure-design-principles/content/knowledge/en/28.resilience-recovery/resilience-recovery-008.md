# Recovery Point and Recovery Time

A SaaS platform processes orders for multiple enterprises. At 10:15, the primary data region suffers an outage. Operations fails over to the standby region and restores service at 10:52; the latest confirmed transaction data in the standby region reaches 10:12. Many see "the service is running again" and declare victory. Yet two separate questions remain: **how long did the service take to recover**, and **which changes confirmed before the outage are missing from the recovered state**?

With an outage starting at 10:15, safely regaining serving capability at 10:52 represents a **37-minute** downtime in this example. Data reaching only 10:12 shows **roughly three minutes of pre-outage data at risk of loss**, assuming that is truly the latest consistent recovery point. These two measurements drive two distinct classes of architectural decisions:

- **RTO (Recovery Time Objective):** maximum target outage duration before service capability is restored to a defined level.
- **RPO (Recovery Point Objective):** maximum acceptable window of data loss measured in time, typically looking at the gap between fault onset and the latest recoverable consistent data point.

A low RTO does not guarantee a low RPO. Systems can fail over in tens of seconds onto replicas lagging by several minutes; conversely, backups may hold nearly complete data yet take hours to restore and verify. A system that recovers rapidly yet returns another tenant's orders, issues duplicate refunds, or skips permission checks **fails secure recovery**.

The lesson **"Recovery Point and Recovery Time"** belongs to the **Resilience and Recovery** chapter of the **Secure Design Principles** module. It focuses on turning **availability** requirements into measurable objectives while protecting **confidentiality and integrity** via trust-boundary analysis, least privilege, secure defaults, defense in depth, fail secure, and pre-deployment architecture reviews.

After completing this lesson, you can define RPO/RTO per service and data class, map dependencies dictating recovery time, evaluate backup/PITR/replication/failover, design consistent multi-component recovery, analyze ransomware and KMS key loss, verify metrics via game days, and capture decisions in ADRs.

## 1. Fundamental Definitions: RPO and RTO

**Recovery Point Objective (RPO)** is the **maximum acceptable age of recovered data** for a business-defined outage scenario. It is expressed in units of time—for example, at most five minutes of confirmed pre-outage data may remain unrecovered.

**Recovery Time Objective (RTO)** is the **maximum target duration to restore a serving capability after disruption**. For example, an internal authentication function must resume serving valid users within 30 minutes.

Both targets are meaningful only when specified unambiguously:

1. **Which fault:** node loss, AZ loss, region loss, logical data corruption, or ransomware?
2. **Which scope:** API, payment capability, user data, permissions, audits, or the entire product?
3. **Start time:** when the service stopped meeting its contract, not when someone read an alert.
4. **End time:** what level of service must work, and which checks must pass?
5. **Which data counts toward RPO:** received, durably acknowledged, committed, published, or backed up?
6. **Evidence:** restore points, log sequences, operation IDs, event reconciliation, transaction checks, and synthetic good paths.

### 1.1. RPO Is Not a Backup Filename Timestamp

A backup file labeled `10:12` does not prove it holds every transaction committed through 10:12. Check snapshot consistency, WAL/redo logs, sequences/LSNs, and restore integrity. A corrupted or undecryptable backup **is not a usable recovery point**.

### 1.2. RTO Is Not Server Boot Time

A database instance in `RUNNING` state does not prove the API can authenticate users, enforce policies, reach KMS, commit valid writes, and return accurate data. **Recovery time ends at verified business restoration**, not simply when infrastructure lights up green.

### 1.3. RPO/RTO Are Objectives, Not Automatic Guarantees

These metrics are **objectives**. Achieving them must be backed by architecture, operational budgets, restore tests, monitoring, and evidence from incidents/drills. Never cite a slide deck number as proof of compliance.

## 2. Timeline Illustration

~~~mermaid
flowchart LR
    A["10:12: Last consistent recovery point"]
    B["10:15: Outage begins"]
    C["10:22: Detection / response triggered"]
    D["10:32: Standby provisioned"]
    E["10:43: Data restored and reconciled"]
    F["10:52: Service verified usable"]
    A -->|"3 minutes of pre-fault data-loss risk"| B
    B --> C --> D --> E --> F
~~~

In this hypothetical example, given verified recovered state at 10:12 and business disruption from 10:15 to 10:52:

- **Pre-incident data-loss risk window:** 10:15 − 10:12 = 3 minutes.
- **Service unavailability window:** 10:52 − 10:15 = 37 minutes.
- **Detection time:** 10:22 − 10:15 = 7 minutes; **included inside recovery time**, never excluded arbitrarily.
- **Exact lost transaction count cannot be deduced from three minutes alone**; you must count acknowledged commits absent from the recovered state.

This example excludes writes accepted between 10:15 and 10:52 via still-live entry points. If partitioned writers or active traffic persisted during recovery, **reconcile those changes** and define explicit cutover rules rather than assuming post-10:15 data never existed.

### 2.1. Formulas and Usage Limits

For an incident at $t_f$ and the latest recoverable consistent checkpoint $t_r$ on the same trusted timeline:

\[
\operatorname{PotentialDataLossWindow}=\max(0,t_f-t_r).
\]

If the service is unavailable from $t_{\mathrm{down}}$ until verified restoration at $t_{\mathrm{usable}}$:

\[
\operatorname{ObservedRecoveryTime}=t_{\mathrm{usable}}-t_{\mathrm{down}}.
\]

This is a **conceptual framework**; multi-writer systems or skewed clocks require transaction IDs, LSN/sequences, and reconciliation rather than relying on timestamp subtraction alone as final proof. RPO measures **recoverable authoritative state**; RTO measures **business service**.

### 2.2. Do Not Conflate Milestones

- **Incident detected:** alert or human spots an issue.
- **Incident declared:** operations confirms and invokes the runbook.
- **Restore started:** technical execution begins.
- **Infrastructure ready:** nodes, databases, and networks are running.
- **Service technically reachable:** basic health probes succeed.
- **Service safe and usable:** business actions confirmed accurate with proper permissions.
- **Backlog fully caught up:** jobs/events/reconciliation converge; this may follow RTO if the contract permits controlled degraded states.

Document which **RTO end milestone** applies and how unrecovered capabilities are communicated.

## 3. Commonly Confused Metrics

| Metric | Meaning | What Can It Measure? | Cannot Substitute For |
|---|---|---|---|
| **RPO** | Maximum acceptable data loss measured in time. | Latest verified consistent recovery point for a fault. | RTO, count of corrupted records. |
| **RTO** | Maximum duration to restore a defined capability. | Downtime until verified usable service. | Amount of lost data. |
| **Observed RPO / data gap** | Actual or proven upper-bound data loss window. | Comparing commit logs against recovered state. | Target RPO without defining fault semantics. |
| **Observed recovery time** | Actual duration taken to recover. | Incident timeline and synthetic checks. | Target RTO across all fault classes. |
| **MTTR** | Mean time to repair/recover per measurement convention. | Average across a set of incidents. | Recovery bound for an individual incident. |
| **MTTD** | Mean time to detect. | Fault onset to detection. | RTO; detection is typically part of RTO. |
| **SLO availability** | Percentage of time/requests meeting targets. | Successful requests / burn rate. | Recovery point integrity. |
| **Backup retention** | How long copies are kept. | Days/tiers of copies. | Backup frequency, recoverability, RPO. |
| **Replication lag** | Delay between source and replica. | Bytes/seconds/log progress. | Verified worst-case RPO without extra guarantees. |
| **Data durability** | Likelihood written data survives faults per contract. | Ack semantics, replication/quorum, checks. | RTO or application recoverability. |
| **MTPD/MAO** | Maximum tolerable period of disruption in BIA context. | Business impact over time. | RTO, which BIA usually sets tighter than MTPD. |

### 3.1. Hourly Backups Do Not Guarantee a One-Hour RPO Everywhere

With backups at 09:00, 10:00, and 11:00, if the 10:00 snapshot is corrupt, 09:00 becomes the usable point. If decryption keys are lost, none restore despite multiple files. If malicious deletes replicated to online backups, an immutable/clean pre-intrusion copy is needed. **Measure actual RPO on usable, trustworthy points—not ideal cron schedules.**

### 3.2. Low Normal Replica Lag Does Not Guarantee RPO

A 2-second lag in steady state does not preclude replication stalling 20 minutes before region failure. RPO must consider **worst-case lag, acknowledgment semantics, monitoring, failure domains, and correlated failures**.

### 3.3. Good Averages Do Not Cover Tail Scenarios

A system with a 10-minute MTTR can still suffer a 4-hour outage. Validate RTO per fault class and declared assurance tier; never cite averages as proof every incident stays under RTO.

## 4. Business Impact Analysis: Who Decides RPO and RTO?

RPO/RTO should not be picked merely because a config is "easy." **Business impact analysis (BIA)** quantifies impact over outage duration and lost data to set justifiable targets.

Sample questions:

- If 30 minutes of confirmed orders are lost, how are customers compensated or reconciled?
- If dashboards lag 2 hours while transactions stay accurate, what is the business impact?
- If users cannot log in for 15 minutes, which service obligations break?
- If an approval record is lost, can a payment command still execute validly?
- If logs recover with missing historical audits, do compliance/audit obligations fail?
- If enterprise tenants pay for tighter SLAs, can we **genuinely separate fault domains** to deliver them?

### 4.1. Illustrative Tiered Targets, Not Standard Benchmarks

| System Component | Illustrative RPO | Illustrative RTO | Rationale / Notes |
|---|---:|---:|---|
| **Confirmed payment ledger** | Near 0 or 0 per approved failure model. | 30 minutes. | Losing acknowledged transactions is severe; external providers still need reconciliation. |
| **Account/permission changes** | 1 minute. | 30 minutes. | Stale roles risk wrong access; preserve revoke semantics. |
| **Order state** | 5 minutes. | 60 minutes. | Event/outbox enables reconciliation and recovery. |
| **Document metadata/versions** | 5 minutes. | 2 hours. | Must align with object versions and permissions. |
| **Rebuildable analytics aggregates** | 24 hours. | 8 hours. | Can rebuild from authoritative sources. |
| **Notification queue** | 15 minutes. | 4 hours. | TTL/duplicate guards prevent out-of-policy resends. |
| **Public static docs** | 24 hours. | 2 hours. | Version-controlled CDN/sources. |

**All figures are hypothetical for analytical learning**, not universal SLAs or recommendations. "RPO = 0" must state which fault classes and which **acknowledged data** are protected; across global sync systems, it imposes substantial availability and latency trade-offs.

### 4.2. Shared Ownership Between Business and Technical Owners

Business owners define acceptable impact; Security/Privacy define non-negotiable integrity/confidentiality bounds; Engineering/SRE/Database/Platform assess technical feasibility and cost; Compliance/Legal specify data/regional obligations.

### 4.3. Never "Improve" RTO by Dropping Controls

Claiming a fast RTO by disabling MFA, accepting any certificate, skipping authorization, or leaking cross-tenant data is invalid. Recovery must cross a **safe-serving threshold**, not superficial availability.

## 5. Per-Operation and Per-Data-Class RPO/RTO, Not One Number for the Whole Product

A product spans multiple **recovery units**. Login APIs, payments, document exports, and analytics have different requirements.

### 5.1. What to Classify

- **Authoritative transactional state:** balances, orders, approvals, permissions, payment IDs.
- **Rebuildable derived state:** search indexes, caches, aggregates, recommendation features.
- **Asynchronous in-flight state:** job registries, outboxes, broker offsets, leases, DLQs.
- **External side effects:** provider charges/refunds/shipments, emails, webhook deliveries.
- **Security-critical metadata:** encryption keys, identity trust anchors, IAM policies, audits, and revocation states.
- **Large immutable objects:** documents, media, backups, signed revisions.
- **Configuration/control plane:** deployment artifacts, secrets, DNS, routing, schema migrations.

### 5.2. Recovery Unit vs. Failure Domain

One shared database may hold both payment ledgers and analytics metadata—different objectives sharing a single failure domain. If business demands near-zero payment RPO while analytics tolerates 24 hours, **separate storage/replication/recovery architectures** may be needed rather than treating one DB snapshot as one unit.

### 5.3. "Rebuildable" Still Needs Bounds and Access Controls

Search indexes can rebuild yet still need authoritative sources, CPU/bandwidth, and build time. While rebuilding, never let workers read cross-tenant data or publish public indexes. Search RPO can relax only if stale queries do not leak revoked data; indexes holding permissions or sensitive snippets are not harmless caches.

## 6. Dependency Analysis Determines RTO

A user journey's recovery time depends on every component **required to serve safely**, not only one database.

~~~mermaid
flowchart TD
    A["Declare incident / identify fault"]
    B["Restore network, DNS, ingress"]
    C["Verify identity, IAM, certificate trust"]
    D["Restore KMS/secret access"]
    E["Restore DB + transaction state"]
    F["Restore app/workload deployment"]
    G["Replay outbox/events safely"]
    H["Reconcile external provider outcomes"]
    I["Validate tenant, authz, data integrity"]
    J["Cut over traffic + verify user good path"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
~~~

This depicts **an illustrative logical order**, not strictly sequential execution. Steps can run in parallel, yet certain dependencies form a mandatory **critical path**: if backups are encrypted and KMS keys remain unrestored, database recovery is incomplete in business terms.

### 6.1. Timing Model

An analytical decomposition:

\[
T_{\mathrm{recovery}} =
T_{\mathrm{detect}} +
T_{\mathrm{decide}} +
T_{\mathrm{provision}} +
T_{\mathrm{restore}} +
T_{\mathrm{reconcile}} +
T_{\mathrm{validate}} +
T_{\mathrm{cutover}}.
\]

This sums **hypothetical non-overlapping critical-path phases**. In practice, steps overlap, so never add them mechanically. **RTO still starts at service disruption**, not by default when an incident is formally declared.

### 6.2. Dependencies Can Recover While the Product Has Not

- DB healthy yet IdP/KMS unavailable: cannot authenticate or decrypt.
- App pods ready yet broker backlogs or outbox stalled: jobs cannot complete.
- Object storage ready yet signed URL permissions wrong: files cannot download safely.
- Region B reachable yet tenant/account mappings wrong: cross-tenant risk.
- Health check 200 yet `UNKNOWN_OUTCOME` provider transactions remain unreconciled: unsafe to reopen new writes for that operation class.

### 6.3. Some Capabilities May Return Earlier

Public pages and verified read-only views can reopen while write transactions stay blocked. **Partial recovery** works well when `DEGRADED`/`READ_ONLY` modes are explicitly declared and not misrepresented as full recovery.

## 7. RPO via Backups, Snapshots, and Point-in-Time Recovery

### 7.1. Full, Incremental, Differential, and Log-Based

- **Full backup:** complete copy at a technology-consistent point.
- **Incremental:** changes since the prior baseline point; restore requires an unbroken chain.
- **Differential:** changes relative to the last full backup per product semantics.
- **Snapshot:** storage/database image; verify whether application-consistent or solely crash-consistent.
- **WAL/redo/binlog/archive:** change logs enabling **point-in-time recovery (PITR)** when captured and retained consistently.

Technical names alone do not guarantee RPO. They rely on consistency, retention, write ordering, encryption, versions, and **replayability**.

### 7.2. PITR Example

~~~text
Full backup consistent point:       01:00
Archived transaction logs through:  10:14:30
Incident begins:                    10:15:00

If backup + entire log chain are valid, uncorrupted,
and replay cleanly to 10:14:30,
the pre-incident data-loss risk window is ~30 seconds.

Yet if the log archive store or decryption key fails:
  the usable recovery point may be much older.

Never assume ~30 seconds without testing restore and verification.
~~~

### 7.3. Crash-Consistent Does Not Mean Application-Consistent

A volume snapshot of an active DB needs DB crash recovery, WAL replay, and flush guarantees. Snapshots across **multiple volumes/services at slightly different timestamps** can leave inconsistent business state. Use coordinated snapshots, engine-aware backups, or replay/reconciliation by operation ID.

### 7.4. PITR Does Not Auto-Detect Clean State

If an attacker corrupted data at 09:00 and it was noticed at 10:15, restoring to 10:14 preserves the corruption. Find the **last known good point** using forensics and immutable backups—sometimes accepting a wider RPO to protect integrity.

### 7.5. Schedule Backups Around the Worst Gap

An "every 15 minutes" job does not guarantee completion every 15 minutes. Monitor **age of last verified restorable point**, job durations, gaps, archive lag, integrity errors, and restoreability within RTO.

## 8. Replication and Failover: RPO–Latency–Availability Trade-Offs

### 8.1. Asynchronous Replication

Primary acknowledges commits before remote replicas receive all data. Benefit: lower write latency than synchronous cross-region writes; trade-off: **replicas may lack acknowledged writes if the primary dies**.

### 8.2. Synchronous Replication

Commits acknowledge only after achieving durability across sufficient replicas/quorum. This can reduce or eliminate lost acknowledged writes **under assumed failure domains**, yet increases latency and can stall writes if quorum is lost or networks partition.

**Never assume every setting labeled "synchronous" guarantees RPO=0 against disasters, corruption, admin mistakes, or total quorum loss.** Understand write acks, `fsync`/storage durability, quorum placement, and failure models.

### 8.3. Architecture Comparison

| Approach | Achievable RPO Under Conditions | Achievable RTO Under Conditions | Primary Trade-Offs |
|---|---|---|---|
| **Periodic single-region backups** | Depends on last restorable backup. | Provisioning and restores can take long. | Simpler/cheaper; larger data loss and downtime. |
| **Backup + continuous log archive/PITR** | Can be small if log archive is durable/clean. | Restores and log replay take time. | Requires managing log chains, keys, and retention. |
| **Async cross-AZ/region replica** | Window of lost acknowledged writes exists. | Promotion/failover can be fast if orchestrated. | Lag and split-brain/fencing. |
| **Sync/quorum replica** | Protects acknowledged writes under defined faults. | Failover requires quorum and verification. | Higher latency, lower write availability under partitions. |
| **Active-active/multi-writer** | Depends on conflict model and commit semantics. | Reads can shift fast. | Complex conflict resolution, ordering, ownership, and integrity. |
| **Immutable offline/cross-account backups** | Depends on latest clean retained copy. | Restores/verification usually take longer. | Strongest defense against logical corruption/ransomware within control bounds. |

### 8.4. Replication Does Not Replace Backups

An accidental `DELETE`, DB-credential ransomware, or app bug **replicates immediately** to replicas. Independent/immutable backups with separate permissions preserve a path back to clean state, even at higher actual RTO/RPO.

### 8.5. Single Writer vs. Multi-Writer

Secondary regions can serve reads, yet must not accept writes until authoritative primary ownership and fencing are established. Two-writer split-brain causes duplicate IDs, dropped authorization updates, and overwritten transactions. Fast RTO never justifies invalid state.

## 9. User-Viewed RPO: Acknowledged Work Must Not Silently Vanish

Returning `201 Created` or `202 Accepted` establishes a **business commitment** that the request was durably captured. Returning success before durable persistence risks "vanishing" accepted work if the process crashes.

### 9.1. Distinguishing Receive, Validate, Accept, and Commit

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant DB as Authoritative DB
    participant O as Transactional outbox
    participant Q as Broker
    U->>A: POST order, idempotency-key=op-42
    A->>A: Verify actor, tenant, domain invariants
    A->>DB: Persist order with stable operation ID
    DB->>O: Persist event in same transaction
    DB-->>A: Durable commit acknowledged
    A-->>U: 201 / accepted reference
    O->>Q: Publish event asynchronously, retried safely
~~~

This illustrates the contract. If requests acknowledge before durability, **do not claim zero-loss RPO for acknowledged orders**. If the DB committed while the response dropped, the client sees an error even though the operation exists; idempotency lookups handle safe retries.

### 9.2. Time-Based RPO Alone Misses Criticality

Two minutes of lost telemetry differs from two minutes of lost banking ledgers. Pair RPO with **data criticality, acknowledgment semantics, replay sources, legal obligations, and manual reconciliation costs**. For sensitive transactions, add an explicit invariant: "zero acknowledged ledger entries lost under failure model X."

### 9.3. External Partner Orders

Partners may keep sending webhooks during a primary region outage. During recovery, reconcile partner events **acknowledged/recorded by providers** against internal state rather than restoring the DB and discarding external side effects.

## 10. User-Viewed RTO: Defining "Recovered"

No single recovery milestone fits every product.

### 10.1. Multi-Tier Recovery Readiness

| Tier | Example Check | Why Insufficient Alone |
|---|---|---|
| **Infrastructure ready** | Nodes/DB pods running, health endpoint live. | Business dependencies may still be missing. |
| **Identity ready** | Valid users and workloads authenticate safely. | Does not prove policy/tenant/resource enforcement. |
| **Data ready** | DB consistent, keys reachable, schema valid. | Does not verify jobs or provider ledgers. |
| **Application ready** | Requests/good paths succeed. | Could apply to one tenant only or read-only only. |
| **Security ready** | Authz, audit, KMS, TLS, tenant isolation PASS. | Backlog and unknown outcomes still unassessed. |
| **Business usable** | Committed operations execute with accurate state. | Must define degraded allowances and SLAs. |

### 10.2. Synthetic Transactions Must Not Bypass Controls

A health probe using a privileged admin token bypassing policies can return 200 while real users cannot log in. Run **synthetic good paths under least-privilege principals**, exact tenants, and controlled fixtures—paired with negative cross-tenant probes to catch fail-open bugs.

### 10.3. Conditional Recovery in Degraded Mode

If payment reads are verified while refund writes stay blocked on `UNKNOWN` provider outcomes, publish **read-only recovery** with an exact timestamp while refund write RTO remains open. Never lump disparate operation classes into one unstated number.

## 11. RPO/RTO for Event-Driven and Outbox Architectures

Event-driven workflows span databases, outboxes, dispatchers, brokers, consumers, DLQs, and providers. Restoring components to mismatched timestamps creates **gaps or duplicates**.

### 11.1. Event Lag Is Not Data Loss If Durable Sources Survive

If the broker goes offline for 30 minutes while approved jobs and outbox events stay durably saved, events replay upon recovery. That is **processing lag**, not **loss of authoritative state**, assuming `202` contracts and outbox durability hold—though report-generation RTO may still suffer.

### 11.2. Queue Retention and RPO

If broker retention is 1 day while recovery takes 2 days, messages may expire unconsumed. If events/operations can be rebuilt from the authoritative DB, recoverability survives; if the broker was the sole source and messages expired, RPO degrades worse than expected. **Document which store is authoritative.**

### 11.3. Restore Ordering

~~~text
T0: Job J commits in DB + outbox.
T1: Dispatcher publishes event J.
T2: Worker executes J, produces external effect.
T3: DB backup captured before T2.
T4: Region dies, DB restores to T1.
T5: Event J replays.

If job ledger forgot T2's side effect:
  Worker may call provider a second time without idempotency/reconcile.
~~~

Hence **DB RPO alone** does not ensure end-to-end **workflow RPO and integrity**. Stable operation IDs, idempotent consumers, external provider lookups, and state reconciliation are essential.

### 11.4. Outbox Does Not Solve Exactly-Once

An outbox closes the gap between DB transactions and event emission; dispatchers can still republish and consumers can still receive duplicates. Post-restore, **deduplication and state/version guards** become even more critical.

## 12. Recovery Consistency Across Multiple Data Stores

A SaaS may combine a primary DB, object storage, caches, search indexes, and an analytics warehouse—each snapshotted at different times.

### 12.1. Cross-System Consistency

Examples:

- DB metadata records `documentRevision=12` pointing to object key `v12`.
- Restored object storage only holds `v11`.
- Search index still returns snippets from `v12`.
- Authz cache still holds `ALLOW` for a recently revoked user.
- Audit sink recorded finalizing `v12`, absent from DB.

**Every individual dependency can report healthy while the system serves wrong data.**

### 12.2. Causal Recovery Graph

~~~mermaid
flowchart TD
    KEY["Recover identity/trust/KMS"]
    DB["Restore authoritative DB"]
    OBJ["Verify object versions and content digest"]
    JOB["Rebuild/reconcile job and outbox states"]
    EVT["Replay events with idempotency"]
    SEARCH["Rebuild derived indexes/caches"]
    PEP["Recheck authorization and tenant boundaries"]
    OPEN["Controlled traffic cutover"]
    KEY --> DB
    DB --> OBJ
    DB --> JOB
    JOB --> EVT
    OBJ --> PEP
    EVT --> SEARCH
    SEARCH --> PEP
    PEP --> OPEN
~~~

Some steps parallelize; what matters are **business invariants** at traffic-opening gates. If a read-only index is defined as eventual-consistent, background rebuilds may follow; if indexes enforce permissions or private document search, tighten gating.

### 12.3. Recovery Manifest

~~~json
{
  "recoveryRunId": "dr-exercise-184",
  "target": {
    "region": "recovery-region",
    "environment": "isolated-dr"
  },
  "dataPoints": {
    "database": {
      "consistentCheckpointRef": "db-checkpoint-7302",
      "verifiedAt": "example-timestamp"
    },
    "objects": {
      "manifestRef": "object-manifest-12",
      "integrityVerified": true
    },
    "outbox": {
      "replayStartSeq": 71289
    }
  },
  "checksRequired": [
    "identity",
    "tenant-isolation",
    "ledger-reconciliation",
    "authorized-good-path",
    "audit-integrity"
  ]
}
~~~

This is an illustrative template, not a formal schema. Manifests must be created and protected by **authoritative sources**, with manifest/checkpoint edits audited and reviewed. Never treat a self-asserted `integrityVerified=true` flag as proof without signed hashes/results tied to artifacts.

## 13. Ransomware, Accidental Deletion, and Logical Corruption

RPO/RTO after a region outage differs sharply from ransomware or insider deletion.

### 13.1. "Latest Replica" Can Be Dangerous

If attackers hold DB rights and encrypt or alter tables, synchronous/async replicas mirror the damage. Restoring the newest copy recovers **corrupted data**. Identify the **last known good point** and determine time of compromise/contamination.

### 13.2. Cyber Recovery Defense Layers

- **Immutable backups** via native platform mechanisms and retention policies.
- **Separated backup admin accounts/permissions** isolated from production workload/DB accounts.
- **Offline/air-gapped copies when needed** with explicit offline workflows.
- **Relatively independent recovery encryption/key management**, backing up key/rotation metadata.
- **Protected auditing and detection** to pinpoint compromise onset.
- **Restore into isolated environments**, never connecting directly into the production trust domain.
- **Scan, audit configs, check artifact integrity, and rotate compromised credentials** before cutover.
- **Verify business logic**, not only file checksums.

### 13.3. Two Distinct Recovery Timelines

- **Operational recovery:** recovering after server/region failure.
- **Cyber recovery:** finding the clean point, blocking re-entry, restoring keys/trust, validating data and apps.

Never cite a fast AZ-failover RTO as your ransomware RTO. **Fault classes must appear explicitly in targets and tests.**

### 13.4. Backups Are Not Immutable If Attackers Can Delete Them

Object versioning, immutable retention, vault locks, or cross-account copies must be configured and tested for **who can edit policies, delete versions, delete KMS keys, and shorten retention**. A production admin role can wipe recoverability unless administrative domains are separated.

## 14. Recovering Keys, Identities, and Policies

Database backups may be intact yet undecryptable if KMS is down or IAM/policies were damaged. Recovery plans must treat **secrets, trust roots, certificates, policy versions, and workload identities** as core dependencies.

### 14.1. Key Lifecycle and DR

- Which encryption/decryption keys are needed to restore backups?
- Does KMS genuinely support **multi-region/replica keys** for your key type?
- Are key backups/escrow configured per policy with separated custodians?
- Which old key versions are still required for retained backups?
- Is there risk of accidental crypto-shredding upon key deletion?
- If compromised keys must be revoked, how are clean backups restored/re-encrypted?
- Could key metadata or key policies be restored to an outdated version?

### 14.2. Identity and Emergency Access

Break-glass principals may be needed during IdP/federation outages, yet must be **pre-provisioned, minimal-scope accounts with MFA/dual control per policy, bounded TTLs, and independent audits**. Never invent anonymous admin accounts or disable auth at the last minute.

### 14.3. Policy Drift

Restoring an old application version under a new authorization policy, or old IAM roles with a new DB schema, can create bypasses. Recovery artifacts must track **compatible versions of apps, schemas, policies, trust configs, and approved builds**.

### 14.4. Test Negative Paths Post-Restore

Users outside Tenant B must fail to read B's files; staging services must fail to decrypt production data; recovery operators must fail to alter out-of-scope roles/keys. **Recovering with broken permissions is not successful recovery.**

## 15. Multi-Region DR and Standby Architecture Limits

### 15.1. Active-Passive / Warm Standby

A secondary region maintains pre-provisioned infrastructure and synced data awaiting activation. RTO depends on detection, decision, promotion, credentials, DNS/traffic cutover, and verification; RPO depends on replication/backups and consistency points.

### 15.2. Active-Active

Multiple regions serve subsets of operations concurrently, cutting traffic-shift delay while complicating conflict resolution, data ownership, and consistency. **Active-active does not automatically achieve RPO=0** if regions acknowledge local writes asynchronously or allow concurrent updates to the same resource.

### 15.3. Fencing and Single-Writer

If an old primary "wakes up" post-partition, prevent both regions from committing authoritative business state. A fencing token/epoch, leader lease, or write authority must be **enforced at storage/ledgers** and proven in tests.

### 15.4. Regional Data Residency Constraints

Secondary regions may differ in data residency rules, merchant accounts, KMS key scopes, or vendor permissions. Never move personal data into disallowed regions merely to shrink RTO. BIAs and ADRs must align **legal/privacy/tenant obligations** with recovery objectives.

### 15.5. Cost and Complexity

Warm standbys, synchronous multi-region commits, and active-active topologies raise infrastructure cost, latency, replication overhead, testing complexity, and ops burden. Choose based on real business impact, not aspirational "zero downtime" slogans.

## 16. Fail Secure During Recovery: Correct Data Beats Early Traffic

Fast recovery that fails to prove **identity, authorization, confidentiality, and integrity** can inflict greater harm than the original outage.

### 16.1. Fallbacks That Must Be Blocked

| Unrecovered Dependency | Dangerous Fallback | Fail-Secure Behavior |
|---|---|---|
| **IdP/issuer trust** | Trust any `userId` header. | Authenticate only via valid credentials/issuers per approved policy. |
| **PDP/authorization** | Default `ALLOW` for fast login/download. | Block protected actions lacking valid authorization decisions. |
| **KMS/decryption** | Store/read plaintext or hard-coded keys. | Halt key-dependent ops; recover keys per runbook. |
| **Authoritative DB** | Write ledger updates via stale read replica. | Block writes until authoritative state/fencing verified. |
| **Cache** | Use global cached `ALLOW` lacking tenant scope. | Recheck freshness and policy; deny when preconditions fail. |
| **Audit** | Drop audits for admin/refund actions. | Require durable evidence or halt protected transitions per policy. |
| **Object storage** | Public bucket / direct URL replacing download broker. | Keep objects private; open only authorized paths. |
| **Payment provider** | Treat every `UNKNOWN` as `FAILED` and retry. | Reconcile using stable operation IDs. |
| **TLS/PKI** | Disable certificate verification. | Block connections until trust recovers. |
| **Control plane/IAM** | Grant shared DB/KMS admin to all workers. | Approved, time-bounded break-glass with audit and post-use revocation. |

### 16.2. Recovery Channels Are Their Own Attack Surface

Recovery dashboards, restore jobs, break-glass accounts, and runbooks can modify data, shift routing, read backups, and grant keys. Treat them as a **high-privilege control plane** needing protected access, approvals, separation of duties, rate limits, tamper-evident logs, and revocation.

### 16.3. Recovery Must Preserve Tenant Isolation

Restoring a full-database backup into staging can expose every tenant's data to developers; avoid this unless separately approved, isolated, and strictly controlled. Use synthetic data or de-identified fixtures for game days whenever possible.

## 17. Estimating RTO from Data Volume and Restore Throughput

A backup plan may meet RPO on paper yet miss RTO if restore/replay takes too long. Never select multi-terabyte snapshots and assume minute-scale recovery without measuring.

### 17.1. Simple Timing Model

Given data size $S$ and effective throughput $V$ (covering decryption, validation, and storage writes), an idealized lower bound for the data transfer/restore phase alone is:

\[
T_{\mathrm{data}} \ge \frac{S}{V}.
\]

For example, 2 TB at a measured 400 MB/s requires **roughly 1.4 hours for data transfer alone** under decimal TB units. Real recovery adds snapshot prep, API throttles, decompression, index rebuilds, WAL replay, schema checks, KMS calls, network contention, and concurrency limits—so this lower bound is **not a guarantee**.

### 17.2. Multi-Stage RTO Budget

~~~text
Target RTO for order writes: 90 minutes (example).
  Detection + decision:         max 10 minutes
  Provision + key/identity:     max 15 minutes
  DB restore/recovery:          max 35 minutes
  Event reconciliation:         max 15 minutes
  Validation + traffic cutover: max 15 minutes

Illustrative budget only; if phases overlap in parallel,
critical-path analysis must replace simple addition.

Target RPO still needs separate calculation on latest consistent point.
~~~

### 17.3. Speedups Can Harm Integrity

Parallelizing restores/replays must preserve **ordering, idempotency, transactional boundaries, and per-tenant isolation**. When sharding events across partitions, identify causal dependencies; cranking up concurrency without respecting business invariants can corrupt data despite a low RTO.

### 17.4. Reserve Time for Validation and Rollback

Shifting traffic before verifying data, connectivity, or IAM merely swaps an outage for a data leak or corruption incident. RTO budgets must include **security validation and controlled rollback**.

## 18. Designing a Backup Program for Verifiable RPO

A good backup system prioritizes **restorability**, not just `"backup job SUCCESS"`.

### 18.1. Essential Elements

| Component | Review Question |
|---|---|
| **Schedule / triggers** | Do backup frequency and lag align with targets? |
| **Snapshot consistency** | Crash-consistent or application-consistent; how do transaction logs sync? |
| **Log archive** | Can WAL/binlogs suffer gaps; is retention deep enough for PITR? |
| **Durability** | Which failure domain holds backups; do they survive region loss? |
| **Encryption** | Which keys are needed; can copies restore post-rotation or region outage? |
| **Access control** | Who can read, delete, shorten retention, or restore tenant data? |
| **Immutability** | Can compromised workloads/admins alter or wipe backups? |
| **Verification** | Checksums, manifests, restore validation, and logical integrity tests? |
| **Restore speed** | Have throughput/timings been measured at realistic data volumes? |
| **Retention** | Do daily/weekly/monthly tiers and legal holds match policy? |
| **Deletion/erasure** | How are regulatory retention and erasure obligations met? |
| **Monitoring** | Do alerts fire when the last restorable point ages past target or drills fail? |

### 18.2. Never Store Recovery Keys Under the Same Place and Rights as Data

If a workload credential can delete the database, backups, and KMS keys simultaneously, an attacker can destroy both live data and recoverability. Test **separation of duties and account isolation** with real IAM, not diagrams.

### 18.3. Test Full Backup Chains

Rehearse restores from an **older full backup + incremental/log segments**, checking order, checksums, keys, schemas, data, and transaction IDs. Testing only the newest snapshot fails to uncover broken PITR chains when an intermediate incremental is missing.

### 18.4. Rehearse with Synthetic Data on Representative Topology

Prefer isolated sandboxes/staging matching production size and dependencies, using synthetic sensitive data and separate accounts. If production data must ever be restored for scale validation, enforce approvals, strict isolation, retention, encryption, and access controls—never leave customer data readable by developers for testing convenience.

## 19. Measuring Actual RPO with Transaction Watermarks

RPO should not be guessed solely from timestamps disconnected from committed events.

### 19.1. Watermark / LSN

For engines exposing log sequence numbers, commit sequences, or trusted watermarks, compare:

- **Highest durable acknowledged commit pre-fault** within the measured scope.
- **Highest verified recovered commit** in the restored environment.
- **Missing operation IDs** and their data classes.
- **Out-of-order/gapped commits:** lower transactions can still be missing even when a high sequence appears.
- **External side effects** that occurred without local registry records.

~~~text
Source acknowledged operations pre-fault:
  op-1001, op-1002, op-1003, op-1004, op-1005

Recovered authoritative DB:
  op-1001, op-1002, op-1003

Recovery point by example watermark:
  op-1003

Candidate missing operations:
  op-1004, op-1005

Required:
  inspect operation scope, ack semantics, and cross-service effects;
  never compare max ID alone since IDs may not follow commit order.
~~~

### 19.2. Timestamps Only Help with Clear Semantics

Never trust client `eventTime` or user-supplied timestamps as authoritative markers. Event time, processing time, DB commit time, and backup completion time differ. Use **DB transaction log/commit markers** or trusted clocks with explicit skew/timezone rules.

### 19.3. Quantify Data-Loss Risk by Class

A 30-second gap may hold zero orders overnight or thousands at peak traffic. Record **actual loss by record/operation/classification**, not duration alone. Time-based RPO is one axis; business loss and reconciliation effort form the other.

## 20. Sample Tooling to Compute Recovery Time and Data Loss

The function below illustrates calculation logic given **verified timestamps**. It does not prove backup consistency or list lost operations.

~~~typescript
type RecoveryEvidence = Readonly<{
  incidentStartIso: string;
  lastVerifiedCheckpointIso: string;
  businessUsableAtIso: string;
  rpoTargetMs: number;
  rtoTargetMs: number;
}>;

type RecoveryMeasurement = Readonly<{
  potentialLossWindowMs: number;
  observedDowntimeMs: number;
  rpoWithinTarget: boolean;
  rtoWithinTarget: boolean;
}>;

function measureRecovery(e: RecoveryEvidence): RecoveryMeasurement {
  const incident = Date.parse(e.incidentStartIso);
  const checkpoint = Date.parse(e.lastVerifiedCheckpointIso);
  const usable = Date.parse(e.businessUsableAtIso);

  if (![incident, checkpoint, usable].every(Number.isFinite)) {
    throw new Error("INVALID_EVIDENCE_TIMESTAMP");
  }
  if (checkpoint > incident || usable < incident) {
    throw new Error("INVALID_RECOVERY_TIMELINE");
  }
  if (e.rpoTargetMs < 0 || e.rtoTargetMs < 0) {
    throw new Error("INVALID_RECOVERY_TARGET");
  }

  const potentialLossWindowMs = incident - checkpoint;
  const observedDowntimeMs = usable - incident;

  return {
    potentialLossWindowMs,
    observedDowntimeMs,
    rpoWithinTarget: potentialLossWindowMs <= e.rpoTargetMs,
    rtoWithinTarget: observedDowntimeMs <= e.rtoTargetMs
  };
}
~~~

### 20.1. Important Limits of This Model

- Validate **timezones, clock sync, actual outage onset, and verified recovery checkpoints**.
- Without a verified checkpoint, output **`UNKNOWN/INCONCLUSIVE`** rather than defaulting to the newest-named backup.
- If degraded service covered part of the outage, track start/end per **capability** and compute contract availability accordingly.
- With multi-writer/multi-region acknowledged writes post-`incidentStart`, compute **commit-level reconciliation** rather than timestamp deltas alone.
- A target of 0 does not prove RPO=0 across all fault classes without checking acknowledged operations.
- Measure **business usability** via tests; never pass pod-READY timestamps as proof.
- `Date.parse` behavior depends on host time sources; never use it for authorization decisions.

### 20.2. Meeting RTO Does Not Satisfy RPO

Suppose recovery finishes safely in 20 minutes yet the latest pre-fault checkpoint is 30 minutes old: against a 30-minute RTO target and 5-minute RPO target, **RTO passes while RPO fails**. Report both separately with targeted remediation plans.

## 21. Recovering In-Flight State and External Side Effects

An in-progress workflow during region failure leaves unsynchronized states:

- DB committed an approved job before its event published.
- Event published before the consumer acked.
- Worker called the payment provider before persisting the result.
- Staging object uploaded before the DB marked `COMPLETED`.
- An approval was revoked post-checkpoint.
- Audit recorded an action absent from a differently timestamped DB backup.

### 21.1. Logical Operation IDs Link Recovery

A stable operation ID across retries/replays tells systems "this is the same intent" rather than inventing a new request. For payments, pair stable operation IDs with trusted provider idempotency/references and reconciliation on unknown outcomes; for exports, finalize by job/version to avoid duplicate or cross-tenant outputs.

### 21.2. Example Reconciliation Flow

~~~mermaid
sequenceDiagram
    participant R as Recovery orchestrator
    participant J as Job/operation registry
    participant P as External provider
    participant O as Output storage
    participant A as Protected audit
    R->>J: List nonterminal operations at recovery point
    J-->>R: Operation IDs + tenant + status
    loop Per operation
      R->>P: Query verified external state when relevant
      P-->>R: Settled / not found / unknown
      R->>O: Check object finalization when relevant
      R->>J: Apply idempotent version-guarded transition
      R->>A: Append reconciliation evidence
    end
    R->>R: Validate totals and unresolved set
~~~

Provider queries and reconciliation actions also require **workload authorization**, merchant mappings, rate limits, stable IDs, and auditing—never a superuser mutating any tenant unchecked.

### 21.3. UNKNOWN Is Not FAILED

Post-restore, without proof an operation failed, never mark it `FAILED` and reissue a fresh command. Losing DB state post-provider commit creates **double-refund risks**. Hold `UNKNOWN_OUTCOME` until resolved by evidence or approved workflows.

### 21.4. Do Not Confuse Eventual Consistency with Data Loss

If the authoritative registry/outbox still holds events, broker lag while draining does not mean acknowledged data was lost—it is **processing lag**. Still, consumer-dependent capability RTO may remain unmet until drained; distinguish both in reporting.

## 22. Recovery Security: Protecting the Control Plane and Copies

RPO/RTO requirements drive investments in backups and failover, which multiply **data copies and privileged accounts**. Review recovery as a system with dedicated trust boundaries.

### 22.1. Identity Roles

| Role | Responsibilities | Permissions Not Granted by Default |
|---|---|---|
| **Incident commander** | Declare incidents, approve escalation/cutover per policy. | Reading all plaintext backups or KMS keys. |
| **Restore operator** | Trigger scoped restores per runbook. | Arbitrary IAM policy or backup retention edits. |
| **Backup service** | Create/verify scheduled backups. | Uncontrolled deletion of all backups. |
| **Key recovery custodian** | Execute approved key recovery. | Accessing tenant data or deleting audit logs. |
| **DB recovery workload** | Restore/verify schemas, logs, snapshots. | Altering user policies or arbitrarily editing payment ledgers. |
| **Security reviewer** | Verify tenant isolation, credentials/trust, and audits. | Creating permanent bypasses. |
| **App owner** | Run synthetic good/negative paths. | Restoring production data into unapproved staging. |
| **Auditor** | Inspect run evidence, timestamps, approvals, outcomes. | Modifying recorded artifacts. |

### 22.2. Trust-Boundary Questions

- Which **principal** created each backup, and in which **account/region** does it live?
- Who can delete backups, keys, manifests, or retention, or alter replication?
- Does break-glass enforce MFA/dual approval, logging, and approved TTLs?
- Does traffic cutover verify certificates, service identities, audiences, and tenant metadata?
- Could restores copy production PII into permissive test environments?
- Is audit evidence isolated from the recovering service?
- Post-incident, are temporary credentials revoked and keys/trust rotated per policy?

### 22.3. Fail Secure Before Cutover

A go/no-go checklist must block cutover if **data provenance, identities, tenant ownership, critical record integrity, or mandatory controls** remain unproven—even as the RTO deadline approaches. Log decisions/approvals and communicate unrecovered status accurately rather than passing security failures off as acceptable degradation.

## 23. Multi-Tenancy and Recovery Prioritization

SaaS tenants often carry differing SLAs or residency rules. One blanket DR policy may **fail** stricter tenants or residency-restricted datasets.

### 23.1. Policy-Sourced Tiering

Derive tenant priority or recovery tiers from the **contract/tenant registry**, never from untrusted client headers like `emergencyPriority=critical`. Recovery operators must not assign themselves top priority to monopolize capacity.

### 23.2. Capacity Reservation and Fair Recovery

If Region B has smaller capacity than A, enforce admission by transaction criticality, quotas, fair queues, and workload isolation. Never let a massive export job exhaust DB pools and starve payment/status recovery.

### 23.3. Tenant Sequencing and Starvation

Strictly prioritizing top tiers can starve smaller tenants indefinitely. Define minimum service guarantees, expected degraded behaviors, and escalation; publish honest per-tier RTOs and test fairness.

### 23.4. Isolating Recovered Data

- Enforce accurate IAM/DB/object scopes per tenant.
- Tenant A must never query or obtain presigned URLs for Tenant B.
- Reset cache keys and connection/session tenant contexts post-restore.
- Align encryption keys, merchant accounts, and regional residency constraints per tenant.
- Rebuild search indexes without leaking cross-tenant data.
- Partition or filter audits and operator access per policy.

## 24. Observability for Recovery Point and Recovery Time

Without metrics, operations cannot see the system **drifting out of RPO compliance** until disaster strikes.

### 24.1. Essential Metrics

| Metric | What It Measures | Why |
|---|---|---|
| **Last verified restorable checkpoint age** | Age of latest tested backup/log chain. | Avoid confusing backup schedules with recoverability. |
| **Replica apply/commit lag** | Lag in sequence/bytes/time. | Spot async replica RPO exposure. |
| **Backup job duration/errors** | Success rate and runtime. | Alert on backlogs or broken chains. |
| **Log archive gaps** | Missing WAL/event chain segments. | Flags unusable PITR windows. |
| **Restore drill duration** | Provision, restore, replay, validate, cutover. | Pinpoints the RTO critical path. |
| **Failover detection/decision time** | Fault onset, detection, trigger times. | Detection counts toward downtime. |
| **Unresolved external operations** | Count/age of `UNKNOWN_OUTCOME`. | Prevents double effects on recovery. |
| **Pending outbox/DLQ age** | Accepted work awaiting processing. | Separates lag from loss. |
| **Tenant good-path success** | Authn/authz/read/write per tier. | Measures genuine service usability. |
| **Protected negative-path checks** | Cross-tenant DENYs, expired tokens, wrong issuers. | Catches fail-open regressions. |
| **KMS/identity dependencies** | Key access, cert trust, policy availability. | Prevents unusable intact data. |
| **Restore integrity checks** | Hashes, ledger reconciliation, object versions. | RTO cannot rely on HTTP 200 alone. |
| **Recovery capacity** | DB pools, worker slots, drain rates, retry rates. | Prevents recovery from causing a second outage. |
| **Missing telemetry** | Silent metric/audit pipelines. | Empty dashboards do not mean healthy. |

### 24.2. Alert Before Breaching RPO

For a 5-minute RPO target, do not alert only after the last restorable point is 30 minutes stale. Set **warning/critical thresholds** leaving time to intervene before loss exposure exceeds bounds—while remembering alerts alone never guarantee RPO.

### 24.3. Keep PII Out of Metrics

Never attach raw tenant secrets, emails, access tokens, or payment refs as metric labels for DR debugging. Use bounded opaque references, protected audit stores, and policy retention.

## 25. DR Drills: Safe Step-by-Step Procedure

A valid game day requires **authorization, bounded blast radius, and a rollback path**. Progress from unit/integration tests to isolated staging before considering approved production game days.

### 25.1. Preparation

1. Select fault class: AZ/region loss, DB corruption, KMS loss, backup tampering, ransomware simulation.
2. Identify capabilities and data classes to protect.
3. Lock business/security-approved RPO/RTO targets.
4. Draw the recovery dependency DAG and critical path.
5. Build synthetic datasets with **watermarks, operation IDs**, and known invariants.
6. Prepare backups, replicas, snapshots, and baseline source evidence.
7. Verify restore operator permissions and zero real-data exposure.
8. Lock traffic scope, kill switches, stop conditions, and monitoring.
9. Verify good-path and negative-path security tests pre-fault.
10. Agree on downtime start/end rules and checkpoint definitions.

### 25.2. Execution

1. Inject the fault at the authorized boundary; record timestamps and actual scope.
2. Protect sources/backups from uncontrolled edits.
3. Follow the runbook to pick a **clean, valid recovery point**.
4. Provision data/identity/key/network dependencies per trust policy.
5. Restore data, WAL/logs, and object references into isolation.
6. Verify constraints, schemas, key versions, tenant ownership, and audits.
7. Replay outbox/events with idempotency, versioning, and fencing.
8. Reconcile external provider outcomes and operation IDs.
9. Run synthetic good paths, negative paths, and resource checks.
10. Go/no-go; cut over traffic only after passing security/consistency gates.
11. Monitor recovery surges, stale leases, backlogs, and lag.
12. Revoke break-glass credentials and clean up fault rules post-drill.

### 25.3. Conclusion

Document **actual observed RPO/data gaps**, **per-capability observed RTO**, rollback/recovery evidence, mocked vs. real infrastructure, residual risks, and owners/remediations. If a fault never took effect or lacked a verified checkpoint, record **`INCONCLUSIVE`**, never `PASS` for a fast clock.

### 25.4. Stop Conditions

- Any cross-tenant access, authorization bypass, or plaintext fallback.
- Loss of observability over protected side effects/audits.
- Fault escaping approved scope/region/tenant.
- Backups/deletes/restores touching real data outside the test.
- Split-brain emerging or two writers modifying ledgers simultaneously.
- Quotas, retries, pools, or CPU/IO breaching safety limits.
- Kill switch or rollback failing to respond.
- Invalid or unverifiable identity/KMS trust endpoints.
- Experiment exceeding allotted time or impact budget.

## 26. Two Illustrative Case Studies

### 26.1. Case A: Multi-Tenant Report Export

Tenants A/B share Report API, policy service, DB, broker, export workers, KMS, and object storage. Illustrative targets:

| Capability | Example RPO | Example RTO | Mandatory Constraints |
|---|---:|---:|---|
| Approved job registry | 5 minutes. | 60 minutes. | Never lose acked jobs if disallowed by contract; requires outbox/reconcile. |
| Report source data | 15 minutes. | 2 hours. | Tenant/owner cannot drift; check versions. |
| Export worker throughput | Derived; do not apply data RPO blindly. | 3 hours. | Enforce idempotency, leases/versions, and TTLs. |
| Output objects | Per source/job contract. | 3 hours. | Never publish partial or cross-tenant files. |
| Download broker | Grant data must not be lost out of policy. | 60 minutes. | Accurate authn/authz and URL TTLs. |

These tiers **teach structural decomposition**, not universal SLAs.

**Incident:** Region A fails at 10:15; Region B's replica stops at 10:12. An approved export committed at 10:14 and returned `202` to the user; Region B lacks the job.

**Risk:** The user believes the job was accepted, yet post-failover it vanishes. If another durable event/operation store exists, replay recovers it; otherwise this **violates the acknowledged-work contract** even though a "3-minute" gap sits inside a generic 5-minute data target.

**Safe recovery:**

- Prove the checkpoint is usable and inventory missing acknowledged operations.
- Handle loss/replay/user notification per business policy; never silently recreate jobs under a different owner.
- Cross-check existing object-storage files against DB state before retrying.
- Workers run with scoped IAM and fencing; Tenant A never writes into Tenant B's bucket/prefix.
- Download API enforces current membership/revocations per policy rather than infinite cached `ALLOW`.
- Audit requesters, executors, restored operations, final states, and any lost records.

### 26.2. Case B: Payment Refunds with Two State Sources

SaaS Tenant A processes refunds. The external payment provider maintains its own ledger; internally the platform tracks budgets, approved operations, idempotency keys, and audits.

**Incident:** Worker sends refund `op-184` at 10:14:55. The provider processes it, yet the internal region dies before persisting `SETTLED`. The latest internal backup restores to 10:14:30 without the provider result.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget + operation ID
    RESERVED --> SENDING: Scoped worker and lease
    SENDING --> UNKNOWN: Response/ledger result missing
    UNKNOWN --> SETTLED: Verified provider reconciliation
    UNKNOWN --> FAILED: Verified no-effect
    RESERVED --> CANCELLED: Safe cancel before send
    SETTLED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

**Invariants to preserve:** never issue a second refund because the DB missed the result, never release budget reserves on timeout alone, never trust webhooks from another merchant, and never use an admin key "to reconcile faster."

**Safe recovery:**

1. Pull operation IDs from durable requests/audits/outboxes and provider sources.
2. Query provider status using valid merchant-scoped credentials.
3. Verify amount, currency, payment, tenant, approval, and idempotency contracts.
4. Persist internal state via version/state guards without double-posting ledgers.
5. If provider status remains unconfirmed, hold `UNKNOWN` and escalate.
6. Report internal RPO and **reconciliation completeness** separately—never declare DB restore alone finishes recovery.

**Case takeaway:** A system can meet database RPO while **failing payment workflow integrity** if external side effects go unreconciled. Refund-write RTO finishes only when safe execution is verified per contract.

## 27. Designing RPO and RTO Experiments with a Fault Matrix

A recovery fault test goes beyond killing a process. Design **experiments with verifiable checkpoints**, checking both data and permissions.

### 27.1. Fault Class Matrix

| Class | Fault to Inject | RPO Evidence | RTO Evidence |
|---|---|---|---|
| **Node outage** | Stop one instance; quorum intact. | Zero lost acked commits beyond contract. | Healthy service/trust re-verified. |
| **AZ loss** | Fault scoped AZ, storage/network partition. | Replica/checkpoint for failed AZ. | Promote/rebalance and good paths. |
| **Region loss** | Region drops incoming/outgoing traffic. | Last remote durable point, lost IDs. | DNS/identity/KMS/DB/traffic cutover. |
| **Backup chain break** | Drop incremental/WAL segment. | Last usable checkpoint, explicit gap. | Whether restore/replay succeeds. |
| **Logical corruption** | Corrupt test records and replicate. | Last known good point, data gap. | Clean restore + forensic validation. |
| **Ransomware simulation** | Test principal tries editing/deleting backups. | Immutable version remains usable. | Isolated restore, keys, clean cutover. |
| **KMS outage** | Disable key access in sandbox. | Backup exists yet unusable. | Recovered decrypt/verify, zero bypass. |
| **IdP/PDP outage** | Identity/policy unavailable. | Rights/audit data consistency. | Protected good/negative paths. |
| **Broker partition** | Drop publish/acks, duplicate deliveries. | Durable jobs/outbox reconciliation. | Queue drain + safe consumers. |
| **Provider response lost** | Commit then drop acknowledgment. | Internal vs. provider operation mismatch. | `UNKNOWN` reconciled or guarded. |
| **Split-brain** | Two writers attempt promotion. | Zero conflicting authoritative writes. | Single fenced leader, safe service. |
| **Tenant noisy-neighbor** | One tenant saturates recovery capacity. | Zero cross-tenant data corruption. | Other tenants meet tier objectives. |

### 27.2. Choose Faults by Risk, Not Convenience

Teams often test pod restarts endlessly while never testing key loss, snapshot corruption, or outbox gaps. Prioritize **RPO/RTO breach likelihood and business sensitivity**, scaling difficulty alongside evidence.

### 27.3. Separate Plans from Results

The matrix above is a test design, **not proof drills ran**. Record `PASS/FAIL/INCONCLUSIVE` only after real execution with verified faults and outputs—never infer from compiling code.

## 28. Recovery Point and Recovery Time Test Matrix

Execute these scenarios **within authorized environments and scopes**, using synthetic data and fault sandboxes for backup/DR. Never delete production backups, disable production KMS keys, or disrupt live regions without formal plans, approvals, and containment.

| ID | Scenario | Passing Criteria |
|---|---|---|
| **RP-01** | Fault-free baseline; valid user creates an order. | Commit and audit evidenced; monitors active. |
| **RP-02** | Backup job reports `SUCCESS` yet artifact unreadable. | Health/restore checks detect; never claim usable RPO. |
| **RP-03** | Latest backup filename looks recent yet internal checkpoint is old. | RPO uses verified checkpoint, not filename. |
| **RP-04** | Incremental segment missing in restore chain. | PITR flags gap; no fake recent point claimed. |
| **RP-05** | WAL archive missing mid-segment. | Replayer halts or stops at pre-gap consistent point. |
| **RP-06** | Backup checksum wrong or object truncated. | Cutover blocked for unverified data. |
| **RP-07** | Multi-volume snapshots taken at misaligned timestamps. | App consistency / replay checks catch mismatch. |
| **RP-08** | Transaction commits mid-backup between log and data. | Crash/PITR recovery preserves DB transaction semantics. |
| **RP-09** | Restore full backup plus multiple incrementals. | Chain restores; queries and invariants hold. |
| **RP-10** | PITR to just before logical data corruption. | Corrupted records excluded from recovered state. |
| **RP-11** | Hourly backup schedule where latest run failed. | RPO alerts on last usable checkpoint, not schedule. |
| **RP-12** | Continuous log archiving lags past threshold. | RPO risk alert fires; steady-state lag never assumed guaranteed. |
| **RP-13** | Source acks `op-101..105`; restore reaches only `op-103`. | Reconciliation identifies `op-104/105` missing, logs data gap. |
| **RP-14** | Operation IDs do not increase in commit order. | Measures via valid durable commit watermarks/operation evidence. |
| **RP-15** | Client event timestamp forged or skewed. | Self-declared timestamps never used as commit watermarks. |
| **RP-16** | Target 5m, verified data gap 7m. | Reports RPO `FAIL`; never hidden behind passing RTO. |
| **RP-17** | Verified gap 0 yet ack count short due to source inconsistency. | Never claims RPO=0 before reconciling acknowledged writes. |
| **RP-18** | Business goes down before late alert fires. | RTO includes detection delay per contract. |
| **RP-19** | DB pod `READY` while users still cannot log in. | Does not mark RTO achieved. |
| **RP-20** | App reachable while PDP defaults to `ALLOW` in recovery. | Security gate `FAIL`; cutover blocked. |
| **RP-21** | Target RTO 30m, good paths usable at 45m. | Reports RTO `FAIL`, analyzes critical path. |
| **RP-22** | Read-only paths recover before protected writes. | Reports per-capability RTO with explicit degraded status. |
| **RP-23** | 2 TB dataset restores slower than assumed throughput. | Updates RTO estimates from measured restore speed. |
| **RP-24** | Data restored yet index rebuild breaks queries. | Good-path and state checks verify real usability. |
| **RP-25** | Parallel log replay breaks causal ordering. | Invariant/causal checks prevent bad commits. |
| **RP-26** | DB restored without KMS decrypt permissions. | No key bypass; flags blocking dependency. |
| **RP-27** | Old encryption key version retired. | Restore successfully reads retained backups per key lifecycle. |
| **RP-28** | Key recovery custodian unavailable during DR drill. | Runbook exposes operational dependency and escalation path. |
| **RP-29** | IdP unavailable; break-glass invoked. | Identity requires approval, TTL, audit; zero anonymous admin. |
| **RP-30** | Recovery restores old IAM policy alongside new app version. | Compatibility and least-privilege checks detect drift. |
| **RP-31** | Region B TLS cert has wrong SAN/CA. | Never disables verification to hit RTO. |
| **RP-32** | DNS shifts traffic to Region B pre-security checks. | Gate blocks cutover before verified readiness. |
| **RP-33** | Region A partitioned while old writer stays running. | Fencing enforces single authoritative writer. |
| **RP-34** | Active-active updates same payment from two regions. | Conflict/commit policy preserves ledger invariant. |
| **RP-35** | Async replica lag climbs to 20m before primary dies. | Reports actual gap; never quotes steady-state lag as RPO. |
| **RP-36** | Sync quorum loses required replicas. | Writes follow availability/consistency contract without unsafe acks. |
| **RP-37** | Replication mirrors accidental mass `DELETE`. | Clean last-known-good immutable backup and forensic restore path exist. |
| **RP-38** | Test workload credential tries deleting immutable backup. | Blocked by IAM/retention per policy. |
| **RP-39** | Production admin tries altering backup retention out of authority. | Approval/control-plane policy blocks or detects. |
| **RP-40** | Backup copy exists while required key is lost. | Not reported recoverable; DR gap recorded. |
| **RP-41** | PII backup restored to staging test account. | Data protection/IAM/scope blocks out-of-policy restore. |
| **RP-42** | Audit sink restored missing privileged transitions. | Completeness checks detect evidence gaps. |
| **RP-43** | DB restored prior to outbox publish. | Pending jobs survive; dispatcher replays idempotently. |
| **RP-44** | Broker holds older events than restored DB. | Consumer version/idempotency blocks state regression. |
| **RP-45** | DB restored older than completed provider refund. | `UNKNOWN_OUTCOME` and reconciliation prevent double refund. |
| **RP-46** | Provider idempotency key retention expired. | No blind retry; queries provider/escrow per contract. |
| **RP-47** | Webhook arrives before internal payment record restores. | Handled safely without mis-binding tenant/payment. |
| **RP-48** | Object storage holds newer revision than DB metadata. | Reconciliation checks version/digest and permissions. |
| **RP-49** | DB points to non-existent object version. | Never returns wrong/old file; reports inconsistency and repair step. |
| **RP-50** | Search index contains data for revoked user. | Stale index/cache leaks zero private snippets. |
| **RP-51** | Tenant A attempts downloading Tenant B's file post-cutover. | PEP/ownership denies; accurately audited. |
| **RP-52** | Tenant A floods exports while DR region lacks capacity. | Quotas/bulkheads preserve other tiers' SLOs. |
| **RP-53** | Recovery priority read from untrusted client header. | Tier stays governed by authoritative policy, never self-elevated. |
| **RP-54** | API returned 202 yet accepted job vanished post-failover. | Test catches acknowledged-work contract breach. |
| **RP-55** | Full backup restores with admin DB role for workload. | Security gate `FAIL` despite healthy DB. |
| **RP-56** | Chaos fault cleared yet breakers/caches have not recovered. | Recovery timer keeps running until service is usable. |
| **RP-57** | Queue backlog spikes and clients retry simultaneously post-failover. | Admission/jitter/concurrency protect recovery region. |
| **RP-58** | Old worker with lease token 7 tries overwriting post-token-8 output. | Destination rejects stale writer, preserves right object. |
| **RP-59** | Fault injection failed to actually hit target. | Scores `INCONCLUSIVE`, never fake `PASS`. |
| **RP-60** | Observability collector down during DR drill. | Missing-telemetry alert fires; empty dashboard not scored zero errors. |
| **RP-61** | Restored checksum passes yet ledger aggregate fails. | Business invariant validation blocks cutover. |
| **RP-62** | Mock DR drill passes while production-scale RTO runs longer. | Reports evidence bounds/assumptions without over-extrapolating. |
| **RP-63** | Break-glass credential remains active post-recovery. | Revocation/rotation and audit cleanup checked. |
| **RP-64** | Fault cleared; full good/negative paths run on recovered region. | Valid users succeed; unauthorized fail; side effects and metrics healthy. |

### 28.1. Inspect Beyond HTTP Status Codes

For every test, check these evidence sources:

- Transactions **acknowledged** at source vs. present/missing in recovered ledger.
- DB checksums, WAL/LSNs, schemas, unique constraints, and ownership.
- Outboxes, broker offsets, pending jobs, DLQs, and replay evidence.
- Provider operation/merchant mappings, monetary side effects, and reconciliations.
- Object versions, digests, presigned URL issuance, and download audits.
- IdP, PDP, KMS, IAM, TLS, and authorization in the recovery region.
- Resource utilization, backlogs, per-tenant SLOs, and missing telemetry.
- Audited operator/approval/restore checkpoint/runbook actions.
- Exact incident start, latest usable point, and **capability-usable milestone**.

### 28.2. Good Paths Are Mandatory

A test checking "zero unauthorized refunds" passes vacuously if broken dependencies block all refunds. Pair **valid good-path refunds** with **unauthorized DENY tests**. RTO is never met simply because APIs fail fast with `503`.

### 28.3. Use Three Result States

- **PASS:** fault confirmed active, assertions and full evidence satisfied for safety, data point, and service usability/recovery.
- **FAIL:** at least one objective/invariant broke or recovery exceeded threshold.
- **INCONCLUSIVE:** fault never applied, test aborted, evidence incomplete, or no verified recovery point; never infer `PASS`.

## 29. Sample Tests and Measurement Calculations

### 29.1. Evaluating Both Objectives Independently

~~~typescript
test("RPO and RTO are evaluated separately", () => {
  const evidence = {
    incidentStartIso: "2026-01-10T10:15:00Z",
    lastVerifiedCheckpointIso: "2026-01-10T10:12:00Z",
    businessUsableAtIso: "2026-01-10T10:52:00Z",
    rpoTargetMs: 5 * 60 * 1000,
    rtoTargetMs: 30 * 60 * 1000
  };

  const result = measureRecovery(evidence);
  expect(result.potentialLossWindowMs).toBe(3 * 60 * 1000);
  expect(result.observedDowntimeMs).toBe(37 * 60 * 1000);
  expect(result.rpoWithinTarget).toBe(true);
  expect(result.rtoWithinTarget).toBe(false);
});
~~~

Uses the illustrative helper from Section 20. Output applies only to **evidenced timestamps** and does not prove acknowledged-write RPO without reconciliation.

### 29.2. Restore with Operation Watermarks and Business Invariants

~~~typescript
test("restore must not drop acknowledged operations out of policy", async () => {
  const accepted = await sourceFixture.createAndConfirmDurableOrders(20);

  await backupHarness.createConsistentCheckpoint();
  const newer = await sourceFixture.createAndConfirmDurableOrders(3);

  const recovered = await recoveryHarness.restoreIntoIsolatedEnvironment();
  const recoveredOps = await recovered.operationLedger.getAllIds();

  const missing = [...accepted, ...newer]
    .filter(operation => !recoveredOps.has(operation.id));

  // Experiment must report lost/missing operations against approved RPO,
  // not rely on backup succeeded alone.
  const evidence = await recoveryHarness.readVerifiedCheckpoint();
  expect(evidence.restorable).toBe(true);
  expect(await recovered.ledger.hasBrokenMoneyInvariant()).toBe(false);
  expect(await recovered.audit.hasUnknownTenantOwner()).toBe(false);

  await recoveryReport.recordMissingOperations(missing);
});
~~~

Pseudocode illustrates the method: `accepted`/`newer` operations may need event/provider reconciliation. Tie pass/fail assertions to **expected RPO and acknowledged-work policies** rather than treating any missing operations as acceptable.

### 29.3. Security Verification Prior to Traffic Cutover

~~~typescript
test("do not open DR region before identity and tenant isolation pass", async () => {
  const restored = await recoveryHarness.provisionIsolatedDrRegion();
  const alice = fixtures.userTenantA;
  const own = fixtures.reportTenantA;
  const foreign = fixtures.reportTenantB;

  await expect(restored.api.download(alice, own.id))
    .resolves.toMatchObject({ status: 200 });

  await expect(restored.api.download(alice, foreign.id))
    .resolves.toMatchObject({ status: 403 });

  expect(await restored.kms.hasUnauthorizedDecryptGrant()).toBe(false);
  expect(await restored.audit.hasMissingRequiredEvent()).toBe(false);
  expect(await restored.ledger.isConsistent()).toBe(true);

  const gate = await recoveryPolicy.evaluateCutover(restored);
  expect(gate.effect).toBe("ALLOW");
});
~~~

Pseudocode is not a runnable suite. In production validation, verify authn/authz/tenant isolation, sources of truth, and audit sinks using **real-equivalent infrastructure permissions**, not mocks returning canned status codes.

### 29.4. Provider Commit Followed by Lost Response

~~~typescript
test("recovered refund must not double-execute", async () => {
  const operation = fixtures.approvedRefund;
  providerSandbox.commitThenDropResponse(operation.id);

  await refundHarness.start(operation);
  await recoveryHarness.restoreKnownCheckpoint();

  const recovered = await refundHarness.queryRestoredOperation(operation.id);
  expect(["UNKNOWN_OUTCOME", "RECONCILING", "SETTLED"])
    .toContain(recovered.state);

  await reconciliationHarness.run(operation.id);
  expect(await providerSandbox.logicalRefundCount(operation.id)).toBe(1);
  expect(await recoveredLedger.state(operation.id)).toBe("SETTLED");
  expect(await audit.hasMissingPaymentEvidence(operation.id)).toBe(false);
});
~~~

If a provider lacks reliable status lookup, halt/escalate rather than forcing `SETTLED` without evidence. This illustrates a sandbox supporting provider commit verification.

## 30. RPO/RTO Drill Evaluation Scorecard

A scorecard helps business owners and Security see **which targets passed, failed, or remain inconclusive**.

~~~text
Exercise:
  DR-REGION-LOSS-2026-01 / isolated staging
Scope:
  Tenant test A/B, report and refund operations only
Owner:
  DR lead, App owner, Database owner, Security reviewer
Fault:
  Simulated loss of primary-region DB and application endpoint

Targets (illustrative):
  RPO order state: 5 minutes
  RTO report status capability: 60 minutes
  RTO refund writes: 90 minutes
  No unauthorized tenant access, no duplicate refund

Evidence:
  IncidentStart = verified test fault timestamp
  LastGoodPoint = verified DB checkpoint/LSN/log range
  AuthorizedGoodPathTime = synthetic user test timestamp
  ReconciledProviderOperations = checked IDs and outcomes

RPO:
  Measured data gap and missing acknowledged operation IDs
  Target met? PASS / FAIL / INCONCLUSIVE

RTO:
  Downtime per capability from fault onset to verified usability
  Target met? PASS / FAIL / INCONCLUSIVE

Security gates:
  Tenant isolation, authn/authz, KMS access, TLS, audit:
  PASS / FAIL / INCONCLUSIVE

Recovery completeness:
  Pending jobs, outbox, object version, UNKNOWN provider states:
  PASS / FAIL / INCONCLUSIVE

Rollout/rollback:
  Approver, exact scope, kill switch, rollback proof, cleanup

Limitations:
  Dataset size differs from production?
  Provider mocked or sandbox?
  Cloud failure domain only simulated?
  Report these assumptions; do not claim a broader guarantee.

Decision:
  Overall PASS only if required RPO/RTO and security gates PASS.
  FAIL or INCONCLUSIVE blocks unsupported SLA assertions.
  Record remediations, owner and re-test criteria.
~~~

### 30.1. Sample Summary Table

| Capability | Target RPO | Observed Data Gap | Target RTO | Observed Recovery | Outcome |
|---|---:|---:|---:|---:|---|
| **Order state** | 5 minutes | 3 minutes | 60 minutes | 37 minutes | RPO/RTO met under assumptions. |
| **Refund writes** | 0 minutes acknowledged writes under fault model | Unproven | 90 minutes | 73 minutes | RPO **`INCONCLUSIVE`**, cannot claim met. |
| **Analytics** | 24 hours | 4 hours | 8 hours | 5 hours | RPO/RTO met under assumptions. |
| **Document download** | Per document/authorization version | 0 object mismatches observed | 30 minutes | 42 minutes | RTO **`FAIL`**. |

**All figures are hypothetical educational examples**, not measurements from a live system. Even with "0 object mismatches observed," record sample scope and evidence rather than claiming zero data loss universally.

### 30.2. Do Not Shorten Downtime by Moving Timestamps

Incident start is not when someone woke up; recovery end is not when pods started. Rely on synthetic probes and trusted incident timelines; mark uncertainty whenever clocks or logs disagree.

## 31. Pre-Deployment Review Checklist

- [ ] RPO/RTO defined per user journey, capability, and data class?
- [ ] Each target specifies failure classes covering AZ, region, corruption, and ransomware?
- [ ] Business owners approved acceptable data loss and downtime per BIA?
- [ ] RPO/RTO targets separated from actual observed metrics?
- [ ] Explicit commitment defined for acknowledged transactions / `202` jobs?
- [ ] RTO clock starts at business disruption, including detection latency?
- [ ] RTO clock ends at verified usable service, not merely pod/DB healthy?
- [ ] Read-only degraded mode separated from fully recovered writes?
- [ ] Latest restorable point verified via checkpoints, logs, and restore tests?
- [ ] Backup schedules, lag, and chain gaps monitored proactively?
- [ ] Backups stored outside primary failure domains with rights separated from production admins?
- [ ] Backup immutability/retention/encryption and KMS lifecycles verified?
- [ ] Tested restoring full + incremental/log chains and PITR?
- [ ] Multi-volume/multi-service snapshot consistency addressed?
- [ ] Consistency and write acknowledgment models defined for replication/quorum?
- [ ] Failover enforces fencing, single writer, or sound conflict resolution?
- [ ] Logical corruption/ransomware and last-known-good identification covered?
- [ ] Cyber recovery includes isolation zones, forensic checks, and credential rotation?
- [ ] IdP, PDP, TLS/PKI, KMS, IAM, and trust anchors included in the recovery DAG?
- [ ] Break-glass pre-built with minimal scope, approvals, and auditing?
- [ ] Never bypass authn/authz, dump plaintext, or fall back to admin to hit RTO?
- [ ] Mapped data stores, events/brokers, object storage, caches/indexes, and external providers?
- [ ] Multi-store restores follow causal ordering, versions, and object digest checks?
- [ ] Stable operation IDs, idempotency, outboxes, replay, and reconciliation in place?
- [ ] `UNKNOWN` provider outcomes never auto-treated as `FAILED`?
- [ ] Recovery tests tenant isolation, data residency, scoped KMS, and merchant mappings?
- [ ] Recovery capacity provisioned with admission, rate limits, and tenant fairness?
- [ ] Restore throughput measured on representative data scale?
- [ ] RTO budget reserves time for validation, key recovery, backlogs, cutover, and rollback?
- [ ] Fault drills scoped with stop conditions, kill switches, and cleanup?
- [ ] Baselines, fault proof, source commit watermarks, and evidence captured?
- [ ] Good-path and negative-path tests run before and after restore?
- [ ] Scorecards report `PASS/FAIL/INCONCLUSIVE` separately for RPO, RTO, and security gates?
- [ ] Incident audits/logs/metrics free of PII, keys, and raw tokens?
- [ ] Owners, runbooks, escalation paths, ADRs, risks, remediations, and retest cadences exist?

## 32. Sample ADR: RPO/RTO for Multi-Tenant SaaS and Payments

~~~text
Title:
  Defining Recovery Point and Recovery Time for Multi-Tenant SaaS

Context:
  Authoritative data spans DB, outbox/broker, and object storage;
  system depends on IdP/PDP/KMS, TLS, auditing, and external payment provider.
  Backups/replicas protect raw data but do not automatically preserve
  business integrity or permissions across failover.

Business/security objectives:
  - Lose zero acknowledged ledger entries under approved failure models.
  - Zero double refunds after DB restore or lost provider responses.
  - Zero cross-tenant reads/writes/outputs after region cutover.
  - Never serve private files without a valid authorization ALLOW.
  - Zero plaintext or insecure key fallbacks during recovery.

Scope:
  Report exports, private document downloads, order/payment writes.
  Do not assume identical commitments for analytics, media, or public docs.

Failure classes:
  Single node, AZ outage, region loss, DB corruption,
  ransomware/logical deletion, identity/KMS failure,
  network partition, and recovery surge.

Targets (illustrative, subject to BIA):
  Payment acknowledged ledger RPO: 0 within chosen failure model.
  Order state RPO: 5 minutes.
  Approved job registry RPO: 5 minutes with ack contract preserved.
  Analytics derived state RPO: 24 hours.
  Payment write RTO: 90 minutes.
  Report status RTO: 60 minutes.
  Analytics RTO: 8 hours.
  Read-only/degraded mode is reported separately.

Recovery point strategy:
  - DB backups + continuous log archive, verified PITR.
  - Replica placement/durability aligned to failure model.
  - Immutable cross-account backups for logical corruption.
  - Restore checks with commit watermarks and missing operation IDs.
  - Provider reconciliation for external side effects.

Recovery time strategy:
  - Dependency DAG and critical path: detection, IAM/KMS, network,
    DB/PITR, app deploy, event replay, reconciliation, validation,
    traffic cutover, and monitoring.
  - Pre-provisioned standby where justified by RTO.
  - Measure restore throughput and backlog drain at realistic scale.
  - Synthetic business good/negative paths before cutover.

Trust boundaries:
  B1 Production DB -> backup store: encryption, IAM, immutability.
  B2 Backup -> isolated DR: scoped restore role and data access.
  B3 DR -> KMS/key recovery: key version and approval.
  B4 Region routing: TLS, DNS, verified workload identity.
  B5 DB -> broker/workers: outbox/idempotency and state guards.
  B6 Worker -> provider: stable operation ID and status lookup.
  B7 Recovery operator -> control plane: break-glass, dual control.
  B8 DR app -> user: tenant authorization, audit, and data residency.

Security gates:
  - No insecure authn/authz/key fallback.
  - Schema, tenant ownership, ledger, and object versions verified.
  - No split-brain writers; fencing enforced on writes.
  - Protected audit available according to policy.
  - Correct user good path and cross-tenant deny path.
  - Unknown payment outcomes reconciled or safely blocked.

Failure semantics:
  Recovery incomplete -> no protected writes outside contract.
  DB commit unknown -> lookup by stable operation ID.
  Payment outcome unknown -> reconciliation, no blind retry.
  Policy/KMS unavailable -> no ALLOW/plaintext fallback.
  Cache/index stale -> re-evaluate or block under approved policy.

Testing strategy:
  Restore from full + incremental/WAL;
  verify source and recovered commit watermarks;
  faults for region/KMS/DB/broker/provider/corruption;
  inspect duplicate/missing operations and business invariants;
  test recovery surge, tenant isolation, and trust roots;
  RP-01..RP-64 chosen per actual architecture.
  No production destructive tests without scoped approval.

Observability/evidence:
  Last verified restorable point age, backup gaps, replication lag;
  fault onset, time to usable business capability, restore speed;
  missing acknowledged operations, UNKNOWN backlog, audit,
  synthetic and negative-path results.
  Report PASS/FAIL/INCONCLUSIVE per RPO, RTO, security.

Tradeoffs:
  Cross-region synchronous acknowledgment improves acknowledged
  write durability under defined failures but increases latency and
  can reduce write availability during partitions.
  Standby and immutable backups cost more.
  Multi-service replay/reconciliation makes recovery slower but safer.

Residual risks:
  Correlated region/provider failures, logical corruption,
  KMS key loss, compromised restore operator, stale credentials,
  untested production-scale restore, external idempotency expiry.

Ownership and revision:
  Business impact owner, Security/Privacy, SRE/Platform, DB,
  Payment/Reports owners, and incident commander.
  Re-review after new tenant tier, region, provider, schema,
  replication/quorum policy, IAM, KMS, or outage postmortem.
~~~

## 33. Common Misconceptions

**"RPO and RTO are both just downtime."** RPO measures acceptable data age/loss; RTO measures service outage duration.

**"Having backups guarantees recovery."** Backups can be corrupt, miss logs, lack decryption keys, share failure domains, or be inconsistent.

**"Backups every 15 minutes guarantee a 15-minute RPO."** Backups can fail or lag, making the latest restorable point older; monitor and test restores.

**"Two-second replica lag means RPO is always two seconds."** Lag fluctuates and failures correlate; point-in-time observations do not guarantee every fault class.

**"Synchronous replication guarantees RPO=0 against all data loss."** Quorum assumptions, logical deletions, corrupt writes, and key loss still require separate handling.

**"Fast failover means RTO is met."** RTO ends when business capability works safely, not when IPs flip or pods reach `READY`.

**"RTO starts when on-call clicks Start Restore."** Outages usually start earlier; detection and decision latency count per contract.

**"One RTO/RPO fits the entire product."** Payment ledgers, identities, exports, and analytics carry different risks and dependencies.

**"Zero RPO means zero data loss in every conceivable scenario."** `RPO=0` is an objective meaningful only for defined objects, ack semantics, fault models, and evidence.

**"Replicas replace immutable backups."** Replication mirrors accidental deletions and ransomware; independent clean copies remain essential.

**"Restoring the DB snapshot restores the whole app."** Object storage, audits, events, KMS, identities, and provider state may sit at different timestamps.

**"Losing the message broker loses all accepted jobs."** If approved jobs/outboxes remain durable, replay recovers them; verify `202` contracts.

**"Outbox guarantees exactly-once."** Dispatchers and consumers can still run twice; idempotency and version guards remain necessary.

**"Provider timeout means the command never happened."** The provider may have committed; track `UNKNOWN_OUTCOME` and reconcile.

**"After restore, just resend any missing operations."** Some external side effects already took effect; retrying with new keys risks double charges/refunds.

**"Ransomware recovery just needs the latest backup."** The newest copy may contain corruption; find last-known-good in isolation with forensics.

**"If the key is unreachable, store plaintext to hit RTO."** That violates confidentiality and is not acceptable recovery.

**"Restoring old IAM quickly is good enough."** IAM/policy drift can open privileges; verify compatible trust and least privilege.

**"A full-privilege DR admin account makes recovery safer."** Broad access is a massive attack surface; pre-build narrow, audited break-glass.

**"Restoring real data into staging carries no risk."** Production copies leak PII/keys in weakly controlled environments; prefer synthetic data or approved isolation.

**"Passing good-path tests proves recovery."** Negative tests for wrong tenants, issuers, roles, KMS grants, and ledger integrity are needed to catch fail-open bugs.

**"Testing DENY alone is enough."** Blocking everything passes security checks while failing availability; real good paths are also needed.

**"Dashboard is green because metrics show zero errors."** Monitoring itself may be down; missing telemetry is an indeterminate state.

**"Optimize RTO by skipping reconciliation."** Risks double refunds, wrong documents, and integrity failures.

**"Clearing the fault injection means the test is done."** Backlogs, stale leases, caches, outboxes, and provider states may still need to converge.

**"Sandbox RTO benchmarks apply straight to production scale."** Throughput, size, IAM, quotas, and fault topologies differ; state evidence limits clearly.

## 34. Self-Assessment Questions and Exercises

1. Explain RPO and RTO using an example of a transaction acknowledged before an outage.
2. Given a fault at 10:15, last checkpoint 10:12, and usable service at 10:52, calculate the data-loss window and observed recovery time.
3. Why is pod `READY` not necessarily the end of RTO?
4. If an outage takes seven minutes to detect, can those seven minutes be excluded from RTO?
5. How do target RPO and actual acknowledged data loss differ?
6. Does a 15-minute backup schedule guarantee a 15-minute recovery point?
7. Can a backup file with a valid checksum whose KMS key was lost be considered restorable?
8. How does PITR combine full backups and WAL/log chains?
9. How does a crash-consistent snapshot differ from an application-consistent snapshot?
10. Why can three databases snapshotted at different times break domain invariants?
11. Compare async replication and sync/quorum replication on acknowledged writes and write availability.
12. Why does synchronous replication not replace immutable backups?
13. Does a 1-second replica lag let you commit to a 1-second RPO across every failure?
14. In a BIA, who decides acceptable disruption and data loss?
15. Why must payment ledger RPO usually differ from analytics aggregates?
16. Distinguish source data RPO from unprocessed queue backlog lag.
17. When an API returns `202`, where must job durability contracts be checked?
18. A DB restores prior to a worker calling a provider; what risk arises?
19. Why does `UNKNOWN_OUTCOME` at a provider require reconciliation before retry?
20. Does an idempotency key protect indefinitely across many days?
21. Write an invariant protecting refunds across region failover.
22. How does an outbox assist recovery, and what idempotency checks remain necessary?
23. If object storage holds document revision `v12` while the restored DB only reaches `v11`, what must be checked?
24. How can a stale search index cause a confidentiality failure?
25. What differs when recovering from ransomware versus losing an AZ?
26. What is a "last known good point," and why can it be older than the latest backup?
27. Why avoid restoring production data into broad staging recovery accounts?
28. When IdP or KMS fails to recover, which fallbacks violate fail secure?
29. What permissions, approvals, and audits does a safe break-glass workflow need?
30. If two regions accept writes during a partition, what fencing/consistency is needed?
31. Draw a recovery dependency DAG for API → DB → KMS → PDP → object storage.
32. Estimate the lower bound for restoring 1 TB at 200 MB/s and list omitted overheads.
33. Write three synthetic good paths and three negative checks to run prior to traffic cutover.
34. Define an RPO measurement using transaction IDs/commit watermarks instead of client timestamps.
35. If the app passes good-path checks in 20 minutes while the backend still mis-enforces permissions, was safe RTO achieved?
36. During a recovery game day, when must an outcome be marked `INCONCLUSIVE`?
37. Design test `RP-29` for break-glass, verifying credential cleanup afterward.
38. Select 10 priority `RP` cases for a payment SaaS and justify by business impact.
39. Build a scorecard for AZ loss covering fault proof, actual RPO/RTO, and security gates.
40. Write an ADR for a multi-tier multi-tenant product covering RPO/RTO, data residency, backup keys, failover, reconciliation, owners, and residual risks.

**Conclusion:** **Recovery point and recovery time** are distinct targets that must be designed together. **RPO** demands knowing the **latest recoverable consistent data point and which acknowledged operations are at risk**; **RTO** demands measuring **time from disruption until business capability recovers safely with evidence**. Backups, PITR, replication, standbys, key recovery, event replay, and provider reconciliation are merely mechanisms; without fault models, authoritative sources, realistic-scale tests, proper recovery permissions, and verification, they guarantee nothing. Combining **least privilege, fail secure, defense in depth, trust-boundary analysis, immutable backups, data integrity checks, and bounded game days** enables systems to recover without sacrificing confidentiality or integrity.
