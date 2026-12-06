# Measuring Replication Lag and Backup Health

A PostgreSQL database may answer queries normally with all standbys showing **streaming**, yet the system can still face data loss risks. Replicas may receive WAL slowly or lag behind on **replaying** recent transactions; the latest backup may be stale, missing WAL segments needed to recover to a target timestamp, or never verified with a restore test. Conversely, a standby temporarily experiencing high lag does not automatically mean backups are broken.

In the Java persistence layer, **observability and operations** must separate two distinct questions:

1. **Replication lag:** How quickly and completely is primary-confirmed data reaching replicas? Can replicas serve reads at required freshness? Which transactions could be lost during a failover?
2. **Backup health:** Is there an **independent, usable recovery point** right now? When was the latest base backup created, is WAL archiving continuous, has integrity been checked, and has a **restore test** been executed?

This lesson belongs to the **Observability and Operations** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. It focuses on measurements, PostgreSQL diagnostic queries, alert indicators, backup checks, and incident runbooks supporting Java applications. Topics connect to transactions, durability, persistence boundaries, connection error handling, security, and performance. SQL examples target PostgreSQL with **physical streaming replication** unless explicitly noted; exact features and monitoring columns vary across DBMS versions.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **WAL generation**, **send**, **write**, **flush**, and **replay** on a standby.
2. Measure **replication lag in bytes/LSN**, reported lag intervals, and data freshness on a standby.
3. Explain why **`write_lag`/`flush_lag`/`replay_lag`**, **last replay timestamp**, or **streaming state** alone does not fully determine RPO.
4. Inspect primary and standby nodes using **`pg_stat_replication`**, **`pg_stat_wal_receiver`**, **`pg_replication_slots`**, and recovery functions.
5. Distinguish **backup job success**, **base backup**, **WAL archiving**, **PITR**, and **restore verification**.
6. Use **`pg_stat_archiver`**, backup job history, backup manifests, WAL inventories, and restore drills to evaluate recoverability.
7. Configure dashboards, SLIs/SLOs, alerts, and runbooks aligned with real data risk rather than arbitrary thresholds.
8. Collect metrics from Java/JDBC without creating dangerous load, leaking credentials, or slowing business APIs.
9. Explain how replication lag relates to **RPO**, **RTO**, failover, and read-your-writes semantics.

## 2. Terminology and Boundaries to Separate

| Concept | Meaning | What must not be inferred |
|---|---|---|
| **WAL (Write-Ahead Log)** | Change log supporting PostgreSQL crash recovery and replication | Not an independent backup; does not replace a base backup |
| **Primary** | Node accepting writes under the active replication topology | Every replica has received/applied all primary commits |
| **Standby / replica** | Node receiving and replaying WAL to maintain a copy of data | Every `SELECT` on a standby sees the newest committed data |
| **LSN (Log Sequence Number)** | Position in the WAL stream, typically shown as `HEX/HEX` | Not directly a timestamp or transaction count |
| **Receive lag** | WAL not yet arrived at standby from a reference point | Not synonymous with replay lag |
| **Write/flush/replay progress** | Positions where standby has written, durably flushed, or applied WAL | These three milestones are not interchangeable |
| **Backup freshness** | Time elapsed since the latest confirmed backup point | Does not prove that backup is restorable |
| **Archive freshness/continuity** | Whether WAL required for PITR is stored continuously and retrievable | An increasing archive counter does not prove all WAL is intact |
| **RPO** | Maximum acceptable data loss, measured in time or data scope | Not guaranteed to equal observed `replay_lag` |
| **RTO** | Maximum acceptable time to restore service | Not equal to raw execution time of a single restore command |

**Replication maintains synchronized copies per topology design; backups provide recovery from separately managed archives.** Replicas faithfully mirror valid changes **as well as accidentally committed deletes**; therefore replicas cannot replace backups with proper retention and recovery points.

### 2.1. Why Not Combine Everything into One "DB Healthy" Light?

A cluster can simultaneously be in all of these states:

- Primary write APIs look healthy.
- Standby A receives WAL normally but **replays slowly** due to resource limits or read-query conflicts.
- Standby B disconnected completely and no longer appears in active replication views.
- The last base backup ran 18 hours ago, and several recent WAL archives failed.
- The latest backup job reported **SUCCESS**, yet no one has ever tested restoring it in an isolated environment.

Assessing safety requires **correlating multiple forms of evidence**, not relying on one TCP connection state or one job exit status.

## 3. Physical Streaming Replication Data Flow

A write transaction on a PostgreSQL primary generates corresponding WAL records. A standby receives WAL via streaming or restores WAL from an archive per configuration, then **replays** WAL to update its copy.

```text
Java Application / JDBC
         |
         | INSERT/UPDATE/COMMIT
         v
   PostgreSQL Primary
         |
         +-- WAL generated/current LSN
         |
         +-- WAL sender -----------------------+
                                              |
                                      Network/WAL stream
                                              |
                                              v
                                    Standby WAL receiver
                                              |
                                      received / written
                                              |
                                         WAL flushed
                                              |
                                        WAL replayed
                                              |
                                      SELECT on standby
```

Each milestone represents a different stage:

1. **Primary current WAL position:** WAL generated on primary as sampled.
2. **`sent_lsn`:** how far the primary's WAL sender process has transmitted to the standby.
3. **`write_lsn`:** how far the standby reports writing WAL to its OS/filesystem.
4. **`flush_lsn`:** how far the standby reports flushing WAL to durable storage.
5. **`replay_lsn`:** how far the standby reports replaying WAL, governing what queries on the standby can observe.

**Receive** and **replay** can diverge widely: fast network delivery does not guarantee the read node is applying changes quickly. Conversely, a replica that replays fast still falls steadily behind the primary if the network drops.

### 3.1. Physical Replicas and Logical Replicas Differ

In physical streaming replication, WAL sender metrics such as **`sent_lsn`**, **`write_lsn`**, **`flush_lsn`**, and **`replay_lsn`** form the observational baseline. In logical replication, **publications/subscriptions**, logical replication slots, and apply workers have distinct mechanisms, views, and progress semantics.

LSN-difference formulas in this lesson illustrate **physical standbys**. Never apply them blindly to CDC pipelines, logical subscribers, or broker offsets without verifying the underlying model.

### 3.2. A Running Replica Is Not Necessarily Caught Up

A standby can respond:

```sql
SELECT pg_is_in_recovery();
```

Returning **true** shows the instance is in recovery/standby mode. It **does not prove** the standby is actively streaming, has applied the latest transactions, or says anything about backups. You still need progress, connectivity, and cluster membership checks.

## 4. Measuring Replication Lag from the Primary

In PostgreSQL physical streaming replication, **`pg_stat_replication`** on the primary reports active WAL sender processes along with standby progress and lag metrics.

### 4.1. Overview Query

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

