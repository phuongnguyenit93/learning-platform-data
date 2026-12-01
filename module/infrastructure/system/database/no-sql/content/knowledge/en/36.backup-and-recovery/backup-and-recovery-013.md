# Measuring Recovery Time and Running Periodic Drills in Isolated Environments

## 1. A Backup "Succeeded" Yet the System Still Fails to Recover

A Java platform uses NoSQL as the data source for orders. The backup dashboard shows:

```text
Backup completed: SUCCESS
Last snapshot: 01:00
Backup file: 1.8 TB
Archive retention: 30 days
```

At 10:15, an admin operation accidentally drops the collection. The operations team starts recovery at 10:45. By 12:30, the database restore finishes, yet the application still fails because:

- The key required to decrypt the backup lives in another cloud account that the restore worker lacks permission to access.
- Secondary indexes have not finished building, pushing query latencies into tens of seconds.
- Collections exist, yet schemas and event consumers are incompatible.
- The CDC connector started from an overly old checkpoint, emitting duplicate events.
- Records previously deleted under privacy policies before the incident reappeared from the backup.
- DNS cutover and connection pools were not updated.
- Nobody knows whether the restored data preserved transactions confirmed at 09:55.

The system had a **successful backup**, yet the **service recovery process** was incomplete. If the business commits to restoring service within 60 minutes and losing at most 5 minutes of data, an 01:00 backup clearly does not prove either commitment on its own.

Therefore, recoverability cannot be evaluated merely from `backup=SUCCESS`. You must **measure real durations**, **identify recoverable data points**, **verify data correctness**, and **run periodic drills in isolated environments** before facing an actual disaster.

This lesson belongs to **Database No SQL**, chapter **Backup and Recovery**, topic **"Measuring Recovery Time and Running Periodic Drills in Isolated Environments"**.

> **Principle:** A drill succeeds only when it recovers **the right data, right permissions, and right application flows** and measures **end time by service definition**, not merely because a restore command returned exit code 0.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish RTO, RPO, MTTD, data restore time, application recovery time, cutover time, and verification time.
2. Build timelines with quantitative markers, accurate clocks, and pass/fail thresholds.
3. Distinguish target RPO from **observed staleness of recovered data**.
4. Define drill scope: recovering one record, a collection/table, a shard/cluster, a region, or an entire service.
5. Design a recovery environment **isolating networks, credentials, event side effects, and sensitive data**.
6. Select backups/PITR snapshots and verify decryption/readability under real recovery roles.
7. Establish safe restore–replay–index-rebuild–validate–cutover workflows.
8. Use source positions, event IDs, checksums, manifests, and business invariants to measure correctness.
9. Run drills across MongoDB, Cassandra, DynamoDB, Redis, and search/read models using engine-appropriate mechanisms.
10. Measure and analyze bottlenecks: transfer, decrypt, import, indexing, replication, DNS, startup, and data verification.
11. Build scripts/Java telemetry to record timestamps without mutating production data.
12. Organize recurring drill schedules, ownership, evidence, reporting, runbook improvements, and retesting.
13. Distinguish **succeeding once in a sandbox** from **meeting commitments during an active production disaster**.

## 2. Core Concepts: Backup, Restore, Recovery, and Disaster Recovery

| Term | Meaning | Related Metrics or Evidence |
|---|---|---|
| **Backup** | Creating a data copy usable for recovery | Backup success, integrity, retention |
| **Snapshot** | Capturing data state for a given scope/point | Snapshot ID, consistency point |
| **PITR** | Recovering to a valid instant inside supported retention | Earliest/latest restorable point |
| **Restore** | Reading backup/logs and rebuilding storage state | Bytes restored, stage duration, errors |
| **Recovery** | Returning data **and service** to an acceptable state | RTO, RPO, correctness, health |
| **Disaster recovery (DR)** | Recovering from large-scale disasters | Runbooks, DR site, RTO/RPO, drills |
| **Failover** | Switching traffic to another instance/region | Detection + routing + data state |
| **Failback** | Returning from DR to primary once stabilized | Reconciliation, cutback risks |
| **Rebuild** | Reconstructing indexes/replicas/projections from authority | Completeness watermark, index correctness |
| **Recovery drill** | Timed rehearsal verifying outcomes | Evidence, measured durations, gaps |
| **Isolated restore** | Restoring to a target separated from production | Network/IAM/KMS/side-effect controls |
| **Chaos/fault test** | Deliberately injecting faults to test response | Fault hypothesis and safety envelope |

### 2.1. Replication Is Not Backup

An application with RF=3 or primary–secondary replication survives a single node failure. However, accidental deletes or bad writes quickly replicate to all copies. Only independent backups/PITR give you a chance to restore pre-error state.

### 2.2. Having a Backup That Cannot Be Restored Is Still a Risk

An archive may exist while lacking:

- Encryption keys.
- Schema metadata.
- Uncorrupted blocks.
- Transaction/change logs.
- Sufficient disk/capacity.
- Active access permissions.
- Compatible restore tool versions.

Hence **restore tests** are required, not just backup file checksums.

### 2.3. Successful Restore Does Not Equal Service Ready

A database can answer pings while data, indexes, read models, auth, connectors, or query SLOs remain unmet. Any definition of "recovered" must state concrete **business-serving acceptance criteria**.

## 3. What Is RTO?

**Recovery Time Objective (RTO)** is the maximum acceptable duration a function or system may stay unresponsive after an incident, measured from a **defined incident start** to **service restoration per agreed criteria**.

\[
RTO_{\text{target}} = t_{\text{service\_restored}}-t_{\text{incident\_start}}
\]

This is an organizational objective, not whatever figure a backup tool reports.

### 3.1. An Illustrative Timeline

```text
10:00  Data incident starts, critical API stops serving properly
10:08  Monitoring detects issue
10:15  On-call acknowledges incident
10:25  Decision made to restore
10:40  Recovery environment provisioned
11:30  Database restore finishes
11:45  Index rebuild and required replay complete
11:58  Data checks and authorization pass
12:10  Routing switched, API and synthetic checks pass
```

Taking 10:00 as start and 12:10 as completion:

\[
RTO_{\text{observed}}=130\text{ minutes}
\]

Measuring only from "restore started" (10:25) to "database restore finished" (11:30) yields 65 minutes—which **is not full RTO** in this example.

### 3.2. Define Where the Clock Starts

Some scenarios start the clock at outage onset, others when an incident is declared or DR is invoked. Specify this clearly in your SLA/DR plan; never shift starting lines to flatter numbers.

- `t0`: instant the function first stops meeting criteria.
- `t_detect`: instant monitoring triggers.
- `t_ack`: on-call acknowledges the incident.
- `t_decide`: decision to invoke DR.
- `t_restore_start`: restore workload begins.
- `t_data_ready`: storage reconstruction finishes.
- `t_validation_pass`: data and security checks pass.
- `t_service_restored`: app serves correctly per acceptance criteria.

### 3.3. Distinguish Targets from Actuals

- **RTO target:** business mandates ≤60 minutes.
- **Observed exercise duration:** in a drill, 45 minutes from simulated T0 to service criteria.
- **Production RTO:** measurable only from real incidents with trustworthy timestamps.

A 45-minute drill provides useful evidence, yet **does not guarantee** every real disaster recovers in 45 minutes.

### 3.4. Never End RTO at "Database Port Open"

A valid `service_restored` milestone may require:

- Logging in with valid identities.
- Reading accurate profile/order records.
- Writing new operations per the consistency contract.
- Critical transactions and idempotency working properly.
- Zero real external side effects in drill environments.
- Latency and error rates within SLO.
- Projections/search meeting accepted freshness or working via fallbacks.
- Policy-deleted data staying absent.

Depending on the system, a read-only mode can count as **partial recovery**, never full recovery when the write path remains down.

## 4. What Is RPO?

**Recovery Point Objective (RPO)** is the maximum acceptable **loss of data progress** during recovery, usually expressed as the time elapsed between the **failure point** and the **latest recoverable data point**.

\[
RPO_{\text{observed}}=t_{\text{failure}}-t_{\text{latest\_recoverable\_commit}}
\]

This formula captures staleness in time and requires a consistent definition of `latest_recoverable_commit`; in multi-partition distributed systems, you often need **vector checkpoints** and committed-operation verification rather than a single global timestamp.

### 4.1. Example

```text
01:00  Full snapshot
09:55  Last durable change log available for replay
10:00  Failure
```

Restoring the 01:00 snapshot and replaying valid logs through 09:55 yields a **theoretical progress gap of 5 minutes**, not 9 hours. Still, you must prove the log has zero gaps, replays cleanly, and has required keys/schemas.

### 4.2. RPO Differs from Retention

30-day backup retention means recovery points stay available across that window—**not** a 30-day data loss window nor 0 minutes. Retention, backup cadence, and PITR log coverage are separate concepts.

### 4.3. RPO=0 Does Not Happen Automatically Just Because RF=3

If async replication drops recently acknowledged writes on failover, or backup/log pipelines miss commits, three replicas do not guarantee zero loss. RPO targets depend on write acknowledgments, replication, WAL/oplog, PITR, and disaster scope.

### 4.4. RPO by Data Criticality

An application may tolerate:

- Analytics aggregates: lose 2 hours of progress and rebuild.
- Search index: rebuild from source under a freshness SLA.
- Orders/ledger: zero lost committed business facts.
- Cache: flush safely.
- Session state: prompt users to re-authenticate.

Not every store needs the same RPO when architectures separate sources of truth from derived stores.

### 4.5. RPO Must Be Verified via Data, Not Backup Timestamps Alone

A snapshot labeled `createdAt=09:55` might omit transactions ACKed at 09:55 depending on snapshot consistency or log cutoffs. Verify using commit/operation ledgers, source positions, or manifests.

## 5. Additional Recovery Metrics to Measure

| Symbol/Metric | Meaning | Purpose |
|---|---|---|
| **MTTD** | Mean Time To Detect | Improve monitoring |
| **MTTA** | Mean Time To Acknowledge | Optimize on-call response |
| **MTTR** | Mean Time To Repair/Recover/Restore (per definition) | Track trend across incidents/drills |
| **Restore duration** | Restore start to storage ready | Measure tool/transfer capability |
| **Data verification duration** | Data ready to correctness pass | Measure verification cost |
| **App recovery duration** | Startup, dependency wiring, readiness | Evaluate runtime dependencies |
| **Cutover duration** | Switching traffic/readers/writers | Assess DNS, routing, credential risks |
| **Time to durable checkpoint** | Time to obtain a new recovery point | Verify logs/PITR |
| **Latest restorable age** | Age of newest recoverable point | Monitor RPO posture |
| **Recovery completeness** | Share of data/operations/invariants restored | Evaluate correctness |
| **Drill coverage** | Number of scenarios/components rehearsed | Track readiness |
| **Recovery cost** | Compute/storage/network/egress/engineering hours | Capacity planning |

### 5.1. MTTR Is an Average; RTO Is a Target

Low MTTR does not prove rare incidents stay within RTO, nor that p99 restore time meets goals. Track **distributions** broken down by dataset size and failure scenario.

### 5.2. Do Not Mechanically Add Every Stage Duration

Some stages run concurrently:

```text
             +--- restore catalog ---+
Provision ---|                       |--- validation --- cutover
             +--- restore orders ----+
```

Total elapsed time follows the **critical path**, not necessarily the sum of every task. Record both per-stage durations and total wall-clock elapsed time.

### 5.3. Measure at the Right Boundary

For example:

- Ordering API RTO: until create/read/idempotency work accurately.
- Analytics dashboard RTO: until reporting data is complete and queries meet SLO.
- Platform RTO: until all critical services declared in the business contract recover.

A ready database paired with a broken API due to DNS/TLS has not met service RTO.

## 6. From Business Requirements to RTO/RPO Objectives

Never pick RTO/RPO merely because a backup vendor advertises "near-zero."

### 6.1. Classifying Data and User Journeys

| Item | Impact When Unavailable | Recovery Source |
|---|---|---|
| Payment ledger | Financial errors / broken reconciliation | Durable source + logs/backups/settlement |
| Orders | Cannot place or view orders | NoSQL snapshots/PITR |
| Inventory reservations | Risk of overselling | Ledger + conditional writes |
| Search/read models | Stale/incomplete results | Rebuild from source/event log |
| User preferences | Degraded UX | Backup, criticality-dependent |
| Redis cache | Elevated latency | Repopulate from source |
| Audit/security events | Lost evidence and compliance risk | Immutable log / separate retention |

### 6.2. Business Impact Analysis (BIA)

Ask:

- How much revenue or safety impact does each minute of downtime cause?
- Does a manual workaround exist?
- Can the product operate in read-only mode?
- Which data is impossible to recreate?
- Which steps depend on external providers?
- Which legal and privacy mandates apply?
- Which RTO/RPO targets have owners formally signed off on?

### 6.3. Dependencies Dictate Realistic Objectives

An API cannot recover when its DB holds data yet the authorization service, secret manager, KMS, or DNS remains down. DR plans must map dependencies and define appropriate recovery or degraded modes.

### 6.4. Priority Tiers

You might define:

1. **Tier 0:** financial data, identity/authorization, authoritative orders.
2. **Tier 1:** customer-facing read models.
3. **Tier 2:** internal analytics/search/reporting.
4. **Tier 3:** caches and easily recomputed data.

Tiers above are illustrative; never impose arbitrary minute targets across all organizations. Derive RTO/RPO and drill schedules from your BIA.

## 7. Real RTO Is a Chain of Activities

One model:

