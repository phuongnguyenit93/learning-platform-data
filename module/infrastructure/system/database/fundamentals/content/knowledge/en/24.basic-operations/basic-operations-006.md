# Data Loss and Recovery Time Objectives: RPO and RTO

An online store is processing orders when the database server fails. The operations team must answer two questions: **what is the maximum amount of recorded data that can be lost**, and **how long can it take for the service to resume operation**? These two questions form the foundation of an incident recovery plan.

- **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically measured as the time interval from the incident to the most recent point to which data can be consistently recovered.
- **RTO (Recovery Time Objective)** is the maximum acceptable outage duration before the service must be restored to a defined operational level.

RPO and RTO are **business objectives**. Backups, WAL archives, replication, standbys, standby infrastructure, and operational procedures are the technical measures used to meet those objectives. Having backups is not enough to prove a system meets RPO/RTO; you must measure recovery points, recovery durations, and test regularly.

This lesson belongs to the **Basic Operations** chapter of the **DATABASE_FUNDAMENTALS** module, connecting transactions, storage, backups, replication, security, and DBMS operations. Examples use PostgreSQL; exact configuration names, tools, and capabilities may differ across DBMSs.

## 1. Learning Objectives

After this lesson, learners can:

1. Define RPO and RTO, distinguishing data-loss objectives from downtime objectives.
2. Calculate potential data loss based on the most recent recoverable point.
3. Build backup and Point-in-Time Recovery (PITR) strategies aligned with RPO.
4. Distinguish synchronous replication, asynchronous replication, failover, and recovery from backups.
5. Estimate RTO across each phase of a recovery workflow.
6. Monitor PostgreSQL WAL archiving, replication lag, and backup status.
7. Write a recovery runbook including data verification and traffic cutover steps.
8. Evaluate RPO/RTO via restore drills and disaster recovery (DR) drills.

## 2. What Do RPO and RTO Mean?

### 2.1. Recovery Point Objective (RPO)

RPO answers: **if an incident happens right now, how far back is the organization willing to roll data?**

Examples:

- RPO = 24 hours: losing up to roughly one day of data changes is acceptable.
- RPO = 1 hour: there must be a consistent recovery point no older than one hour before the incident.
- RPO = 5 minutes: data changes must be protected with very low latency and minimal recovery gaps.
- Near-zero RPO: requires near-continuous data protection architecture; does not mean zero risk in all scenarios.

RPO does not necessarily equal the full-backup interval. With base backups and continuous WAL archiving, PostgreSQL can recover to a timestamp between two base backups. Conversely, if WAL archiving breaks, even having a recent backup without needed WAL can push the actual recovery point further back than desired.

### 2.2. Recovery Time Objective (RTO)

RTO answers: **from the moment service is disrupted, how long does it take to restore operations to an acceptable level?**

RTO typically includes:

- Detecting and confirming the incident.
- Deciding to trigger the recovery plan.
- Provisioning or activating replacement infrastructure.
- Restoring backups or promoting a standby.
- Replaying WAL and verifying consistency.
- Restoring application connectivity, secrets, certificates, and networking.
- Running business verification, shifting traffic, and post-recovery monitoring.

Merely starting the PostgreSQL process does not mean RTO is satisfied. If applications cannot connect, data is unverified, or critical transactions fail, the service is not yet recovered by business criteria.

### 2.3. Quick Comparison

| Criterion | RPO | RTO |
|---|---|---|
| Question | How much data loss is acceptable? | How long of an outage is acceptable? |
| Common units | Seconds, minutes, hours | Minutes, hours |
| Main dependencies | Backup interval, WAL/archive lag, replication lag, copy consistency | Standby infrastructure, restore/replay speed, runbooks, staffing, and testing |
| Evidence | Verifiable latest recoverable data point | Time from outage start until the service meets operational criteria |

The two objectives are independent yet interrelated. An architecture may achieve a tiny RPO yet have a long RTO if a massive database must be restored from backup. Conversely, a standby can promote quickly to shorten RTO, yet if asynchronous replication lags, RPO may grow larger.