- **`application_name`:** configured standby/connection identifier; name clearly without exposing sensitive data.
- **`state`:** WAL sender state, e.g., `streaming`.
- **`sync_state`:** configured synchronization role, such as `async`, `sync`, `potential`, or `quorum` where applicable.
- **LSN fields:** positions sent, written, flushed, and replayed.
- **`write_lag`/`flush_lag`/`replay_lag`:** intervals reported by the primary for recent WAL confirmations; not a guaranteed clock proving every uncommitted/recent row is delayed by exactly that amount.

**This view lists only currently connected WAL senders.** If standby B disconnects completely, B **disappears from the view**; seeing one "healthy" row for standby A does not prove all expected replicas are healthy. Dashboards must compare against the **expected replica inventory** from orchestration/service discovery and alert on missing nodes.

### 4.2. Measuring LSN Differences in Bytes

**`pg_wal_lsn_diff(lsn1, lsn2)`** calculates WAL bytes between two LSNs. Example on **primary**:

```sql
SELECT
    application_name,
    state,
    pg_wal_lsn_diff(pg_current_wal_lsn(), sent_lsn)
        AS unsent_wal_bytes,
    pg_wal_lsn_diff(sent_lsn, write_lsn)
        AS in_transit_or_not_written_bytes,
    pg_wal_lsn_diff(write_lsn, flush_lsn)
        AS written_not_flushed_bytes,
    pg_wal_lsn_diff(flush_lsn, replay_lsn)
        AS flushed_not_replayed_bytes,
    pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)
        AS total_replay_gap_bytes
FROM pg_stat_replication
ORDER BY application_name;
```

**Crucial interpretation caveats:**

- LSN differences represent **WAL bytes**, not uncopied user data bytes, row counts, or transaction counts.
- **`pg_current_wal_lsn()`** and view columns do not necessarily form an atomic snapshot across processes. Concurrent updates can make tiny differences fluctuate or even appear slightly negative briefly. Never trigger failover from a single sample.
- If any LSN is **NULL**, derived differences return NULL. **NULL means missing measurement**, not zero lag.
- WAL generation rates vary wildly; **100 MB of lag** means something very different at 1 MB/s write load vs. 1 GB/s write load.
- A disconnected standby has **no row to measure**, requiring separate membership checks.

Breakdown for preliminary bottleneck isolation:

```text
Primary current LSN
    |
    +-- unsent               [current - sent]
    +-- sent, not written    [sent - write]
    +-- written, not flushed [write - flush]
    +-- flushed, not replayed[flush - replay]
    |
    v
Standby replay LSN
```

This model diagnoses reported progress stages; **it does not pinpoint root cause from subtraction alone**. Network, disk, CPU, lock conflicts, read workload, and reporting cadence all interact.

### 4.3. Time-Based Lag Metrics Are Not Exact Backlog Conversions

Example:

```sql
SELECT
    application_name,
    ROUND(
        EXTRACT(EPOCH FROM write_lag) * 1000
    ) AS write_lag_ms,
    ROUND(
        EXTRACT(EPOCH FROM flush_lag) * 1000
    ) AS flush_lag_ms,
    ROUND(
        EXTRACT(EPOCH FROM replay_lag) * 1000
    ) AS replay_lag_ms
FROM pg_stat_replication;
```

Interval lag columns reflect **recently observed confirmation times for WAL passing those milestones**, aiding health and overhead tracking. They **are not** a universal measurement of "how many seconds behind live data the replica is" in every condition; during low writes or idle periods, they may be NULL.

Never compute guaranteed RPO by reading **`replay_lag_ms`** at one moment and claiming failover will lose exactly that many milliseconds of data.

### 4.4. Synchronous Replication and `synchronous_commit`

PostgreSQL supports **`synchronous_commit`** levels such as `on`, `remote_write`, `remote_apply`, and others depending on configuration. `COMMIT` waits for local WAL flush and remote write/flush/apply per configuration and available synchronous standbys.

- **Synchronous** modes can shrink data-loss windows for acknowledged commits, at the cost of higher commit latency and potential write stalls if required standbys become unreachable.
- **Asynchronous** modes generally do not block `COMMIT` on replicas, meaning failover to a lagging standby can lose primary-acknowledged transactions.
- **Synchronous standby** does not imply every replica is current or that reads against arbitrary replicas are globally consistent.
- Inspect **`sync_state`**, `synchronous_standby_names`, failover rules, and actual commit modes.

Never promise RPO = 0 system-wide solely from a "synchronous" label without verifying protocol, topology, transaction modes, durability, and post-failover node selection.

## 5. Measuring State Directly on the Standby

Inspecting the primary compares LSNs across nodes, while inspecting the standby checks the **WAL receiver** and **locally replayed position**, especially when diagnosing connection issues.

### 5.1. Is the WAL Receiver Active?

On the standby:

```sql
SELECT
    status,
    receive_start_lsn,
    written_lsn,
    flushed_lsn,
    latest_end_lsn,
    latest_end_time,
    slot_name
FROM pg_stat_wal_receiver;
```

**`pg_stat_wal_receiver`** reports the active WAL receiver. When no receiver is running, the view returns zero rows. A standby might still be in recovery replaying WAL from archives per configuration, so a missing WAL receiver does not automatically prove recovery failed; check the **active WAL source** and cluster status.

Avoid querying or logging **`conninfo`** into broad-access monitoring tools, as it can expose sensitive connection strings.

### 5.2. Receive and Replay LSNs on the Standby

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn,
    pg_wal_lsn_diff(
        pg_last_wal_receive_lsn(),
        pg_last_wal_replay_lsn()
    ) AS received_not_replayed_bytes,
    pg_last_xact_replay_timestamp() AS last_replayed_xact_at;
```

This runs **on the standby**, and is not directly compared against primary `pg_current_wal_lsn()` within the same session.

- **`pg_last_wal_receive_lsn()`** returns the latest WAL position received via streaming; if reading archives or disconnected, interpret according to actual WAL ingestion mode.
- **`pg_last_wal_replay_lsn()`** reports how far WAL has been replayed on this standby.
- **`receive - replay` difference** shows local apply backlog; it **does not measure WAL the primary has not yet sent**.
- **`pg_last_xact_replay_timestamp()`** is the timestamp of the last replayed commit/abort per PostgreSQL mechanics—not a "standby healthy" heartbeat or network delay gauge.

### 5.3. Why `now() - last replay timestamp` Triggers False Alarms

Many dashboards run:

```sql
SELECT
    now() - pg_last_xact_replay_timestamp()
        AS time_since_last_replayed_transaction;
```

If the primary receives **no new transactions for 2 hours**, a completely caught-up standby still shows the last transaction timestamp from 2 hours ago. The query outputs 2 hours, **which does not mean the replica is 2 hours behind**.

When write traffic is steady, the metric offers a rough freshness hint, though still subject to node clock skew, transaction types, and replay behavior.

**Proper interpretation:** combine this timestamp with primary WAL position, receive/replay LSNs, WAL write rates, replica membership, and active probes whenever business contracts bound stale data in seconds.

### 5.4. Intentional Health Probes for Read Freshness

When a feature requires **read-your-writes**, maintain a **replication heartbeat row** updated periodically on the primary with a sequence/timestamp and read on standbys, or use platform-supported LSN/session consistency tokens.

Conceptual pattern:

```text
Monitor/primary:
    write heartbeat(sequence = 1024, committed_at = T1)