```mermaid
flowchart LR
    A["Incident occurs"] --> B["Detect & triage"]
    B --> C["DR decision & approval"]
    C --> D["Provision isolated recovery"]
    D --> E["Restore NoSQL base"]
    E --> F["Replay PITR/CDC, rebuild indexes"]
    F --> G["Data and security validation"]
    G --> H["Start app & dependencies"]
    H --> I["Controlled cutover & smoke"]
    I --> J["Service restored"]
```

### 7.1. Commonly Forgotten Intervals

- On-call deciding whether restore is genuinely warranted.
- JIT approvals to access backup vaults and decryption keys.
- Provisioning nodes, disks, networks, and quorums.
- Downloading backups from object storage.
- Decompressing/decrypting before importing.
- Rebuilding secondary indexes.
- Replica initial sync and anti-entropy/repair.
- Recovering transaction/PITR logs.
- Starting Java apps, migrations, and configs.
- Verifying tenant authorization and external integrations.
- Rerouting clients, DNS, and connection pools.
- Discovering data gaps and rolling back/fixing before cutover.

### 7.2. Critical Path Matters More Than One Command

If restoring data takes 20 minutes yet obtaining a KMS grant manually takes 2 hours, approval workflows govern RTO. Drills must **follow real incident permissions and workflows**, never pre-granting admin credentials to flatter numbers.

### 7.3. Plan the Recovery Destination

Spinning up a cluster in the same region during a region-wide outage fails the DR scenario. Conversely, a "dropped table" drill may legitimately restore into a separate account/project within the same region.

### 7.4. Incident Type Dictates the Recovery Path

- Node disk loss: replacing/rebuilding a replica may outpace full backup restore.
- Accidental table drop: requires PITR before the incident.
- Logical data corruption: restore + selective replay/correction.
- Region outage: cross-region failover/restore.
- Ransomware/compromised admin: immutable backups, clean room, and security clearance.
- Lost search index: rebuild from source without restoring the authoritative NoSQL DB.

## 8. Conditions for a Meaningful Drill

A drill must specify clear **inputs, constraints, success criteria, and evidence**.

### 8.1. Exercise Charter

```yaml
exerciseId: "dr-orders-2026-11"
scenario: "Accidental drop of orders collection at source"
environment: "isolated-recovery-sandbox"
owner: "database-sre"
observer: "security-and-business-owner"
rtoObjectiveMinutes: 60
rpoObjectiveMinutes: 5
triggerDefinition: "simulated incident start timestamp"
recoveryTarget:
  service: "orders API"
  mode: "read-write"
  expectedDataPoint: "last verified recoverable commit"
dataValidation:
  - "identity manifest matches at cutoff"
  - "ACKed ledger operations exist or gap classified"
  - "no duplicate orders"
  - "delete/tombstone suppression preserved"
  - "tenant permission tests pass"
safetyControls:
  - "never route production traffic"
  - "never send emails/payments from sandbox"
  - "never use production DB credentials"
  - "restore only to allowlisted destination"
stopConditions:
  - "production endpoint accessed from sandbox"
  - "potential external side effect detected"
  - "backup/data exposure outside scope"
  - "isolated environment loses isolation"
```

This is a sample charter, not a direct config file for any DR tool. Numerical thresholds are illustrative and must originate from business requirements.

### 8.2. Explicitly State What Must Never Happen

Any environment holding restored real data must be **unable** to:

- Overwrite production DBs.
- Send real payment captures/refunds to providers.
- Send emails/SMS/push notifications to real users.
- Publish events to production brokers.
- Call production third-party webhooks.
- Expose backups/archives publicly.
- Access unauthorized tenants.
- Open arbitrary network egress when holding PII.

### 8.3. Never Cause a Disaster While Rehearsing

Test restoring from **existing backups** into an isolated destination; never induce real production outages by dropping tables or breaking quorum just for "realism."

## 9. What Must an Isolated Environment Isolate?

```mermaid
flowchart TB
    P["Production NoSQL + applications"] -->|Policy-based backup copy| V["Immutable / secured backup vault"]
    V -->|Approved read only| R["Isolated recovery VPC/account/project"]
    subgraph R["Isolated recovery environment"]
        DB["Restored NoSQL"]
        APP["Recovery Java application"]
        FAKES["Fake payment/email/webhooks"]
        TEST["Synthetic smoke and data verifier"]
        LOG["Drill logs/audit"]
        APP --> DB
        APP --> FAKES
        TEST --> APP
        TEST --> DB
        APP --> LOG
    end
```

### 9.1. Minimum Isolation Controls

- Separate account/project or namespace per threat model.
- Database cluster/table/collection **distinct** from source.
- Dedicated credentials/IAM role for restore workers.
- Network firewalls and private subnets.
- Strict egress allowlists.
- DNS/hostnames unable to resolve back to production.
- Isolated messaging topics and consumer groups.
- Dedicated secret manager scopes.
- Scoped KMS grants limited to backup source and restore target.
- Dedicated object-storage buckets/prefixes for logs/results.
- Lifecycle cleanup and cost caps.
- Auditing of all elevated roles and data reads.

### 9.2. Logical Isolation vs. Account Isolation

An `orders_dr_test` database on the same production cluster may work for small unit smoke tests, yet is usually **unsuitable** for full DR measurement: it shares failure domains, capacity, and IAM, and risks accidental drops/imports. For sensitive data or full-scale restores, an independent account/VPC/cluster sharply reduces risk.

### 9.3. Size the Isolated Environment Adequately to Measure

If the sandbox only gets 10% of production CPU/disk, measured RTO misrepresents true DR capacity. Conversely, abnormally fast storage/networking inflates optimism. Document resource equivalence and deltas explicitly.

### 9.4. Protect Data Residency

Copying backups containing PII into unapproved regions or third parties still violates policy even during a drill. Match regions, accounts, encryption keys, and retention to compliance rules.

### 9.5. Environment Cleanup Is Mandatory

After the drill, delete/retire the sandbox per policy, revoke temporary credentials/KMS grants, purge temporary exports, close firewall rules, and archive reports/audit evidence. Where evidence retention applies, separate minimal audit proof from raw customer PII.

## 10. Two Drill Data Strategies: Synthetic vs. Production Backups

### 10.1. Synthetic Fixtures

Pros:

- Contains zero customer data.
- Easy to construct edge cases.
- Pre-computed expected checksums/IDs.
- Lightweight enough to run small sets in CI.

Cons:

- Does not mirror production size distribution, document shapes, tombstones, indexes, hot keys, and data skew.
- Does not prove real production backups decrypt and restore cleanly.

### 10.2. Protected Production Backups

Pros:

- Exercises real formats, compression, volume, versions/schemas, and restore chains.
- Uncovers actual dependencies across snapshots, WALs, key grants, and manifests.

Cons:

- Holds PII, secrets, and point-in-time deleted records.
- Carries exfiltration and accidental side-effect risks.
- Demands strict data-residency controls and access auditing.
- Can consume significant compute/storage.

### 10.3. Combining Both

A strong DR program pairs:

- **Synthetic/obfuscated data** for frequent drills, fault injection, and integration tests.
- **Clean-room production backup restores** under strict policy to prove operational readiness.
- **Anonymized representative datasets** for throughput/query benchmarking where anonymization preserves key data shapes.
- **Full-size tests** periodically to prove real capacity and duration, beyond 1 GB demos.

Never extrapolate a 30-second 100 MB synthetic restore into proof you can restore 20 TB in 30 minutes.

## 11. Designing Scenarios by Severity

A drill matrix should span:

| Scenario | Data Requiring Recovery | Typical Focus |
|---|---|---|
| Single-document corruption | One entity + version | Point-in-time accuracy, no overwrite |
| Thousands of bad updates | Partition/collection slice | PITR vs. selective replay |
| Dropped collection/table | Large dataset | Schema/indexes/backup chains |
| Single-node disk failure | Replica/state copy | Replication, rebuild, failover |
| Replica set loses majority | Membership and history | DR boundaries, data-loss risks |
| Whole region unavailable | Region/service | KMS, networking, cross-region recovery |
| Corrupted backup object | Secondary backup/source | Integrity checks and fallbacks |
| Unreachable KMS key | Encryption dependency | Key grants, escalation paths |
| CDC retention gap | Event pipeline | Snapshot + CDC gapless rebuild |
| Ransomware/compromised admin | Clean backup + security clearance | Immutable vaults, rotation, forensics |
| Total search-index loss | Derived read model | Rebuild from source/event archives |
| Redis cache wipe | Cache/pending state | Source fallback; key rebuild |
| Broken authorization config | Credentials/ACLs | Controlled permission restoration |

### 11.1. Do Not Drill Everything in One Day

Prioritize by risk, critical paths, incident history, recent architectural shifts, and compliance mandates. One tightly scoped drill with measurable outcomes beats checking every box superficially.

### 11.2. Full-Stack Differs from DB-Only Restore

A DB-only drill tests storage mechanics; an **end-to-end** drill tests the Java apps, IAM, KMS, networking, queues, schemas, indexes, read models, DNS/cutover, and external integrations too.

### 11.3. Never Ignore User-Caused Incidents

DR is not solely for hardware crashes. Accidental deletes, buggy migrations, bad bulk updates, and wrong tenant filters all require PITR and reconciliation.

## 12. Prerequisites Before Starting the Drill Clock

Prepare **targets** in advance without "cheating" by pre-doing manual steps a real incident would require.

- Inventory: databases/tables/collections/indexes, engine/server versions.
- Source backup IDs, PITR windows, log chains, and manifests.
- Critical entity/operation IDs for reconciliation.
- Permissions and KMS/key dependencies.
- IaC templates for DR infrastructure.
- Compatible restore binaries/drivers.
- Capacity quotas/reservations and cloud accounts.
- Recovery app images/configs and mock endpoints.
- Monitoring dashboards and event timestamp capture.
- Business acceptance test suites.
- Stop conditions and escalation contacts.
- Independent custodian holding approvals/evidence.
- Cleanup and data-retention checklists.

### 12.1. Platform Readiness vs. Unlimited Pre-Provisioning

Preparing IaC templates is fair, yet if RTO covers spinning up a cold DR site, **provisioning time must be timed**. If your organization pays for warm standbys, test under actual warm-standby assumptions and document it.

### 12.2. Lock Pass/Fail Thresholds Upfront

Never move goalposts after seeing results. For example, target RTO 60 minutes, RPO 5 minutes, zero data invariant violations. If an unexplained data gap appears, the exercise fails even if uptime meets target.

### 12.3. Never Fall Back to Production Superusers

If the scoped restore role hits a permission error, that discovery is a key finding of the drill. If bypassed via unrestricted admin roles, report the missing dependency and broken permission model instead of calling the standard procedure passed.

## 13. Designing Measurement Markers: Checkpoints and Event Evidence

A drill can log structured markers:

```json
{
  "exerciseId": "dr-orders-2026-11",
  "scenario": "delete_collection",
  "environment": "isolated-sandbox",
  "rtoTargetSeconds": 3600,
  "rpoTargetSeconds": 300,
  "markers": [
    {"name": "incident_start", "time": "2026-11-14T10:00:00Z"},
    {"name": "detected", "time": "2026-11-14T10:08:00Z"},
    {"name": "recovery_decision", "time": "2026-11-14T10:20:00Z"},
    {"name": "restore_start", "time": "2026-11-14T10:35:00Z"},
    {"name": "db_data_ready", "time": "2026-11-14T11:15:00Z"},
    {"name": "data_verified", "time": "2026-11-14T11:30:00Z"},
    {"name": "service_ready", "time": "2026-11-14T11:45:00Z"}
  ]
}
```

With these markers, total elapsed time is 105 minutes—exceeding the 60-minute RTO. "DB restored in 40 minutes" does not alter the outcome.

### 13.1. Keep Marker Recording Independent

If production telemetry breaks during a real incident, recovery timestamps must persist through an independent sink or audited manual log sheet. Never rely solely on the failed database's logs.

### 13.2. Clock Synchronization

Host clocks can drift. Enforce NTP and UTC. For elapsed durations inside **one continuously running process**, use monotonic clocks (`System.nanoTime()` in Java) to avoid wall-clock jumps. When stitching timestamps across hosts/restarts, record UTC timestamps, clock sources, and clock uncertainty bounds.

### 13.3. Every Marker Needs Verifiable Evidence

"DB ready" maps to metric/command output, "data verified" maps to checksum/reconciliation reports, and "service ready" maps to E2E synthetic tests. Never fill markers by guesswork.

### 13.4. Measure Failures and Retries Too

If restore attempt 1 fails on KMS at 10:50 and attempt 2 succeeds at 11:15, total elapsed time still counts from `incident_start`—never reset the stopwatch for attempt 2.
## 14. Building an Auditable Timing Instrumentation System

Every stage should record three pieces of data:

1. **Timestamps:** UTC wall-clock instants with explicit zone.
2. **Durations:** monotonic elapsed duration within a single process.
3. **Evidence:** command outputs, operation IDs, snapshot IDs, log positions, test reports, or artifact digests.

### 14.1. Stage Event Sample

```json
{
  "exercise_id": "dr-orders-2026-11",
  "stage": "RESTORE_DATA",
  "event": "COMPLETED",
  "started_at_utc": "2026-11-14T10:35:00Z",
  "ended_at_utc": "2026-11-14T11:15:00Z",
  "duration_seconds_monotonic": 2400,
  "result": "SUCCESS",
  "evidence_ref": "restore-job/attempt-2",
  "bytes_processed": 900000000000,
  "retries": 1
}
```

