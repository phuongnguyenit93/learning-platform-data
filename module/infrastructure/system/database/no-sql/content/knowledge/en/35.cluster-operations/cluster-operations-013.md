# Incident Runbooks, Operational Permissions, and Verification Evidence

A NoSQL system often operates under conditions that cannot be fully observed on a single dashboard: data sharded across many nodes, unsynchronized replicas, retrying requests, caches holding stale versions, lagging CDC pipelines, and read/write paths running at different consistency levels. During an incident, an apparently simple action—restarting a node, switching leaders, purging a queue, lowering consistency levels, or restoring a backup—can make recovery harder if the operator lacks clarity on authorization, safety preconditions, and verification evidence.

Consider this scenario:

```text
14:02  Order-write API begins timing out.
14:04  One replica stops responding.
14:05  Dashboard shows write throughput dropping.
14:06  One operator suggests restarting the entire cluster.
14:07  Another operator suggests lowering write consistency.
14:08  CDC consumer is still updating a read model.
```

You cannot pick a remediation merely from “errors are high.” You need to know:

- **Actual impact:** which requests are failing—reads or writes, a single tenant or the entire system?
- **Data invariants:** did any transactions commit while the client lost the ACK; could duplicate orders or payments occur?
- **Cluster state:** what are the leader/replicas, quorum, network partitions, disks, compaction, and hot shards doing?
- **Authority:** who is permitted to view logs, restart a node, alter consistency settings, or restore data?
- **Evidence:** what metrics were captured before/after, from what source, at what timestamp, and do they prove the incident is truly over?

This lesson—**NoSQL Database → Cluster Operations → Incident Runbooks, Operational Permissions, and Verification Evidence**—builds a practical discipline around **structured runbooks, risk-tiered permissions, and verifiable evidence**. Examples draw on cluster models from MongoDB, Cassandra/ScyllaDB, Redis, and DynamoDB, though these operational principles apply broadly across NoSQL systems.

> **Scope and notice:** commands, thresholds, and timelines below are illustrative only. Exact command names, safety preconditions, required privileges, and capabilities vary by product, version, topology, managed vs. self-managed deployment, and organizational policy. Never run data- or topology-mutating commands in production without checking an approved runbook. Even read-only inspection commands can consume heavy resources or expose sensitive data; bound their scope and store evidence securely.

---

## 1. What Is a Runbook, and Why Does It Need More Than a Command List?

A **runbook** is a repeatable execution procedure for a defined operational scenario. A strong runbook answers:

1. **When to use it?** Triggers, alerts, and symptom scope.
2. **Who is accountable?** Incident commander, operator, observers, and owners.
3. **What must be verified beforehand?** Health, data safety, quorum, backups, traffic, and dependencies.
4. **What comes first?** Observation, blast-radius isolation, risk reduction, root-cause mitigation.
5. **Who is authorized to execute?** Permissions, approvals, break-glass, and segregation of duties.
6. **What is the maximum blast radius?** One node, one shard, one tenant, or the full cluster.
7. **What are the stop conditions?** When a step spikes errors, deepens replica lag, or threatens data loss.
8. **How is success verified?** Metrics, read/write probes, consistency, and reconciliation.
9. **What if it fails?** Rollback or transition to a recovery procedure.
10. **What evidence is preserved?** Timelines, commands, outcomes, state changes, and decisions.

A wiki page saying only:

```text
If database slow:
    restart database
```

is not a trustworthy runbook. It lacks identification criteria, permission boundaries, quorum impact analysis, and post-action verification evidence.

## 2. Distinguishing Playbooks, Runbooks, and Postmortems

| Document | Purpose | Core Contents |
| --- | --- | --- |
| **Playbook** | Guide response to an incident class | Triage, escalation, decision branches |
| **Runbook** | Execute a concrete sequence of actions | Preconditions, commands, permissions, stop/verify gates |
| **Checklist** | Remind operators of mandatory checks | Confirmed items |
| **Decision record** | Document high-risk choices | Chosen option, rationale, approver, timestamp |
| **Evidence pack** | Preserve verifiable proof | Metrics, traces, logs, states, hashes |
| **Postmortem / RCA** | Learn from the incident once stabilized | Timeline, root cause, contributing factors, action items |

One incident may invoke multiple documents, but never confuse them:

- A `restore` runbook **does not replace** approval workflows for destructive operations.
- A log showing a command ran **does not prove** data is valid after recovery.
- A well-written postmortem **does not replace** real production-state evidence.

## 3. Three Objectives That Must Never Be Conflated

In NoSQL operations, balance:

**Data safety:**

```text
Never lose a write acknowledged as durable under the contract.
Never record duplicate business transactions.
Never leak another tenant's data.
Never resurrect deleted records.
```

**Service availability:**

```text
APIs accept, read, and write within SLO bounds.
Error and disruption durations are minimized.
```

**Diagnostic fidelity (observability / evidence):**

```text
Know exactly which actions took place.
Hold verifiable proof of correctness and recovery extent.
```

Lowering consistency or serving deeply stale caches to drop error rates **may boost apparent availability while breaking the data contract**. A restore that brings the cluster `UP` while dropping committed writes still fails data safety.

## 4. Incidents Must Be Classified by Business Impact

An **illustrative** severity table (organizations must tailor their own):

| Severity | Example | Response |
| --- | --- | --- |
| SEV-1 | Critical transactions broadly disrupted; suspected data loss/corruption or data leak | Incident command, risk isolation, owners plus security/data teams |
| SEV-2 | A primary service severely degraded, prolonged impact, or multiple tenants affected | Urgent escalation, load shedding, and root-cause triage |
| SEV-3 | Bounded degradation or non-critical subsystem impact | Controlled on-call resolution |
| SEV-4 | Alert or anomaly with no current SLO impact | Investigate and schedule change |

A bug affecting just one tenant yet involving money or sensitive PII **can still be SEV-1**, regardless of low request volume. Never classify severity from HTTP 5xx percentages alone.

## 5. Roles During an Incident

Smaller incidents may combine hats, but keep responsibilities distinct:

| Role | Responsibility |
| --- | --- |
| **Incident commander (IC)** | Coordinates response, maintains big picture, ratifies decisions |
| **Technical lead / DB owner** | Evaluates topology, correctness, and remediation options |
| **Operator** | Executes authorized actions and records results |
| **Scribe / evidence owner** | Captures timeline, links, command outcomes, approvals |
| **Communications lead** | Updates stakeholders and status channels |
| **Security / privacy lead** | Directs response upon suspected intrusion or data leak |
| **Application owner** | Verifies read/write semantics, idempotency, caller impact |
| **Data recovery owner** | Owns backups/restores, RPO/RTO, and data reconciliation |

Not every participant holds database admin privileges. Being present in an incident channel **never grants authorization for destructive operations**.

## 6. Risk-Tiered Operational Permissions

A tiered governance model:

| Tier | Example Actions | Authorization / Controls |
| --- | --- | --- |
| **R0 — Observe** | Dashboards, redacted logs, health endpoints | Read-only observability and auditing |
| **R1 — Reversible load relief** | Throttle background jobs, pause non-critical features | On-call owner, with stop/restore steps |
| **R2 — Controlled operational change** | Restart one instance, drain traffic off a node per runbook | Authorized operator, preflight checks |
| **R3 — Topology / consistency change** | Reconfigure replication, leader handoffs, shard moves | DB lead, elevated approval |
| **R4 — Potential data loss / destruction** | Force reinitialize, overwrite restore, delete/reset data or checkpoints | Data owner, two-person/break-glass approval per policy |

These tiers represent a **governance model**, not literal NoSQL role names. Even a seemingly R0 command like a full-table scan or collection-wide trace can impose heavy load and require higher controls.

## 7. Least-Privilege Principles for Operations

Separate duties clearly:

```text
incident-observer
    -> read metrics + limited logs.

database-operator
    -> approved operational commands on specific cluster.

schema-migrator
    -> scoped DDL under change window.

backup-reader
    -> inspect/obtain approved backups.

restore-operator
    -> restore into approved target with explicit approval.

security-administrator
    -> manage credentials/roles, independent of routine writes.
```

Effective permissions can come from multiple layers:

- Cloud IAM roles and resource policies.
- Database-native users and roles.
- Kubernetes RBAC.
- Bastion, SSH, and cluster management tools.
- Deployment automation pipelines.
- Backup and object-storage access.
- Monitoring and log-platform permissions.

**Evaluate effective permissions across all layers**, not solely database roles. A Kubernetes admin can restart pods or inspect secrets even without a database user account.

## 8. Break-Glass Accounts Are Not Everyday Credentials

**Break-glass** is a temporary elevation mechanism for regaining control or handling severe emergencies.

Workflow:

1. Verify trigger criteria.
2. Attach incident ID, scope, and justification.
3. Require strong authentication and policy review.
4. Grant time-bounded roles or credentials.
5. Audit who used it, from where, and every action executed.
6. Narrow scope as tightly as possible.
7. Revoke immediately once handled.
8. Verify privileges are gone, including existing open sessions/connections.
9. Audit every change applied during the session.

Never store root secrets in runbooks, group chats, or source code as a “backup plan.”

## 9. Require Action-Specific Approvals, Not Just Incident Approval

Example:

```text
Incident declared at 14:05.
IC approved investigation.
```

That **does not mean** the IC approved:

```text
Force new primary.
Reduce quorum.
Delete replica data directory.
Reset CDC checkpoint.
Restore yesterday backup over production.
```

For high-risk actions, evidence should record:

```text
Action:
Scope:
Reason:
Expected benefit:
Potential data-safety impact:
Preconditions:
Approver(s):
Operator:
Rollback/recovery:
Stop condition:
Start time:
```

“Fix the database ASAP” is never sufficient evidence that a destructive change was authorized.

## 10. Standard Runbooks Should Carry Front Matter

Example template:

```yaml
runbookId: "nosql-replica-lag-01"
title: "Diagnose and mitigate replica lag"
ownerTeam: "database-platform"
version: "2.1"
reviewDate: "YYYY-MM-DD"
applicableProducts:
  - "<engine-version-range>"
applicableTopologies:
  - "replicated-cluster"
trigger:
  - "replica lag exceeds approved threshold"
severityGuidance: "assess business impact first"
requiredRole: "incident-observer"
elevatedActions:
  - action: "restart-one-replica"
    role: "database-operator"
    approval: "per production change policy"
stopConditions:
  - "quorum at risk"
  - "data divergence evidence"
verification:
  - "lag recovers"
  - "app reads satisfy consistency contract"
```

This is a **suggested runbook schema**, not live configuration for MongoDB, Cassandra, or Redis. Verify exact versions and thresholds against your running system.

## 11. Runbook States and Review Lifecycle

A runbook moves through states:

```text
DRAFT
    -> REVIEWED
    -> APPROVED
    -> ACTIVE
    -> NEEDS_REVIEW
    -> RETIRED
```

Track:

- Owner.
- Date last rehearsed.
- Applicable cluster/driver versions.
- Last topology change.
- Which commands may only run in isolated environments.
- Required permissions.
- Prior failures encountered while following the runbook.
- Branches obsoleted by managed service upgrades.

**A year-old runbook can be more dangerous than none at all if operators assume every command still holds.**

## 12. Observe First, Act Second

Initially, gather:

```text
Cluster health
Topology and node roles
Read/write availability
Client errors and latency
Disk/CPU/memory/network
Replication lag
CDC and projection lag
Backups/recovery state
Deployment/config timeline
Auth/security anomalies
```

Never let evidence gathering stall an urgent, clear safety intervention—but whenever possible, capture a **pre-change snapshot** to compare before vs. after.

A decision grounded in 30-minute-old state may no longer be valid at execution time. Attach timestamps and freshness bounds to preconditions.

## 13. Preserving Evidence Is Part of Incident Response

During a prolonged incident:

- Logs rotate away.
- Autoscalers replace pods.
- Replica lag spikes and clears transiently.
- Metrics roll up and lose granularity.
- CDC checkpoints advance.
- Cache entries evict.
- Incident chat messages get edited.
- Restarted systems lose prior in-memory state.

Capture **evidence snapshots with time ranges, sources, and provenance**. Never retain more raw personal data than policy permits; use aggregation, redaction, and access-controlled evidence stores.

## 14. What Constitutes Evidence?

Strong operational evidence includes at minimum:

| Field | Example | Purpose |
| --- | --- | --- |
| Incident ID | `INC-EXAMPLE-20261114-001` | Traceability |
| Collected at | UTC timestamp with offset | Time of capture |
| Target | Cluster / region / shard / node | Exact scope |
| Source | Dashboard / API / command / trace | Origin |
| Collector | Operator or automation identity | Accountability |
| Command / query | Redacted text and safe parameters | Reproducibility |
| Result | Counts, state, error, metric | Observation |
| Time window | `14:00–14:10 UTC` | Context |
| Artifact digest | SHA-256 where applicable | Tamper detection |
| Access classification | Internal / Restricted | Security |
| Interpretation | What it indicates vs. what remains unproven | Prevent leaps of logic |

A cropped screenshot saying “CPU 80%” without a time window, node/region, and timestamp is rarely sufficient evidence to authorize a leadership switch.

## 15. Operational Signals Differ from Data Correctness Proof

Example:

```text
Cluster reports GREEN.
All nodes respond.
HTTP 200 rate back to normal.
```

These signals partially confirm **availability**.

They do not automatically prove:

```text
Every acknowledged write still exists.
No duplicate payment effect.
No stale overwrite after failover.
All deletes propagated.
No CDC event permanently lost.
```

Also collect **data correctness evidence**:

- Authoritative record/version checks.
- Reconciliation by business identity.
- Unique contribution / processed-event receipts.
- Source–projection key, revision, and hash comparisons.
- Tombstone/delete verification.
- Transaction invariant checks.
- Post-restore validation when data recovery occurred.

## 16. Time Synchronization and Clock Skew in Timelines

An incident timeline may show:

```text
App log:       14:03:12 UTC
Database log:  14:03:08 UTC
Broker log:    14:03:15 UTC
```

When clocks skew, never infer “the database event happened before the app call” from wall-clock timestamps alone.

Enforce:

- Consistent UTC / offset-aware timestamps.
- Explicit timezone and format.
- NTP/time-sync monitoring.
- Correlation by request, trace, and event IDs.
- Monotonic timers for intra-process durations.
- Source sequences or commit offsets for causal ordering.
- Documented timestamp uncertainty in RCAs.

An app request timestamp and a DB log entry lacking a shared correlation ID **do not prove causality**.

## 17. Controlled Log Collection

Capture:

```text
event timestamp
service/component
cluster/region/host
severity/code
request or trace ID
query shape
retry count
error class
target partition/shard
```

Never copy into general logs:

```text
database password
access token
full connection URI with secret
raw payment payload
PII document body
private key
```

If a security investigation requires sensitive evidence, handle it under restricted custody and permissions—never paste it into public incident channels.

## 18. Evidence Integrity and Hashes

When archiving evidence files:

```text
incident-001-cluster-health-redacted.json
incident-001-timeline.csv
incident-001-metrics.png
```

You can compute SHA-256 digests to detect post-collection tampering.

Keep clear boundaries in mind:

- A hash proves **the file bytes match what was hashed**.
- A hash does not prove the source told the truth.
- A hash does not prove the timestamp is authentic.
- If a privileged actor could alter both file and digest, rely on immutable storage or audit signatures.
- A hash never makes sensitive data safe for broad sharing.

Maintain a **chain of custody** matching organizational policy and data sensitivity.

## 19. Sample Evidence Manifest

```json
{
  "incidentId": "INC-EXAMPLE-001",
  "collectedAt": "2026-11-14T08:10:00Z",
  "environment": "production",
  "system": "orders-nosql",
  "region": "example-region",
  "collectorRole": "incident-observer",
  "source": "read-only cluster health API",
  "commandCategory": "OBSERVE",
  "timeWindow": {
    "from": "2026-11-14T08:00:00Z",
    "to": "2026-11-14T08:10:00Z"
  },
  "artifact": "health-redacted.json",
  "sha256": "<computed-digest>",
  "sensitivity": "internal-restricted",
  "interpretation": "One replica lagging",
  "limitations": "Does not prove all acknowledged writes durable"
}
```

This is an illustrative template. Replace `<computed-digest>` with the real checksum when archiving an artifact; never invent placeholder hashes and call them evidence.

## 20. Decision Log

A decision log entry:

```text
08:12 UTC
Decision: pause non-critical analytics backfill.
Scope: analytics worker only; not payment CDC.
Reason: source read IOPS saturated.
Evidence: disk read 95% + API p99 spike + backfill started 08:00.
Owner: database lead.
Approver: incident commander.
Expected result: source p99 improves without losing queued work.
Verification at: 08:15 UTC.
Rollback: resume worker with bounded rate.
```

Also log **rejected risky options and why**:

```text
Not chosen:
    reduce write consistency — could violate durability contract.
```

This keeps RCAs grounded in real-time decision context rather than hindsight distortion.

## 21. Four Phases of Incident Response

```mermaid
flowchart TD
    A[Detect and declare] --> B[Triage and preserve evidence]
    B --> C[Contain or mitigate safely]
    C --> D[Recover and verify]
    D --> E{Safety + SLO + evidence pass?}
    E -->|No| B
    E -->|Yes| F[Monitor and handoff]
    F --> G[Postmortem and runbook update]
```

Response is rarely purely linear: if signs of data loss emerge after mitigation, return to triage and escalate severity. Never declare “resolved” just because a sequence of commands finished.

## 22. The First 15 Minutes: An Illustrative Cadence

**Minutes 0–3**

- Confirm alert and user impact.
- Open incident ID and coordination channel.
- Assign IC, technical lead, and scribe.
- Check for suspected data corruption or security exposure.

**Minutes 3–8**

- Snapshot metrics, topology, and recent changes.
- Isolate scope: reads vs. writes, tenants, regions, shards.
- Check recent deploys, failovers, and traffic surges.
- Freeze unrelated changes if necessary.

**Minutes 8–15**

- Choose the **least destructive risk-reduction step**.
- Record approval, scope, and stop conditions.
- Execute and measure results.
- Escalate if quorum, data safety, or security is uncertain.

Durations illustrate disciplined cadence, **not a rigid SLA for every incident**.

## 23. First Triage Question: Read Failure or Write Failure?

Separate:

```text
Read error:
    GET/QUERY timeouts
    stale reads
    incorrect results
    permission errors
```

from:

```text
Write error:
    INSERT/UPDATE timeout
    CAS conflict
    quorum unavailable
    commit UNKNOWN
    duplicate effects
```

An incident can hit both, yet mitigations differ:

- Missing indexes/scans slow down reads.
- A lost replica disrupts strong-consistency writes.
- A new auth policy may block only one workload.
- CDC lag leaves projections stale while source writes stay accurate.

**Never weaken write durability to fix read latency** without an approved data-contract decision.

## 24. Classifying Errors Along the Request Path

| Category | Signal | What to Inspect |
| --- | --- | --- |
| Transport | Connection reset, timeout | Network / TLS / pool |
| Authentication | Invalid credential/token | Identity, rotation, trust |
| Authorization | Permission denied | Role / effective privileges |
| Capacity | Throttled, queue full | Hot partitions, load, quotas |
| Data conflict | CAS/LWT failed | Business contention |
| Replication | Quorum/leader unavailable | Node roles, lag, partitions |
| Storage | Disk full, read errors | Capacity, corruption, I/O |
| Query | High p99, scans | Query shape, index, fan-out |
| CDC | Consumer lag, resume failure | Checkpoint, retention, outbox |
| Correctness | Duplicate / lost / stale | Business ledger, source validation |

A generic HTTP `500` at the API cannot separate these classes. Inspect driver/DB error codes without logging raw sensitive query parameters.

## 25. Never Treat a Timeout as a Rollback

Consider a write:

```text
Client sends update.
Server commits update.
Network drops response.
Client sees timeout.
```

The business mutation may already have committed. If the client blindly retries:

```text
balance += 100
```

without idempotency, data is updated twice.

Runbooks must enforce:

1. Record operation ID and trace.
2. Know API/driver retry semantics.
3. Look up receipts/ledgers on an authoritative read path.
4. Distinguish `APPLIED`, proven `NOT_APPLIED`, and `UNKNOWN`.
5. Retry only under safe protocols.
6. Reconcile eventual side effects.
7. Never label a client timeout as a “confirmed failed write.”

## 26. Never Treat a Replica `NOT_FOUND` as Proof of Data Loss

A lagging replica may return:

```text
NOT_FOUND
```

while the primary or authoritative path already holds the record.

Check:

- Read consistency and read preference.
- Replica lag and session/causal tokens.
- Tombstones and delete timestamps.
- Cache fallbacks.
- Query index propagation lag.
- Whether failover shifted routing.
- Source transaction status.

Before declaring data loss, query via the **contractually authoritative read path** and gather independent proof.

## 27. Minimum Metrics for the Incident Commander

An “incident overview” should cover:

```text
User-facing:
    error and timeout rates
    p95/p99 latency
    affected endpoints/tenants
    write successful/unknown count

Cluster:
    node health and roles
    leader/quorum availability
    per-node CPU/memory/disk/network
    queues/connection pools
    replication/repair/compaction state
    per-shard hot partitions

Data:
    consistency error probes
    CDC/source-to-projection lag
    duplicate business effects
    reconciliation mismatch
    backup/RPO exposure

Security:
    auth failures
    role/config changes
    unexpected exports/admin operations
```

Interpret every metric within an explicit **time window** and per component. Low cluster-average CPU can hide a saturated hot partition.

## 28. Per-Hop Evidence Along the Access Path

A trace breakdown:

```text
HTTP request R-101: 950ms
    ├── App queue:          400ms
    ├── Driver pool wait:   300ms
    ├── NoSQL operation:    100ms
    └── Other/network:      150ms
```

If the database call took only 100ms, restarting the DB because HTTP p99 hit 950ms targets the wrong bottleneck.

Likewise:

```text
DB returned 20 rows.
DB examined 1,000,000 candidates.
```

This proves an expensive access path despite a tiny payload.

Group queries by shape and separate client vs. server timings, retries, pool waits, index scans, and fan-out. Avoid putting raw query literals or tenant IDs into high-cardinality metric labels.

## 29. Quorum and Replication Signals

In replicated/quorum clusters, verify:

- Active replica count per partition or token range.
- Roles and leaders per shard.
- Required acknowledgement count.
- Replica lag.
- Network reachability across failure domains.
- Pending repairs, hinted handoffs, or streaming.
- Remaining replicas' disk and I/O headroom.
- Last confirmed durable checkpoints.

**Enough quorum to serve some requests does not prove every replica is synced**, and a node reporting `UP` does not prove it holds the latest data.

Never use “3 nodes alive” to conclude every partition holds quorum if placement or sharding differs.

## 30. Network Partition Incidents: Safety First

Example:

```text
Region A can reach two replicas.
Region B has one isolated replica.
```

A hasty move:

```text
Force isolated replica as primary.
```

can trigger split-brain or diverging writes if unguarded by protocol/procedure.

Runbooks should:

1. Map partition membership and network paths.
2. Determine authority, leader, and quorum per partition.
3. Capture last committed/applied positions where supported.
4. Block unapproved split-brain or `force` actions.
5. Focus on restoring connectivity or executing vendor-supported safe failovers.
6. Avoid accidentally weakening consistency.
7. Reconcile writes performed during the fault window.
8. Verify convergence once the cluster heals.

## 31. Node Restarts Are Not the Default First Step

A restart can:

- Wipe useful in-memory diagnostic state.
- Trigger leader elections.
- Break quorum if another replica lags or drops.
- Shift extra load onto surviving nodes.
- Prolong recovery or compaction.
- Drop client connections and ignite retry storms.
- Induce CDC and read-model lag.
- Expose latent boot, TLS, or config bugs.

Before restarting:

```text
Reason:
Node role:
Other replicas healthy?
Quorum remains?
Last backup:
Current CPU/disk:
In-flight writes:
Drain/fence strategy:
Expected reconnection:
Stop if:
```

If an emergency restart is required for a wedged process, record at least the **reason and current state** insofar as it does not delay urgent safety mitigation.

## 32. Controlled Failover and Required Evidence

A failover may be appropriate when a leader cannot serve traffic, provided you:

- Use the authoritative election/failover mechanism.
- Prevent two leaders from accepting conflicting writes simultaneously.
- Confirm the target successor holds sufficient data per engine rules.
- Check quorum and replica placement.
- Track in-flight writes and `UNKNOWN` outcomes.
- Monitor client reconnection behavior.
- Verify routing updates to the new leader/cluster.
- Validate read/write invariants.
- Wait for replication and CDC lag to return within bounds.

**Leader election succeeding is only a milestone; data safety and user-facing recovery are separate acceptance gates.**

## 33. Disk Pressure Incidents

Symptoms:

```text
Disk utilization > threshold.
Write latency rising.
Compaction/flush backlog growing.
A node may refuse writes.
```

Approach:

1. Gather total capacity, free bytes, growth rate, and disk error metrics.
2. Separate live data, logs, snapshots, WAL/oplogs, SSTables, and temp files.
3. Check temporary space held by ongoing compaction, replication, or backups.
4. Spot consumer lag or retention rules blocking cleanup.
5. Throttle non-critical background jobs if permitted by policy.
6. Evaluate capacity expansion or data migration per vendor guide.
7. Never delete WAL/oplog files, SSTables, snapshots, or system files arbitrarily.
8. Follow hardware recovery paths if disks show physical errors.
9. Re-verify consistency, replication, and backups afterwards.

Running `rm -rf` to “free disk space” can turn a capacity alert into permanent data loss. Treat file deletion as high-risk.

## 34. Compaction / Repair Backlog Incidents

In LSM engines, compaction and repair directly impact:

- Write amplification.
- Read latency and SSTable overlap.
- Free disk space.
- Tombstone cleanup.
- Replica consistency.
- Network and CPU contention.

Runbooks should:

- Measure backlog size and completion rate.
- Separate sustained overload from scheduled background tasks.
- Check hot partitions and TTL expiration waves.
- Assess whether query/write load is feeding the backlog.
- Budget temporary disk headroom.
- Tune engine-supported throttling/scheduling options.
- Never disable repair/compaction indefinitely just to flatter API p99.
- Keep monitoring the backlog **after API metrics recover**.

## 35. Hot Shards and Noisy Neighbors

A cluster showing:

```text
Average CPU: 40%.
Shard P7 CPU: 100%.
```

may suffer from:

- Key distribution skew.
- One tenant generating heavy traffic.
- CAS contention on one hot document/key.
- Scatter-gather queries or index scans.
- Repartitioning/resharding load.
- CDC/backups reading heavily from the same shard.

Gather anonymized per-shard/per-key-bucket evidence:

```text
Offered and completed ops
Throttle/retry
Latency p99
Reads/writes per partition
Queue/lock/CAS conflicts
Shard ownership
```

Lower-risk mitigations first include rate limiting / bulkheads on non-critical traffic, query rewrites, or caching **within the consistency contract**. Moving shards or keys changes topology and needs its own runbook.

## 36. When Caches Complicate Incident Diagnosis

An API pattern:

```text
Cache HIT -> 5ms.
Cache MISS -> NoSQL source 200ms.
```

Mass cache expirations hammer the source store even when HTTP RPS stays flat.

Check:

- Hit/miss ratio over time.
- Negative caching.
- Stampede / single-flight coalescing.
- TTLs and evictions.
- Cache invalidation lag.
- Read-your-writes tokens.
- Fallback reads hitting the source authority.
- Hot keys.
- Cache/client connectivity.

Never “fix” stale data by setting infinite TTLs when strict freshness is required—nor flush the entire cache if doing so triggers a read storm against the source DB.

## 37. High Query p99 Incidents

Questions to answer:

1. Which endpoint and query shape saw p99 spike?
2. How many logical calls vs. physical attempts?
3. Did filters, sorts, or projections change?
4. Index lookup vs. full scan?
5. How many records examined vs. returned?
6. Single shard targeted or scatter-gather?
7. Do driver pool waits or network time dominate?
8. Did cache hit rates drop?
9. Did data distribution or tenant skew shift?
10. Were any schemas or indexes recently deployed?
11. Are compaction, repair, or backups running concurrently?
12. Did authorization filters or query rewrites alter access paths?

Never add an index purely because p99 climbed if root cause is pool starvation or failover. Form **a hypothesis falsifiable by metrics**.

## 38. Throttling and Retry Storms

One slow dependency can amplify traffic:

```text
Original traffic: 1000 RPS.
SDK retries:     +700 RPS.
App retries:     +500 RPS.
Total attempts:  2200 RPS.
```

More retries deepen saturation.

Runbook:

- Compare logical requests against physical DB attempts.
- Cap retry budgets and enforce exponential backoff with jitter.
- Use bounded queues and concurrency limits.
- Separate 429/quotas from 503/overload and CAS conflicts.
- Preserve write idempotency.
- Never allow unbounded retries.
- Hunt spike triggers: crons, backfills, deployments, thundering herds.
- Monitor latency and backlogs as load sheds.

**Reducing attempts can stabilize completions without adding a single node**, provided rejected/deferred requests are logged and handled per contract.

## 39. Authentication Outages and Operational Authority

A token or certificate rotation can disconnect services:

```text
TLS certificate expired.
IAM role trust changed.
Mongo authSource wrong.
CQL user/role revoked.
Redis ACL changed.
```

Before patching:

1. Distinguish AuthN vs. AuthZ.
2. Identify the actual principal (without printing credentials).
3. Review recent role, trust, and cert changes.
4. Check which exact actions and resources are allowed vs. denied.
5. Use a separate observer account not sharing the broken secret if available.
6. Never switch to `trustAll` or disable TLS verification.
7. Never grant blanket admin permissions to runtime services.
8. Rotate/rebind per policy and check long-lived open sessions.
9. Run negative security tests after recovery.