### 2.4. Visualizing Recovery Point and Outage Window

```mermaid
flowchart LR
    A["Latest recoverable data point"] --> B["Incident occurs"]
    B --> C["Detect and start recovery"]
    C --> D["Database and application operational again"]
    A ---|"Data loss window: Actual RPO"| B
    B ---|"Outage window until service ready: Actual RTO"| D
```

RPO looks backward at data before the incident; RTO measures the time needed to bring service back after the incident. The two intervals have different start and end points.

## 3. How to Calculate RPO and RTO

### 3.1. Calculating Actual Data Loss

Let:

- `T_failure`: time the incident stops the system or causes data loss.
- `T_recovery_point`: latest timestamp to which data can be consistently recovered.

Actual data loss window:

```text
Actual data loss window = T_failure - T_recovery_point
```

The system meets its objective if:

```text
Actual data loss window <= RPO target
```

For example, the system fails at 10:30. WAL archives are complete up to 10:27 and can replay to that point. The data loss window is about 3 minutes. If the RPO target is 5 minutes, this example meets the target, provided the WAL chain and base backup actually restore.

Do not treat the backup file's creation timestamp as the recovery point if the system has continuous WAL or logs. The recovery point must reflect the latest consistent data that can actually be restored, not merely a file timestamp.

### 3.2. Calculating Actual Recovery Time

A simple model:

```text
Actual RTO =
    detection and declaration
  + infrastructure preparation
  + backup restore or standby promotion
  + WAL replay
  + validation
  + application cutover
```

Example:

| Phase | Assumed Duration |
|---|---:|
| Incident detection and declaration | 5 minutes |
| Provisioning/starting replacement server | 8 minutes |
| Restoring base backup | 25 minutes |
| Replaying WAL | 7 minutes |
| Validating data and application | 8 minutes |
| Switching traffic and verifying | 5 minutes |
| **Total duration** | **58 minutes** |

If the RTO target is 60 minutes, this example meets the target with a very slim safety margin. In production planning, use repeated measurements, account for peak load, and add safety buffer; never commit an RTO based on theoretical restore speeds.

## 4. Translating Business Requirements into Technical Design

Before choosing tools, ask system owners:

1. Which data is most critical: orders, payments, inventory, logs, or reports?
2. How many minutes of data loss are acceptable?
3. How long can the service remain offline?
4. Is there an allowed maintenance window, or must recovery work at any hour?
5. Can certain features run in degraded mode while the primary DB recovers?
6. Does data have specific retention, audit, or regulatory recovery mandates?

Not every database or table needs the same RPO/RTO. A payment system may require far stricter RPO/RTO than an analytical warehouse rebuildable from sources.

### 4.1. Service Tier Examples

| Service | Illustrative Target RPO | Illustrative Target RTO | Measures to Consider |
|---|---:|---:|---|
| Orders and payments | 1 minute | 15 minutes | Continuous WAL, suitable standby, rehearsed failover, independent backups |
| Content management | 15 minutes | 2 hours | Periodic base backups, WAL archiving, standby or warm recovery host |
| Rebuildable reporting store | 24 hours | 24 hours | Scheduled backups, reloadable source data |

These are only examples showing how to tier services, not universal standards. RPO/RTO must be agreed upon by business, operations, and security owners based on incident impact and cost.

## 5. Backups, WAL, and Point-in-Time Recovery

```mermaid
flowchart TB
    P["PostgreSQL Primary"] -->|"Streaming replication"| S["Standby"]
    P -->|"Base backup"| B["Backup repository"]
    P -->|"Continuous WAL archive"| W["WAL archive storage"]
    B --> R["Recovery host"]
    W -->|"Replay to recovery target"| R
    S -->|"Promote on appropriate failover"| R
    R --> V["Validate data and application"]
```

The diagram illustrates two distinct recovery paths: promoting a standby to restore service quickly, or restoring a base backup and replaying WAL to reach a specific recovery target. Do not treat these two paths as interchangeable in every incident.

