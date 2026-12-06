# Point-in-Time Recovery Where Technology Supports It

At 14:05, an administrative operation mistakenly executes a command deleting order data. The most recent backup was taken at 01:00 that morning. If we only restore that backup, the system will lose all valid transactions from 01:00 to 14:05. However, if the database has a **consistent base backup and a continuous change log**, operations can build a database instance at the exact state **right before the accidental deletion transaction**. That is the idea behind **Point-in-Time Recovery (PITR)**.

PITR is not merely picking a date in a backup UI. It is a **conditional** recovery capability: the storage technology must support replaying changes up to a designated point, the backup and log chain must be complete, decryption keys must exist, the restore procedure must be tested, and post-recovery state must be verified. Many systems only support snapshot restores or a limited PITR window; you cannot assume every data store shares the same mechanism.

This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Java learners will connect knowledge of transactions, WAL, durability, data modeling, application connections, consistency, and operations to design a safe PITR workflow, define **RPO/RTO**, restore a copy for verification before shifting traffic, and understand what PITR **cannot** recover.

## 1. What is PITR, and how does it differ from ordinary backup restore?

**Ordinary backup restoration** returns data to the exact state represented by that backup, within the consistency guarantees of that backup type. With only a 01:00 snapshot, data committed afterward will not appear in the restore result.

**PITR** combines a baseline state with a **replayable change log** to recover to a point within a supported range:

~~~mermaid
flowchart LR
    A[Consistent base backup] --> B[Replay continuous log/WAL]
    B --> C{Reached target?}
    C -- No --> B
    C -- Yes --> D[DB at state matching target]
    D --> E[Verify and choose how to bring into service]
~~~

The notion of a "point" depends on the engine: it can be a **timestamp**, **log sequence number (LSN)**, **transaction ID**, **named restore point**, or a recovery position exposed by a managed service. Not every engine allows choosing all of those target types.

| Recovery method | What applies changes after backup? | Achievable granularity |
| --- | --- | --- |
| Restore a single dump/snapshot | No log replay | State at the applicable snapshot/dump |
| Restore snapshot + archived logs | Valid log chain | Up to any point within supported replay range |
| Managed-service PITR | Provider maintains backup/log chain | Up to timestamps permitted by the service |
| Replica only | No guaranteed independent historical archive | Usually cannot rescue a replicated DELETE |
| SQL query logs only | Not a transaction recovery log | Does not guarantee reconstructing DB state |

**Key takeaway:** PITR is the ability to recover a *transactionally meaningful data state*, not rewinding application history like an Undo button. After PITR, database contents can move backward in time, while emails, payments, object files, and other services have already felt the effects of excluded transactions.

## 2. Timeline: accidental deletion and picking a recovery point

Suppose PostgreSQL has a base backup at 01:00, WAL is archived continuously, and an incident unfolds as follows (Vietnam time, UTC+07:00):

~~~text
01:00:00  Base backup begins (consistent backup).
01:18:00  Base backup completes, required logs preserved.
10:40:12  Order #712 is validly created.
14:04:50  Order #713 is validly created.
14:05:10  Accidental DELETE transaction COMMITs.
14:05:15  Detected and further bad operations halted.
14:05:30  Other valid transactions may have COMMITted.
~~~

The intended goal is to recover **after** valid commits at 14:04:50 yet **before** the DELETE commit at 14:05:10. You cannot pick the target by guesswork; verify actual commit timestamps and transaction boundaries. Client send time, application log time, and database commit time **do not necessarily match**.

