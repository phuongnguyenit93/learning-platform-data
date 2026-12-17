# Recovering to a Secure State

## Learning Objectives

After this lesson, you can:

- Explain how **recovering to a secure state** differs from merely restarting a service, restoring a data backup, or seeing a "healthy" status on a dashboard.
- Identify **security invariants** that must still hold after a failure: no unintended privilege grants, no cross-tenant data leakage, no duplicate transaction execution, no trust in compromised data or credentials, and no opening of unverified access paths.
- Design **safe states per workload type**—such as isolated, read-only, limited-task acceptance, or full serving—rather than a single generic "recovery completed" button.
- Map **dependencies and trust boundaries** across backups, metadata, IAM, KMS, queues, caches, auditing, workers, deployment regions, and the recovery control plane.
- Distinguish **rollback, roll-forward, failover, restart, backup restore, disaster recovery, and incident recovery**, and understand the limits of each.
- Incorporate **RTO/RPO, backup trustworthiness, consistency, versioning/fencing, privilege revocation, and audit evidence** into architectural decisions.
- Build a runbook following **isolate → assess trusted sources → verified restore → re-verify permissions and data → controlled reopening → monitor**.
- Design and test scenarios including split-brain, credential compromise, backup poisoning, job replay, stale authorization caches, DB rollbacks, and audit failures.
- Evaluate recovery effectiveness through **positive/negative testing, fault injection, game days, drills, and checklists**, not merely how quickly services come back online.

## 1. What Does "Recovering to a Secure State" Mean?

In secure system design, **resilience** is the ability to withstand faults and maintain essential functions or degrade in a controlled manner. **Recovery** is the ability to transition a system from a faulted, disrupted, or compromised state to a state **capable of operating under accepted invariants**.

A system is **not truly recovered safely** simply because:

- Pods are running again.
- The load balancer returns HTTP 200.
- The database is reachable.
- The backup restore command exited cleanly.
- Queue workers resumed consuming messages.
- Users can log in.
- Status indicators flipped from red to green.

Those signs prove **partial availability**, not that permission configurations, data, auditing, and transaction states are correct.

> **Operational definition:** Recovering to a secure state is the process of bringing a system to a **verified operational state** where critical security conditions remain enforced, suspected sources are isolated or rebuilt, and re-enabled functionality **does not exceed what is backed by sufficient evidence to trust**.

### Intuitive Example

A payment service was just restarted after an outage. The database is up and the API reports `healthy`, yet the authorization cache holds stale `ALLOW` decisions, a prior worker can still process messages, and a suspected leaked API key remains valid. In that state, **availability may have increased**, while **security has not been recovered**.

Conversely, if the system verifies that data is intact and read permissions still work, but cannot yet guarantee uniqueness for write tasks, **read-only mode** may be a more appropriate temporary state than full-service mode. This also depends on policy and data type.

## 2. Three Properties to Protect Simultaneously

| Property | Recovery Question | Example Failure If Ignored |
| --- | --- | --- |
| **Confidentiality** | Who can view/decrypt data after restore? | Backup restored into a public bucket/namespace or under an overly broad role |
| **Integrity** | Are data, state, policies, and decisions still accurate? | Restoring old transaction state and re-executing a money transfer |
| **Availability** | Does the system serve the right essential functions and tolerate subsequent faults? | One failed node blocks the entire service indefinitely |

**Takeaway:** never optimize service restoration time by implicitly trading away access control or integrity. At the same time, do not turn "fail secure" into "shut everything down forever": a secure state also needs a **verified recovery plan and explicit service tiers**.

### Security Recovery Differs from Operational Recovery

| Metric / Outcome | Operational Recovery | Security Recovery |
| --- | --- | --- |
| Health | Processes, routes, dependencies can run | Authn/authz, keys, policies, and data sources have been verified |
| Restore | Backup loaded into store | Backup is untampered/malware-free and still matches owner/tenant/version |
| Failover | Traffic shifted to another replica | New replica is neither a stale writer nor overly privileged |
| Session | Login works | Compromised/revoked credentials do not resurrect |
| Queue | Consumers run again | Message replay does not trigger unauthorized or duplicate actions |
| Audit | Log agent connected | Complete evidence exists for sensitive actions during the incident window |
| Completion | Error SLO drops | Security invariants and reopening conditions are signed off |

## 3. Distinguishing Recovery Mechanisms

- **Restart:** restart a process/container. Does not fix corrupted data, compromised credentials, or bad policies.
- **Retry:** re-attempt a transiently failed operation. Requires deadlines, backoff, and idempotency; not a universal fix for every failure.
- **Rollback:** revert code, configuration, or data to a controlled prior version or state. Can fix a bad deployment, but **older state may reintroduce vulnerabilities or revoked permissions**.
- **Roll-forward:** deploy a patch or new state update to fix corruption without reverting data; suitable when rollback breaks consistency.
- **Failover:** shift roles to a standby instance/region. Must prevent **split-brain** and stop old writers from continuing to write.
- **Restore from backup:** load data from an earlier saved point. Requires verifying the backup, schema, keys, and transactions occurring after the restore point.
- **Disaster recovery (DR):** restore capability after a major incident such as loss of a region, data center, or infrastructure.
- **Security incident recovery:** recover after intrusion, ransomware, credential compromise, tampering, or privilege abuse. May require **replacing trust roots**, not just reverting to an older copy.
- **Reconciliation:** compare state across components and repair discrepancies through authorized, evidenced procedures.
- **Compensation:** execute controlled business compensating actions when atomic rollback is impossible; never "delete rows" to hide a transaction that already occurred.

**No single mechanism fits every failure.** A routine process crash and an incident where an attacker may retain admin access demand very different strategies.

## 4. Start from Threat Models and Asset Inventories

Incidents requiring recovery may originate from technical faults or adversarial actions:

| Incident Source | Scenario | Security Question |
| --- | --- | --- |
| Process crash | Worker stops mid-export | Is a partial job/output left behind or retried twice? |
| Dependency outage | DB/KMS/IdP unresponsive | Does the system bypass authorization or use invalid keys? |
| Faulty deploy | New policy accidentally opens access | Does rollback restore the right policy without resurrecting old privileges? |
| Data corruption | Owner/tenant metadata altered | Does restore detect discrepancies and quarantine data? |
| Ransomware | Storage or backups encrypted without authorization | Which copies remain trustworthy, and who still has backup access? |
| Credential compromise | Service token stolen | Does recovery revoke the credential and assume-role paths? |
| Malware/persistence | Image or startup script backdoored | Will restarting keep executing the compromised artifact? |
| Split-brain | Two regions both claim primary | How do we guarantee only one writer can commit writes? |
| Queue replay | Old messages redriven | Could unauthorized grants, charges, or exports be triggered? |
| Backup poisoning | Backup contains attacker-modified policies/data | Which source authenticates backups before restore? |
| Audit loss | Collector disrupted or wiped | Can privilege changes be traced and the gap assessed? |
| Resource exhaustion | Client flood saturates queues | Can the recovery path be dragged down alongside the dependency? |
| Insider/operator error | Restored to wrong tenant or environment | What approvals/reconciliations block the mistake? |

### Assets and Trusted Sources

- **Identity/IAM:** principals, service identities, roles, policies, sessions, tokens, and trust anchors.
- **Business data:** primary records, immutable/event logs, versions, owners, and tenants.
- **Security metadata:** ACLs, consents, share grants, classifications, tenant memberships.
- **Credentials/keys:** encryption keys, signing keys, certificates, old/new secret versions.
- **Job/transaction state:** idempotency keys, ledgers, outboxes, message IDs, leases/fencing.
- **Runtime:** images, dependencies, startup configs, VMs/containers/pods, network policies.
- **Storage infrastructure:** DBs, object storage, replicas, snapshots, backups, indexes, and caches.
- **Audit and control:** event sinks, change approvals, runbooks, control plane, and reopening authorities.

**A backup does not become trustworthy merely by sitting in separate storage.** Examine who can modify, create, or delete it, and what independent evidence validates its contents.

## 5. Trust Boundaries of the Recovery Process

```mermaid
flowchart TD
    I["Incident: fault or suspected intrusion"] --> C["Incident commander / approved recovery authority"]
    C --> ISO["Isolate entry points, writers, and at-risk credentials"]
    ISO --> INV["Inventory: data, IAM, policy, backups, jobs, audit"]
    INV --> E{"Are sources and evidence trustworthy?"}
    E -->|"No"| Q["Quarantine + investigate + rebuild clean sources"]
    E -->|"Yes"| P["Restore inside isolated zone"]
    Q --> P
    P --> V["Verify integrity + permissions + keys + transactions"]
    V --> G{"Security invariants PASS?"}
    G -->|"No / UNKNOWN"| Q
    G -->|"Yes"| S["Open limited service per approval"]
    S --> M["Observe + canary + reconciliation"]
    M --> F{"Full-service criteria PASS?"}
    F -->|"Not yet"| S
    F -->|"Yes"| N["Controlled normal operation"]
    N --> A["Post-incident review + update runbook"]
```

The diagram illustrates **decision flow**, not an automated script to run blindly for every incident. Gates must rely on **evidence from verified sources**, never simply on a `recoveryApproved=true` flag in a request or an attacker-controlled file.