### 5.1. Base Backups

A base backup is a physical copy sufficient to serve as the foundation for recovering a PostgreSQL cluster. It can be created with tools like `pg_basebackup` or a PostgreSQL-compatible backup solution.

Periodic base backups enable faster recovery than replaying an enormous log chain from day one. However, a base backup only represents state during the backup window; recovering to a later time requires complete WAL.

### 5.2. WAL Archives

WAL (Write-Ahead Log) records changes needed for database recovery. With archive mode enabled, PostgreSQL ships completed WAL segments to a separate storage location.

A PITR recovery chain needs:

- A valid base backup.
- Continuous WAL spanning the time needed to recover the base backup up to the recovery target.
- The matching timeline and required metadata.
- Access privileges, decryption keys, and infrastructure to read backups/WAL.

If a mandatory WAL segment is missing, replay cannot skip past that gap even if later segments exist.

### 5.3. Point-in-Time Recovery (PITR)

PITR restores a database to a specific timestamp before an incident, such as immediately before an accidental `DELETE` was committed.

General flow:

1. Choose an appropriate base backup.
2. Restore the base backup into a target environment.
3. Configure where to fetch WAL archives.
4. Replay WAL up to the chosen timestamp or transaction target.
5. Stop recovery at the desired point.
6. Verify data and open the database to the application per procedure.

PITR is especially useful when data is accidentally deleted, mis-updated, or logically corrupted and must return to just before the bug struck. Note that a PITR restore usually creates a separate recovery cluster; it is not simply reversing one SQL statement in place on production.

### 5.4. Backup Interval Does Not Always Equal RPO

Suppose base backups run daily while WAL is archived continuously and monitored; the system can still recover close to an incident. In that case, RPO depends on archive latency and WAL chain completeness, not solely the base backup schedule.

If backups only run every 24 hours without continuous logs, RPO can approach 24 hours. If WAL archiving lags by 20 minutes against a 5-minute target, the system fails its RPO at that moment even though scheduled base backups are succeeding.

## 6. Replication and Its Impact on RPO

Replication maintains a copy of data on another server. It supports high availability and reduces switchover time, but does not replace backups.

### 6.1. Asynchronous Replication

With asynchronous replication, primary confirms transaction commits before standby receives or replays the corresponding WAL.

Advantages:

- Primary does not wait on standby acknowledgment for every commit.
- Write latency is usually lower than synchronous replication.
- Fits workloads that tolerate a small window of data loss in certain failure modes.

Risks:

- If primary fails suddenly, standby may not have received or replayed the newest commits.
- Promoting a lagging standby loses changes not yet present on standby.
- Replication lag fluctuates with load, network, and replay speed.

With async replication, measure lag continuously and define behavior when lag exceeds RPO. Low lag during normal hours does not guarantee zero lag when an incident strikes.

### 6.2. Synchronous Replication

With synchronous replication, primary waits for standby to acknowledge a configured WAL durability level before reporting commit success to the client. In PostgreSQL, exact behavior depends on `synchronous_standby_names` and `synchronous_commit`.

Wait levels have distinct meanings:

- `remote_write`: standby has written WAL to the OS, not necessarily flushed durably to storage.
- `on` (default): waits until standby confirms WAL is durably flushed.
- `remote_apply`: waits until standby replays WAL so changes are already applied on standby.

Synchronous replication can reduce the risk of losing acknowledged transactions, provided failover picks the confirmed standby and quorum/consistency assumptions hold. In return, commit latency rises and if no standby satisfies the requirement, writes may stall.

Synchronous replication does not automatically protect against logical errors. A mistaken `DELETE` that commits still replicates to standby.

### 6.3. Replication Is Not Backup

If a user accidentally drops a table on primary:

- The change can replicate to standby.
- Failing over to standby does not restore data from before the drop.
- Backups/PITR or an independent historical copy are required to return to before the erroneous action.

