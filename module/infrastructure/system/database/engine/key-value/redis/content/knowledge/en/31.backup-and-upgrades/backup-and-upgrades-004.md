# Backup Consistency and Safe Copying Procedures in Redis

## 1. Objectives and Scenario

Suppose an ordering service uses Redis to store `order:{id}:state` (Hash), `inventory:{sku}` (String), a Stream-based processing queue, and cache keys with TTL. The operations team wants to take a backup before upgrading Redis. A `cp` command exiting with success is not enough to prove the data is recoverable: the file might have been copied mid-AOF rewrite, one shard might have been captured later than another, or the copy might only hold data older than when the system confirmed transactions.

After this lesson, learners will be able to:

- Distinguish between a **valid file copy**, a **point-in-time consistent Redis state**, and **consistent business state across multiple nodes or systems**.
- Explain how RDB and AOF are produced and why safe copying procedures differ between them.
- Execute RDB, multi-part AOF, or `BACKUP` workflows on supported versions, including verification, packaging, off-host transfer, and restore testing.
- Evaluate the limits of replication, TTL, Redis Cluster, and RPO/RTO, and design post-restore verification.
- Author a runbook with clear success criteria, stop conditions, and ownership for pre-upgrade or incident response use.

**Scope:** Self-managed Redis Open Source running on servers or containers operated by the engineering team. For Redis Cloud/Redis Software or managed Redis services, prefer the provider's official backup/restore APIs and policies. Paths, ports, and instance names in examples are illustrative; replace them with verified configuration from your actual environment.

## 2. "Consistency" Must Be Understood at Three Layers

| Layer | Question to answer | Example violation |
| --- | --- | --- |
| **Artifact consistency** | Are all files present, version-matched, readable by Redis, and uncorrupted during storage/transfer? | Copying only `*.base.rdb` while omitting incremental AOF files and the manifest; truncated files. |
| **Single-instance point-in-time consistency** | Do keys, data structures, and TTLs represent a valid state of the same instance at a defined point? | Copying changing files during a rewrite without the corresponding manifest set. |
| **Business and multi-node consistency** | Do copies of all shards, databases, and dependent systems share the same business boundary? | Redis shard A is backed up at 10:00 and shard B at 10:03; a balance transfer across both shards appears on only one side. |

A valid RDB can be a consistent snapshot of **one Redis process** yet still not be recent enough for the RPO target. A valid AOF set can recover up to a prefix of write history, yet not guarantee it includes every `OK` response before an incident. A Redis Cluster backup set may consist of multiple valid artifacts, yet **does not automatically** form a cluster-wide atomic snapshot.

Additional distinctions to make:

- **Command atomicity:** A single Redis command executes atomically on the instance. `MULTI`/`EXEC` groups operations on an instance to run sequentially; separate writes can still produce intermediate states that a valid snapshot captures.
- **Durability:** Returning `OK` to the client, data reaching a replica, and data being `fsync`ed to storage are different commitment levels.
- **RPO** (*Recovery Point Objective*): the maximum acceptable data loss expressed in time. **RTO** (*Recovery Time Objective*): the maximum acceptable time to restore the service.
- **Restoreability:** Checking hashes or file sizes only confirms file integrity in the transfer sense; only reloading and running logic verification proves the backup set is usable.

For example, an RDB finishes at 09:00 and is uploaded to storage at 09:05. An incident at 09:14 can lose changes after the snapshot timestamp; the upload timestamp does not turn it into a 09:05 data snapshot. For rebuildable caches, an RPO of tens of minutes may be acceptable; for balances, identity locks, or orders without another recovery source, stricter durability policies are needed and the *system of record* should usually live in a transactional database.

## 3. RDB and AOF Mechanics Dictate How to Copy Safely

### 3.1. RDB: A Completed Snapshot Is Immutable

`BGSAVE` forks a child process to write dataset state into a temporary RDB file, relying on copy-on-write while the parent process continues serving queries. Redis replaces the target RDB file via an atomic rename **after** the child completes. Therefore, when copying `dump.rdb` while Redis is serving traffic, you get a complete RDB file from either **the previous snapshot or the new one**, rather than mixed blocks from two writes. This is an important file-level guarantee, not a guarantee that the copy belongs to the `BGSAVE` just requested.