`duration_seconds_monotonic` applies only when start and end stay within one process/clock domain. Across worker restarts, rely on synchronized wall-clock events with uncertainty bounds and attempt segmentation.

### 14.2. Stage Dictionary Definitions

| Stage | Start | End | Evidence |
|---|---|---|---|
| Detect | Incident begins | Alert crosses threshold | Alert timestamp |
| Triage | Alert acknowledged | DR decision made | Ticket, approver |
| Provision | Infra creation initiated | Cluster/identity ready | IaC job logs |
| Backup locate | Restore point selected | Chain/keys verified | Backup manifest |
| Transfer | Download/copy begins | Bytes land on target | Transfer job + checksums |
| Restore | DB restore starts | Storage reports complete | Restore job ID |
| Log replay | Replay starts | Target watermark reached | Log sequence |
| Index rebuild | Build starts | Index ready/valid | Index status |
| Replica catch-up | Secondaries sync | Required replicas healthy | Replication metrics |
| Data validation | Verifier starts | Invariants pass | Verification report |
| Application startup | Recovery app boots | Health/readiness passes | Deployment logs |
| Cutover | Routing change begins | Approved client path passes | DNS/proxy evidence |
| Stabilization | Traffic served | Error/p99/lag in SLO window | Telemetry metrics |

Stages may overlap, repeat, or be skipped by scenario. Mark unused stages explicitly as N/A instead of reporting "0 seconds because everything went fast."

### 14.3. Start Timing from Incident Onset

In drills, `incident_start` may be injected by the exercise controller. Observed drill RTO starts there, not from when the chosen backup happened to start.

### 14.4. Distinct Metrics Within the Same Exercise

```text
Total simulated outage-to-service-ready: 105 min
Restore job duration:                 40 min
Data verification duration:          15 min
Cutover readiness:                    15 min
Approval + provisioning:             35 min
```

Since tasks can run in parallel, this is conceptual; sequential runs add up cleanly, whereas parallel workflows require critical-path accounting.

### 14.5. Stages Need Timeouts and Deadlines

A stalled restore job must never sit indefinitely labeled "in progress." Set stage deadlines triggering escalation, alternate backup selection, scaling, or halting per runbook—sized to the DR budget, not arbitrary defaults.

## 15. Java 17: Monotonic Clocks and RTO Checkpoints

A compact helper records **in-process** elapsed durations via `System.nanoTime()` alongside UTC audit timestamps. It **does not replace** distributed tracing/collectors, yet avoids the common mistake of subtracting `System.currentTimeMillis()` for benchmarks.

### 15.1. Illustrative Code

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class RecoveryClock {
    public record Marker(
        String name,
        Instant observedAtUtc,
        Duration elapsedSinceStart
    ) {}

    private final long startedNano;
    private final Instant startedAtUtc;
    private final List<Marker> markers = new ArrayList<>();

    public RecoveryClock() {
        this.startedNano = System.nanoTime();
        this.startedAtUtc = Instant.now();
        markers.add(
            new Marker(
                "incident_start",
                startedAtUtc,
                Duration.ZERO
            )
        );
    }

    public synchronized Marker mark(String name) {
        Objects.requireNonNull(name, "name");

        if (name.isBlank()) {
            throw new IllegalArgumentException("name");
        }

        long elapsed = System.nanoTime() - startedNano;
        if (elapsed < 0) {
            throw new IllegalStateException(
                "Monotonic counter anomaly"
            );
        }

        Marker marker = new Marker(
            name,
            Instant.now(),
            Duration.ofNanos(elapsed)
        );

        markers.add(marker);
        return marker;
    }

    public synchronized List<Marker> snapshot() {
        return List.copyOf(markers);
    }

    public Instant startedAtUtc() {
        return startedAtUtc;
    }
}
```

### 15.2. Usage

```java
RecoveryClock clock = new RecoveryClock();

// When the controller marks simulated incident_start.
performApprovedRestoreToSandbox();
clock.mark("db_data_ready");

verifyDataAndSecurityInSandbox();
clock.mark("data_verified");

runReadinessChecksAgainstSandbox();
RecoveryClock.Marker ready = clock.mark("service_ready");

long rtoSeconds =
    ready.elapsedSinceStart().getSeconds();

System.out.println("Observed drill RTO seconds = " + rtoSeconds);
```

`performApprovedRestoreToSandbox`, `verifyDataAndSecurityInSandbox`, and `runReadinessChecksAgainstSandbox` are placeholder helpers implemented by your app with guardrails. Never run drill scripts against production.

### 15.3. Limitations to Understand

- `System.nanoTime()` measures elapsed time only while **one JVM/process stays alive**; never compare values across hosts or restarts.
- `Instant.now()` captures UTC audit time, subject to NTP adjustments/skew.
- If the controller restarts, persist checkpoints externally with synchronized wall-clock time and error bounds.
- This class does not detect real business outage onset by itself.
- `service_ready` is valid **only after acceptance tests pass**.
- Never log raw backup credentials, KMS secrets, or customer data.
- In multi-service drills, route verified events into a central **exercise controller** rather than letting individual workers declare "system-wide RTO."

### 15.4. Record More Than Just Raw Seconds

Store structured events enabling trend comparisons across drills:

```json
{
  "exercise_id": "dr-orders-2026-11",
  "stage": "SERVICE_READY",
  "elapsed_ms": 6300000,
  "clock_source": "monotonic-process-1",
  "wall_time_utc": "2026-11-14T11:45:00Z",
  "acceptance_ref": "e2e-verify-report-18"
}
```

Here `elapsed_ms` and `wall_time_utc` illustrate schema structure; in live drills both must come from the same execution record matching defined drill markers.

## 16. Measuring Parallel Workflows via Critical Path

A runbook can parallelize:

- Provisioning the recovery cluster.
- Starting mock integrations.
- Pre-creating index templates.
- Preparing test harnesses.

Once storage is ready, data verification and application startup begin.

### 16.1. DAG Instead of Summing Durations

```mermaid
flowchart LR
  I["Incident start"] --> A["Approval 10m"]
  A --> P["Provision 20m"]
  A --> K["Key access 5m"]
  P --> R["Restore 40m"]
  K --> R
  A --> F["Prepare mocks 15m"]
  R --> V["Validate 15m"]
  F --> V
  V --> S["App readiness 10m"]
  S --> C["Cutover 5m"]
```

Without unexpected delays, the critical path runs through Approval (10) + Provision (20) + Restore (40) + Validate (15) + Readiness (10) + Cutover (5) ≈ 100 minutes; key access and mock prep run in parallel without adding to total elapsed time.

### 16.2. The Bottleneck Is Not Always Restore

If parallel paths stall waiting on manual approvals, vault grants, DNS cutovers, or dataset validation, faster backup compression will scarcely improve RTO.

### 16.3. Building a Time Budget

Example for target RTO=90 minutes:

```text
Detect/triage:     10m
Approval/trigger:   5m
Provision:         15m
Restore/replay:    35m
Validate:          15m
Cutover:           10m
Total budget:      90m
```

This is an **illustrative budget**, not a recommended universal SLO. Use your critical-path DAG to allocate realistic budgets.

### 16.4. When a Stage Exceeds Budget

Runbooks should define pivots: alternate incremental log copies, extra compute/IO, read-only degradation, secondary region activation, or escalation. Never skip verification just to "beat RTO" at the cost of corrupt or leaked data.

## 17. Pinpointing Recovery Points in PITR

PITR typically combines a base backup/snapshot with change logs up to a supported instant.

```text
Base backup at T0
   -> WAL/oplog/change records T0..T1
   -> Replay target at T1
   -> Recovery consistent state