An `Unauthorized` error may actually mean **security controls properly blocked a bad command**.

## 40. Suspected Data Corruption or Loss

Follow a **safety-first** branch:

```text
Record count differs.
Checksums mismatch.
A committed order appears missing.
A delete seems undone.
Two replicas disagree.
```

Before modifying anything:

- Halt automated destructive repair jobs where safe and permitted.
- Capture affected record IDs/generations/revisions **safely** within evidence rules.
- Take a snapshot/backup per policy to preserve forensic state.
- Read directly from the authoritative path.
- Check replica lag, cache staleness, and index/projection lag.
- Separate client timeouts from `UNKNOWN` commit states.
- Inspect schema migrations and codecs.
- Check tombstones and TTLs.
- Review recent restores or migrations.
- Bring in the data owner before deciding fixes; never overwrite blindly.

A `NOT_FOUND` from a secondary index does not automatically mean source data disappeared.

## 41. Reconciliation Is Post-Recovery Proof

For an order system:

```text
Source order ledger
Payment business ledger
Order read model
CDC processed-event markers
```

Reconciliation can verify:

- Sets of business IDs.
- Generations/revisions or source sequences.
- Order state-machine statuses.
- Unique payment capture/refund IDs.
- Counts and sums over meaningful windows.
- Deletes and tombstones.
- Key hashes over canonicalized records.
- Unprocessed CDC gaps.

Never stop at comparing total counts: **two datasets with identical counts can still hold different records**. In eventually consistent engines, align comparisons to compatible snapshot watermarks so normal lag is not misread as corruption.

## 42. Backup / Restore Is Not a Casual “Try in Prod” Action

A restore can:

- Overwrite existing production data.
- Alter data, schema, or index formats.
- Drop writes committed after the backup.
- Replay duplicate outbox/CDC events.
- Reinstate outdated security permissions.
- Resurrect deleted records.
- Break client/protocol compatibility.

Before restoring into production, verify:

```text
Backup ID / timestamp
Integrity and encryption keys
Supported source/target versions
RPO/RTO assessment
Business approved data loss window
Target location
Isolation and access controls
Cutover/rollback plan
CDC reconciliation strategy
Approvers
```

Ideally, **restore into an isolated environment first to verify** before executing a controlled cutover whenever business and time constraints allow.

## 43. RPO and RTO Measure Different Things

**RPO (Recovery Point Objective):** maximum acceptable data loss under recovery targets.

**RTO (Recovery Time Objective):** target duration to restore service functionality.

Illustrative example:

```text
RPO <= 5 minutes
RTO <= 60 minutes
```

Restoring a 3-hour-old snapshot without log replay can breach RPO even if the API returns in 10 minutes.

Measure:

- Backup timestamp.
- Latest replayable durable log/CDC position.
- Latest acknowledged business write.
- Reconciliation gaps.
- Restore runtime plus application warm-up.
- Read/write verification duration.
- Security and tenant-permission restoration time.

**`Server process UP` does not mean `RTO met` until business APIs serve accurately.**

## 44. CDC Lag and Lost Checkpoints

Pipeline flow:

```text
NoSQL source -> CDC connector -> broker -> consumer -> projection
```

Failure points:

- Source log/change-stream retention exhausted.
- Connector authorization failure.
- Checkpoint incompatibility post-upgrade.
- Broker backlog.
- Poison events in consumers.
- Target read-model throttling.
- Event deduplication marker TTL too short.
- Missed deletes/tombstones.
- Schema evolution failure.

Track:

```text
Source committed position
Connector last emitted position
Broker position
Consumer last applied receipt
Projection watermark/revision
```

Never `seek to latest` just to clear lag if older events were never applied. Run controlled replay/backfill plus source–target reconciliation.

## 45. Duplicate Event Delivery Incidents

Redelivery after a lost ACK can be normal under at-least-once delivery.

Runbooks must separate:

```text
Duplicate message deliveries
    !=
Duplicate business effects
```

Evidence:

- Stable event ID / operation ID.
- Consumer receipt / processed-events ledger.
- Unique business contribution key.
- Target transaction result.
- Broker offset and ACK history.
- Reason for CDC replay.
- Count of newly applied vs. already-applied events.

If duplicate payments or reservations occurred, escalate to data/correctness owners—do not simply boost consumer concurrency to clear lag.

## 46. Separate Security Investigations from Performance Triage

Signals:

```text
Unknown principal reads high volume.
Unexpected data export.
New admin role.
Extension/plugin loaded without approval.
TLS disabled.
Cross-tenant query appeared.
```

These can easily be mistaken for “traffic spikes” or “slow queries.”

Respond by:

- Coordinating under security incident procedures.
- Preserving audit logs and access histories.
- Computing effective privileges and blast radius.
- Revoking/rotating credentials per security policy.
- Preserving forensic artifacts before wiping nodes.
- Checking exfiltration paths and tenant exposure.
- Restricting PII-containing evidence away from general operators.
- Prioritizing containment safety over preserving p99 latency.

Running log-collection scripts with admin rights can itself expose secrets; let the security lead scope forensic evidence.

## 47. MongoDB: Evidence Sources

Key signals include:

- Replica set and sharded topology.
- Member health, primary state, and replication lag.
- Server metrics and active operations.
- Selective slow-query/profiler/`explain` output.
- Connection pools and driver retries.
- Oplog and change-stream health.
- Index usage and query plans.
- Storage and disk metrics.
- Authentication/authorization errors.

Illustrative **read-only inspection commands** (verify permissions and runtime cost for your environment):

```javascript
db.hello();

db.adminCommand({ replSetGetStatus: 1 });

db.serverStatus();
```

Never assume every command works across managed tiers, arbitrary roles, or all topologies; `serverStatus()` also returns large payloads and sensitive metadata. Capture only fields required for evidence.

## 48. MongoDB: Replica and Shard Runbook

When the primary is unavailable:

1. Check replica set member states.
2. Record current primary/term sources as exposed by the engine.
3. Check election logs and network reachability.
4. Check which replicas remain eligible for election.
5. Inspect replication lag and write concern errors.
6. Observe driver server selection and retry behavior.
7. Never force membership reconfigurations while quorum/data safety is unclear.
8. Follow vendor-supported failover paths.
9. Verify client read/write contracts and CDC stream resume.
10. Reconcile acknowledged writes and outbox state.

In sharded clusters, failures can isolate to **one shard**; never extrapolate total cluster health from a single shard member.

## 49. MongoDB: Controlled Slow-Query Inspection

Example probe in an authorized environment:

```javascript
db.orders.find(
  { tenantId: "T1", status: "PAID" }
).sort({ createdAt: -1 }).limit(20)
 .explain("executionStats");
```

Inspect per version:

```text
winning plan / index name
keys examined
docs examined
nReturned
sort/fetch stages
shard targeting
```

Warnings:

- `explain("executionStats")` actually executes the query and can be expensive on large scans.
- Redact tenant IDs and query literals in evidence.
- A single `explain` never replaces latency histograms.
- Never build new indexes directly in production mid-incident without evaluating build load and approvals.

## 50. DynamoDB: Managed Scope and Operations

In DynamoDB, operators do not SSH into or restart database nodes. Incidents focus on:

- Table and index metrics.
- Throttling and consumed capacity.
- Hot partition/key access patterns.
- Request latency and SDK retries.
- API-reported table/index statuses.
- Global Tables replication where configured.
- DynamoDB Streams backlogs.
- IAM/authorization failures.
- PITR, backup, and export status.
- Service health advisories.
- Application consistency and query paths.

Sample **read-only SDK/CLI checks** under proper permissions:

```text
DescribeTable
DescribeContinuousBackups
Inspect CloudWatch table/index metrics
Inspect relevant Streams/consumer checkpoints
```

Never put “restart DynamoDB node” in a managed-service runbook.

## 51. DynamoDB: Hot Partitions and Throttling

Scenario:

```text
Table total capacity seems sufficient.
One partition key receives most writes.
Some requests throttled.
```

Investigate:

- Per-key/partition distribution at available telemetry granularity.
- `Query` vs. `Scan` and filter expression cost.
- Item sizes and batch sizes.
- Base table and GSI write consumption.
- SDK retry attempts.
- Consistency mode.
- Sudden traffic shifts or backfills.
- Quota and capacity mode settings.
- CDC/Streams lag.

Never assume “bump overall table capacity” fixes a hot key. Address the data model, request rate/concurrency, or key distribution **per documented service limits and semantics**.

## 52. Cassandra / ScyllaDB: Core Observation Commands

Depending on engine, permissions, and version, read-only utilities often include:

```text
nodetool status
nodetool tpstats
nodetool tablestats
nodetool compactionstats
nodetool netstats
```

Targets:

- Node state and ring/token ownership.
- Thread and request queues.
- Table and partition statistics.
- Compaction backlog.
- Streaming and rebuild progress.

**Never invoke configuration, topology, or repair commands casually just because they share the `nodetool` CLI.** Even certain inspection commands add load on large datasets or stressed nodes. Never enable unbounded cluster-wide tracing.

## 53. Cassandra / ScyllaDB: Quorum and LWT

During an incident:

```text
Client writes at chosen consistency level.
One replica unavailable.
CAS/LWT operations time out.
```

Distinguish:

- Plain write timeouts.
- Unavailable / insufficient replicas.
- Normal CAS conflicts.
- `UNKNOWN` LWT/CAS outcomes after timeout.
- Coordinator failures.
- Read-repair / anti-entropy lag.
- Hot partition contention.

An `INSERT ... IF NOT EXISTS` timeout never proves the condition failed to apply. Use authoritative readbacks, consistency checks, and stable operation IDs; never blindly retry non-idempotent business effects.

## 54. Cassandra / ScyllaDB: Repair and Topology Changes

Actions such as:

```text
repair
rebuild
replace node
decommission
bootstrap
```