The logical point in time of the snapshot corresponds to the state seen by the child at fork; writes after that boundary are absent from the RDB, even if they returned `OK`. If you need to tie a backup to a specific snapshot run, coordinate backup jobs, verify that `LASTSAVE`/`rdb_last_save_time` advanced, prevent overlapping `BGSAVE` calls, and record run metadata.

### 3.2. AOF: Write History Must Match the Manifest

AOF records data-modifying operations so Redis can replay them on startup. Depending on `appendfsync`, changes may still sit in OS buffers when the machine crashes. `appendfsync everysec` generally bounds data loss to about one second in normal scenarios, but is not an absolute guarantee across all hardware or storage faults.

Starting with **Redis 7.0**, AOF uses **multi-part AOF** (MP-AOF): a *base* file (which may be in RDB format), one or more *incremental* files, and a **manifest** identifying which files belong to the active set. These typically reside under the directory configured by `appenddirname`, inside `dir`. During `BGREWRITEAOF`, Redis creates a new base, opens a new incremental file, and finally swaps the manifest. Consequently, arbitrarily copying individual files across a rewrite boundary can yield an **unrecoverable set**.

Prior to Redis 7.0, AOF was typically a single file. Copying while Redis keeps appending can leave an incomplete command at the end of the copy; depending on version and `aof-load-truncated`, Redis may drop the tail or refuse to start. Never treat a tool's ability to truncate a damaged tail as a guarantee of zero data loss.

| Property | RDB | Multi-part AOF (Redis 7+) |
| --- | --- | --- |
| Recovery unit | One complete `.rdb` file | **Entire set** of base, related incrementals, and manifest |
| Data boundary | Fork time of the snapshot | Sequence of changes represented by the copied AOF set |
| Copying while running | Safe for a published RDB file | Must prevent rewrites from intersecting the copy, or use a version-supported consistent backup feature |
| Primary risks | Stale snapshot; `BGSAVE` failure; expired TTLs | Missing files; mismatched manifest; incomplete trailing incremental; concurrent rewrite |
| Verification | `redis-check-rdb`, restore test | Verify file set and test loading AOF on a compatible Redis instance |

If both RDB and AOF are enabled, Redis typically prioritizes **AOF** on startup because it usually contains more recent data. Simply placing `dump.rdb` into the directory of an instance with AOF enabled does not guarantee Redis will load the intended RDB contents.

## 4. General Pre-Copy Workflow

A controlled backup run should follow this sequence:

```mermaid
flowchart TD
    A[Select instance, RPO/RTO, and backup ID] --> B[Check role, version, config, capacity]
    B --> C{Backup type}
    C -->|RDB| D[BGSAVE and confirm completion]
    C -->|AOF 7+| E[Pause rewrite, confirm no active rewrite]
    C -->|BACKUP 8.10+| F[BACKUP START then SEAL]
    D --> G[Copy artifact set]
    E --> G
    F --> G
    G --> H[Restore temporary settings, clean up sealed backup]
    H --> I[Checksum, metadata, encrypt, transfer off-host]
    I --> J[Test restore in isolated environment]
    J --> K{Meets verification criteria?}
    K -->|Yes| L[Mark backup usable, update observed RPO]
    K -->|No| M[Preserve evidence, alert, and take a new copy]
```

**Preparation steps:**

1. Identify which environment, Redis version, standalone vs. Cluster, primary vs. replica, and data access permissions apply. For Cluster, list **every primary owning hash slots**—never treat a single RDB as representing the whole cluster.
2. Identify active persistence settings: `appendonly`, `save`, `appenddirname`, `dbfilename`, `dir`, and actual read permissions on disk. Do not guess paths from example commands.
3. Record UTC timestamp, backup ID, Redis version, topology, and relevant fields from `INFO persistence`, `INFO replication`, and `INFO server`; distinguish the inspection time from the snapshot time.
4. Check disk space, inodes, memory headroom for copy-on-write during fork, I/O, destination storage capacity, and artifact readability. Avoid scheduling multiple large forks on the same host or across all nodes simultaneously.
5. Use a dedicated staging area with least privilege, assign unique artifact names, transfer over secure channels; encrypt and restrict decryption access. Never write Redis passwords or sensitive key contents into metadata or logs.