Standby:
    read highest visible sequence
Monitor:
    compare against latest committed primary sequence
    alert if staleness exceeds allowed threshold
```

A successful heartbeat verifies the write → replay → read path end-to-end, while accounting for clock differences and heartbeat schedules. Do not mistake a stopped monitor writer job for a broken database. Nor does a single heartbeat replace WAL lag metrics across multiple shards or replicas.

## 6. What Does "Backup Successful" Actually Mean?

A **backup** is a stored copy produced under a controlled process suitable as a recovery starting point. Distinguish confidence levels:

| Level | Evidence | What remains unproven |
|---|---|---|
| **Job triggered** | Scheduler started the job | Whether files were written or complete |
| **Job reported success** | Exit code, tool manifest/result | Whether files are uncorrupted and restorable |
| **Artifact exists** | Storage contains expected objects | Whether objects are partial or damaged |
| **Integrity verified** | Manifest, checksums, sizes, required WAL checked | Whether PostgreSQL actually boots and recovers |
| **Restore test succeeded** | Independent DB booted from backup + WAL and queried | Whether production scale meets RTO |
| **Restore drill met RPO/RTO** | Verified recovery point and end-to-end restore duration | Future incidents still need continuous monitoring |

**A job returning exit code 0 is insufficient proof of recoverability.** Verify artifacts, WAL continuity, and most importantly, perform controlled restores in an isolated environment.

### 6.1. Main Backup Types

| Type | Contents / use case | Key considerations |
|---|---|---|
| **Physical base backup** | Consistent copy of the PostgreSQL cluster requiring WAL for recovery | Pairs with WAL for recovery and PITR; version/architecture constraints apply |
| **Continuous WAL archiving** | Stores WAL segments externally off primary | Must be continuous, complete, and retained from base backup to target |
| **Logical backup (`pg_dump`)** | Dumps a database's schemas, objects, and logical data | Not a direct substitute for physical PITR; globals/roles handled separately |
| **Storage snapshots** | Platform volume/disk snapshots | Must ensure cross-volume and WAL consistency with a supported restore process |
| **Dedicated backup tools** | Manages full/incremental backups, retention, compression, encryption, repositories | Verification/restore behavior and consistency depend on tool and version |

**A replica is not a backup for many failure classes.** An accidental committed `DELETE` replays immediately onto replicas, and logical corruption propagates too. Backups require historical points, isolated permissions, and proper retention.

### 6.2. Base Backups and WAL Archives Complement Each Other

```text
   Base backup B0
       |
       +-- WAL segment 1
       +-- WAL segment 2
       +-- WAL segment 3
       +-- WAL segment 4 -> target recovery time
       |
       v
  Restore B0 + replay full WAL chain to target
```

To perform **point-in-time recovery (PITR)**, you need a valid base backup plus the complete sequence of WAL segments from that backup to the recovery target; missing a single required segment can break recovery to that target.

An integrity-verified base backup **does not prove PITR up to now** if recent WAL archiving was interrupted.

### 6.3. WAL on the Primary Is Not an Independent Archive

If WAL exists only in the primary's **`pg_wal`** directory, losing the host or volume destroys the WAL needed for PITR. WAL archives should reside in an independent failure domain per organizational recovery goals, with proper access controls and encryption.

A replication slot may retain WAL on the primary for a standby or consumer, but **slots do not replace WAL archives or backup repositories**.

## 7. Observing WAL Archiving in PostgreSQL

### 7.1. Confirming Archiving Configuration

Key settings to verify per deployment:

```sql
SELECT name, setting
FROM pg_settings
WHERE name IN (
    'archive_mode',
    'wal_level',
    'archive_timeout'
)
ORDER BY name;
```

**`archive_mode = on`** confirms archiving is enabled in PostgreSQL configuration, but does not prove individual segments successfully reached independent storage.

Avoid exposing **`archive_command`** directly in broad-access dashboards or logs: depending on setup, the command or script may reveal endpoints or secrets. Record archiving status via safe status metrics rather than leaking sensitive configuration.

### 7.2. `pg_stat_archiver`

On a PostgreSQL primary using this archiving mechanism:

```sql
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

**Interpretation:**

- **`archived_count`:** segments PostgreSQL recorded as successfully archived since `stats_reset`.
- **`last_archived_wal` / `last_archived_time`:** most recently recorded archived segment and timestamp.
- **`failed_count` / `last_failed_wal` / `last_failed_time`:** counts and details recorded per archiver logic; do not assume every external tool failure surfaces here.
- **`stats_reset`:** timestamp distinguishing counter resets from real activity changes.

**Do not treat an old `last_archived_time` as a guaranteed failure if the database generated too little WAL to trigger a segment switch.** WAL segments typically archive on segment completion/switch and related timeouts. Idle or low-write periods can leave the timestamp unchanged while archiving remains healthy.

Conversely, an **increasing `archived_count`** does not prove objects remain retained, weren't pruned prematurely by misconfigured retention, are uncorrupted, or can be decrypted and restored.

### 7.3. Archiving Rate Must Use Counter Deltas

If `archived_count` rises from 10,000 to 10,120 over 10 minutes, you can infer 120 segments were recorded archived in that window, **provided the counter did not reset**. Never display raw `archived_count` as "120 WAL/s".

When **`failed_count`** increases, inspect archive job logs, object store targets, permissions, network, quotas, and `archive_command`/`archive_library` status. Statistics and logs complement each other.

### 7.4. WAL Archive Freshness Is Not Base Backup Freshness

A cluster with an older base backup and continuous recent WAL archives can still support PITR if retention and the full WAL chain are intact. A cluster with a brand-new base backup but a missing WAL segment may **fail to recover** to certain targets.

Track **base backup age**, **WAL chain continuity**, and **last verified restore point** as three separate facts.

## 8. Replication Slots and Runaway WAL Retention Risk

A physical replication slot prevents the primary from recycling WAL still needed by a lagging standby. While protecting replication within configured limits, if a standby stays offline for a long time, retained WAL can grow substantially.

### 8.1. Inspecting Slots

On primary:

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    CASE
        WHEN restart_lsn IS NOT NULL
        THEN pg_wal_lsn_diff(
            pg_current_wal_lsn(), restart_lsn)
        ELSE NULL
    END AS retained_wal_bytes