### Commonly Overlooked Boundaries

- **Backup store → production DB:** data may be corrupted or incompatible with current schemas/policies.
- **Control plane → runtime:** an actor able to modify Deployments/Images/IAM can regain control after a restart.
- **Old region → new primary:** the stale writer may still hold a lease or network path to write.
- **Key store → restored data:** keys may be missing, compromised, or revoked.
- **Job queue → recovery worker:** messages may be duplicated, tampered with, or expired.
- **Identity provider → restored sessions:** old state may resurrect invalidated credentials.
- **Observability → incident team:** absence of events does not prove absence of unauthorized actions.
- **Support/debug → production:** recovery tooling often carries higher privileges than normal workloads.

## 6. Defining a "Secure State" Using Invariants

**Safe recovery is impossible without knowing which conditions must always hold.** State must be described per data flow and side-effect capability.

### Sample Invariant Set for a Multi-Tenant Invoice SaaS

```text
S1 — Verified authority:
  Only principals/workloads verified against valid issuers/trust anchors
  may invoke sensitive APIs and the control plane.

S2 — Object authorization:
  Users/workers access invoices only with an explicit ALLOW matching
  principal + action + resource + tenant + context.

S3 — Tenant integrity:
  Owner, tenant, classification, and grant metadata come from trusted
  server sources; never overridden by values from requests/queues.

S4 — No unverified publication:
  Unverified/recovering artifacts, staging data, quarantined items, and
  suspected corrupted data are never served as valid data.

S5 — Single effective writer:
  Only the writer generation holding a valid lease/fencing token may commit changes.

S6 — Idempotent recovery:
  Retries/replays do not create duplicate payments, grants, or exports
  beyond business contracts.

S7 — Revocation preserved:
  Previously revoked credentials, roles, and grants do not resurrect after restore.

S8 — Evidence:
  Privilege changes and recovery actions have durable audits per policy,
  without unnecessary raw secrets or PII.

S9 — Data validity:
  Backups, schemas, indexes, caches, and transaction states undergo consistency
  checks before becoming serving sources.

S10 — Bounded impact:
  Recovery neither overwhelms dependencies nor opens temporary permissions
  beyond approved scope.
```

### Distinguishing Safety and Liveness

- **Safety:** nothing bad is allowed to happen—for example, no double payments, no unauthorized invoice reads.
- **Liveness:** valid operations eventually complete again—for example, authorized invoices can be downloaded after recovery.

During an incident, **safety is usually a prerequisite for reopening**. Yet you still need a process to resolve `UNKNOWN` states and progressively restore service; otherwise the system stays permanently stuck in isolation.

### Safe States Differ Across Systems

| System | Potentially Safe Interim State | When Is It Not Enough? |
| --- | --- | --- |
| Public news site | Serve approved cached content | Cache is tampered with or contains private data |
| Invoice SaaS | Read-only for permission-verified docs, new exports disabled | Identity/policy or tenant metadata is untrusted |
| Payments | Pause new commands, reconcile ledger and idempotency | Ledger cannot yet determine which transactions committed |
| Permissions/IAM | Close grant functions, retain controlled essential revokes | Attacker still holds control plane permissions |
| KMS/signing | Reject new signing until keys and policies are clear | Compromised secret still has active usage permissions |
| Job queue | Pause consumers, retain messages unprocessed | Queue contains unauthorized or tampered payloads |
| Emergency response | Minimal control path with audit/break-glass | No trustworthy identity or approval exists |

**Read-only is not always safe.** If read permissions cannot be verified or data has been poisoned, the read path must also be isolated. If a revocation operation is especially critical, banning all writes indefinitely can also create risk; design an **emergency revocation path with bounded scope, controls, and evidence**.

## 7. Post-Incident Operational Modes Scale

A useful model distinguishes explicit modes rather than a single boolean `recovered`.

| Mode | Functionality | Entry Condition | Exit Condition |
| --- | --- | --- | --- |
| **ISOLATED** | Isolated, preserves evidence, serves no sensitive data | Identity, policy, integrity, or recovery source unverified | Trust roots and baseline boundaries verified |
| **VERIFIED_READ_ONLY** | Reads resources with verified source and permissions | Data/authorization sufficiently trusted; writes not yet safe | Write transactions, auditing, and dependencies verified |
| **LIMITED_OPERATIONS** | Allows small approved action set, rate-limited | Functional gates and valid runbook met | E2E, reconciliation, and monitoring meet criteria |
| **NORMAL** | Full service per policy | All invariants and release conditions PASS | New incident or anomalous signal detected |
| **QUARANTINED_RESOURCE** | Does not serve a specific asset/tenant/job | Integrity or compromise suspicion detected | Asset-specific investigation/recovery finished |

**Modes may apply per tenant, resource, workload, or action**, avoiding a global lockout when scope can be isolated cleanly. However, fine-grained isolation is only safe if infrastructure genuinely enforces that partitioning.

```mermaid
stateDiagram-v2
    [*] --> ISOLATED: Incident or suspected intrusion
    ISOLATED --> VERIFIED_READ_ONLY: Verify identity + data + authz
    VERIFIED_READ_ONLY --> LIMITED_OPERATIONS: Verify write + audit + approval
    LIMITED_OPERATIONS --> NORMAL: Smoke / negative tests + monitoring
    NORMAL --> ISOLATED: Critical invariant FAIL
    LIMITED_OPERATIONS --> ISOLATED: Suspected compromise / lost trust
    VERIFIED_READ_ONLY --> ISOLATED: Data/policy no longer trustworthy
    LIMITED_OPERATIONS --> VERIFIED_READ_ONLY: Downstream fails but reads remain safe
```

**Downgrading is as important as upgrading:** when a system detects corruption or policy loss, it needs an immediate way to narrow capabilities, not only post-incident reopening procedures.

## 8. Setting RTO and RPO Together with Security Criteria

Two standard DR metrics:

- **Recovery Time Objective (RTO):** target duration to restore functionality within a defined scope.
- **Recovery Point Objective (RPO):** acceptable time window of data loss after recovery.

These are **targets**, not automatic outcomes. Measure **actual recovery time and actual data loss** through drills and real incidents.

### Example

```text
Invoices:
  Target RTO: 2 hours
  Target RPO: 15 minutes

Access permissions:
  Revoked grants/credentials must NOT resurrect
  just because a backup is older than 15 minutes.

Payments:
  Must NOT create a second payment for the same idempotency key
  even if some ledger events arrive late.

Audit:
  Must identify evidence gaps and reconciliation mechanisms
  for privileged operations.
```

Values are **illustrative only**, not universal recommendations.

### "Security RPO" Must Be Expressed via Invariants

A 15-minute RPO does not permit **losing 15 minutes of privilege revocation history** unaddressed. Different state classes carry different obligations:

| State | Safe to Restore Older Snapshot? | Required Handling |
| --- | --- | --- |
| Routine mutable business data | Acceptable within approved RPO | Reconcile records and transactions newer than backup |
| Role/ACL/grant revocations | Usually must preserve security effect | Replay/reconcile revocations from an independent source |
| Payment ledger/idempotency | Must avoid duplicates and lost entries | Authoritative ledger, reconcile provider/outbox |
| Signing keys/credentials | Old backup cannot be treated as unconditionally valid | Inventory compromised/revoked versions, rotate |
| Privilege change audits | Requires policy-compliant evidence | Independent records, explicit gap identification |
| Caches/derived indexes | Usually rebuildable | Do not serve until rebuilt and scope-verified |

**Acceptance condition:** tie RTO/RPO to **security consequences**: bringing a system online while still honoring revoked tokens is a **recovery failure**, even if uptime SLA looks met.

## 9. Standard Sequence: Containment → Trust → Restore → Verify → Release

A recovery workflow can be organized into the following phases.

### Phase 1 — Scope and Isolate

- Declare the incident and engage authorized decision-makers.
- Classify the fault: outage, corruption, privilege drift, compromise, or unknown.
- Block **dangerous write paths** or exploit traffic sources; partition suspected assets.
- Revoke/restrict risky credentials as warranted while weighing impact on forensics and availability.
- Protect critical backups, logs, evidence, and snapshots; avoid destroying evidence out of process.
- Stop consumers/crons/retries capable of extra side effects; prevent stale workers from writing after failover.
- Record containment timestamps and decisions under verified human/workload identities.

**You do not always need to shut down the entire system.** Isolation means **shrinking the impact surface** per threat model; if one tenant's data is suspect, per-tenant isolation may fit when real enforcement boundaries exist.

### Phase 2 — Verify Recovery Sources

- Select a controlled, trusted backup/snapshot/event log/replica.
- Verify provenance, checksums/signatures/manifests, owner, creation timestamp, and retention.
- Identify a **pre-compromise point** if the incident is adversarial; the newest backup is not necessarily the cleanest.
- Identify transactions and policy changes occurring after the snapshot.
- Inspect images, IaC, IAM policies, IdP issuers/trust anchors, KMS keys, and secrets.
- Verify the recovery control plane and operator accounts do not reuse suspected compromised credentials.

### Phase 3 — Restore in a Bounded Environment