Sample inspection commands (with authentication configured via an appropriate secure mechanism, without passing passwords directly on the command line):

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir dbfilename appendonly appenddirname appendfilename
redis-cli -h 127.0.0.1 -p 6379 LASTSAVE
```

Note: `CONFIG GET` may be restricted by ACLs or managed Redis services; in that case, obtain paths from centrally managed deployment configs. `LASTSAVE` only reflects the last successful RDB save; it does not confirm that the backup was transferred to storage or restore-tested.

## 5. Runbook A — Copying RDB While Redis Is Running

This procedure is suitable for creating a controlled recovery point before an upgrade or extracting an independent RDB from a running system.

**A1. Record the baseline timestamp and request a snapshot.** Save the initial `LASTSAVE` value; run `BGSAVE` when permitted. Do not use `SAVE` (which blocks the main thread) on a production instance just for routine backups.

```bash
# The commands below run against example instance 127.0.0.1:6379.
redis-cli -p 6379 LASTSAVE
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 INFO persistence
```

**A2. Wait and evaluate the result.** Verify `rdb_bgsave_in_progress:0`, `rdb_last_bgsave_status:ok`, and that `rdb_last_save_time` (or `LASTSAVE`) reflects the intended snapshot run. If there is no new completion or if a fork/disk error occurs, stop and handle the error; **do not** mark the new backup run successful based on a stale `dump.rdb`. Calling `BGSAVE` may be rejected if a corresponding background task is already running; coordinate or wait according to actual state.

**A3. Copy the published file.** The example below assumes you verified Redis saves to `/var/lib/redis/dump.rdb` and have a dedicated backup directory. Use a UTC-based backup ID, ensure the destination does not already exist, and validate the copied file.

```bash
# Linux example; adjust paths and permissions for your environment.
mkdir -p /backup/staging
cp -- /var/lib/redis/dump.rdb \
  /backup/staging/orders-20261129T034000Z.rdb

redis-check-rdb /backup/staging/orders-20261129T034000Z.rdb
sha256sum /backup/staging/orders-20261129T034000Z.rdb \
  > /backup/staging/orders-20261129T034000Z.rdb.sha256
```

Redis publishes RDBs via atomic rename, so if another `BGSAVE` happens during `cp`, the copy should still be a complete RDB file. However, **which generation** the path points to must be verified separately. In systems requiring exact capture-point traceability, serialize one RDB job per instance, inspect artifact timestamps/metadata, or create a hard link on the same filesystem to pin a stable generation before transferring. Hard links are purely an inode management mechanism; verify filesystem support and permissions.

**A4. Transfer to backup storage and re-verify.** Upload the RDB, checksum, and metadata to independent storage (ideally on another host/failure domain). Compute the checksum of **the received copy** and compare it against the staging value; enforce retention, immutability against accidental modification or deletion, and encryption policies. Only report success after storage confirms all artifacts are stored and scheduled restore tests pass.

An option when host files cannot be read directly is `redis-cli --rdb /path/backup.rdb` to stream an RDB over a Redis connection, if supported by the version/deployment and permitted by the account. This is heavy on connections, memory, and I/O; you must verify status and test-load the output file rather than assuming a completed transfer suffices.

## 6. Runbook B — Copying Multi-Part AOF (Redis 7.x and Later)

The copy unit is **the entire set of files referenced by the manifest**, not just files ending in `.aof`. Redis operational guidance directs temporarily preventing automatic rewrites, confirming any active rewrite has stopped, copying the `appenddirname` directory, and then restoring the configuration. Ensure **no one manually triggers `BGREWRITEAOF`** during this window.

**B1. Record configuration before changing it.** Save the original `auto-aof-rewrite-percentage` value (e.g., 100, but never assume it is 100). Ensure only one backup coordinator owns this action; if applications or config management tools might intervene concurrently, coordinate locks or maintenance schedules.

```bash
redis-cli -p 6379 CONFIG GET auto-aof-rewrite-percentage
redis-cli -p 6379 INFO persistence
```

**B2. Temporarily pause rewrites and confirm none are active.**

```bash
redis-cli -p 6379 CONFIG SET auto-aof-rewrite-percentage 0
redis-cli -p 6379 INFO persistence
# Proceed only when aof_rewrite_in_progress:0,
# no rewrite is scheduled, and no manual trigger is running.
```

**B3. Copy the entire AOF directory.** Assuming `dir=/var/lib/redis` and `appenddirname=appendonlydir` have been verified; preserve internal filenames when archiving.

```bash
mkdir -p /backup/staging
tar -C /var/lib/redis -cf \
  /backup/staging/orders-aof-20261129T034000Z.tar \
  appendonlydir