FROM pg_replication_slots
ORDER BY slot_name;
```

- **`active = false`:** no consumer is currently attached to the slot at sample time; check whether maintenance is planned or the consumer crashed.
- **`restart_lsn`:** oldest WAL position still required by the slot.
- **`retained_wal_bytes`:** estimated LSN distance, **not exact physical bytes currently sitting inside `pg_wal`**.
- Logical replication slots also expose metadata such as **`confirmed_flush_lsn`**; do not apply physical replay formulas as if they share identical semantics.

Excessive slot retention can fill primary disk. Depending on PostgreSQL version, settings and columns like **`max_slot_wal_keep_size`**, **`wal_status`**, and **`safe_wal_size`** help track retention limits and invalidation risk; consult docs for your version.

**Never drop an active consumer's replication slot** solely to reclaim disk space. Doing so can force standbys or CDC consumers to rebuild/reinitialize or lose their resume position. Confirm slot ownership and recovery impact first.

### 8.2. Distinguishing Two Scenarios

**Replica replays slowly while receiving WAL:** receiver LSN advances while `replay_lsn` lags; suspect apply/recovery bottlenecks or standby query conflicts.

**Replica disconnected while slot retains WAL:** WAL stops reaching the standby, `restart_lsn` stalls, and retained WAL grows; investigate network, connectivity, standby health, and primary disk space.

A dashboard showing only `replay_lag` bytes misses the risk of **the primary running out of disk due to an inactive slot**.

## 9. Evaluating Base Backup Job Health

PostgreSQL exposes progress of **currently running** base backups, but does not maintain a built-in historical ledger across external backup tools.

### 9.1. In-Progress Base Backups

On versions supporting **`pg_stat_progress_basebackup`**:

```sql
SELECT
    pid,
    phase,
    backup_total,
    backup_streamed,
    tablespaces_total,
    tablespaces_streamed
FROM pg_stat_progress_basebackup;
```

This shows progress for active base backups. Zero rows typically means **no base backup is running right now**, not that scheduled backups failed. Seeing active rows likewise does not guarantee the backup will finish cleanly or restore later.

### 9.2. Tools/Jobs Must Record Historical Metadata

Maintain a **backup inventory** outside the protected DB capturing:

| Attribute | Meaning |
|---|---|
| **`backup_id`** | Unique ID traceable to the stored artifact |
| **`database_cluster_id`** | Exact source cluster/instance |
| **`backup_type`** | Physical full/incremental or logical |
| **`started_at` / `completed_at`** | Start and end timestamps in UTC |
| **`job_status`** | Running, success, failed, cancelled |
| **`artifact_location`** | Access-controlled storage location |
| **`manifest/checksum status`** | Whether bytes/manifest were verified |
| **`WAL range/restore chain`** | WAL segments required to recover from this backup |
| **`encryption/key status`** | Decryptability and key access controls |
| **`last_restore_test_at`** | When a restore drill last ran |
| **`last_restore_test_result`** | Restore and business verification outcome |
| **`actual_restore_point`** | Data timestamp/LSN actually verified in test |
| **`retention_expires_at`** | When the backup becomes eligible for pruning per policy |

A **SUCCESS** record is meaningful only if written after the tool confirms the artifact closed and synced to durable storage per its contract. Guard against jobs killed mid-flight or partial uploads, even if an earlier status recorded "started".

### 9.3. Three-Layer Verification Model

```text
Scheduler / Backup controller
       |
       +--> Did the job complete?
       |
       v
Backup repository
       |
       +--> Are the artifact and required WAL intact?
       +--> Are manifest and checksums valid?
       |
       v
Isolated restore environment
       |
       +--> Does PostgreSQL start cleanly after recovery?
       +--> Do verification queries and invariants pass?
       +--> How long did it take, and to what point did it recover?
       |
       v
Does the backup meet target RPO/RTO?
```

Each downstream layer provides stronger evidence than the one above. Never mark a backup `RESTORE_VERIFIED` merely because a file exists.

## 10. `pg_basebackup`, `pg_verifybackup`, and Limits of Manifest Checks

Illustrative command to take a **physical base backup** in a lab environment you own:

```text
pg_basebackup \
  --host=<db-host> \
  --port=5432 \
  --username=<replication-user> \
  --pgdata=<empty-backup-directory> \
  --format=plain \
  --wal-method=stream \
  --progress
```

This is a **syntax illustration**, not a command executed in this lesson. Replace placeholders in angle brackets with real values; on Windows, line continuations and shell quoting differ from POSIX. Production usage requires an appropriately privileged role, network/TLS, sufficient disk space, and secure secret handling.

**`--wal-method=stream`** captures WAL generated during the base backup itself per `pg_basebackup` behavior; it **does not provide PITR to arbitrary later points after the backup finishes**. Recovering to later times requires continuous WAL archiving.

### 10.1. Verifying with `pg_verifybackup`

For supported base backups containing a manifest:

```text
pg_verifybackup <path-to-base-backup>
```

**`pg_verifybackup`** validates contents against the backup manifest and performs supported WAL checks. Passing helps catch missing files, checksum mismatches, and supported corruptions.

However, it **does not replace booting PostgreSQL from the backup and querying data**, nor does it guarantee future WAL archive retention up to an arbitrary PITR target. Ensure compatible tool versions and inspect verification errors directly rather than trusting only a wrapper script's exit code.

### 10.2. Logical Backups with `pg_dump`

Illustrative logical backup:

```text
pg_dump \
  --dbname=<database-connection-string> \
  --format=custom \
  --file=<backup-archive.dump>
```

With custom format, **`pg_restore --list`** inspects the archive table of contents, yet **listing contents does not prove every object or record restores cleanly**. Testing must restore into a separate database and validate schemas, privileges, data, and business consistency.

**`pg_dump` is not a physical base backup for WAL-based PITR**, and dumping one database omits cluster-wide globals such as roles and tablespaces. Back up and restore global metadata and configuration separately when required.

## 11. PITR and WAL Continuity

**Point-in-time recovery (PITR)** combines a base backup with WAL to recover to a supported timestamp or position. A reliable PITR design answers:

1. Which base backup serves as the starting point?
2. Where are the WAL segments spanning from that backup to the target?
3. Are all segments complete, properly named, checksum-valid, accessible, and retained?
4. Are the archive store and decryption keys reachable if the primary/database region fails?
5. Has booting a recovered database from this chain been rehearsed?
6. Does the recovered point meet business consistency expectations?

### 11.1. Example of a Broken WAL Chain

```text
Base backup B0
       |
       +-- WAL 001: present
       +-- WAL 002: present
       +-- WAL 003: MISSING
       +-- WAL 004: present
       +-- WAL 005: present
       |
       +-- Target PITR at WAL 005
           fails because chain breaks at 003.
```

If WAL 003 lies along the required replay path with no valid copy, you cannot claim "having WAL 005 means we can recover to 005". Continuity verification and restore drills are mandatory.

### 11.2. Newer Backups Do Not Fix Broken Retention Rules

A newer base backup B1 shortens WAL needed for targets after B1, but cannot recover targets **before B1**. Retention policies must protect **complete base-backup + WAL chains** covering the committed recovery window, rather than deleting WAL by naive file age.

### 11.3. Never Judge Health from Archiver Stats Alone

Even when **`failed_count = 0`**, verify: objects actually exist in the target repository, no WAL segments are missing, backup jobs completed, and restore drills passed. Zero failed count only means the archiver counter recorded no errors over its active window.

## 12. RPO and RTO: From Targets to Evidence

**RPO (Recovery Point Objective)** is the maximum acceptable data loss when recovering from an incident. **RTO (Recovery Time Objective)** is the target time to restore service to the required level.

Suppose the business specifies:

- **Target RPO: 5 minutes.**
- **Target RTO: 30 minutes.**

Taking a backup every 5 minutes does not automatically satisfy either target. If backups are untested, WAL is incomplete, or restores take 4 hours, the objectives are missed.

### 12.1. Real RPO Can Be Bounded by Multiple Factors

For a backup recovery path:

```text
Latest recoverable point
      |
      +-- Depends on valid base backup
      +-- Depends on complete retained WAL chain
      +-- Depends on decryption / restore capability
      |
      v