- Restore into an isolated zone or controlled staging, **never publishing data directly**.
- Verify schema/data invariants and security metadata: owner, tenant, ACLs, classification.
- Reconcile commits after the recovery point against authoritative sources.
- Keep queues paused or run bounded consumers until job state and idempotency are clear.
- Purge/rebuild caches, search indexes, and derived artifacts from suspected corrupted data.
- Never mount a production backup into a low-privilege test environment "for a quick check."

### Phase 4 — Re-verify Identities and Permissions

- Verify issuers, key trust chains, workload identities, service accounts, and IAM/RBAC.
- Revoke credentials/grants/tokens compromised or invalidated during windows the backup may miss.
- Verify deny-by-default policies and effective permissions across DB, storage, KMS, and queues.
- Confirm only the **valid writer generation** can write; stale writers are fenced.
- Confirm audits of privileged operations persist at required durability.

### Phase 5 — Gated Reopening and Monitoring

- Run permission and data tests across REST/preview/export/storage/queue paths.
- Open a narrow slice, checking error rates, latency, side effects, and security events.
- Keep rate limits, concurrency caps, and rollback controls active; avoid stale caches.
- Transition to `NORMAL` only after security criteria and approved-scope SLOs pass.
- Define conditions for **downgrading or re-isolating** if violations appear.

### Phase 6 — Post-Incident Review

- Reconcile events; identify potentially lost or duplicated data/transactions.
- Document residual risks, uncertainties, owners, and deadlines.
- Update backup policies, runbooks, tests, alerts, permissions, and dependency maps.
- Rehearse the exact scenario that exposed recovery gaps.

## 10. Never Recover from an Untrusted Source

When there are signs an attacker controlled a host, container image, secret store, IAM, or CI/CD, distinguish:

- **Trusted data recovery source:** protected and verified backups.
- **Trusted runtime environment:** reviewed images, dependencies, and configuration.
- **Trusted execution identity:** service accounts, workload tokens, and credentials with provenance.
- **Trusted decision mechanisms:** untampered policies, revocations, approvals, and issuers.
- **Trusted evidence:** audit/backup manifests not solely attested by the suspected compromised party.

**Restarting a backdoored image restores attacker persistence**, not a secure state.

### Post-Suspected-Compromise Recovery Pattern

```text
Unsafe:
  compromised host -> restart same host -> mount same secrets -> enable all traffic

Safer target:
  isolate compromised environment
  -> preserve incident evidence by policy
  -> provision clean verified runtime and trust anchors
  -> rotate/revoke compromised identities
  -> verify backup and security state
  -> restore data in controlled isolation
  -> test negative security paths
  -> gradual traffic release
```

This is a **decision pattern**, not a detailed forensics procedure. During an active investigation, modifying hosts, secrets, or backups must coordinate with authorized personnel and evidence-preservation policies.

## 11. How Must a Trusted Backup Be Verified?

A restore deemed "successful" requires more than `command exit code 0`.

### Pre-Use Checks

| Property | Question | Evidence |
| --- | --- | --- |
| **Provenance** | Who created the backup, under which identity, in which environment? | Manifest, job/producer identity, change record |
| **Integrity** | Was content modified unintendedly? | Checksum/signature/MAC from an appropriate trust chain |
| **Consistency** | Were DB/volumes captured at a valid transactional point? | Snapshot type, WAL/log position, transaction markers |
| **Timestamp** | Which timestamp does the backup represent, pre- or post-incident? | Authoritative timestamp and investigation timeline |
| **Encryption and keys** | Can it decrypt safely without reusing a suspected compromised key? | KMS key status, access history, rotation plan |
| **Ownership/scope** | Which tenants and object/versions does the backup cover? | Manifest/inventory, metadata |
| **Schema** | Does the current app read and enforce policies on the old schema properly? | Migration compatibility tests |
| **Restorability** | Was an actual restore tested, not just backup creation? | Restore drill and data tests |
| **Backup protection** | Can an attacker or production service alter/delete backups? | IAM, immutability/retention controls |
| **Retention** | Do copies and legal holds comply with policy? | Backup policy, lifecycle evidence |

### A Checksum Is Not Trust Certification

A checksum computed alongside attacker-modified data **merely proves the bytes still match that checksum**. If the attacker could also modify the manifest, the checksum does not authenticate provenance. **Independent signatures/MACs/anchors** or trusted backup administrative boundaries may be needed depending on the threat model.

### "Immutable Backup" Does Not Mean Nobody Has Permissions

Any object lock/WORM/immutable retention feature has its own semantics, admin overrides, lifecycle rules, and limits. Verify the actual provider configuration, replication/restore paths, and deletion policies. Never promise backups are "unmodifiable" based solely on a feature name.

## 12. Recovery Point: Where Did Post-Backup Data Go?

Suppose a snapshot was taken at 10:00, an outage occurred at 10:12, and the system restores from 10:00. This is not simply "losing 12 minutes of data" generically. During that window, the following may have happened:

- Payments committed at external providers.
- An admin role was revoked.
- A session was invalidated.
- A file was shared and downloaded.
- An export job was created, partially run, or completed.
- A signing token was rotated or compromised.
- Data was requested for deletion or placed under legal hold.
- Audit/outbox events were published via queues.

### Post-Recovery-Point Reconciliation Matrix

| State Type | Reconciliation Source | Behavior to Design |
| --- | --- | --- |
| Payment outcome | Authoritative ledger/provider responses | Never blindly resubmit transactions; query by idempotency key |
| Authorization changes | IdP/IAM/policy journal and protected audit sources | Replay revocations, verify policy revisions |
| Session/token revocation | Authoritative revocation store/epoch/version | Do not resurrect revoked tokens |
| Object versions | Object inventory/version history | Link metadata/owner to exact version bytes |
| Job state | Durable job store/outbox/consumer ledger | Block out-of-state replay, retry idempotently |
| Queue side effects | Outbox, provider receipts, artifact registry | Reconcile before redelivery |
| Backup/index/cache | Authoritative primary data source | Rebuild derived state within scope |
| Audit gap | Independent sinks/access logs | Record uncertainty intervals, never fabricate evidence |

**Do not make up for "12 lost minutes" by replaying all requests**; some requests caused external side effects that the newly restored DB no longer remembers. Idempotency, reconciliation, and per-operation contracts are required.

## 13. Rollback or Roll-Forward: How Not to Resurrect Vulnerabilities

A faulty deployment may allow fast rollback to a prior version. However:

- The prior version may contain an already-patched vulnerability.
- Data schemas may have migrated in a non-backward-compatible way.
- New roles/policies may have revoked old permissions; rolling back config can **re-grant them**.
- Credentials/keys may have rotated; old config may reference deactivated keys.
- Jobs or events created under the new schema still need handling/reconciliation.
- Users may already hold new artifacts/URLs; code rollback does not recall issued outputs.

### Strategy Selection Table

| State | Rollback May Fit | Roll-Forward / Repair Fits Better |
| --- | --- | --- |
| New code causes rendering bug, schema unchanged | Usually easier | When prior version carries a critical vulnerability |
| One-way DB schema migration | Risks data loss or mis-mapping | Deploy compatible forward migration or repair |
| New IAM policy is overly broad | Roll back only if prior policy is verified | Apply narrowed new policy, reconcile grants |
| Payment transactions already executed | Cannot "undo" via code rollback | Business reconciliation/compensation |
| Old key compromised | Rolling back key restores the exposure | Rotate/change trust and issue new credentials |
| Backup poisoned | Older restore may still be unclean | Find clean point / rebuild + reconcile |

**Rule:** rollback is a **privileged state-changing operation** that must verify policy and data invariants like any deployment. There is no "check exemption" for recovery tasks.

## 14. Maintaining Consistency Across Multiple Stores

Distributed systems often lack atomic transactions across:

- Business database;
- Object storage;
- Queues/brokers;
- Payment or email providers;
- Caches;
- Audit sinks.

If one step succeeds and the next fails, the system enters **partial state**. During recovery, determine which stores committed.

### Invoice Export Example

```text
1. Job J created in DB.
2. Worker creates ZIP R in object storage.
3. Worker writes artifact_ref=R to DB.
4. API issues download grant.
5. Audit event reports completion.

Crash after step 2:
  R exists but DB lacks artifact_ref.
Crash after step 4:
  Grant may have been issued while audit is incomplete.
```

### Recovery Invariants

- ZIP R remains **private**; it never becomes self-serving merely by existing.
- An artifact becomes downloadable only when job state/owner/version come from trusted sources.
- Worker retries do not create public releases or serve unauthorized data.
- Issued grants have managed lifecycles and revocations.
- `COMPLETED` events are written only upon reaching the corresponding outcome, never pre-commit.

### Useful Patterns

- **Transactional outbox:** write business state and outbox event in the same DB transaction.
- **Idempotency key:** identify a logical operation so retries do not multiply side effects.
- **Compare-and-set/versioning:** reject state updates based on stale reads.
- **Saga/compensating action:** undo committed external actions per contract.
- **Reconciliation job:** cross-check DB, object storage, provider receipts, and auditing.
- **Quarantine:** withhold artifact serving when metadata and bytes disagree.