tar -tf /backup/staging/orders-aof-20261129T034000Z.tar
sha256sum /backup/staging/orders-aof-20261129T034000Z.tar \
  > /backup/staging/orders-aof-20261129T034000Z.tar.sha256
```

**B4. Immediately restore the saved parameter**, even if packaging failed. In real scripts, use `trap`/`finally` to restore configuration and alert if restoration fails. For example, if **the previously recorded value was actually `100`**:

```bash
redis-cli -p 6379 CONFIG SET auto-aof-rewrite-percentage 100
redis-cli -p 6379 CONFIG GET auto-aof-rewrite-percentage
```

`CONFIG SET` is typically a runtime change. If Redis might restart during the backup window, the procedure must also manage persisted configuration and revert it afterward; `CONFIG REWRITE` may be appropriate depending on how `redis.conf` is managed. Do not run `CONFIG REWRITE` indiscriminately when configuration files are managed by automated deployment systems.

**B5. Transfer, inspect, and test-restore.** After extracting on a test host, you must see the manifest and every file it references, with no renamed or missing files. Load it using a compatible Redis version in an isolated environment and check startup logs for truncated or invalid AOF errors. Do not run `redis-check-aof --fix` directly on the original artifact: automatic fixing may discard all data after the point of corruption.

Incremental AOF writes may continue during packaging. A rewrite-free procedure prevents component mismatches caused by manifest swaps; **it does not establish a simultaneous commit boundary with other systems**. If a clean point-in-time boundary is needed, use a consistent backup feature on a supported Redis version, properly coordinated storage snapshots, or controlled application-level write pauses, then test the restore.

## 7. Runbook C — Online BACKUP on Supported Versions

Starting with **Redis 8.10.0**, the `BACKUP` command family supports creating recoverable artifacts without manually blocking AOF rewrites. This feature is **unavailable** in Redis 6, 7, and 8.x releases prior to 8.10; verify the actual version (`INFO server`) and admin permissions before using it.

On **each instance being backed up**, the basic flow is:

```text
BACKUP START      # start creating BASE, continue recording changes into INCR
BACKUP STATUS     # monitor progress and state
BACKUP LIST       # retrieve list of pinned artifact paths
BACKUP SEAL       # close the write boundary of the backup set
BACKUP LIST       # retrieve complete list of BASE + INCR + manifest
<copy all sealed files, verify received copies>
BACKUP CLEANUP    # release artifacts after copying finishes
```

Only run `SEAL` when the process is in an eligible state. `BACKUP ABORT` cancels an unsealed run on error; `CLEANUP` must be orchestrated so artifacts are never deleted before backup storage has received and verified them. When taking a cluster-wide backup, you can stagger `START` times to reduce fork load; **each node still has its own `SEAL` boundary**—do not infer a cluster-wide atomic snapshot transaction.

Redis stores this backup set under `backupdirname`. Redis 8.10+ documentation describes restoring via the startup configuration `preload-file` pointing to the manifest, for example:

```conf
# Example only for Redis supporting preload-file and isolated test data
preload-file aof:/tmp/restore-backup/appendonly.aof.manifest
```

`preload-file` is processed on server startup, not sent as a command to a running instance. When used, the server loads the specified artifact set instead of the default persistence files; test it on an instance isolated from production, with all manifest-referenced files and directory permissions in place. If the version does not support this feature, use the RDB/AOF restore path appropriate for that version.

## 8. Replication, Sentinel, and Redis Cluster: Data Copies Are Not Backups

### Replicas Can Lag and Can Be Overwritten

Redis replication is **asynchronous** by default. The primary can acknowledge a write before a replica receives that change. If you back up a replica, the snapshot may reflect a state **older** than the primary. `INFO replication` provides `master_link_status`, offsets, lag, and link status to identify lagging replicas; do not use these metrics as proof that all business transactions have been durably saved.

`WAIT` can request that a number of replicas acknowledge processing prior writes on the client connection, reducing data loss probability, but it **does not** turn Redis into a strongly consistent system or guarantee replicas have `fsync`ed. Settings like `min-replicas-to-write`/`min-replicas-max-lag` can bound the data loss window but also do not replace backups. Even with Sentinel/Cluster automatic failover, acknowledged data can still be lost in certain failure sequences.

**Dangerous scenario:** a primary with persistence disabled restarts automatically with an empty dataset, and replicas synchronize from that primary. Data on the replicas can be wiped as well. Thus, a healthy replica is not an independent historical recovery copy; maintain backups in a separate, tested location.

### Multiple Shards Have No Default Global Snapshot

Redis Cluster distributes 16,384 hash slots across different primaries. If snapshots are taken on each primary while writes continue, each primary reflects a different point in time. A business operation modifying multiple slots or interacting with an external database may be captured inconsistently.

| Scenario | Achievable guarantee | Handling approach |
| --- | --- | --- |
| Data resides in **one key** or keys updated atomically on the same instance | Instance snapshot represents a valid state | Use atomic operations, Lua, or `MULTI`/`EXEC` appropriately; verify during restore |
| Multiple keys in the **same hash slot** in Cluster | Multi-key operations can be coordinated within Redis Cluster limits | Design hash tags, avoid splitting data that must stay together; verify app semantics |
| Multiple primaries or Redis + external database | No atomic cross-system snapshot from single Redis backup commands | Use write-pause windows, business event markers, journal/replay, or application-consistency orchestration |
| Backup from replica | Reduces primary load but may lag | Set lag thresholds, record offsets, handle failovers, and verify status before backup |

For a major upgrade, a strict option is putting the application into a *quiescent* state (stop accepting new writes, finish in-flight work, confirm queues/workers reached a barrier), taking backups across all primaries under a locked topology, and then resuming writes. If writes cannot be paused, you must clearly define how to replay events or reconcile after restore; merely taking snapshots close in time does not prove global consistency. During Cluster resharding or failover, capture topology at the start and end of the backup run; if hash slots changed ownership mid-capture, re-evaluate the artifact set's scope.

## 9. TTL and Data Structures: What to Verify After Restore?

Redis stores key expiration timestamps. A key with 20 seconds of TTL left when the snapshot was taken may **already be expired** before an operator restores it the next day. Counting keys on the source instance right before backup and demanding the exact same count on the restored instance is usually the wrong check for TTL-heavy systems.

Separate verification groups:

| Data type | Recommended checks | Common pitfalls |
| --- | --- | --- |
| Business-critical String/Hash without TTL | Check `TYPE`, values, or content hashes on a fixed key sample; verify versions/counters | Checking total key count without inspecting critical values |
| String/Hash cache with TTL | Check keys still valid at restore time, expiration rules, and rebuild capability from source of truth | Misinterpreting expected TTL expiration as a backup failure |
| Set/Sorted Set | Check cardinality and sample members/scores, symmetry with source data | Member count matches, but scores or members are wrong |
| Stream and consumer group | Check last ID (`XINFO STREAM`), groups (`XINFO GROUPS`), pending (`XPENDING`), and idempotent resumption | Seeing the Stream exists while overlooking pending messages or duplicate processing after restore |
| Multi-key business structures | Check invariants, e.g., total balance or confirmed order count vs. source events | Individual snapshots are valid, but overall business state is skewed |

For cache systems, the recovery procedure may intentionally flush or re-warm the cache after restore, provided this is recorded as an operational decision. For Streams used as work queues, combine idempotency and replay mechanisms so side effects are not duplicated. Never treat equal `DBSIZE` as sufficient proof of data correctness.

## 10. Safe Test Restores and Acceptance Criteria

Testing should occur on an **isolated Redis instance**, on a different port, using a different data directory, and with no automatic replica connections to production. Isolate the network as needed; specify the exact Redis version and related modules if data uses Redis modules.

Example verifying an **RDB** copied to `/tmp/redis-restore/dump.rdb`:

```bash
mkdir -p /tmp/redis-restore
# Place the decrypted/checksum-verified RDB at the following path.
# /tmp/redis-restore/dump.rdb