consume significant network, disk, and CPU while modifying replica placement.

Preflight:

- Topology, racks, DCs, and failure domains.
- Remaining quorum.
- Disk headroom and compaction pressure.
- Token ownership ranges.
- Active streaming/repair tasks.
- Snapshot/backup posture.
- Schema agreement across nodes.
- Network bandwidth.
- Maintenance window, concurrency, and stop conditions.
- Clear owner and R3/R4 authorization.

Never run cluster-wide repairs across all nodes at once on a hunch. Repairs reconcile missing replica data, not broken business logic or consistency contracts.

## 55. Redis: Health and Replication Evidence

Depending on topology and ACLs, common inspection commands include:

```text
INFO server
INFO clients
INFO memory
INFO stats
INFO replication
INFO persistence

SLOWLOG GET 20
```

For Redis Cluster, inspect cluster/slot health via read-only commands such as:

```text
CLUSTER INFO
CLUSTER NODES
```

Notes:

- Outputs can expose host addresses, key patterns, and sensitive metadata.
- `SLOWLOG` measures server-side execution time per config, not full client latency.
- Never run `MONITOR` broadly on busy production instances.
- Never run `FLUSHALL`, `FLUSHDB`, `CLUSTER RESET`, or mutate config just to “test.”
- Read replicas and caches follow different durability/consistency rules than authoritative databases.

## 56. Redis: Cache Incidents vs. Data-Authority Incidents

When Redis serves strictly as a cache:

```text
Redis unavailable
    -> Application may fallback to NoSQL source.
```

Unchecked fallbacks can crush the source DB.

Runbook:

- Confirm Redis's role: cache, session store, queue, stream, or data authority.
- Rate-limit and bound fallback concurrency.
- Track cache hit/miss ratios and source DB load.
- Never wipe the whole cache unless the source has ample headroom.
- Check TTLs, eviction, and hot keys.
- For Redis Streams, manage pending entries and ACKs safely.
- When Redis persistence/replication stores critical data, recover under true durability semantics.
- Never assume all Redis data is “safe to lose.”

**The same Redis engine demands completely different runbooks and permissions depending on its role.**

## 57. Redis Cluster: Slot Ownership and Failover

A Redis Cluster incident can involve:

```text
Slot migration in progress.
MOVED/ASK redirects increasing.
One primary/replica unavailable.
Client topology cache stale.
```

Inspect:

- Cluster and slot mappings over time.
- Client error and retry distributions.
- Replication lag and persistence health.
- Key co-location and hash-tag effects.
- Network partitions.
- Actual failover and quorum semantics under the live config.
- Apps running multi-key Lua scripts or transactions within hash slots.
- Never execute destructive cluster reconfigurations without verifying slot ownership and data.

Post-recovery, verify both cache paths and stream/queue state if Redis carries mixed workloads.

## 58. Read Permissions Are Not Unrestricted Data Export Rights

An account permitted to:

```text
Read all metrics
Read full logs
Run profiler
Read collection contents
```

can still leak credentials, PII, or proprietary business documents.

Design controls:

- Team-scoped read-only dashboards.
- Redacted application logs.
- Query-shape telemetry instead of raw query literals.
- Scoped database metadata queries.
- Full data exports restricted to temporary approved roles.
- Audited, retention-bound forensic access.
- RBAC-protected evidence storage.

**Least privilege still applies during an incident**—never open full cluster-wide read/export rights merely for convenience.

## 59. Authority to Change Consistency and Durability Settings

Certain configuration and driver flags alter data guarantees:

```text
write acknowledgment level
read consistency level
read preference
transaction retry policy
sync/replication behavior
```

Treat these as high-risk mutations:

- They can raise availability at the cost of durability or freshness.
- They can introduce lost updates or stale reads.
- They complicate post-incident reconciliation.
- They change timeout semantics.
- They may not propagate uniformly across all clients/pods.

If policy mandates temporary degradation, secure explicit business/data-owner approval **under a revised service promise**, rather than silently tweaking config to make p99 look pretty.

## 60. Write an Action Plan for Every Risky Step

Template:

```yaml
actionId: "pause-analytics-backfill"
incidentId: "INC-EXAMPLE-001"
riskTier: "R1"
scope:
  workload: "analytics-backfill"
  environment: "production"
preconditions:
  - "job work is durably resumable"
  - "job is not critical CDC consumer"
operatorRole: "database-operator"
approver: "incident-commander"
commandCategory: "CONTROLLED_CHANGE"
expected:
  - "foreground read p99 improves"
  - "no data loss"
stopConditions:
  - "CDC retention risk increases"
  - "job cannot resume"
verification:
  - "source QPS and disk read decrease"
  - "backfill checkpoint remains durable"
rollback:
  - "resume job at bounded rate"
```

“Pause analytics” differs drastically from “pause payment event processing.” Never reuse an approval granted for one workload on another simply because the command looks identical.

## 61. Empirical Before / After Verification

A change step:

```text
Action: reduce non-critical export concurrency 20 -> 4.
```

Record:

**Before:**

```text
export concurrency = 20
source reads = 8k/s
API p99 = 900ms
CDC lag = 5s
```

**After (across an explicit observation window):**

```text
export concurrency = 4
source reads = 4k/s
API p99 = 140ms
CDC lag = 6s
```

Consistent timestamps and traffic profiles build evidence of positive effect. Even then, correlation alone does not guarantee causation; check for concurrent changes.

Log:

- Action timestamp.
- Exact target.
- Applied change.
- Metric observation window.
- Confounders.
- Side effects.
- Verification owner.
- Next decision.

## 62. Stop Conditions Are Mandatory

Every runbook must state **when not to proceed**.

Rolling restart example:

```text
STOP if:
    available replica count falls below safe quorum.
    unexpected primary elections occur repeatedly.
    replication lag exceeds approved recovery budget.
    write error rate crosses emergency threshold.
    business reconciliation detects missing/duplicate effects.
    security access controls fail.
```

Upon stopping:

1. Never escalate automatically to riskier commands.
2. Record current state, metrics, and last completed step.
3. Escalate to designated owners.
4. Preserve data and forensic evidence.
5. Choose rollback/recovery along vendor-supported paths.

**A runbook listing steps 1–10 with no stop conditions can turn a minor incident into a major outage.**

## 63. Recovery Needs Explicit Closure Milestones

Define states clearly:

```text
MITIGATED:
    User impact reduced but root cause still active.

RECOVERING:
    Backlog/replication/CDC catching up.

RESTORED:
    User-facing SLO and data contracts validated.

RESOLVED:
    Incident closed with monitoring, handoff, evidence.
```

A service may return HTTP 200 while still showing:

```text
CDC lag 2 hours.
Some writes UNKNOWN.
Replica repair backlog growing.
```

Never call it “resolved” while recovery obligations remain outside approved budgets.

## 64. Health Checks Operate at Multiple Layers

**Liveness:**

```text
Process responds or is running.
```

**Readiness:**

```text
Process can accept its intended requests.
```

**Cluster health:**

```text
Topology, replicas, partitions and dependencies healthy.
```

**Business health:**

```text
User-facing operations meet SLO.
Read/write correctness preserved.
Data projections within freshness bounds.
```

You can observe:

```text
Liveness=PASS
Readiness=PASS
Cluster=DEGRADED
Business=FAIL
```

Relying solely on `PING` misses authorization errors on specific collections or loss of individual partitions.

## 65. Synthetic Probes Must Be Non-Destructive

A probe:

```text
Write test record
Read back
Delete test record
```

becomes risky if it:

- Collides with real customer keys.
- Writes into live billing or queues.
- Triggers downstream CDC/event side effects.
- Deletes without accounting for tombstone semantics.
- Retries into duplicates around TTL boundaries.
- Uses an overly broad test role.

Probe design rules:

- Dedicated test namespace/tenant.
- Unique IDs with bounded side effects.
- Documented cleanup.
- Idempotent operations and receipts.
- Never hit live payment gateways.
- Verify both source and read model when applicable.
- Track storage cost, retention, and access controls.

One passing “canary write” proves only that test path, not that every tenant and partition is healthy.

## 66. Evidence for Write Correctness

Sample test flow:

```text
Create logical operation O-test-1.
Send write with stable idempotency key.
Inject/observe retry or failover safely in staging.
Read authoritative receipt.
Verify exactly one business effect.
```

Evidence to capture:

- Operation ID.
- Write request timeline.
- Server/driver attempt counts.
- Commit response or timeout.
- Receipt location.
- Read consistency level used.
- Business state and version.
- Duplicate-suppression proof.

For money and inventory, never substitute a coarse `COUNT(*)` for business invariant verification.

## 67. Evidence for Deletes and TTLs

After restore or replay:

```text
Record deleted at revision 8.
Old event revision 7 arrives late.
```

If the deleted item comes back to life, correctness is broken despite HTTP 200s.

Verify:

- Tombstone and delete generations.
- Last applied revision/watermark.
- TTL and delete propagation.
- Read-model and cache invalidation.
- Replica visibility.
- Snapshot and CDC watermarks.
- Tests confirming late replays do not resurrect records.

Never purge tombstones early to reclaim disk unless replay and repair windows are proven safe under engine rules.

## 68. Evidence After a Role or Credential Change

For auth incidents:

**Before:**

```text
order-reader-prod gets Unauthorized on expected read.
```

**After:**

```text
Expected read ALLOW.
Update orders DENY.
Drop collection DENY.
Read unrelated sensitive collection DENY.
Old compromised credential DENY after revoke.
TLS verification still enabled.
```

Testing only the positive read can mask an over-privileged fix that accidentally granted admin.

Execute negative checks against controlled test resources—never fire destructive commands at production just to prove they fail.

## 69. Distinguish Control-Plane vs. Data-Plane Actions

Managed services separate:

**Control plane:**

```text
Change capacity mode
Create/restore backup
Update table configuration
Manage IAM/resource policy
```

**Data plane:**

```text
Get/Query/Put/Update/Delete items
Consume stream
```