```

### 17.1. Four Distinct Timestamps Never to Confuse

- **Backup job start time.**
- **Timestamp when snapshot holds a consistent recovery point.**
- **Latest available/recoverable log commit time.**
- **Chosen point-in-time target for restore.**

Never assume backup job completion time equals the transaction-consistent snapshot cut.

### 17.2. Which Instant Should You Recover To?

If an erroneous bulk delete began at 10:00, you may need state **just before** the bad delete (e.g., 09:59:59) rather than the latest possible point at 10:05. Valid commits between 10:00 and 10:05 may still need **selective replay**.

### 17.3. Effective RPO When Rolling Back Before a Bug

When intentionally stopping prior to a destructive write, the gap is not a backup-tool failure—it reflects choosing a safe recovery point. Reports must explicitly document:

- Latest available backup/log instant.
- Selected restore instant.
- Legitimate operations excluded after that instant.
- Feasibility of selective replay or compensation.
- Residual business data loss or uncertainty.

Never report `RPO=0` simply because PITR retained logs up to now if you intentionally cut over at an older timestamp discarding later writes.

### 17.4. Why Log Coverage Might Fall Short

- Insufficient oplog/WAL retention.
- Broken snapshot chain.
- Disabled/revoked KMS key.
- Checksum errors or corrupted log segments.
- Unreadable metadata schemas.
- Mismatched source identity post-failover.
- Cross-region replication lag.

Any gap makes the latest **recoverable** point older than the latest **committed** transaction.

### 17.5. Quorum and Commit Semantics

With replicated logs, distinguish locally appended entries, majority-committed entries, and client ACKs. Guaranteeing "zero lost ACKed writes" requires matching write concerns, consistency contracts, and DR fault models—not just log entries existing somewhere.

## 18. Measuring RPO Using an Operation Ledger and Watermarks

A drill can inject synthetic operations with deterministic IDs before the simulated outage:

```text
op-1001 committed at 09:55, ACK success
op-1002 committed at 09:56, ACK success
op-1003 committed at 09:57, ACK success
op-1004 committed at 09:58, ACK success
op-1005 committed at 09:59, ACK success
failure at 10:00
```

Post-restore, the verifier reads the authoritative operation ledger:

| Operation | ACKed Before Failure? | State in Recovered Source | Conclusion |
|---|---|---|---|
| op-1001 | Yes | COMMITTED | Preserved |
| op-1002 | Yes | COMMITTED | Preserved |
| op-1003 | Yes | COMMITTED | Preserved |
| op-1004 | Yes | COMMITTED | Preserved |
| op-1005 | Yes | MISSING | Lost progress or recovery gap |
| op-1006 | Uncertain | UNKNOWN | Must reconcile, do not guess |

### 18.1. The Latest Record Alone Is Insufficient

If `op-1005` exists while `op-1003` vanished due to a log gap, measuring RPO solely by the newest surviving timestamp lies. Verify log **continuity/completeness** across committed ID sets or sequences.

### 18.2. Multi-Partition Logs

Event streams span multiple partitions/shards; one global timestamp does not guarantee every partition recovered to the same cut. Use vector watermarks or per-partition commit sequences/offsets per engine semantics.

### 18.3. Operation Receipts and Deduplication

Synthetic operations should carry stable `operationId`s. Across restore and consumer retries, order/payment counts must never double. True RPO correctness means **neither lost nor duplicated logical business effects**.

### 18.4. Business State vs. Source Logs

A published event whose source transaction never committed—or a committed transaction whose outbox event failed to publish—cannot be reconciled solely by checking "event arrived in Kafka." Pick an unambiguous source of truth.

### 18.5. Mark Unverified RPO Honestly

If ledgers, watermarks, or commit proofs are absent, record **UNVERIFIABLE** or uncertainty bounds—never fabricate 0 minutes.

## 19. Verifying Backup Integrity Before Restoring

A backup archive may read cleanly at the start yet fail or show corruption in trailing blocks.

### 19.1. Metadata to Store Alongside Backups

```yaml
backupId: "orders-backup-2026-11-14-0100"
sourceClusterId: "orders-prod"
engine: "mongodb"
engineVersion: "version-from-backup-manifest"
snapshotConsistentPoint: "source-specific-token"
startTimeUtc: "2026-11-14T01:00:00Z"
endTimeUtc: "2026-11-14T01:25:00Z"
checksumAlgorithm: "SHA-256"
artifactManifest: "manifest-file-reference"
encryptionKeyRef: "authorized-key-id"
retentionPolicy: "production-dr"
storageLocation: "allowlisted-vault"
schemaMetadataRef: "schema-manifest"
logChainRef: "pitr-log-chain"
```

This is a sample manifest, not default output from any MongoDB product.

### 19.2. Checksum Categories

- Object-level checksum: files stayed intact across storage/transfer.
- Archive/manifest checksum: entire backup chain is complete and ordered.
- Engine-specific consistency validation: valid recoverable backup structure.
- Logical data checksum: restored business records match expected contents.
- Source/target reconciliation: post-restore app state matches at cutoff.

Matching archive checksums **do not prove** every record inside satisfies business invariants.

### 19.3. Encryption and Key Metadata

Where backups use envelope encryption, manifests must track key references/versions and restore roles need explicit `Decrypt` grants. Test restores using the **actual recovery identity**; rescuing a drill via the cloud root console invalidates procedural readiness.

### 19.4. Backup Chain Completeness

Incremental backups and PITR logs require an unbroken chain back to the base snapshot. Verify more than whether the latest object exists—drill restores across multiple points, including near retention boundaries.

### 19.5. Data Can Exist Yet Remain Undecodable

If schema registries, serialization metadata, or decryption keys vanish, raw bytes become useless. For instance, backed-up Kafka events encoded with Avro writer schema IDs require historical schema mappings. Include these dependencies in your restore inventory.

## 20. Measuring Restore Throughput and Capacity Forecasting

Restore telemetry should track:

- Raw stored bytes.
- Compressed bytes.
- Transferred bytes.
- Decrypted/decompressed bytes.
- Ingested bytes.
- Restored documents/items/partitions.
- Effective MB/s by stage.
- CPU, disk I/O, network, and memory utilization.
- Connection/worker concurrency.
- Retry, throttling, and error rates.
- Index build durations.
- Replica catch-up/compaction durations.

### 20.1. Distinguish Storage Throughput from Service Ingest Throughput

If an archive is 1 TB compressed and 3 TB uncompressed:

\[
throughput_{\text{transfer}} =
\frac{1\text{ TB compressed}}{t_{\text{network}}}
\]

\[
throughput_{\text{ingest}} =
\frac{3\text{ TB logical/uncompressed}}{t_{\text{import}}}
\]

Never compare 1 TB rates against 3 TB rates without declaring units and stage boundaries.

### 20.2. Lower-Bound Estimation

Suppose 2 TB compressed must cross a 250 MB/s network link:

\[
t_{\min}=\frac{2\times10^{12}}{250\times10^{6}}
=8000\text{ s}\approx2.22\text{ hours}
\]

This is an **ideal transfer lower bound**, omitting decryption, ingest, indexing, verification, retries, shared links, egress caps, and cutover.

### 20.3. Never Blindly Extrapolate Linearly from 1 GB to 10 TB

Large scale changes:

- Compression ratios.
- Large partitions/documents.
- Index build and sort overhead.
- File/object counts.
- Storage throughput and write amplification.
- Network concurrency caps.
- API throttling and cloud quotas.
- Replica initial sync and compaction pressure.
- Data skew.
- JVM memory and GC behavior in Java tools.

### 20.4. Measure Under Realistic Load Conditions

A drill during quiet off-peak hours may run faster than during a shared regional outage when dozens of tenants restore simultaneously. For tight DR budgets, build in headroom, reserved quotas, warm standbys, or empirical safety margins rather than promising best-case timing.

## 21. Provisioning Recovery Environments with IaC

Infrastructure-as-Code keeps drills repeatable with minimal manual toil.

### 21.1. Resources to Codify

- Recovery account/project/VPC/subnets.
- Security groups/firewalls/private endpoints.
- NoSQL cluster/table/keyspace/replica topology.
- Compute/container/volume sizing.
- Restore worker service accounts.
- Scoped backup read roles and KMS grants.
- App namespaces and secret scopes.
- Mock payment/email/webhook endpoints.
- Sandbox broker topics and consumer groups.
- Verifier runners and metric sinks.
- Cleanup, lifecycle, and cost-guard jobs.

### 21.2. Never Reuse Production Resource Names

Tag all sandbox resources with `exerciseId` and distinct suffixes. Enforce deny policies confining destructive actions strictly to recovery accounts/namespaces.

### 21.3. Provisioning Must Be Timed Too

`terraform apply` and managed provisioning can take 10–40 minutes depending on services and quotas (illustrative range). Unless you maintain contracted warm standbys, include provisioning inside your RTO timeline.

### 21.4. Scoped Ephemeral Secrets

Never clone all production environment variables into sandboxes. Assign dedicated workload identities permitted only to decrypt intended backups, swapping external API keys for sandbox tokens or mock endpoints.

### 21.5. Cleanup Can Fail

IaC teardown must verify zero leftover snapshots, disks, public IPs, IAM grants, KMS policies, exports, or log files. When cleanup stalls, assign explicit owners and expiry alerts; a drill holding live customer PII is not closed.

## 22. Side Effects: Dangerous Bugs When Booting Apps on Restored Backups

Booting application servers and background consumers on restored DBs wakes up queued work—a worker might spot thousands of "orders pending notification" and email real customers unless isolated.

### 22.1. Sources of Unintended Side Effects

- Payment captures, refunds, and payouts.
- Emails/SMS/push notifications.
- External webhook callbacks.
- Shipping label generation.
- Publishing to production Kafka/streams.
- Writing to production search indexes.
- Billing/analytics exports.
- Notification retry loops.
- Cron/scheduled jobs.
- Insert/update triggers.
- Auto-starting CDC connectors post-restore.

### 22.2. Defense-in-Depth Isolation

- Strict network egress deny/allowlists.
- Dummy endpoints, test tenants, and fake provider credentials.
- Disabled outbox publishers and schedulers.
- Isolated messaging brokers/topics.
- Feature/integration flags **are insufficient alone** if any code path makes direct calls; enforce network policies too.
- Deny production credentials on sink writers by default.
- Seed synthetic records to test side-effect mocks inside the sandbox.
- Automated negative tests verifying real payment gateways are unreachable.

### 22.3. Never Trust `DR_MODE=true` Alone

One unguarded code path ignoring that flag can still fire real webhooks. Enforce side-effect containment at network, IAM, and credential boundaries—not app config alone.

### 22.4. Real Audit Trails vs. Drill Logs

Recovery tools must audit actions cleanly without polluting production audit ledgers as real customer actions during simulated drills. Route security telemetry via approved channels and isolate sandbox business events.

## 23. Identities, Permissions, and KMS in Drills

Isolated sandboxes still need enough permissions to restore—bounded explicitly in scope and lifetime.

| Role | Needed Permissions | Should Not Have by Default |
|---|---|---|
| Drill controller | Trigger approved jobs, write evidence | Production DB root/delete |
| Backup reader | Read approved manifests/objects | Alter/delete production backups |
| Restore worker | Provision target & restore to sandbox | Restore/overwrite production |
| KMS grant | Decrypt scoped backup key per policy | `kms:*` across all keys |
| Data verifier | Read sandbox/source manifests in scope | Update production |
| App test runner | Read/write synthetic sandbox records | Live email/payment credentials |
| Security auditor | Read drill/audit findings | Modify source data |
| Cleanup worker | Delete sandbox-tagged resources post-approval | Wildcard account deletion |

### 23.1. Never Grant "Temporary Admin" and Forget It

Temporary roles can leave behind persistent grants or credentials. Post-drill, audit both ephemeral sessions and persistent IAM/trust/vault/resource policies.

### 23.2. Restores Often Do Not Need Production DB Read Access

Managed snapshot APIs can restore directly from backup vaults via control-plane permissions without running `Scan` across production. Use official mechanisms rather than opening networks to live production DBs.

### 23.3. KMS Key Rotation and Historical Backups

Key rotation, disabling, or deletion can break decryption of older archives. Test restoring **representative older backups**, not solely fresh snapshots encrypted under today's key.

### 23.4. Operational Safety Budgets

Set hard caps on data transfer, cloud spend, duration, and stop triggers for restore drills—never leave unbounded automation running inside accounts holding sensitive data.

## 24. Post-Restore Verification: What Data Checks Matter?

Checks can start with DB health, yet must verify domain records.

### 24.1. Five Verification Layers

1. **Storage:** clusters/tables exist; nodes/replicas/indexes healthy.
2. **Schema:** collections/columns/mappings/TTL/indexes intact.
3. **Data:** stable IDs, counts, versions, checksums, and tombstones match at cutoff.
4. **Business:** uniqueness, inventory invariants, ledger balance, idempotency, tenant isolation.
5. **Application:** E2E reads/writes, authentication, errors/latency, and derived freshness.

### 24.2. Counts Alone Are Insufficient

100,000 orders before backup vs. 100,000 after restore still hides one missing order canceled out by one duplicate order. Reconcile ID/version manifests, canonical digests, or bucket checksums.

### 24.3. Data Layers at Different Timestamps

Source DB restored to 09:59 paired with a search index snapshot from 09:45 will disagree. Where cutover requires search readiness, replay CDC/rebuild search up to the source watermark rather than mislabeling stale views as source corruption.

### 24.4. Deletes and Privacy

Old backups may retain records deleted after backup time. Apply deletion/suppression ledgers before serving traffic per policy—checking storage, cache, search, and exports.

### 24.5. Prove Valid Application Paths

A `GET /health` check does not prove business readiness. Exercise an end-to-end flow covering reads, conditional writes, idempotency, and authorization on **synthetic records**, blocking live external side effects.
## 25. MongoDB: Drilling Replica Restores, Snapshots, and PITR

MongoDB uses varied deployment and backup options: self-managed `mongodump/mongorestore`, filesystem snapshots, replica-set procedures, and managed Atlas snapshots/PITR. **No single command fits every topology and version.**

### 25.1. Pick the Right Scope

- One corrupted document: restore to sandbox, extract valid copy, apply approved targeted correction without overwriting production.
- Dropped collection: pick recovery point before the drop and rebuild collection/indexes.
- Single replica node failure: rebuild secondary from healthy members rather than restoring full backups.
- Corrupted cluster or lost quorum: execute full backup/PITR recovery procedures.
- Sharded clusters: check shard data, config-server metadata, and cross-shard consistency.

### 25.2. Logical Backup Drill Flow

Illustrative workflow:

1. Select a verified backup along with version/schema metadata.
2. Assign a restore role scoped strictly to sandbox creation/writes.
3. Provision target replica set/sharded resources.
4. Restore archive into a **new database/cluster**.
5. Build/verify indexes and read/write concerns per contract.
6. Run integrity verification against the manifest.
7. Boot Java application pointed at sandbox.
8. Verify business workflows, synthetic CRUD, and zero side effects.
9. Measure every stage duration and total observed RTO.

`mongorestore` flags vary across versions and dump formats; never run `--drop` against production. Validate commands and permissions in sandbox first.

### 25.3. Replica Readiness Milestones

- Primary elected and serving properly.
- Secondary initial sync completes.
- Expected voting and data-bearing members healthy.
- Replication lag within budget.
- Required write concerns satisfiable.
- Indexes and metadata match.
- Clients discover the primary and execute reads/writes cleanly.

Restoring onto a single member and getting a `ping` reply does not prove replica-set fault tolerance.

### 25.4. PITR and Oplog Coverage

When combining snapshots + oplogs/PITR, verify the oplog window spans the target instant. A fresh snapshot missing an oplog gap cannot restore cleanly to the target second.

### 25.5. Sharded Clusters

Sharded recovery requires coordinated config-server metadata, shards, chunk placements, and transaction boundaries. Never grab ad-hoc per-shard copies at mismatched instants without a consistent protocol.

### 25.6. Data and Query Verification

- Stable `_id` and business keys.
- Compound/unique indexes.
- Schema validators.
- TTL indexes and expiration behavior.
- Transaction/outbox records.
- Roles/permissions and encryption config.
- Replica set / sharded router URIs.
- CDC Change Stream resume/rebuild plans.

### 25.7. Common RTO Bottlenecks

- Downloading/decompressing BSON archives.
- Import write throughput.
- Index builds.
- Replication initial sync.
- Disk IOPS limits.
- Reconfigs and elections.
- Application driver topology discovery.

Measure each stage rather than timing `mongorestore` alone.

## 26. Cassandra: Snapshots/SSTables, Commit Logs, and Repair

Cassandra relies on token-range partitioning, per-keyspace replication factors, and SSTable storage. Physical recovery semantics differ fundamentally from MongoDB.

### 26.1. Mechanisms to Distinguish

- SSTable snapshots.
- Incremental backups (where supported/configured).
- Commit-log archiving/PITR solutions if deployed.
- Rebuilding replicas from healthy nodes.
- Full-cluster disaster recovery.
- Restoring into an isolated sandbox cluster.

Never assume native Cassandra exposes an identical built-in PITR API to cloud managed stores; capabilities depend on deployment and configured backup/log tooling.

### 26.2. Rehearse Realistic Topologies

Provision sandboxes with:

- Matching keyspaces and replication strategies.
- Accurate DC/rack/zone labels.
- Matching schema versions, UDTs, indexes, and materialized views.
- Recoverable token/partition ownership mappings.
- Auth, TLS, and secrets configured.
- Disk headroom for SSTable loading and compaction.
- Client consistency levels matching production.

### 26.3. Why Restoring SSTables Alone Is Incomplete

SSTables on disk do not automatically wire into cluster ownership, schema metadata, or indexes. Use official version-appropriate `sstableloader`, snapshot restore, or streaming workflows—never drop raw files randomly onto nodes and declare recovery complete.

### 26.4. Watch Tombstones and Garbage Collection

If older snapshots hold rows deleted afterward, apply deletion histories/reconciliation; `gc_grace_seconds`, repair cadence, and tombstone rules govern resurrection risks.

### 26.5. Consistency Checks

- Keyspace and table schemas.
- CQL reads at production client consistency levels.
- Partition key and tenant isolation.
- Per-DC replication factors.
- Streaming, repair, and hinted handoff completion.
- Tombstone and TTL semantics.
- Token-bucket data manifests.
- Post-compaction read/write latency.

### 26.6. Measured Cassandra Stages

`Provision cluster → restore SSTables/stream → schema agreement → repair/replication → index/query readiness → validation → client cutover`.

A 500 GB load can look fast while repair/compaction drags on; measure until business queries pass.

### 26.7. Never Downgrade Consistency Just for Drills

If production uses `LOCAL_QUORUM`, testing a single-node sandbox at `ONE` does not validate production SLOs or safety. Classify simplified setups strictly as functional unit tests, not full DR drills.

## 27. DynamoDB and AWS Backup: Managed Restores Still Need RTO/RPO Tests

With DynamoDB, users do not manage disks or physical nodes; on-demand backups, PITR, AWS Backup, and S3 exports rely on control-plane APIs, IAM permissions, and quotas.

### 27.1. Restoring to a New Table

Drills generally restore backups/PITR into a **new table name inside a sandbox account/region** rather than overwriting live tables.

Check and re-apply as needed:

- Restore API calls and backup vault permissions.
- IAM trust/role policies.
- Scoped KMS key grants.
- Provisioned/on-demand capacity, quotas, and budgets.
- GSIs/LSIs and table settings.
- Streams, TTL, autoscaling, alarms, and app routing configs (often not carried automatically across restore mechanisms).
- Data reconciliation and SDK integration tests.

Never assume non-data settings (Streams, IAM grants, alarms, tags, capacity, PITR flags) clone automatically—verify against exact service/version docs.

### 27.2. PITR Latest Restorable Timestamp

Look beyond "latest backup timestamp." Inspect the PITR window and published earliest/latest restorable instants, restoring strictly at a **supported timestamp**.

### 27.3. Resulting RPO

Even when PITR extends close to incident time, selecting an older restore target enlarges data loss. Reports must capture both **latest service-available restorable instant** and **actual chosen restore point**.

### 27.4. Restore Duration and Readiness

Managed restores depend on table size, indexes, and backend queuing. Measure:

- Request, approvals, and provisioning.
- Restore job acceptance.
- Table transitioning to `ACTIVE`.
- Index read readiness.
- App access using the real scoped IAM role.
- Source manifest verification.
- Streams/CDC/read-model continuity.
- Traffic cutover.

`ACTIVE` does not replace business invariant verification.

### 27.5. Real IAM and KMS Permissions

Drilling with an admin user hides broken automation roles. Execute restores under the approved recovery identity, validating cross-account vault/KMS grants and audit logs.

### 27.6. Global Tables

When restoring or re-adding regional replicas, understand global conflict resolution and async replication; **Global Tables are not automatic multi-region PITR protection against accidental deletes**. Verify source authority, replication state, and conflicts per service contract.

### 27.7. Test Synthetic Key Correctness

Go beyond `DescribeTable=ACTIVE`: write synthetic items carrying tenant/operation IDs, run conditional updates, and query via the Java SDK with proper read consistency—strictly in the sandbox—while validating GSI eventual lag separately.

## 28. Redis: RDB/AOF and Asynchronous Recovery Constraints

Redis serves varied roles: caches, streams, sessions, counters, locks, or primary state. RDB snapshots and AOF logs trade durability, restart speed, and RPO differently.

### 28.1. Every Drill Must Declare What Redis Holds

If Redis holds purely reconstructible cache entries, cache RPO may tolerate 100% loss, with service RTO driven by cold-cache warm-up and source fallbacks.

If Redis holds Streams, sessions, counters, or commands, define persistence, fsync, and ACK contracts rather than dismissing it as "just cache."

### 28.2. RDB Snapshots

RDB captures a point-in-time fork; newer writes may be absent. Measure:

- Snapshot file presence and checksum integrity.
- Download and volume restore duration.
- Redis boot and RDB load duration.
- Memory headroom on target instance.
- Cluster slots and replica layout.
- Keyspace and TTL behavior.
- Cache backfill time if derived.

### 28.3. AOF

AOF logs mutations per configured `fsync` policies and may require rewrite/replay on startup. Never equate "AOF enabled" with `RPO=0` across all crashes/failovers; verify actual persistence flags and write ACK semantics.

### 28.4. TTL and Expiration on Restore

A key with a 10-minute TTL at backup time is legitimately expired when restored two days later; missing keys can match policy. Validate against expiry timestamps and clocks, not raw key counts alone.

### 28.5. Redis Cluster

Restores into Redis Cluster must reconstruct slot ownership across all 16,384 slots, replica roles, hash tags, client `MOVED/ASK` routing, ACLs, and per-shard state. Loading one dump file into a single instance does not rebuild a distributed cluster topology.

### 28.6. Never Blindly Replay Expired Locks/Leases

Expired distributed locks or leases must not resurrect as active merely because a snapshot captured them. Target-side fencing tokens and version checks prevent stale-worker corruption—verify this explicitly in drills.

### 28.7. Measure Cache Warm-Up

Track milestones separately:

```text
Time Redis server is ready
Time cache is warmed to target hit ratio
Time application p99 returns to SLO
```

If RTO includes normal read-API p99 latency, Redis responding to `PING` is only the start.

## 29. Elasticsearch/OpenSearch: Index Recovery vs. Source Recovery

Search indexes are usually derived data; authoritative truth lives in the primary DB, CDC log, or event store.

### 29.1. Two Recovery Paths

- **Restore index snapshot:** fast when available, yet potentially stale behind the source.
- **Rebuild from source/CDC:** produces a clean updated projection, requiring ingest, index building, alias cutover, and parity checks.

Choose based on RTO, backlog size, snapshot age, mapping/schema changes, and correctness rules.

### 29.2. Post-Restore Checks

- Primary and replica shards assigned.
- Index mappings, settings, and analyzers.
- Index aliases.
- `sourceVersion`/revisions.
- Document counts and stable IDs matching watermark.
- Search relevance and ACL filtering.
- Refresh latency/lag.
- Delete and tombstone propagation.
- Query p95/p99 latency and segment-merge disk/CPU load.

### 29.3. Cluster Green Is Never Enough

Green shows shards are allocated; it does not prove every source event landed or deleted records disappeared. Reconcile directly against source watermarks.

### 29.4. Guard Against Side Effects During Rebuilds

Any sandbox projector or reindex job must write strictly to sandbox indexes, never production aliases. Enforce network policies and credentials blocking production endpoints.

### 29.5. Search Feature RTO

Where slow source fallback queries exist, define separate partial-RTO and full-RTO milestones, clearly documenting when full search capability meets latency SLOs.

## 30. Kafka/CDC/Outbox: State Recovery Must Reconnect Event Streams

A Java service writes orders to NoSQL and streams updates to read models. Post-restore, database state and consumer offsets can diverge in time.

```mermaid
flowchart LR
  O["NoSQL source at W"] --> C["CDC/outbox"]
  C --> K["Kafka/stream"]
  K --> J["Java projector"]
  J --> S["Search/read model at W2"]