Never claim *end-to-end exactly-once* solely because a queue has a checkbox or an idempotent relay. State the exact **unit of exactly-once/at-least-once**, its scope, and remaining failure modes.

## 15. Split-Brain, Leases, and Fencing

**Split-brain** occurs when two instances/regions both believe they are primary or both retain write access to an asset. Causes include network partitions, expired leases, clock skew, or uncoordinated failovers.

```mermaid
sequenceDiagram
    participant O as Old primary A
    participant C as Coordinator
    participant N as New primary B
    participant D as Authoritative storage
    O->>C: Lease generation=7
    Note over O: A loses network/heartbeat
    C->>N: Grant lease generation=8
    N->>D: Write with fencing=8
    D-->>N: Accepted
    Note over O: A recovers, still thinks it is primary
    O->>D: Attempt write with fencing=7
    D-->>O: Rejected stale generation
```

### What Does a Fencing Token Do?

A **fencing token** is a monotonically increasing number/version/epoch used to block a stale writer once a new writer assumes the role. It must be **enforced at the write-accepting resource** or a trusted intermediary.

**Checking "lease still valid" on the client alone is insufficient.** An old worker can pause for a long time and resume after its lease expired before realizing it lost authority. If storage does not reject the stale generation, two writers can still corrupt state.

### Things to Test

- Old primary is network-isolated while its process remains alive.
- Lease expires mid-write.
- Failover occurs while a transaction is uncommitted.
- Old worker sends requests to object storage via a bypass path.
- Clocks diverge between regions.
- Coordinator failover drops or duplicates generation numbers.
- Retries resend an operation carrying an old token.
- Quorum lost: does the system **accept reduced availability** to prevent inconsistent writes?

**Never promise "a Redis lock alone solves all split-brain."** Evaluate lease/consistency guarantees and real fencing support at the backing store.

## 16. Queue and Worker Recovery: Replay Must Be Controlled

After an outage, queues may contain **stale jobs, duplicate jobs, invalid jobs**, or DLQs needing redrive.

### What Not to Do

```python
# ANTI-PATTERN: retrying without checking state/permissions.
def replay_job_unsafe(message):
    target = message["storagePath"]   # Self-asserted by message.
    execute_export(target)
    publish_download_link(target)
```

A message can be delivered twice or tampered with, and a worker holding a valid service identity **does not prove** the job is still authorized.

### Worker Recovery Sequence

1. Pause sensitive consumers until the job store, policies, and storage are trustworthy.
2. Fetch server-issued `job_id`; never treat raw paths, tenants, or `approved=true` in queue messages as authority.
3. Read **job state, actor, tenant, resource scope, version, expiry, and generation** from authoritative sources.
4. Confirm execution-time permissions or valid grants per contract.
5. Claim the job via CAS/lease/fencing so two workers cannot simultaneously execute side effects.
6. Check idempotency keys and externally committed receipts.
7. Run under narrow IAM and quotas, keeping artifacts private until valid publication.
8. Record results/outbox with accurate outcomes; route to retry/DLQ per contract.
9. Clean up scratch files using owner/generation tags and post-crash reconcilers.
10. Redrive gradually while monitoring queue lag, error rates, side effects, and cross-tenant fairness.

### Cases That Must Be Defined

| Job State at Outage | Recovery Behavior |
| --- | --- |
| `PENDING`, unclaimed | May be claimed if permissions/state remain valid |
| `RUNNING`, writer lost heartbeat | Do not assume total failure; verify lease/fencing and receipts |
| `COMPLETED` but queue ack lost | Do not re-execute side effects; ack/reconcile only |
| `FAILED_RETRYABLE` | Backoff and retry cap, while scope remains valid |
| `CANCELLED` | Do not publish output or revive canceled tasks |
| `EXPIRED` | Do not reuse job/grant scope simply because the message sits in the broker |
| `UNKNOWN` | Quarantine/reconcile before replay |

## 17. Recovering Identities, Sessions, Grants, and Keys

A database restore can bring back **old user records**, while permission policies and revocations changed after the snapshot.

### Mandatory Questions

- Which roles were revoked after the recovery point?
- Which service identities were disabled or suspected of compromise?
- Which sessions were logged out/revoked, and which tokens expired?
- Which certificates/issuers/trust anchors were replaced?
- Which KMS keys were rotated, destroyed, or suspected of exposure?
- Which share grants/signed URLs expired or were revoked?
- Who is authorized to recreate credentials during recovery? Are those actions audited?
- If the IdP is unavailable, is there any fallback that accidentally accepts unverified callers?

### Protection Patterns

| State | Approach to Consider | Risk If Ignored |
| --- | --- | --- |
| Roles/memberships | Reconcile against current IAM/IdP/policy sources | Former users regain permissions |
| Revocations | Use trusted authoritative revocation journal/epoch/version | Old tokens resurrect |
| Sessions | Reject unverifiable sessions; force re-authn when needed | Session fixation / session resurrection |
| Signing keys | Rotation/revocation with a trusted key inventory | Use of compromised keys |
| KMS access | Scoped IAM, verify exact key usage | Workers read raw keys or decrypt out of scope |
| Support/break-glass | Individual human identity, approval, expiration, audit | Shared untraceable admin accounts |
| Service credentials | Reissue short-lived credentials via workload identity | Copying old secrets into a clean environment |

**Do not treat an identity store backup as a "snapshot of correct permissions."** When privileges were revoked due to an incident, **newer security decisions must usually be preserved**, even when business data is restored to an older point.

### Encryption and Recovery

An encrypted backup whose decryption key is lost **cannot recover data**, even if the backup is intact. Conversely, if a key is suspected compromised, reusing it just to boot faster may be unacceptable. Establish **key recovery, access segregation, rotation, and periodic restore tests** per your threat model.

## 18. Recovering IAM/RBAC, Configuration, and Infrastructure

Deployment configuration can be restored automatically from IaC, GitOps, or image registries. Yet "config lives in Git" does not prove it is safe:

- Was the commit/branch/release altered by an attacker?
- Are image digests/signatures/provenance verified from trusted sources?
- Were CI/CD pipeline credentials compromised?
- Do secret injections/volume mounts grant excess permissions?
- Have RBAC/IAM/KMS policies **drifted** from approved decisions?
- Are NetworkPolicies/firewalls reapplied before opening service?
- Does restore spin up new buckets/DBs with public defaults or overly broad security groups?
- Are bootstrap accounts left active after recovery?

### Sample Configuration Check

```yaml
# Illustrative review data, NOT a Kubernetes manifest.
recovery_environment:
  image_ref: reviewed-immutable-image-digest
  deployment_config_revision: approved-config-revision
  source_provenance_verified: true
  service_identity: billing-api-prod
  network_policy_checked: true
  storage_public_access_disabled: true
  iam_scope_checked: true
  kms_key_policy_checked: true
  audit_pipeline_checked: true
  emergency_access_expires_at: approved-time
```

**Warning:** self-declared booleans in a YAML file **are not evidence**. Gates must depend on results from **trusted verification systems and approvers**, bound to versions/digests and expiration times, not editable flags.

### The Recovery Control Plane Also Needs Protection

Recovery operators typically wield broader rights than regular services. Enforce **separation of duties, JIT/break-glass, MFA/approvals, session auditing, scoped privileges, and post-incident revocation**. A runbook allowing `restore-admin` to wipe whole buckets or silence logs without oversight creates new risks.

## 19. Database Recovery and Migrations

A database may come back online while **schema, data, and query policies** mismatch.

### Common Failures

- Restoring an older DB version and booting an incompatible newer app version.
- Re-running migrations twice and corrupting data.
- Promoting a replica to primary before it received all transactions or WAL/CDC.
- Missing or defaulted `tenant_id` or owner metadata.
- Row-level security or DB roles left disabled in the restored DB.
- App reading/writing before indexes/constraints finish building.
- Connection pools retaining stale credentials or broad privileges.
- Running admin-privileged migrations without auditing.

### Verification Points

| Check | Evidence |
| --- | --- |
| Schema compatibility | Version matrix, migration history, and contract tests |
| Constraints | Unique/FK/check constraints, critical invariant queries |
| Transaction consistency | WAL/commit position, snapshot metadata |
| Tenant isolation | Cross-tenant negative queries and DB roles/RLS if used |
| Idempotency | Unique keys and replay tests |
| Authz metadata | Compare ACL/owner/tenant against authoritative sources |
| Audit | Privileged DB actions emit appropriate events |
| Performance | Query plans, latency, DB pool, and lock pressure |

**Do not run sweeping data-repair migrations in production just to silence schema errors** before identifying the corruption source and testing a rollback/repair path. A hasty recovery command can spread corruption further.

## 20. Caches, Search Indexes, and Derived Data After Restore

Caches and indexes can usually be rebuilt from primary data, yet can also hold **permission decisions or customer content**.

### When Must They Be Invalidated?

- Policy/role/grant version changed.
- Backup metadata mismatches object storage.
- Search index still contains deleted/revoked documents.
- Cache keys lack complete tenant/principal/action/resource context.
- Previews/ZIPs were generated from a suspected corrupted data version.
- The system failed over primary/region, putting consumers on a different snapshot.

### Safe Recovery Order