IAM can isolate the two planes: an operator may view CloudWatch without permission to export tables; a runtime service may write items without permission to modify table settings.

Runbooks must specify the **exact plane and principal** required. Never conflate database user auth with cloud control-plane authorization.

## 70. RACI for Potentially Data-Destructive Changes

Illustrative responsibility matrix:

| Activity | IC | DB Lead | Data Owner | Operator | Security |
| --- | --- | --- | --- | --- | --- |
| Declare incident | A | C | I | I | I |
| Collect read-only evidence | I | A | I | R | C if sensitive data |
| Pause non-critical job | A | C | I | R | I |
| Restart one replica | A | R/C | C | R | I |
| Reconfigure quorum/leader | A | R | C/A per policy | R | C |
| Restore into isolated cluster | A | R | A | R | C |
| Overwrite production data | A | R | A | R | C |
| Revoke compromised identity | A | C | I | R | A/R |
| Close correctness incident | A | R | A | C | C |

`R` = Responsible, `A` = Accountable approver, `C` = Consulted, `I` = Informed. This table is illustrative; internal governance dictates real authority. Where two `A`s appear on one row, define explicit co-approval rules or adapt the matrix to avoid ambiguity.

## 71. Multi-System Cascading Incidents

Example:

```text
MongoDB orders source healthy.
CDC connector lagged.
Kafka broker backlog rising.
Redis cache serves stale projection.
API shows incorrect order status.
```

Checking only MongoDB `UP` misses the user-facing breakage completely.

Break out checkpoints:

```text
Source transaction committed
Outbox event persisted
Publisher emitted
Broker accepted
Consumer applied
Projection visible
Cache invalidated or version guarded
Client observed state
```

Assign evidence and an owner to each hop. Never claim an end-to-end pipeline is “exactly-once” solely because the message broker supports transactions within its own boundaries.

## 72. Timelines Spanning Multiple Clocks and Actions

A clear timeline:

```text
08:00:12Z  Alert: payment API write p99 high.
08:01:05Z  IC declared SEV-1.
08:02:14Z  Evidence E1: primary elected, quorum still available.
08:03:09Z  Evidence E2: SDK retry attempts x3.
08:04:22Z  Decision D1: pause analytics backfill.
08:04:42Z  Action A1 executed by operator role.
08:06:10Z  Evidence E3: p99 improved, unknown writes still 24.
08:10:00Z  Reconciliation began for 24 operations.
08:20:00Z  All 24 operations classified with receipts.
08:21:00Z  Data owner confirmed no duplicate captures.
```

Never log:

```text
08:04 fixed database
```

while idempotency and reconciliation remain incomplete.

## 73. Java 17: Tag Operation and Outcome in Error Telemetry

In a Java service, a conceptual evidence record:

```java
public record DbOperationEvidence(
        String operationName,
        String queryShape,
        String traceId,
        String outcome,
        int attempts,
        long durationMillis) {
}
```

Rich `outcome` values beat booleans:

```text
SUCCESS
CONDITION_NOT_MET
UNAUTHORIZED
THROTTLED
TIMEOUT_UNKNOWN
FAILED_CONFIRMED
```

Never map `TIMEOUT_UNKNOWN` to `FAILED_CONFIRMED` if the database might have committed.

Capture:

- Stable operation name.
- Trace ID.
- Query shape rather than literal payloads.
- Driver attempt count.
- Timeout budget.
- Consistency class.
- Target server/region where permitted by telemetry rules.
- Business operation ID inside access-controlled audit logs.

Never dump raw payment or order payloads into logs for debugging convenience.

## 74. Java 17 Runnable Demo: Enforcing Pre-Action Controls

This Java 17 example models a **business gate for operational actions**. It does not replace real IAM or DB authorization; production controls must be enforced by identity providers and approval workflows.

```java
import java.util.EnumSet;
import java.util.Set;

public final class IncidentActionGateDemo {
    enum Role {
        OBSERVER,
        OPERATOR,
        DB_LEAD,
        DATA_OWNER,
        SECURITY
    }

    enum Risk {
        OBSERVE,
        REVERSIBLE,
        TOPOLOGY,
        DESTRUCTIVE
    }

    record Action(
            String name,
            Risk risk,
            boolean safetyPreconditionsMet,
            boolean approvalRecorded) {
    }

    static boolean permitted(
            Set<Role> roles,
            Action action) {

        if (!action.safetyPreconditionsMet()) {
            return false;
        }

        return switch (action.risk()) {
            case OBSERVE -> roles.contains(Role.OBSERVER)
                    || roles.contains(Role.OPERATOR)
                    || roles.contains(Role.DB_LEAD);
            case REVERSIBLE -> roles.contains(Role.OPERATOR)
                    && action.approvalRecorded();
            case TOPOLOGY -> roles.contains(Role.OPERATOR)
                    && roles.contains(Role.DB_LEAD)
                    && action.approvalRecorded();
            case DESTRUCTIVE -> roles.contains(Role.OPERATOR)
                    && roles.contains(Role.DB_LEAD)
                    && roles.contains(Role.DATA_OWNER)
                    && action.approvalRecorded();
        };
    }

    public static void main(String[] args) {
        Set<Role> onCall = EnumSet.of(Role.OBSERVER, Role.OPERATOR);

        Action viewHealth = new Action(
                "read-health", Risk.OBSERVE, true, false);

        Action restartReplica = new Action(
                "restart-one-replica",
                Risk.TOPOLOGY, true, true);

        Action restoreOverProduction = new Action(
                "overwrite-production",
                Risk.DESTRUCTIVE, true, true);

        System.out.println(
                "read=" + permitted(onCall, viewHealth));
        System.out.println(
                "restart=" + permitted(onCall, restartReplica));
        System.out.println(
                "restore=" + permitted(onCall, restoreOverProduction));
    }
}
```

Output:

```text
read=true
restart=false
restore=false
```

**Limitations:** this demo trusts the caller-supplied role set; it performs no authentication, checks no token expiration, and cannot stop someone from bypassing Java code to hit the database directly. Production enforcement relies on control-plane/DB permissions, approval policies, and auditing. Even `OBSERVER` access must respect data classification and query limits.

## 75. Java: Resolving `UNKNOWN` Operations During Incidents

Pseudocode:

```java
public enum WriteOutcome {
    APPLIED,
    NOT_APPLIED,
    UNKNOWN
}

public WriteOutcome classifyPaymentWrite(
        String stableOperationId) {

    // Authoritative receipt lookup, not a stale cache lookup.
    var receipt = paymentLedger.lookup(stableOperationId);

    if (receipt.isCommitted()) {
        return WriteOutcome.APPLIED;
    }

    if (receipt.hasProvenAbort()) {
        return WriteOutcome.NOT_APPLIED;
    }

    return WriteOutcome.UNKNOWN;
}
```

`paymentLedger` is a conceptual abstraction, not a concrete library. Keep in mind:

- `NOT_FOUND` does not automatically mean `hasProvenAbort`.
- A timed-out receipt lookup stays `UNKNOWN`.
- Match consistency/transaction guarantees to the contract.
- Never retry a new charge using a fresh `operationId` just to “be sure.”
- When external providers participate, reconcile against the external provider's status too.
- Define workflows for `UNKNOWN` outcomes exceeding deadlines.

## 76. Sample Runbook: Abnormal Replica Lag

**Trigger:** replica lag exceeds the threshold required by read/recovery contracts.

**Scope:** identify exact shard, replica, and region.

**Minimum permissions:** observer to gather evidence; approved operator when control actions are required.

**Preflight:**

```text
Replication topology
Current leader/replica roles
Lag trends
Disk/CPU/network
Repair/compaction load
Recent deploy/backup
Read consistency and traffic routing
```

**Diagnostic branches:**

- Network congestion.
- Replica disk saturation.
- Background maintenance.
- Excessive writes.
- Large index builds.
- Auth/TLS failures.
- Post-restart replica catch-up.
- Hot partitions.

**Never do by default:** wipe replica data, force resync, lower write concern, or restart multiple replicas concurrently.

**Verification:** sustained lag reduction, intact quorum, API read/write SLOs met, session freshness upheld, and zero CDC gaps.

## 77. Sample Runbook: Sharp Query p99 Spike

**Trigger:** p99 on a query or endpoint breaches SLO.

**Evidence to collect:**

```text
Query shape and operation
Logical QPS/physical attempts
p50/p95/p99 by cohort
Driver pool wait
Server execution time
Keys/docs/rows examined
Partitions/shards touched
Cache hit/miss
Index/deploy timeline
```

**Remediation branches:**

- Pool bottleneck → inspect pool sizing and acquire timeouts.
- Scan/index regression → review query plans and indexes.
- Hot partition → apply load shaping or data-model fixes.
- Retry storm → bound retries.
- Cache stampede → add coalescing and rate limits.
- Compaction → tune schedule and I/O pressure.

**Permissions:** R0 for telemetry; scoped R2/R3 approvals to build indexes, alter data models, or change configs.

**Verification:** under matched workload and identical result semantics, p99 and cost drop without blowing write or index-maintenance budgets.

## 78. Sample Runbook: Loss of Quorum

**Trigger:** unavailable/timeout errors caused by missing replicas under consistency contracts.

**Initial evidence:**

- Replica members and token/shard ranges.
- Network faults.
- Recent elections or reconfigurations.
- Last durable log positions where available.
- In-flight write outcomes.
- Disk and recovery health of nodes.
- Required consistency level / quorum.
- Business impact.

**Prohibited by default:** forcing a leader in an isolated partition, lowering consistency, deleting logs, or manually altering token ownership.

**Actions:** escalate to DB lead, follow vendor-supported recovery/repair, and safeguard surviving healthy replicas.

**Verification:** availability and data safety restored, no split-brain, `UNKNOWN` write receipts reconciled, and replication converged.

## 79. Sample Runbook: Stalled CDC or Lag Approaching Retention

**Trigger:** oldest unprocessed event age or gap risk crosses threshold.

**Evidence:**