redis-check-rdb /tmp/redis-restore/dump.rdb

# For the test instance, localhost, dedicated port.
# Do not run if port 6389 already serves another application.
redis-server --port 6389 --bind 127.0.0.1 \
  --protected-mode yes \
  --dir /tmp/redis-restore --dbfilename dump.rdb \
  --appendonly no --save ""
```

In another terminal:

```bash
redis-cli -p 6389 PING
redis-cli -p 6389 INFO persistence
redis-cli -p 6389 INFO keyspace
redis-cli -p 6389 TYPE order:demo:state
redis-cli -p 6389 HGETALL order:demo:state
# Run additional business checks using a dedicated reference key set.
```

These commands assume sample data and appropriate permissions are prepared; never run `FLUSHALL`, `RESTORE REPLACE`, or test writes against production. When restoring AOF, use only a copy of **the entire AOF directory**, configure `appenddirname`/`appendfilename` to match the artifact, and let Redis load using that version's mechanism. For backups sealed with `BACKUP` 8.10+, follow the `preload-file` path described and load on a compatible test instance.

A restore run passes only when **all** of the following hold simultaneously:

1. Checksum verification at destination storage PASSES; files/manifest are complete; no read/decompression errors or RDB/AOF loading errors appear in startup logs.
2. Redis starts, serves read queries, and critical key structures match expected formats; `INFO keyspace`, sample data, business invariants, and TTLs align with predefined expectations.
3. Freshness is evaluated from **when the data was captured/sealed**, not merely the storage upload timestamp. Actual RPO does not exceed the target; download, decryption, load, and verification times are measured against RTO.
4. Redis configuration, ACLs/certificates, modules, topology, and application dependencies are backed up/restored via their dedicated procedures; RDB/AOF do not replace overall infrastructure config.
5. A test restore log is recorded: who ran it, versions, data checkpoint, check results, errors encountered, and reproducibility steps. If any core criterion fails, do not label the backup usable.

## 11. Metadata, Monitoring, and Copy Lifecycle Governance

Each backup set should have a separate **operational** manifest in addition to Redis's internal AOF manifest. Example metadata:

```yaml
backup_id: redis-orders-20261129T034000Z
service: DATABASE_ENGINE_KEY_VALUE_REDIS
environment: staging
redis_version: "8.x"                # record exact version at runtime
instance_id: "orders-primary-01"   # operator-assigned name
role_at_capture: primary
artifact_type: rdb                  # rdb | multipart-aof | backup-sealed
capture_started_at_utc: "2026-11-29T03:40:00Z"
capture_completed_at_utc: "2026-11-29T03:40:22Z"
storage_received_at_utc: "2026-11-29T03:41:13Z"
checksum_algorithm: sha256
checksum_file: "orders-20261129T034000Z.rdb.sha256"
restore_test: passed               # mark passed only after real verification
```

The above is only a **template**, not proof a backup run occurred. In real deployments, include topology/slot details, persistence type, manifest file, `appendfsync` config, `INFO persistence` output, replica lag, and storage transfer proof. Metadata must not contain credentials, tokens, or sensitive data operators do not need.

Monitor at minimum the following metrics/events:

- Age of the **latest backup transferred and restore-tested successfully**; distinguish this from Redis's `rdb_last_save_time`.
- `rdb_last_bgsave_status`, `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, write errors, and disk space; detect hung or failed backup jobs.
- Artifact sizes, transfer rate, post-transfer hash checks, retained version count, encryption key health, and last restore drill timestamp.
- Replica lag/offset and history of primary changes or hash-slot shifts during the backup window.