Gap vs. time of failure -> data at risk
```

For failover to an async replica, risk depends on how far the chosen replica **received/flushed/replayed**, how failover handles the old primary's WAL, and topology commit guarantees. A large **replay gap** harms read freshness before failover, though it cannot be translated directly into an exact count of lost transactions.

### 12.2. RTO Must Be Measured End-to-End

RTO includes:

1. Incident detection and procedure activation.
2. Provisioning/securing access to replacement infrastructure.
3. Downloading and decrypting backups.
4. Restoring the base backup and replaying WAL.
5. Starting the DB and verifying data and schemas.
6. Updating connections, routers, DNS, or Java application configuration.
7. Verifying safe business reads and writes.
8. Draining backlogs and reconciling known inconsistencies.

**Never quote raw `pg_restore` or `pg_basebackup` runtime as service RTO.** Measure end-to-end during recovery drills including final business verification.

## 13. Collecting Metrics from Java/JDBC Without Slowing APIs

Java services can read replication status via JDBC, but **never execute diagnostic queries inside every HTTP request**. Use a dedicated monitoring worker with sensible polling intervals, timeouts, connection limits, and minimal read privileges.

### 13.1. Java Pattern for Monitoring Replicas from Primary

Java 17 example:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class PostgresReplicationMonitor {
    private final DataSource primaryDataSource;

    public PostgresReplicationMonitor(DataSource primaryDataSource) {
        this.primaryDataSource = primaryDataSource;
    }

    public record ReplicaSample(
            String applicationName,
            String state,
            String syncState,
            BigDecimal replayGapBytes,
            BigDecimal reportedReplayLagMillis) {}

    public List<ReplicaSample> sample() throws SQLException {
        String sql = """
            SELECT
                application_name,
                state,
                sync_state,
                pg_wal_lsn_diff(
                    pg_current_wal_lsn(), replay_lsn
                ) AS replay_gap_bytes,
                EXTRACT(EPOCH FROM replay_lag) * 1000
                    AS reported_replay_lag_ms
            FROM pg_stat_replication
            ORDER BY application_name
            """;

        List<ReplicaSample> samples = new ArrayList<>();

        try (Connection connection =
                     primaryDataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setQueryTimeout(3);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    samples.add(new ReplicaSample(
                        rows.getString("application_name"),
                        rows.getString("state"),
                        rows.getString("sync_state"),
                        rows.getBigDecimal("replay_gap_bytes"),
                        rows.getBigDecimal("reported_replay_lag_ms")));
                }
            }
        }

        return List.copyOf(samples);
    }
}
```

**Important limitations:**

- Samples from **primary** only reflect **currently connected** WAL senders, not the expected replica inventory.
- **`BigDecimal` fields can be NULL** when LSNs or intervals are absent; never coerce NULL to zero.
- An empty list does not prove all replicas are caught up.
- **`reportedReplayLagMillis`** is PostgreSQL's reported interval, not a guarantee of end-to-end data freshness.
- **`statement.setQueryTimeout(3)`** caps statement time per driver/DBMS; also enforce deadlines on pool acquisition, network/sockets, and monitor scheduling.
- Never automate promotion or failover from a single `replayGapBytes` value; HA orchestration must follow platform leader/quorum/fencing mechanisms.

Privileges required to read full stats depend on roles and PostgreSQL version. Configure a dedicated monitoring role with least privilege, never run APIs as superuser, and never log credentials in metrics or logs.

### 13.2. Comparing Against Expected Replica Inventory

If topology expects standbys A, B, and C, yet the view returns only A and B, monitoring must alert **`C missing`**. Never average the remaining two rows and report all replicas healthy.

`application_name` alone may not be unique in complex topologies; maintain a reliable inventory source or standardized replica IDs, especially during resharding or reconfiguration.

### 13.3. Never Convert Missing Metrics into Zero

```text
replay_gap_bytes = 0
    -> Measured gap of 0 at sample time.

replay_gap_bytes = NULL / absent
    -> No valid measurement to draw conclusions.

expected_replica_missing = true
    -> Expected topology replica absent.

monitor_scrape_failed = true
    -> Measurement failed; cluster state unknown.
```

An exporter emitting `0` on errors turns **loss of visibility** into a **false green indicator**. Track `last_successful_scrape_timestamp` as well.

## 14. Dashboards: Observing Replication and Backups Together

An operational dashboard requires at least four layers.

### 14.1. Topology Layer

| Display | Purpose |
|---|---|
| Expected vs. observed replicas | Are any nodes missing? |
| Primary/standby roles | Current topology state |
| WAL sender and receiver states | Is streaming active? |
| `sync_state` | Which replicas participate in synchronous commits? |
| Last successful scrape | Is monitoring data fresh? |
| Read routing policy | Which replicas serve freshness-sensitive traffic? |

Always display **`streaming`** status alongside LSN gap and health—never as the sole check.

### 14.2. Data Progress Layer

- Primary current WAL position and WAL generation rate.
- **Unsent bytes**, **write gap**, **flush gap**, and **replay gap** per replica.
- **`write_lag`/`flush_lag`/`replay_lag`** when present, clearly labeled as reported timing intervals rather than absolute freshness.
- Active read-freshness probes where business contracts bound stale reads.
- Gap growth/drain rate, backlog duration, and catch-up ETA.
- CPU, disk I/O, network, and long-running query conflicts on standbys.

A WAL gap widening during a primary write burst differs from `replay_lsn` staying frozen for minutes. Watch **both backlog size and forward progress**.

### 14.3. Backup / WAL Layer

| Display | Question answered |
|---|---|
| Last successful base backup ID/time | When did the newest complete backup finish? |
| Last failed/cancelled backup | Are scheduled jobs failing? |
| Artifact verification status | Were manifests and integrity checked? |
| WAL archive success/failure | How is the archiver performing? |
| WAL continuity/retention | Is the full chain intact for PITR? |
| Slot retained WAL bytes | Are slots threatening primary disk space? |
| Backup repository free space | Is the destination storage filling up? |
| Key/credential health | Can restores still access and decrypt backups? |
| Last successful restore drill | When was recovery last tested? |
| Restore duration/point | Did drills meet RTO/RPO? |

### 14.4. Business Impact Layer

Track stale-read rate on replicas, API p95/p99 latency, commit timeouts and **unknown commit outcomes**, transaction rates, I/O impact of backups, and post-restore data correctness.