Therefore, sound architectures pair replication for availability with backups/PITR for historical data recovery.

## 7. Disaster Recovery Models

| Model | Characteristics | Impact on RTO | Relative Cost |
|---|---|---|---|
| Cold site | Replacement infrastructure is not running or requires many setup steps | Usually long | Lower |
| Warm standby | Pre-provisioned servers/infrastructure needing sync or final steps | Moderate | Moderate |
| Hot standby | Running standby receiving continuous replication | Can be short | Higher |
| Active-active | Multiple sites serving concurrently under write/routing-capable architecture | Can reduce outage, but conflict resolution is complex | High and complex |

No model achieves a specific RPO/RTO automatically. Account for detection time, decision time, fencing the old primary, promotion, DNS/load balancer switching, verification, and application behavior.

### 7.1. Failover Must Prevent Split-Brain

When an old primary loses network connectivity, never assume it has shut down. If standby promotes while the old primary still accepts writes, both nodes can accept new data and produce two divergent histories.

Runbooks must include **fencing**: ensuring the old primary can no longer accept writes before or during the role transition by design. This can rely on infrastructure controls, access revocation, leases, watchdogs, or a proven cluster manager.

### 7.2. Dependencies Outside the Database

Recovering the DB alone is insufficient without:

- Networking, DNS, firewalls, and load balancers.
- Secrets, certificates, KMS, and key access permissions.
- Application versions, schema migrations, and configurations.
- Message brokers, object storage, caches, and payment services.
- Personnel authorized to approve failover or restore.

Service RTO must include these dependencies, not just PostgreSQL startup time.

## 8. Recovery Workflow (Recovery Runbook)

A runbook can be structured into the following steps:

1. **Detection and triage:** determine whether it is a host failure, storage corruption, accidental deletion, logic bug, site loss, or network outage.
2. **Activation:** record outage start time, declare an incident, and assign an incident coordinator.
3. **Preserving state:** avoid destructive actions on backups/WAL; isolate nodes at risk of divergent writes.
4. **Selecting recovery point:** identify usable base backups, WAL chains, standbys, or PITR targets.
5. **Preparing environment:** provision servers, storage, networking, permissions, and keys.
6. **Restoring data:** restore base backup and replay WAL, or promote standby per runbook.
7. **Verification:** check DB health, critical data, constraints, sequences, replication, and privileges.
8. **Restoring application:** verify connectivity, secrets, TLS, DNS, background jobs, and dependent services.
9. **Traffic cutover:** route applications to the recovered endpoint per plan; ensure the old primary cannot accept writes.
10. **Monitoring and reconciliation:** monitor errors, latency, data created during outage, and execute failback when ready.

### 8.1. Recovery Completion Criteria

Never mark recovery complete just because the DB process is running. Verify at minimum:

- DB accepts application connections under the right role and TLS.
- Critical tables, schemas, and constraints exist.
- Data reaches the declared recovery point.
- Key business read/write queries succeed.
- Background jobs and replication run in expected states.
- No two primaries are accepting writes simultaneously.
- Business owners sign off on the recovered data state.

## 9. Monitoring RPO and Replication in PostgreSQL

Monitoring must combine backup status, WAL archiving, replication lag, and restore testing. No single SQL query proves the entire system meets RPO.

### 9.1. Monitoring Standbys on Primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    pg_size_pretty(
        pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)::bigint
    ) AS replay_lag_bytes,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication;
```

This query shows standby state and the LSN distance between primary's current WAL and standby's replay position. Byte difference does not directly translate to minutes of data loss; combine it with WAL generation rate, time, and network health. Lag columns may be NULL when no activity occurred in the measurement interval.

### 9.2. Monitoring Replay on Standby

```sql
SELECT
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit,
    now() - pg_last_xact_replay_timestamp() AS time_since_last_commit;
```

`time_since_last_commit` can grow large when the system has no new write transactions, even when standby is fully caught up to primary. Never alert solely on that timestamp for replication lag; cross-check LSNs, write load, and sender/receiver state.

### 9.3. Monitoring WAL Archiving

```sql
SELECT
    archived_count,
    failed_count,
    last_archived_wal,
    last_archived_time,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