Design retention policies around RPO and risk: keep multiple versions, store at least one copy off-host/outside the failure domain, restrict modification/deletion, and run periodic restore tests. Do not purge old backups simply because a new file was created if the new file has not passed verification.

## 12. Troubleshooting Common Failures

| Symptom | Possible cause | Safe decision |
| --- | --- | --- |
| `BGSAVE` errors or `rdb_last_bgsave_status:err` | Insufficient RAM for fork/copy-on-write, full disk, permission, or I/O error | Do not mark new backup successful; fix cause and re-capture, never treat an old snapshot as new. |
| RDB checksum valid, but recent changes missing | Snapshot was taken before those writes; RPO mismatch | Check capture timestamp and frequency policy; consider AOF or source-of-truth journaling. |
| AOF fails to load, missing incremental files | Copied only manifest/base or copied during a rewrite | Preserve faulty artifact for analysis, create a fresh consistent set per runbook and test-restore; avoid `--fix` on original. |
| Backup from replica misses confirmed primary transactions | Replica lag or failover occurred during backup | Verify role/topology, lag/offset, retarget backup or wait for sync per policy. |
| Loaded RDB, yet old AOF data appears | Startup config prioritizes existing AOF | Restore in a clean directory/config; enable only the persistence source being tested. |
| Key count lower after restore | TTLs expired naturally; or copy is missing data | Group keys by TTL, inspect samples/invariants before concluding. |
| Shards restored, but reconciliation fails | Skewed capture times, resharding, external changes | Use business barriers, event replay, or reconciliation; avoid claiming cluster-wide snapshot consistency. |
| Local backup lost after upgrade/disk failure | No offsite copy and destination copy unverified | Transfer to independent storage, verify hashes, enforce retention, and run restore tests. |