```

### 30.1. Two Recovery Layers

- **Source recovery:** authoritative DB serves reads/writes properly.
- **Derived pipeline recovery:** consumers resume at exact positions, catch up, and projections reach the target watermark.

Depending on business rules, full service RTO may wait for the derived pipeline or activate a degraded fallback.

### 30.2. Offsets Are Not Global Timestamps

Kafka offsets track individual partitions; CDC resume tokens follow source-specific formats. Never treat one offset number as proof every partition caught up.

### 30.3. Snapshot + Stream Handoff

A read-model drill flow:

1. Capture source snapshot at watermark `W`.
2. Load target from snapshot.
3. Resume CDC/event stream from a checkpoint aligned with `W`.
4. Apply events idempotently.
5. Catch up to watermark `W2`.
6. Compare source vs. target at `W2`.
7. Open read API once correctness and freshness gates pass.

Mismatched snapshot and stream cuts cause gaps or duplicates; duplicates stay safe only with idempotent sinks.

### 30.4. Never Start Production Consumer Groups in Sandboxes

Running a sandbox consumer sharing production's consumer group ID or connector name causes partition rebalances and steals/corrupts real offsets. Use **isolated brokers, topics, consumer groups, and connectors**.

### 30.5. Replaying Must Never Trigger Real Payments or Emails

Replaying `PaymentCaptured` events to rebuild reporting ledgers must **never** call live payment gateways again. Isolate pure projection code from side-effect dispatchers using fake providers and egress blocks.

### 30.6. Track Backlog Granularly

A consumer taking 10 ms per message with a 30-minute backlog still serves stale reads. Measure:

- Source commit to publish lag.
- Broker queue depth/lag.
- Consumer start to apply latency.
- Target query-visible freshness.
- Oldest pending event age.
- Gap and deduplication counts.
- Per-partition watermarks.

### 30.7. When Log Retention Expires

If a connector's checkpoint falls outside retained history, report a recovery gap and run a proper snapshot+CDC rebuild—never skip ahead to `latest` and claim completeness.

## 31. Are Shell Scripts Safe for Timing Restores?

Automation helps coordinate drills and gather timings, yet raw scripts wielding `drop`, `restore`, `delete`, or IAM edits pose severe risk without guardrails.

### 31.1. Preflight Checks in Wrappers

Pseudocode:

```text
assert environment == approved_sandbox
assert current_identity == restore_role
assert target matches allowlisted_name
assert target_account != production_account
assert source_backup_id in approved_manifest
assert production_broker/payment/network inaccessible
assert required_kms_grant_valid
assert approval_ticket_exists

mark("restore_start")
run_version_specific_restore_job()
wait_until_job_succeeded_or_deadline()
mark("db_data_ready")

run_data_verification()
assert verification_passed()
mark("data_verified")

run_isolated_app_and_end_to_end_checks()
assert service_ready_and_no_real_side_effect()
mark("service_ready")
```

### 31.2. Never Let Scripts Bypass Denied Guards

On KMS `AccessDenied` or mismatched target names, scripts must **fail closed** and record evidence rather than escalating to admin credentials. A drill uncovering broken permissions exposes a real change-request fix.

### 31.3. Idempotent Orchestration

If the controller crashes mid-restore, re-running must not spin up 10 duplicate clusters or drop an active target. Persist exercise IDs, resource tags, restore job IDs, and stage state in a durable workflow store.

### 31.4. Timeouts and Cancellation

Restore stages exceeding deadlines can be paused or canceled via safe service APIs; if cancellation is unsupported, monitor resource bounds carefully and avoid forcefully killing engines mid-metadata-write where corruption can occur.

## 32. Java: A Computable Recovery Assessment Model

Use explicit Java records to compute and report RTO/RPO verdicts cleanly:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record RecoveryAssessment(
    String exerciseId,
    Instant incidentStart,
    Instant serviceRestoredAt,
    Instant latestRecoverableCommit,
    Duration rtoObjective,
    Duration rpoObjective,
    boolean dataInvariantsPassed,
    boolean securityChecksPassed
) {
    public RecoveryAssessment {
        Objects.requireNonNull(exerciseId);
        Objects.requireNonNull(incidentStart);
        Objects.requireNonNull(serviceRestoredAt);
        Objects.requireNonNull(latestRecoverableCommit);
        Objects.requireNonNull(rtoObjective);
        Objects.requireNonNull(rpoObjective);
    }

    public Duration observedRto() {
        return Duration.between(
            incidentStart, serviceRestoredAt);
    }

    public Duration observedRpo() {
        return Duration.between(
            latestRecoverableCommit, incidentStart);
    }

    public boolean meetsObjectives() {
        Duration rto = observedRto();
        Duration rpo = observedRpo();

        return !rto.isNegative() &&
            !rpo.isNegative() &&
            rto.compareTo(rtoObjective) <= 0 &&
            rpo.compareTo(rpoObjective) <= 0 &&
            dataInvariantsPassed &&
            securityChecksPassed;
    }
}
```

### 32.1. Model Limitations

- Models a **single verifiable recoverable instant**, not multi-partition vector RPO or stream gaps.
- `Duration.between(Instant,Instant)` assumes synchronized wall clocks with uniform semantics; single-process elapsed timings should prefer monotonic clocks.
- `latestRecoverableCommit` must come from **verified backup/log/operation ledgers**, never guessed via `Instant.now()`.
- `dataInvariantsPassed` and `securityChecksPassed` require actual verified test evidence.
- When RPO cannot be verified, **never construct dummy passing timestamps**; report `UNVERIFIABLE`.
- Passing a sandbox drill does not automatically guarantee live production DR passes.

### 32.2. Multi-Dimensional Pass/Fail Reporting

Report every dimension explicitly:

```json
{
  "exerciseId": "dr-orders-2026-11",
  "rtoTargetSeconds": 3600,
  "rtoObservedSeconds": 6300,
  "rtoPass": false,
  "rpoTargetSeconds": 300,
  "rpoObservedSeconds": 120,
  "rpoPass": true,
  "dataIntegrityPass": true,
  "securityIsolationPass": true,
  "overall": "FAILED_RTO",
  "measurementScope": "sandbox full service, simulated incident"
}
```

Never mark an exceeded RTO as passed because RPO looked good, nor claim full success when time passed but data checks failed.

## 33. Verifying Data Integrity Post-Restore

### 33.1. Freeze Comparison Scope

Align on the exact snapshot/cutoff. If production continues accepting writes while the sandbox holds past state, raw count differences are not automatically data loss.

### 33.2. Manifests Keyed by Stable Business IDs

For example:

```text
(tenantId, orderId, revision, deletedFlag, amountMinor, currency)
```

Store manifests and digests securely. Compare per-bucket counts and canonical SHA-256 digests against expected snapshot/ledger baselines.

### 33.3. Never Hash Raw Arbitrary JSON

Field ordering, numeric formatting, timestamps, and Unicode representation vary without semantic difference. Canonicalize first using versioned length-prefixed serialization before hashing.

### 33.4. Business Invariants

- Uniqueness per tenant and business key.
- Zero contradictory order states.
- Zero negative inventory where forbidden.
- Balanced ledger debits/credits per domain rules.
- Accurate operation IDs in idempotency ledgers.
- Effective deletion/tombstone/privacy suppression.
- Non-regressing aggregate revisions.
- Query accuracy and zero cross-tenant leaks.

### 33.5. Never Halt Production Writes Just to Compare

Rely on consistent snapshots, change logs, vector watermarks, or backup-time manifests. Never scan mutating live production without a cutoff and complain about a million differences.

### 33.6. Drilling with Deleted Records

Where old backups hold formerly valid records erased later under privacy laws, separate historical business restore points from current visibility rules—running suppression/reconciliation before exposing APIs.

## 34. Indexes and Schemas: Often Why RTO Slips