Track successful/failed archive counts, latest archive time, backlog space on storage, and alert when archiving lags beyond RPO thresholds. Rising `failed_count` or stale `last_archived_time` requires immediate investigation.

### 9.4. Independent Backup Monitoring

Maintain a catalog or report showing:

- Base backup start/end times.
- Backup success or failure.
- Size, location, and tool checksums/validations.
- Whether required WAL segments are completely stored.
- Retention period and immutable/offsite status.
- Latest restore test outcome and completion time.

A backup job reporting `SUCCESS` that cannot be restored or lacks WAL still fails recovery requirements.

## 10. Measuring RTO with Restore Drills

You cannot know actual RTO simply by reading configurations. Drill in an isolated environment with near-production data and sizing.

### 10.1. Drill Workflow

1. Select an existing backup and define a recovery target.
2. Provision a recovery environment matching CPU, RAM, storage, and network specs.
3. Record the start timestamp.
4. Restore the base backup and replay WAL.
5. Start the DB and run data and application checks.
6. Record when the service satisfies recovery criteria.
7. Calculate actual RTO and actual recovery point.
8. Log bottlenecks, errors, manual steps, and unready dependencies.
9. Update runbooks and re-drill after architectural changes.

### 10.2. Measuring Both RPO and RTO

In a test environment, generate a stream of transactions with increasing timestamps or IDs. After simulating an outage and restoring:

- Identify the last transaction present in the recovered copy.
- Compare against the last transaction confirmed before the outage.
- Compute the time gap or number of lost transactions.
- Measure elapsed time from outage start until the application passes smoke tests.

Never use real customer data or disrupt production solely for a drill. Follow organizational schedules, scope, and approval processes.

### 10.3. Setting Alert Thresholds

Example for a 5-minute RPO target:

- Warn when WAL archive age exceeds 2 minutes.
- Critical alert when archive age or standby lag approaches 5 minutes.
- Alert immediately when archiving fails or WAL backlog grows steadily.
- Trigger escalation procedures when no valid recovery point remains within target limits.

The 2-minute/5-minute thresholds are only examples. Tune based on load, archive cycle, detection time, and safety margin; do not wait until RPO is breached before acting.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "RPO is database restore time." | RPO measures acceptable data loss; restore time belongs to RTO. |
| "RTO is just PostgreSQL startup time." | RTO also includes detection, decision, restore/replay, verification, and app cutover. |
| "Daily backups mean RPO is definitely 24 hours." | With continuous, complete WAL archiving, PITR can recover much closer; if WAL is missing, the recovery point can be older. |
| "Having a standby prevents data loss." | Async standbys can lag; sync standbys still depend on configuration, quorum, and node choice at failover. |
| "Replication replaces backups." | Replication also forwards DELETEs or corruption; backups/PITR preserve historical recovery points. |
| "Backup SUCCESS means it can be restored." | Integrity, WAL chains, keys, and actual test restores must all be verified. |
| "Near-zero RPO means zero risk." | Logic bugs, accidental deletions, app bugs, and multi-site outages can still cause data loss. |
| "More frequent backups always shrink RTO." | RTO also depends on data size, storage speed, WAL replay, infrastructure, and procedures. |
| "Promoting standby finishes DR." | Old primary fencing, data checks, traffic switching, and dependency verification are still needed. |
| "One successful drill guarantees forever." | Data grows, versions change, and architectures evolve; periodic drills are required. |

## 12. Applied Exercises

### Exercise 1. Calculating RPO

A system fails at 14:00. The latest consistent recovery copy can replay up to 13:54.

1. What is the actual data loss window?
2. Does the system meet a 5-minute RPO target?
3. What must improve if the target is 2 minutes?

### Exercise 2. Calculating RTO

A recovery workflow has these steps:

- Incident detection and declaration: 4 minutes.
- Infrastructure prep: 6 minutes.
- Backup restore: 18 minutes.
- WAL replay: 5 minutes.
- Verification and traffic cutover: 7 minutes.

Calculate actual RTO. If the target is 45 minutes, how much buffer remains?

### Exercise 3. Backups and WAL

A PostgreSQL cluster takes a nightly base backup but archives WAL continuously. Why can it recover closer to an incident than the base backup timestamp? What conditions cause PITR to fail?

### Exercise 4. Replication

Primary uses asynchronous replication. When primary fails, standby is missing WAL for some transactions whose commits clients already received.

1. Why did this happen?
2. What can reduce the risk of losing acknowledged commits?
3. Why does synchronous replication still not replace backups?

### Exercise 5. Runbook

A primary loses network connectivity, and whether it is powered off is unknown. Operations plans to promote standby immediately.

Why is fencing necessary? List steps to confirm before cutting traffic over to avoid split-brain.

### Exercise 6. Drills

An organization publishes a 30-minute RTO but has never restored a backup. Design a restore drill and list metrics to record to verify RPO/RTO.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** Data loss window is 14:00 - 13:54 = 6 minutes. Fails the 5-minute RPO. Reduce WAL archive/replication lag, improve continuous WAL retention, monitor backlogs, and test the WAL chain.

**Exercise 2.** Actual RTO = 4 + 6 + 18 + 5 + 7 = 40 minutes. Against a 45-minute target, 5 minutes of buffer remain. Test multiple times and maintain a larger margin if restore durations fluctuate.

**Exercise 3.** Base backup provides the baseline; continuous WAL records subsequent changes, enabling replay to the recovery target. PITR fails if a valid base backup is missing, required WAL segments are missing, timelines mismatch, WAL is corrupted, permissions/decryption keys are missing, or the recovery target is unreachable.

**Exercise 4.** Async primary does not wait for standby to receive/replay WAL before confirming commit, so standby can lag when primary fails. Synchronous replication with proper configuration and failover can reduce the risk of losing acknowledged commits at the cost of latency/availability. It still replicates logic errors and accidental deletions; backups/PITR remain necessary for historical recovery.

**Exercise 5.** If the old primary still accepts writes while standby promotes, both nodes can accept writes and create divergent histories. Determine the old node's state, fence/revoke its write access or isolate it, confirm standby has an acceptable recovery point, promote the exact node, update endpoints, and ensure applications write to only one primary.

**Exercise 6.** Select a backup and WAL chain, provision an equivalently sized environment, time from start until the application passes smoke tests, recording detection/declaration/provision/restore/replay/validate/cutover milestones. Generate test data with timestamps/IDs to identify the last recovered transaction versus the last pre-outage transaction to compute actual RPO. Log errors, manual actions, restore speed, replay time, and application results; repeat after changes.

</details>

## 13. Summary

- RPO defines maximum acceptable data loss; RTO defines maximum time to restore service to business criteria.
- Actual RPO depends on the latest consistent recovery point, completeness of base backups/WAL, and replication lag—not solely the full-backup schedule.
- Actual RTO spans detection, decision, infrastructure prep, restore/promotion, replay, verification, and traffic cutover.
- Base backups paired with WAL archiving enable PostgreSQL PITR to a specific timestamp if the WAL chain and timeline are intact.
- Async replication can lose commits not yet sent to standby; sync replication lowers that risk at higher latency and does not replace backups.
- Failover requires fencing to prevent split-brain; restore/PITR requires verifying data and application dependencies.
- Monitor `pg_stat_replication`, `pg_stat_archiver`, backup catalogs, and restore tests to catch RPO/RTO risks early.
- Restore drills are the strongest evidence of recoverability; an untested backup is not a verified recovery plan.

When choosing an operational architecture, ask two questions in parallel: **"If everything stopped right now, what is the newest timestamp of data we can recover?"** and **"From incident detection until users can work again, how long will it take?"** Only by measuring both numbers can you know whether a system truly meets its committed RPO and RTO.