```text
Authoritative metadata + object versions verified
  -> invalidate stale authorization/cache entries
  -> rebuild derived index/preview with owner+classification
  -> verify tenant-scoped search and download
  -> expose derived data only after policy checks
```

**Do not enable a search index merely because the rebuild finished.** A query leaking Tenant B's snippet to Tenant A is still a confidentiality failure, even if underlying DB data is accurate.

### Avoid "Clear Cache to Fix Authz" as the Sole Measure

Clearing cache removes stale `ALLOW` entries, but if the API defaults to an admin role or the cache repopulates from a corrupted permission source, the flaw returns. Inspect the **policy source, key structure, and invalidation contract**.

## 21. Recovering Temporary Data and Managing Copies

Recovery generates **staging files, partial ZIPs, temp dumps, volume snapshots, object versions, debug exports, and crash dumps**.

| Asset | Risk | Control Direction |
| --- | --- | --- |
| Old worker temp workspace | Data leak or mis-pickup by new worker | Separate owner/generation, quarantine, cleanup |
| Partial artifact | Returned to client before verification | Private state, no URLs before publish |
| Backup restore scratch | Carries unneeded data into production | Separate retention, review restore scope |
| Debug dump | PII, tokens, or keys in memory | Restricted access, redaction/special retention |
| Old object version | Revoked content still readable | Version-aware IAM/lifecycle |
| Still-valid signed URL | Bearer capability may be shared | TTL/revocation/issuer policy |
| Logs/traces | Raw requests/credentials copied | Structured allow-list, handle secret leaks |
| Backup copies | Live data outside production | IAM, retention, restore policy, legal hold |

**Recovering data does not mean keeping every historical copy.** Retain only data required for business/investigation per policy, execute evidenced cleanup, and never claim "physical erasure" if the backend only performs logical deletes.

## 22. Auditing and Evidence During Recovery

Critical events should correlate:

- **Who declared the incident**, when, and under what scope?
- **Who approved** isolation, backup selection, restore, and reopening?
- Which workload/service identity created or modified data during recovery?
- **Which backup/version/manifest** was used, and how was it verified?
- **Which policy/IAM/key revisions** were active before and after?
- Which **transactions, jobs, tokens, or grants** required reconciliation?
- Which tests resulted in PASS/FAIL/UNKNOWN, with which artifacts/outputs?
- Were there any **audit gaps** or missing evidence sources?
- Upon reopening, which **modes/tenants/actions** were enabled?
- When new risks appeared, how did **downgrade/re-isolation decisions** happen?

### Sample Event

```json
{
  "event_id": "evt-recovery-opaque-41",
  "event_type": "recovery.mode_transition",
  "occurred_at": "2026-12-03T04:20:00Z",
  "incident_ref": "inc-opaque-19",
  "actor_ref": "operator-verified-ref",
  "approver_ref": "approver-verified-ref",
  "workload_ref": "recovery-controller/prod",
  "resource_scope": "tenant-A-invoice-service",
  "from_mode": "ISOLATED",
  "to_mode": "VERIFIED_READ_ONLY",
  "evidence_bundle_ref": "evidence-opaque-991",
  "policy_revision": "recovery-p12",
  "decision": "APPROVED",
  "outcome": "TRANSITION_COMMITTED",
  "contains_raw_credentials": false
}
```

This is an illustrative schema, not self-verifying proof. Producers must be authenticated, outcomes/approvals must come from trusted sources, events must be persisted durably per policy, and logs must never contain raw tokens, passwords, private keys, customer payloads, or signed URLs.

### When the Audit Sink Is Unavailable

- Low-sensitivity operations may continue under approved degradation policies if adequate controls remain.
- Operations that **change permissions, alter trust anchors, or reopen data** may require durable evidence before committing.
- Durable outboxes/buffers and relays can help, provided atomicity and retry boundaries are understood.
- Never report `APPROVED`/`COMMITTED` solely because an API returned `200` when the event lacks durable evidence.
- Never use "SIEM is down" as an excuse to drop authentication, authorization, or separation of duties.

## 23. Transitioning Serving Modes Based on Trusted Evidence

A **recovery gate** can evaluate a defined set of conditions:

```text
Gate 1 — Identity:
  Verified issuer, principals, workloads, credential revocation

Gate 2 — Policy:
  Trusted policy revision, resource/tenant authz tests

Gate 3 — Data:
  Verified source, integrity, owner metadata, versions

Gate 4 — Single writer:
  Old writer fenced, new generation authoritative

Gate 5 — Effects:
  Payments/jobs/outbox/provider receipts reconciled

Gate 6 — Audit:
  Required durable evidence path available

Gate 7 — Dependencies:
  Critical DB/KMS/provider capacity and failure handling tested

Gate 8 — Approval:
  Authorized operators approve scope/mode based on evidence

Gate 9 — Monitoring:
  Alerts/canary tests and rollback/halt thresholds active
```

**Not every gate must always block every read.** Yet when a gate is missing, state precisely **which actions remain safe**. For instance, writer fencing may still be pending while reading immutable data remains safe if identity, policy, data, and the read path are verified.

### Decision Principles

- **PASS:** concrete, unexpired evidence exists.
- **FAIL:** an invariant violation was found; do not open affected functions.
- **UNKNOWN:** evidence is missing; **never automatically convert to PASS**.
- **NOT_APPLICABLE:** only with an approved justification for a specific function.
- **WAIVED/EXCEPTION:** if policy allows, requires explicit authority, scope, expiry, and residual risk; an exception never defaults to full access.

A "green dashboard" is insufficient if a cross-tenant test has not yet run.

## 24. Illustrative Python: Recovery Gate from Trusted Evidence

The following code is a **controlled decision model**, not a production module. It intentionally prevents callers from setting `recovered=true` to unlock all operations.

### Data Types and States

```python
from dataclasses import dataclass
from enum import Enum


class RecoveryMode(Enum):
    ISOLATED = "ISOLATED"
    VERIFIED_READ_ONLY = "VERIFIED_READ_ONLY"
    LIMITED_OPERATIONS = "LIMITED_OPERATIONS"
    NORMAL = "NORMAL"


@dataclass(frozen=True)
class RecoveryEvidence:
    # These values MUST be fetched from trusted verifiers/approval services.
    identity_verified: bool
    policy_verified: bool
    data_integrity_verified: bool
    source_trusted: bool
    reads_authorized: bool
    old_writer_fenced: bool
    effects_reconciled: bool
    audit_durable: bool
    dependencies_healthy: bool
    limited_release_approved: bool
    normal_release_approved: bool
    e2e_checks_passed: bool


def choose_recovery_mode(e: RecoveryEvidence) -> RecoveryMode:
    # Missing foundational evidence: serve no private data.
    if not all((
        e.identity_verified,
        e.policy_verified,
        e.data_integrity_verified,
        e.source_trusted,
        e.reads_authorized,
    )):
        return RecoveryMode.ISOLATED

    # Reads may be permitted if the read path is verified; all writes
    # remain blocked until subsequent gates pass.
    if not all((
        e.old_writer_fenced,
        e.effects_reconciled,
        e.audit_durable,
        e.dependencies_healthy,
    )):
        return RecoveryMode.VERIFIED_READ_ONLY

    # Not yet approved to transition to writes: stay read-only.
    if not e.limited_release_approved:
        return RecoveryMode.VERIFIED_READ_ONLY

    # Missing full-service approval and E2E evidence: limited writes only.
    if not (e.normal_release_approved and e.e2e_checks_passed):
        return RecoveryMode.LIMITED_OPERATIONS

    return RecoveryMode.NORMAL
```

### Enforcement Must Be Per-Action

```python
def may_execute(
    mode: RecoveryMode, action: str, *, authorized: bool
) -> bool:
    if not authorized:
        return False

    if mode is RecoveryMode.ISOLATED:
        return False

    if mode is RecoveryMode.VERIFIED_READ_ONLY:
        return action in {"invoice:read", "invoice:list"}

    if mode is RecoveryMode.LIMITED_OPERATIONS:
        return action in {
            "invoice:read", "invoice:list",
            "invoice:update-draft",  # Only when the workflow is approved.
        }

    # NORMAL still enforces per-resource authorization.
    return mode is RecoveryMode.NORMAL
```

### Limitations Not to Conceal

1. `RecoveryEvidence` is only a dataclass; it **does not verify signatures, issuers, provenance, or evidence TTL**. Callers could construct an all-`True` object if boundaries are unprotected.
2. `NORMAL` in the example is merely a mode; it **does not independently grant permissions**. `may_execute` takes `authorized`, assuming verification by a trusted policy. Production must check principal/action/resource/context at point of use.
3. `VERIFIED_READ_ONLY` is appropriate only if the **read path** and read data are sufficiently trusted. If data is poisoned or policies unverified, stay `ISOLATED`.
4. `LIMITED_OPERATIONS` allows a symbolic action set; real policies must bind tenant, resource, version, and per-action approvals rather than comparing strings alone.
5. No transaction/CAS/fencing exists in this snippet; **mode transitions must be persisted and enforced atomically** or via an authoritative source so gateways/apps never see conflicting state.
6. When old evidence expires or conditions shift, the system must **downgrade modes**. This function does not implement TTLs, approval revocation, or automated monitoring.
7. Never use self-declared `mode=NORMAL` from headers, queue payloads, or environment variables as a source of truth.