Even with all documents restored, applications fail when missing:

- Secondary, compound, or unique indexes.
- Search mappings and analyzers.
- TTL settings.
- Schema validation rules.
- Materialized views.
- Partition and replication settings.
- Change stream / CDC connector configs.
- Queue/topic contracts.
- User/role grants.
- App configs and secrets.

### 34.1. Restoring Old Schemas vs. Deploying Newer Apps

Restoring an older backup before a migration restores the old schema while newer app images expect the new schema. Specify clearly in runbooks:

1. Restore source backup format.
2. Apply migrations/upgrades along supported paths.
3. Verify index and query behavior.
4. Deploy matching app versions.
5. Resume event streams and traffic.

Never blindly run **all latest migrations** against old backups without golden fixtures and cutoff validation.

### 34.2. Index Builds Can Dominate Timing

Track index creation, rebuilds, and validation separately—accounting for locks, write amplification, disk space, and sort buffers. If running concurrently with restores, confirm snapshot consistency and engine support rather than assuming every shortcut is safe.

### 34.3. Query-Driven Readiness

A populated table whose `ordersByCustomer` index is still building cannot serve order history. Validate with E2E queries, p99 checks, and real app credentials.

## 35. Testing Network Routing and Cutover in Isolation

Production cutovers involve DNS, load balancers, service discovery, driver URIs, secrets, allowlists, firewalls, and client reconnects.

### 35.1. Never Point Production Hostnames at Sandboxes

Use **isolated test DNS names or local overrides** during drills—never touch public production DNS. Simulate cutover inside synthetic test clients or isolated network namespaces.

### 35.2. Driver Topology Discovery

Java MongoDB/Cassandra/Redis drivers manage cluster discovery and connection pools rather than a single TCP socket. Test post-restore:

- Client auth with new credentials.
- TLS certs and hostname verification.
- Primary discovery, slot maps, and shard routing.
- Connection pool warm-up and timeouts.
- Automatic retry/idempotency behavior.
- Heartbeats and membership updates.
- Read preferences, indexes, and consistency settings.
- Clean connection refresh on cutover.

### 35.3. DNS TTL Does Not Capture Full Switchover Time

DNS caches, connection pools, long-lived HTTP/gRPC streams, and SDK endpoint caching keep clients pinned to stale endpoints. Measure request success post-cutover, not just DNS propagation.

### 35.4. Degraded Read-Only Mode

A system may restore read-only traffic first:

```text
Partial recovery (read-only): 40m
Full recovery (read/write):   65m
```

Report partial RTO honestly without labeling it full RTO if SLAs demand writes.

## 36. Handling Committed Transactions Missing After Restore

An order received `201 Created` at 09:58, yet the 09:55 restore point excludes it.

### 36.1. Never "Fake Success" by Creating Arbitrary New IDs

External payment captures, fulfillment tasks, or outbox messages may already exist. Generating new orders under fresh IDs duplicates business effects and corrupts reconciliation.

### 36.2. Reconcile by Operation ID

- Retrieve client receipts and business operation IDs.
- Check authoritative payment/settlement ledgers.
- Check archived event logs/outboxes.
- Confirm command ACK semantics.
- Execute idempotent replay or compensation.
- Document gaps and business impact.

### 36.3. Meeting RPO Still Can Drop Critical Operations

A 5-minute RPO represents contractual tolerance for lost progress—not permission to ignore lost financial orders silently. Define business priorities, customer notifications, compensations, and legal handling.

### 36.4. Practicing Reconciliation in Drills

Seed drills with ACKed synthetic receipts before simulated failure and check expected state afterward. Missing receipts must trigger failure findings and reconciliation steps—never alter expected fixtures to fake a pass.

## 37. A More General RTO/RPO Equation

For sequential stages:

\[
T_{\text{total}}
=T_{\text{detect}}+
T_{\text{triage}}+
T_{\text{provision}}+
T_{\text{restore}}+
T_{\text{replay}}+
T_{\text{validate}}+
T_{\text{cutover}}
\]

When stages overlap in parallel, this formula approximates only; true **wall-clock RTO** equals the critical path from `incident_start` to `service_ready`.

For RPO:

\[
RPO_{\text{effective}}
=\max\left(0,\ t_{\text{failure}}-t_{\text{last\ verified\ recoverable\ state}}\right)
\]

This models staleness of a single verified cut; multi-partition gaps or intentional pre-bug rollbacks paired with selective replay must be modeled per partition/operation rather than flattened into one timestamp.

### 37.1. Never Hide Tail Risk Behind Averages

Five drills finish in:

```text
32m, 40m, 45m, 47m, 112m
```

Mean is 55.2 minutes, yet one drill exceeded 100 minutes. Against a 60-minute target, a sub-60 mean does not pass all drills. Track per-scenario pass/fail, worst case, and full latency distributions.

### 37.2. One Fast Run Does Not Guarantee Capacity

"Restored 5 TB in 40 minutes once" proves only that single test environment. Real disasters bring regional congestion, KMS hiccups, on-call friction, cloud quotas, or metadata bugs. State assumptions, confidence bounds, and test varied failure modes.
## 38. How Often Should Drills Run?

No single cadence fits every system. Frequency depends on:

- Data criticality.
- RTO/RPO strictness.
- Rate of schema, topology, tool, and key changes.
- Compliance, industry rules, and data sensitivity.
- Reconstructibility from ledgers/streams.
- Growth in data size and traffic.
- Past incidents and failed drills.
- Cloud provider / regional dependencies.
- Age of latest verified restore evidence.

### 38.1. A Sample Multi-Tier Schedule

| Drill Tier | Illustrative Cadence | Scope |
|---|---|---|
| **Automated backup integrity** | Daily or every backup | Objects, checksums, manifests, alerts |
| **Small isolated restore smoke** | Weekly | Synthetic or small scoped prod backup per policy |
| **Component recovery drill** | Monthly | Single database, collection, or index restore |
| **Full-size isolated restore** | Quarterly or risk-based | Production-scale volume measuring full timeline |
| **Cross-region/full-stack DR** | Semi-annually or annually | IAM, KMS, networking, DNS, Java, CDC, chaos |
| **After-change drill** | Upon major changes | Engine major upgrades, KMS rotations, backup policy, topology |
| **Unannounced/tabletop exercise** | Per DR/security program | People, approvals, and on-call dependencies |

This schedule is an **example**, not a universal rule. Regulated financial cores need tighter cadences; low-impact demos need less.

### 38.2. Each Drill Tier Validates Something Distinct

- Integrity checks never replace restore tests.
- Small restores never validate full-scale throughput.
- Tabletops never verify KMS decryption or backup files.
- End-to-end DR does not cover surgical logical-delete recovery.
- Same-region restores do not prove cross-region failover.

### 38.3. Triggers Requiring Out-of-Cycle Drills

- Switching backup vendors, formats, or tools.
- Major database engine upgrades.
- Changing replication, shard keys, or cluster topology.
- KMS key rotations or cross-account trust edits.
- Modifying IAM restore roles.
- Changing region or data residency policy.
- Upgrading CDC connectors or offset formats.
- Data growth outstripping capacity assumptions.
- Real incidents exposing runbook gaps.
- Previous drill failures or unverifiable RPOs.

## 39. Maturity Model for Drill Programs

### Level 0 — Untested Assumptions

- Backups run, restore viability unknown.
- No business-approved RTO/RPO.
- No clear runbook owners.
- Unknown key, credential, and restore dependencies.

### Level 1 — Manual Restore Checks

- Basic runbooks exist.
- Ad-hoc restores into test environments.
- Timings recorded manually in notes.
- Lacks production volume or thorough correctness validation.

### Level 2 — Partially Automated

- IaC builds sandboxes reproducibly.
- Backup manifests and checksums managed systematically.
- Stage markers, metrics, and reports captured.
- Verifies stable IDs, indexes, and synthetic API flows.
- Scheduled cadence exists.

### Level 3 — Full-Stack Evidence

- Restores run at production-like scale.
- Integrates NoSQL, Java apps, CDC, IAM/KMS, DNS/mocks.
- Tracks observed RTO/RPO with strict pass/fail gates.
- Verifies deletions/PII, idempotency, and tenant boundaries.
- Exercises degraded modes, region outages, and log gaps.

### Level 4 — Continuous Resilience Program

- Recovery budgets aligned to BIA.
- Automated, guardrailed isolated drill orchestration.
- Mandatory DR checks after major architectural shifts.
- SLO/incident postmortems continuously refine runbooks.
- Independent audits/reviews where warranted.
- Evidence dashboards, risk trends, and tracked corrective owners.

### 39.1. Do Not Game Maturity Scores by Shrinking Scope

Testing a 100 MB dump and claiming "full-stack maturity" misrepresents readiness. Bind every assessment explicitly to dataset scale, sandbox topology, scope, and caveats.

## 40. Failure Modes to Deliberately Inject into Drills

Happy-path drills run fast yet fail to validate resilience under stress.

### 40.1. Critical Fault-Injection Scenarios

| Sandbox Fault Injected | Expected Detection / Response |
|---|---|
| Corrupted backup object | Integrity check rejects and pivots to fallback |
| Missing incremental log segment | Detects gap, flags RPO uncertainty |
| Denied KMS key access | Fails closed, invokes proper grant workflow |
| Restore role missing permissions | Fails closed, fixes IAM via change request—no root |
| Very old snapshot version | Exercises schema upgrade/migration path |
| Throttled target disk/IOPS | Measures recovery slowdown and capacity limits |
| Throttled network transfer | Exercises retries, backoff, time budget |
| Worker crash mid-restore | Clean resume via idempotent job identity |
| Index build failure | Blocks marking `service_ready` |
| Expired CDC resume token | Falls back to gapless snapshot+CDC rebuild |
| Event redelivery | Zero duplicate business effects |
| Privacy-erased record reappears | Caught by suppression gate |
| Broken tenant isolation | Fails acceptance and escalates security |
| Expired Redis key TTLs | Separated cleanly from data loss |
| MongoDB secondary syncing slow | Blocks write-concern readiness |
| Cassandra lacking repair/tombstones | Blocks data-safety acceptance |
| Search green yet missing docs | Caught by source-target manifest diff |
| Fake payment endpoint unconfigured | Egress deny blocks live side effect |
| DNS updated without driver reconnect | Fails app readiness check |
| Slow on-call human approval | Exposes human bottleneck in timeline |

### 40.2. Keep Injected Faults Strictly Isolated

Never corrupt real backups, drop production tables, or disable live security controls to drill. Create test targets governed by sandbox policies.

### 40.3. Halt Early When Safety Gates Break

If a sandbox ever attempts outbound calls to a live payment endpoint, **abort immediately**, sever networking, and preserve incident evidence—do not keep running just to log an RTO number.

## 41. An Auditable Drill Report

Record evidence and ownership after every drill—never just "restore OK."

### 41.1. Sample Report YAML

```yaml
exerciseId: dr-orders-2026-11
scenario: accidental-delete-collection
executedAtUtc: "2026-11-14T10:00:00Z"
environment: isolated-sandbox
scope:
  source: orders-nosql
  dataSizeBytes: 1800000000000
  engineVersion: "record-actual-version"
  recoveryPattern: "snapshot-plus-pitr"
objectives:
  rtoSeconds: 3600
  rpoSeconds: 300
observed:
  incidentStart: "2026-11-14T10:00:00Z"
  decisionAt: "2026-11-14T10:20:00Z"
  restoreStartedAt: "2026-11-14T10:35:00Z"
  storageReadyAt: "2026-11-14T11:15:00Z"
  dataVerifiedAt: "2026-11-14T11:30:00Z"
  appReadyAt: "2026-11-14T11:45:00Z"
  rtoSeconds: 6300
  latestRecoverableCommit: "2026-11-14T09:58:00Z"
  observedRpoSeconds: 120
verification:
  backupChainComplete: true
  criticalOperationsComplete: true
  sourceTargetChecksumPass: true
  tombstoneSuppressionPass: true
  tenantIsolationPass: true
  noExternalSideEffects: true
outcome: FAILED_RTO
blockers:
  - "restore provisioning and approvals exceeded time budget"
actions:
  - owner: database-sre
    task: "reduce DR role approval latency via pre-approved JIT workflow"
    due: "follow-up-date"
evidence:
  backupManifest: "artifact-reference"
  restoreJob: "job-reference"
  dataCheckReport: "report-reference"
  trafficHealth: "dashboard-reference"
  auditTrail: "audit-reference"
cleanup:
  sandboxResourcesDeleted: "verified-or-pending"
  temporaryCredentialsRevoked: "verified-or-pending"
```

All IDs, timestamps, and sizes above are **illustrative**, not measurements from a live system.

### 41.2. Defining Overall Pass

Use explicit boolean criteria:

```text
PASS =
  (measured RTO <= RTO target)
  AND (verified RPO <= RPO target)
  AND (critical data invariants pass)
  AND (security/isolation checks pass)
  AND (business-serving acceptance pass)
  AND (required evidence exists)
```

If any component is `UNVERIFIABLE`, never declare `PASS`. Deliberately scoped subset drills can use `PARTIAL_SCOPE_PASS` naming exact boundaries, never full DR signoff.

### 41.3. Separate Measurements, Decisions, Causes, and Actions

Measurement: 105 minutes. Verdict: `FAILED_RTO` against a 60-minute target. Cause: 35m provisioning + 40m restore. Action: pre-approve JIT roles / optimize restore. Never blur these into "the drill went fairly well."

### 41.4. Keep Unnecessary Plaintext Out of Reports