Dashboards should help operators determine **blast radius**, not merely display disconnected technical graphs.

## 15. SLIs, SLOs, and Alert Design

**SLI** is the measurement, **SLO** is the objective, and **alert** is the actionable trigger.

### 15.1. SLIs Aligned to Objectives

| SLI | Meaning | Context required |
|---|---|---|
| Replicas available / expected | Are all expected replicas present? | Maintenance / topology changes |
| Replay gap bytes | WAL backlog per replica | WAL generation rate |
| Active replica freshness seconds | Are reads fresh enough? | Heartbeat schedule, clocks, monitor health |
| Archive failure delta | Are new archive errors occurring? | Counter resets and logs |
| WAL archive continuity | Is the WAL chain complete? | Backup repository inventory |
| Last successful backup age | Age of newest complete backup | Committed backup cadence |
| Backup verification age | Time since last verification | Per backup tier |
| Last restore drill age | Time since last restore test | Recovery policy |
| Restored point gap | How far back the drill recovered | Target timeline and reference data |

Metric names in this table are suggestions, **not standard default names** across all exporters.

### 15.2. Illustrative Alert Rules

Suppose the business tolerates up to 30 seconds of stale reads and requires a successful base backup every 24 hours. Initial examples to **calibrate against real data**:

- **Warning** when an active replica's freshness exceeds 15 seconds continuously for 5 minutes.
- **Critical** when an active replica's freshness exceeds 30 seconds continuously for 2 minutes on freshness-sensitive read paths.
- **Critical** when a required replica vanishes or monitoring loses fresh samples past the window.
- **Warning** when a scheduled backup job fails or misses its completion window.
- **Critical** when eligible backup age exceeds cadence plus approved margin, or the WAL chain fails RPO.
- **Critical** when the latest restore drill fails or measured restore time exceeds RTO.
- **Critical** when slot-retained WAL risks filling primary disk before safe intervention time.

Values like **15 seconds, 30 seconds, and 24 hours** are purely hypothetical; never copy them to production without validating business contracts, WAL rates, and monitor stability.

### 15.3. Trend- and Impact-Based Alerting

Knowing only `"lag > 1 GiB"` misses key context:

1. Is the lag growing continuously?
2. Is the primary experiencing a planned batch WAL burst?
3. Is standby `replay_lsn` still advancing?
4. Is a slot pushing primary disk toward exhaustion?
5. Does that replica serve strong-consistency APIs?
6. Is there an announced maintenance window?

If metrics disappear because an exporter died, raise a separate **monitoring unknown/stale** alert instead of treating missing samples as healthy.

## 16. Runbook When Replication Lag Rises

### Step 1 — Assess Business Impact

- Which standbys are serving read traffic?
- Which APIs require read-your-writes or strict freshness?
- Is the primary still committing normally?
- Are other replicas experiencing the same lag?
- Did a migration, backup, ETL, batch job, or maintenance start recently?

### Step 2 — Verify Measurements

- Are metrics fresh and querying the right node?
- Compare primary **`pg_stat_replication`** with standby **`pg_stat_wal_receiver`** and replay LSN.
- Are any expected replicas missing on the primary?
- Did primary WAL generation spike sharply?

### Step 3 — Isolate the Pipeline Bottleneck

| Observation | Investigation focus |
|---|---|
| `current_lsn - sent_lsn` growing | WAL sender, bandwidth, WAL generation rate |
| `sent_lsn - write_lsn` growing | Network, receiver/write path, progress reporting |
| `write_lsn - flush_lsn` growing | Standby disk flush / I/O |
| `flush_lsn - replay_lsn` growing | Replay/apply bottleneck, query conflicts, CPU/disk |
| WAL sender vanished | Connectivity, server process, network, topology |
| Slot `active=false`, old `restart_lsn` | Stopped consumer, WAL retention risk |
| `replay_lsn` advancing yet gap widens | Primary generating WAL faster than standby can replay |
| Old last replay timestamp, ~0 WAL gap | Primary likely idle, not a lagging replica |

This is a **triage localization table**, not proof of root cause. Inspect logs, wait events, disk/network stats, and recent changes.

### Step 4 — Protect Correctness and Availability

If a replica exceeds freshness requirements, temporarily **stop routing freshness-sensitive reads** to it and shift safely to the primary if capacity allows. Never dump all read traffic onto the primary abruptly without checking capacity.

**Never promote a standby merely because lag increased.** Under asynchronous replication, a lagging standby may lack primary-confirmed transactions; failover must follow approved quorum/leader/fencing procedures.

### Step 5 — Remediate and Verify Recovery

Inspect network packet loss/bandwidth, disk space, I/O, WAL receiver, CPU/memory, long-running queries on the standby, heavy ETL WAL writes, replication slots, and whether standby reinitialization is needed.

After changes, confirm **`replay_lsn` advances, gap shrinks, read freshness meets target, and no new disk/WAL risks arose**. Document impact duration, affected APIs, and evidence for postmortem.

## 17. Runbook When Backups or WAL Archiving Fail

### 17.1. Classify Failure Sources

1. **Scheduler:** job never ran, disabled, or missed window.
2. **Source:** DB unreachable, replication privilege/TLS failure, overloaded I/O.
3. **Destination:** repository/object store out of quota, network outage, bad credentials/keys.
4. **Artifact:** missing file, invalid manifest, or incomplete upload.
5. **WAL chain:** missing required segment or erroneous retention pruning.
6. **Restore:** files exist, yet database cannot start or recover.
7. **Observability:** monitoring broke, leaving actual state unknown.

### 17.2. Never Delete WAL or Backups Carelessly

When primary disk fills due to WAL, **never delete WAL files manually** or drop an active consumer's replication slot without understanding the consequences. Inspect `pg_replication_slots`, archive status, network, and retention, then act under a tested runbook.

**Never delete old backups just because a newer backup appeared.** The newer backup must be complete, verified, backed by a valid WAL chain, and within retention policy.

### 17.3. Rate Incident Severity by Recoverability

A single failed backup job while a valid recent base backup, complete WAL chain, and RPO margin remain may not immediately eliminate recoverability. Conversely, if **no recovery chain remains within RPO**, escalate severity even while the primary is up and serving traffic.

After remediation, verify a fresh backup, archive continuity, manifest checks, and an appropriate restore test before closing alerts.

## 18. Restore Drills: The Strongest Evidence of Backup Health

A **restore drill** is a planned test restoring from backups into an **isolated non-production environment**, verifying the database and application operate properly at the target point. It provides the most practical measure of **real RTO** and key evidence for **achievable RPO**.

### 18.1. Minimum Drill Procedure