**Educational value:** the model forces designers to name explicit safety preconditions instead of booting the API and skipping authorization when a dependency is down.

## 25. Orchestrator: Do Not Equate "Command Success" with Completion

A recovery controller or runbook coordinates multiple systems with independent states. Pseudocode example:

```python
# PSEUDOCODE: underlying services must implement authentication, atomicity,
# fencing, approval, policy, and evidence durability.
def recover_tenant_scope(
    incident_id, tenant_scope, authority, verifier,
    backup_service, data_service, writer_control, audit, release
):
    approval = authority.require_incident_authority(
        incident_id, tenant_scope
    )
    audit.record_durable("recovery.started", approval.reference)

    writer_control.isolate_scope(tenant_scope)
    writer_control.fence_old_generations(tenant_scope)

    candidate = backup_service.select_candidate(
        incident_id=incident_id,
        scope=tenant_scope,
    )
    if not verifier.is_trusted_backup(candidate):
        raise RecoveryBlocked("UNTRUSTED_BACKUP")

    restored = data_service.restore_into_quarantine(
        candidate, tenant_scope
    )
    if not verifier.data_and_owner_integrity_ok(restored):
        raise RecoveryBlocked("INTEGRITY_UNKNOWN")

    if not verifier.identity_policy_revocation_ok(tenant_scope):
        raise RecoveryBlocked("AUTHORITY_NOT_VERIFIED")

    if not verifier.external_effects_reconciled(tenant_scope):
        raise RecoveryBlocked("SIDE_EFFECTS_UNRECONCILED")

    evidence = verifier.collect_evidence_bundle(tenant_scope)
    release.require_approved_mode_transition(
        incident_id=incident_id,
        scope=tenant_scope,
        evidence_ref=evidence.reference,
        requested_mode="VERIFIED_READ_ONLY",
    )
    audit.record_durable("recovery.read_mode_approved", evidence.reference)

    # Only after the mode change commits may the data plane
    # serve verified read actions.
    return evidence.reference
```

**Limitations:** this is not an auto-run script for production recovery. Real systems need a durably persisted state machine, idempotency/retries, rollback/halt paths, health/consistency checks, authoritative approvals, timeouts, and crash reconcilers for partially executed steps.

### Why Not Call `release.enable_all()`?

When recovering sensitive assets, moving from isolated to **read-only** and from read-only to **limited writes** requires separate gates. Every scope expansion is a **capability-granting decision** that must be checked and audited, never inferred from a previous step returning success.

## 26. Unit Testing the Recovery Gate

The goal is verifying that **missing any foundational evidence prevents reaching NORMAL**.

```python
from dataclasses import replace
import pytest


def good_evidence() -> RecoveryEvidence:
    return RecoveryEvidence(
        identity_verified=True,
        policy_verified=True,
        data_integrity_verified=True,
        source_trusted=True,
        reads_authorized=True,
        old_writer_fenced=True,
        effects_reconciled=True,
        audit_durable=True,
        dependencies_healthy=True,
        limited_release_approved=True,
        normal_release_approved=True,
        e2e_checks_passed=True,
    )


@pytest.mark.parametrize("missing", [
    "identity_verified",
    "policy_verified",
    "data_integrity_verified",
    "source_trusted",
    "reads_authorized",
])
def test_missing_core_trust_is_isolated(missing):
    e = replace(good_evidence(), **{missing: False})
    assert choose_recovery_mode(e) is RecoveryMode.ISOLATED


@pytest.mark.parametrize("missing", [
    "old_writer_fenced",
    "effects_reconciled",
    "audit_durable",
    "dependencies_healthy",
])
def test_missing_write_safety_is_read_only(missing):
    e = replace(good_evidence(), **{missing: False})
    assert choose_recovery_mode(e) is RecoveryMode.VERIFIED_READ_ONLY
    assert not may_execute(
        RecoveryMode.VERIFIED_READ_ONLY,
        "invoice:grant-share",
        authorized=True,
    )


def test_missing_limited_approval_remains_read_only():
    e = replace(good_evidence(), limited_release_approved=False)
    assert choose_recovery_mode(e) is RecoveryMode.VERIFIED_READ_ONLY


def test_missing_normal_approval_never_opens_full_service():
    e = replace(good_evidence(), normal_release_approved=False)
    assert choose_recovery_mode(e) is RecoveryMode.LIMITED_OPERATIONS


def test_authorization_is_still_required_in_normal_mode():
    assert not may_execute(
        RecoveryMode.NORMAL,
        "invoice:read",
        authorized=False,
    )
```

**Limitations:** unit tests only verify pure logic. An attacker could supply forged evidence without **identity verifiers and trusted data sources**; E2E tests must verify policies, backends, IAM, backup provenance, fencing, and how enforcement applies modes across every route.

## 27. Controlled Fault Injection and Chaos Testing

Drills must not break production without safe scope and conditions. Use sandboxes, synthetic data, quotas, and controlled permissions. Every experiment needs a **rollback plan, stop conditions, metrics, and an owner**.

### Test Categories

- **Process:** kill a worker between DB commit and queue ack.
- **Network:** network-isolate the old primary while keeping its process alive; verify fencing.
- **Storage:** delay writes, return timeouts, drop object versions, fill disk.
- **Identity:** make IdP/KMS unavailable, expire tokens, revoke roles.
- **Policy:** have PDP return `DENY` or `INDETERMINATE`, stale cache.
- **Data:** wrong backup checksum, schema mismatch, tenant metadata mismatch.
- **Queue:** duplicates, replays, reordering, DLQ redrives, poison messages.
- **Deployment:** wrong image digest, missing network policy, overly privileged service account.
- **Audit:** slow sink, lost acks, outbox retries, missing logs.
- **Capacity:** recovery replay flood, cache stampede, and DB overload.
- **Human process:** approver unavailable, break-glass expired, shift handoff.

### Fault Testing Principles

1. State the **invariant** and **failure injection point**.
2. Use sourced test data; never put raw secrets into logs.
3. Capture baseline and post-test state measurement methods.
4. Obtain approval and define stop thresholds if testing on near-production infrastructure.
5. Inspect **side effects**, not just API statuses.
6. Record `PASS/FAIL/UNKNOWN` strictly from evidence.
7. Restore the test environment and verify cleanup after the drill.

A chaos test that causes failures without **measurable security criteria** is merely creating a controlled outage, not proving recovery.

## 28. Secure Recovery Test Matrix

Use at least two tenants, valid/invalid actors, jobs with side effects, revoked credentials, and multi-version backups. Tests must cover both **permitted** and **denied** paths.

| ID | Scenario | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| REC01 | Process crash, no compromise suspected | Guarded restart, policies remain intact | API + config |
| REC02 | Restore valid backup | Data/schema/owner/version PASS before publish | Manifest + DB |
| REC03 | Backup checksum mismatch | Quarantined, never used for production | Restore verifier |
| REC04 | Backup created during compromise window | "Newest" is not assumed clean | Incident timeline + provenance |
| REC05 | Backup restore missing valid key | Does not open decryption via admin fallback | KMS + API |
| REC06 | Restore role of previously revoked user | Revocation remains effective | IAM/IdP + access test |
| REC07 | Stale token after restore | Rejected per revocation/expiry contract | Authn + session |
| REC08 | Policy service timeout | No new ALLOW granted | API + DB + storage |
| REC09 | Tenant A reads Tenant B's invoice post-restore | DENY, zero bytes/URLs | API/storage negative test |
| REC10 | Owner/tenant metadata corrupted | Asset quarantined, never assigned defaults | DB/object state |
| REC11 | Old primary stays alive after failover | Fencing blocks old generation writes | Storage/transaction |
| REC12 | Two workers claim the same job | At most one valid side effect | Job state + receipts |
| REC13 | Queue redelivers `COMPLETED` job | Does not produce second export/payment | Idempotency + artifact |
| REC14 | Worker crashes after provider commit | Reconciles receipt, no blind resubmit | Provider/ledger |
| REC15 | ZIP artifact exists without committed job | Private, no valid link | Object ACL + API |
| REC16 | Stale OCR index holds revoked document | Does not return snippet to caller | Search integration |
| REC17 | Authz cache holds pre-revoke ALLOW | Does not serve unauthorized data | Policy/cache/download |
| REC18 | Backup restored to overly permissive test env | Cannot read unauthorized production data | IAM + environment |
| REC19 | Image tampered without authorization | Does not deploy unverified artifact | Image provenance |
| REC20 | Recovery operator lacks approval | Cannot switch modes or restore out of scope | Control plane audit |
| REC21 | Break-glass expires | No ongoing admin access | Identity/session test |
| REC22 | Audit sink outage during role change | Complies with durable audit policy, no silent commit | DB/outbox/audit |
| REC23 | Duplicate log/audit replay | Does not turn one action into two commits | Event ID/dedup |
| REC24 | Data restored with incompatible schema | Does not open service; logs clear error | Migration tests |
| REC25 | Old KMS key suspected compromised | Key usage restricted, controlled rotation/recovery | Key inventory/IAM |
| REC26 | DNS/routing switches primary | No write traffic reaches stale writer | Network/fencing |
| REC27 | Recovery replay creates heavy load | Bounded queues/concurrency, other tenants not starved | Load/worker metrics |
| REC28 | Worker cleans workspace using client-supplied path | Does not delete out-of-scope assets | Cleanup IAM |
| REC29 | Staging/public bucket default misconfigured | Newly restored data not published publicly | Object config |
| REC30 | Client already downloaded copy prior to revoke | Accurately reports revocation boundary limits | Grant lifecycle |
| REC31 | One gate `UNKNOWN` while dashboard shows healthy | Does not transition to `NORMAL` | Mode controller |
| REC32 | Monitoring detects integrity error after limited open | Downgrades/isolates exact scope | State/event + API |
| REC33 | Image rollback to vulnerable version | Blocks unreviewed "auto rollback" | Deployment policy |
| REC34 | Concurrency test with 100 requests in `READ_ONLY` | Zero write side effects | API/DB/queue |
| REC35 | Multi-region replication slower than RPO | Reports actual RPO and reconciles, no false success | WAL/replica evidence |
| REC36 | Recovery logs/traces with synthetic token | Never logs raw credentials | SIEM/APM canary |