Manifests, hashes, job IDs, and redacted logs suffice—never attach gigabytes of customer PII to tickets just to prove checksums.

## 42. A Dashboard for the DR Program

Track across exercises and daily readiness:

- Age of last verified backup.
- Age of latest restorable point.
- Backup job pass/fail rates.
- Restore drill pass rates by component/scenario.
- Observed vs. target RTO per drill.
- Observed RPO and `UNVERIFIABLE` rate.
- Median/p95 restore duration by dataset size tier.
- Bottleneck durations across provisioning, indexing, verification, and cutover.
- Percentage of business invariant checks passing.
- Share of drills executed full-stack and full-scale per cycle.
- Days since last cross-region drill.
- KMS/IAM permission failures during restore.
- Source/target manifest mismatches.
- Overdue sandbox cleanups.
- Open remediation actions with owners and due dates.
- Estimated recovery cost and egress.
- RTO/RPO coverage across critical services.

### 42.1. Never Label Metrics by Order or Customer ID

`orderId` and `email` create high-cardinality PII leaks. Keep Prometheus labels bounded—service, scenario, region, engine, stage, outcome, size tier—storing detailed IDs inside access-controlled evidence stores.

### 42.2. Meaningful Alerts

- Repeated backup job failures.
- Latest restorable point exceeding RPO budget.
- Overdue scheduled restore drills.
- Unexpected revocation of restore IAM/KMS permissions.
- Loss of immutable vault retention.
- DR runbook un-updated after major upgrades.
- Failed drill with overdue remediation actions.

### 42.3. Automation Never Replaces Ownership

An automated report saying "drill PASS" still requires accountable owners reviewing scope, evidence, RTO/RPO criteria, and findings—preventing dashboards from devolving into compliance theater.

## 43. Cost and Meaningful RTO Optimization

When a drill breaches RTO, weigh fixes against cost and risk:

| Bottleneck | Improvement Path | Tradeoff |
|---|---|---|
| Slow DR cluster provisioning | IaC, reserved quotas, warm standby | Idle standby cost |
| Slow backup transfer | Locality, higher throughput, parallel streams | Network/egress spend |
| Slow decrypt/decompress | CPU sizing, fast codecs, pipelining | Compute cost, format compat |
| Slow restore ingest | Higher target IOPS, bounded parallelism | Throttling, disk pressure |
| Slow index rebuild | Prebuilt indexes/snapshots, staged builds | Storage, complexity |
| Slow replica sync | Seed snapshots, tuning, capacity | Correctness, shared failure domains |
| Slow human approval | Pre-approved roles / JIT workflows | Governance/access risk |
| Slow CDC catch-up | Bounded parallel consumers, replay tuning | Source load, ordering complexity |
| Slow app startup | Warm configs, startup optimization | Config/cost overhead |
| Slow DNS/client cutover | Better service discovery & reconnect testing | Rollback complexity |
| Slow verification | Incremental manifests, bucket hashing | Compute vs. completeness |

### 43.1. Never Drop Verification to Hit RTO

Cutting a 15-minute data/ACL check makes RTO look faster while risking cross-tenant leaks or corrupt orders. Speed up checks via parallel bucket manifests and automated harnesses—never delete the gate.

### 43.2. Frequent Backups Do Not Fix Slow Restores

Taking snapshots every 10 minutes improves potential RPO without shrinking the time needed to restore 20 TB. RPO and RTO demand distinct investments.

### 43.3. Warm Standby Speeds Up RTO With Caveats

Warm standbys lower RTO at the cost of ongoing idle infrastructure, replication correctness monitoring, and risk of replicating corrupted writes. Maintain independent immutable backups/PITR and test failback too.

### 43.4. Automated Failover Never Replaces Sandbox Restore Drills

Failover handles infrastructure crashes, not replicated logical corruption or mass deletion. DR programs must drill both failover and clean historical restores.

## 44. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Remedy |
|---|---|---|
| "Backup success = DR ready" | Restore/readability never verified | Isolated restore + verification |
| Timing only `mongorestore` | Ignores detection, approvals, indexes, cutover | Full end-to-end service RTO |
| Resetting clocks on retries | Hides failed-attempt duration | Measure from incident onset |
| Using backup timestamp as RPO | Differs from PITR/consistent cutoffs | Verified latest recoverable commit |
| Using newest surviving row time | Misses internal sequence gaps | Ledger/continuity verification |
| Assuming `RPO=0` from `RF=3` | Async lag/ACK nuances still drop writes | Contract-backed commit checks |
| Testing 1 GB and promising 20 TB parity | Non-linear scaling bottlenecks | Full-scale representative drills |
| Restoring into same-named prod DB | Destructive overwrites / tenant leaks | Isolated sandbox + explicit deny policies |
| Running drills with prod admin creds | Masks real IAM/KMS failures | Scoped restore workload identities |
| Leaving outbound internet open | Sends live emails/payments/webhooks | Strict egress blocks + mock endpoints |
| Relying solely on `DR_MODE=true` | Code paths may bypass flags | Network and IAM enforcement |
| Starting prod Kafka consumer group | Rebalances/corrupts real offsets | Isolated broker, topic, and group |
| Comparing counts at live different times | False-positive diffs | Matched-cutoff manifests |
| Checking total counts only | Dropped + duplicate records cancel out | Stable IDs, versions, checksums |
| Ignoring tombstones post-restore | Resurrects deleted records | Deletion/suppression ledgers |
| Stopping clock when DB turns `ACTIVE` | Indexes/apps still unready | End-to-end acceptance gates |
| Never testing DNS/driver reconnects | Clients stay pinned to old hosts | Controlled cutover smoke tests |
| Never testing historical KMS keys | Old archives become undecryptable | Historical-key restore drills |
| Omitting human approval timings | Unrealistically rosy RTO | Include triage and JIT approvals |
| Marking skipped tests as `PASS` | False confidence | Honest `BLOCKED`/`PARTIAL_SCOPE`/`FAIL` |
| Dumping raw PII into logs | Privacy exposure | Redacted manifests + RBAC |
| Skipping sandbox teardown | Data leakage and wasted spend | Mandatory cleanup audits |
| One passing drill forever | Architectures drift quickly | Periodic and after-change drills |
| Using mean RTO to hide outliers | Real disasters hit tail latency | Per-scenario tails and caps |
| Ignoring replay side effects | Duplicate charges/emails | Isolated mocks + egress controls |
| Restoring old backup past erasure | Resurrects deleted user PII | Privacy suppression gates |
| Using root to bypass IAM blocks | Prod runbooks stay broken | Least-privilege fixes + retest |
| Calling "cluster healthy" done | Indexes/CDC/invariants still broken | Multi-layer verification |

## 45. Classic Scenario: Restore Finishes, Yet RTO Fails

Scenario:

```text
RTO target = 90m
RPO target = 5m

00m  Incident start
08m  Detected
15m  On-call accepts
30m  Approval completed
55m  New cluster provisioned
95m  Restore job completed
108m Index rebuild completed
123m Data validation passed
133m App read/write workflow passed
138m Test routing cutover passed
```

Results:

- Observed RTO = 138 minutes → **FAIL**.
- Verified recoverable point sits 4 minutes before incident → 4-minute RPO → **PASS** assuming zero log gaps.
- Data invariants and permissions pass.
- Overall full-stack drill: **FAILED due to RTO**.

### 45.1. Critical-Path Breakdown

- Detection + approval: 30m.
- Provisioning: 25m.
- Restore: 40m.
- Indexes + validation: 28m.
- App + cutover: 15m.

Targeted improvements span automated detection, pre-approved JIT roles, warm standbys, and faster index pipelines—never assuming tuning the restore CLI alone solves everything.

### 45.2. Post-Drill Actions

- Owner A benchmarks permission latency and trims to budget.
- Owner B tests pre-provisioned network/cluster quotas.
- Owner C cuts index rebuild time using prebuilt snapshots/pipelines.
- Owner D schedules a retest after fixes land.
- All actions carry explicit due dates and pass gates.

### 45.3. Never Shift Start Times to Pass

Moving `t0` from incident start to restore start shrinks numbers from "138 minutes to 108 minutes" solely by changing definitions, not recovery speed. Preserve both metrics while enforcing the agreed RTO contract.

## 46. Classic Scenario: RTO Passes, Yet RPO Fails

Suppose:

```text
Incident start:                  10:00
Last complete recovery point:   09:45
Service ready:                  10:40

RTO target: 60m
RPO target:  5m
```

Results:

- RTO = 40 minutes → **PASS**.
- RPO = 15 minutes → **FAIL**.
- Overall drill **FAILS** when both objectives are mandatory.

### 46.1. Why Might RPO Fail?

- Infrequent snapshots.
- WAL/oplog archiving lag.
- Missing PITR log segments.
- Cross-region replica lag.
- KMS/key error blocking the newest log segments.
- Operator error picking an older restore timestamp.
- Absence of a verified commit ledger.

### 46.2. Never Chase Lower RPO Using Unverified Un-ACKed State

Stale or diverging replicas can hold uncommitted operations. Recovery must adhere to engine transaction semantics and authoritative logs rather than blindly mixing snapshots.

### 46.3. When Unverifiable

If you only observe `backup created 09:45` without verifying commit continuity, report `RPO_UNVERIFIABLE` or evidenced bounds rather than asserting exact `RPO=15m`.

## 47. When a Drill Leaks Data or Triggers Real Side Effects

Suppose a restored sandbox boots its scheduler and emails real order confirmations to customers.

### 47.1. Halt and Classify Properly

This is an **isolation/safety gate failure**, not a minor timing glitch. Immediately sever routes/credentials, preserve evidence, and handle per security/incident procedures.

### 47.2. Common Root Causes

- Production provider credentials leaked into sandbox config.
- Unblocked outbound network egress.
- Enabled cron/schedulers.
- Code paths bypassing `DR_MODE`.
- Wrong Kafka topic/consumer group reused.
- Webhook retries firing from stale restored queues.

### 47.3. Hardening Recovery Procedures

- Separate sandbox credentials everywhere.
- Fake providers asserting zero outbound production calls.
- Default-deny network egress rules.
- Pinned sandbox namespaces and topics.
- Recovery app boots with background publishers halted until explicitly cleared.
- Dedicated no-side-effect replay modes.
- Audit review of all sandbox outbound attempts.

### 47.4. Never Mark PASS Based on Speed

Even a 20-minute database restore fails safety completely if it emails or charges real customers or leaks cross-tenant records. Speed never trades off against privacy or business integrity.
## 48. Practice Exercises

### Exercise 1 — RTO Is Not Restore Duration

Incident starts 10:00, detected 10:10, restore begins 10:35, data ready 11:15, API ready 11:50.

**Task:** calculate observed RTO from incident start versus restore job duration, and explain why they differ.

### Exercise 2 — RPO with Snapshots and PITR

Snapshot at 01:00, unbroken log chain through 09:57, incident strikes at 10:00.

**Task:** estimate observed RPO if restored to 09:57 and state conditions proving zero log gaps.

### Exercise 3 — Evaluating RTO Targets

RTO target=60 minutes; storage finishes in 45 minutes while auth, indexes, and app queries only pass at minute 80.

**Task:** issue PASS/FAIL and identify the valid `service_ready` instant.

### Exercise 4 — Multi-Partition RPO

Kafka has three partitions; recovered checkpoints reach `(100, 200, 300)` while source stood at `(110, 200, 305)`.

**Task:** explain why one global offset cannot prove completeness, and design per-partition comparisons plus idempotency.

### Exercise 5 — Backup Timestamps

A snapshot file shows `endTime=09:59`, while its true consistent cut sits at 09:55.

**Task:** identify which timestamp measures RPO and which metadata must be retained.

### Exercise 6 — PITR Before a Bug

A buggy job deletes records at 10:05; you restore to 10:04. Between 10:04 and 10:06, 10 valid transactions committed.

**Task:** design selective replay and report residual loss without duplicating payment effects.

### Exercise 7 — Clock Skew

One worker runs on host A while markers on host B lag by 90 seconds of clock skew.

**Task:** contrast `System.nanoTime()` with UTC wall clocks, document clock uncertainty, and enforce reliable marker ordering.

### Exercise 8 — Critical Path

Approval 10m; provisioning 20m in parallel with key access 5m; restore 40m; validation 15m; cutover 5m.

**Task:** draw the DAG, compute total elapsed time assuming zero extra delays, and identify which stage to optimize first.

### Exercise 9 — IaC Sandboxes

Production NoSQL sits in account A while the backup vault resides in account B.

**Task:** design sandbox account C for restores—covering IAM, VPC, KMS, egress rules, and resource naming preventing production overwrites.

### Exercise 10 — Side Effects

A sandbox worker boots against a restored backup holding thousands of `PENDING_EMAIL` orders.

**Task:** design mock services and network deny rules preventing real emails even if app flags fail.

### Exercise 11 — Scoped Restore Roles

A backup KMS key grants `Decrypt` only to one admin user, blocking the restore worker.

**Task:** document the permission dependency and design a JIT role/grant workflow without resorting to root fallback.

### Exercise 12 — Corrupted Backup Chains

Base snapshot is intact, yet one incremental log segment is missing.

**Task:** detect the break pre-cutover, determine the latest recoverable point, and outline fallbacks.

### Exercise 13 — Historical Schemas

A three-year-old backup stores JSON v1 while today's Java app requires DTO v3.

**Task:** design decoders/upcasters or migration steps preserving business semantics and event IDs.

### Exercise 14 — MongoDB