~~~mermaid
flowchart LR
    B[Base backup] --> V1[Valid commit #712]
    V1 --> V2[Valid commit #713]
    V2 --> T[Desired recovery point]
    T --> X[Accidental DELETE commit]
    X --> V3[Valid commits post-incident]
~~~

PITR to before X also **excludes V3**, even though V3 was a valid transaction. This is an important trade-off: rolling the entire database back before an error can discard subsequent business progress. Sometimes restoring a **parallel copy** and **selectively extracting the needed data** is safer than replacing all of production with a rolled-back copy.

## 3. RPO and RTO: two requirements to define separately

**RPO — Recovery Point Objective**: maximum acceptable data loss measured in time or business units, as defined by the organization. **RTO — Recovery Time Objective**: maximum acceptable time to restore the service after an incident.

Examples:

| Requirement | Interpretation | Main dependencies |
| --- | --- | --- |
| RPO = 15 minutes | Tolerate losing up to ~15 minutes of transactions in the considered incident | Backup/log spacing, archive latency, and completeness |
| RPO near 0 | Aim to preserve virtually every acknowledged commit | Log persistence/replication capability and specific failure modes |
| RTO = 60 minutes | Aim for application to return to service within 60 minutes | Data restore, replay, verification, traffic shift |
| PITR target before error | Avoid replaying a bad transaction | Identifying the right commit/LSN/target |

RPO/RTO are **service objectives**, not numbers inferred merely from enabling WAL archiving. A system archiving WAL every few minutes can lose more than expected if the latest files never left for an independent store before the primary died. A multi-terabyte backup may achieve low RPO yet incur a **very long RTO** if downloading and replaying take hours.

When intentionally rolling back before a mistaken deletion, valid transactions **after the target** that get excluded can exceed the target RPO defined for infrastructure loss. Never treat "PITR succeeded to chosen timestamp" as proof that no business data was lost.

### Questions to document before implementation

1. Is the incident we need to rescue **infrastructure failure**, **accidental deletion**, **bad schema migration**, or **malicious data modification**?
2. From which point to which point are RPO/RTO measured?
3. Do we need to recover the **whole cluster**, **one database**, **one tenant**, or **specific records**?
4. Is there a mechanism to recover good transactions after the PITR point?
5. Which systems outside the database have already observed effects and require reconciliation?

## 4. Core prerequisite: an unbroken base backup and log chain

For PostgreSQL physical PITR, the conceptual formula is:

~~~text
A usable physical base backup
    + required continuous WAL segments from the backup
    + logs covering up to the recovery target
    + compatible metadata/timeline
    + required decryption keys and configuration
    = a point-in-time recoverable candidate
~~~

The **base backup** provides physical baseline data. **WAL (Write-Ahead Log)** records the information PostgreSQL needs to replay changes. Starting from a recoverable base backup, PostgreSQL replays WAL per engine rules; every required WAL segment must exist and be readable.

If a WAL segment is missing between the base copy and the target, never skip "a few minutes" and pretend the recovery chain is valid. Find another base backup or valid WAL source, if one exists. Incremental/differential backups from a tool also carry their own chain dependencies; a single backup file does not prove restorability.

**Technical details:**

- A base backup does not necessarily represent a committed snapshot at the second copying started; physical copying relies on WAL to reach a consistent state. The target point must lie within the **genuinely supported range**, never arbitrarily prior to when the backup becomes recoverable.
- WAL stored on the same disk as the primary **is not independent protection** against disk/host loss. Use an isolated backup/WAL repository per your risk model.
- WAL archiving for PITR differs from streaming replication: replicas can replay even accidental deletions and do not inherently keep arbitrary old history.
- Logical backups like `pg_dump` are very useful for object recovery, yet **are not equivalent** to a physical base backup for PostgreSQL physical WAL replay to an arbitrary point.
- Verify major version compatibility, database system identifier, timeline, backup history, and restore tooling; never apply WAL from an arbitrary cluster onto a mismatched base backup.

## 5. WAL chain and recovery position: understanding scope

A typical PostgreSQL PITR flow:

~~~mermaid
sequenceDiagram
    participant P as PostgreSQL primary
    participant R as WAL archiver
    participant S as Backup storage
    participant O as Recovery operator
    P->>S: Create physical base backup
    loop When WAL completes / qualifies for archive
        P->>R: Archive WAL segment
        R->>S: Write object/segment and verify
    end
    O->>S: Fetch base backup + required WAL
    O->>O: Provision new instance, configure recovery target
    O->>S: restore_command requests WAL
    S-->>O: WAL segments along timeline
    O->>O: Replay to target, verify before serving
~~~

A transaction normally generates WAL during execution, with a commit record and corresponding durability rules. When restoring to a point, the engine resolves transaction outcomes through recovery mechanics—it does **not** replay individual application SQL text statements sequentially.

| Term | Role |
| --- | --- |
| `LSN` (*Log Sequence Number*) | Position in the WAL stream, used for monitoring/recovery as supported by the engine |
| WAL segment | File unit storing a WAL span, requiring continuous preservation and retrieval |
| Archive | Repository retaining archived WAL for post-incident replay |
| Timeline | Branch of WAL history, especially critical after promotion/PITR |
| Restore target | Recovery stop point by time/LSN/XID/restore point, per engine |
| Recovery target inclusive | Controls whether the transaction/record at the target is included for supported target types |

A **timestamp in an application log** is not an LSN. When recovering right before a critical commit, gather reliable evidence of the commit point/restore point/timeline rather than just when the client started calling the API.

## 6. PostgreSQL: preparing backups and WAL archiving before an incident

You cannot turn on PITR **after** losing data and expect PostgreSQL to regenerate WAL segments that were never archived. This capability must be prepared beforehand.

In self-managed deployments, components typically include:

1. Appropriate WAL and archive configuration (e.g., `wal_level=replica` or suitable level, `archive_mode=on`, `archive_command`/`archive_library`).
2. A physical base backup taken via supported mechanics, such as `pg_basebackup` or tools like pgBackRest/Barman.
3. A **durable, independent, access-controlled** WAL archive store; monitor archive success and lag.
4. Retention policies ensuring **base backups and WAL needed for the committed PITR window are never deleted early**.
5. Backup verification procedures and periodic restore drills.

~~~conf
# Illustrates part of configuration on a self-managed primary.
# Actual values depend on PostgreSQL version and infrastructure.
wal_level = replica
archive_mode = on
archive_timeout = '60s'

# archive_command must be provided by a real archive tool/strategy.
# Never copy a naive cp command into production without verifying
# overwrites, concurrency, checksums, exit codes, and storage durability.
~~~

`archive_timeout` can encourage PostgreSQL to switch to a new WAL segment during low activity, yet increases archived segment count and **does not** guarantee an absolute 60-second RPO. Archiver failures or storage disconnects can create backlogs; monitor continuously rather than treating a config line as a safety promise.

### Why use dedicated backup tooling?

Mature tools can help with:

- Managing backup/WAL chains, integrity checks, checksums, and metadata.
- Off-host storage, encryption, object storage, and retention policies.
- Parallel restores and incremental/differential backups per tool/version capabilities.
- Target selection and verifying archive coverage.
- Progress reporting, missing-segment alerts, and restore rehearsals.

Do not rely on a tool's name to conclude PITR is guaranteed. Verify **actual configuration, versions, storage permissions, and drill results**.

## 7. Incident preflight: preserving evidence and impact scope

As soon as accidental deletion or corruption is discovered:

1. **Halt the fault source**: block the job, disable a feature flag, or restrict bad writes per runbook; never reflexively kill a critical database without understanding the impact.
2. **Record the incident boundary** with timezone-aware timestamps, transaction/job IDs, command origin, and available audit/DB evidence.
3. **Preserve backups and WAL**: pause cleanup jobs that might prune needed WAL segments; verify archiving remains healthy if infrastructure is intact.
4. **Assess impact**: which tables/tenants are affected, were valid transactions committed afterward, did external services receive events?
5. **Choose a strategy**: recover the full cluster, spin up a parallel cluster to extract data, or apply a verifiable data correction.
6. **Segregate response permissions**: backup/restore operators differ from app runtime roles; all production-affecting commands require procedural review.

A normal Java runtime account **should never** have permissions to overwrite database data directories or purge all backups. Recovery is an authorized operational workflow, not a public `POST /restore` endpoint.

## 8. Choosing a target: timestamp, transaction, LSN, or restore point?

PostgreSQL supports multiple recovery targets in suitable versions/configurations. Target type affects precision when excluding bad transactions.

| Target | When useful | Watch-outs |
| --- | --- | --- |
| `recovery_target_time` | Incident time window is known with explicit timezone | Follows commit/recovery time semantics; many transactions may cluster closely |
| `recovery_target_xid` | Relevant transaction ID is known | XID wraparound/timeline context; verify the target is the exact transaction |
| `recovery_target_lsn` | Reliable WAL position is available | Must belong to the right timeline and replay range |
| `recovery_target_name` | Named restore point was created beforehand | `pg_create_restore_point` record must exist in archived WAL |
| `recovery_target=immediate` | Want to stop as soon as earliest consistent state is reached | Not an arbitrary "pre-incident point" |

Example timezone-aware timestamp:

~~~text
2026-11-22T14:05:09+07:00
~~~

An explicit offset avoids the ambiguity of `2026-11-22 14:05:09` across timezones. Even so, **1-second resolution is insufficient** if both good and bad transactions committed within that same second. Analyze logs/audits or pick a more reliable target identifier.

### Recovery target inclusive

In PostgreSQL, `recovery_target_inclusive` controls whether the transaction at the target is included for applicable target types such as time or XID. Setting `false` can help stop **before** an identified transaction. Yet understand exact engine semantics for the chosen target: it is not a generic "undo exactly one SQL statement" or "skip only the DELETE."

If a mistaken delete transaction also committed valid changes in the same transaction, PITR cannot split statements inside that transaction. Restore a separate copy and extract data or apply a verified correction.

## 9. PostgreSQL 12+: principles for restoring into an isolated cluster

**Never restore directly over a live serving data directory.** The safer procedure is to spin up a **new instance/cluster** with dedicated ports, storage, network, credentials, and name in a controlled recovery environment. Steps below are a **conceptual framework**, not commands to run directly on production.

~~~text
1. Select base backup matching the timeline and target.
2. Prepare a NEW, empty data directory / volume with proper permissions.
3. Restore physical base backup per tool/version instructions.
4. Configure restore_command to fetch WAL from the verified archive.
5. Create recovery.signal in the PostgreSQL 12+ data directory.
6. Configure recovery_target_time / recovery_target_* and target action.
7. Start the ISOLATED instance, monitor WAL replay and stop point.
8. Verify consistency, business data, and target boundaries.
9. Only after approval decide to promote / cut over / extract.
~~~

**Illustrative configuration** example where paths and WAL-fetch commands are placeholders to be replaced with your chosen backup tool:

~~~conf
# postgresql.conf on the RECOVERY instance, not the live primary.
restore_command = '/opt/backup/bin/restore-wal %f %p'
recovery_target_time = '2026-11-22 14:05:09+07'
recovery_target_inclusive = false
recovery_target_action = 'pause'
~~~

In PostgreSQL's `restore_command`, `%f` stands for the requested WAL filename and `%p` stands for the destination path where PostgreSQL expects the contents. `/opt/backup/bin/restore-wal` **is not provided in this lesson**; it is an explanatory placeholder, not an existing runnable script. Real tools/scripts must return accurate exit codes, fetch the right timeline/WAL, verify integrity, and never return false success without a valid file.

On PostgreSQL 12+, placing `recovery.signal` in the **data directory** of the instance under restore enters archive recovery mode; do not follow outdated `recovery.conf` guides as if they applied to all versions. How a dedicated backup tool writes signal files or target settings varies; if using such a tool, **follow its own mechanisms** instead of editing files manually while the tool overwrites them.

### Why choose `pause` during drills?

`recovery_target_action='pause'` lets operators inspect before ending recovery/promoting, depending on version and state. While the instance remains in recovery, **do not assume it is a writable primary**. Check logs and recovery status; if the target was not reached due to missing WAL, never treat "PostgreSQL started up" as having reached the right point.

In managed backup environments, the workflow may involve invoking a point-in-time restore into **a new instance**, without directly touching `recovery.signal`. Always distinguish conceptual diagrams from specific provider interfaces/mechanics.

## 10. Timelines after PITR and split-brain risk

When a PostgreSQL cluster restores to a past point and **promotes**, WAL history normally creates a **new timeline**. Two clusters sharing a common past yet continuing to accept transactions independently are not copies that can be arbitrarily merged later.

~~~mermaid
flowchart LR
    A[Timeline 1: before incident] --> B[PITR point]
    B --> C[Timeline 1: commits after target]
    B --> D[Timeline 2: cluster promoted after PITR]
    C -. does not auto-merge .- D
~~~

Controls required:

- **Never let both the old primary and the recovered cluster accept writes under one serving identity** without a true multi-primary design; that risks split-brain, lost updates, and ledger corruption.
- Shift traffic via procedures that lock writes and synchronize DNS/proxy/connection pools properly, not merely flipping one config variable on one instance.
- Record the **timeline and restore target** in incident notes; subsequent restores must select the corresponding WAL branch.
- Do not assume old replicas can simply reattach to the new primary; a fresh base backup or compatible rewind procedure may be needed if eligible.
- After cutover, retain/freeze the old primary per forensic policy; do not immediately delete good post-target data that has not been reconciled.

**A PostgreSQL-valid PITR can still be business-wrong** if other systems continue treating the old primary as authoritative or consumers keep replaying events from the discarded timeline.

## 11. Declare "PITR succeeded" only after verifying the target state

Starting the instance and accepting connections **is not enough**. Verify at minimum:

1. **Right restore source:** database system identifier, backup ID, timeline, target, and WAL archive config match.
2. **Right recovery state:** engine logs confirm the target was reached; check `pg_is_in_recovery()` and replay details before deciding to promote.
3. **Right business data:** valid orders before the target exist; mistakenly deleted rows are restored; changes occurring strictly after the target are absent.
4. **Right relationships/constraints:** order–line-item references, totals, inventory, accounting data, and counts meet criteria.
5. **Right permissions:** operational credentials, data authorization, RLS, encryption, and auditing were not bypassed just because of restore.
6. **Right application connectivity:** Java services, pools, background jobs, caches, CDC, and brokers will be redirected/enabled under a safe plan.

Example **read-only** SQL checks on the recovered instance:

~~~sql
SELECT pg_is_in_recovery() AS still_in_recovery;

-- In recovery mode, this can be NULL if no qualifying commit record
-- has replayed yet; not a comprehensive measure.
SELECT pg_last_xact_replay_timestamp() AS last_replayed_commit;

-- Business query must match your actual schema:
SELECT id, status, total_amount
FROM app.orders
WHERE id IN (712, 713)
ORDER BY id;
~~~

`pg_last_xact_replay_timestamp()` does not prove "we reached the exact `recovery_target_time`," since no transaction might have committed right at that timestamp; once promoted, the metric's meaning also changes. **Combine logs, recovery metadata, backup/WAL tooling, and business queries** to prove the target.

Before mutating anything in the recovered copy, capture evidence of its state at the target. Once promoted and accepting writes, you have started new history; do not treat it as an immutable inspection snapshot.

## 12. Selective rescue or replacing the entire database?

For an accidental deletion of a few thousand rows, **restoring a parallel copy to extract data** usually causes less disruption than rolling back an entire database actively taking new orders.

| Strategy | Appropriate when | Trade-offs |
| --- | --- | --- |
| **Full PITR and cutover** | Primary cannot continue; most post-point data is untrustworthy; post-target reconciliation is acceptable | RTO depends on restore and cutover; must handle good post-target changes |
| **Isolated restore + selective extraction** | Error affects only certain tables/tenants/rows; production keeps receiving valid transactions | Complex extraction and merge; must check conflicts and foreign keys |
| **In-place correction transaction** | Authoritative source exists to recompute cleanly; bug is well-scoped and small | Requires verified repair logic; never infer deleted data from app logs |
| **Restore from latest snapshot** | No log replay available or post-snapshot history is unneeded | Risks losing all data after the snapshot |
| **Failover to replica** | Primary host lost while replica holds valid state | Replica may have applied the accidental delete; not an Undo tool |

### Controlled extraction workflow

Suppose a batch of `orders` was accidentally deleted while other orders continue updating:

1. Restore into an **isolated cluster** to a point before the DELETE.
2. Query the affected IDs/tenants and determine the exact record set to recover.
3. Inspect dependent tables such as `order_lines`, payment metadata, shipping status, outbox, and audit logs.
4. **Reconcile against live production**: were any records recreated, were IDs reused, is the newer post-incident state more valid than the old snapshot?
5. Author a dedicated migration/correction with constraints, transactions, idempotency, auditing, tenant checks, and **no blind overwrites of live data**.
6. Verify results and take a fresh backup/checkpoint after remediation.

**Never** run `INSERT INTO live.orders SELECT * FROM restored.orders` across systems and assume it is right: columns may differ by schema evolution, sequences/identities, unique constraints, foreign keys, external events, and records validly updated post-point. Copying rows by schema does not mean restoring **business semantics**.

A `pg_dump` from the **restored instance** can help export data, yet importing into production must pass its own verification workflow. An SQL dump does not resolve merge conflicts, missing references, or duplicate side effects.

## 13. Verifying archive completeness and restorability

PITR depends on the **backup chain**, not just cron jobs reporting "backup success." Signals to monitor:

| Check | Question |
| --- | --- |
| Latest base backup usable | Can it actually restore; any missing files/checksum errors? |
| WAL archive coverage | Are all segments present from base backup through target? |
| `last_archived_time` and archive failures | Has the archiver made progress recently? |
| Independent repository | If production host/volume fails, does the archive survive? |
| Encryption keys | Can all backups and WAL be decrypted? |
| Retention/garbage collection | Are backups and needed WAL pruned out of sync? |
| Timeline history | Does the restore tool have full branch history and matching segments? |
| Restore rehearsal | Did the recovery stop at the right target with accurate data? |

In PostgreSQL, inspect archiver activity via:

~~~sql
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
~~~

Notes:

- Counters accumulate since `stats_reset`, not errors in the last minute; compute **deltas over time**.
- An old `last_archived_time` is not necessarily an error if workload is very low and no segment filled yet; understand WAL generation, `archive_timeout`, and your archival mechanics.
- Rising `archived_count` does not prove every backup chain is usable; a segment could be missing due to storage retention/copy/permission bugs.
- Managed databases may not expose full `pg_stat_archiver` or may use custom log shipping; monitor provider metrics/backup histories.

### Checking the primary does not replace restore drills

On the primary, you can observe current WAL position and write activity:

~~~sql
-- Only the WAL position observed at call time.
SELECT pg_current_wal_lsn() AS current_lsn;
~~~

An advancing LSN proves the server generates WAL; it **does not** prove WAL safely reached the archive store or can recover from a base backup. Reconcile against archive/backup tool status and run real restores.

### Retention must follow the dependency chain

Keeping base backups for 30 days while deleting WAL after 7 days can make most points in the prior 30 days unrecoverable. Conversely, keeping WAL for months without compatible base backups bloats storage without providing the expected recovery value. Retention policies must ensure **every promised recovery point has a complete restore path**.

## 14. Java/JDBC: verifying restored data

In a Java application, learners must know how to **perform business verification after PITR** without turning the recovery environment into a second live production system. The example below uses a `DataSource` pointing at the **isolated cluster**, read-only credentials, and two known order IDs from a test scenario.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashSet;
import java.util.Set;
import javax.sql.DataSource;

public final class RestoreVerifier {
    private final DataSource recoveryDataSource;

    public RestoreVerifier(DataSource recoveryDataSource) {
        this.recoveryDataSource = recoveryDataSource;
    }

    public void assertOrdersRestored(long firstId, long secondId)
            throws SQLException {
        if (firstId <= 0 || secondId <= 0 || firstId == secondId) {
            throw new IllegalArgumentException("Invalid test IDs");
        }

        String sql = "SELECT id FROM app.orders " +
                "WHERE id IN (?, ?)";

        try (Connection connection =
                     recoveryDataSource.getConnection()) {
            // setReadOnly is a JDBC/driver hint;
            // SELECT-only DB privileges are the actual enforcement boundary.
            connection.setReadOnly(true);
            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {
                statement.setLong(1, firstId);
                statement.setLong(2, secondId);

                Set<Long> found = new HashSet<>();
                try (ResultSet rows = statement.executeQuery()) {
                    while (rows.next()) {
                        found.add(rows.getLong(1));
                    }
                }
                if (!found.contains(firstId) ||
                        !found.contains(secondId)) {
                    throw new IllegalStateException(
                            "Restored copy missing expected orders");
                }
            }
        }
    }
}
~~~

This is a **narrow check**, not a comprehensive test confirming PITR. Two IDs existing do not prove payments and inventory updates are accurate. Real scenarios additionally need:

- Comparing the snapshot against verified business checkpoints/versions.
- Total row counts in affected slices, foreign key checks, and monetary sums (with defined tolerances).
- Checking that **transactions after the target do not appear**, not merely that pre-target records survived.
- Reconciling outbox, idempotency keys, and external payment/order states.
- Querying exclusively with a **read-only role** on the recovery instance; blocking migrations, consumers, scheduled jobs, and webhooks.

`Connection.setReadOnly(true)` should never be treated as an absolute security policy. Drivers/databases may treat it as a hint or setting; database privileges and network isolation are the proper safeguards.

### Do not start the full Java service against the restored copy

Starting a service replica with schedulers, email senders, outbox relays, or webhook consumers can **emit messages or charge customers a second time** for orders already processed in production. To verify safely:

- Configure the recovery application in **read-only/verification-only** mode.
- Block outbound network access to brokers, payment providers, email, writable object stores, and external webhooks.
- Prevent outbox workers or scheduled migration/cleanup jobs from running.
- Use credentials/secrets dedicated to the recovery environment; do not copy all production privileges unnecessarily.

## 15. Transaction consistency after PITR

PostgreSQL physical recovery applies WAL per database rules to produce a consistent state at the chosen target. This differs from manually copying files across times or taking an uncoordinated multi-volume snapshot.

However, distinguish carefully:

| Scope | Can a single PostgreSQL cluster's PITR cover it? | Notes |
| --- | --- | --- |
| Tables within the cluster committed per rules | **Yes, within backup/WAL and target bounds** | DB transactions maintain local atomicity |
| Transactions uncommitted at target | **Not treated as valid commits** | Recovery applies crash/transaction-log semantics |
| Data in another PostgreSQL cluster | **Not automatically** | Two clusters do not share a commit boundary |
| Redis cache / search index | **Not automatically** | Require rebuild/invalidation/reconciliation |
| Kafka broker / outbox consumer offsets | **Not automatically** | Emitted events can persist even when DB rolls back |
| Payment provider / email / SMS | **No** | External side effects cannot be rolled back by WAL |
| Files in S3 or object storage | **No** | Require separate backup/versioning/recovery procedures |

After PITR, an `outbox_events` record may vanish because it was created after the target, while the corresponding event **was already published to the broker before the incident**. Conversely, an event published and marked processed before the target can revert to pending in the older DB copy, creating a **re-emission** risk. Define producer/consumer reconciliation rules and deduplicate by event ID/idempotency key.

### Beware rolling back identity keys and sequences

After PITR, sequences and ID counters also reflect past history per engine behavior. If downstream systems or payment providers stored IDs generated after the target, rolling the DB back can cause ID collisions or broken mappings when issuing new IDs. Design non-reusable identifiers across systems, reconcile ID ranges, and inspect sequences/identities before opening production writes. Never manually guess `setval()` values without checking existing data and external references.

## 16. Effects outside the DB: saga, outbox, idempotency, and reconciliation

Suppose an order was paid before the database was restored to a point prior to that order's creation:

~~~mermaid
sequenceDiagram
    participant O as Order DB
    participant B as Broker
    participant P as Payment Provider
    O->>B: OrderPlaced(order=713)
    B->>P: Charge(paymentKey=R713)
    P-->>B: Charged
    Note over O: Later, PITR rolls back before order=713
    Note over P: Payment remains charged, not auto-refunded
~~~

This is not a PostgreSQL bug; it is a **limit of transaction boundaries**. You need a plan:

1. Pause transaction-creating flows/consumers that trigger external side effects during state transition.
2. Extract business IDs and event IDs of post-target transactions from surviving trusted sources, logs, brokers, providers, or the preserved old primary.
3. Look up actual external outcomes via **idempotency key/provider transaction ID**.
4. Choose the right action: recreate DB records matching real outcomes, refund, cancel request, or hold in `PENDING_RECONCILIATION`.
5. Emit compensation/reconciliation events with stable identifiers; consumers must handle duplicates safely.
6. Audit manual decisions and preserve evidence for dispute resolution.

Never blindly rerun all post-target requests without reconciliation; operations like **charging cards**, sending emails, or reserving inventory may already have succeeded even though the DB rolled back. **Idempotency** of each operation matters more than whether a worker "reran without throwing."

## 17. PITR in multi-tenant, sharded, and multi-region systems

A system may host multiple tenants in one cluster or partition across shards. A **physical database's recovery point** typically spans its entire backup scope, not just the affected tenant.

For example, tenant A suffers a mistaken DELETE on a shared table. Running PITR on the entire cluster back before the error also drops tenant B's valid post-target transactions. Therefore:

- Prefer **restoring a parallel copy** and selectively extracting by tenant whenever possible.
- Check **identity keys, foreign keys, and shared data** before importing tenant rows.
- With sharding, define targets and log coverage **per shard**; never assume matching wall-clock timestamps across shards yield a globally consistent application snapshot.
- With active-active/multi-region setups, clarify **source of truth, replication direction, conflict resolution, and fencing** before letting a recovered cluster accept writes.
- When reverting one shard to an older copy, inspect events/offsets across other shards and downstream systems; cross-shard transactions may require dedicated recovery protocols.

**There is no free global PITR** merely because each individual database supports PITR. If invariants span multiple systems, recovery requires coordinated state or workflow-level reconciliation.

## 18. Other technologies: PITR support varies by engine and service

Do not copy the PostgreSQL template verbatim onto every system.

| Technology/deployment | Usable capability | What to verify |
| --- | --- | --- |
| **Self-managed PostgreSQL** | Physical base backup + archived WAL, recovery targets | WAL/timeline chain, version, retention, recovery config, cluster startup |
| **Managed PostgreSQL** | Provider-managed PITR/continuous backup when enabled | Earliest/latest restorable time, new instance provisioning, RPO/RTO, cost |
| **MySQL/InnoDB** | Consistent full backup + binary logs to roll forward per tool | Binlog format, GTID/position, backup consistency, transaction boundary, timezone, log retention |
| **MongoDB** | Snapshot/backup plus oplog or tool/managed-service PITR | Replica set/sharding, oplog window, restore consistency, privileges, version |
| **Cassandra** | Snapshots + incremental backups/commit logs or specialized restore tools | Do not assume PostgreSQL-like arbitrary PITR; scope and operations differ |
| **Redis** | RDB/AOF and configured snapshots | No built-in arbitrary timestamp selection; AOF/RDB alone are not managed PITR |
| **Search engine** | Snapshots and index backup/restore mechanisms | No default source-of-truth transaction-log PITR |
| **Object storage** | Versioning/snapshots/replication per provider | Object/version recovery is not a database-wide transactional PITR |

For instance, MySQL may require a consistent backup alongside binlogs starting from the **position recorded in the backup**, replayed to a safe point. Cutting `mysqlbinlog` replay by timestamp can run into timezone, transaction boundary, and clock skew issues; for critical workflows, prefer position/GTID or official tool procedures and **verify the result**.

With managed databases, providers typically expose a **PITR window** with earliest/latest restorable times. Never request a target newer than the latest restorable time and assume data is ready; nor should a "7-day" retention setting be mistaken for proof every second in those 7 days is restorable if backups/logs are failing.

Claims about capabilities, precision, and limits must be verified against the **exact version, configuration, and service in use**; never substitute a generic comparison table for compatibility documentation.

## 19. Backup security: is data still safe once restored?

Backups often hold **far more data than any single API is allowed to return**. A leaked backup file can bypass every authorization check in the application.

Minimum requirements:

- **Encryption:** protect data in transit and at rest, govern decryption keys; test recoverability across key rotations.
- **Least privilege:** backup/restore roles must differ from HTTP runtime credentials; separate permissions to read/delete backups, alter retention, and modify archive settings.
- **Isolation:** avoid sharing the same host/volume/account that could be wiped if the primary is compromised; use immutable/object lock or tamper-resistant controls where appropriate.
- **Network access control:** restored instances must never become public automatically; isolate from production networks when needed and block outbound side effects.
- **Preserve trusted recovery copies:** attackers may have altered data/credentials prior to the target; locate a trustworthy clean point and check for signs of intrusion.
- **Retention and secure deletion:** comply with legal/data-rights rules, recognizing backups have a distinct deletion lifecycle from production.
- **Auditing:** log who chose the target, read backups, changed permissions, started restore, promoted, and cut over.

Never put real passwords into restore scripts, command history, or CI logs. Backup metadata, keys, and secrets require independent preservation plans; **a lost key can render an encrypted backup unrecoverable** even when the files remain intact.

### Backups do not replace access controls and transactions

Strong restore capability helps recover from errors, not as an excuse to run the application as `SUPERUSER`, drop constraints, or skip validation. Preventing bugs upfront (least privilege, migration reviews, parameter binding, auditing, lock/transaction correctness) and recovering afterward are **two complementary layers of defense**.

## 20. Measurement: operational metrics for PITR

A sufficient dashboard tracks **actual recoverability**, not merely backup file counts:

| Metric | Question to answer |
| --- | --- |
| `last_successful_base_backup` | Is there a recent verified base backup? |
| `backup_duration` / `backup_size` | How are volume and expected restore time trending? |
| `archive_success_rate` / `archive_failure_count` | Is WAL archiving failing? |
| `archive_lag_seconds` | How far behind write progress is log arrival at recovery storage? |
| `oldest_restorable_time` | What is the earliest point still recoverable? |
| `latest_verified_restorable_time` | What is the latest point evidenced with complete logs? |
| `restore_test_success` | Did the most recent drill recover data to the target? |
| `restore_elapsed_seconds` | Actual elapsed time vs. RTO |
| `replay_duration` / `WAL_volume` | Is replay the bottleneck during restore? |
| `backup_integrity_failure_count` | Any checksum, missing file, or decryption failures? |
| `reconciliation_gap` | How many post-target transactions/side effects require reconciliation? |

`latest_verified_restorable_time` is a metric **derived by verification tooling/workflows** or provided by a managed vendor under their definition; it is not a built-in PostgreSQL view you can simply SELECT. Document the measurement source and error bounds.

**Actionable alerts:** archiving stalled while WAL grows continuously, backup verification failed, retention about to prune logs needed by a base backup, restore drill exceeded RTO, or effective PITR window shorter than committed. Alerts must route to an on-call responder with a concrete runbook.

## 21. Recovery drills: measuring RTO and verifying RPO

A system with a recovery SLA is only trustworthy when **drilled regularly**:

1. Build a test environment with representative data, load, and proper access controls.
2. Take a base backup and ensure WAL archiving is running continuously.
3. Execute a sequence of transactions with clear IDs/markers: create order A, update order B, commit, then perform a controlled deliberate bad change.
4. Pick a recovery target right before the bad transaction using reliable WAL/time/restore-point evidence.
5. Restore into an **isolated** instance; measure base download, replay, verification, and traffic-readiness durations.
6. Use SQL/JDBC to confirm valid commits before the target are **present** and changes strictly after the target are **absent**.
7. Simulate losing one WAL segment in the test environment: the workflow must **report a broken chain**, never claim the target was reached.
8. Simulate delayed archiving, inaccessible storage objects, or wrong decryption keys; verify alerts and runbooks.
9. Validate cache/search/outbox/payment reconciliation plans and duplicate-prevention controls.
10. Document lessons learned: target, timeline, restore scope, timings, lost/rescued data, blockers, and improvement plan.

### Useful fault-injection tests

| Simulated fault | Expected system behavior |
| --- | --- |
| Backup exists yet mid-chain WAL is missing | Refuse to declare PITR target reached |
| WAL archive delayed by several minutes | Metrics/alerts show potential data loss window widening |
| Wrong timezone entered for target | Preflight checks catch it before promotion |
| Target earlier than base backup's recoverability | Tool reports target unreachable, picks an earlier backup |
| Restoring on an instance with production network access | Runbook blocks before workers emit side effects |
| Old primary keeps accepting writes post-cutover | Fencing/routing policies prevent two independent primaries |
| Consumer redelivers events post-PITR | Inbox/idempotency blocks duplicate side effects |
| Backup decryption fails after key rotation | Alerts and validates permissions/keys per runbook |

Never induce faults in production solely to "test the system." Drills should run in approved environments using protected data and tools granted no more privilege than needed.

## 22. Exercise: recovering from an accidental delete transaction

A Java system uses PostgreSQL and Kafka:

~~~text
01:00:00 +07  Base backup begins on primary.
01:12:00 +07  Base backup completes.
14:00:00 +07  Kafka and Order Service operating normally.
14:04:50 +07  Order 713 commits, OrderPlaced sent to Kafka.
14:05:10 +07  Accidental DELETE orders transaction commits.
14:05:40 +07  Another valid payment is charged.
14:06:00 +07  Error detected and offending job stopped.
14:08:00 +07  WAL archive has segments covering 14:05:10
                but not yet verified complete up to 14:06:00.
~~~

**Questions:**

1. Can the 01:00 base backup alone bring the system to 14:05:09? Why?
2. If the WAL chain is complete to 14:05:09 yet not to 14:06:00, which point can be restored?
3. If the service already published `OrderPlaced(713)` to Kafka, why doesn't PITR remove that message from the broker?
4. If the goal is to rescue only the deleted orders while many valid orders arrived after 14:05:10, should all of production be rolled back before the bug?
5. If entering the target `2026-11-22 14:05:09` **without a timezone**, what is the risk?
6. If after PITR, order 713 exists in the DB while an external payment table records a different outcome, how should it be handled?
7. If restore reaches the target yet all outbox jobs on the recovery instance start automatically, what is the risk?
8. Which metrics and checks prove RPO/RTO in this scenario?

**Solution guide:**

- (1) No. A base backup requires matching WAL and metadata; a standalone snapshot cannot replay to an arbitrary timestamp.
- (2) Any chosen target must lie **within the replayable, tool-verified log chain**, never past missing WAL segments. Do not assume WAL up to 14:05:10 covers changes at 14:06:00.
- (3) The broker lies outside PostgreSQL's PITR transaction boundary; emitted events still exist and can be processed by consumers.
- (4) Consider restoring a parallel copy, then **selectively extracting and merging** to preserve valid post-incident transactions while reconciling FKs/IDs/currencies.
- (5) Tool/session timezone settings can shift the target by hours; always use an explicit offset and verify commit boundaries.
- (6) Reconcile via provider event ID/idempotency key, update/restore the accurate state or trigger a compensating workflow; never blindly charge again.
- (7) Can send duplicate events or execute external side effects; enforce network isolation and disable workers.
- (8) Backup chain integrity, archive coverage/lag, restore test to target, elapsed restore+verify+cutover timings, pre-/post-target transaction checks, and count of requests needing reconciliation.

## 23. Checklist before claiming PITR capability

1. **Scope:** know which clusters/databases/tenants PITR covers and verify the technology/version genuinely supports it.
2. **Target:** define timezone, target type, inclusive/exclusive behavior, transaction boundaries, and timeline.
3. **Backup:** have a physical base backup or suitable mechanism with verified integrity and consistency.
4. **Logs:** complete WAL/binlog/oplog/change stream from backup to target with zero gaps.
5. **Retention:** every committed recovery point retains complete backups, logs, decryption keys, and metadata to restore.
6. **RPO/RTO:** measurable objectives, test datasets, and recorded actual restore timings.
7. **Sources of truth:** know affected external systems and reconciliation/outbox/idempotency strategies.
8. **Isolation:** restore into a new cluster, block external side effects, and prevent the old primary from co-writing.
9. **Access control:** restore principals, secrets, TLS, archive access, and auditing follow least privilege.
10. **Verification:** logs confirm target reached, expected records present/absent at boundary, invariants and constraints pass.
11. **Cutover:** runbooks for fencing, routing, pool draining, promotion, and rollback/correction.
12. **Monitoring:** archive lag, backup integrity, latest restorable time, restore rehearsals, and alerts.
13. **Drills:** tested missing logs, wrong timezones, unknown commits, duplicate events, and realistic failure scenarios.
14. **Post-incident:** lock in verification point, reconcile transactions, take fresh backups, write root-cause analysis, and prevent recurrence.

**Conclusion:** Point-in-time recovery is a major persistence capability where the technology supports replaying change history. In PostgreSQL, it demands a **usable base backup and a continuous WAL chain**, together with accurate target/timeline selection and recovery verification on an isolated instance. PITR protects **transactional state within the database boundary**—it does not undo effects in brokers, caches, payment providers, or other systems. To achieve both safety and business continuity, combine **PITR, RPO/RTO, backup integrity, recovery testing, access controls, and reconciliation procedures**; an existing backup file alone is never proof a system can recover.