1. **Choose a scenario:** total primary loss, accidental `DELETE`, region loss, corrupted repository file, or rollback prior to a bad migration.
2. **Select a concrete backup:** record `backup_id`, source cluster, timestamp, backup type, manifest, WAL chain, and storage location.
3. **Provision an isolated environment:** never use volumes or endpoints that could overwrite production. Isolate DNS, credentials, network, storage, and automated app workers.
4. **Verify inputs:** backup completed, manifest/checksums valid per tool scope, decryption keys accessible, and full WAL present to target.
5. **Restore:** restore physical base backup and replay WAL to target, or restore logical backup per its contract.
6. **Start DB and check state:** confirm expected mode without critical recovery errors.
7. **Validate data:** compare counts and business keys across sample datasets, verify constraints, and check expected transactions inside/outside the target boundary.
8. **Validate application:** run Java persistence smoke tests against the restored DB; confirm repositories, migrations, and read/write permissions function.
9. **Measure elapsed times:** record time to detect/trigger, download artifacts, replay, boot, switch test routing, and restore API availability.
10. **Write report:** actual recovered point, data missing vs. target, measured RTO, errors, missing permissions, backlog, and follow-up actions.

### 18.2. Why the Restore Environment Must Be Strictly Isolated

If a restored PostgreSQL accidentally connects to production endpoints or message brokers, a scheduled job or outbox dispatcher can **re-send real emails, payments, or events** from old data. Recovery drills must guarantee zero external side effects.

Drills may also contain sensitive backup data. Restrict access to authorized personnel with encryption, auditing, retention, and cleanup per policy. Never copy raw production backups onto personal laptops or unmanaged environments.

### 18.3. Verify Point-in-Time Logic, Not Just DB Startup

Suppose valid transaction A committed before the PITR target and accidental `DELETE` B committed afterward. The drill should confirm:

- Records from A are present after restore.
- Changes from B are absent when the target was selected and WAL replay stopped accurately.
- Transactions between the target and failure time may be lost by recovery choice and are business-accepted or covered by reconciliation.
- External side effects like messages, emails, or payments do not automatically revert when restoring the DB to an earlier point.

Never check only global `COUNT(*)` values: identical row counts can hide wrong contents, missing keys, or inconsistent business states.

### 18.4. Restore Verification Expires Over Time

A successful restore six months ago does not prove today's backups work after PostgreSQL upgrades, storage changes, key rotations, network edits, topology shifts, or retention updates.

Schedule restore drills periodically and after major changes to backup tooling, encryption, permissions, schemas, or infrastructure. Frequency depends on criticality and approved RPO/RTO.

### 18.5. What Should a Restore Drill Report Capture?

| Field | Sample content |
|---|---|
| Drill ID | `restore-test-2026-11` |
| Backup source | Backup ID and cluster ID |
| Target recovery | Requested timestamp/LSN |
| Actual recovered point | Verified recovered data point |
| Start/end | Actual timestamps |
| Measured RTO | Which stages are included |
| Achieved RPO | Data gap in the tested scenario |
| Integrity checks | Manifest, WAL chain, application invariants |
| Errors and workarounds | Permission, key, timeout, or mismatch issues |
| Result | `PASS` / `FAIL` / `PARTIAL` with evidence |
| Owner / next review | Approver and follow-up actions |

Never mark `PASS` simply because the restore command exited 0 without verifying data and API behavior.

## 19. Observability Rules for Java Persistence and Operational Safety

### 19.1. Avoid Causing Secondary Outages While Monitoring

- Never run heavy diagnostic queries on **every request**.
- Isolate monitoring queries to dedicated connections/jobs with bounded resource limits.
- Set exporter timeouts and retry caps to avoid reconnect storms when the DB struggles.
- Track **monitor failures** and sample age—never show green on missing data.
- Do not tie overall API readiness to a slow backup repository when the app can safely serve requests per contract. Instead surface recovery risk and enforce write-stop policies only when policy requires.

### 19.2. Reading from Standbys and Read-Your-Writes

If an application commits an order on the primary and immediately queries an async standby, the order may not appear yet. Never assume **`status = streaming`** guarantees read-your-writes.

Architectural options:

- Route queries needing immediate freshness to the primary.
- Use LSN/version tokens or session consistency to wait for standby catch-up where supported within deadlines.
- Explicitly mark endpoints that tolerate stale reads.
- Stop routing strict-consistency traffic to overly stale replicas.
- When `COMMIT` outcome is unknown, reconcile via operation ID against the authoritative source rather than reading a lagging replica and assuming the transaction failed.

### 19.3. Backups and Monitoring Data Are Sensitive

Backups can hold the entire production dataset. Enforce:

- Encryption in transit and at rest, key management, and periodic decryption tests.
- Separation of duties across backup creation, viewing, restoring, and deletion under least privilege.
- Restricted exposure of host/port/`conninfo`, slot names, and paths in broad-access logs.
- Audit trails for downloads, restores, retention changes, and deletions.
- Protection of artifact catalogs and credentials so a compromised runtime account cannot wipe both primary data and backups.
- Compliance with privacy and retention policies, especially during restore drills.

Never use raw production backups as routine test fixtures without formal approval and sanitization controls.

### 19.4. Failover Plans Must Connect to Backup Capabilities

Failover restores service on a healthy replica, but **does not replace backup/restore**. When primary and replicas share logical errors, accidental deletes, or multi-node ransomware, only an independent backup restores history. Conversely, backups recover data but rarely meet multi-second RTO targets alone.

**High availability and disaster recovery are complementary goals**, with distinct measurements and drills.

## 20. Incident Scenarios to Analyze

| Situation | Symptom | Conclusion to avoid | Appropriate action |
|---|---|---|---|
| Primary has sparse writes for 3 hours | Last replay timestamp is 3 hours old | "Replica is 3 hours behind" | Check LSN gap and heartbeat |
| Standby B loses network | B disappears from `pg_stat_replication` | "All replicas are caught up" | Compare against expected membership; check receiver/node |
| Replay gap grows while receive advances | Receive LSN advances, replay LSN lags | "Must be a network fault" | Check apply/recovery, I/O, query conflicts |
| Backup job succeeds yet restore fails | Artifact exists, drill fails | "Backups are healthy" | Flag restorability broken; fix chain/permissions |
| `pg_stat_archiver.failed_count = 0` | Zero error counter | "WAL archive is complete" | Verify destination store, continuity, restore |
| Old `last_archived_time`, idle primary | Minimal new WAL generated | "Archiver is definitely dead" | Check WAL activity and archiver job |
| Replication slot retains heavy WAL | Old `restart_lsn`, disk nearly full | "Just drop the slot" | Identify consumer, retention policy, and rebuild plan |
| Fresh base backup, missing middle WAL | Small backup age | "PITR to now works" | Verify complete WAL chain to target |
| Async standby lags when primary dies | Replay behind primary | "Zero-data-loss failover" | Assess WAL/LSN and choose recovery path |
| Backup restores in 8 min, API takes 45 min | Fast restore command | "RTO = 8 minutes" | Measure until business service is fully available |
| Metric exporter disconnects | No fresh samples | "Lag = 0" | Flag monitoring stale/unknown |
| Java `COMMIT` times out | Client gets no ACK | "Transaction rolled back" | Use idempotency and reconcile |