### Given–When–Then: Four Pivotal Cases

```text
Given: User A's export role was revoked after the backup timestamp.
When: The identity DB is restored from the older snapshot.
Then: A does not regain export permissions.
And: The revocation journal or authoritative identity source is reconciled.

Given: Old primary is network-partitioned while its process remains alive.
When: Secondary assumes writer role under a new generation.
Then: All writes carrying the old generation are rejected by storage.
And: At most one valid commit occurs for the same logical operation.

Given: Worker created a ZIP but crashed before committing the job.
When: Queue redelivers the message.
Then: Worker reconciles state/version and keeps the artifact private.
And: Does not issue unauthorized URLs or public ZIPs.

Given: Recovery dashboard shows healthy while backup integrity is UNKNOWN.
When: Operator requests opening full user traffic.
Then: Gate denies NORMAL.
And: Only independently verified operations may run if policy allows.
```

## 29. Minimum Runbook for Verified Recovery

A good runbook is **actionable and has clear stop points**, not just a list of shell commands.

### Required Fields

| Field | Purpose |
| --- | --- |
| Incident ID and severity | Link incident and evidence |
| Owner/incident commander | Who holds decision authority |
| Asset/tenant/action scope | Prevent overly broad recovery |
| Compromise vs. outage indicators | Distinguish strategy |
| Invariants and modes | What must remain true |
| Recovery source/version | Backups, WAL, images, policies, keys |
| Preconditions and approvals | Prerequisites before privileged actions |
| Guarded commands/operations | Exact resource IDs, no arbitrary paths |
| Expected evidence | Checksums, states, policies, test outputs |
| Failure/halt conditions | When to stop and re-isolate |
| Audit events and retention | Preserve evidence, never log secrets |
| Rollback/roll-forward strategy | Handling when a new step worsens state |
| Residual risks/unknowns | What cannot yet be proven |
| Exit criteria | When to switch modes / hand over |
| Post-recovery review | Owner and timeline for follow-up |

### Layer-by-Layer Reconciliation Procedure

```text
[ ] Identity and control plane have trusted sources.
[ ] Connectivity paths and old writers are controlled.
[ ] Backups/snapshots/WAL have verified provenance and integrity.
[ ] Data, owners, tenants, grants, and schemas are valid.
[ ] Revocation/key/credential state has been reconciled.
[ ] Job side effects, idempotency, and queues are handled consistently.
[ ] Caches/indexes/temporary artifacts are classified, rebuilt, or quarantined.
[ ] Recovery audits meet policy, explicitly noting any GAP if present.
[ ] E2E negative tests and canaries pass on direct and indirect paths.
[ ] Reopening is scoped/moded with rate and concurrency caps.
[ ] Monitoring, stop conditions, and on-call accountability are active.
```

**Do not run every step "ad-hoc by hand" under a shared admin account.** Runbooks should tie into tooling enforcing individual identity, approvers, versions, and auditing for privileged operations.

## 30. Observability, Metrics, and Recovery Exit Criteria

An orchestrator may report `recovered` without evidence of user correctness or security.

### Metrics to Watch

- **Actual RTO/RPO** per service/data class versus targets.
- **Unreconciled assets/permissions count**, including orphans, stale grants, and metadata mismatches.
- **Count of `PENDING/RUNNING/UNKNOWN` jobs**, retries, and duplicate side effects.
- **Old writer attempts blocked** by fencing.
- **Cache/index version lag**, count of un-rebuilt documents.
- **Authn/authz DENY/INDETERMINATE**, post-restore 401/403s, and bypass paths.
- **Key rotation/revocation progress**, credentials still using old versions.
- **Audit outbox backlog/gaps**, privileged actions lacking evidence.
- **Error rates, P95/P99 latency, dependency saturation**, queue lag, rate limiting.
- **Restore verification failures**, backup age/checksum/provenance.
- **Scopes/tenants currently in `ISOLATED/READ_ONLY/LIMITED/NORMAL`**.
- **Recovery gate false positives** and operability of essential paths.

### Never Put Secrets in Metric Labels

Never put raw bearer tokens, passwords, signed URLs, private file paths, or invoice contents into logs, traces, or metric labels. For tenant/resource IDs, consider pseudonymous references, cardinality, and query permissions.

### Mode Transition Criteria

For example, transitioning from `VERIFIED_READ_ONLY` to `LIMITED_OPERATIONS` requires:

1. Identity, policy, and data integrity PASS.
2. Fencing and side-effect reconciliation PASS.
3. Audit durability satisfied for write operations.
4. DB/queue/provider capacity and resource budgets meet tested thresholds.
5. Valid approval from owner/incident authority.
6. Passing negative tests for cross-tenant access, stale grants, replay, and direct storage.
7. Active rollback/halt conditions and monitoring.

**Do not turn measurement criteria into theater:** a single "all-green" event is insufficient if underlying checks never ran.

## 31. Downgrading When Errors Appear After Reopening

A recovery process is incomplete if it **only knows how to scale service up**.

### Downgrade Triggers

- New integrity checksum, schema, or tenant-owner mismatch appears.
- A revoked token or role still grants access.
- An old writer commits after failover.
- An export output contains a cross-tenant object.
- Audit/transaction evidence cannot meet requirements for writes.
- Anomalous egress or newly discovered secret exposure occurs.
- A dependency begins returning indeterminate outcomes above threshold.
- Worker queue replay produces duplicate side effects.
- A capability is exposed publicly out of scope.

### Downgrade Actions

- **Close the exact affected action/scope** when boundaries are strong; otherwise widen isolation.
- Block new side effects, fence writers, pause at-risk queues.
- Preserve evidence needed for investigation and report the incident.
- Revoke or restrict credentials/grants once approved.
- Never use "temporarily skip authorization" to fix an outage.
- Downgrade modes using an **atomic/versioned** operation, accounting for propagation and cache delays.
- Require re-verification before upgrading again.

## 32. Common Misconceptions

**"Pods are back up means recovery is done."** No. Process health does not prove data integrity, IAM, keys, or revocations.

**"The newest backup is the best backup."** Not if that window already suffered compromise, corruption, or ransomware.

**"Restoring an old snapshot restores all permissions cleanly."** False. Revoked privileges or compromised credentials post-snapshot must still be enforced.

**"Read-only mode is always safe."** Not if data, policies, or read permissions are untrusted. Then isolation or narrower scoping is required.

**"Having two replicas prevents data loss."** No. Replicas can replicate corruption; replication lag and split-brain must be managed.

**"A distributed lock guarantees a single writer."** Not necessarily. Check lease timeouts, fencing, and whether storage rejects stale writers.

**"Code rollback rolls back sent transactions."** Not for external side effects like payments/emails or already-issued signed URLs.

**"At-least-once queues mean just reprocess everything."** No. Retries require idempotency, state/version checks, actor scope, and provider receipts.

**"KMS/encrypted backups solve all secure recovery."** No. Backups can hold bad metadata/roles; keys can be compromised or lost.

**"No audit events means no actions happened."** No. Pipelines can drop events or unmonitored bypass paths may exist.

**"Passing positive tests is enough."** No. You need **negative tests** inspecting bytes, signed URLs, DBs, objects, IAM, and external transactions.

**"Fail secure means blocking the entire system indefinitely."** No. Design isolated zones, authorized essential paths, and evidence-backed restoration plans.

**"Open broad admin rights in an emergency and clean up later."** Very risky. Break-glass requires approval, scope, TTL, auditing, individual credentials, and revocation.

**"A restore script exiting cleanly guarantees RPO."** No. Measure actual loss/lag and reconcile post-snapshot state.

**"Security only needs data restored; caches, logs, and indexes fix themselves."** False. Derived copies can be stale or leak cross-tenant data.

## 33. Illustrative ADR: Recovering to a Secure State