A restored MongoDB replica set answers `ping` on a new host, yet lacks a primary election and active indexes.

**Task:** specify readiness checks and full RTO milestones extending beyond an open DB port.

### Exercise 15 — Cassandra

A single-node Cassandra sandbox restores a snapshot from a production `RF=3 LOCAL_QUORUM` cluster.

**Task:** clarify what this test validates versus what it fails to prove regarding quorum, replicas, and fault tolerance.

### Exercise 16 — DynamoDB

PITR restores into a new sandbox table `OrdersDRTest`.

**Task:** list data, indexes, IAM/KMS, Streams, alarms, capacity, and app integration settings requiring verification.

### Exercise 17 — Redis RDB/AOF

Redis takes hourly snapshots while serving as an authoritative session/state store.

**Task:** analyze RPO exposure, AOF policies, and whether session loss is acceptable.

### Exercise 18 — Redis TTL

Key `session:T1` carried a 5-minute TTL at snapshot time; the drill executes one day later.

**Task:** explain why absence of the key post-restore can match expected behavior, and verify against expiry semantics.

### Exercise 19 — Search Indexes

Restoring an OpenSearch snapshot finishes green, yet lags 20 minutes of events behind source.

**Task:** design source/target version reconciliation, CDC catch-up, and partial vs. full recovery milestones.

### Exercise 20 — CDC Gaps

A Kafka connector resumes from `latest` post-restore, skipping an hour of events.

**Task:** explain why `lag=0` proves nothing, how to prove zero gaps, and when to run a fresh snapshot+CDC rebuild.

### Exercise 21 — Data Counts

Order counts before and after restore both equal 100,000, yet order A vanished and B duplicated.

**Task:** design stable-ID manifests, canonical checksums, and source revision checks.

### Exercise 22 — Privacy Erasure

An older backup still contains a user profile erased from production under privacy rules.

**Task:** design suppression ledgers and read authorization gates preventing the profile from returning to APIs.

### Exercise 23 — Operation Ledgers

Five synthetic commands were ACKed pre-failure; post-restore command #4 is absent while #5 is present.

**Task:** explain why observing #5 fails to prove RPO/completeness, and classify business impact.

### Exercise 24 — Compression vs. Ingest Metrics

A restore dashboard shows 100 MB/s—reflecting compressed archive transfer while uncompressed ingest volume is 4x larger.

**Task:** report both throughput metrics with unambiguous units and stage boundaries.

### Exercise 25 — Full-Scale Sizing

A 1 GB drill finishes in 1 minute; production holds 8 TB.

**Task:** explain why linearly assuming 8,000 minutes—or relying on one small run as a guarantee—is flawed, and identify what real-scale metrics to measure.

### Exercise 26 — KMS Key Failure

Mid-drill, a historical backup's decryption key is disabled.

**Task:** pick a controlled recovery/approval path avoiding permanent broad grants, and update key lifecycle/retention rules.

### Exercise 27 — Regional Disaster Scenarios

Region A suffers a total outage, yet previous drills always restored inside region A.

**Task:** add cross-region dependencies, residency rules, vault replication, quotas, DNS/routing, and IAM/KMS tests.

### Exercise 28 — Missing Runbook Permissions

Sandbox restore fails with `AccessDenied`, so the operator uses the admin console manually to finish.

**Task:** contrast observed RTO of the documented procedure against ad-hoc admin intervention, and update evidence and IAM policies.

### Exercise 29 — Side-Effect Isolation

A sandbox boots a consumer group matching production and can reach live payment APIs.

**Task:** define mandatory stop triggers and remediation, explaining why speed cannot override safety failure.

### Exercise 30 — Duration Distribution

Five drills measure `32, 40, 45, 47, 112` minutes against a 60-minute RTO target.

**Task:** compute the mean, count failing runs, and explain why low averages fail to guarantee compliance.

### Exercise 31 — Tiered Objectives

An architecture houses a payment ledger, authoritative orders, search index, Redis cache, and BI reports.

**Task:** assign distinct RTO/RPO tiers driven by business impact, authority, and rebuildability.

### Exercise 32 — Post-Upgrade Drills

During one quarter, the team upgrades MongoDB/Cassandra major versions, rotates KMS keys, and switches CDC connectors.

**Task:** prioritize after-change drill scheduling and list assumptions requiring re-verification.

### Exercise 33 — Human Bottlenecks in Runbooks

Automated database restore takes 30 minutes, yet manual approval and JIT IAM grants take 90 minutes.

**Task:** identify the critical path and design a pre-approved security workflow without shared root access.

### Exercise 34 — End-to-End Drill Design

Design a full drill for a Java application spanning MongoDB authoritative orders, DynamoDB inventory, Redis cache, Kafka outbox/CDC, and OpenSearch read models.

**Task:** specify charter, sandbox isolation, backup/PITR selection, source/target manifests, operation ledger, E2E tests, side-effect blocks, timestamps, SLOs, cost, cleanup, and follow-up actions.

## 49. Implementation Checklist

### Objectives and Planning

- [ ] Does a BIA exist with business-approved RTO/RPO targets?
- [ ] Are RTO start and end points unambiguously defined?
- [ ] Is RPO measured against verified recoverable commits rather than backup timestamps alone?
- [ ] Do distinct data/service tiers carry matching objectives?
- [ ] Are incident scenarios and scopes (node, table, cluster, region) specified?
- [ ] Are exercise owners, observers, approvals, and stop conditions assigned?
- [ ] Are data-integrity and security gates defined alongside timing?
- [ ] Are restore dependencies mapped (KMS, IAM, network, schema, indexes, CDC)?
- [ ] Are scheduled and after-change drills tracked with recent evidence?

### Isolated Environments

- [ ] Do IAM, DB, and network controls physically block sandboxes from overwriting production?
- [ ] Do sandbox accounts/VPCs/namespaces, names, and identities stay separate from prod?
- [ ] Is egress to production payment/email/webhook systems blocked?
- [ ] Are brokers, consumer groups, and CDC connectors isolated?
- [ ] Are secrets and KMS grants narrowly scoped and time-bounded?
- [ ] Are data residency, PII handling, and log redaction enforced?
- [ ] Do compute/disk/network capacities match production when measuring full-scale RTO?
- [ ] Are spend quotas, resource limits, and timeouts configured?
- [ ] Are cleanup, credential revocation, and evidence sanitization verified?

### Backup Inputs

- [ ] Are backup IDs, types, source versions, and consistent cuts recorded?
- [ ] Are manifests, sizes, checksums, and chains integrity-verified?
- [ ] Does the PITR window cover the target with zero log gaps?
- [ ] Are restore tools, binaries, and schemas compatible?
- [ ] Do historical KMS keys and decryption grants still work?
- [ ] Are vault encryption, access controls, retention, and immutability verified?
- [ ] Does a fallback exist if the newest backup fails integrity?
- [ ] Are replicas and `backup=SUCCESS` never mistaken for verified recoverability?

### Timing Instrumentation

- [ ] Does the `incident_start` marker have clear evidence?
- [ ] Are MTTD, MTTA, and triage decision intervals recorded?
- [ ] Are provision, transfer, decrypt, import, index, and replay stages timed?
- [ ] Are monotonic clocks used within processes and UTC across distributed audit logs?
- [ ] Do retries and failed attempts count inside total elapsed RTO?
- [ ] Are critical paths and parallel branches analyzed accurately?
- [ ] Are data verification and app readiness included in RTO?
- [ ] Are cutover, DNS, and driver reconnects included where contracts apply?
- [ ] Are per-stage deadlines and escalations documented?
- [ ] Are stopwatches never reset to flatter results?

### Data and Applications

- [ ] Do stable IDs, revisions, and checksums align at the same snapshot/cutoff?
- [ ] Does an operation ledger verify ACKed business effects and catch gaps?
- [ ] Are replays verified free of duplicate business side effects?
- [ ] Are TTLs, tombstones, and privacy deletions honored post-restore?
- [ ] Do multi-partition watermarks/offsets confirm zero gaps?
- [ ] Are indexes, schemas, mappings, and unique constraints active?
- [ ] Do sources and read models match at consistent `sourceVersion`/cutoffs?
- [ ] Do tenant isolation and RBAC pass under real policies?
- [ ] Do synthetic E2E reads, conditional writes, and idempotency tests pass?
- [ ] Do API p95/p99 latency and error SLOs hold post-recovery?
- [ ] Is readiness verified beyond `GET /health`?

### Reporting and Continuous Improvement

- [ ] Are target RTO vs. observed RTO cleanly distinguished?
- [ ] Are target RPO vs. verified observed RPO backed by evidence?
- [ ] Are unverifiable RPO outcomes honestly labeled `UNVERIFIABLE`?
- [ ] Is overall `PASS` gated on time + data + security + app acceptance?
- [ ] Are scope limits and resource equivalence documented?
- [ ] Are failures classified per stage?
- [ ] Are remediation actions assigned owners and due dates?
- [ ] Are fixes retested before closing findings?
- [ ] Do dashboards track restorable age, drill coverage, and failure trends?
- [ ] Are sandboxes confirmed deleted or tracked until cleanup?
- [ ] Are temporary roles and KMS grants revoked cleanly?
- [ ] Are runbooks updated to match live engine versions?

## 50. References

When implementing in production, always verify against **your exact engine version**, cloud backup provider, Java SDK, and internal policies. These official references provide foundational guidance:

- [NIST SP 800-34 Rev.1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) — contingency planning, testing, and recovery controls.
- [NIST SP 800-53 Rev.5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — access control, backup, contingency, audit, and data protection.
- [NIST SP 800-61 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final) — incident response (verify against current NIST revisions).
- [AWS Disaster Recovery of Workloads: Recovery in the Cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-workloads-on-aws.html) — backup/restore, pilot light, warm standby, multi-site, and objectives.
- [AWS Well-Architected Reliability Pillar](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html) — backups, recovery, and workload resilience.
- [AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/whatisbackup.html) — backup plans, vaults, restore tests, and service features.
- [DynamoDB Backup and Restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html) — on-demand backups and PITR.
- [DynamoDB PITR](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery.html) — supported restorable windows.
- [MongoDB Backup Methods](https://www.mongodb.com/docs/manual/core/backups/) — self-managed backup strategies.
- [MongoDB mongorestore](https://www.mongodb.com/docs/database-tools/mongorestore/) — version-specific restore tool and options.
- [MongoDB Atlas Backup and Restore](https://www.mongodb.com/docs/atlas/backup-restore-cluster/) — managed snapshots and PITR.
- [MongoDB Replica Set Recovery](https://www.mongodb.com/docs/manual/core/replica-set-sync/) — initial sync and replication.
- [Apache Cassandra Backup and Restore](https://cassandra.apache.org/doc/latest/cassandra/operating/backups.html) — release-specific snapshots and restore patterns.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — storage, replication, consistency, and repair.
- [Redis Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, and durability tradeoffs.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, replication, and failover.
- [Elasticsearch Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) — repository/snapshot recovery guidance.
- [OpenSearch Snapshot API](https://docs.opensearch.org/latest/api-reference/snapshots/) — snapshots and recovery.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — consumer offsets and replay.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/) — instrumentation, traces, and timing metrics.
- [Google SRE Books](https://sre.google/books/) — availability/SLOs, disaster recovery, and incident response.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, snapshots, logs, and recovery semantics.

Documentation and URLs evolve across releases. Never treat illustrative commands or thresholds in this lesson as default production instructions without verifying vendor docs, exact version capabilities, and your DR policy.

## 51. Conclusion

**Recovery time must be measured from the perspective of the service and data delivered to users**, not merely from job start until a restore binary exits. RTO bounds acceptable service interruption while RPO bounds acceptable loss of committed data progress. Both metrics hold meaning only once **measurement boundaries, scope, evidence, and acceptance criteria** are locked down.

A trustworthy NoSQL drill program simultaneously enforces:

1. **Rigorous RTO/RPO definitions:** tracking incident onset, data readiness, verification, cutover, and latest verified recoverable commits.
2. **Isolated recovery environments:** dedicated accounts/VPCs/clusters, IAM/KMS grants, secrets, networking, and brokers—physically unable to trigger payments, emails, or production overwrites.
3. **Full critical-path timing:** detection, approvals, provisioning, transfer, import, log replay, indexing, replication, validation, app readiness, and cutover.
4. **Data correctness beyond storage status:** stable IDs, versions, checksums, operation ledgers, tombstones, tenant isolation, and gapless CDC.
5. **Engine-aware verification:** MongoDB snapshots/oplogs/replicas, Cassandra SSTables/repair, DynamoDB managed PITR, Redis RDB/AOF, and search/read-model index rebuilds.
6. **Scheduled and change-driven drills:** triggered after upgrades, KMS rotations, retention edits, schema shifts, CDC changes, topology edits, or data growth.
7. **Honest failure reporting:** unverifiable RPO, missing grants, leaked side effects, bad data, or missed RTOs are action items to fix—never disguised passes.
8. **Closed-loop remediation:** reports drive real resilience only when tracked with owners, deadlines, and passing follow-up drills.

When evaluating any system, ask:

> **If production NoSQL were accidentally wiped or knocked offline tonight, could your on-call team name the exact backup, decrypt it under scoped permissions, restore without touching live production, prove committed transactions and data invariants stayed accurate, and report measured minutes back to user-facing health—backed by evidence from a recent isolated drill?**

Once answered with **battle-tested runbooks, empirical RTO/RPO telemetry, verified data checks, and isolated drill environments**, your system possesses not merely "backups," but a **proven NoSQL backup and recovery capability**.