This table prevents **confusing symptoms with conclusions**. Real incidents require correlating WAL, backup repositories, logs, permissions, and application evidence.

## 21. Common Misconceptions

1. **"Streaming is active, so the replica is up to date."** Streaming only reflects transport state; compare replay positions and freshness requirements.
2. **"`write_lag` equals `replay_lag`."** Writing, flushing, and replaying WAL are separate stages.
3. **"`replay_lag` always equals standby data age."** Reported intervals do not guarantee freshness under all conditions, especially when primary is idle.
4. **"`now() - pg_last_xact_replay_timestamp()` is replication lag."** It can grow large simply because no new transactions ran.
5. **"A 10 MB LSN gap means 10 MB of lost business data."** WAL bytes do not equal logical data bytes or transaction counts.
6. **"No rows in `pg_stat_replication` means zero lag."** Disconnected replicas have no WAL sender row to display.
7. **"A replica is a backup."** Accidental deletes replicate immediately and replicas do not provide independent PITR history.
8. **"Increasing `archived_count` guarantees restorability."** You still need artifact integrity, WAL continuity, and restore drills.
9. **"`failed_count = 0` means archiving had zero errors."** It covers only what the DB archiver counter tracked; inspect tool logs and destination storage.
10. **"The latest base backup always recovers to any timestamp."** PITR depends on an unbroken WAL chain to the target.
11. **"`pg_verifybackup` PASS proves RTO is met."** You must execute a real restore and measure full service recovery time.
12. **"Backup RPO equals standby `replay_lag`."** These are separate recovery paths with different mechanisms and bounds.
13. **"Synchronous means every replica has the latest data."** Behavior depends on quorum/`synchronous_commit` configuration and chosen replicas.
14. **"Slots holding WAL keep backups safe."** Slots serve replication consumers; they risk filling primary disk and do not replace archives.
15. **"Replace missing metrics with 0 so dashboards look clean."** Missing data must show `UNKNOWN`/stale.
16. **"We take backups, so restore drills aren't needed."** Untested backups miss broken recovery points, permissions, and startup failures.
17. **"Failover solves every data-loss scenario."** Failover can replicate logical errors; independent backups are essential.
18. **"Monitoring roles need superuser."** Grant least-privilege access to required views, not broad superuser out of convenience.
19. **"DB restore succeeded means recovery is done."** Verify schemas, app connectivity, data, external side effects, and service readiness.
20. **"One lag threshold fits all services."** Thresholds must match workload, RPO, read consistency contracts, and measurement semantics.

## 22. Self-Check Exercises

### Exercise 1 — Streaming Without Replaying

Primary reports **`streaming`**; `sent_lsn` and `flush_lsn` advance quickly while `replay_lsn` barely moves. What can you conclude and what should you inspect?

*Hint:* Transport and flush are progressing, so investigate replay/apply: I/O, recovery conflicts, long standby queries, and standby resources. Never equate streaming with freshness.

### Exercise 2 — Missing Replica in View

The cluster should have three standbys, yet `pg_stat_replication` returns two rows with small replay gaps. Can the cluster dashboard show green?

*Hint:* No. The third replica may be disconnected; compare against expected membership.

### Exercise 3 — Very Old Replay Timestamp

Primary saw no write transactions for 90 minutes. Standby reports last replayed transaction 90 minutes ago, while LSN gap is 0. Is the replica 90 minutes behind?

*Hint:* No. The old timestamp reflects idle primary writes; inspect LSNs, heartbeats, and cluster state.

### Exercise 4 — WAL Gap and RPO

Primary current LSN leads standby `replay_lsn` by 500 MiB. Can we say failover will lose exactly 500 MiB of business data?

*Hint:* No. Those are WAL bytes, not committed business bytes or guaranteed loss. Consider WAL durability, chosen replica, and failover protocol.

### Exercise 5 — New Base Backup, Missing Archive

Backup B0 finished this morning, yet the WAL store is missing a segment required for this afternoon's PITR target. What is the right conclusion?

*Hint:* A fresh backup cannot guarantee recovery to that target. Require chain continuity and restore tests.

### Exercise 6 — Backup Job Succeeded, Restore Failed

Both scheduler and backup tool report `SUCCESS`, yet an isolated restore drill fails to boot the database. Can backup health be marked fully verified?

*Hint:* No. Job success differs from restorability. Mark the restore drill `FAILED` and investigate.

### Exercise 7 — Growing Retained WAL

A replica has been down 24 hours, slot `active=false`, retained WAL bytes climb rapidly, and primary disk is tight. Should you drop the slot right away?

*Hint:* No. Verify the consumer, replication/CDC impact, rebuild plan, and disk/retention runbook first.

### Exercise 8 — RPO/RTO

An app sets RPO 5 minutes and RTO 30 minutes. A drill recovers data within 2 minutes of the fault, but HTTP traffic takes 70 minutes to resume. Which target passed?

*Hint:* RPO passed in that scenario; RTO failed. Measure end-to-end.

### Exercise 9 — `pg_stat_archiver` Reports No Errors

`failed_count` has not increased, yet the object-store repository is missing WAL segments. Is archiving healthy?

*Hint:* No. The DB counter is only one layer; verify destination storage, continuity, and restorability.

### Exercise 10 — Read-Your-Writes

A Java app writes an order to the primary, `COMMIT` succeeds, and an immediate read from an async standby returns not found. Should it re-send `INSERT` with a new operation ID?

*Hint:* No. The replica may simply lag; route freshness-critical reads appropriately, keep operation IDs stable, and reconcile.

### Exercise 11 — Failed Measurement

The monitoring JDBC worker times out querying the primary. The exporter plans to emit `replay_lag = 0` to avoid red panels. What is wrong?

*Hint:* Losing observability does not mean replicas are healthy. Emit scrape failed/stale, never fake zero.

### Exercise 12 — Backups and Access Control

A restore drill proposes copying a production backup containing PII onto a personal laptop for a "quick test". Should that be allowed?

*Hint:* No, unless under approved controls. Run isolated drills with encryption, access controls, auditing, and cleanup.

## 23. Summary and Application

**Measuring replication lag** tracks WAL milestones from primary through **`sent → write → flush → replay`**, compares LSN positions in bytes, and interprets reported time intervals accurately. Always separate **missing nodes**, **missing metrics**, **replicas receiving yet replaying slowly**, and **idle primaries**. For Java flows requiring read-your-writes, query replicas only when consistency mechanisms guarantee required freshness.

**Measuring backup health** goes well beyond schedules and job exit codes. Track completed base backups, manifests/checksums, **continuous WAL archiving**, access controls, retention, and above all **isolated restore drills**. Only a backup proven able to recover data to the required point within the target window provides trustworthy evidence for your RPO and RTO.

In persistence operations, combine multi-layer measurements with dashboards, business-aligned alert thresholds, runbooks, and chaos/recovery testing. **Replicas do not replace backups; backups do not replace HA; green metrics never replace a verified restore.** Understanding these boundaries keeps Java applications durable, consistent with their contracts, and reliably recoverable during real incidents.