### Example Evaluation Before an Upgrade

A service has three Redis primaries in a Cluster and requires **RPO ≤ 5 minutes, RTO ≤ 30 minutes** for critical data. The job only takes RDBs every 15 minutes, takes 2 minutes to transfer to storage, and has never been restore-tested. Even if every RDB file has a valid checksum, the system **lacks evidence** of meeting RPO/RTO: recovery points can be nearly 15 minutes old, shards do not share a business boundary, and recovery time is unmeasured.

The operations team must (1) identify which data truly requires recovery, (2) choose a persistence or event-log source that meets RPO, (3) define how cross-shard writes are fenced or reconciled, (4) rehearse restoring the entire topology to measure RTO, and (5) prove a verified backup exists in independent storage. Only when tests pass should this backup serve as the pre-upgrade rollback point.

## 13. Pre-Restore Authorization Checklist

- [ ] Verified Redis version, instance/shard count, roles, topology, and recovery data scope.
- [ ] Locked RPO/RTO requirements and cross-instance/cross-system business consistency approach.
- [ ] Selected the right method—RDB, multi-part AOF, or `BACKUP`—for the actual version.
- [ ] Verified artifact creation succeeded: `BGSAVE` completed, AOF rewrite controlled, or `BACKUP` sealed.
- [ ] Copied **all** required files and recorded metadata tied to the capture timestamp; temporary config reverted.
- [ ] Stored in independent storage, verified destination checksum, enforced access control, encryption, and retention.
- [ ] Test-loaded in an isolated Redis instance, verified TTLs, data structures, sample keys, and business invariants.
- [ ] Measured actual RPO/RTO, documented results, and assigned alert owners for any failed step.

## 14. Self-Check Questions

1. Why can you copy an RDB file while Redis is running, yet not automatically infer that it belongs to the `BGSAVE` you just issued?
2. When Redis 7+ is running `BGREWRITEAOF`, why is copying just one `.aof` file or `manifest` insufficient for recovery?
3. How does `WAIT` reduce data loss after a failover, and why does it not equate to a durable backup?
4. Must a key with a 60-second TTL at snapshot time necessarily appear when restored the next day? How does this affect `DBSIZE` comparisons?
5. If every primary in a Redis Cluster has a valid RDB, what is still missing before declaring the cluster-wide business data consistent?
6. Beyond having files and valid checksums, what makes a backup set acceptable as a pre-upgrade rollback point?

## References

- [Redis Open Source — Persistence: RDB, AOF, backup, BACKUP command family](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Open Source — Replication and consistency limits](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Open Source — Redis Cluster: sharding and consistency](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)
- [Redis Open Source — High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis command reference — BACKUP START (from 8.10.0)](https://redis.io/docs/latest/commands/backup-start/)