```text
Source log position
Connector checkpoint
Broker partition offsets
Consumer applied markers
Projection watermark/revision
Retention horizon
DLQ size
Poison events/schema failures
```

**Safe actions:**

- Throttle competing background loads.
- Restore consumer/connector credentials per policy.
- Preserve event IDs during replay.
- Throttle catch-up if the target sink requires protection.
- If a log gap occurred, prepare snapshot + CDC boundary rebuild.

**Never do by default:** reset offsets to latest, purge the DLQ, or mark events `APPLIED` when effects never committed.

**Verification:** source–target reconciliation, deletes/tombstones, ordering/deduplication, and freshness SLO.

## 80. Sample Runbook: Suspected Leaked Secret / Service Principal

**Trigger:** exposed credential or anomalous access detected.

**Priorities:**

1. Secure audit and log evidence.
2. Map the principal, effective permissions, and affected resources.
3. Revoke/rotate under security incident policy.
4. Check application pods, connection pools, and token refreshes.
5. Restrict network egress/traffic if needed.
6. Audit recent data scans, exports, role edits, and writes.
7. Never re-log secrets during the investigation.
8. Reconcile sensitive mutations and tenant access.
9. Verify old credentials fail immediately.
10. Restore service using a tightly scoped new identity.

**Permissions:** security lead and database IAM owner; never use the suspected compromised account to verify its own safety.

## 81. Sample Runbook: Restoring from Backup

**Trigger:** business-approved recovery when no non-destructive repair can safely recover the authoritative dataset.

**Mandatory gates:**

```text
Known clean backup
Supported restore target
RPO and data loss accepted
RTO and outage impact
Encryption keys available
Restore operator permission
Two-person/data owner approval per policy
Old cluster evidence preserved
CDC/outbox replay strategy
Cutover and rollback boundaries
```

**Safer execution steps:**

- Restore into an isolated environment first.
- Verify sampled/business hashes, counts, and revisions.
- Inspect indexes, schemas, ACLs, and certificate configs.
- Replay CDC if a reliable boundary exists.
- Reconcile source vs. target, deletes, and ledgers.
- Execute a controlled cutover.
- Monitor closely and keep the prior environment around during a safety window where appropriate.

**Never do:** overwrite production purely because a recent snapshot file exists without accounting for post-snapshot writes.

## 82. Exercise 1: Operational Permission Mapping

A cluster serves three teams:

```text
API team
DB platform team
Security team
```

Actions:

```text
Read dashboards.
Run bounded explain.
Restart one replica.
Force new primary.
Delete a collection.
Restore a backup.
Revoke a service account.
```

Requirements:

1. Assign risk tiers R0–R4.
2. Assign operator and approver roles.
3. Define preconditions.
4. Define stop conditions.
5. Define before/after verification evidence.
6. Identify which teams should not hold permanent database root/admin rights.

## 83. Exercise 2: Outage vs. Data Correctness

Scenario:

```text
API write timeout: 5%.
Cluster health: mostly green.
Replica lag: 8 seconds.
Two payments have client timeouts.
```

Questions:

- Can you conclude both payments failed?
- Where should you inspect receipts?
- Is retrying with a fresh operation ID safe?
- Is a green cluster enough to close the incident?
- Which metrics are needed from provider and application?
- When should data owner and security join the incident?
- What evidence allows declaring “no double charges”?

## 84. Exercise 3: Network Partition and Quorum

A dataset replicates three ways:

```text
Replica A in Zone 1.
Replica B in Zone 2.
Replica C in Zone 3.
```

A network fault isolates C from A and B.

Requirements:

1. Identify key questions about quorum and leader/coordination.
2. Why shouldn't you force C to become primary?
3. Which writes could end up `UNKNOWN`?
4. What evidence should you collect before healing the network?
5. When C reconnects, what replica lag and reconciliation checks are needed?
6. If the business requires strong consistency, may you lower CL unilaterally to preserve availability?

Never assume one replication algorithm fits every engine.

## 85. Exercise 4: Query Slowdown from Cache Misses

```text
HTTP RPS stays 10,000.
Cache hit falls from 95% to 20%.
NoSQL read p99 becomes 1.5s.
```

Requirements:

- Estimate source read rate before vs. after if each cache miss triggers one source read.
- Distinguish TTL expiration waves, traffic skew, and a Redis outage.
- Bound fallback rates to protect the source DB.
- Preserve freshness / read-your-writes semantics.
- Select verification metrics and write a decision record.
- Why can flushing the entire cache worsen the incident?

## 86. Exercise 5: Restore Evidence

A backup ran at 09:00, an incident struck at 09:40, and business RPO is 5 minutes.

Requirements:

1. Can restoring the 09:00 backup directly meet the RPO?
2. Up to what point must log/CDC replay cover?
3. Which records and IDs require reconciliation?
4. How do you validate schemas, indexes, and ACLs?
5. If a delete occurred at 09:35, how do you stop deleted data from resurrecting?
6. Distinguish `restore process completed` from `business recovered`.

## 87. Exercise 6: Authoring an Evidence Manifest

Produce three artifacts:

```text
E1: metrics screenshot during timeout.
E2: cluster topology response.
E3: reconciliation result for operation IDs.
```

For each artifact, document:

- Source.
- UTC timestamp.
- Time window.
- Scope.
- Collector.
- Redaction policy.
- Hash/digest.
- Supported conclusions.
- What the artifact fails to prove.

Explain why E1 and E2 alone do not prove E3.

## 88. Exercise 7: Post-Incident CDC Replay

A consumer committed to the target projection yet crashed before ACKing the broker.

Requirements:

1. Explain why the broker can redeliver the message.
2. Design a `(consumerId, eventId)` deduplication receipt.
3. Place marker and state mutation inside an atomic boundary where supported.
4. Distinguish duplicate delivery from duplicate business effect.
5. What must happen if checkpoints were reset?
6. Why must you never `seek latest` merely to erase lag?
7. How do you reconcile source revisions and deletes?

## 89. Exercise 8: Structuring a Postmortem

Given the timeline:

```text
08:00  New app deployment.
08:05  API p99 spikes.
08:07  Redis cache misses increase.
08:10  DB throttling grows.
08:12  Incident declared.
08:14  Backfill paused.
08:20  API latency recovers.
09:15  CDC lag fully catches up.
```

Tasks:

- Identify incident start and recovery milestones.
- List what evidence is still missing before concluding the deployment was root cause.
- Distinguish `mitigated` at 08:20 from `restored` at 09:15.
- Assign owners to action items.
- Propose retry and cache-stampede safeguards.
- Define stop conditions for future rollouts.

## 90. Incident Drill Matrix

| Code | Scenario | Required Evidence |
| --- | --- | --- |
| D01 | API timeout while DB queries stay fast | Pool / network / client breakdown |
| D02 | Primary election mid-write | In-flight / `UNKNOWN` receipts |
| D03 | One replica offline | Remaining quorum / topology |
| D04 | Cross-zone network partition | Authority / leader safety |
| D05 | Restarting multiple replicas | Stop condition prevents quorum loss |
| D06 | Hot shard amid low cluster CPU | Per-shard metrics |
| D07 | Disk 95% + compaction | Free space / growth / queues |
| D08 | Query scans spike post-deploy | Query shape + plan fingerprint |
| D09 | Cache stampede | Source fallback rate |
| D10 | Retry storm | Attempts per logical request |
| D11 | Write timeout after commit | Zero duplicate business effects |
| D12 | Stale replica `NOT_FOUND` | Authoritative readback |
| D13 | CDC consumer halts | Checkpoint / retention lag |
| D14 | Replaying old event post-delete | Tombstones prevent resurrection |
| D15 | Duplicate broker message | Idempotent consumer receipt |
| D16 | Backup restore into isolated env | Data integrity evidence |
| D17 | Backup incompatible with target version | Supported restore path |
| D18 | Unauthorized after role change | Positive / negative tests |
| D19 | Credential leak | Revocation and audit |
| D20 | Redis limiter/cache outage | Bounded fallback |
| D21 | Cassandra LWT timeout | `UNKNOWN` outcome handling |
| D22 | DynamoDB throttling | Capacity / skew / SDK retries |
| D23 | MongoDB change-stream resume failure | Gap detection / rebuild |
| D24 | Broken observability pipeline | Alternate evidence source |
| D25 | Operator targets wrong cluster | Target confirmation blocks action |
| D26 | Runbook outdated post-upgrade | Version applicability check |
| D27 | Plugin crashes node | Safe recovery without unsafe unload |
| D28 | DLQ replay past marker TTL | Business dedup retention |
| D29 | Cross-tenant search leak | Security incident escalation |
| D30 | Two operators issue conflicting edits | Single IC / serialized approvals |
| D31 | Restore revives process yet misses recent writes | RPO / data reconciliation |
| D32 | p99 recovers while CDC lags | Distinct recovery milestones |
| D33 | Rolling restart under compaction pressure | Safe resource headroom |
| D34 | Manual command lacks audit trail | Evidence/role gate blocks execution |
| D35 | Missing SHA / evidence timestamp | Flagged incomplete evidence |
| D36 | Old credential still works post-rotation | Revocation verification |
| D37 | Cluster green yet corrupt data | Business probe / reconciliation |
| D38 | Runbook must abort midway | Escalation / rollback branch |
| D39 | Duplicate command from automation | Idempotency and action journal |
| D40 | Low-priority backfill paused | Durable resumability verified |

## 91. Acceptance Criteria for an Operational Runbook Suite