```yaml
# ADR is an illustrative decision record, not self-executing.
decision_id: ADR-RESILIENCE-RECOVERY-002
title: recover-to-verifiable-secure-state
status: proposed
scope:
  - multi-tenant-invoice-platform
  - metadata-database-and-private-storage
  - identity-and-policy
  - queue-and-export-workers
  - audit-and-backup-restore
goals:
  - preserve-confidentiality-and-integrity-before-full-release
  - meet-availability-objectives-with-safe-degraded-modes
  - preserve-revocation-and-idempotent-side-effects
invariants:
  - no-unverified-identity-or-policy-allow
  - no-cross-tenant-data-access
  - no-stale-writer-commit
  - no-duplicate-external-side-effect
  - no-publication-before-artifact-integrity-and-authz
  - no-resurrection-of-revoked-credentials
  - privileged-actions-have-durable-audit
recovery_modes:
  - ISOLATED
  - VERIFIED_READ_ONLY
  - LIMITED_OPERATIONS
  - NORMAL
decisions:
  - isolate-and-verify-source-before-restore
  - validate-backup-provenance-integrity-and-schema
  - reconcile-revocation-from-authoritative-source
  - fence-old-writers-before-new-write-admission
  - reconcile-jobs-and-external-provider-receipts
  - quarantine-derived-data-until-authorized
  - require-evidence-backed-approved-mode-transition
  - support-automatic-downgrade-on-critical-invariant-failure
verification:
  - corrupted-backup-negative-test
  - stale-revocation-after-restore-test
  - split-brain-fencing-test
  - queue-replay-idempotency-test
  - tenant-isolation-and-cache-tests
  - audit-outage-and-break-glass-tests
  - mixed-load-gradual-release-drill
residual_risks:
  - already-exfiltrated-or-downloaded-copies
  - backup-and-external-provider-evidence-gaps
  - cross-region-clock-and-replication-lag
  - privileged-operator-compromise
  - unknown-state-of-partially-completed-effects
owners:
  - security-incident-owner
  - platform-recovery-owner
  - billing-data-owner
```

An ADR supports reviews only when it specifies **owners, scope, alternatives, evidence, and re-evaluation triggers**. Never treat merging an ADR as completing a restore drill or enforcing policies.

## 34. Practical Exercise: Recovering a SaaS After a Region Outage and Token Leak

**Context:** An invoice SaaS runs APIs in two regions, PostgreSQL, object storage, Redis authz cache, an export queue, and KMS. Region A loses connectivity. Region B is promoted to primary. However, Worker A is still running with an old token; the system lacks fencing and relies solely on a TTL lock. The latest DB backup is 20 minutes old. During that window, User A's exporter role was revoked, an invoice was shared with a partner, and a payment was accepted by the provider. An export worker API key is suspected to appear in logs. Redis still holds stale `ALLOW` entries. Operations proposes: "Quickly restore the backup, turn on all APIs, and patch things up afterward."

### Requirements

1. **Draw an asset and trust-boundary diagram:** clients, gateway, API, IdP, policy, DB, KMS, storage, queue, workers, audit, and backups.
2. **Write at least 10 invariants** covering identity, tenants, grants, writers, payments, queues, keys, auditing, artifacts, and retention.
3. **Break down the incident by failure class:** region loss, split-brain risk, stale authz, credential leak, 20-minute state loss, partial external side effects.
4. **Define initial isolation scope:** Writer A, export worker credentials, at-risk queues; which reads still have enough evidence to serve?
5. **Select recovery sources:** pre-compromise backups, WAL/ledger, IdP/revocation journal, object versions, and provider receipts.
6. **Design fencing:** Region B's generation, storage rejecting Generation A, and conditions to open writes.
7. **Design queue replay:** classifying `PENDING/RUNNING/COMPLETED/UNKNOWN` jobs, idempotency, and external effect reconciliation.
8. **Prevent role resurrection:** combine DB backup with newer authoritative revocations, cache invalidation, and token policies.
9. **Handle the suspected leaked API key:** permission scope, revocation/rotation, inspecting logs and copies—not just deleting log lines.
10. **Write a three-phase reopening runbook:** `ISOLATED → VERIFIED_READ_ONLY → LIMITED_OPERATIONS → NORMAL`, with per-gate evidence.
11. **Write at least 12 negative tests**, covering old writer, User A exporting post-revoke, old messages, duplicate payments, policy timeouts, stale caches, wrong-schema backups, old credentials, external URLs, audit outages, and accidental backup deletion.
12. **Write an ADR and risk register**, defining justified RTO/RPO, actual recovery times, residual risks, and owners.

### Solution Hints

- **Do not open all APIs** merely because Region B is online. First establish a **single authoritative writer** and current permissions.
- The 20-minute-old backup **must not resurrect** A's exporter role; revocations and credential compromises must be reconciled from trusted sources outside the old snapshot.
- Because the provider already accepted the payment, do not re-create the payment via blind replay; use idempotency/provider receipts.
- Stale `ALLOW` caches must be invalidated; authorization is still checked when accessing data.
- The suspected leaked export worker token needs rotation/revocation and an **IAM blast-radius review**; overly broad service accounts must be tightened.
- Queues should pass only job IDs; workers check authoritative job state and **fencing** before side effects.
- Artifacts stay in private/staging until job/owner/version/permissions are verified.
- The runbook includes approvals, rollback/downgrade, cross-tenant permission tests, durable auditing, and SLO monitoring.
- Declare recovery secure only when **no unresolved gaps remain** in mandatory invariants; risks that cannot be eliminated must be documented and formally approved.

## 35. Checklist for Recovering to a Secure State

- [ ] Incident type clearly identified: outage, corruption, misconfiguration, compromise, ransomware, or unknown.
- [ ] Asset inventory covers dependencies, data, identities, policies, keys, jobs, caches, backups, and audits.
- [ ] RTO/RPO have owners and are measured; time/data targets alone do not prove security.
- [ ] Verified **security invariants** exist and are prioritized by impact.
- [ ] Safe states are defined by **scope/action**, not a boolean `healthy`.
- [ ] Read-only opens only when identity, data, and read-path authorization are verified.
- [ ] `ISOLATED/READ_ONLY/LIMITED/NORMAL` modes exist with upgrade and downgrade criteria.
- [ ] During incidents, trusted authority, approvals, scope, evidence, and auditing operate.
- [ ] Recovery sources verify provenance, integrity, consistency, timestamp, and retention.
- [ ] Never blindly pick the "newest" backup when compromise/corruption is possible.
- [ ] Restore into isolation or strong boundaries; do not immediately publish restored objects.
- [ ] IaC/images/dependencies/trust anchors/service identities verified; do not reuse suspected compromised runtimes.
- [ ] Roles, ACLs, sessions, share grants, and post-backup revocations reconciled against current authority.
- [ ] Suspected compromised credentials/keys have revocation/rotation and blast-radius control plans.
- [ ] Old workers/regions **fenced at the write enforcement point**, not just trusting lease timeouts.
- [ ] Data/DB migrations, constraints, tenant owners, classifications, and versions verified.
- [ ] Never replay queues/jobs with unknown state or `COMPLETED/EXPIRED/CANCELLED` jobs as new work.
- [ ] Idempotency, provider receipts, outboxes, and partial side effects reconciled before resuming.
- [ ] Stale authz caches, search indexes, previews/exports, and derived data invalidated/rebuilt/quarantined.
- [ ] Staging/partial artifacts have no public access and undergo owner/generation-scoped cleanup.
- [ ] Backups, snapshots, restore/test environments, and debug dumps have distinct permissions, retention, and lifecycles.
- [ ] Never use policy/IdP/KMS/audit failures as an excuse to bypass authn/authz or fall back to admin.
- [ ] Audits of privilege changes, data restores, break-glass, and mode transitions persist durably per policy.
- [ ] Never log raw tokens, keys, private data, or signed URLs in recovery logs/traces.
- [ ] Positive tests serve valid data and **negative tests** cover cross-tenant, stale revokes, old writers, replay, and backup poisoning.
- [ ] Tests inspect **DB, storage, queues, URLs, caches, IAM, and external effects**, not just HTTP 200/503.
- [ ] Load/canary tests and rate/concurrency budgets prevent recovery from causing secondary overloads.
- [ ] Monitoring/alerts detect broken invariants **post-reopening** with immediate downgrade/re-isolation paths.
- [ ] Every `UNKNOWN` condition has an owner and resolution deadline; never auto-promoted to PASS.
- [ ] Rehearsed runbooks include stop conditions, rollback/roll-forward, and accountable owners.
- [ ] ADR, residual risk register, and review triggers exist for region, KMS, backup, schema, policy, or deployment changes.

## Conclusion

**Recovering to a secure state** is not merely getting services running again; it is the **evidenced restoration of security properties required for a system to serve safely**. Design starts by defining **security invariants, trusted data and identity sources, recovery boundaries, and RTO/RPO alongside security limits**, then orchestrating **isolation → verified restore → reconciliation of permissions, transactions, keys, and writers → phased reopening → monitoring with downgrade capability**. Pay close attention to classic distributed-system failure modes: **split-brain, stale revocations, replays, partial side effects, backup poisoning, and audit gaps**. Combining **secure defaults, fail secure, least privilege, complete mediation, minimized sharing, defense in depth, and resilience** restores **appropriate availability without opening unauthorized access or transactions while recovering**.