| Code | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Every runbook has owner, version, scope, review date | Runbook registry |
| AC-02 | Triggers and severity tie to business impact | Incident classification |
| AC-03 | Roles and approvers explicitly defined | RACI + IAM review |
| AC-04 | R0–R4 or equivalent risk tiers documented | Action catalog |
| AC-05 | Read-only access hides sensitive data | Redaction / access tests |
| AC-06 | Destructive actions carry separate approvals | Decision log |
| AC-07 | Break-glass JIT grants are revoked | Access audit |
| AC-08 | Preflight topology/quorum recorded | Evidence snapshot |
| AC-09 | Stop conditions guard every high-risk step | Runbook test |
| AC-10 | No restart-all defaults | Peer review |
| AC-11 | No blind consistency/durability downgrades | Contract / approval test |
| AC-12 | `UNKNOWN` writes undergo reconciliation | Business receipt tests |
| AC-13 | Stale replica reads not mislabeled as loss | Read-path test |
| AC-14 | CDC checkpoints and retention verified | Replay / gap test |
| AC-15 | Cache fallbacks enforce limits | Overload drill |
| AC-16 | Query incidents track shapes and plans | Traces / dashboards |
| AC-17 | Backup restores regularly rehearsed | Isolated restore evidence |
| AC-18 | RPO/RTO validated against business correctness | Recovery report |
| AC-19 | Evidence records timestamp, scope, source, collector | Manifest audit |
| AC-20 | Sensitive artifacts redacted and access-controlled | Security review |
| AC-21 | Evidence integrity and provenance match policy | Digest / audit |
| AC-22 | Timeline captures decisions and approvals | Incident journal |
| AC-23 | Before/after metrics use comparable windows | Change validation |
| AC-24 | Cluster green never substitutes for integrity checks | RCA evidence |
| AC-25 | Engine versions and permissions explicitly verified | Technical review |
| AC-26 | Managed services exclude impossible node commands | Product-scoped runbooks |
| AC-27 | CDC/replication recovery has explicit bounds | Recovery time series |
| AC-28 | Postmortems capture contributing factors and owners | Action tracker |
| AC-29 | Runbooks rehearsed periodically or post-major-change | Drill logs |
| AC-30 | Incidents distinguish mitigated / restored / resolved | Closure evidence |
| AC-31 | Security incidents follow dedicated evidence rules | Security playbook |
| AC-32 | Unaudited commands blocked or escalated | Permission gate test |

Specific thresholds, privileges, and timelines must come from organizational policy, engine capabilities, and product risk levels.

## 92. Complete Runbook Template for Adoption

```markdown
# RUNBOOK: <Incident type>

## Metadata
- ID/version:
- Owner/approver:
- Engine/edition/version/topology:
- Critical dependencies:
- Last rehearsal:
- Security classification:

## Trigger and impact
- Alert:
- Affected APIs/tenants/Regions:
- Read/write implications:
- Safety vs availability risks:
- Severity decision:

## Roles and authorization
- Incident commander:
- Technical owner:
- Operator:
- Scribe:
- Required role for observation:
- Required role for changes:
- Break-glass policy:

## Preflight and evidence
- Timestamp:
- Cluster topology:
- Quorum/replica health:
- App p99/errors/retries:
- Data/CDC/backup state:
- Recent changes:
- Evidence links/hashes:
- Unknowns:

## Hypotheses
- Most likely cause:
- Alternative causes:
- What would falsify each?

## Action plan
- Lowest-risk mitigation:
- Target and scope:
- Preconditions:
- Approvals:
- Command or approved automation:
- Expected behavior:
- Stop conditions:
- Undo/recovery path:

## Verification
- Client-facing SLO:
- Database health:
- Replication/quorum:
- Data correctness/receipts:
- CDC/projection freshness:
- Security/negative permission tests:
- Evidence of before/after:

## Closure
- Mitigated time:
- Restored time:
- Resolved time:
- Residual risks:
- Owner handoff:
- RCA and follow-up:
```

**Populate runbook templates with verified facts, validate against exact target engines and versions, and store them under change control.** Never embed passwords or ungated destructive commands into widely shared documentation.

## 93. Post-Incident Report Template

```markdown
# Incident Report: <INC-ID>

## Executive summary
- What happened?
- User and business impact:
- Data/security implications:
- Start, mitigation, restoration, resolution times:

## Timeline
- UTC timestamp + action/evidence/decision:
- Role/approval at each high-risk step:
- Clock skew or missing observations:

## Technical evidence
- Runtime versions/topology:
- Client errors and p95/p99:
- Replication/quorum:
- Disk/CPU/IO/cache:
- CDC/backup:
- Authoritative data reconciliation:
- Source links and redacted artifact hashes:

## Root cause and contributing factors
- What is confirmed?
- What remains uncertain?
- Why detection/mitigation took this long?

## Recovery verification
- SLO recovered:
- No duplicate/lost acknowledged effects:
- Deletes/tombstones correct:
- Projection freshness within bounds:
- Access/permissions validated:

## Corrective actions
- Action / owner / due date / verification test:
- Runbook changes:
- Alert thresholds/automation changes:
- Drill/review date:
```

Never present hypotheses as proven facts. Clearly separate **inconclusive items** alongside follow-up verification plans.

## 94. Common Mistakes

**“The cluster shows GREEN, so the incident is over.”** Green never proves business data correctness.

**“Restarting is safe—do it first and diagnose later.”** Restarts can break quorum, wipe diagnostic evidence, and trigger retry storms.

**“Everyone in the incident channel gets admin access.”** Coordination roles do not grant mutation rights.

**“Incident response approval authorizes an overwrite restore.”** High-risk operations demand explicit scope and dedicated approvals.

**“Read commands are always harmless.”** Full scans and profilers can saturate clusters and expose sensitive records.

**“Log raw queries as much as possible.”** Risks leaking PII/credentials and overwhelming observability pipelines.

**“A timeout proves the write failed.”** The server may have committed before the ACK was lost.

**“Replica `NOT_FOUND` proves the record disappeared.”** It may reflect replica lag, stale indexes, or stale caches.

**“Lowering quorum or consistency is just performance tuning.”** It alters durability and correctness guarantees.

**“Adding more retries boosts availability.”** Retry amplification can tip degraded clusters into full collapse.

**“Having backups means we can recover.”** Restores and version compatibility must be actively tested.

**“The newest restore snapshot is always right.”** It may omit subsequent writes or preserve recent corruption.

**“A file SHA-256 proves the evidence is true.”** Digests protect byte integrity, not source truthfulness.

**“A dashboard screenshot is enough.”** Without timestamps, sources, scope, and raw counts, screenshots are hard to reproduce or trust.

**“Monitoring average CPU is sufficient.”** Single hot shards or partitions saturate while cluster averages look low.

**“Changing schemas or indexes mid-incident always helps.”** Index builds elevate disk, write, and compaction load and often worsen outages.

**“Pause all CDC to relieve load.”** Pushing past source retention risks permanent replay gaps.

**“Resetting checkpoints to latest fixes lag.”** It permanently discards unapplied events.

**“An HTTP 403 just means widen the role.”** Access denial may be security working exactly as designed.

**“Cloud IAM and database roles are identical.”** Control planes, data planes, and Kubernetes maintain distinct authorization boundaries.

**“Shut off logging to save resources, investigate later.”** Disabling logs erases forensic trails; weigh decisions carefully.

**“After failover, every app recovers automatically.”** Pools, retries, CDC, and consistency all require explicit validation.

**“Matching counts prove source and projection match.”** Verify keys, versions, hashes, and tombstones.

**“A runbook with 20 commands is complete.”** Without stop conditions, permissions, approvals, and verification gates, it remains incomplete.

**“The RCA found root cause, so drills aren't needed.”** Only testing proves preventive controls hold under stress.

## 95. Immediate Incident Triage Checklist

```text
[ ] Incident ID, severity, IC, and technical owner clear.
[ ] Impact classified across reads, writes, data correctness, and security.
[ ] Any suspected data loss, duplicates, or tenant leaks escalated?
[ ] Time window, topology, region, and affected tenants recorded?
[ ] Pre-change metrics and evidence safely captured?
[ ] Clock skew and correlation IDs checked?
[ ] Recent deployments, config edits, or role changes checked?
[ ] Logical requests vs. physical retries separated?
[ ] Timed-out writes treated as UNKNOWN until proven?
[ ] Quorum, leaders, and replica lag verified at the right scope?
[ ] Disk, compaction, repair, and CDC backlogs inspected?
[ ] Stale caches, cold caches, and source fallbacks checked?
[ ] Runbook matches exact version and topology?
[ ] Operator holds proper role for the planned action?
[ ] High-risk action explicitly approved with bounded scope?
[ ] Preconditions, stop conditions, and undo/recovery recorded?
[ ] No destructive commands used to “probe” production?
[ ] Evidence scrubbed of credentials and raw PII?
[ ] Post-action SLOs and resource impact measured?
[ ] Business receipts, unique effects, and tombstones verified?
[ ] CDC and projection freshness recovered?
[ ] Backup/restore posture and RPO/RTO assessed?
[ ] Dedicated security playbook engaged if needed?
[ ] Evidence links, hashes, and decision log recorded?
[ ] MITIGATED, RESTORED, and RESOLVED clearly separated?
[ ] Owners assigned for residual risks and RCA action items?
```

## Conclusion

**Incident runbooks, operational permissions, and verification evidence** form an inseparable triad in responsible NoSQL operations. A runbook only works when it specifies **applicability, owners, preconditions, permitted actions, stop conditions, recovery paths, and proof of outcome**. Permission systems stay safe only when **observers, operators, migration/restore owners, and security administrators never share default admin credentials**, even under emergency pressure.

Evidence must be preserved with **source, timestamp, scope, collector, redaction, and integrity**, interpreted honestly within each measurement's limits. `Cluster UP`, `HTTP 200`, or flat CPU charts prove only partial availability; closing an incident requires verifying **quorum/replication, `UNKNOWN` writes, idempotency, deletes/tombstones, CDC checkpoints/freshness, backup/RPO posture, and business invariants**. Topology mutations, consistency downgrades, checkpoint resets, and overwrite restores must pass through proper risk tiers and approvals.

While inspection and control tools differ across MongoDB, Cassandra/ScyllaDB, Redis, and DynamoDB, the operational discipline stays constant: **gather bounded evidence first, pick the least destructive mitigation, enforce authorization and change gates, re-measure live state, reconcile data, and document clearly what is proven versus uncertain**. A well-handled incident is not merely “the service came back”—it means **the service honors its contract, data remains trustworthy, and every action is traceable, defensible, and feeds continuous improvement**.
